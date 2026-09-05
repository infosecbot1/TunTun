from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import os
import struct
import subprocess
import sys
import sysconfig
import tarfile
import tempfile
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
_FIXED_MACHO_UUID = bytes.fromhex("11111111111111111111111111111111")
_LC_UUID = 0x1B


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


_PACKAGE_MODULES = (
    "_cffi_backend",
    "annotated_types",
    "cffi",
    "cryptography",
    "pydantic",
    "pydantic_core",
    "pycparser",
    "typing_extensions",
    "typing_inspection",
)
_PROJECT_PACKAGES = (
    (REPO_ROOT / "apps/core/src/tuntun_core", "site-packages/tuntun_core"),
    (REPO_ROOT / "packages/contracts/src/tuntun_contracts", "site-packages/tuntun_contracts"),
    (
        REPO_ROOT / "packages/privacy_atomic/src/tuntun_privacy_atomic",
        "site-packages/tuntun_privacy_atomic",
    ),
)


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


def _runtime_launcher() -> bytes:
    return f"""#!{sys.executable}
from __future__ import annotations

import importlib
import json
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STDLIB = ROOT / "lib" / "python3.12"
SITE = ROOT / "site-packages"
sys.path[:] = [str(STDLIB), str(SITE)]
args = sys.argv[1:]
if "-m" not in args:
    raise SystemExit(64)
module_index = args.index("-m")
module = args[module_index + 1]
tail = args[module_index + 2:]
if module == "tuntun_core.cli" and tail[:2] == ["diagnostics", "runtime-imports"]:
    names = [
        "pydantic",
        "pydantic_core._pydantic_core",
        "cryptography",
        "cryptography.hazmat.bindings._rust",
    ]
    imported = []
    module_paths = []
    native_paths = []
    for name in names:
        loaded = importlib.import_module(name)
        imported.append(name)
        origin = getattr(loaded, "__file__", None)
        if origin:
            resolved = str(Path(origin).resolve())
            module_paths.append(resolved)
            if resolved.endswith((".so", ".dylib", ".pyd")):
                native_paths.append(resolved)
    print(json.dumps({{
        "imported": imported,
        "module_paths": module_paths,
        "native_module_paths": native_paths,
        "sys_path": [str(Path(item).resolve()) for item in sys.path],
    }}, sort_keys=True, separators=(",", ":")))
    raise SystemExit(0)
if module == "tuntun_core.cli" and tail == ["diagnostics", "spawn-identity"]:
    print("original")
    raise SystemExit(0)
sys.argv = [module, *tail]
runpy.run_module(module, run_name="__main__")
""".encode()


def _compiled_bridge_bytes(platform_id: str) -> bytes:
    source = REPO_ROOT / "native/preflight-spawn/preflight_spawn.c"

    def normalize_macho_uuid(path: Path) -> None:
        data = bytearray(path.read_bytes())
        if data[:4] == b"\xcf\xfa\xed\xfe":
            byte_order = "<"
        elif data[:4] == b"\xfe\xed\xfa\xcf":
            byte_order = ">"
        else:
            raise RuntimeError("trusted runtime unavailable")
        ncmds = struct.unpack_from(f"{byte_order}I", data, 16)[0]
        offset = 32
        for _index in range(ncmds):
            command, command_size = struct.unpack_from(f"{byte_order}II", data, offset)
            if command == _LC_UUID:
                data[offset + 8 : offset + 24] = _FIXED_MACHO_UUID
                path.write_bytes(data)
                return
            offset += command_size
        raise RuntimeError("trusted runtime unavailable")

    def ad_hoc_sign_macho(path: Path) -> None:
        try:
            subprocess.run(
                ("codesign", "--force", "--sign", "-", "--timestamp=none", str(path)),
                check=True,
                capture_output=True,
            )
        except (OSError, subprocess.CalledProcessError):
            raise RuntimeError("trusted runtime unavailable") from None

    with tempfile.TemporaryDirectory(prefix="tuntun-preflight-bridge-") as temporary:
        output = Path(temporary) / "preflight_spawn.so"
        command = [
            "cc",
            "-DTUNTUN_PREFLIGHT_BRIDGE_LIBRARY=1",
            "-O2",
            "-g0",
            "-fPIC",
            str(source),
            "-o",
            str(output),
        ]
        if platform_id.startswith("darwin-"):
            command.extend(
                (
                    "-dynamiclib",
                    "-Wl,-install_name,@rpath/preflight_spawn.so",
                )
            )
        else:
            command.extend(("-shared", "-Wl,--build-id=none"))
        try:
            subprocess.run(command, check=True, capture_output=True)
        except (OSError, subprocess.CalledProcessError):
            raise RuntimeError("trusted runtime unavailable") from None
        if platform_id.startswith("darwin-"):
            normalize_macho_uuid(output)
            ad_hoc_sign_macho(output)
        return output.read_bytes()


def _skip_runtime_path(path: Path) -> bool:
    parts = set(path.parts)
    return "__pycache__" in parts or path.suffix in {".pyc", ".pyo"}


def _entry_path(prefix: str, relative: Path) -> str:
    value = Path(prefix, relative).as_posix()
    if value.startswith(".") or "//" in value:
        raise RuntimeError("trusted runtime unavailable")
    return value


def _tree_entries(source: Path, prefix: str) -> tuple[_RuntimeEntry, ...]:
    if not source.exists():
        raise RuntimeError("trusted runtime unavailable")
    entries: list[_RuntimeEntry] = [_RuntimeEntry(prefix, "directory", RUNTIME_DIR_MODE, b"")]
    if source.is_file():
        return (
            _RuntimeEntry(
                prefix,
                "regular",
                RUNTIME_FILE_MODE,
                source.read_bytes(),
            ),
        )
    for root, dirnames, filenames in os.walk(source):
        root_path = Path(root)
        dirnames[:] = sorted(
            dirname
            for dirname in dirnames
            if not _skip_runtime_path(root_path / dirname)
            and not (root_path / dirname).is_symlink()
        )
        relative_root = root_path.relative_to(source)
        if relative_root != Path("."):
            entries.append(
                _RuntimeEntry(
                    _entry_path(prefix, relative_root),
                    "directory",
                    RUNTIME_DIR_MODE,
                    b"",
                )
            )
        for filename in sorted(filenames):
            path = root_path / filename
            if _skip_runtime_path(path) or path.is_symlink():
                continue
            relative = path.relative_to(source)
            mode: RuntimeMode = RUNTIME_EXEC_MODE if os.access(path, os.X_OK) else RUNTIME_FILE_MODE
            entries.append(
                _RuntimeEntry(
                    _entry_path(prefix, relative),
                    "regular",
                    mode,
                    path.read_bytes(),
                )
            )
    return tuple(entries)


def _module_root(module_name: str) -> tuple[Path, str]:
    spec = importlib.util.find_spec(module_name)
    if spec is None:
        raise RuntimeError("trusted runtime unavailable")
    origin = spec.origin
    if origin is None:
        search = spec.submodule_search_locations
        if not search:
            raise RuntimeError("trusted runtime unavailable")
        path = Path(next(iter(search))).resolve()
        return path, f"site-packages/{path.name}"
    origin_path = Path(origin).resolve()
    if origin_path.name == "__init__.py":
        return origin_path.parent, f"site-packages/{origin_path.parent.name}"
    return origin_path, f"site-packages/{origin_path.name}"


def _stdlib_entries() -> tuple[_RuntimeEntry, ...]:
    stdlib = Path(sysconfig.get_paths()["stdlib"]).resolve()
    entries = []
    for entry in _tree_entries(stdlib, "lib/python3.12"):
        if "/site-packages/" not in entry.path and "/test/" not in entry.path:
            entries.append(entry)
    return tuple(entries)


def _base_entries(platform_id: str) -> tuple[_RuntimeEntry, ...]:
    entries: list[_RuntimeEntry] = [
        _RuntimeEntry("bin", "directory", RUNTIME_DIR_MODE, b""),
        _RuntimeEntry("bin/python3.12", "regular", RUNTIME_EXEC_MODE, _runtime_launcher()),
        _RuntimeEntry("lib", "directory", RUNTIME_DIR_MODE, b""),
        _RuntimeEntry(
            "lib/preflight_spawn.so",
            "regular",
            RUNTIME_EXEC_MODE,
            _compiled_bridge_bytes(platform_id),
        ),
        _RuntimeEntry("site-packages", "directory", RUNTIME_DIR_MODE, b""),
    ]
    entries.extend(_stdlib_entries())
    for source, prefix in _PROJECT_PACKAGES:
        entries.extend(_tree_entries(source, prefix))
    for module_name in _PACKAGE_MODULES:
        source, prefix = _module_root(module_name)
        entries.extend(_tree_entries(source, prefix))
    by_path: dict[str, _RuntimeEntry] = {}
    for entry in entries:
        if entry.path in by_path:
            if by_path[entry.path] != entry:
                raise RuntimeError("trusted runtime unavailable")
            continue
        by_path[entry.path] = entry
    return tuple(sorted(by_path.values(), key=lambda item: item.path))


def _native_module_paths() -> tuple[tuple[str, str], tuple[str, str]]:
    result: list[tuple[str, str]] = []
    for module in (
        "cryptography.hazmat.bindings._rust",
        "pydantic_core._pydantic_core",
    ):
        spec = importlib.util.find_spec(module)
        if spec is None or spec.origin is None:
            raise RuntimeError("trusted runtime unavailable")
        origin = Path(spec.origin).resolve()
        site_packages = next(parent for parent in origin.parents if parent.name == "site-packages")
        result.append((module, f"site-packages/{origin.relative_to(site_packages).as_posix()}"))
    return tuple(sorted(result))  # type: ignore[return-value]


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


def _verify_policy_source_digests(policy: PreflightSourcePolicyV1) -> None:
    expected = {
        "native_bootstrap_source_sha256": REPO_ROOT / "native/preflight-bootstrap/main.c",
        "native_spawn_source_sha256": REPO_ROOT / "native/preflight-spawn/preflight_spawn.c",
    }
    for field_name, path in expected.items():
        if getattr(policy, field_name) != _sha256_file(path):
            raise RuntimeError("trusted runtime unavailable")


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
    _verify_policy_source_digests(policy)
    if (
        policy.platform_fixed_system_executables.as_wire_mapping()
        != EXPECTED_PLATFORM_FIXED_SYSTEM_EXECUTABLES
    ):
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
        for module, path in _native_module_paths()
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
