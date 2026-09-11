#!/usr/bin/env python3
"""Build a deterministic pure-Python wheel from a workspace pyproject.

This intentionally supports only the repository's simple ``src/<package>``
pure-Python projects.  It avoids build isolation and package indexes so tests
can prove wheel compatibility without relying on an operator-local build cache.
"""

from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import io
import re
import tomllib
import zipfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

FIXED_ZIP_DATE: Final = (1980, 1, 1, 0, 0, 0)


class PureWheelBuildError(ValueError):
    """Repository pure-wheel build rejection."""


@dataclass(frozen=True, slots=True)
class BuiltPureWheel:
    path: Path
    distribution: str
    version: str
    package: str


def build_workspace_pure_wheel(project_dir: Path, out_dir: Path) -> BuiltPureWheel:
    project = _load_project(project_dir)
    src_root = project_dir / "src"
    package = _single_import_package(src_root)
    distribution_filename = _wheel_distribution(project.name)
    version = _wheel_version(project.version)
    dist_info = f"{distribution_filename}-{version}.dist-info"
    wheel_name = f"{distribution_filename}-{version}-py3-none-any.whl"
    members: list[tuple[str, bytes]] = []
    for source in sorted((src_root / package).rglob("*")):
        if not source.is_file() or source.suffix == ".pyc" or "__pycache__" in source.parts:
            continue
        relative = source.relative_to(src_root).as_posix()
        members.append((relative, source.read_bytes()))
    if not members:
        raise PureWheelBuildError("pure wheel package has no files")

    members.append((f"{dist_info}/METADATA", _metadata_bytes(project)))
    members.append((f"{dist_info}/WHEEL", _wheel_metadata_bytes()))
    entry_points = _entry_points_bytes(project.scripts)
    if entry_points is not None:
        members.append((f"{dist_info}/entry_points.txt", entry_points))
    record_path = f"{dist_info}/RECORD"
    members.append((record_path, _record_bytes(members, record_path=record_path)))

    out_dir.mkdir(parents=True, exist_ok=True)
    wheel_path = out_dir / wheel_name
    with zipfile.ZipFile(wheel_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, body in members:
            info = zipfile.ZipInfo(name, date_time=FIXED_ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, body)
    return BuiltPureWheel(
        path=wheel_path,
        distribution=project.name,
        version=version,
        package=package,
    )


@dataclass(frozen=True, slots=True)
class _ProjectMetadata:
    name: str
    version: str
    requires_python: str
    dependencies: tuple[str, ...]
    scripts: Mapping[str, str]


def _load_project(project_dir: Path) -> _ProjectMetadata:
    pyproject = project_dir / "pyproject.toml"
    try:
        with pyproject.open("rb") as handle:
            metadata = tomllib.load(handle)
    except OSError as error:
        raise PureWheelBuildError(f"cannot read {pyproject}") from error
    build_system = metadata.get("build-system")
    if not isinstance(build_system, dict) or build_system.get("build-backend") != "hatchling.build":
        raise PureWheelBuildError("pure wheel builder only mirrors hatchling workspace packages")
    project = metadata.get("project")
    if not isinstance(project, dict):
        raise PureWheelBuildError("project metadata missing")
    scripts = project.get("scripts", {})
    if not isinstance(scripts, dict) or not all(
        isinstance(key, str) and isinstance(value, str) for key, value in scripts.items()
    ):
        raise PureWheelBuildError("project scripts metadata invalid")
    dependencies = project.get("dependencies", [])
    if not isinstance(dependencies, list) or not all(
        isinstance(dependency, str) for dependency in dependencies
    ):
        raise PureWheelBuildError("project dependencies metadata invalid")
    return _ProjectMetadata(
        name=_required_str(project, "name"),
        version=_required_str(project, "version"),
        requires_python=_required_str(project, "requires-python"),
        dependencies=tuple(dependencies),
        scripts=dict(sorted(scripts.items())),
    )


def _required_str(project: Mapping[str, object], key: str) -> str:
    value = project.get(key)
    if not isinstance(value, str) or not value:
        raise PureWheelBuildError(f"project {key} metadata invalid")
    return value


def _single_import_package(src_root: Path) -> str:
    if not src_root.is_dir():
        raise PureWheelBuildError("src layout missing")
    packages = tuple(
        sorted(
            child.name
            for child in src_root.iterdir()
            if child.is_dir() and (child / "__init__.py").is_file()
        )
    )
    if len(packages) != 1:
        raise PureWheelBuildError("expected exactly one import package")
    return packages[0]


def _wheel_distribution(name: str) -> str:
    normalized = re.sub(r"[-_.]+", "_", name).lower()
    if not normalized or not re.fullmatch(r"[a-z0-9_]+", normalized):
        raise PureWheelBuildError("project name is not wheel-safe")
    return normalized


def _wheel_version(version: str) -> str:
    normalized = version.replace("-beta.", "b").replace("-beta", "b")
    if not re.fullmatch(r"[A-Za-z0-9_.!+]+", normalized):
        raise PureWheelBuildError("project version is not wheel-safe")
    return normalized


def _metadata_bytes(project: _ProjectMetadata) -> bytes:
    lines = [
        "Metadata-Version: 2.3",
        f"Name: {project.name}",
        f"Version: {_wheel_version(project.version)}",
        f"Requires-Python: {project.requires_python}",
    ]
    lines.extend(f"Requires-Dist: {dependency}" for dependency in project.dependencies)
    lines.append("")
    return ("\n".join(lines) + "\n").encode("utf-8")


def _wheel_metadata_bytes() -> bytes:
    return (
        b"Wheel-Version: 1.0\n"
        b"Generator: tuntun-workspace-pure-wheel\n"
        b"Root-Is-Purelib: true\n"
        b"Tag: py3-none-any\n"
    )


def _entry_points_bytes(scripts: Mapping[str, str]) -> bytes | None:
    if not scripts:
        return None
    lines = ["[console_scripts]"]
    lines.extend(f"{name} = {target}" for name, target in scripts.items())
    lines.append("")
    return ("\n".join(lines) + "\n").encode("utf-8")


def _record_bytes(members: Sequence[tuple[str, bytes]], *, record_path: str) -> bytes:
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    for name, body in members:
        digest = (
            base64.urlsafe_b64encode(hashlib.sha256(body).digest()).rstrip(b"=").decode("ascii")
        )
        writer.writerow((name, f"sha256={digest}", str(len(body))))
    writer.writerow((record_path, "", ""))
    return output.getvalue().encode("utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        wheel = build_workspace_pure_wheel(args.project_dir, args.out_dir)
    except PureWheelBuildError as error:
        parser.exit(70, f"{error}\n")
    print(wheel.path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
