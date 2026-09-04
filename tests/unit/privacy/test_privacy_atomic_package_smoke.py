from __future__ import annotations

import re
import tarfile
import zipfile
from pathlib import Path

import pytest

from scripts.verify_privacy_atomic_package import (
    ArtifactInspectionError,
    inspect_sdist_artifact,
    inspect_wheel_artifact,
)


def _write_wheel(path: Path, members: tuple[str, ...]) -> None:
    with zipfile.ZipFile(path, "w") as archive:
        for member in members:
            archive.writestr(member, "")


def _write_sdist(path: Path, members: tuple[str, ...]) -> None:
    with tarfile.open(path, "w:gz") as archive:
        for member in members:
            source = path.parent / member
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_text("", encoding="utf-8")
            archive.add(source, arcname=f"tuntun_privacy_atomic-0.1.0.dev0/{member}")


def test_sdist_artifact_carries_native_source_and_build_entrypoint(tmp_path: Path) -> None:
    sdist = tmp_path / "tuntun_privacy_atomic-0.1.0.dev0.tar.gz"
    _write_sdist(
        sdist,
        (
            "pyproject.toml",
            "setup.py",
            "src/tuntun_privacy_atomic/__init__.py",
            "src/tuntun_privacy_atomic/_native.c",
        ),
    )

    inspection = inspect_sdist_artifact(sdist)

    assert inspection.native_source.endswith("/src/tuntun_privacy_atomic/_native.c")
    assert inspection.build_entrypoints == ("pyproject.toml", "setup.py")


def test_wheel_artifact_accepts_supported_intel_macos_arch_tag(tmp_path: Path) -> None:
    wheel = tmp_path / (
        "tuntun_privacy_atomic-0.1.0.dev0-cp312-cp312-macosx_10_13_x86_64.whl"
    )
    _write_wheel(
        wheel,
        (
            "tuntun_privacy_atomic/__init__.py",
            "tuntun_privacy_atomic/_native.cpython-312-darwin.so",
            "tuntun_privacy_atomic-0.1.0.dev0.dist-info/WHEEL",
        ),
    )

    inspection = inspect_wheel_artifact(wheel, system="Darwin", machine="x86_64")

    assert inspection.platform_tag == "macosx_10_13_x86_64"
    assert inspection.architecture == "x86_64"
    assert inspection.native_extension == "tuntun_privacy_atomic/_native.cpython-312-darwin.so"


@pytest.mark.parametrize(
    "filename",
    (
        "tuntun_privacy_atomic-0.1.0.dev0-py3-none-any.whl",
        "tuntun_privacy_atomic-0.1.0.dev0-cp312-cp312-macosx_11_0_universal2.whl",
        "tuntun_privacy_atomic-0.1.0.dev0-cp312-cp312-macosx_11_0_arm64.whl",
    ),
)
def test_wheel_artifact_rejects_pure_universal_or_wrong_architecture(
    tmp_path: Path,
    filename: str,
) -> None:
    wheel = tmp_path / filename
    _write_wheel(
        wheel,
        (
            "tuntun_privacy_atomic/__init__.py",
            "tuntun_privacy_atomic/_native.cpython-312-darwin.so",
            "tuntun_privacy_atomic-0.1.0.dev0.dist-info/WHEEL",
        ),
    )

    with pytest.raises(ArtifactInspectionError, match="x86_64|per-architecture|native"):
        inspect_wheel_artifact(wheel, system="Darwin", machine="x86_64")


def test_ci_check_matrix_runs_privacy_atomic_package_smoke() -> None:
    root = Path(__file__).resolve().parents[3]
    makefile = (root / "Makefile").read_text(encoding="utf-8")
    workflow = (root / ".github/workflows/ci.yml").read_text(encoding="utf-8")

    assert re.search(r"^\.PHONY: .*\bprivacy-atomic-wheel-smoke\b", makefile, re.M)
    assert re.search(r"^check: .*\bprivacy-atomic-wheel-smoke\b", makefile, re.M)
    assert "ubuntu-24.04" in workflow
    assert "macos-26" in workflow
    assert "macos-15-intel" in workflow
    assert "/usr/bin/make check" in workflow
