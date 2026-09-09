from __future__ import annotations

from typing import Protocol
from uuid import UUID

import pytest
from sqlalchemy import Engine
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.bootstrap.installed_live_cloud import InstalledGuestLiveContextResolver

HOUSEHOLD_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
OWNER_ID = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
DEVICE_ID = UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")
REVOKED_DEVICE_ID = UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")
OTHER_DEVICE_ID = UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee")
CONTEXT_ID = UUID("ffffffff-ffff-4fff-8fff-ffffffffffff")
NOW = "2026-09-09T12:00:00.000000Z"


class _EngineFixture(Protocol):
    engine: Engine


def _seed_installed_scope(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,'Asia/Singapore',?)",
            (str(HOUSEHOLD_ID), b"household", NOW),
        )
        connection.exec_driver_sql(
            "INSERT INTO subjects("
            "id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
            "active,authority_generation,version,next_reenrollment_reminder_at,"
            "created_at,updated_at,revoked_at) "
            "VALUES(?,?,NULL,0,'owner',?,NULL,?,1,1,1,NULL,?,?,NULL)",
            (str(OWNER_ID), str(HOUSEHOLD_ID), b"owner", b"[]", NOW, NOW),
        )
        connection.exec_driver_sql(
            "INSERT INTO current_owner_authority("
            "household_id,subject_id,owner_generation,changed_at) VALUES(?,?,7,?)",
            (str(HOUSEHOLD_ID), str(OWNER_ID), NOW),
        )
        for device_id, kind, revoked_at in (
            (DEVICE_ID, "reachy", None),
            (REVOKED_DEVICE_ID, "reachy", NOW),
            (OTHER_DEVICE_ID, "camera", None),
        ):
            connection.exec_driver_sql(
                "INSERT INTO devices("
                "id,household_id,kind,certificate_fingerprint,signing_public_key,"
                "signing_key_id,last_sequence,paired_at,revoked_at) "
                "VALUES(?,?,?,?,?,?,0,?,?)",
                (
                    str(device_id),
                    str(HOUSEHOLD_ID),
                    kind,
                    f"fixture-{device_id}",
                    b"public-key",
                    "signing-v1",
                    NOW,
                    revoked_at,
                ),
            )


@pytest.mark.asyncio
async def test_resolver_uses_migrated_database_authority_without_writing(
    migrated_sqlcipher_engine: _EngineFixture,
) -> None:
    _seed_installed_scope(migrated_sqlcipher_engine.engine)
    factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    resolver = InstalledGuestLiveContextResolver(
        factory,
        context_id_factory=lambda: CONTEXT_ID,
    )
    try:
        context = await resolver.resolve()
    finally:
        await factory.aclose()

    assert context.household_id == HOUSEHOLD_ID
    assert context.device_id == DEVICE_ID
    assert context.context_session_id == CONTEXT_ID
    assert context.owner_generation == 7
    with migrated_sqlcipher_engine.engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT count(*) FROM sessions").scalar_one() == 0
