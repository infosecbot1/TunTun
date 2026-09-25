# search-operation-handoff incremental review task-1-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/services/search/workflow.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/search-operation-handoff-review-before/apps/core/src/tuntun_core/services/search/workflow.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/search/workflow.py
index bd46a01..3967b47 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/search-operation-handoff-review-before/apps/core/src/tuntun_core/services/search/workflow.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/search/workflow.py
@@ -14,41 +14,44 @@ from tuntun_contracts.provider import RedactionReceipt
 from tuntun_contracts.search import (
     CitationInspection,
     FreshnessNeed,
     SanitizedSearchRequest,
     SearchAnswer,
     SearchRouteAuthorization,
     WebModeDecision,
 )
 from tuntun_core.domain.profile import ProfileClass
 from tuntun_core.services.personalized_turn_context import ProviderTurnContext
+from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
 from tuntun_core.services.providers.attempts import AttemptRunner
 from tuntun_core.services.search.citation_inspection import (
     CitationInspectionPresenter,
     CitationLinkSafety,
     PinnedHeadPort,
 )
 from tuntun_core.services.search.citation_registry import CitationRegistry
 from tuntun_core.services.search.mode_policy import CloudPreflight, SearchDenied, SearchModeContext
 from tuntun_core.services.search.normalizer import SourceNormalizer
+from tuntun_core.services.search.operation_handoff import _OperationHandoff, _Record
 from tuntun_core.services.search.query_minimizer import QueryMinimizer
 from tuntun_core.services.search.reasoning_execution import (
     SearchReasoningAttemptContext,
     SearchReasoningAttemptExecutionAuthority,
     SearchReasoningGatewayPort,
 )
 from tuntun_core.services.search.source_gate import SourceGate
 from tuntun_core.services.search.two_pass import (
     SearchReasoningInput,
     TwoPassSearchOrchestrator,
     TwoPassSearchOutcome,
 )
+from tuntun_core.services.sessions.manager import SessionAdmission
 from tuntun_core.workflows.conversation import (
     BaselineNoWebBranch,
     ControlledSearchAnswerBranch,
     ControlledSearchPlannedBranch,
     OfflineOnlyBranch,
     SearchBranchDecision,
     SearchCloseReason,
 )
 
 _MAX_FIRST_PASS_QUERY_CHARS = 512
@@ -738,31 +741,39 @@ class AttemptBackedSearchOrchestratorFactory:
             receipts=self._receipts,
         )
 
 
 class ControlledSearchWorkflow:
     """Private production façade for one controlled-search branch."""
 
     def __init__(
         self,
         *,
+        operations: PrivacyOperationTracker,
+        resolve_admission: Callable[[UUID], SessionAdmission],
         authority_provider: SearchTurnAuthorityProviderPort,
         intent_builder: SearchIntentBuilderPort,
         mode_policy: SearchModePolicyPort,
         adapter_authorizer: SearchRouteAdapterAuthorizerPort,
         orchestrator_factory: SearchOrchestratorFactoryPort,
         citation_registries: CitationRegistryManagerPort,
         route_lifecycle: SearchRouteTurnLifecyclePort,
         first_pass_wire_body_builder: SearchFirstPassWireBodyBuilderPort,
         commitment_root: bytes,
         request_commitment_key_id: str,
     ) -> None:
+        if type(operations) is not PrivacyOperationTracker:
+            raise TypeError("exact search operation tracker required")
+        if not callable(resolve_admission):
+            raise TypeError("search admission resolver required")
+        self._operations = operations
+        self._resolve_admission = resolve_admission
         if not callable(getattr(authority_provider, "prepare", None)):
             raise TypeError("search authority provider required")
         if not callable(getattr(intent_builder, "build", None)):
             raise TypeError("search intent builder required")
         if not callable(getattr(mode_policy, "decide", None)):
             raise TypeError("search mode policy required")
         if not callable(getattr(adapter_authorizer, "authorize", None)):
             raise TypeError("search adapter authorizer required")
         if not callable(getattr(orchestrator_factory, "build_for", None)):
             raise TypeError("search orchestrator factory required")
@@ -774,45 +785,70 @@ class ControlledSearchWorkflow:
             raise TypeError("search route turn lifecycle required")
         if not callable(first_pass_wire_body_builder):
             raise TypeError("search first-pass wire body builder required")
         self._authority_provider = authority_provider
         self._intent_builder = intent_builder
         self._mode_policy = mode_policy
         self._adapter_authorizer = adapter_authorizer
         self._orchestrator_factory = orchestrator_factory
         self._citation_registries = citation_registries
         self._route_lifecycle = route_lifecycle
+        self._handoff = _OperationHandoff(
+            operations, resolve_admission, route_lifecycle, citation_registries
+        )
         self._first_pass_wire_body_builder = first_pass_wire_body_builder
         self._commitment_root = _require_commitment_root(commitment_root)
         self._request_commitment_key_id = _require_key_id(request_commitment_key_id)
 
     async def decide(
         self,
         turn_id: UUID,
         context: ProviderTurnContext,
     ) -> SearchBranchDecision:
         checked_turn_id = _require_turn_id(turn_id)
         if type(context) is not ProviderTurnContext:
             raise TypeError("exact provider turn context required")
+        record = self._handoff.begin(checked_turn_id)
+        try:
+            branch = await self._decide(checked_turn_id, context, record)
+            self._handoff.check(record)
+            if type(branch) is ControlledSearchPlannedBranch:
+                self._handoff.publish_plan(record, branch)
+            else:
+                self._handoff.finish(record, "NO_WEB")
+            return branch
+        except BaseException as error:
+            await self._handoff.failed(record, error)
+            raise
+
+    async def _decide(
+        self, checked_turn_id: UUID, context: ProviderTurnContext, record: _Record
+    ) -> SearchBranchDecision:
         try:
             authority = await self._authority_provider.prepare(
                 turn_id=checked_turn_id,
                 provider_context=context,
             )
         except PermissionError:
             return _fail_closed_offline("search_authority_unavailable")
         except (TypeError, ValueError, RuntimeError):
             return _fail_closed_no_web("search_authority_unavailable")
+        self._handoff.check(record)
         if type(authority) is not SearchTurnAuthorityContext:
             raise TypeError("exact search turn authority context required")
         if authority.turn_id != checked_turn_id:
             raise PermissionError("search_authority_turn_mismatch")
+        if (
+            authority.household_id != record.admission.household_id
+            or authority.session_id != record.admission.context_session_id
+        ):
+            raise PermissionError("search_authority_admission_mismatch")
         try:
             intent = self._intent_builder.build(provider_context=context, authority=authority)
         except (TypeError, ValueError, RuntimeError, PermissionError):
             return _fail_closed_no_web("search_intent_unavailable")
         if type(intent) is not SearchRequestIntent:
             raise TypeError("exact search request intent required")
         if intent.turn_id != checked_turn_id:
             raise PermissionError("search_intent_turn_mismatch")
         try:
             body = self._first_pass_wire_body_builder(intent)
@@ -841,33 +877,35 @@ class ControlledSearchWorkflow:
                     provider=authority.provider,
                     model=authority.model,
                     request_commitment=request_commitment,
                     no_web_requested=authority.no_web_requested,
                     input_token_ceiling=authority.first_pass_input_token_ceiling,
                     output_token_ceiling=authority.first_pass_output_token_ceiling,
                 ),
             )
         except SearchDenied as error:
             return _fail_closed_no_web(str(error) or "search_denied")
+        self._handoff.check(record)
         if type(decision) is not WebModeDecision:
             raise TypeError("exact web-mode decision required")
         if decision.cloud_state == "OFFLINE_ONLY":
             return OfflineOnlyBranch(decision=decision)
         if decision.web_mode == "no_web":
             return BaselineNoWebBranch(decision=decision)
         if decision.web_mode != "controlled":
             raise PermissionError("search_mode_unsupported")
         route = decision.search_authorization
         if type(route) is not SearchRouteAuthorization:
             raise TypeError("controlled search route authorization required")
         if (
             route.turn_id != checked_turn_id
+            or route.household_id != record.admission.household_id
             or route.session_id != authority.session_id
             or route.provider != authority.provider
             or route.model != authority.model
             or not _commitments_equal(route.request_commitment, request_commitment)
         ):
             raise PermissionError("search_route_authority_mismatch")
         return ControlledSearchPlannedBranch(
             decision=decision,
             route=route,
             request_intent=intent,
@@ -880,74 +918,79 @@ class ControlledSearchWorkflow:
         plan: ControlledSearchPlannedBranch,
     ) -> ControlledSearchAnswerBranch:
         checked_turn_id = _require_turn_id(turn_id)
         if type(plan) is not ControlledSearchPlannedBranch:
             raise TypeError("exact controlled search plan required")
         intent = plan.request_intent
         if type(intent) is not SearchRequestIntent:
             raise TypeError("exact search request intent required")
         if plan.route.turn_id != checked_turn_id or intent.turn_id != checked_turn_id:
             raise PermissionError("search_plan_turn_mismatch")
+        record = self._handoff.answer(checked_turn_id, plan)
+        try:
+            self._handoff.check(record)
+            answer = await self._answer(checked_turn_id, plan, intent, record)
+            self._handoff.check(record)
+            self._handoff.finish(record, "SUCCEEDED")
+            return answer
+        except BaseException as error:
+            await self._handoff.failed(record, error)
+            raise
+
+    async def _answer(
+        self,
+        checked_turn_id: UUID,
+        plan: ControlledSearchPlannedBranch,
+        intent: SearchRequestIntent,
+        record: _Record,
+    ) -> ControlledSearchAnswerBranch:
         request = await self._adapter_authorizer.authorize(
             route_authorization_id=plan.route.route_authorization_id,
             turn_id=checked_turn_id,
             query_fragment=intent.query_fragment,
             locale=intent.locale,
             freshness_need=intent.freshness_need,
             result_cap=intent.result_cap,
             pass_number=plan.route.pass_number,
         )
+        self._handoff.check(record)
         if type(request) is not SanitizedSearchRequest:
             raise TypeError("exact sanitized search request required")
         citations = self._citation_registries.registry_for(
             session_id=plan.route.session_id,
             turn_id=checked_turn_id,
             provider_review_version=plan.route.provider_review_version,
             policy_version=plan.route.policy_version,
         )
         orchestrator = self._orchestrator_factory.build_for(planned=plan, citations=citations)
         if not callable(getattr(orchestrator, "run", None)):
             raise TypeError("search orchestrator required")
         outcome = await orchestrator.run(
             request=request,
             route=plan.route,
             session_id=plan.route.session_id,
         )
+        self._handoff.check(record)
         if type(outcome) is not TwoPassSearchOutcome:
             raise TypeError("exact two-pass search outcome required")
         return ControlledSearchAnswerBranch(
             decision=plan.decision,
             answer_text=outcome.answer.answer_text,
             citation_ids=outcome.answer.citation_ids,
             decision_code=outcome.decision_code,
             accepted_source_count=outcome.accepted_source_count,
             first_pass_response_commitment=outcome.first_pass_response_commitment,
         )
 
     async def close_turn(self, turn_id: UUID, reason: SearchCloseReason) -> None:
         checked_turn_id = _require_turn_id(turn_id)
-        primary_error: BaseException | None = None
-        try:
-            await self._route_lifecycle.close_turn(turn_id=checked_turn_id, reason=reason)
-        except BaseException as error:
-            primary_error = error
-        try:
-            await self._citation_registries.close_turn(turn_id=checked_turn_id, reason=reason)
-        except BaseException as error:
-            if primary_error is None:
-                primary_error = error
-            else:
-                primary_error.add_note(
-                    f"additional citation lifecycle close failure: {type(error).__name__}"
-                )
-        if primary_error is not None:
-            raise primary_error
+        await self._handoff.close(checked_turn_id, reason)
 
 
 class AttemptBackedSearchReasoner:
     """Build per-call second-pass attempt authority from the exact provider body."""
 
     provider = "openai"
     model = _SEARCH_MODEL
 
     def __init__(
         self,

## apps/core/src/tuntun_core/services/search/operation_handoff.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/search-operation-handoff-review-before/apps/core/src/tuntun_core/services/search/operation_handoff.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/search/operation_handoff.py
index e69de29..e7fdcb8 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/search-operation-handoff-review-before/apps/core/src/tuntun_core/services/search/operation_handoff.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/search/operation_handoff.py
@@ -0,0 +1,344 @@
+"""Workflow-private ownership of an admitted search body and its cleanup."""
+
+from __future__ import annotations
+
+import asyncio
+import contextlib
+import inspect
+from collections.abc import Callable
+from dataclasses import dataclass, field
+from typing import Protocol
+from uuid import UUID
+
+from tuntun_core.services.privacy.operation_lifetime import (
+    CoverageFaultCode,
+    OperationLease,
+    PrivacyOperationTracker,
+    TurnBinding,
+)
+from tuntun_core.services.sessions.manager import SessionAdmission
+from tuntun_core.workflows.conversation import ControlledSearchPlannedBranch, SearchCloseReason
+
+
+class _Lifecycle(Protocol):
+    async def close_turn(self, *, turn_id: UUID, reason: SearchCloseReason) -> None: ...
+
+
+class _SearchOperationClosed(RuntimeError):
+    """Content-free lifecycle rejection after a close fences publication."""
+
+
+def _note(primary: BaseException, secondary: BaseException) -> None:
+    with contextlib.suppress(BaseException):
+        BaseException.add_note(
+            primary, f"additional search cleanup failure: {type(secondary).__name__}"
+        )
+
+
+def _combine(primary: BaseException | None, error: BaseException) -> BaseException:
+    if primary is None:
+        return error
+    _note(primary, error)
+    return primary
+
+
+async def _join_terminal[T](future: asyncio.Future[T]) -> asyncio.CancelledError | None:
+    """Observe base-Future terminal state while preserving the first waiter cancellation."""
+    cancellation: asyncio.CancelledError | None = None
+    wake: asyncio.Future[None] = asyncio.get_running_loop().create_future()
+
+    def terminal(_done: asyncio.Future[T]) -> None:
+        if not wake.done():
+            wake.set_result(None)
+
+    asyncio.Future.add_done_callback(future, terminal)
+    try:
+        while not asyncio.Future.done(future):
+            try:
+                await asyncio.shield(wake)
+            except asyncio.CancelledError as error:
+                if cancellation is None:
+                    cancellation = error
+        try:
+            await asyncio.sleep(0)
+        except asyncio.CancelledError as error:
+            if cancellation is None:
+                cancellation = error
+    finally:
+        asyncio.Future.remove_done_callback(future, terminal)
+    return cancellation
+
+
+@dataclass(frozen=True, slots=True)
+class _Result:
+    error: BaseException | None = None
+
+
+@dataclass(slots=True)
+class _Cleanup:
+    settlement: asyncio.Future[_Result]
+    scopes: dict[bool, SearchCloseReason] = field(default_factory=dict)
+    owner: asyncio.Task[_Result] | None = None
+    started: bool = False
+    setup_error: BaseException | None = None
+    fallback_started: bool = False
+    fallback_driver: asyncio.Task[object] | None = None
+
+
+@dataclass(slots=True)
+class _Record:
+    binding: TurnBinding
+    admission: SessionAdmission
+    lease: OperationLease | None
+    producer_quiescent: asyncio.Future[None] | None
+    phase: str = "DECIDING"
+    closing: bool = False
+    plan: ControlledSearchPlannedBranch | None = None
+    cleanup: _Cleanup | None = None
+
+
+class _OperationHandoff:
+    def __init__(
+        self,
+        operations: PrivacyOperationTracker,
+        resolve_admission: Callable[[UUID], SessionAdmission],
+        routes: _Lifecycle,
+        citations: _Lifecycle,
+    ) -> None:
+        self.operations = operations
+        self.resolve_admission = resolve_admission
+        self.routes = routes
+        self.citations = citations
+        self.current: _Record | None = None
+
+    def _admitted(self, turn_id: UUID) -> tuple[SessionAdmission, TurnBinding]:
+        admission = self.resolve_admission(turn_id)
+        if type(admission) is not SessionAdmission:
+            raise TypeError("exact search session admission required")
+        if admission.turn_id != turn_id or admission.context_session_id is None:
+            raise PermissionError("search_admission_mismatch")
+        binding = self.operations.require_active_turn(
+            household_id=admission.household_id, turn_id=turn_id
+        )
+        return admission, binding
+
+    def begin(self, turn_id: UUID) -> _Record:
+        admission, binding = self._admitted(turn_id)
+        previous = self.current
+        if previous is not None and (previous.binding is binding or previous.lease is not None):
+            raise PermissionError("search_operation_already_used")
+        lease = self.operations.enter(binding)
+        record = _Record(binding, admission, lease, asyncio.get_running_loop().create_future())
+        self.current = record
+        return record
+
+    def check(self, record: _Record) -> None:
+        if record.closing:
+            raise _SearchOperationClosed("search_operation_closed")
+        assert record.lease is not None
+        record.lease.require_active()
+
+    def publish_plan(self, record: _Record, plan: ControlledSearchPlannedBranch) -> None:
+        self.check(record)
+        record.plan = plan
+        assert record.lease is not None and record.producer_quiescent is not None
+        record.lease.suspend_body()
+        record.phase = "PENDING_PLAN"
+        record.producer_quiescent.set_result(None)
+
+    def answer(self, turn_id: UUID, plan: ControlledSearchPlannedBranch) -> _Record:
+        record = self.current
+        if (
+            record is None
+            or record.plan is not plan
+            or record.phase != "PENDING_PLAN"
+            or record.closing
+            or record.admission.turn_id != turn_id
+        ):
+            raise PermissionError("search_plan_unavailable")
+        admission, binding = self._admitted(turn_id)
+        if binding is not record.binding or admission != record.admission:
+            raise PermissionError("search_plan_admission_mismatch")
+        assert record.lease is not None
+        record.lease.resume_body()
+        record.plan = None
+        record.phase = "ANSWERING"
+        record.producer_quiescent = asyncio.get_running_loop().create_future()
+        return record
+
+    def finish(self, record: _Record, disposition: str) -> None:
+        assert record.lease is not None
+        record.lease.finish_body()
+        if record.producer_quiescent is not None and not record.producer_quiescent.done():
+            record.producer_quiescent.set_result(None)
+        record.lease = None
+        record.plan = None
+        record.producer_quiescent = None
+        record.cleanup = None
+        record.phase = disposition
+
+    async def failed(self, record: _Record, primary: BaseException) -> None:
+        cleanup = self._request(
+            record, "cancel" if isinstance(primary, asyncio.CancelledError) else "error"
+        )
+        assert record.lease is not None and record.producer_quiescent is not None
+        record.lease.suspend_body()
+        record.producer_quiescent.set_result(None)
+        try:
+            await self._wait(record, cleanup)
+        except BaseException as error:
+            _note(primary, error)
+
+    async def close(self, turn_id: UUID, reason: SearchCloseReason) -> None:
+        record = self.current
+        if record is not None and record.admission.turn_id == turn_id and record.lease is not None:
+            await self._wait(record, self._request(record, reason))
+            return
+        # A close before decide fences only an already admitted exact binding.
+        try:
+            admission, binding = self._admitted(turn_id)
+        except (TypeError, ValueError, RuntimeError, PermissionError):
+            pass
+        else:
+            if record is None or (record.binding is not binding and record.lease is None):
+                self.current = _Record(binding, admission, None, None, "CLOSED", True)
+        # Everything after this point is invocation-local; replacement is legal.
+        await self._direct(turn_id, reason)
+
+    async def _direct(self, turn_id: UUID, reason: SearchCloseReason) -> None:
+        primary: BaseException | None = None
+        try:
+            await self.routes.close_turn(turn_id=turn_id, reason=reason)
+        except BaseException as error:
+            primary = error
+        try:
+            await self.citations.close_turn(turn_id=turn_id, reason=reason)
+        except BaseException as error:
+            primary = _combine(primary, error)
+        if primary is not None:
+            raise primary
+
+    def _fault(self) -> None:
+        self.operations.coverage_failed(code=CoverageFaultCode.CLEANUP_REQUEST_FAILED)
+
+    def _request(self, record: _Record, reason: SearchCloseReason) -> _Cleanup:
+        record.closing = True
+        record.plan = None
+        wide = reason in {"privacy_shield", "restart", "session_end", "stop"}
+        cleanup = record.cleanup
+        if cleanup is not None:
+            cleanup.scopes.setdefault(wide, reason)
+            return cleanup
+        loop = asyncio.get_running_loop()
+        cleanup = _Cleanup(loop.create_future(), {wide: reason})
+        record.cleanup = cleanup
+        gate: asyncio.Future[None] = loop.create_future()
+        wrapper = self._capture(record, cleanup, gate)
+        try:
+            cleanup.owner = asyncio.create_task(wrapper, name="search-operation-cleanup")
+        except BaseException as error:
+            cleanup.setup_error = error
+            self._fault()
+            gate.cancel()
+            if inspect.getcoroutinestate(wrapper) == inspect.CORO_CREATED:
+                wrapper.close()
+        else:
+            if not gate.done():
+                gate.set_result(None)
+        return cleanup
+
+    async def _capture(
+        self, record: _Record, cleanup: _Cleanup, gate: asyncio.Future[None]
+    ) -> _Result:
+        try:
+            await gate
+            cleanup.started = True
+            await self._clean(record, cleanup)
+        except BaseException as error:
+            self._fault()
+            if not cleanup.started and cleanup.setup_error is None:
+                cleanup.setup_error = error
+            return _Result(error)
+        return _Result()
+
+    async def _wait(self, record: _Record, cleanup: _Cleanup) -> None:
+        current = asyncio.current_task()
+        if current is not None and (current is cleanup.owner or current is cleanup.fallback_driver):
+            self._fault()
+            raise RuntimeError("search_cleanup_self_join")
+        cancellation: asyncio.CancelledError | None = None
+        if cleanup.owner is not None:
+            cancellation = await _join_terminal(cleanup.owner)
+            if not cleanup.settlement.done():
+                try:
+                    result = asyncio.Future.result(cleanup.owner)
+                except BaseException as error:
+                    result = _Result(error)
+                if cleanup.started:
+                    cleanup.settlement.set_result(result)
+                elif cleanup.setup_error is None:
+                    cleanup.setup_error = result.error or RuntimeError("search_cleanup_not_started")
+                    self._fault()
+        if cleanup.setup_error is not None and not cleanup.fallback_started:
+            cleanup.fallback_started = True
+            cleanup.fallback_driver = current
+            try:
+                signal = record.producer_quiescent
+                assert signal is not None
+                waiting_cancellation = await _join_terminal(signal)
+                if cancellation is None:
+                    cancellation = waiting_cancellation
+                await self._clean(record, cleanup)
+            except BaseException as error:
+                _note(cleanup.setup_error, error)
+            finally:
+                cleanup.fallback_driver = None
+                cleanup.settlement.set_result(_Result(cleanup.setup_error))
+        later = await _join_terminal(cleanup.settlement)
+        if cancellation is not None:
+            raise cancellation
+        if later is not None:
+            raise later
+        result = asyncio.Future.result(cleanup.settlement)
+        if result.error is not None:
+            raise result.error
+
+    async def _clean(self, record: _Record, cleanup: _Cleanup) -> None:
+        signal = record.producer_quiescent
+        assert signal is not None
+        primary: BaseException | None = None
+        if not signal.done():
+            try:
+                await self.routes.close_turn(
+                    turn_id=record.admission.turn_id, reason=next(iter(cleanup.scopes.values()))
+                )
+            except BaseException as error:
+                primary = error
+        cancellation = await _join_terminal(signal)
+        if cancellation is not None:
+            primary = _combine(primary, cancellation)
+        assert record.lease is not None
+        record.lease.resume_body()
+        record.phase = "CLEANING"
+        applied: set[bool] = set()
+        try:
+            while scopes := [
+                (wide, reason) for wide, reason in cleanup.scopes.items() if wide not in applied
+            ]:
+                for wide, reason in scopes:
+                    try:
+                        await self._direct(record.admission.turn_id, reason)
+                    except BaseException as error:
+                        primary = _combine(primary, error)
+                    applied.add(wide)
+        finally:
+            if primary is not None or cleanup.setup_error is not None:
+                self._fault()
+            self.finish(
+                record,
+                "CLEANUP_FAILED"
+                if primary is not None or cleanup.setup_error is not None
+                else "CLOSED",
+            )
+        if primary is not None:
+            raise primary

## tests/integration/search/test_controlled_search_workflow_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/search-operation-handoff-review-before/tests/integration/search/test_controlled_search_workflow_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/search/test_controlled_search_workflow_composition.py
index 24e18d0..f25714b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/search-operation-handoff-review-before/tests/integration/search/test_controlled_search_workflow_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/search/test_controlled_search_workflow_composition.py
@@ -19,22 +19,24 @@ from tuntun_contracts.search import (
 )
 from tuntun_core.adapters.openai.search import (
     OpenAISearchWireIntent,
     build_openai_search_wire_body_for_intent,
 )
 from tuntun_core.domain.profile import ProfileClass
 from tuntun_core.services.personalized_turn_context import (
     ProviderTurnContext,
     provider_messages_sha256,
 )
+from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
 from tuntun_core.services.search.mode_policy import CloudPreflight
 from tuntun_core.services.search.two_pass import TwoPassSearchOutcome
+from tuntun_core.services.sessions.manager import SessionAdmission
 from tuntun_core.workflows.conversation import (
     BaselineNoWebBranch,
     ControlledSearchAnswerBranch,
     ControlledSearchPlannedBranch,
     OfflineOnlyBranch,
 )
 
 NOW = datetime(2026, 9, 6, 9, 30, tzinfo=UTC)
 ROOT = b"w" * 32
 KEY_ID = "search-wire-v1"
@@ -331,20 +333,33 @@ class _CitationRegistries:
 class _RouteLifecycle:
     def __init__(self, events: list[str]) -> None:
         self._events = events
         self.close_calls: list[tuple[UUID, str]] = []
 
     async def close_turn(self, *, turn_id: UUID, reason: str) -> None:
         self._events.append(f"routes.close.{reason}")
         self.close_calls.append((turn_id, reason))
 
 
+def _tracking_dependencies() -> dict[str, Any]:
+    tracker = PrivacyOperationTracker(None)
+    tracker.admit_turn(household_id=HOUSEHOLD_ID, turn_id=TURN_ID, permit=None)
+    admission = SessionAdmission(HOUSEHOLD_ID, TURN_ID, context_session_id=SESSION_ID)
+
+    def resolve_admission(turn_id: UUID) -> SessionAdmission:
+        if turn_id != admission.turn_id:
+            raise PermissionError("search_admission_unavailable")
+        return admission
+
+    return {"operations": tracker, "resolve_admission": resolve_admission}
+
+
 def _workflow_fixture(
     workflow_module: Any,
     *,
     first_pass_wire_body_builder: Any = _first_pass_wire_body,
 ) -> tuple[
     object,
     _IntentBuilder,
     _ModePolicy,
     _AdapterAuthorizer,
     _OrchestratorFactory,
@@ -353,20 +368,21 @@ def _workflow_fixture(
     list[str],
 ]:
     events: list[str] = []
     intent_builder = _IntentBuilder(events, workflow_module)
     mode_policy = _ModePolicy(events)
     adapter_authorizer = _AdapterAuthorizer(events)
     orchestrator_factory = _OrchestratorFactory(events)
     citations = _CitationRegistries(events)
     route_lifecycle = _RouteLifecycle(events)
     workflow = workflow_module.ControlledSearchWorkflow(
+        **_tracking_dependencies(),
         authority_provider=_AuthorityProvider(events, workflow_module),
         intent_builder=intent_builder,
         mode_policy=mode_policy,
         adapter_authorizer=adapter_authorizer,
         orchestrator_factory=orchestrator_factory,
         citation_registries=citations,
         route_lifecycle=route_lifecycle,
         first_pass_wire_body_builder=first_pass_wire_body_builder,
         commitment_root=ROOT,
         request_commitment_key_id=KEY_ID,
@@ -391,20 +407,21 @@ async def test_first_pass_commitment_is_exact_before_web_mode_policy_decides() -
 
     branch = await workflow.decide(TURN_ID, _provider_context())
 
     assert type(branch) is ControlledSearchPlannedBranch
     assert branch.request_intent is intent_builder.intent
     assert branch.route.request_commitment == _expected_first_pass_commitment()
     assert mode_policy.contexts[0].request_commitment == _expected_first_pass_commitment()
     assert not hasattr(mode_policy.contexts[0], "messages")
     assert not hasattr(mode_policy.contexts[0], "reasoning")
     assert events == ["authority.prepare", "intent.build", "mode.decide"]
+    await workflow.close_turn(TURN_ID, "cancel")
 
 
 @pytest.mark.asyncio
 @pytest.mark.parametrize("invalid_body", (b"", "not-bytes", b"x" * 8_388_609))
 async def test_first_pass_wire_builder_failure_denies_web_before_policy(
     invalid_body: object,
 ) -> None:
     from tuntun_core.services.search import workflow as search_workflow
 
     def invalid_builder(_intent: object) -> Any:
@@ -521,20 +538,21 @@ async def test_answer_consumes_only_minimized_request_and_turn_private_citations
         "orchestrator.run",
     ]
 
 
 @pytest.mark.asyncio
 async def test_privacy_closed_authority_fails_decision_closed_offline_before_any_egress() -> None:
     from tuntun_core.services.search import workflow as search_workflow
 
     events: list[str] = []
     workflow = search_workflow.ControlledSearchWorkflow(
+        **_tracking_dependencies(),
         authority_provider=_ClosedAuthorityProvider(events),
         intent_builder=_IntentBuilder(events, search_workflow),
         mode_policy=_ModePolicy(events),
         adapter_authorizer=_AdapterAuthorizer(events),
         orchestrator_factory=_OrchestratorFactory(events),
         citation_registries=_CitationRegistries(events),
         route_lifecycle=_RouteLifecycle(events),
         first_pass_wire_body_builder=_first_pass_wire_body,
         commitment_root=ROOT,
         request_commitment_key_id=KEY_ID,

## tests/integration/search/test_search_operation_handoff.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/search-operation-handoff-review-before/tests/integration/search/test_search_operation_handoff.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/search/test_search_operation_handoff.py
index e69de29..c47acf3 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/search-operation-handoff-review-before/tests/integration/search/test_search_operation_handoff.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/search/test_search_operation_handoff.py
@@ -0,0 +1,818 @@
+from __future__ import annotations
+
+import asyncio
+import inspect
+from dataclasses import replace
+from typing import Any
+from uuid import uuid4
+
+import pytest
+from tuntun_core.services.privacy.operation_lifetime import (
+    CoverageFaultCode,
+    PrivacyOperationTracker,
+)
+from tuntun_core.services.search import workflow as search_workflow
+from tuntun_core.services.search.citation_registry import CitationRegistry
+from tuntun_core.services.search.normalizer import SourceNormalizer
+from tuntun_core.services.search.source_gate import SourceGate
+from tuntun_core.services.search.two_pass import TwoPassSearchOrchestrator
+from tuntun_core.services.sessions.manager import SessionAdmission
+from tuntun_testing.fake_clock import FakeClock
+
+from tests.integration.search import test_controlled_search_workflow_composition as fixtures
+from tests.integration.search import test_two_pass_search as two_pass
+
+
+def _dependencies() -> dict[str, Any]:
+    events: list[str] = []
+    tracker = PrivacyOperationTracker(None)
+    tracker.admit_turn(household_id=fixtures.HOUSEHOLD_ID, turn_id=fixtures.TURN_ID, permit=None)
+    admission = SessionAdmission(
+        fixtures.HOUSEHOLD_ID, fixtures.TURN_ID, context_session_id=fixtures.SESSION_ID
+    )
+
+    def resolve(turn_id: Any) -> SessionAdmission:
+        if turn_id != admission.turn_id:
+            raise PermissionError("search_admission_unavailable")
+        return admission
+
+    return dict(
+        operations=tracker,
+        resolve_admission=resolve,
+        authority_provider=fixtures._AuthorityProvider(events, search_workflow),
+        intent_builder=fixtures._IntentBuilder(events, search_workflow),
+        mode_policy=fixtures._ModePolicy(events),
+        adapter_authorizer=fixtures._AdapterAuthorizer(events),
+        orchestrator_factory=fixtures._OrchestratorFactory(events),
+        citation_registries=fixtures._CitationRegistries(events),
+        route_lifecycle=fixtures._RouteLifecycle(events),
+        first_pass_wire_body_builder=fixtures._first_pass_wire_body,
+        commitment_root=fixtures.ROOT,
+        request_commitment_key_id=fixtures.KEY_ID,
+    )
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("dependency", ["operations", "resolve_admission"])
+async def test_constructor_requires_tracking_dependencies(dependency: str) -> None:
+    dependencies = _dependencies()
+    dependencies.pop(dependency)
+    with pytest.raises(TypeError, match=dependency):
+        search_workflow.ControlledSearchWorkflow(**dependencies)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("dependency", ["operations", "resolve_admission"])
+async def test_constructor_rejects_wrong_tracking_dependencies(dependency: str) -> None:
+    dependencies = _dependencies()
+    dependencies[dependency] = object()
+    with pytest.raises(TypeError, match="search.*required"):
+        search_workflow.ControlledSearchWorkflow(**dependencies)
+
+
+@pytest.mark.asyncio
+async def test_constructor_keeps_exact_tracking_dependencies() -> None:
+    dependencies = _dependencies()
+    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
+    assert facade._operations is dependencies["operations"]
+    assert facade._resolve_admission is dependencies["resolve_admission"]
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("stage", ["authority_provider", "mode_policy", "adapter_authorizer"])
+async def test_actual_facade_body_blocks_drain_at_producing_stage(stage: str) -> None:
+    dependencies = _dependencies()
+    entered, release, terminal = asyncio.Event(), asyncio.Event(), asyncio.Event()
+    method = {
+        "authority_provider": "prepare",
+        "mode_policy": "decide",
+        "adapter_authorizer": "authorize",
+    }[stage]
+    original = getattr(dependencies[stage], method)
+
+    async def held(*args: Any, **kwargs: Any) -> Any:
+        entered.set()
+        try:
+            await release.wait()
+            return await original(*args, **kwargs)
+        finally:
+            terminal.set()
+
+    setattr(dependencies[stage], method, held)
+    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
+    tracker = dependencies["operations"]
+    binding = tracker.require_active_turn(
+        household_id=fixtures.HOUSEHOLD_ID, turn_id=fixtures.TURN_ID
+    )
+    if stage == "adapter_authorizer":
+        plan = await facade.decide(fixtures.TURN_ID, fixtures._provider_context())
+        work = asyncio.create_task(facade.answer(fixtures.TURN_ID, plan))
+    else:
+        work = asyncio.create_task(facade.decide(fixtures.TURN_ID, fixtures._provider_context()))
+    try:
+        await entered.wait()
+        drain = tracker.seal_turn(binding)
+        with pytest.raises(RuntimeError, match="operation_pending"):
+            drain.require_drained()
+        assert not work.done() and not terminal.is_set()
+    finally:
+        release.set()
+        await asyncio.gather(work, return_exceptions=True)
+        await facade.close_turn(fixtures.TURN_ID, "cancel")
+        drain = tracker.seal_turn(binding)
+        drain.require_drained()
+        tracker.retire_turn(binding)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("invalid", ["object", "turn", "household", "session"])
+async def test_admission_rejection_precedes_authority(invalid: str) -> None:
+    dependencies = _dependencies()
+    admission = dependencies["resolve_admission"](fixtures.TURN_ID)
+    if invalid == "object":
+        admission = object()
+    elif invalid == "turn":
+        admission = replace(admission, turn_id=fixtures.SESSION_ID)
+    elif invalid == "household":
+        admission = replace(admission, household_id=fixtures.SESSION_ID)
+    else:
+        object.__setattr__(admission, "context_session_id", None)
+    dependencies["resolve_admission"] = lambda _: admission
+    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
+    try:
+        with pytest.raises((TypeError, PermissionError, RuntimeError)):
+            await facade.decide(fixtures.TURN_ID, fixtures._provider_context())
+        assert dependencies["authority_provider"]._events == []
+    finally:
+        await facade.close_turn(fixtures.TURN_ID, "cancel")
+
+
+@pytest.mark.asyncio
+async def test_pending_plan_identity_and_cross_task_answer() -> None:
+    dependencies = _dependencies()
+    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
+    plan = await facade.decide(fixtures.TURN_ID, fixtures._provider_context())
+    try:
+        with pytest.raises(PermissionError, match="search_plan"):
+            await facade.answer(fixtures.TURN_ID, replace(plan))
+        assert dependencies["adapter_authorizer"].calls == []
+        await asyncio.create_task(facade.answer(fixtures.TURN_ID, plan))
+        with pytest.raises(PermissionError, match="search_plan"):
+            await facade.answer(fixtures.TURN_ID, plan)
+        with pytest.raises(PermissionError, match="search_operation"):
+            await facade.decide(fixtures.TURN_ID, fixtures._provider_context())
+    finally:
+        await facade.close_turn(fixtures.TURN_ID, "cancel")
+
+
+@pytest.mark.asyncio
+async def test_close_fences_running_producer_and_joins_quiescence() -> None:
+    dependencies = _dependencies()
+    entered, release, closed = asyncio.Event(), asyncio.Event(), asyncio.Event()
+    original = dependencies["mode_policy"].decide
+
+    async def held(*args: Any) -> Any:
+        entered.set()
+        await release.wait()
+        return await original(*args)
+
+    dependencies["mode_policy"].decide = held
+    original_close = dependencies["route_lifecycle"].close_turn
+
+    async def close(**kwargs: Any) -> None:
+        await original_close(**kwargs)
+        closed.set()
+
+    dependencies["route_lifecycle"].close_turn = close
+    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
+    work = asyncio.create_task(facade.decide(fixtures.TURN_ID, fixtures._provider_context()))
+    closer = None
+    try:
+        await entered.wait()
+        closer = asyncio.create_task(facade.close_turn(fixtures.TURN_ID, "cancel"))
+        await closed.wait()
+        await asyncio.sleep(0)
+        assert not closer.done()
+        release.set()
+        with pytest.raises(RuntimeError, match="search_operation_closed"):
+            await work
+        await closer
+        assert len(dependencies["route_lifecycle"].close_calls) == 2
+        assert dependencies["citation_registries"].close_calls == [(fixtures.TURN_ID, "cancel")]
+    finally:
+        release.set()
+        await asyncio.gather(work, *(() if closer is None else (closer,)), return_exceptions=True)
+        await facade.close_turn(fixtures.TURN_ID, "cancel")
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("factory_kind", ["reject", "eager_reject", "prestart"])
+async def test_setup_failure_fallback_waits_for_producer(factory_kind: str) -> None:
+    dependencies = _dependencies()
+    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
+    entered, release = asyncio.Event(), asyncio.Event()
+    original = dependencies["authority_provider"].prepare
+
+    async def held(**kwargs: Any) -> Any:
+        entered.set()
+        await release.wait()
+        return await original(**kwargs)
+
+    dependencies["authority_provider"].prepare = held
+    work = asyncio.create_task(facade.decide(fixtures.TURN_ID, fixtures._provider_context()))
+    await entered.wait()
+    loop = asyncio.get_running_loop()
+    previous = loop.get_task_factory()
+    rejected = RuntimeError("factory rejected")
+    owners: list[asyncio.Task[Any]] = []
+    wrappers: list[Any] = []
+    invocations = 0
+
+    def factory(loop: Any, coro: Any, **kwargs: Any) -> Any:
+        nonlocal invocations
+        invocations += 1
+        wrappers.append(coro)
+        if factory_kind == "eager_reject":
+            owners.append(asyncio.Task(coro, loop=loop, eager_start=True, **kwargs))
+        if factory_kind == "prestart":
+            task = asyncio.Task(coro, loop=loop, **kwargs)
+            owners.append(task)
+            task.cancel("prestart")
+            return task
+        raise rejected
+
+    # Existing caller task is created directly before configuring the factory.
+    closer = asyncio.Task(facade.close_turn(fixtures.TURN_ID, "cancel"), loop=loop)
+    loop.set_task_factory(factory)
+    try:
+        for _ in range(8):
+            await asyncio.sleep(0)
+        assert invocations == 1
+        assert dependencies["route_lifecycle"].close_calls == []
+        assert not closer.done()
+        assert dependencies["operations"]._fault is CoverageFaultCode.CLEANUP_REQUEST_FAILED
+    finally:
+        loop.set_task_factory(previous)
+        release.set()
+        results = await asyncio.gather(work, closer, *owners, return_exceptions=True)
+    assert isinstance(results[0], RuntimeError)
+    if factory_kind != "prestart":
+        assert results[1] is rejected
+    else:
+        assert isinstance(results[1], asyncio.CancelledError)
+    assert all(inspect.getcoroutinestate(coro) == inspect.CORO_CLOSED for coro in wrappers)
+    assert dependencies["operations"]._entries == {}
+    assert len(dependencies["route_lifecycle"].close_calls) == 1
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("factory_kind", ["default", "custom", "eager"])
+async def test_shared_owner_published_before_start_and_repeated_cancel(factory_kind: str) -> None:
+    dependencies = _dependencies()
+    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
+    await facade.decide(fixtures.TURN_ID, fixtures._provider_context())
+    entered, release = asyncio.Event(), asyncio.Event()
+    owners: list[asyncio.Task[Any]] = []
+    original = dependencies["route_lifecycle"].close_turn
+
+    async def held(**kwargs: Any) -> None:
+        record = facade._handoff.current
+        assert record is not None and record.cleanup is not None
+        assert record.cleanup.owner is asyncio.current_task()
+        owners.append(asyncio.current_task())
+        entered.set()
+        await release.wait()
+        await original(**kwargs)
+
+    dependencies["route_lifecycle"].close_turn = held
+    loop = asyncio.get_running_loop()
+    previous = loop.get_task_factory()
+    calls = 0
+
+    class TrustedTask(asyncio.Task[Any]):
+        def done(self) -> bool:
+            raise AssertionError("untrusted done")
+
+        def result(self) -> Any:
+            raise AssertionError("untrusted result")
+
+    def factory(loop: Any, coro: Any, **kwargs: Any) -> Any:
+        nonlocal calls
+        calls += 1
+        return TrustedTask(coro, loop=loop, eager_start=factory_kind == "eager", **kwargs)
+
+    closer = asyncio.Task(facade.close_turn(fixtures.TURN_ID, "cancel"), loop=loop)
+    if factory_kind != "default":
+        loop.set_task_factory(factory)
+    try:
+        await entered.wait()
+        loop.set_task_factory(previous)
+        closer.cancel("first")
+        await asyncio.sleep(0)
+        closer.cancel("second")
+        await asyncio.sleep(0)
+        assert not closer.done()
+        assert not asyncio.Future.done(owners[0])
+        release.set()
+        with pytest.raises(asyncio.CancelledError) as caught:
+            await closer
+        assert caught.value.args == ("first",)
+        assert calls == (0 if factory_kind == "default" else 1)
+        assert dependencies["operations"]._fault is None
+        assert dependencies["operations"]._entries == {}
+    finally:
+        loop.set_task_factory(previous)
+        release.set()
+        await asyncio.gather(closer, return_exceptions=True)
+        TrustedTask.done = asyncio.Task.done
+        TrustedTask.result = asyncio.Task.result
+
+
+class _HostileError(BaseException):
+    def add_note(self, note: str) -> None:
+        raise AssertionError("overridable note must not be called")
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("kind", ["scalar", "cancel", "self_join", "hostile_note"])
+async def test_cleanup_failures_are_terminal_and_failed_proof(kind: str) -> None:
+    dependencies = _dependencies()
+    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
+    await facade.decide(fixtures.TURN_ID, fixtures._provider_context())
+    primary = _HostileError("primary") if kind == "hostile_note" else BaseException("scalar")
+    observed: list[str] = []
+
+    async def routes(**kwargs: Any) -> None:
+        observed.append("route")
+        if kind == "cancel":
+            owner = asyncio.current_task()
+            assert owner is not None
+            owner.cancel("internal")
+            await asyncio.sleep(0)
+        elif kind == "self_join":
+            await facade.close_turn(fixtures.TURN_ID, "cancel")
+        else:
+            raise primary
+
+    async def citations(**kwargs: Any) -> None:
+        observed.append("citation")
+        if kind == "hostile_note":
+            raise ValueError("secondary")
+
+    dependencies["route_lifecycle"].close_turn = routes
+    dependencies["citation_registries"].close_turn = citations
+    with pytest.raises(BaseException) as caught:
+        await facade.close_turn(fixtures.TURN_ID, "cancel")
+    if kind in {"scalar", "hostile_note"}:
+        assert caught.value is primary
+    elif kind == "self_join":
+        assert str(caught.value) == "search_cleanup_self_join"
+    else:
+        assert isinstance(caught.value, asyncio.CancelledError)
+    assert observed == ["route", "citation"]
+    assert dependencies["operations"]._entries == {}
+    assert dependencies["operations"]._fault is CoverageFaultCode.CLEANUP_REQUEST_FAILED
+
+
+@pytest.mark.asyncio
+async def test_fallback_self_join_settles_and_preserves_setup_error() -> None:
+    dependencies = _dependencies()
+    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
+    await facade.decide(fixtures.TURN_ID, fixtures._provider_context())
+    observed: list[str] = []
+
+    async def routes(**kwargs: Any) -> None:
+        observed.append("route")
+        await facade.close_turn(fixtures.TURN_ID, "cancel")
+
+    dependencies["route_lifecycle"].close_turn = routes
+    setup = _HostileError("setup")
+
+    def reject(*args: Any, **kwargs: Any) -> Any:
+        raise setup
+
+    loop = asyncio.get_running_loop()
+    previous = loop.get_task_factory()
+    loop.set_task_factory(reject)
+    try:
+        with pytest.raises(_HostileError) as caught:
+            await facade.close_turn(fixtures.TURN_ID, "cancel")
+        assert caught.value is setup
+    finally:
+        loop.set_task_factory(previous)
+    assert observed == ["route"]
+    assert dependencies["citation_registries"].close_calls == [(fixtures.TURN_ID, "cancel")]
+    assert dependencies["operations"]._entries == {}
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("outcome", ["no_web", "success", "failure", "closed"])
+async def test_same_binding_terminal_duplicate_decision(outcome: str) -> None:
+    dependencies = _dependencies()
+    if outcome == "no_web":
+        dependencies["first_pass_wire_body_builder"] = lambda _: b""
+    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
+    if outcome == "closed":
+        await facade.close_turn(fixtures.TURN_ID, "cancel")
+    else:
+        plan = await facade.decide(fixtures.TURN_ID, fixtures._provider_context())
+        if outcome == "success":
+            await facade.answer(fixtures.TURN_ID, plan)
+        elif outcome == "failure":
+
+            async def failing(**kwargs: Any) -> Any:
+                raise ValueError("producer")
+
+            dependencies["adapter_authorizer"].authorize = failing
+            with pytest.raises(ValueError, match="producer"):
+                await facade.answer(fixtures.TURN_ID, plan)
+    calls = list(dependencies["authority_provider"]._events)
+    with pytest.raises(PermissionError, match="search_operation_already_used"):
+        await facade.decide(fixtures.TURN_ID, fixtures._provider_context())
+    assert dependencies["authority_provider"]._events == calls
+    assert dependencies["operations"]._entries == {}
+
+
+@pytest.mark.asyncio
+async def test_old_direct_close_cannot_mutate_admitted_replacement_and_storage_is_bounded() -> None:
+    dependencies = _dependencies()
+    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
+    tracker = dependencies["operations"]
+    admission = dependencies["resolve_admission"](fixtures.TURN_ID)
+    original_authority = dependencies["authority_provider"].prepare
+    original_policy = dependencies["mode_policy"].decide
+
+    async def authority(**kwargs: Any) -> Any:
+        source = await original_authority(
+            turn_id=fixtures.TURN_ID, provider_context=kwargs["provider_context"]
+        )
+        return replace(
+            source,
+            turn_id=admission.turn_id,
+            session_id=admission.context_session_id,
+            reasoning=replace(
+                source.reasoning, turn_id=admission.turn_id, session_id=admission.context_session_id
+            ),
+        )
+
+    def intent(**kwargs: Any) -> Any:
+        return search_workflow.SearchRequestIntent(
+            turn_id=admission.turn_id,
+            query_fragment="What is current in Singapore?",
+            locale="en",
+            freshness_need="current",
+            result_cap=4,
+        )
+
+    async def policy(*args: Any) -> Any:
+        decision = await original_policy(*args)
+        route = decision.search_authorization.model_copy(
+            update={"turn_id": admission.turn_id, "session_id": admission.context_session_id}
+        )
+        return decision.model_copy(update={"search_authorization": route})
+
+    dependencies["authority_provider"].prepare = authority
+    dependencies["intent_builder"].build = intent
+    dependencies["mode_policy"].decide = policy
+    facade._handoff.resolve_admission = lambda _: admission
+    old_plan = await facade.decide(admission.turn_id, fixtures._provider_context())
+    await facade.answer(admission.turn_id, old_plan)
+    old_record = facade._handoff.current
+    entered, release = asyncio.Event(), asyncio.Event()
+    original_close = dependencies["route_lifecycle"].close_turn
+
+    async def held_close(**kwargs: Any) -> None:
+        if kwargs["turn_id"] == fixtures.TURN_ID:
+            entered.set()
+            await release.wait()
+        await original_close(**kwargs)
+
+    dependencies["route_lifecycle"].close_turn = held_close
+    closing = asyncio.create_task(facade.close_turn(fixtures.TURN_ID, "cancel"))
+    try:
+        await entered.wait()
+        for _ in range(8):
+            binding = tracker.require_active_turn(
+                household_id=admission.household_id, turn_id=admission.turn_id
+            )
+            tracker.seal_turn(binding).require_drained()
+            tracker.retire_turn(binding)
+            admission = SessionAdmission(fixtures.HOUSEHOLD_ID, uuid4(), context_session_id=uuid4())
+            tracker.admit_turn(
+                household_id=admission.household_id, turn_id=admission.turn_id, permit=None
+            )
+            plan = await facade.decide(admission.turn_id, fixtures._provider_context())
+            current = facade._handoff.current
+            assert current is not old_record and current.plan is plan
+            assert len(tracker._entries) == 1
+            with pytest.raises(PermissionError, match="search_plan"):
+                await facade.answer(admission.turn_id, old_plan)
+            release.set()
+            await closing
+            assert facade._handoff.current is current and current.plan is plan
+            await facade.close_turn(admission.turn_id, "cancel")
+            assert current.lease is None and current.cleanup is None and current.plan is None
+    finally:
+        release.set()
+        await closing
+        await facade.close_turn(admission.turn_id, "cancel")
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("target", ["authority", "route"])
+@pytest.mark.parametrize("field", ["household_id", "session_id", "turn_id"])
+async def test_prepared_and_issued_authority_matches_admission(target: str, field: str) -> None:
+    dependencies = _dependencies()
+    if target == "authority":
+        original = dependencies["authority_provider"].prepare
+
+        async def authority(**kwargs: Any) -> Any:
+            result = await original(**kwargs)
+            wrong = uuid4()
+            return replace(
+                result, **{field: wrong}, reasoning=replace(result.reasoning, **{field: wrong})
+            )
+
+        dependencies["authority_provider"].prepare = authority
+    else:
+        original = dependencies["mode_policy"].decide
+
+        async def policy(*args: Any) -> Any:
+            result = await original(*args)
+            return result.model_copy(
+                update={
+                    "search_authorization": result.search_authorization.model_copy(
+                        update={field: uuid4()}
+                    )
+                }
+            )
+
+        dependencies["mode_policy"].decide = policy
+    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
+    with pytest.raises(PermissionError, match="search_(authority|route)"):
+        await facade.decide(fixtures.TURN_ID, fixtures._provider_context())
+    assert dependencies["adapter_authorizer"].calls == []
+    assert dependencies["operations"]._entries == {}
+
+
+@pytest.mark.asyncio
+async def test_pending_body_and_rejected_admission_does_not_consume_plan() -> None:
+    dependencies = _dependencies()
+    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
+    plan = await facade.decide(fixtures.TURN_ID, fixtures._provider_context())
+    tracker = dependencies["operations"]
+    binding = tracker.require_active_turn(
+        household_id=fixtures.HOUSEHOLD_ID, turn_id=fixtures.TURN_ID
+    )
+    drain = tracker.seal_turn(binding)
+    with pytest.raises(RuntimeError, match="operation_pending"):
+        drain.require_drained()
+    with pytest.raises(RuntimeError, match="operation_turn_sealed"):
+        await facade.answer(fixtures.TURN_ID, plan)
+    assert facade._handoff.current.plan is plan
+    assert dependencies["adapter_authorizer"].calls == []
+    await facade.close_turn(fixtures.TURN_ID, "cancel")
+    drain.require_drained()
+    tracker.retire_turn(binding)
+
+
+@pytest.mark.asyncio
+async def test_concurrent_answer_does_not_reconsume_plan() -> None:
+    dependencies = _dependencies()
+    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
+    plan = await facade.decide(fixtures.TURN_ID, fixtures._provider_context())
+    entered, release = asyncio.Event(), asyncio.Event()
+    original = dependencies["adapter_authorizer"].authorize
+
+    async def held(**kwargs: Any) -> Any:
+        entered.set()
+        await release.wait()
+        return await original(**kwargs)
+
+    dependencies["adapter_authorizer"].authorize = held
+    work = asyncio.create_task(facade.answer(fixtures.TURN_ID, plan))
+    try:
+        await entered.wait()
+        with pytest.raises(PermissionError, match="search_plan"):
+            await facade.answer(fixtures.TURN_ID, plan)
+        release.set()
+        await work
+        assert len(dependencies["adapter_authorizer"].calls) == 1
+    finally:
+        release.set()
+        await asyncio.gather(work, return_exceptions=True)
+        await facade.close_turn(fixtures.TURN_ID, "cancel")
+
+
+@pytest.mark.asyncio
+async def test_failure_hands_off_before_method_exit_and_external_close_coalesces() -> None:
+    dependencies = _dependencies()
+    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
+    plan = await facade.decide(fixtures.TURN_ID, fixtures._provider_context())
+    failure = _HostileError("producer failure")
+    cleanup_entered, cleanup_release, caller_release = (
+        asyncio.Event(),
+        asyncio.Event(),
+        asyncio.Event(),
+    )
+    returned = asyncio.Event()
+    observed: list[Any] = []
+
+    async def failing(**kwargs: Any) -> Any:
+        raise failure
+
+    original = dependencies["route_lifecycle"].close_turn
+
+    async def held(**kwargs: Any) -> None:
+        assert facade._handoff.current.producer_quiescent.done()
+        cleanup_entered.set()
+        await cleanup_release.wait()
+        await original(**kwargs)
+
+    dependencies["adapter_authorizer"].authorize = failing
+    dependencies["route_lifecycle"].close_turn = held
+
+    async def caller() -> None:
+        try:
+            await facade.answer(fixtures.TURN_ID, plan)
+        except BaseException as error:
+            observed.append(error)
+        returned.set()
+        await caller_release.wait()
+
+    work = asyncio.create_task(caller())
+    closer = None
+    try:
+        await cleanup_entered.wait()
+        record = facade._handoff.current
+        owner = record.cleanup.owner
+        assert record.producer_quiescent.done() and not returned.is_set()
+        closer = asyncio.create_task(facade.close_turn(fixtures.TURN_ID, "error"))
+        work.cancel("later")
+        await asyncio.sleep(0)
+        work.cancel("again")
+        await asyncio.sleep(0)
+        assert record.cleanup.owner is owner and not owner.done()
+        cleanup_release.set()
+        await closer
+        await returned.wait()
+        assert observed == [failure]
+        assert not work.done()
+        assert dependencies["operations"]._entries == {}
+        assert len(dependencies["route_lifecycle"].close_calls) == 1
+    finally:
+        cleanup_release.set()
+        caller_release.set()
+        await asyncio.gather(work, *(() if closer is None else (closer,)), return_exceptions=True)
+
+
+@pytest.mark.asyncio
+async def test_concurrent_wide_close_added_during_citation_await_is_not_lost() -> None:
+    dependencies = _dependencies()
+    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
+    await facade.decide(fixtures.TURN_ID, fixtures._provider_context())
+    entered, release = asyncio.Event(), asyncio.Event()
+    original = dependencies["citation_registries"].close_turn
+
+    async def held(**kwargs: Any) -> None:
+        if kwargs["reason"] == "cancel":
+            entered.set()
+            await release.wait()
+        await original(**kwargs)
+
+    dependencies["citation_registries"].close_turn = held
+    narrow = asyncio.create_task(facade.close_turn(fixtures.TURN_ID, "cancel"))
+    wide = None
+    try:
+        await entered.wait()
+        owner = facade._handoff.current.cleanup.owner
+        wide = asyncio.create_task(facade.close_turn(fixtures.TURN_ID, "stop"))
+        await asyncio.sleep(0)
+        assert facade._handoff.current.cleanup.owner is owner
+        release.set()
+        await asyncio.gather(narrow, wide)
+        assert dependencies["citation_registries"].close_calls == [
+            (fixtures.TURN_ID, "cancel"),
+            (fixtures.TURN_ID, "stop"),
+        ]
+    finally:
+        release.set()
+        await asyncio.gather(narrow, *(() if wide is None else (wide,)), return_exceptions=True)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("late_close", [False, True])
+async def test_actual_two_pass_body_and_late_citation_cleanup(late_close: bool) -> None:
+    dependencies = _dependencies()
+    clock = FakeClock(fixtures.NOW)
+    registry = CitationRegistry(
+        session_id=fixtures.SESSION_ID,
+        clock=clock,
+        provider_review_version="provider-review-v1",
+        policy_version="policy-v1",
+    )
+    dependencies["citation_registries"].registry = registry
+    receipts = two_pass.ReceiptWriter()
+    source = two_pass._source("https://public.example.test/weather", "Temperature is 25 C.")
+    source = source.model_copy(update={"observed_at": fixtures.NOW})
+    search = two_pass.Search((source,))
+    entered, release, terminal = asyncio.Event(), asyncio.Event(), asyncio.Event()
+    original_record = receipts.record
+
+    async def held_receipt(*args: Any) -> Any:
+        entered.set()
+        try:
+            await release.wait()
+            return await original_record(*args)
+        finally:
+            terminal.set()
+
+    receipts.record = held_receipt
+    orchestrator = TwoPassSearchOrchestrator(
+        search=search,
+        source_gate=SourceGate(two_pass.Resolver()),
+        normalizer=SourceNormalizer(commitment_root=b"n" * 32, key_id="normalizer-v1"),
+        citations=registry,
+        reasoner=two_pass.Reasoner(),
+        receipts=receipts,
+    )
+    dependencies["orchestrator_factory"].build_for = lambda **_: orchestrator
+    original_close = dependencies["citation_registries"].close_turn
+
+    async def citation_close(**kwargs: Any) -> None:
+        assert terminal.is_set()
+        registry.dismiss(turn_id=kwargs["turn_id"])
+        await original_close(**kwargs)
+
+    dependencies["citation_registries"].close_turn = citation_close
+    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
+    plan = await facade.decide(fixtures.TURN_ID, fixtures._provider_context())
+    original_authorize = dependencies["adapter_authorizer"].authorize
+
+    async def authorize(**kwargs: Any) -> Any:
+        request = await original_authorize(**kwargs)
+        return request.model_copy(
+            update={
+                "route_consumption": request.route_consumption.model_copy(
+                    update={"expires_at": plan.route.expires_at}
+                )
+            }
+        )
+
+    dependencies["adapter_authorizer"].authorize = authorize
+    work = asyncio.create_task(facade.answer(fixtures.TURN_ID, plan))
+    closer = None
+    tracker = dependencies["operations"]
+    binding = tracker.require_active_turn(
+        household_id=fixtures.HOUSEHOLD_ID, turn_id=fixtures.TURN_ID
+    )
+    try:
+        async with asyncio.timeout(3):
+            await entered.wait()
+        if late_close:
+            closer = asyncio.create_task(facade.close_turn(fixtures.TURN_ID, "cancel"))
+            await asyncio.sleep(0)
+        drain = tracker.seal_turn(binding)
+        with pytest.raises(RuntimeError, match="operation_pending"):
+            drain.require_drained()
+        assert not terminal.is_set() and not work.done()
+        release.set()
+        with pytest.raises((RuntimeError, PermissionError)):
+            await work
+        if closer is not None:
+            await closer
+        drain.require_drained()
+        assert len(search.requests) == 1 and len(receipts.drafts) == 1
+        assert registry.count == 0
+        assert dependencies["citation_registries"].close_calls
+        tracker.retire_turn(binding)
+    finally:
+        release.set()
+        await asyncio.gather(work, *(() if closer is None else (closer,)), return_exceptions=True)
+        await facade.close_turn(fixtures.TURN_ID, "cancel")
+
+
+@pytest.mark.asyncio
+async def test_direct_terminal_close_attempts_both_and_uses_base_note() -> None:
+    dependencies = _dependencies()
+    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
+    primary = _HostileError("route")
+    observed: list[str] = []
+
+    async def routes(**kwargs: Any) -> None:
+        observed.append("route")
+        raise primary
+
+    async def citations(**kwargs: Any) -> None:
+        observed.append("citation")
+        raise ValueError("citation")
+
+    dependencies["route_lifecycle"].close_turn = routes
+    dependencies["citation_registries"].close_turn = citations
+    for _ in range(2):
+        with pytest.raises(_HostileError) as caught:
+            await facade.close_turn(fixtures.TURN_ID, "stop")
+        assert caught.value is primary
+    assert observed == ["route", "citation", "route", "citation"]
+    assert facade._handoff.current.cleanup is None
+    assert dependencies["operations"]._entries == {}
