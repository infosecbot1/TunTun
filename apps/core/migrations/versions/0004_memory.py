from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004_memory"
down_revision = "0003_biometric_template_enrollment_binding"
branch_labels = None
depends_on = None


def _utc_check(column: str, *, nullable: bool = False) -> sa.CheckConstraint:
    expression = (
        f"length({column}) = 27 AND "
        f"{column} GLOB "
        "'[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T"
        "[0-9][0-9]:[0-9][0-9]:[0-9][0-9]."
        "[0-9][0-9][0-9][0-9][0-9][0-9]Z'"
    )
    return sa.CheckConstraint(f"{column} IS NULL OR ({expression})" if nullable else expression)


def _uuid_check(column: str, *, nullable: bool = False) -> sa.CheckConstraint:
    expression = f"length({column}) = 36"
    return sa.CheckConstraint(f"{column} IS NULL OR ({expression})" if nullable else expression)


def upgrade() -> None:
    op.create_table(
        "memory_records",
        sa.Column("memory_id", sa.String(36), primary_key=True),
        sa.Column("household_id", sa.String(36), sa.ForeignKey("households.id"), nullable=False),
        sa.Column("subject_id", sa.String(36), sa.ForeignKey("subjects.id"), nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("audience", sa.String(32), nullable=False),
        sa.Column("sensitivity", sa.String(16), nullable=False),
        sa.Column("content_json", sa.Text, nullable=False),
        sa.Column("approved_proposal_id", sa.String(36), nullable=False),
        sa.Column("source_receipt_ids_json", sa.Text, nullable=False),
        sa.Column("valid_until", sa.String(27)),
        sa.Column("created_at", sa.String(27), nullable=False),
        sa.Column("updated_at", sa.String(27), nullable=False),
        sa.Column("deleted_at", sa.String(27)),
        sa.Column("deleted_by_subject_id", sa.String(36)),
        sa.Column("deleted_proposal_id", sa.String(36)),
        _uuid_check("memory_id"),
        _uuid_check("household_id"),
        _uuid_check("subject_id"),
        _uuid_check("approved_proposal_id"),
        _uuid_check("deleted_by_subject_id", nullable=True),
        _uuid_check("deleted_proposal_id", nullable=True),
        sa.CheckConstraint("version >= 1"),
        sa.CheckConstraint(
            "kind IN "
            "('working','episodic','semantic','preference','procedural','relational','policy')"
        ),
        sa.CheckConstraint(
            "audience IN ('subject_private','guardian_child','household_adults','household_all')"
        ),
        sa.CheckConstraint(
            "sensitivity IN ('public','household','personal','sensitive','restricted')"
        ),
        sa.CheckConstraint("json_valid(content_json)"),
        sa.CheckConstraint("json_valid(source_receipt_ids_json)"),
        _utc_check("valid_until", nullable=True),
        _utc_check("created_at"),
        _utc_check("updated_at"),
        _utc_check("deleted_at", nullable=True),
        sa.CheckConstraint("updated_at >= created_at"),
        sa.CheckConstraint(
            "(deleted_at IS NULL AND deleted_by_subject_id IS NULL "
            "AND deleted_proposal_id IS NULL) OR "
            "(deleted_at IS NOT NULL AND deleted_by_subject_id IS NOT NULL "
            "AND deleted_proposal_id IS NOT NULL)"
        ),
        sa.UniqueConstraint(
            "household_id",
            "subject_id",
            "approved_proposal_id",
            name="uq_memory_record_approval_scope",
        ),
    )
    op.create_index(
        "ix_memory_records_subject_kind_updated",
        "memory_records",
        ["household_id", "subject_id", "kind", "updated_at"],
        sqlite_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "ix_memory_records_subject_valid_until",
        "memory_records",
        ["household_id", "subject_id", "valid_until"],
        sqlite_where=sa.text("deleted_at IS NULL AND valid_until IS NOT NULL"),
    )

    op.create_table(
        "memory_proposals",
        sa.Column("proposal_id", sa.String(36), primary_key=True),
        sa.Column("proposal_version", sa.Integer, nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("operation", sa.String(16), nullable=False),
        sa.Column("household_id", sa.String(36), sa.ForeignKey("households.id"), nullable=False),
        sa.Column("subject_id", sa.String(36), sa.ForeignKey("subjects.id"), nullable=False),
        sa.Column("session_id", sa.String(36), nullable=False),
        sa.Column("turn_id", sa.String(36), nullable=False),
        sa.Column("actor_subject_id", sa.String(36), sa.ForeignKey("subjects.id"), nullable=False),
        sa.Column("idempotency_key", sa.String(36), nullable=False),
        sa.Column("target_memory_id", sa.String(36), sa.ForeignKey("memory_records.memory_id")),
        sa.Column("expected_memory_version", sa.Integer),
        sa.Column("kind", sa.String(16)),
        sa.Column("audience", sa.String(32)),
        sa.Column("sensitivity", sa.String(16), nullable=False),
        sa.Column("content_json", sa.Text),
        sa.Column("confidence_micros", sa.Integer, nullable=False),
        sa.Column("reason", sa.String(256), nullable=False),
        sa.Column("claim_commitment_json", sa.Text, nullable=False),
        sa.Column("source_receipt_ids_json", sa.Text, nullable=False),
        sa.Column("expires_at", sa.String(27), nullable=False),
        sa.Column("created_at", sa.String(27), nullable=False),
        sa.Column("decided_at", sa.String(27)),
        sa.Column("decided_by_subject_id", sa.String(36)),
        sa.Column("decision_grant_id", sa.String(36)),
        _uuid_check("proposal_id"),
        _uuid_check("household_id"),
        _uuid_check("subject_id"),
        _uuid_check("session_id"),
        _uuid_check("turn_id"),
        _uuid_check("actor_subject_id"),
        _uuid_check("idempotency_key"),
        _uuid_check("target_memory_id", nullable=True),
        _uuid_check("decided_by_subject_id", nullable=True),
        _uuid_check("decision_grant_id", nullable=True),
        sa.CheckConstraint("proposal_version = 1"),
        sa.CheckConstraint("status IN ('pending','approved','rejected','expired')"),
        sa.CheckConstraint("operation IN ('create','replace','delete')"),
        sa.CheckConstraint(
            "kind IS NULL OR kind IN "
            "('working','episodic','semantic','preference','procedural','relational','policy')"
        ),
        sa.CheckConstraint(
            "audience IS NULL OR audience IN "
            "('subject_private','guardian_child','household_adults','household_all')"
        ),
        sa.CheckConstraint(
            "sensitivity IN ('public','household','personal','sensitive','restricted')"
        ),
        sa.CheckConstraint("confidence_micros BETWEEN 0 AND 1000000"),
        sa.CheckConstraint("length(reason) BETWEEN 1 AND 256"),
        sa.CheckConstraint("content_json IS NULL OR json_valid(content_json)"),
        sa.CheckConstraint("json_valid(claim_commitment_json)"),
        sa.CheckConstraint("json_valid(source_receipt_ids_json)"),
        _utc_check("expires_at"),
        _utc_check("created_at"),
        _utc_check("decided_at", nullable=True),
        sa.CheckConstraint("expires_at > created_at"),
        sa.CheckConstraint(
            "(status='pending' AND decided_at IS NULL AND decided_by_subject_id IS NULL "
            "AND decision_grant_id IS NULL) OR "
            "(status IN ('approved','rejected','expired') AND decided_at IS NOT NULL "
            "AND decided_by_subject_id IS NOT NULL)"
        ),
        sa.CheckConstraint(
            "(operation='create' AND target_memory_id IS NULL AND expected_memory_version IS NULL "
            "AND content_json IS NOT NULL AND audience IS NOT NULL AND kind IS NOT NULL) OR "
            "(operation='replace' AND target_memory_id IS NOT NULL "
            "AND expected_memory_version IS NOT NULL AND content_json IS NOT NULL "
            "AND audience IS NOT NULL AND kind IS NOT NULL) OR "
            "(operation='delete' AND target_memory_id IS NOT NULL "
            "AND expected_memory_version IS NOT NULL AND content_json IS NULL "
            "AND audience IS NULL AND kind IS NULL)"
        ),
        sa.UniqueConstraint(
            "household_id",
            "subject_id",
            "idempotency_key",
            name="uq_memory_proposals_idempotency_scope",
        ),
    )
    op.create_index(
        "ix_memory_proposals_subject_status",
        "memory_proposals",
        ["household_id", "subject_id", "status", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_memory_proposals_subject_status", table_name="memory_proposals")
    op.drop_table("memory_proposals")
    op.drop_index("ix_memory_records_subject_valid_until", table_name="memory_records")
    op.drop_index("ix_memory_records_subject_kind_updated", table_name="memory_records")
    op.drop_table("memory_records")
