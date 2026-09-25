from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0019_child_memory_proposal_auth"
down_revision = "0018_owner_backup_page_index"
branch_labels = None
depends_on = None


def _uuid_check(column: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(f"typeof({column})='text' AND length({column})=36")


def upgrade() -> None:
    op.create_index(
        "uq_memory_proposals_id_version",
        "memory_proposals",
        ["proposal_id", "proposal_version"],
        unique=True,
    )
    op.create_table(
        "memory_proposal_child_authorities",
        sa.Column("proposal_id", sa.String(36), nullable=False),
        sa.Column("proposal_version", sa.Integer, nullable=False),
        sa.Column("household_id", sa.String(36), sa.ForeignKey("households.id"), nullable=False),
        sa.Column("subject_id", sa.String(36), sa.ForeignKey("subjects.id"), nullable=False),
        sa.Column("child_profile_class", sa.String(16), nullable=False),
        sa.Column("subject_authority_generation", sa.Integer, nullable=False),
        sa.Column("guardian_id", sa.String(36), sa.ForeignKey("subjects.id"), nullable=False),
        sa.Column("guardian_generation", sa.Integer, nullable=False),
        sa.Column(
            "child_consent_receipt_id",
            sa.String(36),
            sa.ForeignKey("consent_receipts.id"),
            nullable=False,
        ),
        sa.Column("operation", sa.String(16), nullable=False),
        sa.Column("audience", sa.String(32), nullable=False),
        sa.Column("target_memory_id", sa.String(36)),
        sa.Column("target_memory_version", sa.Integer),
        sa.Column("captured_at", sa.String(27), nullable=False),
        sa.Column("commitment_json", sa.Text, nullable=False),
        sa.PrimaryKeyConstraint("proposal_id", "proposal_version"),
        sa.ForeignKeyConstraint(
            ["proposal_id", "proposal_version"],
            ["memory_proposals.proposal_id", "memory_proposals.proposal_version"],
        ),
        _uuid_check("proposal_id"),
        _uuid_check("household_id"),
        _uuid_check("subject_id"),
        _uuid_check("guardian_id"),
        _uuid_check("child_consent_receipt_id"),
        sa.CheckConstraint(
            "target_memory_id IS NULL OR "
            "(typeof(target_memory_id)='text' AND length(target_memory_id)=36)"
        ),
        sa.CheckConstraint("typeof(proposal_version)='integer' AND proposal_version>=1"),
        sa.CheckConstraint(
            "typeof(subject_authority_generation)='integer' AND subject_authority_generation>=1"
        ),
        sa.CheckConstraint("typeof(guardian_generation)='integer' AND guardian_generation>=1"),
        sa.CheckConstraint(
            "target_memory_version IS NULL OR "
            "(typeof(target_memory_version)='integer' AND target_memory_version>=1)"
        ),
        sa.CheckConstraint("child_profile_class IN ('k2','n1')"),
        sa.CheckConstraint("operation IN ('create','replace')"),
        sa.CheckConstraint("audience IN ('guardian_child','household_all')"),
        sa.CheckConstraint(
            "(operation='create' AND target_memory_id IS NULL "
            "AND target_memory_version IS NULL) OR "
            "(operation='replace' AND target_memory_id IS NOT NULL "
            "AND target_memory_version IS NOT NULL)"
        ),
        sa.CheckConstraint(
            "length(captured_at)=27 AND captured_at GLOB "
            "'[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T"
            "[0-9][0-9]:[0-9][0-9]:[0-9][0-9]."
            "[0-9][0-9][0-9][0-9][0-9][0-9]Z'"
        ),
        sa.CheckConstraint(
            "typeof(commitment_json)='text' AND length(commitment_json) BETWEEN 1 AND 1024 "
            "AND json_valid(commitment_json)"
        ),
    )


def downgrade() -> None:
    connection = op.get_bind()
    count = int(
        connection.exec_driver_sql(
            "SELECT count(*) FROM memory_proposal_child_authorities"
        ).scalar_one()
    )
    if count:
        raise RuntimeError("refusing to erase child memory proposal authority evidence")
    op.drop_table("memory_proposal_child_authorities")
    op.drop_index("uq_memory_proposals_id_version", table_name="memory_proposals")
