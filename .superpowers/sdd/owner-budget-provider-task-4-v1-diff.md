# owner-budget-provider incremental review task-4-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/bootstrap/owner_provider_budget_sources.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/bootstrap/owner_provider_budget_sources.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_provider_budget_sources.py
index e69de29..f0031f4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/bootstrap/owner_provider_budget_sources.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_provider_budget_sources.py
@@ -0,0 +1,38 @@
+"""Production-owned sources for owner provider and budget read projections."""
+
+from __future__ import annotations
+
+from dataclasses import dataclass
+
+from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
+    SqlCloudActivationEvidenceStore,
+)
+from tuntun_core.services.budget.catalog import PriceCatalog
+from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
+from tuntun_core.services.providers.review import RuntimeProviderIdentityReader
+
+
+@dataclass(frozen=True, repr=False, slots=True)
+class OwnerProviderBudgetReadSources:
+    """Effective read sources assembled by the production container."""
+
+    provider_defaults: ProviderDefaultsDocumentV1
+    price_catalog: PriceCatalog
+    runtime_identities: RuntimeProviderIdentityReader
+    activation_evidence: SqlCloudActivationEvidenceStore
+
+    def __post_init__(self) -> None:
+        if (
+            type(self.provider_defaults) is not ProviderDefaultsDocumentV1
+            or type(self.price_catalog) is not PriceCatalog
+            or isinstance(self.runtime_identities, type)
+            or not callable(getattr(self.runtime_identities, "require_current", None))
+            or type(self.activation_evidence) is not SqlCloudActivationEvidenceStore
+        ):
+            raise TypeError("owner provider budget read source required")
+
+    def __repr__(self) -> str:
+        return "OwnerProviderBudgetReadSources()"
+
+
+__all__ = ["OwnerProviderBudgetReadSources"]

## apps/core/src/tuntun_core/bootstrap/container.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/bootstrap/container.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/container.py
index abbc21e..bd2b030 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/bootstrap/container.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/container.py
@@ -68,20 +68,23 @@ from tuntun_core.adapters.reachy.wss_server import (
 from tuntun_core.adapters.reachy.wss_server import (
     ReachyWssServer,
 )
 from tuntun_core.adapters.reachy.wss_server import (
     SessionFactory as ReachySessionFactory,
 )
 from tuntun_core.adapters.reachy.wss_server import (
     TimeIssuer as ReachyTimeIssuer,
 )
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
+    SqlCloudActivationEvidenceStore,
+)
 from tuntun_core.adapters.sqlcipher.identity_repositories import (
     SqlBudgetReservationsRevocationPort,
     SqlProviderCallsRevocationPort,
     task1_identity_repository_facades,
 )
 from tuntun_core.adapters.sqlcipher.owner_auth_repositories import (
     owner_auth_repository_facades,
 )
 from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
 from tuntun_core.adapters.sqlcipher.subject_revocation_effect_repository import (
@@ -112,20 +115,23 @@ from tuntun_core.bootstrap.lifecycle import (
     PrivacyPostResponseLifecycle,
     ProductionReachyLifecycle,
     StartupTurnRecovery,
     start_identity_runtime,
 )
 from tuntun_core.bootstrap.local_presence import build_local_presence_service
 from tuntun_core.bootstrap.operational_views import (
     OperationalViews,
     build_production_operational_views,
 )
+from tuntun_core.bootstrap.owner_provider_budget_sources import (
+    OwnerProviderBudgetReadSources,
+)
 from tuntun_core.bootstrap.timers import (
     FixedPromptPlayerPort,
     TimerRuntime,
     TimerRuntimeSupervisor,
     build_sqlcipher_timer_runtime,
     install_timer_action_provider,
 )
 from tuntun_core.config.paths import ApplicationPaths
 from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt, ProfileClass
 from tuntun_core.offline.actions import (
@@ -301,20 +307,24 @@ from tuntun_core.services.providers.route_authorization import (
     QwenActivationStore as RouteQwenActivationStore,
 )
 from tuntun_core.services.providers.route_authorization import (
     QwenRouteActivationBindingV1,
     RouteAuthorizationService,
     SqlRoutePrerequisites,
 )
 from tuntun_core.services.providers.router import ProviderRouter
 from tuntun_core.services.providers.search_capability_probe import SearchCapabilityProbeRecord
 from tuntun_core.services.providers.search_output_validator import SearchOutputValidator
+from tuntun_core.services.providers.tts_activation import (
+    ProductionCloudSttActivationEvidenceVerifier,
+    ProductionCloudTtsActivationEvidenceVerifier,
+)
 from tuntun_core.services.reachy.stop_loop import ReachyStopLoop
 from tuntun_core.services.resilience import (
     CircuitBreaker,
     ProductionResilienceRuntime,
     ProviderCircuitKey,
     build_production_resilience_runtime,
 )
 from tuntun_core.services.search.mode_policy import CloudPreflight, ProviderReviewRecordPort
 from tuntun_core.services.search.reasoning_execution import (
     SearchReasoningAttemptExecutionAuthority,
@@ -2036,20 +2046,21 @@ class ProductionContainer:
         "controlled_search",
         "action_memory",
         "timer_runtime",
         "timer_lifecycle",
         "operational_views",
         "resilience",
         "readiness_dependencies",
         "simulated_guest_app",
         "_provider_secret_provider",
         "_runtime_provider_identities",
+        "_owner_provider_budget_read_sources",
         "_start_claimed",
         "_stop_requested",
     )
 
     def __init__(
         self,
         *,
         core: CoreContainer,
         core_process_lease: CoreProcessLease,
         budget_reconciler: ExpiredBudgetReconciler,
@@ -2101,20 +2112,21 @@ class ProductionContainer:
         self.task1_identity = task1_identity
         self.identity_lifecycle = identity_lifecycle
         self.privacy_post_response = privacy_post_response
         self.controlled_search = controlled_search
         self.action_memory = action_memory
         self.timer_runtime = timer_runtime
         self.timer_lifecycle = timer_lifecycle
         self.operational_views = operational_views
         self._provider_secret_provider: SecretProvider | None = None
         self._runtime_provider_identities: RuntimeProviderIdentityReader | None = None
+        self._owner_provider_budget_read_sources: OwnerProviderBudgetReadSources | None = None
         self._start_claimed = False
         self._stop_requested = False
         core_resilience = getattr(core, "resilience", None)
         if (
             resilience is not None
             and core_resilience is not None
             and core_resilience is not resilience
         ):
             raise TypeError("production resilience composition mismatch")
         self.resilience = resilience if resilience is not None else core_resilience
@@ -2159,20 +2171,26 @@ class ProductionContainer:
         if timer_lifecycle is not None:
             readiness_dependencies = (*readiness_dependencies, timer_lifecycle)
         self.readiness_dependencies = readiness_dependencies
         self.simulated_guest_app: InstalledSimulatedGuestApp | None = None
 
     def require_operational_views(self) -> OperationalViews:
         if self.operational_views is None:
             raise RuntimeError("production_operational_views_not_configured")
         return self.operational_views
 
+    def require_owner_provider_budget_read_sources(self) -> OwnerProviderBudgetReadSources:
+        sources = self._owner_provider_budget_read_sources
+        if type(sources) is not OwnerProviderBudgetReadSources:
+            raise RuntimeError("production_owner_provider_budget_read_sources_not_configured")
+        return sources
+
     @classmethod
     def build(
         cls,
         *,
         reachy: Any,
         sqlcipher_uow_factory: AsyncUnitOfWorkFactory,
         timer_prompt_player: FixedPromptPlayerPort,
         task1_identity_key_provider: Task1IdentityKeyProviderPort,
         clock: ClockPort,
         price_catalog: PriceCatalog,
@@ -2281,20 +2299,37 @@ class ProductionContainer:
             timer_lifecycle = TimerRuntimeSupervisor(
                 timer_runtime,
                 clock,
                 timer_prompt_player,
                 tick_seconds=timer_tick_seconds,
             )
             runtime_provider_identities = _production_runtime_provider_identities()
             provider_reviews = SqlcipherCurrentProviderReviews(
                 runtime_provider_identities,
             )
+            owner_provider_budget_read_sources = OwnerProviderBudgetReadSources(
+                provider_defaults=provider_defaults,
+                price_catalog=price_catalog,
+                runtime_identities=runtime_provider_identities,
+                activation_evidence=SqlCloudActivationEvidenceStore(
+                    sqlcipher_uow_factory,
+                    stt_verifier=ProductionCloudSttActivationEvidenceVerifier(
+                        commitment_root=task1_keys.receipt.root_key,
+                        key_id=task1_keys.receipt.key_id,
+                    ),
+                    tts_verifier=ProductionCloudTtsActivationEvidenceVerifier(
+                        commitment_root=task1_keys.receipt.root_key,
+                        key_id=task1_keys.receipt.key_id,
+                    ),
+                    clock=clock,
+                ),
+            )
             resilience = build_production_resilience_runtime(
                 clock=clock,
                 transient_provider_errors=(TransientProviderError,),
             )
             qwen_activation_store = SqlQwenActivationStore(
                 commitment_root=task1_keys.receipt.root_key,
                 key_id=task1_keys.receipt.key_id,
                 catalog=price_catalog,
                 action_parameter_root=task1_keys.action_parameters.root_key,
             )
@@ -2520,20 +2555,21 @@ class ProductionContainer:
                 task1_identity=task1_identity,
                 identity_lifecycle=identity_lifecycle,
                 privacy_post_response=privacy_post_response,
                 action_memory=action_memory,
                 timer_runtime=timer_runtime,
                 timer_lifecycle=timer_lifecycle,
                 resilience=resilience,
             )
             container._provider_secret_provider = controlled_search_provider_secret_provider
             container._runtime_provider_identities = runtime_provider_identities
+            container._owner_provider_budget_read_sources = owner_provider_budget_read_sources
             container.operational_views = build_production_operational_views(
                 sqlcipher_uow_factory=sqlcipher_uow_factory,
                 clock=clock,
                 budget_evidence=budget_evidence,
                 price_catalog=price_catalog,
                 soft_cap_micros_sgd=provider_defaults.budget.soft_limit_micros_sgd,
                 hard_cap_micros_sgd=provider_defaults.budget.hard_limit_micros_sgd,
                 audit_chain_keys={
                     task1_keys.audit_chain.key_id: task1_keys.audit_chain.root_key,
                 },

## apps/core/src/tuntun_core/bootstrap/owner_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/bootstrap/owner_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
index 821a201..9828b59 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
@@ -16,20 +16,23 @@ from tuntun_core.api.mutations import MutationCoordinator
 from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
 from tuntun_core.api.owner_reads import OwnerReadPorts
 from tuntun_core.api.profile_action_mapper import ProfileLifecycleActionMapper
 from tuntun_core.api.profile_mutations import OwnerProfileMutationPorts
 from tuntun_core.api.profile_results import OwnerProfileExportResults
 from tuntun_core.bootstrap.action_memory import (
     ActionMemoryRuntime,
     UuidFactory,
     require_lifecycle_external_action_provider_ready,
 )
+from tuntun_core.bootstrap.owner_provider_budget_sources import (
+    OwnerProviderBudgetReadSources,
+)
 from tuntun_core.bootstrap.owner_read_views import build_owner_read_ports
 from tuntun_core.services.actions.executor import ActionMutationCoordinatorPort
 from tuntun_core.services.auth.local import LocalAuthenticationService
 from tuntun_core.services.auth.owner_passkeys import (
     ProductionOwnerPasskeyAuthService,
     build_production_owner_auth_ports,
 )
 from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
 from tuntun_core.services.identity.consent import ConsentService
 from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
@@ -66,36 +69,38 @@ class _HouseholdOwnerAuthority:
 
 def build_owner_profile_mutation_runtime(
     *,
     household_id: UUID,
     async_uow_factory: AsyncUnitOfWorkFactory,
     clock: ClockPort,
     keys: Task1IdentityKeyBundle,
     action_memory: ActionMemoryRuntime,
     authentication: LocalAuthenticationService,
     relying_party: WebAuthnRelyingParty,
+    provider_budget_read_sources: OwnerProviderBudgetReadSources,
 ) -> OwnerProfileMutationRuntime:
     """Compose the existing authenticated action path; never accept an AuthContext.
 
     The caller supplies the already-installed action/lifecycle and identity runtime.
     This builder performs no provider, Keychain, listener, or hardware operations.
     Auth ports and mutation revalidation share one production WebAuthn service;
     issued grants use the same key material as the identity/action runtime.
     """
     if (
         type(household_id) is not UUID
         or type(async_uow_factory) is not AsyncUnitOfWorkFactory
         or type(keys) is not Task1IdentityKeyBundle
         or type(action_memory) is not ActionMemoryRuntime
         or type(action_memory.child_memory_consents) is not ConsentService
         or type(authentication) is not LocalAuthenticationService
         or type(relying_party) is not WebAuthnRelyingParty
+        or type(provider_budget_read_sources) is not OwnerProviderBudgetReadSources
     ):
         raise TypeError("owner profile composition is incomplete")
     require_lifecycle_external_action_provider_ready(action_memory.action_provider_registry)
     ports = build_production_owner_auth_ports(
         uow_factory=async_uow_factory,
         clock=clock,
         relying_party=relying_party,
         local_authentication=authentication,
         binding_root=keys.action_parameters.root_key,
         binding_key_id=keys.action_parameters.key_id,
@@ -107,20 +112,21 @@ def build_owner_profile_mutation_runtime(
         raise TypeError("owner profile composition authority is incomplete")
     reads = build_owner_read_ports(
         household_id=household_id,
         async_uow_factory=async_uow_factory,
         clock=clock,
         keys=keys,
         auth=ports,
         memory_queries=action_memory.memory_queries,
         action_proposals=action_memory.action_proposals,
         consents=action_memory.child_memory_consents,
+        provider_budget_read_sources=provider_budget_read_sources,
     )
     authority = _HouseholdOwnerAuthority(household_id, ports.sessions)
     ids = UuidFactory()
     profiles_mapper = ProfileLifecycleActionMapper(
         authority=authority,
         profile_crypto=ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id),
         commitments=action_memory.action_parameter_commitments,
         provenance=action_memory.action_provenance,
         sources=action_memory.local_action_sources,
         clock=clock,

## apps/core/src/tuntun_core/bootstrap/owner_read_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/bootstrap/owner_read_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
index 9deaee7..e3513a9 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
@@ -3,51 +3,58 @@ from __future__ import annotations
 from typing import Never
 from uuid import UUID
 
 from tuntun_contracts.ports import ClockPort
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
 from tuntun_core.adapters.sqlcipher.owner_backup_views import SqlOwnerBackupReader
 from tuntun_core.adapters.sqlcipher.owner_consent_views import SqlOwnerConsentReader
 from tuntun_core.adapters.sqlcipher.owner_memory_views import SqlOwnerMemoryReader
 from tuntun_core.adapters.sqlcipher.owner_metadata_views import SqlOwnerMetadataReader
+from tuntun_core.adapters.sqlcipher.owner_provider_budget_views import (
+    SqlOwnerProviderBudgetReader,
+)
 from tuntun_core.api.auth_dtos import PasskeyListView
 from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
 from tuntun_core.api.owner_reads import OwnerReadPorts
 from tuntun_core.services.actions.proposals import ActionProposalService
 from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
 from tuntun_core.services.identity.consent import ConsentService
 from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
 
+from .owner_provider_budget_sources import OwnerProviderBudgetReadSources
+
 
 def build_owner_read_ports(
     *,
     household_id: UUID,
     async_uow_factory: AsyncUnitOfWorkFactory,
     clock: ClockPort,
     keys: Task1IdentityKeyBundle,
     auth: OwnerAuthPorts,
     memory_queries: LocalMemoryQueryService,
     action_proposals: ActionProposalService,
     consents: ConsentService,
+    provider_budget_read_sources: OwnerProviderBudgetReadSources,
 ) -> OwnerReadPorts:
     """Compose bounded owner reads over the installed auth and identity runtime."""
 
     if (
         type(household_id) is not UUID
         or type(async_uow_factory) is not AsyncUnitOfWorkFactory
         or not callable(getattr(clock, "now", None))
         or type(keys) is not Task1IdentityKeyBundle
         or type(auth) is not OwnerAuthPorts
         or type(memory_queries) is not LocalMemoryQueryService
         or type(action_proposals) is not ActionProposalService
         or type(consents) is not ConsentService
+        or type(provider_budget_read_sources) is not OwnerProviderBudgetReadSources
     ):
         raise TypeError("owner read composition is incomplete")
     service = auth.sessions
     if type(service) is not ProductionOwnerPasskeyAuthService or any(
         slot is not service
         for slot in (auth.login, auth.loopback_proofs, auth.step_up, auth.credentials)
     ):
         raise TypeError("owner read composition authority is incomplete")
 
     metadata = SqlOwnerMetadataReader(
@@ -73,36 +80,43 @@ def build_owner_read_ports(
         memory_queries=memory_queries,
         action_proposals=action_proposals,
     )
     consent_reader = SqlOwnerConsentReader(
         household_id=household_id,
         async_uow_factory=async_uow_factory,
         clock=clock,
         authority=service,
         consents=consents,
     )
+    provider_budget_reader = SqlOwnerProviderBudgetReader(
+        household_id=household_id,
+        async_uow_factory=async_uow_factory,
+        clock=clock,
+        authority=service,
+        sources=provider_budget_read_sources,
+    )
 
     async def passkeys(context: OwnerRequestContext) -> PasskeyListView:
         if type(context) is not OwnerRequestContext or (
             context.principal.household_id != household_id
         ):
             raise PermissionError("owner_read_household_mismatch")
         return await service.passkeys(context)
 
     async def unavailable(*args: object) -> Never:
         del args
         raise PermissionError("owner_read_source_unavailable")
 
     return OwnerReadPorts(
         overview_reader=unavailable,
-        provider_list_reader=unavailable,
-        budget_reader=unavailable,
+        provider_list_reader=provider_budget_reader.providers,
+        budget_reader=provider_budget_reader.budget,
         reachy_reader=unavailable,
         offline_capability_reader=unavailable,
         privacy_reader=unavailable,
         access_config_reader=unavailable,
         passkey_list_reader=passkeys,
         profile_reader=metadata.profile,
         consent_list_reader=consent_reader.consents,
         enrollment_reader=metadata.enrollment,
         memory_reader=memories.memory,
         backup_list_reader=backups.backups,

## tests/unit/api/test_owner_provider_budget_sources.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/api/test_owner_provider_budget_sources.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_provider_budget_sources.py
index e69de29..c3aa051 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/api/test_owner_provider_budget_sources.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_provider_budget_sources.py
@@ -0,0 +1,108 @@
+from __future__ import annotations
+
+from dataclasses import FrozenInstanceError
+
+import pytest
+from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
+    SqlCloudActivationEvidenceStore,
+)
+from tuntun_core.bootstrap.owner_provider_budget_sources import (
+    OwnerProviderBudgetReadSources,
+)
+from tuntun_core.services.budget.catalog import PriceCatalog
+from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
+from tuntun_core.services.providers.review import RuntimeProviderIdentity
+
+
+class _SyntheticRuntimeIdentityReader:
+    def __init__(self) -> None:
+        self.calls = 0
+
+    def require_current(self, provider: str) -> RuntimeProviderIdentity:
+        del provider
+        self.calls += 1
+        return RuntimeProviderIdentity(
+            project_id_commitment_sha256="0" * 64,
+            credential_kind="project_service_account",
+            admin_key_present=False,
+        )
+
+
+class _ProviderDefaultsSubclass(ProviderDefaultsDocumentV1):
+    pass
+
+
+class _PriceCatalogSubclass(PriceCatalog):
+    pass
+
+
+class _ActivationEvidenceSubclass(SqlCloudActivationEvidenceStore):
+    pass
+
+
+def _provider_defaults() -> ProviderDefaultsDocumentV1:
+    return ProviderDefaultsDocumentV1.model_construct()
+
+
+def _activation_evidence() -> SqlCloudActivationEvidenceStore:
+    return object.__new__(SqlCloudActivationEvidenceStore)
+
+
+def test_source_bundle_preserves_exact_sources_without_constructor_io() -> None:
+    provider_defaults = _provider_defaults()
+    price_catalog = PriceCatalog(prices=(), fx=None)
+    runtime_identities = _SyntheticRuntimeIdentityReader()
+    activation_evidence = _activation_evidence()
+
+    sources = OwnerProviderBudgetReadSources(
+        provider_defaults=provider_defaults,
+        price_catalog=price_catalog,
+        runtime_identities=runtime_identities,
+        activation_evidence=activation_evidence,
+    )
+
+    assert sources.provider_defaults is provider_defaults
+    assert sources.price_catalog is price_catalog
+    assert sources.runtime_identities is runtime_identities
+    assert sources.activation_evidence is activation_evidence
+    assert runtime_identities.calls == 0
+
+
+@pytest.mark.parametrize(
+    ("field", "invalid"),
+    (
+        ("provider_defaults", object()),
+        ("provider_defaults", _ProviderDefaultsSubclass.model_construct()),
+        ("price_catalog", object()),
+        ("price_catalog", _PriceCatalogSubclass(prices=(), fx=None)),
+        ("runtime_identities", object()),
+        ("runtime_identities", _SyntheticRuntimeIdentityReader),
+        ("activation_evidence", object()),
+        ("activation_evidence", object.__new__(_ActivationEvidenceSubclass)),
+    ),
+)
+def test_source_bundle_rejects_invalid_source_shapes(field: str, invalid: object) -> None:
+    values: dict[str, object] = {
+        "provider_defaults": _provider_defaults(),
+        "price_catalog": PriceCatalog(prices=(), fx=None),
+        "runtime_identities": _SyntheticRuntimeIdentityReader(),
+        "activation_evidence": _activation_evidence(),
+    }
+    values[field] = invalid
+
+    with pytest.raises(TypeError, match="owner provider budget read source required"):
+        OwnerProviderBudgetReadSources(**values)  # type: ignore[arg-type]
+
+
+def test_source_bundle_is_frozen_slotted_and_repr_redacted() -> None:
+    sources = OwnerProviderBudgetReadSources(
+        provider_defaults=_provider_defaults(),
+        price_catalog=PriceCatalog(prices=(), fx=None),
+        runtime_identities=_SyntheticRuntimeIdentityReader(),
+        activation_evidence=_activation_evidence(),
+    )
+
+    assert repr(sources) == "OwnerProviderBudgetReadSources()"
+    assert not hasattr(sources, "__dict__")
+    with pytest.raises(FrozenInstanceError):
+        sources.price_catalog = PriceCatalog(prices=(), fx=None)  # type: ignore[misc]

## tests/unit/api/test_owner_read_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/api/test_owner_read_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
index d9c58ed..4a5b0b4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/api/test_owner_read_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
@@ -5,36 +5,45 @@ import importlib.util
 import inspect
 from dataclasses import MISSING, fields
 from datetime import UTC, datetime, timedelta
 from types import SimpleNamespace
 from typing import Any, cast
 from uuid import UUID, uuid4
 
 import pytest
 from tuntun_contracts.policy import AdminSessionPrincipal
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
+    SqlCloudActivationEvidenceStore,
+)
 from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
 from tuntun_core.api.lifecycle_dtos import BackupFilter
 from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
 from tuntun_core.api.owner_reads import OwnerReadPorts
 from tuntun_core.bootstrap import owner_mutations
 from tuntun_core.bootstrap.action_memory import ActionMemoryRuntime
 from tuntun_core.bootstrap.owner_mutations import OwnerProfileMutationRuntime
+from tuntun_core.bootstrap.owner_provider_budget_sources import (
+    OwnerProviderBudgetReadSources,
+)
 from tuntun_core.services.actions.proposals import ActionProposalService
 from tuntun_core.services.auth.local import LocalAuthenticationService
 from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
 from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
+from tuntun_core.services.budget.catalog import PriceCatalog
 from tuntun_core.services.identity.consent import ConsentService
 from tuntun_core.services.identity.runtime import (
     Task1IdentityKeyBundle,
     Task1IdentityKeyMaterial,
 )
+from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
+from tuntun_core.services.providers.review import RuntimeProviderIdentity
 
 _NOW = datetime(2026, 9, 20, 8, 0, tzinfo=UTC)
 
 
 class _Clock:
     def now(self) -> datetime:
         return _NOW
 
     def monotonic(self) -> float:
         return _NOW.timestamp()
@@ -99,37 +108,57 @@ def _auth(service: ProductionOwnerPasskeyAuthService) -> OwnerAuthPorts:
         sessions=service,
         step_up=service,
         credentials=service,
     )
 
 
 def _consents() -> ConsentService:
     return object.__new__(ConsentService)
 
 
+class _RuntimeIdentities:
+    def require_current(self, provider: str) -> RuntimeProviderIdentity:
+        assert provider == "openai"
+        return RuntimeProviderIdentity(
+            project_id_commitment_sha256="0" * 64,
+            credential_kind="project_service_account",
+            admin_key_present=False,
+        )
+
+
+def _provider_budget_sources() -> OwnerProviderBudgetReadSources:
+    return OwnerProviderBudgetReadSources(
+        provider_defaults=ProviderDefaultsDocumentV1.model_construct(),
+        price_catalog=PriceCatalog(prices=(), fx=None),
+        runtime_identities=_RuntimeIdentities(),
+        activation_evidence=object.__new__(SqlCloudActivationEvidenceStore),
+    )
+
+
 def test_owner_profile_runtime_requires_real_read_bundle() -> None:
     runtime_fields = {field.name: field for field in fields(OwnerProfileMutationRuntime)}
 
     assert "reads" in runtime_fields
     assert runtime_fields["reads"].default is MISSING
     assert runtime_fields["reads"].default_factory is MISSING
 
 
 def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     household_id = uuid4()
     factory = object.__new__(AsyncUnitOfWorkFactory)
     keys = _keys()
     clock = _Clock()
     service = _service_with_passkey_spy([])
     auth = _auth(service)
+    provider_budget_sources = _provider_budget_sources()
     reads = object.__new__(OwnerReadPorts)
     action_memory = object.__new__(ActionMemoryRuntime)
     child_memory_consents = _consents()
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
     for name in (
         "action_provider_registry",
         "action_results",
         "action_provenance",
         "local_action_sources",
@@ -190,76 +219,81 @@ def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
     object.__setattr__(action_memory, "child_memory_consents", object())
     with pytest.raises(TypeError, match="owner profile composition is incomplete"):
         owner_mutations.build_owner_profile_mutation_runtime(
             household_id=household_id,
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             action_memory=action_memory,
             authentication=authentication,
             relying_party=relying_party,
+            provider_budget_read_sources=provider_budget_sources,
         )
     assert read_calls == []
     object.__setattr__(action_memory, "child_memory_consents", child_memory_consents)
 
     runtime = owner_mutations.build_owner_profile_mutation_runtime(
         household_id=household_id,
         async_uow_factory=factory,
         clock=clock,
         keys=keys,
         action_memory=action_memory,
         authentication=authentication,
         relying_party=relying_party,
+        provider_budget_read_sources=provider_budget_sources,
     )
 
     assert runtime.auth is auth
     assert runtime.auth.login is service
     assert runtime.auth.loopback_proofs is service
     assert runtime.auth.sessions is service
     assert runtime.auth.step_up is service
     assert runtime.auth.credentials is service
     assert runtime.reads is reads
     assert runtime.memory_approvals is locator
     assert len(read_calls) == 1
     assert read_calls[0] == {
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "keys": keys,
         "auth": auth,
         "memory_queries": memory_queries,
         "action_proposals": action_proposals,
         "consents": child_memory_consents,
+        "provider_budget_read_sources": provider_budget_sources,
     }
     assert len(locator_calls) == 1
     assert locator_calls[0]["consents"] is child_memory_consents
 
 
 @pytest.mark.asyncio
 async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     module = _composition_module()
     household_id = uuid4()
     factory = object.__new__(AsyncUnitOfWorkFactory)
     keys = _keys()
     clock = _Clock()
     passkey_calls: list[OwnerRequestContext] = []
     service = _service_with_passkey_spy(passkey_calls)
     auth = _auth(service)
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
     consents = _consents()
+    provider_budget_sources = _provider_budget_sources()
     metadata_captured: dict[str, object] = {}
     backup_captured: dict[str, object] = {}
     memory_captured: dict[str, object] = {}
     consent_captured: dict[str, object] = {}
+    provider_budget_captured: dict[str, object] = {}
     backup_result = object()
 
     class _Metadata:
         def __init__(self, **dependencies: object) -> None:
             metadata_captured.update(dependencies)
 
         async def profile(self, context: OwnerRequestContext, profile_id: UUID) -> object:
             return (context, profile_id)
 
         async def profiles(self, context: OwnerRequestContext, filters: object) -> object:
@@ -290,33 +324,45 @@ async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
         async def memories(self, context: OwnerRequestContext, filters: object) -> object:
             return (context, filters)
 
     class _Consents:
         def __init__(self, **dependencies: object) -> None:
             consent_captured.update(dependencies)
 
         async def consents(self, context: OwnerRequestContext, profile_id: UUID) -> object:
             return (context, profile_id)
 
+    class _ProviderBudget:
+        def __init__(self, **dependencies: object) -> None:
+            provider_budget_captured.update(dependencies)
+
+        async def providers(self, context: OwnerRequestContext) -> object:
+            return ("providers", context)
+
+        async def budget(self, context: OwnerRequestContext) -> object:
+            return ("budget", context)
+
     monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
     monkeypatch.setattr(module, "SqlOwnerBackupReader", _Backups, raising=False)
     monkeypatch.setattr(module, "SqlOwnerMemoryReader", _Memories, raising=False)
     monkeypatch.setattr(module, "SqlOwnerConsentReader", _Consents, raising=False)
+    monkeypatch.setattr(module, "SqlOwnerProviderBudgetReader", _ProviderBudget, raising=False)
     reads = module.build_owner_read_ports(
         household_id=household_id,
         async_uow_factory=factory,
         clock=clock,
         keys=keys,
         auth=auth,
         memory_queries=memory_queries,
         action_proposals=action_proposals,
         consents=consents,
+        provider_budget_read_sources=provider_budget_sources,
     )
 
     assert type(reads) is OwnerReadPorts
     expected_dependencies = {
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "keys": keys,
         "authority": service,
     }
@@ -327,48 +373,55 @@ async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
         "memory_queries": memory_queries,
         "action_proposals": action_proposals,
     }
     assert consent_captured == {
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "authority": service,
         "consents": consents,
     }
+    assert provider_budget_captured == {
+        "household_id": household_id,
+        "async_uow_factory": factory,
+        "clock": clock,
+        "authority": service,
+        "sources": provider_budget_sources,
+    }
     assert reads.memory_reader.__self__ is reads.memory_list_reader.__self__
     context = OwnerRequestContext(principal=_principal(household_id))
     await reads.passkeys(context)
     assert passkey_calls == [context]
     filters = BackupFilter()
     assert await reads.backups(context, filters) == (context, filters, backup_result)
     profile_id = uuid4()
     assert await reads.consents(context, profile_id) == (context, profile_id)
+    assert await reads.providers(context) == ("providers", context)
+    assert await reads.budget(context) == ("budget", context)
 
     wrong_context = OwnerRequestContext(principal=_principal(uuid4()))
     with pytest.raises(PermissionError, match="owner_read_household_mismatch"):
         await reads.passkeys(wrong_context)
     assert passkey_calls == [context]
 
     unsupported_calls = (
         (reads.overview_reader, (context,)),
-        (reads.provider_list_reader, (context,)),
-        (reads.budget_reader, (context,)),
         (reads.reachy_reader, (context,)),
         (reads.offline_capability_reader, (context,)),
         (reads.privacy_reader, (context,)),
         (reads.access_config_reader, (context,)),
         (reads.approval_list_reader, (context, object())),
         (reads.owner_search_reader, (context, object())),
         (reads.search_status_reader, (context,)),
         (reads.audit_list_reader, (context, object())),
     )
-    assert len(unsupported_calls) == 11
+    assert len(unsupported_calls) == 9
     for reader, arguments in unsupported_calls:
         with pytest.raises(PermissionError, match="^owner_read_source_unavailable$"):
             await reader(*arguments)
 
 
 @pytest.mark.parametrize(
     "replacement",
     [
         OwnerAuthPorts(login=None, loopback_proofs=None, sessions=None),
         OwnerAuthPorts(
@@ -388,118 +441,143 @@ def test_owner_read_builder_rejects_incomplete_authority_before_source(
     source_calls: list[object] = []
 
     class _Metadata:
         def __init__(self, **dependencies: object) -> None:
             source_calls.append(dependencies)
 
     monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
     consents = _consents()
+    provider_budget_sources = _provider_budget_sources()
     with pytest.raises(TypeError, match="owner read composition authority is incomplete"):
         module.build_owner_read_ports(
             household_id=uuid4(),
             async_uow_factory=object.__new__(AsyncUnitOfWorkFactory),
             clock=_Clock(),
             keys=_keys(),
             auth=replacement,
             memory_queries=memory_queries,
             action_proposals=action_proposals,
             consents=consents,
+            provider_budget_read_sources=provider_budget_sources,
         )
     assert source_calls == []
 
 
 def test_owner_read_builder_rejects_split_authority_before_source(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     module = _composition_module()
     service = _service_with_passkey_spy([])
     other = _service_with_passkey_spy([])
     source_calls: list[object] = []
 
     class _Metadata:
         def __init__(self, **dependencies: object) -> None:
             source_calls.append(dependencies)
 
     monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
     consents = _consents()
+    provider_budget_sources = _provider_budget_sources()
     split = OwnerAuthPorts(
         login=service,
         loopback_proofs=service,
         sessions=service,
         step_up=other,
         credentials=service,
     )
     with pytest.raises(TypeError, match="owner read composition authority is incomplete"):
         module.build_owner_read_ports(
             household_id=uuid4(),
             async_uow_factory=object.__new__(AsyncUnitOfWorkFactory),
             clock=_Clock(),
             keys=_keys(),
             auth=split,
             memory_queries=memory_queries,
             action_proposals=action_proposals,
             consents=consents,
+            provider_budget_read_sources=provider_budget_sources,
         )
     assert source_calls == []
 
 
 def test_owner_read_builder_requires_exact_runtime_dependencies() -> None:
     module = _composition_module()
     parameters = inspect.signature(module.build_owner_read_ports).parameters
-    for name in ("memory_queries", "action_proposals", "consents"):
+    for name in (
+        "memory_queries",
+        "action_proposals",
+        "consents",
+        "provider_budget_read_sources",
+    ):
         assert name in parameters
         assert parameters[name].kind is inspect.Parameter.KEYWORD_ONLY
         assert parameters[name].default is inspect.Parameter.empty
 
     household_id = uuid4()
     factory = object.__new__(AsyncUnitOfWorkFactory)
     keys = _keys()
     service = _service_with_passkey_spy([])
     auth = _auth(service)
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
     consents = _consents()
+    provider_budget_sources = _provider_budget_sources()
     with pytest.raises(TypeError):
         module.build_owner_read_ports(
             household_id=household_id,
             async_uow_factory=factory,
             clock=_Clock(),
             keys=keys,
             auth=auth,
         )
     with pytest.raises(TypeError, match="owner read composition is incomplete"):
         module.build_owner_read_ports(
             household_id=household_id,
             async_uow_factory=factory,
             clock=_Clock(),
             keys=keys,
             auth=auth,
             memory_queries=cast(Any, object()),
             action_proposals=action_proposals,
             consents=consents,
+            provider_budget_read_sources=provider_budget_sources,
         )
     with pytest.raises(TypeError, match="owner read composition is incomplete"):
         module.build_owner_read_ports(
             household_id=household_id,
             async_uow_factory=factory,
             clock=_Clock(),
             keys=keys,
             auth=auth,
             memory_queries=memory_queries,
             action_proposals=cast(Any, object()),
             consents=consents,
+            provider_budget_read_sources=provider_budget_sources,
         )
     with pytest.raises(TypeError, match="owner read composition is incomplete"):
         module.build_owner_read_ports(
             household_id=household_id,
             async_uow_factory=factory,
             clock=_Clock(),
             keys=keys,
             auth=auth,
             memory_queries=memory_queries,
             action_proposals=action_proposals,
             consents=cast(Any, object()),
+            provider_budget_read_sources=provider_budget_sources,
+        )
+    with pytest.raises(TypeError, match="owner read composition is incomplete"):
+        module.build_owner_read_ports(
+            household_id=household_id,
+            async_uow_factory=factory,
+            clock=_Clock(),
+            keys=keys,
+            auth=auth,
+            memory_queries=memory_queries,
+            action_proposals=action_proposals,
+            consents=consents,
+            provider_budget_read_sources=cast(Any, object()),
         )

## tests/unit/api/test_owner_profile_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/api/test_owner_profile_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_profile_composition.py
index 74b5454..2fa26ec 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/unit/api/test_owner_profile_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_profile_composition.py
@@ -1,34 +1,46 @@
 from __future__ import annotations
 
+import inspect
 from types import SimpleNamespace
 from uuid import uuid4
 
 import pytest
 from tuntun_core.bootstrap.owner_mutations import build_owner_profile_mutation_runtime
 
 
+def test_owner_profile_composition_requires_provider_budget_sources_keyword() -> None:
+    parameter = inspect.signature(build_owner_profile_mutation_runtime).parameters[
+        "provider_budget_read_sources"
+    ]
+
+    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
+    assert parameter.default is inspect.Parameter.empty
+
+
 @pytest.mark.parametrize("bad_household", [None, "household", 1])
 def test_owner_profile_composition_requires_exact_household(bad_household):
     with pytest.raises(TypeError, match="owner profile composition"):
         build_owner_profile_mutation_runtime(
             household_id=bad_household,
             async_uow_factory=SimpleNamespace(),
             clock=SimpleNamespace(),
             keys=SimpleNamespace(),
             action_memory=SimpleNamespace(),
             authentication=SimpleNamespace(),
             relying_party=SimpleNamespace(),
+            provider_budget_read_sources=SimpleNamespace(),
         )
 
 
 def test_owner_profile_composition_rejects_incomplete_runtime():
     with pytest.raises(TypeError, match="owner profile composition"):
         build_owner_profile_mutation_runtime(
             household_id=uuid4(),
             async_uow_factory=SimpleNamespace(),
             clock=SimpleNamespace(),
             keys=SimpleNamespace(),
             action_memory=SimpleNamespace(),
             authentication=SimpleNamespace(),
             relying_party=SimpleNamespace(),
+            provider_budget_read_sources=SimpleNamespace(),
         )

## tests/integration/providers/test_gateway_runtime_wiring.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/providers/test_gateway_runtime_wiring.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/providers/test_gateway_runtime_wiring.py
index fa216c2..ee71521 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/providers/test_gateway_runtime_wiring.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/providers/test_gateway_runtime_wiring.py
@@ -95,21 +95,21 @@ class _CountingSecretProvider:
 
 class _UnusedTimerPromptPlayer:
     def require_prompt(self, prompt_id: str) -> None:
         if prompt_id != "timer_due":
             raise ValueError("offline prompt asset unknown")
 
     async def play(self, prompt_id: str, turn_id: object) -> object:
         raise AssertionError((prompt_id, turn_id))
 
 
-_GUEST_DISCLOSURE_VERSION = "c11-route-disclosure-v1"
+_GUEST_DISCLOSURE_VERSION = "phase1-disclosure-v1"
 
 
 def _commitment() -> Commitment:
     return Commitment(
         algorithm="HMAC-SHA-256",
         key_id="route-hmac-v1",
         value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
     )
 
 
@@ -714,50 +714,65 @@ def test_production_composition_requires_explicit_provider_defaults_contract() -
     assert "provider_defaults" in core_signature.parameters
     assert "hard_limit" not in core_signature.parameters
     assert "soft_limit" not in core_signature.parameters
     assert "provider_secret_provider" not in core_signature.parameters
     assert "allow_test_provider_secret_provider" not in core_signature.parameters
     assert "runtime_provider_identities" not in core_signature.parameters
 
     container_signature = inspect.signature(ProductionContainer)
     assert "provider_secret_provider" not in container_signature.parameters
     assert "runtime_provider_identities" not in container_signature.parameters
+    assert "owner_provider_budget_read_sources" not in container_signature.parameters
 
     build_signature = inspect.signature(ProductionContainer.build)
     provider_defaults_path = build_signature.parameters["provider_defaults_path"]
     assert provider_defaults_path.default is inspect.Parameter.empty
     assert "hard_limit" not in build_signature.parameters
     assert "soft_limit" not in build_signature.parameters
     assert "route_authorizer" not in build_signature.parameters
     assert "configured_state_root" not in build_signature.parameters
     assert "application_paths" not in build_signature.parameters
     assert "provider_secret_provider" not in build_signature.parameters
     assert "allow_test_provider_secret_provider" not in build_signature.parameters
     assert "runtime_provider_identities" not in build_signature.parameters
+    assert "owner_provider_budget_read_sources" not in build_signature.parameters
     assert "test_runtime_provider_identities" not in build_signature.parameters
     assert "allow_test_runtime_provider_identity_reader" not in build_signature.parameters
     assert "build_for_tests" not in vars(ProductionContainer)
     assert "_build_for_tests" not in vars(ProductionContainer)
 
     rejected_production_overrides = {
         "configured_state_root": object(),
         "application_paths": object(),
         "provider_secret_provider": object(),
         "runtime_provider_identities": object(),
         "test_runtime_provider_identities": object(),
         "allow_test_runtime_provider_identity_reader": True,
     }
     for name, value in rejected_production_overrides.items():
         with pytest.raises(TypeError, match=name):
             ProductionContainer.build(**{name: value})  # type: ignore[arg-type]
 
 
+def test_owner_provider_budget_read_sources_are_unavailable_before_real_build() -> None:
+    from tuntun_core.bootstrap.container import ProductionContainer
+
+    unbuilt = object.__new__(ProductionContainer)
+    unbuilt._owner_provider_budget_read_sources = None
+
+    with pytest.raises(
+        RuntimeError,
+        match="production_owner_provider_budget_read_sources_not_configured",
+    ):
+        unbuilt.require_owner_provider_budget_read_sources()
+
+
 def test_production_controlled_search_owns_openai_runtime_identity_and_client() -> None:
     from tuntun_core.bootstrap.container import ProductionContainer
 
     parameters = inspect.signature(ProductionContainer.compose_controlled_search).parameters
 
     assert "runtime_provider_identities" not in parameters
     assert "openai_client" not in parameters
 
 
 def test_production_live_voice_client_uses_container_owned_runtime_identity(
@@ -1544,20 +1559,87 @@ def test_production_container_build_loads_explicit_provider_defaults_path(
         )
     try:
         assert calls == [defaults_path]
         assert production.core.budget_guard._hard_limit == 10
         assert production.core.budget_guard._soft_limit == 5
         assert production.core.budget_guard._reservation_expiry == timedelta(seconds=45)
     finally:
         production.core_process_lease.release_after_shutdown()
 
 
+def test_production_container_owns_exact_provider_budget_read_sources(
+    monkeypatch: pytest.MonkeyPatch,
+    async_uow_factory,
+    route_clock,
+    catalog,
+    budget_evidence,
+    tmp_path,
+) -> None:
+    from tuntun_core.adapters.openai.runtime_identity import (
+        _FixedPathKeychainRuntimeProviderIdentityReader,
+    )
+    from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
+        SqlCloudActivationEvidenceStore,
+    )
+    from tuntun_core.bootstrap import container as container_module
+    from tuntun_core.services.providers.tts_activation import (
+        ProductionCloudSttActivationEvidenceVerifier,
+        ProductionCloudTtsActivationEvidenceVerifier,
+    )
+
+    defaults_path = tmp_path / "provider-defaults.yaml"
+    loaded_defaults = _provider_defaults_document(
+        soft_limit=5,
+        hard_limit=10,
+        expiry_seconds=45,
+    )
+    monkeypatch.setattr(
+        container_module,
+        "load_provider_defaults",
+        lambda path: loaded_defaults if path == defaults_path else None,
+    )
+    application_paths = _application_paths(tmp_path, "production-owner-read-state")
+
+    with installed_test_production_openai_runtime_identity(
+        container_module,
+        application_paths,
+    ):
+        production = container_module.ProductionContainer.build(
+            reachy=object(),
+            sqlcipher_uow_factory=async_uow_factory,
+            timer_prompt_player=_UnusedTimerPromptPlayer(),
+            task1_identity_key_provider=StaticTask1IdentityKeyProvider(),
+            clock=route_clock,
+            price_catalog=catalog,
+            budget_evidence=budget_evidence,
+            provider_defaults_path=defaults_path,
+        )
+    try:
+        sources = production.require_owner_provider_budget_read_sources()
+        activation = sources.activation_evidence
+        task1_keys = task1_test_identity_keys()
+
+        assert sources.provider_defaults is loaded_defaults
+        assert sources.price_catalog is catalog
+        assert sources.runtime_identities is production._runtime_provider_identities
+        assert type(sources.runtime_identities) is _FixedPathKeychainRuntimeProviderIdentityReader
+        assert type(activation) is SqlCloudActivationEvidenceStore
+        assert type(activation._stt_verifier) is ProductionCloudSttActivationEvidenceVerifier
+        assert type(activation._tts_verifier) is ProductionCloudTtsActivationEvidenceVerifier
+        assert activation._stt_verifier._root == task1_keys.receipt.root_key
+        assert activation._stt_verifier._key_id == task1_keys.receipt.key_id
+        assert activation._tts_verifier._root == task1_keys.receipt.root_key
+        assert activation._tts_verifier._key_id == task1_keys.receipt.key_id
+    finally:
+        production.core_process_lease.release_after_shutdown()
+
+
 @pytest.mark.asyncio
 async def test_static_provider_defaults_do_not_satisfy_missing_provider_review(
     async_uow_factory,
     route_clock,
     catalog,
     budget_evidence,
     tmp_path,
 ) -> None:
     from tuntun_core.bootstrap.container import ProductionContainer
 

## tests/integration/storage/test_owner_profile_results.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/storage/test_owner_profile_results.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_results.py
index cbdd432..f57c4bc 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/storage/test_owner_profile_results.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_results.py
@@ -7,54 +7,78 @@ import importlib.util
 import json
 from collections.abc import AsyncIterator
 from dataclasses import dataclass, replace
 from datetime import timedelta
 from typing import Any
 from uuid import uuid4
 
 import pytest
 import pytest_asyncio
 from cryptography.hazmat.primitives.asymmetric import ec
+from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
+    SqlCloudActivationEvidenceStore,
+)
 from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
 from tuntun_core.api.auth_dtos import BoundActionRequest, BoundPasskeyAssertionRequest
 from tuntun_core.api.owner_auth import OwnerRequestContext
 from tuntun_core.api.profile_action_mapper import ProfileExportIntent
 from tuntun_core.bootstrap.action_memory import (
     build_sqlcipher_action_memory_runtime,
     build_sqlcipher_lifecycle_external_action_provider,
     install_lifecycle_external_action_provider,
 )
 from tuntun_core.bootstrap.container import (
     build_task1_identity_container,
     build_task1_sqlcipher_uow_factory,
 )
 from tuntun_core.bootstrap.owner_mutations import build_owner_profile_mutation_runtime
+from tuntun_core.bootstrap.owner_provider_budget_sources import (
+    OwnerProviderBudgetReadSources,
+)
 from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
+from tuntun_core.services.budget.catalog import PriceCatalog
 from tuntun_core.services.budget.evidence import BudgetEvidenceService
+from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
+from tuntun_core.services.providers.review import RuntimeProviderIdentity
 from tuntun_core.services.storage_time import utc_storage
 from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope
 
 from tests.integration.data_lifecycle.test_export_delete import (
     _CompletingManagedBackupCatalog,
     _insert_lifecycle_subject,
     _profile_export_verifier,
     _profile_export_writer,
     _task1_test_keys,
 )
 from tests.integration.storage import test_production_owner_passkeys as passkeys
 
 
 class Clock(passkeys._MutableClock):
     def monotonic(self) -> float:
         return self.now().timestamp()
 
 
+class _UnavailableRuntimeIdentities:
+    def require_current(self, provider: str) -> RuntimeProviderIdentity:
+        del provider
+        raise RuntimeError("synthetic runtime identity unavailable")
+
+
+def _provider_budget_sources() -> OwnerProviderBudgetReadSources:
+    return OwnerProviderBudgetReadSources(
+        provider_defaults=ProviderDefaultsDocumentV1.model_construct(),
+        price_catalog=PriceCatalog(prices=(), fx=None),
+        runtime_identities=_UnavailableRuntimeIdentities(),
+        activation_evidence=object.__new__(SqlCloudActivationEvidenceStore),
+    )
+
+
 @dataclass
 class ExportHarness:
     database: Any
     factory: Any
     clock: Any
     owner: Any
     actions: Any
     authentication: Any
     context: OwnerRequestContext
     prepared: Any
@@ -124,20 +148,21 @@ async def exported(migrated_database: Any) -> AsyncIterator[ExportHarness]:
         owner = build_owner_profile_mutation_runtime(
             household_id=household_id,
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             action_memory=actions,
             authentication=identity.identity_services.authentication,
             relying_party=WebAuthnRelyingParty(
                 rp_id=passkeys._RP_ID, origin=passkeys._ORIGIN, rp_name="Tuntun"
             ),
+            provider_budget_read_sources=_provider_budget_sources(),
         )
         intent = ProfileExportIntent(profile_id=profile_id, exact_label="Shalini")
         idempotency_key = uuid4()
         prepared = await owner.mutations.prepare(context, intent, idempotency_key)
         step_up = owner.auth.step_up
         assert step_up is not None
         options = await step_up.create_passkey_options(
             BoundActionRequest(prepared_mutation_id=prepared.id, idempotency_key=idempotency_key),
             context,
         )

## tests/integration/storage/test_owner_memory_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/storage/test_owner_memory_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_mutations.py
index 086714f..2548dae 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/storage/test_owner_memory_mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_mutations.py
@@ -8,20 +8,23 @@ from datetime import timedelta
 from typing import Any
 from uuid import uuid4
 
 import pytest
 from cryptography.hazmat.primitives.asymmetric import ec
 from sqlalchemy import event
 from tuntun_contracts.actions import MemoryActionDraft
 from tuntun_contracts.base import Sensitivity, canonical_bytes
 from tuntun_contracts.commitments import commit_private
 from tuntun_contracts.provider import RouteAuthorization
+from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
+    SqlCloudActivationEvidenceStore,
+)
 from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
 from tuntun_core.api.auth_dtos import (
     BoundActionRequest,
     BoundPasskeyAssertionRequest,
     PinChallengeRequest,
     PreparedMutationConfirmationRequest,
 )
 from tuntun_core.api.memory_action_mapper import (
     MemoryApproveIntent,
     MemoryEditApproveIntent,
@@ -31,26 +34,32 @@ from tuntun_core.api.owner_auth import OwnerRequestContext
 from tuntun_core.bootstrap.action_memory import (
     build_sqlcipher_action_memory_runtime,
     build_sqlcipher_lifecycle_external_action_provider,
     install_lifecycle_external_action_provider,
 )
 from tuntun_core.bootstrap.container import (
     build_task1_identity_container,
     build_task1_sqlcipher_uow_factory,
 )
 from tuntun_core.bootstrap.owner_mutations import build_owner_profile_mutation_runtime
+from tuntun_core.bootstrap.owner_provider_budget_sources import (
+    OwnerProviderBudgetReadSources,
+)
 from tuntun_core.domain.profile import ConsentPurpose
 from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
+from tuntun_core.services.budget.catalog import PriceCatalog
 from tuntun_core.services.budget.evidence import BudgetEvidenceService
+from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
 from tuntun_core.services.providers.output_pipeline import OutputContext, ValidatedAssistantOutput
 from tuntun_core.services.providers.output_validator import AssistantTurn
 from tuntun_core.services.providers.response_receipts import VerifiedProviderResponseReceipt
+from tuntun_core.services.providers.review import RuntimeProviderIdentity
 from tuntun_core.services.storage_time import utc_storage
 
 from tests.identity_support import task1_test_identity_keys
 from tests.integration.data_lifecycle.test_export_delete import (
     _CompletingManagedBackupCatalog,
     _insert_lifecycle_subject,
     _profile_export_verifier,
     _profile_export_writer,
 )
 from tests.integration.storage import test_child_trial_consent as consent_support
@@ -68,20 +77,35 @@ class OwnerMemoryHarness:
     clock: Any
     factory: Any
     identity: Any
     actions: Any
     owner: Any
     consent: Any
     proposal_id: Any
     sign_count: int = 0
 
 
+class _UnavailableRuntimeIdentities:
+    def require_current(self, provider: str) -> RuntimeProviderIdentity:
+        del provider
+        raise RuntimeError("synthetic runtime identity unavailable")
+
+
+def _provider_budget_sources() -> OwnerProviderBudgetReadSources:
+    return OwnerProviderBudgetReadSources(
+        provider_defaults=ProviderDefaultsDocumentV1.model_construct(),
+        price_catalog=PriceCatalog(prices=(), fx=None),
+        runtime_identities=_UnavailableRuntimeIdentities(),
+        activation_evidence=object.__new__(SqlCloudActivationEvidenceStore),
+    )
+
+
 @asynccontextmanager
 async def _owner_memory_runtime(database, profile_class="k2"):
     private_key = ec.generate_private_key(ec.SECP256R1())
     household_id, owner_id = passkeys._seed_owner_and_passkey(database.engine, private_key)
     principal = passkeys._principal(household_id, owner_id)
     context = OwnerRequestContext(principal=principal)
     passkeys._seed_admin_session(database.engine, principal)
     passkeys._seed_webauthn_session_authority(database.engine, principal)
     child_id = uuid4()
     keys, clock = task1_test_identity_keys(), Clock()
@@ -150,20 +174,21 @@ async def _owner_memory_runtime(database, profile_class="k2"):
         owner = build_owner_profile_mutation_runtime(
             household_id=household_id,
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             action_memory=actions,
             authentication=identity.identity_services.authentication,
             relying_party=WebAuthnRelyingParty(
                 rp_id=passkeys._RP_ID, origin=passkeys._ORIGIN, rp_name="Tuntun"
             ),
+            provider_budget_read_sources=_provider_budget_sources(),
         )
         harness = OwnerMemoryHarness(
             database,
             private_key,
             context,
             child_id,
             keys,
             clock,
             factory,
             identity,

## tests/integration/storage/test_owner_profile_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/storage/test_owner_profile_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_mutations.py
index f7107a6..0f35e30 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/storage/test_owner_profile_mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_mutations.py
@@ -1,42 +1,51 @@
 from __future__ import annotations
 
 import base64
 import json
 from typing import Any
 from uuid import UUID, uuid4
 
 import httpx
 import pytest
 from cryptography.hazmat.primitives.asymmetric import ec
+from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
+    SqlCloudActivationEvidenceStore,
+)
 from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
 from tuntun_core.api.auth_dtos import BoundActionRequest, BoundPasskeyAssertionRequest
 from tuntun_core.api.middleware import OwnerApiBoundaryConfig
 from tuntun_core.api.owner_app import OwnerAppDependencies, create_owner_app
 from tuntun_core.api.owner_auth import OwnerRequestContext
 from tuntun_core.api.profile_action_mapper import ProfileDeleteIntent, ProfileExportIntent
 from tuntun_core.bootstrap.action_memory import (
     build_sqlcipher_action_memory_runtime,
     build_sqlcipher_lifecycle_external_action_provider,
     install_lifecycle_external_action_provider,
 )
 from tuntun_core.bootstrap.container import (
     build_task1_identity_container,
     build_task1_sqlcipher_uow_factory,
 )
 from tuntun_core.bootstrap.owner_mutations import (
     OwnerProfileMutationRuntime,
     build_owner_profile_mutation_runtime,
 )
+from tuntun_core.bootstrap.owner_provider_budget_sources import (
+    OwnerProviderBudgetReadSources,
+)
 from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
+from tuntun_core.services.budget.catalog import PriceCatalog
 from tuntun_core.services.budget.evidence import BudgetEvidenceService
 from tuntun_core.services.data_lifecycle.deletion import ManagedBackupReconciliationPending
+from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
+from tuntun_core.services.providers.review import RuntimeProviderIdentity
 
 from tests.integration.api import test_owner_app_composition as api_support
 from tests.integration.data_lifecycle.test_export_delete import (
     _CompletingManagedBackupCatalog,
     _insert_lifecycle_subject,
     _profile_export_verifier,
     _profile_export_writer,
     _task1_test_keys,
 )
 from tests.integration.storage import test_production_owner_passkeys as passkeys
@@ -44,20 +53,35 @@ from tests.security.test_loopback_dpop import _proof
 
 _HTTP_ORIGIN = "http://127.0.0.1:8787"
 _HTTP_RP_ID = "127.0.0.1"
 
 
 class Clock(passkeys._Clock):
     def monotonic(self) -> float:
         return self.now().timestamp()
 
 
+class _UnavailableRuntimeIdentities:
+    def require_current(self, provider: str) -> RuntimeProviderIdentity:
+        del provider
+        raise RuntimeError("synthetic runtime identity unavailable")
+
+
+def _provider_budget_sources() -> OwnerProviderBudgetReadSources:
+    return OwnerProviderBudgetReadSources(
+        provider_defaults=ProviderDefaultsDocumentV1.model_construct(),
+        price_catalog=PriceCatalog(prices=(), fx=None),
+        runtime_identities=_UnavailableRuntimeIdentities(),
+        activation_evidence=object.__new__(SqlCloudActivationEvidenceStore),
+    )
+
+
 class _PendingOnceBackups(_CompletingManagedBackupCatalog):
     def __init__(self):
         self.pending = True
 
     async def delete_all_containing(self, profile_id):
         if self.pending:
             self.pending = False
             raise ManagedBackupReconciliationPending("private backup reconciliation detail")
         return await super().delete_all_containing(profile_id)
 
@@ -137,20 +161,21 @@ async def test_owner_profile_lifecycle_uses_real_admin_session_without_conversat
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             action_memory=actions,
             authentication=identity.identity_services.authentication,
             relying_party=WebAuthnRelyingParty(
                 rp_id=_HTTP_RP_ID if through_http else passkeys._RP_ID,
                 origin=_HTTP_ORIGIN if through_http else passkeys._ORIGIN,
                 rp_name="Tuntun",
             ),
+            provider_budget_read_sources=_provider_budget_sources(),
         )
         if through_http:
             await _exercise_http_runtime(
                 owner,
                 private_key,
                 household_id,
                 owner_id,
                 profile_id,
                 intent_type,
                 migrated_database.engine,

## tests/integration/storage/test_owner_read_runtime.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/storage/test_owner_read_runtime.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_read_runtime.py
index faee79b..2f1a479 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/storage/test_owner_read_runtime.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_read_runtime.py
@@ -8,40 +8,64 @@ from typing import Any
 from uuid import UUID, uuid4
 
 import httpx
 import pytest
 import sqlalchemy as sa
 from cryptography.hazmat.primitives.asymmetric import ec
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
     AsyncUnitOfWork,
     AsyncUnitOfWorkFactory,
 )
+from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
+    SqlCloudActivationEvidenceStore,
+)
 from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlManagedBackupCatalog
 from tuntun_core.adapters.sqlcipher.owner_auth_repositories import owner_auth_repository_facades
 from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
 from tuntun_core.api.auth_dtos import PasskeyListView
 from tuntun_core.api.identity_memory_dtos import EnrollmentView
 from tuntun_core.api.lifecycle_dtos import BackupFilter, BackupListView
 from tuntun_core.api.owner_auth import OwnerRequestContext
 from tuntun_core.api.profile_consent_dtos import (
     ConsentListView,
     ProfileFilter,
     ProfileListView,
     ProfileView,
 )
+from tuntun_core.bootstrap.owner_provider_budget_sources import (
+    OwnerProviderBudgetReadSources,
+)
+from tuntun_core.services.budget.catalog import PriceCatalog
+from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
+from tuntun_core.services.providers.review import RuntimeProviderIdentity
 from tuntun_core.services.storage_time import utc_storage
 
 from tests.integration.storage import test_production_owner_passkeys as passkey_support
 
 pytestmark = pytest.mark.asyncio
 
 
+class _UnavailableRuntimeIdentities:
+    def require_current(self, provider: str) -> RuntimeProviderIdentity:
+        del provider
+        raise RuntimeError("synthetic runtime identity unavailable")
+
+
+def _provider_budget_sources() -> OwnerProviderBudgetReadSources:
+    return OwnerProviderBudgetReadSources(
+        provider_defaults=ProviderDefaultsDocumentV1.model_construct(),
+        price_catalog=PriceCatalog(prices=(), fx=None),
+        runtime_identities=_UnavailableRuntimeIdentities(),
+        activation_evidence=object.__new__(SqlCloudActivationEvidenceStore),
+    )
+
+
 async def test_direct_passkey_read_rejects_authority_before_credential_projection() -> None:
     principal = passkey_support._principal(
         passkey_support._uuid(9401),
         passkey_support._uuid(9402),
     )
     context = OwnerRequestContext(principal=principal)
     projection_calls: list[object] = []
 
     class _AdminSessions:
         async def require_principal_in_uow(self, supplied: Any, now: Any) -> Any:
@@ -317,20 +341,21 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             action_memory=actions,
             authentication=identity.identity_services.authentication,
             relying_party=WebAuthnRelyingParty(
                 rp_id=mutation_support._HTTP_RP_ID,
                 origin=mutation_support._HTTP_ORIGIN,
                 rp_name="Tuntun",
             ),
+            provider_budget_read_sources=_provider_budget_sources(),
         )
         backup_store = SqlManagedBackupCatalog(factory, clock=clock.now)
         expected_backup_states: dict[UUID, str] = {}
         for index in range(101):
             backup_id = UUID(int=10_000 + index)
             command = replace(
                 backup_support._create_command(
                     migrated_database.path.parent,
                     backup_id,
                     "owner-recovery-v1",
@@ -371,20 +396,26 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
         assert backups._clock is clock
         assert backups._authority is service
         memories = runtime.reads.memory_reader.__self__
         assert runtime.reads.memory_list_reader.__self__ is memories
         assert memories._household_id == household_id
         assert memories._factory is factory
         assert memories._clock is clock
         assert memories._authority is service
         assert memories._queries is actions.memory_queries
         assert memories._actions is actions.action_proposals
+        provider_budget = runtime.reads.provider_list_reader.__self__
+        assert runtime.reads.budget_reader.__self__ is provider_budget
+        assert provider_budget._household_id == household_id
+        assert provider_budget._factory is factory
+        assert provider_budget._clock is clock
+        assert provider_budget._authority is service
 
         authority_uows: list[object] = []
         authority_contexts: list[OwnerRequestContext] = []
         original_require_current_in_uow = service.require_current_in_uow
 
         async def require_current_in_uow(
             uow: object,
             supplied_context: OwnerRequestContext,
             now: Any,
         ) -> OwnerRequestContext:
@@ -482,32 +513,30 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
         assert profile_result.display_label == profile_label
         assert enrollment_result.profile_id == profile_id
         assert {item.profile_id for item in profile_list_result.profiles} == {
             owner_id,
             profile_id,
             child_id,
         }
 
         unsupported_calls = (
             (runtime.reads.overview_reader, (context,)),
-            (runtime.reads.provider_list_reader, (context,)),
-            (runtime.reads.budget_reader, (context,)),
             (runtime.reads.reachy_reader, (context,)),
             (runtime.reads.offline_capability_reader, (context,)),
             (runtime.reads.privacy_reader, (context,)),
             (runtime.reads.access_config_reader, (context,)),
             (runtime.reads.approval_list_reader, (context, object())),
             (runtime.reads.owner_search_reader, (context, object())),
             (runtime.reads.search_status_reader, (context,)),
             (runtime.reads.audit_list_reader, (context, object())),
         )
-        assert len(unsupported_calls) == 11
+        assert len(unsupported_calls) == 9
         for reader, arguments in unsupported_calls:
             with pytest.raises(PermissionError, match="^owner_read_source_unavailable$"):
                 await reader(*arguments)
 
         app = create_owner_app(
             OwnerAppDependencies(
                 boundary=OwnerApiBoundaryConfig(
                     access_mode="loopback",
                     allowed_host="127.0.0.1:8787",
                     allowed_origin=mutation_support._HTTP_ORIGIN,

## tests/integration/test_owner_provider_budget_http.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/test_owner_provider_budget_http.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_owner_provider_budget_http.py
index e69de29..65c87ac 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/test_owner_provider_budget_http.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_owner_provider_budget_http.py
@@ -0,0 +1,358 @@
+from __future__ import annotations
+
+import base64
+import json
+from datetime import timedelta
+from types import SimpleNamespace
+from typing import Any, cast
+from uuid import uuid4
+
+import httpx
+import pytest
+from cryptography.hazmat.primitives.asymmetric import ec
+from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
+    SqlCloudActivationEvidenceStore,
+)
+from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
+from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
+from tuntun_core.api.middleware import OwnerApiBoundaryConfig
+from tuntun_core.api.owner_app import OwnerAppDependencies, create_owner_app
+from tuntun_core.bootstrap.action_memory import (
+    build_sqlcipher_action_memory_runtime,
+    build_sqlcipher_lifecycle_external_action_provider,
+    install_lifecycle_external_action_provider,
+)
+from tuntun_core.bootstrap.container import (
+    build_task1_identity_container,
+    build_task1_sqlcipher_uow_factory,
+)
+from tuntun_core.bootstrap.owner_mutations import build_owner_profile_mutation_runtime
+from tuntun_core.bootstrap.owner_provider_budget_sources import (
+    OwnerProviderBudgetReadSources,
+)
+from tuntun_core.services.auth.local import LocalAuthenticationService
+from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
+from tuntun_core.services.budget.evidence import BudgetEvidenceService
+from tuntun_core.services.providers.openai_speech_activation_commissioning import (
+    openai_speech_activation_snapshot_uuid,
+    require_current_openai_speech_policy_in_transaction,
+)
+from tuntun_core.services.providers.review import (
+    commission_openai_provider_review_for_owner_attended_ceremony,
+)
+from tuntun_core.services.providers.tts_activation import (
+    ProductionCloudSttActivationEvidenceVerifier,
+    ProductionCloudTtsActivationEvidenceVerifier,
+    encode_cloud_stt_activation_evidence,
+    encode_cloud_tts_activation_evidence,
+)
+
+from tests.identity_support import task1_test_identity_keys
+from tests.integration.data_lifecycle.test_export_delete import (
+    _CompletingManagedBackupCatalog,
+    _profile_export_verifier,
+    _profile_export_writer,
+)
+from tests.integration.providers import test_sql_cloud_activation_evidence_store as activation
+from tests.integration.storage import test_owner_profile_mutations as mutation_support
+from tests.integration.storage import test_owner_provider_budget_views as provider_support
+from tests.integration.storage import test_production_owner_passkeys as passkeys
+from tests.security.test_loopback_dpop import _proof
+
+pytestmark = pytest.mark.asyncio
+pytest_plugins = ("tests.integration.storage.conftest",)
+
+
+async def _sources(
+    *,
+    engine: Any,
+    factory: Any,
+    clock: Any,
+) -> OwnerProviderBudgetReadSources:
+    identities = provider_support.RuntimeIdentities()
+    with UnitOfWork(engine) as transaction:
+        commission_openai_provider_review_for_owner_attended_ceremony(
+            transaction,
+            identities,
+            source_capture=b"synthetic authenticated owner review",
+            hard_limit_response=(
+                b'{"object":"project.spend_limit","threshold_amount":10000,'
+                b'"currency":"USD","interval":"month",'
+                b'"enforcement":{"status":"enforcing"}}'
+            ),
+            observed_project_id=provider_support.PROJECT_ID,
+            expected_provider_version=1,
+            expires_at=clock.now() + timedelta(days=1),
+            allow_attended_commissioning=True,
+            now=clock.now(),
+        )
+        transaction.commit()
+    with UnitOfWork(engine) as transaction:
+        policy = require_current_openai_speech_policy_in_transaction(
+            transaction,
+            runtime_identity=identities.identity,
+            observed_at=clock.now(),
+        )
+        transaction.rollback()
+    review_id = openai_speech_activation_snapshot_uuid("review", policy)
+    stt = activation._bind_stt(
+        activation._cloud_stt_evidence(
+            review_receipt_id=review_id,
+            provenance_receipt_id=openai_speech_activation_snapshot_uuid(
+                "stt-provenance",
+                policy,
+            ),
+            measured_at=clock.now(),
+        ),
+        issued_at=clock.now(),
+        expires_at=clock.now() + timedelta(minutes=5),
+    )
+    tts = activation._bind_tts(
+        activation._cloud_tts_evidence(
+            review_receipt_id=review_id,
+            provenance_receipt_id=openai_speech_activation_snapshot_uuid(
+                "tts-provenance",
+                policy,
+            ),
+            measured_at=clock.now(),
+        ),
+        issued_at=clock.now(),
+        expires_at=clock.now() + timedelta(minutes=5),
+    )
+    activation_store = SqlCloudActivationEvidenceStore(
+        factory,
+        stt_verifier=ProductionCloudSttActivationEvidenceVerifier(
+            commitment_root=activation.ROOT,
+            key_id=activation.KEY_ID,
+        ),
+        tts_verifier=ProductionCloudTtsActivationEvidenceVerifier(
+            commitment_root=activation.ROOT,
+            key_id=activation.KEY_ID,
+        ),
+        clock=clock,
+    )
+    await activation_store.upsert_openai_speech_pair(
+        encode_cloud_stt_activation_evidence(stt),
+        encode_cloud_tts_activation_evidence(tts),
+    )
+    identities.calls = 0
+    return OwnerProviderBudgetReadSources(
+        provider_defaults=provider_support._provider_defaults(),
+        price_catalog=provider_support._reader_catalog(clock),
+        runtime_identities=identities,
+        activation_evidence=activation_store,
+    )
+
+
+async def test_authenticated_provider_budget_reads_expose_real_evidence_and_deny_revocation(
+    migrated_database: Any,
+) -> None:
+    engine = migrated_database.engine
+    private_key = ec.generate_private_key(ec.SECP256R1())
+    household_id, owner_id = passkeys._seed_owner_and_passkey(engine, private_key)
+    keys = task1_test_identity_keys()
+    clock = mutation_support.Clock()
+    with engine.begin() as connection:
+        connection.exec_driver_sql(
+            "UPDATE webauthn_credentials SET rp_id=?,origin=?",
+            (mutation_support._HTTP_RP_ID, mutation_support._HTTP_ORIGIN),
+        )
+        connection.exec_driver_sql(
+            "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
+            (
+                ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id).seal_display_label(
+                    household_id,
+                    owner_id,
+                    1,
+                    "Owner",
+                ),
+                str(owner_id),
+            ),
+        )
+    factory = build_task1_sqlcipher_uow_factory(engine, clock, keys)
+    try:
+        identity = build_task1_identity_container(
+            factory,
+            clock,
+            keys,
+            action_authorities_installed=True,
+        )
+        actions = build_sqlcipher_action_memory_runtime(
+            factory,
+            clock,
+            keys,
+            identity_services=identity.identity_services,
+            budget_evidence=BudgetEvidenceService(
+                bytes(range(32)),
+                "budget-evidence-v1",
+                clock,
+            ),
+        )
+        lifecycle = build_sqlcipher_lifecycle_external_action_provider(
+            factory,
+            clock,
+            keys,
+            receipts=actions.action_receipts,
+            action_results=actions.action_results,
+            memory_queries=actions.memory_queries,
+            subject_revocations=identity.subject_revocation_cascade,
+            backups=_CompletingManagedBackupCatalog(),
+            profile_export_verifier=_profile_export_verifier(),
+            profile_export_writer=_profile_export_writer(migrated_database.path.parent),
+        )
+        install_lifecycle_external_action_provider(actions.action_provider_registry, lifecycle)
+        runtime = build_owner_profile_mutation_runtime(
+            household_id=household_id,
+            async_uow_factory=factory,
+            clock=clock,
+            keys=keys,
+            action_memory=actions,
+            authentication=cast(
+                LocalAuthenticationService,
+                identity.identity_services.authentication,
+            ),
+            relying_party=WebAuthnRelyingParty(
+                rp_id=mutation_support._HTTP_RP_ID,
+                origin=mutation_support._HTTP_ORIGIN,
+                rp_name="Tuntun",
+            ),
+            provider_budget_read_sources=await _sources(
+                engine=engine,
+                factory=factory,
+                clock=clock,
+            ),
+        )
+        reservation_runtime = SimpleNamespace(
+            engine=engine,
+            household=household_id,
+            clock=clock,
+        )
+        provider_support._seed_reservation(
+            cast(Any, reservation_runtime),
+            state="settled",
+            amount=25_000_000,
+        )
+        provider_support._seed_reservation(
+            cast(Any, reservation_runtime),
+            state="reserved",
+            amount=50_000_000,
+        )
+        app = create_owner_app(
+            OwnerAppDependencies(
+                boundary=OwnerApiBoundaryConfig(
+                    access_mode="loopback",
+                    allowed_host="127.0.0.1:8787",
+                    allowed_origin=mutation_support._HTTP_ORIGIN,
+                ),
+                auth=runtime.auth,
+                reads=runtime.reads,
+                profile_mutations=runtime.profile_mutations,
+                downloads=runtime.downloads,
+            )
+        )
+        proof_key = ec.generate_private_key(ec.SECP256R1())
+        transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 47000))
+        async with httpx.AsyncClient(
+            transport=transport,
+            base_url=mutation_support._HTTP_ORIGIN,
+            headers={"Origin": mutation_support._HTTP_ORIGIN},
+        ) as client:
+            options = await client.post("/api/v1/auth/login/passkey/options", json={})
+            assert options.status_code == 200, options.text
+            public_key_options = json.loads(
+                base64.b64decode(options.json()["public_key_options_json_b64"])
+            )
+            login = await client.post(
+                "/api/v1/auth/login/passkey/verify",
+                json={
+                    "assertion": passkeys._assertion(
+                        private_key=private_key,
+                        challenge=passkeys._unb64url(public_key_options["challenge"]),
+                        user_handle=passkeys._user_handle(household_id, owner_id),
+                        origin=mutation_support._HTTP_ORIGIN,
+                        rp_id=mutation_support._HTTP_RP_ID,
+                    ).model_dump(mode="json"),
+                    "proof_public_key_p256_jwk_b64": passkeys._proof_public_key_b64(proof_key),
+                },
+            )
+            assert login.status_code == 200, login.text
+            token = login.json()["loopback_token"]
+            nonce = login.json()["proof_nonce"]
+
+            async def signed(path: str, *, expect_nonce: bool = True) -> httpx.Response:
+                nonlocal nonce
+                response = await client.get(
+                    path,
+                    headers={
+                        "Authorization": f"Tuntun {token}",
+                        "DPoP": _proof(
+                            proof_key,
+                            method="GET",
+                            url=mutation_support._HTTP_ORIGIN + path,
+                            body=b"",
+                            token=token,
+                            nonce=nonce,
+                            jti=str(uuid4()),
+                        ),
+                    },
+                )
+                assert response.headers["cache-control"] == "no-store"
+                if expect_nonce:
+                    nonce = response.headers["dpop-nonce"]
+                return response
+
+            providers = await signed("/api/v1/providers")
+            assert providers.status_code == 200, providers.text
+            provider_body = providers.json()
+            assert provider_body["runtime_identity_observed_at"] is not None
+            assert [provider["provider"] for provider in provider_body["providers"]] == ["openai"]
+            assert provider_body["providers"][0]["availability"] == "ready"
+            assert [route["availability"] for route in provider_body["providers"][0]["routes"]] == [
+                "ready",
+                "ready",
+                "ready",
+            ]
+
+            budget = await signed("/api/v1/budget")
+            assert budget.status_code == 200, budget.text
+            assert budget.json() | {"generated_at": None} == {
+                "generated_at": None,
+                "month_key": "2026-09",
+                "timezone": "Asia/Singapore",
+                "soft_limit_micros_sgd": 100_000_000,
+                "hard_limit_micros_sgd": 150_000_000,
+                "spent_micros_sgd": 25_000_000,
+                "reserved_micros_sgd": 50_000_000,
+                "projected_micros_sgd": 75_000_000,
+                "accounting_state": "recorded",
+                "freeze": {"state": "none", "reason_code": None, "recorded_at": None},
+                "state": "ok",
+                "provider_review_state": "current",
+                "pricing_state": "current",
+                "updated_at": None,
+            }
+
+            with engine.begin() as connection:
+                connection.exec_driver_sql(
+                    "UPDATE runtime_settings SET value_json='{}',version=version+1 "
+                    "WHERE key='provider.openai.cloud_stt.activation.current'"
+                )
+            malformed = await signed("/api/v1/providers")
+            assert malformed.status_code == 200, malformed.text
+            malformed_openai = malformed.json()["providers"][0]
+            assert malformed_openai["availability"] == "unavailable"
+            assert [route["activation"]["state"] for route in malformed_openai["routes"]] == [
+                "unavailable",
+                "not_required",
+                "unavailable",
+            ]
+
+            with engine.begin() as connection:
+                connection.exec_driver_sql(
+                    "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
+                    (str(household_id),),
+                )
+            revoked = await signed("/api/v1/budget", expect_nonce=False)
+            assert revoked.status_code == 401
+    finally:
+        await factory.aclose()
