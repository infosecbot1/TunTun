from __future__ import annotations

from alembic import op
from sqlalchemy.engine import Connection

revision = "0015_owner_action_sessions"
down_revision = "0014_argon2id_human_credentials"
branch_labels = None
depends_on = None

_SUBJECT_FK = "FOREIGN KEY(subject_id) REFERENCES subjects (id)"
_SESSION_FK = ", \n\tFOREIGN KEY(session_id) REFERENCES sessions (id)"
_TRIGGERS = (
    "action_proposals_admin_session_binding",
    "action_proposals_session_binding_immutable",
    "admin_sessions_action_binding_immutable",
)


def upgrade() -> None:
    connection = op.get_bind()
    connection.exec_driver_sql(
        "ALTER TABLE action_proposals ADD COLUMN admin_session_id VARCHAR(36) "
        "REFERENCES admin_sessions(id) "
        "CHECK (admin_session_id IS NULL OR "
        "(origin='admin' AND admin_session_id=session_id))"
    )
    connection.exec_driver_sql(
        "ALTER TABLE action_proposals ADD COLUMN conversation_session_id VARCHAR(36) "
        "GENERATED ALWAYS AS "
        "(CASE WHEN admin_session_id IS NULL THEN session_id ELSE NULL END) VIRTUAL "
        "REFERENCES sessions(id)"
    )
    _rewrite_session_fk(connection, upgrading=True)
    connection.exec_driver_sql(
        "CREATE TRIGGER action_proposals_admin_session_binding "
        "BEFORE INSERT ON action_proposals "
        "WHEN NEW.admin_session_id IS NOT NULL AND NOT EXISTS "
        "(SELECT 1 FROM admin_sessions WHERE id=NEW.admin_session_id "
        "AND household_id=NEW.household_id AND subject_id=NEW.subject_id) "
        "BEGIN SELECT RAISE(ABORT,'action proposal admin session binding mismatch'); END"
    )
    connection.exec_driver_sql(
        "CREATE TRIGGER action_proposals_session_binding_immutable "
        "BEFORE UPDATE OF session_id,admin_session_id,origin,household_id,subject_id "
        "ON action_proposals WHEN NEW.session_id IS NOT OLD.session_id "
        "OR NEW.admin_session_id IS NOT OLD.admin_session_id "
        "OR NEW.origin IS NOT OLD.origin OR NEW.household_id IS NOT OLD.household_id "
        "OR NEW.subject_id IS NOT OLD.subject_id "
        "BEGIN SELECT RAISE(ABORT,'action proposal session binding is immutable'); END"
    )
    connection.exec_driver_sql(
        "CREATE TRIGGER admin_sessions_action_binding_immutable "
        "BEFORE UPDATE OF household_id,subject_id ON admin_sessions "
        "WHEN (NEW.household_id IS NOT OLD.household_id OR NEW.subject_id IS NOT OLD.subject_id) "
        "AND EXISTS (SELECT 1 FROM action_proposals WHERE admin_session_id=OLD.id) "
        "BEGIN SELECT RAISE(ABORT,'referenced admin session binding is immutable'); END"
    )
    _require_sqlite_integrity(connection)


def downgrade() -> None:
    connection = op.get_bind()
    if (
        connection.exec_driver_sql(
            "SELECT 1 FROM action_proposals WHERE admin_session_id IS NOT NULL LIMIT 1"
        ).first()
        is not None
    ):
        raise RuntimeError("admin-backed action proposal downgrade refused")
    for trigger in _TRIGGERS:
        connection.exec_driver_sql(f"DROP TRIGGER {trigger}")
    _rewrite_session_fk(connection, upgrading=False)
    connection.exec_driver_sql("ALTER TABLE action_proposals DROP COLUMN conversation_session_id")
    connection.exec_driver_sql("ALTER TABLE action_proposals DROP COLUMN admin_session_id")
    _require_sqlite_integrity(connection)


def _rewrite_session_fk(connection: Connection, *, upgrading: bool) -> None:
    current_sql = connection.exec_driver_sql(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='action_proposals'"
    ).scalar_one()
    if not isinstance(current_sql, str):
        raise RuntimeError("action_proposals schema unavailable")
    if current_sql.count(_SUBJECT_FK) != 1 or current_sql.count(_SESSION_FK) != int(upgrading):
        raise RuntimeError("action_proposals session foreign key schema shape unexpected")
    updated_sql = (
        current_sql.replace(_SESSION_FK, "", 1)
        if upgrading
        else current_sql.replace(_SUBJECT_FK, _SUBJECT_FK + _SESSION_FK, 1)
    )
    schema_version = int(connection.exec_driver_sql("PRAGMA schema_version").scalar_one())
    # Preserve this heavily referenced parent table; a rebuild would disturb incoming FKs.
    connection.exec_driver_sql("PRAGMA writable_schema=ON")
    try:
        connection.exec_driver_sql(
            "UPDATE sqlite_master SET sql=? WHERE type='table' AND name='action_proposals'",
            (updated_sql,),
        )
        connection.exec_driver_sql(f"PRAGMA schema_version={schema_version + 1}")
    finally:
        connection.exec_driver_sql("PRAGMA writable_schema=OFF")


def _require_sqlite_integrity(connection: Connection) -> None:
    if [tuple(row) for row in connection.exec_driver_sql("PRAGMA integrity_check")] != [("ok",)]:
        raise RuntimeError("sqlite integrity check failed after action session schema change")
    if connection.exec_driver_sql("PRAGMA foreign_key_check").first() is not None:
        raise RuntimeError("sqlite foreign key check failed after action session schema change")
