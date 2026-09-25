# provider-operation-drain incremental review task-4-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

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
index eacb7c2..6902e8f 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/provider-operation-drain-review-before/tests/integration/test_installed_guest_ptt_offline.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_installed_guest_ptt_offline.py
@@ -637,20 +637,24 @@ def test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities(
                             task.cancel()
                     await asyncio.gather(*owned, return_exceptions=True)
 
     outcomes = asyncio.run(rehearse())
     assert outcomes == [PttSessionOutcome.COMPLETED], {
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
