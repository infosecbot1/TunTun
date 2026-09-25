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
    core_pyproject = tomllib.loads((_ROOT / "apps/core/pyproject.toml").read_text())
    makefile = (_ROOT / "Makefile").read_text()
    force_include = core_pyproject["tool"]["hatch"]["build"]["targets"]["wheel"]["force-include"]

    assert (
        'assert (config_path.parent / "migrations" / "versions" / '
        '"0015_owner_action_sessions.py").is_file()'
    ) in makefile
    assert (
        'assert (config_path.parent / "migrations" / "versions" / '
        '"0016_private_beta_child_trial_consent.py").is_file()'
    ) in makefile
    assert (
        force_include["migrations/versions/0017_failed_backup_creation.py"]
        == "tuntun_core/_migration_assets/migrations/versions/0017_failed_backup_creation.py"
    )
    assert (
        'assert (config_path.parent / "migrations" / "versions" / '
        '"0017_failed_backup_creation.py").is_file()'
    ) in makefile
    assert (
        force_include["migrations/versions/0018_owner_backup_page_index.py"]
        == "tuntun_core/_migration_assets/migrations/versions/0018_owner_backup_page_index.py"
    )
    assert (
        'assert (config_path.parent / "migrations" / "versions" / '
        '"0018_owner_backup_page_index.py").is_file()'
    ) in makefile
    assert (
        force_include["migrations/versions/0019_child_memory_proposal_auth.py"]
        == "tuntun_core/_migration_assets/migrations/versions/"
        "0019_child_memory_proposal_auth.py"
    )
    assert (
        'assert (config_path.parent / "migrations" / "versions" / '
        '"0019_child_memory_proposal_auth.py").is_file()'
    ) in makefile
    assert (
        force_include["migrations/versions/0020_child_memory_record_auth.py"]
        == "tuntun_core/_migration_assets/migrations/versions/"
        "0020_child_memory_record_auth.py"
    )
    assert (
        'assert (config_path.parent / "migrations" / "versions" / '
        '"0020_child_memory_record_auth.py").is_file()'
    ) in makefile
    assert (
        force_include["migrations/versions/0021_child_memory_locators.py"]
        == "tuntun_core/_migration_assets/migrations/versions/"
        "0021_child_memory_locators.py"
    )
    assert (
        'assert (config_path.parent / "migrations" / "versions" / '
        '"0021_child_memory_locators.py").is_file()'
    ) in makefile
    assert (
        force_include["migrations/versions/0022_owner_approval_evidence.py"]
        == "tuntun_core/_migration_assets/migrations/versions/"
        "0022_owner_approval_evidence.py"
    )
    assert (
        'assert (config_path.parent / "migrations" / "versions" / '
        '"0022_owner_approval_evidence.py").is_file()'
    ) in makefile
    assert (
        force_include["migrations/versions/0023_search_status_lifecycle.py"]
        == "tuntun_core/_migration_assets/migrations/versions/"
        "0023_search_status_lifecycle.py"
    )
    assert (
        force_include["migrations/versions/0024_installation_ownership.py"]
        == "tuntun_core/_migration_assets/migrations/versions/"
        "0024_installation_ownership.py"
    )
    assert (
        'assert (config_path.parent / "migrations" / "versions" / '
        '"0023_search_status_lifecycle.py").is_file()'
    ) in makefile
    assert (
        'assert (config_path.parent / "migrations" / "versions" / '
        '"0024_installation_ownership.py").is_file()'
    ) in makefile
    for revision in (
        "0025_search_operation_subject_binding",
        "0026_owner_lockout_transaction",
    ):
        name = revision + ".py"
        assert force_include["migrations/versions/" + name] == (
            "tuntun_core/_migration_assets/migrations/versions/" + name
        )
        assert (
            f'assert (config_path.parent / "migrations" / "versions" / "{name}").is_file()'
        ) in makefile
    for table in (
        "search_operation_subject_bindings",
        "owner_lockout_runs",
        "owner_lockout_qualifications",
    ):
        assert f'assert db.execute("SELECT COUNT(*) FROM {table}").fetchone() == (0,)' in makefile
    assert (
        'assert "revoked_at" in {row[1] for row in '
        'db.execute("PRAGMA table_info(authentication_grants)")}' in makefile
    )
    assert (
        'assert "authority_retired_at" in {row[1] for row in '
        'db.execute("PRAGMA table_info(action_proposals)")}' in makefile
    )
    assert 'assert "authority_retired_at" in prepared_columns' in makefile
    assert (
        'assert {"owner_admin_recovery_epochs", "owner_lockout_runs", '
        '"owner_lockout_retirement_snapshots", "owner_lockout_retirement_receipts", '
        '"owner_lockout_login_evidence", "owner_lockout_qualifications"} <= lifecycle_tables'
        in makefile
    )
    assert (
        'assert db.execute("SELECT version_num FROM alembic_version").fetchall() '
        '== [("0026_owner_lockout_transaction",)]'
    ) in makefile
    assert "private_beta_child_trial" in makefile
    assert "guardian_generation IS NOT NULL" in makefile
    assert '"webauthn_credentials" in lifecycle_tables' in makefile
    assert '"child_memory_approval_locators" in lifecycle_tables' in makefile
    assert (
        'assert {name for name in lifecycle_tables if name.startswith("search_status_")} '
        '== {"search_status_coverage", "search_status_household", '
        '"search_status_current", "search_status_route_index"}'
    ) in makefile
    assert (
        'assert db.execute("SELECT singleton,projection_version,writer_protocol_version,'
        "state,admission_baseline,installed_route_count,installed_receipt_count "
        'FROM search_status_coverage").fetchall() '
        '== [(1, 1, 1, "incomplete", 0, None, None)]'
    ) in makefile
    for table in (
        "search_status_household",
        "search_status_current",
        "search_status_route_index",
    ):
        assert f'assert db.execute("SELECT COUNT(*) FROM {table}").fetchone() == (0,)' in makefile


def test_core_wheel_smoke_assertions_track_live_cloud_resource_bundle() -> None:
    makefile = (_ROOT / "Makefile").read_text()

    assert "load_packaged_live_cloud_poc_resource_bundle" in makefile
    assert "bundle.require_current(datetime(2026, 9, 9, tzinfo=UTC))" in makefile
    assert 'bundle.resource_sha256("provider-defaults")' in makefile
    assert "bundle.provider_defaults_path.is_file()" in makefile
    assert 'bundle.resource_sha256("offline-prompt-timer-due")' in makefile
    assert (
        'bundle.offline_prompt_manifest.ids == ("confirm", "unavailable", "timer_due")'
    ) in makefile
    assert "bundle.offline_prompt_manifest_path.is_file()" in makefile
    assert '[row.model for row in bundle.price_catalog.prices] == ["gpt-5.6-sol",' in makefile
    assert (
        "[entry.model_id for entry in bundle.model_registry.models] == "
        '["vosk-small-en-us-0.15", "vosk-small-hi-0.22"]'
    ) in makefile
