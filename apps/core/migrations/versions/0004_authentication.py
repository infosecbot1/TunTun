from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004_authentication"
down_revision = "0003_biometric_template_enrollment_binding"
branch_labels = None
depends_on = None


def upgrade() -> None:
    utc = "GLOB '????-??-??T??:??:??.??????Z'"
    op.create_table(
        "auth_credentials",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("household_id", sa.String(36), sa.ForeignKey("households.id"), nullable=False),
        sa.Column("subject_id", sa.String(36), sa.ForeignKey("subjects.id"), nullable=False),
        sa.Column("factor", sa.String(16), nullable=False),
        sa.Column("capability", sa.String(32), nullable=False),
        sa.Column("verifier_key_id", sa.String(128), nullable=False),
        sa.Column("verifier_scheme", sa.String(32), nullable=False),
        sa.Column("verifier_salt", sa.LargeBinary, nullable=False),
        sa.Column("verifier_hmac", sa.LargeBinary, nullable=False),
        sa.Column("active", sa.Integer, nullable=False),
        sa.Column("authority_generation", sa.Integer, nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("created_at", sa.String(27), nullable=False),
        sa.Column("revoked_at", sa.String(27)),
        sa.Column("failed_attempts", sa.Integer, nullable=False),
        sa.Column("throttle_until", sa.String(27)),
        sa.Column("last_failed_at", sa.String(27)),
        sa.CheckConstraint("length(id)=36 AND length(household_id)=36 AND length(subject_id)=36"),
        sa.CheckConstraint("factor IN ('pin','passkey','recovery')"),
        sa.CheckConstraint("capability IN ('owner_admin','adult_self_consent','profile_persona')"),
        sa.CheckConstraint("length(verifier_key_id) BETWEEN 1 AND 128"),
        sa.CheckConstraint("verifier_scheme IN ('hmac-sha256','scrypt-sha256-v1')"),
        sa.CheckConstraint(
            "typeof(verifier_salt)='blob' AND "
            "((verifier_scheme='hmac-sha256' AND length(verifier_salt)=0) OR "
            "(verifier_scheme='scrypt-sha256-v1' AND length(verifier_salt)=16))"
        ),
        sa.CheckConstraint("typeof(verifier_hmac)='blob' AND length(verifier_hmac)=32"),
        sa.CheckConstraint("active IN (0,1)"),
        sa.CheckConstraint("authority_generation >= 1"),
        sa.CheckConstraint("version >= 1"),
        sa.CheckConstraint(f"created_at {utc}"),
        sa.CheckConstraint(f"revoked_at IS NULL OR revoked_at {utc}"),
        sa.CheckConstraint("failed_attempts >= 0 AND failed_attempts <= 20"),
        sa.CheckConstraint(f"throttle_until IS NULL OR throttle_until {utc}"),
        sa.CheckConstraint(f"last_failed_at IS NULL OR last_failed_at {utc}"),
        sa.CheckConstraint("(active=1 AND revoked_at IS NULL) OR active=0"),
    )
    op.create_index(
        "ix_auth_credentials_subject_active",
        "auth_credentials",
        ["subject_id", "active", "factor"],
    )

    op.create_table(
        "authentication_challenges",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("household_id", sa.String(36), sa.ForeignKey("households.id"), nullable=False),
        sa.Column("subject_id", sa.String(36), sa.ForeignKey("subjects.id"), nullable=False),
        sa.Column("credential_id", sa.String(36), sa.ForeignKey("auth_credentials.id")),
        sa.Column("binding_json", sa.LargeBinary, nullable=False),
        sa.Column("binding_hmac_key_id", sa.String(128), nullable=False),
        sa.Column("binding_hmac", sa.LargeBinary, nullable=False),
        sa.Column("requested_assurance", sa.String(32), nullable=False),
        sa.Column("factor", sa.String(16), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("issued_at", sa.String(27), nullable=False),
        sa.Column("expires_at", sa.String(27), nullable=False),
        sa.Column("verified_at", sa.String(27)),
        sa.CheckConstraint(
            "length(id)=36 AND length(household_id)=36 AND length(subject_id)=36 "
            "AND (credential_id IS NULL OR length(credential_id)=36)"
        ),
        sa.CheckConstraint(
            "typeof(binding_json)='blob' AND length(binding_json) BETWEEN 1 AND 8192"
        ),
        sa.CheckConstraint("length(binding_hmac_key_id) BETWEEN 1 AND 128"),
        sa.CheckConstraint("typeof(binding_hmac)='blob' AND length(binding_hmac)=32"),
        sa.CheckConstraint(
            "requested_assurance IN "
            "('confirmed','pin_verified','passkey_verified','recovery_verified')"
        ),
        sa.CheckConstraint("factor IN ('confirmation','pin','passkey','recovery')"),
        sa.CheckConstraint("state IN ('open','verified','denied','expired')"),
        sa.CheckConstraint(f"issued_at {utc} AND expires_at {utc}"),
        sa.CheckConstraint(f"verified_at IS NULL OR verified_at {utc}"),
        sa.CheckConstraint("expires_at > issued_at"),
        sa.CheckConstraint(
            "(state='open' AND verified_at IS NULL) OR "
            "(state IN ('verified','denied','expired') AND verified_at IS NOT NULL)"
        ),
    )
    op.create_index(
        "ix_authentication_challenges_subject_state",
        "authentication_challenges",
        ["subject_id", "state", "expires_at"],
    )

    op.create_table(
        "authentication_grants",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "challenge_id",
            sa.String(36),
            sa.ForeignKey("authentication_challenges.id"),
            nullable=False,
        ),
        sa.Column("household_id", sa.String(36), sa.ForeignKey("households.id"), nullable=False),
        sa.Column("subject_id", sa.String(36), sa.ForeignKey("subjects.id"), nullable=False),
        sa.Column("binding_json", sa.LargeBinary, nullable=False),
        sa.Column("binding_hmac_key_id", sa.String(128), nullable=False),
        sa.Column("binding_hmac", sa.LargeBinary, nullable=False),
        sa.Column("assurance", sa.String(32), nullable=False),
        sa.Column("assurance_source", sa.String(32), nullable=False),
        sa.Column("subject_authority_generation", sa.Integer, nullable=False),
        sa.Column("issued_at", sa.String(27), nullable=False),
        sa.Column("expires_at", sa.String(27), nullable=False),
        sa.Column("consumed_at", sa.String(27)),
        sa.CheckConstraint(
            "length(id)=36 AND length(challenge_id)=36 AND length(household_id)=36 "
            "AND length(subject_id)=36"
        ),
        sa.CheckConstraint(
            "typeof(binding_json)='blob' AND length(binding_json) BETWEEN 1 AND 8192"
        ),
        sa.CheckConstraint("length(binding_hmac_key_id) BETWEEN 1 AND 128"),
        sa.CheckConstraint("typeof(binding_hmac)='blob' AND length(binding_hmac)=32"),
        sa.CheckConstraint(
            "assurance IN ('confirmed','pin_verified','passkey_verified','recovery_verified')"
        ),
        sa.CheckConstraint(
            "assurance_source IN ('explicit_confirmation','pin','passkey','recovery')"
        ),
        sa.CheckConstraint(
            "typeof(subject_authority_generation)='integer' AND subject_authority_generation >= 1"
        ),
        sa.CheckConstraint(f"issued_at {utc} AND expires_at {utc}"),
        sa.CheckConstraint(f"consumed_at IS NULL OR consumed_at {utc}"),
        sa.CheckConstraint("expires_at > issued_at"),
    )
    op.create_index(
        "ix_authentication_grants_subject_open",
        "authentication_grants",
        ["subject_id", "consumed_at", "expires_at"],
    )
    op.create_index(
        "ux_authentication_grants_challenge",
        "authentication_grants",
        ["challenge_id"],
        unique=True,
    )

    op.create_table(
        "action_proposals",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("household_id", sa.String(36), sa.ForeignKey("households.id"), nullable=False),
        sa.Column("subject_id", sa.String(36), sa.ForeignKey("subjects.id")),
        sa.Column("subject_authority_generation", sa.Integer),
        sa.Column("session_id", sa.String(36), sa.ForeignKey("sessions.id"), nullable=False),
        sa.Column("turn_id", sa.String(36), nullable=False),
        sa.Column("origin", sa.String(16), nullable=False),
        sa.Column("schema_version", sa.String(16), nullable=False),
        sa.Column("action_name", sa.String(128), nullable=False),
        sa.Column("resource_type", sa.String(64), nullable=False),
        sa.Column("resource_id", sa.String(36)),
        sa.Column("resource_scope", sa.String(256), nullable=False),
        sa.Column("draft_ciphertext", sa.LargeBinary, nullable=False),
        sa.Column("draft_nonce", sa.LargeBinary, nullable=False),
        sa.Column("wrapped_dek", sa.LargeBinary, nullable=False),
        sa.Column("root_key_id", sa.String(128), nullable=False),
        sa.Column("parameter_commitment_key_id", sa.String(128), nullable=False),
        sa.Column("parameter_commitment_hmac", sa.LargeBinary, nullable=False),
        sa.Column("draft_commitment_key_id", sa.String(128), nullable=False),
        sa.Column("draft_commitment_hmac", sa.LargeBinary, nullable=False),
        sa.Column("provenance_receipt_id", sa.String(36), nullable=False),
        sa.Column("provenance_commitment_key_id", sa.String(128), nullable=False),
        sa.Column("provenance_commitment_hmac", sa.LargeBinary, nullable=False),
        sa.Column("uncertainty_micros", sa.Integer, nullable=False),
        sa.Column("idempotency_key", sa.String(36), nullable=False),
        sa.Column("policy_version", sa.String(128), nullable=False),
        sa.Column("required_assurance", sa.String(32), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("execution_receipt_id", sa.String(36)),
        sa.Column("created_at", sa.String(27), nullable=False),
        sa.Column("expires_at", sa.String(27), nullable=False),
        sa.CheckConstraint(
            "length(id)=36 AND length(household_id)=36 AND length(session_id)=36 "
            "AND length(turn_id)=36 AND length(idempotency_key)=36"
        ),
        sa.CheckConstraint(
            "(subject_id IS NULL AND subject_authority_generation IS NULL) OR "
            "(subject_id IS NOT NULL AND length(subject_id)=36 "
            "AND typeof(subject_authority_generation)='integer' "
            "AND subject_authority_generation >= 1)"
        ),
        sa.CheckConstraint("resource_id IS NULL OR length(resource_id)=36"),
        sa.CheckConstraint("origin IN ('provider','admin','local')"),
        sa.CheckConstraint("schema_version='1.0'"),
        sa.CheckConstraint("length(action_name) BETWEEN 1 AND 128"),
        sa.CheckConstraint("length(resource_type) BETWEEN 1 AND 64"),
        sa.CheckConstraint("length(resource_scope) BETWEEN 1 AND 256"),
        sa.CheckConstraint("typeof(draft_ciphertext)='blob' AND length(draft_ciphertext) > 0"),
        sa.CheckConstraint("typeof(draft_nonce)='blob' AND length(draft_nonce) > 0"),
        sa.CheckConstraint("typeof(wrapped_dek)='blob' AND length(wrapped_dek) > 0"),
        sa.CheckConstraint("length(root_key_id) BETWEEN 1 AND 128"),
        sa.CheckConstraint("length(parameter_commitment_key_id) BETWEEN 1 AND 128"),
        sa.CheckConstraint(
            "typeof(parameter_commitment_hmac)='blob' AND length(parameter_commitment_hmac)=32"
        ),
        sa.CheckConstraint("length(draft_commitment_key_id) BETWEEN 1 AND 128"),
        sa.CheckConstraint(
            "typeof(draft_commitment_hmac)='blob' AND length(draft_commitment_hmac)=32"
        ),
        sa.CheckConstraint("length(provenance_receipt_id)=36"),
        sa.CheckConstraint("length(provenance_commitment_key_id) BETWEEN 1 AND 128"),
        sa.CheckConstraint(
            "typeof(provenance_commitment_hmac)='blob' AND length(provenance_commitment_hmac)=32"
        ),
        sa.CheckConstraint(
            "typeof(uncertainty_micros)='integer' AND uncertainty_micros BETWEEN 0 AND 1000000"
        ),
        sa.CheckConstraint(
            "required_assurance IN "
            "('guest','identified','confirmed','pin_verified','passkey_verified',"
            "'recovery_verified')"
        ),
        sa.CheckConstraint("status IN ('pending','executed','expired')"),
        sa.CheckConstraint("(status='executed') = (execution_receipt_id IS NOT NULL)"),
        sa.CheckConstraint("execution_receipt_id IS NULL OR length(execution_receipt_id)=36"),
        sa.CheckConstraint(f"created_at {utc} AND expires_at {utc}"),
        sa.CheckConstraint("expires_at > created_at"),
        sa.UniqueConstraint(
            "household_id",
            "action_name",
            "resource_scope",
            "idempotency_key",
            name="uq_action_proposal_scope",
        ),
    )

    op.create_table(
        "action_receipts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "proposal_id",
            sa.String(36),
            sa.ForeignKey("action_proposals.id"),
            nullable=False,
        ),
        sa.Column("household_id", sa.String(36), sa.ForeignKey("households.id"), nullable=False),
        sa.Column("action_name", sa.String(128), nullable=False),
        sa.Column("resource_scope", sa.String(256), nullable=False),
        sa.Column("resource_id", sa.String(36)),
        sa.Column("idempotency_key", sa.String(36), nullable=False),
        sa.Column("outcome", sa.String(16), nullable=False),
        sa.Column("reason_code", sa.String(128), nullable=False),
        sa.Column("receipt_hmac_key_id", sa.String(128), nullable=False),
        sa.Column("receipt_hmac", sa.LargeBinary, nullable=False),
        sa.Column("occurred_at", sa.String(27), nullable=False),
        sa.CheckConstraint(
            "length(id)=36 AND length(proposal_id)=36 AND length(household_id)=36 "
            "AND length(idempotency_key)=36"
        ),
        sa.CheckConstraint("length(action_name) BETWEEN 1 AND 128"),
        sa.CheckConstraint("length(resource_scope) BETWEEN 1 AND 256"),
        sa.CheckConstraint("resource_id IS NULL OR length(resource_id)=36"),
        sa.CheckConstraint("outcome IN ('executed','denied','duplicate','failed')"),
        sa.CheckConstraint("length(reason_code) BETWEEN 1 AND 128"),
        sa.CheckConstraint("length(receipt_hmac_key_id) BETWEEN 1 AND 128"),
        sa.CheckConstraint("typeof(receipt_hmac)='blob' AND length(receipt_hmac)=32"),
        sa.CheckConstraint(f"occurred_at {utc}"),
        sa.UniqueConstraint("proposal_id", name="uq_action_receipts_proposal"),
        sa.UniqueConstraint(
            "household_id",
            "action_name",
            "resource_scope",
            "idempotency_key",
            name="uq_action_receipt_scope",
        ),
    )

    op.create_table(
        "action_execution_claims",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "proposal_id",
            sa.String(36),
            sa.ForeignKey("action_proposals.id"),
            nullable=False,
        ),
        sa.Column(
            "grant_id",
            sa.String(36),
            sa.ForeignKey("authentication_grants.id"),
            nullable=False,
        ),
        sa.Column("provider_name", sa.String(128), nullable=False),
        sa.Column("state", sa.String(32), nullable=False),
        sa.Column("receipt_id", sa.String(36), sa.ForeignKey("action_receipts.id")),
        sa.Column("claim_hmac_key_id", sa.String(128), nullable=False),
        sa.Column("claim_hmac", sa.LargeBinary, nullable=False),
        sa.Column("created_at", sa.String(27), nullable=False),
        sa.Column("sent_at", sa.String(27)),
        sa.Column("finished_at", sa.String(27)),
        sa.CheckConstraint(
            "length(id)=36 AND length(proposal_id)=36 AND length(grant_id)=36 "
            "AND (receipt_id IS NULL OR length(receipt_id)=36)"
        ),
        sa.CheckConstraint("length(provider_name) BETWEEN 1 AND 128"),
        sa.CheckConstraint("length(claim_hmac_key_id) BETWEEN 1 AND 128"),
        sa.CheckConstraint("typeof(claim_hmac)='blob' AND length(claim_hmac)=32"),
        sa.CheckConstraint(
            "state IN ('pending','sent','succeeded','ambiguous','cancelled_subject_revoked',"
            "'settled_subject_revoked')"
        ),
        sa.CheckConstraint(f"created_at {utc}"),
        sa.CheckConstraint(f"sent_at IS NULL OR sent_at {utc}"),
        sa.CheckConstraint(f"finished_at IS NULL OR finished_at {utc}"),
        sa.CheckConstraint(
            "(state='pending' AND sent_at IS NULL AND finished_at IS NULL "
            "AND receipt_id IS NULL) OR "
            "(state='sent' AND sent_at IS NOT NULL AND finished_at IS NULL "
            "AND receipt_id IS NULL) OR "
            "(state='succeeded' AND sent_at IS NOT NULL AND finished_at IS NOT NULL "
            "AND receipt_id IS NOT NULL) OR "
            "(state='ambiguous' AND sent_at IS NOT NULL AND finished_at IS NOT NULL "
            "AND receipt_id IS NULL) OR "
            "(state='cancelled_subject_revoked' AND sent_at IS NULL "
            "AND finished_at IS NOT NULL AND receipt_id IS NULL) OR "
            "(state='settled_subject_revoked' AND sent_at IS NOT NULL "
            "AND finished_at IS NOT NULL AND receipt_id IS NULL)"
        ),
        sa.CheckConstraint("sent_at IS NULL OR sent_at >= created_at"),
        sa.CheckConstraint("finished_at IS NULL OR finished_at >= COALESCE(sent_at,created_at)"),
        sa.UniqueConstraint("proposal_id", name="uq_action_execution_claims_proposal"),
    )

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
        sa.CheckConstraint("access_mode IN ('loopback')"),
        sa.CheckConstraint(
            f"authenticated_at {utc} AND idle_expires_at {utc} AND absolute_expires_at {utc}"
        ),
        sa.CheckConstraint(f"revoked_at IS NULL OR revoked_at {utc}"),
        sa.CheckConstraint(
            "authenticated_at < idle_expires_at AND idle_expires_at <= absolute_expires_at"
        ),
    )
    op.create_index(
        "ix_admin_sessions_subject_active",
        "admin_sessions",
        ["subject_id", "revoked_at", "idle_expires_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_admin_sessions_subject_active", table_name="admin_sessions")
    op.drop_table("admin_sessions")
    op.drop_table("action_execution_claims")
    op.drop_table("action_receipts")
    op.drop_table("action_proposals")
    op.drop_index("ux_authentication_grants_challenge", table_name="authentication_grants")
    op.drop_index("ix_authentication_grants_subject_open", table_name="authentication_grants")
    op.drop_table("authentication_grants")
    op.drop_index(
        "ix_authentication_challenges_subject_state",
        table_name="authentication_challenges",
    )
    op.drop_table("authentication_challenges")
    op.drop_index("ix_auth_credentials_subject_active", table_name="auth_credentials")
    op.drop_table("auth_credentials")
