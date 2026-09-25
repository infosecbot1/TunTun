from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.budget import BudgetReconciliationRequest
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
from tuntun_core.services.providers.privacy_admission import (
    RoutePrivacyPermit,
    capture_privacy_permit,
)
from tuntun_core.services.sessions.manager import SessionManager, SessionRejected
from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, TurnCoordinator
from tuntun_testing.fake_clock import FakeClock


class _BudgetFake:
    async def reconcile_turn(
        self,
        request: BudgetReconciliationRequest,
    ) -> tuple[()]:
        del request
        return ()


class _ReachyFake:
    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
        return SafetyReceipt(
            turn_id=turn_id,
            playback_stopped=True,
            motion_stopped=True,
            buffers_cleared=True,
        )


class _GatedReachy(_ReachyFake):
    def __init__(self) -> None:
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
        self.entered.set()
        await self.release.wait()
        return await super().stop_all(turn_id)


class _SafetyBlockingReachy(_ReachyFake):
    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
        return SafetyReceipt(
            turn_id=turn_id,
            playback_stopped=False,
            motion_stopped=True,
            buffers_cleared=True,
        )


def _coordinator(
    authority: PrivacyAuthorityStore | None = None,
    reachy: _ReachyFake | None = None,
) -> TurnCoordinator:
    return TurnCoordinator(
        _BudgetFake(),
        reachy or _ReachyFake(),
        FakeClock(datetime(2026, 9, 21, tzinfo=UTC)),
        privacy_authority=authority,
    )


def _authority() -> PrivacyAuthorityStore:
    authority = PrivacyAuthorityStore(uuid4())
    if authority.is_closed:
        authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    return authority


async def _wait_until_idle(coordinator: TurnCoordinator) -> None:
    for _ in range(1_000):
        if coordinator.active_turn_id() is None:
            return
        await asyncio.sleep(0)
    raise AssertionError("coordinator did not become idle")


@pytest.mark.asyncio
async def test_closed_native_authority_rejects_fresh_session_without_publication() -> None:
    authority = _authority()
    coordinator = _coordinator(authority)
    manager = SessionManager(coordinator)
    authority.close_and_capture()
    turn_id = uuid4()

    try:
        with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
            await manager.open(uuid4(), turn_id)
    finally:
        if coordinator.active_turn_id() == turn_id:
            await coordinator.cancel(turn_id, "privacy")

    assert manager.active is None
    assert coordinator.active_turn_id() is None


@pytest.mark.asyncio
async def test_post_start_native_close_rejects_and_retains_actual_cancellation() -> None:
    authority = _authority()
    coordinator = _coordinator(authority)
    manager = SessionManager(coordinator)
    original_start = coordinator.start
    start_returned = asyncio.Event()

    async def close_after_start(
        turn_id: UUID,
        *,
        privacy_permit: RoutePrivacyPermit | None = None,
    ) -> None:
        await original_start(turn_id, privacy_permit=privacy_permit)
        start_returned.set()
        authority.close_and_capture()

    coordinator.start = close_after_start  # type: ignore[method-assign]
    turn_id = uuid4()

    with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
        await manager.open(uuid4(), turn_id)

    assert start_returned.is_set()
    assert manager.active is None
    assert turn_id not in manager._turn_context_sessions  # noqa: SLF001
    await _wait_until_idle(coordinator)


@pytest.mark.asyncio
async def test_cancelled_capacity_fallback_cannot_orphan_post_start_turn() -> None:
    authority = _authority()
    coordinator = _coordinator(authority)
    manager = SessionManager(coordinator)
    original_start = coordinator.start
    invalidated = asyncio.Event()

    async def close_and_gate_after_start(
        turn_id: UUID,
        *,
        privacy_permit: RoutePrivacyPermit | None = None,
    ) -> None:
        await original_start(turn_id, privacy_permit=privacy_permit)
        await coordinator._lock.acquire()  # noqa: SLF001 - deterministic pre-barrier gate
        authority.close_and_capture()
        invalidated.set()

    coordinator.start = close_and_gate_after_start  # type: ignore[method-assign]
    blocker = asyncio.Event()
    retained = tuple(asyncio.create_task(blocker.wait()) for _ in range(4))
    for task in retained:
        manager._operations[(uuid4(), "finish")] = task  # noqa: SLF001
    turn_id = uuid4()
    request = asyncio.create_task(manager.open(uuid4(), turn_id))

    await asyncio.wait_for(invalidated.wait(), timeout=1)
    await asyncio.sleep(0)
    request.cancel()
    await asyncio.sleep(0)
    request.cancel()
    await asyncio.sleep(0)
    coordinator._lock.release()  # noqa: SLF001 - release before ownership completes
    try:
        with pytest.raises((asyncio.CancelledError, SessionRejected)):
            await request
    finally:
        for task in retained:
            task.cancel()
        await asyncio.gather(*retained, return_exceptions=True)
        manager._operations.clear()  # noqa: SLF001

    await asyncio.wait_for(_wait_until_idle(coordinator), timeout=1)
    assert manager.active is None


@pytest.mark.asyncio
async def test_coordinator_requires_exact_current_permit_from_exact_authority() -> None:
    authority = _authority()
    foreign = _authority()
    coordinator = _coordinator(authority)

    with pytest.raises(PermissionError, match="route_invalidated:privacy"):
        await coordinator.start(uuid4())
    with pytest.raises(PermissionError, match="route_invalidated:privacy"):
        await coordinator.start(uuid4(), privacy_permit=capture_privacy_permit(foreign))
    permit = capture_privacy_permit(authority)
    authority.close_and_capture()
    with pytest.raises(PermissionError, match="route_invalidated:privacy"):
        await coordinator.start(uuid4(), privacy_permit=permit)
    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    with pytest.raises(PermissionError, match="route_invalidated:privacy"):
        await coordinator.start(uuid4(), privacy_permit=permit)

    assert coordinator.active_turn_id() is None


@pytest.mark.asyncio
async def test_unconfigured_coordinator_rejects_unexpected_privacy_permit() -> None:
    authority = _authority()
    coordinator = _coordinator()

    with pytest.raises(PermissionError, match="route_invalidated:privacy"):
        await coordinator.start(uuid4(), privacy_permit=capture_privacy_permit(authority))

    assert coordinator.privacy_authority is None
    assert coordinator.active_turn_id() is None


def test_coordinator_exposes_read_only_exact_privacy_authority() -> None:
    authority = _authority()
    coordinator = _coordinator(authority)

    assert coordinator.privacy_authority is authority
    with pytest.raises(AttributeError):
        coordinator.privacy_authority = None  # type: ignore[misc]
    with pytest.raises(TypeError, match="exact PrivacyAuthorityStore"):
        TurnCoordinator(  # type: ignore[arg-type]
            _BudgetFake(),
            _ReachyFake(),
            FakeClock(datetime(2026, 9, 21, tzinfo=UTC)),
            privacy_authority=object(),
        )


@pytest.mark.asyncio
async def test_reopened_authority_admits_an_independently_fresh_request() -> None:
    authority = _authority()
    coordinator = _coordinator(authority)
    manager = SessionManager(coordinator)
    authority.close_and_capture()
    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())

    admission = await manager.open(uuid4(), uuid4())

    assert manager.active == admission
    await manager.cancel(admission.turn_id, "shutdown")


@pytest.mark.asyncio
async def test_rejected_start_cleanup_is_spawned_outside_manager_lock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    authority = _authority()
    coordinator = _coordinator(authority)
    manager = SessionManager(coordinator)
    original_start = coordinator.start
    original_spawn = manager._spawn_operation  # noqa: SLF001
    lock_states: list[bool] = []

    async def close_after_start(
        turn_id: UUID,
        *,
        privacy_permit: RoutePrivacyPermit | None = None,
    ) -> None:
        await original_start(turn_id, privacy_permit=privacy_permit)
        authority.close_and_capture()

    def observe_spawn(*args: object, **kwargs: object) -> asyncio.Task[object]:
        lock_states.append(manager._lock.locked())  # noqa: SLF001
        return original_spawn(*args, **kwargs)  # type: ignore[return-value]

    coordinator.start = close_after_start  # type: ignore[method-assign]
    monkeypatch.setattr(manager, "_spawn_operation", observe_spawn)

    with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
        await manager.open(uuid4(), uuid4())

    assert lock_states == [False]
    await _wait_until_idle(coordinator)


@pytest.mark.asyncio
async def test_post_denial_retained_cleanup_completes_after_request_is_done() -> None:
    authority = _authority()
    reachy = _GatedReachy()
    coordinator = _coordinator(authority, reachy)
    manager = SessionManager(coordinator)
    original_start = coordinator.start

    async def close_after_start(
        turn_id: UUID,
        *,
        privacy_permit: RoutePrivacyPermit | None = None,
    ) -> None:
        await original_start(turn_id, privacy_permit=privacy_permit)
        authority.close_and_capture()

    coordinator.start = close_after_start  # type: ignore[method-assign]
    request = asyncio.create_task(manager.open(uuid4(), uuid4()))
    await asyncio.wait_for(reachy.entered.wait(), timeout=1)
    assert request.done()
    with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
        await request
    assert coordinator.active_turn_id() is not None

    reachy.release.set()
    await asyncio.wait_for(_wait_until_idle(coordinator), timeout=1)


@pytest.mark.asyncio
async def test_repeated_cancellation_survives_both_factory_failure_until_safety_owned(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    authority = _authority()
    coordinator = _coordinator(authority)
    manager = SessionManager(coordinator)
    original_start = coordinator.start
    invalidated = asyncio.Event()

    def fail_create_task(coroutine: object, *, name: str | None = None) -> None:
        del coroutine, name
        raise RuntimeError("create_task unavailable")

    def fail_direct_task(
        coroutine: object,
        *,
        loop: asyncio.AbstractEventLoop,
        name: str | None = None,
    ) -> None:
        del coroutine, loop, name
        raise RuntimeError("Task unavailable")

    async def close_gate_and_disable_factories(
        turn_id: UUID,
        *,
        privacy_permit: RoutePrivacyPermit | None = None,
    ) -> None:
        await original_start(turn_id, privacy_permit=privacy_permit)
        await coordinator._lock.acquire()  # noqa: SLF001 - deterministic pre-barrier gate
        authority.close_and_capture()
        monkeypatch.setattr(asyncio, "create_task", fail_create_task)
        monkeypatch.setattr(asyncio, "Task", fail_direct_task)
        invalidated.set()

    coordinator.start = close_gate_and_disable_factories  # type: ignore[method-assign]
    turn_id = uuid4()
    request = asyncio.create_task(manager.open(uuid4(), turn_id))

    await asyncio.wait_for(invalidated.wait(), timeout=1)
    await asyncio.sleep(0)
    request.cancel()
    await asyncio.sleep(0)
    request.cancel()
    await asyncio.sleep(0)
    coordinator._lock.release()  # noqa: SLF001 - release before ownership completes
    try:
        with pytest.raises(asyncio.CancelledError):
            await request
    finally:
        monkeypatch.undo()

    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
    assert coordinator.active_turn_id() == turn_id
    assert "SafetyBlockedError" in coordinator.health.detached_barrier_errors


@pytest.mark.asyncio
async def test_rejected_start_manager_task_factory_failure_uses_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    authority = _authority()
    coordinator = _coordinator(authority)
    manager = SessionManager(coordinator)
    original_start = coordinator.start
    real_create_task = asyncio.create_task
    failed = False

    async def close_after_start(
        turn_id: UUID,
        *,
        privacy_permit: RoutePrivacyPermit | None = None,
    ) -> None:
        await original_start(turn_id, privacy_permit=privacy_permit)
        authority.close_and_capture()

    def fail_rejected_start_once(
        coroutine: object,
        *,
        name: str | None = None,
    ) -> asyncio.Task[object]:
        nonlocal failed
        if not failed and name is not None and name.startswith("session_rejected_start:"):
            failed = True
            raise RuntimeError("injected task factory failure")
        return real_create_task(coroutine, name=name)  # type: ignore[arg-type]

    coordinator.start = close_after_start  # type: ignore[method-assign]
    monkeypatch.setattr(asyncio, "create_task", fail_rejected_start_once)

    with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
        await manager.open(uuid4(), uuid4())

    await _wait_until_idle(coordinator)
    assert coordinator.health.task_factory_failure_points == ("session_rejected_start",)


@pytest.mark.asyncio
async def test_rejected_start_both_task_factories_unavailable_latches_safety(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    authority = _authority()
    coordinator = _coordinator(authority)
    manager = SessionManager(coordinator)
    original_start = coordinator.start

    def fail_create_task(coroutine: object, *, name: str | None = None) -> None:
        del coroutine, name
        raise RuntimeError("create_task unavailable")

    def fail_direct_task(
        coroutine: object,
        *,
        loop: asyncio.AbstractEventLoop,
        name: str | None = None,
    ) -> None:
        del coroutine, loop, name
        raise RuntimeError("Task unavailable")

    async def close_and_disable_factories(
        turn_id: UUID,
        *,
        privacy_permit: RoutePrivacyPermit | None = None,
    ) -> None:
        await original_start(turn_id, privacy_permit=privacy_permit)
        authority.close_and_capture()
        monkeypatch.setattr(asyncio, "create_task", fail_create_task)
        monkeypatch.setattr(asyncio, "Task", fail_direct_task)

    coordinator.start = close_and_disable_factories  # type: ignore[method-assign]

    with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
        await manager.open(uuid4(), uuid4())
    monkeypatch.undo()

    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
    assert coordinator.active_turn_id() is not None
    assert "SafetyBlockedError" in coordinator.health.detached_barrier_errors


@pytest.mark.asyncio
async def test_rejected_start_physical_safety_failure_is_observed_without_publication() -> None:
    authority = _authority()
    coordinator = _coordinator(authority, _SafetyBlockingReachy())
    manager = SessionManager(coordinator)
    original_start = coordinator.start

    async def close_after_start(
        turn_id: UUID,
        *,
        privacy_permit: RoutePrivacyPermit | None = None,
    ) -> None:
        await original_start(turn_id, privacy_permit=privacy_permit)
        authority.close_and_capture()

    coordinator.start = close_after_start  # type: ignore[method-assign]

    with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
        await manager.open(uuid4(), uuid4())
    for _ in range(1_000):
        if coordinator.state is CoordinatorState.SAFETY_BLOCKED:
            break
        await asyncio.sleep(0)

    assert manager.active is None
    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
    assert coordinator.active_turn_id() is not None
