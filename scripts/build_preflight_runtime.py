from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import os
import re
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
    source_path: Path | None = None
    darwin_cdhash: str | None = None


@dataclass(frozen=True, slots=True)
class _CompiledBridge:
    raw: bytes
    darwin_cdhash: str | None


@dataclass(frozen=True, slots=True)
class _LinkedLibraryDependency:
    install_name: str
    path: Path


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


def _runtime_python_source() -> Path:
    return Path(os.path.realpath(sys.executable))


def _runtime_python_executable() -> bytes:
    return _runtime_python_source().read_bytes()


def _runtime_python_path_config() -> bytes:
    return b"../lib/python3.12\n../lib/python3.12/lib-dynload\n../site-packages\n"


def _darwin_cdhash_for_path(path: Path) -> str:
    try:
        result = subprocess.run(
            ("codesign", "-d", "-vvvv", str(path)),
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        raise RuntimeError("trusted runtime unavailable") from None
    for line in (result.stdout + "\n" + result.stderr).splitlines():
        if line.startswith("CDHash="):
            value = line.removeprefix("CDHash=").strip()
            if len(value) == 40 and all(item in "0123456789abcdef" for item in value):
                return value
    raise RuntimeError("trusted runtime unavailable")


def _compiled_bridge(platform_id: str) -> _CompiledBridge:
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
            return _CompiledBridge(output.read_bytes(), _darwin_cdhash_for_path(output))
        return _CompiledBridge(output.read_bytes(), None)


def _skip_runtime_path(path: Path) -> bool:
    parts = set(path.parts)
    return "__pycache__" in parts or path.suffix in {".pyc", ".pyo"}


def _entry_path(prefix: str, relative: Path) -> str:
    value = Path(prefix, relative).as_posix()
    if value.startswith(".") or "//" in value:
        raise RuntimeError("trusted runtime unavailable")
    return value


def _darwin_entry_cdhash(path: Path, platform_id: str) -> str | None:
    if not platform_id.startswith("darwin-") or not _is_linkable_image(path, platform_id):
        return None
    return _darwin_cdhash_for_path(path)


def _tree_entries(source: Path, prefix: str, *, platform_id: str) -> tuple[_RuntimeEntry, ...]:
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
                source,
                _darwin_entry_cdhash(source, platform_id),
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
                    path,
                    _darwin_entry_cdhash(path, platform_id),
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


def _stdlib_entries(platform_id: str) -> tuple[_RuntimeEntry, ...]:
    stdlib = Path(sysconfig.get_paths()["stdlib"]).resolve()
    entries = []
    for entry in _tree_entries(stdlib, "lib/python3.12", platform_id=platform_id):
        if "/site-packages/" not in entry.path and "/test/" not in entry.path:
            entries.append(entry)
    return tuple(entries)


def _is_system_library(install_name: str) -> bool:
    return install_name.startswith(
        (
            "/usr/lib/",
            "/System/",
            "/lib/",
            "/lib64/",
            "/usr/lib64/",
            "/usr/lib/x86_64-linux-gnu/",
            "/lib/x86_64-linux-gnu/",
            "linux-vdso",
        )
    )


def _darwin_rpath_roots(path: Path) -> tuple[Path, ...]:
    roots: list[Path] = []
    for candidate in (
        path.parent,
        Path(sys.base_prefix).resolve() / "lib",
        Path(sys.prefix).resolve() / "lib",
    ):
        resolved = candidate.resolve()
        if resolved not in roots:
            roots.append(resolved)
    return tuple(roots)


def _resolve_darwin_dependency(path: Path, install_name: str) -> _LinkedLibraryDependency | None:
    if _is_system_library(install_name):
        return None
    if install_name.startswith("@rpath/") and Path(install_name).name == path.name:
        return None
    if install_name.startswith("@loader_path/"):
        resolved_path = (path.parent / install_name.removeprefix("@loader_path/")).resolve()
    elif install_name.startswith("@executable_path/"):
        resolved_path = (path.parent / install_name.removeprefix("@executable_path/")).resolve()
    elif install_name.startswith("@rpath/"):
        suffix = install_name.removeprefix("@rpath/")
        resolved = None
        for root in _darwin_rpath_roots(path):
            candidate = (root / suffix).resolve()
            if candidate.is_file():
                resolved = candidate
                break
        if resolved is None:
            raise RuntimeError("trusted runtime unavailable")
        resolved_path = resolved
    elif install_name.startswith("/"):
        resolved_path = Path(install_name).resolve()
    else:
        raise RuntimeError("trusted runtime unavailable")
    if not resolved_path.is_file():
        raise RuntimeError("trusted runtime unavailable")
    return _LinkedLibraryDependency(install_name, resolved_path)


def _direct_linked_library_dependencies(
    path: Path,
    platform_id: str,
) -> tuple[_LinkedLibraryDependency, ...]:
    if platform_id.startswith("darwin-"):
        try:
            result = subprocess.run(
                ("otool", "-L", str(path)),
                check=True,
                capture_output=True,
                text=True,
            )
        except (OSError, subprocess.CalledProcessError):
            raise RuntimeError("trusted runtime unavailable") from None
        dependencies: list[_LinkedLibraryDependency] = []
        identity_line_seen = False
        for line in result.stdout.splitlines()[1:]:
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.endswith(":"):
                identity_line_seen = False
                continue
            install_name = stripped.split(" (", 1)[0]
            if not identity_line_seen and install_name.startswith("@rpath/"):
                identity_line_seen = True
                continue
            identity_line_seen = True
            resolved = _resolve_darwin_dependency(path, install_name)
            if resolved is not None:
                dependencies.append(resolved)
        return tuple(
            sorted(set(dependencies), key=lambda item: (str(item.path), item.install_name))
        )
    if platform_id == "linux-x86_64":
        try:
            result = subprocess.run(
                ("ldd", str(path)),
                check=True,
                capture_output=True,
                text=True,
            )
        except (OSError, subprocess.CalledProcessError):
            raise RuntimeError("trusted runtime unavailable") from None
        linux_dependencies: list[_LinkedLibraryDependency] = []
        for line in result.stdout.splitlines():
            candidates = re.findall(r"=>\s+(/[^\s]+)|^\s*(/[^\s]+)", line)
            for first, second in candidates:
                install_name = first or second
                if install_name and not _is_system_library(install_name):
                    resolved_path = Path(install_name).resolve()
                    if not resolved_path.is_file():
                        raise RuntimeError("trusted runtime unavailable")
                    linux_dependencies.append(_LinkedLibraryDependency(install_name, resolved_path))
        return tuple(
            sorted(set(linux_dependencies), key=lambda item: (str(item.path), item.install_name))
        )
    raise RuntimeError("trusted runtime unavailable")


def _is_linkable_image(path: Path, platform_id: str) -> bool:
    try:
        prefix = path.read_bytes()[:4]
    except OSError:
        raise RuntimeError("trusted runtime unavailable") from None
    if platform_id.startswith("darwin-"):
        return prefix in {
            b"\xfe\xed\xfa\xce",
            b"\xce\xfa\xed\xfe",
            b"\xfe\xed\xfa\xcf",
            b"\xcf\xfa\xed\xfe",
            b"\xca\xfe\xba\xbe",
            b"\xbe\xba\xfe\xca",
            b"\xca\xfe\xba\xbf",
            b"\xbf\xba\xfe\xca",
        }
    if platform_id == "linux-x86_64":
        return prefix == b"\x7fELF"
    raise RuntimeError("trusted runtime unavailable")


def _linked_library_runtime_path(
    source: Path,
    used_paths: set[str],
) -> str:
    basename = source.name
    candidate = f"lib/linked/{basename}"
    if candidate not in used_paths:
        used_paths.add(candidate)
        return candidate
    stem = source.stem
    suffix = "".join(source.suffixes)
    digest = _sha256_file(source)[:16]
    candidate = f"lib/linked/{stem}-{digest}{suffix}"
    if candidate in used_paths:
        raise RuntimeError("trusted runtime unavailable")
    used_paths.add(candidate)
    return candidate


def _linked_library_closure_entries(
    *,
    platform_id: str,
    roots: tuple[_RuntimeEntry, ...],
    existing_paths: set[str],
) -> tuple[tuple[_RuntimeEntry, ...], tuple[LinkedLibraryRecordV1, ...]]:
    queued = [
        entry.source_path
        for entry in roots
        if entry.source_path is not None and _is_linkable_image(entry.source_path, platform_id)
    ]
    seen_sources: set[Path] = set()
    added_by_source: dict[Path, str] = {}
    entries: list[_RuntimeEntry] = []
    records: list[LinkedLibraryRecordV1] = []
    while queued:
        source = queued.pop(0).resolve()
        if source in seen_sources:
            continue
        seen_sources.add(source)
        for dependency in _direct_linked_library_dependencies(source, platform_id):
            dependency_path = dependency.path.resolve()
            if dependency_path not in added_by_source:
                runtime_path = _linked_library_runtime_path(dependency_path, existing_paths)
                raw = dependency_path.read_bytes()
                cdhash = (
                    _darwin_cdhash_for_path(dependency_path)
                    if platform_id.startswith("darwin-")
                    else None
                )
                entries.append(
                    _RuntimeEntry(
                        runtime_path,
                        "regular",
                        RUNTIME_EXEC_MODE,
                        raw,
                        dependency_path,
                        cdhash,
                    )
                )
                added_by_source[dependency_path] = runtime_path
                records.append(
                    LinkedLibraryRecordV1(
                        path=runtime_path,
                        sha256=_sha256_bytes(raw),
                        install_name=dependency.install_name,
                        darwin_cdhash=cdhash,
                    )
                )
                if _is_linkable_image(dependency_path, platform_id):
                    queued.append(dependency_path)
    return (
        tuple(sorted(entries, key=lambda item: item.path)),
        tuple(sorted(records, key=lambda item: item.path)),
    )


def _base_entries(platform_id: str) -> tuple[_RuntimeEntry, ...]:
    python_source = _runtime_python_source()
    bridge = _compiled_bridge(platform_id)
    entries: list[_RuntimeEntry] = [
        _RuntimeEntry("bin", "directory", RUNTIME_DIR_MODE, b""),
        _RuntimeEntry(
            "bin/python3.12",
            "regular",
            RUNTIME_EXEC_MODE,
            python_source.read_bytes(),
            python_source,
            _darwin_cdhash_for_path(python_source) if platform_id.startswith("darwin-") else None,
        ),
        _RuntimeEntry(
            "bin/python3.12._pth",
            "regular",
            RUNTIME_FILE_MODE,
            _runtime_python_path_config(),
        ),
        _RuntimeEntry("lib", "directory", RUNTIME_DIR_MODE, b""),
        _RuntimeEntry("lib/linked", "directory", RUNTIME_DIR_MODE, b""),
        _RuntimeEntry(
            "lib/preflight_spawn.so",
            "regular",
            RUNTIME_EXEC_MODE,
            bridge.raw,
            None,
            bridge.darwin_cdhash,
        ),
        _RuntimeEntry("site-packages", "directory", RUNTIME_DIR_MODE, b""),
    ]
    entries.extend(_stdlib_entries(platform_id))
    for source, prefix in _PROJECT_PACKAGES:
        entries.extend(_tree_entries(source, prefix, platform_id=platform_id))
    for module_name in _PACKAGE_MODULES:
        source, prefix = _module_root(module_name)
        entries.extend(_tree_entries(source, prefix, platform_id=platform_id))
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
            darwin_cdhash=None,
        )
    return RuntimeFileV1(
        path=entry.path,
        kind="regular",
        mode=entry.mode,
        size=len(entry.raw),
        sha256=_sha256_bytes(entry.raw),
        darwin_cdhash=entry.darwin_cdhash,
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
    base_entries = _base_entries(platform_id)
    linked_entries, linked_libraries = _linked_library_closure_entries(
        platform_id=platform_id,
        roots=tuple(
            entry
            for entry in base_entries
            if entry.kind == "regular" and entry.source_path is not None
        ),
        existing_paths={entry.path for entry in base_entries},
    )
    entries = tuple(sorted((*base_entries, *linked_entries), key=lambda item: item.path))
    tar_bytes = _deterministic_tar(entries)
    files = tuple(_file_record(entry) for entry in entries)
    file_by_path = {item.path: item for item in files}
    native_modules = tuple(
        NativeModuleRecordV1(
            module=module,  # type: ignore[arg-type]
            path=path,
            sha256=file_by_path[path].sha256,
            platform_tag=platform_id,  # type: ignore[arg-type]
            darwin_cdhash=file_by_path[path].darwin_cdhash,
        )
        for module, path in _native_module_paths()
    )
    manifest = PreflightRuntimeManifestV1(
        schema_version="1.0",
        runtime_id=f"preflight-runtime-{platform_id}",
        candidate_version="0.1.0-beta.1",
        release_tag="v0.1.0-beta.1",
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
        linked_libraries=linked_libraries,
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
