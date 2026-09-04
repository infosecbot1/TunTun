from __future__ import annotations

import json
import re
import subprocess
import sys
import tarfile
import venv
import zipfile
from pathlib import Path

import pytest

from scripts import verify_privacy_atomic_package as smoke
from scripts.verify_privacy_atomic_package import (
    ArtifactInspectionError,
    inspect_sdist_artifact,
    inspect_wheel_artifact,
)

NETWORK_CAPABLE_FLAGS = {
    "--allow-insecure-host",
    "--default-index",
    "--extra-index-url",
    "--index",
    "--index-url",
}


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


def _fake_venv_python_and_site_packages(tmp_path: Path) -> tuple[Path, Path]:
    venv_dir = tmp_path / "venv"
    venv.EnvBuilder(with_pip=False).create(venv_dir)
    python = venv_dir / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    completed = subprocess.run(
        [
            str(python),
            "-I",
            "-c",
            (
                "import json, sysconfig; "
                "print(json.dumps(sysconfig.get_paths(), sort_keys=True))"
            ),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    paths = json.loads(completed.stdout)
    site_packages = Path(paths["purelib"])
    package = site_packages / "tuntun_privacy_atomic"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text(
        """
from __future__ import annotations

from . import _native

class NativeAuthorityWord:
    def __init__(self, *, initial_generation: int) -> None:
        self._generation = initial_generation

    def atomic_is_lock_free(self) -> bool:
        return True

    def load(self) -> int:
        return (self._generation << 2) | 1

    def close_with_monotonic_ns(self) -> tuple[int, int]:
        self._generation += 1
        return (self._generation << 2) | 1, 1

def decode_word(raw: int) -> tuple[bool, bool, int]:
    return bool(raw & 1), bool(raw & 2), raw >> 2
""".lstrip(),
        encoding="utf-8",
    )
    (package / "_native.py").write_text("SENTINEL = 'installed-fake'\n", encoding="utf-8")
    return python, site_packages


def _fake_successful_proof_run(calls: list[tuple[str, ...]]) -> object:
    def fake_run(command: tuple[str, ...] | list[str], *, cwd: Path) -> None:
        del cwd
        captured = tuple(command)
        calls.append(captured)
        if len(captured) > 1 and captured[1] == "build":
            dist_dir = Path(captured[captured.index("--out-dir") + 1])
            dist_dir.mkdir(parents=True)
            _write_sdist(
                dist_dir / "tuntun_privacy_atomic-0.1.0.dev0.tar.gz",
                (
                    "pyproject.toml",
                    "setup.py",
                    "src/tuntun_privacy_atomic/__init__.py",
                    "src/tuntun_privacy_atomic/_native.c",
                ),
            )
            _write_wheel(
                dist_dir / (
                    "tuntun_privacy_atomic-0.1.0.dev0-cp312-cp312-macosx_10_13_x86_64.whl"
                ),
                (
                    "tuntun_privacy_atomic/__init__.py",
                    "tuntun_privacy_atomic/_native.cpython-312-darwin.so",
                    "tuntun_privacy_atomic-0.1.0.dev0.dist-info/WHEEL",
                ),
            )

    return fake_run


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


def test_installed_import_smoke_ignores_privacy_atomic_source_cwd(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[3]
    source_cwd = root / "packages/privacy_atomic/src"
    python, site_packages = _fake_venv_python_and_site_packages(tmp_path)

    result = smoke._run_installed_import_smoke(
        python,
        site_package_roots=(site_packages,),
        cwd=source_cwd,
    )

    package_file = Path(str(result["package_file"])).resolve()
    extension_file = Path(str(result["extension_file"])).resolve()
    assert package_file.is_relative_to(site_packages.resolve())
    assert extension_file.is_relative_to(site_packages.resolve())
    assert not package_file.is_relative_to(source_cwd.resolve())
    assert not extension_file.is_relative_to(source_cwd.resolve())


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


def test_offline_proof_build_and_install_commands_disable_indexes(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    root = Path(__file__).resolve().parents[3]
    calls: list[tuple[str, ...]] = []
    monkeypatch.setattr("scripts.verify_privacy_atomic_package.platform.system", lambda: "Darwin")
    monkeypatch.setattr(
        "scripts.verify_privacy_atomic_package.platform.machine",
        lambda: "x86_64",
    )
    monkeypatch.setattr(smoke, "_run", _fake_successful_proof_run(calls))
    monkeypatch.setattr(
        smoke,
        "_venv_site_package_roots",
        lambda python, *, cwd: (tmp_path / "venv/lib/python3.12/site-packages",),
    )
    monkeypatch.setattr(
        smoke,
        "_run_installed_import_smoke",
        lambda python, *, site_package_roots, cwd: {
            "extension_file": str(site_package_roots[0] / "tuntun_privacy_atomic/_native.so"),
            "lock_free": True,
            "package_file": str(site_package_roots[0] / "tuntun_privacy_atomic/__init__.py"),
        },
    )

    smoke.run_package_smoke(workspace_root=root, uv_bin="uv", python="3.12")

    build_call = next(call for call in calls if call[1] == "build")
    venv_call = next(call for call in calls if call[1] == "venv")
    pip_install_calls = [call for call in calls if call[1:3] == ("pip", "install")]
    cached_build_deps_call = next(
        call for call in pip_install_calls if "setuptools==80.9.0" in call
    )
    sdist_install_call = next(
        call for call in pip_install_calls if any(".tar.gz" in part for part in call)
    )
    assert "--offline" in build_call
    assert "--no-index" in build_call
    assert "--no-build-isolation" in build_call
    assert "--offline" in venv_call
    assert "--no-python-downloads" in venv_call
    assert "--offline" in cached_build_deps_call
    assert "--only-binary" in cached_build_deps_call
    assert "--offline" in sdist_install_call
    assert "--no-index" in sdist_install_call
    assert "--no-build-isolation" in sdist_install_call
    for proof_call in (build_call, cached_build_deps_call, sdist_install_call):
        assert NETWORK_CAPABLE_FLAGS.isdisjoint(proof_call)


def test_unprovisioned_offline_cache_failure_is_clear(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = Path(__file__).resolve().parents[3]

    def fail_offline_build(command: tuple[str, ...] | list[str], *, cwd: Path) -> None:
        del cwd
        raise subprocess.CalledProcessError(2, command, stderr="offline cache is empty")

    monkeypatch.setattr("scripts.verify_privacy_atomic_package.platform.system", lambda: "Darwin")
    monkeypatch.setattr(
        "scripts.verify_privacy_atomic_package.platform.machine",
        lambda: "x86_64",
    )
    monkeypatch.setattr(smoke, "_run", fail_offline_build)

    with pytest.raises(ArtifactInspectionError, match="make privacy-atomic-build-deps"):
        smoke.run_package_smoke(workspace_root=root, uv_bin="uv", python="3.12")


def test_build_dependency_provisioning_is_explicit_and_locked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = Path(__file__).resolve().parents[3]
    calls: list[tuple[str, ...]] = []

    def capture_run(command: tuple[str, ...] | list[str], *, cwd: Path) -> None:
        del cwd
        calls.append(tuple(command))

    monkeypatch.setattr(smoke, "_run", capture_run)

    result = smoke.provision_build_dependencies(
        workspace_root=root,
        uv_bin="uv",
        python=sys.executable,
    )

    install_call = next(call for call in calls if call[1:3] == ("pip", "install"))
    assert result["requirements"] == ["setuptools==80.9.0", "wheel==0.45.1"]
    assert "setuptools==80.9.0" in install_call
    assert "wheel==0.45.1" in install_call
    assert "--only-binary" in install_call


def test_ci_check_matrix_runs_privacy_atomic_package_smoke() -> None:
    root = Path(__file__).resolve().parents[3]
    makefile = (root / "Makefile").read_text(encoding="utf-8")
    workflow = (root / ".github/workflows/ci.yml").read_text(encoding="utf-8")

    assert re.search(r"^\.PHONY: .*\bprivacy-atomic-build-deps\b", makefile, re.M)
    assert re.search(r"^\.PHONY: .*\bprivacy-atomic-wheel-smoke\b", makefile, re.M)
    assert re.search(r"^check: .*\bprivacy-atomic-wheel-smoke\b", makefile, re.M)
    assert "scripts/verify_privacy_atomic_package.py provision" in makefile
    assert "scripts/verify_privacy_atomic_package.py smoke" in makefile
    assert "ubuntu-24.04" in workflow
    assert "macos-26" in workflow
    assert "macos-15-intel" in workflow
    assert "/usr/bin/make privacy-atomic-build-deps" in workflow
    assert "/usr/bin/make check" in workflow
    assert workflow.index("/usr/bin/make privacy-atomic-build-deps") < workflow.index(
        "/usr/bin/make check"
    )
