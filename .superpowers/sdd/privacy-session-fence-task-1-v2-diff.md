# privacy-session-fence incremental review task-1-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/services/sessions/turn_coordinator.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-session-fence-review-before/apps/core/src/tuntun_core/services/sessions/turn_coordinator.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/sessions/turn_coordinator.py
index 599a692..2d25646 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-session-fence-review-before/apps/core/src/tuntun_core/services/sessions/turn_coordinator.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/sessions/turn_coordinator.py
@@ -8,20 +8,22 @@ from contextlib import suppress
 from dataclasses import dataclass
 from datetime import datetime
 from enum import StrEnum
 from typing import Any, Protocol, TypeVar
 from uuid import UUID
 
 from tuntun_contracts.budget import BudgetReconciliationRequest, TransportProof
 from tuntun_contracts.ports import BudgetPort, ClockPort, ReachyPort
 from tuntun_contracts.reachy import SafetyReceipt
 from tuntun_core.domain.offline import ConsentChallenge, OfflineMatch
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+from tuntun_core.services.providers.privacy_admission import RoutePrivacyPermit
 
 _TaskResultT = TypeVar("_TaskResultT")
 _MAX_TRACKED_ATTEMPTS = 8
 _CONSENT_RESPONSE_REQUIRED = "active_consent_challenge_response_required"
 _CANCELLATION_REASONS = frozenset(
     {
         "cancel",
         "disconnect",
         "physical_stop",
         "privacy",
@@ -192,38 +194,42 @@ class CancellationHealthRecorder:
 
 class TurnCoordinator:
     """Own exactly one household turn through its complete safety barrier."""
 
     def __init__(
         self,
         budget: BudgetPort,
         reachy: ReachyPort,
         clock: ClockPort,
         *,
+        privacy_authority: PrivacyAuthorityStore | None = None,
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
+        if privacy_authority is not None and type(privacy_authority) is not PrivacyAuthorityStore:
+            raise TypeError("privacy_authority must be an exact PrivacyAuthorityStore")
         self._budget = budget
         self._reachy = reachy
         self._clock = clock
+        self._privacy_authority = privacy_authority
         self._health = health or CancellationHealthRecorder()
         self._owner_recovery = owner_recovery
         self._safety_retry_limit = safety_retry_limit
         self._safety_attempt_timeout = float(safety_attempt_timeout)
         self._tracked_join_timeout = float(tracked_join_timeout)
         self._reconciliation_timeout = float(reconciliation_timeout)
 
         self._active: UUID | None = None
         self._state = CoordinatorState.IDLE
         self._tasks: dict[UUID, set[asyncio.Task[Any]]] = defaultdict(set)
@@ -242,31 +248,50 @@ class TurnCoordinator:
         return self._state
 
     @property
     def safety_blocked_record(self) -> SafetyBlockedRecord | None:
         return self._safety_blocked_record
 
     @property
     def health(self) -> CancellationHealthRecorder:
         return self._health
 
+    @property
+    def privacy_authority(self) -> PrivacyAuthorityStore | None:
+        return self._privacy_authority
+
     @property
     def requires_process_restart(self) -> bool:
         return self._process_restart_required
 
-    async def start(self, turn_id: UUID) -> None:
+    async def start(
+        self,
+        turn_id: UUID,
+        *,
+        privacy_permit: RoutePrivacyPermit | None = None,
+    ) -> None:
         _require_uuid(turn_id, name="turn_id")
         async with self._lock:
             if self._state is CoordinatorState.SAFETY_BLOCKED:
                 raise RuntimeError("household safety blocked; owner recovery required")
             if self._state is not CoordinatorState.IDLE or self._active is not None:
                 raise RuntimeError("household conversation busy")
+            if self._privacy_authority is None:
+                if privacy_permit is not None:
+                    raise PermissionError("route_invalidated:privacy")
+            else:
+                if (
+                    type(privacy_permit) is not RoutePrivacyPermit
+                    or privacy_permit.authority is not self._privacy_authority
+                ):
+                    raise PermissionError("route_invalidated:privacy")
+                privacy_permit.require_current()
             self._active = turn_id
             self._state = CoordinatorState.ACTIVE
             self.cancel_started.clear()
 
     def track_task(self, turn_id: UUID, task: asyncio.Task[Any]) -> None:
         _require_uuid(turn_id, name="turn_id")
         if not isinstance(task, asyncio.Task):
             raise TypeError("task must be an asyncio.Task")
         self._require_registration_open(turn_id)
         self._tasks[turn_id].add(task)

## apps/core/src/tuntun_core/services/sessions/manager.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-session-fence-review-before/apps/core/src/tuntun_core/services/sessions/manager.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/sessions/manager.py
index dd90b73..80a09a2 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-session-fence-review-before/apps/core/src/tuntun_core/services/sessions/manager.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/sessions/manager.py
@@ -2,20 +2,24 @@ from __future__ import annotations
 
 import asyncio
 from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine
 from contextlib import asynccontextmanager
 from dataclasses import dataclass
 from typing import Any, Literal, TypeVar
 from uuid import UUID
 
 from tuntun_core.domain.conversation import Transition
 from tuntun_core.services.personalized_turn_context import ActiveSessionContext
+from tuntun_core.services.providers.privacy_admission import (
+    RoutePrivacyPermit,
+    capture_privacy_permit,
+)
 from tuntun_core.services.sessions.turn_coordinator import (
     CoordinatorState,
     TurnCoordinator,
 )
 
 _OperationResultT = TypeVar("_OperationResultT")
 _OperationKind = Literal["finish", "cancel"]
 _MAX_RETAINED_OPERATIONS = 4
 
 
@@ -34,38 +38,45 @@ class SessionAdmission:
         else:
             _require_uuid(self.context_session_id, name="context_session_id")
         if type(self.one_turn_context) is not bool:
             raise TypeError("one_turn_context must be an exact bool")
 
 
 class SessionRejected(RuntimeError):
     def __init__(
         self,
         *,
-        reason: Literal["busy", "safety_blocked"],
+        reason: Literal["busy", "privacy_blocked", "safety_blocked"],
         retry_after_ms: int | None,
     ) -> None:
         self.reason = reason
         self.retry_after_ms = retry_after_ms
         super().__init__(f"session_rejected:{reason}")
 
 
+class _RejectedStart(RuntimeError):
+    def __init__(self, turn_id: UUID) -> None:
+        self.turn_id = turn_id
+        super().__init__("session_rejected_start")
+
+
 class SessionManager:
     """The singleton admission boundary for household conversation turns."""
 
     def __init__(self, coordinator: TurnCoordinator) -> None:
         if type(coordinator) is not TurnCoordinator:
             raise TypeError("coordinator must be an exact TurnCoordinator")
         self._coordinator = coordinator
         self._active: SessionAdmission | None = None
         self._deferred: SessionAdmission | None = None
         self._deferred_for_turn: UUID | None = None
+        self._deferred_privacy_permit: RoutePrivacyPermit | None = None
         self._operations: dict[tuple[UUID, _OperationKind], asyncio.Task[Any]] = {}
         self._lock = asyncio.Lock()
         self._lease_condition = asyncio.Condition(self._lock)
         self._context_leases: dict[UUID, int] = {}
         self._context_lease_sessions: dict[UUID, UUID] = {}
         self._turn_context_sessions: dict[UUID, UUID] = {}
         self._known_context_sessions: set[UUID] = set()
         self._context_session_households: dict[UUID, UUID] = {}
         self._one_turn_context_turns: set[UUID] = set()
         self._ending_turns: set[UUID] = set()
@@ -143,57 +154,66 @@ class SessionManager:
         household_id: UUID,
         turn_id: UUID,
         *,
         context_session_id: UUID | None = None,
     ) -> SessionAdmission:
         _require_uuid(household_id, name="household_id")
         _require_uuid(turn_id, name="turn_id")
         one_turn_context = context_session_id is None
         context_id = turn_id if context_session_id is None else context_session_id
         _require_uuid(context_id, name="context_session_id")
-        async with self._lock:
-            self._synchronize_release()
-            if (
-                context_id in self._ending_context_sessions
-                or context_id in self._ended_context_sessions
-            ):
-                raise RuntimeError("context_session_unavailable")
-            existing_household_id = self._context_session_households.get(context_id)
-            if existing_household_id is not None and existing_household_id != household_id:
-                raise RuntimeError("context_session_unavailable")
-            if self._ending_context_sessions:
-                raise SessionRejected(reason="busy", retry_after_ms=1_000)
-            if self._coordinator.state is CoordinatorState.SAFETY_BLOCKED:
-                raise SessionRejected(
-                    reason="safety_blocked",
-                    retry_after_ms=None,
+        permit = self._capture_privacy_permit()
+        try:
+            async with self._lock:
+                self._synchronize_release()
+                if (
+                    context_id in self._ending_context_sessions
+                    or context_id in self._ended_context_sessions
+                ):
+                    raise RuntimeError("context_session_unavailable")
+                existing_household_id = self._context_session_households.get(context_id)
+                if existing_household_id is not None and existing_household_id != household_id:
+                    raise RuntimeError("context_session_unavailable")
+                if self._ending_context_sessions:
+                    raise SessionRejected(reason="busy", retry_after_ms=1_000)
+                if self._coordinator.state is CoordinatorState.SAFETY_BLOCKED:
+                    raise SessionRejected(
+                        reason="safety_blocked",
+                        retry_after_ms=None,
+                    )
+                await self._admit_deferred_if_safe_locked(self._deferred_for_turn)
+                if self._active is not None:
+                    raise SessionRejected(reason="busy", retry_after_ms=1_000)
+                try:
+                    await self._start_with_privacy(turn_id, permit)
+                except _RejectedStart:
+                    raise
+                except PermissionError as error:
+                    raise self._privacy_rejection() from error
+                except RuntimeError as error:
+                    raise self._current_rejection() from error
+                admission = SessionAdmission(
+                    household_id=household_id,
+                    turn_id=turn_id,
+                    context_session_id=context_id,
+                    one_turn_context=one_turn_context,
                 )
-            await self._admit_deferred_if_safe_locked(self._deferred_for_turn)
-            if self._active is not None:
-                raise SessionRejected(reason="busy", retry_after_ms=1_000)
-            try:
-                await self._coordinator.start(turn_id)
-            except RuntimeError as error:
-                raise self._current_rejection() from error
-            admission = SessionAdmission(
-                household_id=household_id,
-                turn_id=turn_id,
-                context_session_id=context_id,
-                one_turn_context=one_turn_context,
-            )
-            self._active = admission
-            self._turn_context_sessions[turn_id] = context_id
-            self._known_context_sessions.add(context_id)
-            self._context_session_households[context_id] = household_id
-            if one_turn_context:
-                self._one_turn_context_turns.add(turn_id)
-            return admission
+                self._active = admission
+                self._turn_context_sessions[turn_id] = context_id
+                self._known_context_sessions.add(context_id)
+                self._context_session_households[context_id] = household_id
+                if one_turn_context:
+                    self._one_turn_context_turns.add(turn_id)
+                return admission
+        except _RejectedStart as rejected:
+            await self._cleanup_rejected_start(rejected.turn_id)
+            raise self._privacy_rejection() from None
 
     async def finish(self, turn_id: UUID) -> bool:
         _require_uuid(turn_id, name="turn_id")
         cancellation = self._operations.get((turn_id, "cancel"))
         if cancellation is not None:
             await asyncio.shield(cancellation)
             return False
         operation = self._operations.get((turn_id, "finish"))
         if operation is None:
             fallback = False
@@ -226,27 +246,33 @@ class SessionManager:
         finished = False
         context_session_id, one_turn_context = await self._turn_context_for_finalize(turn_id)
         try:
             finished = await self._coordinator.finish(turn_id)
             if finished:
                 await self._wait_for_context_leases(turn_id)
                 if context_session_id is not None and one_turn_context:
                     await self._notify_context_session_ended_once(context_session_id)
             return finished
         finally:
+            rejected_start: _RejectedStart | None = None
             async with self._lock:
                 self._ending_turns.discard(turn_id)
                 self._lease_condition.notify_all()
                 self._synchronize_release()
                 if finished:
                     self._cleanup_turn_context_locked(turn_id)
-                    await self._admit_deferred_if_safe_locked(turn_id)
+                    try:
+                        await self._admit_deferred_if_safe_locked(turn_id)
+                    except _RejectedStart as rejected:
+                        rejected_start = rejected
+            if rejected_start is not None:
+                await self._cleanup_rejected_start(rejected_start.turn_id)
 
     async def cancel(self, turn_id: UUID, reason: str) -> None:
         _require_uuid(turn_id, name="turn_id")
         operation = self._operations.get((turn_id, "cancel"))
         if operation is None:
             fallback = False
             async with self._lock:
                 operation = self._operations.get((turn_id, "cancel"))
                 if operation is None:
                     self._synchronize_release()
@@ -273,27 +299,33 @@ class SessionManager:
         released = False
         context_session_id, one_turn_context = await self._turn_context_for_finalize(turn_id)
         try:
             await self._coordinator.cancel(turn_id, reason)
             released = not self._coordinator.is_current(turn_id)
             if released:
                 await self._wait_for_context_leases(turn_id)
                 if context_session_id is not None and one_turn_context:
                     await self._notify_context_session_ended_once(context_session_id)
         finally:
+            rejected_start: _RejectedStart | None = None
             async with self._lock:
                 self._ending_turns.discard(turn_id)
                 self._lease_condition.notify_all()
                 self._synchronize_release()
                 if released:
                     self._cleanup_turn_context_locked(turn_id)
-                    await self._admit_deferred_if_safe_locked(turn_id)
+                    try:
+                        await self._admit_deferred_if_safe_locked(turn_id)
+                    except _RejectedStart as rejected:
+                        rejected_start = rejected
+            if rejected_start is not None:
+                await self._cleanup_rejected_start(rejected_start.turn_id)
 
     async def end(self, turn_id: UUID) -> bool:
         return await self.finish(turn_id)
 
     async def end_context_session(self, context_session_id: UUID) -> bool:
         _require_uuid(context_session_id, name="context_session_id")
         async with self._lock:
             if context_session_id in self._ended_context_sessions:
                 return False
             if context_session_id not in self._known_context_sessions:
@@ -320,83 +352,155 @@ class SessionManager:
     ) -> bool:
         if type(transition) is not Transition:
             raise TypeError("transition must be an exact Transition")
         _require_uuid(active_turn_id, name="active_turn_id")
         _require_uuid(household_id, name="household_id")
         _require_uuid(deferred_turn_id, name="deferred_turn_id")
         if "queue_wake_after_safe_idle" not in transition.effects:
             return False
         if deferred_turn_id == active_turn_id:
             raise ValueError("deferred turn must be fresh")
+        permit = self._capture_privacy_permit()
         async with self._lock:
             self._synchronize_release()
             if (
                 self._active is None
                 or self._active.turn_id != active_turn_id
                 or self._active.household_id != household_id
                 or not self._coordinator.is_current(active_turn_id)
             ):
                 raise RuntimeError("stale active turn")
             if not self._coordinator.accepts_results(active_turn_id):
                 raise RuntimeError("turn no longer accepts results")
             if self._deferred is not None:
                 return False
+            try:
+                if permit is not None:
+                    permit.require_current()
+            except PermissionError as error:
+                raise self._privacy_rejection() from error
             context_session_id = _admission_context_session_id(self._active)
             if (
                 context_session_id in self._ending_context_sessions
                 or context_session_id in self._ended_context_sessions
             ):
                 raise RuntimeError("context_session_unavailable")
             self._deferred = SessionAdmission(
                 household_id=household_id,
                 turn_id=deferred_turn_id,
                 context_session_id=context_session_id,
                 one_turn_context=self._active.one_turn_context,
             )
             self._deferred_for_turn = active_turn_id
+            self._deferred_privacy_permit = permit
             return True
 
     async def admit_deferred_if_safe(self) -> SessionAdmission | None:
-        async with self._lock:
-            self._synchronize_release()
-            return await self._admit_deferred_if_safe_locked(self._deferred_for_turn)
+        try:
+            async with self._lock:
+                self._synchronize_release()
+                return await self._admit_deferred_if_safe_locked(self._deferred_for_turn)
+        except _RejectedStart as rejected:
+            await self._cleanup_rejected_start(rejected.turn_id)
+            return None
 
     async def _admit_deferred_if_safe_locked(
         self,
         released_turn_id: UUID | None,
     ) -> SessionAdmission | None:
         if (
             self._active is not None
             or self._deferred is None
             or self._deferred_for_turn != released_turn_id
             or self._coordinator.state is not CoordinatorState.IDLE
         ):
             return None
         deferred = self._deferred
+        permit = self._deferred_privacy_permit
         context_session_id = _admission_context_session_id(deferred)
         if (
             context_session_id in self._ending_context_sessions
             or context_session_id in self._ended_context_sessions
         ):
-            self._deferred = None
-            self._deferred_for_turn = None
+            self._clear_deferred_locked()
             return None
-        await self._coordinator.start(deferred.turn_id)
+        try:
+            if permit is not None:
+                permit.require_current()
+            await self._start_with_privacy(deferred.turn_id, permit)
+        except PermissionError:
+            self._clear_deferred_locked()
+            return None
+        except _RejectedStart:
+            self._clear_deferred_locked()
+            raise
         self._active = deferred
         self._turn_context_sessions[deferred.turn_id] = context_session_id
         self._known_context_sessions.add(context_session_id)
         self._context_session_households[context_session_id] = deferred.household_id
         if deferred.one_turn_context:
             self._one_turn_context_turns.add(deferred.turn_id)
+        self._clear_deferred_locked()
+        return deferred
+
+    async def _start_with_privacy(
+        self,
+        turn_id: UUID,
+        permit: RoutePrivacyPermit | None,
+    ) -> None:
+        if self._coordinator.privacy_authority is None:
+            await self._coordinator.start(turn_id)
+            return
+        await self._coordinator.start(turn_id, privacy_permit=permit)
+        try:
+            if permit is not None:
+                permit.require_current()
+        except PermissionError as error:
+            raise _RejectedStart(turn_id) from error
+
+    def _capture_privacy_permit(self) -> RoutePrivacyPermit | None:
+        try:
+            return capture_privacy_permit(self._coordinator.privacy_authority)
+        except PermissionError as error:
+            raise self._privacy_rejection() from error
+
+    def _clear_deferred_locked(self) -> None:
         self._deferred = None
         self._deferred_for_turn = None
-        return deferred
+        self._deferred_privacy_permit = None
+
+    async def _cleanup_rejected_start(self, turn_id: UUID) -> None:
+        try:
+            self._spawn_operation(
+                turn_id,
+                "cancel",
+                lambda: self._coordinator.cancel(turn_id, "privacy"),
+                name=f"session_rejected_start:{turn_id}",
+            )
+            return
+        except BaseException:
+            pass
+        caller_cancellation: asyncio.CancelledError | None = None
+        while (
+            self._coordinator.is_current(turn_id)
+            and self._coordinator.state is CoordinatorState.ACTIVE
+        ):
+            try:
+                await self._coordinator.cancel(turn_id, "privacy")
+            except asyncio.CancelledError as error:
+                caller_cancellation = error
+                continue
+            except BaseException as error:
+                self._coordinator.health.record_barrier_exception(error)
+                break
+        if caller_cancellation is not None:
+            raise caller_cancellation
 
     def _synchronize_release(self) -> None:
         if (
             self._active is not None
             and not self._coordinator.is_current(self._active.turn_id)
             and self._active.turn_id not in self._ending_turns
             and self._context_leases.get(self._active.turn_id, 0) == 0
         ):
             self._active = None
 
@@ -455,20 +559,24 @@ class SessionManager:
             raise primary_error
 
     def _current_rejection(self) -> SessionRejected:
         if self._coordinator.state is CoordinatorState.SAFETY_BLOCKED:
             return SessionRejected(
                 reason="safety_blocked",
                 retry_after_ms=None,
             )
         return SessionRejected(reason="busy", retry_after_ms=1_000)
 
+    @staticmethod
+    def _privacy_rejection() -> SessionRejected:
+        return SessionRejected(reason="privacy_blocked", retry_after_ms=None)
+
     def _spawn_operation(
         self,
         turn_id: UUID,
         kind: _OperationKind,
         factory: Callable[[], Coroutine[Any, Any, _OperationResultT]],
         *,
         name: str,
     ) -> asyncio.Task[_OperationResultT]:
         if len(self._operations) >= _MAX_RETAINED_OPERATIONS:
             raise RuntimeError("session_operation_capacity")

## tests/integration/test_native_session_admission.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-session-fence-review-before/tests/integration/test_native_session_admission.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_native_session_admission.py
index e69de29..566a6c1 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-session-fence-review-before/tests/integration/test_native_session_admission.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_native_session_admission.py
@@ -0,0 +1,471 @@
+from __future__ import annotations
+
+import asyncio
+from datetime import UTC, datetime
+from uuid import UUID, uuid4
+
+import pytest
+from tuntun_contracts.budget import BudgetReconciliationRequest
+from tuntun_contracts.reachy import SafetyReceipt
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+from tuntun_core.services.providers.privacy_admission import (
+    RoutePrivacyPermit,
+    capture_privacy_permit,
+)
+from tuntun_core.services.sessions.manager import SessionManager, SessionRejected
+from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, TurnCoordinator
+from tuntun_testing.fake_clock import FakeClock
+
+
+class _BudgetFake:
+    async def reconcile_turn(
+        self,
+        request: BudgetReconciliationRequest,
+    ) -> tuple[()]:
+        del request
+        return ()
+
+
+class _ReachyFake:
+    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
+        return SafetyReceipt(
+            turn_id=turn_id,
+            playback_stopped=True,
+            motion_stopped=True,
+            buffers_cleared=True,
+        )
+
+
+class _GatedReachy(_ReachyFake):
+    def __init__(self) -> None:
+        self.entered = asyncio.Event()
+        self.release = asyncio.Event()
+
+    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
+        self.entered.set()
+        await self.release.wait()
+        return await super().stop_all(turn_id)
+
+
+class _SafetyBlockingReachy(_ReachyFake):
+    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
+        return SafetyReceipt(
+            turn_id=turn_id,
+            playback_stopped=False,
+            motion_stopped=True,
+            buffers_cleared=True,
+        )
+
+
+def _coordinator(
+    authority: PrivacyAuthorityStore | None = None,
+    reachy: _ReachyFake | None = None,
+) -> TurnCoordinator:
+    return TurnCoordinator(
+        _BudgetFake(),
+        reachy or _ReachyFake(),
+        FakeClock(datetime(2026, 9, 21, tzinfo=UTC)),
+        privacy_authority=authority,
+    )
+
+
+def _authority() -> PrivacyAuthorityStore:
+    authority = PrivacyAuthorityStore(uuid4())
+    if authority.is_closed:
+        authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+    return authority
+
+
+async def _wait_until_idle(coordinator: TurnCoordinator) -> None:
+    for _ in range(1_000):
+        if coordinator.active_turn_id() is None:
+            return
+        await asyncio.sleep(0)
+    raise AssertionError("coordinator did not become idle")
+
+
+@pytest.mark.asyncio
+async def test_closed_native_authority_rejects_fresh_session_without_publication() -> None:
+    authority = _authority()
+    coordinator = _coordinator(authority)
+    manager = SessionManager(coordinator)
+    authority.close_and_capture()
+    turn_id = uuid4()
+
+    try:
+        with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
+            await manager.open(uuid4(), turn_id)
+    finally:
+        if coordinator.active_turn_id() == turn_id:
+            await coordinator.cancel(turn_id, "privacy")
+
+    assert manager.active is None
+    assert coordinator.active_turn_id() is None
+
+
+@pytest.mark.asyncio
+async def test_post_start_native_close_rejects_and_retains_actual_cancellation() -> None:
+    authority = _authority()
+    coordinator = _coordinator(authority)
+    manager = SessionManager(coordinator)
+    original_start = coordinator.start
+    start_returned = asyncio.Event()
+
+    async def close_after_start(
+        turn_id: UUID,
+        *,
+        privacy_permit: RoutePrivacyPermit | None = None,
+    ) -> None:
+        await original_start(turn_id, privacy_permit=privacy_permit)
+        start_returned.set()
+        authority.close_and_capture()
+
+    coordinator.start = close_after_start  # type: ignore[method-assign]
+    turn_id = uuid4()
+
+    with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
+        await manager.open(uuid4(), turn_id)
+
+    assert start_returned.is_set()
+    assert manager.active is None
+    assert turn_id not in manager._turn_context_sessions  # noqa: SLF001
+    await _wait_until_idle(coordinator)
+
+
+@pytest.mark.asyncio
+async def test_cancelled_capacity_fallback_cannot_orphan_post_start_turn() -> None:
+    authority = _authority()
+    coordinator = _coordinator(authority)
+    manager = SessionManager(coordinator)
+    original_start = coordinator.start
+    invalidated = asyncio.Event()
+
+    async def close_and_gate_after_start(
+        turn_id: UUID,
+        *,
+        privacy_permit: RoutePrivacyPermit | None = None,
+    ) -> None:
+        await original_start(turn_id, privacy_permit=privacy_permit)
+        await coordinator._lock.acquire()  # noqa: SLF001 - deterministic pre-barrier gate
+        authority.close_and_capture()
+        invalidated.set()
+
+    coordinator.start = close_and_gate_after_start  # type: ignore[method-assign]
+    blocker = asyncio.Event()
+    retained = tuple(asyncio.create_task(blocker.wait()) for _ in range(4))
+    for task in retained:
+        manager._operations[(uuid4(), "finish")] = task  # noqa: SLF001
+    turn_id = uuid4()
+    request = asyncio.create_task(manager.open(uuid4(), turn_id))
+
+    await asyncio.wait_for(invalidated.wait(), timeout=1)
+    await asyncio.sleep(0)
+    request.cancel()
+    await asyncio.sleep(0)
+    request.cancel()
+    await asyncio.sleep(0)
+    coordinator._lock.release()  # noqa: SLF001 - release before ownership completes
+    try:
+        with pytest.raises((asyncio.CancelledError, SessionRejected)):
+            await request
+    finally:
+        for task in retained:
+            task.cancel()
+        await asyncio.gather(*retained, return_exceptions=True)
+        manager._operations.clear()  # noqa: SLF001
+
+    await asyncio.wait_for(_wait_until_idle(coordinator), timeout=1)
+    assert manager.active is None
+
+
+@pytest.mark.asyncio
+async def test_coordinator_requires_exact_current_permit_from_exact_authority() -> None:
+    authority = _authority()
+    foreign = _authority()
+    coordinator = _coordinator(authority)
+
+    with pytest.raises(PermissionError, match="route_invalidated:privacy"):
+        await coordinator.start(uuid4())
+    with pytest.raises(PermissionError, match="route_invalidated:privacy"):
+        await coordinator.start(uuid4(), privacy_permit=capture_privacy_permit(foreign))
+    permit = capture_privacy_permit(authority)
+    authority.close_and_capture()
+    with pytest.raises(PermissionError, match="route_invalidated:privacy"):
+        await coordinator.start(uuid4(), privacy_permit=permit)
+    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+    with pytest.raises(PermissionError, match="route_invalidated:privacy"):
+        await coordinator.start(uuid4(), privacy_permit=permit)
+
+    assert coordinator.active_turn_id() is None
+
+
+@pytest.mark.asyncio
+async def test_unconfigured_coordinator_rejects_unexpected_privacy_permit() -> None:
+    authority = _authority()
+    coordinator = _coordinator()
+
+    with pytest.raises(PermissionError, match="route_invalidated:privacy"):
+        await coordinator.start(uuid4(), privacy_permit=capture_privacy_permit(authority))
+
+    assert coordinator.privacy_authority is None
+    assert coordinator.active_turn_id() is None
+
+
+def test_coordinator_exposes_read_only_exact_privacy_authority() -> None:
+    authority = _authority()
+    coordinator = _coordinator(authority)
+
+    assert coordinator.privacy_authority is authority
+    with pytest.raises(AttributeError):
+        coordinator.privacy_authority = None  # type: ignore[misc]
+    with pytest.raises(TypeError, match="exact PrivacyAuthorityStore"):
+        TurnCoordinator(  # type: ignore[arg-type]
+            _BudgetFake(),
+            _ReachyFake(),
+            FakeClock(datetime(2026, 9, 21, tzinfo=UTC)),
+            privacy_authority=object(),
+        )
+
+
+@pytest.mark.asyncio
+async def test_reopened_authority_admits_an_independently_fresh_request() -> None:
+    authority = _authority()
+    coordinator = _coordinator(authority)
+    manager = SessionManager(coordinator)
+    authority.close_and_capture()
+    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+
+    admission = await manager.open(uuid4(), uuid4())
+
+    assert manager.active == admission
+    await manager.cancel(admission.turn_id, "shutdown")
+
+
+@pytest.mark.asyncio
+async def test_rejected_start_cleanup_is_spawned_outside_manager_lock(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    authority = _authority()
+    coordinator = _coordinator(authority)
+    manager = SessionManager(coordinator)
+    original_start = coordinator.start
+    original_spawn = manager._spawn_operation  # noqa: SLF001
+    lock_states: list[bool] = []
+
+    async def close_after_start(
+        turn_id: UUID,
+        *,
+        privacy_permit: RoutePrivacyPermit | None = None,
+    ) -> None:
+        await original_start(turn_id, privacy_permit=privacy_permit)
+        authority.close_and_capture()
+
+    def observe_spawn(*args: object, **kwargs: object) -> asyncio.Task[object]:
+        lock_states.append(manager._lock.locked())  # noqa: SLF001
+        return original_spawn(*args, **kwargs)  # type: ignore[return-value]
+
+    coordinator.start = close_after_start  # type: ignore[method-assign]
+    monkeypatch.setattr(manager, "_spawn_operation", observe_spawn)
+
+    with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
+        await manager.open(uuid4(), uuid4())
+
+    assert lock_states == [False]
+    await _wait_until_idle(coordinator)
+
+
+@pytest.mark.asyncio
+async def test_post_denial_retained_cleanup_completes_after_request_is_done() -> None:
+    authority = _authority()
+    reachy = _GatedReachy()
+    coordinator = _coordinator(authority, reachy)
+    manager = SessionManager(coordinator)
+    original_start = coordinator.start
+
+    async def close_after_start(
+        turn_id: UUID,
+        *,
+        privacy_permit: RoutePrivacyPermit | None = None,
+    ) -> None:
+        await original_start(turn_id, privacy_permit=privacy_permit)
+        authority.close_and_capture()
+
+    coordinator.start = close_after_start  # type: ignore[method-assign]
+    request = asyncio.create_task(manager.open(uuid4(), uuid4()))
+    await asyncio.wait_for(reachy.entered.wait(), timeout=1)
+    assert request.done()
+    with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
+        await request
+    assert coordinator.active_turn_id() is not None
+
+    reachy.release.set()
+    await asyncio.wait_for(_wait_until_idle(coordinator), timeout=1)
+
+
+@pytest.mark.asyncio
+async def test_repeated_cancellation_survives_both_factory_failure_until_safety_owned(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    authority = _authority()
+    coordinator = _coordinator(authority)
+    manager = SessionManager(coordinator)
+    original_start = coordinator.start
+    invalidated = asyncio.Event()
+
+    def fail_create_task(coroutine: object, *, name: str | None = None) -> None:
+        del coroutine, name
+        raise RuntimeError("create_task unavailable")
+
+    def fail_direct_task(
+        coroutine: object,
+        *,
+        loop: asyncio.AbstractEventLoop,
+        name: str | None = None,
+    ) -> None:
+        del coroutine, loop, name
+        raise RuntimeError("Task unavailable")
+
+    async def close_gate_and_disable_factories(
+        turn_id: UUID,
+        *,
+        privacy_permit: RoutePrivacyPermit | None = None,
+    ) -> None:
+        await original_start(turn_id, privacy_permit=privacy_permit)
+        await coordinator._lock.acquire()  # noqa: SLF001 - deterministic pre-barrier gate
+        authority.close_and_capture()
+        monkeypatch.setattr(asyncio, "create_task", fail_create_task)
+        monkeypatch.setattr(asyncio, "Task", fail_direct_task)
+        invalidated.set()
+
+    coordinator.start = close_gate_and_disable_factories  # type: ignore[method-assign]
+    turn_id = uuid4()
+    request = asyncio.create_task(manager.open(uuid4(), turn_id))
+
+    await asyncio.wait_for(invalidated.wait(), timeout=1)
+    await asyncio.sleep(0)
+    request.cancel()
+    await asyncio.sleep(0)
+    request.cancel()
+    await asyncio.sleep(0)
+    coordinator._lock.release()  # noqa: SLF001 - release before ownership completes
+    try:
+        with pytest.raises(asyncio.CancelledError):
+            await request
+    finally:
+        monkeypatch.undo()
+
+    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+    assert coordinator.active_turn_id() == turn_id
+    assert "SafetyBlockedError" in coordinator.health.detached_barrier_errors
+
+
+@pytest.mark.asyncio
+async def test_rejected_start_manager_task_factory_failure_uses_fallback(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    authority = _authority()
+    coordinator = _coordinator(authority)
+    manager = SessionManager(coordinator)
+    original_start = coordinator.start
+    real_create_task = asyncio.create_task
+    failed = False
+
+    async def close_after_start(
+        turn_id: UUID,
+        *,
+        privacy_permit: RoutePrivacyPermit | None = None,
+    ) -> None:
+        await original_start(turn_id, privacy_permit=privacy_permit)
+        authority.close_and_capture()
+
+    def fail_rejected_start_once(
+        coroutine: object,
+        *,
+        name: str | None = None,
+    ) -> asyncio.Task[object]:
+        nonlocal failed
+        if not failed and name is not None and name.startswith("session_rejected_start:"):
+            failed = True
+            raise RuntimeError("injected task factory failure")
+        return real_create_task(coroutine, name=name)  # type: ignore[arg-type]
+
+    coordinator.start = close_after_start  # type: ignore[method-assign]
+    monkeypatch.setattr(asyncio, "create_task", fail_rejected_start_once)
+
+    with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
+        await manager.open(uuid4(), uuid4())
+
+    await _wait_until_idle(coordinator)
+    assert coordinator.health.task_factory_failure_points == ("session_rejected_start",)
+
+
+@pytest.mark.asyncio
+async def test_rejected_start_both_task_factories_unavailable_latches_safety(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    authority = _authority()
+    coordinator = _coordinator(authority)
+    manager = SessionManager(coordinator)
+    original_start = coordinator.start
+
+    def fail_create_task(coroutine: object, *, name: str | None = None) -> None:
+        del coroutine, name
+        raise RuntimeError("create_task unavailable")
+
+    def fail_direct_task(
+        coroutine: object,
+        *,
+        loop: asyncio.AbstractEventLoop,
+        name: str | None = None,
+    ) -> None:
+        del coroutine, loop, name
+        raise RuntimeError("Task unavailable")
+
+    async def close_and_disable_factories(
+        turn_id: UUID,
+        *,
+        privacy_permit: RoutePrivacyPermit | None = None,
+    ) -> None:
+        await original_start(turn_id, privacy_permit=privacy_permit)
+        authority.close_and_capture()
+        monkeypatch.setattr(asyncio, "create_task", fail_create_task)
+        monkeypatch.setattr(asyncio, "Task", fail_direct_task)
+
+    coordinator.start = close_and_disable_factories  # type: ignore[method-assign]
+
+    with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
+        await manager.open(uuid4(), uuid4())
+    monkeypatch.undo()
+
+    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+    assert coordinator.active_turn_id() is not None
+    assert "SafetyBlockedError" in coordinator.health.detached_barrier_errors
+
+
+@pytest.mark.asyncio
+async def test_rejected_start_physical_safety_failure_is_observed_without_publication() -> None:
+    authority = _authority()
+    coordinator = _coordinator(authority, _SafetyBlockingReachy())
+    manager = SessionManager(coordinator)
+    original_start = coordinator.start
+
+    async def close_after_start(
+        turn_id: UUID,
+        *,
+        privacy_permit: RoutePrivacyPermit | None = None,
+    ) -> None:
+        await original_start(turn_id, privacy_permit=privacy_permit)
+        authority.close_and_capture()
+
+    coordinator.start = close_after_start  # type: ignore[method-assign]
+
+    with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
+        await manager.open(uuid4(), uuid4())
+    for _ in range(1_000):
+        if coordinator.state is CoordinatorState.SAFETY_BLOCKED:
+            break
+        await asyncio.sleep(0)
+
+    assert manager.active is None
+    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+    assert coordinator.active_turn_id() is not None

## tests/integration/test_native_session_admission_queue.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-session-fence-review-before/tests/integration/test_native_session_admission_queue.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_native_session_admission_queue.py
index e69de29..62c65d8 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-session-fence-review-before/tests/integration/test_native_session_admission_queue.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_native_session_admission_queue.py
@@ -0,0 +1,325 @@
+from __future__ import annotations
+
+import asyncio
+from uuid import UUID, uuid4
+
+import pytest
+from tuntun_core.domain.conversation import TurnEvent, TurnState, transition
+from tuntun_core.services.providers.privacy_admission import RoutePrivacyPermit
+from tuntun_core.services.sessions.manager import SessionManager, SessionRejected
+from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator
+
+from tests.integration.test_native_session_admission import _authority, _coordinator
+from tests.integration.test_session_exclusivity import _GatedReachy
+
+
+async def _hold_lock_with_waiter_signal(
+    lock: asyncio.Lock, monkeypatch: pytest.MonkeyPatch
+) -> asyncio.Event:
+    await lock.acquire()
+    entered = asyncio.Event()
+    acquire = lock.acquire
+
+    async def observed_acquire() -> bool:
+        entered.set()
+        return await acquire()
+
+    monkeypatch.setattr(lock, "acquire", observed_acquire)
+    return entered
+
+
+async def _join_manager_operations(manager: SessionManager) -> None:
+    operations = tuple(manager._operations.values())
+    if operations:
+        done, pending = await asyncio.wait(operations, timeout=2.0)
+        assert not pending
+        for operation in done:
+            operation.result()
+
+
+async def _cleanup(manager: SessionManager, coordinator: TurnCoordinator) -> None:
+    await _join_manager_operations(manager)
+    active = coordinator.active_turn_id()
+    if active is not None:
+        await manager.cancel(active, "shutdown")
+        if coordinator.is_current(active):
+            await coordinator.cancel(active, "shutdown")
+    await _join_manager_operations(manager)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("lock_owner", ("manager", "coordinator"))
+@pytest.mark.parametrize("reopen", (False, True))
+async def test_fresh_request_keeps_original_permit_across_lock_wait(
+    lock_owner: str, reopen: bool, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    authority = _authority()
+    coordinator = _coordinator(authority)
+    manager = SessionManager(coordinator)
+    household_id, turn_id = uuid4(), uuid4()
+    lock = manager._lock if lock_owner == "manager" else coordinator._lock
+    entered = await _hold_lock_with_waiter_signal(lock, monkeypatch)
+    request = asyncio.create_task(manager.open(household_id, turn_id))
+    try:
+        await asyncio.wait_for(entered.wait(), timeout=1.0)
+        authority.close_and_capture()
+        if reopen:
+            authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+        lock.release()
+        with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
+            await asyncio.wait_for(request, timeout=2.0)
+        assert coordinator.active_turn_id() is None
+        assert manager.active is None
+        assert turn_id not in manager._known_context_sessions
+        assert turn_id not in manager._turn_context_sessions
+        if authority.is_closed:
+            authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+        fresh = await manager.open(household_id, uuid4())
+        assert coordinator.active_turn_id() == fresh.turn_id
+    finally:
+        if lock.locked():
+            lock.release()
+        if not request.done():
+            request.cancel()
+        await asyncio.gather(request, return_exceptions=True)
+        await _cleanup(manager, coordinator)
+
+
+@pytest.mark.asyncio
+async def test_queue_capture_cannot_refresh_while_waiting_for_manager_lock(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    authority = _authority()
+    coordinator = _coordinator(authority)
+    manager = SessionManager(coordinator)
+    household_id = uuid4()
+    active = await manager.open(household_id, uuid4())
+    entered = await _hold_lock_with_waiter_signal(manager._lock, monkeypatch)
+    queued = asyncio.create_task(
+        manager.queue_deferred_wake_from_transition(
+            transition(TurnState.SPEAKING, TurnEvent.WAKE),
+            active_turn_id=active.turn_id,
+            household_id=household_id,
+            deferred_turn_id=uuid4(),
+        )
+    )
+    try:
+        await asyncio.wait_for(entered.wait(), timeout=1.0)
+        authority.close_and_capture()
+        authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+        manager._lock.release()
+        with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
+            await asyncio.wait_for(queued, timeout=2.0)
+        assert manager.deferred_wake is None
+        assert manager._deferred_privacy_permit is None
+    finally:
+        if manager._lock.locked():
+            manager._lock.release()
+        if not queued.done():
+            queued.cancel()
+        await asyncio.gather(queued, return_exceptions=True)
+        await _cleanup(manager, coordinator)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("promotion", ("finish", "cancel", "explicit", "fresh"))
+@pytest.mark.parametrize("reopen", (False, True))
+async def test_invalidated_deferred_wake_is_discarded_without_new_permission(
+    promotion: str, reopen: bool
+) -> None:
+    authority = _authority()
+    coordinator = _coordinator(authority)
+    manager = SessionManager(coordinator)
+    household_id, deferred_id = uuid4(), uuid4()
+    active = await manager.open(household_id, uuid4())
+    try:
+        assert await manager.queue_deferred_wake_from_transition(
+            transition(TurnState.SPEAKING, TurnEvent.WAKE),
+            active_turn_id=active.turn_id,
+            household_id=household_id,
+            deferred_turn_id=deferred_id,
+        )
+        original_permit = manager._deferred_privacy_permit
+        assert original_permit is not None
+        original_permit.require_current()
+        authority.close_and_capture()
+        if reopen:
+            authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+        with pytest.raises(PermissionError, match="route_invalidated:privacy"):
+            original_permit.require_current()
+        fresh_id: UUID | None = None
+        if promotion == "finish":
+            assert await manager.finish(active.turn_id) is True
+        elif promotion == "cancel":
+            await manager.cancel(active.turn_id, "privacy")
+        else:
+            assert await coordinator.finish(active.turn_id) is True
+            if promotion == "explicit":
+                assert await manager.admit_deferred_if_safe() is None
+            elif reopen:
+                fresh = await manager.open(household_id, uuid4())
+                fresh_id = fresh.turn_id
+            else:
+                with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
+                    await manager.open(household_id, uuid4())
+                # Capture denial happens before promotion; explicit inspection disposes it.
+                assert await manager.admit_deferred_if_safe() is None
+        assert manager.deferred_wake is None
+        assert manager._deferred_for_turn is None
+        assert manager._deferred_privacy_permit is None
+        assert deferred_id not in manager._turn_context_sessions
+        assert coordinator.active_turn_id() == fresh_id
+    finally:
+        await _cleanup(manager, coordinator)
+
+
+@pytest.mark.asyncio
+async def test_unchanged_native_authority_preserves_first_wake_coalescing() -> None:
+    authority = _authority()
+    coordinator = _coordinator(authority)
+    manager = SessionManager(coordinator)
+    household_id, first_id = uuid4(), uuid4()
+    active = await manager.open(household_id, uuid4())
+    wake = transition(TurnState.SPEAKING, TurnEvent.WAKE)
+    try:
+        assert await manager.queue_deferred_wake_from_transition(
+            wake,
+            active_turn_id=active.turn_id,
+            household_id=household_id,
+            deferred_turn_id=first_id,
+        )
+        original_permit = manager._deferred_privacy_permit
+        assert original_permit is not None
+        assert not await manager.queue_deferred_wake_from_transition(
+            wake,
+            active_turn_id=active.turn_id,
+            household_id=household_id,
+            deferred_turn_id=uuid4(),
+        )
+        assert manager._deferred_privacy_permit is original_permit
+        assert await manager.finish(active.turn_id) is True
+        assert manager.active is not None
+        assert manager.active.turn_id == first_id
+        assert coordinator.active_turn_id() == first_id
+        assert manager._deferred_privacy_permit is None
+    finally:
+        await _cleanup(manager, coordinator)
+
+
+@pytest.mark.asyncio
+async def test_non_deferred_transition_still_returns_false_when_privacy_closed() -> None:
+    authority = _authority()
+    coordinator = _coordinator(authority)
+    manager = SessionManager(coordinator)
+    authority.close_and_capture()
+    assert not await manager.queue_deferred_wake_from_transition(
+        transition(TurnState.IDLE, TurnEvent.WAKE),
+        active_turn_id=uuid4(),
+        household_id=uuid4(),
+        deferred_turn_id=uuid4(),
+    )
+    assert manager.deferred_wake is None
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("promotion", ("finish", "cancel", "explicit", "fresh"))
+async def test_deferred_invalidation_after_start_keeps_cleanup_outside_manager_lock(
+    promotion: str, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    authority = _authority()
+    coordinator = _coordinator(authority)
+    manager = SessionManager(coordinator)
+    household_id, deferred_id = uuid4(), uuid4()
+    active = await manager.open(household_id, uuid4())
+    await manager.queue_deferred_wake_from_transition(
+        transition(TurnState.SPEAKING, TurnEvent.WAKE),
+        active_turn_id=active.turn_id,
+        household_id=household_id,
+        deferred_turn_id=deferred_id,
+    )
+    started: list[UUID] = []
+    cancelled: list[UUID] = []
+    start, cancel = coordinator.start, coordinator.cancel
+
+    async def invalidate_after_start(
+        turn_id: UUID, *, privacy_permit: RoutePrivacyPermit | None = None
+    ) -> None:
+        await start(turn_id, privacy_permit=privacy_permit)
+        started.append(turn_id)
+        if turn_id == deferred_id:
+            authority.close_and_capture()
+
+    async def observe_cancel(turn_id: UUID, reason: str) -> None:
+        assert not manager._lock.locked()
+        cancelled.append(turn_id)
+        await cancel(turn_id, reason)
+
+    monkeypatch.setattr(coordinator, "start", invalidate_after_start)
+    monkeypatch.setattr(coordinator, "cancel", observe_cancel)
+    try:
+        if promotion == "finish":
+            assert await manager.finish(active.turn_id) is True
+        elif promotion == "cancel":
+            await manager.cancel(active.turn_id, "privacy")
+        else:
+            assert await coordinator.finish(active.turn_id) is True
+            if promotion == "explicit":
+                assert await manager.admit_deferred_if_safe() is None
+            else:
+                with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
+                    await manager.open(household_id, uuid4())
+        await _join_manager_operations(manager)
+        assert started == [deferred_id]
+        assert deferred_id in cancelled
+        assert coordinator.active_turn_id() is None
+        assert manager.active is None
+        assert manager.deferred_wake is None
+        assert manager._deferred_privacy_permit is None
+        assert deferred_id not in manager._turn_context_sessions
+    finally:
+        await _cleanup(manager, coordinator)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("operation", ("finish", "cancel"))
+async def test_cancelled_finalize_waiter_still_discards_stale_deferred_wake(operation: str) -> None:
+    authority = _authority()
+    reachy = _GatedReachy()
+    coordinator = _coordinator(authority, reachy)
+    manager = SessionManager(coordinator)
+    household_id, deferred_id = uuid4(), uuid4()
+    active = await manager.open(household_id, uuid4())
+    await manager.queue_deferred_wake_from_transition(
+        transition(TurnState.SPEAKING, TurnEvent.WAKE),
+        active_turn_id=active.turn_id,
+        household_id=household_id,
+        deferred_turn_id=deferred_id,
+    )
+    waiter = asyncio.create_task(
+        manager.finish(active.turn_id)
+        if operation == "finish"
+        else manager.cancel(active.turn_id, "privacy")
+    )
+    try:
+        await asyncio.wait_for(reachy.entered.wait(), timeout=1.0)
+        owner_tasks = tuple(manager._operations.values())
+        assert len(owner_tasks) == 1
+        authority.close_and_capture()
+        authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+        waiter.cancel()
+        with pytest.raises(asyncio.CancelledError):
+            await waiter
+        reachy.release.set()
+        done, pending = await asyncio.wait(owner_tasks, timeout=2.0)
+        assert not pending
+        result = next(iter(done)).result()
+        assert result is (True if operation == "finish" else None)
+        assert manager.deferred_wake is None
+        assert manager._deferred_privacy_permit is None
+        assert coordinator.active_turn_id() is None
+    finally:
+        reachy.release.set()
+        if not waiter.done():
+            waiter.cancel()
+        await asyncio.gather(waiter, return_exceptions=True)
+        await _cleanup(manager, coordinator)
