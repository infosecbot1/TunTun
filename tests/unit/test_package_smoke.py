import importlib
import tomllib
from pathlib import Path

import pytest
from packaging.version import Version

_ROOT = Path(__file__).resolve().parents[2]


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


def test_core_wheel_smoke_assertions_track_beta_package_metadata() -> None:
    core_pyproject = tomllib.loads((_ROOT / "apps/core/pyproject.toml").read_text())
    contracts_pyproject = tomllib.loads((_ROOT / "packages/contracts/pyproject.toml").read_text())
    makefile = (_ROOT / "Makefile").read_text()

    core_version = core_pyproject["project"]["version"]
    contracts_version = contracts_pyproject["project"]["version"]
    contracts_requirement = f"tuntun-contracts=={contracts_version}"
    installed_contracts_version = str(Version(contracts_version))

    assert f'assert "{contracts_requirement}" in (requires("tuntun-core") or [])' in makefile
    assert f'assert version("tuntun-contracts") == "{installed_contracts_version}"' in makefile
    assert f'assert result.exit_code == 0 and result.stdout == "{core_version}\\n"' in makefile


def test_core_wheel_smoke_assertions_track_packaged_migration_head() -> None:
    makefile = (_ROOT / "Makefile").read_text()

    assert (
        'assert (config_path.parent / "migrations" / "versions" / '
        '"0010_production_webauthn.py").is_file()'
    ) in makefile
    assert (
        'assert db.execute("SELECT version_num FROM alembic_version").fetchall() '
        '== [("0010_production_webauthn",)]'
    ) in makefile
    assert '"webauthn_credentials" in lifecycle_tables' in makefile
