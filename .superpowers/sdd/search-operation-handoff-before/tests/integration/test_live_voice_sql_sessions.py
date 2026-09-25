from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol, cast
from uuid import UUID, uuid4

import pytest
from sqlalchemy import Engine
from tuntun_contracts.budget import BudgetReconciliationRequest
from tuntun_contracts.ports import BudgetPort, ReachyPort
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.bootstrap.live_voice import SqlGuestVoiceSessions
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
from tuntun_core.services.providers.privacy_admission import RoutePrivacyPermit
from tuntun_core.services.sessions.manager import SessionManager, SessionRejected
from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_testing.fake_clock import FakeClock  # type: ignore[import-untyped]

HOUSEHOLD_ID = UUID(int=501)
DEVICE_ID = UUID(int=502)
OTHER_DEVICE_ID = UUID(int=503)
CONTEXT_SESSION_ID = UUID(int=504)
TURN_ID = UUID(int=505)
NOW = datetime(2026, 9, 9, 12, tzinfo=UTC)


class _EngineFixture(Protocol):
    engine: Engine


class _Budget:
    async def reconcile_turn(
        self,
        request: BudgetReconciliationRequest,
    ) -> tuple[()]:
        del request
        return ()


class _Reachy:
    def __init__(self) -> None:
        self.stopped: list[UUID | None] = []

    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
        self.stopped.append(turn_id)
        return SafetyReceipt(
            turn_id=turn_id,
            playback_stopped=True,
            motion_stopped=True,
            buffers_cleared=True,
        )


class _FailingReachy:
    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
        del turn_id
        raise OSError("fixture-reachy-stop-failed")


def _manager(clock: FakeClock, reachy: _Reachy | None = None) -> SessionManager:
    return SessionManager(
        TurnCoordinator(
            budget=cast(BudgetPort, _Budget()),
            reachy=cast(ReachyPort, reachy or _Reachy()),
            clock=clock,
        )
    )


def _seed_household_and_devices(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO households("
            "id,display_label_ciphertext,timezone,created_at) VALUES(?,?,?,?)",
            (str(HOUSEHOLD_ID), b"poc-household", "Asia/Singapore", utc_storage(NOW)),
        )
        for device_id in (DEVICE_ID, OTHER_DEVICE_ID):
            connection.exec_driver_sql(
                "INSERT INTO devices("
                "id,household_id,kind,certificate_fingerprint,signing_public_key,"
                "signing_key_id,last_sequence,paired_at) VALUES(?,?,?,?,?,?,0,?)",
                (
                    str(device_id),
                    str(HOUSEHOLD_ID),
                    "reachy",
                    f"fixture-{device_id}",
                    b"fixture-public-key",
                    "fixture-signing-v1",
                    utc_storage(NOW),
                ),
            )


def _sessions(
    migrated_sqlcipher_engine: _EngineFixture,
    clock: FakeClock,
) -> SqlGuestVoiceSessions:
    return SqlGuestVoiceSessions(
        manager=_manager(clock),
        uow_factory=AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
        clock=clock,
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )


def _session_row(engine: Engine) -> tuple[object, ...] | None:
    with engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT household_id,device_id,state,speaker_subject_id,"
            "opened_at,last_activity_at,closed_at FROM sessions WHERE id=?",
            (str(CONTEXT_SESSION_ID),),
        ).fetchone()
    return None if row is None else tuple(row)


@pytest.mark.asyncio
async def test_guest_voice_forwards_only_owned_active_ptt_cleanup_registration(
    migrated_sqlcipher_engine: _EngineFixture,
) -> None:
    _seed_household_and_devices(migrated_sqlcipher_engine.engine)
    clock = FakeClock(NOW)
    tracker = PrivacyOperationTracker(None)
    coordinator = TurnCoordinator(
        budget=cast(BudgetPort, _Budget()),
        reachy=cast(ReachyPort, _Reachy()),
        clock=clock,
        operations=tracker,
    )
    manager = SessionManager(coordinator)
    kwargs = dict(
        manager=manager,
        uow_factory=AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
        clock=clock,
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )
    sessions = SqlGuestVoiceSessions(**kwargs)
    unowned = SqlGuestVoiceSessions(**kwargs)
    await sessions.open(HOUSEHOLD_ID, TURN_ID, context_session_id=CONTEXT_SESSION_ID)
    binding = tracker.require_active_turn(household_id=HOUSEHOLD_ID, turn_id=TURN_ID)
    foreign = PrivacyOperationTracker(None).admit_turn(
        household_id=HOUSEHOLD_ID,
        turn_id=TURN_ID,
        permit=None,
    )
    requests: list[float] = []
    try:
        with pytest.raises(PermissionError, match="live_voice_ptt_cleanup_scope"):
            unowned.register_ptt_cleanup(binding, requests.append)
        with pytest.raises(RuntimeError, match="ptt_cleanup_binding"):
            sessions.register_ptt_cleanup(foreign, requests.append)
        registration = sessions.register_ptt_cleanup(binding, requests.append)
        assert registration.binding is binding and registration.turn_id == TURN_ID
        with pytest.raises(RuntimeError, match="ptt_cleanup_registered"):
            sessions.register_ptt_cleanup(binding, requests.append)
        await sessions.cancel(TURN_ID, "privacy")
        assert len(requests) == 1
        assert registration.dispose() is True
        with pytest.raises(PermissionError, match="live_voice_ptt_cleanup_scope"):
            sessions.register_ptt_cleanup(binding, requests.append)
        row = _session_row(migrated_sqlcipher_engine.engine)
        assert row is not None and row[2] == "cancelled"
    finally:
        await sessions.cancel(TURN_ID, "test_cleanup")


@pytest.mark.asyncio
@pytest.mark.parametrize("preopened_context", (False, True))
@pytest.mark.parametrize("invalidation_timing", ("before", "after_start"))
async def test_guest_native_privacy_denial_leaves_no_durable_active_session(
    migrated_sqlcipher_engine: _EngineFixture,
    preopened_context: bool,
    invalidation_timing: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_household_and_devices(migrated_sqlcipher_engine.engine)
    clock = FakeClock(NOW)
    authority = PrivacyAuthorityStore(uuid4())
    if authority.is_closed:
        authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    assert not authority.is_closed
    coordinator = TurnCoordinator(
        budget=cast(BudgetPort, _Budget()),
        reachy=cast(ReachyPort, _Reachy()),
        clock=clock,
        privacy_authority=authority,
    )
    manager = SessionManager(coordinator)
    completed_starts: list[UUID] = []
    if invalidation_timing == "after_start":
        original_start = coordinator.start

        async def close_after_start(
            turn_id: UUID, *, privacy_permit: RoutePrivacyPermit | None = None
        ) -> None:
            await original_start(turn_id, privacy_permit=privacy_permit)
            completed_starts.append(turn_id)
            if turn_id == TURN_ID:
                authority.close_and_capture()

        monkeypatch.setattr(coordinator, "start", close_after_start)
    factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
    sessions = SqlGuestVoiceSessions(
        manager=manager,
        uow_factory=factory,
        clock=clock,
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )
    try:
        if preopened_context:
            await sessions.open_context(HOUSEHOLD_ID, context_session_id=CONTEXT_SESSION_ID)
            before = _session_row(migrated_sqlcipher_engine.engine)
            assert before is not None and before[2] == "active"
        if invalidation_timing == "before":
            authority.close_and_capture()

        with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
            await sessions.open(HOUSEHOLD_ID, TURN_ID, context_session_id=CONTEXT_SESSION_ID)

        cleanup = tuple(manager._operations.values())
        if cleanup:
            await asyncio.wait_for(asyncio.gather(*cleanup), timeout=2.0)
        assert completed_starts == ([TURN_ID] if invalidation_timing == "after_start" else [])
        assert manager.active is None
        assert coordinator.active_turn_id() is None
        assert TURN_ID not in manager._turn_context_sessions
        assert TURN_ID not in manager._one_turn_context_turns
        assert CONTEXT_SESSION_ID not in manager._known_context_sessions
        assert CONTEXT_SESSION_ID not in manager._context_session_households
        row = _session_row(migrated_sqlcipher_engine.engine)
        if preopened_context:
            assert row is not None
            assert row[2] == "cancelled"
            assert row[6] == utc_storage(NOW)
        else:
            assert row is None
            authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
            fresh_turn = uuid4()
            admission = await sessions.open(
                HOUSEHOLD_ID, fresh_turn, context_session_id=CONTEXT_SESSION_ID
            )
            assert admission.turn_id == fresh_turn
            fresh_row = _session_row(migrated_sqlcipher_engine.engine)
            assert fresh_row is not None
            assert fresh_row[2] == "active"
            assert await sessions.finish(fresh_turn) is True
            assert await sessions.close_context() is True
            closed_row = _session_row(migrated_sqlcipher_engine.engine)
            assert closed_row is not None
            assert closed_row[2] == "closed"
    finally:
        active = coordinator.active_turn_id()
        if active is not None:
            await sessions.cancel(active, "privacy")
            if coordinator.is_current(active):
                await coordinator.cancel(active, "privacy")
        await factory.aclose()


@pytest.mark.asyncio
async def test_guest_voice_open_creates_exact_durable_active_session(
    migrated_sqlcipher_engine: _EngineFixture,
) -> None:
    _seed_household_and_devices(migrated_sqlcipher_engine.engine)
    clock = FakeClock(NOW)
    sessions = _sessions(migrated_sqlcipher_engine, clock)

    admission = await sessions.open(
        HOUSEHOLD_ID,
        TURN_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )

    assert admission.household_id == HOUSEHOLD_ID
    assert admission.turn_id == TURN_ID
    assert admission.context_session_id == CONTEXT_SESSION_ID
    assert _session_row(migrated_sqlcipher_engine.engine) == (
        str(HOUSEHOLD_ID),
        str(DEVICE_ID),
        "active",
        None,
        utc_storage(NOW),
        utc_storage(NOW),
        None,
    )


@pytest.mark.asyncio
async def test_guest_voice_finish_keeps_context_active_then_explicit_close_ends_it(
    migrated_sqlcipher_engine: _EngineFixture,
) -> None:
    _seed_household_and_devices(migrated_sqlcipher_engine.engine)
    clock = FakeClock(NOW)
    manager = _manager(clock)
    ended: list[UUID] = []

    async def record_end(session_id: UUID) -> None:
        ended.append(session_id)

    manager.register_session_ended_handler(record_end)
    sessions = SqlGuestVoiceSessions(
        manager=manager,
        uow_factory=AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
        clock=clock,
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )
    await sessions.open(
        HOUSEHOLD_ID,
        TURN_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )
    later = NOW + timedelta(seconds=10)
    clock.advance(10)

    assert await sessions.finish(TURN_ID) is True
    active = _session_row(migrated_sqlcipher_engine.engine)
    assert active is not None
    assert active[2] == "active"
    assert parse_utc_storage(str(active[5])) == later
    assert active[6] is None
    assert ended == []

    assert await sessions.close_context() is True

    closed = _session_row(migrated_sqlcipher_engine.engine)
    assert closed is not None
    assert closed[2] == "closed"
    assert parse_utc_storage(str(closed[6])) == later
    assert ended == [CONTEXT_SESSION_ID]
    assert await sessions.close_context() is False


@pytest.mark.asyncio
async def test_guest_voice_cancel_closes_context_and_prevents_reuse(
    migrated_sqlcipher_engine: _EngineFixture,
) -> None:
    _seed_household_and_devices(migrated_sqlcipher_engine.engine)
    clock = FakeClock(NOW)
    reachy = _Reachy()
    manager = _manager(clock, reachy)
    sessions = SqlGuestVoiceSessions(
        manager=manager,
        uow_factory=AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
        clock=clock,
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )
    await sessions.open(
        HOUSEHOLD_ID,
        TURN_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )

    await sessions.cancel(TURN_ID, "live_cloud_turn_failed")

    row = _session_row(migrated_sqlcipher_engine.engine)
    assert row is not None
    assert row[2] == "cancelled"
    assert row[6] == utc_storage(NOW)
    assert manager.active is None
    assert reachy.stopped == [TURN_ID]
    with pytest.raises(PermissionError, match="^live_voice_context_closed$"):
        await sessions.open(
            HOUSEHOLD_ID,
            uuid4(),
            context_session_id=CONTEXT_SESSION_ID,
        )


@pytest.mark.asyncio
async def test_guest_voice_stale_finish_preserves_active_context_turn(
    migrated_sqlcipher_engine: _EngineFixture,
) -> None:
    _seed_household_and_devices(migrated_sqlcipher_engine.engine)
    clock = FakeClock(NOW)
    manager = _manager(clock)
    sessions = SqlGuestVoiceSessions(
        manager=manager,
        uow_factory=AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
        clock=clock,
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )
    await sessions.open(
        HOUSEHOLD_ID,
        TURN_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )
    stale_turn_id = uuid4()

    assert await sessions.finish(stale_turn_id) is False

    row = _session_row(migrated_sqlcipher_engine.engine)
    assert row is not None
    assert row[2] == "active"
    assert row[6] is None
    assert manager.active is not None
    assert manager.active.turn_id == TURN_ID
    assert await sessions.finish(TURN_ID) is True
    assert await sessions.close_context() is True


@pytest.mark.asyncio
async def test_guest_voice_stale_cancel_preserves_active_context_turn(
    migrated_sqlcipher_engine: _EngineFixture,
) -> None:
    _seed_household_and_devices(migrated_sqlcipher_engine.engine)
    clock = FakeClock(NOW)
    reachy = _Reachy()
    manager = _manager(clock, reachy)
    sessions = SqlGuestVoiceSessions(
        manager=manager,
        uow_factory=AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
        clock=clock,
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )
    await sessions.open(
        HOUSEHOLD_ID,
        TURN_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )
    stale_turn_id = uuid4()

    await sessions.cancel(stale_turn_id, "live_cloud_turn_failed")

    row = _session_row(migrated_sqlcipher_engine.engine)
    assert row is not None
    assert row[2] == "active"
    assert row[6] is None
    assert manager.active is not None
    assert manager.active.turn_id == TURN_ID
    assert reachy.stopped == []
    await sessions.cancel(TURN_ID, "live_cloud_turn_failed")
    assert reachy.stopped == [TURN_ID]


@pytest.mark.asyncio
async def test_guest_voice_rejects_foreign_durable_binding_and_releases_manager(
    migrated_sqlcipher_engine: _EngineFixture,
) -> None:
    _seed_household_and_devices(migrated_sqlcipher_engine.engine)
    with migrated_sqlcipher_engine.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO sessions(id,household_id,device_id,state,speaker_subject_id,"
            "opened_at,last_activity_at) VALUES(?,?,?,?,?,?,?)",
            (
                str(CONTEXT_SESSION_ID),
                str(HOUSEHOLD_ID),
                str(OTHER_DEVICE_ID),
                "active",
                None,
                utc_storage(NOW),
                utc_storage(NOW),
            ),
        )
    clock = FakeClock(NOW)
    manager = _manager(clock)
    sessions = SqlGuestVoiceSessions(
        manager=manager,
        uow_factory=AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
        clock=clock,
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )

    with pytest.raises(PermissionError, match="^live_voice_session_persistence_required$"):
        await sessions.open(
            HOUSEHOLD_ID,
            TURN_ID,
            context_session_id=CONTEXT_SESSION_ID,
        )

    assert manager.active is None
    row = _session_row(migrated_sqlcipher_engine.engine)
    assert row is not None
    assert row[1] == str(OTHER_DEVICE_ID)
    assert row[2] == "active"


@pytest.mark.asyncio
async def test_guest_voice_rejects_second_active_sql_session_without_orphaning_turn(
    migrated_sqlcipher_engine: _EngineFixture,
) -> None:
    _seed_household_and_devices(migrated_sqlcipher_engine.engine)
    other_session = uuid4()
    with migrated_sqlcipher_engine.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO sessions(id,household_id,device_id,state,speaker_subject_id,"
            "opened_at,last_activity_at) VALUES(?,?,?,?,?,?,?)",
            (
                str(other_session),
                str(HOUSEHOLD_ID),
                str(OTHER_DEVICE_ID),
                "active",
                None,
                utc_storage(NOW),
                utc_storage(NOW),
            ),
        )
    clock = FakeClock(NOW)
    manager = _manager(clock)
    sessions = SqlGuestVoiceSessions(
        manager=manager,
        uow_factory=AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
        clock=clock,
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )

    with pytest.raises(PermissionError, match="^live_voice_session_persistence_required$"):
        await sessions.open(
            HOUSEHOLD_ID,
            TURN_ID,
            context_session_id=CONTEXT_SESSION_ID,
        )

    assert manager.active is None
    assert _session_row(migrated_sqlcipher_engine.engine) is None


@pytest.mark.asyncio
async def test_guest_voice_open_cancellation_after_commit_closes_durable_session(
    migrated_sqlcipher_engine: _EngineFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_household_and_devices(migrated_sqlcipher_engine.engine)
    clock = FakeClock(NOW)
    manager = _manager(clock)
    sessions = SqlGuestVoiceSessions(
        manager=manager,
        uow_factory=AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
        clock=clock,
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )
    persisted = asyncio.Event()
    release = asyncio.Event()
    original = SqlGuestVoiceSessions._open_or_touch_durable

    async def pause_after_commit(
        candidate: SqlGuestVoiceSessions,
        *,
        allow_existing: bool,
    ) -> None:
        await original(candidate, allow_existing=allow_existing)
        persisted.set()
        await release.wait()

    monkeypatch.setattr(
        SqlGuestVoiceSessions,
        "_open_or_touch_durable",
        pause_after_commit,
    )
    opening = asyncio.create_task(
        sessions.open(
            HOUSEHOLD_ID,
            TURN_ID,
            context_session_id=CONTEXT_SESSION_ID,
        )
    )
    await asyncio.wait_for(persisted.wait(), timeout=1)

    opening.cancel()
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(opening, timeout=1)

    row = _session_row(migrated_sqlcipher_engine.engine)
    assert row is not None
    assert row[2] == "cancelled"
    assert row[6] == utc_storage(NOW)
    assert manager.active is None


@pytest.mark.asyncio
async def test_guest_voice_finish_refuses_missing_manager_active_without_terminalizing(
    migrated_sqlcipher_engine: _EngineFixture,
) -> None:
    _seed_household_and_devices(migrated_sqlcipher_engine.engine)
    clock = FakeClock(NOW)
    manager = _manager(clock)
    sessions = SqlGuestVoiceSessions(
        manager=manager,
        uow_factory=AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
        clock=clock,
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )
    await sessions.open(
        HOUSEHOLD_ID,
        TURN_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )
    await manager.cancel(TURN_ID, "workflow_cancelled")
    assert manager.active is None
    assert sessions._active_turn_id == TURN_ID  # noqa: SLF001 - missing-active regression guard

    assert await sessions.finish(TURN_ID) is False

    row = _session_row(migrated_sqlcipher_engine.engine)
    assert row is not None
    assert row[2] == "active"
    assert row[6] is None
    assert await sessions.close_context() is True


@pytest.mark.asyncio
async def test_guest_voice_cancel_refuses_missing_manager_active_without_terminalizing(
    migrated_sqlcipher_engine: _EngineFixture,
) -> None:
    _seed_household_and_devices(migrated_sqlcipher_engine.engine)
    clock = FakeClock(NOW)
    reachy = _Reachy()
    manager = _manager(clock, reachy)
    sessions = SqlGuestVoiceSessions(
        manager=manager,
        uow_factory=AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
        clock=clock,
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )
    await sessions.open(
        HOUSEHOLD_ID,
        TURN_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )
    await manager.cancel(TURN_ID, "workflow_cancelled")
    assert manager.active is None
    assert sessions._active_turn_id == TURN_ID  # noqa: SLF001 - missing-active regression guard

    await sessions.cancel(TURN_ID, "live_cloud_turn_failed")

    row = _session_row(migrated_sqlcipher_engine.engine)
    assert row is not None
    assert row[2] == "active"
    assert row[6] is None
    assert reachy.stopped == [TURN_ID]
    assert await sessions.close_context() is True


@pytest.mark.asyncio
async def test_guest_voice_failed_open_does_not_end_safety_blocked_context(
    migrated_sqlcipher_engine: _EngineFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_household_and_devices(migrated_sqlcipher_engine.engine)
    with migrated_sqlcipher_engine.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO sessions(id,household_id,device_id,state,speaker_subject_id,"
            "opened_at,last_activity_at) VALUES(?,?,?,?,?,?,?)",
            (
                str(CONTEXT_SESSION_ID),
                str(HOUSEHOLD_ID),
                str(OTHER_DEVICE_ID),
                "active",
                None,
                utc_storage(NOW),
                utc_storage(NOW),
            ),
        )
    clock = FakeClock(NOW)
    manager = SessionManager(
        TurnCoordinator(
            budget=cast(BudgetPort, _Budget()),
            reachy=cast(ReachyPort, _FailingReachy()),
            clock=clock,
            safety_retry_limit=1,
        )
    )
    sessions = SqlGuestVoiceSessions(
        manager=manager,
        uow_factory=AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
        clock=clock,
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )
    unsafe_end_attempts: list[Any] = []

    async def observe_unsafe_end(
        candidate: SessionManager,
        context_session_id: UUID,
    ) -> bool:
        del context_session_id
        unsafe_end_attempts.append(candidate.active)
        return False

    monkeypatch.setattr(SessionManager, "end_context_session", observe_unsafe_end)

    with pytest.raises(PermissionError, match="^live_voice_session_persistence_required$"):
        await sessions.open(
            HOUSEHOLD_ID,
            TURN_ID,
            context_session_id=CONTEXT_SESSION_ID,
        )

    assert unsafe_end_attempts == []
    assert manager.active is not None
    with pytest.raises(PermissionError, match="^live_voice_context_closed$"):
        await sessions.open(
            HOUSEHOLD_ID,
            uuid4(),
            context_session_id=CONTEXT_SESSION_ID,
        )


@pytest.mark.asyncio
async def test_guest_voice_requires_canonical_reachy_device_kind(
    migrated_sqlcipher_engine: _EngineFixture,
) -> None:
    _seed_household_and_devices(migrated_sqlcipher_engine.engine)
    with migrated_sqlcipher_engine.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE devices SET kind='reachy-a05-poc' WHERE id=?",
            (str(DEVICE_ID),),
        )
    clock = FakeClock(NOW)
    manager = _manager(clock)
    sessions = SqlGuestVoiceSessions(
        manager=manager,
        uow_factory=AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
        clock=clock,
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )

    with pytest.raises(PermissionError, match="^live_voice_session_persistence_required$"):
        await sessions.open(
            HOUSEHOLD_ID,
            TURN_ID,
            context_session_id=CONTEXT_SESSION_ID,
        )

    assert manager.active is None
    assert _session_row(migrated_sqlcipher_engine.engine) is None


@pytest.mark.asyncio
async def test_guest_voice_rechecks_device_revocation_before_followup_turn(
    migrated_sqlcipher_engine: _EngineFixture,
) -> None:
    _seed_household_and_devices(migrated_sqlcipher_engine.engine)
    clock = FakeClock(NOW)
    manager = _manager(clock)
    sessions = SqlGuestVoiceSessions(
        manager=manager,
        uow_factory=AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
        clock=clock,
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )
    await sessions.open(
        HOUSEHOLD_ID,
        TURN_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )
    assert await sessions.finish(TURN_ID) is True
    with migrated_sqlcipher_engine.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE devices SET revoked_at=? WHERE id=?",
            (utc_storage(NOW), str(DEVICE_ID)),
        )

    with pytest.raises(PermissionError, match="^live_voice_session_persistence_required$"):
        await sessions.open(
            HOUSEHOLD_ID,
            uuid4(),
            context_session_id=CONTEXT_SESSION_ID,
        )

    row = _session_row(migrated_sqlcipher_engine.engine)
    assert row is not None
    assert row[2] == "cancelled"
    assert row[6] == utc_storage(NOW)
    assert manager.active is None


@pytest.mark.asyncio
async def test_guest_voice_supports_fresh_multi_turn_context(
    migrated_sqlcipher_engine: _EngineFixture,
) -> None:
    _seed_household_and_devices(migrated_sqlcipher_engine.engine)
    clock = FakeClock(NOW)
    sessions = _sessions(migrated_sqlcipher_engine, clock)
    second_turn_id = uuid4()

    await sessions.open(
        HOUSEHOLD_ID,
        TURN_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )
    assert await sessions.finish(TURN_ID) is True
    clock.advance(1)
    admission = await sessions.open(
        HOUSEHOLD_ID,
        second_turn_id,
        context_session_id=CONTEXT_SESSION_ID,
    )

    assert admission.turn_id == second_turn_id
    assert await sessions.finish(second_turn_id) is True
    row = _session_row(migrated_sqlcipher_engine.engine)
    assert row is not None
    assert row[2] == "active"
    assert row[5] == utc_storage(NOW + timedelta(seconds=1))
    assert await sessions.close_context() is True


@pytest.mark.asyncio
async def test_guest_voice_rejects_completed_turn_id_replay(
    migrated_sqlcipher_engine: _EngineFixture,
) -> None:
    _seed_household_and_devices(migrated_sqlcipher_engine.engine)
    clock = FakeClock(NOW)
    sessions = _sessions(migrated_sqlcipher_engine, clock)
    await sessions.open(
        HOUSEHOLD_ID,
        TURN_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )
    assert await sessions.finish(TURN_ID) is True

    with pytest.raises(PermissionError, match="^live_voice_turn_replayed$"):
        await sessions.open(
            HOUSEHOLD_ID,
            TURN_ID,
            context_session_id=CONTEXT_SESSION_ID,
        )

    row = _session_row(migrated_sqlcipher_engine.engine)
    assert row is not None
    assert row[2] == "active"


@pytest.mark.asyncio
async def test_guest_voice_finish_failure_runs_safety_cancellation(
    migrated_sqlcipher_engine: _EngineFixture,
) -> None:
    _seed_household_and_devices(migrated_sqlcipher_engine.engine)
    clock = FakeClock(NOW)
    reachy = _Reachy()
    coordinator = TurnCoordinator(
        budget=cast(BudgetPort, _Budget()),
        reachy=cast(ReachyPort, reachy),
        clock=clock,
    )
    manager = SessionManager(coordinator)
    sessions = SqlGuestVoiceSessions(
        manager=manager,
        uow_factory=AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine),
        clock=clock,
        household_id=HOUSEHOLD_ID,
        device_id=DEVICE_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )
    await sessions.open(
        HOUSEHOLD_ID,
        TURN_ID,
        context_session_id=CONTEXT_SESSION_ID,
    )
    coordinator.track_reservation(TURN_ID, uuid4(), uuid4())

    with pytest.raises(PermissionError, match="^live_voice_session_persistence_required$"):
        await sessions.finish(TURN_ID)

    row = _session_row(migrated_sqlcipher_engine.engine)
    assert row is not None
    assert row[2] == "cancelled"
    assert row[6] == utc_storage(NOW)
    assert reachy.stopped == [TURN_ID]
    assert manager.active is None
