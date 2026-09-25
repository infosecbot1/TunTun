from __future__ import annotations

import base64
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import IntegrityError
from tuntun_contracts.base import JCS_MAX_SAFE_INTEGER, Commitment
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.services.storage_time import utc_storage

_KEY = bytes(range(32))
_NOW = datetime(2026, 9, 20, 9, 0, tzinfo=UTC)
_LOCATOR_COLUMNS = (
    "digest",
    "key_id",
    "household_id",
    "guardian_id",
    "proposal_id",
    "proposal_version",
    "created_at",
    "expires_at",
    "scope_hmac",
)


@dataclass(frozen=True)
class _Ids:
    household: UUID
    guardian: UUID
    child: UUID
    consent: UUID
    proposal: UUID


def _config(path: Path) -> Config:
    config = Config("apps/core/alembic.ini")
    config.attributes["sqlcipher_path"] = path
    config.attributes["sqlcipher_key"] = _KEY
    return config


def _private_database(tmp_path: Path, revision: str) -> tuple[Path, Engine]:
    private = tmp_path / "private"
    private.mkdir(mode=0o700)
    path = private / "migration.db"
    command.upgrade(_config(path), revision)
    return path, create_sqlcipher_engine(path, _KEY)


def _commitment(key_id: str) -> str:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id=key_id,
        value_b64=base64.b64encode(bytes(range(32))).decode("ascii"),
    ).model_dump_json()


def _insert_proposal_authority(
    connection: Connection,
    ids: _Ids,
    *,
    proposal_id: UUID | None = None,
    proposal_version: int = 1,
) -> UUID:
    captured_proposal = ids.proposal if proposal_id is None else proposal_id
    connection.exec_driver_sql(
        "INSERT INTO memory_proposals "
        "(proposal_id,proposal_version,status,operation,household_id,subject_id,session_id,"
        "turn_id,actor_subject_id,idempotency_key,target_memory_id,expected_memory_version,"
        "kind,audience,sensitivity,content_json,confidence_micros,reason,"
        "claim_commitment_json,source_receipt_ids_json,expires_at,created_at,decided_at,"
        "decided_by_subject_id,decision_grant_id) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            str(captured_proposal),
            proposal_version,
            "pending",
            "create",
            str(ids.household),
            str(ids.child),
            str(uuid4()),
            str(uuid4()),
            str(ids.child),
            str(uuid4()),
            None,
            None,
            "preference",
            "guardian_child",
            "personal",
            '{"kind":"preference","category":"food","key":"breakfast",'
            '"value":"idli","strength_micros":900000}',
            900_000,
            "asked",
            _commitment("claim-key-v1"),
            f'["{uuid4()}"]',
            utc_storage(_NOW + timedelta(minutes=15)),
            utc_storage(_NOW),
            None,
            None,
            None,
        ),
    )
    connection.exec_driver_sql(
        "INSERT INTO memory_proposal_child_authorities "
        "(proposal_id,proposal_version,household_id,subject_id,child_profile_class,"
        "subject_authority_generation,guardian_id,guardian_generation,"
        "child_consent_receipt_id,operation,audience,target_memory_id,target_memory_version,"
        "captured_at,commitment_json) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            str(captured_proposal),
            proposal_version,
            str(ids.household),
            str(ids.child),
            "k2",
            1,
            str(ids.guardian),
            1,
            str(ids.consent),
            "create",
            "guardian_child",
            None,
            None,
            utc_storage(_NOW),
            _commitment("authority-key-v1"),
        ),
    )
    return captured_proposal


def _seed_dependencies(engine: Engine) -> _Ids:
    ids = _Ids(uuid4(), uuid4(), uuid4(), uuid4(), uuid4())
    now = utc_storage(_NOW)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (str(ids.household), b"household", "Asia/Singapore", now),
        )
        for subject_id, profile_class, guardian_id, guardian_generation in (
            (ids.guardian, "adult", None, 0),
            (ids.child, "k2", ids.guardian, 1),
        ):
            connection.exec_driver_sql(
                "INSERT INTO subjects "
                "(id,household_id,guardian_id,guardian_generation,profile_class,"
                "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
                "active,authority_generation,version,next_reenrollment_reminder_at,"
                "created_at,updated_at,revoked_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(subject_id),
                    str(ids.household),
                    None if guardian_id is None else str(guardian_id),
                    guardian_generation,
                    profile_class,
                    b"profile",
                    None,
                    b"[]",
                    1,
                    1,
                    1,
                    None,
                    now,
                    now,
                    None,
                ),
            )
        connection.exec_driver_sql(
            "INSERT INTO consent_receipts "
            "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
            "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
            "created_at,expires_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(ids.consent),
                str(ids.household),
                str(ids.child),
                str(ids.guardian),
                str(ids.guardian),
                1,
                "child_durable_memory_v1",
                1,
                "phase1-v1",
                "phase1-disclosure-v1",
                "receipt-key-v1",
                b"r" * 32,
                now,
                utc_storage(_NOW + timedelta(days=1)),
            ),
        )
        _insert_proposal_authority(connection, ids)
    return ids


def _hmac(seed: int) -> str:
    return base64.b64encode(bytes([seed]) * 32).decode("ascii")


def _locator_values(ids: _Ids) -> dict[str, object]:
    return {
        "digest": _hmac(1),
        "key_id": "locator-key:v1",
        "household_id": str(ids.household),
        "guardian_id": str(ids.guardian),
        "proposal_id": str(ids.proposal),
        "proposal_version": 1,
        "created_at": utc_storage(_NOW),
        "expires_at": utc_storage(_NOW + timedelta(minutes=5)),
        "scope_hmac": _hmac(2),
    }


def _insert_locator(connection: Connection, values: dict[str, object]) -> None:
    connection.exec_driver_sql(
        "INSERT INTO child_memory_approval_locators "
        f"({','.join(_LOCATOR_COLUMNS)}) VALUES({','.join('?' for _ in _LOCATOR_COLUMNS)})",
        tuple(values[column] for column in _LOCATOR_COLUMNS),
    )


def test_0021_upgrade_preserves_parent_data_and_accepts_only_explicit_locator_rows(
    tmp_path: Path,
) -> None:
    path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
    ids = _seed_dependencies(engine)
    with engine.connect() as connection:
        preserved = {
            table: connection.exec_driver_sql(f"SELECT * FROM {table} ORDER BY 1").fetchall()
            for table in (
                "households",
                "subjects",
                "memory_proposals",
                "memory_proposal_child_authorities",
            )
        }
    engine.dispose()

    command.upgrade(_config(path), "0021_child_memory_locators")

    migrated = create_sqlcipher_engine(path, _KEY)
    try:
        with migrated.begin() as connection:
            for table, rows in preserved.items():
                assert (
                    connection.exec_driver_sql(f"SELECT * FROM {table} ORDER BY 1").fetchall()
                    == rows
                )
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM child_memory_approval_locators"
                ).scalar_one()
                == 0
            )
            assert (
                connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
                == "0021_child_memory_locators"
            )
            columns = tuple(
                row[1]
                for row in connection.exec_driver_sql(
                    "PRAGMA table_info(child_memory_approval_locators)"
                )
            )
            assert len(columns) == len(_LOCATOR_COLUMNS)
            assert set(columns) == set(_LOCATOR_COLUMNS)
            assert {
                (row[2], row[3], row[4], row[6])
                for row in connection.exec_driver_sql(
                    "PRAGMA foreign_key_list(child_memory_approval_locators)"
                )
            } == {
                ("households", "household_id", "id", "CASCADE"),
                ("subjects", "guardian_id", "id", "CASCADE"),
                (
                    "memory_proposal_child_authorities",
                    "proposal_id",
                    "proposal_id",
                    "CASCADE",
                ),
                (
                    "memory_proposal_child_authorities",
                    "proposal_version",
                    "proposal_version",
                    "CASCADE",
                ),
            }
            _insert_locator(connection, _locator_values(ids))
            assert connection.exec_driver_sql(
                "SELECT digest,key_id,scope_hmac FROM child_memory_approval_locators"
            ).one() == (_hmac(1), "locator-key:v1", _hmac(2))
    finally:
        migrated.dispose()


@pytest.mark.parametrize(
    ("field", "invalid"),
    (
        pytest.param("digest", "!" + _hmac(1)[1:], id="digest-alphabet"),
        pytest.param("digest", _hmac(1)[:-2] + "B=", id="digest-pad-bits"),
        pytest.param("digest", _hmac(1)[:-1] + "A", id="digest-padding"),
        pytest.param("scope_hmac", "!" + _hmac(2)[1:], id="scope-alphabet"),
        pytest.param("scope_hmac", _hmac(2)[:-2] + "B=", id="scope-pad-bits"),
        pytest.param("scope_hmac", _hmac(2)[:-1] + "A", id="scope-padding"),
        pytest.param("key_id", "short", id="key-id-short"),
        pytest.param("key_id", "-ocator-key:v1", id="key-id-prefix"),
        pytest.param("key_id", "locator-key@v1", id="key-id-alphabet"),
        pytest.param(
            "household_id",
            "AAAAAAAA-AAAA-AAAA-AAAA-AAAAAAAAAAAA",
            id="household-uppercase",
        ),
        pytest.param(
            "guardian_id",
            "00000000-0000-0000-0000-00000000000g",
            id="guardian-alphabet",
        ),
        pytest.param(
            "proposal_id",
            "AAAAAAAA-AAAA-AAAA-AAAA-AAAAAAAAAAAA",
            id="proposal-uppercase",
        ),
        pytest.param("proposal_version", 0, id="proposal-version-zero"),
        pytest.param("proposal_version", 1.5, id="proposal-version-real"),
        pytest.param("created_at", "2026-09-20T09:00:00Z", id="created-microseconds"),
        pytest.param(
            "created_at",
            "2026-02-29T09:00:00.000000Z",
            id="created-calendar",
        ),
        pytest.param(
            "created_at",
            "2026-00-20T09:00:00.000000Z",
            id="created-month-zero",
        ),
        pytest.param(
            "created_at",
            "2026-09-20T24:00:00.000000Z",
            id="created-hour",
        ),
        pytest.param(
            "expires_at",
            "2026-13-20T09:05:00.000000Z",
            id="expiry-month-thirteen",
        ),
        pytest.param(
            "expires_at",
            "2026-09-20T99:05:00.000000Z",
            id="expiry-hour-ninety-nine",
        ),
        pytest.param(
            "expires_at",
            "2026-09-20T09:00:00.000000Z",
            id="expiry-not-after-created",
        ),
    ),
)
def test_0021_rejects_noncanonical_or_out_of_contract_locator_fields(
    tmp_path: Path,
    field: str,
    invalid: object,
) -> None:
    _path, engine = _private_database(tmp_path, "0021_child_memory_locators")
    ids = _seed_dependencies(engine)
    values = _locator_values(ids)
    values[field] = invalid

    try:
        with pytest.raises(IntegrityError), engine.begin() as connection:
            _insert_locator(connection, values)
    finally:
        engine.dispose()


def test_0021_rejects_proposal_version_above_canonical_contract_bound(
    tmp_path: Path,
) -> None:
    _path, engine = _private_database(tmp_path, "0021_child_memory_locators")
    ids = _seed_dependencies(engine)
    oversized_version = JCS_MAX_SAFE_INTEGER + 1
    values = _locator_values(ids)
    values["proposal_version"] = oversized_version

    try:
        with engine.connect() as connection:
            # Isolate the locator's own bound: the v1 proposal schema intentionally
            # admits only version 1, so no oversized parent can be seeded.
            connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
            with pytest.raises(IntegrityError):
                _insert_locator(connection, values)
    finally:
        engine.dispose()


@pytest.mark.parametrize("scope", ("household", "guardian", "proposal", "version"))
def test_0021_enforces_locator_scope_foreign_keys(tmp_path: Path, scope: str) -> None:
    _path, engine = _private_database(tmp_path, "0021_child_memory_locators")
    ids = _seed_dependencies(engine)
    values = _locator_values(ids)
    if scope == "version":
        values["proposal_version"] = 2
    else:
        values[f"{scope}_id"] = str(uuid4())

    try:
        with pytest.raises(IntegrityError), engine.begin() as connection:
            _insert_locator(connection, values)
    finally:
        engine.dispose()


def test_0021_expiry_index_supports_pruning_ephemeral_locators(tmp_path: Path) -> None:
    _path, engine = _private_database(tmp_path, "0021_child_memory_locators")
    ids = _seed_dependencies(engine)
    expired = _locator_values(ids)
    expired["created_at"] = utc_storage(_NOW - timedelta(minutes=10))
    expired["expires_at"] = utc_storage(_NOW - timedelta(minutes=5))
    current = _locator_values(ids)
    current["digest"] = _hmac(3)
    current["scope_hmac"] = _hmac(4)

    try:
        with engine.begin() as connection:
            _insert_locator(connection, expired)
            _insert_locator(connection, current)
            plan = connection.exec_driver_sql(
                "EXPLAIN QUERY PLAN DELETE FROM child_memory_approval_locators WHERE expires_at<=?",
                (utc_storage(_NOW),),
            ).fetchall()
            assert "ix_child_memory_locator_expiry" in " ".join(str(row) for row in plan)
            connection.exec_driver_sql(
                "DELETE FROM child_memory_approval_locators WHERE expires_at<=?",
                (utc_storage(_NOW),),
            )
            assert connection.exec_driver_sql(
                "SELECT digest FROM child_memory_approval_locators"
            ).fetchall() == [(_hmac(3),)]
    finally:
        engine.dispose()


def test_0021_cascades_only_ephemeral_locator_mappings(tmp_path: Path) -> None:
    _path, engine = _private_database(tmp_path, "0021_child_memory_locators")
    ids = _seed_dependencies(engine)

    try:
        with engine.begin() as connection:
            _insert_locator(connection, _locator_values(ids))
            connection.exec_driver_sql(
                "DELETE FROM memory_proposal_child_authorities "
                "WHERE proposal_id=? AND proposal_version=?",
                (str(ids.proposal), 1),
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM child_memory_approval_locators"
                ).scalar_one()
                == 0
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM memory_proposals WHERE proposal_id=?",
                    (str(ids.proposal),),
                ).scalar_one()
                == 1
            )
    finally:
        engine.dispose()


def test_0021_populated_downgrade_discards_only_ephemeral_locator_table(
    tmp_path: Path,
) -> None:
    path, engine = _private_database(tmp_path, "0021_child_memory_locators")
    ids = _seed_dependencies(engine)
    with engine.begin() as connection:
        _insert_locator(connection, _locator_values(ids))
    engine.dispose()

    command.downgrade(_config(path), "0020_child_memory_record_auth")

    downgraded = create_sqlcipher_engine(path, _KEY)
    try:
        with downgraded.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM sqlite_master "
                    "WHERE type='table' AND name='child_memory_approval_locators'"
                ).scalar_one()
                == 0
            )
            assert (
                connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
                == "0020_child_memory_record_auth"
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM memory_proposal_child_authorities "
                    "WHERE proposal_id=? AND proposal_version=?",
                    (str(ids.proposal), 1),
                ).scalar_one()
                == 1
            )
    finally:
        downgraded.dispose()
