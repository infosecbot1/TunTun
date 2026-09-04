from __future__ import annotations

import os
from datetime import UTC, datetime
from pathlib import Path
from typing import cast
from uuid import UUID, uuid4

import pytest
import rfc8785
from rfc8785._impl import _Value as Rfc8785Value
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.migrations import upgrade_encrypted
from tuntun_core.adapters.sqlcipher.timer_repository import SqlTimerRepository
from tuntun_core.domain.timer import TimerCancel, TimerCreate, TimerView
from tuntun_core.services.actions.parameter_binding import (
    ActionParameterBindingVerifier,
    timer_create_parameters,
    timer_target_parameters,
)
from tuntun_core.services.audit.ledger import AsyncAuditLedger, AuditLedger
from tuntun_core.services.identity.runtime import (
    PrivateCommitmentService,
    Task1IdentityKeyMaterial,
)
from tuntun_core.services.timers.service import TimerService
from tuntun_testing.fake_clock import FakeClock  # type: ignore[import-untyped]

DATABASE_KEY = bytes(range(32))
ACTION_KEY = bytes(range(1, 33))
LABEL_KEY = bytes(range(2, 34))
AUDIT_PAYLOAD_KEY = bytes(range(3, 35))
AUDIT_CHAIN_KEY = bytes(range(4, 36))
ACTION_KEY_ID = "timer-action-test-v1"
NOW = datetime(2026, 9, 4, 1, 2, 3, tzinfo=UTC)


def _seed_scope(path: Path, household_id: UUID, session_id: UUID, subject_id: UUID) -> None:
    device_id = uuid4()
    timestamp = "2026-09-04T01:02:03.000000Z"
    database = open_sqlcipher(path, DATABASE_KEY)
    try:
        database.execute(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,'Asia/Singapore',?)",
            (str(household_id), b"h", timestamp),
        )
        database.execute(
            "INSERT INTO devices(id,household_id,kind,certificate_fingerprint,"
            "signing_public_key,signing_key_id,last_sequence,paired_at,revoked_at) "
            "VALUES(?,?,?,?,?,?,0,?,NULL)",
            (
                str(device_id),
                str(household_id),
                "reachy-mini",
                f"test-{device_id}",
                b"k",
                "test-device-key-v1",
                timestamp,
            ),
        )
        database.execute(
            "INSERT INTO sessions(id,household_id,device_id,state,speaker_subject_id,"
            "opened_at,last_activity_at,closed_at) VALUES(?,?,?,?,?,?,?,NULL)",
            (
                str(session_id),
                str(household_id),
                str(device_id),
                "active",
                str(subject_id),
                timestamp,
                timestamp,
            ),
        )
        database.execute(
            "INSERT INTO subjects(id,household_id,guardian_id,guardian_generation,"
            "profile_class,encrypted_display_label,encrypted_persona_traits,"
            "current_consent_receipt_ids,active,authority_generation,version,"
            "next_reenrollment_reminder_at,created_at,updated_at,revoked_at) "
            "VALUES(?,?,NULL,0,'owner',?,NULL,?,1,1,1,NULL,?,?,NULL)",
            (str(subject_id), str(household_id), b"s", b"[]", timestamp, timestamp),
        )
        database.commit()
    finally:
        database.close()


def _seed_guest_scope(path: Path, household_id: UUID, session_id: UUID) -> None:
    device_id = uuid4()
    timestamp = "2026-09-04T01:02:03.000000Z"
    database = open_sqlcipher(path, DATABASE_KEY)
    try:
        database.execute(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
            "VALUES(?,?,'Asia/Singapore',?)",
            (str(household_id), b"h", timestamp),
        )
        database.execute(
            "INSERT INTO devices(id,household_id,kind,certificate_fingerprint,"
            "signing_public_key,signing_key_id,last_sequence,paired_at,revoked_at) "
            "VALUES(?,?,?,?,?,?,0,?,NULL)",
            (
                str(device_id),
                str(household_id),
                "reachy-mini",
                f"test-{device_id}",
                b"k",
                "test-device-key-v1",
                timestamp,
            ),
        )
        database.execute(
            "INSERT INTO sessions(id,household_id,device_id,state,speaker_subject_id,"
            "opened_at,last_activity_at,closed_at) VALUES(?,?,?,?,NULL,?,?,NULL)",
            (
                str(session_id),
                str(household_id),
                str(device_id),
                "active",
                timestamp,
                timestamp,
            ),
        )
        database.commit()
    finally:
        database.close()


def _close_open_sessions(path: Path, household_id: UUID) -> None:
    timestamp = "2026-09-04T01:02:04.000000Z"
    database = open_sqlcipher(path, DATABASE_KEY)
    try:
        database.execute(
            "UPDATE sessions SET state='cancelled',closed_at=?,last_activity_at=? "
            "WHERE household_id=? AND closed_at IS NULL",
            (timestamp, timestamp, str(household_id)),
        )
        database.commit()
    finally:
        database.close()


def _seed_later_session(
    path: Path,
    household_id: UUID,
    session_id: UUID,
    subject_id: UUID,
) -> None:
    device_id = uuid4()
    timestamp = "2026-09-04T01:02:04.000000Z"
    database = open_sqlcipher(path, DATABASE_KEY)
    try:
        database.execute(
            "UPDATE sessions SET state='cancelled',closed_at=?,last_activity_at=? "
            "WHERE household_id=? AND closed_at IS NULL",
            (timestamp, timestamp, str(household_id)),
        )
        database.execute(
            "INSERT INTO devices(id,household_id,kind,certificate_fingerprint,"
            "signing_public_key,signing_key_id,last_sequence,paired_at,revoked_at) "
            "VALUES(?,?,?,?,?,?,0,?,NULL)",
            (
                str(device_id),
                str(household_id),
                "reachy-mini",
                f"test-{device_id}",
                b"k",
                "test-device-key-v1",
                timestamp,
            ),
        )
        database.execute(
            "INSERT INTO sessions(id,household_id,device_id,state,speaker_subject_id,"
            "opened_at,last_activity_at,closed_at) VALUES(?,?,?,?,?,?,?,NULL)",
            (
                str(session_id),
                str(household_id),
                str(device_id),
                "active",
                str(subject_id),
                timestamp,
                timestamp,
            ),
        )
        database.commit()
    finally:
        database.close()


def _seed_subject_in_later_session(
    path: Path,
    household_id: UUID,
    session_id: UUID,
    subject_id: UUID,
) -> None:
    _seed_later_session(path, household_id, session_id, subject_id)
    timestamp = "2026-09-04T01:02:04.000000Z"
    database = open_sqlcipher(path, DATABASE_KEY)
    try:
        database.execute(
            "INSERT INTO subjects(id,household_id,guardian_id,guardian_generation,"
            "profile_class,encrypted_display_label,encrypted_persona_traits,"
            "current_consent_receipt_ids,active,authority_generation,version,"
            "next_reenrollment_reminder_at,created_at,updated_at,revoked_at) "
            "VALUES(?,?,NULL,0,'adult',?,NULL,?,1,1,1,NULL,?,?,NULL)",
            (str(subject_id), str(household_id), b"other", b"[]", timestamp, timestamp),
        )
        database.commit()
    finally:
        database.close()


def _service(factory: AsyncUnitOfWorkFactory, clock: FakeClock) -> TimerService:
    return TimerService(
        factory,
        clock,
        ActionParameterBindingVerifier(ACTION_KEY, key_id=ACTION_KEY_ID),
        PrivateCommitmentService(Task1IdentityKeyMaterial(LABEL_KEY, "timer-label-test-v1")),
        PrivateCommitmentService(
            Task1IdentityKeyMaterial(AUDIT_PAYLOAD_KEY, "timer-audit-payload-test-v1")
        ),
        AsyncAuditLedger(AuditLedger("timer-audit-chain-test-v1", AUDIT_CHAIN_KEY, clock)),
        SqlTimerRepository(),
    )


def _auth(
    request: TimerCreate | TimerCancel,
    *,
    action_name: str,
) -> AuthContext:
    if isinstance(request, TimerCreate):
        parameters = timer_create_parameters(request)
    else:
        parameters = timer_target_parameters(request.timer_id, request.idempotency_key)
    binding = ActionBinding(
        household_id=request.household_id,
        proposal_id=uuid4(),
        turn_id=uuid4(),
        idempotency_key=request.idempotency_key,
        action_name=action_name,
        resource_type="timer",
        resource_id=request.timer_id,
        parameter_commitment=commit_private(
            ACTION_KEY,
            ACTION_KEY_ID,
            "action.parameters",
            rfc8785.dumps(cast(Rfc8785Value, parameters)),
        ),
        policy_version="phase1-test-v1",
        session_id=request.session_id,
        subject_id=request.subject_id,
    )
    return AuthContext(
        grant_id=uuid4(),
        subject_id=request.subject_id,
        binding=binding,
        assurance=AssuranceLevel.CONFIRMED,
        assurance_source="explicit_confirmation",
        consumed_at=NOW,
    )


@pytest.mark.asyncio
async def test_timer_create_rejects_closed_session_even_for_active_subject(
    tmp_path: Path,
) -> None:
    private = Path(os.path.realpath(tmp_path)) / "private"
    private.mkdir(mode=0o700)
    private.chmod(0o700)
    path = private / "tuntun.db"
    household_id, session_id, subject_id = uuid4(), uuid4(), uuid4()
    upgrade_encrypted(path, DATABASE_KEY, None)
    _seed_scope(path, household_id, session_id, subject_id)
    _close_open_sessions(path, household_id)
    clock = FakeClock(NOW)
    engine = create_sqlcipher_engine(path, DATABASE_KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    timers = _service(factory, clock)
    request = TimerCreate(
        timer_id=uuid4(),
        household_id=household_id,
        session_id=session_id,
        subject_id=subject_id,
        duration_seconds=5,
        label="tea",
        idempotency_key=uuid4(),
    )
    try:
        async with factory() as uow:
            with pytest.raises(PermissionError, match="timer_scope_not_available"):
                await timers.create_in_uow(
                    uow,
                    request,
                    _auth(request, action_name="timer.create"),
                )
            await uow.rollback()
        assert await timers.status(household_id, subject_id) == ()
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
async def test_timer_create_rejects_open_session_for_different_speaker(
    tmp_path: Path,
) -> None:
    private = Path(os.path.realpath(tmp_path)) / "private"
    private.mkdir(mode=0o700)
    private.chmod(0o700)
    path = private / "tuntun.db"
    household_id, session_id, subject_id = uuid4(), uuid4(), uuid4()
    other_session_id, other_subject_id = uuid4(), uuid4()
    upgrade_encrypted(path, DATABASE_KEY, None)
    _seed_scope(path, household_id, session_id, subject_id)
    _seed_subject_in_later_session(path, household_id, other_session_id, other_subject_id)
    clock = FakeClock(NOW)
    engine = create_sqlcipher_engine(path, DATABASE_KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    timers = _service(factory, clock)
    request = TimerCreate(
        timer_id=uuid4(),
        household_id=household_id,
        session_id=other_session_id,
        subject_id=subject_id,
        duration_seconds=5,
        label="tea",
        idempotency_key=uuid4(),
    )
    try:
        async with factory() as uow:
            with pytest.raises(PermissionError, match="timer_scope_not_available"):
                await timers.create_in_uow(
                    uow,
                    request,
                    _auth(request, action_name="timer.create"),
                )
            await uow.rollback()
        assert await timers.status(household_id, subject_id) == ()
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
async def test_guest_timer_uses_open_session_with_null_speaker(
    tmp_path: Path,
) -> None:
    private = Path(os.path.realpath(tmp_path)) / "private"
    private.mkdir(mode=0o700)
    private.chmod(0o700)
    path = private / "tuntun.db"
    household_id, session_id = uuid4(), uuid4()
    upgrade_encrypted(path, DATABASE_KEY, None)
    _seed_guest_scope(path, household_id, session_id)
    clock = FakeClock(NOW)
    engine = create_sqlcipher_engine(path, DATABASE_KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    repository = SqlTimerRepository()
    request = TimerCreate(
        timer_id=uuid4(),
        household_id=household_id,
        session_id=session_id,
        subject_id=None,
        duration_seconds=5,
        label="tea",
        idempotency_key=uuid4(),
    )
    cancellation = TimerCancel(
        timer_id=request.timer_id,
        household_id=household_id,
        session_id=session_id,
        subject_id=None,
        idempotency_key=uuid4(),
    )
    try:
        async with factory() as uow:
            created_snapshot, inserted = await uow.run_sync(
                lambda db: (lambda result: (result[0].model_dump(mode="python"), result[1]))(
                    repository.create(
                        db,
                        request,
                        clock.now(),
                        commit_private(
                            LABEL_KEY,
                            "timer-label-test-v1",
                            "timer.label",
                            request.label.encode("utf-8", errors="strict"),
                        ),
                    )
                )
            )
            cancelled_snapshot, changed = await uow.run_sync(
                lambda db: (lambda result: (result[0].model_dump(mode="python"), result[1]))(
                    repository.cancel(db, cancellation, clock.now())
                )
            )
            await uow.commit()
    finally:
        await factory.aclose()
        engine.dispose()

    assert inserted is True
    assert changed is True
    created = TimerView.model_validate(created_snapshot, strict=True)
    cancelled = TimerView.model_validate(cancelled_snapshot, strict=True)
    assert created.subject_id is None
    assert cancelled.subject_id is None
    assert cancelled.state == "cancelled"


@pytest.mark.asyncio
async def test_timer_cancel_rejects_open_session_for_different_speaker(
    tmp_path: Path,
) -> None:
    private = Path(os.path.realpath(tmp_path)) / "private"
    private.mkdir(mode=0o700)
    private.chmod(0o700)
    path = private / "tuntun.db"
    household_id, session_id, subject_id = uuid4(), uuid4(), uuid4()
    other_session_id, other_subject_id = uuid4(), uuid4()
    upgrade_encrypted(path, DATABASE_KEY, None)
    _seed_scope(path, household_id, session_id, subject_id)
    clock = FakeClock(NOW)
    engine = create_sqlcipher_engine(path, DATABASE_KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    timers = _service(factory, clock)
    request = TimerCreate(
        timer_id=uuid4(),
        household_id=household_id,
        session_id=session_id,
        subject_id=subject_id,
        duration_seconds=5,
        label="tea",
        idempotency_key=uuid4(),
    )
    try:
        async with factory() as uow:
            created = await timers.create_in_uow(
                uow,
                request,
                _auth(request, action_name="timer.create"),
            )
            await uow.commit()
        _seed_subject_in_later_session(path, household_id, other_session_id, other_subject_id)
        cancellation = TimerCancel(
            timer_id=created.timer_id,
            household_id=household_id,
            session_id=other_session_id,
            subject_id=subject_id,
            idempotency_key=uuid4(),
        )
        async with factory() as uow:
            with pytest.raises(PermissionError, match="timer_scope_not_available"):
                await timers.cancel_in_uow(
                    uow,
                    cancellation,
                    _auth(cancellation, action_name="timer.cancel"),
                )
            await uow.rollback()
        assert await timers.status(household_id, subject_id) == (created,)
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
async def test_scheduled_timer_can_be_cancelled_by_same_subject_in_later_session(
    tmp_path: Path,
) -> None:
    private = Path(os.path.realpath(tmp_path)) / "private"
    private.mkdir(mode=0o700)
    private.chmod(0o700)
    path = private / "tuntun.db"
    household_id, session_id, subject_id = uuid4(), uuid4(), uuid4()
    later_session_id = uuid4()
    upgrade_encrypted(path, DATABASE_KEY, None)
    _seed_scope(path, household_id, session_id, subject_id)
    clock = FakeClock(NOW)
    engine = create_sqlcipher_engine(path, DATABASE_KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    timers = _service(factory, clock)
    request = TimerCreate(
        timer_id=uuid4(),
        household_id=household_id,
        session_id=session_id,
        subject_id=subject_id,
        duration_seconds=5,
        label="tea",
        idempotency_key=uuid4(),
    )
    try:
        async with factory() as uow:
            created = await timers.create_in_uow(
                uow,
                request,
                _auth(request, action_name="timer.create"),
            )
            await uow.commit()
        _seed_later_session(path, household_id, later_session_id, subject_id)
    finally:
        await factory.aclose()
        engine.dispose()

    restarted_engine = create_sqlcipher_engine(path, DATABASE_KEY)
    restarted_factory = AsyncUnitOfWorkFactory(restarted_engine)
    restarted = _service(restarted_factory, clock)
    cancellation = TimerCancel(
        timer_id=created.timer_id,
        household_id=household_id,
        session_id=later_session_id,
        subject_id=subject_id,
        idempotency_key=uuid4(),
    )
    try:
        async with restarted_factory() as uow:
            cancelled = await restarted.cancel_in_uow(
                uow,
                cancellation,
                _auth(cancellation, action_name="timer.cancel"),
            )
            repeated = await restarted.cancel_in_uow(
                uow,
                cancellation,
                _auth(cancellation, action_name="timer.cancel"),
            )
            await uow.commit()
    finally:
        await restarted_factory.aclose()
        restarted_engine.dispose()

    assert cancelled == repeated
    assert cancelled.state == "cancelled"
    assert cancelled.session_id == session_id


@pytest.mark.asyncio
async def test_scheduled_timer_cancel_rejects_later_session_for_different_subject(
    tmp_path: Path,
) -> None:
    private = Path(os.path.realpath(tmp_path)) / "private"
    private.mkdir(mode=0o700)
    private.chmod(0o700)
    path = private / "tuntun.db"
    household_id, session_id, subject_id = uuid4(), uuid4(), uuid4()
    other_session_id, other_subject_id = uuid4(), uuid4()
    upgrade_encrypted(path, DATABASE_KEY, None)
    _seed_scope(path, household_id, session_id, subject_id)
    clock = FakeClock(NOW)
    engine = create_sqlcipher_engine(path, DATABASE_KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    timers = _service(factory, clock)
    request = TimerCreate(
        timer_id=uuid4(),
        household_id=household_id,
        session_id=session_id,
        subject_id=subject_id,
        duration_seconds=5,
        label="tea",
        idempotency_key=uuid4(),
    )
    try:
        async with factory() as uow:
            created = await timers.create_in_uow(
                uow,
                request,
                _auth(request, action_name="timer.create"),
            )
            await uow.commit()
        _seed_subject_in_later_session(path, household_id, other_session_id, other_subject_id)
        cancellation = TimerCancel(
            timer_id=created.timer_id,
            household_id=household_id,
            session_id=other_session_id,
            subject_id=other_subject_id,
            idempotency_key=uuid4(),
        )
        async with factory() as uow:
            with pytest.raises(PermissionError, match="timer_not_available"):
                await timers.cancel_in_uow(
                    uow,
                    cancellation,
                    _auth(cancellation, action_name="timer.cancel"),
                )
            await uow.rollback()
        assert await timers.status(household_id, subject_id) == (created,)
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
async def test_scheduled_timer_cancel_rejects_unavailable_current_session(
    tmp_path: Path,
) -> None:
    private = Path(os.path.realpath(tmp_path)) / "private"
    private.mkdir(mode=0o700)
    private.chmod(0o700)
    path = private / "tuntun.db"
    household_id, session_id, subject_id = uuid4(), uuid4(), uuid4()
    upgrade_encrypted(path, DATABASE_KEY, None)
    _seed_scope(path, household_id, session_id, subject_id)
    clock = FakeClock(NOW)
    engine = create_sqlcipher_engine(path, DATABASE_KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    timers = _service(factory, clock)
    request = TimerCreate(
        timer_id=uuid4(),
        household_id=household_id,
        session_id=session_id,
        subject_id=subject_id,
        duration_seconds=5,
        label="tea",
        idempotency_key=uuid4(),
    )
    try:
        async with factory() as uow:
            created = await timers.create_in_uow(
                uow,
                request,
                _auth(request, action_name="timer.create"),
            )
            await uow.commit()
        cancellation = TimerCancel(
            timer_id=created.timer_id,
            household_id=household_id,
            session_id=uuid4(),
            subject_id=subject_id,
            idempotency_key=uuid4(),
        )
        async with factory() as uow:
            with pytest.raises(PermissionError, match="timer_scope_not_available"):
                await timers.cancel_in_uow(
                    uow,
                    cancellation,
                    _auth(cancellation, action_name="timer.cancel"),
                )
            await uow.rollback()
        assert await timers.status(household_id, subject_id) == (created,)
    finally:
        await factory.aclose()
        engine.dispose()


@pytest.mark.asyncio
async def test_timer_restart_is_idempotent_and_never_reannounces_claimed_work(
    tmp_path: Path,
) -> None:
    private = Path(os.path.realpath(tmp_path)) / "private"
    private.mkdir(mode=0o700)
    private.chmod(0o700)
    path = private / "tuntun.db"
    household_id, session_id, subject_id = uuid4(), uuid4(), uuid4()
    other_household_id, other_session_id, other_subject_id = uuid4(), uuid4(), uuid4()
    upgrade_encrypted(path, DATABASE_KEY, None)
    _seed_scope(path, household_id, session_id, subject_id)
    _seed_scope(path, other_household_id, other_session_id, other_subject_id)
    clock = FakeClock(NOW)
    engine = create_sqlcipher_engine(path, DATABASE_KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    timers = _service(factory, clock)
    first_request = TimerCreate(
        timer_id=uuid4(),
        household_id=household_id,
        session_id=session_id,
        subject_id=subject_id,
        duration_seconds=5,
        label="tea",
        idempotency_key=uuid4(),
    )
    try:
        cross_household_request = first_request.model_copy(
            update={"timer_id": uuid4(), "session_id": other_session_id}
        )
        async with factory() as uow:
            with pytest.raises(PermissionError, match="timer_scope_not_available"):
                await timers.create_in_uow(
                    uow,
                    cross_household_request,
                    _auth(cross_household_request, action_name="timer.create"),
                )
            await uow.rollback()
        async with factory() as uow:
            created = await timers.create_in_uow(
                uow,
                first_request,
                _auth(first_request, action_name="timer.create"),
            )
            duplicate = await timers.create_in_uow(
                uow,
                first_request,
                _auth(first_request, action_name="timer.create"),
            )
            await uow.commit()
        assert duplicate == created
        conflicting_request = first_request.model_copy(update={"timer_id": uuid4()})
        async with factory() as uow:
            with pytest.raises(PermissionError, match="timer_idempotency_conflict"):
                await timers.create_in_uow(
                    uow,
                    conflicting_request,
                    _auth(conflicting_request, action_name="timer.create"),
                )
            await uow.rollback()
        clock.advance(10)
        claimed = await timers.claim_due(clock.now())
        assert len(claimed) == 1
        assert claimed[0].state == "announcing"
        assert claimed[0].claim_id is not None
    finally:
        await factory.aclose()
        engine.dispose()

    restarted_engine = create_sqlcipher_engine(path, DATABASE_KEY)
    restarted_factory = AsyncUnitOfWorkFactory(restarted_engine)
    restarted = _service(restarted_factory, clock)
    try:
        recovered = await restarted.recover_interrupted(clock.now())
        assert [timer.state for timer in recovered] == ["missed"]
        assert await restarted.claim_due(clock.now()) == ()

        second_request = first_request.model_copy(
            update={"timer_id": uuid4(), "idempotency_key": uuid4()}
        )
        async with restarted_factory() as uow:
            second = await restarted.create_in_uow(
                uow,
                second_request,
                _auth(second_request, action_name="timer.create"),
            )
            await uow.commit()
        clock.advance(5)
        second_claim = (await restarted.claim_due(clock.now()))[0]
        assert second_claim.timer_id == second.timer_id
        assert second_claim.claim_id is not None
        receipt_id = uuid4()
        with pytest.raises(PermissionError, match="timer_claim_not_available"):
            await restarted.mark_announced(second.timer_id, uuid4(), receipt_id)
        announced = await restarted.mark_announced(
            second.timer_id,
            second_claim.claim_id,
            receipt_id,
        )
        repeated = await restarted.mark_announced(
            second.timer_id,
            second_claim.claim_id,
            receipt_id,
        )
        assert announced == repeated
        assert announced.state == "announced"
        assert await restarted.claim_due(clock.now()) == ()

        third_request = first_request.model_copy(
            update={"timer_id": uuid4(), "idempotency_key": uuid4()}
        )
        async with restarted_factory() as uow:
            third = await restarted.create_in_uow(
                uow,
                third_request,
                _auth(third_request, action_name="timer.create"),
            )
            await uow.commit()
        cancellation = TimerCancel(
            timer_id=third.timer_id,
            household_id=third.household_id,
            session_id=third.session_id,
            subject_id=third.subject_id,
            idempotency_key=uuid4(),
        )
        async with restarted_factory() as uow:
            cancelled = await restarted.cancel_in_uow(
                uow,
                cancellation,
                _auth(cancellation, action_name="timer.cancel"),
            )
            repeated_cancel = await restarted.cancel_in_uow(
                uow,
                cancellation,
                _auth(cancellation, action_name="timer.cancel"),
            )
            await uow.commit()
        assert cancelled == repeated_cancel
        assert cancelled.state == "cancelled"
        conflicting_cancel = cancellation.model_copy(update={"idempotency_key": uuid4()})
        async with restarted_factory() as uow:
            with pytest.raises(PermissionError, match="timer_cancel_conflict"):
                await restarted.cancel_in_uow(
                    uow,
                    conflicting_cancel,
                    _auth(conflicting_cancel, action_name="timer.cancel"),
                )
            await uow.rollback()

        fourth_request = first_request.model_copy(
            update={"timer_id": uuid4(), "idempotency_key": uuid4()}
        )
        async with restarted_factory() as uow:
            fourth = await restarted.create_in_uow(
                uow,
                fourth_request,
                _auth(fourth_request, action_name="timer.create"),
            )
            await uow.commit()
        clock.advance(5)
        fourth_claim = (await restarted.claim_due(clock.now()))[0]
        assert fourth_claim.claim_id is not None
        missed = await restarted.mark_missed(fourth.timer_id, fourth_claim.claim_id)
        repeated_missed = await restarted.mark_missed(
            fourth.timer_id,
            fourth_claim.claim_id,
        )
        assert missed == repeated_missed
        assert missed.state == "missed"
        with pytest.raises(PermissionError, match="timer_missed_conflict"):
            await restarted.mark_missed(fourth.timer_id, uuid4())
        assert await restarted.status(household_id, subject_id) == ()
    finally:
        await restarted_factory.aclose()
        restarted_engine.dispose()

    database = open_sqlcipher(path, DATABASE_KEY)
    try:
        assert database.execute("SELECT count(*) FROM audit_receipts").fetchone() == (11,)
    finally:
        database.close()


@pytest.mark.asyncio
async def test_restart_recovery_does_not_leave_interrupted_timer_overflow_behind(
    tmp_path: Path,
) -> None:
    private = Path(os.path.realpath(tmp_path)) / "private"
    private.mkdir(mode=0o700)
    private.chmod(0o700)
    path = private / "tuntun.db"
    household_id, session_id, subject_id = uuid4(), uuid4(), uuid4()
    upgrade_encrypted(path, DATABASE_KEY, None)
    _seed_scope(path, household_id, session_id, subject_id)
    created_at = "2026-09-04T01:02:03.000000Z"
    due_at = "2026-09-04T01:02:08.000000Z"
    claimed_at = "2026-09-04T01:02:09.000000Z"
    label_hmac_b64 = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
    database = open_sqlcipher(path, DATABASE_KEY)
    try:
        rows = [
            (
                str(uuid4()),
                str(household_id),
                str(session_id),
                str(subject_id),
                str(uuid4()),
                5,
                "timer-label-test-v1",
                label_hmac_b64,
                created_at,
                due_at,
                str(uuid4()),
                claimed_at,
            )
            for _ in range(257)
        ]
        database.executemany(
            "INSERT INTO timers(timer_id,household_id,session_id,subject_id,"
            "create_idempotency_key,duration_seconds,label_hmac_key_id,label_hmac_b64,"
            "created_at,due_at,state,version,claim_id,claimed_at,"
            "announcement_receipt_id,terminal_at,cancel_idempotency_key) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,'announcing',2,?,?,NULL,NULL,NULL)",
            rows,
        )
        database.commit()
    finally:
        database.close()

    clock = FakeClock(NOW)
    engine = create_sqlcipher_engine(path, DATABASE_KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    timers = _service(factory, clock)
    try:
        recovered = await timers.recover_interrupted(clock.now())
    finally:
        await factory.aclose()
        engine.dispose()

    assert len(recovered) == 257
    assert {timer.state for timer in recovered} == {"missed"}
    database = open_sqlcipher(path, DATABASE_KEY)
    try:
        assert database.execute(
            "SELECT count(*) FROM timers WHERE state='announcing'"
        ).fetchone() == (0,)
        assert database.execute("SELECT count(*) FROM audit_receipts").fetchone() == (257,)
    finally:
        database.close()
