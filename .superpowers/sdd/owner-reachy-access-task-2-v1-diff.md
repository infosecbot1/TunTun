# owner-reachy-access incremental review task-2-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/bootstrap/owner_reachy_access_sources.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/bootstrap/owner_reachy_access_sources.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_reachy_access_sources.py
index e69de29..bf71db3 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/bootstrap/owner_reachy_access_sources.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_reachy_access_sources.py
@@ -0,0 +1,45 @@
+"""Exact process-owned sources for authenticated owner status observations."""
+
+from __future__ import annotations
+
+from dataclasses import dataclass
+
+from tuntun_core.adapters.reachy.current_session import CurrentReachySessionChannel
+from tuntun_core.adapters.reachy.session import ReachyTransportSupervisorState
+from tuntun_core.api.middleware import OwnerApiBoundaryConfig
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+
+
+@dataclass(frozen=True, slots=True, repr=False)
+class OwnerReachyAccessReadSources:
+    boundary: OwnerApiBoundaryConfig
+    supervisor: ReachyTransportSupervisorState | None
+    current_session: CurrentReachySessionChannel | None
+    privacy_authority: PrivacyAuthorityStore | None
+
+    def __post_init__(self) -> None:
+        if (
+            type(self.boundary) is not OwnerApiBoundaryConfig
+            or self.boundary.access_mode != "loopback"
+            or (self.supervisor is None) != (self.current_session is None)
+            or (
+                self.supervisor is not None
+                and type(self.supervisor) is not ReachyTransportSupervisorState
+            )
+            or (
+                self.current_session is not None
+                and type(self.current_session) is not CurrentReachySessionChannel
+            )
+            or (
+                self.privacy_authority is not None
+                and type(self.privacy_authority) is not PrivacyAuthorityStore
+            )
+        ):
+            raise TypeError("owner Reachy/access read sources require exact composition")
+        self.boundary.__post_init__()
+
+    def __repr__(self) -> str:
+        return "OwnerReachyAccessReadSources()"
+
+
+__all__ = ["OwnerReachyAccessReadSources"]

## apps/core/src/tuntun_core/adapters/sqlcipher/owner_reachy_access_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_reachy_access_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_reachy_access_views.py
index e69de29..9851738 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_reachy_access_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_reachy_access_views.py
@@ -0,0 +1,231 @@
+"""Rollback-only owner reads of existing process-local Reachy/access facts."""
+
+from __future__ import annotations
+
+from datetime import UTC, datetime, timedelta
+from uuid import UUID
+
+from tuntun_contracts.policy import AdminSessionPrincipal
+from tuntun_contracts.ports import ClockPort
+from tuntun_core.adapters.reachy.current_session import (
+    CurrentReachySessionSnapshot,
+)
+from tuntun_core.api.operational_dtos import REACHY_GESTURE_TEST_REGISTRY, ReachyState
+from tuntun_core.api.operational_read_dtos import OwnerAccessStatusView, OwnerReachyStatusView
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.bootstrap.owner_reachy_access_sources import OwnerReachyAccessReadSources
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityObservation
+from tuntun_privacy_atomic import decode_word
+
+from .async_unit_of_work import AsyncUnitOfWorkFactory
+from .owner_provider_budget_views import OwnerMetadataAuthority
+
+_UNAVAILABLE = "owner_reachy_access_unavailable"
+_SESSION_ABSENT = "reachy_authenticated_session_unavailable"
+
+
+def _utc(value: datetime) -> datetime:
+    if type(value) is not datetime or value.utcoffset() != timedelta(0):
+        raise PermissionError(_UNAVAILABLE)
+    return value.astimezone(UTC)
+
+
+class OwnerReachyAccessReader:
+    def __init__(
+        self,
+        *,
+        household_id: UUID,
+        async_uow_factory: AsyncUnitOfWorkFactory,
+        clock: ClockPort,
+        authority: OwnerMetadataAuthority,
+        sources: OwnerReachyAccessReadSources,
+    ) -> None:
+        if (
+            type(household_id) is not UUID
+            or household_id.int == 0
+            or type(async_uow_factory) is not AsyncUnitOfWorkFactory
+            or not callable(getattr(clock, "now", None))
+            or not callable(getattr(authority, "require_current_in_uow", None))
+            or type(sources) is not OwnerReachyAccessReadSources
+        ):
+            raise TypeError("owner Reachy/access composition is incomplete")
+        sources.__post_init__()
+        self._household_id = household_id
+        self._factory = async_uow_factory
+        self._clock = clock
+        self._authority = authority
+        self._sources = sources
+
+    def _context(self, context: OwnerRequestContext) -> None:
+        if (
+            type(context) is not OwnerRequestContext
+            or type(context.principal) is not AdminSessionPrincipal
+        ):
+            raise TypeError("owner Reachy/access requires exact owner context")
+        principal = context.principal
+        AdminSessionPrincipal.model_validate(principal.model_dump(mode="python"), strict=True)
+        OwnerRequestContext(
+            principal=principal, lan_origin_generation=context.lan_origin_generation
+        )
+        for value in (principal.admin_session_id, principal.household_id, principal.subject_id):
+            if type(value) is not UUID or value.int == 0:
+                raise TypeError("owner Reachy/access requires exact principal UUIDs")
+        for version in (
+            principal.owner_generation,
+            principal.profile_version,
+            principal.session_version,
+        ):
+            if type(version) is not int or version < 1:
+                raise TypeError("owner Reachy/access requires exact principal versions")
+        for timestamp in (
+            principal.authenticated_at,
+            principal.idle_expires_at,
+            principal.absolute_expires_at,
+        ):
+            _utc(timestamp)
+        if principal.household_id != self._household_id or principal.access_mode != "loopback":
+            raise PermissionError(_UNAVAILABLE)
+
+    def _tick(self, context: OwnerRequestContext, previous: datetime | None) -> datetime:
+        now = _utc(self._clock.now())
+        principal = context.principal
+        if (previous is not None and now < previous) or not (
+            principal.authenticated_at
+            <= now
+            < min(principal.idle_expires_at, principal.absolute_expires_at)
+        ):
+            raise PermissionError(_UNAVAILABLE)
+        return now
+
+    async def _authorize(self, context: OwnerRequestContext, previous: datetime) -> datetime:
+        now = self._tick(context, previous)
+        async with self._factory() as uow:
+            current = await self._authority.require_current_in_uow(uow, context, now)
+            if type(current) is not OwnerRequestContext or current != context:
+                raise PermissionError(_UNAVAILABLE)
+            await uow.rollback()
+        return self._tick(context, now)
+
+    def _bracket(self) -> tuple[bool | None, PrivacyAuthorityObservation | None]:
+        supervisor = self._sources.supervisor
+        readiness: bool | None = None
+        if supervisor is not None:
+            try:
+                readiness = supervisor.ready
+            except Exception:
+                readiness = None
+            else:
+                if type(readiness) is not bool:
+                    raise RuntimeError(_UNAVAILABLE)
+        privacy = self._sources.privacy_authority
+        observation: PrivacyAuthorityObservation | None = None
+        if privacy is not None:
+            try:
+                observation = privacy.state_snapshot()
+            except Exception:
+                observation = None
+            else:
+                if (
+                    type(observation) is not PrivacyAuthorityObservation
+                    or type(observation.process_epoch) is not UUID
+                    or type(observation.closed) is not bool
+                    or type(observation.generation) is not int
+                    or observation.generation < 1
+                    or type(observation.raw_word) is not int
+                ):
+                    raise RuntimeError(_UNAVAILABLE)
+                try:
+                    closed, _, generation = decode_word(observation.raw_word)
+                except ValueError:
+                    raise RuntimeError(_UNAVAILABLE) from None
+                if closed != observation.closed or generation != observation.generation:
+                    raise RuntimeError(_UNAVAILABLE)
+        return readiness, observation
+
+    async def _snapshot(self) -> tuple[bool | None, CurrentReachySessionSnapshot | None]:
+        channel = self._sources.current_session
+        if channel is None:
+            return None, None
+        try:
+            token = await channel.snapshot()
+        except Exception as error:
+            if type(error) is RuntimeError and error.args == (_SESSION_ABSENT,):
+                return False, None
+            return None, None
+        if type(token) is not CurrentReachySessionSnapshot:
+            raise RuntimeError(_UNAVAILABLE)
+        return True, token
+
+    async def reachy(self, context: OwnerRequestContext) -> OwnerReachyStatusView:
+        self._context(context)
+        previous = self._tick(context, None)
+        for _ in range(2):
+            previous = await self._authorize(context, previous)
+            self._sources.__post_init__()
+            before = self._bracket()
+            available, token = await self._snapshot()
+            previous = self._tick(context, previous)
+            previous = await self._authorize(context, previous)
+            changed = False
+            channel = self._sources.current_session
+            if channel is not None and token is not None:
+                try:
+                    validated = await channel.revalidate(token)
+                except Exception as error:
+                    if type(error) is RuntimeError and error.args == (_SESSION_ABSENT,):
+                        changed = True
+                    else:
+                        available = None
+                else:
+                    if validated is not token:
+                        raise RuntimeError(_UNAVAILABLE)
+            elif available is False:
+                # There is no absence token: only a fresh snapshot proves absence.
+                final_available, _ = await self._snapshot()
+                changed = final_available is not False
+            previous = self._tick(context, previous)
+            after = self._bracket()
+            observed_at = self._tick(context, previous)
+            previous = observed_at
+            if changed or before != after:
+                continue
+            readiness, privacy = after
+            configured = self._sources.supervisor is not None
+            closed = None if privacy is None else privacy.closed
+            state: ReachyState
+            if not configured:
+                state = "not_configured"
+            elif readiness is False:
+                state = "degraded"
+            elif readiness is not True or available is not True or closed is None:
+                state = "unavailable"
+            else:
+                state = "privacy_blocked" if closed else "ready"
+            return OwnerReachyStatusView(
+                state=state,
+                transport_configured=configured,
+                transport_ready=readiness,
+                authenticated_session_available=available,
+                privacy_closed=closed,
+                gesture_tests=REACHY_GESTURE_TEST_REGISTRY,
+                observed_at=observed_at,
+            )
+        raise RuntimeError(_UNAVAILABLE)
+
+    async def access(self, context: OwnerRequestContext) -> OwnerAccessStatusView:
+        self._context(context)
+        previous = self._tick(context, None)
+        previous = await self._authorize(context, previous)
+        self._sources.__post_init__()
+        mode = self._sources.boundary.access_mode
+        previous = await self._authorize(context, previous)
+        if mode != "loopback":
+            raise RuntimeError(_UNAVAILABLE)
+        return OwnerAccessStatusView(
+            access_mode=mode,
+            lan_https=None,
+            observed_at=self._tick(context, previous),
+        )
+
+
+__all__ = ["OwnerReachyAccessReader"]

## apps/core/src/tuntun_core/bootstrap/container.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/bootstrap/container.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/container.py
index bd2b030..8783fe2 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/bootstrap/container.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/container.py
@@ -92,20 +92,21 @@ from tuntun_core.adapters.sqlcipher.subject_revocation_effect_repository import
 )
 from tuntun_core.adapters.sqlcipher.subject_revocation_outbox_repository import (
     SubjectRevocationOutboxRepository,
 )
 from tuntun_core.api.app import create_app
 from tuntun_core.api.dependencies import (
     CitationInspectionPort,
     ReadinessDependency,
     SimulatedGuestAppDependencies,
 )
+from tuntun_core.api.middleware import OwnerApiBoundaryConfig
 from tuntun_core.bootstrap.action_memory import (
     ActionMemoryRuntime,
     build_backup_external_action_provider,
     build_sqlcipher_action_memory_runtime,
     build_sqlcipher_lifecycle_external_action_provider,
     install_backup_external_action_provider,
     install_lifecycle_external_action_provider,
     require_backup_external_action_provider_ready,
     require_lifecycle_external_action_provider_ready,
 )
@@ -118,20 +119,21 @@ from tuntun_core.bootstrap.lifecycle import (
     start_identity_runtime,
 )
 from tuntun_core.bootstrap.local_presence import build_local_presence_service
 from tuntun_core.bootstrap.operational_views import (
     OperationalViews,
     build_production_operational_views,
 )
 from tuntun_core.bootstrap.owner_provider_budget_sources import (
     OwnerProviderBudgetReadSources,
 )
+from tuntun_core.bootstrap.owner_reachy_access_sources import OwnerReachyAccessReadSources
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
@@ -254,20 +256,21 @@ from tuntun_core.services.persona_builder import PersonaBuilder
 from tuntun_core.services.personalized_turn_context import (
     ActiveSessionContext,
     IdentityContextPort,
     PersonalizedTurnContextProvider,
     ProfileProjectionPort,
     ProviderTurnContext,
     SessionLanguageRegistry,
 )
 from tuntun_core.services.policy.action_registry import ActionRegistry
 from tuntun_core.services.policy.engine import PolicyEngine
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
 from tuntun_core.services.privacy.component_reconciliation import (
     ACK_NAMES,
     PrivacyComponentReconciler,
 )
 from tuntun_core.services.privacy.route_receipts import PrivacyRouteReceiptRepository
 from tuntun_core.services.providers.attempts import (
     AttemptRunner,
     AttemptTemplate,
     TransientProviderError,
 )
@@ -2177,20 +2180,35 @@ class ProductionContainer:
         if self.operational_views is None:
             raise RuntimeError("production_operational_views_not_configured")
         return self.operational_views
 
     def require_owner_provider_budget_read_sources(self) -> OwnerProviderBudgetReadSources:
         sources = self._owner_provider_budget_read_sources
         if type(sources) is not OwnerProviderBudgetReadSources:
             raise RuntimeError("production_owner_provider_budget_read_sources_not_configured")
         return sources
 
+    def owner_reachy_access_read_sources(
+        self, boundary: OwnerApiBoundaryConfig
+    ) -> OwnerReachyAccessReadSources:
+        privacy_authority = (
+            None if self.privacy_post_response is None else self.privacy_post_response.authority
+        )
+        if privacy_authority is not None and type(privacy_authority) is not PrivacyAuthorityStore:
+            raise TypeError("production owner privacy authority must be exact")
+        return OwnerReachyAccessReadSources(
+            boundary=boundary,
+            supervisor=self.reachy_transport_supervisor,
+            current_session=self.current_reachy_session,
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

## apps/core/src/tuntun_core/bootstrap/owner_read_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/bootstrap/owner_read_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
index e3513a9..2b742a0 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
@@ -6,55 +6,59 @@ from uuid import UUID
 from tuntun_contracts.ports import ClockPort
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
 from tuntun_core.adapters.sqlcipher.owner_backup_views import SqlOwnerBackupReader
 from tuntun_core.adapters.sqlcipher.owner_consent_views import SqlOwnerConsentReader
 from tuntun_core.adapters.sqlcipher.owner_memory_views import SqlOwnerMemoryReader
 from tuntun_core.adapters.sqlcipher.owner_metadata_views import SqlOwnerMetadataReader
 from tuntun_core.adapters.sqlcipher.owner_provider_budget_views import (
     SqlOwnerProviderBudgetReader,
 )
+from tuntun_core.adapters.sqlcipher.owner_reachy_access_views import OwnerReachyAccessReader
 from tuntun_core.api.auth_dtos import PasskeyListView
 from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
 from tuntun_core.api.owner_reads import OwnerReadPorts
 from tuntun_core.services.actions.proposals import ActionProposalService
 from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
 from tuntun_core.services.identity.consent import ConsentService
 from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
 
 from .owner_provider_budget_sources import OwnerProviderBudgetReadSources
+from .owner_reachy_access_sources import OwnerReachyAccessReadSources
 
 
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
+    reachy_access_read_sources: OwnerReachyAccessReadSources,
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
+        or type(reachy_access_read_sources) is not OwnerReachyAccessReadSources
     ):
         raise TypeError("owner read composition is incomplete")
     service = auth.sessions
     if type(service) is not ProductionOwnerPasskeyAuthService or any(
         slot is not service
         for slot in (auth.login, auth.loopback_proofs, auth.step_up, auth.credentials)
     ):
         raise TypeError("owner read composition authority is incomplete")
 
     metadata = SqlOwnerMetadataReader(
@@ -88,45 +92,54 @@ def build_owner_read_ports(
         consents=consents,
     )
     provider_budget_reader = SqlOwnerProviderBudgetReader(
         household_id=household_id,
         async_uow_factory=async_uow_factory,
         clock=clock,
         authority=service,
         sources=provider_budget_read_sources,
     )
 
+    reachy_access_reader = OwnerReachyAccessReader(
+        household_id=household_id,
+        async_uow_factory=async_uow_factory,
+        clock=clock,
+        authority=service,
+        sources=reachy_access_read_sources,
+    )
+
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
-        reachy_reader=unavailable,
+        reachy_reader=reachy_access_reader.reachy,
         offline_capability_reader=unavailable,
         privacy_reader=unavailable,
-        access_config_reader=unavailable,
+        access_config_reader=reachy_access_reader.access,
         passkey_list_reader=passkeys,
         profile_reader=metadata.profile,
         consent_list_reader=consent_reader.consents,
         enrollment_reader=metadata.enrollment,
         memory_reader=memories.memory,
         backup_list_reader=backups.backups,
         profile_list_reader=metadata.profiles,
         memory_list_reader=memories.memories,
         approval_list_reader=unavailable,
         owner_search_reader=unavailable,
         search_status_reader=unavailable,
         audit_list_reader=unavailable,
+        bound_boundary=reachy_access_read_sources.boundary,
     )
 
 
 __all__ = ("build_owner_read_ports",)

## apps/core/src/tuntun_core/bootstrap/owner_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/bootstrap/owner_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
index 9828b59..34611f4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
@@ -19,20 +19,21 @@ from tuntun_core.api.profile_action_mapper import ProfileLifecycleActionMapper
 from tuntun_core.api.profile_mutations import OwnerProfileMutationPorts
 from tuntun_core.api.profile_results import OwnerProfileExportResults
 from tuntun_core.bootstrap.action_memory import (
     ActionMemoryRuntime,
     UuidFactory,
     require_lifecycle_external_action_provider_ready,
 )
 from tuntun_core.bootstrap.owner_provider_budget_sources import (
     OwnerProviderBudgetReadSources,
 )
+from tuntun_core.bootstrap.owner_reachy_access_sources import OwnerReachyAccessReadSources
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
@@ -70,37 +71,39 @@ class _HouseholdOwnerAuthority:
 def build_owner_profile_mutation_runtime(
     *,
     household_id: UUID,
     async_uow_factory: AsyncUnitOfWorkFactory,
     clock: ClockPort,
     keys: Task1IdentityKeyBundle,
     action_memory: ActionMemoryRuntime,
     authentication: LocalAuthenticationService,
     relying_party: WebAuthnRelyingParty,
     provider_budget_read_sources: OwnerProviderBudgetReadSources,
+    reachy_access_read_sources: OwnerReachyAccessReadSources,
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
+        or type(reachy_access_read_sources) is not OwnerReachyAccessReadSources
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
@@ -113,20 +116,21 @@ def build_owner_profile_mutation_runtime(
     reads = build_owner_read_ports(
         household_id=household_id,
         async_uow_factory=async_uow_factory,
         clock=clock,
         keys=keys,
         auth=ports,
         memory_queries=action_memory.memory_queries,
         action_proposals=action_memory.action_proposals,
         consents=action_memory.child_memory_consents,
         provider_budget_read_sources=provider_budget_read_sources,
+        reachy_access_read_sources=reachy_access_read_sources,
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

## tests/unit/api/test_owner_reachy_access_sources.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/unit/api/test_owner_reachy_access_sources.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_reachy_access_sources.py
index e69de29..d0c043d 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/unit/api/test_owner_reachy_access_sources.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_reachy_access_sources.py
@@ -0,0 +1,137 @@
+from __future__ import annotations
+
+import importlib
+import importlib.util
+from dataclasses import FrozenInstanceError, replace
+from typing import Any
+from uuid import uuid4
+
+import pytest
+from tuntun_core.adapters.reachy.current_session import (
+    CoreDisconnectSafetyFacade,
+    CurrentReachySessionChannel,
+)
+from tuntun_core.adapters.reachy.session import ReachyTransportSupervisorState
+from tuntun_core.api.middleware import OwnerApiBoundaryConfig
+from tuntun_core.bootstrap.container import (
+    PrivacyPostResponseProductionRuntime,
+    ProductionContainer,
+)
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+
+MODULE = "tuntun_core.bootstrap.owner_reachy_access_sources"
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
+def channel() -> CurrentReachySessionChannel:
+    async def cancel(turn: object, reason: str) -> None:
+        raise AssertionError("status read must not cancel a turn")
+
+    return CurrentReachySessionChannel(
+        safety=CoreDisconnectSafetyFacade(active_turn_id=lambda: None, cancel_turn=cancel)
+    )
+
+
+def sources(**overrides: Any) -> Any:
+    assert importlib.util.find_spec(MODULE) is not None, "real owner Reachy/access sources required"
+    values = {
+        "boundary": boundary(),
+        "supervisor": ReachyTransportSupervisorState(),
+        "current_session": channel(),
+        "privacy_authority": PrivacyAuthorityStore(uuid4()),
+    }
+    values.update(overrides)
+    return importlib.import_module(MODULE).OwnerReachyAccessReadSources(**values)
+
+
+def test_sources_preserve_exact_references_are_frozen_and_redacted() -> None:
+    config, supervisor, session, privacy = (
+        boundary(),
+        ReachyTransportSupervisorState(),
+        channel(),
+        PrivacyAuthorityStore(uuid4()),
+    )
+    result = sources(
+        boundary=config, supervisor=supervisor, current_session=session, privacy_authority=privacy
+    )
+    assert result.boundary is config
+    assert result.supervisor is supervisor
+    assert result.current_session is session
+    assert result.privacy_authority is privacy
+    assert repr(result) == "OwnerReachyAccessReadSources()"
+    with pytest.raises(FrozenInstanceError):
+        result.supervisor = None
+
+
+def test_sources_allow_explicit_absence_only() -> None:
+    result = sources(supervisor=None, current_session=None, privacy_authority=None)
+    assert result.supervisor is result.current_session is result.privacy_authority is None
+
+
+@pytest.mark.parametrize(
+    "field", ["boundary", "supervisor", "current_session", "privacy_authority"]
+)
+def test_sources_reject_wrong_concrete_types(field: str) -> None:
+    with pytest.raises(TypeError):
+        sources(**{field: object()})
+
+
+@pytest.mark.parametrize("field", ["supervisor", "current_session"])
+def test_sources_reject_partial_transport(field: str) -> None:
+    with pytest.raises(TypeError):
+        sources(**{field: None})
+
+
+def test_sources_reject_lan_boundary() -> None:
+    lan = OwnerApiBoundaryConfig(
+        access_mode="lan_https",
+        allowed_host="tuntun.home.arpa:8443",
+        allowed_origin="https://tuntun.home.arpa:8443",
+    )
+    with pytest.raises((TypeError, ValueError)):
+        sources(boundary=lan)
+
+
+def test_sources_reject_subclasses() -> None:
+    class AlternateSupervisor(ReachyTransportSupervisorState):
+        pass
+
+    with pytest.raises(TypeError):
+        sources(supervisor=AlternateSupervisor())
+    result = sources()
+    assert replace(result, privacy_authority=None).privacy_authority is None
+
+
+def test_container_source_factory_preserves_owned_privacy_without_observation(
+    monkeypatch: Any,
+) -> None:
+    # Only the no-I/O factory seam is under test; real construction is covered
+    # separately by test_production_container_builds_one_shared_core_transport_composition.
+    container = object.__new__(ProductionContainer)
+    src = sources()
+    container.reachy_transport_supervisor = src.supervisor
+    container.current_reachy_session = src.current_session
+    runtime = object.__new__(PrivacyPostResponseProductionRuntime)
+    object.__setattr__(runtime, "authority", src.privacy_authority)
+    container.privacy_post_response = runtime
+
+    def forbidden(self: Any) -> Any:
+        raise AssertionError("source composition must not observe state")
+
+    monkeypatch.setattr(PrivacyAuthorityStore, "state_snapshot", forbidden)
+    monkeypatch.setattr(ReachyTransportSupervisorState, "ready", property(forbidden))
+    result = container.owner_reachy_access_read_sources(src.boundary)
+    assert result.boundary is src.boundary
+    assert result.supervisor is src.supervisor
+    assert result.current_session is src.current_session
+    assert result.privacy_authority is src.privacy_authority
+    object.__setattr__(runtime, "authority", object())
+    with pytest.raises(TypeError):
+        container.owner_reachy_access_read_sources(src.boundary)

## tests/integration/storage/test_owner_reachy_access_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/storage/test_owner_reachy_access_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_reachy_access_views.py
index e69de29..9e53980 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/storage/test_owner_reachy_access_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_reachy_access_views.py
@@ -0,0 +1,525 @@
+from __future__ import annotations
+
+import asyncio
+import importlib
+import importlib.util
+from collections.abc import AsyncIterator, Awaitable, Callable
+from dataclasses import dataclass, replace
+from datetime import datetime, timedelta, timezone
+from typing import Any
+from uuid import UUID, uuid4
+
+import pytest
+import pytest_asyncio
+import sqlalchemy as sa
+from cryptography.hazmat.primitives.asymmetric import ec
+from tuntun_core.adapters.reachy.current_session import CurrentReachySessionChannel
+from tuntun_core.adapters.reachy.session import ReachyTransportSupervisorState
+from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
+from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.bootstrap.container import build_task1_sqlcipher_uow_factory
+from tuntun_core.services.privacy.authority_store import (
+    PrivacyAuthorityObservation,
+    PrivacyAuthorityStore,
+)
+
+from tests.identity_support import task1_test_identity_keys
+from tests.integration.storage import test_production_owner_passkeys as auth
+from tests.unit.api.test_owner_reachy_access_sources import sources
+
+pytestmark = pytest.mark.asyncio
+MODULE = "tuntun_core.adapters.sqlcipher.owner_reachy_access_views"
+
+
+class Clock(auth._MutableClock):
+    def monotonic(self) -> float:
+        return self.now().timestamp()
+
+
+@dataclass
+class Runtime:
+    engine: Any
+    factory: Any
+    clock: Any
+    household: UUID
+    context: OwnerRequestContext
+    authority: Any
+    sources: Any
+    statements: list[str]
+    rollbacks: list[None]
+
+
+@pytest_asyncio.fixture
+async def runtime(migrated_database: Any) -> AsyncIterator[Runtime]:
+    engine = migrated_database.engine
+    household, owner = auth._seed_owner_and_passkey(engine, ec.generate_private_key(ec.SECP256R1()))
+    context = OwnerRequestContext(principal=auth._principal(household, owner))
+    auth._seed_admin_session(engine, context.principal)
+    auth._seed_webauthn_session_authority(engine, context.principal)
+    clock = Clock()
+    factory = build_task1_sqlcipher_uow_factory(engine, clock, task1_test_identity_keys())
+    statements: list[str] = []
+    rollbacks: list[None] = []
+
+    def observe(conn: Any, cursor: Any, statement: str, params: Any, ctx: Any, many: Any) -> None:
+        statements.append(statement)
+
+    def rollback(conn: Any) -> None:
+        rollbacks.append(None)
+
+    sa.event.listen(engine, "before_cursor_execute", observe)
+    sa.event.listen(engine, "rollback", rollback)
+    source_bundle = sources()
+    source_bundle.privacy_authority.reopen_after_verified_owner(
+        source_bundle.privacy_authority.observe_closed_for_verified_owner()
+    )
+    try:
+        yield Runtime(
+            engine,
+            factory,
+            clock,
+            household,
+            context,
+            auth._owner_service(factory, None, clock),
+            source_bundle,
+            statements,
+            rollbacks,
+        )
+    finally:
+        sa.event.remove(engine, "before_cursor_execute", observe)
+        sa.event.remove(engine, "rollback", rollback)
+        await factory.aclose()
+
+
+def reader(rt: Runtime, **overrides: Any) -> Any:
+    assert importlib.util.find_spec(MODULE) is not None, (
+        "authenticated owner Reachy/access reader required"
+    )
+    values = dict(
+        household_id=rt.household,
+        async_uow_factory=rt.factory,
+        clock=rt.clock,
+        authority=rt.authority,
+        sources=rt.sources,
+    )
+    values.update(overrides)
+    return importlib.import_module(MODULE).OwnerReachyAccessReader(**values)
+
+
+async def publish(rt: Runtime) -> None:
+    await rt.sources.current_session.publish(uuid4(), object())
+
+
+class TransitionAuthority:
+    def __init__(
+        self, delegate: Any, transition: Callable[[], Awaitable[None]], *, repeat: bool = False
+    ):
+        self.delegate, self.transition, self.repeat = delegate, transition, repeat
+        self.calls = 0
+
+    async def require_current_in_uow(self, uow: Any, context: Any, now: datetime) -> Any:
+        result = await self.delegate.require_current_in_uow(uow, context, now)
+        self.calls += 1
+        if self.calls == 2 or (self.repeat and self.calls > 2):
+            await self.transition()
+        return result
+
+
+async def test_real_degraded_transport_retains_closed_privacy_and_rolls_back(
+    runtime: Runtime,
+) -> None:
+    await publish(runtime)
+    runtime.sources.supervisor.latch_disconnect_degraded(("synthetic_disconnect",))
+    runtime.sources.privacy_authority.close_and_capture()
+    result = await reader(runtime).reachy(runtime.context)
+    assert result.state == "degraded"
+    assert result.transport_ready is False
+    assert result.authenticated_session_available is True
+    assert result.privacy_closed is True
+    assert result.observed_at == runtime.clock.now()
+    assert len(runtime.rollbacks) >= 2
+    assert all(
+        not sql.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE", "REPLACE"))
+        for sql in runtime.statements
+    )
+    body = result.model_dump_json()
+    assert "synthetic_disconnect" not in body
+    for name in ("device_id", "generation", "raw_word", "process_epoch", "session_id"):
+        assert name not in body
+
+
+@pytest.mark.parametrize("privacy", ["open", "closed", "absent"])
+async def test_healthy_transport_preserves_privacy_knowledge(
+    runtime: Runtime, privacy: str
+) -> None:
+    await publish(runtime)
+    src = runtime.sources
+    if privacy == "closed":
+        src.privacy_authority.close_and_capture()
+    if privacy == "absent":
+        src = replace(src, privacy_authority=None)
+    result = await reader(runtime, sources=src).reachy(runtime.context)
+    assert (
+        result.state
+        == {"open": "ready", "closed": "privacy_blocked", "absent": "unavailable"}[privacy]
+    )
+    assert result.privacy_closed == {"open": False, "closed": True, "absent": None}[privacy]
+
+
+async def test_unconfigured_and_absent_session_are_distinct(runtime: Runtime) -> None:
+    absent = await reader(runtime).reachy(runtime.context)
+    assert absent.transport_configured is True
+    assert absent.authenticated_session_available is False
+    src = replace(runtime.sources, supervisor=None, current_session=None)
+    result = await reader(runtime, sources=src).reachy(runtime.context)
+    assert result.state == "not_configured"
+    assert result.transport_ready is result.authenticated_session_available is None
+    assert result.privacy_closed is False
+
+
+async def test_access_reports_exact_boundary_configuration(runtime: Runtime) -> None:
+    result = await reader(runtime).access(runtime.context)
+    assert result.model_dump() == dict(
+        access_mode="loopback", lan_https=None, observed_at=runtime.clock.now()
+    )
+
+
+@pytest.mark.parametrize("transition", ["replace", "drain", "publish_absent", "withdraw_republish"])
+async def test_channel_transition_retries_instead_of_inferring_absence(
+    runtime: Runtime, transition: str
+) -> None:
+    if transition != "publish_absent":
+        await publish(runtime)
+
+    async def change() -> None:
+        channel = runtime.sources.current_session
+        if transition == "drain":
+            await channel.begin_shutdown_drain()
+        elif transition == "withdraw_republish":
+            current = await channel.snapshot()
+            channel.withdraw_readiness()
+            await channel.publish(current.device_id, current.session)
+        else:
+            await channel.open_publication_generation()
+            await publish(runtime)
+
+    authority = TransitionAuthority(runtime.authority, change)
+    result = await reader(runtime, authority=authority).reachy(runtime.context)
+    assert result.authenticated_session_available is (transition != "drain")
+    assert result.state == ("unavailable" if transition == "drain" else "ready")
+
+
+async def test_privacy_reopen_raw_word_change_retries(runtime: Runtime) -> None:
+    await publish(runtime)
+    privacy = runtime.sources.privacy_authority
+    privacy.close_and_capture()
+    before = privacy.state_snapshot()
+
+    async def reopen() -> None:
+        privacy.reopen_after_verified_owner(privacy.observe_closed_for_verified_owner())
+
+    authority = TransitionAuthority(runtime.authority, reopen)
+    result = await reader(runtime, authority=authority).reachy(runtime.context)
+    after = privacy.state_snapshot()
+    assert before.generation == after.generation and before.raw_word != after.raw_word
+    assert result.privacy_closed is False
+    assert result.state == "ready"
+    assert authority.calls >= 3
+
+
+async def test_repeated_channel_replacement_fails_closed(runtime: Runtime) -> None:
+    await publish(runtime)
+
+    async def replace_session() -> None:
+        await runtime.sources.current_session.open_publication_generation()
+        await publish(runtime)
+
+    authority = TransitionAuthority(runtime.authority, replace_session, repeat=True)
+    with pytest.raises(RuntimeError, match="owner_reachy_access_unavailable"):
+        await reader(runtime, authority=authority).reachy(runtime.context)
+
+
+@pytest.mark.parametrize("method", ["reachy", "access"])
+@pytest.mark.parametrize("damage", ["revoked", "expired", "wrong_household"])
+async def test_denied_owner_never_touches_sources(
+    runtime: Runtime, monkeypatch: Any, damage: str, method: str
+) -> None:
+    if damage == "revoked":
+        with runtime.engine.begin() as conn:
+            conn.exec_driver_sql(
+                "UPDATE admin_sessions SET revoked_at=?", ("2026-09-05T12:00:00.000000Z",)
+            )
+    elif damage == "expired":
+        runtime.clock.current = runtime.context.principal.idle_expires_at
+    context = runtime.context
+    if damage == "wrong_household":
+        context = OwnerRequestContext(
+            principal=context.principal.model_copy(update={"household_id": uuid4()})
+        )
+    touched: list[bool] = []
+
+    async def forbidden(self: Any) -> Any:
+        touched.append(True)
+        raise AssertionError("source accessed before authorization")
+
+    monkeypatch.setattr(CurrentReachySessionChannel, "snapshot", forbidden)
+
+    def forbidden_sync(self: Any) -> Any:
+        touched.append(True)
+        raise AssertionError("source accessed before authorization")
+
+    monkeypatch.setattr(PrivacyAuthorityStore, "state_snapshot", forbidden_sync)
+    monkeypatch.setattr(ReachyTransportSupervisorState, "ready", property(forbidden_sync))
+    with pytest.raises(PermissionError):
+        await getattr(reader(runtime), method)(context)
+    assert not touched
+
+
+@pytest.mark.parametrize("bad_clock", ["naive", "non_utc", "backwards"])
+async def test_invalid_clock_fails_closed(runtime: Runtime, bad_clock: str) -> None:
+    now = runtime.clock.now()
+    values = (
+        [now, now - timedelta(seconds=1)]
+        if bad_clock == "backwards"
+        else [
+            now.replace(tzinfo=None)
+            if bad_clock == "naive"
+            else now.astimezone(timezone(timedelta(hours=8)))
+        ]
+    )
+
+    class Clock:
+        def now(self) -> datetime:
+            return values.pop(0) if len(values) > 1 else values[0]
+
+    with pytest.raises(PermissionError):
+        await reader(runtime, clock=Clock()).reachy(runtime.context)
+
+
+async def test_expiry_during_terminal_rollback_is_denied(
+    runtime: Runtime, monkeypatch: Any
+) -> None:
+    original, calls = AsyncUnitOfWork.rollback, 0
+
+    async def rollback(self: Any) -> None:
+        nonlocal calls
+        await original(self)
+        calls += 1
+        if calls == 2:
+            runtime.clock.current = runtime.context.principal.idle_expires_at
+
+    monkeypatch.setattr(AsyncUnitOfWork, "rollback", rollback)
+    with pytest.raises(PermissionError):
+        await reader(runtime).reachy(runtime.context)
+
+
+async def test_cancellation_is_not_unknown_status(runtime: Runtime, monkeypatch: Any) -> None:
+    async def cancelled(self: Any) -> Any:
+        raise asyncio.CancelledError
+
+    monkeypatch.setattr(CurrentReachySessionChannel, "snapshot", cancelled)
+    with pytest.raises(asyncio.CancelledError):
+        await reader(runtime).reachy(runtime.context)
+
+
+@pytest.mark.parametrize("source", ["session", "privacy", "supervisor"])
+async def test_source_errors_become_unknown_never_absent_or_ready(
+    runtime: Runtime, monkeypatch: Any, source: str
+) -> None:
+    await publish(runtime)
+
+    def unavailable(self: Any) -> Any:
+        raise RuntimeError("private adapter details")
+
+    async def unavailable_async(self: Any) -> Any:
+        unavailable(self)
+
+    if source == "session":
+        monkeypatch.setattr(CurrentReachySessionChannel, "snapshot", unavailable_async)
+    elif source == "privacy":
+        monkeypatch.setattr(PrivacyAuthorityStore, "state_snapshot", unavailable)
+    else:
+        monkeypatch.setattr(ReachyTransportSupervisorState, "ready", property(unavailable))
+    result = await reader(runtime).reachy(runtime.context)
+    assert result.state == "unavailable"
+    field = {
+        "session": "authenticated_session_available",
+        "privacy": "privacy_closed",
+        "supervisor": "transport_ready",
+    }[source]
+    assert getattr(result, field) is None
+    assert "private adapter details" not in result.model_dump_json()
+
+
+@pytest.mark.parametrize("source", ["session", "privacy", "supervisor"])
+async def test_malformed_source_representation_fails_read(
+    runtime: Runtime, monkeypatch: Any, source: str
+) -> None:
+    await publish(runtime)
+    if source == "session":
+
+        async def malformed(self: Any) -> Any:
+            return object()
+
+        monkeypatch.setattr(CurrentReachySessionChannel, "snapshot", malformed)
+    elif source == "privacy":
+        monkeypatch.setattr(
+            PrivacyAuthorityStore,
+            "state_snapshot",
+            lambda self: PrivacyAuthorityObservation(uuid4(), 1, 1, 0),
+        )
+    else:
+        monkeypatch.setattr(ReachyTransportSupervisorState, "ready", property(lambda self: 1))
+    with pytest.raises((RuntimeError, TypeError, ValueError)):
+        await reader(runtime).reachy(runtime.context)
+
+
+async def test_no_profile_decryption_or_transaction_held_across_channel_reads(
+    runtime: Runtime, monkeypatch: Any
+) -> None:
+    await publish(runtime)
+    original_snapshot = CurrentReachySessionChannel.snapshot
+    original_revalidate = CurrentReachySessionChannel.revalidate
+    active: set[int] = set()
+
+    def begin(conn: Any) -> None:
+        active.add(id(conn))
+
+    def end(conn: Any) -> None:
+        active.discard(id(conn))
+
+    async def snapshot(self: Any) -> Any:
+        assert not active, "SQL transaction spans channel lock await"
+        return await original_snapshot(self)
+
+    async def revalidate(self: Any, token: Any) -> Any:
+        assert not active, "SQL transaction spans channel lock await"
+        return await original_revalidate(self, token)
+
+    def decrypt(*args: Any, **kwargs: Any) -> Any:
+        raise AssertionError("status read must not decrypt identity bodies")
+
+    monkeypatch.setattr(CurrentReachySessionChannel, "snapshot", snapshot)
+    monkeypatch.setattr(CurrentReachySessionChannel, "revalidate", revalidate)
+    monkeypatch.setattr(ProfileCrypto, "open_display_label", decrypt)
+    sa.event.listen(runtime.engine, "begin", begin)
+    sa.event.listen(runtime.engine, "rollback", end)
+    try:
+        assert (await reader(runtime).reachy(runtime.context)).state == "ready"
+        assert (await reader(runtime).access(runtime.context)).access_mode == "loopback"
+    finally:
+        sa.event.remove(runtime.engine, "begin", begin)
+        sa.event.remove(runtime.engine, "rollback", end)
+
+
+async def test_repeated_privacy_close_reopen_fails_closed(runtime: Runtime) -> None:
+    await publish(runtime)
+    privacy = runtime.sources.privacy_authority
+
+    async def cycle() -> None:
+        privacy.close_and_capture()
+        privacy.reopen_after_verified_owner(privacy.observe_closed_for_verified_owner())
+
+    with pytest.raises(RuntimeError, match="owner_reachy_access_unavailable"):
+        await reader(
+            runtime, authority=TransitionAuthority(runtime.authority, cycle, repeat=True)
+        ).reachy(runtime.context)
+
+
+async def test_supervisor_change_retries_and_preserves_closed_privacy(runtime: Runtime) -> None:
+    await publish(runtime)
+    runtime.sources.privacy_authority.close_and_capture()
+
+    async def degrade() -> None:
+        runtime.sources.supervisor.latch_disconnect_degraded(("synthetic",))
+
+    result = await reader(
+        runtime, authority=TransitionAuthority(runtime.authority, degrade)
+    ).reachy(runtime.context)
+    assert result.state == "degraded" and result.privacy_closed is True
+
+
+async def test_terminal_authority_denial_is_not_converted_to_unknown(runtime: Runtime) -> None:
+    class DenyTerminal:
+        calls = 0
+
+        async def require_current_in_uow(self, uow: Any, context: Any, now: datetime) -> Any:
+            result = await runtime.authority.require_current_in_uow(uow, context, now)
+            self.calls += 1
+            if self.calls == 2:
+                raise PermissionError("synthetic terminal revocation")
+            return result
+
+    with pytest.raises(PermissionError):
+        await reader(runtime, authority=DenyTerminal()).reachy(runtime.context)
+
+
+async def test_unknown_revalidation_failure_never_proves_absence(
+    runtime: Runtime, monkeypatch: Any
+) -> None:
+    await publish(runtime)
+
+    async def unavailable(self: Any, token: Any) -> Any:
+        raise RuntimeError("synthetic lock failure")
+
+    monkeypatch.setattr(CurrentReachySessionChannel, "revalidate", unavailable)
+    result = await reader(runtime).reachy(runtime.context)
+    assert result.state == "unavailable"
+    assert result.authenticated_session_available is None
+
+
+@pytest.mark.parametrize("time_change", ["expiry", "backwards", "non_utc"])
+async def test_final_session_await_rechecks_time(
+    runtime: Runtime, monkeypatch: Any, time_change: str
+) -> None:
+    await publish(runtime)
+    original = CurrentReachySessionChannel.revalidate
+
+    async def retime(self: Any, token: Any) -> Any:
+        result = await original(self, token)
+        if time_change == "expiry":
+            runtime.clock.current = runtime.context.principal.idle_expires_at
+        elif time_change == "backwards":
+            runtime.clock.current -= timedelta(seconds=1)
+        else:
+            runtime.clock.current = runtime.clock.current.astimezone(timezone(timedelta(hours=8)))
+        return result
+
+    monkeypatch.setattr(CurrentReachySessionChannel, "revalidate", retime)
+    with pytest.raises(PermissionError):
+        await reader(runtime).reachy(runtime.context)
+
+
+@pytest.mark.parametrize("method", ["reachy", "access"])
+async def test_malformed_context_is_denied_before_sql_or_sources(
+    runtime: Runtime, method: str
+) -> None:
+    malformed = OwnerRequestContext(
+        principal=runtime.context.principal.model_copy(
+            update={
+                "owner_generation": True,
+            }
+        )
+    )
+    runtime.statements.clear()
+    with pytest.raises((ValueError, TypeError)):
+        await getattr(reader(runtime), method)(malformed)
+    assert runtime.statements == []
+
+
+async def test_persisted_revocation_after_snapshot_is_denied(
+    runtime: Runtime, monkeypatch: Any
+) -> None:
+    await publish(runtime)
+    original = CurrentReachySessionChannel.snapshot
+
+    async def revoke(self: Any) -> Any:
+        token = await original(self)
+        with runtime.engine.begin() as conn:
+            conn.exec_driver_sql("UPDATE current_owner_authority SET owner_generation=2")
+        return token
+
+    monkeypatch.setattr(CurrentReachySessionChannel, "snapshot", revoke)
+    with pytest.raises(PermissionError):
+        await reader(runtime).reachy(runtime.context)

## tests/integration/test_owner_reachy_access_http.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/test_owner_reachy_access_http.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_owner_reachy_access_http.py
index e69de29..92516ec 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/test_owner_reachy_access_http.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_owner_reachy_access_http.py
@@ -0,0 +1,158 @@
+from __future__ import annotations
+
+import base64
+import json
+from dataclasses import replace
+from typing import Any
+from uuid import uuid4
+
+import httpx
+import pytest
+from cryptography.hazmat.primitives.asymmetric import ec
+from tuntun_core.api.owner_app import OwnerAppDependencies, create_owner_app
+from tuntun_core.bootstrap.action_memory import build_sqlcipher_action_memory_runtime
+from tuntun_core.bootstrap.container import (
+    build_task1_identity_container,
+    build_task1_sqlcipher_uow_factory,
+)
+from tuntun_core.bootstrap.owner_read_views import build_owner_read_ports
+from tuntun_core.services.auth.owner_passkeys import build_production_owner_auth_ports
+from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
+from tuntun_core.services.budget.evidence import BudgetEvidenceService
+
+from tests.identity_support import task1_test_identity_keys
+from tests.integration.storage import test_owner_profile_mutations as support
+from tests.integration.storage import test_production_owner_passkeys as passkeys
+from tests.security.test_loopback_dpop import _proof
+from tests.unit.api.test_owner_reachy_access_sources import sources
+
+pytestmark = pytest.mark.asyncio
+pytest_plugins = ("tests.integration.storage.conftest",)
+
+
+async def test_authenticated_reachy_access_reads_real_sources_and_denies_revocation(
+    migrated_database: Any,
+) -> None:
+    engine = migrated_database.engine
+    passkey = ec.generate_private_key(ec.SECP256R1())
+    household, owner = passkeys._seed_owner_and_passkey(engine, passkey)
+    with engine.begin() as connection:
+        connection.exec_driver_sql(
+            "UPDATE webauthn_credentials SET rp_id=?,origin=?",
+            (support._HTTP_RP_ID, support._HTTP_ORIGIN),
+        )
+    keys, clock = task1_test_identity_keys(), support.Clock()
+    factory = build_task1_sqlcipher_uow_factory(engine, clock, keys)
+    try:
+        identity = build_task1_identity_container(
+            factory, clock, keys, action_authorities_installed=True
+        )
+        actions = build_sqlcipher_action_memory_runtime(
+            factory,
+            clock,
+            keys,
+            identity_services=identity.identity_services,
+            budget_evidence=BudgetEvidenceService(bytes(range(32)), "synthetic-budget", clock),
+        )
+        auth = build_production_owner_auth_ports(
+            uow_factory=factory,
+            clock=clock,
+            relying_party=WebAuthnRelyingParty(
+                rp_id=support._HTTP_RP_ID, origin=support._HTTP_ORIGIN, rp_name="Tuntun"
+            ),
+            local_authentication=identity.identity_services.authentication,
+            binding_root=keys.action_parameters.root_key,
+            binding_key_id=keys.action_parameters.key_id,
+        )
+        src = sources()
+        await src.current_session.publish(uuid4(), object())
+        src.supervisor.latch_disconnect_degraded(("private synthetic disconnect",))
+        src.privacy_authority.close_and_capture()
+        reads = build_owner_read_ports(
+            household_id=household,
+            async_uow_factory=factory,
+            clock=clock,
+            keys=keys,
+            auth=auth,
+            memory_queries=actions.memory_queries,
+            action_proposals=actions.action_proposals,
+            consents=actions.child_memory_consents,
+            provider_budget_read_sources=support._provider_budget_sources(),
+            reachy_access_read_sources=src,
+        )
+        assert reads.bound_boundary is src.boundary
+        with pytest.raises((TypeError, ValueError)):
+            OwnerAppDependencies(boundary=replace(src.boundary), auth=auth, reads=reads)
+        app = create_owner_app(OwnerAppDependencies(boundary=src.boundary, auth=auth, reads=reads))
+        proof_key = ec.generate_private_key(ec.SECP256R1())
+        async with httpx.AsyncClient(
+            transport=httpx.ASGITransport(app=app, client=("127.0.0.1", 47000)),
+            base_url=support._HTTP_ORIGIN,
+            headers={"Origin": support._HTTP_ORIGIN},
+        ) as client:
+            assert (await client.get("/api/v1/reachy")).status_code == 401
+            options = await client.post("/api/v1/auth/login/passkey/options", json={})
+            assert options.status_code == 200, options.text
+            challenge = json.loads(base64.b64decode(options.json()["public_key_options_json_b64"]))
+            login = await client.post(
+                "/api/v1/auth/login/passkey/verify",
+                json={
+                    "assertion": passkeys._assertion(
+                        private_key=passkey,
+                        challenge=passkeys._unb64url(challenge["challenge"]),
+                        user_handle=passkeys._user_handle(household, owner),
+                        origin=support._HTTP_ORIGIN,
+                        rp_id=support._HTTP_RP_ID,
+                    ).model_dump(mode="json"),
+                    "proof_public_key_p256_jwk_b64": passkeys._proof_public_key_b64(proof_key),
+                },
+            )
+            assert login.status_code == 200, login.text
+            token, nonce = login.json()["loopback_token"], login.json()["proof_nonce"]
+
+            async def signed(path: str) -> httpx.Response:
+                nonlocal nonce
+                response = await client.get(
+                    path,
+                    headers={
+                        "Authorization": f"Tuntun {token}",
+                        "DPoP": _proof(
+                            proof_key,
+                            method="GET",
+                            url=support._HTTP_ORIGIN + path,
+                            body=b"",
+                            token=token,
+                            nonce=nonce,
+                            jti=str(uuid4()),
+                        ),
+                    },
+                )
+                nonce = response.headers.get("dpop-nonce", nonce)
+                assert response.headers["cache-control"] == "no-store"
+                return response
+
+            reachy = await signed("/api/v1/reachy")
+            assert reachy.status_code == 200, reachy.text
+            body = reachy.json()
+            assert body["state"] == "degraded"
+            assert body["transport_configured"] is True
+            assert body["transport_ready"] is False
+            assert body["authenticated_session_available"] is True
+            assert body["privacy_closed"] is True
+            assert "private synthetic disconnect" not in reachy.text
+            access = await signed("/api/v1/access")
+            assert access.status_code == 200, access.text
+            assert access.json() == {
+                "access_mode": "loopback",
+                "lan_https": None,
+                "observed_at": body["observed_at"],
+            }
+            with engine.begin() as connection:
+                connection.exec_driver_sql(
+                    "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
+                    (str(household),),
+                )
+            assert (await signed("/api/v1/reachy")).status_code == 401
+            assert (await signed("/api/v1/access")).status_code == 401
+    finally:
+        await factory.aclose()

## tests/unit/api/test_owner_read_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/unit/api/test_owner_read_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
index 4a5b0b4..189dbab 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/unit/api/test_owner_read_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
@@ -31,20 +31,22 @@ from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthS
 from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
 from tuntun_core.services.budget.catalog import PriceCatalog
 from tuntun_core.services.identity.consent import ConsentService
 from tuntun_core.services.identity.runtime import (
     Task1IdentityKeyBundle,
     Task1IdentityKeyMaterial,
 )
 from tuntun_core.services.providers.defaults import ProviderDefaultsDocumentV1
 from tuntun_core.services.providers.review import RuntimeProviderIdentity
 
+from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources
+
 _NOW = datetime(2026, 9, 20, 8, 0, tzinfo=UTC)
 
 
 class _Clock:
     def now(self) -> datetime:
         return _NOW
 
     def monotonic(self) -> float:
         return _NOW.timestamp()
 
@@ -145,20 +147,21 @@ def test_owner_profile_runtime_requires_real_read_bundle() -> None:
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
+    reachy_access_sources = _reachy_access_sources()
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
@@ -220,33 +223,35 @@ def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
     with pytest.raises(TypeError, match="owner profile composition is incomplete"):
         owner_mutations.build_owner_profile_mutation_runtime(
             household_id=household_id,
             async_uow_factory=factory,
             clock=clock,
             keys=keys,
             action_memory=action_memory,
             authentication=authentication,
             relying_party=relying_party,
             provider_budget_read_sources=provider_budget_sources,
+            reachy_access_read_sources=reachy_access_sources,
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
         provider_budget_read_sources=provider_budget_sources,
+        reachy_access_read_sources=reachy_access_sources,
     )
 
     assert runtime.auth is auth
     assert runtime.auth.login is service
     assert runtime.auth.loopback_proofs is service
     assert runtime.auth.sessions is service
     assert runtime.auth.step_up is service
     assert runtime.auth.credentials is service
     assert runtime.reads is reads
     assert runtime.memory_approvals is locator
@@ -254,20 +259,21 @@ def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
     assert read_calls[0] == {
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "keys": keys,
         "auth": auth,
         "memory_queries": memory_queries,
         "action_proposals": action_proposals,
         "consents": child_memory_consents,
         "provider_budget_read_sources": provider_budget_sources,
+        "reachy_access_read_sources": reachy_access_sources,
     }
     assert len(locator_calls) == 1
     assert locator_calls[0]["consents"] is child_memory_consents
 
 
 @pytest.mark.asyncio
 async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     module = _composition_module()
@@ -275,25 +281,27 @@ async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
     factory = object.__new__(AsyncUnitOfWorkFactory)
     keys = _keys()
     clock = _Clock()
     passkey_calls: list[OwnerRequestContext] = []
     service = _service_with_passkey_spy(passkey_calls)
     auth = _auth(service)
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
     consents = _consents()
     provider_budget_sources = _provider_budget_sources()
+    reachy_access_sources = _reachy_access_sources()
     metadata_captured: dict[str, object] = {}
     backup_captured: dict[str, object] = {}
     memory_captured: dict[str, object] = {}
     consent_captured: dict[str, object] = {}
     provider_budget_captured: dict[str, object] = {}
+    reachy_access_captured: dict[str, object] = {}
     backup_result = object()
 
     class _Metadata:
         def __init__(self, **dependencies: object) -> None:
             metadata_captured.update(dependencies)
 
         async def profile(self, context: OwnerRequestContext, profile_id: UUID) -> object:
             return (context, profile_id)
 
         async def profiles(self, context: OwnerRequestContext, filters: object) -> object:
@@ -334,35 +342,47 @@ async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
     class _ProviderBudget:
         def __init__(self, **dependencies: object) -> None:
             provider_budget_captured.update(dependencies)
 
         async def providers(self, context: OwnerRequestContext) -> object:
             return ("providers", context)
 
         async def budget(self, context: OwnerRequestContext) -> object:
             return ("budget", context)
 
+    class _ReachyAccess:
+        def __init__(self, **dependencies: object) -> None:
+            reachy_access_captured.update(dependencies)
+
+        async def reachy(self, context: OwnerRequestContext) -> object:
+            return ("reachy", context)
+
+        async def access(self, context: OwnerRequestContext) -> object:
+            return ("access", context)
+
+    monkeypatch.setattr(module, "OwnerReachyAccessReader", _ReachyAccess, raising=False)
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
+        reachy_access_read_sources=reachy_access_sources,
     )
 
     assert type(reads) is OwnerReadPorts
     expected_dependencies = {
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "keys": keys,
         "authority": service,
     }
@@ -381,47 +401,55 @@ async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
         "consents": consents,
     }
     assert provider_budget_captured == {
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "authority": service,
         "sources": provider_budget_sources,
     }
     assert reads.memory_reader.__self__ is reads.memory_list_reader.__self__
+    assert reachy_access_captured == {
+        "household_id": household_id,
+        "async_uow_factory": factory,
+        "clock": clock,
+        "authority": service,
+        "sources": reachy_access_sources,
+    }
+    assert reads.bound_boundary is reachy_access_sources.boundary
     context = OwnerRequestContext(principal=_principal(household_id))
     await reads.passkeys(context)
     assert passkey_calls == [context]
     filters = BackupFilter()
     assert await reads.backups(context, filters) == (context, filters, backup_result)
     profile_id = uuid4()
     assert await reads.consents(context, profile_id) == (context, profile_id)
     assert await reads.providers(context) == ("providers", context)
     assert await reads.budget(context) == ("budget", context)
+    assert await reads.reachy(context) == ("reachy", context)
+    assert await reads.access(context) == ("access", context)
 
     wrong_context = OwnerRequestContext(principal=_principal(uuid4()))
     with pytest.raises(PermissionError, match="owner_read_household_mismatch"):
         await reads.passkeys(wrong_context)
     assert passkey_calls == [context]
 
     unsupported_calls = (
         (reads.overview_reader, (context,)),
-        (reads.reachy_reader, (context,)),
         (reads.offline_capability_reader, (context,)),
         (reads.privacy_reader, (context,)),
-        (reads.access_config_reader, (context,)),
         (reads.approval_list_reader, (context, object())),
         (reads.owner_search_reader, (context, object())),
         (reads.search_status_reader, (context,)),
         (reads.audit_list_reader, (context, object())),
     )
-    assert len(unsupported_calls) == 9
+    assert len(unsupported_calls) == 7
     for reader, arguments in unsupported_calls:
         with pytest.raises(PermissionError, match="^owner_read_source_unavailable$"):
             await reader(*arguments)
 
 
 @pytest.mark.parametrize(
     "replacement",
     [
         OwnerAuthPorts(login=None, loopback_proofs=None, sessions=None),
         OwnerAuthPorts(
@@ -453,20 +481,21 @@ def test_owner_read_builder_rejects_incomplete_authority_before_source(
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
+            reachy_access_read_sources=_reachy_access_sources(),
         )
     assert source_calls == []
 
 
 def test_owner_read_builder_rejects_split_authority_before_source(
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     module = _composition_module()
     service = _service_with_passkey_spy([])
     other = _service_with_passkey_spy([])
@@ -492,32 +521,34 @@ def test_owner_read_builder_rejects_split_authority_before_source(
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
+            reachy_access_read_sources=_reachy_access_sources(),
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
+        "reachy_access_read_sources",
     ):
         assert name in parameters
         assert parameters[name].kind is inspect.Parameter.KEYWORD_ONLY
         assert parameters[name].default is inspect.Parameter.empty
 
     household_id = uuid4()
     factory = object.__new__(AsyncUnitOfWorkFactory)
     keys = _keys()
     service = _service_with_passkey_spy([])
     auth = _auth(service)
@@ -537,47 +568,51 @@ def test_owner_read_builder_requires_exact_runtime_dependencies() -> None:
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
+            reachy_access_read_sources=_reachy_access_sources(),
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
+            reachy_access_read_sources=_reachy_access_sources(),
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
+            reachy_access_read_sources=_reachy_access_sources(),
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
+            reachy_access_read_sources=_reachy_access_sources(),
         )

## tests/unit/api/test_owner_profile_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/unit/api/test_owner_profile_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_profile_composition.py
index 2fa26ec..46e4190 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/unit/api/test_owner_profile_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_profile_composition.py
@@ -10,37 +10,47 @@ from tuntun_core.bootstrap.owner_mutations import build_owner_profile_mutation_r
 
 def test_owner_profile_composition_requires_provider_budget_sources_keyword() -> None:
     parameter = inspect.signature(build_owner_profile_mutation_runtime).parameters[
         "provider_budget_read_sources"
     ]
 
     assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
     assert parameter.default is inspect.Parameter.empty
 
 
+def test_owner_profile_composition_requires_reachy_access_sources_keyword() -> None:
+    parameter = inspect.signature(build_owner_profile_mutation_runtime).parameters[
+        "reachy_access_read_sources"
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
+            reachy_access_read_sources=SimpleNamespace(),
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
+            reachy_access_read_sources=SimpleNamespace(),
         )

## tests/integration/storage/test_owner_read_runtime.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/storage/test_owner_read_runtime.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_read_runtime.py
index 2f1a479..a9bf133 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/storage/test_owner_read_runtime.py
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
+from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources
 
 pytestmark = pytest.mark.asyncio
 
 
 class _UnavailableRuntimeIdentities:
     def require_current(self, provider: str) -> RuntimeProviderIdentity:
         del provider
         raise RuntimeError("synthetic runtime identity unavailable")
 
 
@@ -171,21 +172,20 @@ async def test_direct_passkey_read_rejects_changed_revoked_or_expired_authority(
     try:
         with pytest.raises(PermissionError):
             await service.passkeys(context)
     finally:
         await factory.aclose()
 
 
 async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
     migrated_database: Any,
 ) -> None:
-    from tuntun_core.api.middleware import OwnerApiBoundaryConfig
     from tuntun_core.api.owner_app import OwnerAppDependencies, create_owner_app
     from tuntun_core.bootstrap.action_memory import (
         build_sqlcipher_action_memory_runtime,
         build_sqlcipher_lifecycle_external_action_provider,
         install_lifecycle_external_action_provider,
     )
     from tuntun_core.bootstrap.container import (
         build_task1_identity_container,
         build_task1_sqlcipher_uow_factory,
     )
@@ -342,20 +342,21 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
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
+            reachy_access_read_sources=_reachy_access_sources(),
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
@@ -513,41 +514,35 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
         assert profile_result.display_label == profile_label
         assert enrollment_result.profile_id == profile_id
         assert {item.profile_id for item in profile_list_result.profiles} == {
             owner_id,
             profile_id,
             child_id,
         }
 
         unsupported_calls = (
             (runtime.reads.overview_reader, (context,)),
-            (runtime.reads.reachy_reader, (context,)),
             (runtime.reads.offline_capability_reader, (context,)),
             (runtime.reads.privacy_reader, (context,)),
-            (runtime.reads.access_config_reader, (context,)),
             (runtime.reads.approval_list_reader, (context, object())),
             (runtime.reads.owner_search_reader, (context, object())),
             (runtime.reads.search_status_reader, (context,)),
             (runtime.reads.audit_list_reader, (context, object())),
         )
-        assert len(unsupported_calls) == 9
+        assert len(unsupported_calls) == 7
         for reader, arguments in unsupported_calls:
             with pytest.raises(PermissionError, match="^owner_read_source_unavailable$"):
                 await reader(*arguments)
 
         app = create_owner_app(
             OwnerAppDependencies(
-                boundary=OwnerApiBoundaryConfig(
-                    access_mode="loopback",
-                    allowed_host="127.0.0.1:8787",
-                    allowed_origin=mutation_support._HTTP_ORIGIN,
-                ),
+                boundary=runtime.reads.bound_boundary,
                 auth=runtime.auth,
                 reads=runtime.reads,
                 profile_mutations=runtime.profile_mutations,
                 downloads=runtime.downloads,
             )
         )
         proof_key = ec.generate_private_key(ec.SECP256R1())
         transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 47000))
         async with httpx.AsyncClient(
             transport=transport,

## tests/integration/storage/test_owner_profile_results.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/storage/test_owner_profile_results.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_results.py
index f57c4bc..9d08b99 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/storage/test_owner_profile_results.py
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
+from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources
 
 
 class Clock(passkeys._MutableClock):
     def monotonic(self) -> float:
         return self.now().timestamp()
 
 
 class _UnavailableRuntimeIdentities:
     def require_current(self, provider: str) -> RuntimeProviderIdentity:
         del provider
@@ -149,20 +150,21 @@ async def exported(migrated_database: Any) -> AsyncIterator[ExportHarness]:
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
+            reachy_access_read_sources=_reachy_access_sources(),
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

## tests/integration/storage/test_owner_profile_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/storage/test_owner_profile_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_profile_mutations.py
index 0f35e30..a26efd6 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/storage/test_owner_profile_mutations.py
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
+from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources
 
 _HTTP_ORIGIN = "http://127.0.0.1:8787"
 _HTTP_RP_ID = "127.0.0.1"
 
 
 class Clock(passkeys._Clock):
     def monotonic(self) -> float:
         return self.now().timestamp()
 
 
@@ -162,20 +163,21 @@ async def test_owner_profile_lifecycle_uses_real_admin_session_without_conversat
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
+            reachy_access_read_sources=_reachy_access_sources(),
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

## tests/integration/storage/test_owner_memory_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/storage/test_owner_memory_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_memory_mutations.py
index 2548dae..fee9ce2 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/storage/test_owner_memory_mutations.py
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
+from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources
 
 
 @dataclass
 class OwnerMemoryHarness:
     database: Any
     private_key: Any
     context: Any
     child_id: Any
     keys: Any
     clock: Any
@@ -175,20 +176,21 @@ async def _owner_memory_runtime(database, profile_class="k2"):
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
+            reachy_access_read_sources=_reachy_access_sources(),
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

## tests/integration/test_owner_provider_budget_http.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/test_owner_provider_budget_http.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_owner_provider_budget_http.py
index 65c87ac..73c6046 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/test_owner_provider_budget_http.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_owner_provider_budget_http.py
@@ -8,21 +8,20 @@ from typing import Any, cast
 from uuid import uuid4
 
 import httpx
 import pytest
 from cryptography.hazmat.primitives.asymmetric import ec
 from tuntun_core.adapters.sqlcipher.cloud_activation_evidence import (
     SqlCloudActivationEvidenceStore,
 )
 from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
 from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
-from tuntun_core.api.middleware import OwnerApiBoundaryConfig
 from tuntun_core.api.owner_app import OwnerAppDependencies, create_owner_app
 from tuntun_core.bootstrap.action_memory import (
     build_sqlcipher_action_memory_runtime,
     build_sqlcipher_lifecycle_external_action_provider,
     install_lifecycle_external_action_provider,
 )
 from tuntun_core.bootstrap.container import (
     build_task1_identity_container,
     build_task1_sqlcipher_uow_factory,
 )
@@ -51,20 +50,21 @@ from tests.identity_support import task1_test_identity_keys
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
+from tests.unit.api.test_owner_reachy_access_sources import sources as _reachy_access_sources
 
 pytestmark = pytest.mark.asyncio
 pytest_plugins = ("tests.integration.storage.conftest",)
 
 
 async def _sources(
     *,
     engine: Any,
     factory: Any,
     clock: Any,
@@ -214,43 +214,40 @@ async def test_authenticated_provider_budget_reads_expose_real_evidence_and_deny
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
+            reachy_access_read_sources=_reachy_access_sources(),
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
         )
         provider_support._seed_reservation(
             cast(Any, reservation_runtime),
             state="reserved",
             amount=50_000_000,
         )
         app = create_owner_app(
             OwnerAppDependencies(
-                boundary=OwnerApiBoundaryConfig(
-                    access_mode="loopback",
-                    allowed_host="127.0.0.1:8787",
-                    allowed_origin=mutation_support._HTTP_ORIGIN,
-                ),
+                boundary=runtime.reads.bound_boundary,
                 auth=runtime.auth,
                 reads=runtime.reads,
                 profile_mutations=runtime.profile_mutations,
                 downloads=runtime.downloads,
             )
         )
         proof_key = ec.generate_private_key(ec.SECP256R1())
         transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 47000))
         async with httpx.AsyncClient(
             transport=transport,

## tests/integration/reachy/test_production_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/reachy/test_production_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/reachy/test_production_composition.py
index 2dfdd63..c38b67c 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/reachy/test_production_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/reachy/test_production_composition.py
@@ -1046,20 +1046,32 @@ def test_production_container_builds_one_shared_core_transport_composition(
         clock=route_clock,
         catalog=catalog,
         runtime_provider_identities=runtime_provider_identities,
         budget_evidence=budget_evidence,
     )
     try:
         state = production.reachy_transport_supervisor
         safety = production.disconnect_safety
         current = production.current_reachy_session
 
+        from tests.unit.api.test_owner_reachy_access_sources import boundary
+
+        config = boundary()
+        assert callable(getattr(production, "owner_reachy_access_read_sources", None)), (
+            "production-owned Reachy/access source composition required"
+        )
+        owner_sources = production.owner_reachy_access_read_sources(config)
+        assert owner_sources.boundary is config
+        assert owner_sources.supervisor is state
+        assert owner_sources.current_session is current
+        assert owner_sources.privacy_authority is None
+
         assert production.readiness_dependencies.count(state) == 1
         assert production.readiness_dependencies.count(current) == 1
         assert production.readiness_dependencies.count(production.budget_lifecycle) == 1
         assert production.reachy_wss_server._readiness is state
         assert production.reachy_wss_server._sessions is current
         assert current.safety is safety
         assert type(production.authenticated_reachy_control) is AuthenticatedControlClient
         assert production.authenticated_reachy_control._channel is current
         assert type(production.reachy_gateway) is ReachyGateway
         assert production.reachy_gateway._control is production.authenticated_reachy_control
