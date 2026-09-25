from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from tuntun_core.domain.conversation import TurnEvent, TurnState, transition
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
from tuntun_core.services.privacy.operation_lifetime import (
    CoverageFaultCode,
    PrivacyOperationTracker,
    TurnDrain,
)
from tuntun_core.services.sessions.manager import SessionManager
from tuntun_core.services.sessions.turn_coordinator import (
    CoordinatorState,
    SafetyBlockedError,
    TurnCoordinator,
)
from tuntun_testing.fake_clock import FakeClock

from tests.integration.test_native_session_admission import _authority
from tests.integration.test_turn_cancellation import _BudgetFake, _ReachyFake


async def _event(event: asyncio.Event) -> None:
    async with asyncio.timeout(5.0):
        await event.wait()


def _composition(*, timeout: float = 1.0, recovery=None):
    tracker = PrivacyOperationTracker(None)
    budget = _BudgetFake()
    reachy = _ReachyFake()
    coordinator = TurnCoordinator(
        budget,
        reachy,
        FakeClock(datetime(2026, 9, 21, tzinfo=UTC)),
        operations=tracker,
        owner_recovery=recovery,
        tracked_join_timeout=timeout,
    )
    return tracker, budget, reachy, coordinator, SessionManager(coordinator)


@pytest.mark.asyncio
@pytest.mark.parametrize("normal_finish", (False, True))
async def test_actual_session_waits_for_unregistered_lexical_body(
    normal_finish: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    tracker, budget, reachy, coordinator, sessions = _composition()
    household, turn = uuid4(), uuid4()
    await sessions.open(household, turn)
    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
    entered, release, waiting = asyncio.Event(), asyncio.Event(), asyncio.Event()
    original_wait = TurnDrain.wait

    async def observed_wait(drain: TurnDrain, *, deadline: float) -> None:
        waiting.set()
        await original_wait(drain, deadline=deadline)

    monkeypatch.setattr(TurnDrain, "wait", observed_wait)

    async def body() -> None:
        lease = tracker.enter(binding)
        try:
            entered.set()
            await release.wait()
        finally:
            lease.finish_body()

    work = asyncio.create_task(body())
    completion = None
    try:
        await _event(entered)
        completion = asyncio.create_task(
            sessions.finish(turn) if normal_finish else sessions.cancel(turn, "privacy")
        )
        await _event(waiting)
        assert reachy.stopped_turns == [turn]
        assert not work.done() and not completion.done()
        assert coordinator.state is CoordinatorState.CANCELLING
        assert not budget.reconciliations
        with pytest.raises(RuntimeError, match="operation_turn_sealed"):
            tracker.enter(binding)
        release.set()
        async with asyncio.timeout(5.0):
            await asyncio.gather(work, completion)
        assert len(budget.reconciliations) == 1
        assert coordinator.state is CoordinatorState.IDLE
        assert sessions.active is None
        with pytest.raises(RuntimeError, match="operation_invalid_binding"):
            tracker.enter(binding)
        # A retired binding does not consume the singleton's next admission slot.
        next_turn = uuid4()
        await sessions.open(household, next_turn)
        assert await sessions.finish(next_turn)
    finally:
        release.set()
        tasks = [work] if completion is None else [work, completion]
        async with asyncio.timeout(5.0):
            await asyncio.gather(*tasks, return_exceptions=True)


@pytest.mark.asyncio
@pytest.mark.parametrize("manager", (False, True))
@pytest.mark.parametrize("normal_finish", (False, True))
async def test_original_operation_requester_cannot_join_itself(
    manager: bool, normal_finish: bool
) -> None:
    tracker, budget, reachy, coordinator, sessions = _composition()
    household, turn = uuid4(), uuid4()
    await sessions.open(household, turn)
    lease = tracker.enter(tracker.require_active_turn(household_id=household, turn_id=turn))
    owner = sessions if manager else coordinator
    try:
        with pytest.raises(RuntimeError, match="operation_self_join"):
            if normal_finish:
                await owner.finish(turn)
            else:
                await owner.cancel(turn, "privacy")
        assert coordinator.state is CoordinatorState.ACTIVE
        assert sessions.inflight_operation_count == 0
        assert not budget.reconciliations and not reachy.stopped_turns
    finally:
        lease.finish_body()
    assert await sessions.finish(turn)


@pytest.mark.asyncio
async def test_requester_check_also_precedes_existing_manager_operation_await(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tracker, budget, _, coordinator, sessions = _composition()
    household, turn = uuid4(), uuid4()
    await sessions.open(household, turn)
    lease = tracker.enter(tracker.require_active_turn(household_id=household, turn_id=turn))
    waiting = asyncio.Event()
    original_wait = TurnDrain.wait

    async def observed_wait(drain: TurnDrain, *, deadline: float) -> None:
        waiting.set()
        await original_wait(drain, deadline=deadline)

    monkeypatch.setattr(TurnDrain, "wait", observed_wait)
    cancellation = asyncio.create_task(sessions.cancel(turn, "privacy"))
    try:
        await _event(waiting)
        assert sessions.inflight_operation_count == 1
        with pytest.raises(RuntimeError, match="operation_self_join"):
            await sessions.cancel(turn, "privacy")
        with pytest.raises(RuntimeError, match="operation_self_join"):
            await sessions.finish(turn)
        assert not budget.reconciliations
        assert not cancellation.done()
    finally:
        lease.finish_body()
        async with asyncio.timeout(5.0):
            await cancellation
    assert coordinator.state is CoordinatorState.IDLE


@pytest.mark.asyncio
async def test_timeout_retains_turn_until_actual_body_finishes_and_owner_recovers() -> None:
    proof = object()

    class Recovery:
        async def require_fresh_local_owner(self, supplied, *, action, turn_id) -> None:
            assert supplied is proof and action == "turn.safety_recover" and turn_id == turn

    tracker, budget, _, coordinator, sessions = _composition(timeout=0.01, recovery=Recovery())
    household, turn = uuid4(), uuid4()
    await sessions.open(household, turn)
    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
    entered, release = asyncio.Event(), asyncio.Event()

    async def body() -> None:
        lease = tracker.enter(binding)
        try:
            entered.set()
            await release.wait()
        finally:
            lease.finish_body()

    work = asyncio.create_task(body())
    try:
        await _event(entered)
        with pytest.raises(SafetyBlockedError, match="provider_operations_unproven"):
            await sessions.cancel(turn, "privacy")
        assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
        assert not work.done() and not budget.reconciliations
        assert coordinator.is_current(turn)
        release.set()
        await work
        await coordinator.recover_safety_block(turn, proof)
        assert len(budget.reconciliations) == 1
        assert coordinator.state is CoordinatorState.IDLE
    finally:
        release.set()
        async with asyncio.timeout(5.0):
            await asyncio.gather(work, return_exceptions=True)


@pytest.mark.asyncio
async def test_coverage_fault_at_known_zero_never_allows_budget_scan() -> None:
    tracker, budget, reachy, coordinator, sessions = _composition()
    household, turn = uuid4(), uuid4()
    await sessions.open(household, turn)
    lease = tracker.enter(tracker.require_active_turn(household_id=household, turn_id=turn))
    tracker.coverage_failed(code=CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
    lease.finish_body()
    with pytest.raises(SafetyBlockedError, match="provider_operations_unproven"):
        await sessions.cancel(turn, "privacy")
    assert reachy.stopped_turns == [turn]
    assert not budget.reconciliations
    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED


def test_coordinator_rejects_foreign_native_tracker() -> None:
    authority, foreign = PrivacyAuthorityStore(uuid4()), PrivacyAuthorityStore(uuid4())
    with pytest.raises(TypeError, match="operation_privacy_authority_mismatch"):
        TurnCoordinator(
            _BudgetFake(),
            _ReachyFake(),
            FakeClock(datetime(2026, 9, 21, tzinfo=UTC)),
            privacy_authority=authority,
            operations=PrivacyOperationTracker(foreign),
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("normal_finish", (False, True))
async def test_cancelled_manager_waiter_leaves_operation_barrier_owned(
    normal_finish: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    tracker, budget, _, coordinator, sessions = _composition()
    household, turn = uuid4(), uuid4()
    await sessions.open(household, turn)
    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
    entered, release, waiting = asyncio.Event(), asyncio.Event(), asyncio.Event()
    original_wait = TurnDrain.wait

    async def observed_wait(drain: TurnDrain, *, deadline: float) -> None:
        waiting.set()
        await original_wait(drain, deadline=deadline)

    monkeypatch.setattr(TurnDrain, "wait", observed_wait)

    async def body() -> None:
        lease = tracker.enter(binding)
        try:
            entered.set()
            await release.wait()
        finally:
            lease.finish_body()

    work = asyncio.create_task(body())
    completion = None
    owned = ()
    try:
        await _event(entered)
        completion = asyncio.create_task(
            sessions.finish(turn) if normal_finish else sessions.cancel(turn, "privacy")
        )
        await _event(waiting)
        owned = tuple(sessions._operations.values())
        assert len(owned) == 1
        completion.cancel()
        with pytest.raises(asyncio.CancelledError):
            await completion
        assert not owned[0].done() and not work.done()
        assert coordinator.state is CoordinatorState.CANCELLING
        assert not budget.reconciliations
        release.set()
        async with asyncio.timeout(5.0):
            await asyncio.gather(work, *owned)
        assert coordinator.state is CoordinatorState.IDLE
        assert sessions.active is None
        assert len(budget.reconciliations) == 1
    finally:
        release.set()
        tasks = [work, *owned]
        if completion is not None:
            tasks.append(completion)
        async with asyncio.timeout(5.0):
            await asyncio.gather(*tasks, return_exceptions=True)


@pytest.mark.asyncio
@pytest.mark.parametrize("native_change", ("unchanged", "closed", "reopened"))
async def test_tracked_deferred_admission_keeps_exact_household_and_original_native_permit(
    native_change: str,
) -> None:
    authority = _authority()
    tracker = PrivacyOperationTracker(authority)
    coordinator = TurnCoordinator(
        _BudgetFake(),
        _ReachyFake(),
        FakeClock(datetime(2026, 9, 21, tzinfo=UTC)),
        privacy_authority=authority,
        operations=tracker,
    )
    sessions = SessionManager(coordinator)
    household, turn, deferred = uuid4(), uuid4(), uuid4()
    await sessions.open(household, turn)
    try:
        assert await sessions.queue_deferred_wake_from_transition(
            transition(TurnState.SPEAKING, TurnEvent.WAKE),
            active_turn_id=turn,
            household_id=household,
            deferred_turn_id=deferred,
        )
        if native_change != "unchanged":
            authority.close_and_capture()
        if native_change == "reopened":
            authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
        assert await sessions.finish(turn)
        if native_change == "unchanged":
            binding = tracker.require_active_turn(household_id=household, turn_id=deferred)
            lease = tracker.enter(binding)
            lease.finish_body()
            with pytest.raises(RuntimeError, match="operation_unknown_turn"):
                tracker.require_active_turn(household_id=uuid4(), turn_id=deferred)
        else:
            assert coordinator.state is CoordinatorState.IDLE
            assert sessions.active is None and sessions.deferred_wake is None
            with pytest.raises(RuntimeError, match="operation_unknown_turn"):
                tracker.require_active_turn(household_id=household, turn_id=deferred)
            if authority.is_closed:
                authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
            fresh = uuid4()
            await sessions.open(household, fresh)
            binding = tracker.require_active_turn(household_id=household, turn_id=fresh)
            lease = tracker.enter(binding)
            lease.finish_body()
    finally:
        active = coordinator.active_turn_id()
        if active is not None:
            await sessions.cancel(active, "shutdown")
