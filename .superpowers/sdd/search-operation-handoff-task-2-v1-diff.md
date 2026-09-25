# search-operation-handoff incremental review task-2-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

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
index e69de29..8bd9a51 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/search-operation-handoff-review-before/tests/integration/search/test_search_operation_engine_handoff.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/search/test_search_operation_engine_handoff.py
@@ -0,0 +1,503 @@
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
+    coordinator = TurnCoordinator(
+        budget, _SyntheticReachy(), clock, operations=tracker, tracked_join_timeout=5.0
+    )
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
