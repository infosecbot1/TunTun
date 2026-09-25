from __future__ import annotations

from uuid import UUID

import pytest
from sqlalchemy.exc import IntegrityError
from tuntun_core.adapters.sqlcipher.installation_ownership import (
    close_ownership_in_tx,
    ownership_row_in_tx,
    require_exact_genesis_in_tx,
    seed_genesis_in_tx,
)
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.services.identity.installation_ownership import OwnershipIntent


def fixture_intent() -> OwnershipIntent:
    return OwnershipIntent(
        schema_version="tuntun.installation-ownership.intent.v1",
        installation_epoch=str(UUID(int=10)),
        database_genesis_id=str(UUID(int=11)),
        install_record_id=str(UUID(int=12)),
        target_id="target:synthetic-01",
        target_public_key_sha256="a" * 64,
        approved_uid=501,
        home_sha256="b" * 64,
        home_device=1,
        home_inode=2,
        approval_commitment_sha256="c" * 64,
        source_policy_sha256="d" * 64,
        consumed_claim_sha256="e" * 64,
        preflight_report_sha256="f" * 64,
        candidate_manifest_sha256="1" * 64,
    )


def test_generic_migration_never_creates_positive_scope(migrated_database) -> None:
    with migrated_database.engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT state,scope_json,scope_sha256 FROM installation_ownership WHERE singleton=1"
        ).one()
    assert tuple(row) == ("unavailable", None, None)


def test_genesis_and_closure_share_actual_transaction_rollback(migrated_database) -> None:
    intent = fixture_intent()
    with UnitOfWork(migrated_database.engine) as tx:
        seed_genesis_in_tx(tx, intent)
        require_exact_genesis_in_tx(tx, intent)
        tx.commit()
    with UnitOfWork(migrated_database.engine) as tx:
        assert close_ownership_in_tx(
            tx,
            state="closed_enrolled",
            closure_id=str(UUID(int=20)),
            household_id=str(UUID(int=21)),
            subject_id=str(UUID(int=22)),
        )
        assert ownership_row_in_tx(tx)["state"] == "closed_enrolled"
    with UnitOfWork(migrated_database.engine) as tx:
        require_exact_genesis_in_tx(tx, intent)
        assert ownership_row_in_tx(tx)["revision"] == 1


def test_first_terminal_closure_preserves_original_scope_and_identity(migrated_database) -> None:
    intent = fixture_intent()
    original_id = str(UUID(int=30))
    with UnitOfWork(migrated_database.engine) as tx:
        seed_genesis_in_tx(tx, intent)
        close_ownership_in_tx(tx, state="closed_restore", closure_id=original_id)
        tx.commit()
    with UnitOfWork(migrated_database.engine) as tx:
        assert close_ownership_in_tx(tx, state="closed_failed", closure_id=str(UUID(int=31)))
        row = ownership_row_in_tx(tx)
        assert (row["state"], row["revision"], row["closure_id"]) == (
            "closed_restore",
            2,
            original_id,
        )
        assert row["scope_json"] == intent.canonical().decode()
        assert row["scope_sha256"] == intent.digest()
        with pytest.raises(PermissionError, match="ownership_genesis_unavailable"):
            require_exact_genesis_in_tx(tx, intent)


@pytest.mark.parametrize(
    "statement",
    [
        "DELETE FROM installation_ownership",
        "INSERT OR REPLACE INTO installation_ownership(singleton,revision,state) "
        "VALUES(1,0,'unavailable')",
        "UPDATE installation_ownership SET revision=3,state='unavailable',"
        "scope_json=NULL,scope_sha256=NULL,closure_id=NULL",
        "UPDATE installation_ownership SET revision=3,state='eligible',closure_id=NULL",
    ],
)
def test_sql_trigger_prevents_terminal_reset(migrated_database, statement: str) -> None:
    with UnitOfWork(migrated_database.engine) as tx:
        seed_genesis_in_tx(tx, fixture_intent())
        close_ownership_in_tx(tx, state="closed_restore", closure_id=str(UUID(int=40)))
        tx.commit()
    with UnitOfWork(migrated_database.engine) as tx:
        with pytest.raises(IntegrityError):
            tx.exec_driver_sql(statement)
        assert ownership_row_in_tx(tx)["state"] == "closed_restore"


@pytest.mark.parametrize(
    "column,value",
    [
        ("state", "eligible" + "x" * 100),
        ("revision", -1),
        ("scope_json", "x" * 8193),
        ("scope_sha256", "g" * 64),
        ("closure_id", str(UUID(int=0))),
    ],
)
def test_strict_reader_rejects_corrupt_stored_rows(migrated_database, column, value) -> None:
    with UnitOfWork(migrated_database.engine) as tx:
        seed_genesis_in_tx(tx, fixture_intent())
        tx.commit()
    with UnitOfWork(migrated_database.engine) as tx:
        tx.exec_driver_sql("DROP TRIGGER installation_ownership_transition")
        tx.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
        tx.exec_driver_sql(f"UPDATE installation_ownership SET {column}=?", (value,))
        with pytest.raises((PermissionError, ValueError)):
            ownership_row_in_tx(tx)
