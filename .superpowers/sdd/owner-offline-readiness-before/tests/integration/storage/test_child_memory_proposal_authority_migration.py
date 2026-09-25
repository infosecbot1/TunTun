from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from tuntun_contracts.base import Commitment
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.services.storage_time import utc_storage

_KEY = bytes(range(32))
_NOW = datetime(2026, 9, 20, 5, 0, tzinfo=UTC)


def _config(path: Path) -> Config:
    config = Config("apps/core/alembic.ini")
    config.attributes["sqlcipher_path"] = path
    config.attributes["sqlcipher_key"] = _KEY
    return config


def _private_database(tmp_path: Path, revision: str) -> tuple[Path, object]:
    private = tmp_path / "private"
    private.mkdir(mode=0o700)
    path = private / "migration.db"
    command.upgrade(_config(path), revision)
    return path, create_sqlcipher_engine(path, _KEY)


def _seed_profiles(engine: object) -> tuple[object, object, object]:
    household_id, guardian_id, child_id = uuid4(), uuid4(), uuid4()
    with engine.begin() as connection:  # type: ignore[attr-defined]
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (str(household_id), b"household", "Asia/Singapore", utc_storage(_NOW)),
        )
        for subject_id, profile_class, parent, generation in (
            (guardian_id, "adult", None, 0),
            (child_id, "k2", guardian_id, 1),
        ):
            connection.exec_driver_sql(
                "INSERT INTO subjects "
                "(id,household_id,guardian_id,guardian_generation,profile_class,"
                "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
                "active,authority_generation,version,next_reenrollment_reminder_at,"
                "created_at,updated_at,revoked_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(subject_id),
                    str(household_id),
                    None if parent is None else str(parent),
                    generation,
                    profile_class,
                    b"p" * 28,
                    None,
                    b"[]",
                    1,
                    1,
                    1,
                    None,
                    utc_storage(_NOW),
                    utc_storage(_NOW),
                    None,
                ),
            )
    return household_id, guardian_id, child_id


def test_0019_upgrade_preserves_adult_and_legacy_child_data_without_inventing_authority(
    tmp_path: Path,
) -> None:
    path, engine = _private_database(tmp_path, "0018_owner_backup_page_index")
    household_id, guardian_id, child_id = _seed_profiles(engine)
    with engine.begin() as connection:  # type: ignore[attr-defined]
        # Legacy fixture SQL only: these records do not represent public child approval.
        for subject_id, audience, value in (
            (guardian_id, "subject_private", "detailed"),
            (child_id, "guardian_child", "brief"),
        ):
            memory_id = uuid4()
            content = (
                '{"kind":"preference","category":"voice","key":"detail",'
                f'"value":"{value}","strength_micros":900000}}'
            )
            receipt_ids = f'["{uuid4()}"]'
            connection.exec_driver_sql(
                "INSERT INTO memory_records "
                "(memory_id,household_id,subject_id,version,kind,audience,sensitivity,content_json,"
                "approved_proposal_id,source_receipt_ids_json,valid_until,created_at,updated_at,"
                "deleted_at,deleted_by_subject_id,deleted_proposal_id) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    str(memory_id),
                    str(household_id),
                    str(subject_id),
                    2,
                    "preference",
                    audience,
                    "personal",
                    content,
                    str(uuid4()),
                    receipt_ids,
                    utc_storage(_NOW + timedelta(days=1)),
                    utc_storage(_NOW - timedelta(days=1)),
                    utc_storage(_NOW),
                    None,
                    None,
                    None,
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
                    str(uuid4()),
                    1,
                    "pending",
                    "replace",
                    str(household_id),
                    str(subject_id),
                    str(uuid4()),
                    str(uuid4()),
                    str(subject_id),
                    str(uuid4()),
                    str(memory_id),
                    2,
                    "preference",
                    audience,
                    "personal",
                    content,
                    900_000,
                    "asked",
                    Commitment(
                        algorithm="HMAC-SHA-256",
                        key_id="claim-key-v1",
                        value_b64="A" * 43 + "=",
                    ).model_dump_json(),
                    receipt_ids,
                    utc_storage(_NOW + timedelta(minutes=15)),
                    utc_storage(_NOW),
                    None,
                    None,
                    None,
                ),
            )
        records_before = (
            connection.exec_driver_sql("SELECT * FROM memory_records ORDER BY memory_id")
            .mappings()
            .all()
        )
        proposals_before = (
            connection.exec_driver_sql("SELECT * FROM memory_proposals ORDER BY proposal_id")
            .mappings()
            .all()
        )
        for rows in (records_before, proposals_before):
            assert len(rows) == 2
            assert {row["subject_id"] for row in rows} == {str(guardian_id), str(child_id)}
    engine.dispose()  # type: ignore[attr-defined]

    command.upgrade(_config(path), "0019_child_memory_proposal_auth")

    migrated = create_sqlcipher_engine(path, _KEY)
    try:
        with migrated.connect() as connection:
            assert (
                connection.exec_driver_sql("SELECT * FROM memory_records ORDER BY memory_id")
                .mappings()
                .all()
                == records_before
            )
            assert (
                connection.exec_driver_sql("SELECT * FROM memory_proposals ORDER BY proposal_id")
                .mappings()
                .all()
                == proposals_before
            )
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM memory_proposal_child_authorities"
                ).scalar_one()
                == 0
            )
    finally:
        migrated.dispose()


def test_0019_empty_downgrade_is_allowed(tmp_path: Path) -> None:
    path, engine = _private_database(tmp_path, "0019_child_memory_proposal_auth")
    engine.dispose()  # type: ignore[attr-defined]

    command.downgrade(_config(path), "0018_owner_backup_page_index")

    downgraded = create_sqlcipher_engine(path, _KEY)
    try:
        with downgraded.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM sqlite_master "
                    "WHERE type='table' AND name='memory_proposal_child_authorities'"
                ).scalar_one()
                == 0
            )
    finally:
        downgraded.dispose()


def test_0019_populated_downgrade_refuses_evidence_loss(tmp_path: Path) -> None:
    path, engine = _private_database(tmp_path, "0019_child_memory_proposal_auth")
    household_id, guardian_id, child_id = _seed_profiles(engine)
    proposal_id, consent_id = uuid4(), uuid4()
    with engine.begin() as connection:  # type: ignore[attr-defined]
        connection.exec_driver_sql(
            "INSERT INTO consent_receipts "
            "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
            "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
            "created_at,expires_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(consent_id),
                str(household_id),
                str(child_id),
                str(guardian_id),
                str(guardian_id),
                1,
                "child_durable_memory_v1",
                1,
                "phase1-v1",
                "phase1-disclosure-v1",
                "receipt-key-v1",
                b"r" * 32,
                utc_storage(_NOW),
                utc_storage(_NOW + timedelta(days=1)),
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
                str(proposal_id),
                1,
                "pending",
                "create",
                str(household_id),
                str(child_id),
                str(uuid4()),
                str(uuid4()),
                str(child_id),
                str(uuid4()),
                None,
                None,
                "preference",
                "guardian_child",
                "personal",
                '{"kind":"preference","category":"voice","key":"detail",'
                '"value":"brief","strength_micros":900000}',
                900_000,
                "asked",
                Commitment(
                    algorithm="HMAC-SHA-256",
                    key_id="claim-key-v1",
                    value_b64="A" * 43 + "=",
                ).model_dump_json(),
                f'["{uuid4()}"]',
                utc_storage(_NOW + timedelta(minutes=15)),
                utc_storage(_NOW),
                None,
                None,
                None,
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO memory_proposal_child_authorities VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(proposal_id),
                1,
                str(household_id),
                str(child_id),
                "k2",
                1,
                str(guardian_id),
                1,
                str(consent_id),
                "create",
                "guardian_child",
                None,
                None,
                utc_storage(_NOW),
                Commitment(
                    algorithm="HMAC-SHA-256",
                    key_id="authority-key-v1",
                    value_b64="A" * 43 + "=",
                ).model_dump_json(),
            ),
        )
    engine.dispose()  # type: ignore[attr-defined]

    with pytest.raises(RuntimeError, match="refusing to erase"):
        command.downgrade(_config(path), "0018_owner_backup_page_index")

    preserved = create_sqlcipher_engine(path, _KEY)
    try:
        with preserved.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT count(*) FROM memory_proposal_child_authorities"
                ).scalar_one()
                == 1
            )
    finally:
        preserved.dispose()
