# search-operation-handoff incremental review accepted-v3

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

## apps/core/src/tuntun_core/bootstrap/container.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/search-operation-handoff-review-before/apps/core/src/tuntun_core/bootstrap/container.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/container.py
index 46c9336..52f8125 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/search-operation-handoff-review-before/apps/core/src/tuntun_core/bootstrap/container.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/container.py
@@ -352,21 +352,21 @@ from tuntun_core.services.search.route_authorization import (
 from tuntun_core.services.search.workflow import (
     AttemptBackedSearchOrchestratorFactory,
     ControlledSearchWorkflow,
     ExactBodySearchReasoningRedactionReceipts,
     InMemoryCitationRegistryManager,
     ProviderContextSearchIntentBuilder,
     SearchReasoningAuthorityMaterial,
     SearchRequestIntent,
     SearchTurnAuthorityContext,
 )
-from tuntun_core.services.sessions.manager import SessionManager
+from tuntun_core.services.sessions.manager import SessionAdmission, SessionManager
 from tuntun_core.services.sessions.turn_coordinator import (
     OfflineActionRouterPort,
     OfflineRecognizerPort,
     TurnCoordinator,
 )
 from tuntun_core.services.storage_time import utc_storage
 from tuntun_core.services.transactions.identity_uow import (
     IdentityUnitOfWork,
     IdentityUnitOfWorkFactory,
 )
@@ -2679,20 +2679,28 @@ class ProductionContainer:
         """Compose the production-owned CW02 controlled-search workflow for this app."""
 
         if self.controlled_search is not None:
             raise RuntimeError("controlled_search_already_composed")
         if self.task1_identity is None or self.identity_lifecycle is None:
             raise RuntimeError("controlled_search_identity_runtime_required")
         if self.privacy_post_response is None:
             raise RuntimeError("controlled_search_privacy_runtime_required")
         if self.turn_coordinator is None or self.session_manager is None:
             raise RuntimeError("controlled_search_turn_runtime_required")
+        sessions = self.session_manager
+
+        def resolve_search_admission(turn_id: UUID) -> SessionAdmission:
+            admission = sessions.active
+            if admission is None or admission.turn_id != turn_id:
+                raise PermissionError("search_admission_unavailable")
+            return admission
+
         runtime_provider_identities = self._runtime_provider_identities
         provider_secret_provider = self._provider_secret_provider
         if (
             runtime_provider_identities is None
             or provider_secret_provider is None
             or type(runtime_provider_identities)
             is not _FixedPathKeychainRuntimeProviderIdentityReader
         ):
             raise RuntimeError("controlled_search_provider_runtime_required")
         if type(commitment_root) is not bytes or len(commitment_root) != 32:
@@ -2827,22 +2835,24 @@ class ProductionContainer:
                 attestation_key_id=commitment_key_id,
             )
             if search_capability_probe is not None:
                 search_adapters.register_openai(search_capability_probe, tracked_openai_search)
             citation_registries = InMemoryCitationRegistryManager(
                 source_gate=source_gate,
                 head_transport=head_transport,
                 clock=clock,
             )
             workflow = ControlledSearchWorkflow(
+                operations=cast(PrivacyOperationTracker, self.core.operations),
+                resolve_admission=resolve_search_admission,
                 authority_provider=_ProductionSearchTurnAuthorityProvider(
-                    sessions=self.session_manager,
+                    sessions=sessions,
                     identity=identity,
                     profiles=profiles,
                     uow_factory=uow_factory,
                     privacy_authority=privacy_authority,
                     consent_evidence=cast(
                         _SearchConsentEvidencePort,
                         self.task1_identity.identity_services.consent_evidence,
                     ),
                     clock=clock,
                 ),

## apps/core/src/tuntun_core/workflows/langgraph_adapter.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/search-operation-handoff-review-before/apps/core/src/tuntun_core/workflows/langgraph_adapter.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/workflows/langgraph_adapter.py
index c40558c..23b17fc 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/search-operation-handoff-review-before/apps/core/src/tuntun_core/workflows/langgraph_adapter.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/workflows/langgraph_adapter.py
@@ -209,21 +209,24 @@ class LangGraphConversationEngine:
         )
 
     def cancellation_count(self) -> int:
         return len(self._cancelled)
 
     def _owns_controlled_search_turn(self, turn_id: UUID) -> bool:
         try:
             context = self.ephemeral.get(turn_id)
         except BaseException:
             return False
-        return type(context.get(_SEARCH_BRANCH_KEY)) is ControlledSearchPlannedBranch
+        branch = context.get(_SEARCH_BRANCH_KEY)
+        return type(branch) is ControlledSearchPlannedBranch or (
+            context.get(_SEARCH_DECISION_STARTED_KEY) is True and branch is None
+        )
 
     async def _close_controlled_search_once(
         self,
         turn_id: UUID,
         reason: SearchCloseReason,
     ) -> tuple[BaseException | None, bool]:
         if self._controlled_search is None:
             return None, False
         task = self._search_close_tasks.get(turn_id)
         if task is None:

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

## tests/integration/api/test_guest_bootstrap.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/search-operation-handoff-review-before/tests/integration/api/test_guest_bootstrap.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_guest_bootstrap.py
index 451f9a4..85ee2cf 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/search-operation-handoff-review-before/tests/integration/api/test_guest_bootstrap.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_guest_bootstrap.py
@@ -14,21 +14,26 @@ from fastapi.routing import APIRoute
 from tuntun_contracts.budget import BudgetReconciliationRequest
 from tuntun_contracts.identity import IdentityDecision, IdentityStatus, PersonaProjection
 from tuntun_contracts.ports import TurnInput, TurnOutput
 from tuntun_contracts.reachy import SafetyReceipt
 from tuntun_contracts.search import CitationInspection
 from tuntun_core.api.app import create_app
 from tuntun_core.api.dependencies import SimulatedGuestAppDependencies
 from tuntun_core.bootstrap.container import ControlledSearchProductionRuntime, ProductionContainer
 from tuntun_core.config.paths import ApplicationPaths
 from tuntun_core.offline.local_asr import LocalAsrRecognizer
-from tuntun_core.services.personalized_turn_context import ProviderTurnContext, TranscribedTurn
+from tuntun_core.services.personalized_turn_context import (
+    ProviderTurnContext,
+    TranscribedTurn,
+    provider_messages_sha256,
+)
+from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
 from tuntun_core.services.providers.attempts import TransientProviderError
 from tuntun_core.services.providers.search_capability_probe import SearchAdapterRegistry
 from tuntun_core.services.resilience import build_production_resilience_runtime
 from tuntun_core.services.search.active_tasks import SearchFirstPassTaskCanceller
 from tuntun_core.services.search.provider_execution import SearchProviderExecutionAuthority
 from tuntun_core.services.search.route_authorization import (
     SearchActiveTaskRegistry,
     SearchRouteTurnLifecycle,
 )
 from tuntun_core.services.search.workflow import (
@@ -285,22 +290,21 @@ class _SearchRedactionReceiptRepository:
 
 class _SearchConsentEvidence:
     async def require(self, *args: object, **kwargs: object) -> object:
         del args, kwargs
         raise AssertionError("production composition test must not inspect consent")
 
 
 class _SearchCore(_Core):
     def __init__(self, clock: FakeClock) -> None:
         super().__init__(clock)
-        # This isolated legacy composition has no operation-tracked session owner.
-        self.operations = None
+        self.operations = PrivacyOperationTracker(None)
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
@@ -1320,31 +1324,32 @@ async def test_stopped_container_rejects_guest_binding_before_publication() -> N
     assert container.simulated_guest_app is None
 
 
 @pytest.mark.asyncio
 async def test_production_container_composes_controlled_search_runtime_and_installs_routes(
     monkeypatch: pytest.MonkeyPatch,
     tmp_path: Path,
 ) -> None:
     reachy = _Reachy()
     clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
+    core = _SearchCore(clock)
     coordinator = TurnCoordinator(
         budget=_Budget(),
         reachy=reachy,
         clock=clock,
+        operations=core.operations,
     )
     session_manager = RealSessionManager(coordinator)
     process_lease = object()
     startup = _Startup(process_lease)
     reconciler = object()
     lifecycle = _Lifecycle(reconciler, startup)
-    core = _SearchCore(clock)
     task1_identity = _SearchTask1Identity(core.sqlcipher_uow_factory)
     provider_secrets = _ProviderSecrets()
     container = ProductionContainer(
         core=core,  # type: ignore[arg-type]
         core_process_lease=process_lease,  # type: ignore[arg-type]
         budget_reconciler=reconciler,  # type: ignore[arg-type]
         startup_turn_recovery=startup,  # type: ignore[arg-type]
         budget_lifecycle=lifecycle,  # type: ignore[arg-type]
         turn_coordinator=coordinator,
         session_manager=session_manager,
@@ -1369,20 +1374,43 @@ async def test_production_container_composes_controlled_search_runtime_and_insta
 
     assert container.controlled_search is runtime
     assert provider_secrets.reads == []
     assert type(runtime.workflow) is ControlledSearchWorkflow
     assert type(runtime.citation_inspection) is InMemoryCitationRegistryManager
     assert (
         type(task1_identity.search_active_tasks._cancellers["controlled-openai-search"])  # noqa: SLF001
         is SearchFirstPassTaskCanceller
     )
     workflow = cast(ControlledSearchWorkflow, runtime.workflow)
+    assert workflow._operations is core.operations
+    turn_id = uuid4()
+    messages = (
+        {"role": "system", "content": "synthetic system"},
+        {"role": "user", "content": "synthetic admission check"},
+    )
+    context = ProviderTurnContext(
+        messages=messages,
+        reply_mode="en",
+        prompt_bundle_sha256="a" * 64,
+        provider_messages_sha256=provider_messages_sha256(messages),
+    )
+    # These calls must stop before the forbidden identity/SQL/provider leaves.
+    with pytest.raises(PermissionError, match="search_admission_unavailable"):
+        await workflow.decide(turn_id, context)
+    admission = await session_manager.open(uuid4(), turn_id, context_session_id=uuid4())
+    try:
+        assert workflow._resolve_admission(turn_id) is admission
+        with pytest.raises(PermissionError, match="search_admission_unavailable"):
+            await workflow.decide(uuid4(), context)
+    finally:
+        await session_manager.finish(turn_id)
+    assert provider_secrets.reads == []
     assert type(workflow._intent_builder) is ProviderContextSearchIntentBuilder  # noqa: SLF001
     assert type(workflow._orchestrator_factory) is AttemptBackedSearchOrchestratorFactory  # noqa: SLF001
     assert type(workflow._route_lifecycle) is SearchRouteTurnLifecycle  # noqa: SLF001
 
     installed = container.install_simulated_guest_app(
         ports=_Ports(),
         completed_audio=_CompletedAudio(),
         household_id=uuid4(),
         device_id=uuid4(),
         loopback_host="127.0.0.1",

## tests/integration/search/test_search_operation_engine_handoff.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/search-operation-handoff-review-before/tests/integration/search/test_search_operation_engine_handoff.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/search/test_search_operation_engine_handoff.py
index e69de29..06782bc 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/search-operation-handoff-review-before/tests/integration/search/test_search_operation_engine_handoff.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/search/test_search_operation_engine_handoff.py
@@ -0,0 +1,501 @@
+from __future__ import annotations
+
+import asyncio
+from datetime import timedelta
+from types import SimpleNamespace
+from uuid import UUID, uuid4
+
+import pytest
+import tuntun_core.services.search.workflow as workflow_module
+from tuntun_contracts.ports import TurnInput
+from tuntun_contracts.search import SearchFirstPassResult, SearchSourceCandidate
+from tuntun_core.adapters.reachy.completed_audio import (
+    BoundedCompletedTurnAudio,
+    PersistentTurnAudioClaims,
+)
+from tuntun_core.bootstrap.container import build_workflow
+from tuntun_core.services.budget.guard import BudgetGuard
+from tuntun_core.services.privacy.operation_lifetime import OperationLease, PrivacyOperationTracker
+from tuntun_core.services.search.normalizer import SourceNormalizer
+from tuntun_core.services.search.route_authorization import (
+    SearchRouteRevocationEffects,
+    SearchRouteRevocationOutbox,
+    SearchRouteTurnLifecycle,
+)
+from tuntun_core.services.search.source_gate import SourceGate
+from tuntun_core.services.search.two_pass import TwoPassSearchOrchestrator
+from tuntun_core.services.search.workflow import (
+    ControlledSearchWorkflow,
+    InMemoryCitationRegistryManager,
+)
+from tuntun_core.services.sessions.manager import SessionManager
+from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, TurnCoordinator
+from tuntun_core.workflows.conversation import (
+    SYNTHETIC_NO_PROVIDER_TRANSPORT,
+    BaselineNoWebBranch,
+    OfflineOnlyBranch,
+)
+from tuntun_core.workflows.nodes import _SEARCH_BRANCH_KEY, _SEARCH_DECISION_STARTED_KEY
+from tuntun_testing.fake_clock import FakeClock
+
+from tests.contract.reachy.test_completed_turn_audio import _Chunks, _CompletedAudioSource, _stream
+from tests.integration.budget.test_turn_cancellation_drain import _SyntheticReachy
+from tests.integration.search import test_controlled_search_workflow_composition as composition
+from tests.integration.search import test_search_workflow_branching as branching
+from tests.integration.search import test_two_pass_search as two_pass
+from tests.security.search.test_redirect_gate import HeadTransport
+
+pytest_plugins = ("tests.fixtures.provider_routes", "tests.fixtures.budget")
+
+_SOURCE = "https://public.example.test/weather"
+
+
+async def _wait(event: asyncio.Event) -> None:
+    async with asyncio.timeout(5):
+        await event.wait()
+
+
+class _Gate:
+    """Producer termination is independent of route/citation cleanup."""
+
+    def __init__(self) -> None:
+        self.entered = asyncio.Event()
+        self.release = asyncio.Event()
+        self.terminal = asyncio.Event()
+
+    async def wait(self) -> None:
+        self.entered.set()
+        try:
+            await self.release.wait()
+        finally:
+            self.terminal.set()
+
+
+class _ContextProvider:
+    async def prepare(self, turn_id, transcript):
+        assert turn_id == composition.TURN_ID
+        assert transcript == "private-transcript"
+        return composition._provider_context()
+
+
+class _Search:
+    def __init__(self, clock) -> None:
+        self.clock = clock
+        self.requests = []
+
+    async def search(self, request):
+        self.requests.append(request)
+        return SearchFirstPassResult(
+            schema_version="1.0",
+            turn_id=request.turn_id,
+            route_authorization_id=request.route_authorization_id,
+            sources=(
+                SearchSourceCandidate(
+                    schema_version="1.0",
+                    source_url=_SOURCE,
+                    observed_at=self.clock.now(),
+                    title="Synthetic weather",
+                    cited_text="Temperature is 25 C.",
+                ),
+            ),
+            response_commitment=composition._commitment(),
+            observed_at=self.clock.now(),
+        )
+
+
+class _Orchestrators:
+    def __init__(self, search, gate, reasoner, receipts) -> None:
+        self.search, self.gate = search, gate
+        self.reasoner, self.receipts = reasoner, receipts
+
+    def build_for(self, *, planned, citations):
+        return TwoPassSearchOrchestrator(
+            search=self.search,
+            source_gate=self.gate,
+            normalizer=SourceNormalizer(
+                commitment_root=b"n" * 32, key_id="search-normalization-v1"
+            ),
+            citations=citations,
+            reasoner=self.reasoner,
+            receipts=self.receipts,
+        )
+
+
+class _AdapterAuthorizer(composition._AdapterAuthorizer):
+    async def authorize(self, **kwargs):
+        request = await super().authorize(**kwargs)
+        # The composition fixture's fake orchestrator did not check expiry equality.
+        # The actual orchestrator requires the claim and issued route to match.
+        return request.model_copy(
+            update={
+                "route_consumption": request.route_consumption.model_copy(
+                    update={"expires_at": composition.NOW + timedelta(seconds=30)}
+                )
+            }
+        )
+
+
+@pytest.fixture
+def harness(route_uow_factory, catalog, provider_reviews, budget_evidence):
+    clock = FakeClock(composition.NOW)
+    tracker = PrivacyOperationTracker(None)
+    budget = BudgetGuard(
+        route_uow_factory,
+        clock,
+        catalog,
+        provider_reviews,
+        budget_evidence,
+        hard_limit=150_000_000,
+        soft_limit=100_000_000,
+    )
+    coordinator = TurnCoordinator(budget, _SyntheticReachy(), clock, operations=tracker)
+    sessions = SessionManager(coordinator)
+    events = []
+    authority = composition._AuthorityProvider(events, workflow_module)
+    source_gate = SourceGate(two_pass.Resolver())
+    head = HeadTransport()
+    head.route(_SOURCE, status=200)
+    citations = InMemoryCitationRegistryManager(
+        source_gate=source_gate, head_transport=head, clock=clock
+    )
+    search = _Search(clock)
+    reasoner = two_pass.Reasoner()
+    receipts = two_pass.ReceiptWriter()
+    lifecycle = SearchRouteTurnLifecycle(
+        uow_factory=route_uow_factory,
+        revocation_effects=SearchRouteRevocationEffects(SearchRouteRevocationOutbox()),
+        clock=clock.now,
+    )
+
+    def resolve_admission(turn_id: UUID):
+        admission = sessions.active
+        if admission is None or admission.turn_id != turn_id:
+            raise PermissionError("search_admission_unavailable")
+        return admission
+
+    facade = ControlledSearchWorkflow(
+        operations=tracker,
+        resolve_admission=resolve_admission,
+        authority_provider=authority,
+        intent_builder=composition._IntentBuilder(events, workflow_module),
+        mode_policy=composition._ModePolicy(events),
+        adapter_authorizer=_AdapterAuthorizer(events),
+        orchestrator_factory=_Orchestrators(search, source_gate, reasoner, receipts),
+        citation_registries=citations,
+        route_lifecycle=lifecycle,
+        first_pass_wire_body_builder=composition._first_pass_wire_body,
+        commitment_root=composition.ROOT,
+        request_commitment_key_id=composition.KEY_ID,
+    )
+    turn = TurnInput(
+        turn_id=composition.TURN_ID, household_id=composition.HOUSEHOLD_ID, device_id=uuid4()
+    )
+    stream = _stream(turn, _Chunks((b"private-audio",)))
+    audio_source = _CompletedAudioSource(stream)
+    audio = BoundedCompletedTurnAudio(
+        audio_source, PersistentTurnAudioClaims(route_uow_factory, clock)
+    )
+    ports = branching._Ports(events, "The current synthetic weather is mild.")
+    return SimpleNamespace(
+        tracker=tracker,
+        coordinator=coordinator,
+        sessions=sessions,
+        events=events,
+        authority=authority,
+        citations=citations,
+        search=search,
+        reasoner=reasoner,
+        receipts=receipts,
+        lifecycle=lifecycle,
+        facade=facade,
+        turn=turn,
+        stream=stream,
+        audio_source=audio_source,
+        audio=audio,
+        ports=ports,
+        head=head,
+    )
+
+
+async def _start(h, kind, *, provider_egress=None):
+    await h.sessions.open(
+        h.turn.household_id, h.turn.turn_id, context_session_id=composition.SESSION_ID
+    )
+    public = build_workflow(
+        h.ports,
+        h.audio,
+        h.coordinator,
+        context_provider=_ContextProvider(),
+        provider_egress=provider_egress or branching._provider_egress(h.events),
+        controlled_search=h.facade,
+        session_manager=h.sessions,
+        workflow_name=kind,
+    )
+    return public, asyncio.create_task(public.run(h.turn))
+
+
+def _assert_terminal(h, public):
+    assert h.sessions.active is None
+    assert h.coordinator.state is CoordinatorState.IDLE
+    assert h.coordinator.tracked_attempts(h.turn.turn_id) == frozenset()
+    assert public._cleanup_reason_codes == []
+    assert h.audio_source.closed == [h.stream]
+    assert h.audio_source.open_streams == 0
+    assert not any(event.startswith("baseline.") for event in h.events)
+
+
+async def _settle(h, tasks, gates=()):
+    for gate in gates:
+        gate.release.set()
+    if h.sessions.active is not None:
+        tasks = (*tasks, asyncio.create_task(h.sessions.cancel(h.turn.turn_id, "test_cleanup")))
+    async with asyncio.timeout(5):
+        await asyncio.gather(*tasks, return_exceptions=True)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("kind", ["linear", "langgraph"])
+async def test_real_engines_finish_search_before_session_and_retain_citations(
+    harness, monkeypatch, kind
+):
+    h = harness
+    order = []
+    original_finish_body = OperationLease.finish_body
+    original_finish = SessionManager.finish
+
+    def finish_body(lease):
+        original_finish_body(lease)
+        if lease._tracker is h.tracker:
+            order.append("search.finished")
+
+    async def finish(manager, turn_id):
+        if manager is h.sessions:
+            assert order == ["search.finished"]
+            order.append("session.finish")
+        return await original_finish(manager, turn_id)
+
+    monkeypatch.setattr(OperationLease, "finish_body", finish_body)
+    monkeypatch.setattr(SessionManager, "finish", finish)
+    public, run = await _start(h, kind)
+    try:
+        async with asyncio.timeout(5):
+            output = await asyncio.shield(run)
+        assert output.outcome == "completed"
+        assert order == ["search.finished", "session.finish"]
+        _assert_terminal(h, public)
+        assert len(h.search.requests) == len(h.reasoner.requests) == len(h.receipts.drafts) == 1
+        assert output.citation_ids == (h.reasoner.requests[0].excerpts[0].citation_id,)
+        assert output.citation_marker_paths == (
+            f"/citations/{output.citation_ids[0]}/inspect?turn_id={h.turn.turn_id}",
+        )
+        assert len(h.citations._registries) == 1
+        assert h.citations._registries[composition.SESSION_ID].count == 1
+        inspection = await h.citations.inspect(
+            output.citation_ids[0], h.turn.turn_id, composition.SESSION_ID
+        )
+        assert inspection.citation_id == output.citation_ids[0]
+        assert len(h.citations._registries) == 1
+        assert h.citations._registries[composition.SESSION_ID].count == 1
+        assert h.head.requests == [("HEAD", _SOURCE)]
+        await h.facade.close_turn(h.turn.turn_id, "cancel")
+        assert order == ["search.finished", "session.finish"]
+        with pytest.raises(PermissionError):
+            await h.citations.inspect(
+                output.citation_ids[0], h.turn.turn_id, composition.SESSION_ID
+            )
+    finally:
+        await _settle(h, (run,))
+
+
+@pytest.mark.asyncio
+async def test_langgraph_explicit_cancel_joins_real_prepare_before_plan(harness, monkeypatch):
+    h = harness
+    gate = _Gate()
+    close_entered = asyncio.Event()
+    prepare = h.authority.prepare
+    close_turn = ControlledSearchWorkflow.close_turn
+
+    async def gated_prepare(**kwargs):
+        await gate.wait()
+        return await prepare(**kwargs)
+
+    async def observed_close(facade, turn_id, reason):
+        if facade is h.facade:
+            close_entered.set()
+        return await close_turn(facade, turn_id, reason)
+
+    monkeypatch.setattr(h.authority, "prepare", gated_prepare)
+    monkeypatch.setattr(ControlledSearchWorkflow, "close_turn", observed_close)
+    public, run = await _start(h, "langgraph")
+    cancel = None
+    observed = None
+    try:
+        await _wait(gate.entered)
+        cancel = asyncio.create_task(public._engine.cancel(h.turn.turn_id))
+        observed = asyncio.create_task(close_entered.wait())
+        async with asyncio.timeout(5):
+            await asyncio.wait((cancel, observed), return_when=asyncio.FIRST_COMPLETED)
+        assert close_entered.is_set(), "in-progress decision must request real facade close"
+        assert not gate.release.is_set() and not gate.terminal.is_set()
+        assert not cancel.done() and not run.done()
+        gate.release.set()
+        async with asyncio.timeout(5):
+            await asyncio.shield(cancel)
+            output = await asyncio.shield(run)
+        assert gate.terminal.is_set()
+        assert output.outcome == "failed"
+        assert h.search.requests == []
+        _assert_terminal(h, public)
+    finally:
+        if observed is not None and not observed.done():
+            observed.cancel()
+        await _settle(h, tuple(t for t in (run, cancel, observed) if t is not None), (gate,))
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("kind", ["linear", "langgraph"])
+@pytest.mark.parametrize("stage", ["prepare", "pending_plan", "search", "receipt"])
+async def test_real_session_cancel_joins_search_at_each_handoff(harness, monkeypatch, kind, stage):
+    h = harness
+    gate = _Gate()
+    target, method = {
+        "prepare": (h.authority, "prepare"),
+        "pending_plan": (ControlledSearchWorkflow, "answer"),
+        "search": (h.search, "search"),
+        "receipt": (h.receipts, "record"),
+    }[stage]
+    original = getattr(target, method)
+
+    async def gated(*args, **kwargs):
+        await gate.wait()
+        return await original(*args, **kwargs)
+
+    monkeypatch.setattr(target, method, gated)
+    public, run = await _start(h, kind)
+    cancel = None
+    try:
+        await _wait(gate.entered)
+        if stage == "receipt":
+            assert len(h.reasoner.requests) == 1
+            citation_id = h.reasoner.requests[0].excerpts[0].citation_id
+            await h.citations.inspect(citation_id, h.turn.turn_id, composition.SESSION_ID)
+        cancel = asyncio.create_task(h.sessions.cancel(h.turn.turn_id, "privacy"))
+        async with asyncio.timeout(5):
+            await asyncio.shield(cancel)
+            output = await asyncio.shield(run)
+        assert gate.terminal.is_set()
+        assert output.outcome == "cancelled"
+        assert output.citation_ids == ()
+        _assert_terminal(h, public)
+        if stage in {"prepare", "pending_plan"}:
+            assert h.search.requests == []
+        if stage == "receipt":
+            with pytest.raises(PermissionError):
+                await h.citations.inspect(citation_id, h.turn.turn_id, composition.SESSION_ID)
+    finally:
+        await _settle(h, tuple(t for t in (run, cancel) if t is not None), (gate,))
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("offline", [False, True], ids=["no_web", "offline"])
+async def test_langgraph_completed_non_search_decision_is_not_owned(harness, monkeypatch, offline):
+    h = harness
+    gate = _Gate()
+    close_calls = []
+    original_close = ControlledSearchWorkflow.close_turn
+
+    async def decide(preflight, context):
+        return branching._decision(offline=offline)
+
+    async def generate(context):
+        assert context == composition._provider_context()
+        return "The current synthetic weather is mild."
+
+    async def observe_close(facade, turn_id, reason):
+        if facade is h.facade:
+            close_calls.append((turn_id, reason))
+        return await original_close(facade, turn_id, reason)
+
+    monkeypatch.setattr(h.facade._mode_policy, "decide", decide)
+    monkeypatch.setattr(h.ports, "generate", generate)
+    monkeypatch.setattr(ControlledSearchWorkflow, "close_turn", observe_close)
+    public, run = await _start(h, "langgraph", provider_egress=SYNTHETIC_NO_PROVIDER_TRANSPORT)
+    graph = public._engine._graph
+    invoke = graph.ainvoke
+
+    async def after_graph(*args, **kwargs):
+        result = await invoke(*args, **kwargs)
+        await gate.wait()
+        return result
+
+    monkeypatch.setattr(graph, "ainvoke", after_graph)
+    try:
+        await _wait(gate.entered)
+        context = public._engine.ephemeral.get(h.turn.turn_id)
+        assert context[_SEARCH_DECISION_STARTED_KEY] is True
+        assert type(context[_SEARCH_BRANCH_KEY]) is (
+            OfflineOnlyBranch if offline else BaselineNoWebBranch
+        )
+        async with asyncio.timeout(5):
+            await public._engine.cancel(h.turn.turn_id)
+        assert close_calls == []
+        assert not run.done()
+        gate.release.set()
+        async with asyncio.timeout(5):
+            output = await asyncio.shield(run)
+        assert output.outcome == ("denied" if offline else "completed")
+        assert close_calls == []
+        assert h.search.requests == []
+        _assert_terminal(h, public)
+    finally:
+        await _settle(h, (run,), (gate,))
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("kind", ["linear", "langgraph"])
+async def test_repeated_wrapper_cancellation_joins_independent_real_cleanup(
+    harness, monkeypatch, kind
+):
+    h = harness
+    producer = _Gate()
+    cleanup = _Gate()
+    search = h.search.search
+    close = h.lifecycle.close_turn
+    route_terminal = asyncio.Event()
+
+    async def gated_search(request):
+        await producer.wait()
+        return await search(request)
+
+    async def gated_close(**kwargs):
+        assert producer.terminal.is_set()
+        await cleanup.wait()
+        try:
+            return await close(**kwargs)
+        finally:
+            route_terminal.set()
+
+    monkeypatch.setattr(h.search, "search", gated_search)
+    monkeypatch.setattr(h.lifecycle, "close_turn", gated_close)
+    public, run = await _start(h, kind)
+    cancel = None
+    try:
+        await _wait(producer.entered)
+        cancel = asyncio.create_task(h.sessions.cancel(h.turn.turn_id, "privacy"))
+        await _wait(cleanup.entered)
+        assert producer.terminal.is_set()
+        for _ in range(2):
+            run.cancel()
+            await asyncio.sleep(0)
+            assert not run.done() and not cancel.done()
+            assert not cleanup.release.is_set() and not route_terminal.is_set()
+            assert h.sessions.active is not None
+        cleanup.release.set()
+        async with asyncio.timeout(5):
+            await asyncio.shield(cancel)
+            output = await asyncio.shield(run)
+        assert output.outcome == "cancelled"
+        assert route_terminal.is_set()
+        _assert_terminal(h, public)
+    finally:
+        await _settle(h, tuple(t for t in (run, cancel) if t is not None), (producer, cleanup))

## tests/integration/search/test_search_operation_budget_drain.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/search-operation-handoff-review-before/tests/integration/search/test_search_operation_budget_drain.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/search/test_search_operation_budget_drain.py
index e69de29..53f46a1 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/search-operation-handoff-review-before/tests/integration/search/test_search_operation_budget_drain.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/search/test_search_operation_budget_drain.py
@@ -0,0 +1,391 @@
+from __future__ import annotations
+
+import asyncio
+import threading
+from types import SimpleNamespace
+from uuid import UUID, uuid4
+
+import pytest
+from tuntun_contracts.base import canonical_bytes
+from tuntun_contracts.budget import BudgetReconciliationRequest
+from tuntun_contracts.ports import TurnInput
+from tuntun_contracts.search import SearchRouteAuthorization
+from tuntun_core.adapters.reachy.completed_audio import (
+    BoundedCompletedTurnAudio,
+    CompletedAudioStream,
+    PersistentTurnAudioClaims,
+)
+from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
+from tuntun_core.bootstrap.container import _SqlSearchRoutePersistence, build_workflow
+from tuntun_core.services.budget.guard import BudgetGuard, BudgetTurnBindingV1
+from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker, TurnDrain
+from tuntun_core.services.search import workflow as search_workflow
+from tuntun_core.services.search.consent_budget import SearchBudgetService
+from tuntun_core.services.search.mode_policy import WebModePolicy
+from tuntun_core.services.search.route_authorization import (
+    SearchRouteRevocationEffects,
+    SearchRouteRevocationOutbox,
+    SearchRouteTurnLifecycle,
+    SqlSearchRouteAuthorizations,
+)
+from tuntun_core.services.search.source_gate import SourceGate
+from tuntun_core.services.sessions.manager import SessionManager
+from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, TurnCoordinator
+
+from tests.contract.reachy.test_completed_turn_audio import _Chunks, _CompletedAudioSource
+from tests.integration.budget.test_turn_cancellation_drain import (
+    _durable_state,
+    _event,
+    _SyntheticReachy,
+)
+from tests.integration.search import test_controlled_search_workflow_composition as composition
+from tests.integration.search import test_search_workflow_branching as branching
+from tests.integration.search.test_search_revocation import CommitSignalProbe
+from tests.integration.search.test_two_pass_search import Resolver
+from tests.security.search.test_redirect_gate import HeadTransport
+from tests.unit.search.test_mode_policy import (
+    ConsentRepo,
+    PolicyVersions,
+    ProviderReviews,
+    compliance_store,
+)
+
+pytest_plugins = ("tests.fixtures.provider_routes", "tests.fixtures.budget")
+
+
+class _ObservedBudget:
+    def __init__(self, guard):
+        self.guard = guard
+        self.reservations = []
+        self.entered = asyncio.Event()
+        self.allow_reserve = asyncio.Event()
+        self.reserve_terminal = asyncio.Event()
+        self.worker_terminal = threading.Event()
+        self.scans_after_terminal = []
+        self.scan_results = []
+        self.scan_completed = asyncio.Event()
+
+    async def reserve(self, request):
+        self.reservations.append(request)
+        self.entered.set()
+        try:
+            await self.allow_reserve.wait()
+            return await self.guard.reserve(request)
+        finally:
+            # Guard.reserve's real async-with/UoW exit precedes this observation.
+            self.reserve_terminal.set()
+
+    async def release_unsent(self, *args):
+        return await self.guard.release_unsent(*args)
+
+    async def reconcile_turn(self, request):
+        self.scans_after_terminal.append(
+            (self.worker_terminal.is_set(), self.reserve_terminal.is_set())
+        )
+        result = await self.guard.reconcile_turn(request)
+        self.scan_results.append(result)
+        self.scan_completed.set()
+        return result
+
+
+class _ForbiddenProvider:
+    def __init__(self):
+        self.invocations = []
+
+    async def authorize(self, *args, **kwargs):
+        self.invocations.append("authorize")
+        raise AssertionError("cancelled reservation reached adapter authority")
+
+    def build_for(self, **kwargs):
+        self.invocations.append("orchestrator")
+        raise AssertionError("cancelled reservation reached provider orchestration")
+
+
+class _Context:
+    async def prepare(self, turn_id, transcript):
+        assert turn_id == composition.TURN_ID
+        return composition._provider_context()
+
+
+@pytest.fixture
+def search_harness(route_uow_factory, route_clock, catalog, provider_reviews, budget_evidence):
+    signal = CommitSignalProbe()
+    route_uow_factory.register_commit_signal("search_route_revocation", signal)
+    guard = BudgetGuard(
+        route_uow_factory,
+        route_clock,
+        catalog,
+        provider_reviews,
+        budget_evidence,
+        hard_limit=150_000_000,
+        soft_limit=100_000_000,
+    )
+    budget = _ObservedBudget(guard)
+    tracker = PrivacyOperationTracker(None)
+    coordinator = TurnCoordinator(budget, _SyntheticReachy(), route_clock, operations=tracker)
+    sessions = SessionManager(coordinator)
+
+    def resolve_admission(turn_id):
+        admission = sessions.active
+        if admission is None or admission.turn_id != turn_id:
+            raise PermissionError("search_admission_unavailable")
+        return admission
+
+    policy = WebModePolicy(
+        clock=route_clock.now,
+        consents=ConsentRepo(expected_now=route_clock.now()),
+        budget=SearchBudgetService(budget),
+        routes=_SqlSearchRoutePersistence(
+            uow_factory=route_uow_factory, routes=SqlSearchRouteAuthorizations()
+        ),
+        citation_compliance=compliance_store(now=route_clock.now()),
+        provider_reviews=ProviderReviews(),
+        policy_versions=PolicyVersions(),
+    )
+    lifecycle = SearchRouteTurnLifecycle(
+        uow_factory=route_uow_factory,
+        revocation_effects=SearchRouteRevocationEffects(SearchRouteRevocationOutbox()),
+        clock=route_clock.now,
+    )
+    forbidden = _ForbiddenProvider()
+    events = []
+    facade = search_workflow.ControlledSearchWorkflow(
+        operations=tracker,
+        resolve_admission=resolve_admission,
+        authority_provider=composition._AuthorityProvider(events, search_workflow),
+        intent_builder=composition._IntentBuilder(events, search_workflow),
+        mode_policy=policy,
+        adapter_authorizer=forbidden,
+        orchestrator_factory=forbidden,
+        citation_registries=search_workflow.InMemoryCitationRegistryManager(
+            source_gate=SourceGate(Resolver()),
+            head_transport=HeadTransport(),
+            clock=route_clock,
+        ),
+        route_lifecycle=lifecycle,
+        first_pass_wire_body_builder=composition._first_pass_wire_body,
+        commitment_root=composition.ROOT,
+        request_commitment_key_id=composition.KEY_ID,
+    )
+    return SimpleNamespace(
+        guard=guard,
+        budget=budget,
+        tracker=tracker,
+        coordinator=coordinator,
+        sessions=sessions,
+        facade=facade,
+        forbidden=forbidden,
+        events=events,
+    )
+
+
+def _gate_commit(monkeypatch, budget):
+    entered = asyncio.Event()
+    allow_commit = threading.Event()
+    loop = asyncio.get_running_loop()
+    original = UnitOfWork.commit
+    held = False
+
+    def commit(uow):
+        nonlocal held
+        request = budget.reservations[-1] if budget.reservations else None
+        row = (
+            None
+            if request is None
+            else uow.exec_driver_sql(
+                "SELECT id FROM budget_reservations "
+                "WHERE request_id=? AND attempt_id=? AND category='web_search'",
+                (str(request.request_id), str(request.attempt_id)),
+            ).fetchone()
+        )
+        if held or row is None:
+            return original(uow)
+        held = True
+        loop.call_soon_threadsafe(entered.set)
+        try:
+            if not allow_commit.wait(5.0):
+                raise TimeoutError("test commit gate was not released")
+            original(uow)
+        finally:
+            budget.worker_terminal.set()
+
+    monkeypatch.setattr(UnitOfWork, "commit", commit)
+    return entered, allow_commit
+
+
+async def _assert_settled(harness, factory):
+    (request,) = harness.budget.reservations
+    async with factory() as uow:
+        reservation_id, routes = await uow.run_sync(
+            lambda db: (
+                UUID(
+                    db.exec_driver_sql(
+                        "SELECT id FROM budget_reservations WHERE request_id=? AND attempt_id=?",
+                        (str(request.request_id), str(request.attempt_id)),
+                    ).scalar_one()
+                ),
+                db.exec_driver_sql(
+                    "SELECT value_json FROM runtime_settings "
+                    "WHERE key LIKE 'search.route.authorization.%'"
+                )
+                .scalars()
+                .all(),
+            )
+        )
+        await uow.rollback()
+    state = await _durable_state(factory, reservation_id)
+    expected = canonical_bytes(
+        BudgetTurnBindingV1(
+            household_id=composition.HOUSEHOLD_ID,
+            turn_id=composition.TURN_ID,
+            request_id=request.request_id,
+            attempt_id=request.attempt_id,
+        )
+    ).decode("utf-8")
+    assert state[0][:2] == ("released", "finished")
+    assert state[1:] == (expected, 0, 0)
+    assert all(
+        SearchRouteAuthorization.model_validate_json(value).turn_id != composition.TURN_ID
+        for value in routes
+    )
+    assert not routes  # Cancellation committed the reservation before a route could exist.
+    assert harness.budget.scans_after_terminal == [(True, True)]
+    assert len(harness.budget.scan_results) == 1
+    assert not harness.forbidden.invocations
+    assert harness.sessions.active is None
+    assert harness.coordinator.state is CoordinatorState.IDLE
+    assert harness.coordinator.tracked_attempts(composition.TURN_ID) == frozenset()
+    assert (
+        await harness.guard.reconcile_turn(
+            BudgetReconciliationRequest(turn_id=composition.TURN_ID, proofs=())
+        )
+        == ()
+    )
+    assert await _durable_state(factory, reservation_id) == state
+
+
+async def _cleanup(harness, tasks, allow_commit):
+    # Release independent gates before joining any application/database owner.
+    harness.budget.allow_reserve.set()
+    allow_commit.set()
+    for task in tasks:
+        if task is not None and not task.done():
+            task.cancel()
+    async with asyncio.timeout(10.0):
+        await asyncio.gather(*(task for task in tasks if task is not None), return_exceptions=True)
+        await harness.facade.close_turn(composition.TURN_ID, "cancel")
+        if harness.sessions.active is not None:
+            await harness.sessions.cancel(composition.TURN_ID, "privacy")
+
+
+@pytest.mark.asyncio
+async def test_actual_wrapper_joins_search_reserve_worker_before_reconciliation(
+    search_harness,
+    route_uow_factory,
+    route_clock,
+    monkeypatch,
+):
+    """Existing tracked engine ownership is a control, not isolated lease proof."""
+    h = search_harness
+    entered, allow_commit = _gate_commit(monkeypatch, h.budget)
+    join_entered = asyncio.Event()
+    original_join = TurnCoordinator._join_tracked
+
+    async def join(coordinator, turn_id, tasks):
+        join_entered.set()
+        return await original_join(coordinator, turn_id, tasks)
+
+    monkeypatch.setattr(TurnCoordinator, "_join_tracked", join)
+    turn = TurnInput(
+        turn_id=composition.TURN_ID, household_id=composition.HOUSEHOLD_ID, device_id=uuid4()
+    )
+    source = _CompletedAudioSource(
+        CompletedAudioStream(
+            turn_id=turn.turn_id,
+            household_id=turn.household_id,
+            device_id=turn.device_id,
+            duration_ms=40,
+            chunks=_Chunks((b"private-audio",)),
+        )
+    )
+    public = build_workflow(
+        branching._Ports(h.events, "unreachable"),
+        BoundedCompletedTurnAudio(
+            source, PersistentTurnAudioClaims(route_uow_factory, route_clock)
+        ),
+        h.coordinator,
+        context_provider=_Context(),
+        provider_egress=branching._provider_egress(h.events),
+        controlled_search=h.facade,
+        session_manager=h.sessions,
+        workflow_name="linear",
+    )
+    public_run = cancellation = None
+    try:
+        await h.sessions.open(
+            turn.household_id, turn.turn_id, context_session_id=composition.SESSION_ID
+        )
+        h.budget.allow_reserve.set()
+        public_run = asyncio.create_task(public.run(turn))
+        await _event(entered)
+        cancellation = asyncio.create_task(h.sessions.cancel(turn.turn_id, "privacy"))
+        await _event(join_entered)
+        assert not h.budget.worker_terminal.is_set() and not h.budget.reserve_terminal.is_set()
+        assert not h.budget.scans_after_terminal and not cancellation.done()
+        assert not h.forbidden.invocations and not public_run.done()
+        allow_commit.set()
+        async with asyncio.timeout(5.0):
+            await cancellation
+            output = await public_run
+        assert output.outcome == "cancelled"
+        assert source.open_streams == 0
+        assert not any(event.startswith("baseline.") for event in h.events)
+        await _assert_settled(h, route_uow_factory)
+    finally:
+        await _cleanup(h, (public_run, cancellation), allow_commit)
+
+
+@pytest.mark.asyncio
+async def test_unregistered_search_drain_covers_late_reserve_commit(
+    search_harness,
+    route_uow_factory,
+    monkeypatch,
+):
+    """No tracked execute Task can hide absent pre-reservation search coverage."""
+    h = search_harness
+    entered, allow_commit = _gate_commit(monkeypatch, h.budget)
+    drain_entered = asyncio.Event()
+    original_wait = TurnDrain.wait
+
+    async def wait(drain, *, deadline):
+        drain_entered.set()
+        return await original_wait(drain, deadline=deadline)
+
+    monkeypatch.setattr(TurnDrain, "wait", wait)
+    work = cancellation = None
+    try:
+        await h.sessions.open(
+            composition.HOUSEHOLD_ID, composition.TURN_ID, context_session_id=composition.SESSION_ID
+        )
+        work = asyncio.create_task(
+            h.facade.decide(composition.TURN_ID, composition._provider_context())
+        )
+        await _event(h.budget.entered)
+        cancellation = asyncio.create_task(h.sessions.cancel(composition.TURN_ID, "privacy"))
+        await _event(drain_entered)
+        assert h.coordinator.tracked_attempts(composition.TURN_ID) == frozenset()
+        assert not h.budget.scans_after_terminal and not cancellation.done()
+        h.budget.allow_reserve.set()
+        await _event(entered)
+        # The direct caller owns cancellation, as in the unregistered AttemptRunner witness.
+        work.cancel()
+        assert not h.budget.worker_terminal.is_set() and not h.budget.reserve_terminal.is_set()
+        assert not h.budget.scans_after_terminal and not cancellation.done()
+        allow_commit.set()
+        async with asyncio.timeout(5.0):
+            with pytest.raises(asyncio.CancelledError):
+                await work
+            await cancellation
+        await _assert_settled(h, route_uow_factory)
+    finally:
+        await _cleanup(h, (work, cancellation), allow_commit)

## docs/superpowers/plans/2026-09-21-search-operation-handoff.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/search-operation-handoff-review-before/docs/superpowers/plans/2026-09-21-search-operation-handoff.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-search-operation-handoff.md
index e69de29..2d84d46 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/search-operation-handoff-review-before/docs/superpowers/plans/2026-09-21-search-operation-handoff.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-search-operation-handoff.md
@@ -0,0 +1,370 @@
+# Controlled Search Operation Handoff Implementation Plan
+
+> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox syntax for tracking.
+
+**Goal:** Keep actual search preparation, reservation, cross-task plan handoff,
+answer and required cleanup visible until terminal before session reconciliation.
+
+**Architecture:** One private exact-admission record owns an existing tracker
+lease. Producer quiescence permits suspended-body adoption by one shared cleanup
+owner without joining engine callers; completed-provider metadata close stays
+directly awaited. Existing production builder and both actual engines consume it.
+
+**Tech Stack:** Existing Python3.12/asyncio, SQLCipher, pytest, Ruff, strict mypy.
+No dependencies or live services.
+
+## Global Constraints
+
+- No Git writes, installs/dependencies, network/listeners/browser/SSH/VPN/Reachy, provider calls, recording, installed DB/Keychain/credentials or commissioning.
+- Existing offline tools and private synthetic boundaries only. Preserve the417 dirty paths captured by search-operation-handoff-baseline.json, except assigned overlaps.
+- The existing SessionManager, TurnCoordinator, privacy tracker and cancellation owners remain authoritative.
+- No new admission, native permit refresh/capture, context lease or authority from caller UUIDs.
+- Production has no optional untracked mode; the two direct test constructors must explicitly supply real admitted tracking fixtures.
+- No record, lease, private signal or Task enters public DTOs, graph state/checkpoints, route persistence or external APIs.
+- Never join/retain the enclosing engine/caller as a synthetic search child.
+- Do not extend coordinator/engine deadlines or auto-reopen a blocked turn.
+- Route close returning is not worker-drain proof; no second reconciler or global wait_all.
+- Full Phase1, global worker/transport privacy, enrollment and home readiness remain open.
+
+Spec: `docs/superpowers/specs/2026-09-21-search-operation-handoff-design.md`.
+Main-read evidence inputs are the scratch root-notes, state-contract-input
+(including superseding terminal-close addendum), and fixture-map under the same
+search-operation-handoff prefix. Use their actual source paths and fixture
+adapters; no speculative production seam is required.
+
+## Ownership and order
+
+Task1 owns façade/private lifecycle plus direct tests. After its constructor/API
+freezes, Task2 owns production injection/LangGraph and engine tests;
+Task3 owns the independent SQL cancellation witness. Tasks2/3 may run in parallel
+with the remaining Task1 lifecycle implementation on disjoint files, using only
+the frozen constructor and unchanged façade protocol. Their covering evidence and
+connected acceptance must be refreshed after dependency source freezes. No worker
+edits a predecessor's source without root assigning
+the correction. Root owns docs, immutable baseline, final gate, review and audit.
+No commits. Brief/report/diff/hash versions are unique scratch artifacts.
+
+### Task 1: Actual façade ownership and private cleanup handoff
+
+**Files:** Modify `apps/core/src/tuntun_core/services/search/workflow.py`;
+create `apps/core/src/tuntun_core/services/search/operation_handoff.py`;
+modify `tests/integration/search/test_controlled_search_workflow_composition.py`;
+create `tests/integration/search/test_search_operation_handoff.py`.
+**Consumes:** existing tracker/TurnBinding/OperationLease/SessionAdmission.
+**Produces:** unchanged decide/answer/close_turn public protocol and required
+constructor `operations: PrivacyOperationTracker`,
+`resolve_admission: Callable[[UUID], SessionAdmission]`. Internal lifecycle helper
+names are local to this task; do not expose another consumer API.
+**Report:** `.superpowers/sdd/search-operation-handoff-task-1-report.md`.
+
+- [x] Test missing/wrong constructor dependencies and exact resolver/admission
+  validation, then add only required dependency storage. Update the two direct
+  test constructors to provide an explicitly admitted tracker and SessionAdmission
+  before calling the façade, never admission inside resolve_admission. Preserve
+  every existing commitment, minimization, privacy, authority and citation assertion.
+  Existing pending-plan tests must explicitly close their real lease after their
+  assertions rather than relying on loop shutdown.
+
+  ```python
+  tracker = PrivacyOperationTracker(None)
+  binding = tracker.admit_turn(household_id=HOUSEHOLD_ID, turn_id=TURN_ID, permit=None)
+  admission = SessionAdmission(HOUSEHOLD_ID, TURN_ID, context_session_id=SESSION_ID)
+  def resolve_admission(turn_id):
+      if turn_id != admission.turn_id:
+          raise PermissionError("search_admission_unavailable")
+      return admission
+  # Pass tracker and this resolver to the actual fixture constructor.
+  ```
+
+- [x] Before implementing body ownership, capture a behavioral RED holding the
+  existing actual authority provider at prepare. The real façade is the producer;
+  a test-only forwarding prepare gate is not an alternate owner:
+
+  ```python
+  original_prepare = authority.prepare
+  async def held_prepare(**kwargs):
+      entered.set()
+      try:
+          await release.wait()
+          return await original_prepare(**kwargs)
+      finally:
+          producer_terminal.set()
+  work = asyncio.create_task(facade.decide(TURN_ID, _provider_context()))
+  await entered.wait()
+  drain = tracker.seal_turn(binding)
+  with pytest.raises(RuntimeError, match="operation_pending"):
+      drain.require_drained()
+  assert not work.done() and not producer_terminal.is_set()
+  ```
+
+  Attach this forwarder through the constructor's existing authority_provider
+  seam. In finally release gates, join work and actual close, then retire only a
+  proven healthy terminal binding. Keep this witness separate from a wrapper's
+  tracked Task: that outer Task alone can mask missing search lease coverage.
+  Repeat gates at policy.decide, adapter_authorizer.authorize and actual
+  TwoPassSearchOrchestrator.run to cover the whole producing path.
+
+- [x] Implement one private exact-binding record with DECIDING/PENDING_PLAN/
+  ANSWERING/CLEANING and compact terminal dispositions. Keep one current slot;
+  duplicate decide on the same binding rejects even after fallback/success/failure.
+  Different valid binding replaces only a terminal record. Before first await:
+
+  ```python
+  admission = resolve_admission(checked_turn_id)
+  binding = operations.require_active_turn(
+      household_id=admission.household_id, turn_id=checked_turn_id)
+  lease = operations.enter(binding)
+  # Publish the private DECIDING record before authority.prepare is awaited.
+  ```
+
+  Validate household/session/turn of prepared authority and route. Binding failures
+  stay outside no-web downgrade catches. Keep existing business-policy fallbacks.
+  On a planned result, publish the exact plan `is`, suspend and signal without
+  await. On answer, validate plan/binding before consumption/resume, then require
+  active. After each façade await/final publication, check closing/active before
+  starting another stage. On success finish body before return without citations
+  close. Test copied/equal/foreign/stale plans, concurrent answer and exact replay.
+
+- [x] Implement producer-quiescent handoff and shared unfinished-lease cleanup.
+  A producer failure performs this ordering, not a join on its enclosing Task:
+
+  ```python
+  primary = error
+  record.closing = True
+  # Ensure/publish the same cleanup operation that external close uses.
+  record.lease.suspend_body()
+  record.producer_quiescent.set_result(None)
+  # Only now join shared cleanup; preserve primary after all required attempts.
+  ```
+
+  Private field names in this code are the required concepts, not an API outside
+  the helper. Early route scan when producing, actual signal join, lease resume,
+  final route scan, final citation close, then synchronous body/terminal release.
+  Early error does not skip later attempts. Coalesce bounded turn/all citation
+  scopes so narrow cancel cannot suppress wide stop. Record final unproven cleanup
+  through CLEANUP_REQUEST_FAILED. Never recheck new-work admission for cleanup.
+
+- [x] Give the actual shared Task a startup gate and captured benign BaseException
+  result. Publish before release; preserve exact configured-factory invocation,
+  trusted terminal observation and first waiter cancellation. On factory failure,
+  cancel gate/close only CORO_CREATED wrappers, fail coverage, and allow one
+  same-caller fallback after quiescence with driver identity and settlement in
+  finally. Prestart cancellation follows the same failed fallback. No factory
+  retry, PTT import, whole-method Task, global Task discovery or new canceller.
+  Add direct witnesses for eager/custom rejection, prestart/internal/repeated
+  cancellation, scalar failure, owner/fallback self-join and failing add_note.
+  Record actual stage-level RED/GREEN. If an edge guard already existed when its
+  detailed control was added, explicitly report that first-run GREEN rather than
+  claiming a historical per-edge RED that was not observed.
+
+- [x] Preserve terminal/retired direct close exactly as lifecycle work, with safe
+  two-attempt error aggregation. No private terminal metadata task/cache. Hold old
+  direct close across a genuinely admitted replacement using the same façade;
+  verify the new record remains usable and unchanged. Add no-web/success/failure
+  duplicate-decision controls and bounded repeated-turn turnover. A close before
+  decide latches only an exact existing active binding; no binding creation.
+
+- [x] Run focused RED/GREEN while iterating, then:
+
+  ```sh
+  .venv/bin/pytest -q tests/integration/search/test_search_operation_handoff.py tests/integration/search/test_controlled_search_workflow_composition.py tests/unit/search tests/integration/search/test_two_pass_search.py tests/unit/privacy/test_operation_lifetime.py --junitxml=.superpowers/sdd/search-operation-handoff-task-1-covering.xml
+  .venv/bin/ruff check apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/services/search/operation_handoff.py tests/integration/search/test_search_operation_handoff.py tests/integration/search/test_controlled_search_workflow_composition.py
+  .venv/bin/ruff format --check apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/services/search/operation_handoff.py tests/integration/search/test_search_operation_handoff.py tests/integration/search/test_controlled_search_workflow_composition.py
+  .venv/bin/mypy --strict --follow-imports=silent apps/core/src/tuntun_core/services/search/workflow.py apps/core/src/tuntun_core/services/search/operation_handoff.py
+  git diff --check
+  ```
+
+  Report exact terminal outputs, failures, warnings, RED/GREEN and frozen hashes.
+  Obtain independent Spec/Quality approval before connected acceptance.
+
+### Task 2: Production injection and both actual engine boundaries
+
+**Files:** Modify `apps/core/src/tuntun_core/bootstrap/container.py` and
+`apps/core/src/tuntun_core/workflows/langgraph_adapter.py`; create
+`tests/integration/search/test_search_operation_engine_handoff.py`; modify
+`tests/integration/api/test_guest_bootstrap.py` for actual constructor wiring proof.
+Modify `tests/integration/search/test_search_workflow_branching.py` only if a
+specific existing expectation must reflect the narrow in-progress-close contract.
+**Consumes:** frozen Task1 required dependencies/unchanged façade protocol.
+**Produces:** actual installed builder wiring and verified real engine/wrapper
+ownership. No new build_workflow/ContractConversationWorkflow interface.
+**Report:** `.superpowers/sdd/search-operation-handoff-task-2-report.md`.
+
+- [x] Add a production-builder identity assertion for exact self.core.operations
+  and a synchronous resolver of the same SessionManager; missing/wrong turn must
+  deny before prepare. Use the actual existing builder boundary, no substitute
+  facade or alternate tracker. Existing
+  `test_production_container_composes_controlled_search_runtime_and_installs_routes`
+  in test_guest_bootstrap.py provides the actual compose_controlled_search seam,
+  synthetic fixed-path identity/secret provider and no-listener composition.
+  Change its _SearchCore.operations from None to a real tracker and connect that
+  same tracker to the real coordinator wherever this admitted witness is used.
+  Preserve provider_secrets.reads == [] and forbidden SQL/HEAD leaf assertions.
+  The related first-pass-breaker constructor controls remain intact. Implement
+  at its one production constructor:
+
+  ```python
+  def resolve_search_admission(turn_id: UUID) -> SessionAdmission:
+      admission = sessions.active
+      if admission is None or admission.turn_id != turn_id:
+          raise PermissionError("search_admission_unavailable")
+      return admission
+  # sessions is the already-required real self.session_manager, captured once.
+  # ControlledSearchWorkflow(..., operations=self.core.operations,
+  #                          resolve_admission=resolve_search_admission)
+  ```
+
+- [x] Write genuine LangGraph explicit-cancel RED while real façade.prepare is
+  independently gated before a plan exists. Close must start but remain pending
+  until producer naturally exits; close must not release the test gate. Correct
+  only the current private ownership predicate:
+
+  ```python
+  branch = context.get(_SEARCH_BRANCH_KEY)
+  return type(branch) is ControlledSearchPlannedBranch or (
+      context.get(_SEARCH_DECISION_STARTED_KEY) is True and branch is None)
+  ```
+
+  Add completed no-web/offline controls: started alone cannot broaden ownership.
+  No lease/private record enters graph state or new node/checkpoint schema.
+
+- [x] Build the two-engine matrix through existing build_workflow with real
+  manager/coordinator/tracker, actual façade and actual TwoPassSearchOrchestrator.
+  Use the fixture-map's clock-aligned synthetic search/reasoner/HEAD leaves and
+  actual InMemoryCitationRegistryManager. Use bounded completed audio and real
+  PersistentTurnAudioClaims on private temporary SQLCipher:
+
+  ```python
+  await sessions.open(turn.household_id, turn.turn_id,
+                      context_session_id=SESSION_ID)
+  public = build_workflow(
+      ports, audio, coordinator, context_provider=context_provider,
+      provider_egress=baseline_boundary, controlled_search=facade,
+      session_manager=sessions, workflow_name=kind)
+  output = await public.run(turn)  # kind is parametrized linear/langgraph
+  assert output.outcome == "completed"
+  assert sessions.active is None and not public._cleanup_reason_codes
+  await citations.inspect(output.citation_ids[0], turn.turn_id, SESSION_ID)
+  ```
+
+  Keep ports.finish as media/context cleanup, not manager.finish. Forwarding
+  observation of actual lease.finish_body and actual manager.finish proves order.
+  Assert actual citation IDs/marker paths, no baseline reasoning egress, bounded
+  audio closed and idle coordinator/zero tracked attempts before loop shutdown.
+  Explicit later façade.close must work with no active admission and dismiss the
+  same real citation without reopening a lease.
+
+- [x] For each real engine cancel through actual sessions before plan, in the
+  pending-plan gap, and during provider/receipt work. Forwarding answer gate can
+  delay consumption before calling the real answer; never fabricate a plan. Leaf
+  finally/cleanup events prove quiescence before wrapper/session completion.
+  Repeat waiter cancellation while independent cleanup is held. Original public
+  wrapper outcome is cancelled/failed as appropriate, not a test-created raised
+  cancellation assertion. Restore/release gates and join all owners before DB teardown.
+
+- [x] Run the new engine suite, existing search_workflow_branching, controlled
+  composition, full test_guest_bootstrap, personalized conversation, contract workflow adapter and unit
+  workflow suites; Ruff/format edited Python, strict two-source mypy and diffcheck.
+  Record exact commands/terminal output/RED/GREEN/hash in report and obtain review.
+  No native/home/privacy-reopening qualification is inferred from tracker(None).
+
+### Task 3: Real late SQL reservation and reconciliation witness
+
+**Files:** Create `tests/integration/search/test_search_operation_budget_drain.py`.
+No production edit is preassigned; report a proven source gap to root if found.
+**Consumes:** actual Task1 façade, existing production policy/persistence/lifecycle,
+real BudgetGuard/AsyncUnitOfWork, actual wrapper and manager/coordinator.
+**Produces:** causal durable evidence for reserve-commit cancellation, not a new
+budget owner or outbox completion contract.
+**Report:** `.superpowers/sdd/search-operation-handoff-task-3-report.md`.
+
+- [x] Use exact fixture-map construction: provider_routes/budget pytest plugins,
+  real BudgetGuard, SearchBudgetService, WebModePolicy, SqlSearchRouteAuthorizations,
+  production _SqlSearchRoutePersistence and SearchRouteTurnLifecycle. Register
+  `search_route_revocation` CommitSignalProbe before the first UoW. Clock/consent
+  witnesses must agree. No provider call should be reached.
+
+- [x] Gate the actual synchronous UnitOfWork.commit for the web_search reservation
+  transaction (not an earlier completed-audio claim). Use the fixture-map's exact
+  request/attempt/category query and independent threading.Event, with bounded
+  failure cleanup. ObservedBudget delegates reserve/release/reconcile and records
+  both commit-worker completion and actual guard/UoW exit in finally.
+
+  ```python
+  await entered.wait()
+  cancellation = asyncio.create_task(sessions.cancel(turn.turn_id, "privacy"))
+  await join_entered.wait()  # forwarding original coordinator join boundary
+  assert not worker_terminal.is_set() and not reserve_terminal.is_set()
+  assert not budget.scans_after_terminal and not cancellation.done()
+  assert not provider_invocations and not public_run.done()
+  allow_commit.set()
+  await cancellation
+  output = await public_run
+  assert output.outcome == "cancelled"
+  ```
+
+  Use the actual contract wrapper/linear engine so existing coordinator cancellation
+  reaches its tracked execute Task; no extra production canceller or manual work
+  cancellation to make success pass. A forwarding join observer must call original.
+  Do not issue another UoW while the deliberate transaction lock is held.
+
+- [x] Query exact recorded request/attempt after terminal release. Reuse
+  `_durable_state`; require released/finished, canonical BudgetTurnBindingV1 for
+  household/turn/request/attempt, zero provider_calls and cost_ledger, no late
+  search route for this turn, idle manager/coordinator, zero tracked attempts.
+  Reconcile again through actual guard; require empty result and identical state.
+  This window commits reserve before any route exists: explicitly distinguish
+  coordinator reconciliation from final route scanning/outbox completion.
+  Keep Task1 direct drain tests, because a tracked wrapper alone can hide an
+  absent search lease even when this SQL scenario passes.
+
+- [x] Validate RED against actual pre-handoff source if the new contract makes
+  this composed witness already pass: report that as an existing composition
+  control, not fabricated RED. Add a direct-façade unregistered reserve variant
+  using the existing real cancellation/drain pattern when necessary to demonstrate
+  that missing pre-reserve coverage permits early reconciliation. The gate must
+  hold the actual worker and record actual scans, not merely call counts.
+  Use isolated in-memory source loading or the preserved before-files only for
+  an explicit negative control; never overwrite another agent's working sources.
+
+- [x] Run new SQL suite plus search_budget, search_route_persistence,
+  search_revocation, provider_operation_budget_drain and turn_cancellation_drain;
+  Ruff/format owned test and full diffcheck. Report exact evidence/hashes and get
+  independent review. Release every gate, join all test/application owners and
+  UoW workers before fixture DB teardown, including failure paths.
+
+### Task 4: Root connected acceptance
+
+Root owns this step and all documentation/evidence. Baseline366 cases already
+passed before edits in search-operation-handoff-root-baseline.xml, with inherited
+LangChain warning and combined-selection fixture rewrite warning recorded.
+
+- [x] Freeze reviewed Task1–3 files and run the baseline selection plus all new
+  tests, search security/privacy/contracts, provider-operation integration and
+  existing session cancellation tests. Use a unique final JUnit; preserve all366
+  `(classname,name)` multiset members and disclose new failures/warnings/skips.
+
+  ```sh
+  .venv/bin/pytest -q tests/unit/search tests/integration/search tests/integration/api/test_guest_bootstrap.py tests/integration/test_personalized_conversation_workflow.py tests/contract/test_conversation_workflow_adapter.py tests/unit/workflows tests/unit/privacy/test_operation_lifetime.py tests/integration/budget/test_provider_operation_budget_drain.py tests/integration/budget/test_turn_cancellation_drain.py tests/security/search tests/privacy/search tests/contract/search tests/integration/test_provider_operation_drain.py --junitxml=.superpowers/sdd/search-operation-handoff-root-final-v1.xml
+  ```
+
+- [x] Run scoped Ruff/format, strict changed-source mypy and full diffcheck;
+  independently verify frozen hashes and417baseline preservation. Obtain fresh
+  connected review, resolve every actionable finding and verify amended files.
+- [x] Close only verified spec/plan checkboxes, record source/offline acceptance
+  and next full-goal work. No Git or deployment actions; no global/privacy/home
+  qualification inferred from this increment.
+
+Self-review: all spec requirements map to Tasks1–4. No late metadata cleanup is
+misrepresented as a provider lease, and no wrapper Task substitutes for direct
+producer coverage. Public APIs stay stable except the required private constructor
+dependencies; all new temporal claims have actual Task/UoW/citation witnesses.
+
+Review disposition2026-09-21: the original Task1 brief required a separate genuine
+RED/GREEN for every edge. Implementation recorded genuine constructor/body and
+rejected/prestart-fallback failures, but some defensive edge guards were present
+before their detailed controls were added. The process wording above now records
+that historical limitation honestly. No behavior, edge witness, review, deadline,
+or connected-acceptance requirement was removed; the original brief and report
+remain as evidence. Root accepts this minor process deviation under the existing
+internal-change authority, not as proof of unobserved RED runs.

## docs/superpowers/specs/2026-09-21-search-operation-handoff-design.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/search-operation-handoff-review-before/docs/superpowers/specs/2026-09-21-search-operation-handoff-design.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-search-operation-handoff-design.md
index e69de29..9fb1ebd 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/search-operation-handoff-review-before/docs/superpowers/specs/2026-09-21-search-operation-handoff-design.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-search-operation-handoff-design.md
@@ -0,0 +1,215 @@
+# Controlled search operation handoff
+
+## Scope and choice
+
+Internal Phase1 async/privacy ownership repair under the user's standing
+small-design approval. Cover the actual ControlledSearchWorkflow from before
+authority preparation and budget reservation through the pending-plan gap,
+answer production and terminal cleanup. The existing SessionManager,
+TurnCoordinator, privacy tracker and cancellation owners remain authoritative.
+
+No Git writes, installs/dependencies, network/listeners/browser/SSH/VPN/Reachy,
+provider calls, recording, installed DB/Keychain/credentials or commissioning.
+Existing offline tools and private synthetic boundaries only. Preserve the417
+dirty paths captured by `search-operation-handoff-baseline.json`, except assigned
+overlaps. Accepted PTT/provider lifetime work is a dependency, not work to repeat.
+Full Phase1, global worker/transport privacy, enrollment and home readiness remain
+open. This increment does not add product authority or qualify a live deployment.
+
+Approaches considered:
+
+1. One private exact-binding record and the existing lease's suspend/resume APIs.
+   Selected: covers the cross-task handoff without changing graph/public plans.
+2. Pass leases through both engines and graph state. Rejected: unnecessarily
+   widens orchestration/checkpoint contracts and risks retaining private state.
+3. Separate decision/answer leases bridged by a synthetic retained Future.
+   Rejected: the already-open body directly models this gap; another synthetic
+   descendant is not evidence of actual work.
+
+## Admission and bounded ownership
+
+ControlledSearchWorkflow gains required keyword dependencies:
+
+```python
+operations: PrivacyOperationTracker
+resolve_admission: Callable[[UUID], SessionAdmission]
+```
+
+Require the exact tracker type and a callable resolver. The production builder
+passes `self.core.operations`; its synchronous resolver reads the existing
+SessionManager.active and rejects missing/wrong-turn admission. No new admission,
+native permit refresh/capture, context lease or authority from caller UUIDs.
+Production has no optional untracked mode; the two direct test constructors must
+explicitly supply real admitted tracking fixtures.
+
+After existing argument validation, decide resolves the exact SessionAdmission,
+requires its matching turn and non-null context_session_id, obtains the exact
+active TurnBinding for its household/turn, rejects an already-used binding,
+enters one lease and publishes DECIDING before the first await. Validate prepared
+authority household/session/turn and issued route household/session/turn against
+that admission; retain all existing subject/provider/model/commitment validation.
+Binding rejection is outside existing no-web/offline preparation downgrade catches.
+
+One current record follows the singleton admitted turn. Keep a compact terminal
+duplicate-decision latch for that same exact binding, including no-web, success,
+failure and explicit close. A new exact admitted binding may replace a terminal
+record, never an unfinished lease/lease-owned cleanup. Do not keep historical UUID
+sets, admit another turn, change tracker capacity, or accept possession of a plan
+as admission. Clear terminal plan/authority/lease references and completed private
+outcomes when current waiters no longer need them; no unbounded task/error history.
+
+Use a private `services/search/operation_handoff.py` module for lifecycle records
+and cleanup mechanics; keep search authority/decision/answer logic in workflow.py.
+No record, lease, private signal or Task enters public DTOs, graph state/checkpoints,
+route persistence or external APIs. Helpers remain workflow-private and must not
+depend on PTT-specific modules.
+
+## State and producer handoff
+
+| Event | Required transition |
+| --- | --- |
+| New admitted decide | Enter lease on existing caller Task; DECIDING; fresh pending producer signal. |
+| Controlled decision | Store exact returned plan object; suspend lease; resolve producer signal; PENDING_PLAN; return without an intervening await. |
+| Normal no-web/offline decision | Finish awaited owned work, finish lease, resolve signal, retain terminal latch; preserve existing branch behavior. |
+| Answer | Before await, require exact plan `is`, same record/turn and current active binding; consume once, resume lease, require active, set ANSWERING and fresh signal. |
+| Successful answer | Complete real orchestrator/provider/source/receipt/accounting work; construct result; finish lease and signal synchronously before returning; keep citations inspectable. |
+| Active producer error/cancel or observed close | Fence publication, preserve primary outcome; terminate owned producer work, suspend lease and resolve signal before awaiting shared cleanup. |
+| Pending-plan close | Fence answer synchronously; cleanup adopts the already-suspended lease. |
+| Cleanup completion | Finish adopted body and publish terminal state without an await gap; keep failed proof sticky when cleanup is unproven. |
+
+`producer_quiescent` means no further reservation, route persistence, provider
+work, source publication or citation issue can emerge from that producer, and
+the body has been suspended/finished. It is not method return or whole caller
+Task completion. A failing method may signal quiescence and still await cleanup.
+Never join/retain the enclosing engine/caller as a synthetic search child. Linear
+uses one Task across methods; LangGraph uses distinct node Tasks; both must work.
+
+Check the closing fence and lease.require_active after each façade-owned await,
+before starting its next producing stage and before publishing success/plan.
+An already-awaited policy/UoW/orchestrator may finish internal work, including late
+reserve/persist, before its real terminal boundary; the final cleanup handles it.
+Do not claim the fence cancels that operation or add another canceller. A close
+that wins must prevent a subsequently returned plan or successful answer. Raise
+a content-free private closed-operation error, not fabricated cancellation or a
+no-web downgrade. Existing substantive errors and cancellations retain identity.
+
+Invalid/copied/foreign/stale plan rejection before resumption performs no provider
+call and does not consume the legitimate pending plan or its cleanup authority.
+Failures after resumption follow producer handoff and mandatory cleanup.
+
+## Shared cleanup while the lease is unfinished
+
+Before close's first await, fence the matching record, invalidate answer, record
+requested citation scope/reason, and publish one private shared cleanup operation.
+Producer failure and simultaneous external close must join that same operation.
+Its actual Task never waits for method return/caller termination or calls public
+close recursively. Existing callers keep owning their ordinary engine cleanup.
+
+If a producer is running, perform an early existing route-lifecycle close to
+request current revocation effects, then join producer_quiescent. An early error
+cannot skip the producer join or final route/citation attempts. If already
+suspended, skip the early scan. Resume the lease for cleanup with resume_body,
+not require_active: cleanup must work after seal. Perform final route close then
+final citation close after all possible late persistence/publication. No session
+or coordinator lock is held while joining. A preliminary DB scan may wait for
+the producer's independent transaction lock; no worker may depend on this closer.
+
+Preserve citation scope: cancel/error dismiss the target turn; privacy_shield,
+restart, session_end and stop clear the manager's registries as existing code does.
+For concurrent unfinished-lease closers, bounded turn/all scope bits retain the
+first reason requesting each scope. A narrow request cannot suppress a concurrent
+wide request. Recheck scope additions after awaits before terminal publication;
+perform only the additional existing effects required by the new scope. Multiple
+route scans may enqueue multiple outbox events; exactly-once event emission is
+not a contract. Existing budget settlement remains idempotent.
+
+Capture actual cleanup BaseException in a benign private result so a Task cannot
+leak SystemExit/KeyboardInterrupt into loop shutdown. Observe actual Task terminal
+state using trusted base-Future operations. Waiter cancellation must not cancel
+shared cleanup; preserve the first caller cancellation and join through repeated
+cancellation. Producer's earlier failure/cancellation remains primary; secondary
+errors use safe base add_note, never an overridable hook that can skip cleanup.
+An otherwise successful producer cannot publish success if its required cleanup
+or closing state forbids it. Internal cleanup cancellation is failure, not success.
+
+Task setup is synchronous and published before startup; gate the actual owner
+until its identity/record is installed, respecting default/custom/eager factories.
+On rejected creation cancel the startup gate and close only unstarted native
+wrappers; never close a live wrapper or retry/bypass the configured factory.
+Failed creation or prestart cancellation latches CLEANUP_REQUEST_FAILED and
+permits one same-caller fallback after the producer signal, with a published
+fallback-driver identity and shared terminal settlement in finally. Reject
+normal-owner/fallback-driver self-join. Fallback must not leave an open suspended
+body abandoned, claim cancellation isolation, or erase failed coverage. Preserve
+primary setup/caller cancellation even when fallback also fails. No Task discovery.
+
+Final cleanup failure latches CLEANUP_REQUEST_FAILED through the shared tracker.
+Once actual cleanup work has terminated, finish the body even on failure, with
+the fault denying healthy drain. Still-running work and terminated failed proof
+are distinct; neither timeout nor an empty route scan is successful completion.
+Do not extend coordinator/engine deadlines or auto-reopen a blocked turn.
+
+## Terminal or retired metadata cleanup
+
+After provider success/no-web or completed lease-owned cleanup, explicit close
+uses the existing directly awaited route-close/citation-close sequence. No new
+private metadata Task, coalescing cache, lease revival or provider operation.
+Actual linear/LangGraph callers already shield and join their cleanup owners;
+ContractConversationWorkflow/coordinator still owns engine execution.
+
+A current active binding closed before decide may receive a terminal closed latch
+only when the existing resolver/tracker identify that exact active binding; close
+does not create a binding. Retired/unknown turn close remains existing lifecycle
+cleanup. Existing live records remain closable after seal without resolver success.
+
+A genuinely new admitted binding may replace an old terminal latch while a prior
+direct metadata close is awaiting its own lifecycle operation. That old invocation
+uses local turn/reason only and must not mutate the replacement record after its
+awaits. No new search rejection, unbounded history or live-record eviction.
+Repeated terminal calls keep existing separate lifecycle effects; a wide reason
+may clear newer manager-wide citations exactly as before, not a new policy here.
+
+Route close can commit unsent releases/deletions and enqueue subject-purpose
+revocation/reconciliation. Its return is not worker-drain proof. A reservation
+committed before any route exists cannot be found by a final route scan; the
+coverage proof is that the producer/UoW terminates before existing coordinator
+budget reconciliation. Do not add another reconciler or a global wait_all.
+
+## Actual composition and evidence
+
+The one production ControlledSearchWorkflow constructor injects exact shared
+tracker and synchronous current SessionAdmission resolver. Existing build_workflow
+already accepts controlled_search and session_manager; do not widen it. Successful
+search body ends before actual ContractConversationWorkflow finalization. Tests
+must not turn ports.finish into a substitute session/coordinator barrier.
+
+LangGraph explicit cancellation owns search when a controlled plan is published,
+or when decision-started is true and branch is still None. Started alone is wrong:
+it remains true after completed no-web/offline decisions. Keep graph state free
+of private ownership. Verify with actual engines/façade, not fake close that
+unblocks its own producer. No new explicit-cancel promptness promise is made.
+
+Required witnesses:
+
+- [x] Actual prepare/policy-reserve/authorize/orchestrator gates keep drain pending;
+  exact admission and plan identity/replay checks precede provider calls.
+- [x] Cross-task pending-plan handoff, same-binding terminal duplicate rejection,
+  legitimate replacement and bounded bookkeeping work without caller self-join.
+- [x] Producer failure/external close coalesce; late routes/citations are removed
+  only after real producer quiescence; wider cleanup reasons remain effective.
+- [x] Actual eager/custom task startup rejection, prestart/internal/repeated waiter
+  cancellation, scalar errors and setup fallback preserve primary/fail-closed proof.
+- [x] Real BudgetGuard/SQLCipher/AsyncUnitOfWork commit held through cancellation
+  prevents coordinator reconciliation until terminal; exact durable bindings and
+  no-provider result are checked, including reserve-before-route absence.
+- [x] Both real engines through actual ContractConversationWorkflow and manager
+  release successful bodies before finalization, preserve inspectable citations,
+  and close correctly before plan, in the gap and during answer.
+- [x] Old terminal direct cleanup can overlap valid replacement without mutating
+  the new record or introducing private metadata Tasks.
+- [x] All366 baseline cases plus new affected/security/contract tests, scoped
+  statics, independent task/final reviews, exact hashes and417path preservation.
+
+Self-review: this is one connected internal handoff repair; admission, cancellation,
+consent, provider routing, global outbox ownership and privacy reopen policy do
+not change. Each new lifetime claim requires actual production-bound evidence.
