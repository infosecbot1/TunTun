from __future__ import annotations

import asyncio
from contextvars import ContextVar, copy_context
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
async def test_retained_future_keeps_closed_body_pending():
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    future = asyncio.get_running_loop().create_future()
    ticket = lease.attachments.retain(future, completion=True)
    drain = tracker.seal_turn(binding)
    lease.finish_body()
    with pytest.raises(RuntimeError, match="operation_pending"):
        drain.require_drained()
    future.set_result(None)
    with pytest.raises(RuntimeError, match="operation_pending"):
        drain.require_drained()
    assert ticket is not None
    ticket.finish(lambda scoped: None)
    await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
    tracker.retire_turn(binding)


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


@pytest.mark.asyncio
async def test_retained_completion_attaches_blocked_descendant_after_body_finish() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    future = asyncio.get_running_loop().create_future()
    ticket = lease.attachments.retain(future, completion=True)
    gate = asyncio.Event()
    child = asyncio.create_task(gate.wait())
    drain = tracker.seal_turn(binding)
    lease.finish_body()
    future.set_result(None)
    assert ticket is not None
    ticket.finish(lambda scoped: scoped.retain(child))
    with pytest.raises(RuntimeError, match="operation_pending"):
        drain.require_drained()
    gate.set()
    await child
    await drain.wait(deadline=asyncio.get_running_loop().time() + 1)


@pytest.mark.asyncio
async def test_retained_duplicate_already_done_has_distinct_tickets() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    future = asyncio.get_running_loop().create_future()
    future.set_result(None)
    first = lease.attachments.retain(future, completion=True)
    second = lease.attachments.retain(future, completion=True)
    assert first is not None and second is not None and first is not second
    assert len(tracker._entries[id(lease)].retained) == 1
    drain = tracker.seal_turn(binding)
    lease.finish_body()
    first.finish(lambda scoped: None)
    with pytest.raises(RuntimeError, match="operation_pending"):
        drain.require_drained()
    second.finish(lambda scoped: None)
    drain.require_drained()


@pytest.mark.asyncio
async def test_retained_ordinary_capability_follows_body_task_migration() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    attachments = lease.attachments
    assert attachments is lease.attachments
    lease.suspend_body()
    future = asyncio.get_running_loop().create_future()

    async def resume() -> None:
        lease.resume_body()
        assert attachments.retain(future) is None
        lease.finish_body()

    await asyncio.create_task(resume())
    future.set_result(None)
    await tracker.seal_turn(binding).wait(deadline=asyncio.get_running_loop().time() + 1)
    for action in (lease.resume_body, lease.suspend_body):
        with pytest.raises(RuntimeError):
            action()


@pytest.mark.asyncio
async def test_retained_live_task_can_attach_after_seal_and_cannot_join_itself() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    gate = asyncio.Event()
    future = asyncio.get_running_loop().create_future()
    drain = tracker.seal_turn(binding)

    async def child() -> None:
        await gate.wait()
        with pytest.raises(RuntimeError, match="operation_self_join"):
            drain.require_not_joining(asyncio.current_task())
        with pytest.raises(RuntimeError, match="operation_self_join"):
            await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
        lease.attachments.retain(future)

    task = asyncio.create_task(child())
    lease.attachments.retain(task)
    lease.finish_body()
    drain.require_not_joining(asyncio.current_task())
    gate.set()
    await task
    with pytest.raises(RuntimeError, match="operation_pending"):
        drain.require_drained()
    future.set_result(None)
    await drain.wait(deadline=asyncio.get_running_loop().time() + 1)


@pytest.mark.asyncio
@pytest.mark.parametrize("plain_parent", [False, True])
async def test_retained_unrelated_task_or_callback_has_no_authority(plain_parent) -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    future = asyncio.get_running_loop().create_future()
    parent = asyncio.get_running_loop().create_future()
    lease.attachments.retain(parent)
    lease.finish_body()
    observed = asyncio.get_running_loop().create_future()

    def unauthorized() -> None:
        try:
            with pytest.raises(RuntimeError, match="operation_attachment_owner"):
                lease.attachments.retain(future)
        except BaseException as exc:
            observed.set_exception(exc)
        else:
            observed.set_result(None)

    async def unrelated() -> None:
        unauthorized()

    if plain_parent:
        parent.add_done_callback(lambda done: unauthorized())
        parent.set_result(None)
    else:
        await asyncio.create_task(unrelated())
        parent.set_result(None)
    await observed
    assert tracker._fault is CoverageFaultCode.ATTACHMENT_FAILED
    future.cancel()


@pytest.mark.asyncio
async def test_retained_dead_task_cannot_authorize_callback_descendants() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    gate = asyncio.Event()
    task = asyncio.create_task(gate.wait())
    lease.attachments.retain(task, completion=True)
    lease.finish_body()
    gate.set()
    await task
    with pytest.raises(RuntimeError, match="operation_attachment_owner"):
        lease.attachments.retain(asyncio.get_running_loop().create_future())
    assert tracker._fault is CoverageFaultCode.ATTACHMENT_FAILED


@pytest.mark.asyncio
async def test_retained_processor_scope_is_distinct_and_expires() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    future = asyncio.get_running_loop().create_future()
    ticket = lease.attachments.retain(future, completion=True)
    scopes = []
    future.set_result(None)
    assert ticket is not None
    ticket.finish(lambda scoped: scopes.append(scoped))
    assert scopes[0] is not lease.attachments
    with pytest.raises(RuntimeError, match="operation_attachment_owner"):
        scopes[0].retain(asyncio.get_running_loop().create_future())
    lease.finish_body()
    assert tracker._fault is CoverageFaultCode.ATTACHMENT_FAILED


@pytest.mark.asyncio
async def test_retained_ticket_replay_never_runs_processor_twice() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    future = asyncio.get_running_loop().create_future()
    ticket = lease.attachments.retain(future, completion=True)
    future.set_result(None)
    count = []
    assert ticket is not None
    ticket.finish(lambda scoped: count.append(1))
    with pytest.raises(RuntimeError):
        ticket.finish(lambda scoped: count.append(2))
    assert count == [1]
    lease.finish_body()
    with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
        tracker.seal_turn(binding).require_drained()


@pytest.mark.asyncio
async def test_retained_ticket_cannot_process_pending_future() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    future = asyncio.get_running_loop().create_future()
    ticket = lease.attachments.retain(future, completion=True)
    count = []
    assert ticket is not None
    with pytest.raises(RuntimeError):
        ticket.finish(lambda scoped: count.append(1))
    assert not count
    assert tracker._fault is CoverageFaultCode.COMPLETION_PROCESSING_FAILED
    future.set_result(None)
    ticket.finish(lambda scoped: count.append(1))
    lease.finish_body()
    assert not tracker._entries


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["raises", "coroutine", "future", "value"])
async def test_retained_processor_failure_preserves_record_and_ticket(kind) -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    future = asyncio.get_running_loop().create_future()
    ticket = lease.attachments.retain(future, completion=True)
    future.set_result(None)
    lease.finish_body()

    async def work() -> None:
        pass

    returned = work() if kind == "coroutine" else future if kind == "future" else 3
    calls = []

    def process(scoped):
        calls.append(1)
        if kind == "raises":
            raise ValueError("synthetic processor failure")
        return returned

    assert ticket is not None
    try:
        with pytest.raises((RuntimeError, ValueError)):
            ticket.finish(process)
        assert tracker._fault is CoverageFaultCode.COMPLETION_PROCESSING_FAILED
        assert len(tracker._entries[id(lease)].retained) == 1
        with pytest.raises(RuntimeError):
            ticket.finish(process)
        assert calls == [1]
        with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
            tracker.seal_turn(binding).require_drained()
    finally:
        if kind == "coroutine":
            returned.close()


@pytest.mark.asyncio
async def test_retained_base_descriptors_bypass_future_hooks_and_do_not_read_result() -> None:
    class HookedFuture(asyncio.Future):
        __hash__ = None

        def __eq__(self, other):
            raise AssertionError("equality hook")

        def get_loop(self):
            raise AssertionError("get_loop hook")

        def done(self):
            raise AssertionError("done hook")

        def add_done_callback(self, *args, **kwargs):
            raise AssertionError("add_done_callback hook")

        def remove_done_callback(self, *args, **kwargs):
            raise AssertionError("remove_done_callback hook")

        def result(self):
            raise AssertionError("result consumption")

        def exception(self):
            raise AssertionError("exception consumption")

    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    future = HookedFuture()
    ticket = lease.attachments.retain(future, completion=True)
    lease.attachments.retain(future)
    future.set_result(None)
    lease.finish_body()
    assert ticket is not None
    ticket.finish(lambda scoped: None)
    tracker.seal_turn(binding).require_drained()


@pytest.mark.asyncio
async def test_retained_callback_wrong_owner_cannot_release_record() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    future = asyncio.get_running_loop().create_future()
    lease.attachments.retain(future)
    record = tracker._entries[id(lease)].retained[id(future)]
    assert record.callback is not None
    wrong = asyncio.get_running_loop().create_future()
    wrong.set_result(None)
    record.callback(wrong)
    assert len(tracker._entries[id(lease)].retained) == 1
    assert tracker._fault is CoverageFaultCode.ATTACHMENT_FAILED
    future.set_result(None)
    lease.finish_body()
    await asyncio.sleep(0)
    assert not tracker._entries


@pytest.mark.asyncio
async def test_retained_callback_registration_failure_keeps_inserted_record(monkeypatch) -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    future = asyncio.get_running_loop().create_future()

    def reject(*args):
        raise RuntimeError("synthetic base callback registration failure")

    monkeypatch.setattr(tracker, "_install_retained_callback", reject)
    with pytest.raises(RuntimeError, match="operation_callback_registration"):
        lease.attachments.retain(future, completion=True)
    record = tracker._entries[id(lease)].retained[id(future)]
    assert record.future is future and len(record.tickets) == 1
    assert tracker._fault is CoverageFaultCode.CALLBACK_REGISTRATION
    lease.finish_body()
    future.set_result(None)
    with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
        tracker.seal_turn(binding).require_drained()


@pytest.mark.asyncio
async def test_retained_capacity_allows_duplicate_and_preserves_existing_records() -> None:
    tracker = PrivacyOperationTracker(None, max_retained_records=1)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    future = asyncio.get_running_loop().create_future()
    lease.attachments.retain(future)
    ticket = lease.attachments.retain(future, completion=True)
    assert ticket is not None
    other = asyncio.get_running_loop().create_future()
    with pytest.raises(RuntimeError, match="operation_retained_capacity"):
        lease.attachments.retain(other)
    assert len(tracker._entries[id(lease)].retained) == 1
    assert tracker._fault is CoverageFaultCode.RETAINED_CAPACITY
    future.set_result(None)
    ticket.finish(lambda scoped: None)
    lease.attachments.retain(other)
    other.set_result(None)
    lease.finish_body()
    await asyncio.sleep(0)
    assert not tracker._entries
    with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
        tracker.seal_turn(binding).require_drained()


@pytest.mark.asyncio
async def test_retained_ticket_capacity_is_per_record_and_atomic() -> None:
    tracker = PrivacyOperationTracker(None, max_pending_completion_tickets=1)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    future = asyncio.get_running_loop().create_future()
    ticket = lease.attachments.retain(future, completion=True)
    lease.attachments.retain(future)
    with pytest.raises(RuntimeError, match="operation_completion_ticket_capacity"):
        lease.attachments.retain(future, completion=True)
    assert len(tracker._entries[id(lease)].retained[id(future)].tickets) == 1
    assert tracker._fault is CoverageFaultCode.RETAINED_CAPACITY
    future.set_result(None)
    assert ticket is not None
    ticket.finish(lambda scoped: None)
    lease.finish_body()
    assert not tracker._entries


@pytest.mark.asyncio
async def test_retained_more_than_128_sequential_records_reclaims_immediately() -> None:
    tracker = PrivacyOperationTracker(None, max_retained_records=1)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    for _ in range(260):
        future = asyncio.get_running_loop().create_future()
        ticket = lease.attachments.retain(future, completion=True)
        future.set_result(None)
        assert ticket is not None
        ticket.finish(lambda scoped: None)
        assert not tracker._entries[id(lease)].retained
    lease.finish_body()
    tracker.seal_turn(binding).require_drained()
    tracker.retire_turn(binding)


@pytest.mark.asyncio
async def test_retained_native_close_cleanup_drain_and_fresh_reopen() -> None:
    authority = PrivacyAuthorityStore(uuid4())
    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    tracker = PrivacyOperationTracker(authority)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    future = asyncio.get_running_loop().create_future()
    ticket = lease.attachments.retain(future, completion=True)
    drain = tracker.seal_turn(binding)
    authority.close_and_capture()
    lease.finish_body()
    future.set_result(None)
    cleanup = asyncio.get_running_loop().create_future()
    assert ticket is not None
    ticket.finish(lambda scoped: scoped.retain(cleanup))
    with pytest.raises(RuntimeError, match="operation_pending"):
        drain.require_drained()
    cleanup.set_result(None)
    await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
    tracker.retire_turn(binding)
    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    fresh = admit(tracker)
    tracker.enter(fresh).finish_body()


@pytest.mark.asyncio
async def test_retained_wrong_thread_rejects_before_fault_mutation() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    future = asyncio.get_running_loop().create_future()
    ticket = lease.attachments.retain(future, completion=True)
    future.set_result(None)

    async def foreign() -> None:
        assert ticket is not None
        for action in (
            lambda: lease.attachments.retain(future),
            lambda: ticket.finish(lambda scoped: None),
            lambda: lease.attachments.coverage_failed(code=CoverageFaultCode.ATTACHMENT_FAILED),
        ):
            with pytest.raises(RuntimeError, match="operation_affinity"):
                action()

    await asyncio.to_thread(lambda: asyncio.run(foreign()))
    assert tracker._fault is None
    assert ticket is not None
    ticket.finish(lambda scoped: None)
    lease.finish_body()
    tracker.seal_turn(binding).require_drained()


@pytest.mark.asyncio
@pytest.mark.parametrize("foreign", [False, True])
async def test_retained_invalid_future_or_foreign_future_latches_fault(foreign) -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    loop = asyncio.new_event_loop()
    try:
        future = loop.create_future() if foreign else object()
        with pytest.raises((TypeError, RuntimeError)):
            lease.attachments.retain(future)
        assert tracker._fault is CoverageFaultCode.ATTACHMENT_FAILED
        lease.finish_body()
    finally:
        loop.close()


@pytest.mark.parametrize(
    "options",
    [
        {"max_retained_records": 0},
        {"max_retained_records": 129},
        {"max_retained_records": True},
        {"max_pending_completion_tickets": 0},
        {"max_pending_completion_tickets": 9},
        {"max_pending_completion_tickets": 1.0},
    ],
)
def test_retained_configuration_exact_positive_bounded(options) -> None:
    with pytest.raises(ValueError):
        PrivacyOperationTracker(None, **options)


@pytest.mark.asyncio
async def test_retained_capacity_reclaims_done_record_before_callback_dispatch() -> None:
    tracker = PrivacyOperationTracker(None, max_retained_records=1)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    for _ in range(260):
        future = asyncio.get_running_loop().create_future()
        lease.attachments.retain(future)
        future.set_result(None)
    lease.finish_body()
    await tracker.seal_turn(binding).wait(deadline=asyncio.get_running_loop().time() + 1)
    assert tracker._fault is None


@pytest.mark.asyncio
async def test_retained_stale_ticket_and_callback_cannot_release_reused_future() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    future = asyncio.get_running_loop().create_future()
    first = lease.attachments.retain(future, completion=True)
    callback = tracker._entries[id(lease)].retained[id(future)].callback
    future.set_result(None)
    assert first is not None
    first.finish(lambda scoped: None)
    second = lease.attachments.retain(future, completion=True)
    lease.finish_body()
    assert callback is not None and second is not None
    callback(future)
    with pytest.raises(RuntimeError, match="operation_pending"):
        tracker.seal_turn(binding).require_drained()
    with pytest.raises(RuntimeError):
        first.finish(lambda scoped: pytest.fail("replayed processor"))
    assert len(tracker._entries[id(lease)].retained[id(future)].tickets) == 1
    second.finish(lambda scoped: None)
    assert not tracker._entries


@pytest.mark.asyncio
async def test_retained_closed_capability_cannot_revive_removed_entry() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    lease.finish_body()
    with pytest.raises(RuntimeError, match="operation_attachment_owner"):
        lease.attachments.retain(asyncio.get_running_loop().create_future())
    assert not tracker._entries
    assert tracker._fault is CoverageFaultCode.ATTACHMENT_FAILED


@pytest.mark.asyncio
async def test_retained_processor_ordinary_capability_is_not_scoped_authority() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    future = asyncio.get_running_loop().create_future()
    ticket = lease.attachments.retain(future, completion=True)
    future.set_result(None)
    lease.finish_body()

    def process(scoped):
        with pytest.raises(RuntimeError, match="operation_attachment_owner"):
            lease.attachments.retain(asyncio.get_running_loop().create_future())
        child = asyncio.get_running_loop().create_future()
        child.set_result(None)
        scoped.retain(child)

    assert ticket is not None
    ticket.finish(process)
    assert not tracker._entries
    assert tracker._fault is CoverageFaultCode.ATTACHMENT_FAILED


def test_retained_same_thread_foreign_loop_cannot_mutate_fault_or_ticket() -> None:
    tracker = PrivacyOperationTracker(None)
    owner_loop = asyncio.new_event_loop()
    foreign_loop = asyncio.new_event_loop()

    async def setup():
        binding = admit(tracker)
        lease = tracker.enter(binding)
        future = asyncio.get_running_loop().create_future()
        ticket = lease.attachments.retain(future, completion=True)
        future.set_result(None)
        lease.suspend_body()
        return binding, lease, future, ticket

    binding, lease, future, ticket = owner_loop.run_until_complete(setup())

    async def foreign():
        for action in (
            lambda: lease.attachments.retain(future),
            lambda: ticket.finish(lambda scoped: None),
            lambda: lease.attachments.coverage_failed(code=CoverageFaultCode.ATTACHMENT_FAILED),
        ):
            with pytest.raises(RuntimeError, match="operation_affinity"):
                action()

    async def cleanup():
        assert tracker._fault is None
        ticket.finish(lambda scoped: None)
        lease.resume_body()
        lease.finish_body()
        tracker.seal_turn(binding).require_drained()

    try:
        foreign_loop.run_until_complete(foreign())
        owner_loop.run_until_complete(cleanup())
    finally:
        foreign_loop.close()
        owner_loop.close()


@pytest.mark.asyncio
async def test_retained_finish_body_reclaims_actual_done_before_callback_dispatch() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    future = asyncio.get_running_loop().create_future()
    lease.attachments.retain(future)
    future.set_result(None)
    lease.finish_body()
    tracker.seal_turn(binding).require_drained()


@pytest.mark.asyncio
async def test_retained_copied_context_is_not_execution_authority() -> None:
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    capability = ContextVar("test_retained_capability")
    token = capability.set(lease.attachments)

    async def unrelated() -> None:
        assert capability.get() is lease.attachments
        with pytest.raises(RuntimeError, match="operation_attachment_owner"):
            capability.get().retain(asyncio.get_running_loop().create_future())

    try:
        await asyncio.create_task(unrelated(), context=copy_context())
    finally:
        capability.reset(token)
        lease.finish_body()
    assert tracker._fault is CoverageFaultCode.ATTACHMENT_FAILED


@pytest.mark.asyncio
async def test_retained_completion_record_and_ticket_exist_before_callback_install(monkeypatch):
    tracker = PrivacyOperationTracker(None)
    binding = admit(tracker)
    lease = tracker.enter(binding)
    future = asyncio.get_running_loop().create_future()
    future.set_result(None)

    def install(actual, callback):
        record = tracker._entries[id(lease)].retained[id(actual)]
        assert record.future is actual and len(record.tickets) == 1
        callback(actual)
        assert tracker._entries[id(lease)].retained[id(actual)] is record
        asyncio.Future.add_done_callback(actual, callback)

    monkeypatch.setattr(tracker, "_install_retained_callback", install)
    ticket = lease.attachments.retain(future, completion=True)
    lease.finish_body()
    assert ticket is not None
    ticket.finish(lambda scoped: None)
    tracker.seal_turn(binding).require_drained()
