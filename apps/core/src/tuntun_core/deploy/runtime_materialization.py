from __future__ import annotations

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
) -> MaterializedRuntime:
    created_parent = False
    try:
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
                destination.write_bytes(raw)
                destination.chmod(spec.mode)
        if seen != set(expected):
            raise RuntimeError("trusted runtime unavailable")
        for item in sorted(
            (item for item in manifest.files if item.kind == "directory"),
            key=lambda item: item.path.count("/"),
            reverse=True,
        ):
            (root / item.path).chmod(item.mode)
        for item in manifest.files:
            path = root / item.path
            metadata = os.stat(path, follow_symlinks=False)
            if item.kind == "directory":
                if not stat.S_ISDIR(metadata.st_mode):
                    raise RuntimeError("trusted runtime unavailable")
            elif (
                not stat.S_ISREG(metadata.st_mode)
                or metadata.st_size != item.size
                or sha256_file(path) != item.sha256
            ):
                raise RuntimeError("trusted runtime unavailable")
            if stat.S_IMODE(metadata.st_mode) != item.mode:
                raise RuntimeError("trusted runtime unavailable")
        manifest_copy = root / "preflight-runtime-manifest.json"
        manifest_copy.write_bytes(manifest_raw)
        manifest_copy.chmod(0o444)
        root.chmod(0o555)
        destination_parent.chmod(0o555)
        return MaterializedRuntime(root=root, manifest=manifest_copy, manifest_model=manifest)
    except BaseException as error:
        if created_parent:
            shutil.rmtree(destination_parent, ignore_errors=True)
        if isinstance(error, RuntimeError) and str(error) == "trusted runtime unavailable":
            raise
        raise RuntimeError("trusted runtime unavailable") from None


__all__ = ("MaterializedRuntime", "materialize_verified_runtime", "sha256_file")
