from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.schema import SchemaItem

revision = "0020_child_memory_record_auth"
down_revision = "0019_child_memory_proposal_auth"
branch_labels = None
depends_on = None


def _uuid_shape(value: str) -> str:
    return " AND ".join(
        (
            f"typeof({value})='text'",
            f"length({value})=36",
            f"substr({value},1,8) NOT GLOB '*[^0-9a-f]*'",
            f"substr({value},9,1)='-'",
            f"substr({value},10,4) NOT GLOB '*[^0-9a-f]*'",
            f"substr({value},14,1)='-'",
            f"substr({value},15,4) NOT GLOB '*[^0-9a-f]*'",
            f"substr({value},19,1)='-'",
            f"substr({value},20,4) NOT GLOB '*[^0-9a-f]*'",
            f"substr({value},24,1)='-'",
            f"substr({value},25,12) NOT GLOB '*[^0-9a-f]*'",
        )
    )


def _uuid_check(column: str, *, nullable: bool = False) -> sa.CheckConstraint:
    shape = _uuid_shape(column)
    return sa.CheckConstraint(f"{column} IS NULL OR ({shape})" if nullable else shape)


def _utc_shape(column: str) -> str:
    seconds = f"substr({column},1,19)"
    return " AND ".join(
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


def _commitment_check(column: str) -> sa.CheckConstraint:
    key_id = f"json_extract({column},'$.key_id')"
    value = f"json_extract({column},'$.value_b64')"
    canonical = (
        '\'{"algorithm":"HMAC-SHA-256","key_id":\' || '
        f"json_quote({key_id}) || "
        "',\"value_b64\":' || "
        f"json_quote({value}) || '}}'"
    )
    return sa.CheckConstraint(
        " AND ".join(
            (
                f"typeof({column})='text'",
                f"length({column}) BETWEEN 1 AND 512",
                f"json_valid({column})",
                f"json_type({column})='object'",
                f"json_type({column},'$.algorithm')='text'",
                f"json_extract({column},'$.algorithm')='HMAC-SHA-256'",
                f"json_type({column},'$.key_id')='text'",
                f"length({key_id}) BETWEEN 8 AND 128",
                f"{key_id} NOT GLOB '*[^A-Za-z0-9_.:-]*'",
                f"json_type({column},'$.value_b64')='text'",
                f"length({value})=44",
                f"substr({value},1,43) NOT GLOB '*[^A-Za-z0-9+/]*'",
                f"substr({value},43,1) GLOB '[AEIMQUYcgkosw048]'",
                f"substr({value},44,1)='='",
                f"{column}={canonical}",
            )
        )
    )


def _source_receipts_check() -> sa.CheckConstraint:
    column = "source_receipt_ids_json"
    count = f"json_array_length({column})"
    parts = [
        f"typeof({column})='text'",
        f"length({column}) BETWEEN 1 AND 512",
        f"json_valid({column})",
        f"json_type({column})='array'",
        f"{count} BETWEEN 1 AND 8",
    ]
    for index in range(8):
        item = f"json_extract({column},'$[{index}]')"
        parts.append(f"({count}<={index} OR ({_uuid_shape(item)}))")
    for left in range(8):
        for right in range(left + 1, 8):
            left_item = f"json_extract({column},'$[{left}]')"
            right_item = f"json_extract({column},'$[{right}]')"
            parts.append(f"({count}<={right} OR {left_item}<>{right_item})")
    canonical_arrays = []
    for length in range(1, 9):
        items = ",".join(f"json_extract({column},'$[{index}]')" for index in range(length))
        canonical_arrays.append(f"({count}={length} AND {column}=json_array({items}))")
    parts.append(f"({' OR '.join(canonical_arrays)})")
    return sa.CheckConstraint(" AND ".join(parts))


def upgrade() -> None:
    columns: list[SchemaItem] = [
        sa.Column(
            "memory_id",
            sa.String(36),
            sa.ForeignKey("memory_records.memory_id"),
            nullable=False,
        ),
        sa.Column("memory_version", sa.Integer, nullable=False),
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
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("audience", sa.String(32), nullable=False),
        sa.Column("sensitivity", sa.String(16), nullable=False),
        sa.Column("proposal_id", sa.String(36), nullable=False),
        sa.Column("proposal_version", sa.Integer, nullable=False),
        sa.Column("proposal_authority_commitment_json", sa.Text, nullable=False),
        sa.Column(
            "action_proposal_id",
            sa.String(36),
            sa.ForeignKey("action_proposals.id"),
            nullable=False,
        ),
        sa.Column(
            "approval_grant_id",
            sa.String(36),
            sa.ForeignKey("authentication_grants.id"),
            nullable=False,
        ),
        sa.Column(
            "child_safe_audience_approval_grant_id",
            sa.String(36),
            sa.ForeignKey("authentication_grants.id"),
        ),
        sa.Column("decision_kind", sa.String(16), nullable=False),
        sa.Column("decision_policy_version", sa.String(128), nullable=False),
        sa.Column("approved_at", sa.String(27), nullable=False),
        sa.Column("valid_until", sa.String(27)),
        sa.Column("source_receipt_ids_json", sa.Text, nullable=False),
        sa.Column("final_claim_commitment_json", sa.Text, nullable=False),
        sa.Column("commitment_json", sa.Text, nullable=False),
        sa.PrimaryKeyConstraint("memory_id", "memory_version"),
        sa.ForeignKeyConstraint(
            ["proposal_id", "proposal_version"],
            [
                "memory_proposal_child_authorities.proposal_id",
                "memory_proposal_child_authorities.proposal_version",
            ],
        ),
        _uuid_check("memory_id"),
        _uuid_check("household_id"),
        _uuid_check("subject_id"),
        _uuid_check("guardian_id"),
        _uuid_check("child_consent_receipt_id"),
        _uuid_check("proposal_id"),
        _uuid_check("action_proposal_id"),
        _uuid_check("approval_grant_id"),
        _uuid_check("child_safe_audience_approval_grant_id", nullable=True),
        sa.CheckConstraint("typeof(memory_version)='integer' AND memory_version>=1"),
        sa.CheckConstraint(
            "typeof(subject_authority_generation)='integer' AND subject_authority_generation>=1"
        ),
        sa.CheckConstraint("typeof(guardian_generation)='integer' AND guardian_generation>=1"),
        sa.CheckConstraint("typeof(proposal_version)='integer' AND proposal_version>=1"),
        sa.CheckConstraint("child_profile_class IN ('k2','n1')"),
        sa.CheckConstraint(
            "kind IN ('episodic','semantic','preference','procedural','relational','policy')"
        ),
        sa.CheckConstraint("audience IN ('guardian_child','household_all')"),
        sa.CheckConstraint(
            "sensitivity IN ('public','household','personal','sensitive','restricted')"
        ),
        sa.CheckConstraint("decision_kind IN ('approve','edit_approve')"),
        sa.CheckConstraint("guardian_id<>subject_id"),
        sa.CheckConstraint("action_proposal_id<>proposal_id"),
        sa.CheckConstraint("length(decision_policy_version) BETWEEN 1 AND 128"),
        sa.CheckConstraint(_utc_shape("approved_at")),
        sa.CheckConstraint(f"valid_until IS NULL OR ({_utc_shape('valid_until')})"),
        sa.CheckConstraint(
            "(audience='guardian_child' "
            "AND child_safe_audience_approval_grant_id IS NULL) OR "
            "(audience='household_all' "
            "AND child_safe_audience_approval_grant_id IS NOT NULL "
            "AND child_safe_audience_approval_grant_id=approval_grant_id)"
        ),
        _commitment_check("proposal_authority_commitment_json"),
        _source_receipts_check(),
        _commitment_check("final_claim_commitment_json"),
        _commitment_check("commitment_json"),
    ]
    op.create_table("memory_record_child_authorities", *columns)
    op.execute(
        "CREATE TRIGGER memory_record_child_authorities_no_update "
        "BEFORE UPDATE ON memory_record_child_authorities "
        "BEGIN SELECT RAISE(ABORT,'child memory record authority is immutable'); END"
    )


def downgrade() -> None:
    connection = op.get_bind()
    count = int(
        connection.exec_driver_sql(
            "SELECT count(*) FROM memory_record_child_authorities"
        ).scalar_one()
    )
    if count:
        raise RuntimeError("refusing to erase child memory record authority evidence")
    op.drop_table("memory_record_child_authorities")
