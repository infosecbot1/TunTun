from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

PACKAGE_DISTRIBUTION = "tuntun-privacy-atomic"
PACKAGE_NORMALIZED = "tuntun_privacy_atomic"
NATIVE_SOURCE = "src/tuntun_privacy_atomic/_native.c"
BUILD_ENTRYPOINTS = ("pyproject.toml", "setup.py")


class ArtifactInspectionError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class SdistInspection:
    native_source: str
    build_entrypoints: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class WheelInspection:
    platform_tag: str
    architecture: str
    native_extension: str


def inspect_sdist_artifact(path: Path) -> SdistInspection:
    try:
        with tarfile.open(path, "r:gz") as archive:
            names = tuple(member.name for member in archive.getmembers())
    except tarfile.TarError as error:
        raise ArtifactInspectionError(f"invalid sdist artifact: {path}") from error

    native_sources = _members_with_suffix(names, NATIVE_SOURCE)
    if len(native_sources) != 1:
        raise ArtifactInspectionError("sdist must include exactly one native C source")

    present_entrypoints: list[str] = []
    for entrypoint in BUILD_ENTRYPOINTS:
        matches = _members_with_suffix(names, entrypoint)
        if len(matches) != 1:
            raise ArtifactInspectionError(f"sdist must include exactly one {entrypoint}")
        present_entrypoints.append(entrypoint)

    return SdistInspection(
        native_source=native_sources[0],
        build_entrypoints=tuple(present_entrypoints),
    )


def inspect_wheel_artifact(path: Path, *, system: str, machine: str) -> WheelInspection:
    python_tag, abi_tag, platform_tag = _parse_wheel_tags(path)
    architecture = _normalize_machine(machine)
    _assert_supported_platform_tag(
        platform_tag=platform_tag,
        python_tag=python_tag,
        abi_tag=abi_tag,
        system=system,
        architecture=architecture,
    )

    try:
        with zipfile.ZipFile(path) as archive:
            names = tuple(archive.namelist())
    except zipfile.BadZipFile as error:
        raise ArtifactInspectionError(f"invalid wheel artifact: {path}") from error

    native_extensions = tuple(
        name
        for name in names
        if name.startswith(f"{PACKAGE_NORMALIZED}/_native.") and name.endswith(".so")
    )
    if len(native_extensions) != 1:
        raise ArtifactInspectionError("wheel must include exactly one native extension")

    return WheelInspection(
        platform_tag=platform_tag,
        architecture=architecture,
        native_extension=native_extensions[0],
    )


def run_package_smoke(*, workspace_root: Path, uv_bin: str, python: str) -> dict[str, object]:
    system = platform.system()
    machine = _normalize_machine(platform.machine())
    if _supported_target(system, machine) is None:
        raise ArtifactInspectionError(
            f"unsupported native privacy atomic smoke target: {system} {machine}"
        )

    with tempfile.TemporaryDirectory(prefix="tuntun-privacy-atomic.") as raw_smoke_dir:
        smoke_dir = Path(raw_smoke_dir)
        dist_dir = smoke_dir / "dist"
        venv_dir = smoke_dir / "venv"
        _run(
            [
                uv_bin,
                "build",
                "--package",
                PACKAGE_DISTRIBUTION,
                "--sdist",
                "--wheel",
                "--out-dir",
                str(dist_dir),
            ],
            cwd=workspace_root,
        )

        sdist = _single_artifact(dist_dir, "*.tar.gz")
        wheel = _single_artifact(dist_dir, "*.whl")
        sdist_inspection = inspect_sdist_artifact(sdist)
        wheel_inspection = inspect_wheel_artifact(wheel, system=system, machine=machine)

        _run([uv_bin, "venv", "--python", python, str(venv_dir)], cwd=workspace_root)
        venv_python = venv_dir / "bin/python"
        _run(
            [
                uv_bin,
                "pip",
                "install",
                "--python",
                str(venv_python),
                str(sdist),
            ],
            cwd=workspace_root,
        )
        installed = _run_installed_import_smoke(venv_python)

    return {
        "artifact": {
            "sdist": sdist.name,
            "native_source": sdist_inspection.native_source,
            "wheel": wheel.name,
            "wheel_platform_tag": wheel_inspection.platform_tag,
            "wheel_native_extension": wheel_inspection.native_extension,
        },
        "runtime": installed,
        "target": {"system": system, "machine": machine},
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build and source-install smoke test for the privacy atomic C extension."
    )
    parser.add_argument(
        "--workspace-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
    )
    parser.add_argument("--uv-bin", default=os.environ.get("UV_BIN") or shutil.which("uv"))
    parser.add_argument("--python", default="3.12")
    args = parser.parse_args(argv)

    if args.uv_bin is None:
        raise SystemExit("uv executable not found; set UV_BIN or add uv to PATH")

    result = run_package_smoke(
        workspace_root=args.workspace_root.resolve(),
        uv_bin=args.uv_bin,
        python=args.python,
    )
    print(json.dumps(result, sort_keys=True))
    return 0


def _members_with_suffix(names: Sequence[str], suffix: str) -> list[str]:
    expected = f"/{suffix}"
    return [name for name in names if name == suffix or name.endswith(expected)]


def _parse_wheel_tags(path: Path) -> tuple[str, str, str]:
    if path.suffix != ".whl":
        raise ArtifactInspectionError(f"expected a wheel artifact, got {path.name}")
    parts = path.name.removesuffix(".whl").rsplit("-", 3)
    if len(parts) != 4:
        raise ArtifactInspectionError(f"invalid wheel filename: {path.name}")
    return parts[1], parts[2], parts[3]


def _assert_supported_platform_tag(
    *,
    platform_tag: str,
    python_tag: str,
    abi_tag: str,
    system: str,
    architecture: str,
) -> None:
    if platform_tag == "any" or abi_tag == "none" or python_tag.startswith("py"):
        raise ArtifactInspectionError("privacy atomic must build a native wheel")
    if "universal" in platform_tag:
        raise ArtifactInspectionError("privacy atomic wheel must be per-architecture")

    target = _supported_target(system, architecture)
    if target is None:
        raise ArtifactInspectionError(
            f"unsupported privacy atomic artifact target: {system} {architecture}"
        )
    if not any(target(platform) for platform in platform_tag.split(".")):
        raise ArtifactInspectionError(
            f"wheel platform tag {platform_tag!r} does not match {system} {architecture}"
        )


def _supported_target(system: str, architecture: str) -> Callable[[str], bool] | None:
    if system == "Darwin" and architecture == "arm64":
        return lambda tag: tag.startswith("macosx_") and tag.endswith("_arm64")
    if system == "Darwin" and architecture == "x86_64":
        return lambda tag: tag.startswith("macosx_") and tag.endswith("_x86_64")
    if system == "Linux" and architecture == "x86_64":
        return lambda tag: "linux" in tag and tag.endswith("_x86_64")
    return None


def _normalize_machine(machine: str) -> str:
    normalized = machine.lower()
    if normalized in {"amd64", "x64"}:
        return "x86_64"
    if normalized in {"aarch64", "arm64"}:
        return "arm64"
    return normalized


def _single_artifact(directory: Path, pattern: str) -> Path:
    matches = tuple(sorted(directory.glob(pattern)))
    if len(matches) != 1:
        raise ArtifactInspectionError(
            f"expected exactly one {pattern} artifact in {directory}, found {len(matches)}"
        )
    return matches[0]


def _run(command: Sequence[str], *, cwd: Path) -> None:
    subprocess.run(command, cwd=cwd, check=True)


def _run_installed_import_smoke(python: Path) -> dict[str, object]:
    code = """
from __future__ import annotations

import importlib
import json
import platform
import sysconfig

from tuntun_privacy_atomic import NativeAuthorityWord, decode_word

native = importlib.import_module("tuntun_privacy_atomic._native")
word = NativeAuthorityWord(initial_generation=41)
if word.atomic_is_lock_free() is not True:
    raise SystemExit("privacy_atomic_word_not_lock_free")
observed = word.load()
if decode_word(observed) != (True, False, 41):
    raise SystemExit("privacy_atomic_initial_word_unexpected")
closed, closed_monotonic_ns = word.close_with_monotonic_ns()
if decode_word(closed) != (True, False, 42) or not isinstance(closed_monotonic_ns, int):
    raise SystemExit("privacy_atomic_close_word_unexpected")
print(json.dumps({
    "extension_file": native.__file__,
    "lock_free": True,
    "machine": platform.machine(),
    "platform": platform.platform(),
    "python_platform": sysconfig.get_platform(),
}, sort_keys=True))
"""
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    completed = subprocess.run(
        [str(python), "-c", code],
        check=True,
        capture_output=True,
        env=env,
        text=True,
    )
    parsed: Any = json.loads(completed.stdout)
    if not isinstance(parsed, dict):
        raise ArtifactInspectionError("installed import smoke returned invalid JSON")
    return cast(dict[str, object], parsed)


if __name__ == "__main__":
    sys.exit(main())
