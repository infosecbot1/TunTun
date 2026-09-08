from __future__ import annotations

from alembic import op

revision = "0013_restore_webauthn_challenge_compat"
down_revision = "0012_managed_backups"
branch_labels = None
depends_on = None

_WEB_AUTHN_CHALLENGE_COLUMNS = (
    "id",
    "purpose",
    "challenge_bytes",
    "challenge_sha256",
    "public_key_options_json",
    "binding_json",
    "binding_hmac_key_id",
    "binding_hmac",
    "snapshot_hmac_key_id",
    "snapshot_hmac",
    "household_id",
    "subject_id",
    "credential_id",
    "prepared_mutation_id",
    "auth_grant_id",
    "admin_session_id",
    "idempotency_key",
    "access_mode",
    "rp_id",
    "origin",
    "capability",
    "owner_generation",
    "profile_version",
    "session_version",
    "issued_at",
    "expires_at",
    "consumed_at",
)


def upgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_webauthn_challenges_subject")
    op.execute("DROP INDEX IF EXISTS ix_webauthn_challenges_expiry")
    op.execute(
        """
        CREATE TABLE webauthn_challenges_0013_restore_compat (
            id VARCHAR(36) NOT NULL PRIMARY KEY,
            purpose VARCHAR(16) NOT NULL,
            challenge_bytes BLOB NOT NULL,
            challenge_sha256 BLOB NOT NULL,
            public_key_options_json BLOB NOT NULL,
            binding_json BLOB,
            binding_hmac_key_id VARCHAR(128),
            binding_hmac BLOB,
            snapshot_hmac_key_id VARCHAR(128) NOT NULL,
            snapshot_hmac BLOB NOT NULL,
            household_id VARCHAR(36) NOT NULL REFERENCES households(id),
            subject_id VARCHAR(36) REFERENCES subjects(id),
            credential_id VARCHAR(36),
            prepared_mutation_id VARCHAR(36) REFERENCES prepared_mutations(id),
            auth_grant_id VARCHAR(36) REFERENCES authentication_grants(id),
            admin_session_id VARCHAR(36) REFERENCES admin_sessions(id),
            idempotency_key VARCHAR(36),
            access_mode VARCHAR(16) NOT NULL,
            rp_id VARCHAR(253) NOT NULL,
            origin VARCHAR(512) NOT NULL,
            capability VARCHAR(32),
            owner_generation INTEGER NOT NULL,
            profile_version INTEGER NOT NULL,
            session_version INTEGER,
            issued_at VARCHAR(27) NOT NULL,
            expires_at VARCHAR(27) NOT NULL,
            consumed_at VARCHAR(27),
            CHECK (length(id)=36),
            CHECK (purpose IN ('login','registration','step_up','restore')),
            CHECK (length(challenge_bytes)=32),
            CHECK (length(challenge_sha256)=32),
            CHECK (length(public_key_options_json) BETWEEN 2 AND 16384),
            CHECK (binding_json IS NULL OR length(binding_json) BETWEEN 2 AND 65536),
            CHECK (
                binding_hmac_key_id IS NULL OR length(binding_hmac_key_id) BETWEEN 1 AND 128
            ),
            CHECK (binding_hmac IS NULL OR length(binding_hmac)=32),
            CHECK (length(snapshot_hmac_key_id) BETWEEN 1 AND 128),
            CHECK (length(snapshot_hmac)=32),
            CONSTRAINT ck_webauthn_challenge_action_snapshot CHECK (
                (purpose='login' AND binding_json IS NULL AND binding_hmac_key_id IS NULL
                AND binding_hmac IS NULL) OR (purpose IN ('registration','step_up','restore')
                AND binding_json IS NOT NULL AND binding_hmac_key_id IS NOT NULL
                AND binding_hmac IS NOT NULL)
            ),
            CHECK (length(household_id)=36),
            CHECK (subject_id IS NULL OR length(subject_id)=36),
            CHECK (credential_id IS NULL OR length(credential_id)=36),
            CHECK (prepared_mutation_id IS NULL OR length(prepared_mutation_id)=36),
            CHECK (auth_grant_id IS NULL OR length(auth_grant_id)=36),
            CHECK (admin_session_id IS NULL OR length(admin_session_id)=36),
            CHECK (idempotency_key IS NULL OR length(idempotency_key)=36),
            CHECK (access_mode IN ('loopback','lan_https')),
            CHECK (length(rp_id) BETWEEN 1 AND 253),
            CHECK (length(origin) BETWEEN 1 AND 512),
            CHECK (
                capability IS NULL OR capability IN
                ('owner_admin','adult_self_consent','profile_persona')
            ),
            CHECK (owner_generation>=1),
            CHECK (profile_version>=1),
            CHECK (session_version IS NULL OR session_version>=1),
            CHECK (issued_at < expires_at),
            CONSTRAINT ck_webauthn_challenge_purpose_binding CHECK (
                (purpose='login' AND subject_id IS NULL AND credential_id IS NULL
                AND prepared_mutation_id IS NULL AND auth_grant_id IS NULL
                AND admin_session_id IS NULL AND idempotency_key IS NULL
                AND capability='owner_admin' AND session_version IS NULL) OR
                (purpose='registration' AND subject_id IS NOT NULL AND credential_id IS NOT NULL
                AND prepared_mutation_id IS NULL AND auth_grant_id IS NOT NULL
                AND admin_session_id IS NOT NULL AND idempotency_key IS NOT NULL
                AND capability IS NOT NULL AND session_version IS NOT NULL) OR
                (purpose='step_up' AND subject_id IS NOT NULL AND credential_id IS NULL
                AND prepared_mutation_id IS NOT NULL AND auth_grant_id IS NULL
                AND admin_session_id IS NOT NULL AND idempotency_key IS NOT NULL
                AND capability='owner_admin' AND session_version IS NOT NULL) OR
                (purpose='restore' AND subject_id IS NOT NULL AND credential_id IS NULL
                AND prepared_mutation_id IS NULL AND auth_grant_id IS NULL
                AND admin_session_id IS NULL AND idempotency_key IS NOT NULL
                AND capability='owner_admin' AND session_version IS NULL)
            ),
            CONSTRAINT uq_webauthn_challenge_hash UNIQUE (purpose, challenge_sha256),
            CONSTRAINT uq_webauthn_challenge_credential_reservation UNIQUE (credential_id)
        )
        """
    )
    column_list = ",".join(_WEB_AUTHN_CHALLENGE_COLUMNS)
    op.execute(
        f"INSERT INTO webauthn_challenges_0013_restore_compat ({column_list}) "
        f"SELECT {column_list} FROM webauthn_challenges"
    )
    op.execute("DROP TABLE webauthn_challenges")
    op.execute("ALTER TABLE webauthn_challenges_0013_restore_compat RENAME TO webauthn_challenges")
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


def downgrade() -> None:
    pass
