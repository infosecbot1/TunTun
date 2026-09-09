from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import pytest
from tuntun_core.adapters.sqlcipher.local_guest_disclosure import (
    SqlLocalGuestDisclosurePresentationWriter,
    local_guest_disclosure_event_type,
    local_guest_disclosure_source_device_id,
)
from tuntun_core.bootstrap.container import build_task1_sqlcipher_uow_factory
from tuntun_core.services.identity.consent import ConsentDenied
from tuntun_core.services.identity.runtime import PrivateCommitmentService
from tuntun_core.services.storage_time import utc_storage

from tests.identity_support import AsyncEngineAdapter, task1_test_identity_keys

HOUSEHOLD_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
DEVICE_ID = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
SESSION_ID = UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")
PRESENTATION_IDS = (
    UUID("11111111-1111-4111-8111-111111111111"),
    UUID("22222222-2222-4222-8222-222222222222"),
)
NOW = datetime(2026, 9, 9, 12, tzinfo=UTC)


class _Clock:
    def now(self) -> datetime:
        return NOW

    def monotonic(self) -> float:
        return 1.0


def _ids():
    values = iter(PRESENTATION_IDS)
    return lambda: next(values)


def _seed(engine) -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,?,?)",
            (str(HOUSEHOLD_ID), b"label", "Asia/Singapore", utc_storage(NOW)),
        )
        connection.exec_driver_sql(
            "INSERT INTO devices("
            "id,household_id,kind,certificate_fingerprint,signing_public_key,"
            "signing_key_id,last_sequence,paired_at,revoked_at"
            ") VALUES(?,?,?,?,?,?,0,?,NULL)",
            (
                str(DEVICE_ID),
                str(HOUSEHOLD_ID),
                "reachy",
                "local-disclosure-device",
                b"public-key",
                "reachy-key-v1",
                utc_storage(NOW),
            ),
        )
        connection.exec_driver_sql(
            "INSERT INTO sessions("
            "id,household_id,device_id,state,speaker_subject_id,opened_at,"
            "last_activity_at,closed_at"
            ") VALUES(?,?,?,'active',NULL,?,?,NULL)",
            (
                str(SESSION_ID),
                str(HOUSEHOLD_ID),
                str(DEVICE_ID),
                utc_storage(NOW),
                utc_storage(NOW),
            ),
        )


@pytest.mark.asyncio
async def test_local_presentation_is_durable_bound_and_sequence_ordered(
    migrated_sqlcipher_engine: AsyncEngineAdapter,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    _seed(engine)
    keys = task1_test_identity_keys()
    commitments = PrivateCommitmentService(keys.audit_payload)
    factory = build_task1_sqlcipher_uow_factory(engine, _Clock(), keys)
    writer = SqlLocalGuestDisclosurePresentationWriter(
        factory,
        _Clock(),
        commitments,
        receipt_id_factory=_ids(),
    )

    for purpose, expected_id in zip(
        ("cloud_stt", "cloud_reasoning"),
        PRESENTATION_IDS,
        strict=True,
    ):
        receipt_id = await writer.record_presentation(
            household_id=HOUSEHOLD_ID,
            device_id=DEVICE_ID,
            context_session_id=SESSION_ID,
            purpose=purpose,
            disclosure_version="phase1-disclosure-v1",
        )
        assert receipt_id == expected_id
        async with factory() as uow:
            await uow.event_receipts.require_exact_guest_disclosure(
                receipt_id,
                household_id=HOUSEHOLD_ID,
                session_id=SESSION_ID,
                purpose=purpose,
                disclosure_version="phase1-disclosure-v1",
                now=NOW,
            )
            await uow.rollback()

    with engine.connect() as connection:
        rows = connection.exec_driver_sql(
            "SELECT id,event_type,device_sequence,decision FROM event_receipts "
            "ORDER BY device_sequence"
        ).fetchall()
        reachy_sequence = connection.exec_driver_sql(
            "SELECT last_sequence FROM devices WHERE id=?",
            (str(DEVICE_ID),),
        ).scalar_one()
        local_device = tuple(
            connection.exec_driver_sql(
                "SELECT id,kind,last_sequence,revoked_at FROM devices WHERE id=?",
                (str(local_guest_disclosure_source_device_id(HOUSEHOLD_ID)),),
            ).one()
        )
    assert [tuple(row) for row in rows] == [
        (
            str(PRESENTATION_IDS[0]),
            local_guest_disclosure_event_type(
                "cloud_stt",
                "phase1-disclosure-v1",
            ),
            1,
            "accepted",
        ),
        (
            str(PRESENTATION_IDS[1]),
            local_guest_disclosure_event_type(
                "cloud_reasoning",
                "phase1-disclosure-v1",
            ),
            2,
            "accepted",
        ),
    ]
    assert reachy_sequence == 0
    assert local_device == (
        str(local_guest_disclosure_source_device_id(HOUSEHOLD_ID)),
        "core_terminal",
        2,
        None,
    )


@pytest.mark.asyncio
async def test_local_presentation_tampering_is_not_consent_evidence(
    migrated_sqlcipher_engine: AsyncEngineAdapter,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    _seed(engine)
    keys = task1_test_identity_keys()
    factory = build_task1_sqlcipher_uow_factory(engine, _Clock(), keys)
    writer = SqlLocalGuestDisclosurePresentationWriter(
        factory,
        _Clock(),
        PrivateCommitmentService(keys.audit_payload),
        receipt_id_factory=lambda: PRESENTATION_IDS[0],
    )
    receipt_id = await writer.record_presentation(
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=SESSION_ID,
        purpose="cloud_stt",
        disclosure_version="phase1-disclosure-v1",
    )
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE event_receipts SET payload_hmac_b64=? WHERE id=?",
            ("A" * 43 + "=", str(receipt_id)),
        )

    async with factory() as uow:
        with pytest.raises(ConsentDenied, match="guest_disclosure_presentation_mismatch"):
            await uow.event_receipts.require_exact_guest_disclosure(
                receipt_id,
                household_id=HOUSEHOLD_ID,
                session_id=SESSION_ID,
                purpose="cloud_stt",
                disclosure_version="phase1-disclosure-v1",
                now=NOW,
            )
        await uow.rollback()


@pytest.mark.asyncio
async def test_local_presentation_scope_failure_rolls_back_device_sequence(
    migrated_sqlcipher_engine: AsyncEngineAdapter,
) -> None:
    engine = migrated_sqlcipher_engine.engine
    _seed(engine)
    keys = task1_test_identity_keys()
    factory = build_task1_sqlcipher_uow_factory(engine, _Clock(), keys)
    writer = SqlLocalGuestDisclosurePresentationWriter(
        factory,
        _Clock(),
        PrivateCommitmentService(keys.audit_payload),
        receipt_id_factory=lambda: PRESENTATION_IDS[0],
    )

    with pytest.raises(
        PermissionError,
        match="local_guest_disclosure_presentation_unavailable",
    ):
        await writer.record_presentation(
            household_id=HOUSEHOLD_ID,
            device_id=UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee"),
            context_session_id=SESSION_ID,
            purpose="cloud_stt",
            disclosure_version="phase1-disclosure-v1",
        )

    with engine.connect() as connection:
        assert (
            connection.exec_driver_sql(
                "SELECT last_sequence FROM devices WHERE id=?",
                (str(DEVICE_ID),),
            ).scalar_one()
            == 0
        )
        assert connection.exec_driver_sql("SELECT count(*) FROM event_receipts").scalar_one() == 0
