from __future__ import annotations

import base64
import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.services.storage_time import utc_storage

_KEY = bytes(range(32))
_NOW = datetime(2026, 9, 20, 9, 0, tzinfo=UTC)
_COLUMNS = (
    "memory_id",
    "memory_version",
    "household_id",
    "subject_id",
    "child_profile_class",
    "subject_authority_generation",
    "guardian_id",
    "guardian_generation",
    "child_consent_receipt_id",
    "kind",
    "audience",
    "sensitivity",
    "proposal_id",
    "proposal_version",
    "proposal_authority_commitment_json",
    "action_proposal_id",
    "approval_grant_id",
    "child_safe_audience_approval_grant_id",
    "decision_kind",
    "decision_policy_version",
    "approved_at",
    "valid_until",
    "source_receipt_ids_json",
    "final_claim_commitment_json",
    "commitment_json",
)


@dataclass(frozen=True)
class _Ids:
    household: UUID
    guardian: UUID
    child: UUID
    consent: UUID
    memory: UUID
    memory_proposal: UUID
    action_proposal: UUID
    admin_session: UUID
    challenge: UUID
    grant: UUID
    source_receipts: tuple[UUID, UUID]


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


def _commitment(seed: int) -> str:
    return json.dumps(
        {
            "algorithm": "HMAC-SHA-256",
            "key_id": f"record-authority-key-{seed}",
            "value_b64": base64.b64encode(bytes([seed]) * 32).decode("ascii"),
        },
        sort_keys=True,
        separators=(",", ":"),
    )


def _seed_dependencies(engine: Engine) -> _Ids:
    ids = _Ids(
        household=uuid4(),
        guardian=uuid4(),
        child=uuid4(),
        consent=uuid4(),
        memory=uuid4(),
        memory_proposal=uuid4(),
        action_proposal=uuid4(),
        admin_session=uuid4(),
        challenge=uuid4(),
        grant=uuid4(),
        source_receipts=(uuid4(), uuid4()),
    )
    now = utc_storage(_NOW)
    expires = utc_storage(_NOW + timedelta(hours=1))
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (str(ids.household), b"household", "Asia/Singapore", now),
        )
        for subject_id, profile_class, guardian_id, guardian_generation in (
            (ids.guardian, "owner", None, 0),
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
                "disclosure-v1",
                "receipt-key-v1",
                b"r" * 32,
                now,
                expires,
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO admin_sessions "
            "(id,household_id,subject_id,auth_grant_id,owner_generation,profile_version,"
            "session_version,access_mode,authenticated_at,idle_expires_at,"
            "absolute_expires_at,revoked_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(ids.admin_session),
                str(ids.household),
                str(ids.guardian),
                None,
                1,
                1,
                1,
                "loopback",
                now,
                expires,
                expires,
                None,
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO action_proposals "
            "(id,household_id,subject_id,subject_authority_generation,session_id,turn_id,origin,"
            "schema_version,action_name,resource_type,resource_id,resource_scope,draft_ciphertext,"
            "draft_nonce,wrapped_dek,root_key_id,parameter_commitment_key_id,"
            "parameter_commitment_hmac,draft_commitment_key_id,draft_commitment_hmac,"
            "provenance_receipt_id,provenance_commitment_key_id,provenance_commitment_hmac,"
            "uncertainty_micros,idempotency_key,policy_version,required_assurance,status,"
            "execution_receipt_id,created_at,expires_at,admin_session_id) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(ids.action_proposal),
                str(ids.household),
                str(ids.guardian),
                1,
                str(ids.admin_session),
                str(uuid4()),
                "admin",
                "1.0",
                "memory.approve",
                "memory",
                str(ids.memory_proposal),
                f"memory:{ids.memory_proposal}",
                b"draft",
                b"nonce",
                b"wrapped",
                "root-key-v1",
                "parameter-key-v1",
                b"p" * 32,
                "draft-key-v1",
                b"d" * 32,
                str(uuid4()),
                "provenance-key-v1",
                b"v" * 32,
                0,
                str(uuid4()),
                "phase1-v1",
                "passkey_verified",
                "pending",
                None,
                now,
                expires,
                str(ids.admin_session),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO authentication_challenges "
            "(id,household_id,subject_id,credential_id,binding_json,binding_hmac_key_id,"
            "binding_hmac,requested_assurance,factor,state,issued_at,expires_at,verified_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(ids.challenge),
                str(ids.household),
                str(ids.guardian),
                None,
                b"{}",
                "binding-key-v1",
                b"b" * 32,
                "passkey_verified",
                "passkey",
                "verified",
                now,
                expires,
                now,
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO authentication_grants "
            "(id,challenge_id,household_id,subject_id,binding_json,binding_hmac_key_id,"
            "binding_hmac,assurance,assurance_source,subject_authority_generation,"
            "issued_at,expires_at,consumed_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(ids.grant),
                str(ids.challenge),
                str(ids.household),
                str(ids.guardian),
                b"{}",
                "binding-key-v1",
                b"b" * 32,
                "passkey_verified",
                "passkey",
                1,
                now,
                expires,
                now,
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO memory_proposals "
            "(proposal_id,proposal_version,status,operation,household_id,subject_id,session_id,"
            "turn_id,actor_subject_id,idempotency_key,target_memory_id,expected_memory_version,"
            "kind,audience,sensitivity,content_json,confidence_micros,reason,"
            "claim_commitment_json,source_receipt_ids_json,expires_at,created_at,decided_at,"
            "decided_by_subject_id,decision_grant_id) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(ids.memory_proposal),
                1,
                "approved",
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
                '{"category":"food","key":"breakfast","kind":"preference",'
                '"strength_micros":900000,"value":"idli"}',
                900_000,
                "asked",
                _commitment(1),
                json.dumps([str(value) for value in ids.source_receipts], separators=(",", ":")),
                expires,
                now,
                now,
                str(ids.guardian),
                str(ids.grant),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO memory_proposal_child_authorities "
            "(proposal_id,proposal_version,household_id,subject_id,child_profile_class,"
            "subject_authority_generation,guardian_id,guardian_generation,"
            "child_consent_receipt_id,operation,audience,target_memory_id,"
            "target_memory_version,captured_at,commitment_json) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(ids.memory_proposal),
                1,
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
                now,
                _commitment(2),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO memory_records "
            "(memory_id,household_id,subject_id,version,kind,audience,sensitivity,content_json,"
            "approved_proposal_id,source_receipt_ids_json,valid_until,created_at,updated_at,"
            "deleted_at,deleted_by_subject_id,deleted_proposal_id) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(ids.memory),
                str(ids.household),
                str(ids.child),
                1,
                "preference",
                "guardian_child",
                "personal",
                '{"category":"food","key":"breakfast","kind":"preference",'
                '"strength_micros":900000,"value":"idli"}',
                str(ids.memory_proposal),
                json.dumps([str(value) for value in ids.source_receipts], separators=(",", ":")),
                None,
                now,
                now,
                None,
                None,
                None,
            ),
        )
    return ids


def _authority_values(ids: _Ids, *, memory_version: int = 1) -> dict[str, object]:
    return {
        "memory_id": str(ids.memory),
        "memory_version": memory_version,
        "household_id": str(ids.household),
        "subject_id": str(ids.child),
        "child_profile_class": "k2",
        "subject_authority_generation": 1,
        "guardian_id": str(ids.guardian),
        "guardian_generation": 1,
        "child_consent_receipt_id": str(ids.consent),
        "kind": "preference",
        "audience": "guardian_child",
        "sensitivity": "personal",
        "proposal_id": str(ids.memory_proposal),
        "proposal_version": 1,
        "proposal_authority_commitment_json": _commitment(2),
        "action_proposal_id": str(ids.action_proposal),
        "approval_grant_id": str(ids.grant),
        "child_safe_audience_approval_grant_id": None,
        "decision_kind": "approve",
        "decision_policy_version": "phase1-v1",
        "approved_at": utc_storage(_NOW),
        "valid_until": None,
        "source_receipt_ids_json": json.dumps(
            [str(value) for value in ids.source_receipts], separators=(",", ":")
        ),
        "final_claim_commitment_json": _commitment(3),
        "commitment_json": _commitment(4),
    }


def _insert_authority(engine: Engine, values: dict[str, object]) -> None:
    placeholders = ",".join("?" for _ in _COLUMNS)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            f"INSERT INTO memory_record_child_authorities ({','.join(_COLUMNS)}) "
            f"VALUES ({placeholders})",
            tuple(values[column] for column in _COLUMNS),
        )


def test_0020_upgrade_preserves_prior_memory_rows_and_adds_exact_empty_schema(
    tmp_path: Path,
) -> None:
    path, engine = _private_database(tmp_path, "0019_child_memory_proposal_auth")
    _seed_dependencies(engine)
    with engine.connect() as connection:
        before = {
            table: connection.exec_driver_sql(f"SELECT * FROM {table}").mappings().all()
            for table in (
                "memory_records",
                "memory_proposals",
                "memory_proposal_child_authorities",
            )
        }
    engine.dispose()

    command.upgrade(_config(path), "0020_child_memory_record_auth")

    migrated = create_sqlcipher_engine(path, _KEY)
    try:
        with migrated.connect() as connection:
            for table, rows in before.items():
                assert connection.exec_driver_sql(f"SELECT * FROM {table}").mappings().all() == rows
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM memory_record_child_authorities"
                ).scalar_one()
                == 0
            )
            pk = {
                row[1]: row[5]
                for row in connection.exec_driver_sql(
                    "PRAGMA table_info(memory_record_child_authorities)"
                )
                if row[5]
            }
            assert pk == {"memory_id": 1, "memory_version": 2}
            foreign_keys = {
                (row[2], row[3], row[4], row[5], row[6])
                for row in connection.exec_driver_sql(
                    "PRAGMA foreign_key_list(memory_record_child_authorities)"
                )
            }
            assert (
                "memory_records",
                "memory_id",
                "memory_id",
                "NO ACTION",
                "NO ACTION",
            ) in foreign_keys
            assert not any(
                parent == "memory_records" and child == "memory_version"
                for parent, child, _target, _update, _delete in foreign_keys
            )
            assert {
                ("memory_proposal_child_authorities", "proposal_id", "proposal_id"),
                (
                    "memory_proposal_child_authorities",
                    "proposal_version",
                    "proposal_version",
                ),
                ("action_proposals", "action_proposal_id", "id"),
                ("authentication_grants", "approval_grant_id", "id"),
            } <= {(parent, child, target) for parent, child, target, _u, _d in foreign_keys}
            triggers = {
                row[0]
                for row in connection.exec_driver_sql(
                    "SELECT name FROM sqlite_master WHERE type='trigger' "
                    "AND tbl_name='memory_record_child_authorities'"
                )
            }
            assert triggers == {"memory_record_child_authorities_no_update"}
    finally:
        migrated.dispose()


def test_0020_keeps_version_history_immutable_without_prohibiting_delete(tmp_path: Path) -> None:
    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
    ids = _seed_dependencies(engine)
    first = _authority_values(ids)
    _insert_authority(engine, first)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE memory_records SET version=2,updated_at=? WHERE memory_id=?",
            (utc_storage(_NOW + timedelta(seconds=1)), str(ids.memory)),
        )
    _insert_authority(engine, _authority_values(ids, memory_version=2))

    with engine.begin() as connection:
        assert [
            tuple(row)
            for row in connection.exec_driver_sql(
                "SELECT memory_version FROM memory_record_child_authorities "
                "WHERE memory_id=? ORDER BY memory_version",
                (str(ids.memory),),
            )
        ] == [(1,), (2,)]
        assert (
            connection.exec_driver_sql(
                "PRAGMA foreign_key_check(memory_record_child_authorities)"
            ).first()
            is None
        )
        with pytest.raises(IntegrityError, match="authority is immutable"):
            connection.exec_driver_sql(
                "UPDATE memory_record_child_authorities SET decision_policy_version=? "
                "WHERE memory_id=? AND memory_version=1",
                ("phase1-v2", str(ids.memory)),
            )
        connection.exec_driver_sql(
            "DELETE FROM memory_record_child_authorities WHERE memory_id=? AND memory_version=1",
            (str(ids.memory),),
        )
        assert [
            tuple(row)
            for row in connection.exec_driver_sql(
                "SELECT memory_version FROM memory_record_child_authorities"
            )
        ] == [(2,)]
    engine.dispose()


def _set(field: str, value: object) -> Callable[[dict[str, object]], None]:
    def mutate(values: dict[str, object]) -> None:
        values[field] = value

    return mutate


def _duplicate_sources(values: dict[str, object]) -> None:
    source = json.loads(str(values["source_receipt_ids_json"]))[0]
    values["source_receipt_ids_json"] = json.dumps([source, source], separators=(",", ":"))


def _commitment_with_noncanonical_pad_bits(commitment_json: object) -> str:
    commitment = json.loads(str(commitment_json))
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
    value = commitment["value_b64"]
    final_sextet = alphabet.index(value[-2])
    assert final_sextet % 4 == 0
    commitment["value_b64"] = value[:-2] + alphabet[final_sextet + 1] + "="
    return json.dumps(commitment, sort_keys=True, separators=(",", ":"))


@pytest.mark.parametrize(
    "field",
    (
        "proposal_authority_commitment_json",
        "final_claim_commitment_json",
        "commitment_json",
    ),
)
def test_0020_rejects_noncanonical_base64_pad_bits_in_every_commitment(
    tmp_path: Path,
    field: str,
) -> None:
    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
    ids = _seed_dependencies(engine)
    values = _authority_values(ids)
    values[field] = _commitment_with_noncanonical_pad_bits(values[field])

    with pytest.raises(IntegrityError, match="CHECK constraint failed"):
        _insert_authority(engine, values)
    engine.dispose()


def test_0020_rejects_json_escaped_uuid_spelling_in_source_receipts(tmp_path: Path) -> None:
    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
    ids = _seed_dependencies(engine)
    values = _authority_values(ids)
    source = str(ids.source_receipts[0])
    escaped_source = f"\\u{ord(source[0]):04x}{source[1:]}"
    values["source_receipt_ids_json"] = f'["{escaped_source}"]'

    with pytest.raises(IntegrityError, match="CHECK constraint failed"):
        _insert_authority(engine, values)
    engine.dispose()


@pytest.mark.parametrize("field", ("approved_at", "valid_until"))
@pytest.mark.parametrize(
    "invalid_value",
    (
        "0000-09-20T09:00:00.000000Z",
        "2026-00-20T09:00:00.000000Z",
        "2026-13-20T09:00:00.000000Z",
        "2026-09-00T09:00:00.000000Z",
        "2026-09-31T09:00:00.000000Z",
        "2026-02-29T09:00:00.000000Z",
        "2026-09-20T24:00:00.000000Z",
        "2026-09-20T09:60:00.000000Z",
        "2026-09-20T09:00:60.000000Z",
    ),
)
def test_0020_rejects_invalid_calendar_and_clock_domains(
    tmp_path: Path,
    field: str,
    invalid_value: str,
) -> None:
    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
    ids = _seed_dependencies(engine)
    values = _authority_values(ids)
    values[field] = invalid_value

    with pytest.raises(IntegrityError, match="CHECK constraint failed"):
        _insert_authority(engine, values)
    engine.dispose()


@pytest.mark.parametrize("field", ("approved_at", "valid_until"))
@pytest.mark.parametrize(
    "valid_value",
    (
        "0001-01-01T00:00:00.000001Z",
        "2000-02-29T12:34:56.123456Z",
        "9999-12-31T23:59:59.999999Z",
    ),
)
def test_0020_preserves_canonical_calendar_extremes_and_leap_day(
    tmp_path: Path,
    field: str,
    valid_value: str,
) -> None:
    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
    ids = _seed_dependencies(engine)
    values = _authority_values(ids)
    values[field] = valid_value

    _insert_authority(engine, values)

    with engine.connect() as connection:
        stored = connection.exec_driver_sql(
            f"SELECT {field} FROM memory_record_child_authorities"
        ).scalar_one()
    assert stored == valid_value
    engine.dispose()


@pytest.mark.parametrize(
    "valid_until",
    (
        None,
        "2026-09-19T09:00:00.654321Z",
        "2026-09-21T09:00:00.123456Z",
    ),
)
def test_0020_preserves_null_past_and_future_validity(
    tmp_path: Path,
    valid_until: str | None,
) -> None:
    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
    ids = _seed_dependencies(engine)
    values = _authority_values(ids)
    values["valid_until"] = valid_until

    _insert_authority(engine, values)

    with engine.connect() as connection:
        stored = connection.exec_driver_sql(
            "SELECT valid_until FROM memory_record_child_authorities"
        ).scalar_one()
    assert stored == valid_until
    engine.dispose()


@pytest.mark.parametrize(
    "mutate",
    (
        _set("memory_version", 0),
        _set("guardian_generation", 0),
        _set("child_profile_class", "adult"),
        _set("kind", "working"),
        _set("audience", "subject_private"),
        _set("sensitivity", "secret"),
        _set("decision_kind", "reject"),
        _set("approved_at", "2026-09-20T09:00:00+00:00"),
        _set("valid_until", "2026-09-21T09:00:00+00:00"),
        _set("proposal_authority_commitment_json", " " + _commitment(2)),
        _set(
            "final_claim_commitment_json",
            '{"algorithm":"SHA-256","key_id":"record-authority-key-3",'
            '"value_b64":"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="}',
        ),
        _set("commitment_json", _commitment(4).replace("record-authority-key-4", "bad key")),
        _set("source_receipt_ids_json", '[ "00000000-0000-0000-0000-000000000001" ]'),
        _set("source_receipt_ids_json", "[1]"),
        _set("approval_grant_id", "AAAAAAAA-AAAA-AAAA-AAAA-AAAAAAAAAAAA"),
        _duplicate_sources,
    ),
)
def test_0020_rejects_noncanonical_or_out_of_domain_authority_rows(
    tmp_path: Path,
    mutate: Callable[[dict[str, object]], None],
) -> None:
    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
    ids = _seed_dependencies(engine)
    values = _authority_values(ids)
    mutate(values)

    with pytest.raises(IntegrityError, match="CHECK constraint failed"):
        _insert_authority(engine, values)
    engine.dispose()


@pytest.mark.parametrize(
    "field",
    (
        "memory_id",
        "child_consent_receipt_id",
        "action_proposal_id",
        "approval_grant_id",
    ),
)
def test_0020_exact_references_reject_missing_canonical_parents(
    tmp_path: Path,
    field: str,
) -> None:
    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
    ids = _seed_dependencies(engine)
    values = _authority_values(ids)
    values[field] = str(uuid4())

    with pytest.raises(IntegrityError, match="FOREIGN KEY constraint failed"):
        _insert_authority(engine, values)
    engine.dispose()


def test_0020_exact_proposal_capture_rejects_missing_version(tmp_path: Path) -> None:
    _path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
    ids = _seed_dependencies(engine)
    values = _authority_values(ids)
    values["proposal_version"] = 2

    with pytest.raises(IntegrityError, match="FOREIGN KEY constraint failed"):
        _insert_authority(engine, values)
    engine.dispose()


def test_0020_empty_downgrade_is_allowed(tmp_path: Path) -> None:
    path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
    engine.dispose()

    command.downgrade(_config(path), "0019_child_memory_proposal_auth")

    downgraded = create_sqlcipher_engine(path, _KEY)
    try:
        with downgraded.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM sqlite_master WHERE type='table' "
                    "AND name='memory_record_child_authorities'"
                ).scalar_one()
                == 0
            )
    finally:
        downgraded.dispose()


def test_0020_populated_downgrade_refuses_evidence_loss(tmp_path: Path) -> None:
    path, engine = _private_database(tmp_path, "0020_child_memory_record_auth")
    ids = _seed_dependencies(engine)
    _insert_authority(engine, _authority_values(ids))
    engine.dispose()

    with pytest.raises(RuntimeError, match="refusing to erase child memory record authority"):
        command.downgrade(_config(path), "0019_child_memory_proposal_auth")

    preserved = create_sqlcipher_engine(path, _KEY)
    try:
        with preserved.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM memory_record_child_authorities"
                ).scalar_one()
                == 1
            )
            assert (
                connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
                == "0020_child_memory_record_auth"
            )
    finally:
        preserved.dispose()
