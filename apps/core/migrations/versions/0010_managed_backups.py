from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0010_managed_backups"
down_revision = "0009_lifecycle_action_results"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "managed_backups",
        sa.Column("backup_id", sa.String(36), primary_key=True),
        sa.Column("household_id", sa.String(36), nullable=False),
        sa.Column("proposal_id", sa.String(36), nullable=False),
        sa.Column("create_idempotency_key", sa.String(36), nullable=False),
        sa.Column("recipient_key_id", sa.String(128), nullable=False),
        sa.Column("path", sa.Text(), nullable=False),
        sa.Column("confirmation_label", sa.String(128), nullable=True),
        sa.Column("manifest_json", sa.Text(), nullable=True),
        sa.Column("manifest_sha256", sa.String(64), nullable=True),
        sa.Column("archive_id", sa.String(32), nullable=True),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("integrity_state", sa.String(16), nullable=False),
        sa.Column("created_at", sa.String(27), nullable=False),
        sa.Column("completed_at", sa.String(27), nullable=True),
        sa.Column("verified_at", sa.String(27), nullable=True),
        sa.Column("restore_started_at", sa.String(27), nullable=True),
        sa.Column("restored_at", sa.String(27), nullable=True),
        sa.Column("last_error", sa.String(128), nullable=True),
        sa.CheckConstraint("length(backup_id)=36"),
        sa.CheckConstraint("length(household_id)=36"),
        sa.CheckConstraint("length(proposal_id)=36"),
        sa.CheckConstraint("length(create_idempotency_key)=36"),
        sa.CheckConstraint("length(recipient_key_id) BETWEEN 1 AND 128"),
        sa.CheckConstraint("length(path) BETWEEN 1 AND 4096"),
        sa.CheckConstraint(
            "confirmation_label IS NULL OR length(confirmation_label) BETWEEN 1 AND 128"
        ),
        sa.CheckConstraint("manifest_json IS NULL OR length(manifest_json) BETWEEN 2 AND 65536"),
        sa.CheckConstraint("manifest_sha256 IS NULL OR length(manifest_sha256)=64"),
        sa.CheckConstraint("archive_id IS NULL OR length(archive_id)=32"),
        sa.CheckConstraint(
            "state IN ('creating','available','verified','restore_running','restored','failed')"
        ),
        sa.CheckConstraint("integrity_state IN ('not_verified','verified','failed','unavailable')"),
        sa.CheckConstraint(
            "(state='creating' AND manifest_json IS NULL AND manifest_sha256 IS NULL "
            "AND archive_id IS NULL AND completed_at IS NULL) OR "
            "(state<>'creating' AND manifest_json IS NOT NULL AND manifest_sha256 IS NOT NULL "
            "AND archive_id IS NOT NULL AND completed_at IS NOT NULL)"
        ),
    )
    op.create_index(
        "ux_managed_backups_create_idempotency",
        "managed_backups",
        ["create_idempotency_key"],
        unique=True,
    )
    op.create_index("ix_managed_backups_state", "managed_backups", ["state", "created_at"])

    op.create_table(
        "backup_recovery_recipients",
        sa.Column("recipient_key_id", sa.String(128), primary_key=True),
        sa.Column("recipient_id", sa.String(128), nullable=False),
        sa.Column("public_key_b64", sa.String(44), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("created_at", sa.String(27), nullable=False),
        sa.Column("last_used_at", sa.String(27), nullable=True),
        sa.CheckConstraint("length(recipient_key_id) BETWEEN 1 AND 128"),
        sa.CheckConstraint("length(recipient_id) BETWEEN 1 AND 128"),
        sa.CheckConstraint("length(public_key_b64)=44"),
        sa.CheckConstraint("state IN ('active','retired')"),
    )

    op.create_table(
        "backup_restore_journals",
        sa.Column("restore_id", sa.String(36), primary_key=True),
        sa.Column("backup_id", sa.String(36), nullable=False),
        sa.Column("manifest_sha256", sa.String(64), nullable=False),
        sa.Column("phase", sa.String(32), nullable=False),
        sa.Column("journal_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.String(27), nullable=False),
        sa.Column("updated_at", sa.String(27), nullable=False),
        sa.Column("rollback_error", sa.String(256), nullable=True),
        sa.CheckConstraint("length(restore_id)=36"),
        sa.CheckConstraint("length(backup_id)=36"),
        sa.CheckConstraint("length(manifest_sha256)=64"),
        sa.CheckConstraint("length(phase) BETWEEN 1 AND 32"),
        sa.CheckConstraint("length(journal_json) BETWEEN 2 AND 65536"),
    )
    op.create_index("ix_backup_restore_journals_backup", "backup_restore_journals", ["backup_id"])


def downgrade() -> None:
    op.drop_index("ix_backup_restore_journals_backup", table_name="backup_restore_journals")
    op.drop_table("backup_restore_journals")
    op.drop_table("backup_recovery_recipients")
    op.drop_index("ix_managed_backups_state", table_name="managed_backups")
    op.drop_index("ux_managed_backups_create_idempotency", table_name="managed_backups")
    op.drop_table("managed_backups")
