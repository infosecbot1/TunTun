from __future__ import annotations

import ast
import hashlib
import os
import tomllib
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from pathlib import Path
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine
from sqlalchemy.engine import Connection
from sqlalchemy.pool import Pool
from sqlcipher3 import dbapi2 as sqlcipher3
from tuntun_core.adapters.sqlcipher.connection import (
    DatabasePathGuard,
    QualifiedSQLCipherConnection,
    _native_capture,
    _registry_snapshot,
    open_sqlcipher,
)
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine

OWNERSHIP = "0024_installation_ownership"
PREVIOUS = "0025_search_operation_subject_binding"
HEAD = "0026_owner_lockout_transaction"
KEY = bytes(range(32))
NOW = "2026-09-24T09:00:00.000000Z"
LATER = "2026-09-24T09:02:00.000000Z"
AFTER = "2026-09-24T10:00:00.000000Z"
ROOT = Path(__file__).resolve().parents[3]
# Failed custody stays strongly rooted until the bounded test process exits.
CUSTODY: dict[Path, _MigrationCustody] = {}
TABLES = (
    "owner_admin_recovery_epochs",
    "owner_lockout_runs",
    "owner_lockout_retirement_snapshots",
    "owner_lockout_retirement_receipts",
    "owner_lockout_login_evidence",
    "owner_lockout_qualifications",
)
MARKERS = (
    ("authentication_grants", "revoked_at"),
    ("prepared_mutations", "authority_retired_at"),
    ("action_proposals", "authority_retired_at"),
)
LEGACY_TRIGGERS = {
    "action_proposals_admin_session_binding",
    "action_proposals_session_binding_immutable",
    "admin_sessions_action_binding_immutable",
}


def ident(n: int) -> str:
    return str(UUID(int=n))


def config(path: Path) -> Config:
    result = Config(str(ROOT / "apps/core/alembic.ini"))
    result.attributes["sqlcipher_path"] = path
    result.attributes["sqlcipher_key"] = KEY
    return result


def insert(db, table: str, values: dict[str, object]) -> None:
    # Identifiers are test-owned constants.
    assert table.replace("_", "").isalnum()
    assert all(name.replace("_", "").isalnum() for name in values)
    db.execute(
        f"INSERT INTO {table} ({','.join(values)}) VALUES ({','.join('?' for _ in values)})",
        tuple(values.values()),
    )


@dataclass
class _MigrationCustody:
    path: Path
    natives: list[QualifiedSQLCipherConnection] = dataclass_field(default_factory=list)
    guards: list[DatabasePathGuard] = dataclass_field(default_factory=list)
    engines: list[Engine] = dataclass_field(default_factory=list)
    pools: list[Pool] = dataclass_field(default_factory=list)
    wrappers: list[Connection] = dataclass_field(default_factory=list)
    disposed_engines: set[int] = dataclass_field(default_factory=set)
    errors: list[BaseException] = dataclass_field(default_factory=list)
    primaries: list[BaseException] = dataclass_field(default_factory=list)

    def observe_native(self, native: QualifiedSQLCipherConnection) -> None:
        # This runs at actual guard binding, before key/WAL initialization and
        # before SQLAlchemy's connect event can run (or fail to run).
        self.natives.append(native)
        guard = native._path_guard
        if guard is None:
            raise AssertionError("migration native was captured before guard binding")
        self.guards.append(guard)
        if guard.path != self.path:
            raise AssertionError("migration native path mismatch")

    def require_native_release(self) -> None:
        if any(native._path_guard is not None for native in self.natives):
            raise AssertionError("migration native/guard release remains incomplete")
        if any(
            not (guard.reservation.released and guard._registry_released and guard._closed)
            for guard in self.guards
        ):
            raise AssertionError("migration captured guard release remains incomplete")
        if _registry_snapshot(self.path) is not None:
            raise AssertionError("migration path registry remains owned")

    def require_release(self) -> None:
        if self.errors:
            raise AssertionError("migration custody has a retained cleanup failure")
        self.require_native_release()
        if any(not wrapper.closed for wrapper in self.wrappers):
            raise AssertionError("migration SQLAlchemy wrapper remains open")
        if any(id(engine) not in self.disposed_engines for engine in self.engines):
            raise AssertionError("migration engine disposal remains incomplete")


@contextmanager
def _owned_connection(path: Path, *, sqlalchemy: bool):
    custody = CUSTODY[path]
    custody.require_release()  # No observer/retry while an earlier original is held.
    enclosing_capture = _native_capture.get()

    def capture(native: QualifiedSQLCipherConnection) -> None:
        custody.observe_native(native)
        if enclosing_capture is not None:
            enclosing_capture(native)

    token = _native_capture.set(capture)
    engine = None
    connection = None
    primary = None
    try:
        if sqlalchemy:
            engine = create_sqlcipher_engine(path, KEY)
            custody.engines.append(engine)
            custody.pools.append(engine.pool)
            connection = engine.connect()
            custody.wrappers.append(connection)
        else:
            connection = open_sqlcipher(path, KEY)
        yield connection
    except BaseException as error:
        primary = error
        # Preserve traceback roots too, including a SQLAlchemy wrapper whose
        # constructor failed before engine.connect() could return it.
        custody.primaries.append(error)
        raise
    finally:
        try:
            if connection is not None:
                connection.close()
            # NullPool can swallow DBAPI close errors. Neither wrapper.closed
            # nor engine.dispose() proves that the real native/guard released.
            custody.require_native_release()
            if engine is not None:
                engine.dispose()
                custody.disposed_engines.add(id(engine))
            custody.require_release()
        except BaseException as cleanup_error:
            custody.errors.append(cleanup_error)
            if primary is not None:
                primary.add_note(f"migration cleanup retained: {cleanup_error!r}")
            else:
                raise
        finally:
            _native_capture.reset(token)


@contextmanager
def connected(path: Path):
    with _owned_connection(path, sqlalchemy=False) as db:
        assert db.execute("PRAGMA foreign_keys").fetchone() == (1,)
        assert db.execute("PRAGMA cipher_version").fetchone()[0]
        yield db


def migrate(path: Path, revision: str, *, downgrade: bool = False) -> None:
    with _owned_connection(path, sqlalchemy=True) as connection:
        configured = config(path)
        # The real Alembic environment validates this exact qualified native
        # and still owns its normal BEGIN/commit/rollback migration transaction.
        configured.attributes["sqlalchemy_connection"] = connection
        operation = command.downgrade if downgrade else command.upgrade
        operation(configured, revision)


@contextmanager
def isolated(db):
    db.execute("SAVEPOINT shape_probe")
    try:
        yield
    finally:
        db.execute("ROLLBACK TO shape_probe")
        db.execute("RELEASE shape_probe")


def reject(db, table, row):
    with isolated(db), pytest.raises(sqlcipher3.IntegrityError):
        insert(db, table, row)


def challenge(purpose: str, n: int) -> dict[str, object]:
    row = dict(
        id=ident(n),
        purpose=purpose,
        challenge_bytes=n.to_bytes(32, "big"),
        challenge_sha256=hashlib.sha256(str(n).encode()).digest(),
        public_key_options_json=b"{}",
        binding_json=b"{}",
        binding_hmac_key_id="schema-binding",
        binding_hmac=KEY,
        snapshot_hmac_key_id="schema-snapshot",
        snapshot_hmac=KEY,
        household_id=ident(1),
        subject_id=ident(2),
        credential_id=None,
        prepared_mutation_id=None,
        auth_grant_id=None,
        admin_session_id=None,
        idempotency_key=ident(n + 10000),
        access_mode="loopback",
        rp_id="localhost",
        origin="http://localhost",
        capability="owner_admin",
        owner_generation=7,
        profile_version=3,
        session_version=None,
        issued_at=NOW,
        expires_at=LATER,
        consumed_at=None,
    )
    if purpose == "login":
        row.update(
            subject_id=None,
            idempotency_key=None,
            binding_json=None,
            binding_hmac_key_id=None,
            binding_hmac=None,
        )
    elif purpose == "registration":
        row.update(
            credential_id=ident(n + 20000),
            auth_grant_id=ident(20),
            admin_session_id=ident(30),
            session_version=1,
        )
    elif purpose == "step_up":
        row.update(prepared_mutation_id=ident(50), admin_session_id=ident(30), session_version=1)
    elif purpose == "owner_recovery":
        row["credential_id"] = ident(n + 20000)
    return row


def seed_legacy(db):
    insert(
        db,
        "households",
        dict(
            id=ident(1),
            display_label_ciphertext=b"household",
            timezone="Asia/Singapore",
            created_at=NOW,
        ),
    )
    for n, profile in ((2, "owner"), (3, "adult")):
        insert(
            db,
            "subjects",
            dict(
                id=ident(n),
                household_id=ident(1),
                guardian_id=None,
                guardian_generation=0,
                profile_class=profile,
                encrypted_display_label=b"unchanged subject",
                encrypted_persona_traits=None,
                current_consent_receipt_ids=b"[]",
                active=1,
                authority_generation=7,
                version=3,
                next_reenrollment_reminder_at=None,
                created_at=NOW,
                updated_at=NOW,
                revoked_at=None,
            ),
        )
    insert(
        db,
        "current_owner_authority",
        dict(household_id=ident(1), subject_id=ident(2), owner_generation=7, changed_at=NOW),
    )
    for offset in (0, 1):
        insert(
            db,
            "authentication_challenges",
            dict(
                id=ident(10 + offset),
                household_id=ident(1),
                subject_id=ident(2),
                credential_id=None,
                binding_json=b'{"schema-only":true}',
                binding_hmac_key_id="schema-binding",
                binding_hmac=KEY,
                requested_assurance="passkey_verified",
                factor="passkey",
                state="verified",
                issued_at=NOW,
                expires_at=LATER,
                verified_at=NOW,
            ),
        )
        insert(
            db,
            "authentication_grants",
            dict(
                id=ident(20 + offset),
                challenge_id=ident(10 + offset),
                household_id=ident(1),
                subject_id=ident(2),
                binding_json=b'{"schema-only":true}',
                binding_hmac_key_id="schema-binding",
                binding_hmac=KEY,
                assurance="passkey_verified",
                assurance_source="passkey",
                subject_authority_generation=7,
                issued_at=NOW,
                expires_at=LATER,
                consumed_at=NOW if offset else None,
            ),
        )
        insert(
            db,
            "admin_sessions",
            dict(
                id=ident(30 + offset),
                household_id=ident(1),
                subject_id=ident(2),
                auth_grant_id=ident(20 + offset),
                owner_generation=7,
                profile_version=3,
                session_version=1,
                access_mode="loopback",
                authenticated_at=NOW,
                idle_expires_at=LATER,
                absolute_expires_at=LATER,
                revoked_at=None,
            ),
        )
    insert(
        db,
        "action_proposals",
        dict(
            id=ident(40),
            household_id=ident(1),
            subject_id=ident(2),
            subject_authority_generation=7,
            session_id=ident(30),
            admin_session_id=ident(30),
            turn_id=ident(41),
            origin="admin",
            schema_version="1.0",
            action_name="timer.create",
            resource_type="timer",
            resource_id=None,
            resource_scope="timer:schema",
            draft_ciphertext=b"unchanged ciphertext",
            draft_nonce=b"n" * 24,
            wrapped_dek=b"w" * 48,
            root_key_id="schema-root",
            parameter_commitment_key_id="schema-param",
            parameter_commitment_hmac=KEY,
            draft_commitment_key_id="schema-draft",
            draft_commitment_hmac=KEY,
            provenance_receipt_id=ident(42),
            provenance_commitment_key_id="schema-provenance",
            provenance_commitment_hmac=KEY,
            uncertainty_micros=0,
            idempotency_key=ident(43),
            policy_version="schema-policy",
            required_assurance="passkey_verified",
            status="pending",
            execution_receipt_id=None,
            created_at=NOW,
            expires_at=LATER,
        ),
    )
    insert(
        db,
        "prepared_mutations",
        dict(
            id=ident(50),
            admin_session_id=ident(30),
            proposal_id=ident(40),
            idempotency_key=ident(51),
            owner_generation=7,
            profile_version=3,
            session_version=1,
            access_mode="loopback",
            lan_origin_generation=None,
            intent_commitment_key_id="schema-intent",
            intent_commitment_hmac=KEY,
            display_ciphertext=b"unchanged display",
            display_nonce=b"n" * 24,
            wrapped_dek=b"w" * 48,
            root_key_id="schema-root",
            state="open",
            grant_id=None,
            claim_id=None,
            provider_name=None,
            receipt_id=None,
            created_at=NOW,
            expires_at=LATER,
            executed_at=None,
        ),
    )
    insert(
        db,
        "webauthn_credentials",
        dict(
            id=ident(60),
            household_id=ident(1),
            subject_id=ident(2),
            capability="owner_admin",
            credential_id_bytes=b"schema-public-id",
            credential_id_sha256=KEY,
            public_key_cose=b"c" * 32,
            user_handle=b"u",
            sign_count=0,
            transports_json='["internal"]',
            rp_id="localhost",
            origin="http://localhost",
            owner_generation=7,
            profile_version=3,
            credential_version=1,
            aaguid=ident(0),
            attestation_format="none",
            device_type="single_device",
            backed_up=0,
            created_at=NOW,
            last_used_at=None,
            revoked_at=None,
        ),
    )
    for n, purpose in enumerate(("login", "registration", "step_up", "restore"), 100):
        insert(db, "webauthn_challenges", challenge(purpose, n))
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.fixture
def previous_path(tmp_path: Path) -> Iterator[Path]:
    private = Path(os.path.realpath(tmp_path)) / "private-lockout-schema"
    private.mkdir(mode=0o700)
    path = private / "schema.db"
    custody = CUSTODY[path] = _MigrationCustody(path)
    primary = None
    try:
        migrate(path, PREVIOUS)
        with connected(path) as db:
            seed_legacy(db)
        yield path
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            custody.require_release()
            for candidate in (path, Path(f"{path}-wal"), Path(f"{path}-shm")):
                candidate.unlink(missing_ok=True)
        except BaseException as cleanup_error:
            custody.errors.append(cleanup_error)
            if primary is not None:
                primary.add_note(f"migration fixture retained: {cleanup_error!r}")
            else:
                # pytest reports a test-call exception separately from a yield
                # fixture teardown exception; do not claim to replace that primary.
                raise
        else:
            del CUSTODY[path]


@pytest.fixture
def db(previous_path):
    migrate(previous_path, HEAD)
    with connected(previous_path) as connection:
        yield connection


def snapshot(db):
    names = [
        row[0]
        for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' "
            "AND name<>'alembic_version' ORDER BY name"
        )
    ]
    columns = {t: tuple(r[1] for r in db.execute(f"PRAGMA table_xinfo({t})")) for t in names}
    rows = {t: sorted(db.execute(f"SELECT * FROM {t}").fetchall(), key=repr) for t in names}
    fks = {
        t: sorted(tuple(r[2:]) for r in db.execute(f"PRAGMA foreign_key_list({t})")) for t in names
    }
    triggers = dict(db.execute("SELECT name,sql FROM sqlite_master WHERE type='trigger'"))
    indexes = {}
    for table in names:
        indexes[table] = sorted(
            (
                bool(r[2]),
                tuple(p[2] for p in db.execute(f"PRAGMA index_info('{r[1]}')")),
                bool(r[4]),
            )
            for r in db.execute(f"PRAGMA index_list({table})")
        )
    return dict(columns=columns, rows=rows, fks=fks, triggers=triggers, indexes=indexes)


def assert_preserved(db, before):
    after = snapshot(db)
    for table, columns in before["columns"].items():
        selected = ",".join(f'"{name}"' for name in columns)
        assert (
            sorted(db.execute(f"SELECT {selected} FROM {table}").fetchall(), key=repr)
            == before["rows"][table]
        )
        assert after["fks"][table] == before["fks"][table]
        assert after["indexes"][table] == before["indexes"][table]
    for name, sql in before["triggers"].items():
        assert after["triggers"][name] == sql
    assert before["triggers"].keys() >= LEGACY_TRIGGERS
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def run_values(n=200, *, state="reserved"):
    row = dict(
        id=ident(n),
        idempotency_key=ident(n + 1),
        installation_epoch_id=ident(900),
        household_id=ident(1),
        owner_subject_id=ident(2),
        owner_generation=7,
        profile_version=3,
        subject_authority_generation=7,
        recovery_generation_before=1,
        recovery_generation_after=2,
        browser_proof_key_sha256=KEY,
        reserved_credential_id=ident(n + 20010),
        registration_challenge_id=ident(n + 10),
        reservation_json=b"{}",
        candidate_json=None,
        binding_json=None,
        recovery_grant_id=None,
        factor_evidence_json=None,
        replacement_evidence_json=None,
        state=state,
        revision=1,
        created_at=NOW,
        expires_at=LATER,
        updated_at=NOW,
        closed_at=None,
        close_reason=None,
        integrity_key_id="schema-only",
        integrity_hmac=KEY,
    )
    if state in {
        "candidate_verified",
        "factors_consumed",
        "replacement_committed",
        "replacement_login_verified",
    }:
        row.update(candidate_json=b"{}", binding_json=b"{}")
    if state in {"factors_consumed", "replacement_committed", "replacement_login_verified"}:
        row.update(factor_evidence_json=b"{}", recovery_grant_id=ident(20))
    if state in {"replacement_committed", "replacement_login_verified"}:
        row["replacement_evidence_json"] = b"{}"
    if state in {"cancelled", "expired", "invalidated"}:
        row.update(
            closed_at=NOW,
            close_reason={
                "cancelled": "user_cancelled",
                "expired": "deadline_elapsed",
                "invalidated": "authority_changed",
            }[state],
        )
    return row


def add_run_challenge(db, n=200):
    insert(db, "webauthn_challenges", challenge("owner_recovery", n + 10))


def evidence_values(table):
    integrity = dict(integrity_key_id="schema-only", integrity_hmac=KEY)
    if table == TABLES[2]:
        return dict(run_id=ident(200), members_json=b"[]", member_count=0, **integrity)
    if table == TABLES[3]:
        return dict(
            id=ident(300), run_id=ident(200), retired_at=NOW, receipt_json=b"{}", **integrity
        )
    if table == TABLES[4]:
        return dict(
            admin_session_id=ident(30),
            run_id=ident(200),
            login_challenge_id=ident(100),
            session_proof_key_sha256=KEY,
            authenticated_at=NOW,
            evidence_json=b"{}",
            **integrity,
        )
    assert table == TABLES[5]
    return dict(
        id=ident(400),
        run_id=ident(200),
        installation_epoch_id=ident(900),
        household_id=ident(1),
        owner_subject_id=ident(2),
        recovery_generation=2,
        replacement_credential_id=ident(60),
        login_challenge_id=ident(100),
        login_admin_session_id=ident(30),
        qualified_at=NOW,
        receipt_json=b"{}",
        **integrity,
    )


def test_upgrade_preserves_all_legacy_rows_fks_indexes_and_triggers(previous_path):
    with connected(previous_path) as old:
        before = snapshot(old)
    migrate(previous_path, HEAD)
    with connected(previous_path) as current:
        assert_preserved(current, before)
        assert current.execute("SELECT version_num FROM alembic_version").fetchall() == [(HEAD,)]
        for table in TABLES[1:]:
            assert current.execute(f"SELECT COUNT(*) FROM {table}").fetchone() == (0,)
        assert current.execute("SELECT * FROM owner_admin_recovery_epochs").fetchall() == [
            (ident(1), ident(2), 1)
        ]
        for table, column in MARKERS:
            assert current.execute(
                f"SELECT COUNT(*) FROM {table} WHERE {column} IS NOT NULL"
            ).fetchone() == (0,)
        assert current.execute(
            "SELECT state,scope_json,scope_sha256 FROM installation_ownership"
        ).fetchone() == ("unavailable", None, None)
        for statement in (
            "UPDATE action_proposals SET session_id='" + ident(31) + "'",
            "UPDATE admin_sessions SET subject_id='" + ident(3) + "' WHERE id='" + ident(30) + "'",
        ):
            with pytest.raises(sqlcipher3.IntegrityError, match="immutable"):
                current.execute(statement)


def test_all_challenge_purposes_and_null_safe_recovery_shape(db):
    for n, purpose in enumerate(
        ("login", "registration", "step_up", "restore", "owner_recovery"), 500
    ):
        with isolated(db):
            insert(db, "webauthn_challenges", challenge(purpose, n))
    valid = challenge("owner_recovery", 550)
    for field, value in (
        ("capability", None),
        ("capability", "adult_self_consent"),
        ("subject_id", None),
        ("credential_id", None),
        ("idempotency_key", None),
        ("binding_json", None),
        ("binding_hmac_key_id", None),
        ("binding_hmac", None),
        ("admin_session_id", ident(30)),
        ("auth_grant_id", ident(20)),
        ("prepared_mutation_id", ident(50)),
        ("session_version", 1),
        ("access_mode", "lan_https"),
        ("purpose", "unknown"),
    ):
        reject(db, "webauthn_challenges", dict(valid, **{field: value}))
    insert(db, "webauthn_challenges", valid)
    assert (
        db.execute(
            "SELECT 1 FROM webauthn_credentials WHERE id=?", (valid["credential_id"],)
        ).fetchone()
        is None
    )
    assert not any(
        r[3] == "credential_id" for r in db.execute("PRAGMA foreign_key_list(webauthn_challenges)")
    )
    reject(db, "webauthn_challenges", dict(challenge("login", 551), binding_json=b"{}"))
    reject(db, "webauthn_challenges", dict(challenge("registration", 552), admin_session_id=None))


def test_run_required_fields_storage_types_and_state_groups(db):
    add_run_challenge(db)
    valid = run_values()
    info = db.execute("PRAGMA table_info(owner_lockout_runs)").fetchall()
    assert {r[1] for r in info} == set(valid)
    for r in info:
        if r[3]:
            reject(db, "owner_lockout_runs", dict(valid, **{r[1]: None}))
    for field, value in (
        ("id", ident(0)),
        ("id", "A" * 36),
        ("id", b"x" * 36),
        ("owner_generation", 0),
        ("profile_version", 1.5),
        ("revision", -1),
        ("subject_authority_generation", "not-integer"),
        ("recovery_generation_after", 3),
        ("browser_proof_key_sha256", "x" * 32),
        ("browser_proof_key_sha256", b"x" * 31),
        ("reservation_json", "{}"),
        ("reservation_json", b""),
        ("reservation_json", b"x" * 32769),
        ("integrity_hmac", b"x" * 33),
        ("integrity_key_id", ""),
        ("created_at", NOW.encode()),
        ("expires_at", NOW),
        ("updated_at", "2026-09-24T08:00:00.000000Z"),
        ("state", "unknown"),
        ("candidate_json", b"{}"),
        ("recovery_grant_id", ident(20)),
        ("factor_evidence_json", b"{}"),
        ("replacement_evidence_json", b"{}"),
        ("closed_at", NOW),
        ("close_reason", "user_cancelled"),
    ):
        reject(db, "owner_lockout_runs", dict(valid, **{field: value}))
    reject(
        db,
        "owner_lockout_runs",
        dict(
            valid,
            recovery_generation_before=9223372036854775807,
            recovery_generation_after=9223372036854775807,
        ),
    )
    for state in (
        "reserved",
        "candidate_verified",
        "factors_consumed",
        "replacement_committed",
        "replacement_login_verified",
        "cancelled",
        "expired",
        "invalidated",
    ):
        with isolated(db):
            insert(db, "owner_lockout_runs", run_values(state=state))
    for changes in (
        dict(state="candidate_verified"),
        dict(state="factors_consumed"),
        dict(state="replacement_committed"),
        dict(state="replacement_login_verified"),
        dict(state="cancelled"),
        dict(state="expired", closed_at=NOW),
        dict(state="invalidated", closed_at=NOW, close_reason="invented"),
        dict(state="cancelled", closed_at=LATER, close_reason="user_cancelled"),
    ):
        reject(db, "owner_lockout_runs", dict(valid, **changes))
    with isolated(db):
        insert(db, "owner_lockout_runs", dict(valid, owner_generation="7", revision="1"))
        assert db.execute(
            "SELECT typeof(owner_generation),typeof(revision) FROM owner_lockout_runs"
        ).fetchone() == ("integer", "integer")


def test_run_uniqueness_and_foreign_keys(db):
    add_run_challenge(db, 200)
    add_run_challenge(db, 220)
    first, second = run_values(state="cancelled"), run_values(220, state="cancelled")
    insert(db, "owner_lockout_runs", first)
    for changes in (
        dict(id=first["id"]),
        dict(idempotency_key=first["idempotency_key"]),
        dict(reserved_credential_id=first["reserved_credential_id"]),
        dict(registration_challenge_id=first["registration_challenge_id"]),
    ):
        reject(db, "owner_lockout_runs", dict(second, **changes))
    with isolated(db):
        insert(db, "owner_lockout_runs", second)
    for state in ("reserved", "candidate_verified", "factors_consumed", "replacement_committed"):
        with isolated(db):
            db.execute(
                "UPDATE owner_lockout_runs SET state='reserved',closed_at=NULL,close_reason=NULL"
            )
            reject(db, "owner_lockout_runs", run_values(220, state=state))
    for field in ("household_id", "owner_subject_id", "registration_challenge_id"):
        reject(db, "owner_lockout_runs", dict(second, **{field: ident(999999)}))
    with isolated(db):
        db.execute("DELETE FROM owner_lockout_runs")
        insert(db, "owner_lockout_runs", run_values(state="factors_consumed"))
        # Different installation avoids pending-owner uniqueness: grant reuse must reject.
        reject(
            db,
            "owner_lockout_runs",
            dict(run_values(220, state="factors_consumed"), installation_epoch_id=ident(901)),
        )
    with isolated(db):
        db.execute("DELETE FROM owner_lockout_runs")
        reject(
            db,
            "owner_lockout_runs",
            dict(run_values(state="factors_consumed"), recovery_grant_id=ident(999999)),
        )


def test_evidence_bounds_nulls_counts_foreign_keys_and_immutability(db):
    add_run_challenge(db)
    insert(db, "owner_lockout_runs", run_values())
    for table in TABLES[2:]:
        row = evidence_values(table)
        info = db.execute(f"PRAGMA table_info({table})").fetchall()
        assert {r[1] for r in info} == set(row)
        for r in info:
            if r[3]:
                reject(db, table, dict(row, **{r[1]: None}))
        reject(db, table, dict(row, integrity_hmac="x" * 32))
        reject(db, table, dict(row, run_id=ident(999999)))
        field, maximum = (
            ("members_json", 1048576)
            if table == TABLES[2]
            else (
                ("evidence_json", 16384)
                if table == TABLES[4]
                else ("receipt_json", 32768 if table == TABLES[5] else 1048576)
            )
        )
        for value in (b"", "{}", b"x" * (maximum + 1)):
            reject(db, table, dict(row, **{field: value}))
        with isolated(db):
            insert(db, table, row)
            with pytest.raises(sqlcipher3.IntegrityError, match="immutable"):
                db.execute(f"UPDATE {table} SET integrity_key_id=integrity_key_id")
            if table == TABLES[4]:
                # Unreferenced evidence remains eligible for bounded future pruning.
                db.execute(f"DELETE FROM {table}")
                assert db.execute(f"SELECT COUNT(*) FROM {table}").fetchone() == (0,)
            else:
                with pytest.raises(sqlcipher3.IntegrityError, match="immutable"):
                    db.execute(f"DELETE FROM {table}")
    for value in (-1, 4097, 0.5, "bad"):
        reject(db, TABLES[2], dict(evidence_values(TABLES[2]), member_count=value))
    for value in (0, 4096):
        with isolated(db):
            insert(db, TABLES[2], dict(evidence_values(TABLES[2]), member_count=value))
    # SQL does not authenticate JSON or compare its member count; readers must.
    for table, fields in (
        (TABLES[4], ("admin_session_id", "login_challenge_id")),
        (
            TABLES[5],
            (
                "household_id",
                "owner_subject_id",
                "replacement_credential_id",
                "login_challenge_id",
                "login_admin_session_id",
            ),
        ),
    ):
        for field in fields:
            reject(db, table, dict(evidence_values(table), **{field: ident(999999)}))


def test_unique_inventory_duplicate_evidence_and_epoch_checks(db):
    expected = {
        TABLES[0]: {("household_id", "owner_subject_id")},
        TABLES[1]: {
            ("id",),
            ("reserved_credential_id",),
            ("registration_challenge_id",),
            ("recovery_grant_id",),
            ("installation_epoch_id", "browser_proof_key_sha256", "idempotency_key"),
            ("installation_epoch_id", "household_id", "owner_subject_id"),
        },
        TABLES[2]: {("run_id",)},
        TABLES[3]: {("id",), ("run_id",)},
        TABLES[4]: {("admin_session_id",), ("login_challenge_id",)},
        TABLES[5]: {
            ("id",),
            ("run_id",),
            ("login_challenge_id",),
            ("login_admin_session_id",),
            ("installation_epoch_id", "household_id", "owner_subject_id", "recovery_generation"),
        },
    }
    for table, keys in expected.items():
        actual = {
            tuple(p[2] for p in db.execute(f"PRAGMA index_info('{r[1]}')"))
            for r in db.execute(f"PRAGMA index_list({table})")
            if r[2]
        }
        assert keys <= actual
    for value in (None, 0, -1, 1.5, "bad"):
        with isolated(db), pytest.raises(sqlcipher3.IntegrityError):
            db.execute(
                "UPDATE owner_admin_recovery_epochs SET owner_admin_recovery_generation=?", (value,)
            )
    reject(
        db,
        TABLES[0],
        dict(household_id=ident(1), owner_subject_id=ident(2), owner_admin_recovery_generation=1),
    )
    for field in ("household_id", "owner_subject_id"):
        # Exercise FK using an otherwise nonduplicate epoch.
        row = dict(
            household_id=ident(1), owner_subject_id=ident(2), owner_admin_recovery_generation=1
        )
        row[field] = ident(999999)
        reject(db, TABLES[0], row)
    add_run_challenge(db)
    insert(db, TABLES[1], run_values())
    for table in TABLES[2:]:
        with isolated(db):
            row = evidence_values(table)
            insert(db, table, row)
            reject(db, table, row)
            if "id" in row:
                reject(db, table, dict(row, id=ident(8888)))
            if table == TABLES[4]:
                reject(db, table, dict(row, admin_session_id=ident(31)))


def test_retirement_markers_preserve_consumption_and_accept_after_expiry(db):
    query = "SELECT id,binding_json,binding_hmac,consumed_at FROM authentication_grants ORDER BY id"
    original = db.execute(query).fetchall()
    for table, column in MARKERS:
        for value in ("bad", NOW.encode(), "2026-09-24T10:00:00Z", "x" * 28):
            with isolated(db), pytest.raises(sqlcipher3.IntegrityError):
                db.execute(f"UPDATE {table} SET {column}=?", (value,))
        db.execute(f"UPDATE {table} SET {column}=?", (AFTER,))
        assert {r[0] for r in db.execute(f"SELECT {column} FROM {table}")} == {AFTER}
    assert db.execute(query).fetchall() == original


def test_safe_downgrade_preserves_legacy_schema_and_upgrades_again(previous_path):
    with connected(previous_path) as old:
        before = snapshot(old)
    migrate(previous_path, HEAD)
    migrate(previous_path, PREVIOUS, downgrade=True)
    with connected(previous_path) as current:
        assert_preserved(current, before)
        assert snapshot(current)["columns"] == before["columns"]
        assert current.execute("SELECT version_num FROM alembic_version").fetchone() == (PREVIOUS,)
        reject(current, "webauthn_challenges", challenge("owner_recovery", 550))
    migrate(previous_path, HEAD)
    with connected(previous_path) as current:
        assert_preserved(current, before)
        assert current.execute(
            "SELECT owner_admin_recovery_generation FROM owner_admin_recovery_epochs"
        ).fetchone() == (1,)


@pytest.mark.parametrize(
    "blocker",
    (
        "run",
        "snapshot",
        "receipt",
        "login",
        "qualification",
        "challenge",
        "grant",
        "prepared",
        "proposal",
        "epoch",
    ),
)
def test_downgrade_refuses_evidence_or_retirement_without_changes(previous_path, blocker):
    migrate(previous_path, HEAD)
    with connected(previous_path) as current:
        if blocker in {"run", "snapshot", "receipt", "login", "qualification", "challenge"}:
            add_run_challenge(current)
            if blocker != "challenge":
                insert(current, TABLES[1], run_values())
            chosen = {
                "snapshot": TABLES[2],
                "receipt": TABLES[3],
                "login": TABLES[4],
                "qualification": TABLES[5],
            }.get(blocker)
            if chosen is not None:
                insert(current, chosen, evidence_values(chosen))
        elif blocker == "epoch":
            current.execute(
                "UPDATE owner_admin_recovery_epochs SET owner_admin_recovery_generation=2"
            )
        else:
            table, column = {"grant": MARKERS[0], "prepared": MARKERS[1], "proposal": MARKERS[2]}[
                blocker
            ]
            current.execute(f"UPDATE {table} SET {column}=?", (AFTER,))
        before = snapshot(current)
        schema = current.execute("SELECT type,name,sql FROM sqlite_master ORDER BY name").fetchall()
    with pytest.raises(RuntimeError, match="owner_lockout_downgrade_would_restore_authority"):
        migrate(previous_path, PREVIOUS, downgrade=True)
    with connected(previous_path) as current:
        assert snapshot(current) == before
        assert (
            current.execute("SELECT type,name,sql FROM sqlite_master ORDER BY name").fetchall()
            == schema
        )
        assert current.execute("SELECT version_num FROM alembic_version").fetchone() == (HEAD,)


def test_invalid_current_owner_aborts_entire_upgrade(previous_path):
    with connected(previous_path) as old:
        old.execute("UPDATE subjects SET profile_class='adult' WHERE id=?", (ident(2),))
        before = snapshot(old)
        schema = old.execute("SELECT type,name,sql FROM sqlite_master ORDER BY name").fetchall()
    with pytest.raises(RuntimeError, match="owner_lockout_current_owner_invalid"):
        migrate(previous_path, HEAD)
    with connected(previous_path) as current:
        assert snapshot(current) == before
        assert (
            current.execute("SELECT type,name,sql FROM sqlite_master ORDER BY name").fetchall()
            == schema
        )
        assert current.execute("SELECT version_num FROM alembic_version").fetchone() == (PREVIOUS,)


def test_single_source_head_package_mapping_and_makefile_assertions():
    revisions = {}
    for path in sorted((ROOT / "apps/core/migrations/versions").glob("*.py")):
        if path.name == "__init__.py":
            continue
        assignments = {}
        for node in ast.parse(path.read_text()).body:
            if (
                isinstance(node, ast.Assign)
                and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
            ):
                name = node.targets[0].id
                if name in {"revision", "down_revision", "branch_labels", "depends_on"}:
                    assignments[name] = ast.literal_eval(node.value)
        revision = assignments["revision"]
        assert revision not in revisions
        assert assignments["branch_labels"] is None and assignments["depends_on"] is None
        assert assignments["down_revision"] is None or type(assignments["down_revision"]) is str
        revisions[revision] = assignments["down_revision"]
    assert revisions[HEAD] == PREVIOUS
    assert revisions[PREVIOUS] == OWNERSHIP
    assert set(revisions) - {p for p in revisions.values() if p is not None} == {HEAD}
    assert list(revisions.values()).count(None) == 1
    assert all(p is None or p in revisions for p in revisions.values())
    metadata = tomllib.loads((ROOT / "apps/core/pyproject.toml").read_text())
    include = metadata["tool"]["hatch"]["build"]["targets"]["wheel"]["force-include"]
    makefile = (ROOT / "Makefile").read_text()
    for revision in (OWNERSHIP, PREVIOUS, HEAD):
        name = revision + ".py"
        assert (
            include["migrations/versions/" + name]
            == "tuntun_core/_migration_assets/migrations/versions/" + name
        )
        assert (
            f'assert (config_path.parent / "migrations" / "versions" / "{name}").is_file()'
            in makefile
        )
    assert (
        f'assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [("{HEAD}",)]'
        in makefile
    )
    assert (
        'assert "revoked_at" in {row[1] for row in '
        'db.execute("PRAGMA table_info(authentication_grants)")}' in makefile
    )
    assert (
        'assert "authority_retired_at" in {row[1] for row in '
        'db.execute("PRAGMA table_info(action_proposals)")}' in makefile
    )
    assert 'assert "authority_retired_at" in prepared_columns' in makefile
    assert (
        'assert db.execute("SELECT COUNT(*) FROM owner_lockout_runs").fetchone() == (0,)'
        in makefile
    )
    assert (
        'assert db.execute("SELECT COUNT(*) FROM owner_lockout_qualifications").fetchone() == (0,)'
        in makefile
    )
