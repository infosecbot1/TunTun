from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0010_production_webauthn"
down_revision = "0009_lifecycle_action_results"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "webauthn_credentials",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("household_id", sa.String(36), sa.ForeignKey("households.id"), nullable=False),
        sa.Column("subject_id", sa.String(36), sa.ForeignKey("subjects.id"), nullable=False),
        sa.Column("capability", sa.String(32), nullable=False),
        sa.Column("credential_id_bytes", sa.LargeBinary(), nullable=False),
        sa.Column("credential_id_sha256", sa.LargeBinary(32), nullable=False, unique=True),
        sa.Column("public_key_cose", sa.LargeBinary(), nullable=False),
        sa.Column("user_handle", sa.LargeBinary(), nullable=False),
        sa.Column("sign_count", sa.Integer(), nullable=False),
        sa.Column("transports_json", sa.Text(), nullable=False),
        sa.Column("rp_id", sa.String(253), nullable=False),
        sa.Column("origin", sa.String(512), nullable=False),
        sa.Column("owner_generation", sa.Integer(), nullable=False),
        sa.Column("profile_version", sa.Integer(), nullable=False),
        sa.Column("credential_version", sa.Integer(), nullable=False),
        sa.Column("aaguid", sa.String(36), nullable=False),
        sa.Column("attestation_format", sa.String(32), nullable=False),
        sa.Column("device_type", sa.String(32), nullable=False),
        sa.Column("backed_up", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.String(27), nullable=False),
        sa.Column("last_used_at", sa.String(27)),
        sa.Column("revoked_at", sa.String(27)),
        sa.CheckConstraint("length(id)=36"),
        sa.CheckConstraint("length(household_id)=36"),
        sa.CheckConstraint("length(subject_id)=36"),
        sa.CheckConstraint("capability IN ('owner_admin','adult_self_consent','profile_persona')"),
        sa.CheckConstraint("length(credential_id_bytes) BETWEEN 1 AND 1024"),
        sa.CheckConstraint("length(credential_id_sha256)=32"),
        sa.CheckConstraint("length(public_key_cose) BETWEEN 16 AND 8192"),
        sa.CheckConstraint("length(user_handle) BETWEEN 1 AND 64"),
        sa.CheckConstraint("sign_count>=0"),
        sa.CheckConstraint("length(transports_json) BETWEEN 2 AND 256"),
        sa.CheckConstraint("length(rp_id) BETWEEN 1 AND 253"),
        sa.CheckConstraint("length(origin) BETWEEN 1 AND 512"),
        sa.CheckConstraint("owner_generation>=1"),
        sa.CheckConstraint("profile_version>=1"),
        sa.CheckConstraint("credential_version>=1"),
        sa.CheckConstraint("length(aaguid)=36"),
        sa.CheckConstraint("length(attestation_format) BETWEEN 1 AND 32"),
        sa.CheckConstraint("length(device_type) BETWEEN 1 AND 32"),
        sa.CheckConstraint("backed_up IN (0,1)"),
    )
    op.create_index(
        "ix_webauthn_credentials_subject",
        "webauthn_credentials",
        ["household_id", "subject_id", "revoked_at"],
    )

    op.create_table(
        "webauthn_session_authorities",
        sa.Column(
            "admin_session_id",
            sa.String(36),
            sa.ForeignKey("admin_sessions.id"),
            primary_key=True,
        ),
        sa.Column(
            "credential_id",
            sa.String(36),
            sa.ForeignKey("webauthn_credentials.id"),
            nullable=False,
        ),
        sa.Column("credential_version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.String(27), nullable=False),
        sa.CheckConstraint("length(admin_session_id)=36"),
        sa.CheckConstraint("length(credential_id)=36"),
        sa.CheckConstraint("credential_version>=1"),
    )
    op.create_index(
        "ix_webauthn_session_authorities_credential",
        "webauthn_session_authorities",
        ["credential_id", "credential_version"],
    )

    op.create_table(
        "webauthn_challenges",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("purpose", sa.String(16), nullable=False),
        sa.Column("challenge_bytes", sa.LargeBinary(32), nullable=False),
        sa.Column("challenge_sha256", sa.LargeBinary(32), nullable=False),
        sa.Column("public_key_options_json", sa.LargeBinary(), nullable=False),
        sa.Column("binding_json", sa.LargeBinary()),
        sa.Column("binding_hmac_key_id", sa.String(128)),
        sa.Column("binding_hmac", sa.LargeBinary(32)),
        sa.Column("snapshot_hmac_key_id", sa.String(128), nullable=False),
        sa.Column("snapshot_hmac", sa.LargeBinary(32), nullable=False),
        sa.Column("household_id", sa.String(36), sa.ForeignKey("households.id"), nullable=False),
        sa.Column("subject_id", sa.String(36), sa.ForeignKey("subjects.id")),
        sa.Column("credential_id", sa.String(36)),
        sa.Column("prepared_mutation_id", sa.String(36), sa.ForeignKey("prepared_mutations.id")),
        sa.Column("auth_grant_id", sa.String(36), sa.ForeignKey("authentication_grants.id")),
        sa.Column("admin_session_id", sa.String(36), sa.ForeignKey("admin_sessions.id")),
        sa.Column("idempotency_key", sa.String(36)),
        sa.Column("access_mode", sa.String(16), nullable=False),
        sa.Column("rp_id", sa.String(253), nullable=False),
        sa.Column("origin", sa.String(512), nullable=False),
        sa.Column("capability", sa.String(32)),
        sa.Column("owner_generation", sa.Integer(), nullable=False),
        sa.Column("profile_version", sa.Integer(), nullable=False),
        sa.Column("session_version", sa.Integer()),
        sa.Column("issued_at", sa.String(27), nullable=False),
        sa.Column("expires_at", sa.String(27), nullable=False),
        sa.Column("consumed_at", sa.String(27)),
        sa.CheckConstraint("length(id)=36"),
        sa.CheckConstraint("purpose IN ('login','registration','step_up','restore')"),
        sa.CheckConstraint("length(challenge_bytes)=32"),
        sa.CheckConstraint("length(challenge_sha256)=32"),
        sa.CheckConstraint("length(public_key_options_json) BETWEEN 2 AND 16384"),
        sa.CheckConstraint("binding_json IS NULL OR length(binding_json) BETWEEN 2 AND 65536"),
        sa.CheckConstraint(
            "binding_hmac_key_id IS NULL OR length(binding_hmac_key_id) BETWEEN 1 AND 128"
        ),
        sa.CheckConstraint("binding_hmac IS NULL OR length(binding_hmac)=32"),
        sa.CheckConstraint("length(snapshot_hmac_key_id) BETWEEN 1 AND 128"),
        sa.CheckConstraint("length(snapshot_hmac)=32"),
        sa.CheckConstraint(
            "(purpose='login' AND binding_json IS NULL AND binding_hmac_key_id IS NULL "
            "AND binding_hmac IS NULL) OR (purpose IN ('registration','step_up','restore') "
            "AND binding_json IS NOT NULL AND binding_hmac_key_id IS NOT NULL "
            "AND binding_hmac IS NOT NULL)",
            name="ck_webauthn_challenge_action_snapshot",
        ),
        sa.CheckConstraint("length(household_id)=36"),
        sa.CheckConstraint("subject_id IS NULL OR length(subject_id)=36"),
        sa.CheckConstraint("credential_id IS NULL OR length(credential_id)=36"),
        sa.CheckConstraint("prepared_mutation_id IS NULL OR length(prepared_mutation_id)=36"),
        sa.CheckConstraint("auth_grant_id IS NULL OR length(auth_grant_id)=36"),
        sa.CheckConstraint("admin_session_id IS NULL OR length(admin_session_id)=36"),
        sa.CheckConstraint("idempotency_key IS NULL OR length(idempotency_key)=36"),
        sa.CheckConstraint("access_mode IN ('loopback','lan_https')"),
        sa.CheckConstraint("length(rp_id) BETWEEN 1 AND 253"),
        sa.CheckConstraint("length(origin) BETWEEN 1 AND 512"),
        sa.CheckConstraint(
            "capability IS NULL OR capability IN "
            "('owner_admin','adult_self_consent','profile_persona')"
        ),
        sa.CheckConstraint("owner_generation>=1"),
        sa.CheckConstraint("profile_version>=1"),
        sa.CheckConstraint("session_version IS NULL OR session_version>=1"),
        sa.CheckConstraint("issued_at < expires_at"),
        sa.CheckConstraint(
            "(purpose='login' AND subject_id IS NULL AND credential_id IS NULL "
            "AND prepared_mutation_id IS NULL AND auth_grant_id IS NULL "
            "AND admin_session_id IS NULL AND idempotency_key IS NULL "
            "AND capability='owner_admin' AND session_version IS NULL) OR "
            "(purpose='registration' AND subject_id IS NOT NULL AND credential_id IS NOT NULL "
            "AND prepared_mutation_id IS NULL AND auth_grant_id IS NOT NULL "
            "AND admin_session_id IS NOT NULL AND idempotency_key IS NOT NULL "
            "AND capability IS NOT NULL AND session_version IS NOT NULL) OR "
            "(purpose='step_up' AND subject_id IS NOT NULL AND credential_id IS NULL "
            "AND prepared_mutation_id IS NOT NULL AND auth_grant_id IS NULL "
            "AND admin_session_id IS NOT NULL AND idempotency_key IS NOT NULL "
            "AND capability='owner_admin' AND session_version IS NOT NULL) OR "
            "(purpose='restore' AND subject_id IS NOT NULL AND credential_id IS NULL "
            "AND prepared_mutation_id IS NULL AND auth_grant_id IS NULL "
            "AND admin_session_id IS NULL AND idempotency_key IS NOT NULL "
            "AND capability='owner_admin' AND session_version IS NULL)",
            name="ck_webauthn_challenge_purpose_binding",
        ),
        sa.UniqueConstraint("purpose", "challenge_sha256", name="uq_webauthn_challenge_hash"),
        sa.UniqueConstraint("credential_id", name="uq_webauthn_challenge_credential_reservation"),
    )
    op.create_index(
        "ix_webauthn_challenges_expiry",
        "webauthn_challenges",
        ["purpose", "expires_at", "consumed_at"],
    )
    op.create_index(
        "ix_webauthn_challenges_subject",
        "webauthn_challenges",
        ["household_id", "subject_id", "purpose"],
    )

    op.create_table(
        "webauthn_rate_limits",
        sa.Column("source_bucket_sha256", sa.LargeBinary(32), primary_key=True),
        sa.Column("window_started_at", sa.String(27), nullable=False),
        sa.Column("last_request_at", sa.String(27), nullable=False),
        sa.Column("request_count", sa.Integer(), nullable=False),
        sa.CheckConstraint("length(source_bucket_sha256)=32"),
        sa.CheckConstraint("length(window_started_at)=27"),
        sa.CheckConstraint("length(last_request_at)=27"),
        sa.CheckConstraint("window_started_at<=last_request_at"),
        sa.CheckConstraint("request_count BETWEEN 1 AND 10"),
    )
    op.create_index(
        "ix_webauthn_rate_limits_last_request",
        "webauthn_rate_limits",
        ["last_request_at"],
    )

    op.create_table(
        "loopback_session_proofs",
        sa.Column("token_sha256", sa.LargeBinary(32), primary_key=True),
        sa.Column(
            "admin_session_id",
            sa.String(36),
            sa.ForeignKey("admin_sessions.id"),
            nullable=False,
        ),
        sa.Column("proof_public_key_p256_jwk_json", sa.LargeBinary(), nullable=False),
        sa.Column("current_nonce_sha256", sa.LargeBinary(32), nullable=False),
        sa.Column("issued_at", sa.String(27), nullable=False),
        sa.Column("nonce_issued_at", sa.String(27), nullable=False),
        sa.Column("revoked_at", sa.String(27)),
        sa.CheckConstraint("length(token_sha256)=32"),
        sa.CheckConstraint("length(admin_session_id)=36"),
        sa.CheckConstraint("length(proof_public_key_p256_jwk_json) BETWEEN 32 AND 2048"),
        sa.CheckConstraint("length(current_nonce_sha256)=32"),
    )
    op.create_index(
        "ix_loopback_session_proofs_session",
        "loopback_session_proofs",
        ["admin_session_id", "revoked_at"],
    )

    op.create_table(
        "loopback_dpop_replays",
        sa.Column("jti_sha256", sa.LargeBinary(32), primary_key=True),
        sa.Column(
            "token_sha256",
            sa.LargeBinary(32),
            sa.ForeignKey("loopback_session_proofs.token_sha256"),
            nullable=False,
        ),
        sa.Column("seen_at", sa.String(27), nullable=False),
        sa.Column("expires_at", sa.String(27), nullable=False),
        sa.CheckConstraint("length(jti_sha256)=32"),
        sa.CheckConstraint("length(token_sha256)=32"),
        sa.CheckConstraint("seen_at < expires_at"),
    )
    op.create_index(
        "ix_loopback_dpop_replays_expiry",
        "loopback_dpop_replays",
        ["expires_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_loopback_dpop_replays_expiry", table_name="loopback_dpop_replays")
    op.drop_table("loopback_dpop_replays")
    op.drop_index("ix_loopback_session_proofs_session", table_name="loopback_session_proofs")
    op.drop_table("loopback_session_proofs")
    op.drop_index(
        "ix_webauthn_rate_limits_last_request",
        table_name="webauthn_rate_limits",
    )
    op.drop_table("webauthn_rate_limits")
    op.drop_index("ix_webauthn_challenges_subject", table_name="webauthn_challenges")
    op.drop_index("ix_webauthn_challenges_expiry", table_name="webauthn_challenges")
    op.drop_table("webauthn_challenges")
    op.drop_index(
        "ix_webauthn_session_authorities_credential",
        table_name="webauthn_session_authorities",
    )
    op.drop_table("webauthn_session_authorities")
    op.drop_index("ix_webauthn_credentials_subject", table_name="webauthn_credentials")
    op.drop_table("webauthn_credentials")
