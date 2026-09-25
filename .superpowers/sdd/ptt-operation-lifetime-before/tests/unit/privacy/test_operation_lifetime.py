from __future__ import annotations

import asyncio
from uuid import uuid4

import pytest
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
from tuntun_core.services.privacy.operation_lifetime import (
    CoverageFaultCode,
    PrivacyOperationTracker,
)
from tuntun_core.services.providers.privacy_admission import (
    RoutePrivacyPermit,
    capture_privacy_permit,
)


def admit(tracker: PrivacyOperationTracker):
    return tracker.admit_turn(
        household_id=uuid4(), turn_id=uuid4(), permit=capture_privacy_permit(tracker.authority)
    )


@pytest.mark.asyncio
async def test_lexical_finish_does_not_join_surrounding_task() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    drain = tracker.seal_turn(binding)
    with pytest.raises(RuntimeError, match="operation_self_join"):
        drain.require_not_joining(asyncio.current_task())
    with pytest.raises(RuntimeError):
        drain.require_drained()
    lease.finish_body()
    lease.finish_body()
    drain.require_drained()
    tracker.retire_turn(binding)
    with pytest.raises(RuntimeError):
        tracker.enter(binding)


@pytest.mark.asyncio
async def test_native_exact_pair_stale_foreign_and_fresh_reopen() -> None:
    authority = PrivacyAuthorityStore(uuid4())
    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    tracker = PrivacyOperationTracker(authority)
    with pytest.raises((TypeError, PermissionError)):
        tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=None)
    permit = capture_privacy_permit(authority)
    with pytest.raises((TypeError, PermissionError)):
        PrivacyOperationTracker(None).admit_turn(
            household_id=uuid4(), turn_id=uuid4(), permit=permit
        )
    foreign = PrivacyAuthorityStore(uuid4())
    foreign.reopen_after_verified_owner(foreign.observe_closed_for_verified_owner())
    with pytest.raises((TypeError, PermissionError)):
        tracker.admit_turn(
            household_id=uuid4(), turn_id=uuid4(), permit=capture_privacy_permit(foreign)
        )
    binding = admit(tracker)
    lease = tracker.enter(binding)
    lease.suspend_body()
    authority.close_and_capture()
    with pytest.raises(PermissionError):
        tracker.enter(binding)
    with pytest.raises(PermissionError):
        lease.require_active()
    drain = tracker.seal_turn(binding)

    async def cleanup() -> None:
        lease.resume_body()
        lease.finish_body()

    await asyncio.create_task(cleanup())
    drain.require_drained()
    tracker.retire_turn(binding)
    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    with pytest.raises(PermissionError):
        tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=permit)
    fresh = admit(tracker)
    with pytest.raises(RuntimeError):
        tracker.enter(binding)
    tracker.enter(fresh).finish_body()


@pytest.mark.asyncio
async def test_limits_are_clean_and_history_does_not_grow() -> None:
    tracker = PrivacyOperationTracker(None)
    for _ in range(100):
        binding = admit(tracker)
        with pytest.raises(RuntimeError):
            admit(tracker)
        leases = [tracker.enter(binding) for _ in range(16)]
        with pytest.raises(RuntimeError):
            tracker.enter(binding)
        drain = tracker.seal_turn(binding)
        for lease in leases:
            lease.finish_body()
        drain.require_drained()
        tracker.retire_turn(binding)
    assert not tracker._turns
    assert not tracker._entries


@pytest.mark.asyncio
async def test_waiter_timeout_cancel_and_capacity_do_not_erase_work() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    lease.suspend_body()
    drain = tracker.seal_turn(binding)
    loop = asyncio.get_running_loop()
    with pytest.raises(TimeoutError):
        await drain.wait(deadline=loop.time() - 1)
    ready = [asyncio.Event() for _ in range(4)]

    async def wait(index: int) -> None:
        ready[index].set()
        await drain.wait(deadline=loop.time() + 30)

    waiters = [asyncio.create_task(wait(index)) for index in range(4)]
    for event in ready:
        await event.wait()
    with pytest.raises(RuntimeError, match="capacity"):
        await drain.wait(deadline=loop.time() + 30)
    waiters[0].cancel()
    with pytest.raises(asyncio.CancelledError):
        await waiters[0]
    with pytest.raises(RuntimeError):
        drain.require_drained()
    lease.resume_body()
    lease.finish_body()
    await asyncio.gather(*waiters[1:])
    drain.require_drained()
    assert not tracker._waiters


@pytest.mark.asyncio
async def test_owner_exit_is_sticky_even_after_cleanup_at_zero() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)

    async def leave_open():
        return tracker.enter(binding)

    lease = await asyncio.create_task(leave_open())
    lease.finish_body()
    with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
        tracker.seal_turn(binding).require_drained()
    assert tracker._fault is CoverageFaultCode.OWNER_EXIT_WITH_OPEN_BODY
    with pytest.raises(RuntimeError):
        tracker.enter(binding)


@pytest.mark.asyncio
async def test_stale_callback_cannot_fault_resumed_execution() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)

    async def source():
        lease = tracker.enter(binding)
        entry = tracker._entries[id(lease)]
        callback = entry.callback
        task = asyncio.current_task()
        lease.suspend_body()
        return lease, callback, task

    lease, callback, old_task = await asyncio.create_task(source())
    lease.resume_body()
    assert callback is not None
    callback(old_task)
    lease.require_active()
    lease.finish_body()
    tracker.seal_turn(binding).require_drained()


@pytest.mark.asyncio
async def test_sticky_closed_fault_and_foreign_identity() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    with pytest.raises(RuntimeError):
        PrivacyOperationTracker(None).enter(binding)
    lease = tracker.enter(binding)
    drain = tracker.seal_turn(binding)
    tracker.coverage_failed(code=CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
    lease.finish_body()
    with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
        drain.require_drained()
    for _ in range(1000):
        tracker.coverage_failed(code=CoverageFaultCode.CALLBACK_REGISTRATION)
    assert tracker._fault_count <= 255
    with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
        tracker.retire_turn(binding)


@pytest.mark.asyncio
async def test_cross_thread_loop_rejected() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)

    async def foreign() -> None:
        with pytest.raises(RuntimeError, match="affinity"):
            tracker.enter(binding)

    await asyncio.to_thread(lambda: asyncio.run(foreign()))
    tracker.enter(binding).finish_body()


@pytest.mark.asyncio
async def test_unknown_turn_and_sealed_retry_rejected() -> None:
    tracker = PrivacyOperationTracker(None)
    household, turn = uuid4(), uuid4()
    with pytest.raises(RuntimeError):
        tracker.require_active_turn(household_id=household, turn_id=turn)
    binding = tracker.admit_turn(household_id=household, turn_id=turn, permit=None)
    assert tracker.require_active_turn(household_id=household, turn_id=turn) is binding
    with pytest.raises(RuntimeError):
        tracker.require_active_turn(household_id=uuid4(), turn_id=turn)
    lease = tracker.enter(binding)
    tracker.seal_turn(binding)
    with pytest.raises(RuntimeError):
        lease.require_active()
    lease.finish_body()


@pytest.mark.asyncio
async def test_callback_rejection_poisoned_even_with_rollback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)

    def reject(*args: object) -> None:
        raise RuntimeError("synthetic registration rejection")

    monkeypatch.setattr(tracker, "_install_exit_callback", reject)
    with pytest.raises(RuntimeError, match="callback_registration"):
        tracker.enter(binding)
    assert not tracker._entries
    with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
        tracker.seal_turn(binding).require_drained()
    assert tracker._fault is CoverageFaultCode.CALLBACK_REGISTRATION


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", [False, True])
async def test_native_close_during_insert_rolls_back_admission(
    monkeypatch: pytest.MonkeyPatch, operation: bool
) -> None:
    authority = PrivacyAuthorityStore(uuid4())
    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    tracker = PrivacyOperationTracker(authority)
    permit = capture_privacy_permit(authority)
    binding = admit(tracker) if operation else None
    original = RoutePrivacyPermit.require_current
    calls = 0

    def close_after_first_check(self: RoutePrivacyPermit) -> None:
        nonlocal calls
        calls += 1
        if calls == 2:
            authority.close_and_capture()
        original(self)

    monkeypatch.setattr(RoutePrivacyPermit, "require_current", close_after_first_check)
    with pytest.raises(PermissionError):
        if binding is not None:
            tracker.enter(binding)
        else:
            tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=permit)
    assert not tracker._entries
    assert len(tracker._turns) == int(operation)
    assert tracker._fault is None


def test_same_thread_different_loop_rejected() -> None:
    tracker = PrivacyOperationTracker(None)

    async def first() -> None:
        admit(tracker)

    async def second() -> None:
        with pytest.raises(RuntimeError, match="affinity"):
            admit(tracker)

    asyncio.run(first())
    asyncio.run(second())


@pytest.mark.asyncio
async def test_real_generator_migrates_then_closes_after_seal() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)

    async def source():
        lease = tracker.enter(binding)
        try:
            lease.suspend_body()
            try:
                yield 1
            finally:
                lease.resume_body()
        finally:
            lease.finish_body()

    stream = source()
    assert not tracker._entries
    assert await asyncio.create_task(anext(stream)) == 1
    drain = tracker.seal_turn(binding)
    with pytest.raises(RuntimeError, match="pending"):
        drain.require_drained()
    await asyncio.create_task(stream.aclose())
    drain.require_drained()
    tracker.retire_turn(binding)


@pytest.mark.asyncio
async def test_woken_waiter_rechecks_fault_even_after_empty() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    lease.suspend_body()
    drain = tracker.seal_turn(binding)
    waiting = asyncio.Event()

    async def wait() -> None:
        waiting.set()
        await drain.wait(deadline=asyncio.get_running_loop().time() + 30)

    waiter = asyncio.create_task(wait())
    await waiting.wait()
    lease.resume_body()
    lease.finish_body()
    tracker.coverage_failed(code=CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
    with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
        await waiter
    assert not tracker._waiters


@pytest.mark.parametrize(
    "options",
    [
        {"max_turns": 17},
        {"max_operations": 257},
        {"max_waiters": 17},
        {"max_turns": True},
        {"max_operations": 0},
        {"max_waiters": -1},
    ],
)
def test_configuration_is_exact_positive_and_bounded(options) -> None:
    with pytest.raises(ValueError):
        PrivacyOperationTracker(None, **options)


@pytest.mark.asyncio
@pytest.mark.parametrize("deadline", [True, "later", None, float("nan"), float("inf")])
async def test_deadline_is_finite_numeric(deadline) -> None:
    tracker = PrivacyOperationTracker(None)
    drain = tracker.seal_turn(admit(tracker))
    with pytest.raises((ValueError, TypeError)):
        await drain.wait(deadline=deadline)


@pytest.mark.asyncio
async def test_fault_has_single_public_error_and_private_first_code() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    tracker.coverage_failed(code=CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
    tracker.coverage_failed(code=CoverageFaultCode.CALLBACK_REGISTRATION)
    with pytest.raises(RuntimeError, match="^operation_coverage_unproven$"):
        tracker.seal_turn(binding).require_drained()
    assert tracker._fault is CoverageFaultCode.SOURCE_CLOSE_UNPROVEN


@pytest.mark.asyncio
async def test_other_live_task_cannot_finish_active_body() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)

    async def foreign_finish() -> None:
        with pytest.raises(RuntimeError, match="operation_execution_owner"):
            lease.finish_body()

    await asyncio.create_task(foreign_finish())
    lease.require_active()
    lease.finish_body()
    tracker.seal_turn(binding).require_drained()


@pytest.mark.asyncio
async def test_suspended_body_requires_resume_before_finish() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    lease.suspend_body()
    with pytest.raises(RuntimeError, match="operation_execution_owner"):
        lease.finish_body()
    lease.resume_body()
    lease.finish_body()


@pytest.mark.asyncio
async def test_cancelled_waiter_rechecks_coverage_before_qualifying_failure() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    lease.suspend_body()
    drain = tracker.seal_turn(binding)
    ready = asyncio.Event()

    async def wait() -> None:
        ready.set()
        await drain.wait(deadline=asyncio.get_running_loop().time() + 30)

    waiter = asyncio.create_task(wait())
    await ready.wait()
    waiter.cancel()
    tracker.coverage_failed(code=CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
    with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
        await waiter
    assert not tracker._waiters
    lease.resume_body()
    lease.finish_body()
