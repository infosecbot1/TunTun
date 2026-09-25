from __future__ import annotations

import asyncio
from uuid import uuid4

import pytest
from tuntun_core.services.privacy.authority_store import (
    PrivacyAuthorityObservation,
    PrivacyAuthorityStore,
)
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
from tuntun_core.services.providers.privacy_admission import capture_privacy_permit
from tuntun_privacy_atomic import GENERATION_MAX


def _admit(tracker: PrivacyOperationTracker):
    return tracker.admit_turn(
        household_id=uuid4(),
        turn_id=uuid4(),
        permit=capture_privacy_permit(tracker.authority),
    )


def _open_tracker(*, max_waiters: int = 4) -> tuple[PrivacyAuthorityStore, PrivacyOperationTracker]:
    authority = PrivacyAuthorityStore(uuid4())
    authority.reopen_after_verified_owner(authority.state_snapshot())
    return authority, PrivacyOperationTracker(authority, max_waiters=max_waiters)


@pytest.mark.asyncio
async def test_closed_empty_registry_returns_issuer_checked_proof() -> None:
    authority = PrivacyAuthorityStore(uuid4())
    tracker = PrivacyOperationTracker(authority)
    observed = authority.state_snapshot()
    drain = tracker.observe_closed(observed)
    proof = await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
    proof.require_current(tracker=tracker)
    authority.reopen_after_verified_owner(observed)
    with pytest.raises((PermissionError, RuntimeError)):
        proof.require_current(tracker=tracker)


@pytest.mark.asyncio
async def test_admitted_empty_registry_can_prove_unchanged_closure() -> None:
    authority, tracker = _open_tracker()
    _admit(tracker)
    authority.close_and_capture()

    proof = await tracker.observe_closed(authority.state_snapshot()).wait(
        deadline=asyncio.get_running_loop().time() + 1
    )

    proof.require_current(tracker=tracker)
    assert len(tracker._turns) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("suspended", [False, True])
async def test_body_keeps_global_drain_pending_until_body_finishes(suspended: bool) -> None:
    authority, tracker = _open_tracker()
    binding = _admit(tracker)
    lease = tracker.enter(binding)
    if suspended:
        lease.suspend_body()
    authority.close_and_capture()
    drain = tracker.observe_closed(authority.state_snapshot())
    started = asyncio.Event()

    async def wait_for_proof() -> None:
        started.set()
        await drain.wait(deadline=asyncio.get_running_loop().time() + 1)

    waiter = asyncio.create_task(wait_for_proof())
    try:
        await started.wait()
        assert not waiter.done()
        if suspended:
            lease.resume_body()
        lease.finish_body()
        await waiter
        assert not tracker._waiters
    finally:
        if not waiter.done():
            waiter.cancel()
        await asyncio.gather(waiter, return_exceptions=True)


@pytest.mark.asyncio
async def test_completion_can_attach_late_child_before_global_proof() -> None:
    authority, tracker = _open_tracker()
    binding = _admit(tracker)
    lease = tracker.enter(binding)
    future = asyncio.get_running_loop().create_future()
    ticket = lease.attachments.retain(future, completion=True)
    lease.finish_body()
    authority.close_and_capture()
    drain = tracker.observe_closed(authority.state_snapshot())
    started = asyncio.Event()
    loop = asyncio.get_running_loop()
    late_child = loop.create_future()

    async def wait_for_proof() -> None:
        started.set()
        await drain.wait(deadline=loop.time() + 1)

    waiter = asyncio.create_task(wait_for_proof())
    try:
        await started.wait()
        assert not waiter.done()

        future.set_result(None)
        with pytest.raises(TimeoutError):
            await drain.wait(deadline=loop.time() - 1)
        assert not waiter.done()

        assert ticket is not None
        ticket.finish(lambda scoped: scoped.retain(late_child))
        with pytest.raises(TimeoutError):
            await drain.wait(deadline=loop.time() - 1)
        assert not waiter.done()

        late_child.set_result(None)
        await waiter
        assert not tracker._entries
    finally:
        if not future.done():
            future.cancel()
        if not late_child.done():
            late_child.cancel()
        if not waiter.done():
            waiter.cancel()
        await asyncio.gather(waiter, return_exceptions=True)


@pytest.mark.asyncio
async def test_retirement_while_global_waits_does_not_invalidate_scope() -> None:
    authority, tracker = _open_tracker()
    binding = _admit(tracker)
    lease = tracker.enter(binding)
    lease.suspend_body()
    turn_drain = tracker.seal_turn(binding)
    authority.close_and_capture()
    global_drain = tracker.observe_closed(authority.state_snapshot())
    started = asyncio.Event()

    async def wait_for_proof() -> None:
        started.set()
        await global_drain.wait(deadline=asyncio.get_running_loop().time() + 1)

    waiter = asyncio.create_task(wait_for_proof())
    try:
        await started.wait()
        lease.resume_body()
        lease.finish_body()
        turn_drain.require_drained()
        tracker.retire_turn(binding)
        await waiter
        assert not tracker._turns
    finally:
        if not waiter.done():
            waiter.cancel()
        await asyncio.gather(waiter, return_exceptions=True)


@pytest.mark.asyncio
async def test_open_stale_foreign_malformed_and_unbound_observations_reject() -> None:
    authority, tracker = _open_tracker()
    open_observation = authority.state_snapshot()
    with pytest.raises((TypeError, PermissionError)):
        tracker.observe_closed(open_observation)
    authority.close_and_capture()
    closed = authority.state_snapshot()

    foreign = PrivacyAuthorityStore(uuid4())
    with pytest.raises((TypeError, PermissionError)):
        tracker.observe_closed(foreign.state_snapshot())
    with pytest.raises(TypeError, match="exact_closed_observation"):
        tracker.observe_closed(object())  # type: ignore[arg-type]
    with pytest.raises((TypeError, PermissionError)):
        tracker.observe_closed(
            PrivacyAuthorityObservation(closed.process_epoch, closed.closed, True, closed.raw_word)
        )
    for forged in (
        PrivacyAuthorityObservation(uuid4(), closed.closed, closed.generation, closed.raw_word),
        PrivacyAuthorityObservation(
            closed.process_epoch,
            closed.closed,
            closed.generation,
            closed.raw_word + 4,
        ),
    ):
        with pytest.raises(PermissionError, match="observation_stale"):
            tracker.observe_closed(forged)
    with pytest.raises((TypeError, PermissionError, RuntimeError)):
        PrivacyOperationTracker(None).observe_closed(closed)

    authority.close_and_capture()
    with pytest.raises((TypeError, PermissionError)):
        tracker.observe_closed(closed)


@pytest.mark.asyncio
async def test_observation_subclass_is_rejected_and_internal_copy_is_frozen() -> None:
    class ObservationSubclass(PrivacyAuthorityObservation):
        pass

    authority = PrivacyAuthorityStore(uuid4())
    observed = authority.state_snapshot()
    tracker = PrivacyOperationTracker(authority)
    with pytest.raises(TypeError, match="exact_closed_observation"):
        tracker.observe_closed(
            ObservationSubclass(
                observed.process_epoch,
                observed.closed,
                observed.generation,
                observed.raw_word,
            )
        )

    drain = tracker.observe_closed(observed)
    assert drain._observation is not observed
    with pytest.raises((AttributeError, TypeError)):
        drain._observation.generation = 10  # type: ignore[misc]


@pytest.mark.asyncio
async def test_global_self_join_rejects_body_and_retained_future_without_waiter() -> None:
    class HookedFuture(asyncio.Future[None]):
        def done(self) -> bool:
            raise AssertionError("subclass terminal hook")

    authority, tracker = _open_tracker()
    binding = _admit(tracker)
    lease = tracker.enter(binding)
    retained = HookedFuture()
    lease.attachments.retain(retained)
    authority.close_and_capture()
    drain = tracker.observe_closed(authority.state_snapshot())
    try:
        with pytest.raises(RuntimeError, match="operation_self_join"):
            await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
        assert not tracker._waiters
        lease.suspend_body()
        with pytest.raises(RuntimeError, match="operation_self_join"):
            drain.require_not_joining(retained)  # type: ignore[arg-type]
        assert not tracker._waiters
        retained.set_result(None)
        lease.resume_body()
        lease.finish_body()
    finally:
        if not asyncio.Future.done(retained):
            retained.set_result(None)


@pytest.mark.asyncio
async def test_retained_task_rejects_global_self_join_without_waiter() -> None:
    authority, tracker = _open_tracker()
    binding = _admit(tracker)
    lease = tracker.enter(binding)
    gate = asyncio.Event()
    drain = None

    async def child() -> None:
        await gate.wait()
        assert drain is not None
        with pytest.raises(RuntimeError, match="operation_self_join"):
            drain.require_not_joining(asyncio.current_task())
        assert not tracker._waiters
        with pytest.raises(RuntimeError, match="operation_self_join"):
            await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
        assert not tracker._waiters

    task = asyncio.create_task(child())
    try:
        lease.attachments.retain(task)
        lease.finish_body()
        authority.close_and_capture()
        drain = tracker.observe_closed(authority.state_snapshot())
        gate.set()
        await task
        await asyncio.sleep(0)
        proof = await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
        proof.require_current(tracker=tracker)
        assert not tracker._waiters
    finally:
        gate.set()
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)


@pytest.mark.asyncio
async def test_mixed_turn_and_global_waiters_share_capacity_and_release_slots() -> None:
    authority, tracker = _open_tracker(max_waiters=2)
    binding = _admit(tracker)
    lease = tracker.enter(binding)
    lease.suspend_body()
    turn_drain = tracker.seal_turn(binding)
    authority.close_and_capture()
    global_drain = tracker.observe_closed(authority.state_snapshot())
    ready = [asyncio.Event(), asyncio.Event()]

    async def wait_turn() -> None:
        ready[0].set()
        await turn_drain.wait(deadline=asyncio.get_running_loop().time() + 30)

    async def wait_global() -> None:
        ready[1].set()
        await global_drain.wait(deadline=asyncio.get_running_loop().time() + 30)

    turn_waiter = asyncio.create_task(wait_turn())
    global_waiter = asyncio.create_task(wait_global())
    try:
        for event in ready:
            await event.wait()
        assert len(tracker._waiters) == 2
        with pytest.raises(RuntimeError, match="operation_waiter_capacity"):
            await global_drain.wait(deadline=asyncio.get_running_loop().time() + 1)
        global_waiter.cancel()
        with pytest.raises(asyncio.CancelledError):
            await global_waiter
        assert len(tracker._waiters) == 1
        lease.resume_body()
        lease.finish_body()
        await turn_waiter
        assert not tracker._waiters
    finally:
        for waiter in (turn_waiter, global_waiter):
            if not waiter.done():
                waiter.cancel()
        await asyncio.gather(turn_waiter, global_waiter, return_exceptions=True)


@pytest.mark.asyncio
async def test_global_timeout_and_cancel_preserve_obligation() -> None:
    authority, tracker = _open_tracker()
    binding = _admit(tracker)
    lease = tracker.enter(binding)
    lease.suspend_body()
    authority.close_and_capture()
    drain = tracker.observe_closed(authority.state_snapshot())
    loop = asyncio.get_running_loop()

    with pytest.raises(TimeoutError):
        await drain.wait(deadline=loop.time() - 1)
    started = asyncio.Event()

    async def wait() -> None:
        started.set()
        await drain.wait(deadline=loop.time() + 30)

    waiter = asyncio.create_task(wait())
    try:
        await started.wait()
        waiter.cancel()
        with pytest.raises(asyncio.CancelledError):
            await waiter
        assert tracker._entries and not tracker._waiters
        lease.resume_body()
        lease.finish_body()
    finally:
        if not waiter.done():
            waiter.cancel()
        await asyncio.gather(waiter, return_exceptions=True)


@pytest.mark.asyncio
async def test_fault_at_zero_invalidates_drain_and_proof() -> None:
    from tuntun_core.services.privacy.operation_lifetime import CoverageFaultCode

    authority = PrivacyAuthorityStore(uuid4())
    tracker = PrivacyOperationTracker(authority)
    drain = tracker.observe_closed(authority.state_snapshot())
    proof = await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
    tracker.coverage_failed(code=CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
    with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
        drain.require_current()
    with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
        proof.require_current(tracker=tracker)


@pytest.mark.asyncio
async def test_ordinary_close_while_waiting_and_after_proof_invalidates_scope() -> None:
    authority = PrivacyAuthorityStore(uuid4())
    tracker = PrivacyOperationTracker(authority)
    first = authority.state_snapshot()
    first_proof = await tracker.observe_closed(first).wait(
        deadline=asyncio.get_running_loop().time() + 1
    )
    authority.close_and_capture()
    with pytest.raises(PermissionError, match="observation_stale"):
        first_proof.require_current(tracker=tracker)

    binding = _admit_after_reopen(authority, tracker)
    lease = tracker.enter(binding)
    lease.suspend_body()
    authority.close_and_capture()
    observed = authority.state_snapshot()
    drain = tracker.observe_closed(observed)
    started = asyncio.Event()

    async def wait() -> None:
        started.set()
        await drain.wait(deadline=asyncio.get_running_loop().time() + 1)

    waiter = asyncio.create_task(wait())
    try:
        await started.wait()
        authority.close_and_capture()
        lease.resume_body()
        lease.finish_body()
        with pytest.raises(PermissionError, match="observation_stale"):
            await waiter
        assert not tracker._waiters
    finally:
        if not waiter.done():
            waiter.cancel()
        await asyncio.gather(waiter, return_exceptions=True)


def _admit_after_reopen(authority: PrivacyAuthorityStore, tracker: PrivacyOperationTracker):
    authority.reopen_after_verified_owner(authority.state_snapshot())
    return _admit(tracker)


@pytest.mark.asyncio
async def test_threaded_reopen_reclose_invalidates_wait_on_next_tracker_wake() -> None:
    authority, tracker = _open_tracker()
    binding = _admit(tracker)
    lease = tracker.enter(binding)
    lease.suspend_body()
    authority.close_and_capture()
    observed = authority.state_snapshot()
    drain = tracker.observe_closed(observed)
    started = asyncio.Event()

    async def wait() -> None:
        started.set()
        await drain.wait(deadline=asyncio.get_running_loop().time() + 1)

    waiter = asyncio.create_task(wait())
    try:
        await started.wait()

        def transition() -> None:
            authority.reopen_after_verified_owner(observed)
            authority.close_and_capture()

        await asyncio.to_thread(transition)
        assert not waiter.done()
        lease.resume_body()
        lease.finish_body()
        with pytest.raises(PermissionError, match="observation_stale"):
            await waiter
    finally:
        if not waiter.done():
            waiter.cancel()
        await asyncio.gather(waiter, return_exceptions=True)


@pytest.mark.asyncio
async def test_same_epoch_store_replacement_and_foreign_tracker_reject_proof() -> None:
    process_epoch = uuid4()
    authority = PrivacyAuthorityStore(process_epoch)
    tracker = PrivacyOperationTracker(authority)
    proof = await tracker.observe_closed(authority.state_snapshot()).wait(
        deadline=asyncio.get_running_loop().time() + 1
    )
    with pytest.raises(RuntimeError, match="invalid_closed_proof"):
        proof.require_current(tracker=PrivacyOperationTracker(authority))

    tracker._authority = PrivacyAuthorityStore(process_epoch)
    with pytest.raises((PermissionError, RuntimeError)):
        proof.require_current(tracker=tracker)


@pytest.mark.asyncio
async def test_exhausted_authority_remains_observable_across_repeated_close() -> None:
    authority = PrivacyAuthorityStore(uuid4(), initial_generation=GENERATION_MAX - 1)
    authority.close_and_capture()
    tracker = PrivacyOperationTracker(authority)
    observed = authority.state_snapshot()
    proof = await tracker.observe_closed(observed).wait(
        deadline=asyncio.get_running_loop().time() + 1
    )
    authority.close_and_capture()
    assert authority.state_snapshot() == observed
    proof.require_current(tracker=tracker)


@pytest.mark.asyncio
@pytest.mark.parametrize("deadline", [True, None, "later", float("nan"), float("inf")])
async def test_global_deadline_requires_finite_exact_numeric(deadline: object) -> None:
    authority = PrivacyAuthorityStore(uuid4())
    drain = PrivacyOperationTracker(authority).observe_closed(authority.state_snapshot())
    with pytest.raises((TypeError, ValueError)):
        await drain.wait(deadline=deadline)  # type: ignore[arg-type]


def test_foreign_loop_and_thread_reject_handles() -> None:
    authority = PrivacyAuthorityStore(uuid4())
    tracker = PrivacyOperationTracker(authority)
    handles = {}

    async def create() -> None:
        drain = tracker.observe_closed(authority.state_snapshot())
        handles["drain"] = drain
        handles["proof"] = await drain.wait(deadline=asyncio.get_running_loop().time() + 1)

    asyncio.run(create())

    async def foreign_loop() -> None:
        with pytest.raises(RuntimeError, match="operation_affinity"):
            handles["drain"].require_current()
        with pytest.raises(RuntimeError, match="operation_affinity"):
            handles["proof"].require_current(tracker=tracker)

    asyncio.run(foreign_loop())

    async def foreign_thread() -> None:
        with pytest.raises(RuntimeError, match="operation_affinity"):
            handles["drain"].require_current()

    asyncio.run(asyncio.to_thread(lambda: asyncio.run(foreign_thread())))


@pytest.mark.asyncio
async def test_repeated_closed_scopes_leave_no_registry_or_waiter_history() -> None:
    authority = PrivacyAuthorityStore(uuid4())
    tracker = PrivacyOperationTracker(authority)
    observed = authority.state_snapshot()
    for _ in range(1000):
        drain = tracker.observe_closed(observed)
        proof = await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
        proof.require_current(tracker=tracker)
    assert not tracker._entries
    assert not tracker._waiters
    assert not tracker._turns
