from __future__ import annotations

import base64
from collections.abc import Iterator
from pathlib import Path
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from alembic.operations import Operations
from sqlcipher3 import dbapi2 as sqlcipher3  # type: ignore[import-untyped]
from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher

_KEY = bytes(range(32))
_PREVIOUS = "0021_child_memory_locators"
_HEAD = "0022_owner_approval_evidence"
_NOW = "2026-09-21T09:00:00.000000Z"
_LATER = "2026-09-21T09:15:00.000000Z"
_MAC = base64.b64encode(_KEY).decode("ascii")
_TABLES = tuple(
    f"{source}_approval_{kind}_evidence"
    for source in ("action", "memory")
    for kind in ("request", "event")
)


def _id(value: int) -> str:
    return str(UUID(int=value))


def _config(path: Path) -> Config:
    config = Config("apps/core/alembic.ini")
    config.attributes["sqlcipher_path"] = path
    config.attributes["sqlcipher_key"] = _KEY
    return config


def _insert(db: sqlcipher3.Connection, table: str, values: dict[str, object]) -> None:
    # Table/column identifiers are test-owned constants, not external input.
    db.execute(
        f"INSERT INTO {table} ({','.join(values)}) VALUES ({','.join('?' for _ in values)})",
        tuple(values.values()),
    )


def _seed(db: sqlcipher3.Connection) -> None:
    _insert(
        db,
        "households",
        dict(
            id=_id(1),
            display_label_ciphertext=b"household",
            timezone="Asia/Singapore",
            created_at=_NOW,
        ),
    )
    _insert(
        db,
        "subjects",
        dict(
            id=_id(2),
            household_id=_id(1),
            guardian_id=None,
            guardian_generation=0,
            profile_class="adult",
            encrypted_display_label=b"subject",
            encrypted_persona_traits=None,
            current_consent_receipt_ids=b"[]",
            active=1,
            authority_generation=1,
            version=1,
            next_reenrollment_reminder_at=None,
            created_at=_NOW,
            updated_at=_NOW,
            revoked_at=None,
        ),
    )
    _insert(
        db,
        "devices",
        dict(
            id=_id(3),
            household_id=_id(1),
            kind="test-device",
            certificate_fingerprint="approval-schema-fixture",
            signing_public_key=b"p" * 32,
            signing_key_id="fixture-signing",
            last_sequence=0,
            paired_at=_NOW,
            revoked_at=None,
        ),
    )
    _insert(
        db,
        "sessions",
        dict(
            id=_id(4),
            household_id=_id(1),
            device_id=_id(3),
            state="active",
            speaker_subject_id=_id(2),
            opened_at=_NOW,
            last_activity_at=_NOW,
            closed_at=None,
        ),
    )
    _insert(
        db,
        "action_proposals",
        dict(
            id=_id(5),
            household_id=_id(1),
            subject_id=_id(2),
            subject_authority_generation=1,
            session_id=_id(4),
            turn_id=_id(7),
            origin="local",
            schema_version="1.0",
            action_name="timer.create",
            resource_type="timer",
            resource_id=None,
            resource_scope="timer:fixture",
            draft_ciphertext=b"d",
            draft_nonce=b"n",
            wrapped_dek=b"w",
            root_key_id="fixture-root",
            parameter_commitment_key_id="fixture-param",
            parameter_commitment_hmac=_KEY,
            draft_commitment_key_id="fixture-draft",
            draft_commitment_hmac=_KEY,
            provenance_receipt_id=_id(8),
            provenance_commitment_key_id="fixture-provenance",
            provenance_commitment_hmac=_KEY,
            uncertainty_micros=0,
            idempotency_key=_id(9),
            policy_version="fixture-policy",
            required_assurance="identified",
            status="pending",
            execution_receipt_id=None,
            created_at=_NOW,
            expires_at=_LATER,
        ),
    )
    commitment = '{"algorithm":"HMAC-SHA-256","key_id":"fixture-key","value_b64":"' + _MAC + '"}'
    _insert(
        db,
        "memory_proposals",
        dict(
            proposal_id=_id(6),
            proposal_version=1,
            status="pending",
            operation="create",
            household_id=_id(1),
            subject_id=_id(2),
            session_id=_id(4),
            turn_id=_id(10),
            actor_subject_id=_id(2),
            idempotency_key=_id(11),
            target_memory_id=None,
            expected_memory_version=None,
            kind="preference",
            audience="subject_private",
            sensitivity="personal",
            content_json='{"kind":"preference","category":"food",'
            '"key":"breakfast","value":"idli","strength_micros":900000}',
            confidence_micros=900000,
            reason="asked",
            claim_commitment_json=commitment,
            source_receipt_ids_json='["' + _id(12) + '"]',
            expires_at=_LATER,
            created_at=_NOW,
            decided_at=None,
            decided_by_subject_id=None,
            decision_grant_id=None,
        ),
    )
    for source in ("action", "memory"):
        db.execute(f"CREATE INDEX fixture_{source}_status ON {source}_proposals(status)")
        db.execute(
            f"CREATE TRIGGER fixture_{source}_no_status_change BEFORE UPDATE OF status "
            f"ON {source}_proposals BEGIN SELECT RAISE(ABORT,'fixture status immutable'); END"
        )


def _previous_database(tmp_path: Path) -> Path:
    private = tmp_path / "private"
    private.mkdir(mode=0o700)
    path = private / "evidence.db"
    command.upgrade(_config(path), _PREVIOUS)
    db = open_sqlcipher(path, _KEY)
    try:
        _seed(db)
    finally:
        db.close()
    return path


@pytest.fixture
def db(tmp_path: Path) -> Iterator[sqlcipher3.Connection]:
    path = _previous_database(tmp_path)
    command.upgrade(_config(path), "head")
    connection = open_sqlcipher(path, _KEY)
    try:
        yield connection
    finally:
        connection.close()


def _values(table: str, **changes: object) -> dict[str, object]:
    values: dict[str, object] = dict(
        request_id=_id(5 if table.startswith("action") else 6),
        request_version=1,
        payload=b"synthetic evidence; SQL does not verify signatures",
        key_id="fixture-key",
        mac=_MAC,
    )
    if "_event_" in table:
        values["record_kind"] = "decision"
    values.update(changes)
    return values


def _populate(db: sqlcipher3.Connection) -> None:
    for table in _TABLES:
        _insert(db, table, _values(table))
        if "_event_" in table:
            _insert(db, table, _values(table, record_kind="closure"))


def _parents(db: sqlcipher3.Connection) -> dict[str, tuple[object, ...]]:
    return {
        source: db.execute(f"SELECT * FROM {source}_proposals").fetchone()
        for source in ("action", "memory")
    }


def _other_artifacts(db: sqlcipher3.Connection) -> list[tuple[str, str, str]]:
    return db.execute(
        "SELECT type,name,sql FROM sqlite_master WHERE type IN ('index','trigger') "
        "AND name NOT LIKE '%approval%_evidence%' ORDER BY name"
    ).fetchall()


def test_upgrade_preserves_legacy_rows_without_backfill_and_round_trips(tmp_path: Path) -> None:
    path = _previous_database(tmp_path)
    connection = open_sqlcipher(path, _KEY)
    try:
        parents, artifacts = _parents(connection), _other_artifacts(connection)
    finally:
        connection.close()
    command.upgrade(_config(path), "head")
    connection = open_sqlcipher(path, _KEY)
    try:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone() == (_HEAD,)
        assert _other_artifacts(connection) == artifacts
        for source, row in _parents(connection).items():
            assert row[:-1] == parents[source]
            assert row[-1] == 0
        for table in _TABLES:
            assert connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone() == (0,)
        _populate(connection)
        for source in ("action", "memory"):
            connection.execute(f"UPDATE {source}_proposals SET approval_evidence_format=1")
    finally:
        connection.close()
    command.downgrade(_config(path), _PREVIOUS)
    connection = open_sqlcipher(path, _KEY)
    try:
        assert _parents(connection) == parents
        assert _other_artifacts(connection) == artifacts
        names = {row[0] for row in connection.execute("SELECT name FROM sqlite_master")}
        assert not names.intersection(_TABLES)
        assert not names.intersection(f"{table}_no_update" for table in _TABLES)
    finally:
        connection.close()
    command.upgrade(_config(path), "head")
    connection = open_sqlcipher(path, _KEY)
    try:
        for source, row in _parents(connection).items():
            assert row == (*parents[source], 0)
        for table in _TABLES:
            assert connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone() == (0,)
    finally:
        connection.close()


@pytest.mark.parametrize("table", _TABLES)
@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("payload", b""),
        ("payload", b"x" * 8193),
        ("payload", "text"),
        ("payload", 1),
        ("payload", None),
        ("key_id", "short"),
        ("key_id", "x" * 129),
        ("key_id", "_fixture"),
        ("key_id", "fixture key"),
        ("key_id", b"fixture-key"),
        ("mac", "x" * 43),
        ("mac", _MAC[:-1] + "x"),
        ("mac", "!" + _MAC[1:]),
        ("mac", _MAC[:-2] + "B="),
        ("mac", _MAC.encode()),
        ("request_id", "ABCDEFAB-0000-0000-0000-000000000005"),
        ("request_id", _id(5).replace("-", "x")),
        ("request_id", _id(5).encode()),
        ("request_id", None),
        ("request_version", 2),
        ("request_version", 1.5),
        ("request_version", b"1"),
        ("request_version", None),
    ],
)
def test_evidence_rejects_invalid_stored_values(
    db: sqlcipher3.Connection,
    table: str,
    field: str,
    value: object,
) -> None:
    if "_event_" in table:
        parent = table.replace("_event_", "_request_")
        _insert(db, parent, _values(parent))
    with pytest.raises(sqlcipher3.IntegrityError, match="CHECK|NOT NULL"):
        _insert(db, table, _values(table, **{field: value}))


@pytest.mark.parametrize("table", _TABLES)
def test_canonical_text_rejects_nul_suffix(db: sqlcipher3.Connection, table: str) -> None:
    if "_event_" in table:
        parent = table.replace("_event_", "_request_")
        _insert(db, parent, _values(parent))
    for field in ("key_id", "mac", "request_id"):
        values = _values(table)
        values[field] = str(values[field]) + "\x00hidden"
        with pytest.raises(sqlcipher3.IntegrityError, match="CHECK"):
            _insert(db, table, values)


@pytest.mark.parametrize("table", _TABLES)
def test_boundaries_affinity_immutability_and_event_slots(
    db: sqlcipher3.Connection, table: str
) -> None:
    if "_event_" in table:
        parent = table.replace("_event_", "_request_")
        _insert(db, parent, _values(parent))
    for payload, key in ((b"x", "12345678"), (b"x" * 8192, "a" * 128)):
        db.execute("BEGIN")
        try:
            _insert(db, table, _values(table, payload=payload, key_id=key, request_version="1"))
            assert db.execute(
                f"SELECT typeof(request_version),request_version FROM {table}"
            ).fetchone() == ("integer", 1)
            with pytest.raises(sqlcipher3.IntegrityError, match="immutable"):
                db.execute(f"UPDATE {table} SET payload=?", (b"changed",))
            with pytest.raises(sqlcipher3.IntegrityError):
                _insert(db, table, _values(table, payload=b"opposite decision"))
            if "_event_" in table:
                _insert(db, table, _values(table, record_kind="closure"))
                with pytest.raises(sqlcipher3.IntegrityError):
                    _insert(db, table, _values(table, record_kind="approved"))
        finally:
            db.execute("ROLLBACK")
        assert db.execute(f"SELECT COUNT(*) FROM {table}").fetchone() == (0,)


@pytest.mark.parametrize("source", ("action", "memory"))
def test_markers_are_checked_but_do_not_falsely_authenticate_evidence(
    db: sqlcipher3.Connection, source: str
) -> None:
    table = f"{source}_proposals"
    for value in (-1, 2, 1.5, "bad", b"1", None):
        with pytest.raises(sqlcipher3.IntegrityError):
            db.execute(f"UPDATE {table} SET approval_evidence_format=?", (value,))
    db.execute(f"UPDATE {table} SET approval_evidence_format='1'")
    assert db.execute(
        f"SELECT typeof(approval_evidence_format),approval_evidence_format FROM {table}"
    ).fetchone() == ("integer", 1)
    evidence = f"{source}_approval_request_evidence"
    assert db.execute(f"SELECT COUNT(*) FROM {evidence}").fetchone() == (0,)
    db.execute(f"UPDATE {table} SET approval_evidence_format=0")
    _insert(db, evidence, _values(evidence, payload=b"not JSON or an authentic signature"))
    # Repository verification must reject both mismatches; SQL makes no such claim.
    assert db.execute(f"SELECT approval_evidence_format FROM {table}").fetchone() == (0,)


def test_exact_parent_foreign_keys_and_fixture_parent_delete_cascades(
    db: sqlcipher3.Connection,
) -> None:
    for table in _TABLES:
        with pytest.raises(sqlcipher3.IntegrityError, match="FOREIGN KEY"):
            _insert(db, table, _values(table, request_id=_id(999)))
    memory_fk = db.execute("PRAGMA foreign_key_list(memory_approval_request_evidence)").fetchall()
    assert {(row[2], row[3], row[4], row[6]) for row in memory_fk} == {
        ("memory_proposals", "request_id", "proposal_id", "CASCADE"),
        ("memory_proposals", "request_version", "proposal_version", "CASCADE"),
    }
    action_fk = db.execute("PRAGMA foreign_key_list(action_approval_request_evidence)").fetchall()
    assert {(row[2], row[3], row[4], row[6]) for row in action_fk} == {
        ("action_proposals", "request_id", "id", "CASCADE"),
    }
    for source in ("action", "memory"):
        event_fk = db.execute(
            f"PRAGMA foreign_key_list({source}_approval_event_evidence)"
        ).fetchall()
        assert {(row[2], row[3], row[4], row[6]) for row in event_fk} == {
            (f"{source}_approval_request_evidence", column, column, "CASCADE")
            for column in ("request_id", "request_version")
        }
    _populate(db)
    db.execute("BEGIN")
    try:
        for source in ("action", "memory"):
            db.execute(f"DELETE FROM {source}_proposals")
        for table in _TABLES:
            assert db.execute(f"SELECT COUNT(*) FROM {table}").fetchone() == (0,)
    finally:
        db.execute("ROLLBACK")
    assert all(row is not None for row in _parents(db).values())
    for table in _TABLES:
        expected = 2 if "_event_" in table else 1
        assert db.execute(f"SELECT COUNT(*) FROM {table}").fetchone() == (expected,)
    # This is explicit schema compatibility, not an installed purge worker.
    for source in ("action", "memory"):
        db.execute(f"DELETE FROM {source}_proposals")
    assert all(db.execute(f"SELECT COUNT(*) FROM {table}").fetchone() == (0,) for table in _TABLES)


@pytest.mark.parametrize("direction", ("upgrade", "downgrade"))
def test_revision_failure_rolls_back_schema_and_retained_rows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, direction: str
) -> None:
    path = _previous_database(tmp_path)
    if direction == "downgrade":
        command.upgrade(_config(path), "head")
    connection = open_sqlcipher(path, _KEY)
    try:
        if direction == "downgrade":
            _populate(connection)
            for source in ("action", "memory"):
                connection.execute(f"UPDATE {source}_proposals SET approval_evidence_format=1")
        parents = _parents(connection)
        schema = connection.execute(
            "SELECT type,name,sql FROM sqlite_master ORDER BY name"
        ).fetchall()
        version = connection.execute("SELECT version_num FROM alembic_version").fetchone()
    finally:
        connection.close()

    method = "create_table" if direction == "upgrade" else "drop_table"
    original = getattr(Operations, method)

    def change_then_fail(
        self: Operations, table_name: str, *args: object, **kwargs: object
    ) -> object:
        result = original(self, table_name, *args, **kwargs)
        if table_name.endswith("approval_event_evidence"):
            raise RuntimeError("injected evidence revision failure")
        return result

    with monkeypatch.context() as patch:
        patch.setattr(Operations, method, change_then_fail)
        with pytest.raises(RuntimeError, match="injected evidence revision failure"):
            if direction == "upgrade":
                command.upgrade(_config(path), "head")
            else:
                command.downgrade(_config(path), _PREVIOUS)
    connection = open_sqlcipher(path, _KEY)
    try:
        assert _parents(connection) == parents
        assert (
            connection.execute("SELECT type,name,sql FROM sqlite_master ORDER BY name").fetchall()
            == schema
        )
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone() == version
        if direction == "downgrade":
            for table in _TABLES:
                expected = 2 if "_event_" in table else 1
                assert connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone() == (expected,)
    finally:
        connection.close()
