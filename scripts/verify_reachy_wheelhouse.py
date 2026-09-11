from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import zipfile
from pathlib import Path
from typing import Any

PROJECT_WHEELS = {"tuntun_contracts", "tuntun_edge"}
MAX_MANIFEST_BYTES = 65_536


def _canonical(value: dict[str, Any]) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _sha256(path: Path) -> str:
    named = path.stat(follow_symlinks=False)
    if not stat.S_ISREG(named.st_mode):
        raise RuntimeError("wheelhouse input is not regular")
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _wheel_distribution_and_tag(path: Path) -> tuple[str, str, int]:
    with zipfile.ZipFile(path) as archive:
        wheel_files = [name for name in archive.namelist() if name.endswith(".dist-info/WHEEL")]
        if len(wheel_files) != 1:
            raise RuntimeError("wheelhouse wheel metadata")
        dist_info = wheel_files[0].split("/", 1)[0].removesuffix(".dist-info")
        distribution = dist_info.rsplit("-", 1)[0]
        metadata = archive.read(wheel_files[0]).decode("utf-8", errors="strict")
    root_is_purelib = None
    tags: list[str] = []
    for line in metadata.splitlines():
        if line.startswith("Root-Is-Purelib: "):
            root_is_purelib = line.split(": ", 1)[1].strip()
        if line.startswith("Tag: "):
            tags.append(line.split(": ", 1)[1].strip())
    if root_is_purelib != "true" or tags != ["py3-none-any"]:
        raise RuntimeError("wheelhouse wheel tag")
    size = path.stat(follow_symlinks=False).st_size
    return distribution, tags[0], size


def _manifest(root: Path, *, platform: str, abi: str) -> dict[str, Any]:
    wheels = sorted((root / "wheelhouse").glob("*.whl"), key=lambda item: item.name)
    if len(wheels) != 2:
        raise RuntimeError("wheelhouse requires two project wheels")
    rows: list[dict[str, Any]] = []
    observed: set[str] = set()
    for wheel in wheels:
        distribution, tag, size = _wheel_distribution_and_tag(wheel)
        if distribution not in PROJECT_WHEELS or distribution in observed:
            raise RuntimeError("wheelhouse project set")
        observed.add(distribution)
        rows.append(
            {
                "distribution": distribution,
                "name": wheel.name,
                "sha256": _sha256(wheel),
                "size": size,
                "tag": tag,
            }
        )
    if observed != PROJECT_WHEELS:
        raise RuntimeError("wheelhouse project set")
    return {
        "schema_version": "tuntun.reachy-wheelhouse.v1",
        "platform": platform,
        "abi": abi,
        "uv_lock_sha256": _sha256(root / "locks" / "uv.lock"),
        "wheels": rows,
    }


def _exclusive_write(path: Path, data: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o644)
    try:
        os.write(fd, data)
        os.fsync(fd)
    finally:
        os.close(fd)
    directory = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def write_manifest(root: Path, *, platform: str = "reachy-mini", abi: str = "cp312") -> Path:
    path = root / "wheelhouse" / "manifest.json"
    _exclusive_write(path, _canonical(_manifest(root, platform=platform, abi=abi)))
    return path


def verify_manifest(
    root: Path, *, platform: str = "reachy-mini", abi: str = "cp312"
) -> dict[str, Any]:
    path = root / "wheelhouse" / "manifest.json"
    raw = path.read_bytes()
    if not 1 <= len(raw) <= MAX_MANIFEST_BYTES:
        raise RuntimeError("wheelhouse manifest limit")
    observed = json.loads(raw.decode("utf-8"), object_pairs_hook=_no_duplicates)
    expected = _manifest(root, platform=platform, abi=abi)
    if raw != _canonical(observed) or observed != expected:
        raise RuntimeError("wheelhouse manifest mismatch")
    return expected


def _no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise RuntimeError("wheelhouse manifest duplicate key")
        result[key] = value
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--verify", action="store_true")
    parser.add_argument("root", type=Path)
    parser.add_argument("--platform", default="reachy-mini")
    parser.add_argument("--abi", default="cp312")
    args = parser.parse_args()
    if args.write:
        write_manifest(args.root, platform=args.platform, abi=args.abi)
    else:
        verify_manifest(args.root, platform=args.platform, abi=args.abi)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
