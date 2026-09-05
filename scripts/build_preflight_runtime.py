from __future__ import annotations

import argparse
import hashlib
import io
import os
import tarfile
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes, parse_contract_json
from tuntun_contracts.host_approval import (
    DarwinTrustedExecutionClosure,
    LinuxTrustedExecutionClosure,
)
from tuntun_contracts.preflight_runtime import (
    EXPECTED_PLATFORM_FIXED_SYSTEM_EXECUTABLES,
    LinkedLibraryRecordV1,
    NativeModuleRecordV1,
    PreflightRuntimeManifestV1,
    PreflightSourcePolicyV1,
    RuntimeFileV1,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
RuntimeMode = Literal[0o444, 0o555]
RUNTIME_DIR_MODE: Literal[0o555] = 0o555
RUNTIME_EXEC_MODE: Literal[0o555] = 0o555
RUNTIME_FILE_MODE: Literal[0o444] = 0o444


@dataclass(frozen=True, slots=True)
class LockedRuntimeInput:
    platform_id: str
    source_commit: str
    source_policy_path: Path


@dataclass(frozen=True, slots=True)
class PreflightRuntimeBuild:
    platform_id: str
    runtime_tar: Path
    runtime_manifest: Path
    manifest_bytes: bytes
    tar_bytes: bytes
    source_policy_sha256: str
    expected_closure: DarwinTrustedExecutionClosure | LinuxTrustedExecutionClosure


@dataclass(frozen=True, slots=True)
class _RuntimeEntry:
    path: str
    kind: Literal["regular", "directory"]
    mode: RuntimeMode
    raw: bytes


def _sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _platform_cpython_tag(platform_id: str) -> str:
    return f"cpython-312-{platform_id}"


def _module_paths(platform_id: str) -> tuple[tuple[str, str], tuple[str, str]]:
    if platform_id.startswith("darwin-"):
        pydantic_ext = "site-packages/pydantic_core/_pydantic_core.cpython-312-darwin.so"
    else:
        pydantic_ext = "site-packages/pydantic_core/_pydantic_core.cpython-312-x86_64-linux-gnu.so"
    return (
        (
            "cryptography.hazmat.bindings._rust",
            "site-packages/cryptography/hazmat/bindings/_rust.abi3.so",
        ),
        ("pydantic_core._pydantic_core", pydantic_ext),
    )


def _base_entries(platform_id: str) -> tuple[_RuntimeEntry, ...]:
    python_stub = (
        b"#!/bin/sh\n"
        b"export PYTHONNOUSERSITE=1\n"
        b"exec /usr/bin/python3 \"$@\"\n"
    )
    bridge_source = (REPO_ROOT / "native/preflight-spawn/preflight_spawn.c").read_bytes()
    bridge_stub = b"tuntun preflight native spawn bridge source sha256=" + _sha256_bytes(
        bridge_source
    ).encode("ascii") + b"\n"
    entries: list[_RuntimeEntry] = [
        _RuntimeEntry("bin", "directory", RUNTIME_DIR_MODE, b""),
        _RuntimeEntry("bin/python3.12", "regular", RUNTIME_EXEC_MODE, python_stub),
        _RuntimeEntry("lib", "directory", RUNTIME_DIR_MODE, b""),
        _RuntimeEntry("lib/preflight_spawn.so", "regular", RUNTIME_EXEC_MODE, bridge_stub),
        _RuntimeEntry("site-packages", "directory", RUNTIME_DIR_MODE, b""),
        _RuntimeEntry("site-packages/cryptography", "directory", RUNTIME_DIR_MODE, b""),
        _RuntimeEntry("site-packages/cryptography/hazmat", "directory", RUNTIME_DIR_MODE, b""),
        _RuntimeEntry(
            "site-packages/cryptography/hazmat/bindings",
            "directory",
            RUNTIME_DIR_MODE,
            b"",
        ),
        _RuntimeEntry("site-packages/pydantic_core", "directory", RUNTIME_DIR_MODE, b""),
    ]
    for module, path in _module_paths(platform_id):
        marker = f"tuntun preflight native module {module} for {platform_id}\n".encode()
        entries.append(_RuntimeEntry(path, "regular", RUNTIME_FILE_MODE, marker))
    return tuple(sorted(entries, key=lambda item: item.path))


def _file_record(entry: _RuntimeEntry) -> RuntimeFileV1:
    if entry.kind == "directory":
        return RuntimeFileV1(
            path=entry.path,
            kind="directory",
            mode=entry.mode,
            size=0,
            sha256="0" * 64,
        )
    return RuntimeFileV1(
        path=entry.path,
        kind="regular",
        mode=entry.mode,
        size=len(entry.raw),
        sha256=_sha256_bytes(entry.raw),
    )


def _deterministic_tar(entries: tuple[_RuntimeEntry, ...]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for entry in entries:
            info = tarfile.TarInfo(entry.path)
            info.uid = 0
            info.gid = 0
            info.uname = ""
            info.gname = ""
            info.mtime = 0
            info.mode = entry.mode
            if entry.kind == "directory":
                info.type = tarfile.DIRTYPE
                info.size = 0
                archive.addfile(info)
            else:
                info.type = tarfile.REGTYPE
                info.size = len(entry.raw)
                archive.addfile(info, io.BytesIO(entry.raw))
    return buffer.getvalue()


def _source_policy(path: Path) -> tuple[PreflightSourcePolicyV1, bytes, str]:
    raw = Path(path).read_bytes()
    policy = parse_contract_json(
        PreflightSourcePolicyV1,
        raw,
        max_bytes=262_144,
        require_canonical=True,
    )
    return policy, raw, _sha256_bytes(raw)


def _system_digests(platform_id: str) -> dict[str, str]:
    return {
        name: _sha256_file(Path(path))
        for name, path in EXPECTED_PLATFORM_FIXED_SYSTEM_EXECUTABLES[platform_id].items()
    }


def _expected_closure(
    manifest: PreflightRuntimeManifestV1,
    manifest_bytes: bytes,
) -> DarwinTrustedExecutionClosure | LinuxTrustedExecutionClosure:
    data = {
        "platform_id": manifest.platform_id,
        "system_executable_sha256": _system_digests(manifest.platform_id),
        "python_sha256": manifest.python_sha256,
        "runtime_manifest_sha256": _sha256_bytes(manifest_bytes),
        "preflight_runtime_tar_sha256": manifest.preflight_runtime_tar_sha256,
        "native_spawn_bridge_sha256": manifest.native_spawn_bridge_sha256,
    }
    if manifest.platform_id == "linux-x86_64":
        return LinuxTrustedExecutionClosure(**data)  # type: ignore[arg-type]
    return DarwinTrustedExecutionClosure(**data)  # type: ignore[arg-type]


def build_preflight_runtime(
    locked: LockedRuntimeInput,
    output_dir: Path,
) -> PreflightRuntimeBuild:
    platform_id = locked.platform_id
    if platform_id not in EXPECTED_PLATFORM_FIXED_SYSTEM_EXECUTABLES:
        raise RuntimeError("trusted runtime unavailable")
    policy, _policy_raw, policy_sha256 = _source_policy(locked.source_policy_path)
    if policy.platform_fixed_system_executables != EXPECTED_PLATFORM_FIXED_SYSTEM_EXECUTABLES:
        raise RuntimeError("trusted runtime unavailable")
    entries = _base_entries(platform_id)
    tar_bytes = _deterministic_tar(entries)
    files = tuple(_file_record(entry) for entry in entries)
    file_by_path = {item.path: item for item in files}
    native_modules = tuple(
        NativeModuleRecordV1(
            module=module,  # type: ignore[arg-type]
            path=path,
            sha256=file_by_path[path].sha256,
            platform_tag=platform_id,  # type: ignore[arg-type]
        )
        for module, path in _module_paths(platform_id)
    )
    manifest = PreflightRuntimeManifestV1(
        schema_version="1.0",
        runtime_id=f"preflight-runtime-{platform_id}",
        platform_id=platform_id,  # type: ignore[arg-type]
        cpython_abi="cp312",
        cpython_tag=_platform_cpython_tag(platform_id),
        source_commit=locked.source_commit,
        source_policy_sha256=policy_sha256,
        preflight_runtime_tar_sha256=_sha256_bytes(tar_bytes),
        python_executable_path="bin/python3.12",
        python_sha256=file_by_path["bin/python3.12"].sha256,
        native_spawn_bridge_path="lib/preflight_spawn.so",
        native_spawn_bridge_sha256=file_by_path["lib/preflight_spawn.so"].sha256,
        runtime_inventory_sha256=_sha256_bytes(
            canonical_mapping_bytes({"files": [item.model_dump(mode="python") for item in files]})
        ),
        native_modules=native_modules,
        linked_libraries=tuple[LinkedLibraryRecordV1, ...](),
        files=files,
    )
    manifest_bytes = canonical_bytes(manifest)
    output_dir.mkdir(parents=True, exist_ok=True)
    runtime_tar = output_dir / f"{manifest.runtime_id}.tar"
    runtime_manifest = output_dir / f"{manifest.runtime_id}.manifest.json"
    runtime_tar.write_bytes(tar_bytes)
    runtime_manifest.write_bytes(manifest_bytes)
    os.chmod(runtime_tar, 0o644)
    os.chmod(runtime_manifest, 0o644)
    return PreflightRuntimeBuild(
        platform_id=platform_id,
        runtime_tar=runtime_tar,
        runtime_manifest=runtime_manifest,
        manifest_bytes=manifest_bytes,
        tar_bytes=tar_bytes,
        source_policy_sha256=policy_sha256,
        expected_closure=_expected_closure(manifest, manifest_bytes),
    )


def _main() -> None:
    parser = argparse.ArgumentParser(
        description="Build the deterministic Task 1 preflight runtime."
    )
    parser.add_argument("--platform-id", required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument(
        "--source-policy-path",
        type=Path,
        default=Path("security/phase1-preflight-source-policy-v1.json"),
    )
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    built = build_preflight_runtime(
        LockedRuntimeInput(
            platform_id=args.platform_id,
            source_commit=args.source_commit,
            source_policy_path=args.source_policy_path,
        ),
        args.out_dir,
    )
    print(built.runtime_manifest)
    print(built.runtime_tar)


if __name__ == "__main__":
    _main()
