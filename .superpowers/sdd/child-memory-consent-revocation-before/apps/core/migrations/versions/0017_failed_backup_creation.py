from __future__ import annotations

from alembic import op
from sqlalchemy.engine import Connection

revision = "0017_failed_backup_creation"
down_revision = "0016_private_beta_child_trial_consent"
branch_labels = None
depends_on = None

_OLD_STATE_CHECK = (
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
_NEW_STATE_CHECK = _OLD_STATE_CHECK[:-1] + " OR " + _FAILED_CREATION_ALTERNATIVE + ")"


def upgrade() -> None:
    _rewrite_managed_backups_schema(op.get_bind(), upgrading=True)


def downgrade() -> None:
    connection = op.get_bind()
    if (
        connection.exec_driver_sql(
            "SELECT 1 FROM managed_backups WHERE state='failed' AND manifest_json IS NULL LIMIT 1"
        ).first()
        is not None
    ):
        raise RuntimeError("failed backup creation downgrade refused")
    _rewrite_managed_backups_schema(connection, upgrading=False)


def _rewrite_managed_backups_schema(
    connection: Connection,
    *,
    upgrading: bool,
) -> None:
    current_sql = connection.exec_driver_sql(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='managed_backups'"
    ).scalar_one_or_none()
    if not isinstance(current_sql, str) or not _has_expected_shape(
        current_sql,
        upgrading=upgrading,
    ):
        raise RuntimeError("managed_backups state schema shape unexpected")
    updated_sql = (
        current_sql.replace(_OLD_STATE_CHECK, _NEW_STATE_CHECK, 1)
        if upgrading
        else current_sql.replace(_NEW_STATE_CHECK, _OLD_STATE_CHECK, 1)
    )
    schema_version = int(connection.exec_driver_sql("PRAGMA schema_version").scalar_one())
    connection.exec_driver_sql("PRAGMA writable_schema=ON")
    try:
        changed = connection.exec_driver_sql(
            "UPDATE sqlite_master SET sql=? WHERE type='table' AND name='managed_backups'",
            (updated_sql,),
        ).rowcount
        if changed != 1:
            raise RuntimeError("managed_backups schema rewrite row count unexpected")
        readback = connection.exec_driver_sql(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='managed_backups'"
        ).scalar_one_or_none()
        if readback != updated_sql:
            raise RuntimeError("managed_backups schema rewrite readback mismatch")
        connection.exec_driver_sql(f"PRAGMA schema_version={schema_version + 1}")
    finally:
        connection.exec_driver_sql("PRAGMA writable_schema=OFF")
        if int(connection.exec_driver_sql("PRAGMA writable_schema").scalar_one()) != 0:
            raise RuntimeError("managed_backups writable_schema remained enabled")
    _require_sqlite_integrity(connection)


def _has_expected_shape(current_sql: str, *, upgrading: bool) -> bool:
    if upgrading:
        return (
            current_sql.count(_OLD_STATE_CHECK) == 1
            and current_sql.count(_NEW_STATE_CHECK) == 0
            and current_sql.count(_FAILED_CREATION_ALTERNATIVE) == 0
        )
    return (
        current_sql.count(_NEW_STATE_CHECK) == 1
        and current_sql.count(_OLD_STATE_CHECK) == 0
        and current_sql.count(_FAILED_CREATION_ALTERNATIVE) == 1
    )


def _require_sqlite_integrity(connection: Connection) -> None:
    integrity_rows = [
        tuple(row) for row in connection.exec_driver_sql("PRAGMA integrity_check").all()
    ]
    if integrity_rows != [("ok",)]:
        raise RuntimeError(
            "sqlite integrity check failed after failed backup creation schema change"
        )
    if connection.exec_driver_sql("PRAGMA foreign_key_check").all() != []:
        raise RuntimeError(
            "sqlite foreign key check failed after failed backup creation schema change"
        )
