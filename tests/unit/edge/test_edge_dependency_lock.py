from __future__ import annotations

import re
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
NATIVE_LOCAL_WAKE_DISTRIBUTIONS = {"numpy", "onnxruntime"}


def _dependency_name(requirement: str) -> str:
    return re.split(r"[<>=!~;[]", requirement, maxsplit=1)[0].strip().casefold()


def test_edge_default_install_does_not_lock_uninstallable_native_wake_runtime() -> None:
    pyproject = tomllib.loads((REPO_ROOT / "apps/edge/pyproject.toml").read_text())
    lock = tomllib.loads((REPO_ROOT / "uv.lock").read_text())

    pyproject_dependency_names = {
        _dependency_name(requirement) for requirement in pyproject["project"]["dependencies"]
    }
    edge_package = next(package for package in lock["package"] if package["name"] == "tuntun-edge")
    locked_dependency_names = {dependency["name"] for dependency in edge_package["dependencies"]}
    locked_requires_dist_names = {
        dependency["name"] for dependency in edge_package["metadata"]["requires-dist"]
    }
    locked_native_packages = [
        package for package in lock["package"] if package["name"] in NATIVE_LOCAL_WAKE_DISTRIBUTIONS
    ]

    assert pyproject_dependency_names.isdisjoint(NATIVE_LOCAL_WAKE_DISTRIBUTIONS)
    assert locked_dependency_names.isdisjoint(NATIVE_LOCAL_WAKE_DISTRIBUTIONS)
    assert locked_requires_dist_names.isdisjoint(NATIVE_LOCAL_WAKE_DISTRIBUTIONS)
    assert locked_native_packages == []
