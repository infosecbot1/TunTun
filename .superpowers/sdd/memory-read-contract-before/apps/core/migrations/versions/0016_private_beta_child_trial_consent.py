from __future__ import annotations

from alembic import op
from sqlalchemy.engine import Connection

revision = "0016_private_beta_child_trial_consent"
down_revision = "0015_owner_action_sessions"
branch_labels = None
depends_on = None

_OLD_PURPOSE_CHECK = (
    "CHECK (purpose IN "
    "('face','voice','personalization','cloud_stt','cloud_reasoning','cloud_tts',"
    "'web_search','child_durable_memory_v1'))"
)
_NEW_PURPOSE_CHECK = (
    "CHECK (purpose IN "
    "('face','voice','personalization','cloud_stt','cloud_reasoning','cloud_tts',"
    "'web_search','child_durable_memory_v1','private_beta_child_trial'))"
)
_CHILD_TRIAL_CHECK = (
    "CHECK (purpose!='private_beta_child_trial' OR "
    "(guardian_id IS NOT NULL AND guardian_generation IS NOT NULL "
    "AND guardian_generation >= 1 AND actor_id=guardian_id))"
)
_NEW_COMBINED_FRAGMENT = _NEW_PURPOSE_CHECK + ", \n\t" + _CHILD_TRIAL_CHECK


def upgrade() -> None:
    _rewrite_consent_schema(op.get_bind(), upgrading=True)


def downgrade() -> None:
    connection = op.get_bind()
    if (
        connection.exec_driver_sql(
            "SELECT 1 FROM consent_receipts WHERE purpose='private_beta_child_trial' LIMIT 1"
        ).first()
        is not None
    ):
        raise RuntimeError("private beta child trial consent downgrade refused")
    _rewrite_consent_schema(connection, upgrading=False)


def _rewrite_consent_schema(connection: Connection, *, upgrading: bool) -> None:
    current_sql = connection.exec_driver_sql(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='consent_receipts'"
    ).scalar_one_or_none()
    if not isinstance(current_sql, str) or not _has_expected_shape(
        current_sql,
        upgrading=upgrading,
    ):
        raise RuntimeError("consent_receipts purpose schema shape unexpected")
    updated_sql = (
        current_sql.replace(_OLD_PURPOSE_CHECK, _NEW_COMBINED_FRAGMENT, 1)
        if upgrading
        else current_sql.replace(_NEW_COMBINED_FRAGMENT, _OLD_PURPOSE_CHECK, 1)
    )
    schema_version = int(connection.exec_driver_sql("PRAGMA schema_version").scalar_one())
    connection.exec_driver_sql("PRAGMA writable_schema=ON")
    try:
        changed = connection.exec_driver_sql(
            "UPDATE sqlite_master SET sql=? WHERE type='table' AND name='consent_receipts'",
            (updated_sql,),
        ).rowcount
        if changed != 1:
            raise RuntimeError("consent_receipts schema rewrite row count unexpected")
        readback = connection.exec_driver_sql(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='consent_receipts'"
        ).scalar_one_or_none()
        if readback != updated_sql:
            raise RuntimeError("consent_receipts schema rewrite readback mismatch")
        connection.exec_driver_sql(f"PRAGMA schema_version={schema_version + 1}")
    finally:
        connection.exec_driver_sql("PRAGMA writable_schema=OFF")
        if int(connection.exec_driver_sql("PRAGMA writable_schema").scalar_one()) != 0:
            raise RuntimeError("consent_receipts writable_schema remained enabled")
    _require_sqlite_integrity(connection)


def _has_expected_shape(current_sql: str, *, upgrading: bool) -> bool:
    if upgrading:
        return (
            current_sql.count(_OLD_PURPOSE_CHECK) == 1
            and current_sql.count(_NEW_PURPOSE_CHECK) == 0
            and current_sql.count(_CHILD_TRIAL_CHECK) == 0
            and current_sql.count("private_beta_child_trial") == 0
        )
    return (
        current_sql.count(_NEW_COMBINED_FRAGMENT) == 1
        and current_sql.count(_OLD_PURPOSE_CHECK) == 0
        and current_sql.count(_NEW_PURPOSE_CHECK) == 1
        and current_sql.count(_CHILD_TRIAL_CHECK) == 1
        and current_sql.count("private_beta_child_trial") == 2
    )


def _require_sqlite_integrity(connection: Connection) -> None:
    integrity_rows = [
        tuple(row) for row in connection.exec_driver_sql("PRAGMA integrity_check").all()
    ]
    if integrity_rows != [("ok",)]:
        raise RuntimeError("sqlite integrity check failed after child trial consent schema change")
    if connection.exec_driver_sql("PRAGMA foreign_key_check").all() != []:
        raise RuntimeError(
            "sqlite foreign key check failed after child trial consent schema change"
        )
