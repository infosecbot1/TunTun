from __future__ import annotations

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import Connection
from sqlcipher3 import dbapi2 as sqlcipher3  # type: ignore[import-untyped]
from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher

KEY = bytes(range(32))
OLD_REVISION = "0016_private_beta_child_trial_consent"
NEW_REVISION = "0017_failed_backup_creation"
TIMESTAMP = "2026-09-20T01:02:03.000004Z"

_OLD_STATE_FRAGMENT = (
    "CHECK ((state='creating' AND manifest_json IS NULL AND manifest_sha256 IS NULL "
    "AND archive_id IS NULL AND completed_at IS NULL) OR (state<>'creating' "
    "AND manifest_json IS NOT NULL AND manifest_sha256 IS NOT NULL "
    "AND archive_id IS NOT NULL AND completed_at IS NOT NULL))"
)
_FAILED_CREATION_ALTERNATIVE = (
    "(state='failed' AND integrity_state='failed' AND manifest_json IS NULL "
    "AND manifest_sha256 IS NULL AND archive_id IS NULL AND completed_at IS NOT NULL "
    "AND confirmation_label IS NULL AND verified_at IS NULL AND content_indexed_at IS NULL "
    "AND restore_run_id IS NULL AND restore_started_at IS NULL AND restored_at IS NULL)"
)

_INSERT_BACKUP = """INSERT INTO managed_backups
    (backup_id,household_id,proposal_id,create_idempotency_key,recipient_key_id,path,
     confirmation_label,manifest_json,manifest_sha256,archive_id,state,integrity_state,
     created_at,completed_at,verified_at,content_indexed_at,restore_run_id,
     restore_started_at,restored_at,last_error)
    VALUES
    (:backup_id,:household_id,:proposal_id,:create_idempotency_key,:recipient_key_id,:path,
     :confirmation_label,:manifest_json,:manifest_sha256,:archive_id,:state,:integrity_state,
     :created_at,:completed_at,:verified_at,:content_indexed_at,:restore_run_id,
     :restore_started_at,:restored_at,:last_error)"""


def _private_path(tmp_path: Path, name: str) -> Path:
    root = Path(os.path.realpath(tmp_path)) / "private"
    root.mkdir(mode=0o700, exist_ok=True)
    root.chmod(0o700)
    return root / name


def _config(path: Path) -> Config:
    config = Config("apps/core/alembic.ini")
    config.attributes["sqlcipher_path"] = path
    config.attributes["sqlcipher_key"] = KEY
    return config


def _backup_row(number: int, **overrides: object) -> dict[str, object]:
    suffix = f"{number:012d}"
    row: dict[str, object] = {
        "backup_id": f"00000000-0000-0000-0000-{suffix}",
        "household_id": "00000000-0000-0000-0000-000000000101",
        "proposal_id": f"10000000-0000-0000-0000-{suffix}",
        "create_idempotency_key": f"20000000-0000-0000-0000-{suffix}",
        "recipient_key_id": "synthetic-recipient-v1",
        "path": f"/synthetic/backup-{number}.tuntun",
        "confirmation_label": None,
        "manifest_json": None,
        "manifest_sha256": None,
        "archive_id": None,
        "state": "creating",
        "integrity_state": "not_verified",
        "created_at": TIMESTAMP,
        "completed_at": None,
        "verified_at": None,
        "content_indexed_at": None,
        "restore_run_id": None,
        "restore_started_at": None,
        "restored_at": None,
        "last_error": None,
    }
    row.update(overrides)
    return row


def _completed_row(number: int) -> dict[str, object]:
    return _backup_row(
        number,
        confirmation_label="synthetic-complete",
        manifest_json="{}",
        manifest_sha256="a" * 64,
        archive_id="b" * 32,
        state="available",
        integrity_state="not_verified",
        completed_at=TIMESTAMP,
    )


def _schema(db: sqlcipher3.Connection) -> str:
    value = db.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='managed_backups'"
    ).fetchone()[0]
    assert isinstance(value, str)
    return value


def _schema_version(db: sqlcipher3.Connection) -> int:
    return int(db.execute("PRAGMA schema_version").fetchone()[0])


def _index_definitions(db: sqlcipher3.Connection) -> list[tuple[object, ...]]:
    return db.execute(
        "SELECT name,sql FROM sqlite_master "
        "WHERE type='index' AND tbl_name='managed_backups' ORDER BY name"
    ).fetchall()


def _assert_integrity(db: sqlcipher3.Connection) -> None:
    assert db.execute("PRAGMA writable_schema").fetchone() == (0,)
    assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_upgrade_preserves_completed_rows_children_and_indexes_and_allows_failure(
    tmp_path: Path,
) -> None:
    path = _private_path(tmp_path, "failed-creation-upgrade.db")
    config = _config(path)
    command.upgrade(config, OLD_REVISION)
    creating = _backup_row(1)
    completed = _completed_row(2)
    db = open_sqlcipher(path, KEY)
    try:
        db.execute(_INSERT_BACKUP, creating)
        db.execute(_INSERT_BACKUP, completed)
        db.execute(
            "INSERT INTO managed_backup_profile_index "
            "(backup_id,profile_id,evidence_sha256,indexed_at) VALUES(?,?,?,?)",
            (
                completed["backup_id"],
                "30000000-0000-0000-0000-000000000002",
                "c" * 64,
                TIMESTAMP,
            ),
        )
        db.commit()
        old_schema = _schema(db)
        indexes_before = _index_definitions(db)
        with pytest.raises(sqlcipher3.IntegrityError):
            db.execute(
                "UPDATE managed_backups SET state='failed',integrity_state='failed',"
                "completed_at=?,last_error=? WHERE backup_id=?",
                (TIMESTAMP, "synthetic creation failure", creating["backup_id"]),
            )
        db.rollback()
        rows_before = db.execute("SELECT * FROM managed_backups ORDER BY backup_id").fetchall()
        children_before = db.execute(
            "SELECT * FROM managed_backup_profile_index ORDER BY backup_id,profile_id"
        ).fetchall()
        schema_version_before = _schema_version(db)
    finally:
        db.close()

    command.upgrade(config, NEW_REVISION)
    db = open_sqlcipher(path, KEY)
    try:
        assert _schema(db) == old_schema.replace(
            _OLD_STATE_FRAGMENT,
            _OLD_STATE_FRAGMENT[:-1] + " OR " + _FAILED_CREATION_ALTERNATIVE + ")",
            1,
        )
        assert (
            db.execute("SELECT * FROM managed_backups ORDER BY backup_id").fetchall() == rows_before
        )
        assert (
            db.execute(
                "SELECT * FROM managed_backup_profile_index ORDER BY backup_id,profile_id"
            ).fetchall()
            == children_before
        )
        assert _index_definitions(db) == indexes_before
        assert _schema_version(db) == schema_version_before + 1
        db.execute(
            "UPDATE managed_backups SET state='failed',integrity_state='failed',"
            "completed_at=?,last_error=? WHERE backup_id=?",
            (TIMESTAMP, "synthetic creation failure", creating["backup_id"]),
        )
        db.commit()
        assert db.execute(
            "SELECT state,integrity_state,manifest_json,completed_at,last_error "
            "FROM managed_backups WHERE backup_id=?",
            (creating["backup_id"],),
        ).fetchone() == (
            "failed",
            "failed",
            None,
            TIMESTAMP,
            "synthetic creation failure",
        )
        _assert_integrity(db)
    finally:
        db.close()


@pytest.mark.parametrize(
    "mutation",
    [
        {"integrity_state": "not_verified"},
        {"manifest_json": "{}"},
        {"manifest_sha256": "a" * 64},
        {"archive_id": "b" * 32},
        {"completed_at": None},
        {"confirmation_label": "not-confirmed"},
        {"verified_at": TIMESTAMP},
        {"content_indexed_at": TIMESTAMP},
        {"restore_run_id": "40000000-0000-0000-0000-000000000001"},
        {"restore_started_at": TIMESTAMP},
        {"restored_at": TIMESTAMP},
    ],
)
def test_failed_creation_rejects_partial_metadata_or_false_claims(
    tmp_path: Path,
    mutation: dict[str, object],
) -> None:
    path = _private_path(tmp_path, "failed-creation-invalid.db")
    command.upgrade(_config(path), NEW_REVISION)
    db = open_sqlcipher(path, KEY)
    try:
        invalid = (
            _backup_row(
                10,
                state="failed",
                integrity_state="failed",
                completed_at=TIMESTAMP,
                last_error="synthetic creation failure",
            )
            | mutation
        )
        with pytest.raises(sqlcipher3.IntegrityError):
            db.execute(_INSERT_BACKUP, invalid)
        db.rollback()
        assert db.execute("SELECT count(*) FROM managed_backups").fetchone() == (0,)
        _assert_integrity(db)
    finally:
        db.close()


def test_downgrade_without_failed_creation_rows_restores_old_check(
    tmp_path: Path,
) -> None:
    path = _private_path(tmp_path, "failed-creation-downgrade.db")
    config = _config(path)
    command.upgrade(config, NEW_REVISION)
    completed = _completed_row(20)
    db = open_sqlcipher(path, KEY)
    try:
        db.execute(_INSERT_BACKUP, completed)
        db.commit()
        indexes_before = _index_definitions(db)
        new_schema = _schema(db)
    finally:
        db.close()

    command.downgrade(config, OLD_REVISION)
    db = open_sqlcipher(path, KEY)
    try:
        assert _schema(db) == new_schema.replace(
            _OLD_STATE_FRAGMENT[:-1] + " OR " + _FAILED_CREATION_ALTERNATIVE + ")",
            _OLD_STATE_FRAGMENT,
            1,
        )
        assert _index_definitions(db) == indexes_before
        assert db.execute(
            "SELECT state,manifest_json FROM managed_backups WHERE backup_id=?",
            (completed["backup_id"],),
        ).fetchone() == ("available", "{}")
        with pytest.raises(sqlcipher3.IntegrityError):
            db.execute(
                _INSERT_BACKUP,
                _backup_row(
                    21,
                    state="failed",
                    integrity_state="failed",
                    completed_at=TIMESTAMP,
                ),
            )
        db.rollback()
        _assert_integrity(db)
    finally:
        db.close()


def test_downgrade_refuses_failed_creation_rows_without_mutation(
    tmp_path: Path,
) -> None:
    path = _private_path(tmp_path, "failed-creation-downgrade-refusal.db")
    config = _config(path)
    command.upgrade(config, NEW_REVISION)
    failed = _backup_row(
        30,
        state="failed",
        integrity_state="failed",
        completed_at=TIMESTAMP,
        last_error="synthetic creation failure",
    )
    db = open_sqlcipher(path, KEY)
    try:
        db.execute(_INSERT_BACKUP, failed)
        db.commit()
        schema_before = _schema(db)
        schema_version_before = _schema_version(db)
        indexes_before = _index_definitions(db)
    finally:
        db.close()

    with pytest.raises(RuntimeError, match="failed backup creation downgrade refused"):
        command.downgrade(config, OLD_REVISION)

    db = open_sqlcipher(path, KEY)
    try:
        assert _schema(db) == schema_before
        assert _schema_version(db) == schema_version_before
        assert _index_definitions(db) == indexes_before
        assert db.execute("SELECT state FROM managed_backups").fetchall() == [("failed",)]
        assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [(NEW_REVISION,)]
        _assert_integrity(db)
    finally:
        db.close()


def test_upgrade_foreign_key_failure_rolls_back_schema_and_revision(
    tmp_path: Path,
) -> None:
    path = _private_path(tmp_path, "failed-creation-fk-rollback.db")
    config = _config(path)
    command.upgrade(config, OLD_REVISION)
    db = open_sqlcipher(path, KEY)
    try:
        db.execute("PRAGMA foreign_keys=OFF")
        db.execute(
            "INSERT INTO managed_backup_profile_index "
            "(backup_id,profile_id,evidence_sha256,indexed_at) VALUES(?,?,?,?)",
            (
                "00000000-0000-0000-0000-000000000099",
                "30000000-0000-0000-0000-000000000099",
                "c" * 64,
                TIMESTAMP,
            ),
        )
        db.commit()
        schema_before = _schema(db)
        schema_version_before = _schema_version(db)
    finally:
        db.close()

    with pytest.raises(
        RuntimeError,
        match="sqlite foreign key check failed after failed backup creation schema change",
    ):
        command.upgrade(config, NEW_REVISION)

    db = open_sqlcipher(path, KEY)
    try:
        assert _schema(db) == schema_before
        assert _schema_version(db) == schema_version_before
        assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [(OLD_REVISION,)]
        assert db.execute("PRAGMA writable_schema").fetchone() == (0,)
    finally:
        db.close()


def test_upgrade_integrity_failure_rolls_back_schema_and_revision(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = _private_path(tmp_path, "failed-creation-integrity-rollback.db")
    config = _config(path)
    command.upgrade(config, OLD_REVISION)
    db = open_sqlcipher(path, KEY)
    schema_before = _schema(db)
    schema_version_before = _schema_version(db)
    db.close()
    original = Connection.exec_driver_sql

    class _SyntheticRows:
        def all(self) -> list[tuple[str]]:
            return [("synthetic-integrity-failure",)]

    def injected(self, statement, parameters=None, execution_options=None):
        if statement == "PRAGMA integrity_check":
            return _SyntheticRows()
        return original(self, statement, parameters, execution_options)

    monkeypatch.setattr(Connection, "exec_driver_sql", injected)
    with pytest.raises(
        RuntimeError,
        match="sqlite integrity check failed after failed backup creation schema change",
    ):
        command.upgrade(config, NEW_REVISION)

    db = open_sqlcipher(path, KEY)
    try:
        assert _schema(db) == schema_before
        assert _schema_version(db) == schema_version_before
        assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [(OLD_REVISION,)]
        assert db.execute("PRAGMA writable_schema").fetchone() == (0,)
    finally:
        db.close()
