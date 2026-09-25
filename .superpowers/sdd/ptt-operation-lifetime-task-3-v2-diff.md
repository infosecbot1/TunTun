# ptt-operation-lifetime incremental review task-3-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/services/poc/ptt_execution.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/poc/ptt_execution.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/poc/ptt_execution.py
index e69de29..2775d22 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/poc/ptt_execution.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/poc/ptt_execution.py
@@ -0,0 +1,240 @@
+"""Same-task PTT preparation and resource close, outside session finalization."""
+
+from __future__ import annotations
+
+import asyncio
+import math
+from collections.abc import Awaitable, Callable
+from dataclasses import dataclass
+from enum import StrEnum
+from inspect import isawaitable
+from typing import Protocol, cast
+from uuid import UUID
+
+from tuntun_core.services.privacy.operation_lifetime import (
+    CoverageFaultCode,
+    OperationAttachments,
+    PrivacyOperationTracker,
+    TurnBinding,
+)
+from tuntun_core.services.sessions.turn_coordinator import PttCleanupRegistration
+
+from .deadlines import _capture_asyncio_future
+from .operation_tasks import _create_attached_task
+
+
+class _PhaseState(StrEnum):
+    FACTORY = "factory"
+    READY = "ready"
+    RUNNING = "running"
+    CLOSING = "closing"
+    CLOSED = "closed"
+
+
+class PttCleanupTarget(Protocol):
+    def request_operation_cleanup(self, *, turn_id: UUID, triggered_at: float) -> None: ...
+
+
+@dataclass(frozen=True, slots=True)
+class ExecutionCloseReport:
+    complete: bool
+    error: BaseException | None
+    cancellation: asyncio.CancelledError | None
+    seal_requested: bool
+
+
+class PttExecutionPhase:
+    def __init__(
+        self,
+        *,
+        tracker: PrivacyOperationTracker,
+        binding: TurnBinding,
+        register_cleanup: Callable[[Callable[[float], None]], PttCleanupRegistration],
+    ) -> None:
+        if type(tracker) is not PrivacyOperationTracker or not callable(register_cleanup):
+            raise TypeError("ptt_execution_dependencies")
+        self._loop = asyncio.get_running_loop()
+        self._owner = asyncio.current_task()
+        self._state = _PhaseState.FACTORY
+        self._transport_close: Callable[[], Awaitable[None]] | None = None
+        self._supervisor: PttCleanupTarget | None = None
+        self._requested_at: float | None = None
+        self._report: ExecutionCloseReport | None = None
+        self._lease = tracker.enter(binding)
+        registration: PttCleanupRegistration | None = None
+        try:
+            registration = register_cleanup(self._request_cleanup)
+            if (
+                type(registration) is not PttCleanupRegistration
+                or registration.binding is not binding
+            ):
+                raise RuntimeError("ptt_execution_registration")
+            self._registration = registration
+            self._turn_id = registration.turn_id
+            self._lease.require_active()
+        except BaseException:
+            tracker.coverage_failed(code=CoverageFaultCode.CLEANUP_REQUEST_FAILED)
+            if type(registration) is PttCleanupRegistration and registration.binding is binding:
+                registration.dispose()
+            self._lease.finish_body()
+            raise
+
+    @property
+    def attachments(self) -> OperationAttachments:
+        return self._lease.attachments
+
+    def _require_owner(self) -> None:
+        if (
+            asyncio.get_running_loop() is not self._loop
+            or asyncio.current_task() is not self._owner
+        ):
+            raise RuntimeError("ptt_execution_owner")
+
+    def install_transport(self, close: Callable[[], Awaitable[None]]) -> None:
+        self._require_owner()
+        if self._state is not _PhaseState.FACTORY or self._transport_close is not None:
+            raise RuntimeError("ptt_execution_state")
+        if not callable(close):
+            raise TypeError("ptt_execution_transport")
+        self._transport_close = close
+
+    def ready(self) -> None:
+        self._require_owner()
+        if self._state is not _PhaseState.FACTORY or self._transport_close is None:
+            raise RuntimeError("ptt_execution_state")
+        self._state = _PhaseState.READY
+
+    def begin_execution(self) -> None:
+        self._require_owner()
+        if self._state is not _PhaseState.READY:
+            raise RuntimeError("ptt_execution_state")
+        self._state = _PhaseState.RUNNING
+
+    def bind_supervisor(self, *, turn_id: UUID, supervisor: PttCleanupTarget) -> None:
+        self._require_owner()
+        if (
+            self._state is not _PhaseState.RUNNING
+            or self._supervisor is not None
+            or type(turn_id) is not UUID
+            or turn_id != self._turn_id
+            or not callable(getattr(supervisor, "request_operation_cleanup", None))
+        ):
+            raise RuntimeError("ptt_execution_supervisor")
+        self._supervisor = supervisor
+        if self._requested_at is not None:
+            self._deliver_request()
+
+    def _request_cleanup(self, triggered_at: float) -> None:
+        if asyncio.get_running_loop() is not self._loop:
+            raise RuntimeError("ptt_execution_affinity")
+        if type(triggered_at) is not float or not math.isfinite(triggered_at):
+            raise ValueError("ptt_execution_timestamp")
+        if self._state is _PhaseState.CLOSED or self._requested_at is not None:
+            return
+        self._requested_at = triggered_at
+        if self._supervisor is not None:
+            self._deliver_request()
+
+    def _deliver_request(self) -> None:
+        assert self._supervisor is not None and self._requested_at is not None
+        try:
+            request = cast(Callable[..., object], self._supervisor.request_operation_cleanup)
+            result = request(turn_id=self._turn_id, triggered_at=self._requested_at)
+            if result is not None:
+                raise RuntimeError("ptt_execution_request_invalid")
+        except BaseException:
+            self.attachments.coverage_failed(code=CoverageFaultCode.CLEANUP_REQUEST_FAILED)
+            raise
+
+    async def _close_transport(self) -> None:
+        close = self._transport_close
+        if close is None:
+            return
+        candidate = cast(Callable[[], object], close)()
+        if not isawaitable(candidate):
+            raise TypeError("ptt_execution_close_invalid")
+        if isinstance(candidate, asyncio.Future):
+            try:
+                self.attachments.retain(candidate)
+            except BaseException:
+                self.attachments.coverage_failed(code=CoverageFaultCode.ATTACHMENT_FAILED)
+            outcome = await _capture_asyncio_future(candidate)
+            if outcome.error is not None:
+                raise outcome.error
+            result = outcome.value
+        else:
+            result = await candidate
+        if result is not None:
+            raise RuntimeError("ptt_execution_close_invalid")
+
+    async def _close_transport_outcome(self) -> BaseException | None:
+        # Scalar exceptions must be captured before reaching asyncio.Task's
+        # special SystemExit/KeyboardInterrupt handling and stopping the loop.
+        try:
+            await self._close_transport()
+        except BaseException as error:
+            return error
+        return None
+
+    async def close_execution(self) -> ExecutionCloseReport:
+        self._require_owner()
+        if self._report is not None:
+            return self._report
+        if self._state is _PhaseState.CLOSING:
+            raise RuntimeError("ptt_execution_state")
+        self._state = _PhaseState.CLOSING
+        complete = False
+        error: BaseException | None = None
+        cancellation: asyncio.CancelledError | None = None
+        try:
+            operation = self._close_transport_outcome()
+            try:
+                close_task = _create_attached_task(
+                    operation,
+                    operation_attachments=self.attachments,
+                    name="ptt-execution-transport-close",
+                )
+            except BaseException as creation_error:
+                operation.close()
+                error = creation_error
+                if isinstance(creation_error, asyncio.CancelledError):
+                    cancellation = creation_error
+                try:
+                    await self._close_transport()
+                    complete = True
+                except BaseException as fallback_error:
+                    if isinstance(fallback_error, asyncio.CancelledError) and cancellation is None:
+                        cancellation = fallback_error
+            else:
+                while not asyncio.Future.done(close_task):
+                    try:
+                        await asyncio.shield(close_task)
+                    except asyncio.CancelledError as caught:
+                        if (
+                            self._owner is not None
+                            and self._owner.cancelling()
+                            and cancellation is None
+                        ):
+                            cancellation = caught
+                    except BaseException:
+                        pass
+                try:
+                    error = asyncio.Future.result(close_task)
+                    complete = error is None
+                except BaseException as close_error:
+                    error = close_error
+        finally:
+            if not complete:
+                self.attachments.coverage_failed(code=CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
+            sealed = self._registration.dispose()
+            self._lease.finish_body()
+            self._supervisor = None
+            self._transport_close = None
+            self._state = _PhaseState.CLOSED
+            self._report = ExecutionCloseReport(complete, error, cancellation, sealed)
+        return self._report
+
+    def require_closed(self) -> ExecutionCloseReport:
+        if asyncio.get_running_loop() is not self._loop or self._report is None:
+            raise RuntimeError("ptt_execution_not_closed")
+        return self._report

## apps/core/src/tuntun_core/services/sessions/manager.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/sessions/manager.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/sessions/manager.py
index fa5117d..f658cf2 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/sessions/manager.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/sessions/manager.py
@@ -2,26 +2,28 @@ from __future__ import annotations
 
 import asyncio
 from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine
 from contextlib import asynccontextmanager
 from dataclasses import dataclass
 from typing import Any, Literal, TypeVar
 from uuid import UUID
 
 from tuntun_core.domain.conversation import Transition
 from tuntun_core.services.personalized_turn_context import ActiveSessionContext
+from tuntun_core.services.privacy.operation_lifetime import TurnBinding
 from tuntun_core.services.providers.privacy_admission import (
     RoutePrivacyPermit,
     capture_privacy_permit,
 )
 from tuntun_core.services.sessions.turn_coordinator import (
     CoordinatorState,
+    PttCleanupRegistration,
     TurnCoordinator,
 )
 
 _OperationResultT = TypeVar("_OperationResultT")
 _OperationKind = Literal["finish", "cancel"]
 _MAX_RETAINED_OPERATIONS = 4
 
 
 @dataclass(frozen=True, slots=True)
 class SessionAdmission:
@@ -201,20 +203,25 @@ class SessionManager:
                 self._turn_context_sessions[turn_id] = context_id
                 self._known_context_sessions.add(context_id)
                 self._context_session_households[context_id] = household_id
                 if one_turn_context:
                     self._one_turn_context_turns.add(turn_id)
                 return admission
         except _RejectedStart as rejected:
             await self._cleanup_rejected_start(rejected.turn_id)
             raise self._privacy_rejection() from None
 
+    def register_ptt_cleanup(
+        self, binding: TurnBinding, request: Callable[[float], None]
+    ) -> PttCleanupRegistration:
+        return self._coordinator.register_ptt_cleanup(binding, request)
+
     async def finish(self, turn_id: UUID) -> bool:
         _require_uuid(turn_id, name="turn_id")
         self._coordinator.require_operation_join_allowed(turn_id)
         cancellation = self._operations.get((turn_id, "cancel"))
         if cancellation is not None:
             await asyncio.shield(cancellation)
             return False
         operation = self._operations.get((turn_id, "finish"))
         if operation is None:
             fallback = False

## apps/core/src/tuntun_core/services/sessions/turn_coordinator.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/sessions/turn_coordinator.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/sessions/turn_coordinator.py
index 3177c76..8f26eeb 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/apps/core/src/tuntun_core/services/sessions/turn_coordinator.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/sessions/turn_coordinator.py
@@ -10,29 +10,31 @@ from datetime import datetime
 from enum import StrEnum
 from typing import Any, Protocol, TypeVar
 from uuid import UUID
 
 from tuntun_contracts.budget import BudgetReconciliationRequest, TransportProof
 from tuntun_contracts.ports import BudgetPort, ClockPort, ReachyPort
 from tuntun_contracts.reachy import SafetyReceipt
 from tuntun_core.domain.offline import ConsentChallenge, OfflineMatch
 from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
 from tuntun_core.services.privacy.operation_lifetime import (
+    CoverageFaultCode,
     PrivacyOperationTracker,
     TurnBinding,
     TurnDrain,
 )
 from tuntun_core.services.providers.privacy_admission import RoutePrivacyPermit
 
 _TaskResultT = TypeVar("_TaskResultT")
 _MAX_TRACKED_ATTEMPTS = 8
 _CONSENT_RESPONSE_REQUIRED = "active_consent_challenge_response_required"
+_PTT_CLEANUP_KEY = object()
 _CANCELLATION_REASONS = frozenset(
     {
         "cancel",
         "disconnect",
         "physical_stop",
         "privacy",
         "privacy_shield",
         "shutdown",
         "stop",
         "timeout",
@@ -58,20 +60,74 @@ class SafetyBlockedRecord:
     reason: str
     attempts: int
     failure_codes: tuple[str, ...]
     observed_at: datetime | None
 
 
 class SafetyBlockedError(RuntimeError):
     """The active turn cannot be released without a verified safety recovery."""
 
 
+class PttCleanupRegistration:
+    """Identity-bound synchronous request; disposal never ends an operation body."""
+
+    def __init__(
+        self,
+        key: object,
+        coordinator: TurnCoordinator,
+        binding: TurnBinding,
+        turn_id: UUID,
+        request: Callable[[float], None],
+    ) -> None:
+        if key is not _PTT_CLEANUP_KEY:
+            raise TypeError("ptt_cleanup_private_registration")
+        self._coordinator = coordinator
+        self._binding = binding
+        self._turn_id = turn_id
+        self._request: Callable[[float], None] | None = request
+        self._loop = asyncio.get_running_loop()
+        self._sealed = False
+        self._delivered = False
+        self._disposed = False
+
+    @property
+    def binding(self) -> TurnBinding:
+        return self._binding
+
+    @property
+    def turn_id(self) -> UUID:
+        return self._turn_id
+
+    def _affinity(self) -> None:
+        if asyncio.get_running_loop() is not self._loop:
+            raise RuntimeError("ptt_cleanup_affinity")
+
+    def dispose(self) -> bool:
+        self._affinity()
+        if self._coordinator._ptt_cleanup is self:
+            self._coordinator._ptt_cleanup = None
+        self._disposed = True
+        self._request = None
+        return self._sealed
+
+    def _deliver(self, *, triggered_at: float) -> None:
+        self._affinity()
+        if self._disposed or self._delivered:
+            return
+        if not self._sealed or self._coordinator._ptt_cleanup is not self:
+            raise RuntimeError("ptt_cleanup_binding")
+        self._delivered = True
+        request, self._request = self._request, None
+        if request is None or request(triggered_at) is not None:
+            raise RuntimeError("ptt_cleanup_request_invalid")
+
+
 @dataclass(frozen=True, slots=True)
 class OfflineCompleted:
     turn_id: UUID
     local_outcome: object
 
 
 @dataclass(frozen=True, slots=True)
 class CloudCandidate:
     turn_id: UUID
     wav_bytes: bytes
@@ -230,20 +286,22 @@ class TurnCoordinator:
             or operations.authority is not privacy_authority
         ):
             raise TypeError("operation_privacy_authority_mismatch")
         self._budget = budget
         self._reachy = reachy
         self._clock = clock
         self._privacy_authority = privacy_authority
         self._operations = operations
         self._operation_binding: TurnBinding | None = None
         self._operation_drain: TurnDrain | None = None
+        self._ptt_cleanup: PttCleanupRegistration | None = None
+        self._sealed_ptt_cleanup: PttCleanupRegistration | None = None
         self._health = health or CancellationHealthRecorder()
         self._owner_recovery = owner_recovery
         self._safety_retry_limit = safety_retry_limit
         self._safety_attempt_timeout = float(safety_attempt_timeout)
         self._tracked_join_timeout = float(tracked_join_timeout)
         self._reconciliation_timeout = float(reconciliation_timeout)
 
         self._active: UUID | None = None
         self._state = CoordinatorState.IDLE
         self._tasks: dict[UUID, set[asyncio.Task[Any]]] = defaultdict(set)
@@ -460,27 +518,54 @@ class TurnCoordinator:
         )
         async with self._lock:
             if self._process_restart_required:
                 raise SafetyBlockedError("turn_safety_blocked:process_restart_required")
             if turn_id != self._active or self._state is not CoordinatorState.SAFETY_BLOCKED:
                 raise RuntimeError("turn is not safety blocked")
             self._state = CoordinatorState.CANCELLING
             barrier = self._create_barrier(turn_id, "verified_owner_recovery")
         await asyncio.shield(barrier)
 
+    def register_ptt_cleanup(
+        self, binding: TurnBinding, request: Callable[[float], None]
+    ) -> PttCleanupRegistration:
+        if (
+            self._operations is None
+            or type(binding) is not TurnBinding
+            or binding is not self._operation_binding
+            or self._active is None
+            or self._state is not CoordinatorState.ACTIVE
+            or self._operation_drain is not None
+        ):
+            raise RuntimeError("ptt_cleanup_binding")
+        if not callable(request):
+            raise TypeError("ptt_cleanup_request_required")
+        # Validate the opaque binding and owner loop without joining any requester.
+        self._operations.require_not_joining(binding, None)
+        if self._ptt_cleanup is not None:
+            raise RuntimeError("ptt_cleanup_registered")
+        registration = PttCleanupRegistration(
+            _PTT_CLEANUP_KEY, self, binding, self._active, request
+        )
+        self._ptt_cleanup = registration
+        return registration
+
     def _seal_operations(self) -> None:
         if self._operations is None:
             return
         binding = self._operation_binding
         if binding is None:
             raise RuntimeError("operation_turn_binding_missing")
         self._operation_drain = self._operations.seal_turn(binding)
+        self._sealed_ptt_cleanup = self._ptt_cleanup
+        if self._sealed_ptt_cleanup is not None:
+            self._sealed_ptt_cleanup._sealed = True
 
     def _require_registration_open(self, turn_id: UUID) -> None:
         if turn_id != self._active or self._state is CoordinatorState.IDLE:
             raise RuntimeError("stale turn")
         if self._state is not CoordinatorState.ACTIVE or turn_id in self._cancelling:
             raise RuntimeError("turn cancellation in progress")
 
     def _create_barrier(self, turn_id: UUID, reason: str) -> asyncio.Task[None]:
         try:
             barrier = self._spawn_owned(
@@ -585,20 +670,29 @@ class TurnCoordinator:
                 return_when=asyncio.FIRST_COMPLETED,
             )
             if first_reachy_attempt_started not in started_or_safety_done:
                 first_reachy_attempt_started.cancel()
                 self._process_restart_required = True
                 failure_codes = ("reachy_safety_factory_unavailable",)
                 with suppress(BaseException):
                     await asyncio.shield(safety)
                 raise SafetyBlockedError("turn_safety_blocked:process_restart_required")
 
+            registration = self._sealed_ptt_cleanup
+            if registration is not None:
+                try:
+                    registration._deliver(triggered_at=asyncio.get_running_loop().time())
+                except BaseException:
+                    assert self._operations is not None
+                    self._operations.coverage_failed(code=CoverageFaultCode.CLEANUP_REQUEST_FAILED)
+                    failure_codes = (*failure_codes, "ptt_cleanup:request_failed")
+
             for task in tasks:
                 task.cancel()
             task_join = self._retain_background(
                 self._spawn_owned(
                     lambda: self._join_tracked(turn_id, tasks),
                     name=f"tracked_task_join:{turn_id}",
                 )
             )
 
             try:
@@ -839,20 +933,23 @@ class TurnCoordinator:
         return await self._reachy.stop_all(turn_id)
 
     def _release_turn(self, turn_id: UUID) -> None:
         if self._operations is not None:
             binding = self._operation_binding
             if binding is None:
                 raise RuntimeError("operation_turn_binding_missing")
             self._operations.retire_turn(binding)
             self._operation_binding = None
             self._operation_drain = None
+        if self._ptt_cleanup is not None:
+            self._ptt_cleanup.dispose()
+        self._sealed_ptt_cleanup = None
         self._active = None
         self._state = CoordinatorState.IDLE
         self._safety_blocked_record = None
         self._process_restart_required = False
         self._tasks.pop(turn_id, None)
         self._attempts.pop(turn_id, None)
         self._reconciliation_proofs.pop(turn_id, None)
         self._reconciliation_tasks.pop(turn_id, None)
 
     def _latch_barrier_failure(

## tests/integration/test_ptt_execution_lifetime.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/integration/test_ptt_execution_lifetime.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_ptt_execution_lifetime.py
index e69de29..5d0ba78 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-operation-lifetime-review-before/tests/integration/test_ptt_execution_lifetime.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_ptt_execution_lifetime.py
@@ -0,0 +1,826 @@
+from __future__ import annotations
+
+import asyncio
+from contextlib import contextmanager
+from uuid import uuid4
+
+import pytest
+from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker, TurnDrain
+from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, SafetyBlockedError
+
+from tests.integration.test_provider_operation_drain import _composition, _event
+
+
+@contextmanager
+def _close_task_factory(eager: bool):
+    loop = asyncio.get_running_loop()
+    previous = loop.get_task_factory()
+    loop.set_task_factory(asyncio.eager_task_factory if eager else None)
+    try:
+        yield
+    finally:
+        loop.set_task_factory(previous)
+
+
+@pytest.mark.parametrize("eager", (False, True))
+@pytest.mark.parametrize("future_close", (False, True))
+@pytest.mark.parametrize("error_type", (SystemExit, KeyboardInterrupt))
+def test_execution_phase_scalar_close_stays_inside_runner(
+    eager: bool, future_close: bool, error_type: type[BaseException]
+) -> None:
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    error = error_type("synthetic scalar close")
+    progress: list[str] = []
+
+    async def caller() -> None:
+        tracker, budget, reachy, coordinator, sessions = _composition()
+        household, turn = uuid4(), uuid4()
+        await sessions.open(household, turn)
+        binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+        phase = PttExecutionPhase(
+            tracker=tracker,
+            binding=binding,
+            register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
+        )
+
+        async def coroutine_close() -> None:
+            raise error
+
+        source = asyncio.get_running_loop().create_future()
+
+        def original_future_close():
+            asyncio.get_running_loop().call_soon(source.set_exception, error)
+            return source
+
+        phase.install_transport(original_future_close if future_close else coroutine_close)
+        phase.ready()
+        phase.begin_execution()
+        with _close_task_factory(eager):
+            report = await phase.close_execution()
+        assert report.error is error
+        assert not report.complete and report.cancellation is None
+        assert phase.require_closed() is report
+        assert await phase.close_execution() is report
+        assert tracker._fault is not None and not tracker._entries
+        progress.append("report")
+        with pytest.raises(SafetyBlockedError):
+            await sessions.cancel(turn, "cancel")
+        assert reachy.stopped_turns == [turn]
+        assert not budget.reconciliations
+        assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+        progress.append("remaining caller cleanup")
+
+    escaped = None
+    try:
+        asyncio.run(caller())
+    except BaseException as caught:
+        escaped = caught
+    assert escaped is None, f"close escaped asyncio.run: {escaped!r}; progress={progress}"
+    assert progress == ["report", "remaining caller cleanup"]
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("creation_cancelled", (False, True))
+async def test_execution_phase_note_hook_cannot_replace_creation_error(
+    creation_cancelled: bool,
+) -> None:
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    hook_calls: list[str] = []
+
+    class CreationError(RuntimeError):
+        def add_note(self, note: str) -> None:
+            hook_calls.append(note)
+            raise RuntimeError("synthetic note hook failure")
+
+    class CreationCancelled(asyncio.CancelledError):
+        def add_note(self, note: str) -> None:
+            hook_calls.append(note)
+            raise RuntimeError("synthetic note hook failure")
+
+    tracker, budget, reachy, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    phase = PttExecutionPhase(
+        tracker=tracker,
+        binding=binding,
+        register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
+    )
+    error = CreationCancelled("creation cancelled") if creation_cancelled else CreationError()
+    fallback_error = RuntimeError("synthetic fallback failure")
+    owners = []
+    creations = []
+
+    async def close() -> None:
+        owners.append(asyncio.current_task())
+        raise fallback_error
+
+    def reject(loop, coroutine, **kwargs):
+        creations.append(coroutine)
+        raise error
+
+    phase.install_transport(close)
+    loop = asyncio.get_running_loop()
+    previous = loop.get_task_factory()
+    loop.set_task_factory(reject)
+    try:
+        report = await phase.close_execution()
+    finally:
+        loop.set_task_factory(previous)
+    assert not hook_calls
+    assert report.error is error and not report.complete
+    assert report.cancellation is (error if creation_cancelled else None)
+    assert phase.require_closed() is report
+    assert await phase.close_execution() is report
+    assert owners == [asyncio.current_task()]
+    assert len(creations) == 1 and creations[0].cr_frame is None
+    assert tracker._fault is not None and not tracker._entries
+    with pytest.raises(SafetyBlockedError):
+        await sessions.cancel(turn, "cancel")
+    assert reachy.stopped_turns == [turn]
+    assert not budget.reconciliations
+    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+
+
+@pytest.mark.asyncio
+async def test_cleanup_registration_runs_after_reachy_before_tracked_cancel() -> None:
+    tracker, budget, reachy, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    lease = tracker.enter(binding)
+    started, cancelled, requested = asyncio.Event(), asyncio.Event(), asyncio.Event()
+    observations: list[tuple[bool, bool, float]] = []
+
+    async def child() -> None:
+        started.set()
+        try:
+            await asyncio.Event().wait()
+        finally:
+            cancelled.set()
+
+    def request(triggered_at: float) -> None:
+        observations.append((reachy.stopped_turns == [turn], cancelled.is_set(), triggered_at))
+        requested.set()
+
+    registration = sessions.register_ptt_cleanup(binding, request)
+    tracked = asyncio.create_task(child())
+    coordinator.track_task(turn, tracked)
+    completion = None
+    try:
+        await _event(started)
+        completion = asyncio.create_task(sessions.cancel(turn, "privacy"))
+        await _event(requested)
+        assert observations[0][:2] == (True, False)
+        assert len(observations) == 1
+        assert observations[0][2] <= asyncio.get_running_loop().time()
+        assert not budget.reconciliations
+        assert registration.dispose() is True
+        assert registration.dispose() is True
+        lease.finish_body()
+        await completion
+        assert coordinator.state is CoordinatorState.IDLE
+        assert len(budget.reconciliations) == 1
+    finally:
+        registration.dispose()
+        lease.finish_body()
+        tracked.cancel()
+        async with asyncio.timeout(5):
+            await asyncio.gather(
+                tracked, *(() if completion is None else (completion,)), return_exceptions=True
+            )
+
+
+@pytest.mark.asyncio
+async def test_cleanup_registration_disposed_before_normal_finish_is_not_called() -> None:
+    tracker, budget, _, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    requested: list[float] = []
+    registration = sessions.register_ptt_cleanup(binding, requested.append)
+    assert registration.binding is binding
+    assert registration.turn_id == turn
+    assert registration.dispose() is False
+    assert await sessions.finish(turn)
+    assert not requested
+    assert coordinator.state is CoordinatorState.IDLE
+    assert len(budget.reconciliations) == 1
+    assert registration.dispose() is False
+
+
+@pytest.mark.asyncio
+async def test_cleanup_registration_rejects_foreign_duplicate_and_stale_binding() -> None:
+    tracker, _, _, _, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    foreign = PrivacyOperationTracker(None).admit_turn(
+        household_id=household, turn_id=turn, permit=None
+    )
+    with pytest.raises(RuntimeError, match="ptt_cleanup_binding"):
+        sessions.register_ptt_cleanup(foreign, lambda _: None)
+    old = sessions.register_ptt_cleanup(binding, lambda _: None)
+    with pytest.raises(RuntimeError, match="ptt_cleanup_registered"):
+        sessions.register_ptt_cleanup(binding, lambda _: None)
+    old.dispose()
+    requested: list[float] = []
+    current = sessions.register_ptt_cleanup(binding, requested.append)
+    old.dispose()
+    await sessions.cancel(turn, "privacy")
+    assert len(requested) == 1
+    assert current.dispose() is True
+    with pytest.raises(RuntimeError, match="ptt_cleanup_binding"):
+        sessions.register_ptt_cleanup(binding, lambda _: None)
+
+
+@pytest.mark.asyncio
+async def test_cleanup_registration_failure_preserves_safety_but_blocks_budget() -> None:
+    tracker, budget, reachy, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+
+    def request(_: float) -> None:
+        raise RuntimeError("synthetic cleanup request failure")
+
+    registration = sessions.register_ptt_cleanup(binding, request)
+    with pytest.raises(SafetyBlockedError):
+        await sessions.cancel(turn, "privacy")
+    assert reachy.stopped_turns == [turn]
+    assert not budget.reconciliations
+    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+    assert tracker._fault is not None
+    assert "ptt_cleanup:request_failed" in coordinator.safety_blocked_record.failure_codes
+    assert registration.dispose() is True
+
+
+@pytest.mark.asyncio
+async def test_cleanup_registration_sealed_before_disposal_never_replays() -> None:
+    tracker, _, _, _, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    requested: list[float] = []
+    registration = sessions.register_ptt_cleanup(binding, requested.append)
+    completion = asyncio.create_task(sessions.cancel(turn, "privacy"))
+    await _event(sessions._coordinator.cancel_started)
+    assert registration.dispose() is True
+    with pytest.raises(RuntimeError):
+        sessions.register_ptt_cleanup(binding, requested.append)
+    await completion
+    assert not requested
+
+
+@pytest.mark.asyncio
+async def test_execution_phase_holds_real_session_until_transport_close() -> None:
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    tracker, budget, _, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    phase = PttExecutionPhase(
+        tracker=tracker,
+        binding=binding,
+        register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
+    )
+    entered, release = asyncio.Event(), asyncio.Event()
+    close_calls = 0
+
+    async def close() -> None:
+        nonlocal close_calls
+        close_calls += 1
+        entered.set()
+        await release.wait()
+
+    phase.install_transport(close)
+    phase.ready()
+    phase.begin_execution()
+
+    async def cancel_while_closing() -> None:
+        await _event(entered)
+        cancelling = asyncio.create_task(sessions.cancel(turn, "privacy"))
+        try:
+            await _event(coordinator.cancel_started)
+            assert not budget.reconciliations
+            assert not cancelling.done()
+        finally:
+            release.set()
+        await cancelling
+
+    cancelling = asyncio.create_task(cancel_while_closing())
+    try:
+        report = await phase.close_execution()
+        await cancelling
+        assert report.complete and report.seal_requested
+        assert report.error is None and report.cancellation is None
+        assert phase.require_closed() is report
+        assert await phase.close_execution() is report
+        assert close_calls == 1
+        assert len(budget.reconciliations) == 1
+        assert coordinator.state is CoordinatorState.IDLE
+    finally:
+        release.set()
+        await asyncio.gather(cancelling, return_exceptions=True)
+
+
+@pytest.mark.asyncio
+async def test_execution_phase_rejects_wrong_task_and_repeated_begin() -> None:
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    tracker, _, _, _, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    phase = PttExecutionPhase(
+        tracker=tracker,
+        binding=binding,
+        register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
+    )
+
+    async def close() -> None:
+        return None
+
+    phase.install_transport(close)
+    phase.ready()
+
+    async def foreign() -> None:
+        with pytest.raises(RuntimeError, match="ptt_execution_owner"):
+            phase.begin_execution()
+
+    await asyncio.create_task(foreign())
+    phase.begin_execution()
+    with pytest.raises(RuntimeError, match="ptt_execution_state"):
+        phase.begin_execution()
+    assert (await phase.close_execution()).complete
+    assert await sessions.finish(turn)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("eager", (False, True))
+async def test_execution_phase_close_report_preserves_repeated_cancellation(eager: bool) -> None:
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    tracker, _, _, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    entered, released, observed = asyncio.Event(), asyncio.Event(), asyncio.Event()
+    close_count = 0
+
+    async def caller():
+        phase = PttExecutionPhase(
+            tracker=tracker,
+            binding=binding,
+            register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
+        )
+
+        async def close() -> None:
+            nonlocal close_count
+            close_count += 1
+            entered.set()
+            await released.wait()
+
+        phase.install_transport(close)
+        phase.ready()
+        phase.begin_execution()
+        with _close_task_factory(eager):
+            report = await phase.close_execution()
+        observed.set()
+        await sessions.cancel(turn, "cancel")
+        return report
+
+    task = asyncio.create_task(caller())
+    try:
+        await _event(entered)
+        task.cancel("first")
+        task.cancel("second")
+        assert not observed.is_set()
+        released.set()
+        report = await task
+        assert report.complete
+        assert isinstance(report.cancellation, asyncio.CancelledError)
+        assert report.cancellation.args == ("first",)
+        assert close_count == 1
+        assert coordinator.state is CoordinatorState.IDLE
+    finally:
+        released.set()
+        await asyncio.gather(task, return_exceptions=True)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("eager", (False, True))
+@pytest.mark.parametrize("error_type", (None, RuntimeError, asyncio.CancelledError))
+async def test_execution_phase_retains_original_future_close(
+    eager: bool, error_type: type[BaseException] | None
+) -> None:
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    tracker, budget, _, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    phase = PttExecutionPhase(
+        tracker=tracker,
+        binding=binding,
+        register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
+    )
+    source = asyncio.get_running_loop().create_future()
+    entered = asyncio.Event()
+    error = error_type("original future error") if error_type is not None else None
+    close_calls = 0
+
+    def close():
+        nonlocal close_calls
+        close_calls += 1
+        entered.set()
+        return source
+
+    phase.install_transport(close)
+    phase.ready()
+    phase.begin_execution()
+
+    async def observe_and_complete() -> None:
+        try:
+            await _event(entered)
+            entry = next(iter(tracker._entries.values()))
+            assert entry.body_open
+            assert entry.retained[id(source)].future is source
+            assert not source.done() and not budget.reconciliations
+        finally:
+            if not source.done():
+                if error is None:
+                    source.set_result(None)
+                else:
+                    source.set_exception(error)
+
+    observer = asyncio.create_task(observe_and_complete())
+    try:
+        with _close_task_factory(eager):
+            report = await phase.close_execution()
+        await observer
+        assert report.complete is (error is None)
+        assert report.error is error and report.cancellation is None
+        assert source.done() and not source.cancelled()
+        assert phase.require_closed() is report
+        assert await phase.close_execution() is report
+        assert close_calls == 1 and not tracker._entries
+        if error is None:
+            assert tracker._fault is None
+            assert await sessions.finish(turn)
+            assert coordinator.state is CoordinatorState.IDLE
+            assert len(budget.reconciliations) == 1
+        else:
+            assert tracker._fault is not None
+            with pytest.raises(SafetyBlockedError):
+                await sessions.cancel(turn, "cancel")
+            assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+            assert not budget.reconciliations
+    finally:
+        if not source.done():
+            source.set_result(None)
+        await asyncio.gather(observer, return_exceptions=True)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("eager", (False, True))
+async def test_execution_phase_retained_child_outlives_body(
+    eager: bool, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    from tuntun_core.services.poc.operation_tasks import _create_attached_task
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    tracker, budget, reachy, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    entered, released, body_closed = asyncio.Event(), asyncio.Event(), asyncio.Event()
+    draining = asyncio.Event()
+    children = []
+    original_wait = TurnDrain.wait
+
+    async def observed_wait(drain: TurnDrain, *, deadline: float) -> None:
+        draining.set()
+        await original_wait(drain, deadline=deadline)
+
+    monkeypatch.setattr(TurnDrain, "wait", observed_wait)
+
+    async def caller():
+        phase = PttExecutionPhase(
+            tracker=tracker,
+            binding=binding,
+            register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
+        )
+
+        async def child() -> None:
+            entered.set()
+            await released.wait()
+
+        async def close() -> None:
+            return None
+
+        phase.install_transport(close)
+        phase.ready()
+        phase.begin_execution()
+        with _close_task_factory(eager):
+            children.append(_create_attached_task(child(), operation_attachments=phase.attachments))
+            await _event(entered)
+            report = await phase.close_execution()
+        body_closed.set()
+        return phase, report
+
+    owner = asyncio.create_task(caller())
+    completion = None
+    try:
+        await _event(body_closed)
+        phase, report = await owner
+        assert report.complete and phase.require_closed() is report
+        entry = next(iter(tracker._entries.values()))
+        assert not entry.body_open and entry.task is None
+        assert entry.retained[id(children[0])].future is children[0]
+        assert not children[0].done() and tracker._fault is None
+        completion = asyncio.create_task(sessions.finish(turn))
+        await _event(draining)
+        assert reachy.stopped_turns == [turn]
+        assert not budget.reconciliations and not completion.done()
+        released.set()
+        assert await completion
+        assert children[0].done() and not tracker._entries
+        assert len(budget.reconciliations) == 1
+        assert coordinator.state is CoordinatorState.IDLE
+    finally:
+        released.set()
+        async with asyncio.timeout(5):
+            await asyncio.gather(
+                owner,
+                *children,
+                *(() if completion is None else (completion,)),
+                return_exceptions=True,
+            )
+
+
+@pytest.mark.asyncio
+async def test_execution_phase_failed_close_faults_before_body_exit() -> None:
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    tracker, budget, _, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    phase = PttExecutionPhase(
+        tracker=tracker,
+        binding=binding,
+        register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
+    )
+    error = RuntimeError("synthetic close failure")
+
+    async def close() -> None:
+        raise error
+
+    phase.install_transport(close)
+    phase.ready()
+    report = await phase.close_execution()
+    assert report.complete is False
+    assert report.error is error
+    assert tracker._fault is not None
+    assert not tracker._entries
+    with pytest.raises(SafetyBlockedError):
+        await sessions.cancel(turn, "cancel")
+    assert not budget.reconciliations
+    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+
+
+@pytest.mark.asyncio
+async def test_cleanup_registration_rejects_foreign_loop_before_mutation() -> None:
+    tracker, _, _, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+
+    async def foreign() -> None:
+        with pytest.raises(RuntimeError, match="operation_affinity"):
+            sessions.register_ptt_cleanup(binding, lambda _: None)
+
+    await asyncio.to_thread(asyncio.run, foreign())
+    assert coordinator._ptt_cleanup is None
+    assert await sessions.finish(turn)
+
+
+@pytest.mark.asyncio
+async def test_execution_phase_preserves_prebind_request_timestamp() -> None:
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    tracker, _, _, _, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    delivered = asyncio.Event()
+    timestamps: list[float] = []
+
+    def register(request):
+        def observed(timestamp):
+            request(timestamp)
+            timestamps.append(timestamp)
+            delivered.set()
+
+        return sessions.register_ptt_cleanup(binding, observed)
+
+    phase = PttExecutionPhase(tracker=tracker, binding=binding, register_cleanup=register)
+
+    async def close():
+        return None
+
+    class Target:
+        def __init__(self):
+            self.calls = []
+
+        def request_operation_cleanup(self, *, turn_id, triggered_at):
+            self.calls.append((turn_id, triggered_at))
+
+    target = Target()
+    phase.install_transport(close)
+    phase.ready()
+    phase.begin_execution()
+    completion = asyncio.create_task(sessions.cancel(turn, "privacy"))
+    try:
+        await _event(delivered)
+        assert not target.calls
+        phase.bind_supervisor(turn_id=turn, supervisor=target)
+        assert target.calls == [(turn, timestamps[0])]
+        with pytest.raises(RuntimeError, match="ptt_execution_supervisor"):
+            phase.bind_supervisor(turn_id=turn, supervisor=target)
+        assert (await phase.close_execution()).seal_requested
+        await completion
+    finally:
+        await phase.close_execution()
+        await asyncio.gather(completion, return_exceptions=True)
+
+
+@pytest.mark.asyncio
+async def test_execution_phase_registration_failure_faults_without_open_body() -> None:
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    tracker, budget, _, _, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    failure = RuntimeError("synthetic registration failure")
+
+    def reject(request):
+        raise failure
+
+    with pytest.raises(RuntimeError) as caught:
+        PttExecutionPhase(tracker=tracker, binding=binding, register_cleanup=reject)
+    assert caught.value is failure
+    assert not tracker._entries
+    assert tracker._fault is not None
+    with pytest.raises(SafetyBlockedError):
+        await sessions.cancel(turn, "cancel")
+    assert not budget.reconciliations
+
+
+@pytest.mark.asyncio
+async def test_execution_phase_close_factory_failure_attempts_same_body_fallback(
+    monkeypatch,
+) -> None:
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    tracker, _, _, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    phase = PttExecutionPhase(
+        tracker=tracker,
+        binding=binding,
+        register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
+    )
+    owners = []
+
+    async def close():
+        owners.append(asyncio.current_task())
+
+    phase.install_transport(close)
+    phase.ready()
+    failure = RuntimeError("synthetic creation failure")
+
+    def reject(coroutine, *, name=None, context=None):
+        raise failure
+
+    with monkeypatch.context() as scope:
+        scope.setattr(asyncio, "create_task", reject)
+        report = await phase.close_execution()
+    assert report.error is failure
+    assert report.complete
+    assert owners == [asyncio.current_task()]
+    assert tracker._fault is None
+    await sessions.cancel(turn, "cancel")
+    assert coordinator.state is CoordinatorState.IDLE
+
+
+@pytest.mark.asyncio
+async def test_execution_phase_abandoned_creator_does_not_silently_release() -> None:
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    tracker, budget, _, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+
+    async def creator():
+        return PttExecutionPhase(
+            tracker=tracker,
+            binding=binding,
+            register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
+        )
+
+    phase = await asyncio.create_task(creator())
+    with pytest.raises(RuntimeError, match="ptt_execution_owner"):
+        await phase.close_execution()
+    with pytest.raises(SafetyBlockedError):
+        await sessions.cancel(turn, "cancel")
+    assert tracker._entries
+    assert tracker._fault is not None
+    assert not budget.reconciliations
+    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+
+
+@pytest.mark.asyncio
+async def test_execution_phase_late_close_does_not_recover_timed_out_session() -> None:
+    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
+
+    tracker, budget, _, coordinator, sessions = _composition(timeout=0.01)
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    phase = PttExecutionPhase(
+        tracker=tracker,
+        binding=binding,
+        register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
+    )
+
+    async def close():
+        return None
+
+    phase.install_transport(close)
+    phase.ready()
+    with pytest.raises(SafetyBlockedError):
+        await asyncio.create_task(sessions.cancel(turn, "privacy"))
+    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+    report = await phase.close_execution()
+    assert report.complete and report.seal_requested
+    assert not tracker._entries
+    assert tracker._fault is None
+    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
+    assert not budget.reconciliations
+    with pytest.raises(SafetyBlockedError):
+        await sessions.cancel(turn, "cancel")
+
+
+@pytest.mark.asyncio
+async def test_execution_phase_interrupted_close_fallback_faults(monkeypatch) -> None:
+    from tuntun_core.services.poc import ptt_execution
+
+    tracker, budget, _, coordinator, sessions = _composition()
+    household, turn = uuid4(), uuid4()
+    await sessions.open(household, turn)
+    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
+    entered = asyncio.Event()
+    error = RuntimeError("synthetic close owner creation failure")
+    creations = []
+
+    def reject(coroutine, **kwargs):
+        creations.append(coroutine)
+        raise error
+
+    async def caller():
+        phase = ptt_execution.PttExecutionPhase(
+            tracker=tracker,
+            binding=binding,
+            register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
+        )
+
+        async def close():
+            entered.set()
+            await asyncio.Event().wait()
+
+        phase.install_transport(close)
+        return await phase.close_execution()
+
+    with monkeypatch.context() as scope:
+        scope.setattr(ptt_execution, "_create_attached_task", reject)
+        task = asyncio.create_task(caller())
+        await _event(entered)
+        task.cancel("fallback cancelled")
+        report = await task
+    assert report.error is error and not report.complete
+    assert report.cancellation.args == ("fallback cancelled",)
+    assert len(creations) == 1 and creations[0].cr_frame is None
+    assert tracker._fault is not None
+    assert not tracker._entries
+    with pytest.raises(SafetyBlockedError):
+        await sessions.cancel(turn, "cancel")
+    assert not budget.reconciliations
+    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
