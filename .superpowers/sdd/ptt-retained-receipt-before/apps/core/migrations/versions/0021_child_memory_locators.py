from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0021_child_memory_locators"
down_revision = "0020_child_memory_record_auth"
branch_labels = None
depends_on = None


def _canonical_hmac_check(column: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(
        " AND ".join(
            (
                f"typeof({column})='text'",
                f"length({column})=44",
                f"substr({column},1,42) NOT GLOB '*[^A-Za-z0-9+/]*'",
                f"substr({column},43,1) GLOB '[AEIMQUYcgkosw048]'",
                f"substr({column},44,1)='='",
            )
        )
    )


def _key_id_check() -> sa.CheckConstraint:
    return sa.CheckConstraint(
        "typeof(key_id)='text' AND length(key_id) BETWEEN 8 AND 128 "
        "AND substr(key_id,1,1) GLOB '[A-Za-z0-9]' "
        "AND key_id NOT GLOB '*[^A-Za-z0-9_.:-]*'"
    )


def _uuid_check(column: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(
        " AND ".join(
            (
                f"typeof({column})='text'",
                f"length({column})=36",
                f"substr({column},1,8) NOT GLOB '*[^0-9a-f]*'",
                f"substr({column},9,1)='-'",
                f"substr({column},10,4) NOT GLOB '*[^0-9a-f]*'",
                f"substr({column},14,1)='-'",
                f"substr({column},15,4) NOT GLOB '*[^0-9a-f]*'",
                f"substr({column},19,1)='-'",
                f"substr({column},20,4) NOT GLOB '*[^0-9a-f]*'",
                f"substr({column},24,1)='-'",
                f"substr({column},25,12) NOT GLOB '*[^0-9a-f]*'",
            )
        )
    )


def _utc_check(column: str) -> sa.CheckConstraint:
    seconds = f"substr({column},1,19)"
    return sa.CheckConstraint(
        " AND ".join(
            (
                f"typeof({column})='text'",
                f"length({column})=27",
                f"{seconds} GLOB "
                "'[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T"
                "[0-9][0-9]:[0-9][0-9]:[0-9][0-9]'",
                f"substr({column},20,1)='.'",
                f"substr({column},21,6) NOT GLOB '*[^0-9]*'",
                f"substr({column},27,1)='Z'",
                f"substr({column},1,4) BETWEEN '0001' AND '9999'",
                f"COALESCE(strftime('%Y-%m-%dT%H:%M:%S',{seconds},'+0 seconds')={seconds},0)",
            )
        )
    )


def upgrade() -> None:
    op.create_table(
        "child_memory_approval_locators",
        sa.Column("digest", sa.String(44), primary_key=True),
        sa.Column("key_id", sa.String(128), nullable=False),
        sa.Column("scope_hmac", sa.String(44), nullable=False),
        sa.Column(
            "household_id",
            sa.String(36),
            sa.ForeignKey("households.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "guardian_id",
            sa.String(36),
            sa.ForeignKey("subjects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("proposal_id", sa.String(36), nullable=False),
        sa.Column("proposal_version", sa.Integer, nullable=False),
        sa.Column("created_at", sa.String(27), nullable=False),
        sa.Column("expires_at", sa.String(27), nullable=False),
        sa.ForeignKeyConstraint(
            ["proposal_id", "proposal_version"],
            [
                "memory_proposal_child_authorities.proposal_id",
                "memory_proposal_child_authorities.proposal_version",
            ],
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "typeof(proposal_version)='integer' AND proposal_version BETWEEN 1 AND 9007199254740991"
        ),
        _canonical_hmac_check("digest"),
        _canonical_hmac_check("scope_hmac"),
        _key_id_check(),
        _uuid_check("household_id"),
        _uuid_check("guardian_id"),
        _uuid_check("proposal_id"),
        _utc_check("created_at"),
        _utc_check("expires_at"),
        sa.CheckConstraint("expires_at>created_at"),
    )
    op.create_index(
        "ix_child_memory_locator_expiry", "child_memory_approval_locators", ["expires_at"]
    )


def downgrade() -> None:
    # These mappings are ephemeral locators, never approval or record evidence.
    op.drop_table("child_memory_approval_locators")
