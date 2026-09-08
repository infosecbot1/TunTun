from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any, cast
from uuid import UUID

import pytest
import sqlalchemy as sa
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.owner_auth_repositories import (
    SqlWebAuthnChallengeRepository,
    SqlWebAuthnCredentialRepository,
    owner_auth_repository_facades,
)
from tuntun_core.services.auth.persistence import (
    WebAuthnChallengeRecord,
    WebAuthnCredentialRecord,
)
from tuntun_core.services.storage_time import utc_storage

pytestmark = pytest.mark.asyncio

_NOW = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
_LATER = _NOW + timedelta(minutes=2)
_CHALLENGE_BYTES = bytes(range(32))
_CREDENTIAL_ID_BYTES = bytes(range(1, 33))
_PUBLIC_KEY_COSE_BYTES = bytes(range(33, 97))
_USER_HANDLE_BYTES = bytes(range(97, 129))


def _uuid(value: int) -> UUID:
    return UUID(f"00000000-0000-4000-8000-{value:012d}")


def _seed_owner(engine: sa.Engine) -> tuple[UUID, UUID]:
    household_id = _uuid(9001)
    subject_id = _uuid(9002)
    now_text = utc_storage(_NOW)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO households (id,display_label_ciphertext,timezone,created_at) "
            "VALUES (?,?,?,?)",
            (str(household_id), b"webauthn-household", "Asia/Singapore", now_text),
        )
        connection.exec_driver_sql(
            "INSERT INTO subjects "
            "(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES (?,?,NULL,0,'owner',?,NULL,?,1,1,1,NULL,?,?,NULL)",
            (
                str(subject_id),
                str(household_id),
                b"webauthn-owner",
                b"[]",
                now_text,
                now_text,
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority "
            "(household_id,subject_id,owner_generation,changed_at) VALUES (?,?,1,?)",
            (str(household_id), str(subject_id), now_text),
        )
    return household_id, subject_id


def _challenge(household_id: UUID, subject_id: UUID) -> WebAuthnChallengeRecord:
    del subject_id
    return WebAuthnChallengeRecord(
        id=_uuid(9101),
        purpose="login",
        challenge_bytes=_CHALLENGE_BYTES,
        challenge_sha256=hashlib.sha256(_CHALLENGE_BYTES).digest(),
        public_key_options_json=b'{"challenge":"red"}',
        binding_json=None,
        binding_hmac_key_id=None,
        binding_hmac=None,
        snapshot_hmac_key_id="test-snapshot-v1",
        snapshot_hmac=b"s" * 32,
        household_id=household_id,
        subject_id=None,
        credential_id=None,
        prepared_mutation_id=None,
        auth_grant_id=None,
        admin_session_id=None,
        idempotency_key=None,
        access_mode="loopback",
        rp_id="localhost",
        origin="http://localhost:8787",
        capability="owner_admin",
        owner_generation=1,
        profile_version=1,
        session_version=None,
        issued_at=_NOW,
        expires_at=_LATER,
        consumed_at=None,
    )


def _credential(household_id: UUID, subject_id: UUID) -> WebAuthnCredentialRecord:
    return WebAuthnCredentialRecord(
        id=_uuid(9201),
        household_id=household_id,
        subject_id=subject_id,
        capability="owner_admin",
        credential_id_bytes=_CREDENTIAL_ID_BYTES,
        credential_id_sha256=hashlib.sha256(_CREDENTIAL_ID_BYTES).digest(),
        public_key_cose=_PUBLIC_KEY_COSE_BYTES,
        user_handle=_USER_HANDLE_BYTES,
        sign_count=0,
        transports=("internal", "hybrid"),
        rp_id="localhost",
        origin="http://localhost:8787",
        owner_generation=1,
        profile_version=1,
        credential_version=1,
        aaguid="00000000-0000-0000-0000-000000000000",
        attestation_format="none",
        device_type="single_device",
        backed_up=False,
        created_at=_NOW,
        last_used_at=None,
        revoked_at=None,
    )


async def test_webauthn_challenge_schema_requires_signed_start_snapshot(
    migrated_database: Any,
) -> None:
    with migrated_database.engine.connect() as connection:
        inspector = sa.inspect(connection)
        columns = {
            str(column["name"]): column for column in inspector.get_columns("webauthn_challenges")
        }
        checks = {
            str(check["name"]): str(check["sqltext"])
            for check in inspector.get_check_constraints("webauthn_challenges")
        }
        unique_constraints = {
            str(constraint["name"])
            for constraint in inspector.get_unique_constraints("webauthn_challenges")
        }

    assert {
        "challenge_bytes",
        "binding_json",
        "binding_hmac_key_id",
        "binding_hmac",
        "snapshot_hmac_key_id",
        "snapshot_hmac",
    } <= columns.keys()
    for required in (
        "challenge_bytes",
        "snapshot_hmac_key_id",
        "snapshot_hmac",
    ):
        assert columns[required]["nullable"] is False
    action_snapshot_check = checks["ck_webauthn_challenge_action_snapshot"].replace(" ", "")
    assert "purpose='login'" in action_snapshot_check
    assert "purposeIN('registration','step_up','restore')" in action_snapshot_check
    assert "credential_id IS NOT NULL" in checks["ck_webauthn_challenge_purpose_binding"]
    assert "uq_webauthn_challenge_credential_reservation" in unique_constraints


async def test_webauthn_challenges_are_bounded_and_consumed_once(
    migrated_database: Any,
) -> None:
    household_id, subject_id = _seed_owner(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    try:
        async with factory() as uow:
            dynamic_uow = cast(Any, uow)
            repository = cast(SqlWebAuthnChallengeRepository, dynamic_uow.webauthn_challenges)
            await repository.insert_in_uow(_challenge(household_id, subject_id))
            consumed = await repository.consume_by_challenge_hash_in_uow(
                "login",
                hashlib.sha256(_CHALLENGE_BYTES).digest(),
                now=_NOW + timedelta(seconds=1),
            )
            with pytest.raises(PermissionError, match="webauthn_challenge_consumed"):
                await repository.consume_by_challenge_hash_in_uow(
                    "login",
                    hashlib.sha256(_CHALLENGE_BYTES).digest(),
                    now=_NOW + timedelta(seconds=2),
                )
            await uow.commit()

        assert consumed.id == _uuid(9101)
        assert consumed.consumed_at == _NOW + timedelta(seconds=1)
    finally:
        await factory.aclose()


async def test_webauthn_credentials_are_listed_counted_countered_and_revoked(
    migrated_database: Any,
) -> None:
    household_id, subject_id = _seed_owner(migrated_database.engine)
    factory = AsyncUnitOfWorkFactory(
        migrated_database.engine,
        owner_auth_repository_facades(),
    )
    try:
        async with factory() as uow:
            dynamic_uow = cast(Any, uow)
            repository = cast(
                SqlWebAuthnCredentialRepository,
                dynamic_uow.webauthn_credentials,
            )
            await repository.insert_in_uow(_credential(household_id, subject_id))
            found = await repository.find_active_by_credential_id_hash_in_uow(
                hashlib.sha256(_CREDENTIAL_ID_BYTES).digest(),
                now=_NOW + timedelta(seconds=1),
            )
            listed = await repository.list_active_for_subject_in_uow(
                household_id,
                subject_id,
                now=_NOW + timedelta(seconds=1),
            )
            count = await repository.active_count_for_subject_in_uow(
                household_id,
                subject_id,
                now=_NOW + timedelta(seconds=1),
            )
            updated = await repository.update_sign_count_in_uow(
                found.id,
                current_sign_count=0,
                new_sign_count=2,
                now=_NOW + timedelta(seconds=2),
            )
            with pytest.raises(PermissionError, match="webauthn_sign_count_conflict"):
                await repository.update_sign_count_in_uow(
                    found.id,
                    current_sign_count=0,
                    new_sign_count=3,
                    now=_NOW + timedelta(seconds=3),
                )
            await repository.revoke_in_uow(
                found.id,
                household_id,
                revoked_at=_NOW + timedelta(seconds=4),
            )
            with pytest.raises(PermissionError, match="webauthn_credential_not_active"):
                await repository.find_active_by_credential_id_hash_in_uow(
                    hashlib.sha256(_CREDENTIAL_ID_BYTES).digest(),
                    now=_NOW + timedelta(seconds=5),
                )
            await uow.commit()

        assert found.credential_id_bytes == _CREDENTIAL_ID_BYTES
        assert [item.id for item in listed] == [_uuid(9201)]
        assert count == 1
        assert updated.sign_count == 2
        assert updated.last_used_at == _NOW + timedelta(seconds=2)
    finally:
        await factory.aclose()
