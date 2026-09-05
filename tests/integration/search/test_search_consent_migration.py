from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import pytest
import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from tuntun_core.services.storage_time import utc_storage


def _checks(sync_connection, table: str) -> tuple[str, ...]:
    return tuple(
        item["sqltext"] for item in sa.inspect(sync_connection).get_check_constraints(table)
    )


@pytest.mark.asyncio
async def test_migration_admits_subject_search_but_guest_tables_reject_it(
    migrated_sqlcipher_engine,
) -> None:
    now = datetime(2026, 8, 27, 12, 0, tzinfo=UTC)
    with migrated_sqlcipher_engine.engine.begin() as connection:
        checks = {
            table: _checks(connection, table)
            for table in (
                "consent_receipts",
                "guest_disclosure_challenges",
                "guest_session_consent_receipts",
            )
        }
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES (?,?,?,?)",
            (str(UUID(int=1)), b"label", "Asia/Singapore", utc_storage(now)),
        )
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,created_at,"
            "updated_at,revoked_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(UUID(int=2)),
                str(UUID(int=1)),
                None,
                0,
                "adult",
                b"label",
                None,
                b"[]",
                1,
                1,
                1,
                None,
                utc_storage(now),
                utc_storage(now),
                None,
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO consent_receipts "
            "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
            "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
            "created_at,expires_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(UUID(int=3)),
                str(UUID(int=1)),
                str(UUID(int=2)),
                str(UUID(int=2)),
                None,
                None,
                "web_search",
                1,
                "phase1-v1",
                "phase1-disclosure-v1",
                "fixture",
                b"h" * 32,
                utc_storage(now),
                None,
            ),
        )

    with migrated_sqlcipher_engine.engine.begin() as connection, pytest.raises(IntegrityError):
        connection.exec_driver_sql(
            "INSERT INTO guest_disclosure_challenges "
            "(id,household_id,session_id,purpose,disclosure_version,presentation_receipt_id,"
            "state,issued_at,expires_at,consumed_at,commitment_key_id,challenge_hmac) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(UUID(int=4)),
                str(UUID(int=1)),
                str(UUID(int=5)),
                "web_search",
                "phase1-disclosure-v1",
                str(UUID(int=6)),
                "open",
                utc_storage(now),
                utc_storage(now.replace(hour=13)),
                None,
                "fixture",
                b"h" * 32,
            ),
        )

    with migrated_sqlcipher_engine.engine.begin() as connection, pytest.raises(IntegrityError):
        connection.exec_driver_sql(
            "INSERT INTO guest_session_consent_receipts "
            "(id,household_id,session_id,purpose,challenge_id,presentation_receipt_id,"
            "disclosure_version,granted,issued_at,expires_at,revoked_at,commitment_key_id,"
            "receipt_hmac) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                str(UUID(int=7)),
                str(UUID(int=1)),
                str(UUID(int=5)),
                "web_search",
                str(UUID(int=4)),
                str(UUID(int=6)),
                "phase1-disclosure-v1",
                1,
                utc_storage(now),
                utc_storage(now.replace(hour=13)),
                None,
                "fixture",
                b"h" * 32,
            ),
        )

    assert any("'web_search'" in constraint for constraint in checks["consent_receipts"])
    for table in ("guest_disclosure_challenges", "guest_session_consent_receipts"):
        assert "purpose IN ('cloud_stt','cloud_reasoning','cloud_tts')" in checks[table]
        assert all("web_search" not in constraint for constraint in checks[table])
