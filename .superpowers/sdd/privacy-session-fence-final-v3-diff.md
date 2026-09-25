# privacy-session-fence incremental review final-v3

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

## apps/core/src/tuntun_core/bootstrap/container.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-session-fence-review-before/apps/core/src/tuntun_core/bootstrap/container.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/container.py
index af52e3e..d8240e2 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-session-fence-review-before/apps/core/src/tuntun_core/bootstrap/container.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/container.py
@@ -2486,20 +2486,21 @@ class ProductionContainer:
                 clock=clock,
                 component_ports=privacy_component_ports,
                 transport_reconciler=privacy_transport_reconciler,
                 budget_reconciler=privacy_budget_reconciler,
                 audit_appender=privacy_audit_appender,
             )
             turn_coordinator = TurnCoordinator(
                 core.budget_guard,
                 reachy_runtime,
                 clock,
+                privacy_authority=privacy_authority,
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

## tests/integration/identity/test_production_container_wiring.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-session-fence-review-before/tests/integration/identity/test_production_container_wiring.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/identity/test_production_container_wiring.py
index 9c5203e..6c88bc4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-session-fence-review-before/tests/integration/identity/test_production_container_wiring.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/identity/test_production_container_wiring.py
@@ -96,20 +96,21 @@ from tuntun_core.services.resilience import (
     FaultPolicy,
     PriorityLane,
     ProductionResilienceRuntime,
     RestartRecovery,
 )
 from tuntun_core.services.search.route_authorization import (
     SearchActiveTaskRegistry,
     SearchRouteRevocationOutbox,
     SearchRouteRevocationWorker,
 )
+from tuntun_core.services.sessions.manager import SessionRejected
 from tuntun_core.services.storage_time import utc_storage
 from tuntun_core.services.timers.service import TimerService
 from tuntun_core.workflows.conversation import ProviderEgressAuthorizer
 from tuntun_testing.openai_runtime_identity import (
     installed_test_production_openai_runtime_identity,
 )
 
 from tests.identity_support import StaticTask1IdentityKeyProvider, task1_test_identity_keys
 from tests.integration.storage.test_migrations import (
     PROVIDER_CALL_SQL,
@@ -154,20 +155,31 @@ class _ReachyStartupSafety:
     async def stop_all(self, turn_id):
         self.stopped.append(turn_id)
         return SafetyReceipt(
             turn_id=None,
             playback_stopped=True,
             motion_stopped=True,
             buffers_cleared=True,
         )
 
 
+class _ReachyTurnSafety(_ReachyStartupSafety):
+    async def stop_all(self, turn_id):
+        self.stopped.append(turn_id)
+        return SafetyReceipt(
+            turn_id=turn_id,
+            playback_stopped=True,
+            motion_stopped=True,
+            buffers_cleared=True,
+        )
+
+
 class _RuntimeProviderIdentities:
     def require_current(self, provider: str) -> RuntimeProviderIdentity:
         if provider != "openai":
             raise RuntimeError("provider_review_not_current")
         return RuntimeProviderIdentity(
             project_id_commitment_sha256="a" * 64,
             credential_kind="project_service_account",
             admin_key_present=False,
         )
 
@@ -456,25 +468,27 @@ def _build_production_container(
             privacy_budget_reconciler=privacy_budget_reconciler,
             privacy_audit_appender=privacy_audit_appender,
         )
 
 
 def _build_privacy_enabled_production_container(
     *,
     tmp_path: Path,
     async_uow_factory: AsyncUnitOfWorkFactory,
     clock,
+    reachy: _ReachyStartupSafety | None = None,
 ) -> ProductionContainer:
     return _build_production_container(
         tmp_path=tmp_path,
         async_uow_factory=async_uow_factory,
         clock=clock,
+        reachy=reachy,
         privacy_post_response_enabled=True,
         privacy_component_ports=_privacy_component_ports(),
         privacy_transport_reconciler=_PrivacyEffectReconciler("transport"),
         privacy_budget_reconciler=_PrivacyEffectReconciler("budget"),
         privacy_audit_appender=_PrivacyAuditAppender(),
     )
 
 
 def _closed_authority_action_result(now: datetime) -> ActionResult:
     proposal_id = uuid4()
@@ -634,20 +648,101 @@ async def test_production_container_wires_privacy_authority_into_enrollment_serv
         with pytest.raises(PermissionError, match="privacy_authority_closed"):
             await enrollments.request(
                 cast(RequestEnrollment, object()),
                 cast(AuthContext, object()),
             )
     finally:
         production.core_process_lease.release_after_shutdown()
         await async_uow_factory.aclose()
 
 
+@pytest.mark.asyncio
+async def test_production_native_privacy_denies_actual_session_admission(
+    migrated_sqlcipher_engine,
+    clock,
+    tmp_path: Path,
+) -> None:
+    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
+    production = _build_privacy_enabled_production_container(
+        tmp_path=tmp_path,
+        async_uow_factory=async_uow_factory,
+        clock=clock,
+        reachy=_ReachyTurnSafety(),
+    )
+    turn_id = uuid4()
+    try:
+        assert production.privacy_post_response is not None
+        assert production.session_manager is not None
+        assert production.turn_coordinator is not None
+        authority = production.privacy_post_response.authority
+        authority.close_and_capture()
+
+        with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked") as denied:
+            await production.session_manager.open(uuid4(), turn_id)
+
+        assert denied.value.retry_after_ms is None
+        assert production.turn_coordinator.privacy_authority is authority
+        assert production.session_manager.active is None
+        assert production.turn_coordinator.active_turn_id() is None
+    finally:
+        if production.turn_coordinator is not None and production.turn_coordinator.is_current(
+            turn_id
+        ):
+            await production.turn_coordinator.cancel(turn_id, "privacy")
+        production.core_process_lease.release_after_shutdown()
+        await async_uow_factory.aclose()
+
+
+@pytest.mark.asyncio
+async def test_production_session_admits_fresh_requests_after_native_reopen(
+    migrated_sqlcipher_engine,
+    clock,
+    tmp_path: Path,
+) -> None:
+    async_uow_factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
+    reachy = _ReachyTurnSafety()
+    production = _build_privacy_enabled_production_container(
+        tmp_path=tmp_path,
+        async_uow_factory=async_uow_factory,
+        clock=clock,
+        reachy=reachy,
+    )
+    household_id = uuid4()
+    try:
+        assert production.privacy_post_response is not None
+        assert production.turn_coordinator is not None
+        assert production.session_manager is not None
+        authority = production.privacy_post_response.authority
+        assert production.turn_coordinator.privacy_authority is authority
+        for _ in range(2):
+            authority.close_and_capture()
+            with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
+                await production.session_manager.open(household_id, uuid4())
+            authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+            turn_id = uuid4()
+            admission = await production.session_manager.open(household_id, turn_id)
+            assert admission.household_id == household_id
+            assert admission.turn_id == turn_id
+            assert production.turn_coordinator.active_turn_id() == turn_id
+            assert await production.session_manager.finish(turn_id) is True
+            assert production.session_manager.active is None
+            assert production.turn_coordinator.active_turn_id() is None
+            assert turn_id in reachy.stopped
+    finally:
+        if production.turn_coordinator is not None:
+            active = production.turn_coordinator.active_turn_id()
+            if active is not None:
+                await production.turn_coordinator.cancel(active, "privacy")
+        production.core_process_lease.release_after_shutdown()
+        await async_uow_factory.aclose()
+
+
 @pytest.mark.asyncio
 async def test_production_container_builds_against_head_migrated_sqlcipher_database(
     clock,
     tmp_path: Path,
 ) -> None:
     db_root = tmp_path / "private"
     db_root.mkdir(mode=0o700)
     db_root.chmod(0o700)
     db_path = db_root / "head.db"
     key = bytes(range(32))

## tests/integration/test_live_voice_sql_sessions.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-session-fence-review-before/tests/integration/test_live_voice_sql_sessions.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_live_voice_sql_sessions.py
index 6361fac..449069a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-session-fence-review-before/tests/integration/test_live_voice_sql_sessions.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_live_voice_sql_sessions.py
@@ -5,21 +5,23 @@ from datetime import UTC, datetime, timedelta
 from typing import Any, Protocol, cast
 from uuid import UUID, uuid4
 
 import pytest
 from sqlalchemy import Engine
 from tuntun_contracts.budget import BudgetReconciliationRequest
 from tuntun_contracts.ports import BudgetPort, ReachyPort
 from tuntun_contracts.reachy import SafetyReceipt
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.bootstrap.live_voice import SqlGuestVoiceSessions
-from tuntun_core.services.sessions.manager import SessionManager
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+from tuntun_core.services.providers.privacy_admission import RoutePrivacyPermit
+from tuntun_core.services.sessions.manager import SessionManager, SessionRejected
 from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator
 from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
 from tuntun_testing.fake_clock import FakeClock  # type: ignore[import-untyped]
 
 HOUSEHOLD_ID = UUID(int=501)
 DEVICE_ID = UUID(int=502)
 OTHER_DEVICE_ID = UUID(int=503)
 CONTEXT_SESSION_ID = UUID(int=504)
 TURN_ID = UUID(int=505)
 NOW = datetime(2026, 9, 9, 12, tzinfo=UTC)
@@ -109,20 +111,115 @@ def _sessions(
 def _session_row(engine: Engine) -> tuple[object, ...] | None:
     with engine.connect() as connection:
         row = connection.exec_driver_sql(
             "SELECT household_id,device_id,state,speaker_subject_id,"
             "opened_at,last_activity_at,closed_at FROM sessions WHERE id=?",
             (str(CONTEXT_SESSION_ID),),
         ).fetchone()
     return None if row is None else tuple(row)
 
 
+@pytest.mark.asyncio
+@pytest.mark.parametrize("preopened_context", (False, True))
+@pytest.mark.parametrize("invalidation_timing", ("before", "after_start"))
+async def test_guest_native_privacy_denial_leaves_no_durable_active_session(
+    migrated_sqlcipher_engine: _EngineFixture,
+    preopened_context: bool,
+    invalidation_timing: str,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    _seed_household_and_devices(migrated_sqlcipher_engine.engine)
+    clock = FakeClock(NOW)
+    authority = PrivacyAuthorityStore(uuid4())
+    if authority.is_closed:
+        authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+    assert not authority.is_closed
+    coordinator = TurnCoordinator(
+        budget=cast(BudgetPort, _Budget()),
+        reachy=cast(ReachyPort, _Reachy()),
+        clock=clock,
+        privacy_authority=authority,
+    )
+    manager = SessionManager(coordinator)
+    completed_starts: list[UUID] = []
+    if invalidation_timing == "after_start":
+        original_start = coordinator.start
+
+        async def close_after_start(
+            turn_id: UUID, *, privacy_permit: RoutePrivacyPermit | None = None
+        ) -> None:
+            await original_start(turn_id, privacy_permit=privacy_permit)
+            completed_starts.append(turn_id)
+            if turn_id == TURN_ID:
+                authority.close_and_capture()
+
+        monkeypatch.setattr(coordinator, "start", close_after_start)
+    factory = AsyncUnitOfWorkFactory(migrated_sqlcipher_engine.engine)
+    sessions = SqlGuestVoiceSessions(
+        manager=manager,
+        uow_factory=factory,
+        clock=clock,
+        household_id=HOUSEHOLD_ID,
+        device_id=DEVICE_ID,
+        context_session_id=CONTEXT_SESSION_ID,
+    )
+    try:
+        if preopened_context:
+            await sessions.open_context(HOUSEHOLD_ID, context_session_id=CONTEXT_SESSION_ID)
+            before = _session_row(migrated_sqlcipher_engine.engine)
+            assert before is not None and before[2] == "active"
+        if invalidation_timing == "before":
+            authority.close_and_capture()
+
+        with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
+            await sessions.open(HOUSEHOLD_ID, TURN_ID, context_session_id=CONTEXT_SESSION_ID)
+
+        cleanup = tuple(manager._operations.values())
+        if cleanup:
+            await asyncio.wait_for(asyncio.gather(*cleanup), timeout=2.0)
+        assert completed_starts == ([TURN_ID] if invalidation_timing == "after_start" else [])
+        assert manager.active is None
+        assert coordinator.active_turn_id() is None
+        assert TURN_ID not in manager._turn_context_sessions
+        assert TURN_ID not in manager._one_turn_context_turns
+        assert CONTEXT_SESSION_ID not in manager._known_context_sessions
+        assert CONTEXT_SESSION_ID not in manager._context_session_households
+        row = _session_row(migrated_sqlcipher_engine.engine)
+        if preopened_context:
+            assert row is not None
+            assert row[2] == "cancelled"
+            assert row[6] == utc_storage(NOW)
+        else:
+            assert row is None
+            authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
+            fresh_turn = uuid4()
+            admission = await sessions.open(
+                HOUSEHOLD_ID, fresh_turn, context_session_id=CONTEXT_SESSION_ID
+            )
+            assert admission.turn_id == fresh_turn
+            fresh_row = _session_row(migrated_sqlcipher_engine.engine)
+            assert fresh_row is not None
+            assert fresh_row[2] == "active"
+            assert await sessions.finish(fresh_turn) is True
+            assert await sessions.close_context() is True
+            closed_row = _session_row(migrated_sqlcipher_engine.engine)
+            assert closed_row is not None
+            assert closed_row[2] == "closed"
+    finally:
+        active = coordinator.active_turn_id()
+        if active is not None:
+            await sessions.cancel(active, "privacy")
+            if coordinator.is_current(active):
+                await coordinator.cancel(active, "privacy")
+        await factory.aclose()
+
+
 @pytest.mark.asyncio
 async def test_guest_voice_open_creates_exact_durable_active_session(
     migrated_sqlcipher_engine: _EngineFixture,
 ) -> None:
     _seed_household_and_devices(migrated_sqlcipher_engine.engine)
     clock = FakeClock(NOW)
     sessions = _sessions(migrated_sqlcipher_engine, clock)
 
     admission = await sessions.open(
         HOUSEHOLD_ID,

## docs/superpowers/specs/2026-09-21-native-session-admission-design.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-session-fence-review-before/docs/superpowers/specs/2026-09-21-native-session-admission-design.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-native-session-admission-design.md
index e69de29..07ee766 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-session-fence-review-before/docs/superpowers/specs/2026-09-21-native-session-admission-design.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-native-session-admission-design.md
@@ -0,0 +1,126 @@
+# Native session admission and deferred-wake fencing
+
+## Purpose and authority
+
+Apply the existing native privacy generation rule to actual session admission,
+including waits on both admission locks and the deferred-wake queue. This is an
+internal repair under the user's preapproval for small design changes. It grants
+no new reopening, replay, cancellation, installation or release authority.
+
+The existing linked worktree is authoritative. No Git writes, dependency changes,
+live network/listeners/browser/SSH/VPN/Reachy/provider operations, real credentials,
+installed database or commissioning are authorized. Use existing offline tools and
+private synthetic SQLCipher/native-authority fixtures. Preserve prior dirty work.
+
+## Evidence and alternatives
+
+Current `SessionManager.open` and deferred promotion call `TurnCoordinator.start`
+without native privacy checks. The coordinator publishes ACTIVE solely from its
+Python lifecycle state. Thus native closure, or closure/reopening while an open
+request waits, does not itself deny that admission. Prior native provider gateway
+checks remain necessary but do not fence the session/queue boundary.
+
+Chosen: capture the actual native permit before awaits, retain it through admission
+and queueing, and revalidate at both publication boundaries. Alternative checking
+only once before locks leaves a scheduling race. Recapturing when promoting a wake
+would grant new authority to stale intent. A permanent registry-wide closure would
+change the native reopening contract. Neither alternative is adopted.
+
+This is a connected prerequisite of operation-lifetime integration, not a substitute
+for it. The separate real AttemptRunner diagnostic (root77798, terminal exit 1)
+observed `budget_scan`, then `reservation_started`, then `attempt_terminal` with an
+actual detached runner. That remaining gap needs provider/PTT/search lifetime
+tracking; session admission alone does not claim to repair it. Stream ownership
+input additionally requires preserving suspended generator lifetime across yields.
+
+## Exact native binding
+
+`TurnCoordinator` adds optional keyword `privacy_authority: PrivacyAuthorityStore
+| None = None` and a read-only property of that name. Validate the exact native
+store type when present. `SessionManager` derives its authority from its exact
+coordinator; there is no independently configurable second store.
+
+`start(turn_id, *, privacy_permit: RoutePrivacyPermit | None = None)` validates
+an exact permit from the exact configured authority inside its existing lock,
+immediately before publishing ACTIVE. Missing, foreign, closed or stale permits
+raise `PermissionError("route_invalidated:privacy")`. With no configured authority,
+the established nonprivacy path remains available; an unexpected non-None permit
+is denied rather than ignored. Permit validation performs no IO or await.
+
+Production passes the same existing `privacy_authority` into its coordinator,
+independently of any public read availability flag. This repair does not create a
+native store in compositions that currently have none or enable privacy adapters.
+
+## Fresh admission
+
+After pure input checks, capture `capture_privacy_permit(coordinator.privacy_authority)`
+before the first manager lock await. The exact captured permit is passed to the
+configured coordinator. Preserve the legacy positional start call in nonprivacy
+composition, including existing fake wrappers.
+
+Immediately after successful awaited start, revalidate that original permit before
+publishing manager admission or context maps. No await separates this validation
+and publication. Native closure on another thread can still occur after that read;
+the linearization point is the last native read, not an atomic Python/native CAS.
+Provider-side native checks remain mandatory.
+
+Add `privacy_blocked` to `SessionRejected.reason` with `retry_after_ms=None`.
+Capture/start/publication privacy failures become this typed rejection. Existing
+HTTP non-busy rejection already maps to unavailable/503; no response schema change.
+
+## Deferred admission
+
+Eligible wake queueing captures one permit before its lock await and validates it
+again before publishing the deferred slot. Store `_deferred_privacy_permit` with
+the existing deferred request and predecessor. Non-wake transitions still return
+False without privacy capture; unchanged-authority duplicate wakes retain the
+original coalescing behavior.
+
+Promotion uses the original permit, never a refreshed one. Before-start invalidation
+clears all three deferred fields and returns None, preserving successful completion
+of the predecessor. Context-ending disposal clears the permit too. Under unchanged
+authority, current promotion priority and first-wake coalescing remain unchanged.
+
+After-start invalidation must not publish manager state. The coordinator retains
+ownership until its actual cancellation succeeds; no manual IDLE/reset is allowed.
+
+## Rejected-start cleanup ownership
+
+A private rejected-start signal carries only the exact unpublished turn identifier
+out of the manager lock. Fresh-open, explicit-promotion, and both finalization
+callers handle it after lock exit. Reuse `_spawn_operation(turn_id, "cancel", ...)`
+with a factory invoking `coordinator.cancel(turn_id, "privacy")` directly. Do not
+call manager.cancel for an unpublished turn, since its active guard skips cleanup.
+The normal path schedules retained cleanup and does not make denial wait for it.
+Existing fallback Task construction and capacity semantics remain; if manager
+retention cannot be established, await the existing coordinator cancellation outside
+the manager lock so its shielded barrier owns cleanup before returning.
+
+If caller cancellation interrupts that direct fallback before the coordinator has
+published a barrier, defer it and retry while the exact turn remains ACTIVE. Once
+the existing owner has published cancellation/failure/release, caller cancellation
+can propagate. This retains no second task set and does not bypass manager capacity.
+
+No cancellation or registry drain may execute under the manager lock, including
+with an eager task factory. Cancelled request waiters cannot cancel retained cleanup.
+Concurrent fresh opens cannot overtake the unpublished coordinator-owned turn.
+Cleanup failure preserves the coordinator's existing SAFETY_BLOCKED/restart rules
+and observed health error, never a fabricated safe release. Finalizing the original
+turn clears its own bookkeeping before dealing with rejected promotion; an invalid
+optional next wake must not change a successful predecessor result.
+
+## Verification and completion boundary
+
+- [x] Real native closed, stale, foreign and missing permit admission tests pass.
+- [x] Both lock waits and the post-start/pre-publication gap are deterministically covered.
+- [x] Deferred close/reopen never refreshes a queued permit; unchanged coalescing still works.
+- [x] Rejected-start cleanup survives waiter cancellation, task-factory/capacity faults,
+  and safety failure without publishing phantom context or deadlocking.
+- [x] Real SQL voice-session denial leaves no durable active session; production
+  wiring uses the same native store and denies actual manager opens after closure.
+- [x] Covering tests, statics, independent task/final reviews and dirty-work
+  preservation are verified before acceptance.
+
+Completion means this admission repair is accepted SOURCE/OFFLINE only. Full
+operation lifetime coverage, global privacy reconciliation, remaining owner reads,
+installed/home operation, identity consent decisions and full Phase 1 remain open.

## docs/superpowers/plans/2026-09-21-native-session-admission.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-session-fence-review-before/docs/superpowers/plans/2026-09-21-native-session-admission.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-native-session-admission.md
index e69de29..f1bb54c 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-session-fence-review-before/docs/superpowers/plans/2026-09-21-native-session-admission.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-native-session-admission.md
@@ -0,0 +1,233 @@
+# Native Session Admission Implementation Plan
+
+> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox syntax for tracking.
+
+**Goal:** Fence real fresh/deferred session admission with its original native
+privacy permit without losing actual cleanup ownership after a rejected start.
+
+**Architecture:** The exact coordinator owns the native-store binding; its exact
+manager derives that store and captures per-request permits before awaits. Existing
+retained cancellation owners clean unpublished starts outside admission locks.
+
+**Tech Stack:** Existing Python/asyncio, native privacy word, pytest, private
+SQLCipher fixtures, Ruff and mypy; no new dependencies.
+
+## Global Constraints
+
+- No Git writes, dependency changes, live network/listeners/browser/SSH/VPN/Reachy/provider operations, real credentials, installed database or commissioning are authorized.
+- Use existing offline tools and private synthetic SQLCipher/native-authority fixtures. Preserve prior dirty work.
+- Missing, foreign, closed or stale permits raise `PermissionError("route_invalidated:privacy")` at the configured coordinator boundary.
+- Add `privacy_blocked` to `SessionRejected.reason` with `retry_after_ms=None`.
+- Promotion uses the original permit, never a refreshed one.
+- No cancellation or registry drain may execute under the manager lock, including with an eager task factory.
+- Completion means this admission repair is accepted SOURCE/OFFLINE only.
+
+## Execution and ownership
+
+Baseline prefix `privacy-session-fence`, 378 prior dirty paths. Task 1 owns only
+coordinator/manager and its new direct/fault integration tests. Root Task 1B owns
+`tests/integration/test_native_session_admission_queue.py`, the complementary
+lock-wait/deferred/coalescing regression matrix from Task 1 Step 4, to execute in
+parallel without shared-file edits. It imports only the native test authority/
+coordinator helpers and existing gated Reachy fixture. Task 2 (root) owns container,
+existing production-wiring test and existing SQL voice-session test. Task 2 writes
+behavioral tests before Task 1 source changes and waits for its interface before
+production wiring. Existing prior changes are included in baseline snapshots, not
+silently replaced. Use apply_patch for manual changes. Freeze each task with the
+existing incremental artifact helper, not a whole-branch diff.
+
+### Task 1: Native fresh/deferred admission and rejected-start cleanup
+
+**Files:**
+- Modify: `apps/core/src/tuntun_core/services/sessions/turn_coordinator.py`
+- Modify: `apps/core/src/tuntun_core/services/sessions/manager.py`
+- Create: `tests/integration/test_native_session_admission.py`
+- Create (root Task 1B): `tests/integration/test_native_session_admission_queue.py`
+
+**Interfaces:**
+- Add `TurnCoordinator(..., *, privacy_authority: PrivacyAuthorityStore | None = None)`.
+- Add read-only `TurnCoordinator.privacy_authority` property.
+- Extend `start(self, turn_id: UUID, *, privacy_permit: RoutePrivacyPermit | None = None) -> None`.
+- Preserve `SessionManager(coordinator)`; it derives the exact coordinator's store.
+- Use existing `capture_privacy_permit`, `RoutePrivacyPermit.require_current`,
+  `_spawn_operation` and actual coordinator.cancel. No tracker API is introduced.
+
+- [x] **Step 1: Establish behavioral RED before production changes.**
+
+Use actual native authority and actual manager/coordinator, with fake Reachy/budget
+only. Before the new constructor exists a fixture may attach `_privacy_authority`
+to the existing exact coordinator solely to demonstrate ignored native closure;
+replace that transitional fixture with the real constructor once implemented.
+
+```python
+authority = PrivacyAuthorityStore(uuid4())
+coordinator = TurnCoordinator(budget, reachy, clock)
+coordinator._privacy_authority = authority  # RED-only setup, remove for GREEN
+manager = SessionManager(coordinator)
+authority.close_and_capture()
+with pytest.raises(SessionRejected, match="session_rejected:privacy_blocked"):
+    await manager.open(household_id, turn_id)
+assert manager.active is None
+assert coordinator.active_turn_id() is None
+```
+
+Run `.venv/bin/pytest tests/integration/test_native_session_admission.py -q --tb=short`;
+expect admission-does-not-reject failure, not an import or fixture error. Ensure any
+unexpected admitted turn is cancelled in finally so the RED itself leaves no work.
+
+- [x] **Step 2: Implement the publication fences with the existing native API.**
+
+The coordinator's in-lock last check has this logic:
+
+```python
+if self._privacy_authority is None:
+    if privacy_permit is not None:
+        raise PermissionError("route_invalidated:privacy")
+else:
+    if (type(privacy_permit) is not RoutePrivacyPermit
+            or privacy_permit.authority is not self._privacy_authority):
+        raise PermissionError("route_invalidated:privacy")
+    privacy_permit.require_current()
+self._active = turn_id
+self._state = CoordinatorState.ACTIVE
+```
+
+The manager captures before acquiring its lock and passes/rechecks that same object:
+
+```python
+permit = capture_privacy_permit(self._coordinator.privacy_authority)
+# Existing manager lock and busy/context checks remain.
+if self._coordinator.privacy_authority is None:
+    await self._coordinator.start(turn_id)
+else:
+    await self._coordinator.start(turn_id, privacy_permit=permit)
+if permit is not None:
+    permit.require_current()
+# Publish admission/context maps without an intervening await.
+```
+
+Translate only the native permission denial to typed SessionRejected. Preserve
+existing busy/safety semantics and no-authority fixture behavior. If the post-start
+check fails, raise a private `_RejectedStart(turn_id)` signal out of the lock rather
+than publishing manager state. A private helper may centralize this start/check
+sequence for fresh and deferred callers to avoid duplicated control flow.
+
+- [x] **Step 3: Retain deferred permits and own rejected-start cancellation.**
+
+Add `_deferred_privacy_permit`; clear it with both existing deferred fields. Queue
+captures before lock, checks before publication; promote never captures. A stale
+pre-start permit clears/returns None. A post-start failure clears/raises the private
+signal. Catch the signal outside the manager lock in all four callers: open,
+admit_deferred_if_safe, _finish_and_finalize, _cancel_and_finalize.
+
+The cleanup helper executes only outside that lock:
+
+```python
+try:
+    self._spawn_operation(
+        turn_id, "cancel",
+        lambda: self._coordinator.cancel(turn_id, "privacy"),
+        name=f"session_rejected_start:{turn_id}",
+    )
+except BaseException:
+    await self._coordinator.cancel(turn_id, "privacy")
+```
+
+Reuse observation/fallback ownership; contain and record cleanup failures without
+manufacturing safe release or overriding the successful predecessor result. The
+original fresh request still reports privacy_blocked. A retained cleanup task must
+not be cancellable by the original caller. Check actual behavior under repeated
+caller cancellation and operation-capacity fallback; refine helper only as required
+to preserve the coordinator's existing shielded barrier ownership.
+
+The direct fallback must defer caller cancellation while the exact coordinator turn
+is still ACTIVE and no barrier owns cleanup: retry coordinator.cancel after each
+CancelledError in that state. Once cancellation/failure/release ownership is
+published, propagate remembered caller cancellation. Do not add another task owner
+or retention set to bypass the bounded manager operation inventory. Deterministic
+capacity/both-factories-unavailable tests gate the coordinator lock, cancel the
+request repeatedly, then release the lock before awaiting the deferred cancellation.
+
+- [x] **Step 4: Exercise deterministic race/fault regressions and freeze.**
+
+Add tests with Event-gated manager/coordinator locks for capture-before-wait,
+close/reopen staleness, independently fresh request success, exact authority identity,
+missing permit, direct closed start, queue-close and queue-close/reopen for finish,
+cancel, explicit promotion and fresh-open promotion. Assert no manager context
+publication for rejected starts. Wrap the exact coordinator.start to close native
+authority synchronously after it succeeds, proving its manager's final check and
+actual retained cancellation. Exercise caller cancellation, task factory fallback,
+capacity fallback, physical safety failure, and prevention of overtaking by a new
+open. Non-wake False and unchanged first-wake coalescing remain covered.
+
+Run focused new tests while iterating; final covering command:
+`.venv/bin/pytest tests/integration/test_native_session_admission.py tests/integration/test_native_session_admission_queue.py tests/integration/test_session_exclusivity.py tests/integration/test_turn_cancellation.py tests/integration/test_turn_lifecycle.py -q --tb=short`.
+Run Ruff check/format on all four files and strict mypy on both changed sources.
+Write `.superpowers/sdd/privacy-session-fence-task-1-report.md` with exact RED/GREEN,
+commands, terminal output, changed paths and concerns. No commit. Freeze source for
+an independent task review using the unique task-1-v1 packet.
+
+### Task 2: Real production binding and SQL session boundary
+
+**Files:**
+- Modify: `apps/core/src/tuntun_core/bootstrap/container.py`
+- Modify: `tests/integration/identity/test_production_container_wiring.py`
+- Modify: `tests/integration/test_live_voice_sql_sessions.py`
+
+**Interfaces:** Task 1 exact optional coordinator authority, derived manager store,
+typed native denial; existing `_build_privacy_enabled_production` fixture and real
+SQL-backed GuestVoiceSessionService factory.
+
+- [x] **Step 1: Add actual production and durable behavioral RED.**
+
+In the existing private production-container fixture, native-close the exact
+production.privacy_post_response.authority then call the actual session manager;
+assert privacy_blocked and no active coordinator turn. Do not replace manager/start
+or native word with mocks. Release an unexpectedly admitted turn in finally.
+
+In the actual SQL voice fixture, bind real authority, close it before Guest open,
+assert rejection and query real durable session storage to prove no active session
+survives and no manager admission/context is published. Inspect SQL session factory
+ordering: if durable creation precedes manager admission, verify existing cleanup's
+actual terminal state rather than asserting that no row was ever inserted.
+
+Run the named new tests before Task 1 production changes. Record behavior failure.
+
+- [x] **Step 2: Pass the actual native authority to the actual coordinator.**
+
+```python
+turn_coordinator = TurnCoordinator(
+    core.budget_guard,
+    reachy_runtime,
+    clock,
+    privacy_authority=privacy_authority,
+)
+```
+
+Assert object identity between coordinator property and the already shared native
+store. Preserve None when the existing composition has no native authority; do not
+enable adapters or change creation/start order. Add foreign/missing/stale native
+coverage via Task 1, and real Guest SQL failed-open/reopen/fresh-context coverage
+here. No live transport/credentials.
+
+- [x] **Step 3: Cover, freeze and independently review.**
+
+Run `.venv/bin/pytest tests/integration/identity/test_production_container_wiring.py tests/integration/test_live_voice_sql_sessions.py tests/integration/test_installed_guest_context_lifecycle.py -q --tb=short` plus Ruff check/format for three files and strict container mypy.
+Write `.superpowers/sdd/privacy-session-fence-task-2-report.md`, freeze task-2-v1,
+and obtain independent spec/quality review. No commit.
+
+### Task 3: Integrated verification and acceptance
+
+**Files:** This spec/plan, ignored verification/review/checkpoint artifacts, existing
+progress ledger and outer recovery handoff. No new product scope.
+
+- [x] Run combined all Task 1/2 suites plus `tests/integration/api/test_guest_bootstrap.py`,
+  `tests/unit/poc/test_openai_poc_voice.py`, `tests/integration/providers/test_native_privacy_routes.py`,
+  `tests/e2e/test_privacy_interrupt.py`, and `tests/integration/budget/test_turn_cancellation_drain.py`.
+  Persist JUnit; inspect terminal command result and test counts. Run all seven-file
+  Ruff/format, three-source strict mypy and diff check.
+- [x] Resolve each task-review finding and unchanged-owner obligation; obtain fresh
+  integrated review of exact seven-source/test plus two-doc incremental packet.
+- [x] Verify all accepted hashes and 378-path baseline preservation; only planned
+  overlaps may differ. HEAD/index remain unchanged. Close acceptance checkboxes only
+  after evidence, record source/offline scope, leave the full Phase 1 goal active.
