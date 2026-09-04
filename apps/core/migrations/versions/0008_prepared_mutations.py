from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0008_prepared_mutations"
down_revision = "0007_privacy_post_response_jobs"
branch_labels = None
depends_on = None

_UTC = "GLOB '????-??-??T??:??:??.??????Z'"


def upgrade() -> None:
    _recreate_admin_sessions("access_mode IN ('loopback','lan_https')")
    op.create_table(
        "prepared_mutations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "admin_session_id",
            sa.String(36),
            sa.ForeignKey("admin_sessions.id"),
            nullable=False,
        ),
        sa.Column(
            "proposal_id",
            sa.String(36),
            sa.ForeignKey("action_proposals.id"),
            nullable=False,
        ),
        sa.Column("idempotency_key", sa.String(36), nullable=False),
        sa.Column("owner_generation", sa.Integer, nullable=False),
        sa.Column("profile_version", sa.Integer, nullable=False),
        sa.Column("session_version", sa.Integer, nullable=False),
        sa.Column("access_mode", sa.String(16), nullable=False),
        sa.Column("lan_origin_generation", sa.Integer),
        sa.Column("intent_commitment_key_id", sa.String(128), nullable=False),
        sa.Column("intent_commitment_hmac", sa.LargeBinary, nullable=False),
        sa.Column("display_ciphertext", sa.LargeBinary, nullable=False),
        sa.Column("display_nonce", sa.LargeBinary, nullable=False),
        sa.Column("wrapped_dek", sa.LargeBinary, nullable=False),
        sa.Column("root_key_id", sa.String(128), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column(
            "grant_id",
            sa.String(36),
            sa.ForeignKey("authentication_grants.id"),
        ),
        sa.Column(
            "claim_id",
            sa.String(36),
            sa.ForeignKey("action_execution_claims.id"),
        ),
        sa.Column("provider_name", sa.String(128)),
        sa.Column("receipt_id", sa.String(36), sa.ForeignKey("action_receipts.id")),
        sa.Column("created_at", sa.String(27), nullable=False),
        sa.Column("expires_at", sa.String(27), nullable=False),
        sa.Column("executed_at", sa.String(27)),
        sa.CheckConstraint(
            "length(id)=36 AND length(admin_session_id)=36 AND length(proposal_id)=36 "
            "AND length(idempotency_key)=36"
        ),
        sa.CheckConstraint(
            "owner_generation >= 1 AND profile_version >= 1 AND session_version >= 1"
        ),
        sa.CheckConstraint("access_mode IN ('loopback','lan_https')"),
        sa.CheckConstraint(
            "(access_mode='loopback' AND lan_origin_generation IS NULL) OR "
            "(access_mode='lan_https' AND lan_origin_generation >= 1)"
        ),
        sa.CheckConstraint("length(intent_commitment_key_id) BETWEEN 1 AND 128"),
        sa.CheckConstraint(
            "typeof(intent_commitment_hmac)='blob' AND length(intent_commitment_hmac)=32"
        ),
        sa.CheckConstraint(
            "typeof(display_ciphertext)='blob' AND length(display_ciphertext) BETWEEN 1 AND 16384"
        ),
        sa.CheckConstraint("typeof(display_nonce)='blob' AND length(display_nonce)=24"),
        sa.CheckConstraint("typeof(wrapped_dek)='blob' AND length(wrapped_dek)=48"),
        sa.CheckConstraint("length(root_key_id) BETWEEN 1 AND 128"),
        sa.CheckConstraint("state IN ('open','external_pending','executed','expired')"),
        sa.CheckConstraint(
            "(grant_id IS NULL OR length(grant_id)=36) AND "
            "(claim_id IS NULL OR length(claim_id)=36) AND "
            "(provider_name IS NULL OR length(provider_name) BETWEEN 1 AND 128) AND "
            "(receipt_id IS NULL OR length(receipt_id)=36)"
        ),
        sa.CheckConstraint(f"created_at {_UTC} AND expires_at {_UTC}"),
        sa.CheckConstraint(f"executed_at IS NULL OR executed_at {_UTC}"),
        sa.CheckConstraint("expires_at > created_at"),
        sa.CheckConstraint(
            "executed_at IS NULL OR (executed_at >= created_at AND executed_at < expires_at)"
        ),
        sa.CheckConstraint(
            "(state='open' AND grant_id IS NULL AND claim_id IS NULL "
            "AND provider_name IS NULL AND receipt_id IS NULL AND executed_at IS NULL) OR "
            "(state='external_pending' AND grant_id IS NOT NULL AND claim_id IS NOT NULL "
            "AND provider_name IS NOT NULL AND receipt_id IS NULL AND executed_at IS NULL) OR "
            "(state='executed' AND grant_id IS NOT NULL AND receipt_id IS NOT NULL "
            "AND executed_at IS NOT NULL AND ((claim_id IS NULL AND provider_name IS NULL) OR "
            "(claim_id IS NOT NULL AND provider_name IS NOT NULL))) OR "
            "(state='expired' AND grant_id IS NULL AND claim_id IS NULL "
            "AND provider_name IS NULL AND receipt_id IS NULL AND executed_at IS NULL)"
        ),
        sa.UniqueConstraint(
            "admin_session_id",
            "idempotency_key",
            name="uq_prepared_mutations_session_idempotency",
        ),
        sa.UniqueConstraint("proposal_id", name="uq_prepared_mutations_proposal"),
    )
    op.create_index(
        "ix_prepared_mutations_session_state",
        "prepared_mutations",
        ["admin_session_id", "state", "expires_at"],
    )
    op.create_index(
        "ix_prepared_mutations_external_pending",
        "prepared_mutations",
        ["state", "provider_name", "created_at"],
    )
    op.create_table(
        "lan_origin_commissioning",
        sa.Column("singleton_id", sa.Integer, primary_key=True),
        sa.Column("generation", sa.Integer, nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("canonical_json", sa.Text, nullable=False),
        sa.Column("commissioning_sha256", sa.String(64), nullable=False),
        sa.Column("committed_at", sa.String(27), nullable=False),
        sa.Column("last_verified_at", sa.String(27)),
        sa.Column("last_failure_code", sa.String(64)),
        sa.CheckConstraint("singleton_id=1"),
        sa.CheckConstraint("generation >= 1"),
        sa.CheckConstraint("state IN ('pending_verification','enabled','disabled_drift')"),
        sa.CheckConstraint("length(canonical_json) BETWEEN 2 AND 32768"),
        sa.CheckConstraint("length(commissioning_sha256)=64"),
        sa.CheckConstraint(f"committed_at {_UTC}"),
        sa.CheckConstraint(f"last_verified_at IS NULL OR last_verified_at {_UTC}"),
        sa.CheckConstraint(
            "last_failure_code IS NULL OR length(last_failure_code) BETWEEN 1 AND 64"
        ),
        sa.CheckConstraint(
            "(state='enabled' AND last_verified_at IS NOT NULL "
            "AND last_failure_code IS NULL) OR "
            "(state IN ('pending_verification','disabled_drift') AND "
            "last_verified_at IS NULL)"
        ),
    )
    op.create_table(
        "lan_admin_sessions",
        sa.Column(
            "admin_session_id",
            sa.String(36),
            sa.ForeignKey("admin_sessions.id"),
            primary_key=True,
        ),
        sa.Column("origin_generation", sa.Integer, nullable=False),
        sa.Column("created_at", sa.String(27), nullable=False),
        sa.Column("revoked_at", sa.String(27)),
        sa.Column("revocation_reason", sa.String(64)),
        sa.CheckConstraint("length(admin_session_id)=36"),
        sa.CheckConstraint("origin_generation >= 1"),
        sa.CheckConstraint(f"created_at {_UTC}"),
        sa.CheckConstraint(f"revoked_at IS NULL OR revoked_at {_UTC}"),
        sa.CheckConstraint("revoked_at IS NULL OR revoked_at >= created_at"),
        sa.CheckConstraint(
            "revocation_reason IS NULL OR length(revocation_reason) BETWEEN 1 AND 64"
        ),
        sa.CheckConstraint(
            "(revoked_at IS NULL AND revocation_reason IS NULL) OR "
            "(revoked_at IS NOT NULL AND revocation_reason IS NOT NULL)"
        ),
    )
    op.create_index(
        "ix_lan_admin_sessions_generation_active",
        "lan_admin_sessions",
        ["origin_generation", "revoked_at"],
    )
    op.create_table(
        "lan_origin_cleanup_jobs",
        sa.Column("origin_generation", sa.Integer, primary_key=True),
        sa.Column("reason_code", sa.String(64), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("socket_closed", sa.Integer, nullable=False),
        sa.Column("sessions_revoked", sa.Integer, nullable=False),
        sa.Column("origin_disabled", sa.Integer, nullable=False),
        sa.Column("socket_receipt_id", sa.String(36)),
        sa.Column("sessions_receipt_id", sa.String(36)),
        sa.Column("disable_receipt_id", sa.String(36)),
        sa.Column("lease_owner", sa.String(36)),
        sa.Column("lease_fence", sa.Integer, nullable=False, server_default="0"),
        sa.Column("leased_until", sa.String(27)),
        sa.Column("attempt_count", sa.Integer, nullable=False),
        sa.Column("created_at", sa.String(27), nullable=False),
        sa.Column("completed_at", sa.String(27)),
        sa.Column("last_error", sa.String(128)),
        sa.CheckConstraint("origin_generation >= 1"),
        sa.CheckConstraint("length(reason_code) BETWEEN 1 AND 64"),
        sa.CheckConstraint("state IN ('pending','processing','completed')"),
        sa.CheckConstraint(
            "typeof(socket_closed)='integer' AND socket_closed IN (0,1) AND "
            "typeof(sessions_revoked)='integer' AND sessions_revoked IN (0,1) AND "
            "typeof(origin_disabled)='integer' AND origin_disabled IN (0,1)"
        ),
        sa.CheckConstraint(
            "(socket_receipt_id IS NULL OR length(socket_receipt_id)=36) AND "
            "(sessions_receipt_id IS NULL OR length(sessions_receipt_id)=36) AND "
            "(disable_receipt_id IS NULL OR length(disable_receipt_id)=36)"
        ),
        sa.CheckConstraint("lease_owner IS NULL OR length(lease_owner) BETWEEN 1 AND 36"),
        sa.CheckConstraint("lease_fence >= 0 AND attempt_count >= 0"),
        sa.CheckConstraint(f"leased_until IS NULL OR leased_until {_UTC}"),
        sa.CheckConstraint(f"created_at {_UTC}"),
        sa.CheckConstraint(f"completed_at IS NULL OR completed_at {_UTC}"),
        sa.CheckConstraint("completed_at IS NULL OR completed_at >= created_at"),
        sa.CheckConstraint("last_error IS NULL OR length(last_error) BETWEEN 1 AND 128"),
        sa.CheckConstraint(
            "(socket_closed=0 AND socket_receipt_id IS NULL OR "
            "socket_closed=1 AND socket_receipt_id IS NOT NULL) AND "
            "(sessions_revoked=0 AND sessions_receipt_id IS NULL OR "
            "sessions_revoked=1 AND sessions_receipt_id IS NOT NULL) AND "
            "(origin_disabled=0 AND disable_receipt_id IS NULL OR "
            "origin_disabled=1 AND disable_receipt_id IS NOT NULL)"
        ),
        sa.CheckConstraint(
            "(state='pending' AND lease_owner IS NULL AND leased_until IS NULL "
            "AND completed_at IS NULL) OR "
            "(state='processing' AND lease_owner IS NOT NULL AND leased_until IS NOT NULL "
            "AND lease_fence>0 AND completed_at IS NULL) OR "
            "(state='completed' AND lease_owner IS NULL AND leased_until IS NULL "
            "AND completed_at IS NOT NULL AND socket_closed=1 "
            "AND sessions_revoked=1 AND origin_disabled=1)"
        ),
    )
    op.create_index(
        "ix_lan_origin_cleanup_jobs_drain",
        "lan_origin_cleanup_jobs",
        ["state", "leased_until", "created_at"],
    )


def downgrade() -> None:
    bind = op.get_bind()
    lan_session_count = bind.exec_driver_sql(
        "SELECT count(*) FROM admin_sessions WHERE access_mode='lan_https'"
    ).scalar_one()
    if lan_session_count:
        raise RuntimeError("admin_sessions_lan_https_requires_0008")
    nonterminal_prepared_count = bind.exec_driver_sql(
        "SELECT count(*) FROM prepared_mutations WHERE state IN ('open','external_pending')"
    ).scalar_one()
    if nonterminal_prepared_count:
        raise RuntimeError("prepared_mutations_non_terminal_requires_0008")
    incomplete_cleanup_count = bind.exec_driver_sql(
        "SELECT count(*) FROM lan_origin_cleanup_jobs WHERE state!='completed'"
    ).scalar_one()
    if incomplete_cleanup_count:
        raise RuntimeError("lan_origin_cleanup_jobs_incomplete_requires_0008")
    op.drop_index("ix_lan_origin_cleanup_jobs_drain", table_name="lan_origin_cleanup_jobs")
    op.drop_table("lan_origin_cleanup_jobs")
    op.drop_index(
        "ix_lan_admin_sessions_generation_active",
        table_name="lan_admin_sessions",
    )
    op.drop_table("lan_admin_sessions")
    op.drop_table("lan_origin_commissioning")
    op.drop_index(
        "ix_prepared_mutations_external_pending",
        table_name="prepared_mutations",
    )
    op.drop_index(
        "ix_prepared_mutations_session_state",
        table_name="prepared_mutations",
    )
    op.drop_table("prepared_mutations")
    _recreate_admin_sessions("access_mode IN ('loopback')")


def _recreate_admin_sessions(access_mode_check: str) -> None:
    op.drop_index("ix_admin_sessions_subject_active", table_name="admin_sessions")
    op.rename_table("admin_sessions", "admin_sessions_rebuild")
    _create_admin_sessions(access_mode_check)
    op.execute(
        "INSERT INTO admin_sessions "
        "(id,household_id,subject_id,auth_grant_id,owner_generation,profile_version,"
        "session_version,access_mode,authenticated_at,idle_expires_at,absolute_expires_at,"
        "revoked_at) "
        "SELECT id,household_id,subject_id,auth_grant_id,owner_generation,profile_version,"
        "session_version,access_mode,authenticated_at,idle_expires_at,absolute_expires_at,"
        "revoked_at FROM admin_sessions_rebuild"
    )
    op.drop_table("admin_sessions_rebuild")
    op.create_index(
        "ix_admin_sessions_subject_active",
        "admin_sessions",
        ["subject_id", "revoked_at", "idle_expires_at"],
    )


def _create_admin_sessions(access_mode_check: str) -> None:
    op.create_table(
        "admin_sessions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("household_id", sa.String(36), sa.ForeignKey("households.id"), nullable=False),
        sa.Column("subject_id", sa.String(36), sa.ForeignKey("subjects.id"), nullable=False),
        sa.Column("auth_grant_id", sa.String(36), sa.ForeignKey("authentication_grants.id")),
        sa.Column("owner_generation", sa.Integer, nullable=False),
        sa.Column("profile_version", sa.Integer, nullable=False),
        sa.Column("session_version", sa.Integer, nullable=False),
        sa.Column("access_mode", sa.String(16), nullable=False),
        sa.Column("authenticated_at", sa.String(27), nullable=False),
        sa.Column("idle_expires_at", sa.String(27), nullable=False),
        sa.Column("absolute_expires_at", sa.String(27), nullable=False),
        sa.Column("revoked_at", sa.String(27)),
        sa.CheckConstraint(
            "length(id)=36 AND length(household_id)=36 AND length(subject_id)=36 "
            "AND (auth_grant_id IS NULL OR length(auth_grant_id)=36)"
        ),
        sa.CheckConstraint("owner_generation >= 1"),
        sa.CheckConstraint("profile_version >= 1"),
        sa.CheckConstraint("session_version >= 1"),
        sa.CheckConstraint(access_mode_check),
        sa.CheckConstraint(
            f"authenticated_at {_UTC} AND idle_expires_at {_UTC} AND absolute_expires_at {_UTC}"
        ),
        sa.CheckConstraint(f"revoked_at IS NULL OR revoked_at {_UTC}"),
        sa.CheckConstraint(
            "authenticated_at < idle_expires_at AND idle_expires_at <= absolute_expires_at"
        ),
    )
