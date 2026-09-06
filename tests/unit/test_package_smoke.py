import importlib

import pytest


@pytest.mark.parametrize(
    ("package_name", "expected_version"),
    [
        ("tuntun_core", "0.1.0-beta.1"),
        ("tuntun_contracts", "0.1.0-beta.1"),
        ("tuntun_edge", "0.1.0.dev0"),
        ("tuntun_testing", "0.1.0.dev0"),
    ],
)
def test_workspace_package_exposes_version(package_name: str, expected_version: str) -> None:
    package = importlib.import_module(package_name)
    assert package.__version__ == expected_version
