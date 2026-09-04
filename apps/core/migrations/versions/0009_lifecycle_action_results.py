from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0009_lifecycle_action_results"
down_revision = "0008_prepared_mutations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "lifecycle_action_results",
        sa.Column("proposal_id", sa.String(36), primary_key=True),
        sa.Column("household_id", sa.String(36), nullable=False),
        sa.Column("action_name", sa.String(128), nullable=False),
        sa.Column("resource_scope", sa.String(256), nullable=False),
        sa.Column("resource_id", sa.String(36), nullable=True),
        sa.Column("idempotency_key", sa.String(36), nullable=False),
        sa.Column("subject_id", sa.String(36), nullable=False),
        sa.Column("grant_id", sa.String(36), nullable=True),
        sa.Column("receipt_id", sa.String(36), nullable=False, unique=True),
        sa.Column("result_id", sa.String(36), nullable=False),
        sa.Column("memory_id", sa.String(36), nullable=True),
        sa.Column("memory_version", sa.Integer(), nullable=True),
        sa.Column("profile_id", sa.String(36), nullable=True),
        sa.Column("media_type", sa.String(128), nullable=False),
        sa.Column("cache_control", sa.String(32), nullable=False),
        sa.Column("filename", sa.String(128), nullable=False),
        sa.Column("content_disposition", sa.String(180), nullable=False),
        sa.Column("document_json", sa.Text(), nullable=True),
        sa.Column("receipt_json", sa.Text(), nullable=False),
        sa.Column("token", sa.String(128), nullable=True),
        sa.Column("token_sha256", sa.String(64), nullable=True, unique=True),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("created_at", sa.String(27), nullable=False),
        sa.Column("last_seen_at", sa.String(27), nullable=False),
        sa.Column("expires_at", sa.String(27), nullable=False),
        sa.Column("consumed_at", sa.String(27), nullable=True),
        sa.Column("cancelled_at", sa.String(27), nullable=True),
        sa.Column("expired_at", sa.String(27), nullable=True),
        sa.CheckConstraint("length(proposal_id)=36", name="ck_lifecycle_results_proposal_uuid"),
        sa.CheckConstraint("length(household_id)=36", name="ck_lifecycle_results_household_uuid"),
        sa.CheckConstraint("resource_id IS NULL OR length(resource_id)=36"),
        sa.CheckConstraint("length(idempotency_key)=36"),
        sa.CheckConstraint("length(subject_id)=36"),
        sa.CheckConstraint("grant_id IS NULL OR length(grant_id)=36"),
        sa.CheckConstraint("length(receipt_id)=36"),
        sa.CheckConstraint("length(result_id)=36"),
        sa.CheckConstraint("memory_id IS NULL OR length(memory_id)=36"),
        sa.CheckConstraint("profile_id IS NULL OR length(profile_id)=36"),
        sa.CheckConstraint("memory_version IS NULL OR memory_version >= 1"),
        sa.CheckConstraint("length(action_name) BETWEEN 1 AND 128"),
        sa.CheckConstraint("length(resource_scope) BETWEEN 1 AND 256"),
        sa.CheckConstraint("length(media_type) BETWEEN 1 AND 128"),
        sa.CheckConstraint("cache_control='no-store'"),
        sa.CheckConstraint("length(filename) BETWEEN 1 AND 128"),
        sa.CheckConstraint("length(content_disposition) BETWEEN 1 AND 180"),
        sa.CheckConstraint("length(receipt_json) BETWEEN 2 AND 8192"),
        sa.CheckConstraint("token IS NULL OR length(token) BETWEEN 32 AND 128"),
        sa.CheckConstraint("token_sha256 IS NULL OR length(token_sha256)=64"),
        sa.CheckConstraint("state IN ('available','consumed','cancelled','expired')"),
        sa.CheckConstraint(
            "(state='available' AND document_json IS NOT NULL AND token IS NOT NULL "
            "AND token_sha256 IS NOT NULL "
            "AND consumed_at IS NULL AND cancelled_at IS NULL AND expired_at IS NULL) OR "
            "(state='consumed' AND document_json IS NULL "
            "AND token IS NULL AND token_sha256 IS NULL "
            "AND consumed_at IS NOT NULL AND cancelled_at IS NULL AND expired_at IS NULL) OR "
            "(state='cancelled' AND document_json IS NULL "
            "AND token IS NULL AND token_sha256 IS NULL "
            "AND consumed_at IS NULL AND cancelled_at IS NOT NULL AND expired_at IS NULL) OR "
            "(state='expired' AND document_json IS NULL "
            "AND token IS NULL AND token_sha256 IS NULL "
            "AND consumed_at IS NULL AND cancelled_at IS NULL AND expired_at IS NOT NULL)",
            name="ck_lifecycle_results_terminal_payload",
        ),
    )
    op.create_index(
        "ix_lifecycle_action_results_expiry",
        "lifecycle_action_results",
        ["state", "expires_at"],
    )
    op.create_index(
        "ix_lifecycle_action_results_subject",
        "lifecycle_action_results",
        ["state", "subject_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_lifecycle_action_results_subject", table_name="lifecycle_action_results")
    op.drop_index("ix_lifecycle_action_results_expiry", table_name="lifecycle_action_results")
    op.drop_table("lifecycle_action_results")
