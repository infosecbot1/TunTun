"""Persist owner-lockout retirement state without restoring retired authority."""

from __future__ import annotations

from alembic import op

revision = "0026_owner_lockout_transaction"
down_revision = "0025_search_operation_subject_binding"
branch_labels = None
depends_on = None


def _marker(table: str, column: str) -> None:
    op.execute(
        f"ALTER TABLE {table} ADD COLUMN {column} TEXT "
        f"CHECK({column} IS NULL OR (typeof({column})='text' "
        f"AND length({column})=27 AND length(CAST({column} AS BLOB))=27 "
        f"AND {column} GLOB '????-??-??T??:??:??.??????Z'))"
    )


def upgrade_identity_retirement_columns() -> None:
    _marker("authentication_grants", "revoked_at")
    _marker("action_proposals", "authority_retired_at")


def downgrade_identity_retirement_columns() -> None:
    for table, column in (
        ("authentication_grants", "revoked_at"),
        ("action_proposals", "authority_retired_at"),
    ):
        if (
            op.get_bind()
            .exec_driver_sql(f"SELECT 1 FROM {table} WHERE {column} IS NOT NULL LIMIT 1")
            .first()
            is not None
        ):
            raise RuntimeError("owner_lockout_downgrade_would_restore_authority")
    op.execute("ALTER TABLE action_proposals DROP COLUMN authority_retired_at")
    op.execute("ALTER TABLE authentication_grants DROP COLUMN revoked_at")


def _uuid(name: str, *, nullable: bool = False, reference: str = "", unique: bool = False) -> str:
    shape = (
        f"typeof({name})='text' AND length({name})=36 "
        f"AND length(CAST({name} AS BLOB))=36 "
        f"AND substr({name},9,1)='-' AND substr({name},14,1)='-' "
        f"AND substr({name},19,1)='-' AND substr({name},24,1)='-' "
        f"AND length(replace({name},'-',''))=32 "
        f"AND replace({name},'-','') NOT GLOB '*[^0-9a-f]*' "
        f"AND replace({name},'-','')<>'00000000000000000000000000000000'"
    )
    check = f"{name} IS NULL OR ({shape})" if nullable else shape
    suffix = ("" if nullable else " NOT NULL") + (f" REFERENCES {reference}" if reference else "")
    suffix += " UNIQUE" if unique else ""
    return f"{name} TEXT{suffix} CHECK({check})"


def _blob(name: str, low: int, high: int, *, nullable: bool = False) -> str:
    shape = f"typeof({name})='blob' AND length({name}) BETWEEN {low} AND {high}"
    check = f"{name} IS NULL OR ({shape})" if nullable else shape
    return f"{name} BLOB{' NOT NULL' if not nullable else ''} CHECK({check})"


def _text(name: str, low: int, high: int, *, nullable: bool = False) -> str:
    shape = f"typeof({name})='text' AND length(CAST({name} AS BLOB)) BETWEEN {low} AND {high}"
    check = f"{name} IS NULL OR ({shape})" if nullable else shape
    return f"{name} TEXT{' NOT NULL' if not nullable else ''} CHECK({check})"


def _time(name: str, *, nullable: bool = False) -> str:
    shape = (
        f"typeof({name})='text' AND length({name})=27 AND length(CAST({name} AS BLOB))=27 "
        f"AND {name} GLOB '????-??-??T??:??:??.??????Z'"
    )
    check = f"{name} IS NULL OR ({shape})" if nullable else shape
    return f"{name} TEXT{' NOT NULL' if not nullable else ''} CHECK({check})"


def _positive(name: str, *, minimum: int = 1, maximum: int = 9223372036854775807) -> str:
    return (
        f"{name} INTEGER NOT NULL CHECK(typeof({name})='integer' "
        f"AND {name} BETWEEN {minimum} AND {maximum})"
    )


def _create(name: str, columns: list[str], constraints: list[str]) -> None:
    op.execute(f"CREATE TABLE {name} (" + ",".join(columns + constraints) + ")")


def _integrity() -> list[str]:
    return [_text("integrity_key_id", 1, 128), _blob("integrity_hmac", 32, 32)]


def _scope_columns() -> list[str]:
    return [
        _uuid("installation_epoch_id"),
        _uuid("household_id", reference="households(id)"),
        _uuid("owner_subject_id", reference="subjects(id)"),
    ]


def _create_lockout_tables() -> None:
    _create(
        "owner_admin_recovery_epochs",
        [
            _uuid("household_id", reference="households(id)"),
            _uuid("owner_subject_id", reference="subjects(id)"),
            _positive("owner_admin_recovery_generation"),
        ],
        ["PRIMARY KEY(household_id,owner_subject_id)"],
    )
    connection = op.get_bind()
    invalid = connection.exec_driver_sql(
        "SELECT 1 FROM current_owner_authority o LEFT JOIN subjects s "
        "ON s.id=o.subject_id AND s.household_id=o.household_id "
        "WHERE s.id IS NULL OR s.profile_class<>'owner' OR s.active<>1 "
        "OR s.revoked_at IS NOT NULL OR typeof(o.owner_generation)<>'integer' "
        "OR o.owner_generation<1 OR typeof(s.authority_generation)<>'integer' "
        "OR s.authority_generation<1 OR typeof(s.version)<>'integer' OR s.version<1 LIMIT 1"
    ).first()
    if invalid is not None:
        raise RuntimeError("owner_lockout_current_owner_invalid")
    op.execute(
        "INSERT INTO owner_admin_recovery_epochs "
        "(household_id,owner_subject_id,owner_admin_recovery_generation) "
        "SELECT household_id,subject_id,1 FROM current_owner_authority"
    )
    _create(
        "owner_lockout_runs",
        [
            _uuid("id"),
            _uuid("idempotency_key"),
            *_scope_columns(),
            _positive("owner_generation"),
            _positive("profile_version"),
            _positive("subject_authority_generation"),
            _positive("recovery_generation_before"),
            _positive("recovery_generation_after"),
            _blob("browser_proof_key_sha256", 32, 32),
            _uuid("reserved_credential_id", unique=True),
            _uuid("registration_challenge_id", reference="webauthn_challenges(id)", unique=True),
            _blob("reservation_json", 1, 32768),
            _blob("candidate_json", 1, 32768, nullable=True),
            _blob("binding_json", 1, 8192, nullable=True),
            _uuid(
                "recovery_grant_id",
                nullable=True,
                reference="authentication_grants(id)",
                unique=True,
            ),
            _blob("factor_evidence_json", 1, 16384, nullable=True),
            _blob("replacement_evidence_json", 1, 16384, nullable=True),
            _text("state", 1, 32),
            _positive("revision"),
            _time("created_at"),
            _time("expires_at"),
            _time("updated_at"),
            _time("closed_at", nullable=True),
            _text("close_reason", 1, 32, nullable=True),
            *_integrity(),
        ],
        [
            "PRIMARY KEY(id)",
            "UNIQUE(installation_epoch_id,browser_proof_key_sha256,idempotency_key)",
            "CHECK(recovery_generation_before<9223372036854775807 "
            "AND recovery_generation_after=recovery_generation_before+1)",
            "CHECK(state IN ('reserved','candidate_verified','factors_consumed',"
            "'replacement_committed','replacement_login_verified','cancelled','expired','invalidated'))",
            "CHECK((candidate_json IS NULL)=(binding_json IS NULL))",
            "CHECK((factor_evidence_json IS NULL)=(recovery_grant_id IS NULL))",
            "CHECK(factor_evidence_json IS NULL OR candidate_json IS NOT NULL)",
            "CHECK(replacement_evidence_json IS NULL OR factor_evidence_json IS NOT NULL)",
            "CHECK((state IN ('cancelled','expired','invalidated'))=(closed_at IS NOT NULL))",
            "CHECK((closed_at IS NULL)=(close_reason IS NULL))",
            "CHECK(close_reason IS NULL OR close_reason IN "
            "('user_cancelled','deadline_elapsed','authority_changed','superseded'))",
            "CHECK((state='reserved' AND candidate_json IS NULL AND factor_evidence_json IS NULL "
            "AND replacement_evidence_json IS NULL) OR "
            "(state='candidate_verified' AND candidate_json IS NOT NULL "
            "AND factor_evidence_json IS NULL "
            "AND replacement_evidence_json IS NULL) OR "
            "(state='factors_consumed' AND factor_evidence_json IS NOT NULL "
            "AND replacement_evidence_json IS NULL) OR "
            "(state IN ('replacement_committed','replacement_login_verified') "
            "AND replacement_evidence_json IS NOT NULL) OR "
            "(state IN ('cancelled','expired','invalidated') "
            "AND replacement_evidence_json IS NULL))",
            "CHECK(created_at<expires_at AND created_at<=updated_at)",
            "CHECK(closed_at IS NULL OR (created_at<=closed_at AND closed_at=updated_at))",
        ],
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_owner_lockout_unfinished ON owner_lockout_runs "
        "(installation_epoch_id,household_id,owner_subject_id) "
        "WHERE state IN "
        "('reserved','candidate_verified','factors_consumed','replacement_committed')"
    )
    op.execute(
        "CREATE INDEX ix_owner_lockout_current ON owner_lockout_runs "
        "(installation_epoch_id,household_id,owner_subject_id,recovery_generation_after,state)"
    )
    op.execute("CREATE INDEX ix_owner_lockout_expiry ON owner_lockout_runs(state,expires_at,id)")
    _create(
        "owner_lockout_retirement_snapshots",
        [
            _uuid("run_id", reference="owner_lockout_runs(id)"),
            _blob("members_json", 1, 1048576),
            _positive("member_count", minimum=0, maximum=4096),
            *_integrity(),
        ],
        ["PRIMARY KEY(run_id)"],
    )
    _create(
        "owner_lockout_retirement_receipts",
        [
            _uuid("id"),
            _uuid("run_id", reference="owner_lockout_runs(id)", unique=True),
            _time("retired_at"),
            _blob("receipt_json", 1, 1048576),
            *_integrity(),
        ],
        ["PRIMARY KEY(id)"],
    )
    _create(
        "owner_lockout_login_evidence",
        [
            _uuid("admin_session_id", reference="admin_sessions(id)"),
            _uuid("run_id", reference="owner_lockout_runs(id)"),
            _uuid("login_challenge_id", reference="webauthn_challenges(id)", unique=True),
            _blob("session_proof_key_sha256", 32, 32),
            _time("authenticated_at"),
            _blob("evidence_json", 1, 16384),
            *_integrity(),
        ],
        ["PRIMARY KEY(admin_session_id)"],
    )
    op.execute(
        "CREATE INDEX ix_owner_lockout_login_run "
        "ON owner_lockout_login_evidence(run_id,authenticated_at)"
    )
    _create(
        "owner_lockout_qualifications",
        [
            _uuid("id"),
            _uuid("run_id", reference="owner_lockout_runs(id)", unique=True),
            *_scope_columns(),
            _positive("recovery_generation"),
            _uuid("replacement_credential_id", reference="webauthn_credentials(id)"),
            _uuid("login_challenge_id", reference="webauthn_challenges(id)", unique=True),
            _uuid("login_admin_session_id", reference="admin_sessions(id)", unique=True),
            _time("qualified_at"),
            _blob("receipt_json", 1, 32768),
            *_integrity(),
        ],
        [
            "PRIMARY KEY(id)",
            "UNIQUE(installation_epoch_id,household_id,owner_subject_id,recovery_generation)",
        ],
    )
    op.execute(
        "CREATE INDEX ix_owner_lockout_qualification_scope ON owner_lockout_qualifications "
        "(installation_epoch_id,household_id,owner_subject_id,qualified_at)"
    )


_IMMUTABLE = (
    "owner_lockout_retirement_snapshots",
    "owner_lockout_retirement_receipts",
    "owner_lockout_qualifications",
)


def _protect_immutable() -> None:
    for table in _IMMUTABLE:
        for operation in ("UPDATE", "DELETE"):
            op.execute(
                f"CREATE TRIGGER {table}_no_{operation.lower()} BEFORE {operation} ON {table} "
                "BEGIN SELECT RAISE(ABORT,'owner lockout evidence is immutable'); END"
            )


_CHALLENGE_COLUMNS = (
    "id,purpose,challenge_bytes,challenge_sha256,public_key_options_json,binding_json,"
    "binding_hmac_key_id,binding_hmac,snapshot_hmac_key_id,snapshot_hmac,household_id,"
    "subject_id,credential_id,prepared_mutation_id,auth_grant_id,admin_session_id,"
    "idempotency_key,access_mode,rp_id,origin,capability,owner_generation,profile_version,"
    "session_version,issued_at,expires_at,consumed_at"
)


def _rebuild_challenges(*, recovery: bool) -> None:
    purposes = "'login','registration','step_up','restore'"
    actions = "'registration','step_up','restore'"
    branch = ""
    if recovery:
        purposes += ",'owner_recovery'"
        actions += ",'owner_recovery'"
        branch = (
            " OR (purpose='owner_recovery' AND subject_id IS NOT NULL "
            "AND credential_id IS NOT NULL AND prepared_mutation_id IS NULL "
            "AND auth_grant_id IS NULL AND admin_session_id IS NULL "
            "AND idempotency_key IS NOT NULL AND access_mode='loopback' "
            "AND capability IS NOT NULL AND capability='owner_admin' AND session_version IS NULL)"
        )
    # Preflight the complete 0025 search schema for incoming challenge FKs;
    # existing 0024 has none. New lockout referencing tables
    # are created only after this rebuild; safe downgrade drops them first.
    op.execute("DROP INDEX ix_webauthn_challenges_subject")
    op.execute("DROP INDEX ix_webauthn_challenges_expiry")
    op.execute(f"""
    CREATE TABLE webauthn_challenges_0026_copy (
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
        CHECK(length(id)=36), CHECK(purpose IN ({purposes})),
        CHECK(length(challenge_bytes)=32), CHECK(length(challenge_sha256)=32),
        CHECK(length(public_key_options_json) BETWEEN 2 AND 16384),
        CHECK(binding_json IS NULL OR length(binding_json) BETWEEN 2 AND 65536),
        CHECK(binding_hmac_key_id IS NULL OR length(binding_hmac_key_id) BETWEEN 1 AND 128),
        CHECK(binding_hmac IS NULL OR length(binding_hmac)=32),
        CHECK(length(snapshot_hmac_key_id) BETWEEN 1 AND 128), CHECK(length(snapshot_hmac)=32),
        CONSTRAINT ck_webauthn_challenge_action_snapshot CHECK(
            (purpose='login' AND binding_json IS NULL AND binding_hmac_key_id IS NULL
             AND binding_hmac IS NULL) OR
            (purpose IN ({actions}) AND binding_json IS NOT NULL
             AND binding_hmac_key_id IS NOT NULL AND binding_hmac IS NOT NULL)
        ),
        CHECK(length(household_id)=36),
        CHECK(subject_id IS NULL OR length(subject_id)=36),
        CHECK(credential_id IS NULL OR length(credential_id)=36),
        CHECK(prepared_mutation_id IS NULL OR length(prepared_mutation_id)=36),
        CHECK(auth_grant_id IS NULL OR length(auth_grant_id)=36),
        CHECK(admin_session_id IS NULL OR length(admin_session_id)=36),
        CHECK(idempotency_key IS NULL OR length(idempotency_key)=36),
        CHECK(access_mode IN ('loopback','lan_https')),
        CHECK(length(rp_id) BETWEEN 1 AND 253), CHECK(length(origin) BETWEEN 1 AND 512),
        CHECK(capability IS NULL OR capability IN
            ('owner_admin','adult_self_consent','profile_persona')),
        CHECK(owner_generation>=1), CHECK(profile_version>=1),
        CHECK(session_version IS NULL OR session_version>=1), CHECK(issued_at<expires_at),
        CONSTRAINT ck_webauthn_challenge_purpose_binding CHECK(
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
            {branch}
        ),
        CONSTRAINT uq_webauthn_challenge_hash UNIQUE(purpose,challenge_sha256),
        CONSTRAINT uq_webauthn_challenge_credential_reservation UNIQUE(credential_id)
    )
    """)
    op.execute(
        f"INSERT INTO webauthn_challenges_0026_copy({_CHALLENGE_COLUMNS}) "
        f"SELECT {_CHALLENGE_COLUMNS} FROM webauthn_challenges"
    )
    op.execute("DROP TABLE webauthn_challenges")
    op.execute("ALTER TABLE webauthn_challenges_0026_copy RENAME TO webauthn_challenges")
    op.execute(
        "CREATE INDEX ix_webauthn_challenges_expiry "
        "ON webauthn_challenges(purpose,expires_at,consumed_at)"
    )
    op.execute(
        "CREATE INDEX ix_webauthn_challenges_subject "
        "ON webauthn_challenges(household_id,subject_id,purpose)"
    )


def upgrade() -> None:
    upgrade_identity_retirement_columns()
    _marker("prepared_mutations", "authority_retired_at")
    _rebuild_challenges(recovery=True)
    _create_lockout_tables()
    _protect_immutable()
    op.execute(
        "CREATE TRIGGER owner_lockout_login_evidence_no_update BEFORE UPDATE "
        "ON owner_lockout_login_evidence BEGIN "
        "SELECT RAISE(ABORT,'owner lockout evidence is immutable'); END"
    )
    if op.get_bind().exec_driver_sql("PRAGMA foreign_key_check").first() is not None:
        raise RuntimeError("owner_lockout_foreign_key_integrity_failed")


def downgrade() -> None:
    connection = op.get_bind()
    checks = (
        "SELECT 1 FROM owner_lockout_runs LIMIT 1",
        "SELECT 1 FROM owner_lockout_retirement_snapshots LIMIT 1",
        "SELECT 1 FROM owner_lockout_retirement_receipts LIMIT 1",
        "SELECT 1 FROM owner_lockout_login_evidence LIMIT 1",
        "SELECT 1 FROM owner_lockout_qualifications LIMIT 1",
        "SELECT 1 FROM owner_admin_recovery_epochs "
        "WHERE owner_admin_recovery_generation<>1 LIMIT 1",
        "SELECT 1 FROM webauthn_challenges WHERE purpose='owner_recovery' LIMIT 1",
        "SELECT 1 FROM authentication_grants WHERE revoked_at IS NOT NULL LIMIT 1",
        "SELECT 1 FROM prepared_mutations WHERE authority_retired_at IS NOT NULL LIMIT 1",
        "SELECT 1 FROM action_proposals WHERE authority_retired_at IS NOT NULL LIMIT 1",
    )
    if any(connection.exec_driver_sql(query).first() is not None for query in checks):
        raise RuntimeError("owner_lockout_downgrade_would_restore_authority")
    for table in (
        "owner_lockout_qualifications",
        "owner_lockout_login_evidence",
        "owner_lockout_retirement_receipts",
        "owner_lockout_retirement_snapshots",
        "owner_lockout_runs",
        "owner_admin_recovery_epochs",
    ):
        op.execute(f"DROP TABLE {table}")
    _rebuild_challenges(recovery=False)
    op.execute("ALTER TABLE prepared_mutations DROP COLUMN authority_retired_at")
    downgrade_identity_retirement_columns()
    if connection.exec_driver_sql("PRAGMA foreign_key_check").first() is not None:
        raise RuntimeError("owner_lockout_foreign_key_integrity_failed")
