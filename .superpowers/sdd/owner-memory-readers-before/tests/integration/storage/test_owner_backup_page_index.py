from __future__ import annotations

import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlcipher3 import dbapi2 as sqlcipher3  # type: ignore[import-untyped]
from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher

KEY = bytes(range(32))
OLD_REVISION = "0017_failed_backup_creation"
NEW_REVISION = "0018_owner_backup_page_index"
INDEX_NAME = "managed_backups_household_created_id"
HOUSEHOLD_ID = "00000000-0000-0000-0000-000000000101"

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

_FIRST_PAGE_QUERY = """SELECT backup_id, confirmation_label, state, integrity_state,
    created_at, completed_at, manifest_json, manifest_sha256, archive_id
    FROM managed_backups
    WHERE household_id=?
    ORDER BY created_at DESC, backup_id DESC
    LIMIT 101"""

_CURSOR_PAGE_QUERY = """SELECT backup_id, confirmation_label, state, integrity_state,
    created_at, completed_at, manifest_json, manifest_sha256, archive_id
    FROM managed_backups
    WHERE household_id=? AND (created_at, backup_id) < (?, ?)
    ORDER BY created_at DESC, backup_id DESC
    LIMIT 101"""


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
        "household_id": HOUSEHOLD_ID,
        "proposal_id": f"10000000-0000-0000-0000-{suffix}",
        "create_idempotency_key": f"20000000-0000-0000-0000-{suffix}",
        "recipient_key_id": "synthetic-recipient-v1",
        "path": f"/synthetic/backup-{number}.tuntun",
        "confirmation_label": "synthetic-complete",
        "manifest_json": "{}",
        "manifest_sha256": "a" * 64,
        "archive_id": f"{number:032x}",
        "state": "available",
        "integrity_state": "not_verified",
        "created_at": f"2026-09-20T01:02:{number:02d}.000004Z",
        "completed_at": "2026-09-20T02:02:03.000004Z",
        "verified_at": None,
        "content_indexed_at": None,
        "restore_run_id": None,
        "restore_started_at": None,
        "restored_at": None,
        "last_error": None,
    }
    row.update(overrides)
    return row


def _incomplete_failed_row(number: int) -> dict[str, object]:
    return _backup_row(
        number,
        confirmation_label=None,
        manifest_json=None,
        manifest_sha256=None,
        archive_id=None,
        state="failed",
        integrity_state="failed",
        completed_at="2026-09-20T02:02:03.000004Z",
        last_error="synthetic creation failure",
    )


def _table_schema(db: sqlcipher3.Connection, table: str) -> str:
    value = db.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)
    ).fetchone()[0]
    assert isinstance(value, str)
    return value


def _foreign_keys(db: sqlcipher3.Connection, table: str) -> list[tuple[object, ...]]:
    return db.execute(f"PRAGMA foreign_key_list('{table}')").fetchall()


def _index_sql(db: sqlcipher3.Connection) -> str | None:
    row = db.execute(
        "SELECT sql FROM sqlite_master WHERE type='index' AND name=?", (INDEX_NAME,)
    ).fetchone()
    return None if row is None else str(row[0])


def _assert_page_plan_uses_composite_index(
    db: sqlcipher3.Connection,
    query: str,
    parameters: tuple[str, ...],
) -> None:
    plan = db.execute("EXPLAIN QUERY PLAN " + query, parameters).fetchall()
    plan_details = [str(row[3]) for row in plan]
    assert any(
        detail.startswith(f"SEARCH managed_backups USING INDEX {INDEX_NAME} ")
        for detail in plan_details
    )
    assert not any("TEMP B-TREE" in detail for detail in plan_details)


def _assert_integrity(db: sqlcipher3.Connection) -> None:
    assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_upgrade_adds_composite_index_without_changing_rows_schema_or_foreign_keys(
    tmp_path: Path,
) -> None:
    path = _private_path(tmp_path, "owner-backup-page-index-upgrade.db")
    config = _config(path)
    command.upgrade(config, OLD_REVISION)
    available = _backup_row(1)
    incomplete_failed = _incomplete_failed_row(2)
    db = open_sqlcipher(path, KEY)
    try:
        db.execute(_INSERT_BACKUP, available)
        db.execute(_INSERT_BACKUP, incomplete_failed)
        db.execute(
            "INSERT INTO managed_backup_profile_index "
            "(backup_id,profile_id,evidence_sha256,indexed_at) VALUES(?,?,?,?)",
            (
                available["backup_id"],
                "30000000-0000-0000-0000-000000000001",
                "b" * 64,
                "2026-09-20T03:02:03.000004Z",
            ),
        )
        db.commit()
        rows_before = db.execute("SELECT * FROM managed_backups ORDER BY backup_id").fetchall()
        children_before = db.execute(
            "SELECT * FROM managed_backup_profile_index ORDER BY backup_id,profile_id"
        ).fetchall()
        schemas_before = {
            table: _table_schema(db, table)
            for table in ("managed_backups", "managed_backup_profile_index")
        }
        foreign_keys_before = _foreign_keys(db, "managed_backup_profile_index")
        assert _index_sql(db) is None
    finally:
        db.close()

    command.upgrade(config, NEW_REVISION)
    db = open_sqlcipher(path, KEY)
    try:
        assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [(NEW_REVISION,)]
        assert db.execute("SELECT * FROM managed_backups ORDER BY backup_id").fetchall() == (
            rows_before
        )
        assert (
            db.execute(
                "SELECT * FROM managed_backup_profile_index ORDER BY backup_id,profile_id"
            ).fetchall()
            == children_before
        )
        assert {
            table: _table_schema(db, table)
            for table in ("managed_backups", "managed_backup_profile_index")
        } == schemas_before
        assert _foreign_keys(db, "managed_backup_profile_index") == foreign_keys_before
        assert _index_sql(db) == (
            "CREATE INDEX managed_backups_household_created_id "
            "ON managed_backups (household_id, created_at DESC, backup_id DESC)"
        )
        _assert_page_plan_uses_composite_index(db, _FIRST_PAGE_QUERY, (HOUSEHOLD_ID,))
        _assert_page_plan_uses_composite_index(
            db,
            _CURSOR_PAGE_QUERY,
            (
                HOUSEHOLD_ID,
                str(available["created_at"]),
                str(available["backup_id"]),
            ),
        )
        _assert_integrity(db)
    finally:
        db.close()


def test_downgrade_and_reupgrade_only_remove_and_restore_page_index(
    tmp_path: Path,
) -> None:
    path = _private_path(tmp_path, "owner-backup-page-index-roundtrip.db")
    config = _config(path)
    command.upgrade(config, NEW_REVISION)
    db = open_sqlcipher(path, KEY)
    try:
        db.execute(_INSERT_BACKUP, _backup_row(3))
        db.execute(_INSERT_BACKUP, _incomplete_failed_row(4))
        db.commit()
        rows_before = db.execute("SELECT * FROM managed_backups ORDER BY backup_id").fetchall()
        schema_before = _table_schema(db, "managed_backups")
        foreign_keys_before = _foreign_keys(db, "managed_backup_profile_index")
        assert _index_sql(db) is not None
    finally:
        db.close()

    command.downgrade(config, OLD_REVISION)
    db = open_sqlcipher(path, KEY)
    try:
        assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [(OLD_REVISION,)]
        assert _index_sql(db) is None
        assert db.execute("SELECT * FROM managed_backups ORDER BY backup_id").fetchall() == (
            rows_before
        )
        assert _table_schema(db, "managed_backups") == schema_before
        assert _foreign_keys(db, "managed_backup_profile_index") == foreign_keys_before
        _assert_integrity(db)
    finally:
        db.close()

    command.upgrade(config, NEW_REVISION)
    db = open_sqlcipher(path, KEY)
    try:
        assert _index_sql(db) is not None
        assert db.execute("SELECT * FROM managed_backups ORDER BY backup_id").fetchall() == (
            rows_before
        )
        assert _table_schema(db, "managed_backups") == schema_before
        assert _foreign_keys(db, "managed_backup_profile_index") == foreign_keys_before
        _assert_integrity(db)
    finally:
        db.close()
