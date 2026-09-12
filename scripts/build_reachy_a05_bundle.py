#!/usr/bin/env python3
"""Build a pure offline Reachy A0.5 bundle archive."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import zipfile
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Final

from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_core.adapters.reachy.deploy_a05 import ReachyA05BundleDescriptor

SCHEMA_VERSION: Final = "tuntun.reachy-a05-bundle-manifest.v1"
DESCRIPTOR_SCHEMA_VERSION: Final = "tuntun.reachy-a05-bundle.v1"
PROJECT_DISTRIBUTIONS: Final = ("tuntun_contracts", "tuntun_edge")
REQUIRED_DISTRIBUTIONS: Final = PROJECT_DISTRIBUTIONS
EDGE_ENTRYPOINT_CHAIN: Final = {
    "tuntun_edge/__init__.py": (),
    "tuntun_edge/cli/__init__.py": (),
    "tuntun_edge/cli/ptt.py": ("main", "ptt"),
    "tuntun_edge/cli/wake.py": ("main", "wake"),
    "tuntun_edge/cli/wake_playback.py": ("main", "wake_playback"),
}
RUNTIME_PACKAGE_NAMES: Final = ("python", "reachy-mini", "websockets")
RUNTIME_VERSION_INITIAL_CHARS: Final = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
)
RUNTIME_VERSION_CHARS: Final = RUNTIME_VERSION_INITIAL_CHARS | frozenset("._+!-")
NATIVE_SUFFIXES: Final = (".so", ".dylib", ".pyd", ".dll")
VERSIONED_NATIVE_MARKERS: Final = (".so.", ".dylib.")
FIXED_ZIP_DATE: Final = (1980, 1, 1, 0, 0, 0)
ENTRYPOINT: Final = ("bin/python", "-m", "tuntun_edge.cli.ptt")
WAKE_ENTRYPOINT: Final = ("bin/python", "-m", "tuntun_edge.cli.wake")
WAKE_PLAYBACK_ENTRYPOINT: Final = ("bin/python", "-m", "tuntun_edge.cli.wake_playback")
RUNTIME_PYTHON_EXECUTABLE: Final = "/venvs/apps_venv/bin/python3"
LAUNCHER_TEMPLATE: Final = """#!{runtime_python_executable}
from __future__ import annotations

import runpy
import sys


def main() -> None:
    if len(sys.argv) < 3 or sys.argv[1] != "-m":
        raise SystemExit(64)
    module = sys.argv[2]
    sys.argv = [module, *sys.argv[3:]]
    runpy.run_module(module, run_name="__main__", alter_sys=True)


if __name__ == "__main__":
    main()
"""
LAUNCHER_BYTES: Final = LAUNCHER_TEMPLATE.format(
    runtime_python_executable=RUNTIME_PYTHON_EXECUTABLE
).encode("utf-8")


class ReachyA05BundleBuildError(ValueError):
    """Content-free bundle rejection."""

    def __init__(self) -> None:
        super().__init__("reachy-a05-bundle-rejected")

    def __repr__(self) -> str:
        return "ReachyA05BundleBuildError()"


@dataclass(frozen=True, slots=True)
class ReachyA05BundleArchive:
    archive_bytes: bytes
    bundle_sha256: str
    artifact_bytes: bytes
    descriptor: ReachyA05BundleDescriptor

    @property
    def stage_payload(self) -> dict[str, object]:
        return dict(self.descriptor.stage_payload)


@dataclass(frozen=True, slots=True)
class _WheelArtifact:
    distribution: str
    version: str
    tag: str
    filename: str
    body: bytes

    @property
    def archive_path(self) -> str:
        return f"wheels/{self.filename}"

    @property
    def record(self) -> dict[str, object]:
        return {
            "path": self.archive_path,
            "size": len(self.body),
            "sha256": hashlib.sha256(self.body).hexdigest(),
            "executable": False,
        }


@dataclass(frozen=True, slots=True)
class _RuntimePackage:
    name: str
    version: str

    @property
    def record(self) -> dict[str, object]:
        return {"name": self.name, "version": self.version}


def build_reachy_a05_bundle(
    *,
    wheel_paths: Sequence[Path],
    runtime_python_executable: str,
    source_commit: str,
    capability_report_sha256: str,
    commissioning_state_sha256: str,
    runtime_inventory_sha256: str,
    runtime_packages: Sequence[Mapping[str, object]],
    dispatcher_sha256: str,
) -> ReachyA05BundleArchive:
    runtime_python = _require_runtime_python_executable(runtime_python_executable)
    wheels = _load_bundle_wheels(wheel_paths)
    wheel_records = [wheel.record for wheel in wheels]
    runtime_package_records = [
        runtime_package.record
        for runtime_package in _load_runtime_packages(
            runtime_packages,
            runtime_inventory_sha256=runtime_inventory_sha256,
        )
    ]
    launcher_bytes = LAUNCHER_TEMPLATE.format(runtime_python_executable=runtime_python).encode(
        "utf-8"
    )
    launcher_record = _artifact_record(ENTRYPOINT[0], launcher_bytes, executable=True)
    manifest: dict[str, object] = {
        "schema_version": SCHEMA_VERSION,
        "runtime_python_executable": runtime_python,
        "entrypoint": list(ENTRYPOINT),
        "wake_entrypoint": list(WAKE_ENTRYPOINT),
        "wake_playback_entrypoint": list(WAKE_PLAYBACK_ENTRYPOINT),
        "runtime_inventory_sha256": runtime_inventory_sha256,
        "runtime_packages": runtime_package_records,
        "artifacts": [launcher_record, *wheel_records],
    }
    try:
        manifest_bytes = canonical_mapping_bytes(manifest)
    except Exception:
        raise ReachyA05BundleBuildError from None
    dispatch_artifacts = [
        _artifact_record("manifest.json", manifest_bytes),
        launcher_record,
        *wheel_records,
    ]
    artifact_bytes = b"".join((manifest_bytes, launcher_bytes, *(wheel.body for wheel in wheels)))
    archive_bytes = _zip_archive(
        (
            ("manifest.json", manifest_bytes, False),
            (ENTRYPOINT[0], launcher_bytes, True),
            *((wheel.archive_path, wheel.body, False) for wheel in wheels),
        )
    )
    bundle_sha256 = _dispatch_bundle_sha256(dispatch_artifacts)
    descriptor = ReachyA05BundleDescriptor.model_validate(
        {
            "schema_version": DESCRIPTOR_SCHEMA_VERSION,
            "bundle_sha256": bundle_sha256,
            "source_commit": source_commit,
            "capability_report_sha256": capability_report_sha256,
            "commissioning_state_sha256": commissioning_state_sha256,
            "runtime_inventory_sha256": runtime_inventory_sha256,
            "dispatcher_sha256": dispatcher_sha256,
            "archive_sha256": hashlib.sha256(archive_bytes).hexdigest(),
            "artifact_bytes_sha256": hashlib.sha256(artifact_bytes).hexdigest(),
            "stage_payload": {
                "bundle_sha256": bundle_sha256,
                "artifacts": dispatch_artifacts,
            },
        }
    )
    return ReachyA05BundleArchive(
        archive_bytes=archive_bytes,
        bundle_sha256=bundle_sha256,
        artifact_bytes=artifact_bytes,
        descriptor=descriptor,
    )


def _require_runtime_python_executable(value: str) -> str:
    if value != RUNTIME_PYTHON_EXECUTABLE:
        raise ReachyA05BundleBuildError
    return value


def _load_bundle_wheels(wheel_paths: Sequence[Path]) -> tuple[_WheelArtifact, ...]:
    if type(wheel_paths) not in {list, tuple} or len(wheel_paths) != len(REQUIRED_DISTRIBUTIONS):
        raise ReachyA05BundleBuildError
    loaded = tuple(_load_wheel(Path(path)) for path in wheel_paths)
    by_distribution = {wheel.distribution: wheel for wheel in loaded}
    if len(by_distribution) != len(loaded) or set(by_distribution) != set(REQUIRED_DISTRIBUTIONS):
        raise ReachyA05BundleBuildError
    return tuple(by_distribution[distribution] for distribution in REQUIRED_DISTRIBUTIONS)


def _load_runtime_packages(
    runtime_packages: Sequence[Mapping[str, object]],
    *,
    runtime_inventory_sha256: str,
) -> tuple[_RuntimePackage, ...]:
    if type(runtime_packages) not in {list, tuple}:
        raise ReachyA05BundleBuildError
    packages = tuple(_load_runtime_package(value) for value in runtime_packages)
    if tuple(package.name for package in packages) != RUNTIME_PACKAGE_NAMES:
        raise ReachyA05BundleBuildError
    try:
        inventory_bytes = canonical_mapping_bytes(
            {"runtime_packages": tuple(package.record for package in packages)}
        )
    except Exception:
        raise ReachyA05BundleBuildError from None
    if hashlib.sha256(inventory_bytes).hexdigest() != runtime_inventory_sha256:
        raise ReachyA05BundleBuildError
    return packages


def _load_runtime_package(value: Mapping[str, object]) -> _RuntimePackage:
    if type(value) is not dict or set(value) != {"name", "version"}:
        raise ReachyA05BundleBuildError
    name = value["name"]
    version = value["version"]
    if type(name) is not str or type(version) is not str:
        raise ReachyA05BundleBuildError
    if name not in RUNTIME_PACKAGE_NAMES or not _safe_runtime_version(version):
        raise ReachyA05BundleBuildError
    return _RuntimePackage(name=name, version=version)


def _safe_runtime_version(value: str) -> bool:
    return (
        1 <= len(value) <= 64
        and value[0] in RUNTIME_VERSION_INITIAL_CHARS
        and "xn--" not in value.casefold()
        and all(character in RUNTIME_VERSION_CHARS for character in value)
    )


def _load_wheel(path: Path) -> _WheelArtifact:
    if path.suffix != ".whl" or not path.is_file():
        raise ReachyA05BundleBuildError
    distribution, version, tag = _parse_wheel_filename(path.name)
    if distribution in PROJECT_DISTRIBUTIONS:
        if tag != "py3-none-any":
            raise ReachyA05BundleBuildError

        def verifier(body: bytes) -> None:
            _verify_project_wheel_body(body, distribution=distribution, version=version)

    else:
        raise ReachyA05BundleBuildError
    body = path.read_bytes()
    if not 1 <= len(body) <= 32 * 1024 * 1024:
        raise ReachyA05BundleBuildError
    verifier(body)
    return _WheelArtifact(
        distribution=distribution,
        version=version,
        tag=tag,
        filename=path.name,
        body=body,
    )


def _parse_wheel_filename(filename: str) -> tuple[str, str, str]:
    parts = filename.removesuffix(".whl").split("-")
    if len(parts) < 5:
        raise ReachyA05BundleBuildError
    return parts[0], parts[1], "-".join(parts[-3:])


def _verify_project_wheel_body(body: bytes, *, distribution: str, version: str) -> None:
    dist_info = f"{distribution}-{version}.dist-info"
    metadata, names = _verified_wheel_metadata_and_names(body, dist_info=dist_info)
    _verify_project_wheel_member_isolation(names, distribution=distribution, version=version)
    fields = _parse_email_metadata(metadata)
    if fields.get("root-is-purelib") != ["true"] or fields.get("tag") != ["py3-none-any"]:
        raise ReachyA05BundleBuildError
    if distribution == "tuntun_edge":
        _verify_edge_entrypoint_chain(body)


def _verify_project_wheel_member_isolation(
    names: list[str], *, distribution: str, version: str
) -> None:
    dist_info = f"{distribution}-{version}.dist-info"
    for name in names:
        parts = tuple(name.split("/"))
        top_level = parts[0]
        if top_level == distribution:
            if "site-packages" in parts or _is_native_runtime_member(name):
                raise ReachyA05BundleBuildError
            continue
        if top_level == dist_info:
            if "site-packages" in parts or _is_native_runtime_member(name):
                raise ReachyA05BundleBuildError
            continue
        raise ReachyA05BundleBuildError


def _is_native_runtime_member(name: str) -> bool:
    basename = name.rsplit("/", maxsplit=1)[-1].casefold()
    return basename.endswith(NATIVE_SUFFIXES) or any(
        marker in basename for marker in VERSIONED_NATIVE_MARKERS
    )


def _verify_edge_entrypoint_chain(body: bytes) -> None:
    try:
        with zipfile.ZipFile(BytesIO(body)) as archive:
            members = {name: archive.read(name) for name in archive.namelist()}
    except Exception:
        raise ReachyA05BundleBuildError from None
    for path, required_callables in EDGE_ENTRYPOINT_CHAIN.items():
        raw = members.get(path)
        if raw is None:
            raise ReachyA05BundleBuildError
        if required_callables:
            _verify_entrypoint_module_source(raw, required_callables=required_callables)


def _verify_entrypoint_module_source(raw: bytes, *, required_callables: tuple[str, ...]) -> None:
    try:
        module = ast.parse(raw.decode("utf-8", errors="strict"))
    except (SyntaxError, UnicodeDecodeError):
        raise ReachyA05BundleBuildError from None
    declared_callables = {
        node.name
        for node in module.body
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
    }
    if not set(required_callables).issubset(declared_callables):
        raise ReachyA05BundleBuildError
    if not _has_main_entrypoint_guard(module):
        raise ReachyA05BundleBuildError


def _has_main_entrypoint_guard(module: ast.Module) -> bool:
    return any(
        isinstance(node, ast.If)
        and _is_dunder_main_guard(node.test)
        and any(_contains_main_call(child) for child in node.body)
        for node in module.body
    )


def _is_dunder_main_guard(node: ast.expr) -> bool:
    if not isinstance(node, ast.Compare) or len(node.ops) != 1 or len(node.comparators) != 1:
        return False
    if not isinstance(node.ops[0], ast.Eq):
        return False
    left = node.left
    right = node.comparators[0]
    return (
        isinstance(left, ast.Name)
        and left.id == "__name__"
        and isinstance(right, ast.Constant)
        and right.value == "__main__"
    ) or (
        isinstance(right, ast.Name)
        and right.id == "__name__"
        and isinstance(left, ast.Constant)
        and left.value == "__main__"
    )


def _contains_main_call(node: ast.AST) -> bool:
    return any(
        isinstance(child, ast.Call) and isinstance(child.func, ast.Name) and child.func.id == "main"
        for child in ast.walk(node)
    )


def _verified_wheel_metadata_and_names(body: bytes, *, dist_info: str) -> tuple[str, list[str]]:
    try:
        with zipfile.ZipFile(BytesIO(body)) as archive:
            names = archive.namelist()
            if not names:
                raise ReachyA05BundleBuildError
            if len(set(names)) != len(names):
                raise ReachyA05BundleBuildError
            if any(_unsafe_archive_name(name) for name in names):
                raise ReachyA05BundleBuildError
            wheel_names = [name for name in names if name.endswith(".dist-info/WHEEL")]
            expected_wheel_name = f"{dist_info}/WHEEL"
            if len(wheel_names) != 1 or wheel_names[0] != expected_wheel_name:
                raise ReachyA05BundleBuildError
            metadata = archive.read(wheel_names[0]).decode("utf-8", errors="strict")
    except ReachyA05BundleBuildError:
        raise
    except Exception:
        raise ReachyA05BundleBuildError from None
    return metadata, names


def _parse_email_metadata(text: str) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    for raw_line in text.splitlines():
        if not raw_line:
            continue
        if raw_line[0].isspace() or ":" not in raw_line:
            raise ReachyA05BundleBuildError
        key, value = raw_line.split(":", 1)
        key = key.strip().casefold()
        if not key:
            raise ReachyA05BundleBuildError
        result.setdefault(key, []).append(value.strip())
    return result


def _unsafe_archive_name(name: str) -> bool:
    return (
        not name
        or name.startswith("/")
        or name.endswith("/")
        or "\\" in name
        or any(part in {"", ".", ".."} for part in name.split("/"))
    )


def _artifact_record(path: str, body: bytes, *, executable: bool = False) -> dict[str, object]:
    return {
        "path": path,
        "size": len(body),
        "sha256": hashlib.sha256(body).hexdigest(),
        "executable": executable,
    }


def _dispatch_bundle_sha256(artifacts: list[dict[str, object]]) -> str:
    if not artifacts or artifacts[0].get("path") != "manifest.json":
        raise ReachyA05BundleBuildError
    descriptor = {
        "schema_version": DESCRIPTOR_SCHEMA_VERSION,
        "manifest_sha256": artifacts[0]["sha256"],
        "artifacts": artifacts,
    }
    try:
        raw = canonical_mapping_bytes(descriptor)
    except Exception:
        raise ReachyA05BundleBuildError from None
    return hashlib.sha256(raw).hexdigest()


def _zip_archive(members: Iterable[tuple[str, bytes, bool]]) -> bytes:
    output = BytesIO()
    with zipfile.ZipFile(output, mode="w", compression=zipfile.ZIP_STORED) as archive:
        for name, body, executable in members:
            info = zipfile.ZipInfo(name, date_time=FIXED_ZIP_DATE)
            info.compress_type = zipfile.ZIP_STORED
            info.external_attr = (0o100700 if executable else 0o100644) << 16
            archive.writestr(info, body)
    return output.getvalue()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", action="append", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--runtime-python-executable", required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--capability-report-sha256", required=True)
    parser.add_argument("--commissioning-state-sha256", required=True)
    parser.add_argument("--runtime-inventory-sha256", required=True)
    parser.add_argument("--runtime-package-manifest", required=True)
    parser.add_argument("--dispatcher-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        bundle = build_reachy_a05_bundle(
            wheel_paths=tuple(Path(value) for value in args.wheel),
            runtime_python_executable=args.runtime_python_executable,
            source_commit=args.source_commit,
            capability_report_sha256=args.capability_report_sha256,
            commissioning_state_sha256=args.commissioning_state_sha256,
            runtime_inventory_sha256=args.runtime_inventory_sha256,
            runtime_packages=_runtime_packages_from_manifest(
                Path(args.runtime_package_manifest),
            ),
            dispatcher_sha256=args.dispatcher_sha256,
        )
    except ReachyA05BundleBuildError:
        parser.exit(70, "reachy-a05-bundle-rejected\n")
    output = Path(args.out)
    output.write_bytes(bundle.archive_bytes)
    descriptor_output = output.with_suffix(output.suffix + ".json")
    descriptor_output.write_bytes(
        json.dumps(
            bundle.descriptor.model_dump(mode="python", warnings="error"),
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        + b"\n"
    )
    return 0


def _runtime_packages_from_manifest(path: Path) -> tuple[dict[str, object], ...]:
    try:
        raw = path.read_bytes()
        if not 1 <= len(raw) <= 16 * 1024:
            raise ReachyA05BundleBuildError
        decoded = json.loads(raw)
        if type(decoded) is not dict or set(decoded) != {"runtime_packages"}:
            raise ReachyA05BundleBuildError
        runtime_packages = decoded["runtime_packages"]
        if type(runtime_packages) is not list:
            raise ReachyA05BundleBuildError
        packages: list[dict[str, object]] = []
        for item in runtime_packages:
            if type(item) is not dict:
                raise ReachyA05BundleBuildError
            packages.append(dict(item))
        return tuple(packages)
    except ReachyA05BundleBuildError:
        raise
    except Exception:
        raise ReachyA05BundleBuildError from None


if __name__ == "__main__":
    raise SystemExit(main())
