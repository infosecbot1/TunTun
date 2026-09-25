# provider-operation-drain incremental review task-2-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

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
