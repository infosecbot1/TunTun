# owner-offline-readiness incremental review task-4a-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/bootstrap/owner_offline_sources.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/bootstrap/owner_offline_sources.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_offline_sources.py
index e69de29..a129c70 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/bootstrap/owner_offline_sources.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_offline_sources.py
@@ -0,0 +1,35 @@
+"""Exact process-owned sources for authenticated owner offline status reads."""
+
+from __future__ import annotations
+
+from dataclasses import dataclass
+
+from tuntun_core.api.middleware import OwnerApiBoundaryConfig
+from tuntun_core.offline.readiness import OfflineAsrStatusLifecycle
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+
+
+@dataclass(frozen=True, slots=True, repr=False)
+class OwnerOfflineReadSources:
+    boundary: OwnerApiBoundaryConfig
+    lifecycle: OfflineAsrStatusLifecycle
+    privacy_authority: PrivacyAuthorityStore | None
+
+    def __post_init__(self) -> None:
+        if (
+            type(self.boundary) is not OwnerApiBoundaryConfig
+            or self.boundary.access_mode != "loopback"
+            or type(self.lifecycle) is not OfflineAsrStatusLifecycle
+            or (
+                self.privacy_authority is not None
+                and type(self.privacy_authority) is not PrivacyAuthorityStore
+            )
+        ):
+            raise TypeError("owner offline read sources require exact composition")
+        self.boundary.__post_init__()
+
+    def __repr__(self) -> str:
+        return "OwnerOfflineReadSources()"
+
+
+__all__ = ["OwnerOfflineReadSources"]

## apps/core/src/tuntun_core/bootstrap/container.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/bootstrap/container.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/container.py
index 8783fe2..30b791d 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/bootstrap/container.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/container.py
@@ -116,20 +116,21 @@ from tuntun_core.bootstrap.lifecycle import (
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
+from tuntun_core.bootstrap.owner_offline_sources import OwnerOfflineReadSources
 from tuntun_core.bootstrap.owner_provider_budget_sources import (
     OwnerProviderBudgetReadSources,
 )
 from tuntun_core.bootstrap.owner_reachy_access_sources import OwnerReachyAccessReadSources
 from tuntun_core.bootstrap.timers import (
     FixedPromptPlayerPort,
     TimerRuntime,
     TimerRuntimeSupervisor,
     build_sqlcipher_timer_runtime,
     install_timer_action_provider,
@@ -147,20 +148,21 @@ from tuntun_core.offline.actions import (
     OfflineTurnRequestContextFactory,
     SqlLiveConsentChallengeSource,
 )
 from tuntun_core.offline.confirmation import OfflineConfirmationAdapter
 from tuntun_core.offline.local_asr import (
     LocalAsrDecoder,
     LocalAsrRecognizer,
     ModelRegistryPort,
     VoskZipLocalAsrDecoder,
 )
+from tuntun_core.offline.readiness import OfflineAsrStatusLifecycle
 from tuntun_core.services.actions.parameter_binding import (
     ActionBindingVerifier,
     ActionParameterBindingVerifier,
 )
 from tuntun_core.services.audit.ledger import AsyncAuditLedger, AuditLedger
 from tuntun_core.services.auth.local import (
     ActionAuthoritySubjectRevocationHandler,
     LocalAuthenticationService,
 )
 from tuntun_core.services.auth.prepared_expiry import (
@@ -2043,20 +2045,21 @@ class ProductionContainer:
         "reachy_stop_loop",
         "reachy_wss_server",
         "reachy_transport_lifecycle",
         "task1_identity",
         "identity_lifecycle",
         "privacy_post_response",
         "controlled_search",
         "action_memory",
         "timer_runtime",
         "timer_lifecycle",
+        "offline_asr_lifecycle",
         "operational_views",
         "resilience",
         "readiness_dependencies",
         "simulated_guest_app",
         "_provider_secret_provider",
         "_runtime_provider_identities",
         "_owner_provider_budget_read_sources",
         "_start_claimed",
         "_stop_requested",
     )
@@ -2112,20 +2115,21 @@ class ProductionContainer:
         self.reachy_stop_loop = reachy_stop_loop
         self.reachy_wss_server = reachy_wss_server
         self.reachy_transport_lifecycle = reachy_transport_lifecycle
         self.task1_identity = task1_identity
         self.identity_lifecycle = identity_lifecycle
         self.privacy_post_response = privacy_post_response
         self.controlled_search = controlled_search
         self.action_memory = action_memory
         self.timer_runtime = timer_runtime
         self.timer_lifecycle = timer_lifecycle
+        self.offline_asr_lifecycle = OfflineAsrStatusLifecycle(core.clock)
         self.operational_views = operational_views
         self._provider_secret_provider: SecretProvider | None = None
         self._runtime_provider_identities: RuntimeProviderIdentityReader | None = None
         self._owner_provider_budget_read_sources: OwnerProviderBudgetReadSources | None = None
         self._start_claimed = False
         self._stop_requested = False
         core_resilience = getattr(core, "resilience", None)
         if (
             resilience is not None
             and core_resilience is not None
@@ -2195,20 +2199,34 @@ class ProductionContainer:
         )
         if privacy_authority is not None and type(privacy_authority) is not PrivacyAuthorityStore:
             raise TypeError("production owner privacy authority must be exact")
         return OwnerReachyAccessReadSources(
             boundary=boundary,
             supervisor=self.reachy_transport_supervisor,
             current_session=self.current_reachy_session,
             privacy_authority=privacy_authority,
         )
 
+    def owner_offline_read_sources(
+        self, boundary: OwnerApiBoundaryConfig
+    ) -> OwnerOfflineReadSources:
+        privacy_authority = (
+            None if self.privacy_post_response is None else self.privacy_post_response.authority
+        )
+        if privacy_authority is not None and type(privacy_authority) is not PrivacyAuthorityStore:
+            raise TypeError("production owner privacy authority must be exact")
+        return OwnerOfflineReadSources(
+            boundary=boundary,
+            lifecycle=self.offline_asr_lifecycle,
+            privacy_authority=privacy_authority,
+        )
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
@@ -2978,20 +2996,21 @@ class ProductionContainer:
 
     async def start(self) -> None:
         # The process lease and shared storage belong to one lifetime startup.
         # Reject duplicate/concurrent calls before they can enter owned cleanup.
         if self._start_claimed or self._stop_requested:
             raise RuntimeError("production_container_already_started")
         self._start_claimed = True
         identity_started = False
         privacy_started = False
         timer_started = False
+        offline_asr_start_attempted = False
         foundation_started = False
         if self.identity_lifecycle is not None:
             try:
                 await self.identity_lifecycle.start()
             except BaseException:
                 # No later runtime has started or accepted traffic. A concurrent
                 # stop owns lease release and deferred shared-storage finalization.
                 if not self._stop_requested:
                     self.core_process_lease.release_after_shutdown()
                 raise
@@ -3002,21 +3021,31 @@ class ProductionContainer:
                 foundation_started = True
             else:
                 await self.budget_lifecycle.start()
                 foundation_started = True
             if self.privacy_post_response is not None:
                 await self.privacy_post_response.lifecycle.start()
                 privacy_started = True
             if self.timer_lifecycle is not None:
                 await self.timer_lifecycle.start()
                 timer_started = True
+            offline_asr_start_attempted = True
+            await self.offline_asr_lifecycle.start()
         except BaseException as error:
+            if offline_asr_start_attempted:
+                try:
+                    await self.offline_asr_lifecycle.stop()
+                except BaseException as cleanup_error:
+                    error.add_note(
+                        "offline ASR cleanup after production start failure raised "
+                        f"{type(cleanup_error).__name__}: {cleanup_error}"
+                    )
             if timer_started and self.timer_lifecycle is not None:
                 try:
                     await self.timer_lifecycle.stop()
                 except BaseException as cleanup_error:
                     error.add_note(
                         "timer runtime cleanup after production start failure raised "
                         f"{type(cleanup_error).__name__}: {cleanup_error}"
                     )
             if privacy_started and self.privacy_post_response is not None:
                 try:
@@ -3050,25 +3079,30 @@ class ProductionContainer:
                     error.add_note(
                         "identity cleanup after production start failure raised "
                         f"{type(cleanup_error).__name__}: {cleanup_error}"
                     )
             raise
 
     async def stop(self) -> None:
         # A concurrent start must leave the lease to the foundation stop gate.
         self._stop_requested = True
         primary: BaseException | None = None
+        try:
+            await self.offline_asr_lifecycle.stop()
+        except BaseException as error:
+            primary = error
         if self.timer_lifecycle is not None:
             try:
                 await self.timer_lifecycle.stop()
             except BaseException as error:
-                primary = error
+                if primary is None:
+                    primary = error
         if self.privacy_post_response is not None:
             try:
                 await self.privacy_post_response.lifecycle.stop()
             except BaseException as error:
                 if primary is None:
                     primary = error
         if self.reachy_transport_lifecycle is not None:
             try:
                 await self.reachy_transport_lifecycle.stop()
             except BaseException as error:
@@ -3334,20 +3368,21 @@ class ProductionContainer:
             coordinator=self.turn_coordinator,
             session_manager=self.session_manager,
             household_id=household_id,
             device_id=device_id,
             loopback_host=loopback_host,
             readiness_dependencies=self.readiness_dependencies,
             route_ids=route_ids,
             duplicate_route_ids=duplicate_route_ids,
             listener_bindings=_LOOPBACK_LISTENER_BINDINGS,
         )
+        self.offline_asr_lifecycle.bind(offline_recognizer)
         self.simulated_guest_app = installed
         return installed
 
 
 def production_installed_phase1_application(
     layout: object,
     settings: object,
     status: object,
 ) -> FastAPI:
     """Build the installed Phase 1 ASGI application used by the macOS runtime."""

## apps/core/src/tuntun_core/bootstrap/owner_read_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/bootstrap/owner_read_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
index 2b742a0..7baf8aa 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
@@ -3,64 +3,74 @@ from __future__ import annotations
 from typing import Never
 from uuid import UUID
 
 from tuntun_contracts.ports import ClockPort
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
 from tuntun_core.adapters.sqlcipher.owner_backup_views import SqlOwnerBackupReader
 from tuntun_core.adapters.sqlcipher.owner_consent_views import SqlOwnerConsentReader
 from tuntun_core.adapters.sqlcipher.owner_memory_views import SqlOwnerMemoryReader
 from tuntun_core.adapters.sqlcipher.owner_metadata_views import SqlOwnerMetadataReader
+from tuntun_core.adapters.sqlcipher.owner_offline_views import OwnerOfflineReader
 from tuntun_core.adapters.sqlcipher.owner_provider_budget_views import (
     SqlOwnerProviderBudgetReader,
 )
 from tuntun_core.adapters.sqlcipher.owner_reachy_access_views import OwnerReachyAccessReader
 from tuntun_core.api.auth_dtos import PasskeyListView
 from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
 from tuntun_core.api.owner_reads import OwnerReadPorts
 from tuntun_core.services.actions.proposals import ActionProposalService
 from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
 from tuntun_core.services.identity.consent import ConsentService
 from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
 
+from .owner_offline_sources import OwnerOfflineReadSources
 from .owner_provider_budget_sources import OwnerProviderBudgetReadSources
 from .owner_reachy_access_sources import OwnerReachyAccessReadSources
 
 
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
     provider_budget_read_sources: OwnerProviderBudgetReadSources,
     reachy_access_read_sources: OwnerReachyAccessReadSources,
+    offline_read_sources: OwnerOfflineReadSources,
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
         or type(provider_budget_read_sources) is not OwnerProviderBudgetReadSources
         or type(reachy_access_read_sources) is not OwnerReachyAccessReadSources
+        or type(offline_read_sources) is not OwnerOfflineReadSources
     ):
         raise TypeError("owner read composition is incomplete")
+    if (
+        offline_read_sources.boundary is not reachy_access_read_sources.boundary
+        or offline_read_sources.privacy_authority
+        is not reachy_access_read_sources.privacy_authority
+    ):
+        raise TypeError("owner read source composition mismatch")
     service = auth.sessions
     if type(service) is not ProductionOwnerPasskeyAuthService or any(
         slot is not service
         for slot in (auth.login, auth.loopback_proofs, auth.step_up, auth.credentials)
     ):
         raise TypeError("owner read composition authority is incomplete")
 
     metadata = SqlOwnerMetadataReader(
         household_id=household_id,
         async_uow_factory=async_uow_factory,
@@ -99,38 +109,45 @@ def build_owner_read_ports(
         sources=provider_budget_read_sources,
     )
 
     reachy_access_reader = OwnerReachyAccessReader(
         household_id=household_id,
         async_uow_factory=async_uow_factory,
         clock=clock,
         authority=service,
         sources=reachy_access_read_sources,
     )
+    offline_reader = OwnerOfflineReader(
+        household_id=household_id,
+        async_uow_factory=async_uow_factory,
+        clock=clock,
+        authority=service,
+        sources=offline_read_sources,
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
         provider_list_reader=provider_budget_reader.providers,
         budget_reader=provider_budget_reader.budget,
         reachy_reader=reachy_access_reader.reachy,
-        offline_capability_reader=unavailable,
+        offline_capability_reader=offline_reader.offline,
         privacy_reader=unavailable,
         access_config_reader=reachy_access_reader.access,
         passkey_list_reader=passkeys,
         profile_reader=metadata.profile,
         consent_list_reader=consent_reader.consents,
         enrollment_reader=metadata.enrollment,
         memory_reader=memories.memory,
         backup_list_reader=backups.backups,
         profile_list_reader=metadata.profiles,
         memory_list_reader=memories.memories,

## apps/core/src/tuntun_core/bootstrap/owner_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/bootstrap/owner_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
index 34611f4..6c24548 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
@@ -16,20 +16,21 @@ from tuntun_core.api.mutations import MutationCoordinator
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
+from tuntun_core.bootstrap.owner_offline_sources import OwnerOfflineReadSources
 from tuntun_core.bootstrap.owner_provider_budget_sources import (
     OwnerProviderBudgetReadSources,
 )
 from tuntun_core.bootstrap.owner_reachy_access_sources import OwnerReachyAccessReadSources
 from tuntun_core.bootstrap.owner_read_views import build_owner_read_ports
 from tuntun_core.services.actions.executor import ActionMutationCoordinatorPort
 from tuntun_core.services.auth.local import LocalAuthenticationService
 from tuntun_core.services.auth.owner_passkeys import (
     ProductionOwnerPasskeyAuthService,
     build_production_owner_auth_ports,
@@ -72,40 +73,48 @@ def build_owner_profile_mutation_runtime(
     *,
     household_id: UUID,
     async_uow_factory: AsyncUnitOfWorkFactory,
     clock: ClockPort,
     keys: Task1IdentityKeyBundle,
     action_memory: ActionMemoryRuntime,
     authentication: LocalAuthenticationService,
     relying_party: WebAuthnRelyingParty,
     provider_budget_read_sources: OwnerProviderBudgetReadSources,
     reachy_access_read_sources: OwnerReachyAccessReadSources,
+    offline_read_sources: OwnerOfflineReadSources,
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
         or type(provider_budget_read_sources) is not OwnerProviderBudgetReadSources
         or type(reachy_access_read_sources) is not OwnerReachyAccessReadSources
+        or type(offline_read_sources) is not OwnerOfflineReadSources
     ):
         raise TypeError("owner profile composition is incomplete")
+    if (
+        offline_read_sources.boundary is not reachy_access_read_sources.boundary
+        or offline_read_sources.privacy_authority
+        is not reachy_access_read_sources.privacy_authority
+    ):
+        raise TypeError("owner profile read source composition mismatch")
     require_lifecycle_external_action_provider_ready(action_memory.action_provider_registry)
     ports = build_production_owner_auth_ports(
         uow_factory=async_uow_factory,
         clock=clock,
         relying_party=relying_party,
         local_authentication=authentication,
         binding_root=keys.action_parameters.root_key,
         binding_key_id=keys.action_parameters.key_id,
     )
     if (
@@ -117,20 +126,21 @@ def build_owner_profile_mutation_runtime(
         household_id=household_id,
         async_uow_factory=async_uow_factory,
         clock=clock,
         keys=keys,
         auth=ports,
         memory_queries=action_memory.memory_queries,
         action_proposals=action_memory.action_proposals,
         consents=action_memory.child_memory_consents,
         provider_budget_read_sources=provider_budget_read_sources,
         reachy_access_read_sources=reachy_access_read_sources,
+        offline_read_sources=offline_read_sources,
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

## tests/unit/api/test_owner_offline_sources.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/unit/api/test_owner_offline_sources.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_offline_sources.py
index e69de29..d26ea39 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/unit/api/test_owner_offline_sources.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_offline_sources.py
@@ -0,0 +1,129 @@
+from __future__ import annotations
+
+import importlib
+import importlib.util
+from dataclasses import FrozenInstanceError, replace
+from datetime import UTC, datetime
+from typing import Any
+from uuid import uuid4
+
+import pytest
+from tuntun_core.api.middleware import OwnerApiBoundaryConfig
+from tuntun_core.bootstrap.container import (
+    PrivacyPostResponseProductionRuntime,
+    ProductionContainer,
+)
+from tuntun_core.offline.readiness import OfflineAsrStatusLifecycle
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+
+MODULE = "tuntun_core.bootstrap.owner_offline_sources"
+
+
+class Clock:
+    def now(self) -> datetime:
+        return datetime(2026, 9, 21, tzinfo=UTC)
+
+    def monotonic(self) -> float:
+        return 1.0
+
+
+def boundary() -> OwnerApiBoundaryConfig:
+    return OwnerApiBoundaryConfig(
+        access_mode="loopback",
+        allowed_host="127.0.0.1:8787",
+        allowed_origin="http://127.0.0.1:8787",
+    )
+
+
+def sources(**overrides: Any) -> Any:
+    assert importlib.util.find_spec(MODULE) is not None, "real owner offline sources required"
+    values = {
+        "boundary": boundary(),
+        "lifecycle": OfflineAsrStatusLifecycle(Clock()),
+        "privacy_authority": PrivacyAuthorityStore(uuid4()),
+    }
+    values.update(overrides)
+    return importlib.import_module(MODULE).OwnerOfflineReadSources(**values)
+
+
+def test_sources_preserve_exact_references_are_frozen_and_redacted() -> None:
+    config = boundary()
+    lifecycle = OfflineAsrStatusLifecycle(Clock())
+    privacy = PrivacyAuthorityStore(uuid4())
+    result = sources(boundary=config, lifecycle=lifecycle, privacy_authority=privacy)
+    assert result.boundary is config
+    assert result.lifecycle is lifecycle
+    assert result.privacy_authority is privacy
+    assert repr(result) == "OwnerOfflineReadSources()"
+    with pytest.raises(FrozenInstanceError):
+        result.lifecycle = None
+
+
+def test_only_privacy_can_be_explicitly_absent() -> None:
+    assert sources(privacy_authority=None).privacy_authority is None
+    with pytest.raises(TypeError):
+        sources(lifecycle=None)
+    with pytest.raises(TypeError):
+        sources(boundary=None)
+
+
+@pytest.mark.parametrize("field", ["boundary", "lifecycle", "privacy_authority"])
+def test_sources_reject_wrong_concrete_types(field: str) -> None:
+    with pytest.raises(TypeError):
+        sources(**{field: object()})
+
+
+def test_sources_reject_subclasses() -> None:
+    class AlternateLifecycle(OfflineAsrStatusLifecycle):
+        pass
+
+    with pytest.raises(TypeError):
+        sources(lifecycle=AlternateLifecycle(Clock()))
+    assert replace(sources(), privacy_authority=None).privacy_authority is None
+
+
+def test_sources_reject_lan_and_tampered_boundaries() -> None:
+    lan = OwnerApiBoundaryConfig(
+        access_mode="lan_https",
+        allowed_host="tuntun.home.arpa:8443",
+        allowed_origin="https://tuntun.home.arpa:8443",
+    )
+    with pytest.raises((TypeError, ValueError)):
+        sources(boundary=lan)
+    invalid = boundary()
+    object.__setattr__(invalid, "allowed_origin", "https://elsewhere.invalid")
+    with pytest.raises((TypeError, ValueError)):
+        sources(boundary=invalid)
+
+
+@pytest.mark.parametrize("with_privacy", [False, True])
+def test_container_factory_uses_owned_sources_without_observation_or_work(
+    monkeypatch: pytest.MonkeyPatch, with_privacy: bool
+) -> None:
+    # Only the no-I/O factory seam is isolated here. Real construction, startup,
+    # successful installation and shutdown are integration requirements.
+    container = object.__new__(ProductionContainer)
+    lifecycle = OfflineAsrStatusLifecycle(Clock())
+    container.offline_asr_lifecycle = lifecycle
+    config = boundary()
+    privacy = PrivacyAuthorityStore(uuid4()) if with_privacy else None
+    runtime = None
+    if with_privacy:
+        runtime = object.__new__(PrivacyPostResponseProductionRuntime)
+        object.__setattr__(runtime, "authority", privacy)
+    container.privacy_post_response = runtime
+
+    def forbidden(*args: object, **kwargs: object) -> Any:
+        raise AssertionError("source composition must not observe or start work")
+
+    for name in ("snapshot", "bind", "start", "stop"):
+        monkeypatch.setattr(OfflineAsrStatusLifecycle, name, forbidden)
+    monkeypatch.setattr(PrivacyAuthorityStore, "state_snapshot", forbidden)
+    result = container.owner_offline_read_sources(config)
+    assert result.boundary is config
+    assert result.lifecycle is lifecycle
+    assert result.privacy_authority is privacy
+    if runtime is not None:
+        object.__setattr__(runtime, "authority", object())
+        with pytest.raises(TypeError):
+            container.owner_offline_read_sources(config)

## tests/unit/api/test_owner_read_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/unit/api/test_owner_read_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
index 189dbab..3400850 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/unit/api/test_owner_read_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
@@ -31,20 +31,21 @@ from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthS
 from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
 from tuntun_core.services.budget.catalog import PriceCatalog
 from tuntun_core.services.identity.consent import ConsentService
 from tuntun_core.services.identity.runtime import (
     Task1IdentityKeyBundle,
     Task1IdentityKeyMaterial,
 )
 from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
 from tuntun_core.services.providers.review import RuntimeProviderIdentity
 
+from tests.unit.api.test_owner_offline_sources import sources as _offline_sources
 from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources
 
 _NOW = datetime(2026, 9, 20, 8, 0, tzinfo=UTC)
 
 
 class _Clock:
     def now(self) -> datetime:
         return _NOW
 
     def monotonic(self) -> float:
@@ -129,39 +130,47 @@ class _RuntimeIdentities:
 
 def _provider_budget_sources() -> OwnerProviderBudgetReadSources:
     return OwnerProviderBudgetReadSources(
         provider_defaults=ProviderDefaultsDocumentV1.model_construct(),
         price_catalog=PriceCatalog(prices=(), fx=None),
         runtime_identities=_RuntimeIdentities(),
         activation_evidence=object.__new__(SqlCloudActivationEvidenceStore),
     )
 
 
+def _matching_offline_sources(reachy_access_sources: Any) -> Any:
+    return _offline_sources(
+        boundary=reachy_access_sources.boundary,
+        privacy_authority=reachy_access_sources.privacy_authority,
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
     provider_budget_sources = _provider_budget_sources()
     reachy_access_sources = _reachy_access_sources()
+    offline_read_sources = _matching_offline_sources(reachy_access_sources)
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
@@ -224,34 +233,52 @@ def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
         owner_mutations.build_owner_profile_mutation_runtime(
             household_id=household_id,
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             action_memory=action_memory,
             authentication=authentication,
             relying_party=relying_party,
             provider_budget_read_sources=provider_budget_sources,
             reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=offline_read_sources,
         )
     assert read_calls == []
     object.__setattr__(action_memory, "child_memory_consents", child_memory_consents)
 
+    split_sources = _reachy_access_sources()
+    with pytest.raises(TypeError, match="owner profile read source composition mismatch"):
+        owner_mutations.build_owner_profile_mutation_runtime(
+            household_id=household_id,
+            async_uow_factory=factory,
+            clock=clock,
+            keys=keys,
+            action_memory=action_memory,
+            authentication=authentication,
+            relying_party=relying_party,
+            provider_budget_read_sources=provider_budget_sources,
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=_matching_offline_sources(split_sources),
+        )
+    assert read_calls == []
+
     runtime = owner_mutations.build_owner_profile_mutation_runtime(
         household_id=household_id,
         async_uow_factory=factory,
         clock=clock,
         keys=keys,
         action_memory=action_memory,
         authentication=authentication,
         relying_party=relying_party,
         provider_budget_read_sources=provider_budget_sources,
         reachy_access_read_sources=reachy_access_sources,
+        offline_read_sources=offline_read_sources,
     )
 
     assert runtime.auth is auth
     assert runtime.auth.login is service
     assert runtime.auth.loopback_proofs is service
     assert runtime.auth.sessions is service
     assert runtime.auth.step_up is service
     assert runtime.auth.credentials is service
     assert runtime.reads is reads
     assert runtime.memory_approvals is locator
@@ -260,20 +287,21 @@ def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "keys": keys,
         "auth": auth,
         "memory_queries": memory_queries,
         "action_proposals": action_proposals,
         "consents": child_memory_consents,
         "provider_budget_read_sources": provider_budget_sources,
         "reachy_access_read_sources": reachy_access_sources,
+        "offline_read_sources": offline_read_sources,
     }
     assert len(locator_calls) == 1
     assert locator_calls[0]["consents"] is child_memory_consents
 
 
 @pytest.mark.asyncio
 async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     module = _composition_module()
@@ -282,26 +310,28 @@ async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
     keys = _keys()
     clock = _Clock()
     passkey_calls: list[OwnerRequestContext] = []
     service = _service_with_passkey_spy(passkey_calls)
     auth = _auth(service)
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
     consents = _consents()
     provider_budget_sources = _provider_budget_sources()
     reachy_access_sources = _reachy_access_sources()
+    offline_read_sources = _matching_offline_sources(reachy_access_sources)
     metadata_captured: dict[str, object] = {}
     backup_captured: dict[str, object] = {}
     memory_captured: dict[str, object] = {}
     consent_captured: dict[str, object] = {}
     provider_budget_captured: dict[str, object] = {}
     reachy_access_captured: dict[str, object] = {}
+    offline_captured: dict[str, object] = {}
     backup_result = object()
 
     class _Metadata:
         def __init__(self, **dependencies: object) -> None:
             metadata_captured.update(dependencies)
 
         async def profile(self, context: OwnerRequestContext, profile_id: UUID) -> object:
             return (context, profile_id)
 
         async def profiles(self, context: OwnerRequestContext, filters: object) -> object:
@@ -352,37 +382,46 @@ async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
     class _ReachyAccess:
         def __init__(self, **dependencies: object) -> None:
             reachy_access_captured.update(dependencies)
 
         async def reachy(self, context: OwnerRequestContext) -> object:
             return ("reachy", context)
 
         async def access(self, context: OwnerRequestContext) -> object:
             return ("access", context)
 
+    class _Offline:
+        def __init__(self, **dependencies: object) -> None:
+            offline_captured.update(dependencies)
+
+        async def offline(self, context: OwnerRequestContext) -> object:
+            return ("offline", context)
+
     monkeypatch.setattr(module, "OwnerReachyAccessReader", _ReachyAccess, raising=False)
+    monkeypatch.setattr(module, "OwnerOfflineReader", _Offline, raising=False)
     monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
     monkeypatch.setattr(module, "SqlOwnerBackupReader", _Backups, raising=False)
     monkeypatch.setattr(module, "SqlOwnerMemoryReader", _Memories, raising=False)
     monkeypatch.setattr(module, "SqlOwnerConsentReader", _Consents, raising=False)
     monkeypatch.setattr(module, "SqlOwnerProviderBudgetReader", _ProviderBudget, raising=False)
     reads = module.build_owner_read_ports(
         household_id=household_id,
         async_uow_factory=factory,
         clock=clock,
         keys=keys,
         auth=auth,
         memory_queries=memory_queries,
         action_proposals=action_proposals,
         consents=consents,
         provider_budget_read_sources=provider_budget_sources,
         reachy_access_read_sources=reachy_access_sources,
+        offline_read_sources=offline_read_sources,
     )
 
     assert type(reads) is OwnerReadPorts
     expected_dependencies = {
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "keys": keys,
         "authority": service,
     }
@@ -408,48 +447,55 @@ async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
         "sources": provider_budget_sources,
     }
     assert reads.memory_reader.__self__ is reads.memory_list_reader.__self__
     assert reachy_access_captured == {
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "authority": service,
         "sources": reachy_access_sources,
     }
+    assert offline_captured == {
+        "household_id": household_id,
+        "async_uow_factory": factory,
+        "clock": clock,
+        "authority": service,
+        "sources": offline_read_sources,
+    }
     assert reads.bound_boundary is reachy_access_sources.boundary
     context = OwnerRequestContext(principal=_principal(household_id))
     await reads.passkeys(context)
     assert passkey_calls == [context]
     filters = BackupFilter()
     assert await reads.backups(context, filters) == (context, filters, backup_result)
     profile_id = uuid4()
     assert await reads.consents(context, profile_id) == (context, profile_id)
     assert await reads.providers(context) == ("providers", context)
     assert await reads.budget(context) == ("budget", context)
     assert await reads.reachy(context) == ("reachy", context)
     assert await reads.access(context) == ("access", context)
+    assert await reads.offline(context) == ("offline", context)
 
     wrong_context = OwnerRequestContext(principal=_principal(uuid4()))
     with pytest.raises(PermissionError, match="owner_read_household_mismatch"):
         await reads.passkeys(wrong_context)
     assert passkey_calls == [context]
 
     unsupported_calls = (
         (reads.overview_reader, (context,)),
-        (reads.offline_capability_reader, (context,)),
         (reads.privacy_reader, (context,)),
         (reads.approval_list_reader, (context, object())),
         (reads.owner_search_reader, (context, object())),
         (reads.search_status_reader, (context,)),
         (reads.audit_list_reader, (context, object())),
     )
-    assert len(unsupported_calls) == 7
+    assert len(unsupported_calls) == 6
     for reader, arguments in unsupported_calls:
         with pytest.raises(PermissionError, match="^owner_read_source_unavailable$"):
             await reader(*arguments)
 
 
 @pytest.mark.parametrize(
     "replacement",
     [
         OwnerAuthPorts(login=None, loopback_proofs=None, sessions=None),
         OwnerAuthPorts(
@@ -470,32 +516,34 @@ def test_owner_read_builder_rejects_incomplete_authority_before_source(
 
     class _Metadata:
         def __init__(self, **dependencies: object) -> None:
             source_calls.append(dependencies)
 
     monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
     consents = _consents()
     provider_budget_sources = _provider_budget_sources()
+    reachy_access_sources = _reachy_access_sources()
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
             provider_budget_read_sources=provider_budget_sources,
-            reachy_access_read_sources=_reachy_access_sources(),
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=_matching_offline_sources(reachy_access_sources),
         )
     assert source_calls == []
 
 
 def test_owner_read_builder_rejects_split_authority_before_source(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     module = _composition_module()
     service = _service_with_passkey_spy([])
     other = _service_with_passkey_spy([])
@@ -503,116 +551,180 @@ def test_owner_read_builder_rejects_split_authority_before_source(
 
     class _Metadata:
         def __init__(self, **dependencies: object) -> None:
             source_calls.append(dependencies)
 
     monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
     consents = _consents()
     provider_budget_sources = _provider_budget_sources()
+    reachy_access_sources = _reachy_access_sources()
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
             provider_budget_read_sources=provider_budget_sources,
-            reachy_access_read_sources=_reachy_access_sources(),
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=_matching_offline_sources(reachy_access_sources),
         )
     assert source_calls == []
 
 
 def test_owner_read_builder_requires_exact_runtime_dependencies() -> None:
     module = _composition_module()
     parameters = inspect.signature(module.build_owner_read_ports).parameters
     for name in (
         "memory_queries",
         "action_proposals",
         "consents",
         "provider_budget_read_sources",
         "reachy_access_read_sources",
+        "offline_read_sources",
     ):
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
     provider_budget_sources = _provider_budget_sources()
+    reachy_access_sources = _reachy_access_sources()
+    offline_read_sources = _matching_offline_sources(reachy_access_sources)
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
             provider_budget_read_sources=provider_budget_sources,
-            reachy_access_read_sources=_reachy_access_sources(),
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=offline_read_sources,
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
             provider_budget_read_sources=provider_budget_sources,
-            reachy_access_read_sources=_reachy_access_sources(),
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=offline_read_sources,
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
             provider_budget_read_sources=provider_budget_sources,
-            reachy_access_read_sources=_reachy_access_sources(),
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=offline_read_sources,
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
             consents=consents,
             provider_budget_read_sources=cast(Any, object()),
-            reachy_access_read_sources=_reachy_access_sources(),
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=offline_read_sources,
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
+            provider_budget_read_sources=provider_budget_sources,
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=cast(Any, object()),
         )
+
+
+@pytest.mark.parametrize("mismatch", ["boundary", "privacy"])
+def test_owner_read_builder_rejects_split_read_sources_before_construction(
+    mismatch: str,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    module = _composition_module()
+    source_calls: list[object] = []
+
+    class _Metadata:
+        def __init__(self, **dependencies: object) -> None:
+            source_calls.append(dependencies)
+
+    monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
+    reachy_access_sources = _reachy_access_sources()
+    other = _reachy_access_sources()
+    offline_read_sources = _offline_sources(
+        boundary=(other.boundary if mismatch == "boundary" else reachy_access_sources.boundary),
+        privacy_authority=(
+            other.privacy_authority
+            if mismatch == "privacy"
+            else reachy_access_sources.privacy_authority
+        ),
+    )
+    service = _service_with_passkey_spy([])
+    with pytest.raises(TypeError, match="owner read source composition mismatch"):
+        module.build_owner_read_ports(
+            household_id=uuid4(),
+            async_uow_factory=object.__new__(AsyncUnitOfWorkFactory),
+            clock=_Clock(),
+            keys=_keys(),
+            auth=_auth(service),
+            memory_queries=object.__new__(LocalMemoryQueryService),
+            action_proposals=object.__new__(ActionProposalService),
+            consents=_consents(),
+            provider_budget_read_sources=_provider_budget_sources(),
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=offline_read_sources,
+        )
+    assert source_calls == []

## tests/unit/api/test_owner_profile_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/unit/api/test_owner_profile_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_profile_composition.py
index 46e4190..e924904 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/unit/api/test_owner_profile_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_profile_composition.py
@@ -18,39 +18,49 @@ def test_owner_profile_composition_requires_provider_budget_sources_keyword() ->
 
 
 def test_owner_profile_composition_requires_reachy_access_sources_keyword() -> None:
     parameter = inspect.signature(build_owner_profile_mutation_runtime).parameters[
         "reachy_access_read_sources"
     ]
     assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
     assert parameter.default is inspect.Parameter.empty
 
 
+def test_owner_profile_composition_requires_offline_sources_keyword() -> None:
+    parameter = inspect.signature(build_owner_profile_mutation_runtime).parameters[
+        "offline_read_sources"
+    ]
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
             provider_budget_read_sources=SimpleNamespace(),
             reachy_access_read_sources=SimpleNamespace(),
+            offline_read_sources=SimpleNamespace(),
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
             provider_budget_read_sources=SimpleNamespace(),
             reachy_access_read_sources=SimpleNamespace(),
+            offline_read_sources=SimpleNamespace(),
         )

## tests/integration/api/test_guest_bootstrap.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/api/test_guest_bootstrap.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_guest_bootstrap.py
index 582546b..aa583a2 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/api/test_guest_bootstrap.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_guest_bootstrap.py
@@ -1,31 +1,33 @@
 from __future__ import annotations
 
 from dataclasses import dataclass, replace
 from datetime import UTC, datetime
 from pathlib import Path
-from typing import cast
+from types import SimpleNamespace
+from typing import Any, cast
 from uuid import UUID, uuid4
 
 import httpx
 import pytest
 import tuntun_core.bootstrap.container as container_module
 from fastapi.routing import APIRoute
 from tuntun_contracts.budget import BudgetReconciliationRequest
 from tuntun_contracts.identity import IdentityDecision, IdentityStatus, PersonaProjection
 from tuntun_contracts.ports import TurnInput, TurnOutput
 from tuntun_contracts.reachy import SafetyReceipt
 from tuntun_contracts.search import CitationInspection
 from tuntun_core.api.app import create_app
 from tuntun_core.api.dependencies import SimulatedGuestAppDependencies
 from tuntun_core.bootstrap.container import ControlledSearchProductionRuntime, ProductionContainer
 from tuntun_core.config.paths import ApplicationPaths
+from tuntun_core.offline.local_asr import LocalAsrRecognizer
 from tuntun_core.services.personalized_turn_context import ProviderTurnContext, TranscribedTurn
 from tuntun_core.services.providers.attempts import TransientProviderError
 from tuntun_core.services.providers.search_capability_probe import SearchAdapterRegistry
 from tuntun_core.services.resilience import build_production_resilience_runtime
 from tuntun_core.services.search.active_tasks import SearchFirstPassTaskCanceller
 from tuntun_core.services.search.provider_execution import SearchProviderExecutionAuthority
 from tuntun_core.services.search.route_authorization import (
     SearchActiveTaskRegistry,
     SearchRouteTurnLifecycle,
 )
@@ -511,20 +513,28 @@ class _Lifecycle:
         self.startup_recovery = startup_recovery
         self.ready = True
         self.calls = 0
 
     def require_ready(self) -> None:
         self.calls += 1
         if not self.ready:
             raise RuntimeError("private lifecycle detail")
 
 
+class _OwnedLifecycle(_Lifecycle):
+    async def start(self) -> None:
+        return None
+
+    async def stop(self) -> None:
+        return None
+
+
 class _ControlledSearch:
     async def decide(self, turn_id: UUID, context: ProviderTurnContext) -> object:
         del turn_id, context
         raise AssertionError("not exercised in production citation-route wiring test")
 
     async def answer(self, turn_id: UUID, plan: object) -> object:
         del turn_id, plan
         raise AssertionError("not exercised in production citation-route wiring test")
 
     async def close_turn(self, turn_id: UUID, reason: str) -> None:
@@ -1168,20 +1178,153 @@ async def test_production_container_installs_single_guest_app_with_existing_root
             completed_audio=_CompletedAudio(),
             household_id=uuid4(),
             device_id=uuid4(),
             loopback_host="127.0.0.1",
             identity=_Identity(uuid4()),
             profiles=_Profiles(),
             provider_egress=_provider_egress(),
         )
 
 
+@pytest.mark.asyncio
+@pytest.mark.parametrize("workflow_name", ("linear", "langgraph"))
+@pytest.mark.parametrize("start_before_install", (False, True))
+async def test_guest_install_binds_exact_selected_offline_recognizer_after_commit(
+    monkeypatch: pytest.MonkeyPatch,
+    workflow_name: str,
+    start_before_install: bool,
+) -> None:
+    monkeypatch.setattr(LocalAsrRecognizer, "inspect_readiness", lambda self: False)
+    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
+    coordinator = TurnCoordinator(budget=_Budget(), reachy=_Reachy(), clock=clock)
+    session_manager = RealSessionManager(coordinator)
+    process_lease = object()
+    startup = _Startup(process_lease)
+    reconciler = object()
+    budget_lifecycle = _OwnedLifecycle(reconciler, startup)
+    container = ProductionContainer(
+        core=_Core(clock),  # type: ignore[arg-type]
+        core_process_lease=process_lease,  # type: ignore[arg-type]
+        budget_reconciler=reconciler,  # type: ignore[arg-type]
+        startup_turn_recovery=startup,  # type: ignore[arg-type]
+        budget_lifecycle=budget_lifecycle,  # type: ignore[arg-type]
+        turn_coordinator=coordinator,
+        session_manager=session_manager,
+    )
+    recognizer = object.__new__(LocalAsrRecognizer)
+    if start_before_install:
+        await container.start()
+    try:
+        installed = container.install_simulated_guest_app(
+            ports=_Ports(),
+            completed_audio=_CompletedAudio(),
+            household_id=uuid4(),
+            device_id=uuid4(),
+            loopback_host="127.0.0.1",
+            identity=_Identity(uuid4()),
+            profiles=_Profiles(),
+            provider_egress=_provider_egress(),
+            offline_recognizer=recognizer,
+            offline_actions=cast(Any, object()),
+            workflow_name=workflow_name,  # type: ignore[arg-type]
+        )
+        selected_engine = (
+            installed.composition.linear_engine
+            if workflow_name == "linear"
+            else installed.composition.langgraph_engine
+        )
+        assert selected_engine is not None
+        assert selected_engine._offline_recognizer is recognizer  # noqa: SLF001
+        assert installed.composition.workflow._engine is selected_engine  # noqa: SLF001
+        assert container.offline_asr_lifecycle._recognizer is recognizer  # noqa: SLF001
+        assert container.offline_asr_lifecycle not in container.readiness_dependencies
+    finally:
+        if start_before_install:
+            await container.stop()
+
+
+@pytest.mark.asyncio
+async def test_failed_guest_composition_does_not_publish_offline_binding(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
+    coordinator = TurnCoordinator(budget=_Budget(), reachy=_Reachy(), clock=clock)
+    session_manager = RealSessionManager(coordinator)
+    process_lease = object()
+    startup = _Startup(process_lease)
+    reconciler = object()
+    container = ProductionContainer(
+        core=_Core(clock),  # type: ignore[arg-type]
+        core_process_lease=process_lease,  # type: ignore[arg-type]
+        budget_reconciler=reconciler,  # type: ignore[arg-type]
+        startup_turn_recovery=startup,  # type: ignore[arg-type]
+        budget_lifecycle=_OwnedLifecycle(reconciler, startup),  # type: ignore[arg-type]
+        turn_coordinator=coordinator,
+        session_manager=session_manager,
+    )
+    monkeypatch.setattr(
+        container_module,
+        "create_app",
+        lambda dependencies: SimpleNamespace(router=SimpleNamespace(routes=[])),
+    )
+    recognizer = object.__new__(LocalAsrRecognizer)
+    with pytest.raises(RuntimeError, match="simulated_guest_route_inventory_mismatch"):
+        container.install_simulated_guest_app(
+            ports=_Ports(),
+            completed_audio=_CompletedAudio(),
+            household_id=uuid4(),
+            device_id=uuid4(),
+            loopback_host="127.0.0.1",
+            identity=_Identity(uuid4()),
+            profiles=_Profiles(),
+            provider_egress=_provider_egress(),
+            offline_recognizer=recognizer,
+            offline_actions=cast(Any, object()),
+        )
+    assert container.simulated_guest_app is None
+    assert container.offline_asr_lifecycle._recognizer is None  # noqa: SLF001
+
+
+@pytest.mark.asyncio
+async def test_stopped_container_rejects_guest_binding_before_publication() -> None:
+    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
+    coordinator = TurnCoordinator(budget=_Budget(), reachy=_Reachy(), clock=clock)
+    session_manager = RealSessionManager(coordinator)
+    process_lease = object()
+    startup = _Startup(process_lease)
+    reconciler = object()
+    container = ProductionContainer(
+        core=_Core(clock),  # type: ignore[arg-type]
+        core_process_lease=process_lease,  # type: ignore[arg-type]
+        budget_reconciler=reconciler,  # type: ignore[arg-type]
+        startup_turn_recovery=startup,  # type: ignore[arg-type]
+        budget_lifecycle=_OwnedLifecycle(reconciler, startup),  # type: ignore[arg-type]
+        turn_coordinator=coordinator,
+        session_manager=session_manager,
+    )
+    await container.stop()
+    with pytest.raises(RuntimeError, match="offline_asr_status_stopped"):
+        container.install_simulated_guest_app(
+            ports=_Ports(),
+            completed_audio=_CompletedAudio(),
+            household_id=uuid4(),
+            device_id=uuid4(),
+            loopback_host="127.0.0.1",
+            identity=_Identity(uuid4()),
+            profiles=_Profiles(),
+            provider_egress=_provider_egress(),
+            offline_recognizer=object.__new__(LocalAsrRecognizer),
+            offline_actions=cast(Any, object()),
+        )
+    assert container.simulated_guest_app is None
+
+
 @pytest.mark.asyncio
 async def test_production_container_composes_controlled_search_runtime_and_installs_routes(
     monkeypatch: pytest.MonkeyPatch,
     tmp_path: Path,
 ) -> None:
     reachy = _Reachy()
     clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
     coordinator = TurnCoordinator(
         budget=_Budget(),
         reachy=reachy,

## tests/integration/identity/test_production_container_wiring.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/identity/test_production_container_wiring.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/identity/test_production_container_wiring.py
index 4765cd7..9c5203e 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/identity/test_production_container_wiring.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/identity/test_production_container_wiring.py
@@ -1,17 +1,18 @@
 # mypy: disable-error-code="no-untyped-def"
 from __future__ import annotations
 
 import asyncio
 import importlib
 import inspect
 import shutil
+import threading
 from datetime import UTC, datetime, timedelta
 from pathlib import Path
 from types import SimpleNamespace
 from typing import cast
 from uuid import UUID, uuid4
 
 import pytest
 import sqlalchemy as sa
 import tuntun_core.bootstrap.container as container_module
 from alembic import command
@@ -43,20 +44,21 @@ from tuntun_core.bootstrap.timers import (
     TimerRuntimeSupervisor,
 )
 from tuntun_core.config.paths import ApplicationPaths
 from tuntun_core.domain.profile import RequestEnrollment
 from tuntun_core.offline.actions import (
     OfflineActionRouter,
     OfflineTurnRequestContextFactory,
     SqlLiveConsentChallengeSource,
 )
 from tuntun_core.offline.local_asr import LocalAsrRecognizer
+from tuntun_core.offline.readiness import OfflineAsrStatusLifecycle
 from tuntun_core.services.actions.evidence import ActionSourceEvidenceService
 from tuntun_core.services.actions.provider_registry import ActionProviderRegistry
 from tuntun_core.services.actions.providers.memory import MemoryLocalActionProvider
 from tuntun_core.services.actions.providers.timer import TimerLocalActionProvider
 from tuntun_core.services.auth.local import ActionAuthoritySubjectRevocationHandler
 from tuntun_core.services.auth.local_presence import LocalPresenceService
 from tuntun_core.services.budget.catalog import FxRecord, PriceCatalog, PriceRecord
 from tuntun_core.services.budget.evidence import BudgetEvidenceService
 from tuntun_core.services.data_lifecycle.backup import BackupExternalActionProvider, BackupService
 from tuntun_core.services.data_lifecycle.export import (
@@ -1410,20 +1412,22 @@ async def test_default_simulated_guest_app_installs_concrete_offline_stack(
                 binder=object(),  # type: ignore[arg-type]
                 clock=clock,
             ),
             offline_confirmation_prompt_player=_OfflinePromptPlayer(),
             offline_confirmation_responses=_OfflineResponseListener(),
         )
 
         engine = installed.composition.linear_engine
         assert engine is not None
         assert type(engine._offline_recognizer) is LocalAsrRecognizer
+        assert production.offline_asr_lifecycle._recognizer is engine._offline_recognizer
+        assert installed.composition.workflow._engine is engine
         assert type(engine._offline_actions) is OfflineActionRouter
         context_factory = installed.composition.workflow._turn_context_factory
         assert type(context_factory) is OfflineTurnRequestContextFactory
         assert type(context_factory._consent_challenges) is SqlLiveConsentChallengeSource
     finally:
         production.core_process_lease.release_after_shutdown()
         await async_uow_factory.aclose()
 
 
 @pytest.mark.asyncio
@@ -1705,21 +1709,24 @@ async def test_production_build_fails_closed_before_registration_when_timer_prom
                 clock=clock,
                 price_catalog=_price_catalog(),
                 budget_evidence=_budget_evidence(clock),
                 provider_defaults_path=_provider_defaults_path(tmp_path),
             )
     finally:
         await async_uow_factory.aclose()
 
 
 @pytest.mark.asyncio
-async def test_production_container_starts_foundation_before_timer_and_stops_in_reverse() -> None:
+async def test_production_container_starts_foundation_before_timer_and_stops_in_reverse(
+    monkeypatch: pytest.MonkeyPatch,
+    clock,
+) -> None:
     events: list[str] = []
     lease = object()
     reconciler = object()
 
     class _StartupRecovery:
         def __init__(self, process_lease) -> None:
             self.process_lease = process_lease
 
     startup_turn_recovery = _StartupRecovery(lease)
 
@@ -1757,22 +1764,31 @@ async def test_production_container_starts_foundation_before_timer_and_stops_in_
 
         async def stop(self) -> None:
             events.append("timer.stop")
 
         def require_ready(self) -> None:
             events.append("timer.ready")
 
     budget_lifecycle = _BudgetLifecycle(reconciler, startup_turn_recovery)
     identity_lifecycle = _IdentityLifecycle()
     timer_lifecycle = _TimerLifecycle()
+
+    async def offline_start(self) -> None:
+        events.append("offline.start")
+
+    async def offline_stop(self) -> None:
+        events.append("offline.stop")
+
+    monkeypatch.setattr(OfflineAsrStatusLifecycle, "start", offline_start)
+    monkeypatch.setattr(OfflineAsrStatusLifecycle, "stop", offline_stop)
     production = ProductionContainer(
-        core=object(),
+        core=SimpleNamespace(clock=clock),
         turn_coordinator=None,
         session_manager=None,
         core_process_lease=lease,
         budget_reconciler=reconciler,
         startup_turn_recovery=startup_turn_recovery,
         budget_lifecycle=budget_lifecycle,
         task1_identity=identity_lifecycle.identity,
         identity_lifecycle=identity_lifecycle,
         timer_runtime=timer_lifecycle.runtime,
         timer_lifecycle=timer_lifecycle,
@@ -1784,28 +1800,219 @@ async def test_production_container_starts_foundation_before_timer_and_stops_in_
         timer_lifecycle,
     )
 
     await production.start()
     await production.stop()
 
     assert events == [
         "identity.start",
         "budget.start",
         "timer.start",
+        "offline.start",
+        "offline.stop",
         "timer.stop",
         "budget.stop",
         "identity.stop:True",
     ]
 
 
 @pytest.mark.asyncio
-async def test_production_container_orders_privacy_after_foundation_and_before_timer() -> None:
+async def test_production_container_cleans_up_when_offline_asr_start_fails(
+    monkeypatch: pytest.MonkeyPatch,
+    clock,
+) -> None:
+    events: list[str] = []
+    lease = object()
+    reconciler = object()
+
+    class _StartupRecovery:
+        def __init__(self, process_lease) -> None:
+            self.process_lease = process_lease
+
+    startup_turn_recovery = _StartupRecovery(lease)
+
+    class _BudgetLifecycle:
+        def __init__(self, reconciler_, startup_turn_recovery_) -> None:
+            self.reconciler = reconciler_
+            self.startup_recovery = startup_turn_recovery_
+
+        async def start(self) -> None:
+            events.append("budget.start")
+
+        async def stop(self) -> None:
+            events.append("budget.stop")
+
+        def require_ready(self) -> None:
+            events.append("budget.ready")
+
+    async def offline_start(self) -> None:
+        events.append("offline.start")
+        raise RuntimeError("offline_start_failed")
+
+    async def offline_stop(self) -> None:
+        events.append("offline.stop")
+
+    monkeypatch.setattr(OfflineAsrStatusLifecycle, "start", offline_start)
+    monkeypatch.setattr(OfflineAsrStatusLifecycle, "stop", offline_stop)
+    budget_lifecycle = _BudgetLifecycle(reconciler, startup_turn_recovery)
+    production = ProductionContainer(
+        core=SimpleNamespace(clock=clock),
+        turn_coordinator=None,
+        session_manager=None,
+        core_process_lease=lease,
+        budget_reconciler=reconciler,
+        startup_turn_recovery=startup_turn_recovery,
+        budget_lifecycle=budget_lifecycle,
+    )
+
+    with pytest.raises(RuntimeError, match="offline_start_failed"):
+        await production.start()
+
+    assert events == [
+        "budget.start",
+        "offline.start",
+        "offline.stop",
+        "budget.stop",
+    ]
+
+
+@pytest.mark.asyncio
+async def test_concurrent_container_stops_drain_offline_probe_before_foundation(
+    monkeypatch: pytest.MonkeyPatch,
+    clock,
+) -> None:
+    entered = threading.Event()
+    release = threading.Event()
+    returned = threading.Event()
+    lease = object()
+    reconciler = object()
+
+    class _StartupRecovery:
+        def __init__(self, process_lease) -> None:
+            self.process_lease = process_lease
+
+    startup_turn_recovery = _StartupRecovery(lease)
+
+    class _BudgetLifecycle:
+        def __init__(self, reconciler_, startup_turn_recovery_) -> None:
+            self.reconciler = reconciler_
+            self.startup_recovery = startup_turn_recovery_
+            self.stop_calls = 0
+
+        async def start(self) -> None:
+            return None
+
+        async def stop(self) -> None:
+            assert returned.is_set(), "foundation stopped before offline probe drained"
+            self.stop_calls += 1
+
+        def require_ready(self) -> None:
+            return None
+
+    def inspect_readiness(self) -> bool:
+        entered.set()
+        assert release.wait(1.0), "synthetic offline probe was not released"
+        returned.set()
+        return True
+
+    monkeypatch.setattr(LocalAsrRecognizer, "inspect_readiness", inspect_readiness)
+    budget_lifecycle = _BudgetLifecycle(reconciler, startup_turn_recovery)
+    production = ProductionContainer(
+        core=SimpleNamespace(clock=clock),
+        turn_coordinator=None,
+        session_manager=None,
+        core_process_lease=lease,
+        budget_reconciler=reconciler,
+        startup_turn_recovery=startup_turn_recovery,
+        budget_lifecycle=budget_lifecycle,
+    )
+    production.offline_asr_lifecycle.bind(object.__new__(LocalAsrRecognizer))
+    await production.start()
+    async with asyncio.timeout(1.0):
+        while not entered.is_set():
+            await asyncio.sleep(0)
+
+    first_stop = asyncio.create_task(production.stop())
+    second_stop = asyncio.create_task(production.stop())
+    await asyncio.sleep(0)
+    assert not first_stop.done()
+    assert not second_stop.done()
+    assert budget_lifecycle.stop_calls == 0
+    release.set()
+    await asyncio.wait_for(asyncio.gather(first_stop, second_stop), timeout=1.0)
+    assert returned.is_set()
+    assert budget_lifecycle.stop_calls == 2
+    with pytest.raises(RuntimeError, match="offline_asr_status_stopped"):
+        production.offline_asr_lifecycle.bind(None)
+
+
+@pytest.mark.asyncio
+async def test_container_stop_preserves_offline_cancellation_over_later_timer_failure(
+    monkeypatch: pytest.MonkeyPatch,
+    clock,
+) -> None:
+    lease = object()
+    reconciler = object()
+
+    class _StartupRecovery:
+        def __init__(self, process_lease) -> None:
+            self.process_lease = process_lease
+
+    startup_turn_recovery = _StartupRecovery(lease)
+
+    class _BudgetLifecycle:
+        def __init__(self, reconciler_, startup_turn_recovery_) -> None:
+            self.reconciler = reconciler_
+            self.startup_recovery = startup_turn_recovery_
+
+        async def stop(self) -> None:
+            return None
+
+        def require_ready(self) -> None:
+            return None
+
+    class _TimerLifecycle:
+        runtime = object()
+
+        async def stop(self) -> None:
+            raise RuntimeError("timer_stop_failed")
+
+        def require_ready(self) -> None:
+            return None
+
+    async def offline_stop(self) -> None:
+        raise asyncio.CancelledError
+
+    monkeypatch.setattr(OfflineAsrStatusLifecycle, "stop", offline_stop)
+    budget_lifecycle = _BudgetLifecycle(reconciler, startup_turn_recovery)
+    timer_lifecycle = _TimerLifecycle()
+    production = ProductionContainer(
+        core=SimpleNamespace(clock=clock),
+        turn_coordinator=None,
+        session_manager=None,
+        core_process_lease=lease,
+        budget_reconciler=reconciler,
+        startup_turn_recovery=startup_turn_recovery,
+        budget_lifecycle=budget_lifecycle,
+        timer_runtime=timer_lifecycle.runtime,
+        timer_lifecycle=timer_lifecycle,
+    )
+
+    with pytest.raises(asyncio.CancelledError):
+        await production.stop()
+
+
+@pytest.mark.asyncio
+async def test_production_container_orders_privacy_after_foundation_and_before_timer(
+    monkeypatch: pytest.MonkeyPatch,
+    clock,
+) -> None:
     events: list[str] = []
     lease = object()
     reconciler = object()
 
     class _StartupRecovery:
         def __init__(self, process_lease) -> None:
             self.process_lease = process_lease
 
     startup_turn_recovery = _StartupRecovery(lease)
 
@@ -1863,22 +2070,31 @@ async def test_production_container_orders_privacy_after_foundation_and_before_t
     timer_lifecycle = _TimerLifecycle()
     privacy_runtime = PrivacyPostResponseProductionRuntime(
         authority=object(),
         finish_registry=object(),
         job_repository=object(),
         component_reconciler=object(),
         worker=object(),
         supervisor=object(),
         lifecycle=privacy_lifecycle,
     )
+
+    async def offline_start(self) -> None:
+        events.append("offline.start")
+
+    async def offline_stop(self) -> None:
+        events.append("offline.stop")
+
+    monkeypatch.setattr(OfflineAsrStatusLifecycle, "start", offline_start)
+    monkeypatch.setattr(OfflineAsrStatusLifecycle, "stop", offline_stop)
     production = ProductionContainer(
-        core=object(),
+        core=SimpleNamespace(clock=clock),
         turn_coordinator=None,
         session_manager=None,
         core_process_lease=lease,
         budget_reconciler=reconciler,
         startup_turn_recovery=startup_turn_recovery,
         budget_lifecycle=budget_lifecycle,
         task1_identity=identity_lifecycle.identity,
         identity_lifecycle=identity_lifecycle,
         privacy_post_response=privacy_runtime,
         timer_runtime=timer_lifecycle.runtime,
@@ -1893,29 +2109,31 @@ async def test_production_container_orders_privacy_after_foundation_and_before_t
     )
 
     await production.start()
     await production.stop()
 
     assert events == [
         "identity.start",
         "budget.start",
         "privacy.start",
         "timer.start",
+        "offline.start",
+        "offline.stop",
         "timer.stop",
         "privacy.stop",
         "budget.stop",
         "identity.stop:True",
     ]
 
 
 @pytest.mark.asyncio
-async def test_production_container_cleans_up_privacy_if_timer_start_fails() -> None:
+async def test_production_container_cleans_up_privacy_if_timer_start_fails(clock) -> None:
     events: list[str] = []
     lease = object()
     reconciler = object()
 
     class _StartupRecovery:
         def __init__(self, process_lease) -> None:
             self.process_lease = process_lease
 
     startup_turn_recovery = _StartupRecovery(lease)
 
@@ -1975,21 +2193,21 @@ async def test_production_container_cleans_up_privacy_if_timer_start_fails() ->
     privacy_runtime = PrivacyPostResponseProductionRuntime(
         authority=object(),
         finish_registry=object(),
         job_repository=object(),
         component_reconciler=object(),
         worker=object(),
         supervisor=object(),
         lifecycle=privacy_lifecycle,
     )
     production = ProductionContainer(
-        core=object(),
+        core=SimpleNamespace(clock=clock),
         turn_coordinator=None,
         session_manager=None,
         core_process_lease=lease,
         budget_reconciler=reconciler,
         startup_turn_recovery=startup_turn_recovery,
         budget_lifecycle=budget_lifecycle,
         task1_identity=identity_lifecycle.identity,
         identity_lifecycle=identity_lifecycle,
         privacy_post_response=privacy_runtime,
         timer_runtime=timer_lifecycle.runtime,
@@ -2004,21 +2222,21 @@ async def test_production_container_cleans_up_privacy_if_timer_start_fails() ->
         "budget.start",
         "privacy.start",
         "timer.start",
         "privacy.stop",
         "budget.stop",
         "identity.stop:False",
     ]
 
 
 @pytest.mark.asyncio
-async def test_production_container_cleans_up_foundation_if_timer_start_fails() -> None:
+async def test_production_container_cleans_up_foundation_if_timer_start_fails(clock) -> None:
     events: list[str] = []
     lease = object()
     reconciler = object()
 
     class _StartupRecovery:
         def __init__(self, process_lease) -> None:
             self.process_lease = process_lease
 
     startup_turn_recovery = _StartupRecovery(lease)
 
@@ -2058,21 +2276,21 @@ async def test_production_container_cleans_up_foundation_if_timer_start_fails()
         async def stop(self) -> None:
             events.append("timer.stop")
 
         def require_ready(self) -> None:
             events.append("timer.ready")
 
     budget_lifecycle = _BudgetLifecycle(reconciler, startup_turn_recovery)
     identity_lifecycle = _IdentityLifecycle()
     timer_lifecycle = _TimerLifecycle()
     production = ProductionContainer(
-        core=object(),
+        core=SimpleNamespace(clock=clock),
         turn_coordinator=None,
         session_manager=None,
         core_process_lease=lease,
         budget_reconciler=reconciler,
         startup_turn_recovery=startup_turn_recovery,
         budget_lifecycle=budget_lifecycle,
         task1_identity=identity_lifecycle.identity,
         identity_lifecycle=identity_lifecycle,
         timer_runtime=timer_lifecycle.runtime,
         timer_lifecycle=timer_lifecycle,

## tests/integration/storage/test_owner_memory_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/storage/test_owner_memory_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_mutations.py
index fee9ce2..ea6e8d5 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/storage/test_owner_memory_mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_mutations.py
@@ -58,20 +58,21 @@ from tuntun_core.services.storage_time import utc_storage
 from tests.identity_support import task1_test_identity_keys
 from tests.integration.data_lifecycle.test_export_delete import (
     _CompletingManagedBackupCatalog,
     _insert_lifecycle_subject,
     _profile_export_verifier,
     _profile_export_writer,
 )
 from tests.integration.storage import test_child_trial_consent as consent_support
 from tests.integration.storage import test_production_owner_passkeys as passkeys
 from tests.integration.storage.test_owner_profile_mutations import Clock
+from tests.unit.api.test_owner_offline_sources import sources as _offline_sources
 from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources
 
 
 @dataclass
 class OwnerMemoryHarness:
     database: Any
     private_key: Any
     context: Any
     child_id: Any
     keys: Any
@@ -165,32 +166,37 @@ async def _owner_memory_runtime(database, profile_class="k2"):
             keys,
             receipts=actions.action_receipts,
             action_results=actions.action_results,
             memory_queries=actions.memory_queries,
             subject_revocations=identity.subject_revocation_cascade,
             backups=_CompletingManagedBackupCatalog(),
             profile_export_verifier=_profile_export_verifier(),
             profile_export_writer=_profile_export_writer(database.path.parent),
         )
         install_lifecycle_external_action_provider(actions.action_provider_registry, lifecycle)
+        reachy_access_sources = _reachy_access_sources()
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
             provider_budget_read_sources=_provider_budget_sources(),
-            reachy_access_read_sources=_reachy_access_sources(),
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=_offline_sources(
+                boundary=reachy_access_sources.boundary,
+                privacy_authority=reachy_access_sources.privacy_authority,
+            ),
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

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/storage/test_owner_profile_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_mutations.py
index a26efd6..fc87612 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/storage/test_owner_profile_mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_mutations.py
@@ -43,20 +43,21 @@ from tuntun_core.services.providers.review import RuntimeProviderIdentity
 from tests.integration.api import test_owner_app_composition as api_support
 from tests.integration.data_lifecycle.test_export_delete import (
     _CompletingManagedBackupCatalog,
     _insert_lifecycle_subject,
     _profile_export_verifier,
     _profile_export_writer,
     _task1_test_keys,
 )
 from tests.integration.storage import test_production_owner_passkeys as passkeys
 from tests.security.test_loopback_dpop import _proof
+from tests.unit.api.test_owner_offline_sources import sources as _offline_sources
 from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources
 
 _HTTP_ORIGIN = "http://127.0.0.1:8787"
 _HTTP_RP_ID = "127.0.0.1"
 
 
 class Clock(passkeys._Clock):
     def monotonic(self) -> float:
         return self.now().timestamp()
 
@@ -150,34 +151,39 @@ async def test_owner_profile_lifecycle_uses_real_admin_session_without_conversat
             keys,
             receipts=actions.action_receipts,
             action_results=actions.action_results,
             memory_queries=actions.memory_queries,
             subject_revocations=identity.subject_revocation_cascade,
             backups=_PendingOnceBackups() if pending_backup else _CompletingManagedBackupCatalog(),
             profile_export_verifier=_profile_export_verifier(),
             profile_export_writer=_profile_export_writer(migrated_database.path.parent),
         )
         install_lifecycle_external_action_provider(actions.action_provider_registry, provider)
+        reachy_access_sources = _reachy_access_sources()
         owner = build_owner_profile_mutation_runtime(
             household_id=household_id,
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
             provider_budget_read_sources=_provider_budget_sources(),
-            reachy_access_read_sources=_reachy_access_sources(),
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=_offline_sources(
+                boundary=reachy_access_sources.boundary,
+                privacy_authority=reachy_access_sources.privacy_authority,
+            ),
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

## tests/integration/storage/test_owner_profile_results.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/storage/test_owner_profile_results.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_results.py
index 9d08b99..d9dfb0d 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/storage/test_owner_profile_results.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_results.py
@@ -43,20 +43,21 @@ from tuntun_core.services.storage_time import utc_storage
 from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope
 
 from tests.integration.data_lifecycle.test_export_delete import (
     _CompletingManagedBackupCatalog,
     _insert_lifecycle_subject,
     _profile_export_verifier,
     _profile_export_writer,
     _task1_test_keys,
 )
 from tests.integration.storage import test_production_owner_passkeys as passkeys
+from tests.unit.api.test_owner_offline_sources import sources as _offline_sources
 from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources
 
 
 class Clock(passkeys._MutableClock):
     def monotonic(self) -> float:
         return self.now().timestamp()
 
 
 class _UnavailableRuntimeIdentities:
     def require_current(self, provider: str) -> RuntimeProviderIdentity:
@@ -139,32 +140,37 @@ async def exported(migrated_database: Any) -> AsyncIterator[ExportHarness]:
             keys,
             receipts=actions.action_receipts,
             action_results=actions.action_results,
             memory_queries=actions.memory_queries,
             subject_revocations=identity.subject_revocation_cascade,
             backups=_CompletingManagedBackupCatalog(),
             profile_export_verifier=_profile_export_verifier(),
             profile_export_writer=_profile_export_writer(migrated_database.path.parent),
         )
         install_lifecycle_external_action_provider(actions.action_provider_registry, provider)
+        reachy_access_sources = _reachy_access_sources()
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
             provider_budget_read_sources=_provider_budget_sources(),
-            reachy_access_read_sources=_reachy_access_sources(),
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=_offline_sources(
+                boundary=reachy_access_sources.boundary,
+                privacy_authority=reachy_access_sources.privacy_authority,
+            ),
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

## tests/integration/storage/test_owner_read_runtime.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/storage/test_owner_read_runtime.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_read_runtime.py
index a9bf133..85d4d46 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/storage/test_owner_read_runtime.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_read_runtime.py
@@ -33,20 +33,21 @@ from tuntun_core.api.profile_consent_dtos import (
 )
 from tuntun_core.bootstrap.owner_provider_budget_sources import (
     OwnerProviderBudgetReadSources,
 )
 from tuntun_core.services.budget.catalog import PriceCatalog
 from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
 from tuntun_core.services.providers.review import RuntimeProviderIdentity
 from tuntun_core.services.storage_time import utc_storage
 
 from tests.integration.storage import test_production_owner_passkeys as passkey_support
+from tests.unit.api.test_owner_offline_sources import sources as _offline_sources
 from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources
 
 pytestmark = pytest.mark.asyncio
 
 
 class _UnavailableRuntimeIdentities:
     def require_current(self, provider: str) -> RuntimeProviderIdentity:
         del provider
         raise RuntimeError("synthetic runtime identity unavailable")
 
@@ -329,34 +330,39 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
             keys,
             receipts=actions.action_receipts,
             action_results=actions.action_results,
             memory_queries=actions.memory_queries,
             subject_revocations=identity.subject_revocation_cascade,
             backups=archive_trap,
             profile_export_verifier=_profile_export_verifier(),
             profile_export_writer=_profile_export_writer(migrated_database.path.parent),
         )
         install_lifecycle_external_action_provider(actions.action_provider_registry, provider)
+        reachy_access_sources = _reachy_access_sources()
         runtime = build_owner_profile_mutation_runtime(
             household_id=household_id,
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
             provider_budget_read_sources=_provider_budget_sources(),
-            reachy_access_read_sources=_reachy_access_sources(),
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=_offline_sources(
+                boundary=reachy_access_sources.boundary,
+                privacy_authority=reachy_access_sources.privacy_authority,
+            ),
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
@@ -514,28 +520,27 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
         assert profile_result.display_label == profile_label
         assert enrollment_result.profile_id == profile_id
         assert {item.profile_id for item in profile_list_result.profiles} == {
             owner_id,
             profile_id,
             child_id,
         }
 
         unsupported_calls = (
             (runtime.reads.overview_reader, (context,)),
-            (runtime.reads.offline_capability_reader, (context,)),
             (runtime.reads.privacy_reader, (context,)),
             (runtime.reads.approval_list_reader, (context, object())),
             (runtime.reads.owner_search_reader, (context, object())),
             (runtime.reads.search_status_reader, (context,)),
             (runtime.reads.audit_list_reader, (context, object())),
         )
-        assert len(unsupported_calls) == 7
+        assert len(unsupported_calls) == 6
         for reader, arguments in unsupported_calls:
             with pytest.raises(PermissionError, match="^owner_read_source_unavailable$"):
                 await reader(*arguments)
 
         app = create_owner_app(
             OwnerAppDependencies(
                 boundary=runtime.reads.bound_boundary,
                 auth=runtime.auth,
                 reads=runtime.reads,
                 profile_mutations=runtime.profile_mutations,

## tests/integration/test_owner_provider_budget_http.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/test_owner_provider_budget_http.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_owner_provider_budget_http.py
index 73c6046..c6763d3 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/test_owner_provider_budget_http.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_owner_provider_budget_http.py
@@ -50,20 +50,21 @@ from tests.identity_support import task1_test_identity_keys
 from tests.integration.data_lifecycle.test_export_delete import (
     _CompletingManagedBackupCatalog,
     _profile_export_verifier,
     _profile_export_writer,
 )
 from tests.integration.providers import test_sql_cloud_activation_evidence_store as activation
 from tests.integration.storage import test_owner_profile_mutations as mutation_support
 from tests.integration.storage import test_owner_provider_budget_views as provider_support
 from tests.integration.storage import test_production_owner_passkeys as passkeys
 from tests.security.test_loopback_dpop import _proof
+from tests.unit.api.test_owner_offline_sources import sources as _offline_sources
 from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources
 
 pytestmark = pytest.mark.asyncio
 pytest_plugins = ("tests.integration.storage.conftest",)
 
 
 async def _sources(
     *,
     engine: Any,
     factory: Any,
@@ -194,41 +195,46 @@ async def test_authenticated_provider_budget_reads_expose_real_evidence_and_deny
             keys,
             receipts=actions.action_receipts,
             action_results=actions.action_results,
             memory_queries=actions.memory_queries,
             subject_revocations=identity.subject_revocation_cascade,
             backups=_CompletingManagedBackupCatalog(),
             profile_export_verifier=_profile_export_verifier(),
             profile_export_writer=_profile_export_writer(migrated_database.path.parent),
         )
         install_lifecycle_external_action_provider(actions.action_provider_registry, lifecycle)
+        reachy_access_sources = _reachy_access_sources()
         runtime = build_owner_profile_mutation_runtime(
             household_id=household_id,
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             action_memory=actions,
             authentication=cast(
                 LocalAuthenticationService,
                 identity.identity_services.authentication,
             ),
             relying_party=WebAuthnRelyingParty(
                 rp_id=mutation_support._HTTP_RP_ID,
                 origin=mutation_support._HTTP_ORIGIN,
                 rp_name="Tuntun",
             ),
             provider_budget_read_sources=await _sources(
                 engine=engine,
                 factory=factory,
                 clock=clock,
             ),
-            reachy_access_read_sources=_reachy_access_sources(),
+            reachy_access_read_sources=reachy_access_sources,
+            offline_read_sources=_offline_sources(
+                boundary=reachy_access_sources.boundary,
+                privacy_authority=reachy_access_sources.privacy_authority,
+            ),
         )
         reservation_runtime = SimpleNamespace(
             engine=engine,
             household=household_id,
             clock=clock,
         )
         provider_support._seed_reservation(
             cast(Any, reservation_runtime),
             state="settled",
             amount=25_000_000,

## tests/integration/test_owner_reachy_access_http.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/test_owner_reachy_access_http.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_owner_reachy_access_http.py
index 92516ec..dee3c58 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/test_owner_reachy_access_http.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_owner_reachy_access_http.py
@@ -17,20 +17,21 @@ from tuntun_core.bootstrap.container import (
 )
 from tuntun_core.bootstrap.owner_read_views import build_owner_read_ports
 from tuntun_core.services.auth.owner_passkeys import build_production_owner_auth_ports
 from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
 from tuntun_core.services.budget.evidence import BudgetEvidenceService
 
 from tests.identity_support import task1_test_identity_keys
 from tests.integration.storage import test_owner_profile_mutations as support
 from tests.integration.storage import test_production_owner_passkeys as passkeys
 from tests.security.test_loopback_dpop import _proof
+from tests.unit.api.test_owner_offline_sources import sources as offline_sources
 from tests.unit.api.test_owner_reachy_access_sources import sources
 
 pytestmark = pytest.mark.asyncio
 pytest_plugins = ("tests.integration.storage.conftest",)
 
 
 async def test_authenticated_reachy_access_reads_real_sources_and_denies_revocation(
     migrated_database: Any,
 ) -> None:
     engine = migrated_database.engine
@@ -72,20 +73,24 @@ async def test_authenticated_reachy_access_reads_real_sources_and_denies_revocat
             household_id=household,
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             auth=auth,
             memory_queries=actions.memory_queries,
             action_proposals=actions.action_proposals,
             consents=actions.child_memory_consents,
             provider_budget_read_sources=support._provider_budget_sources(),
             reachy_access_read_sources=src,
+            offline_read_sources=offline_sources(
+                boundary=src.boundary,
+                privacy_authority=src.privacy_authority,
+            ),
         )
         assert reads.bound_boundary is src.boundary
         with pytest.raises((TypeError, ValueError)):
             OwnerAppDependencies(boundary=replace(src.boundary), auth=auth, reads=reads)
         app = create_owner_app(OwnerAppDependencies(boundary=src.boundary, auth=auth, reads=reads))
         proof_key = ec.generate_private_key(ec.SECP256R1())
         async with httpx.AsyncClient(
             transport=httpx.ASGITransport(app=app, client=("127.0.0.1", 47000)),
             base_url=support._HTTP_ORIGIN,
             headers={"Origin": support._HTTP_ORIGIN},
