from __future__ import annotations

import re
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
EDGE_DEPENDENCIES_REQUIRED_FOR_LOCAL_WAKE = {
    "numpy": {"specifier": ">=2,<3", "version": "2.4.0"},
    "onnxruntime": {"specifier": "==1.23.2", "version": "1.23.2"},
}
PYPI_REGISTRY = {"registry": "https://pypi.org/simple"}


def _dependency_name(requirement: str) -> str:
    return re.split(r"[<>=!~;[]", requirement, maxsplit=1)[0].strip().casefold()


def _dependency_specifier(requirement: str) -> str:
    name = _dependency_name(requirement)
    return requirement[len(name) :].strip()


def test_edge_local_wake_runtime_dependencies_are_reflected_in_locked_metadata() -> None:
    pyproject = tomllib.loads((REPO_ROOT / "apps/edge/pyproject.toml").read_text())
    lock = tomllib.loads((REPO_ROOT / "uv.lock").read_text())

    pyproject_dependencies = {
        _dependency_name(requirement): _dependency_specifier(requirement)
        for requirement in pyproject["project"]["dependencies"]
    }
    edge_package = next(package for package in lock["package"] if package["name"] == "tuntun-edge")
    locked_dependencies = {
        dependency["name"]: dependency for dependency in edge_package["dependencies"]
    }
    locked_requires_dist = {
        dependency["name"]: dependency.get("specifier", "")
        for dependency in edge_package["metadata"]["requires-dist"]
    }
    packages = {
        (package["name"], package["version"], tuple(package.get("source", {}).items()))
        for package in lock["package"]
        if package["name"] in EDGE_DEPENDENCIES_REQUIRED_FOR_LOCAL_WAKE
    }

    for name, expectation in EDGE_DEPENDENCIES_REQUIRED_FOR_LOCAL_WAKE.items():
        specifier = expectation["specifier"]
        version = expectation["version"]
        assert pyproject_dependencies[name] == specifier
        assert locked_dependencies[name]["version"] == version
        assert locked_dependencies[name]["source"] == PYPI_REGISTRY
        assert locked_requires_dist[name] == specifier
        assert (name, version, tuple(PYPI_REGISTRY.items())) in packages
