from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.schema import SchemaItem

revision = "0022_owner_approval_evidence"
down_revision = "0021_child_memory_locators"
branch_labels = None
depends_on = None


def _uuid_check() -> sa.CheckConstraint:
    return sa.CheckConstraint(
        "typeof(request_id)='text' AND length(request_id)=36 "
        "AND length(CAST(request_id AS BLOB))=36 "
        "AND substr(request_id,1,8) NOT GLOB '*[^0-9a-f]*' "
        "AND substr(request_id,9,1)='-' "
        "AND substr(request_id,10,4) NOT GLOB '*[^0-9a-f]*' "
        "AND substr(request_id,14,1)='-' "
        "AND substr(request_id,15,4) NOT GLOB '*[^0-9a-f]*' "
        "AND substr(request_id,19,1)='-' "
        "AND substr(request_id,20,4) NOT GLOB '*[^0-9a-f]*' "
        "AND substr(request_id,24,1)='-' "
        "AND substr(request_id,25,12) NOT GLOB '*[^0-9a-f]*'"
    )


def _create_evidence_table(source: str, *, event: bool) -> None:
    request_table = f"{source}_approval_request_evidence"
    table = f"{source}_approval_{'event' if event else 'request'}_evidence"
    elements: list[SchemaItem] = [
        sa.Column("request_id", sa.Text, nullable=False),
        sa.Column("request_version", sa.Integer, nullable=False),
        sa.Column("payload", sa.LargeBinary, nullable=False),
        sa.Column("key_id", sa.Text, nullable=False),
        sa.Column("mac", sa.Text, nullable=False),
        _uuid_check(),
        sa.CheckConstraint("typeof(request_version)='integer' AND request_version=1"),
        sa.CheckConstraint("typeof(payload)='blob' AND length(payload) BETWEEN 1 AND 8192"),
        sa.CheckConstraint(
            "typeof(key_id)='text' AND length(key_id) BETWEEN 8 AND 128 "
            "AND length(CAST(key_id AS BLOB))=length(key_id) "
            "AND substr(key_id,1,1) GLOB '[A-Za-z0-9]' "
            "AND key_id NOT GLOB '*[^A-Za-z0-9_.:-]*'"
        ),
        sa.CheckConstraint(
            "typeof(mac)='text' AND length(mac)=44 "
            "AND length(CAST(mac AS BLOB))=44 "
            "AND substr(mac,1,42) NOT GLOB '*[^A-Za-z0-9+/]*' "
            "AND substr(mac,43,1) GLOB '[AEIMQUYcgkosw048]' "
            "AND substr(mac,44,1)='='"
        ),
    ]
    if event:
        elements.extend(
            [
                sa.Column("record_kind", sa.Text, nullable=False),
                sa.CheckConstraint("record_kind IN ('decision','closure')"),
                sa.PrimaryKeyConstraint("request_id", "request_version", "record_kind"),
                sa.ForeignKeyConstraint(
                    ["request_id", "request_version"],
                    [f"{request_table}.request_id", f"{request_table}.request_version"],
                    ondelete="CASCADE",
                ),
            ]
        )
    elif source == "action":
        elements.extend(
            [
                sa.PrimaryKeyConstraint("request_id"),
                sa.UniqueConstraint("request_id", "request_version"),
                sa.ForeignKeyConstraint(
                    ["request_id"], ["action_proposals.id"], ondelete="CASCADE"
                ),
            ]
        )
    else:
        elements.extend(
            [
                sa.PrimaryKeyConstraint("request_id", "request_version"),
                sa.ForeignKeyConstraint(
                    ["request_id", "request_version"],
                    ["memory_proposals.proposal_id", "memory_proposals.proposal_version"],
                    ondelete="CASCADE",
                ),
            ]
        )
    op.create_table(table, *elements)
    op.execute(
        f"CREATE TRIGGER {table}_no_update BEFORE UPDATE ON {table} "
        "BEGIN SELECT RAISE(ABORT,'approval evidence immutable'); END"
    )


def upgrade() -> None:
    for source in ("action", "memory"):
        # Add/drop columns directly: rebuilding would risk unrelated source triggers.
        op.execute(
            f"ALTER TABLE {source}_proposals ADD COLUMN approval_evidence_format "
            "INTEGER NOT NULL DEFAULT 0 CHECK (typeof(approval_evidence_format)='integer' "
            "AND approval_evidence_format IN (0,1))"
        )
        _create_evidence_table(source, event=False)
        _create_evidence_table(source, event=True)


def downgrade() -> None:
    for source in ("memory", "action"):
        for kind in ("event", "request"):
            table = f"{source}_approval_{kind}_evidence"
            op.execute(f"DROP TRIGGER {table}_no_update")
            op.drop_table(table)
        op.execute(f"ALTER TABLE {source}_proposals DROP COLUMN approval_evidence_format")
