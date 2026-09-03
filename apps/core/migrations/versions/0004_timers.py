from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004_timers"
down_revision = "0003_biometric_template_enrollment_binding"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "timers",
        sa.Column("timer_id", sa.String(36), primary_key=True),
        sa.Column(
            "household_id",
            sa.String(36),
            sa.ForeignKey("households.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "session_id",
            sa.String(36),
            sa.ForeignKey("sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "subject_id",
            sa.String(36),
            sa.ForeignKey("subjects.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("create_idempotency_key", sa.String(36), nullable=False),
        sa.Column("duration_seconds", sa.Integer(), nullable=False),
        sa.Column("label_hmac_key_id", sa.String(128), nullable=False),
        sa.Column("label_hmac_b64", sa.String(44), nullable=False),
        sa.Column("created_at", sa.String(32), nullable=False),
        sa.Column("due_at", sa.String(32), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("claim_id", sa.String(36), nullable=True),
        sa.Column("claimed_at", sa.String(32), nullable=True),
        sa.Column("announcement_receipt_id", sa.String(36), nullable=True),
        sa.Column("terminal_at", sa.String(32), nullable=True),
        sa.Column("cancel_idempotency_key", sa.String(36), nullable=True),
        sa.CheckConstraint("length(timer_id)=36", name="ck_timers_timer_id_uuid"),
        sa.CheckConstraint("length(household_id)=36", name="ck_timers_household_id_uuid"),
        sa.CheckConstraint("length(session_id)=36", name="ck_timers_session_id_uuid"),
        sa.CheckConstraint(
            "subject_id IS NULL OR length(subject_id)=36",
            name="ck_timers_subject_id_uuid",
        ),
        sa.CheckConstraint(
            "length(create_idempotency_key)=36",
            name="ck_timers_create_idempotency_uuid",
        ),
        sa.CheckConstraint(
            "cancel_idempotency_key IS NULL OR length(cancel_idempotency_key)=36",
            name="ck_timers_cancel_idempotency_uuid",
        ),
        sa.CheckConstraint(
            "claim_id IS NULL OR length(claim_id)=36",
            name="ck_timers_claim_id_uuid",
        ),
        sa.CheckConstraint(
            "announcement_receipt_id IS NULL OR length(announcement_receipt_id)=36",
            name="ck_timers_announcement_receipt_id_uuid",
        ),
        sa.CheckConstraint(
            "duration_seconds BETWEEN 1 AND 86400",
            name="ck_timers_duration_seconds",
        ),
        sa.CheckConstraint("version >= 1", name="ck_timers_version"),
        sa.CheckConstraint(
            "state IN ('scheduled','announcing','announced','missed','cancelled')",
            name="ck_timers_state",
        ),
        sa.CheckConstraint(
            "(state='scheduled' AND claim_id IS NULL AND claimed_at IS NULL "
            "AND announcement_receipt_id IS NULL AND terminal_at IS NULL "
            "AND cancel_idempotency_key IS NULL) OR "
            "(state='announcing' AND claim_id IS NOT NULL AND claimed_at IS NOT NULL "
            "AND announcement_receipt_id IS NULL AND terminal_at IS NULL "
            "AND cancel_idempotency_key IS NULL) OR "
            "(state='announced' AND claim_id IS NOT NULL AND claimed_at IS NOT NULL "
            "AND announcement_receipt_id IS NOT NULL AND terminal_at IS NOT NULL "
            "AND cancel_idempotency_key IS NULL) OR "
            "(state='missed' AND claim_id IS NOT NULL AND claimed_at IS NOT NULL "
            "AND announcement_receipt_id IS NULL AND terminal_at IS NOT NULL "
            "AND cancel_idempotency_key IS NULL) OR "
            "(state='cancelled' AND claim_id IS NULL AND claimed_at IS NULL "
            "AND announcement_receipt_id IS NULL AND terminal_at IS NOT NULL "
            "AND cancel_idempotency_key IS NOT NULL)",
            name="ck_timers_transition_shape",
        ),
    )
    op.create_index(
        "ux_timers_household_create_idempotency",
        "timers",
        ["household_id", "create_idempotency_key"],
        unique=True,
    )
    op.create_index(
        "ix_timers_due_state",
        "timers",
        ["state", "due_at"],
    )
    op.create_index(
        "ux_timers_claim_id",
        "timers",
        ["claim_id"],
        unique=True,
    )
    op.create_index(
        "ux_timers_announcement_receipt_id",
        "timers",
        ["announcement_receipt_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ux_timers_announcement_receipt_id", table_name="timers")
    op.drop_index("ux_timers_claim_id", table_name="timers")
    op.drop_index("ix_timers_due_state", table_name="timers")
    op.drop_index("ux_timers_household_create_idempotency", table_name="timers")
    op.drop_table("timers")
