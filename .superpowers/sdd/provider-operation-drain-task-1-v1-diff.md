# provider-operation-drain incremental review task-1-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/services/privacy/operation_lifetime.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/apps/core/src/tuntun_core/services/privacy/operation_lifetime.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/privacy/operation_lifetime.py
index e69de29..1b20ba4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/apps/core/src/tuntun_core/services/privacy/operation_lifetime.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/privacy/operation_lifetime.py
@@ -0,0 +1,351 @@
+"""Bounded, passive coverage of lexical provider bodies for one event loop."""
+
+from __future__ import annotations
+
+import asyncio
+import math
+import threading
+from collections.abc import Callable
+from dataclasses import dataclass
+from enum import StrEnum
+from uuid import UUID
+
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+from tuntun_core.services.providers.privacy_admission import RoutePrivacyPermit
+
+_HANDLE_KEY = object()
+
+
+class CoverageFaultCode(StrEnum):
+    OWNER_EXIT_WITH_OPEN_BODY = "owner_exit_with_open_body"
+    CALLBACK_REGISTRATION = "callback_registration"
+    SOURCE_CLOSE_UNPROVEN = "source_close_unproven"
+
+
+class TurnBinding:
+    """Opaque process-local identity; only the admitting tracker can use it."""
+
+    __slots__ = ("_tracker", "_household", "_turn", "_permit")
+
+    def __init__(
+        self,
+        key: object,
+        tracker: PrivacyOperationTracker,
+        household: UUID,
+        turn: UUID,
+        permit: RoutePrivacyPermit | None,
+    ) -> None:
+        if key is not _HANDLE_KEY:
+            raise TypeError("operation_private_handle")
+        self._tracker = tracker
+        self._household = household
+        self._turn = turn
+        self._permit = permit
+
+
+class OperationLease:
+    __slots__ = ("_tracker", "_binding", "_finished")
+
+    def __init__(self, key: object, tracker: PrivacyOperationTracker, binding: TurnBinding):
+        if key is not _HANDLE_KEY:
+            raise TypeError("operation_private_handle")
+        self._tracker = tracker
+        self._binding = binding
+        self._finished = False
+
+    def require_active(self) -> None:
+        self._tracker._entry(self)
+        self._tracker._active(self._binding)
+
+    def suspend_body(self) -> None:
+        entry = self._tracker._entry(self)
+        if entry.task is not asyncio.current_task():
+            raise RuntimeError("operation_execution_owner")
+        self._tracker._unbind(entry)
+
+    def resume_body(self) -> None:
+        entry = self._tracker._entry(self)
+        if entry.task is not None:
+            raise RuntimeError("operation_body_already_running")
+        self._tracker._bind(entry)
+
+    def finish_body(self) -> None:
+        self._tracker._affinity()
+        if self._finished:
+            return
+        entry = self._tracker._entry(self)
+        if entry.task is None or (
+            entry.task is not asyncio.current_task() and not asyncio.Future.done(entry.task)
+        ):
+            raise RuntimeError("operation_execution_owner")
+        self._tracker._unbind(entry)
+        del self._tracker._entries[id(self)]
+        self._finished = True
+        self._tracker._notify()
+
+
+class TurnDrain:
+    __slots__ = ("_tracker", "_binding")
+
+    def __init__(self, key: object, tracker: PrivacyOperationTracker, binding: TurnBinding):
+        if key is not _HANDLE_KEY:
+            raise TypeError("operation_private_handle")
+        self._tracker = tracker
+        self._binding = binding
+
+    def require_not_joining(self, requester: asyncio.Task[object] | None) -> None:
+        self._sealed()
+        self._tracker.require_not_joining(self._binding, requester)
+
+    def _sealed(self) -> None:
+        state = self._tracker._state(self._binding)
+        if state.drain is not self:
+            raise RuntimeError("operation_invalid_drain")
+        self._tracker._healthy()
+
+    def _empty(self) -> bool:
+        return not any(
+            entry.lease._binding is self._binding for entry in self._tracker._entries.values()
+        )
+
+    def require_drained(self) -> None:
+        self._sealed()
+        if not self._empty():
+            raise RuntimeError("operation_pending")
+
+    async def wait(self, *, deadline: float) -> None:
+        if type(deadline) not in (int, float) or not math.isfinite(deadline):
+            raise ValueError("operation_finite_deadline_required")
+        while True:
+            self._sealed()
+            self.require_not_joining(asyncio.current_task())
+            if self._empty():
+                self.require_drained()
+                return
+            tracker = self._tracker
+            if len(tracker._waiters) >= tracker._max_waiters:
+                raise RuntimeError("operation_waiter_capacity")
+            waiter = asyncio.get_running_loop().create_future()
+            tracker._waiters[id(waiter)] = waiter
+            try:
+                async with asyncio.timeout_at(deadline):
+                    await waiter
+            except BaseException:
+                self._sealed()
+                raise
+            finally:
+                tracker._waiters.pop(id(waiter), None)
+                if not waiter.done():
+                    waiter.cancel()
+
+
+@dataclass(slots=True)
+class _TurnState:
+    binding: TurnBinding
+    drain: TurnDrain | None = None
+
+
+@dataclass(slots=True)
+class _Entry:
+    lease: OperationLease
+    task: asyncio.Task[object] | None = None
+    token: object | None = None
+    callback: Callable[[asyncio.Future[object]], None] | None = None
+
+
+class PrivacyOperationTracker:
+    def __init__(
+        self,
+        authority: PrivacyAuthorityStore | None,
+        *,
+        max_turns: int = 1,
+        max_operations: int = 16,
+        max_waiters: int = 4,
+    ) -> None:
+        if authority is not None and type(authority) is not PrivacyAuthorityStore:
+            raise TypeError("operation_exact_authority_required")
+        if any(
+            type(limit) is not int or not 1 <= limit <= upper
+            for limit, upper in ((max_turns, 16), (max_operations, 256), (max_waiters, 16))
+        ):
+            raise ValueError("operation_positive_capacity_required")
+        self._authority = authority
+        self._max_turns = max_turns
+        self._max_operations = max_operations
+        self._max_waiters = max_waiters
+        self._loop: asyncio.AbstractEventLoop | None = None
+        self._thread: int | None = None
+        self._turns: dict[UUID, _TurnState] = {}
+        self._entries: dict[int, _Entry] = {}
+        self._waiters: dict[int, asyncio.Future[None]] = {}
+        self._fault: CoverageFaultCode | None = None
+        self._fault_count = 0
+
+    @property
+    def authority(self) -> PrivacyAuthorityStore | None:
+        return self._authority
+
+    def _affinity(self) -> None:
+        thread = threading.get_ident()
+        if self._thread is not None and self._thread != thread:
+            raise RuntimeError("operation_affinity")
+        loop = asyncio.get_running_loop()
+        if self._loop is None:
+            self._loop, self._thread = loop, thread
+        elif self._loop is not loop:
+            raise RuntimeError("operation_affinity")
+
+    def _healthy(self) -> None:
+        if self._fault is not None:
+            raise RuntimeError("operation_coverage_unproven")
+
+    def _permit(self, permit: RoutePrivacyPermit | None) -> None:
+        if self._authority is None and permit is None:
+            return
+        if type(permit) is not RoutePrivacyPermit or permit.authority is not self._authority:
+            raise PermissionError("operation_authority_mismatch")
+        permit.require_current()
+
+    def _state(self, binding: TurnBinding) -> _TurnState:
+        self._affinity()
+        if type(binding) is not TurnBinding or binding._tracker is not self:
+            raise RuntimeError("operation_invalid_binding")
+        state = self._turns.get(binding._turn)
+        if state is None or state.binding is not binding:
+            raise RuntimeError("operation_invalid_binding")
+        return state
+
+    def _active(self, binding: TurnBinding) -> None:
+        state = self._state(binding)
+        self._healthy()
+        if state.drain is not None:
+            raise RuntimeError("operation_turn_sealed")
+        self._permit(binding._permit)
+
+    def admit_turn(
+        self, *, household_id: UUID, turn_id: UUID, permit: RoutePrivacyPermit | None
+    ) -> TurnBinding:
+        self._affinity()
+        self._healthy()
+        if type(household_id) is not UUID or type(turn_id) is not UUID:
+            raise TypeError("operation_exact_ids_required")
+        self._permit(permit)
+        if turn_id in self._turns:
+            raise RuntimeError("operation_turn_already_admitted")
+        if len(self._turns) >= self._max_turns:
+            raise RuntimeError("operation_turn_capacity")
+        binding = TurnBinding(_HANDLE_KEY, self, household_id, turn_id, permit)
+        self._turns[turn_id] = _TurnState(binding)
+        try:
+            self._permit(permit)
+        except BaseException:
+            del self._turns[turn_id]
+            raise
+        return binding
+
+    def require_active_turn(self, *, household_id: UUID, turn_id: UUID) -> TurnBinding:
+        self._affinity()
+        self._healthy()
+        if type(household_id) is not UUID or type(turn_id) is not UUID:
+            raise TypeError("operation_exact_ids_required")
+        state = self._turns.get(turn_id)
+        if state is None or state.binding._household != household_id:
+            raise RuntimeError("operation_unknown_turn")
+        self._active(state.binding)
+        return state.binding
+
+    def enter(self, binding: TurnBinding) -> OperationLease:
+        self._active(binding)
+        if len(self._entries) >= self._max_operations:
+            raise RuntimeError("operation_capacity")
+        lease = OperationLease(_HANDLE_KEY, self, binding)
+        entry = _Entry(lease)
+        self._entries[id(lease)] = entry
+        try:
+            self._permit(binding._permit)
+            self._bind(entry)
+        except BaseException:
+            self._unbind(entry)
+            del self._entries[id(lease)]
+            raise
+        return lease
+
+    def require_not_joining(
+        self, binding: TurnBinding, requester: asyncio.Task[object] | None
+    ) -> None:
+        self._state(binding)
+        if requester is not None and any(
+            entry.lease._binding is binding and entry.task is requester
+            for entry in self._entries.values()
+        ):
+            raise RuntimeError("operation_self_join")
+
+    def seal_turn(self, binding: TurnBinding) -> TurnDrain:
+        state = self._state(binding)
+        if state.drain is None:
+            state.drain = TurnDrain(_HANDLE_KEY, self, binding)
+        return state.drain
+
+    def retire_turn(self, binding: TurnBinding) -> None:
+        state = self._state(binding)
+        self._healthy()
+        if state.drain is None:
+            raise RuntimeError("operation_turn_not_sealed")
+        state.drain.require_drained()
+        del self._turns[binding._turn]
+
+    def coverage_failed(self, *, code: CoverageFaultCode) -> None:
+        self._affinity()
+        if type(code) is not CoverageFaultCode:
+            raise TypeError("operation_closed_fault_code_required")
+        if self._fault is None:
+            self._fault = code
+        self._fault_count = min(255, self._fault_count + 1)
+        self._notify()
+
+    def _entry(self, lease: OperationLease) -> _Entry:
+        self._affinity()
+        entry = self._entries.get(id(lease))
+        if entry is None or entry.lease is not lease:
+            raise RuntimeError("operation_invalid_lease")
+        return entry
+
+    def _bind(self, entry: _Entry) -> None:
+        task = asyncio.current_task()
+        if task is None:
+            raise RuntimeError("operation_task_required")
+        token = object()
+        entry.task, entry.token = task, token
+
+        def owner_done(owner: asyncio.Future[object]) -> None:
+            if entry.token is token and entry.task is owner:
+                self.coverage_failed(code=CoverageFaultCode.OWNER_EXIT_WITH_OPEN_BODY)
+
+        entry.callback = owner_done
+        try:
+            self._install_exit_callback(task, owner_done)
+        except BaseException:
+            self.coverage_failed(code=CoverageFaultCode.CALLBACK_REGISTRATION)
+            self._unbind(entry)
+            raise RuntimeError("operation_callback_registration") from None
+
+    @staticmethod
+    def _install_exit_callback(
+        task: asyncio.Task[object], callback: Callable[[asyncio.Future[object]], None]
+    ) -> None:
+        asyncio.Future.add_done_callback(task, callback)
+
+    def _unbind(self, entry: _Entry) -> None:
+        task, callback = entry.task, entry.callback
+        if task is not None and asyncio.Future.done(task):
+            self.coverage_failed(code=CoverageFaultCode.OWNER_EXIT_WITH_OPEN_BODY)
+        entry.token = None
+        entry.task = None
+        entry.callback = None
+        if task is not None and callback is not None:
+            asyncio.Future.remove_done_callback(task, callback)
+
+    def _notify(self) -> None:
+        for waiter in self._waiters.values():
+            if not waiter.done():
+                waiter.set_result(None)

## tests/unit/privacy/test_operation_lifetime.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/tests/unit/privacy/test_operation_lifetime.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/privacy/test_operation_lifetime.py
index e69de29..285030d 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/tests/unit/privacy/test_operation_lifetime.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/privacy/test_operation_lifetime.py
@@ -0,0 +1,425 @@
+from __future__ import annotations
+
+import asyncio
+from uuid import uuid4
+
+import pytest
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+from tuntun_core.services.privacy.operation_lifetime import (
+    CoverageFaultCode,
+    PrivacyOperationTracker,
+)
+from tuntun_core.services.providers.privacy_admission import (
+    RoutePrivacyPermit,
+    capture_privacy_permit,
+)
+
+
+def admit(tracker: PrivacyOperationTracker):
+    return tracker.admit_turn(
+        household_id=uuid4(), turn_id=uuid4(), permit=capture_privacy_permit(tracker.authority)
+    )
+
+
+@pytest.mark.asyncio
+async def test_lexical_finish_does_not_join_surrounding_task() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    drain = tracker.seal_turn(binding)
+    with pytest.raises(RuntimeError, match="operation_self_join"):
+        drain.require_not_joining(asyncio.current_task())
+    with pytest.raises(RuntimeError):
+        drain.require_drained()
+    lease.finish_body()
+    lease.finish_body()
+    drain.require_drained()
+    tracker.retire_turn(binding)
+    with pytest.raises(RuntimeError):
+        tracker.enter(binding)
+
+
+@pytest.mark.asyncio
+async def test_native_exact_pair_stale_foreign_and_fresh_reopen() -> None:
+    authority = PrivacyAuthorityStore(uuid4())
+    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+    tracker = PrivacyOperationTracker(authority)
+    with pytest.raises((TypeError, PermissionError)):
+        tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=None)
+    permit = capture_privacy_permit(authority)
+    with pytest.raises((TypeError, PermissionError)):
+        PrivacyOperationTracker(None).admit_turn(
+            household_id=uuid4(), turn_id=uuid4(), permit=permit
+        )
+    foreign = PrivacyAuthorityStore(uuid4())
+    foreign.reopen_after_verified_owner(foreign.observe_closed_for_verified_owner())
+    with pytest.raises((TypeError, PermissionError)):
+        tracker.admit_turn(
+            household_id=uuid4(), turn_id=uuid4(), permit=capture_privacy_permit(foreign)
+        )
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    lease.suspend_body()
+    authority.close_and_capture()
+    with pytest.raises(PermissionError):
+        tracker.enter(binding)
+    with pytest.raises(PermissionError):
+        lease.require_active()
+    drain = tracker.seal_turn(binding)
+
+    async def cleanup() -> None:
+        lease.resume_body()
+        lease.finish_body()
+
+    await asyncio.create_task(cleanup())
+    drain.require_drained()
+    tracker.retire_turn(binding)
+    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+    with pytest.raises(PermissionError):
+        tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=permit)
+    fresh = admit(tracker)
+    with pytest.raises(RuntimeError):
+        tracker.enter(binding)
+    tracker.enter(fresh).finish_body()
+
+
+@pytest.mark.asyncio
+async def test_limits_are_clean_and_history_does_not_grow() -> None:
+    tracker = PrivacyOperationTracker(None)
+    for _ in range(100):
+        binding = admit(tracker)
+        with pytest.raises(RuntimeError):
+            admit(tracker)
+        leases = [tracker.enter(binding) for _ in range(16)]
+        with pytest.raises(RuntimeError):
+            tracker.enter(binding)
+        drain = tracker.seal_turn(binding)
+        for lease in leases:
+            lease.finish_body()
+        drain.require_drained()
+        tracker.retire_turn(binding)
+    assert not tracker._turns
+    assert not tracker._entries
+
+
+@pytest.mark.asyncio
+async def test_waiter_timeout_cancel_and_capacity_do_not_erase_work() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    lease.suspend_body()
+    drain = tracker.seal_turn(binding)
+    loop = asyncio.get_running_loop()
+    with pytest.raises(TimeoutError):
+        await drain.wait(deadline=loop.time() - 1)
+    ready = [asyncio.Event() for _ in range(4)]
+
+    async def wait(index: int) -> None:
+        ready[index].set()
+        await drain.wait(deadline=loop.time() + 30)
+
+    waiters = [asyncio.create_task(wait(index)) for index in range(4)]
+    for event in ready:
+        await event.wait()
+    with pytest.raises(RuntimeError, match="capacity"):
+        await drain.wait(deadline=loop.time() + 30)
+    waiters[0].cancel()
+    with pytest.raises(asyncio.CancelledError):
+        await waiters[0]
+    with pytest.raises(RuntimeError):
+        drain.require_drained()
+    lease.resume_body()
+    lease.finish_body()
+    await asyncio.gather(*waiters[1:])
+    drain.require_drained()
+    assert not tracker._waiters
+
+
+@pytest.mark.asyncio
+async def test_owner_exit_is_sticky_even_after_cleanup_at_zero() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+
+    async def leave_open():
+        return tracker.enter(binding)
+
+    lease = await asyncio.create_task(leave_open())
+    lease.finish_body()
+    with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
+        tracker.seal_turn(binding).require_drained()
+    assert tracker._fault is CoverageFaultCode.OWNER_EXIT_WITH_OPEN_BODY
+    with pytest.raises(RuntimeError):
+        tracker.enter(binding)
+
+
+@pytest.mark.asyncio
+async def test_stale_callback_cannot_fault_resumed_execution() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+
+    async def source():
+        lease = tracker.enter(binding)
+        entry = tracker._entries[id(lease)]
+        callback = entry.callback
+        task = asyncio.current_task()
+        lease.suspend_body()
+        return lease, callback, task
+
+    lease, callback, old_task = await asyncio.create_task(source())
+    lease.resume_body()
+    assert callback is not None
+    callback(old_task)
+    lease.require_active()
+    lease.finish_body()
+    tracker.seal_turn(binding).require_drained()
+
+
+@pytest.mark.asyncio
+async def test_sticky_closed_fault_and_foreign_identity() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    with pytest.raises(RuntimeError):
+        PrivacyOperationTracker(None).enter(binding)
+    lease = tracker.enter(binding)
+    drain = tracker.seal_turn(binding)
+    tracker.coverage_failed(code=CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
+    lease.finish_body()
+    with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
+        drain.require_drained()
+    for _ in range(1000):
+        tracker.coverage_failed(code=CoverageFaultCode.CALLBACK_REGISTRATION)
+    assert tracker._fault_count <= 255
+    with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
+        tracker.retire_turn(binding)
+
+
+@pytest.mark.asyncio
+async def test_cross_thread_loop_rejected() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+
+    async def foreign() -> None:
+        with pytest.raises(RuntimeError, match="affinity"):
+            tracker.enter(binding)
+
+    await asyncio.to_thread(lambda: asyncio.run(foreign()))
+    tracker.enter(binding).finish_body()
+
+
+@pytest.mark.asyncio
+async def test_unknown_turn_and_sealed_retry_rejected() -> None:
+    tracker = PrivacyOperationTracker(None)
+    household, turn = uuid4(), uuid4()
+    with pytest.raises(RuntimeError):
+        tracker.require_active_turn(household_id=household, turn_id=turn)
+    binding = tracker.admit_turn(household_id=household, turn_id=turn, permit=None)
+    assert tracker.require_active_turn(household_id=household, turn_id=turn) is binding
+    with pytest.raises(RuntimeError):
+        tracker.require_active_turn(household_id=uuid4(), turn_id=turn)
+    lease = tracker.enter(binding)
+    tracker.seal_turn(binding)
+    with pytest.raises(RuntimeError):
+        lease.require_active()
+    lease.finish_body()
+
+
+@pytest.mark.asyncio
+async def test_callback_rejection_poisoned_even_with_rollback(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+
+    def reject(*args: object) -> None:
+        raise RuntimeError("synthetic registration rejection")
+
+    monkeypatch.setattr(tracker, "_install_exit_callback", reject)
+    with pytest.raises(RuntimeError, match="callback_registration"):
+        tracker.enter(binding)
+    assert not tracker._entries
+    with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
+        tracker.seal_turn(binding).require_drained()
+    assert tracker._fault is CoverageFaultCode.CALLBACK_REGISTRATION
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("operation", [False, True])
+async def test_native_close_during_insert_rolls_back_admission(
+    monkeypatch: pytest.MonkeyPatch, operation: bool
+) -> None:
+    authority = PrivacyAuthorityStore(uuid4())
+    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+    tracker = PrivacyOperationTracker(authority)
+    permit = capture_privacy_permit(authority)
+    binding = admit(tracker) if operation else None
+    original = RoutePrivacyPermit.require_current
+    calls = 0
+
+    def close_after_first_check(self: RoutePrivacyPermit) -> None:
+        nonlocal calls
+        calls += 1
+        if calls == 2:
+            authority.close_and_capture()
+        original(self)
+
+    monkeypatch.setattr(RoutePrivacyPermit, "require_current", close_after_first_check)
+    with pytest.raises(PermissionError):
+        if binding is not None:
+            tracker.enter(binding)
+        else:
+            tracker.admit_turn(household_id=uuid4(), turn_id=uuid4(), permit=permit)
+    assert not tracker._entries
+    assert len(tracker._turns) == int(operation)
+    assert tracker._fault is None
+
+
+def test_same_thread_different_loop_rejected() -> None:
+    tracker = PrivacyOperationTracker(None)
+
+    async def first() -> None:
+        admit(tracker)
+
+    async def second() -> None:
+        with pytest.raises(RuntimeError, match="affinity"):
+            admit(tracker)
+
+    asyncio.run(first())
+    asyncio.run(second())
+
+
+@pytest.mark.asyncio
+async def test_real_generator_migrates_then_closes_after_seal() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+
+    async def source():
+        lease = tracker.enter(binding)
+        try:
+            lease.suspend_body()
+            try:
+                yield 1
+            finally:
+                lease.resume_body()
+        finally:
+            lease.finish_body()
+
+    stream = source()
+    assert not tracker._entries
+    assert await asyncio.create_task(anext(stream)) == 1
+    drain = tracker.seal_turn(binding)
+    with pytest.raises(RuntimeError, match="pending"):
+        drain.require_drained()
+    await asyncio.create_task(stream.aclose())
+    drain.require_drained()
+    tracker.retire_turn(binding)
+
+
+@pytest.mark.asyncio
+async def test_woken_waiter_rechecks_fault_even_after_empty() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    lease.suspend_body()
+    drain = tracker.seal_turn(binding)
+    waiting = asyncio.Event()
+
+    async def wait() -> None:
+        waiting.set()
+        await drain.wait(deadline=asyncio.get_running_loop().time() + 30)
+
+    waiter = asyncio.create_task(wait())
+    await waiting.wait()
+    lease.resume_body()
+    lease.finish_body()
+    tracker.coverage_failed(code=CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
+    with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
+        await waiter
+    assert not tracker._waiters
+
+
+@pytest.mark.parametrize(
+    "options",
+    [
+        {"max_turns": 17},
+        {"max_operations": 257},
+        {"max_waiters": 17},
+        {"max_turns": True},
+        {"max_operations": 0},
+        {"max_waiters": -1},
+    ],
+)
+def test_configuration_is_exact_positive_and_bounded(options) -> None:
+    with pytest.raises(ValueError):
+        PrivacyOperationTracker(None, **options)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("deadline", [True, "later", None, float("nan"), float("inf")])
+async def test_deadline_is_finite_numeric(deadline) -> None:
+    tracker = PrivacyOperationTracker(None)
+    drain = tracker.seal_turn(admit(tracker))
+    with pytest.raises((ValueError, TypeError)):
+        await drain.wait(deadline=deadline)
+
+
+@pytest.mark.asyncio
+async def test_fault_has_single_public_error_and_private_first_code() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    tracker.coverage_failed(code=CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
+    tracker.coverage_failed(code=CoverageFaultCode.CALLBACK_REGISTRATION)
+    with pytest.raises(RuntimeError, match="^operation_coverage_unproven$"):
+        tracker.seal_turn(binding).require_drained()
+    assert tracker._fault is CoverageFaultCode.SOURCE_CLOSE_UNPROVEN
+
+
+@pytest.mark.asyncio
+async def test_other_live_task_cannot_finish_active_body() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+
+    async def foreign_finish() -> None:
+        with pytest.raises(RuntimeError, match="operation_execution_owner"):
+            lease.finish_body()
+
+    await asyncio.create_task(foreign_finish())
+    lease.require_active()
+    lease.finish_body()
+    tracker.seal_turn(binding).require_drained()
+
+
+@pytest.mark.asyncio
+async def test_suspended_body_requires_resume_before_finish() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    lease.suspend_body()
+    with pytest.raises(RuntimeError, match="operation_execution_owner"):
+        lease.finish_body()
+    lease.resume_body()
+    lease.finish_body()
+
+
+@pytest.mark.asyncio
+async def test_cancelled_waiter_rechecks_coverage_before_qualifying_failure() -> None:
+    tracker = PrivacyOperationTracker(None)
+    binding = admit(tracker)
+    lease = tracker.enter(binding)
+    lease.suspend_body()
+    drain = tracker.seal_turn(binding)
+    ready = asyncio.Event()
+
+    async def wait() -> None:
+        ready.set()
+        await drain.wait(deadline=asyncio.get_running_loop().time() + 30)
+
+    waiter = asyncio.create_task(wait())
+    await ready.wait()
+    waiter.cancel()
+    tracker.coverage_failed(code=CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
+    with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
+        await waiter
+    assert not tracker._waiters
+    lease.resume_body()
+    lease.finish_body()
