from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest
from alembic import command
from sqlalchemy.exc import IntegrityError
from sqlcipher3 import dbapi2 as sqlcipher3  # type: ignore[import-untyped]
from tuntun_core.adapters.sqlcipher.action_repositories import action_repository_facades
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine

from tests.integration.actions.test_action_repository import _persisted
from tests.integration.storage.conftest import MigratedDatabase
from tests.integration.storage.test_migrations import (
    KEY,
    _config,
    _owner_auth_uuid,
    _private_path,
    _seed_0007_admin_session,
    _seed_0008_action_proposal,
    _seed_0008_action_receipt,
    _seed_0008_external_claim,
)


def _seed(database: MigratedDatabase) -> None:
    db = open_sqlcipher(database.path, database.key)
    try:
        _seed_0007_admin_session(db, access_mode="loopback")
    finally:
        db.close()


def _candidate(**changes):
    created_at = datetime(2026, 9, 4, 12, 0, tzinfo=UTC)
    candidate = _persisted(
        UUID(_owner_auth_uuid(9101)),
        UUID(_owner_auth_uuid(9102)),
        UUID(_owner_auth_uuid(9103)),
        created_at=created_at,
        expires_at=created_at + timedelta(minutes=5),
    )
    return _replace_candidate(candidate, origin="admin", subject_authority_generation=1, **changes)


def _replace_candidate(candidate, **changes):
    provenance_changes = {
        key: value
        for key, value in changes.items()
        if key in {"origin", "household_id", "subject_id", "session_id"}
    }
    if "subject_id" in changes:
        provenance_changes["actor_subject_id"] = changes["subject_id"]
    return replace(
        candidate, provenance=candidate.provenance.model_copy(update=provenance_changes), **changes
    )


@pytest.mark.asyncio
async def test_admin_only_session_round_trips_without_conversation(migrated_database):
    _seed(migrated_database)
    with migrated_database.engine.begin() as connection:
        connection.exec_driver_sql("DELETE FROM sessions")
        connection.exec_driver_sql("DELETE FROM devices")
    candidate = _candidate()
    factory = AsyncUnitOfWorkFactory(migrated_database.engine, action_repository_facades())
    try:
        async with factory() as uow:
            await uow.action_proposals.insert(candidate, now=candidate.created_at)
            assert await uow.action_proposals.lock(candidate.proposal_id) == candidate
            await uow.commit()
        with migrated_database.engine.connect() as connection:
            assert connection.exec_driver_sql("SELECT count(*) FROM sessions").scalar_one() == 0
            assert tuple(
                connection.exec_driver_sql(
                    "SELECT session_id,admin_session_id,conversation_session_id "
                    "FROM action_proposals"
                ).one()
            ) == (str(candidate.session_id), str(candidate.session_id), None)
            assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("mismatch", ["household", "actor", "origin", "missing"])
async def test_adapter_rejects_admin_session_binding_mismatch(migrated_database, mismatch):
    _seed(migrated_database)
    candidate = _candidate()
    if mismatch == "household":
        candidate = _replace_candidate(candidate, household_id=UUID(int=9991))
        with migrated_database.engine.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO households SELECT ?,display_label_ciphertext,timezone,created_at "
                "FROM households",
                (str(candidate.household_id),),
            )
    elif mismatch == "actor":
        candidate = _replace_candidate(
            candidate, subject_id=None, subject_authority_generation=None
        )
    elif mismatch == "origin":
        candidate = _replace_candidate(candidate, origin="local")
    else:
        candidate = _replace_candidate(candidate, session_id=UUID(int=9992))
    factory = AsyncUnitOfWorkFactory(migrated_database.engine, action_repository_facades())
    try:
        async with factory() as uow:
            error = IntegrityError if mismatch == "origin" else PermissionError
            reason = (
                "current_owner_authority_required"
                if mismatch == "missing"
                else "admin_session_proposal_mismatch"
            )
            with pytest.raises(error, match=None if mismatch == "origin" else f"^{reason}$"):
                await uow.action_proposals.insert(candidate, now=candidate.created_at)
            await uow.rollback()
    finally:
        await factory.aclose()


def _raw_admin_values(database: MigratedDatabase) -> dict[str, object]:
    _seed(database)
    db = open_sqlcipher(database.path, database.key)
    try:
        proposal_id, _ = _seed_0008_action_proposal(db, sequence=1)
        cursor = db.execute("SELECT * FROM action_proposals WHERE id=?", (proposal_id,))
        values = dict(
            zip((column[0] for column in cursor.description), cursor.fetchone(), strict=True)
        )
        db.execute("DELETE FROM action_proposals WHERE id=?", (proposal_id,))
        db.commit()
    finally:
        db.close()
    values.pop("conversation_session_id", None)
    values["session_id"] = _owner_auth_uuid(9103)
    values["admin_session_id"] = _owner_auth_uuid(9103)
    return values


def _insert_raw(connection, values):
    connection.exec_driver_sql(
        f"INSERT INTO action_proposals ({','.join(values)}) "
        f"VALUES ({','.join('?' for _ in values)})",
        tuple(values.values()),
    )


@pytest.mark.parametrize("mismatch", ["household", "actor", "origin", "logical_id", "missing"])
def test_database_rejects_admin_binding_mismatch(migrated_database, mismatch):
    values = _raw_admin_values(migrated_database)
    with migrated_database.engine.begin() as connection:
        if mismatch == "household":
            values["household_id"] = _owner_auth_uuid(9991)
            connection.exec_driver_sql(
                "INSERT INTO households SELECT ?,display_label_ciphertext,timezone,created_at "
                "FROM households",
                (values["household_id"],),
            )
        elif mismatch == "actor":
            values["subject_id"] = None
            values["subject_authority_generation"] = None
        elif mismatch == "origin":
            values["origin"] = "local"
        elif mismatch == "logical_id":
            values["session_id"] = _owner_auth_uuid(9105)
        else:
            values["session_id"] = values["admin_session_id"] = _owner_auth_uuid(9992)
        with pytest.raises(IntegrityError):
            _insert_raw(connection, values)


@pytest.mark.parametrize("branch", ["admin", "conversation"])
def test_session_branch_immutable_and_parent_protected(migrated_database, branch):
    values = _raw_admin_values(migrated_database)
    if branch == "conversation":
        values["session_id"] = _owner_auth_uuid(9105)
        values["admin_session_id"] = None
    with migrated_database.engine.begin() as connection:
        _insert_raw(connection, values)
        for assignment, parameters in (
            ("session_id=?", (_owner_auth_uuid(9105 if branch == "admin" else 9103),)),
            ("admin_session_id=?", (None if branch == "admin" else _owner_auth_uuid(9103),)),
            ("origin='local'", ()),
            ("subject_id=NULL,subject_authority_generation=NULL", ()),
            ("household_id=?", (_owner_auth_uuid(9991),)),
        ):
            with pytest.raises(
                IntegrityError, match="action proposal session binding is immutable"
            ):
                connection.exec_driver_sql(f"UPDATE action_proposals SET {assignment}", parameters)
        table = "admin_sessions" if branch == "admin" else "sessions"
        with pytest.raises(IntegrityError):
            connection.exec_driver_sql(f"DELETE FROM {table}")
        if branch == "admin":
            with pytest.raises(
                IntegrityError, match="referenced admin session binding is immutable"
            ):
                connection.exec_driver_sql(
                    "UPDATE admin_sessions SET subject_id=?", (_owner_auth_uuid(9991),)
                )
        connection.exec_driver_sql("UPDATE action_proposals SET status='expired'")
        assert (
            connection.exec_driver_sql("SELECT status FROM action_proposals").scalar_one()
            == "expired"
        )
        assert connection.exec_driver_sql("PRAGMA integrity_check").all() == [("ok",)]
        assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []


def test_upgrade_and_downgrade_preserve_legacy_and_incoming_rows(tmp_path: Path):
    path = _private_path(tmp_path, "owner-session-preservation.db")
    config = _config(path)
    command.upgrade(config, "0014_argon2id_human_credentials")
    db = open_sqlcipher(path, KEY)
    try:
        _seed_0007_admin_session(db, access_mode="loopback")
        proposal_id, idempotency_key = _seed_0008_action_proposal(db, sequence=1)
        _seed_0008_external_claim(db, sequence=1, proposal_id=proposal_id)
        _seed_0008_action_receipt(
            db, sequence=1, proposal_id=proposal_id, idempotency_key=idempotency_key
        )
        tables = ("action_proposals", "action_receipts", "action_execution_claims")
        before = {table: db.execute(f"SELECT * FROM {table}").fetchall() for table in tables}
        columns = [row[1] for row in db.execute("PRAGMA table_info(action_proposals)")]
        original_schema = db.execute(
            "SELECT sql FROM sqlite_master WHERE name='action_proposals'"
        ).fetchone()[0]
        db.commit()
    finally:
        db.close()
    command.upgrade(config, "0023_search_status_lifecycle")
    db = open_sqlcipher(path, KEY)
    try:
        assert db.execute(
            "SELECT admin_session_id,conversation_session_id FROM action_proposals"
        ).fetchall() == [(None, _owner_auth_uuid(9105))]
        assert (
            db.execute(f"SELECT {','.join(columns)} FROM action_proposals").fetchall()
            == before["action_proposals"]
        )
        for table in tables[1:]:
            assert db.execute(f"SELECT * FROM {table}").fetchall() == before[table]
        with pytest.raises(sqlcipher3.IntegrityError):
            db.execute("DELETE FROM sessions")
    finally:
        db.close()
    command.downgrade(config, "0014_argon2id_human_credentials")
    db = open_sqlcipher(path, KEY)
    try:
        for table in tables:
            assert db.execute(f"SELECT * FROM {table}").fetchall() == before[table]
        assert (
            db.execute("SELECT sql FROM sqlite_master WHERE name='action_proposals'").fetchone()[0]
            == original_schema
        )
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        db.close()


def test_downgrade_refuses_admin_backed_proposals(tmp_path: Path):
    path = _private_path(tmp_path, "owner-session-downgrade-refusal.db")
    command.upgrade(_config(path), "0021_child_memory_locators")
    database = MigratedDatabase(create_sqlcipher_engine(path, KEY), path, KEY)
    try:
        values = _raw_admin_values(database)
        with database.engine.begin() as connection:
            _insert_raw(connection, values)
        with pytest.raises(RuntimeError, match="admin-backed action proposal downgrade refused"):
            command.downgrade(_config(path), "0014_argon2id_human_credentials")
        with database.engine.connect() as connection:
            assert connection.exec_driver_sql(
                "SELECT admin_session_id FROM action_proposals"
            ).scalar_one() == _owner_auth_uuid(9103)
            assert (
                connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
                == "0021_child_memory_locators"
            )
            assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []
    finally:
        database.engine.dispose()
