from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy import MetaData, Table

from .foundation_0001 import FOUNDATION_0001_METADATA, FOUNDATION_TABLE_NAMES

metadata = MetaData()
for _frozen_table in FOUNDATION_0001_METADATA.sorted_tables:
    _frozen_table.to_metadata(metadata)

# These names are stable imports for repositories. Future revisions add only
# their own tables to ``metadata`` and never mutate the 0001 snapshot.
globals().update({name: metadata.tables[name] for name in sorted(FOUNDATION_TABLE_NAMES)})

privacy_post_response_jobs = Table(
    "privacy_post_response_jobs",
    metadata,
    sa.Column("id", sa.String(36), primary_key=True),
    sa.Column("activation_receipt_id", sa.String(36), nullable=False, unique=True),
    sa.Column("authority_generation", sa.Integer(), nullable=False),
    sa.Column("source_code", sa.String(32), nullable=False),
    sa.Column("turn_id", sa.String(36)),
    sa.Column("receipt_state", sa.String(32), nullable=False),
    sa.Column("local_authority_closed", sa.Integer(), nullable=False),
    sa.Column("edge_acknowledged", sa.Integer(), nullable=False),
    sa.Column("missing_ack_codes", sa.Text(), nullable=False),
    sa.Column("state", sa.String(16), nullable=False),
    sa.Column("lease_owner", sa.String(36)),
    sa.Column("lease_fence", sa.Integer(), nullable=False),
    sa.Column("lease_heartbeat_at", sa.String(27)),
    sa.Column("leased_until", sa.String(27)),
    sa.Column("attempt_count", sa.Integer(), nullable=False),
    sa.Column("transport_reconciled", sa.Integer(), nullable=False),
    sa.Column("transport_receipt_id", sa.String(36)),
    sa.Column("budget_reconciled", sa.Integer(), nullable=False),
    sa.Column("budget_receipt_id", sa.String(36)),
    sa.Column("audit_appended", sa.Integer(), nullable=False),
    sa.Column("audit_receipt_id", sa.String(36)),
    sa.Column("recovery_state", sa.String(32), nullable=False),
    sa.Column("created_at", sa.String(27), nullable=False),
    sa.Column("completed_at", sa.String(27)),
    sa.Column("last_error", sa.String(128)),
    sa.CheckConstraint("typeof(authority_generation)='integer'"),
    sa.CheckConstraint("typeof(local_authority_closed)='integer'"),
    sa.CheckConstraint("typeof(edge_acknowledged)='integer'"),
    sa.CheckConstraint("typeof(lease_fence)='integer'"),
    sa.CheckConstraint("typeof(attempt_count)='integer'"),
    sa.CheckConstraint("typeof(transport_reconciled)='integer'"),
    sa.CheckConstraint("typeof(budget_reconciled)='integer'"),
    sa.CheckConstraint("typeof(audit_appended)='integer'"),
    sa.CheckConstraint("authority_generation >= 1"),
    sa.CheckConstraint("state IN ('pending','processing','completed','failed_corrupt')"),
    sa.CheckConstraint("attempt_count >= 0"),
    sa.CheckConstraint("lease_fence >= 0"),
    sa.CheckConstraint("receipt_state IN ('active','degraded_local_blocked')"),
    sa.CheckConstraint("local_authority_closed=1"),
    sa.CheckConstraint("edge_acknowledged IN (0,1)"),
    sa.CheckConstraint("transport_reconciled IN (0,1)"),
    sa.CheckConstraint("budget_reconciled IN (0,1)"),
    sa.CheckConstraint("audit_appended IN (0,1)"),
    sa.CheckConstraint(
        "(transport_reconciled=0 AND transport_receipt_id IS NULL) OR "
        "(transport_reconciled=1 AND transport_receipt_id IS NOT NULL)"
    ),
    sa.CheckConstraint(
        "(budget_reconciled=0 AND budget_receipt_id IS NULL) OR "
        "(budget_reconciled=1 AND budget_receipt_id IS NOT NULL)"
    ),
    sa.CheckConstraint(
        "(audit_appended=0 AND audit_receipt_id IS NULL) OR "
        "(audit_appended=1 AND audit_receipt_id IS NOT NULL)"
    ),
    sa.CheckConstraint(
        "recovery_state IN ('queued_job','global_sweep_required','startup_global_sweep')"
    ),
    sa.CheckConstraint(
        "(state='pending' AND lease_owner IS NULL AND lease_heartbeat_at IS NULL "
        "AND leased_until IS NULL "
        "AND completed_at IS NULL) OR "
        "(state='processing' AND lease_owner IS NOT NULL AND lease_fence>0 "
        "AND lease_heartbeat_at IS NOT NULL AND leased_until IS NOT NULL "
        "AND completed_at IS NULL) OR "
        "(state='completed' AND lease_owner IS NULL AND lease_heartbeat_at IS NULL "
        "AND leased_until IS NULL "
        "AND completed_at IS NOT NULL AND transport_reconciled=1 "
        "AND budget_reconciled=1 AND audit_appended=1) OR "
        "(state='failed_corrupt' AND lease_owner IS NULL "
        "AND lease_heartbeat_at IS NULL AND leased_until IS NULL "
        "AND completed_at IS NULL AND last_error IS NOT NULL)"
    ),
)

privacy_post_response_component_jobs = Table(
    "privacy_post_response_component_jobs",
    metadata,
    sa.Column(
        "privacy_job_id",
        sa.String(36),
        sa.ForeignKey("privacy_post_response_jobs.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    sa.Column("component_code", sa.String(32), primary_key=True),
    sa.Column("idempotency_key", sa.String(160), nullable=False, unique=True),
    sa.Column("state", sa.String(16), nullable=False),
    sa.Column("downstream_receipt_id", sa.String(36)),
    sa.Column("completed_at", sa.String(27)),
    sa.Column("last_error", sa.String(128)),
    sa.CheckConstraint(
        "component_code IN ('reachy','stt','llm','tts','outputs','graph',"
        "'ephemeral','identity_buffers','admin_cache')"
    ),
    sa.CheckConstraint(
        "(state='pending' AND downstream_receipt_id IS NULL "
        "AND completed_at IS NULL) OR "
        "(state='completed' AND downstream_receipt_id IS NOT NULL "
        "AND completed_at IS NOT NULL)"
    ),
)
sa.Index(
    "ix_privacy_post_response_drain",
    privacy_post_response_jobs.c.state,
    privacy_post_response_jobs.c.leased_until,
    privacy_post_response_jobs.c.created_at,
)

PRIVACY_POST_RESPONSE_TABLE_NAMES = frozenset(
    {"privacy_post_response_jobs", "privacy_post_response_component_jobs"}
)

installation_ownership = Table(
    "installation_ownership",
    metadata,
    sa.Column("singleton", sa.Integer(), primary_key=True),
    sa.Column("revision", sa.Integer(), nullable=False),
    sa.Column("state", sa.String(32), nullable=False),
    sa.Column("scope_json", sa.String(8192)),
    sa.Column("scope_sha256", sa.String(64)),
    sa.Column("closure_id", sa.String(36)),
    sa.Column("household_id", sa.String(36)),
    sa.Column("subject_id", sa.String(36)),
    sa.CheckConstraint("singleton=1"),
    sa.CheckConstraint("typeof(revision)='integer' AND revision>=0"),
    sa.CheckConstraint(
        "state IN ('unavailable','eligible','closed_enrolled','closed_restore','closed_failed')"
    ),
    sa.CheckConstraint(
        "(scope_json IS NULL AND scope_sha256 IS NULL) OR "
        "(typeof(scope_json)='text' AND length(CAST(scope_json AS BLOB)) BETWEEN 2 AND 8192 "
        "AND typeof(scope_sha256)='text' AND length(scope_sha256)=64 "
        "AND scope_sha256 NOT GLOB '*[^0-9a-f]*')"
    ),
    *(
        sa.CheckConstraint(
            f"{name} IS NULL OR (typeof({name})='text' AND length({name})=36 "
            f"AND substr({name},9,1)='-' AND substr({name},14,1)='-' "
            f"AND substr({name},19,1)='-' AND substr({name},24,1)='-' "
            f"AND length(replace({name},'-',''))=32 "
            f"AND replace({name},'-','') NOT GLOB '*[^0-9a-f]*' "
            f"AND replace({name},'-','')<>'00000000000000000000000000000000')"
        )
        for name in ("closure_id", "household_id", "subject_id")
    ),
    sa.CheckConstraint(
        "(state='unavailable' AND revision=0 AND scope_json IS NULL AND closure_id IS NULL "
        "AND household_id IS NULL AND subject_id IS NULL) OR "
        "(state='eligible' AND revision=1 AND scope_json IS NOT NULL AND closure_id IS NULL "
        "AND household_id IS NULL AND subject_id IS NULL) OR "
        "(state='closed_enrolled' AND revision>=1 AND closure_id IS NOT NULL "
        "AND household_id IS NOT NULL AND subject_id IS NOT NULL) OR "
        "(state IN ('closed_restore','closed_failed') AND revision>=1 AND closure_id IS NOT NULL "
        "AND household_id IS NULL AND subject_id IS NULL)"
    ),
)

__all__ = [
    "metadata",
    *sorted(FOUNDATION_TABLE_NAMES),
    *sorted(PRIVACY_POST_RESPONSE_TABLE_NAMES),
]

# Give static analyzers a useful declaration for the dynamically exported
# tables without making a second table collection.
_application_tables: tuple[Table, ...] = tuple(metadata.sorted_tables)
