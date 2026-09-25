from __future__ import annotations

import asyncio
from uuid import UUID, uuid4

import pytest
from tuntun_core.domain.conversation import TurnEvent, TurnState, transition
from tuntun_core.services.providers.privacy_admission import RoutePrivacyPermit
from tuntun_core.services.sessions.manager import SessionManager, SessionRejected
from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator

from tests.integration.test_native_session_admission import _authority, _coordinator
from tests.integration.test_session_exclusivity import _GatedReachy


async def _hold_lock_with_waiter_signal(
    lock: asyncio.Lock, monkeypatch: pytest.MonkeyPatch
) -> asyncio.Event:
    await lock.acquire()
    entered = asyncio.Event()
    acquire = lock.acquire

    async def observed_acquire() -> bool:
        entered.set()
        return await acquire()

    monkeypatch.setattr(lock, "acquire", observed_acquire)
    return entered


async def _join_manager_operations(manager: SessionManager) -> None:
    operations = tuple(manager._operations.values())
    if operations:
        done, pending = await asyncio.wait(operations, timeout=2.0)
        assert not pending
        for operation in done:
            operation.result()


async def _cleanup(manager: SessionManager, coordinator: TurnCoordinator) -> None:
    await _join_manager_operations(manager)
    active = coordinator.active_turn_id()
    if active is not None:
        await manager.cancel(active, "shutdown")
        if coordinator.is_current(active):
            await coordinator.cancel(active, "shutdown")
    await _join_manager_operations(manager)


@pytest.mark.asyncio
@pytest.mark.parametrize("lock_owner", ("manager", "coordinator"))
@pytest.mark.parametrize("reopen", (False, True))
async def test_fresh_request_keeps_original_permit_across_lock_wait(
    lock_owner: str, reopen: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    authority = _authority()
    coordinator = _coordinator(authority)
    manager = SessionManager(coordinator)
    household_id, turn_id = uuid4(), uuid4()
    lock = manager._lock if lock_owner == "manager" else coordinator._lock
    entered = await _hold_lock_with_waiter_signal(lock, monkeypatch)
    request = asyncio.create_task(manager.open(household_id, turn_id))
    try:
        await asyncio.wait_for(entered.wait(), timeout=1.0)
        authority.close_and_capture()
        if reopen:
            authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
        lock.release()
        with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
            await asyncio.wait_for(request, timeout=2.0)
        assert coordinator.active_turn_id() is None
        assert manager.active is None
        assert turn_id not in manager._known_context_sessions
        assert turn_id not in manager._turn_context_sessions
        if authority.is_closed:
            authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
        fresh = await manager.open(household_id, uuid4())
        assert coordinator.active_turn_id() == fresh.turn_id
    finally:
        if lock.locked():
            lock.release()
        if not request.done():
            request.cancel()
        await asyncio.gather(request, return_exceptions=True)
        await _cleanup(manager, coordinator)


@pytest.mark.asyncio
async def test_queue_capture_cannot_refresh_while_waiting_for_manager_lock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    authority = _authority()
    coordinator = _coordinator(authority)
    manager = SessionManager(coordinator)
    household_id = uuid4()
    active = await manager.open(household_id, uuid4())
    entered = await _hold_lock_with_waiter_signal(manager._lock, monkeypatch)
    queued = asyncio.create_task(
        manager.queue_deferred_wake_from_transition(
            transition(TurnState.SPEAKING, TurnEvent.WAKE),
            active_turn_id=active.turn_id,
            household_id=household_id,
            deferred_turn_id=uuid4(),
        )
    )
    try:
        await asyncio.wait_for(entered.wait(), timeout=1.0)
        authority.close_and_capture()
        authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
        manager._lock.release()
        with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
            await asyncio.wait_for(queued, timeout=2.0)
        assert manager.deferred_wake is None
        assert manager._deferred_privacy_permit is None
    finally:
        if manager._lock.locked():
            manager._lock.release()
        if not queued.done():
            queued.cancel()
        await asyncio.gather(queued, return_exceptions=True)
        await _cleanup(manager, coordinator)


@pytest.mark.asyncio
@pytest.mark.parametrize("promotion", ("finish", "cancel", "explicit", "fresh"))
@pytest.mark.parametrize("reopen", (False, True))
async def test_invalidated_deferred_wake_is_discarded_without_new_permission(
    promotion: str, reopen: bool
) -> None:
    authority = _authority()
    coordinator = _coordinator(authority)
    manager = SessionManager(coordinator)
    household_id, deferred_id = uuid4(), uuid4()
    active = await manager.open(household_id, uuid4())
    try:
        assert await manager.queue_deferred_wake_from_transition(
            transition(TurnState.SPEAKING, TurnEvent.WAKE),
            active_turn_id=active.turn_id,
            household_id=household_id,
            deferred_turn_id=deferred_id,
        )
        original_permit = manager._deferred_privacy_permit
        assert original_permit is not None
        original_permit.require_current()
        authority.close_and_capture()
        if reopen:
            authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
        with pytest.raises(PermissionError, match="route_invalidated:privacy"):
            original_permit.require_current()
        fresh_id: UUID | None = None
        if promotion == "finish":
            assert await manager.finish(active.turn_id) is True
        elif promotion == "cancel":
            await manager.cancel(active.turn_id, "privacy")
        else:
            assert await coordinator.finish(active.turn_id) is True
            if promotion == "explicit":
                assert await manager.admit_deferred_if_safe() is None
            elif reopen:
                fresh = await manager.open(household_id, uuid4())
                fresh_id = fresh.turn_id
            else:
                with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
                    await manager.open(household_id, uuid4())
                # Capture denial happens before promotion; explicit inspection disposes it.
                assert await manager.admit_deferred_if_safe() is None
        assert manager.deferred_wake is None
        assert manager._deferred_for_turn is None
        assert manager._deferred_privacy_permit is None
        assert deferred_id not in manager._turn_context_sessions
        assert coordinator.active_turn_id() == fresh_id
    finally:
        await _cleanup(manager, coordinator)


@pytest.mark.asyncio
async def test_unchanged_native_authority_preserves_first_wake_coalescing() -> None:
    authority = _authority()
    coordinator = _coordinator(authority)
    manager = SessionManager(coordinator)
    household_id, first_id = uuid4(), uuid4()
    active = await manager.open(household_id, uuid4())
    wake = transition(TurnState.SPEAKING, TurnEvent.WAKE)
    try:
        assert await manager.queue_deferred_wake_from_transition(
            wake,
            active_turn_id=active.turn_id,
            household_id=household_id,
            deferred_turn_id=first_id,
        )
        original_permit = manager._deferred_privacy_permit
        assert original_permit is not None
        assert not await manager.queue_deferred_wake_from_transition(
            wake,
            active_turn_id=active.turn_id,
            household_id=household_id,
            deferred_turn_id=uuid4(),
        )
        assert manager._deferred_privacy_permit is original_permit
        assert await manager.finish(active.turn_id) is True
        assert manager.active is not None
        assert manager.active.turn_id == first_id
        assert coordinator.active_turn_id() == first_id
        assert manager._deferred_privacy_permit is None
    finally:
        await _cleanup(manager, coordinator)


@pytest.mark.asyncio
async def test_non_deferred_transition_still_returns_false_when_privacy_closed() -> None:
    authority = _authority()
    coordinator = _coordinator(authority)
    manager = SessionManager(coordinator)
    authority.close_and_capture()
    assert not await manager.queue_deferred_wake_from_transition(
        transition(TurnState.IDLE, TurnEvent.WAKE),
        active_turn_id=uuid4(),
        household_id=uuid4(),
        deferred_turn_id=uuid4(),
    )
    assert manager.deferred_wake is None


@pytest.mark.asyncio
@pytest.mark.parametrize("promotion", ("finish", "cancel", "explicit", "fresh"))
async def test_deferred_invalidation_after_start_keeps_cleanup_outside_manager_lock(
    promotion: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    authority = _authority()
    coordinator = _coordinator(authority)
    manager = SessionManager(coordinator)
    household_id, deferred_id = uuid4(), uuid4()
    active = await manager.open(household_id, uuid4())
    await manager.queue_deferred_wake_from_transition(
        transition(TurnState.SPEAKING, TurnEvent.WAKE),
        active_turn_id=active.turn_id,
        household_id=household_id,
        deferred_turn_id=deferred_id,
    )
    started: list[UUID] = []
    cancelled: list[UUID] = []
    start, cancel = coordinator.start, coordinator.cancel

    async def invalidate_after_start(
        turn_id: UUID, *, privacy_permit: RoutePrivacyPermit | None = None
    ) -> None:
        await start(turn_id, privacy_permit=privacy_permit)
        started.append(turn_id)
        if turn_id == deferred_id:
            authority.close_and_capture()

    async def observe_cancel(turn_id: UUID, reason: str) -> None:
        assert not manager._lock.locked()
        cancelled.append(turn_id)
        await cancel(turn_id, reason)

    monkeypatch.setattr(coordinator, "start", invalidate_after_start)
    monkeypatch.setattr(coordinator, "cancel", observe_cancel)
    try:
        if promotion == "finish":
            assert await manager.finish(active.turn_id) is True
        elif promotion == "cancel":
            await manager.cancel(active.turn_id, "privacy")
        else:
            assert await coordinator.finish(active.turn_id) is True
            if promotion == "explicit":
                assert await manager.admit_deferred_if_safe() is None
            else:
                with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
                    await manager.open(household_id, uuid4())
        await _join_manager_operations(manager)
        assert started == [deferred_id]
        assert deferred_id in cancelled
        assert coordinator.active_turn_id() is None
        assert manager.active is None
        assert manager.deferred_wake is None
        assert manager._deferred_privacy_permit is None
        assert deferred_id not in manager._turn_context_sessions
    finally:
        await _cleanup(manager, coordinator)


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ("finish", "cancel"))
async def test_cancelled_finalize_waiter_still_discards_stale_deferred_wake(operation: str) -> None:
    authority = _authority()
    reachy = _GatedReachy()
    coordinator = _coordinator(authority, reachy)
    manager = SessionManager(coordinator)
    household_id, deferred_id = uuid4(), uuid4()
    active = await manager.open(household_id, uuid4())
    await manager.queue_deferred_wake_from_transition(
        transition(TurnState.SPEAKING, TurnEvent.WAKE),
        active_turn_id=active.turn_id,
        household_id=household_id,
        deferred_turn_id=deferred_id,
    )
    waiter = asyncio.create_task(
        manager.finish(active.turn_id)
        if operation == "finish"
        else manager.cancel(active.turn_id, "privacy")
    )
    try:
        await asyncio.wait_for(reachy.entered.wait(), timeout=1.0)
        owner_tasks = tuple(manager._operations.values())
        assert len(owner_tasks) == 1
        authority.close_and_capture()
        authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
        waiter.cancel()
        with pytest.raises(asyncio.CancelledError):
            await waiter
        reachy.release.set()
        done, pending = await asyncio.wait(owner_tasks, timeout=2.0)
        assert not pending
        result = next(iter(done)).result()
        assert result is (True if operation == "finish" else None)
        assert manager.deferred_wake is None
        assert manager._deferred_privacy_permit is None
        assert coordinator.active_turn_id() is None
    finally:
        reachy.release.set()
        if not waiter.done():
            waiter.cancel()
        await asyncio.gather(waiter, return_exceptions=True)
        await _cleanup(manager, coordinator)
