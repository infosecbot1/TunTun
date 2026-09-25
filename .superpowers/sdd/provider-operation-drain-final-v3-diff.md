# provider-operation-drain incremental review final-v3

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

## apps/core/src/tuntun_core/services/providers/attempts.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/apps/core/src/tuntun_core/services/providers/attempts.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/providers/attempts.py
index 7591309..43bf335 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/apps/core/src/tuntun_core/services/providers/attempts.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/providers/attempts.py
@@ -1,32 +1,38 @@
 from __future__ import annotations
 
 import asyncio
-from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine, Mapping
+from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine, Iterator, Mapping
+from contextlib import contextmanager
 from dataclasses import dataclass, replace
 from datetime import datetime
 from typing import Any, Literal, Never, TypeVar, cast
 from uuid import UUID, uuid4
 
 from tuntun_contracts.base import Commitment, Sensitivity
 from tuntun_contracts.budget import (
     BudgetReservationRequest,
     BudgetSettlementRequest,
     TransportProof,
     UsageUnits,
 )
 from tuntun_contracts.provider import (
     RouteAuthorization,
     RouteAuthorizationRequest,
     RouteConsumption,
 )
 from tuntun_contracts.speech import SpeechChunk
+from tuntun_core.services.privacy.operation_lifetime import (
+    CoverageFaultCode,
+    OperationLease,
+    PrivacyOperationTracker,
+)
 from tuntun_core.services.providers._stream_cleanup import close_streams, join_cleanup
 from tuntun_core.services.providers.gateway import (
     ProviderNotSentCancellation,
     ProviderNotSentError,
 )
 from tuntun_core.services.providers.route_verifier import (
     authorization_from_request,
     verify_route_consumption,
 )
 from tuntun_core.services.resilience import CircuitBreaker, CircuitBreakerPermit, ProviderCircuitKey
@@ -148,327 +154,390 @@ class _AttemptState:
     terminalized: bool = False
 
 
 @dataclass(frozen=True, slots=True)
 class _StreamOutcome:
     kind: Literal["success", "not_sent", "transient", "cancelled", "failure"]
     error: BaseException | None = None
     evidence_code: str | None = None
 
 
+@dataclass(slots=True)
+class _SourceLifetime:
+    closed: bool = True
+
+
 class AttemptRunner:
     def __init__(
         self,
         authority: Any,
         budget: Any,
         turn_attempts: Any,
         clock: Any,
         *,
         pre_reservation_authorizer: Callable[[AttemptTemplate], Awaitable[None]] | None = None,
         provider_circuit_breakers: Mapping[ProviderCircuitKey, CircuitBreaker] | None = None,
+        operations: PrivacyOperationTracker | None = None,
     ) -> None:
+        if operations is not None and type(operations) is not PrivacyOperationTracker:
+            raise TypeError("operations must be an exact PrivacyOperationTracker")
+        self._operations = operations
         if provider_circuit_breakers is not None:
             for key, breaker in provider_circuit_breakers.items():
                 if type(key) is not ProviderCircuitKey:
                     raise TypeError("provider circuit key must be exact")
                 if type(breaker) is not CircuitBreaker:
                     raise TypeError("provider circuit breaker must be exact")
         self._authority = authority
         self._budget = budget
         self._turn_attempts = turn_attempts
         self._clock = clock
         self._pre_reservation_authorizer = pre_reservation_authorizer
         self._provider_circuit_breakers = provider_circuit_breakers or {}
 
+    @contextmanager
+    def _operation(
+        self, template: AttemptTemplate, source_lifetime: _SourceLifetime | None = None
+    ) -> Iterator[OperationLease | None]:
+        tracker = self._operations
+        if tracker is None:
+            yield None
+            return
+        binding = tracker.require_active_turn(
+            household_id=template.household_id, turn_id=template.turn_id
+        )
+        lease = tracker.enter(binding)
+        try:
+            yield lease
+        finally:
+            if source_lifetime is not None and not source_lifetime.closed:
+                tracker.coverage_failed(code=CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
+            lease.finish_body()
+
     async def run(
         self,
         template: AttemptTemplate,
         policy: RetryPolicy,
         invoke: Callable[[RouteAuthorization, RouteConsumption], Awaitable[ResultT]],
         *,
         prepare_authorization: AuthorizationPreparer | None = None,
     ) -> ResultT:
         if type(template) is not AttemptTemplate:
             raise TypeError("template must be an exact AttemptTemplate")
         if type(policy) is not RetryPolicy:
             raise TypeError("policy must be an exact RetryPolicy")
         if prepare_authorization is not None and not callable(prepare_authorization):
             raise TypeError("prepare_authorization must be callable")
         self._validate_policy(template, policy)
-        breaker = self._provider_breaker_for(template)
-        prepared_receipt_ids: set[UUID] = set()
-        for attempt_index in range(policy.max_attempts):
-            permit = await self._admit_provider(breaker)
-            try:
-                state = await self._prepare_attempt(
-                    template,
-                    prepare_authorization=prepare_authorization,
-                    prepared_receipt_ids=prepared_receipt_ids,
-                )
-            except BaseException:
-                await self._record_provider_abort(permit)
-                raise
-            try:
-                result = await invoke(state.route, state.consumption)
-            except ProviderNotSentCancellation as error:
+        with self._operation(template) as operation:
+            breaker = self._provider_breaker_for(template)
+            prepared_receipt_ids: set[UUID] = set()
+            for attempt_index in range(policy.max_attempts):
+                if operation is not None:
+                    operation.require_active()
+                permit = await self._admit_provider(breaker)
                 try:
-                    await self._handle_not_sent(state, error)
-                finally:
+                    state = await self._prepare_attempt(
+                        template,
+                        prepare_authorization=prepare_authorization,
+                        prepared_receipt_ids=prepared_receipt_ids,
+                    )
+                except BaseException:
                     await self._record_provider_abort(permit)
-                raise error.cause from None
-            except ProviderNotSentError as error:
+                    raise
                 try:
-                    await self._handle_not_sent(state, error)
-                finally:
+                    result = await invoke(state.route, state.consumption)
+                except ProviderNotSentCancellation as error:
+                    try:
+                        await self._handle_not_sent(state, error)
+                    finally:
+                        await self._record_provider_abort(permit)
+                    raise error.cause from None
+                except ProviderNotSentError as error:
+                    try:
+                        await self._handle_not_sent(state, error)
+                    finally:
+                        await self._record_provider_abort(permit)
+                    raise error.cause from None
+                except TransientProviderError as error:
+                    terminal = await self._terminalize_transient(state, error)
+                    await self._record_provider_transient_failure(permit)
+                    if (
+                        error.disposition == "never_sent"
+                        and terminal == "released"
+                        and self._retryable(error)
+                        and attempt_index + 1 < policy.max_attempts
+                    ):
+                        await self._delay(policy, attempt_index)
+                        continue
+                    raise
+                except asyncio.CancelledError:
+                    await self._release_or_settle(state, "cancelled_before_success")
                     await self._record_provider_abort(permit)
-                raise error.cause from None
-            except TransientProviderError as error:
-                terminal = await self._terminalize_transient(state, error)
-                await self._record_provider_transient_failure(permit)
-                if (
-                    error.disposition == "never_sent"
-                    and terminal == "released"
-                    and self._retryable(error)
-                    and attempt_index + 1 < policy.max_attempts
-                ):
-                    await self._delay(policy, attempt_index)
-                    continue
-                raise
-            except asyncio.CancelledError:
-                await self._release_or_settle(state, "cancelled_before_success")
-                await self._record_provider_abort(permit)
-                raise
-            except BaseException as error:
-                await self._release_or_settle(state, type(error).__name__)
-                await self._record_provider_non_transient(permit)
-                raise
-            await self._settle(state)
-            await self._record_provider_success(permit)
-            return result
-        raise RuntimeError("retry policy exhausted")
+                    raise
+                except BaseException as error:
+                    await self._release_or_settle(state, type(error).__name__)
+                    await self._record_provider_non_transient(permit)
+                    raise
+                await self._settle(state)
+                await self._record_provider_success(permit)
+                return result
+            raise RuntimeError("retry policy exhausted")
 
     async def stream(
         self,
         template: AttemptTemplate,
         policy: RetryPolicy,
         invoke: Callable[[RouteAuthorization, RouteConsumption], AsyncIterator[SpeechChunk]],
         *,
         prepare_authorization: AuthorizationPreparer | None = None,
     ) -> AsyncIterator[SpeechChunk]:
         if type(template) is not AttemptTemplate:
             raise TypeError("template must be an exact AttemptTemplate")
         if type(policy) is not RetryPolicy:
             raise TypeError("policy must be an exact RetryPolicy")
         if prepare_authorization is not None and not callable(prepare_authorization):
             raise TypeError("prepare_authorization must be callable")
         self._validate_policy(template, policy)
-        breaker = self._provider_breaker_for(template)
-        attempt_index = 0
-        prepared_receipt_ids: set[UUID] = set()
-        while attempt_index < policy.max_attempts:
-            permit = await self._admit_provider(breaker)
-            try:
-                state = await self._prepare_attempt(
-                    template,
-                    prepare_authorization=prepare_authorization,
-                    prepared_receipt_ids=prepared_receipt_ids,
-                )
-            except BaseException:
-                await self._record_provider_abort(permit)
-                raise
-            first_payload_sent = False
-            expected_sequence = 0
-            source: object | None = None
-            iterator: AsyncIterator[SpeechChunk] | None = None
-            try:
-                source = invoke(state.route, state.consumption)
-                iterator = source.__aiter__()
-            except BaseException as error:
-                outcome = self._stream_error_outcome(error)
-                terminal = await join_cleanup(
-                    self._finish_stream_attempt(state, permit, source, iterator, outcome)
-                )
-                if self._should_retry_stream(
-                    outcome,
-                    terminal,
-                    first_payload_sent=False,
-                    attempt_index=attempt_index,
-                    policy=policy,
-                ):
-                    await self._delay(policy, attempt_index)
-                    attempt_index += 1
-                    continue
-                self._raise_stream_outcome(outcome)
-
-            while True:
-                read_outcome: _StreamOutcome | None
+        source_lifetime = _SourceLifetime()
+        with self._operation(template, source_lifetime) as operation:
+            breaker = self._provider_breaker_for(template)
+            attempt_index = 0
+            prepared_receipt_ids: set[UUID] = set()
+            while attempt_index < policy.max_attempts:
+                if operation is not None:
+                    operation.require_active()
+                permit = await self._admit_provider(breaker)
                 try:
-                    chunk = await iterator.__anext__()
-                except StopAsyncIteration as error:
-                    missing = RuntimeError("provider_stream_missing_terminal_chunk")
-                    missing.__cause__ = error
-                    read_outcome = _StreamOutcome(
-                        "failure",
-                        missing,
-                        "stream_closed_without_terminal",
+                    state = await self._prepare_attempt(
+                        template,
+                        prepare_authorization=prepare_authorization,
+                        prepared_receipt_ids=prepared_receipt_ids,
                     )
+                except BaseException:
+                    await self._record_provider_abort(permit)
+                    raise
+                first_payload_sent = False
+                expected_sequence = 0
+                source: object | None = None
+                iterator: AsyncIterator[SpeechChunk] | None = None
+                try:
+                    source = invoke(state.route, state.consumption)
+                    source_lifetime.closed = False
+                    iterator = source.__aiter__()
                 except BaseException as error:
-                    read_outcome = self._stream_error_outcome(error)
-                else:
-                    read_outcome = None
-
-                if read_outcome is not None:
+                    outcome = self._stream_error_outcome(error)
                     terminal = await join_cleanup(
                         self._finish_stream_attempt(
-                            state,
-                            permit,
-                            source,
-                            iterator,
-                            read_outcome,
+                            source_lifetime, state, permit, source, iterator, outcome
                         )
                     )
                     if self._should_retry_stream(
-                        read_outcome,
+                        outcome,
                         terminal,
-                        first_payload_sent=first_payload_sent,
+                        first_payload_sent=False,
                         attempt_index=attempt_index,
                         policy=policy,
                     ):
                         await self._delay(policy, attempt_index)
                         attempt_index += 1
-                        break
-                    self._raise_stream_outcome(read_outcome)
-
-                if type(chunk) is not SpeechChunk:
-                    outcome = _StreamOutcome(
-                        "failure",
-                        TypeError("invalid speech chunk"),
-                        "invalid_speech_chunk",
-                    )
-                    await join_cleanup(
-                        self._finish_stream_attempt(
-                            state,
-                            permit,
-                            source,
-                            iterator,
-                            outcome,
-                        )
-                    )
+                        continue
                     self._raise_stream_outcome(outcome)
-                if chunk.request_id != template.request_id or chunk.sequence != expected_sequence:
-                    outcome = _StreamOutcome(
-                        "failure",
-                        ValueError("speech chunk sequence mismatch"),
-                        "speech_chunk_sequence_mismatch",
-                    )
-                    await join_cleanup(
-                        self._finish_stream_attempt(
-                            state,
-                            permit,
-                            source,
-                            iterator,
-                            outcome,
+
+                while True:
+                    read_outcome: _StreamOutcome | None
+                    try:
+                        chunk = await iterator.__anext__()
+                    except StopAsyncIteration as error:
+                        missing = RuntimeError("provider_stream_missing_terminal_chunk")
+                        missing.__cause__ = error
+                        read_outcome = _StreamOutcome(
+                            "failure",
+                            missing,
+                            "stream_closed_without_terminal",
                         )
-                    )
-                    self._raise_stream_outcome(outcome)
-                expected_sequence += 1
-                if chunk.final:
-                    if chunk.pcm or not first_payload_sent:
+                    except BaseException as error:
+                        read_outcome = self._stream_error_outcome(error)
+                    else:
+                        read_outcome = None
+
+                    if read_outcome is not None:
+                        terminal = await join_cleanup(
+                            self._finish_stream_attempt(
+                                source_lifetime,
+                                state,
+                                permit,
+                                source,
+                                iterator,
+                                read_outcome,
+                            )
+                        )
+                        if self._should_retry_stream(
+                            read_outcome,
+                            terminal,
+                            first_payload_sent=first_payload_sent,
+                            attempt_index=attempt_index,
+                            policy=policy,
+                        ):
+                            await self._delay(policy, attempt_index)
+                            attempt_index += 1
+                            break
+                        self._raise_stream_outcome(read_outcome)
+
+                    if type(chunk) is not SpeechChunk:
                         outcome = _StreamOutcome(
                             "failure",
-                            ValueError("invalid terminal speech chunk"),
-                            "invalid_terminal_speech_chunk",
+                            TypeError("invalid speech chunk"),
+                            "invalid_speech_chunk",
                         )
                         await join_cleanup(
                             self._finish_stream_attempt(
+                                source_lifetime,
                                 state,
                                 permit,
                                 source,
                                 iterator,
                                 outcome,
                             )
                         )
                         self._raise_stream_outcome(outcome)
-                    try:
-                        extra = await iterator.__anext__()
-                    except StopAsyncIteration:
-                        pass
-                    except BaseException as error:
-                        outcome = self._stream_error_outcome(error)
+                    if (
+                        chunk.request_id != template.request_id
+                        or chunk.sequence != expected_sequence
+                    ):
+                        outcome = _StreamOutcome(
+                            "failure",
+                            ValueError("speech chunk sequence mismatch"),
+                            "speech_chunk_sequence_mismatch",
+                        )
                         await join_cleanup(
                             self._finish_stream_attempt(
+                                source_lifetime,
                                 state,
                                 permit,
                                 source,
                                 iterator,
                                 outcome,
                             )
                         )
                         self._raise_stream_outcome(outcome)
-                    else:
-                        del extra
+                    expected_sequence += 1
+                    if chunk.final:
+                        if chunk.pcm or not first_payload_sent:
+                            outcome = _StreamOutcome(
+                                "failure",
+                                ValueError("invalid terminal speech chunk"),
+                                "invalid_terminal_speech_chunk",
+                            )
+                            await join_cleanup(
+                                self._finish_stream_attempt(
+                                    source_lifetime,
+                                    state,
+                                    permit,
+                                    source,
+                                    iterator,
+                                    outcome,
+                                )
+                            )
+                            self._raise_stream_outcome(outcome)
+                        try:
+                            extra = await iterator.__anext__()
+                        except StopAsyncIteration:
+                            pass
+                        except BaseException as error:
+                            outcome = self._stream_error_outcome(error)
+                            await join_cleanup(
+                                self._finish_stream_attempt(
+                                    source_lifetime,
+                                    state,
+                                    permit,
+                                    source,
+                                    iterator,
+                                    outcome,
+                                )
+                            )
+                            self._raise_stream_outcome(outcome)
+                        else:
+                            del extra
+                            outcome = _StreamOutcome(
+                                "failure",
+                                RuntimeError("provider_stream_extra_after_terminal"),
+                                "duplicate_terminal_speech_chunk",
+                            )
+                            await join_cleanup(
+                                self._finish_stream_attempt(
+                                    source_lifetime,
+                                    state,
+                                    permit,
+                                    source,
+                                    iterator,
+                                    outcome,
+                                )
+                            )
+                            self._raise_stream_outcome(outcome)
+                        await join_cleanup(
+                            self._finish_stream_attempt(
+                                source_lifetime,
+                                state,
+                                permit,
+                                source,
+                                iterator,
+                                _StreamOutcome("success"),
+                            )
+                        )
+                        if operation is not None:
+                            operation.suspend_body()
+                        try:
+                            yield chunk
+                        finally:
+                            if operation is not None:
+                                operation.resume_body()
+                        return
+                    if not chunk.pcm:
                         outcome = _StreamOutcome(
                             "failure",
-                            RuntimeError("provider_stream_extra_after_terminal"),
-                            "duplicate_terminal_speech_chunk",
+                            ValueError("empty nonterminal speech chunk"),
+                            "empty_nonterminal_speech_chunk",
                         )
                         await join_cleanup(
                             self._finish_stream_attempt(
+                                source_lifetime,
                                 state,
                                 permit,
                                 source,
                                 iterator,
                                 outcome,
                             )
                         )
                         self._raise_stream_outcome(outcome)
-                    await join_cleanup(
-                        self._finish_stream_attempt(
-                            state,
-                            permit,
-                            source,
-                            iterator,
-                            _StreamOutcome("success"),
+                    first_payload_sent = True
+                    try:
+                        if operation is not None:
+                            operation.suspend_body()
+                        try:
+                            yield chunk
+                        finally:
+                            if operation is not None:
+                                operation.resume_body()
+                    except BaseException as error:
+                        outcome = self._stream_error_outcome(
+                            error,
+                            cancellation_evidence="stream_cancelled_after_payload",
                         )
-                    )
-                    yield chunk
-                    return
-                if not chunk.pcm:
-                    outcome = _StreamOutcome(
-                        "failure",
-                        ValueError("empty nonterminal speech chunk"),
-                        "empty_nonterminal_speech_chunk",
-                    )
-                    await join_cleanup(
-                        self._finish_stream_attempt(
-                            state,
-                            permit,
-                            source,
-                            iterator,
-                            outcome,
+                        await join_cleanup(
+                            self._finish_stream_attempt(
+                                source_lifetime, state, permit, source, iterator, outcome
+                            )
                         )
-                    )
-                    self._raise_stream_outcome(outcome)
-                first_payload_sent = True
-                try:
-                    yield chunk
-                except BaseException as error:
-                    outcome = self._stream_error_outcome(
-                        error,
-                        cancellation_evidence="stream_cancelled_after_payload",
-                    )
-                    await join_cleanup(
-                        self._finish_stream_attempt(state, permit, source, iterator, outcome)
-                    )
-                    self._raise_stream_outcome(outcome)
-            continue
-        raise RuntimeError("retry policy exhausted")
+                        self._raise_stream_outcome(outcome)
+                continue
+            raise RuntimeError("retry policy exhausted")
 
     @staticmethod
     def _stream_error_outcome(
         error: BaseException,
         *,
         cancellation_evidence: str = "stream_cancelled",
     ) -> _StreamOutcome:
         if isinstance(error, (ProviderNotSentCancellation, ProviderNotSentError)):
             return _StreamOutcome("not_sent", error)
         if isinstance(error, TransientProviderError):
@@ -520,37 +589,39 @@ class AttemptRunner:
         while True:
             linked = current.__cause__ or current.__context__
             if linked is None or id(linked) in seen:
                 break
             seen.add(id(linked))
             current = linked
         current.__context__ = secondary
 
     async def _finish_stream_attempt(
         self,
+        source_lifetime: _SourceLifetime,
         state: _AttemptState,
         permit: CircuitBreakerPermit | None,
         source: object | None,
         iterator: object | None,
         outcome: _StreamOutcome,
     ) -> str:
         try:
             await close_streams(iterator, source)
         except BaseException as close_error:
             try:
                 await self._record_provider_abort(permit)
             except BaseException as abort_error:
                 self._retain_stream_error_context(close_error, abort_error)
             if outcome.error is not None:
                 self._retain_stream_error_context(close_error, outcome.error)
             raise
 
+        source_lifetime.closed = True
         if outcome.kind == "success":
             await self._settle(state)
             await self._record_provider_success(permit)
             return "settled"
         if outcome.kind == "not_sent":
             not_sent_error = cast(
                 ProviderNotSentCancellation | ProviderNotSentError,
                 outcome.error,
             )
             try:

## tests/integration/providers/test_attempt_operation_lifetime.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/tests/integration/providers/test_attempt_operation_lifetime.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/providers/test_attempt_operation_lifetime.py
index e69de29..329a813 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/tests/integration/providers/test_attempt_operation_lifetime.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/providers/test_attempt_operation_lifetime.py
@@ -0,0 +1,273 @@
+from __future__ import annotations
+
+import asyncio
+from datetime import UTC, datetime
+
+import pytest
+from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
+from tuntun_core.services.providers.attempts import (
+    AttemptRunner,
+    RetryPolicy,
+    TransientProviderError,
+)
+from tuntun_testing.fake_clock import FakeClock
+from tuntun_testing.fake_providers import (
+    RecordingBudget,
+    RecordingRouteAuthorizer,
+    RecordingTurnAttempts,
+)
+
+from tests.integration.providers.test_attempt_runner import (
+    _BlockingSettlementBudget,
+    _reasoning_template,
+    _tts_template,
+)
+from tests.integration.providers.test_attempt_stream_cleanup import _ReadFailureSource
+from tests.integration.providers.test_output_pipeline import output_pipeline_case
+from tests.integration.providers.test_output_stream_cleanup import _retain_actual_streams
+
+
+@pytest.mark.asyncio
+async def test_drain_covers_preauthorization_and_ends_before_caller() -> None:
+    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
+    budget = RecordingBudget(clock)
+    tracker = PrivacyOperationTracker(None)
+    template = _reasoning_template()
+    binding = tracker.admit_turn(
+        household_id=template.household_id, turn_id=template.turn_id, permit=None
+    )
+    entered, release, returned, caller_release = (asyncio.Event() for _ in range(4))
+
+    async def preauthorize(_template):
+        entered.set()
+        await release.wait()
+
+    async def invoke(_route, _consumption):
+        return "ok"
+
+    runner = AttemptRunner(
+        RecordingRouteAuthorizer(clock),
+        budget,
+        RecordingTurnAttempts(budget),
+        clock,
+        pre_reservation_authorizer=preauthorize,
+        operations=tracker,
+    )
+
+    async def caller():
+        assert await runner.run(template, RetryPolicy(1, 0), invoke) == "ok"
+        returned.set()
+        await caller_release.wait()
+
+    task = asyncio.create_task(caller())
+    try:
+        await asyncio.wait_for(entered.wait(), 1)
+        drain = tracker.seal_turn(binding)
+        assert budget.reservation_ids == []
+        with pytest.raises(RuntimeError, match="operation_pending"):
+            drain.require_drained()
+        release.set()
+        await asyncio.wait_for(returned.wait(), 1)
+        drain.require_drained()
+        assert not task.done()
+    finally:
+        release.set()
+        caller_release.set()
+        await task
+
+
+def _setup(template, budget_type=RecordingBudget):
+    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
+    budget = budget_type(clock)
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(
+        household_id=template.household_id, turn_id=template.turn_id, permit=None
+    )
+    runner = AttemptRunner(
+        RecordingRouteAuthorizer(clock),
+        budget,
+        RecordingTurnAttempts(budget),
+        clock,
+        operations=tracker,
+    )
+    return runner, budget, tracker, binding
+
+
+@pytest.mark.asyncio
+async def test_repeated_cancellation_holds_terminal_settlement() -> None:
+    template = _reasoning_template()
+    runner, budget, tracker, binding = _setup(template, _BlockingSettlementBudget)
+
+    async def invoke(_route, _consumption):
+        return "ok"
+
+    task = asyncio.create_task(runner.run(template, RetryPolicy(1, 0), invoke))
+    await asyncio.wait_for(budget.settle_started.wait(), 1)
+    drain = tracker.seal_turn(binding)
+    for _ in range(2):
+        task.cancel()
+        await asyncio.sleep(0)
+        with pytest.raises(RuntimeError, match="operation_pending"):
+            drain.require_drained()
+    budget.allow_settle.set()
+    with pytest.raises(asyncio.CancelledError):
+        await task
+    drain.require_drained()
+
+
+@pytest.mark.asyncio
+async def test_retry_delay_is_covered_and_seal_denies_second_attempt(monkeypatch) -> None:
+    template = _reasoning_template()
+    runner, budget, tracker, binding = _setup(template)
+    entered, release = asyncio.Event(), asyncio.Event()
+
+    async def delay(_policy, _index):
+        entered.set()
+        await release.wait()
+
+    monkeypatch.setattr(runner, "_delay", delay)
+
+    async def invoke(_route, _consumption):
+        raise TransientProviderError(503, "never_sent", "retry")
+
+    task = asyncio.create_task(runner.run(template, RetryPolicy(2, 0), invoke))
+    await asyncio.wait_for(entered.wait(), 1)
+    drain = tracker.seal_turn(binding)
+    with pytest.raises(RuntimeError, match="operation_pending"):
+        drain.require_drained()
+    release.set()
+    with pytest.raises(RuntimeError, match="operation_turn_sealed"):
+        await task
+    assert len(budget.reservation_ids) == 1
+    drain.require_drained()
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("close_kind", ["normal", "failure", "factory_rejection"])
+async def test_suspended_stream_migrates_driver_and_closes_after_seal(close_kind) -> None:
+    template = _tts_template()
+    runner, budget, tracker, binding = _setup(template)
+    source = _ReadFailureSource(template.request_id, budget)
+
+    def invoke(route, _consumption):
+        source.bind(route)
+        return source
+
+    stream = runner.stream(template, RetryPolicy(1, 0), invoke)
+
+    async def first_driver():
+        return await anext(stream)
+
+    chunk = await asyncio.create_task(first_driver())
+    assert chunk.pcm == b"pcm"
+    await asyncio.sleep(0)
+    drain = tracker.seal_turn(binding)
+    with pytest.raises(RuntimeError, match="operation_pending"):
+        drain.require_drained()
+    loop = asyncio.get_running_loop()
+    original_factory = loop.get_task_factory()
+    failure = RuntimeError("close rejected")
+
+    async def failing_close():
+        raise failure
+
+    def rejecting_factory(_loop, coroutine, **kwargs):
+        raise failure
+
+    try:
+        if close_kind == "failure":
+            source.aclose = failing_close
+        elif close_kind == "factory_rejection":
+            loop.set_task_factory(rejecting_factory)
+        if close_kind == "normal":
+            await stream.aclose()
+            assert source.closed
+            drain.require_drained()
+        else:
+            with pytest.raises(RuntimeError) as caught:
+                await stream.aclose()
+            assert caught.value is failure
+            with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
+                drain.require_drained()
+    finally:
+        loop.set_task_factory(original_factory)
+
+
+@pytest.mark.asyncio
+async def test_never_started_stream_enters_nothing() -> None:
+    template = _tts_template()
+    runner, budget, tracker, binding = _setup(template)
+
+    def invoke(_route, _consumption):
+        raise AssertionError("must not invoke")
+
+    stream = runner.stream(template, RetryPolicy(1, 0), invoke)
+    tracker.seal_turn(binding).require_drained()
+    await stream.aclose()
+    assert budget.reservation_ids == []
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("exit_point", ["payload", "final", "injected_error"])
+async def test_actual_output_pipeline_preserves_original_streams_across_drivers(
+    monkeypatch, exit_point
+) -> None:
+    pipeline, _, response, route, context, budget, attempts = output_pipeline_case.__wrapped__()
+    tracker = PrivacyOperationTracker(None)
+    binding = tracker.admit_turn(
+        household_id=context.household_id, turn_id=context.turn_id, permit=None
+    )
+    pipeline._attempt_runner._operations = tracker
+    runners, sources = _retain_actual_streams(pipeline, monkeypatch)
+    outer = pipeline.synthesize(await pipeline.validate(response, route), context)
+
+    async def drive():
+        return await anext(outer)
+
+    try:
+        assert (await asyncio.create_task(drive())).pcm
+        if exit_point == "final":
+            assert (await asyncio.create_task(drive())).final
+        await asyncio.sleep(0)
+        drain = tracker.seal_turn(binding)
+        with pytest.raises(RuntimeError, match="operation_pending"):
+            drain.require_drained()
+        if exit_point == "injected_error":
+            error = RuntimeError("consumer failed")
+            with pytest.raises(RuntimeError) as caught:
+                await outer.athrow(error)
+            assert caught.value is error
+        else:
+            await outer.aclose()
+        drain.require_drained()
+        assert len(runners) == len(sources) == 1
+        assert runners[0].ag_frame is sources[0].ag_frame is None
+        assert len(budget.terminal_pairs) == len(attempts.completed) == 1
+    finally:
+        await outer.aclose()
+
+
+@pytest.mark.asyncio
+async def test_completion_failure_after_proven_source_close_does_not_poison_tracker() -> None:
+    template = _tts_template()
+    runner, budget, tracker, binding = _setup(template)
+    source = _ReadFailureSource(template.request_id, budget)
+    failure = RuntimeError("completion failed")
+
+    def complete(*_args):
+        raise failure
+
+    runner._turn_attempts.complete_reservation = complete
+
+    def invoke(route, _consumption):
+        source.bind(route)
+        return source
+
+    stream = runner.stream(template, RetryPolicy(1, 0), invoke)
+    await anext(stream)
+    drain = tracker.seal_turn(binding)
+    with pytest.raises(RuntimeError) as caught:
+        await stream.aclose()
+    assert caught.value is failure
+    assert source.closed
+    drain.require_drained()

## apps/core/src/tuntun_core/services/sessions/turn_coordinator.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/apps/core/src/tuntun_core/services/sessions/turn_coordinator.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/sessions/turn_coordinator.py
index 2d25646..3177c76 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/apps/core/src/tuntun_core/services/sessions/turn_coordinator.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/sessions/turn_coordinator.py
@@ -9,20 +9,25 @@ from dataclasses import dataclass
 from datetime import datetime
 from enum import StrEnum
 from typing import Any, Protocol, TypeVar
 from uuid import UUID
 
 from tuntun_contracts.budget import BudgetReconciliationRequest, TransportProof
 from tuntun_contracts.ports import BudgetPort, ClockPort, ReachyPort
 from tuntun_contracts.reachy import SafetyReceipt
 from tuntun_core.domain.offline import ConsentChallenge, OfflineMatch
 from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+from tuntun_core.services.privacy.operation_lifetime import (
+    PrivacyOperationTracker,
+    TurnBinding,
+    TurnDrain,
+)
 from tuntun_core.services.providers.privacy_admission import RoutePrivacyPermit
 
 _TaskResultT = TypeVar("_TaskResultT")
 _MAX_TRACKED_ATTEMPTS = 8
 _CONSENT_RESPONSE_REQUIRED = "active_consent_challenge_response_required"
 _CANCELLATION_REASONS = frozenset(
     {
         "cancel",
         "disconnect",
         "physical_stop",
@@ -195,41 +200,50 @@ class CancellationHealthRecorder:
 class TurnCoordinator:
     """Own exactly one household turn through its complete safety barrier."""
 
     def __init__(
         self,
         budget: BudgetPort,
         reachy: ReachyPort,
         clock: ClockPort,
         *,
         privacy_authority: PrivacyAuthorityStore | None = None,
+        operations: PrivacyOperationTracker | None = None,
         health: CancellationHealthRecorder | None = None,
         owner_recovery: OwnerRecoveryPort | None = None,
         safety_retry_limit: int = 3,
         safety_attempt_timeout: float = 0.250,
         tracked_join_timeout: float = 1.0,
         reconciliation_timeout: float = 2.0,
     ) -> None:
         if type(safety_retry_limit) is not int or not 1 <= safety_retry_limit <= 3:
             raise ValueError("invalid safety retry boundary")
         if not _valid_timeout(safety_attempt_timeout, maximum=0.500):
             raise ValueError("invalid safety attempt timeout")
         if not _valid_timeout(tracked_join_timeout, maximum=5.0):
             raise ValueError("invalid tracked join timeout")
         if not _valid_timeout(reconciliation_timeout, maximum=10.0):
             raise ValueError("invalid reconciliation timeout")
         if privacy_authority is not None and type(privacy_authority) is not PrivacyAuthorityStore:
             raise TypeError("privacy_authority must be an exact PrivacyAuthorityStore")
+        if operations is not None and (
+            type(operations) is not PrivacyOperationTracker
+            or operations.authority is not privacy_authority
+        ):
+            raise TypeError("operation_privacy_authority_mismatch")
         self._budget = budget
         self._reachy = reachy
         self._clock = clock
         self._privacy_authority = privacy_authority
+        self._operations = operations
+        self._operation_binding: TurnBinding | None = None
+        self._operation_drain: TurnDrain | None = None
         self._health = health or CancellationHealthRecorder()
         self._owner_recovery = owner_recovery
         self._safety_retry_limit = safety_retry_limit
         self._safety_attempt_timeout = float(safety_attempt_timeout)
         self._tracked_join_timeout = float(tracked_join_timeout)
         self._reconciliation_timeout = float(reconciliation_timeout)
 
         self._active: UUID | None = None
         self._state = CoordinatorState.IDLE
         self._tasks: dict[UUID, set[asyncio.Task[Any]]] = defaultdict(set)
@@ -252,46 +266,69 @@ class TurnCoordinator:
         return self._safety_blocked_record
 
     @property
     def health(self) -> CancellationHealthRecorder:
         return self._health
 
     @property
     def privacy_authority(self) -> PrivacyAuthorityStore | None:
         return self._privacy_authority
 
+    @property
+    def operations(self) -> PrivacyOperationTracker | None:
+        return self._operations
+
+    def require_operation_join_allowed(self, turn_id: UUID) -> None:
+        """Check the original requester before any owned-task indirection."""
+
+        _require_uuid(turn_id, name="turn_id")
+        if turn_id == self._active and self._operations is not None:
+            binding = self._operation_binding
+            if binding is None:
+                raise RuntimeError("operation_turn_binding_missing")
+            self._operations.require_not_joining(binding, asyncio.current_task())
+
     @property
     def requires_process_restart(self) -> bool:
         return self._process_restart_required
 
     async def start(
         self,
         turn_id: UUID,
         *,
+        household_id: UUID | None = None,
         privacy_permit: RoutePrivacyPermit | None = None,
     ) -> None:
         _require_uuid(turn_id, name="turn_id")
         async with self._lock:
             if self._state is CoordinatorState.SAFETY_BLOCKED:
                 raise RuntimeError("household safety blocked; owner recovery required")
             if self._state is not CoordinatorState.IDLE or self._active is not None:
                 raise RuntimeError("household conversation busy")
             if self._privacy_authority is None:
                 if privacy_permit is not None:
                     raise PermissionError("route_invalidated:privacy")
             else:
                 if (
                     type(privacy_permit) is not RoutePrivacyPermit
                     or privacy_permit.authority is not self._privacy_authority
                 ):
                     raise PermissionError("route_invalidated:privacy")
                 privacy_permit.require_current()
+            if self._operations is not None:
+                _require_uuid(household_id, name="household_id")
+                assert household_id is not None
+                self._operation_binding = self._operations.admit_turn(
+                    household_id=household_id,
+                    turn_id=turn_id,
+                    permit=privacy_permit,
+                )
             self._active = turn_id
             self._state = CoordinatorState.ACTIVE
             self.cancel_started.clear()
 
     def track_task(self, turn_id: UUID, task: asyncio.Task[Any]) -> None:
         _require_uuid(turn_id, name="turn_id")
         if not isinstance(task, asyncio.Task):
             raise TypeError("task must be an asyncio.Task")
         self._require_registration_open(turn_id)
         self._tasks[turn_id].add(task)
@@ -368,49 +405,54 @@ class TurnCoordinator:
     def tracked_attempts(self, turn_id: UUID) -> frozenset[tuple[UUID, UUID]]:
         """Return a content-free health projection of attempt identifiers."""
 
         _require_uuid(turn_id, name="turn_id")
         return frozenset(self._attempts.get(turn_id, ()))
 
     async def finish(self, turn_id: UUID) -> bool:
         """Run the normal full safety barrier and release exactly once."""
 
         _require_uuid(turn_id, name="turn_id")
+        self.require_operation_join_allowed(turn_id)
         async with self._lock:
             if turn_id != self._active or self._state is not CoordinatorState.ACTIVE:
                 return False
             if self._attempts.get(turn_id):
                 raise RuntimeError("turn_has_unsettled_budget_attempts")
+            self._seal_operations()
             self._state = CoordinatorState.CANCELLING
             barrier = self._create_barrier(turn_id, "normal_finish")
         await asyncio.shield(barrier)
         return True
 
     async def cancel(self, turn_id: UUID, reason: str) -> None:
         _require_uuid(turn_id, name="turn_id")
+        self.require_operation_join_allowed(turn_id)
         async with self._lock:
             if turn_id != self._active:
                 return
             safe_reason = _safe_cancellation_reason(reason)
             if self._state is CoordinatorState.SAFETY_BLOCKED:
                 raise SafetyBlockedError("turn_safety_blocked:owner_recovery_required")
             barrier = self._cancelling.get(turn_id)
             if barrier is None:
                 if self._state is not CoordinatorState.ACTIVE:
                     raise RuntimeError("turn cancellation owner missing")
+                self._seal_operations()
                 self._state = CoordinatorState.CANCELLING
                 barrier = self._create_barrier(turn_id, safe_reason)
                 self.cancel_started.set()
         await asyncio.shield(barrier)
 
     async def recover_safety_block(self, turn_id: UUID, proof: object) -> None:
         _require_uuid(turn_id, name="turn_id")
+        self.require_operation_join_allowed(turn_id)
         async with self._lock:
             if self._process_restart_required:
                 raise SafetyBlockedError("turn_safety_blocked:process_restart_required")
             if turn_id != self._active or self._state is not CoordinatorState.SAFETY_BLOCKED:
                 raise RuntimeError("turn is not safety blocked")
             if self._owner_recovery is None:
                 raise PermissionError("fresh_local_owner_recovery_required")
         await self._owner_recovery.require_fresh_local_owner(
             proof,
             action="turn.safety_recover",
@@ -418,20 +460,28 @@ class TurnCoordinator:
         )
         async with self._lock:
             if self._process_restart_required:
                 raise SafetyBlockedError("turn_safety_blocked:process_restart_required")
             if turn_id != self._active or self._state is not CoordinatorState.SAFETY_BLOCKED:
                 raise RuntimeError("turn is not safety blocked")
             self._state = CoordinatorState.CANCELLING
             barrier = self._create_barrier(turn_id, "verified_owner_recovery")
         await asyncio.shield(barrier)
 
+    def _seal_operations(self) -> None:
+        if self._operations is None:
+            return
+        binding = self._operation_binding
+        if binding is None:
+            raise RuntimeError("operation_turn_binding_missing")
+        self._operation_drain = self._operations.seal_turn(binding)
+
     def _require_registration_open(self, turn_id: UUID) -> None:
         if turn_id != self._active or self._state is CoordinatorState.IDLE:
             raise RuntimeError("stale turn")
         if self._state is not CoordinatorState.ACTIVE or turn_id in self._cancelling:
             raise RuntimeError("turn cancellation in progress")
 
     def _create_barrier(self, turn_id: UUID, reason: str) -> asyncio.Task[None]:
         try:
             barrier = self._spawn_owned(
                 lambda: self._run_cancellation_barrier(turn_id, reason),
@@ -505,20 +555,21 @@ class TurnCoordinator:
             except BaseException as error:
                 self._health.record_barrier_exception(error)
 
         task.add_done_callback(observed)
         return task
 
     async def _run_cancellation_barrier(self, turn_id: UUID, reason: str) -> None:
         barrier_verified = False
         failure_codes: tuple[str, ...] = ()
         try:
+            self.require_operation_join_allowed(turn_id)
             tasks = tuple(self._tasks.get(turn_id, ()))
             first_reachy_attempt_started = asyncio.get_running_loop().create_future()
 
             try:
                 safety = self._retain_background(
                     self._spawn_owned(
                         lambda: self._retry_reachy_safety(
                             turn_id,
                             first_reachy_attempt_started,
                         ),
@@ -560,27 +611,38 @@ class TurnCoordinator:
             join_failed = False
             try:
                 stubborn_tasks = await asyncio.shield(task_join)
             except BaseException as error:
                 join_failed = True
                 stubborn_tasks = tasks
                 failure_codes = (*failure_codes, f"tracked_tasks:{type(error).__name__}")
 
             reconciliation: asyncio.Task[tuple[Any, ...]] | None = None
             reconciliation_error: BaseException | None = None
-            if not join_failed and not stubborn_tasks:
+            operation_error: BaseException | None = None
+            if not join_failed and not stubborn_tasks and self._operation_drain is not None:
+                try:
+                    await self._operation_drain.wait(
+                        deadline=asyncio.get_running_loop().time() + self._tracked_join_timeout
+                    )
+                    self._operation_drain.require_drained()
+                except BaseException as error:
+                    operation_error = error
+            if not join_failed and not stubborn_tasks and operation_error is None:
                 if self._live_reconciliation_tasks(turn_id):
                     reconciliation_error = SafetyBlockedError(
                         "turn_safety_blocked:prior_reconciliation_live"
                     )
                 else:
                     try:
+                        if self._operation_drain is not None:
+                            self._operation_drain.require_drained()
                         request = self._reconciliation_request(turn_id, reason)
                         reconciliation = self._retain_reconciliation(
                             turn_id,
                             self._retain_background(
                                 self._spawn_owned(
                                     lambda: self._budget.reconcile_turn(request),
                                     name=f"budget_reconciliation:{turn_id}",
                                 )
                             ),
                         )
@@ -601,20 +663,25 @@ class TurnCoordinator:
                     except BaseException as error:
                         reconciliation_error = error
 
             if not safety_verified:
                 raise SafetyBlockedError("turn_safety_blocked:owner_recovery_required")
             if join_failed:
                 raise SafetyBlockedError("turn_safety_blocked:tracked_task_restart_required")
             if stubborn_tasks:
                 failure_codes = (*failure_codes, "tracked_tasks:timeout")
                 raise SafetyBlockedError("turn_safety_blocked:tracked_task_restart_required")
+            if operation_error is not None:
+                failure_codes = (*failure_codes, "provider_operations:unproven")
+                raise SafetyBlockedError(
+                    "turn_safety_blocked:provider_operations_unproven"
+                ) from operation_error
             if reconciliation_error is not None:
                 failure_codes = (
                     *failure_codes,
                     f"reconciliation:{type(reconciliation_error).__name__}",
                 )
                 if isinstance(reconciliation_error, TimeoutError):
                     raise SafetyBlockedError(
                         "turn_safety_blocked:reconciliation_timeout"
                     ) from reconciliation_error
                 if isinstance(reconciliation_error, asyncio.CancelledError):
@@ -624,21 +691,27 @@ class TurnCoordinator:
                 raise reconciliation_error
             if self._live_reconciliation_tasks(turn_id):
                 failure_codes = (*failure_codes, "reconciliation:still_live")
                 raise SafetyBlockedError("turn_safety_blocked:prior_reconciliation_live")
             barrier_verified = True
         finally:
             async with self._lock:
                 if self._cancelling.get(turn_id) is asyncio.current_task():
                     self._cancelling.pop(turn_id, None)
                 if barrier_verified:
-                    self._release_turn(turn_id)
+                    try:
+                        self._release_turn(turn_id)
+                    except BaseException:
+                        self._latch_barrier_failure(
+                            turn_id, reason, ("provider_operations:release_unproven",)
+                        )
+                        raise
                 else:
                     self._latch_barrier_failure(turn_id, reason, failure_codes)
 
     def _reconciliation_request(
         self,
         turn_id: UUID,
         reason: str,
     ) -> BudgetReconciliationRequest:
         proofs = self._reconciliation_proofs.get(turn_id)
         if proofs is None:
@@ -759,20 +832,27 @@ class TurnCoordinator:
     async def _invoke_reachy_stop(
         self,
         turn_id: UUID,
         first_attempt_started: asyncio.Future[None],
     ) -> SafetyReceipt:
         if not first_attempt_started.done():
             first_attempt_started.set_result(None)
         return await self._reachy.stop_all(turn_id)
 
     def _release_turn(self, turn_id: UUID) -> None:
+        if self._operations is not None:
+            binding = self._operation_binding
+            if binding is None:
+                raise RuntimeError("operation_turn_binding_missing")
+            self._operations.retire_turn(binding)
+            self._operation_binding = None
+            self._operation_drain = None
         self._active = None
         self._state = CoordinatorState.IDLE
         self._safety_blocked_record = None
         self._process_restart_required = False
         self._tasks.pop(turn_id, None)
         self._attempts.pop(turn_id, None)
         self._reconciliation_proofs.pop(turn_id, None)
         self._reconciliation_tasks.pop(turn_id, None)
 
     def _latch_barrier_failure(

## apps/core/src/tuntun_core/services/sessions/manager.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/apps/core/src/tuntun_core/services/sessions/manager.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/sessions/manager.py
index 80a09a2..fa5117d 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/apps/core/src/tuntun_core/services/sessions/manager.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/sessions/manager.py
@@ -177,21 +177,21 @@ class SessionManager:
                     raise SessionRejected(reason="busy", retry_after_ms=1_000)
                 if self._coordinator.state is CoordinatorState.SAFETY_BLOCKED:
                     raise SessionRejected(
                         reason="safety_blocked",
                         retry_after_ms=None,
                     )
                 await self._admit_deferred_if_safe_locked(self._deferred_for_turn)
                 if self._active is not None:
                     raise SessionRejected(reason="busy", retry_after_ms=1_000)
                 try:
-                    await self._start_with_privacy(turn_id, permit)
+                    await self._start_with_privacy(household_id, turn_id, permit)
                 except _RejectedStart:
                     raise
                 except PermissionError as error:
                     raise self._privacy_rejection() from error
                 except RuntimeError as error:
                     raise self._current_rejection() from error
                 admission = SessionAdmission(
                     household_id=household_id,
                     turn_id=turn_id,
                     context_session_id=context_id,
@@ -203,20 +203,21 @@ class SessionManager:
                 self._context_session_households[context_id] = household_id
                 if one_turn_context:
                     self._one_turn_context_turns.add(turn_id)
                 return admission
         except _RejectedStart as rejected:
             await self._cleanup_rejected_start(rejected.turn_id)
             raise self._privacy_rejection() from None
 
     async def finish(self, turn_id: UUID) -> bool:
         _require_uuid(turn_id, name="turn_id")
+        self._coordinator.require_operation_join_allowed(turn_id)
         cancellation = self._operations.get((turn_id, "cancel"))
         if cancellation is not None:
             await asyncio.shield(cancellation)
             return False
         operation = self._operations.get((turn_id, "finish"))
         if operation is None:
             fallback = False
             async with self._lock:
                 operation = self._operations.get((turn_id, "finish"))
                 if operation is None:
@@ -262,20 +263,21 @@ class SessionManager:
                     self._cleanup_turn_context_locked(turn_id)
                     try:
                         await self._admit_deferred_if_safe_locked(turn_id)
                     except _RejectedStart as rejected:
                         rejected_start = rejected
             if rejected_start is not None:
                 await self._cleanup_rejected_start(rejected_start.turn_id)
 
     async def cancel(self, turn_id: UUID, reason: str) -> None:
         _require_uuid(turn_id, name="turn_id")
+        self._coordinator.require_operation_join_allowed(turn_id)
         operation = self._operations.get((turn_id, "cancel"))
         if operation is None:
             fallback = False
             async with self._lock:
                 operation = self._operations.get((turn_id, "cancel"))
                 if operation is None:
                     self._synchronize_release()
                     if self._active is None or self._active.turn_id != turn_id:
                         return
                     self._ending_turns.add(turn_id)
@@ -419,45 +421,49 @@ class SessionManager:
         context_session_id = _admission_context_session_id(deferred)
         if (
             context_session_id in self._ending_context_sessions
             or context_session_id in self._ended_context_sessions
         ):
             self._clear_deferred_locked()
             return None
         try:
             if permit is not None:
                 permit.require_current()
-            await self._start_with_privacy(deferred.turn_id, permit)
+            await self._start_with_privacy(deferred.household_id, deferred.turn_id, permit)
         except PermissionError:
             self._clear_deferred_locked()
             return None
         except _RejectedStart:
             self._clear_deferred_locked()
             raise
         self._active = deferred
         self._turn_context_sessions[deferred.turn_id] = context_session_id
         self._known_context_sessions.add(context_session_id)
         self._context_session_households[context_session_id] = deferred.household_id
         if deferred.one_turn_context:
             self._one_turn_context_turns.add(deferred.turn_id)
         self._clear_deferred_locked()
         return deferred
 
     async def _start_with_privacy(
         self,
+        household_id: UUID,
         turn_id: UUID,
         permit: RoutePrivacyPermit | None,
     ) -> None:
-        if self._coordinator.privacy_authority is None:
+        if self._coordinator.operations is not None:
+            await self._coordinator.start(turn_id, household_id=household_id, privacy_permit=permit)
+        elif self._coordinator.privacy_authority is None:
             await self._coordinator.start(turn_id)
             return
-        await self._coordinator.start(turn_id, privacy_permit=permit)
+        else:
+            await self._coordinator.start(turn_id, privacy_permit=permit)
         try:
             if permit is not None:
                 permit.require_current()
         except PermissionError as error:
             raise _RejectedStart(turn_id) from error
 
     def _capture_privacy_permit(self) -> RoutePrivacyPermit | None:
         try:
             return capture_privacy_permit(self._coordinator.privacy_authority)
         except PermissionError as error:

## tests/integration/test_provider_operation_drain.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/tests/integration/test_provider_operation_drain.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_provider_operation_drain.py
index e69de29..b1521c9 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/tests/integration/test_provider_operation_drain.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_provider_operation_drain.py
@@ -0,0 +1,340 @@
+from __future__ import annotations
+
+import asyncio
+from datetime import UTC, datetime
+from uuid import uuid4
+
+import pytest
+from tuntun_core.domain.conversation import TurnEvent, TurnState, transition
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+from tuntun_core.services.privacy.operation_lifetime import (
+    CoverageFaultCode,
+    PrivacyOperationTracker,
+    TurnDrain,
+)
+from tuntun_core.services.sessions.manager import SessionManager
+from tuntun_core.services.sessions.turn_coordinator import (
+    CoordinatorState,
+    SafetyBlockedError,
+    TurnCoordinator,
+)
+from tuntun_testing.fake_clock import FakeClock
+
+from tests.integration.test_native_session_admission import _authority
+from tests.integration.test_turn_cancellation import _BudgetFake, _ReachyFake
+
+
+async def _event(event: asyncio.Event) -> None:
+    async with asyncio.timeout(5.0):
+        await event.wait()
+
+
+def _composition(*, timeout: float = 1.0, recovery=None):
+    tracker = PrivacyOperationTracker(None)
+    budget = _BudgetFake()
+    reachy = _ReachyFake()
+    coordinator = TurnCoordinator(
+        budget,
+        reachy,
+        FakeClock(datetime(2026, 9, 21, tzinfo=UTC)),
+        operations=tracker,
+        owner_recovery=recovery,
+        tracked_join_timeout=timeout,
+    )
+    return tracker, budget, reachy, coordinator, SessionManager(coordinator)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("normal_finish", (False, True))
+async def test_actual_session_waits_for_unregistered_lexical_body(
+    normal_finish: bool, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    tracker, budget, reachy, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    entered, release, waiting = asyncio.Event(), asyncio.Event(), asyncio.Event()
+    original_wait = TurnDrain.wait
+
+    async def observed_wait(drain: TurnDrain, *, deadline: float) -> None:
+        waiting.set()
+        await original_wait(drain, deadline=deadline)
+
+    monkeypatch.setattr(TurnDrain, "wait", observed_wait)
+
+    async def body() -> None:
+        lease = tracker.enter(binding)
+        try:
+            entered.set()
+            await release.wait()
+        finally:
+            lease.finish_body()
+
+    work = asyncio.create_task(body())
+    completion = None
+    try:
+        await _event(entered)
+        completion = asyncio.create_task(
+            sessions.finish(turn) if normal_finish else sessions.cancel(turn, "privacy")
+        )
+        await _event(waiting)
+        assert reachy.stopped_turns == [turn]
+        assert not work.done() and not completion.done()
+        assert coordinator.state is CoordinatorState.CANCELLING
+        assert not budget.reconciliations
+        with pytest.raises(RuntimeError, match="operation_turn_sealed"):
+            tracker.enter(binding)
+        release.set()
+        async with asyncio.timeout(5.0):
+            await asyncio.gather(work, completion)
+        assert len(budget.reconciliations) == 1
+        assert coordinator.state is CoordinatorState.IDLE
+        assert sessions.active is None
+        with pytest.raises(RuntimeError, match="operation_invalid_binding"):
+            tracker.enter(binding)
+        # A retired binding does not consume the singleton's next admission slot.
+        next_turn = uuid4()
+        await sessions.open(household, next_turn)
+        assert await sessions.finish(next_turn)
+    finally:
+        release.set()
+        tasks = [work] if completion is None else [work, completion]
+        async with asyncio.timeout(5.0):
+            await asyncio.gather(*tasks, return_exceptions=True)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("manager", (False, True))
+@pytest.mark.parametrize("normal_finish", (False, True))
+async def test_original_operation_requester_cannot_join_itself(
+    manager: bool, normal_finish: bool
+) -> None:
+    tracker, budget, reachy, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    lease = tracker.enter(tracker.require_active_turn(household_id=household, turn_id=turn))
+    owner = sessions if manager else coordinator
+    try:
+        with pytest.raises(RuntimeError, match="operation_self_join"):
+            if normal_finish:
+                await owner.finish(turn)
+            else:
+                await owner.cancel(turn, "privacy")
+        assert coordinator.state is CoordinatorState.ACTIVE
+        assert sessions.inflight_operation_count == 0
+        assert not budget.reconciliations and not reachy.stopped_turns
+    finally:
+        lease.finish_body()
+    assert await sessions.finish(turn)
+
+
+@pytest.mark.asyncio
+async def test_requester_check_also_precedes_existing_manager_operation_await(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    tracker, budget, _, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    lease = tracker.enter(tracker.require_active_turn(household_id=household, turn_id=turn))
+    waiting = asyncio.Event()
+    original_wait = TurnDrain.wait
+
+    async def observed_wait(drain: TurnDrain, *, deadline: float) -> None:
+        waiting.set()
+        await original_wait(drain, deadline=deadline)
+
+    monkeypatch.setattr(TurnDrain, "wait", observed_wait)
+    cancellation = asyncio.create_task(sessions.cancel(turn, "privacy"))
+    try:
+        await _event(waiting)
+        assert sessions.inflight_operation_count == 1
+        with pytest.raises(RuntimeError, match="operation_self_join"):
+            await sessions.cancel(turn, "privacy")
+        with pytest.raises(RuntimeError, match="operation_self_join"):
+            await sessions.finish(turn)
+        assert not budget.reconciliations
+        assert not cancellation.done()
+    finally:
+        lease.finish_body()
+        async with asyncio.timeout(5.0):
+            await cancellation
+    assert coordinator.state is CoordinatorState.IDLE
+
+
+@pytest.mark.asyncio
+async def test_timeout_retains_turn_until_actual_body_finishes_and_owner_recovers() -> None:
+    proof = object()
+
+    class Recovery:
+        async def require_fresh_local_owner(self, supplied, *, action, turn_id) -> None:
+            assert supplied is proof and action == "turn.safety_recover" and turn_id == turn
+
+    tracker, budget, _, coordinator, sessions = _composition(timeout=0.01, recovery=Recovery())
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    entered, release = asyncio.Event(), asyncio.Event()
+
+    async def body() -> None:
+        lease = tracker.enter(binding)
+        try:
+            entered.set()
+            await release.wait()
+        finally:
+            lease.finish_body()
+
+    work = asyncio.create_task(body())
+    try:
+        await _event(entered)
+        with pytest.raises(SafetyBlockedError, match="provider_operations_unproven"):
+            await sessions.cancel(turn, "privacy")
+        assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+        assert not work.done() and not budget.reconciliations
+        assert coordinator.is_current(turn)
+        release.set()
+        await work
+        await coordinator.recover_safety_block(turn, proof)
+        assert len(budget.reconciliations) == 1
+        assert coordinator.state is CoordinatorState.IDLE
+    finally:
+        release.set()
+        async with asyncio.timeout(5.0):
+            await asyncio.gather(work, return_exceptions=True)
+
+
+@pytest.mark.asyncio
+async def test_coverage_fault_at_known_zero_never_allows_budget_scan() -> None:
+    tracker, budget, reachy, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    lease = tracker.enter(tracker.require_active_turn(household_id=household, turn_id=turn))
+    tracker.coverage_failed(code=CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
+    lease.finish_body()
+    with pytest.raises(SafetyBlockedError, match="provider_operations_unproven"):
+        await sessions.cancel(turn, "privacy")
+    assert reachy.stopped_turns == [turn]
+    assert not budget.reconciliations
+    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+
+
+def test_coordinator_rejects_foreign_native_tracker() -> None:
+    authority, foreign = PrivacyAuthorityStore(uuid4()), PrivacyAuthorityStore(uuid4())
+    with pytest.raises(TypeError, match="operation_privacy_authority_mismatch"):
+        TurnCoordinator(
+            _BudgetFake(),
+            _ReachyFake(),
+            FakeClock(datetime(2026, 9, 21, tzinfo=UTC)),
+            privacy_authority=authority,
+            operations=PrivacyOperationTracker(foreign),
+        )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("normal_finish", (False, True))
+async def test_cancelled_manager_waiter_leaves_operation_barrier_owned(
+    normal_finish: bool, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    tracker, budget, _, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    entered, release, waiting = asyncio.Event(), asyncio.Event(), asyncio.Event()
+    original_wait = TurnDrain.wait
+
+    async def observed_wait(drain: TurnDrain, *, deadline: float) -> None:
+        waiting.set()
+        await original_wait(drain, deadline=deadline)
+
+    monkeypatch.setattr(TurnDrain, "wait", observed_wait)
+
+    async def body() -> None:
+        lease = tracker.enter(binding)
+        try:
+            entered.set()
+            await release.wait()
+        finally:
+            lease.finish_body()
+
+    work = asyncio.create_task(body())
+    completion = None
+    owned = ()
+    try:
+        await _event(entered)
+        completion = asyncio.create_task(
+            sessions.finish(turn) if normal_finish else sessions.cancel(turn, "privacy")
+        )
+        await _event(waiting)
+        owned = tuple(sessions._operations.values())
+        assert len(owned) == 1
+        completion.cancel()
+        with pytest.raises(asyncio.CancelledError):
+            await completion
+        assert not owned[0].done() and not work.done()
+        assert coordinator.state is CoordinatorState.CANCELLING
+        assert not budget.reconciliations
+        release.set()
+        async with asyncio.timeout(5.0):
+            await asyncio.gather(work, *owned)
+        assert coordinator.state is CoordinatorState.IDLE
+        assert sessions.active is None
+        assert len(budget.reconciliations) == 1
+    finally:
+        release.set()
+        tasks = [work, *owned]
+        if completion is not None:
+            tasks.append(completion)
+        async with asyncio.timeout(5.0):
+            await asyncio.gather(*tasks, return_exceptions=True)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("native_change", ("unchanged", "closed", "reopened"))
+async def test_tracked_deferred_admission_keeps_exact_household_and_original_native_permit(
+    native_change: str,
+) -> None:
+    authority = _authority()
+    tracker = PrivacyOperationTracker(authority)
+    coordinator = TurnCoordinator(
+        _BudgetFake(),
+        _ReachyFake(),
+        FakeClock(datetime(2026, 9, 21, tzinfo=UTC)),
+        privacy_authority=authority,
+        operations=tracker,
+    )
+    sessions = SessionManager(coordinator)
+    household, turn, deferred = uuid4(), uuid4(), uuid4()
+    await sessions.open(household, turn)
+    try:
+        assert await sessions.queue_deferred_wake_from_transition(
+            transition(TurnState.SPEAKING, TurnEvent.WAKE),
+            active_turn_id=turn,
+            household_id=household,
+            deferred_turn_id=deferred,
+        )
+        if native_change != "unchanged":
+            authority.close_and_capture()
+        if native_change == "reopened":
+            authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+        assert await sessions.finish(turn)
+        if native_change == "unchanged":
+            binding = tracker.require_active_turn(household_id=household, turn_id=deferred)
+            lease = tracker.enter(binding)
+            lease.finish_body()
+            with pytest.raises(RuntimeError, match="operation_unknown_turn"):
+                tracker.require_active_turn(household_id=uuid4(), turn_id=deferred)
+        else:
+            assert coordinator.state is CoordinatorState.IDLE
+            assert sessions.active is None and sessions.deferred_wake is None
+            with pytest.raises(RuntimeError, match="operation_unknown_turn"):
+                tracker.require_active_turn(household_id=household, turn_id=deferred)
+            if authority.is_closed:
+                authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+            fresh = uuid4()
+            await sessions.open(household, fresh)
+            binding = tracker.require_active_turn(household_id=household, turn_id=fresh)
+            lease = tracker.enter(binding)
+            lease.finish_body()
+    finally:
+        active = coordinator.active_turn_id()
+        if active is not None:
+            await sessions.cancel(active, "shutdown")

## tests/integration/budget/test_provider_operation_budget_drain.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/tests/integration/budget/test_provider_operation_budget_drain.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/budget/test_provider_operation_budget_drain.py
index e69de29..7128acb 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/tests/integration/budget/test_provider_operation_budget_drain.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/budget/test_provider_operation_budget_drain.py
@@ -0,0 +1,183 @@
+from __future__ import annotations
+
+# Unique module name permits collection alongside the session drain regressions.
+import asyncio
+import threading
+from dataclasses import replace
+from uuid import UUID
+
+import pytest
+from tuntun_contracts.base import canonical_bytes
+from tuntun_contracts.budget import BudgetReconciliationRequest, BudgetReservationRequest
+from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
+from tuntun_core.services.budget.guard import BudgetGuard, BudgetTurnBindingV1
+from tuntun_core.services.budget.month import singapore_month_key
+from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker, TurnDrain
+from tuntun_core.services.providers.attempts import AttemptRunner, RetryPolicy
+from tuntun_core.services.sessions.manager import SessionManager
+from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator
+from tuntun_testing.fake_providers import RecordingRouteAuthorizer
+
+from tests.integration.budget.test_turn_cancellation_drain import (
+    _durable_state,
+    _event,
+    _SyntheticReachy,
+)
+from tests.integration.providers.test_attempt_runner import _reasoning_template
+
+pytest_plugins = ("tests.fixtures.provider_routes", "tests.fixtures.budget")
+
+
+class _ObservedBudget:
+    def __init__(self, guard: BudgetGuard, terminal: asyncio.Event) -> None:
+        self.guard = guard
+        self.terminal = terminal
+        self.scans_after_terminal: list[bool] = []
+        self.reservations: list[BudgetReservationRequest] = []
+
+    async def reserve(self, request: BudgetReservationRequest):
+        self.reservations.append(request)
+        return await self.guard.reserve(request)
+
+    async def reconcile_turn(self, request: BudgetReconciliationRequest):
+        self.scans_after_terminal.append(self.terminal.is_set())
+        return await self.guard.reconcile_turn(request)
+
+
+@pytest.mark.asyncio
+async def test_unregistered_runner_drain_discovers_commit_after_cancelled_reserve(
+    route_uow_factory,
+    route_clock,
+    catalog,
+    provider_reviews,
+    budget_evidence,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    guard = BudgetGuard(
+        route_uow_factory,
+        route_clock,
+        catalog,
+        provider_reviews,
+        budget_evidence,
+        hard_limit=150_000_000,
+        soft_limit=100_000_000,
+    )
+    template = replace(_reasoning_template(), month_key=singapore_month_key(route_clock.now()))
+    entered = asyncio.Event()
+    allow_reserve = asyncio.Event()
+    commit_entered = asyncio.Event()
+    allow_commit = threading.Event()
+    terminal = asyncio.Event()
+    drain_entered = asyncio.Event()
+    tracker = PrivacyOperationTracker(None)
+    budget = _ObservedBudget(guard, terminal)
+    coordinator = TurnCoordinator(
+        budget, _SyntheticReachy(), route_clock, operations=tracker, tracked_join_timeout=5.0
+    )
+    sessions = SessionManager(coordinator)
+
+    async def before_reserve(_template) -> None:
+        entered.set()
+        await allow_reserve.wait()
+
+    runner = AttemptRunner(
+        RecordingRouteAuthorizer(route_clock),
+        budget,
+        coordinator,
+        route_clock,
+        pre_reservation_authorizer=before_reserve,
+        operations=tracker,
+    )
+    invoked: list[bool] = []
+
+    async def invoke(_route, _consumption) -> str:
+        invoked.append(True)
+        raise AssertionError("cancelled reserve must never reach a provider")
+
+    async def run_attempt() -> None:
+        try:
+            await runner.run(template, RetryPolicy(1, 0), invoke)
+        finally:
+            terminal.set()
+
+    loop = asyncio.get_running_loop()
+    original_commit = UnitOfWork.commit
+    held = False
+
+    def gated_commit(uow: UnitOfWork) -> None:
+        nonlocal held
+        if not held:
+            held = True
+            loop.call_soon_threadsafe(commit_entered.set)
+            if not allow_commit.wait(5.0):
+                raise TimeoutError("test commit gate was not released")
+        original_commit(uow)
+
+    monkeypatch.setattr(UnitOfWork, "commit", gated_commit)
+    original_wait = TurnDrain.wait
+
+    async def observed_wait(drain: TurnDrain, *, deadline: float) -> None:
+        drain_entered.set()
+        await original_wait(drain, deadline=deadline)
+
+    monkeypatch.setattr(TurnDrain, "wait", observed_wait)
+    work: asyncio.Task[None] | None = None
+    cancellation: asyncio.Task[None] | None = None
+    try:
+        await sessions.open(template.household_id, template.turn_id)
+        work = asyncio.create_task(run_attempt())
+        await _event(entered)
+        cancellation = asyncio.create_task(sessions.cancel(template.turn_id, "privacy"))
+        await _event(drain_entered)
+        assert not budget.scans_after_terminal and not cancellation.done()
+        assert coordinator.tracked_attempts(template.turn_id) == frozenset()
+        allow_reserve.set()
+        await _event(commit_entered)
+        work.cancel()
+        allow_commit.set()
+        with pytest.raises(asyncio.CancelledError):
+            await work
+        await cancellation
+        request = budget.reservations[0]
+        async with route_uow_factory() as uow:
+            reservation_id = await uow.run_sync(
+                lambda db: UUID(
+                    db.exec_driver_sql(
+                        "SELECT id FROM budget_reservations WHERE request_id=? AND attempt_id=?",
+                        (str(request.request_id), str(request.attempt_id)),
+                    ).scalar_one()
+                )
+            )
+            await uow.rollback()
+        after = await _durable_state(route_uow_factory, reservation_id)
+        expected_binding = canonical_bytes(
+            BudgetTurnBindingV1(
+                household_id=template.household_id,
+                turn_id=template.turn_id,
+                request_id=request.request_id,
+                attempt_id=request.attempt_id,
+            )
+        ).decode("utf-8")
+        assert (budget.scans_after_terminal, after[0][:2]) == (
+            [True],
+            ("released", "finished"),
+        )
+        assert after[1:] == (expected_binding, 0, 0)
+        assert not invoked
+        assert coordinator.tracked_attempts(template.turn_id) == frozenset()
+        assert (
+            await guard.reconcile_turn(
+                BudgetReconciliationRequest(turn_id=template.turn_id, proofs=())
+            )
+            == ()
+        )
+        assert await _durable_state(route_uow_factory, reservation_id) == after
+    finally:
+        allow_reserve.set()
+        allow_commit.set()
+        if work is not None and not work.done():
+            work.cancel()
+        tasks = [task for task in (work, cancellation) if task is not None]
+        if tasks:
+            async with asyncio.timeout(10.0):
+                await asyncio.gather(*tasks, return_exceptions=True)

## apps/core/src/tuntun_core/bootstrap/container.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/apps/core/src/tuntun_core/bootstrap/container.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/container.py
index d8240e2..46c9336 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/apps/core/src/tuntun_core/bootstrap/container.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/container.py
@@ -263,20 +263,21 @@ from tuntun_core.services.personalized_turn_context import (
     ProviderTurnContext,
     SessionLanguageRegistry,
 )
 from tuntun_core.services.policy.action_registry import ActionRegistry
 from tuntun_core.services.policy.engine import PolicyEngine
 from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
 from tuntun_core.services.privacy.component_reconciliation import (
     ACK_NAMES,
     PrivacyComponentReconciler,
 )
+from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
 from tuntun_core.services.privacy.route_receipts import PrivacyRouteReceiptRepository
 from tuntun_core.services.providers.attempts import (
     AttemptRunner,
     AttemptTemplate,
     TransientProviderError,
 )
 from tuntun_core.services.providers.call_repository import ProviderCallRepository
 from tuntun_core.services.providers.consent_guard import ConsentEvidenceService, ConsentHmacVerifier
 from tuntun_core.services.providers.defaults import (
     ProviderDefaultsDocumentV1,
@@ -1054,20 +1055,21 @@ def _build_production_qwen_fallback_runtime(
     *,
     sqlcipher_uow_factory: AsyncUnitOfWorkFactory,
     clock: ClockPort,
     route_authorizer: RouteAuthorizationService,
     budget_guard: BudgetGuard,
     budget_evidence: BudgetEvidenceService,
     provider_gateway: ProviderGateway,
     provider_defaults: ProviderDefaultsDocumentV1,
     activation_store: SqlQwenActivationStore,
     provider_circuit_breakers: Mapping[ProviderCircuitKey, CircuitBreaker] | None = None,
+    operations: PrivacyOperationTracker | None = None,
     provider_secret_provider: SecretProvider | None,
     commitment_root: bytes,
     commitment_key_id: str,
     runtime_provider_identities: RuntimeProviderIdentityReader | None = None,
     allow_test_provider_secret_provider: bool = False,
 ) -> ProductionQwenFallbackRuntime:
     enabled = _qwen_runtime_enabled(provider_defaults)
     provider_secret_provider = _production_provider_secret_provider(
         provider_secret_provider,
         enabled=enabled,
@@ -1136,20 +1138,21 @@ def _build_production_qwen_fallback_runtime(
             budget_guard,
             _DetachedProviderTurnAttempts(),
             clock,
             pre_reservation_authorizer=_ProductionQwenPreReservationAuthorizer(
                 enabled=enabled,
                 uow_factory=sqlcipher_uow_factory,
                 activation_store=activation_store,
                 clock=clock,
             ),
             provider_circuit_breakers=provider_circuit_breakers,
+            operations=operations,
         ),
         primary_client=primary_client,
         fallback_client=fallback_client,
         gate=gate,
         route_claims=route_claims,
         templates=ProductionReasoningTemplateFactory(
             commitment_root=commitment_root,
             key_id=commitment_key_id,
         ),
         clock=clock,
@@ -1177,45 +1180,53 @@ class CoreContainer:
         "clock",
         "route_authorizer",
         "budget_evidence",
         "budget_guard",
         "redaction_receipt_repository",
         "privacy_route_receipt_repository",
         "provider_call_repository",
         "provider_gateway",
         "resilience",
         "qwen_fallback",
+        "operations",
     )
 
     def __init__(
         self,
         *,
         sqlcipher_uow_factory: AsyncUnitOfWorkFactory,
         clock: ClockPort,
         route_authorizer: RouteAuthorizationService,
         price_catalog: PriceCatalog,
         provider_reviews: CurrentProviderReviews,
         budget_evidence: BudgetEvidenceService,
         provider_defaults: ProviderDefaultsDocumentV1,
         qwen_activation_store: SqlQwenActivationStore | None = None,
         qwen_commitment_root: bytes | None = None,
         qwen_commitment_key_id: str | None = None,
         qwen_action_parameter_root: bytes | None = None,
         resilience: ProductionResilienceRuntime | None = None,
         privacy_route_receipt_repository: PrivacyRouteReceiptRepository | None = None,
+        operations: PrivacyOperationTracker | None = None,
     ) -> None:
         if type(route_authorizer) is not RouteAuthorizationService:
             raise TypeError("production route authorization service required")
         if type(budget_evidence) is not BudgetEvidenceService:
             raise TypeError("production budget evidence service required")
         if type(provider_defaults) is not ProviderDefaultsDocumentV1:
             raise TypeError("validated provider defaults document required")
+        if operations is not None and (
+            type(operations) is not PrivacyOperationTracker
+            or operations.authority is not route_authorizer._privacy_authority
+        ):
+            raise TypeError("production_operation_authority_mismatch")
+        self.operations = operations
         if privacy_route_receipt_repository is not None:
             prerequisites = route_authorizer._prerequisites
             if (
                 type(privacy_route_receipt_repository) is not PrivacyRouteReceiptRepository
                 or type(prerequisites) is not SqlRoutePrerequisites
                 or prerequisites._privacy_receipts is not privacy_route_receipt_repository
             ):
                 raise TypeError("production privacy route receipt repository mismatch")
         self.sqlcipher_uow_factory = sqlcipher_uow_factory
         self.clock = clock
@@ -1283,20 +1294,21 @@ class CoreContainer:
         self.qwen_fallback = _build_production_qwen_fallback_runtime(
             sqlcipher_uow_factory=sqlcipher_uow_factory,
             clock=clock,
             route_authorizer=route_authorizer,
             budget_guard=self.budget_guard,
             budget_evidence=budget_evidence,
             provider_gateway=self.provider_gateway,
             provider_defaults=provider_defaults,
             activation_store=activation_store,
             provider_circuit_breakers=self.resilience.provider_circuit_breakers,
+            operations=operations,
             provider_secret_provider=None,
             runtime_provider_identities=runtime_provider_identities,
             commitment_root=commitment_root,
             commitment_key_id=commitment_key_id,
         )
 
 
 @dataclass(frozen=True, slots=True)
 class SimulatedGuestComposition:
     app: FastAPI
@@ -2293,20 +2305,21 @@ class ProductionContainer:
             privacy_authority: Any | None = None
             if privacy_post_response_enabled:
                 from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
 
                 privacy_authority = PrivacyAuthorityStore(
                     process_epoch=uuid4()
                     if privacy_process_epoch is None
                     else privacy_process_epoch,
                     initial_generation=1,
                 )
+            operations = PrivacyOperationTracker(privacy_authority)
             task1_keys = task1_identity_key_provider.current_keys()
             install_task1_sqlcipher_repository_facades(
                 sqlcipher_uow_factory,
                 clock,
                 task1_keys,
             )
             task1_identity = build_task1_identity_container(
                 sqlcipher_uow_factory,
                 clock,
                 task1_keys,
@@ -2393,20 +2406,21 @@ class ProductionContainer:
                 price_catalog=price_catalog,
                 provider_reviews=provider_reviews,
                 budget_evidence=budget_evidence,
                 provider_defaults=provider_defaults,
                 qwen_activation_store=qwen_activation_store,
                 qwen_commitment_root=task1_keys.receipt.root_key,
                 qwen_commitment_key_id=task1_keys.receipt.key_id,
                 qwen_action_parameter_root=task1_keys.action_parameters.root_key,
                 resilience=resilience,
                 privacy_route_receipt_repository=privacy_route_receipts,
+                operations=operations,
             )
             turn_coordinator: TurnCoordinator | None = None
             reachy_stop_input: ReachySignedStopInputPort | None = None
             reachy_stop_loop: ReachyStopLoop | None = None
             if owns_reachy_transport:
 
                 def active_turn_id() -> UUID | None:
                     if turn_coordinator is None:
                         return None
                     return turn_coordinator.active_turn_id()
@@ -2487,20 +2501,21 @@ class ProductionContainer:
                 component_ports=privacy_component_ports,
                 transport_reconciler=privacy_transport_reconciler,
                 budget_reconciler=privacy_budget_reconciler,
                 audit_appender=privacy_audit_appender,
             )
             turn_coordinator = TurnCoordinator(
                 core.budget_guard,
                 reachy_runtime,
                 clock,
                 privacy_authority=privacy_authority,
+                operations=operations,
             )
             if owns_reachy_transport:
                 if (
                     reachy_endpoint is None
                     or reachy_tls_context is None
                     or reachy_device_registry is None
                     or reachy_pairing_keys is None
                     or reachy_duplex_state is None
                     or reachy_handler is None
                     or reachy_time_issuer is None
@@ -2871,20 +2886,21 @@ class ProductionContainer:
                         commitment_root=commitment_root,
                         commitment_key_id=commitment_key_id,
                     ),
                     wire_request_builder=build_openai_search_reasoning_wire_request,
                     reasoner_builder=build_search_reasoner,
                     attempt_runner=AttemptRunner(
                         self.core.route_authorizer,
                         self.core.budget_guard,
                         self.turn_coordinator,
                         clock,
+                        operations=self.core.operations,
                         provider_circuit_breakers=(
                             self.resilience.provider_circuit_breakers
                             if self.resilience is not None
                             else None
                         ),
                     ),
                     gateway=self.core.provider_gateway,
                     commitment_root=commitment_root,
                     request_commitment_key_id=commitment_key_id,
                     redaction_receipts=ExactBodySearchReasoningRedactionReceipts(

## apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
index 3a0db3d..9a3d955 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
@@ -755,27 +755,30 @@ class _InstalledLiveCloudAssembly:
         activation: _CurrentOpenAISpeechActivation,
         ptt_safety_authority: ReachyLivePttSafetyAuthority,
     ) -> OpenAILiveVoiceTurnFactory:
         evidence = cast(InstalledGuestLiveAdmissionEvidence, admission.evidence)
         identity = container.task1_identity
         session_manager = container.session_manager
         action_memory = container.action_memory
         resilience = container.resilience
         privacy_receipts = container.core.privacy_route_receipt_repository
         turn_attempts = container.turn_coordinator
+        operations = container.core.operations
         if (
             identity is None
             or session_manager is None
             or action_memory is None
             or resilience is None
             or privacy_receipts is None
             or turn_attempts is None
+            or operations is None
+            or turn_attempts.operations is not operations
         ):
             raise RuntimeError(_COMPOSITION_UNAVAILABLE)
         languages = SessionLanguageRegistry()
         contexts = PersonalizedTurnContextProvider(
             session_manager,
             _GuestOnlyIdentity(),
             identity.identity_services.profiles,
             languages,
             ContextBuilder(self._bundle.persona_builder),
             access.clock,
@@ -793,20 +796,21 @@ class _InstalledLiveCloudAssembly:
         factory = OpenAILiveVoiceTurnFactory(
             household_id=evidence.household_id,
             subject_id=None,
             context_session_id=evidence.context_session_id,
             sessions=admission.sessions,
             client_factory=container.build_openai_live_voice_client,
             gateway=container.core.provider_gateway,
             authority=container.core.route_authorizer,
             budget=container.core.budget_guard,
             turn_attempts=turn_attempts,
+            operations=operations,
             wall_clock=access.clock,
             consent=identity.identity_services.consent_evidence,
             contexts=contexts,
             redactor=Redactor(
                 access.task1_keys.receipt.root_key,
                 access.task1_keys.receipt.key_id,
             ),
             redaction_receipts=container.core.redaction_receipt_repository,
             privacy_receipts=privacy_receipts,
             response_receipts=action_memory.provider_response_receipts,

## apps/core/src/tuntun_core/adapters/openai/poc_voice.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/apps/core/src/tuntun_core/adapters/openai/poc_voice.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/openai/poc_voice.py
index efd9208..3deaa31 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/apps/core/src/tuntun_core/adapters/openai/poc_voice.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/openai/poc_voice.py
@@ -27,20 +27,21 @@ from tuntun_core.adapters.reachy.production_ptt import (
     ReachyLiveVoiceTurnFactory,
 )
 from tuntun_core.services.poc.live_voice_turn import LiveCloudVoiceTurnPipeline
 from tuntun_core.services.poc.ports import CorePttEvent, MonotonicClock
 from tuntun_core.services.poc.production_live_attempts import (
     LiveVoicePolicySnapshot,
     ProductionLiveVoiceAttemptFactory,
 )
 from tuntun_core.services.poc.production_tts import ProductionTtsSegmentFactory
 from tuntun_core.services.poc.session_supervisor import CorePttSessionSupervisor
+from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
 from tuntun_core.services.providers.attempts import AttemptRunner
 from tuntun_core.services.providers.fallback import ProductionReasoningTemplateFactory
 from tuntun_core.services.providers.output_pipeline import (
     BoundedSentenceSegmenter,
     OutputContext,
     OutputPipeline,
 )
 from tuntun_core.services.providers.redactor import Redactor
 from tuntun_core.services.resilience import ProductionResilienceRuntime, ProviderCircuitKey
 
@@ -184,20 +185,21 @@ class OpenAILiveVoiceTurnFactory:
         response_receipts: Any,
         proposal_handler: Any,
         templates: ProductionReasoningTemplateFactory,
         stt_activation_gate: Any,
         tts_activation_gate: Any,
         commitment_root: bytes,
         commitment_key_id: str,
         policy: LiveVoicePolicySnapshot,
         resilience: ProductionResilienceRuntime,
         ptt_safety_authority: ReachyLivePttSafetyAuthority | None = None,
+        operations: PrivacyOperationTracker | None = None,
     ) -> None:
         if type(household_id) is not UUID or household_id.int == 0:
             raise ValueError("openai_live_household_invalid")
         if subject_id is not None and (type(subject_id) is not UUID or subject_id.int == 0):
             raise ValueError("openai_live_subject_invalid")
         if type(context_session_id) is not UUID or context_session_id.int == 0:
             raise ValueError("openai_live_session_invalid")
         for dependency, names, message in (
             (sessions, ("open", "finish", "cancel"), "openai_live_sessions_required"),
             (gateway, ("send", "open_stream"), "openai_live_gateway_required"),
@@ -250,34 +252,37 @@ class OpenAILiveVoiceTurnFactory:
             raise ValueError("openai_live_commitment_root_invalid")
         if (
             type(commitment_key_id) is not str
             or not 1 <= len(commitment_key_id.encode("utf-8")) <= 128
         ):
             raise ValueError("openai_live_commitment_key_invalid")
         if type(policy) is not LiveVoicePolicySnapshot:
             raise TypeError("openai_live_policy_required")
         if type(resilience) is not ProductionResilienceRuntime:
             raise TypeError("openai_live_resilience_required")
+        if operations is not None and type(operations) is not PrivacyOperationTracker:
+            raise TypeError("openai_live_operations_required")
         if (
             ptt_safety_authority is not None
             and type(ptt_safety_authority) is not ReachyLivePttSafetyAuthority
         ):
             raise TypeError("openai_live_ptt_safety_required")
         self._household_id = household_id
         self._subject_id = subject_id
         self._context_session_id = context_session_id
         self._sessions = sessions
         self._client_factory = client_factory
         self._gateway = gateway
         self._authority = authority
         self._budget = budget
         self._turn_attempts = turn_attempts
+        self._operations = operations
         self._wall_clock = wall_clock
         self._consent = consent
         self._contexts = contexts
         self._redactor = redactor
         self._redaction_receipts = redaction_receipts
         self._privacy_receipts = privacy_receipts
         self._response_receipts = response_receipts
         self._proposal_handler = proposal_handler
         self._templates = templates
         self._stt_activation_gate = stt_activation_gate
@@ -337,20 +342,21 @@ class OpenAILiveVoiceTurnFactory:
                 subject_id=self._subject_id,
                 session_id=self._context_session_id,
                 turn_id=turn_id,
             )
             attempt_runner = AttemptRunner(
                 self._authority,
                 self._budget,
                 self._turn_attempts,
                 self._wall_clock,
                 provider_circuit_breakers=self._attempt_circuit_breakers,
+                operations=self._operations,
             )
             attempts = ProductionLiveVoiceAttemptFactory(
                 context=context,
                 consent=self._consent,
                 contexts=self._contexts,
                 redactor=self._redactor,
                 redaction_receipts=self._redaction_receipts,
                 privacy_receipts=self._privacy_receipts,
                 templates=self._templates,
                 clock=self._wall_clock,

## tests/integration/identity/test_production_container_wiring.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/tests/integration/identity/test_production_container_wiring.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/identity/test_production_container_wiring.py
index 6c88bc4..e617071 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/tests/integration/identity/test_production_container_wiring.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/identity/test_production_container_wiring.py
@@ -1,18 +1,19 @@
 # mypy: disable-error-code="no-untyped-def"
 from __future__ import annotations
 
 import asyncio
 import importlib
 import inspect
 import shutil
 import threading
+from dataclasses import replace
 from datetime import UTC, datetime, timedelta
 from pathlib import Path
 from types import SimpleNamespace
 from typing import cast
 from uuid import UUID, uuid4
 
 import pytest
 import sqlalchemy as sa
 import tuntun_core.bootstrap.container as container_module
 from alembic import command
@@ -77,20 +78,21 @@ from tuntun_core.services.identity.subject_revocation_handlers import (
     ActionAuthorityRevocationHandler,
     MemoryAuthorityRevocationHandler,
 )
 from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
 from tuntun_core.services.privacy.component_reconciliation import (
     ACK_NAMES,
     PrivacyComponentAckReceipt,
     PrivacyComponentAckRequest,
 )
 from tuntun_core.services.privacy.post_response_jobs import PrivacyPostResponseEffectReceipt
+from tuntun_core.services.providers.attempts import RetryPolicy
 from tuntun_core.services.providers.output_pipeline import (
     OutputContext,
     ValidatedAssistantOutput,
 )
 from tuntun_core.services.providers.output_validator import AssistantTurn
 from tuntun_core.services.providers.response_receipts import VerifiedProviderResponseReceipt
 from tuntun_core.services.providers.review import RuntimeProviderIdentity
 from tuntun_core.services.resilience import (
     CircuitBreaker,
     FaultPolicy,
@@ -105,20 +107,22 @@ from tuntun_core.services.search.route_authorization import (
 )
 from tuntun_core.services.sessions.manager import SessionRejected
 from tuntun_core.services.storage_time import utc_storage
 from tuntun_core.services.timers.service import TimerService
 from tuntun_core.workflows.conversation import ProviderEgressAuthorizer
 from tuntun_testing.openai_runtime_identity import (
     installed_test_production_openai_runtime_identity,
 )
 
 from tests.identity_support import StaticTask1IdentityKeyProvider, task1_test_identity_keys
+from tests.integration.api.test_guest_bootstrap import _HeadTransport, _Identity, _Profiles
+from tests.integration.providers.test_attempt_runner import _reasoning_template
 from tests.integration.storage.test_migrations import (
     PROVIDER_CALL_SQL,
     RESERVATION_SQL,
     _valid_call,
     _valid_reservation,
 )
 
 PROJECT_ROOT = Path(__file__).parents[3]
 PRODUCTION_ACTION_PROVIDER_NAMES = frozenset(
     {
@@ -483,20 +487,108 @@ def _build_privacy_enabled_production_container(
         clock=clock,
         reachy=reachy,
         privacy_post_response_enabled=True,
         privacy_component_ports=_privacy_component_ports(),
         privacy_transport_reconciler=_PrivacyEffectReconciler("transport"),
         privacy_budget_reconciler=_PrivacyEffectReconciler("budget"),
         privacy_audit_appender=_PrivacyAuditAppender(),
     )
 
 
+@pytest.mark.asyncio
+@pytest.mark.parametrize("native_privacy", (False, True))
+async def test_production_provider_operation_tracker_is_shared_before_reservation(
+    tmp_path, migrated_sqlcipher_engine, clock, native_privacy: bool, monkeypatch
+) -> None:
+    factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
+    builder = (
+        _build_privacy_enabled_production_container
+        if native_privacy
+        else _build_production_container
+    )
+    production = None
+    try:
+        production = builder(
+            tmp_path=tmp_path,
+            async_uow_factory=factory,
+            clock=clock,
+            reachy=_ReachyTurnSafety(),
+        )
+        tracker = getattr(production.core, "operations", None)
+        assert tracker is not None, "ordinary and native production both require operation coverage"
+        coordinator = production.turn_coordinator
+        assert coordinator is not None
+        assert coordinator.operations is tracker
+        assert tracker.authority is coordinator.privacy_authority
+        assert (tracker.authority is not None) is native_privacy
+        qwen_runner = production.core.qwen_fallback.router._attempt_runner
+        assert qwen_runner._operations is tracker
+        if tracker.authority is not None:
+            authority = tracker.authority
+            assert authority.is_closed
+            authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+            search = production.compose_controlled_search(
+                identity=_Identity(uuid4()),
+                profiles=_Profiles(),
+                citation_head_transport=_HeadTransport(),
+                commitment_root=b"s" * 32,
+                commitment_key_id="search-wire-v1",
+            )
+            assert search.workflow._orchestrator_factory._attempt_runner._operations is tracker
+        sessions = production.session_manager
+        assert sessions is not None
+        household, turn = uuid4(), uuid4()
+        template = replace(_reasoning_template(), household_id=household, turn_id=turn)
+        preauthorization: list[object] = []
+
+        class BoundaryReached(Exception):
+            pass
+
+        async def before_reserve(actual_template):
+            preauthorization.append(actual_template)
+            with pytest.raises(RuntimeError, match="operation_self_join"):
+                coordinator.require_operation_join_allowed(turn)
+            raise BoundaryReached
+
+        async def invoke(*_args):
+            raise AssertionError("composition test must not invoke a provider")
+
+        monkeypatch.setattr(qwen_runner, "_pre_reservation_authorizer", before_reserve)
+        with pytest.raises(RuntimeError, match="operation_unknown_turn"):
+            await qwen_runner.run(template, RetryPolicy(1, 0), invoke)
+        assert not preauthorization
+        await sessions.open(household, turn)
+        with pytest.raises(RuntimeError, match="operation_unknown_turn"):
+            await qwen_runner.run(
+                replace(template, household_id=uuid4()), RetryPolicy(1, 0), invoke
+            )
+        assert not preauthorization
+        with pytest.raises(BoundaryReached):
+            await qwen_runner.run(template, RetryPolicy(1, 0), invoke)
+        assert preauthorization == [template]
+        binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+        lease = tracker.enter(binding)
+        lease.finish_body()
+        assert await sessions.finish(turn)
+        with pytest.raises(RuntimeError, match="operation_unknown_turn"):
+            await qwen_runner.run(template, RetryPolicy(1, 0), invoke)
+        assert preauthorization == [template]
+    finally:
+        if production is not None:
+            if production.turn_coordinator is not None:
+                active = production.turn_coordinator.active_turn_id()
+                if active is not None:
+                    await production.turn_coordinator.cancel(active, "privacy")
+            production.core_process_lease.release_after_shutdown()
+        await factory.aclose()
+
+
 def _closed_authority_action_result(now: datetime) -> ActionResult:
     proposal_id = uuid4()
     idempotency_key = uuid4()
     subject_id = uuid4()
     receipt_id = uuid4()
     receipt = ActionReceipt(
         receipt_id=receipt_id,
         proposal_id=proposal_id,
         household_id=uuid4(),
         action_name="profile.export",

## tests/unit/poc/test_openai_poc_voice.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/tests/unit/poc/test_openai_poc_voice.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/poc/test_openai_poc_voice.py
index a61635c..3c4b690 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/tests/unit/poc/test_openai_poc_voice.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/poc/test_openai_poc_voice.py
@@ -20,20 +20,21 @@ from tuntun_core.adapters.openai.poc_voice import (
     OpenAITurnTransport,
     run_live_cloud_simulated_turn,
 )
 from tuntun_core.adapters.openai.sol import OpenAISol
 from tuntun_core.adapters.openai.transcribe import OpenAITranscriber
 from tuntun_core.adapters.openai.tts import OpenAITTS
 from tuntun_core.adapters.reachy.production_ptt import ReachyLiveVoiceTurn
 from tuntun_core.services.poc.live_voice_turn import LiveCloudVoiceTurnPipeline
 from tuntun_core.services.poc.production_live_attempts import LiveVoicePolicySnapshot
 from tuntun_core.services.poc.production_tts import ProductionTtsSegmentFactory
+from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
 from tuntun_core.services.providers.attempts import AttemptRunner, TransientProviderError
 from tuntun_core.services.providers.fallback import ProductionReasoningTemplateFactory
 from tuntun_core.services.providers.output_pipeline import (
     BoundedSentenceSegmenter,
     OutputPipeline,
 )
 from tuntun_core.services.providers.redactor import Redactor
 from tuntun_core.services.resilience import (
     ProductionResilienceRuntime,
     ProviderCircuitKey,
@@ -276,20 +277,21 @@ def _resilience() -> ProductionResilienceRuntime:
         transient_provider_errors=(TransientProviderError,),
     )
 
 
 def _live_factory(
     *,
     sessions: object,
     client_factory: object,
     resilience: ProductionResilienceRuntime | None = None,
     ptt_safety_authority: production_ptt.ReachyLivePttSafetyAuthority | None = None,
+    operations: PrivacyOperationTracker | None = None,
 ) -> OpenAILiveVoiceTurnFactory:
     return OpenAILiveVoiceTurnFactory(
         household_id=HOUSEHOLD_ID,
         subject_id=SUBJECT_ID,
         context_session_id=SESSION_ID,
         sessions=sessions,
         client_factory=client_factory,  # type: ignore[arg-type]
         gateway=_Gateway(),
         authority=_Authority(),
         budget=_Budget(),
@@ -306,20 +308,21 @@ def _live_factory(
             commitment_root=ROOT,
             key_id=KEY_ID,
         ),
         stt_activation_gate=_SttActivation(),
         tts_activation_gate=_TtsActivation(),
         commitment_root=ROOT,
         commitment_key_id=KEY_ID,
         policy=_policy(),
         resilience=_resilience() if resilience is None else resilience,
         ptt_safety_authority=ptt_safety_authority,
+        operations=operations,
     )
 
 
 def _complete_ptt_receipt(
     turn_id: UUID = TURN_ID,
     *,
     motion_stopped: bool = True,
 ) -> PttSafetyReceipt:
     return PttSafetyReceipt(
         turn_id=turn_id,
@@ -861,31 +864,35 @@ def test_live_factory_requires_exact_resilience_runtime() -> None:
 async def test_live_factory_composes_exact_production_pipeline_after_session_admission() -> None:
     events: list[str] = []
     sessions = _Sessions(events)
     client = _Client(events)
 
     def build_client() -> _Client:
         events.append("client.open")
         return client
 
     resilience = _resilience()
+    operations = PrivacyOperationTracker(None)
     lease = await _live_factory(
         sessions=sessions,
         client_factory=build_client,
         resilience=resilience,
+        operations=operations,
     ).open(turn_id=TURN_ID, clock=_MonotonicClock())
 
     assert events == ["session.open", "client.open"]
     assert type(lease.pipeline) is LiveCloudVoiceTurnPipeline
     assert type(lease.pipeline._stt) is OpenAITranscriber
     assert type(lease.pipeline._llm) is OpenAISol
     assert type(lease.pipeline._attempt_runner) is AttemptRunner
+    assert lease.pipeline._attempt_runner._operations is operations
+    assert lease.pipeline._output_pipeline._attempt_runner is lease.pipeline._attempt_runner
     assert type(lease.pipeline._output_pipeline) is OutputPipeline
     assert type(lease.pipeline._output_pipeline._tts) is OpenAITTS
     assert type(lease.pipeline._output_pipeline._segmenter) is BoundedSentenceSegmenter
     assert type(lease.pipeline._output_pipeline._template_factory) is ProductionTtsSegmentFactory
     assert lease.provider_cancellation is not None
     stt_key = ProviderCircuitKey(provider="openai", purpose="cloud_stt")
     reasoning_key = ProviderCircuitKey(provider="openai", purpose="cloud_reasoning")
     tts_key = ProviderCircuitKey(provider="openai", purpose="cloud_tts")
     assert (
         lease.pipeline._stt._provider_circuit_breaker

## tests/integration/test_installed_guest_ptt_offline.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/tests/integration/test_installed_guest_ptt_offline.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_installed_guest_ptt_offline.py
index eacb7c2..3d941fc 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/tests/integration/test_installed_guest_ptt_offline.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_installed_guest_ptt_offline.py
@@ -17,20 +17,21 @@ from types import SimpleNamespace
 from typing import Any
 from uuid import uuid4
 
 import httpx
 import pytest
 from alembic import command
 from alembic.config import Config
 from alembic.script import ScriptDirectory
 from tuntun_contracts.base import canonical_bytes
 from tuntun_contracts.poc.framing import (
+    AckPayload,
     ControlFrame,
     ControlKind,
     ErrorPayload,
     PcmFrame,
     PttControl,
     PttErrorReason,
     PttInputMode,
     PttSessionOutcome,
 )
 from tuntun_core.adapters.keychain.provider import SECRET_IDS
@@ -59,20 +60,21 @@ from tuntun_core.services.providers.tts_activation import (
     encode_cloud_tts_activation_evidence,
 )
 from tuntun_core.services.storage_time import utc_storage
 from tuntun_testing.openai_runtime_identity import (
     TestProductionMacOSKeychainSecretProvider as FixtureKeychain,
 )
 from tuntun_testing.openai_runtime_identity import (
     installed_test_production_openai_runtime_identity,
 )
 
+from tests.fixtures import offline_reachy_ptt as boundary_module
 from tests.fixtures import reachy_a05_commissioning as commissioning
 from tests.fixtures.offline_reachy_ptt import (
     InMemoryPttProcess,
     _BoundaryEdgeTransport,
     install_offline_ptt_boundary,
 )
 from tests.integration.providers.test_route_authorization_once import _openai_review
 from tests.integration.providers.test_sql_cloud_activation_evidence_store import (
     _cloud_stt_evidence,
     _cloud_tts_evidence,
@@ -165,23 +167,31 @@ def installed_offline_ptt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> It
         factories=[],
         transports=[],
         clients=[],
         events=[],
         requests=[],
         presentations=[],
         decisions=[],
         activations=[],
         consent_snapshots=[],
         control_trace=[],
+        lifecycle_trace=[],
     )
     trace_origin: float | None = None
 
+    def trace_lifecycle(stage: str) -> None:
+        nonlocal trace_origin
+        now = asyncio.get_running_loop().time()
+        if trace_origin is None:
+            trace_origin = now
+        state.lifecycle_trace.append((round(now - trace_origin, 6), stage))
+
     def trace_controls(direction: str, frames: list[ControlFrame | PcmFrame]) -> None:
         nonlocal trace_origin
         now = asyncio.get_running_loop().time()
         if trace_origin is None:
             trace_origin = now
         for frame in frames:
             if isinstance(frame, ControlFrame):
                 state.control_trace.append(
                     (
                         round(now - trace_origin, 6),
@@ -249,32 +259,46 @@ def installed_offline_ptt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> It
         activation = await original_activation(*args, **kwargs)
         state.activations.append(activation)
         return activation
 
     monkeypatch.setattr(installed, "_read_current_openai_speech_activation", read_activation)
     original_start = container_module.ProductionContainer.start
 
     async def start(container: Any) -> None:
         state.containers.append(container)
         before = asyncio.all_tasks()
+        trace_lifecycle("container_start")
         await original_start(container)
+        trace_lifecycle("container_started")
         state.background_tasks.extend(asyncio.all_tasks() - before)
 
     monkeypatch.setattr(container_module.ProductionContainer, "start", start)
     original_factory = installed._InstalledLiveCloudAssembly._build_live_factory
 
     def build_factory(*args: Any, **kwargs: Any) -> Any:
+        trace_lifecycle("factory_build")
         factory = original_factory(*args, **kwargs)
+        trace_lifecycle("factory_built")
         state.factories.append(factory)
         return factory
 
     monkeypatch.setattr(installed._InstalledLiveCloudAssembly, "_build_live_factory", build_factory)
+    original_open = installed.OpenAILiveVoiceTurnFactory.open
+
+    async def open_voice(factory: Any, **kwargs: Any) -> Any:
+        trace_lifecycle("voice_open")
+        try:
+            return await original_open(factory, **kwargs)
+        finally:
+            trace_lifecycle("voice_open_returned")
+
+    monkeypatch.setattr(installed.OpenAILiveVoiceTurnFactory, "open", open_voice)
 
     def require_committed_consent(event: str) -> None:
         assert state.decisions == PURPOSES
         with state.accesses[-1].engine.connect() as connection:
             rows = connection.exec_driver_sql(
                 "SELECT c.id,c.session_id,c.purpose,c.granted,e.device_sequence "
                 "FROM guest_session_consent_receipts c "
                 "JOIN event_receipts e ON e.id=c.presentation_receipt_id "
                 "ORDER BY e.device_sequence"
             ).all()
@@ -546,24 +570,100 @@ def installed_offline_ptt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> It
             )
             previous = current
         state.repository = repository
         try:
             yield state
         finally:
             for access in state.accesses:
                 access.engine.dispose()
 
 
-def test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities(
+def test_installed_startup_timeout_preserves_received_safety_proof(
     installed_offline_ptt: Any,
+    monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     state = installed_offline_ptt
+
+    class HandshakeClock:
+        def __init__(self) -> None:
+            self.current = 10.0
+            self.handshake_waiting = asyncio.Event()
+            self.waiters: list[tuple[float, asyncio.Event]] = []
+
+        def now(self) -> float:
+            return self.current
+
+        async def sleep_until(self, deadline: float) -> None:
+            if deadline == 15.0:
+                self.handshake_waiting.set()
+            if self.current >= deadline:
+                return
+            event = asyncio.Event()
+            self.waiters.append((deadline, event))
+            try:
+                await event.wait()
+            finally:
+                self.waiters.remove((deadline, event))
+
+        def expire_handshake(self) -> None:
+            self.current = 15.0
+            for deadline, event in self.waiters:
+                if self.current >= deadline:
+                    event.set()
+
+    clock = HandshakeClock()
+    monkeypatch.setattr(boundary_module, "_BoundaryClock", lambda: clock)
+    original_open = installed.OpenAILiveVoiceTurnFactory.open
+
+    async def delayed_open(factory: Any, **kwargs: Any) -> Any:
+        # Wait for the actual Edge watchdog registration, not elapsed wall time.
+        await asyncio.wait_for(clock.handshake_waiting.wait(), timeout=2)
+        assert len(state.boundary.edge_tasks) == 1
+        assert not state.boundary.processes[0].core_frames
+        clock.expire_handshake()
+        edge_outcome = await asyncio.wait_for(
+            asyncio.shield(state.boundary.edge_tasks[0]), timeout=3
+        )
+        assert edge_outcome is PttSessionOutcome.SESSION_TIMEOUT
+        return await original_open(factory, **kwargs)
+
+    monkeypatch.setattr(installed.OpenAILiveVoiceTurnFactory, "open", delayed_open)
+    outcomes = _rehearse_installed_guest_turn(state)
+
+    # The peer closed before Core could open its session. The supervisor keeps
+    # its conservative transport-unusable outcome; physical proof must still
+    # be acknowledged and the actual session owners released below.
+    assert outcomes == [PttSessionOutcome.CLEANUP_INCOMPLETE]
+    assert state.boundary.edge_outcomes == [PttSessionOutcome.SESSION_TIMEOUT]
+    assert state.requests == []
+    bridge = state.boundary.bridges[0]
+    assert bridge.final_outcome not in (None, PttSessionOutcome.CLEANUP_INCOMPLETE)
+    receipt = bridge.final_safety_receipt
+    assert receipt is not None and receipt.is_complete()
+    assert receipt.turn_id == bridge._turn_id
+    acknowledgements = [
+        frame.control.payload
+        for frame in state.boundary.processes[0].core_frames
+        if isinstance(frame, ControlFrame) and frame.control.kind is ControlKind.SAFETY_ACK
+    ]
+    assert len(acknowledgements) == 1
+    assert isinstance(acknowledgements[0], AckPayload) and acknowledgements[0].accepted
+    coordinator = state.containers[0].turn_coordinator
+    tracker = state.containers[0].core.operations
+    assert coordinator.state.value == "idle"
+    assert coordinator.safety_blocked_record is None
+    assert tracker._fault is None
+    assert not tracker._entries and not tracker._turns and not tracker._waiters
+    assert not clock.waiters
+
+
+def _rehearse_installed_guest_turn(state: Any) -> list[PttSessionOutcome]:
     assert live_cloud_talk_gate_available() is True
     dependencies = production_live_cloud_dependencies()
 
     async def rehearse() -> list[PttSessionOutcome]:
         primary: BaseException | None = None
         preexisting_tasks = asyncio.all_tasks()
         try:
             outcomes = await run_live_cloud_reachy_managed(
                 dependencies,
                 runtime=ReachyA05TalkRuntime(state.repository),
@@ -582,20 +682,48 @@ def test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities(
             assert all(transport.closed for transport in state.transports)
             assert all(client.is_closed() for client in state.clients)
             for container in state.containers:
                 with pytest.raises(RuntimeError, match="core_process_lease_not_held"):
                     container.core_process_lease.require_held()
             assert _registry_snapshot(state.database) is None
             assert not (asyncio.all_tasks() - preexisting_tasks)
             return outcomes
         except BaseException as error:
             primary = error
+            # Closed codes/counts only, captured before failure-only fallback
+            # cleanup mutates owners. No transcript, PCM, keys or exception args.
+            snapshots = []
+            for container in state.containers:
+                coordinator = container.turn_coordinator
+                tracker = container.core.operations
+                record = coordinator.safety_blocked_record
+                snapshots.append(
+                    {
+                        "state": coordinator.state.value,
+                        "restart_required": coordinator.requires_process_restart,
+                        "safety_failures": None if record is None else record.failure_codes,
+                        "operation_fault": None if tracker._fault is None else tracker._fault.value,
+                        "operation_count": len(tracker._entries),
+                    }
+                )
+            primary.add_note(
+                repr(
+                    {
+                        "offline_ptt_lifecycle": state.lifecycle_trace,
+                        "offline_ptt_controls": state.control_trace,
+                        "offline_ptt_edge_outcomes": [
+                            outcome.value for outcome in state.boundary.edge_outcomes
+                        ],
+                        "offline_ptt_owner_states": snapshots,
+                    }
+                )
+            )
             raise
         finally:
             # Fallback cleanup is failure-only and follows the observations above.
             # Preserve the first failure if an additional cleanup operation fails.
             if primary is not None:
 
                 async def attempt_cleanup(operation: Any) -> None:
                     try:
                         await operation
                     except BaseException as cleanup_error:
@@ -630,27 +758,39 @@ def test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities(
                     owned = {
                         *state.background_tasks,
                         *state.boundary.edge_tasks,
                         *(asyncio.all_tasks() - preexisting_tasks),
                     }
                     for task in owned:
                         if not task.done():
                             task.cancel()
                     await asyncio.gather(*owned, return_exceptions=True)
 
-    outcomes = asyncio.run(rehearse())
+    return asyncio.run(rehearse())
+
+
+def test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities(
+    installed_offline_ptt: Any,
+) -> None:
+    state = installed_offline_ptt
+    outcomes = _rehearse_installed_guest_turn(state)
     assert outcomes == [PttSessionOutcome.COMPLETED], {
+        "lifecycle_trace": state.lifecycle_trace,
         "control_trace": state.control_trace,
         "edge_outcomes": state.boundary.edge_outcomes,
         "provider_requests": state.requests,
     }
     assert len(state.containers) == len(state.factories) == len(state.clients) == 1
+    tracker = state.containers[0].core.operations
+    assert tracker is not None
+    assert state.containers[0].turn_coordinator.operations is tracker
+    assert state.factories[0]._operations is tracker
     assert state.presentations == state.decisions == PURPOSES
     assert state.activations[-1].observed_at > state.activations[-2].observed_at
     assert state.events[:3] == ["credential", "transport", "client"]
     assert len(state.consent_snapshots) >= 6
     assert len(set(state.consent_snapshots)) == 1
     assert state.requests == [
         ("POST", "/v1/audio/transcriptions", "gpt-transcribe", None),
         ("POST", "/v1/responses", "gpt-5.6-sol", False),
         ("POST", "/v1/audio/speech", "tts-1", None),
     ]

## tests/integration/api/test_guest_bootstrap.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/tests/integration/api/test_guest_bootstrap.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_guest_bootstrap.py
index aa583a2..451f9a4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/tests/integration/api/test_guest_bootstrap.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_guest_bootstrap.py
@@ -285,20 +285,22 @@ class _SearchRedactionReceiptRepository:
 
 class _SearchConsentEvidence:
     async def require(self, *args: object, **kwargs: object) -> object:
         del args, kwargs
         raise AssertionError("production composition test must not inspect consent")
 
 
 class _SearchCore(_Core):
     def __init__(self, clock: FakeClock) -> None:
         super().__init__(clock)
+        # This isolated legacy composition has no operation-tracked session owner.
+        self.operations = None
         self.resilience = build_production_resilience_runtime(
             clock=clock,
             transient_provider_errors=(TransientProviderError,),
         )
         self.sqlcipher_uow_factory = _AsyncUowFactory()
         self.budget_guard = _SearchBudgetGuard()
         self.budget_evidence = _SearchBudgetEvidence()
         self.route_authorizer = _SearchRouteAuthorizer()
         self.provider_gateway = _SearchProviderGateway()
         self.redaction_receipt_repository = _SearchRedactionReceiptRepository()

## docs/superpowers/specs/2026-09-21-provider-operation-drain-design.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/docs/superpowers/specs/2026-09-21-provider-operation-drain-design.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-provider-operation-drain-design.md
index e69de29..e852a82 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/docs/superpowers/specs/2026-09-21-provider-operation-drain-design.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-provider-operation-drain-design.md
@@ -0,0 +1,164 @@
+# Connected provider operation drain
+
+Accepted 2026-09-21, SOURCE/OFFLINE only, uncommitted. Root final-v4: 914 passed;
+independent reviews, statics, exact reviewed hashes and preservation verified.
+Full Phase 1, global privacy coverage and real home/robot qualification remain open.
+
+## Scope and decision
+
+Internal correctness repair under the user's small-design preapproval. Preserve
+the full Phase1 goal, the accepted native-session/registered-task/stream repairs,
+and all392 captured dirty paths except explicitly assigned overlaps. No Git writes,
+installs, new dependencies, network/listener/browser/SSH/VPN/Reachy/provider calls,
+installed DB/Keychain/credentials or commissioning. Existing offline tools/private
+synthetic SQLCipher/native/physical/provider fixtures only.
+
+Actual AttemptRunner starts authorization/reservation before registering a budget
+pair. Actual coordinator can therefore join an empty task set and scan before an
+unregistered runner's first reservation commits. Reservation counts and registering
+the whole PTT finalizer cannot repair this: the former starts too late, the latter
+can self-join session cancellation. Choose a bounded passive lexical registry,
+consumed by the existing coordinator between task drain and budget scan. A new
+cancellation controller or UUID completion receipt is unnecessary and rejected.
+
+This increment connects registry, real runner, session owners and every production
+runner factory. It is not accepted as an unused utility. It does not yet cover PTT
+deadline/quarantine/late transport cleanup, search decide-to-answer ownership,
+router gate/claim work outside attempts or a global closed-privacy budget sweep.
+Those remain commissioned work; public global privacy stays unavailable.
+
+## Passive registry
+
+New `services/privacy/operation_lifetime.py` provides PrivacyOperationTracker,
+opaque TurnBinding/OperationLease/TurnDrain and a closed CoverageFaultCode enum.
+It neither cancels tasks nor owns provider transport, DB or native reopen.
+Construction accepts exact PrivacyAuthorityStore or None; permitNone is valid
+exactly for authorityNone. Bind lazily on first use to one running loop/thread,
+then reject cross-loop/thread operations. Production initial bounds are1live turn,
+16live lexical operations and4private waiters. These are explicit conservative
+limits, not inferred from eight reservation slots. Pre-entry capacity denial starts
+no work, does not evict live entries and does not itself poison coverage.
+
+API:
+
+```python
+PrivacyOperationTracker(authority, *, max_turns=1, max_operations=16, max_waiters=4)
+tracker.admit_turn(household_id=household_id, turn_id=turn_id, permit=permit)
+tracker.require_active_turn(household_id=household_id, turn_id=turn_id)
+tracker.enter(binding)
+tracker.require_not_joining(binding, requester)
+tracker.seal_turn(binding)
+tracker.retire_turn(binding)
+tracker.coverage_failed(code=CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
+lease.require_active()
+lease.suspend_body()
+lease.resume_body()
+lease.finish_body()
+drain.require_not_joining(requester)
+await drain.wait(deadline=loop.time() + timeout)
+drain.require_drained()
+```
+
+Expose read-only `authority` for exact composition validation; no diagnostic API
+whose only caller is a test. No retained-future or global-drain API until its actual
+consumer is implemented. Handles are process-local, not serializable proofs.
+
+Turn state ACTIVE -> SEALED -> RETIRED. Insert then synchronously recheck native
+permit when admitting a turn/operation; rollback rejected admission. Exact tracker,
+binding identity and household/turn must match; unknown IDs never auto-admit.
+Native closure invalidates new entry but not cleanup of admitted work. Native
+reopen allows a genuinely fresh permit/binding, never refreshes an old binding.
+Retire only a sealed empty healthy turn after successful lifecycle release. Remove
+its live map entry and invalidate the handle; no historical UUID tombstones.
+
+Lexical entries use identity integer keys/strong references, not arbitrary task
+hash/equality. Entry records the actual executing task, not its entire lifetime.
+Use base asyncio.Future completion/callback APIs for defensive owner-exit checks.
+On active body task exit before finish_body, latch OWNER_EXIT_WITH_OPEN_BODY. On
+callback registration failure latch CALLBACK_REGISTRATION; on unproved source
+closure latch SOURCE_CLOSE_UNPROVEN. Store only first code and saturated bounded
+count, no exception/content history. A sticky fault prevents every subsequent
+admission/drain qualification even at known zero; cleanup still removes terminal
+records. No reset/reopen/canceller is added.
+
+At async-generator yield, suspend the execution-task binding without removing the
+entry; finally resume on the actual new driver, including aclose/athrow. Remove
+old defensive callbacks and guard queued old callbacks with a binding token.
+Cleanup resume does not recheck ACTIVE/native admission. New retry admission does.
+finish_body is idempotent and removes the lexical entry/callback. A started,
+suspended unclosed stream remains pending; never-started streams enter nothing.
+
+Drains use bounded private notification futures and monotonic deadlines. Check
+identity/sealed/fault/zero with no await gap before waiter registration. Timeout or
+cancel detaches only the waiter, never work. Self-join is rejected for currently
+executing selected bodies, not silently excluded. A suspended generator consumer
+must close it before finalization; arbitrary dependency graphs are not inferred.
+
+## Session owner and accounting order
+
+Coordinator optional `operations` must pair with its exact privacy authority.
+Tracked start additionally requires household_id, admits/stores a binding inside
+the existing lock before ACTIVE. Manager passes real fresh/deferred household and
+preserves original native permits/rejected-start cleanup. Standalone old fixtures
+without tracking keep existing signatures/behavior.
+
+Before any manager finish/cancel owned-task creation OR existing-task await, call
+coordinator.require_operation_join_allowed(turn_id). Repeat for direct coordinator
+finish/cancel/recovery and barrier entry. Check original requester before spawning
+so requester -> managerchild -> barrier -> requester is rejected without mutation.
+
+Seal synchronously before CANCELLING. Reuse the exact drain for recovery. Existing
+Reachy first invocation and registered-task cancellation/join order stays intact.
+After a successful registered-task join, wait for lexical drain using existing
+tracked_join_timeout as its separate bounded window, then recheck immediately
+before actual budget reconciliation task creation. Timeout/fault skips scan and
+keeps SAFETY_BLOCKED with bounded content-free failure code. No locks across waits.
+Successful release retires binding before publishing IDLE; no false success if
+retirement fails. Preserve completion callback/accounting and recovery semantics.
+
+## Runner ownership
+
+Optional constructor operations is concrete exact PrivacyOperationTracker. After
+pure argument validation, resolve actual template household/turn and enter before
+first provider/preauthorization/reserve await. Hold one lease through all retries,
+UoW termination, provider close and joined accounting. Check lease.require_active
+before each retry's admission; do not create a replacement binding. Finish lexical
+body in finally while the surrounding conversation may continue.
+
+Preserve run/stream public call signatures, typed failures, retry limits and all
+accepted joined-close/accounting behavior. Wrap yields with suspend/finally-resume
+in the actual generator, not a bare async-for forwarding wrapper. Terminal-marker
+lease may conservatively remain through final resume/close; no duplicate accounting.
+
+Track source closure independently of accounting: mark unproven immediately after
+invoke returns a source, proven only after close_streams succeeds. If an acquired
+source escapes unproved, latch SOURCE_CLOSE_UNPROVEN before removing the operation.
+This includes cleanup task-factory rejection before its coroutine starts. Preserve
+original exception and unresolved budget. Missing aclose is legal under existing
+port and proves no hidden background-task guarantee. Budget/completion failure
+after proven close is not itself an unproved-source fault; genuine scan handles it.
+
+## Production composition
+
+Construct one tracker beside ProductionContainer's native-authority selection,
+also when privacy_post_response_enabled=False. Pass through CoreContainer to its
+actual detached-Qwen runner, coordinator, controlled-search reasoner runner and
+installed OpenAILiveVoiceTurnFactory/per-turn runner. Expose explicit fields/slots
+as needed. Production composition must not omit tracking; standalone legacy
+CoreContainer/factory fixtures may explicitly omit it. No unknown detached turn
+is auto-admitted. Qwen invocation provenance beyond owner-admitted sessions remains
+unproved and cannot justify a new owner. No global worker enablement in this step.
+
+## Acceptance
+
+- [x] Actual unregistered runner plus real SQLCipher BudgetGuard regression proves
+  cancellation waits for first reserve/UoW exit before scanning and discovers the
+  durable row when reservation return is lost, with exact binding/no double charge.
+- [x] Real manager/coordinator self-join, timeout/fault/recovery/normal finish and
+  bounded repeated retirement preserve safety ordering and do not leak work.
+- [x] Runner preauthorization/retry/terminal and real stream migration/suspension/
+  explicit close/taskfactory failure cases establish actual lexical coverage.
+- [x] Native exact authority/stale/reopen and non-native production paths preserve
+  admission semantics; all actual runner factories share the same tracker.
+- [x] Focused RED/GREEN, covering root gates, statics, independent task/final
+  reviews and392path preservation pass before source/offline acceptance.

## docs/superpowers/plans/2026-09-21-provider-operation-drain.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/docs/superpowers/plans/2026-09-21-provider-operation-drain.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-provider-operation-drain.md
index e69de29..8439b09 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/docs/superpowers/plans/2026-09-21-provider-operation-drain.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-provider-operation-drain.md
@@ -0,0 +1,214 @@
+# Provider Operation Drain Implementation Plan
+
+Accepted 2026-09-21, SOURCE/OFFLINE only, uncommitted. Root final-v4: 914 passed;
+independent reviews, statics, exact reviewed hashes and preservation verified.
+Full Phase 1, global privacy coverage and real home/robot qualification remain open.
+
+> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox syntax for tracking.
+
+**Goal:** Make actual production provider attempts visible before reservation and
+join their lexical lifetime before the coordinator's authoritative budget scan.
+
+**Architecture:** Passive bounded tracker with opaque turn/operation handles;
+existing coordinator owns cancellation and reconciliation. Real runner and every
+production factory are connected in this increment.
+
+**Tech Stack:** Existing Python/asyncio/native authority/SQLCipher, pytest, Ruff/mypy.
+
+## Global Constraints
+
+- No Git writes, installs, new dependencies, network/listener/browser/SSH/VPN/Reachy/provider calls, installed DB/Keychain/credentials or commissioning.
+- Existing offline tools/private synthetic SQLCipher/native/physical/provider fixtures only.
+- Preserve all392 captured dirty paths except explicitly assigned overlaps.
+- Registry cancels no work, owns no transport/DB/reopen, has no reset or global receipt API.
+- Production initial bounds are1live turn,16live lexical operations and4private waiters.
+- Actual production shares one tracker even when native privacy is disabled; no unknown UUID auto-admission.
+- Preserve accepted native-session, registered-task drain and joined-stream behavior; no GC completion witness.
+- This increment is source/offline only; PTT quarantine/search handoff/global privacy/fullPhase1/home remain open.
+
+## Ownership and interface
+
+Prefix provider-operation-drain baseline392 captured before docs/source.
+Task1 worker owns new tracker and registry tests only. Root Task2 owns coordinator/
+manager/new session and SQL regressions. A disjoint Task3 worker owns attempts.py/
+new provider lifetime tests after interface freeze. Task4 one owner handles all
+production composition files/fixtures. No parallel edits to shared files. Use
+apply_patch; no commits. Same implementer fixes its own review findings.
+
+The exact Task1 methods/types/semantics are the spec's Passive registry section.
+Signatures use UUID, RoutePrivacyPermit|None, asyncio.Task[Any], floats and opaque
+TurnBinding/OperationLease/TurnDrain. coverage_failed uses exact CoverageFaultCode;
+drain.wait is async, all other methods synchronous. authority property returns the
+exact constructor authority. Default limits1/16/4, all exact positive ints with
+explicit upper bounds max_turns<=16/max_operations<=256/max_waiters<=16.
+Clean capacity/identity/admission rejection raises RuntimeError/PermissionError;
+CoverageFault disqualification raises RuntimeError("operation_coverage_unproven").
+Self-join raises RuntimeError("operation_self_join"). No exception data in state.
+
+### Task 1: Bounded lexical registry with stream execution binding
+
+**Files:** Create apps/core/src/tuntun_core/services/privacy/operation_lifetime.py
+and tests/unit/privacy/test_operation_lifetime.py. Report
+.superpowers/sdd/provider-operation-drain-task-1-report.md.
+
+- [x] Write focused tests first for admitted body, sealed pending drain, finish
+  while caller stays live, stale/foreign/native permit rejection, exact None pair,
+  retirement and fresh native reopen. Use real native store and actual tasks.
+
+```python
+binding = tracker.admit_turn(household_id=household, turn_id=turn, permit=None)
+lease = tracker.enter(binding)
+drain = tracker.seal_turn(binding)
+with pytest.raises(RuntimeError, match="operation_self_join"):
+    drain.require_not_joining(asyncio.current_task())
+lease.finish_body()
+drain.require_drained()
+tracker.retire_turn(binding)
+```
+
+Run `.venv/bin/pytest tests/unit/privacy/test_operation_lifetime.py -q --tb=short`.
+Initial missing API failure is recorded, then add minimum implementation for GREEN.
+- [x] Implement spec algorithms with private construction/identity checks, lazy
+  loop/thread affinity, bounded maps/waiters, insert/revalidate/rollback admission,
+  sticky closed-enum faults and token-guarded execution-task callbacks. Explicit
+  suspend/resume must keep an entry live across task migration while permitting
+  cleanup after seal/closure. No retain/global methods. Drain loop is:
+
+```python
+while True:
+    self._require_healthy_sealed()
+    self.require_not_joining(asyncio.current_task())
+    if self._empty():
+        return
+    waiter = self._register_private_waiter()
+    try:
+        async with asyncio.timeout_at(deadline):
+            await waiter
+    finally:
+        self._detach_private_waiter(waiter)
+```
+
+Keep validations before mutation; methods above are private implementation
+operations, not new consumer APIs. On wake and immediately before return recheck
+fault/identity. Cancel only private waiter during detach.
+- [x] Add deterministic tests: caller cancellation/expired deadline doesn't erase
+  work;16entries plus clean17th denial;4waiters plus clean5th denial; repeated100
+  normal turns retire without history growth; old handles cannot revive; queued
+  old task callbacks cannot fault resumed driver; actual owner exit faults even at
+  zero; callback rejection faults; foreign loop/thread rejects; suspend/close from
+  a new task succeeds after native close. Use Events, no sleeps as proof.
+- [x] Run registry suite, Ruff/format on2files and strict mypy source. Report exact
+  RED/GREEN/static results and freeze for independent spec/quality review.
+
+### Task 2: Coordinator/session consumer and durable pre-reserve regression
+
+**Files:** Modify services/sessions/turn_coordinator.py and manager.py under
+apps/core/src/tuntun_core; create tests/integration/test_provider_operation_drain.py
+and tests/integration/budget/test_provider_operation_budget_drain.py. Report
+.superpowers/sdd/provider-operation-drain-task-2-report.md.
+
+- [x] First record behavioral RED with actual coordinator/AttemptRunner/real
+  BudgetGuard, private SQLCipher UoW and synthetic physical port. Gate first actual
+  reserve commit/exit while runner has no registered reservation/task; cancel turn
+  and prove scan currently precedes producer terminal. Keep original UoW/runner
+  identities; Events release/real task joins in finally. Assert durable row/binding
+  and scan order, not only task counts. Initially test uses current constructors;
+  add new explicit tracker arguments after Task1 API exists.
+- [x] Extend coordinator constructor operations optional, exact authority pairing,
+  start household_id optional (required with tracker), binding/drain lifecycle and
+  require_operation_join_allowed. Manager passes household for tracked fresh and
+  deferred start, checks original requester before owned finish/cancel paths.
+
+```python
+self.require_operation_join_allowed(turn_id)
+drain = self._operations.seal_turn(self._operation_binding)
+self._operation_drain = drain
+self._state = CoordinatorState.CANCELLING
+```
+
+Preserve untracked legacy behavior; call no new drain method under lock that waits.
+After actual registered-task join, await drain using loop.time()+tracked timeout;
+require_drained immediately before budget task spawn. Any drain fault/timeout
+skips reconciliation and latches SAFETY_BLOCKED with content-free code. Retire
+healthy sealed empty binding before IDLE release. Recovery reuses sealed binding.
+- [x] Add actual session regressions for normal finish, original requester direct/
+  manager self-join including existing operation, blocked drain, cancelled waiter,
+  timeout and recovery after true completion, wrong authority/household and native
+  stale deferred behavior. Complete SQL test once runner integration is present;
+  cancellation during genuine UoW must not lose the committed row from scan.
+- [x] Run new suites plus test_turn_cancellation.py, test_session_exclusivity.py,
+  test_native_session_admission.py, test_native_session_admission_queue.py and old
+  budget/test_turn_cancellation_drain.py; Ruff/format ownedfiles/strict2sources.
+  Freeze exact task packet and independently review spec/quality.
+
+### Task 3: Actual AttemptRunner lexical and stream lifetime
+
+**Files:** Modify apps/core/src/tuntun_core/services/providers/attempts.py; create
+tests/integration/providers/test_attempt_operation_lifetime.py. Report
+.superpowers/sdd/provider-operation-drain-task-3-report.md.
+
+- [x] Write deterministic actual-runner RED holding preauthorization, retry delay
+  and terminal settlement, with real tracker drain. Use existing RecordingBudget/
+  RecordingRouteAuthorizer only for scheduling; SQL proof belongs Task2. Preserve
+  originals in actual OutputPipeline stream migration/explicit close assertions.
+- [x] Add exact optional operations constructor and private lexical context helper.
+  Resolve template binding/enter after pure validation before firstawait; finally
+  finish_body. Keep one lease through retries and check require_active at each
+  retry entry. Indent the actual body rather than introduce unowned forwarding.
+
+```python
+with self._operation(template) as operation:
+    # Existing attempt loop and joined terminal effects stay in this region.
+    if operation is not None:
+        operation.require_active()
+```
+
+At both real stream yields:
+
+```python
+if operation is not None:
+    operation.suspend_body()
+try:
+    yield chunk
+finally:
+    if operation is not None:
+        operation.resume_body()
+```
+
+Outer payload error handler stays outside this yield's finally, ensuring cleanup
+is driven by the resumed real task. Mark private source close unproven immediately
+after invoke returns and proven only after actual close_streams succeeds. Any
+exceptional escape with unproven acquired source faults tracker before body finish,
+including rejected cleanup task creation. Do not fault merely for accounted
+completion callback failure after source close. Preserve all original exceptions.
+- [x] Verify actual pre-reserve, retry, settlement, caller-remains-live, stream
+  driver migration, suspended unclosed stream, neverstarted generator, repeated
+  cancellation, closefailure and taskfactoryrejection. All five existing provider
+  runner/pipeline suites must pass. Ruff/format2 and strict attempts mypy; freeze
+  and independently review, no changes to accepted helper/pipeline without evidence.
+
+### Task 4: All production factories and integrated acceptance
+
+**Files:** Modify apps/core/src/tuntun_core/bootstrap/container.py,
+bootstrap/installed_live_cloud_production.py, adapters/openai/poc_voice.py;
+extend tests/integration/identity/test_production_container_wiring.py,
+tests/unit/poc/test_openai_poc_voice.py, tests/integration/test_installed_guest_ptt_offline.py
+and tests/integration/api/test_guest_bootstrap.py only where required to prove
+production identity and preserve explicit legacy-fixture omissions. Root docs/ledger/handoff.
+
+- [x] Write production composition RED for one shared nonNone tracker in both
+  privacy-enabled and ordinary ProductionContainer. Assert actual detached-Qwen,
+  coordinator, search reasoner and installed per-turn factory/runner identity.
+- [x] Construct tracker beside authority selection; pass explicit CoreContainer
+  operations field/slot, Qwen builder, coordinator, search runner and installed
+  factory dependency. Actual production never omits it. Legacy isolated fixtures
+  can omit operations explicitly. Unknown/inactive turns reject before reserve;
+  do not auto-admit Qwen or add cancellation owner. Test genuine admitted caller.
+- [x] Run root integrated new suites + five provider suites, native/session,
+  SQLlivevoice/installedguest, OpenAI/installed factory, production container and
+  controlled-search composition regressions. Persist unique JUnit; run Ruff/format
+  on exact changedPython and strict mypy changedsources/full diffcheck. No task
+  source changes during final gate. Resolve task and fresh final integrated review.
+- [x] Verify exact reviewed hashes/392baseline with scoped overlaps, close only
+  accepted checkboxes, record remaining PTT/search/global/home/fullPhase1 work.
+  Leave Git untouched and full goal active.
