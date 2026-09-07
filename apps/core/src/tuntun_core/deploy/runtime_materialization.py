from __future__ import annotations

import contextlib
import hashlib
import os
import shutil
import stat
import tarfile
from dataclasses import dataclass
from pathlib import Path

from tuntun_contracts.base import parse_contract_json
from tuntun_contracts.preflight_runtime import PreflightRuntimeManifestV1

MAX_RUNTIME_TAR_BYTES = 512 * 1024 * 1024
MAX_RUNTIME_MANIFEST_BYTES = 512 * 1024
MAX_RUNTIME_MANIFEST_CONTAINERS = 8_192
MAX_RUNTIME_MANIFEST_STRUCTURE_TOKENS = 32_768


@dataclass(frozen=True, slots=True)
class MaterializedRuntime:
    root: Path
    manifest: Path
    manifest_model: PreflightRuntimeManifestV1


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sha256_fd(fd: int) -> str:
    digest = hashlib.sha256()
    try:
        offset = os.lseek(fd, 0, os.SEEK_CUR)
    except OSError:
        raise RuntimeError("trusted runtime unavailable") from None
    try:
        os.lseek(fd, 0, os.SEEK_SET)
        while True:
            chunk = os.read(fd, 1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    except OSError:
        raise RuntimeError("trusted runtime unavailable") from None
    finally:
        with contextlib.suppress(OSError):
            os.lseek(fd, offset, os.SEEK_SET)
    return digest.hexdigest()


def _fsync_directory(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _write_regular_file(path: Path, raw: bytes, mode: int) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags, mode)
    try:
        view = memoryview(raw)
        written = 0
        while written < len(raw):
            written += os.write(fd, view[written:])
        os.fchmod(fd, mode)
        os.fsync(fd)
    finally:
        os.close(fd)


def _chown_if_privileged(path: Path, *, enabled: bool) -> None:
    if enabled:
        os.chown(path, 0, 0, follow_symlinks=False)


def _verify_materialized_entry(
    root: Path,
    relative: str,
    *,
    kind: str,
    mode: int,
    size: int,
    digest: str,
    require_root_owned: bool,
) -> None:
    path = root / relative
    flags = os.O_RDONLY | os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(path, flags)
    except OSError:
        raise RuntimeError("trusted runtime unavailable") from None
    try:
        metadata = os.fstat(fd)
        named = os.stat(path, follow_symlinks=False)
        if (metadata.st_dev, metadata.st_ino) != (named.st_dev, named.st_ino):
            raise RuntimeError("trusted runtime unavailable")
        if require_root_owned and metadata.st_uid != 0:
            raise RuntimeError("trusted runtime unavailable")
        if stat.S_IMODE(metadata.st_mode) != mode or metadata.st_mode & 0o222:
            raise RuntimeError("trusted runtime unavailable")
        if kind == "directory":
            if not stat.S_ISDIR(metadata.st_mode) or size != 0 or digest != "0" * 64:
                raise RuntimeError("trusted runtime unavailable")
            os.fsync(fd)
            return
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_size != size:
            raise RuntimeError("trusted runtime unavailable")
        if _sha256_fd(fd) != digest:
            raise RuntimeError("trusted runtime unavailable")
    finally:
        os.close(fd)


def _safe_destination(root: Path, relative: str) -> Path:
    destination = root / relative
    resolved_root = root.resolve()
    parent = destination.parent
    parent.mkdir(parents=True, exist_ok=True)
    if not parent.resolve().is_relative_to(resolved_root):
        raise RuntimeError("trusted runtime unavailable")
    return destination


def materialize_verified_runtime(
    runtime_tar: Path,
    runtime_manifest: Path,
    *,
    destination_parent: Path,
    _allow_unprivileged_for_tests: bool = False,
) -> MaterializedRuntime:
    created_parent = False
    try:
        require_root_owned = not _allow_unprivileged_for_tests
        if require_root_owned and os.geteuid() != 0:
            raise RuntimeError("trusted runtime unavailable")
        try:
            if runtime_tar.stat().st_size > MAX_RUNTIME_TAR_BYTES:
                raise RuntimeError("trusted runtime unavailable")
        except OSError:
            raise RuntimeError("trusted runtime unavailable") from None
        manifest_raw = runtime_manifest.read_bytes()
        manifest = parse_contract_json(
            PreflightRuntimeManifestV1,
            manifest_raw,
            max_bytes=MAX_RUNTIME_MANIFEST_BYTES,
            max_containers=MAX_RUNTIME_MANIFEST_CONTAINERS,
            max_structure_tokens=MAX_RUNTIME_MANIFEST_STRUCTURE_TOKENS,
            require_canonical=True,
        )
        if sha256_file(runtime_tar) != manifest.preflight_runtime_tar_sha256:
            raise RuntimeError("trusted runtime unavailable")
        destination_parent.mkdir(mode=0o700, parents=True, exist_ok=False)
        created_parent = True
        root = destination_parent / manifest.runtime_id
        root.mkdir(mode=0o755)
        expected = {item.path: item for item in manifest.files}
        seen: set[str] = set()
        with tarfile.open(runtime_tar, mode="r:") as archive:
            for member in archive:
                if member.name not in expected or member.name in seen:
                    raise RuntimeError("trusted runtime unavailable")
                seen.add(member.name)
                spec = expected[member.name]
                if stat.S_IMODE(member.mode) != spec.mode:
                    raise RuntimeError("trusted runtime unavailable")
                destination = _safe_destination(root, member.name)
                if spec.kind == "directory":
                    if not member.isdir() or member.size != 0:
                        raise RuntimeError("trusted runtime unavailable")
                    destination.mkdir(exist_ok=True)
                    continue
                if not member.isfile() or member.size != spec.size:
                    raise RuntimeError("trusted runtime unavailable")
                source = archive.extractfile(member)
                if source is None:
                    raise RuntimeError("trusted runtime unavailable")
                raw = source.read(spec.size + 1)
                if len(raw) != spec.size:
                    raise RuntimeError("trusted runtime unavailable")
                if hashlib.sha256(raw).hexdigest() != spec.sha256:
                    raise RuntimeError("trusted runtime unavailable")
                _write_regular_file(destination, raw, spec.mode)
                _chown_if_privileged(destination, enabled=require_root_owned)
        if seen != set(expected):
            raise RuntimeError("trusted runtime unavailable")
        for item in sorted(
            (item for item in manifest.files if item.kind == "directory"),
            key=lambda item: item.path.count("/"),
            reverse=True,
        ):
            directory = root / item.path
            _chown_if_privileged(directory, enabled=require_root_owned)
            directory.chmod(item.mode)
            _fsync_directory(directory)
        for item in manifest.files:
            _verify_materialized_entry(
                root,
                item.path,
                kind=item.kind,
                mode=item.mode,
                size=item.size,
                digest=item.sha256,
                require_root_owned=require_root_owned,
            )
        manifest_copy = root / "preflight-runtime-manifest.json"
        _write_regular_file(manifest_copy, manifest_raw, 0o444)
        _chown_if_privileged(manifest_copy, enabled=require_root_owned)
        _verify_materialized_entry(
            root,
            "preflight-runtime-manifest.json",
            kind="regular",
            mode=0o444,
            size=len(manifest_raw),
            digest=hashlib.sha256(manifest_raw).hexdigest(),
            require_root_owned=require_root_owned,
        )
        _chown_if_privileged(root, enabled=require_root_owned)
        root.chmod(0o555)
        _verify_materialized_entry(
            destination_parent,
            manifest.runtime_id,
            kind="directory",
            mode=0o555,
            size=0,
            digest="0" * 64,
            require_root_owned=require_root_owned,
        )
        _chown_if_privileged(destination_parent, enabled=require_root_owned)
        destination_parent.chmod(0o555)
        _fsync_directory(destination_parent)
        return MaterializedRuntime(root=root, manifest=manifest_copy, manifest_model=manifest)
    except BaseException as error:
        if created_parent:
            shutil.rmtree(destination_parent, ignore_errors=True)
        if isinstance(error, RuntimeError) and str(error) == "trusted runtime unavailable":
            raise
        raise RuntimeError("trusted runtime unavailable") from None


__all__ = ("MaterializedRuntime", "materialize_verified_runtime", "sha256_file")
