from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0011_local_presence_recovery"
down_revision = "0010_production_webauthn"
branch_labels = None
depends_on = None


def upgrade() -> None:
    utc = "GLOB '????-??-??T??:??:??.??????Z'"
    op.create_table(
        "local_presence_receipts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("household_id", sa.String(36), sa.ForeignKey("households.id"), nullable=False),
        sa.Column("subject_id", sa.String(36), sa.ForeignKey("subjects.id"), nullable=False),
        sa.Column("binding_json", sa.LargeBinary, nullable=False),
        sa.Column("payload_json", sa.LargeBinary, nullable=False),
        sa.Column("purpose_id", sa.String(128), nullable=False),
        sa.Column("key_id", sa.String(128), nullable=False),
        sa.Column("signature", sa.LargeBinary, nullable=False),
        sa.Column("nonce", sa.LargeBinary, nullable=False),
        sa.Column("issued_at", sa.String(27), nullable=False),
        sa.Column("expires_at", sa.String(27), nullable=False),
        sa.Column("consumed_at", sa.String(27)),
        sa.CheckConstraint("length(id)=36 AND length(household_id)=36 AND length(subject_id)=36"),
        sa.CheckConstraint(
            "typeof(binding_json)='blob' AND length(binding_json) BETWEEN 1 AND 8192"
        ),
        sa.CheckConstraint(
            "typeof(payload_json)='blob' AND length(payload_json) BETWEEN 1 AND 16384"
        ),
        sa.CheckConstraint("purpose_id='tuntun.local-presence.v1'"),
        sa.CheckConstraint("length(key_id) BETWEEN 1 AND 128"),
        sa.CheckConstraint("typeof(signature)='blob' AND length(signature)=32"),
        sa.CheckConstraint("typeof(nonce)='blob' AND length(nonce)=32"),
        sa.CheckConstraint(f"issued_at {utc} AND expires_at {utc}"),
        sa.CheckConstraint(f"consumed_at IS NULL OR consumed_at {utc}"),
        sa.CheckConstraint("issued_at < expires_at"),
    )
    op.create_index(
        "ix_local_presence_receipts_subject_open",
        "local_presence_receipts",
        ["household_id", "subject_id", "consumed_at", "expires_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_local_presence_receipts_subject_open",
        table_name="local_presence_receipts",
    )
    op.drop_table("local_presence_receipts")
