from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import struct
import tomllib
import zlib
from pathlib import Path, PurePosixPath
from typing import Any, BinaryIO

EXECUTABLE_MEMBERS = frozenset(
    {
        "entrypoint.sh",
        "install_payload.sh",
        "recover_install.sh",
        "install_recovery_hook.sh",
    }
)
REQUIRED_MEMBERS = frozenset(
    {
        "app.toml",
        "compatibility.json",
        "entrypoint.sh",
        "install_payload.sh",
        "recover_install.sh",
        "install_recovery_hook.sh",
        "recovery_bootstrap.py",
        "locks/uv.lock",
        "verify_reachy_wheelhouse.py",
        "wheelhouse/manifest.json",
    }
)
CONTROL_MEMBERS = frozenset(
    {
        "app.toml",
        "compatibility.json",
        "locks/uv.lock",
        "wheelhouse/manifest.json",
    }
)
MAX_MEMBERS = 50_000
MAX_ARCHIVE_BYTES = 4 * 1024 * 1024 * 1024
MAX_MEMBER_BYTES = 2 * 1024 * 1024 * 1024
MAX_EXPANDED_BYTES = 12 * 1024 * 1024 * 1024
MAX_CONTROL_BYTES = 8 * 1024 * 1024
STREAM_BYTES = 1024 * 1024
PATH_PATTERN = re.compile(r"[A-Za-z0-9._+/-]{1,240}")


class _JSONInputError(ValueError):
    pass


def _canonical_json(value: dict[str, Any]) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise _JSONInputError("duplicate JSON key")
        result[key] = value
    return result


def _bounded_json(raw: bytes, reason: str) -> Any:
    try:
        text = raw.decode("utf-8", errors="strict")
        depth = 0
        containers = 0
        tokens = 1
        in_string = False
        escaped = False
        for character in text:
            if in_string:
                if escaped:
                    escaped = False
                elif character == "\\":
                    escaped = True
                elif character == '"':
                    in_string = False
                continue
            if character == '"':
                in_string = True
            elif character in "[{":
                depth += 1
                containers += 1
                if depth > 4 or containers > MAX_MEMBERS + 8:
                    raise _JSONInputError("JSON structure limit")
            elif character in "]}":
                depth -= 1
                if depth < 0:
                    raise _JSONInputError("JSON structure")
            elif character in ",:":
                tokens += 1
                if tokens > MAX_MEMBERS * 12 + 128:
                    raise _JSONInputError("JSON token limit")
        if in_string or depth != 0:
            raise _JSONInputError("JSON structure")

        def bounded_int(value: str) -> int:
            if len(value.removeprefix("-")) > 20:
                raise _JSONInputError("JSON integer limit")
            return int(value)

        def reject_noninteger(_value: str) -> None:
            raise _JSONInputError("JSON noninteger number")

        return json.loads(
            text,
            object_pairs_hook=_no_duplicate_keys,
            parse_int=bounded_int,
            parse_float=reject_noninteger,
            parse_constant=reject_noninteger,
        )
    except (UnicodeError, json.JSONDecodeError, RecursionError, _JSONInputError) as error:
        raise RuntimeError(reason) from error


def _canonical_member_path(raw: str) -> str:
    if "\\" in raw or PATH_PATTERN.fullmatch(raw) is None:
        raise RuntimeError("unsafe Reachy archive member")
    path = PurePosixPath(raw.rstrip("/"))
    canonical = path.as_posix()
    if path.is_absolute() or not canonical or canonical == "." or ".." in path.parts:
        raise RuntimeError("unsafe Reachy archive member")
    if raw.rstrip("/") != canonical:
        raise RuntimeError("unsafe Reachy archive member")
    return canonical


class FrozenArchive:
    def __init__(self, path: Path) -> None:
        self.path = path
        named = self.path.stat(follow_symlinks=False)
        if not stat.S_ISREG(named.st_mode) or named.st_size > MAX_ARCHIVE_BYTES:
            raise RuntimeError("invalid Reachy archive")
        self.fd = os.open(self.path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        opened = os.fstat(self.fd)
        if (opened.st_dev, opened.st_ino) != (named.st_dev, named.st_ino):
            os.close(self.fd)
            raise RuntimeError("Reachy archive changed")
        self.identity = (
            opened.st_dev,
            opened.st_ino,
            opened.st_size,
            opened.st_mtime_ns,
            opened.st_ctime_ns,
        )

    def __enter__(self) -> FrozenArchive:
        return self

    def __exit__(self, *_args: object) -> None:
        os.close(self.fd)

    def rewind(self) -> None:
        os.lseek(self.fd, 0, os.SEEK_SET)

    def verify_unchanged(self) -> None:
        opened = os.fstat(self.fd)
        named = self.path.stat(follow_symlinks=False)
        current = (
            opened.st_dev,
            opened.st_ino,
            opened.st_size,
            opened.st_mtime_ns,
            opened.st_ctime_ns,
        )
        if current != self.identity or (named.st_dev, named.st_ino) != (
            opened.st_dev,
            opened.st_ino,
        ):
            raise RuntimeError("Reachy archive changed")

    def digest(self) -> str:
        self.rewind()
        hasher = hashlib.sha256()
        remaining = self.identity[2]
        while remaining:
            chunk = os.read(self.fd, min(STREAM_BYTES, remaining))
            if not chunk:
                raise RuntimeError("Reachy archive changed")
            hasher.update(chunk)
            remaining -= len(chunk)
        if os.read(self.fd, 1):
            raise RuntimeError("Reachy archive changed")
        self.verify_unchanged()
        return hasher.hexdigest()

    def stream(self) -> BinaryIO:
        self.rewind()
        return os.fdopen(os.dup(self.fd), "rb")


class StrictGzipReader:
    def __init__(self, source: BinaryIO) -> None:
        self.source = source
        self.pending = b""
        self.finished = False
        self.decompressor = zlib.decompressobj(-zlib.MAX_WBITS)
        self.crc = 0
        self.size = 0
        fixed = self._compressed(10)
        if len(fixed) != 10 or fixed[:4] != b"\x1f\x8b\x08\x00" or fixed[8:10] != b"\x02\xff":
            raise RuntimeError("noncanonical gzip header")
        self.mtime = struct.unpack("<I", fixed[4:8])[0]

    def _compressed(self, size: int) -> bytes:
        result = self.pending[:size]
        self.pending = self.pending[len(result) :]
        if len(result) < size:
            result += self.source.read(size - len(result))
        return result

    def _finish(self) -> None:
        trailer = self._compressed(8)
        if len(trailer) != 8:
            raise RuntimeError("truncated gzip trailer")
        expected_crc, expected_size = struct.unpack("<II", trailer)
        if expected_crc != self.crc or expected_size != (self.size & 0xFFFFFFFF):
            raise RuntimeError("invalid gzip trailer")
        if self._compressed(1):
            raise RuntimeError("trailing or concatenated gzip payload")
        self.finished = True

    def read(self, size: int = -1) -> bytes:
        if size is None or size < 0:
            raise ValueError("bounded gzip read required")
        output = bytearray()
        while len(output) < size and not self.finished:
            if self.decompressor.eof:
                self._finish()
                break
            if not self.pending:
                self.pending = self.source.read(64 * 1024)
                if not self.pending:
                    raise RuntimeError("truncated deflate stream")
            compressed = self.pending
            self.pending = b""
            try:
                decoded = self.decompressor.decompress(compressed, size - len(output))
            except zlib.error as error:
                raise RuntimeError("invalid deflate stream") from error
            if self.decompressor.eof:
                self.pending = self.decompressor.unused_data
            elif self.decompressor.unconsumed_tail:
                self.pending = self.decompressor.unconsumed_tail
            output.extend(decoded)
            self.crc = zlib.crc32(decoded, self.crc)
            self.size += len(decoded)
        return bytes(output)


class ExpandedReader:
    def __init__(self, source: StrictGzipReader) -> None:
        self.source = source
        self.expanded = 0

    def read(self, size: int) -> bytes:
        value = self.source.read(size)
        self.expanded += len(value)
        if self.expanded > MAX_EXPANDED_BYTES:
            raise RuntimeError("Reachy expanded-byte limit")
        return value


class TarMemberReader:
    def __init__(self, source: ExpandedReader, size: int) -> None:
        self.source = source
        self.remaining = size

    def read(self, size: int) -> bytes:
        if not self.remaining:
            return b""
        value = self.source.read(min(size, self.remaining))
        self.remaining -= len(value)
        return value


def _read_exact(source: ExpandedReader, size: int) -> bytes:
    chunks: list[bytes] = []
    remaining = size
    while remaining:
        chunk = source.read(remaining)
        if not chunk:
            raise RuntimeError("truncated USTAR archive")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def _tar_octal(field: bytes) -> int:
    if len(field) < 2 or field[-1:] != b"\0" or re.fullmatch(rb"[0-7]+", field[:-1]) is None:
        raise RuntimeError("invalid USTAR number")
    return int(field[:-1], 8)


def _tar_device(field: bytes) -> int:
    return 0 if field == b"\0" * len(field) else _tar_octal(field)


def _tar_text(field: bytes, *, allow_full: bool) -> bytes:
    if b"\0" in field:
        value, padding = field.split(b"\0", 1)
        if any(padding):
            raise RuntimeError("noncanonical USTAR text field")
        return value
    if not allow_full:
        raise RuntimeError("noncanonical USTAR text field")
    return field


def _ustar_name(header: bytes, *, is_directory: bool) -> str:
    name = _tar_text(header[:100], allow_full=True)
    prefix = _tar_text(header[345:500], allow_full=True)
    try:
        raw = ((prefix + b"/") if prefix else b"") + name
        decoded = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise RuntimeError("invalid USTAR name") from error
    if decoded.endswith("/") != is_directory:
        raise RuntimeError("noncanonical USTAR member name")
    return _canonical_member_path(decoded)


def _read_archive(
    source: FrozenArchive,
    *,
    extract: Path | None = None,
    expected_rows: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, bytes]]:
    rows: list[dict[str, Any]] = []
    controls: dict[str, bytes] = {}
    seen: set[str] = set()
    member_count = 0
    trailing = 0
    archive_mtime: int | None = None
    with source.stream() as compressed:
        gzip_stream = StrictGzipReader(compressed)
        stream = ExpandedReader(gzip_stream)
        while True:
            header = _read_exact(stream, 512)
            if header == b"\0" * 512:
                if _read_exact(stream, 512) != b"\0" * 512:
                    raise RuntimeError("invalid USTAR end marker")
                expected_trailing = (-stream.expanded) % 10_240
                while chunk := stream.read(512):
                    trailing += len(chunk)
                    if trailing > expected_trailing or len(chunk) != 512 or any(chunk):
                        raise RuntimeError("trailing USTAR payload")
                if trailing != expected_trailing:
                    raise RuntimeError("noncanonical USTAR padding")
                break
            if header[257:265] != b"ustar\x0000":
                raise RuntimeError("only canonical USTAR is accepted")
            if (
                re.fullmatch(rb"[0-7]{6}\0 ", header[148:156]) is None
                or any(header[157:257])
                or any(header[265:329])
                or any(header[500:512])
            ):
                raise RuntimeError("noncanonical USTAR header")
            stored = int(header[148:154], 8)
            checksum = sum(header[:148]) + 8 * ord(" ") + sum(header[156:])
            if stored != checksum:
                raise RuntimeError("invalid USTAR checksum")
            typeflag = header[156:157]
            if typeflag in {b"x", b"g", b"L", b"K", b"S"}:
                raise RuntimeError("PAX/GNU/sparse metadata is forbidden")
            if typeflag not in {b"0", b"5"}:
                raise RuntimeError("unsafe Reachy archive member")
            kind = "directory" if typeflag == b"5" else "regular"
            path = _ustar_name(header, is_directory=kind == "directory")
            mode = _tar_octal(header[100:108])
            uid = _tar_octal(header[108:116])
            gid = _tar_octal(header[116:124])
            size = _tar_octal(header[124:136])
            mtime = _tar_octal(header[136:148])
            devmajor = _tar_device(header[329:337])
            devminor = _tar_device(header[337:345])
            if uid or gid or devmajor or devminor:
                raise RuntimeError("noncanonical USTAR ownership/device fields")
            if archive_mtime is None:
                archive_mtime = mtime
            elif mtime != archive_mtime:
                raise RuntimeError("noncanonical USTAR mtime")
            member_count += 1
            if member_count > MAX_MEMBERS or path in seen:
                raise RuntimeError("Reachy archive inventory mismatch")
            seen.add(path)
            expected_mode = 0o755 if kind == "directory" or path in EXECUTABLE_MEMBERS else 0o644
            if mode != expected_mode or size > MAX_MEMBER_BYTES or (kind == "directory" and size):
                raise RuntimeError("unsafe Reachy archive member")
            member = TarMemberReader(stream, size)
            hasher = hashlib.sha256()
            actual_size = 0
            control_chunks: list[bytes] = []
            output = None
            target = None
            if extract is not None:
                target = extract.joinpath(*PurePosixPath(path).parts)
                if kind == "directory":
                    target.mkdir(mode=expected_mode, parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
                    output = target.open("xb")
            try:
                while chunk := member.read(STREAM_BYTES):
                    actual_size += len(chunk)
                    hasher.update(chunk)
                    if path in CONTROL_MEMBERS:
                        if actual_size > MAX_CONTROL_BYTES:
                            raise RuntimeError("Reachy control member limit")
                        control_chunks.append(chunk)
                    if output is not None:
                        output.write(chunk)
                if member.remaining or actual_size != size:
                    raise RuntimeError("truncated Reachy member")
                if output is not None:
                    output.flush()
                    os.fsync(output.fileno())
            finally:
                if output is not None:
                    output.close()
            if target is not None:
                target.chmod(expected_mode)
            padding = (-size) % 512
            if padding and _read_exact(stream, padding) != b"\0" * padding:
                raise RuntimeError("invalid USTAR member padding")
            if path in CONTROL_MEMBERS:
                controls[path] = b"".join(control_chunks)
            row = {
                "path": path,
                "type": kind,
                "size": actual_size,
                "mode": expected_mode,
                "sha256": hasher.hexdigest() if kind == "regular" else "0" * 64,
            }
            if expected_rows is not None:
                index = len(rows)
                if index >= len(expected_rows) or row != expected_rows[index]:
                    raise RuntimeError("Reachy archive changed between inventory and extract")
            rows.append(row)
    if (
        not member_count
        or archive_mtime != gzip_stream.mtime
        or [item["path"] for item in rows] != sorted(item["path"] for item in rows)
        or not seen >= REQUIRED_MEMBERS
        or set(controls) != CONTROL_MEMBERS
        or "archive-manifest.json" in seen
        or (expected_rows is not None and rows != expected_rows)
    ):
        raise RuntimeError("Reachy archive inventory mismatch")
    source.verify_unchanged()
    return rows, controls


def _load_manifest(path: Path) -> dict[str, Any]:
    named = path.stat(follow_symlinks=False)
    if not stat.S_ISREG(named.st_mode) or named.st_size > MAX_CONTROL_BYTES:
        raise RuntimeError("Reachy archive manifest mismatch")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        opened = os.fstat(fd)
        if (opened.st_dev, opened.st_ino) != (named.st_dev, named.st_ino):
            raise RuntimeError("Reachy archive manifest mismatch")
        chunks: list[bytes] = []
        remaining = opened.st_size
        while remaining:
            chunk = os.read(fd, min(STREAM_BYTES, remaining))
            if not chunk:
                raise RuntimeError("Reachy archive manifest mismatch")
            chunks.append(chunk)
            remaining -= len(chunk)
        if os.read(fd, 1):
            raise RuntimeError("Reachy archive manifest mismatch")
        final = os.fstat(fd)
        renamed = path.stat(follow_symlinks=False)
        if (
            final.st_dev,
            final.st_ino,
            final.st_size,
            final.st_mtime_ns,
            final.st_ctime_ns,
        ) != (
            opened.st_dev,
            opened.st_ino,
            opened.st_size,
            opened.st_mtime_ns,
            opened.st_ctime_ns,
        ) or (renamed.st_dev, renamed.st_ino) != (opened.st_dev, opened.st_ino):
            raise RuntimeError("Reachy archive manifest mismatch")
    finally:
        os.close(fd)
    raw = b"".join(chunks)
    value = _bounded_json(raw, "Reachy archive manifest mismatch")
    if type(value) is not dict or raw != _canonical_json(value):
        raise RuntimeError("Reachy archive manifest mismatch")
    return value


def _validate_app_toml(raw: bytes) -> None:
    try:
        value = tomllib.loads(raw.decode("utf-8", errors="strict"))
    except (UnicodeError, tomllib.TOMLDecodeError, RecursionError) as error:
        raise RuntimeError("Reachy app manifest mismatch") from error
    expected_app = {
        "id": "com.tuntun.edge",
        "version": "0.1.0-beta.1",
        "entrypoint": "entrypoint.sh",
        "managed_by": "reachy-mini-app-assistant",
    }
    if (
        type(value) is not dict
        or set(value) != {"app", "runtime", "compatibility"}
        or type(value["app"]) is not dict
        or value["app"] != expected_app
        or type(value["runtime"]) is not dict
        or value["runtime"]
        != {"python_source": "compatibility.json", "telemetry": False, "network_downloads": False}
        or type(value["compatibility"]) is not dict
        or value["compatibility"]
        != {
            "sdk_pin_source": "uv.lock",
            "daemon_pin_source": "var/hardware/reachy-capabilities.json",
            "require_exact_match": True,
        }
    ):
        raise RuntimeError("Reachy app manifest mismatch")


def _validate_compatibility(raw: bytes, controls: dict[str, bytes]) -> None:
    value = _bounded_json(raw, "Reachy compatibility manifest mismatch")
    required = {
        "schema_version",
        "sdk",
        "daemon",
        "python_executable",
        "python_version",
        "python_abi",
        "selected_wheel_tag",
        "target_tag_set_sha256",
        "runtime_inventory_sha256",
        "uv_lock_sha256",
        "wheelhouse_manifest_sha256",
        "exact_match",
    }
    version_pattern = r"[0-9A-Za-z][0-9A-Za-z.+_-]{0,63}"
    if (
        type(value) is not dict
        or set(value) != required
        or value["schema_version"] != "tuntun.reachy-compatibility.v1"
        or type(value["sdk"]) is not str
        or re.fullmatch(version_pattern, value["sdk"]) is None
        or type(value["daemon"]) is not str
        or re.fullmatch(version_pattern, value["daemon"]) is None
        or value["python_executable"] != "/venvs/apps_venv/bin/python3"
        or (value["python_version"], value["python_abi"])
        not in {("3.11", "cp311"), ("3.12", "cp312")}
        or value["selected_wheel_tag"] != "py3-none-any"
        or re.fullmatch(r"[0-9a-f]{64}", value["target_tag_set_sha256"]) is None
        or re.fullmatch(r"[0-9a-f]{64}", value["runtime_inventory_sha256"]) is None
        or value["exact_match"] is not True
        or value["uv_lock_sha256"] != hashlib.sha256(controls["locks/uv.lock"]).hexdigest()
        or value["wheelhouse_manifest_sha256"]
        != hashlib.sha256(controls["wheelhouse/manifest.json"]).hexdigest()
    ):
        raise RuntimeError("Reachy compatibility manifest mismatch")
    if raw != _canonical_json(value):
        raise RuntimeError("Reachy compatibility manifest mismatch")


def _manifest_for(expected_sha256: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "schema_version": "tuntun.reachy-archive-manifest.v1",
        "archive_sha256": expected_sha256,
        "members": rows,
    }


def verify(
    archive: Path,
    *,
    expected_sha256: str,
    manifest_path: Path | None,
    extract: Path | None,
) -> Path:
    if re.fullmatch(r"[0-9a-f]{64}", expected_sha256) is None:
        raise RuntimeError("archive digest mismatch")
    with FrozenArchive(archive) as source:
        actual_sha256 = source.digest()
        if actual_sha256 != expected_sha256:
            raise RuntimeError("archive digest mismatch")
        rows, controls = _read_archive(source)
        _validate_app_toml(controls["app.toml"])
        _validate_compatibility(controls["compatibility.json"], controls)
        manifest = _manifest_for(expected_sha256, rows)
        output = manifest_path or Path(str(archive) + ".manifest.json")
        if manifest_path is not None:
            if _load_manifest(output) != manifest:
                raise RuntimeError("archive manifest mismatch")
        else:
            _exclusive_write(output, _canonical_json(manifest))
        if extract is not None:
            if extract.exists() or extract.is_symlink():
                raise RuntimeError("extract destination exists")
            extract.mkdir(mode=0o700)
            try:
                _read_archive(source, extract=extract, expected_rows=rows)
            except BaseException:
                shutil.rmtree(extract, ignore_errors=True)
                raise
        source.verify_unchanged()
        return output


def _exclusive_write(path: Path, data: bytes) -> None:
    directory = os.open(
        path.parent,
        os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0),
    )
    try:
        fd = os.open(
            path.name,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
            0o644,
            dir_fd=directory,
        )
        try:
            view = memoryview(data)
            while view:
                written = os.write(fd, view)
                view = view[written:]
            os.fchmod(fd, 0o644)
            os.fsync(fd)
        finally:
            os.close(fd)
        os.fsync(directory)
    except OSError as error:
        raise RuntimeError("manifest output exists or is unsafe") from error
    finally:
        os.close(directory)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--extract", type=Path)
    args = parser.parse_args()
    verify(
        args.archive,
        expected_sha256=args.expected_sha256,
        manifest_path=args.manifest,
        extract=args.extract,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
