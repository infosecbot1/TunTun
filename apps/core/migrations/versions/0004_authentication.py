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
        sa.Column("verifier_hmac", sa.LargeBinary, nullable=False),
        sa.Column("active", sa.Integer, nullable=False),
        sa.Column("authority_generation", sa.Integer, nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("created_at", sa.String(27), nullable=False),
        sa.Column("revoked_at", sa.String(27)),
        sa.CheckConstraint("length(id)=36 AND length(household_id)=36 AND length(subject_id)=36"),
        sa.CheckConstraint("factor IN ('pin','passkey','recovery')"),
        sa.CheckConstraint("capability IN ('owner_admin','adult_self_consent','profile_persona')"),
        sa.CheckConstraint("length(verifier_key_id) BETWEEN 1 AND 128"),
        sa.CheckConstraint("typeof(verifier_hmac)='blob' AND length(verifier_hmac)=32"),
        sa.CheckConstraint("active IN (0,1)"),
        sa.CheckConstraint("authority_generation >= 1"),
        sa.CheckConstraint("version >= 1"),
        sa.CheckConstraint(f"created_at {utc}"),
        sa.CheckConstraint(f"revoked_at IS NULL OR revoked_at {utc}"),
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
