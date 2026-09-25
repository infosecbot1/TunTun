# owner-consent-reader incremental review task-3-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/adapters/sqlcipher/owner_consent_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_consent_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_consent_views.py
index e69de29..6cafbd5 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_consent_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_consent_views.py
@@ -0,0 +1,270 @@
+"""Rollback-only current-owner consent status projections."""
+
+from __future__ import annotations
+
+from datetime import UTC, datetime, timedelta
+from typing import cast
+from uuid import UUID
+
+from sqlalchemy.exc import SQLAlchemyError
+from tuntun_contracts.policy import AdminSessionPrincipal
+from tuntun_contracts.ports import ClockPort
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.api.profile_consent_dtos import ConsentListState, ConsentListView, ConsentView
+from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt, Profile, ProfileClass
+from tuntun_core.services.identity.consent import (
+    ConsentDenied,
+    ConsentLatestAssessment,
+    ConsentService,
+    applicable_consent_purposes,
+)
+from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
+
+from .async_unit_of_work import AsyncUnitOfWork, AsyncUnitOfWorkFactory
+from .owner_metadata_views import OwnerMetadataAuthority
+
+_UNAVAILABLE = "owner_consent_read_unavailable"
+_MAX_INTEGER = 2**53 - 1
+
+_PURPOSE_LABELS: dict[ConsentPurpose, str] = {
+    ConsentPurpose.FACE: "Face recognition",
+    ConsentPurpose.VOICE: "Voice recognition",
+    ConsentPurpose.PERSONALIZATION: "Personalization",
+    ConsentPurpose.CLOUD_STT: "Cloud speech recognition",
+    ConsentPurpose.CLOUD_REASONING: "Cloud reasoning",
+    ConsentPurpose.CLOUD_TTS: "Cloud speech output",
+    ConsentPurpose.WEB_SEARCH: "Web search",
+    ConsentPurpose.CHILD_DURABLE_MEMORY: "Child durable memory",
+    ConsentPurpose.PRIVATE_BETA_CHILD_TRIAL: "Private-beta child trial",
+}
+_STATE_SENTENCES: dict[ConsentListState, str] = {
+    "granted": "Consent is current",
+    "revoked": "Consent was revoked",
+    "expired": "Consent has expired",
+    "missing": "No consent decision is recorded",
+    "not_yet_valid": "Consent is not yet valid",
+    "authority_changed": "Guardian authority has changed",
+}
+
+
+def _utc(value: datetime) -> datetime:
+    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() != timedelta(0):
+        raise ValueError("owner consent read requires exact UTC time")
+    return value.astimezone(UTC)
+
+
+def _earliest(values: tuple[datetime | None, ...]) -> datetime | None:
+    present = tuple(value for value in values if value is not None)
+    return min(present) if present else None
+
+
+class SqlOwnerConsentReader:
+    def __init__(
+        self,
+        *,
+        household_id: UUID,
+        async_uow_factory: AsyncUnitOfWorkFactory,
+        clock: ClockPort,
+        authority: OwnerMetadataAuthority,
+        consents: ConsentService,
+    ) -> None:
+        if (
+            type(household_id) is not UUID
+            or type(async_uow_factory) is not AsyncUnitOfWorkFactory
+            or not isinstance(clock, ClockPort)
+            or not callable(getattr(authority, "require_current_in_uow", None))
+            or type(consents) is not ConsentService
+        ):
+            raise TypeError("owner consent composition is incomplete")
+        self._household_id = household_id
+        self._factory = async_uow_factory
+        self._clock = clock
+        self._authority = authority
+        self._consents = consents
+
+    def _now(self) -> datetime:
+        return _utc(self._clock.now())
+
+    def _context(self, context: OwnerRequestContext) -> None:
+        if (
+            type(context) is not OwnerRequestContext
+            or type(context.principal) is not AdminSessionPrincipal
+        ):
+            raise TypeError("owner consent read requires exact owner context")
+        principal = context.principal
+        validated = AdminSessionPrincipal.model_validate(
+            principal.model_dump(mode="python", warnings=False),
+            strict=True,
+        )
+        if (
+            set(principal.__dict__) != set(AdminSessionPrincipal.model_fields)
+            or type(validated) is not AdminSessionPrincipal
+            or validated != principal
+        ):
+            raise ValueError("owner consent principal representation changed")
+        OwnerRequestContext(
+            principal=principal,
+            lan_origin_generation=context.lan_origin_generation,
+        )
+        for value in (
+            principal.admin_session_id,
+            principal.household_id,
+            principal.subject_id,
+        ):
+            if type(value) is not UUID:
+                raise TypeError("owner consent principal UUID must be exact")
+        for generation in (
+            principal.owner_generation,
+            principal.profile_version,
+            principal.session_version,
+        ):
+            if type(generation) is not int or not 1 <= generation <= _MAX_INTEGER:
+                raise ValueError("owner consent principal version must be exact and bounded")
+        for timestamp in (
+            principal.authenticated_at,
+            principal.idle_expires_at,
+            principal.absolute_expires_at,
+        ):
+            _utc(timestamp)
+        if principal.household_id != self._household_id:
+            raise PermissionError(_UNAVAILABLE)
+
+    def _window(self, context: OwnerRequestContext, now: datetime) -> None:
+        self._context(context)
+        principal = context.principal
+        if not (
+            principal.authenticated_at
+            <= now
+            < min(principal.idle_expires_at, principal.absolute_expires_at)
+        ):
+            raise PermissionError(_UNAVAILABLE)
+
+    async def _authorize(
+        self,
+        uow: AsyncUnitOfWork,
+        context: OwnerRequestContext,
+        now: datetime,
+    ) -> None:
+        self._window(context, now)
+        current = await self._authority.require_current_in_uow(uow, context, now)
+        self._context(current)
+        if current != context:
+            raise PermissionError(_UNAVAILABLE)
+
+    def _profile(self, profile: Profile, profile_id: UUID) -> ProfileClass:
+        if type(profile) is not Profile or profile.id != profile_id:
+            raise PermissionError(_UNAVAILABLE)
+        if profile.household_id != self._household_id:
+            raise PermissionError(_UNAVAILABLE)
+        if type(profile.profile_class) is not ProfileClass:
+            raise TypeError("owner consent profile class must be exact")
+        if not profile.active or profile.revoked_at is not None:
+            raise PermissionError(_UNAVAILABLE)
+        return profile.profile_class
+
+    def _view(
+        self,
+        purpose: ConsentPurpose,
+        assessment: ConsentLatestAssessment,
+        observed_at: datetime,
+    ) -> ConsentView:
+        if type(assessment) is not ConsentLatestAssessment:
+            raise TypeError("owner consent assessment must be exact")
+        assessment.__post_init__()
+        if assessment.observed_at != observed_at:
+            raise PermissionError(_UNAVAILABLE)
+        state: ConsentListState = assessment.state
+        receipt = assessment.latest_receipt
+        if receipt is not None and (
+            type(receipt) is not ConsentReceipt
+            or receipt.household_id != self._household_id
+            or receipt.purpose is not purpose
+        ):
+            raise PermissionError(_UNAVAILABLE)
+        granted_at = None
+        expires_at = None
+        updated_at = None
+        if receipt is not None:
+            updated_at = receipt.created_at
+            if receipt.granted:
+                granted_at = receipt.created_at
+                expires_at = receipt.expires_at
+        return ConsentView(
+            purpose=purpose,
+            state=state,
+            display_text=f"{_PURPOSE_LABELS[purpose]}: {_STATE_SENTENCES[state]}.",
+            granted_at=granted_at,
+            expires_at=expires_at,
+            updated_at=updated_at,
+        )
+
+    async def consents(
+        self,
+        context: OwnerRequestContext,
+        profile_id: UUID,
+    ) -> ConsentListView:
+        self._context(context)
+        if type(profile_id) is not UUID:
+            raise TypeError("profile ID must be exact UUID")
+        try:
+            async with self._factory() as uow:
+                identity_uow = cast(IdentityUnitOfWork, uow)
+                authorization_time = self._now()
+                await self._authorize(uow, context, authorization_time)
+                profile = await identity_uow.profiles.get_scoped(
+                    self._household_id,
+                    profile_id,
+                )
+                profile_class = self._profile(profile, profile_id)
+                observed_at = self._now()
+                if observed_at < authorization_time:
+                    raise PermissionError(_UNAVAILABLE)
+                purposes = applicable_consent_purposes(profile_class)
+                collected: list[ConsentLatestAssessment] = []
+                for purpose in purposes:
+                    collected.append(
+                        await self._consents.assess_latest_in_uow(
+                            identity_uow,
+                            profile_id,
+                            purpose,
+                            observed_at,
+                        )
+                    )
+                assessments = tuple(collected)
+                rows = tuple(
+                    self._view(purpose, assessment, observed_at)
+                    for purpose, assessment in zip(
+                        purposes,
+                        assessments,
+                        strict=True,
+                    )
+                )
+                result = ConsentListView(profile_id=profile_id, consents=rows)
+                terminal_authority_time = self._now()
+                await self._authorize(uow, context, terminal_authority_time)
+                publication_time = self._now()
+                self._window(context, publication_time)
+                if (
+                    terminal_authority_time < observed_at
+                    or publication_time < terminal_authority_time
+                ):
+                    raise PermissionError(_UNAVAILABLE)
+                boundary = _earliest(tuple(assessment.next_change_at for assessment in assessments))
+                if boundary is not None and boundary <= publication_time:
+                    raise PermissionError(_UNAVAILABLE)
+                await uow.rollback()
+            return result
+        except PermissionError:
+            raise
+        except (
+            ConsentDenied,
+            KeyError,
+            OverflowError,
+            SQLAlchemyError,
+            TypeError,
+            ValueError,
+        ) as error:
+            raise PermissionError(_UNAVAILABLE) from error
+
+
+__all__ = ("SqlOwnerConsentReader",)

## apps/core/src/tuntun_core/bootstrap/owner_read_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/core/src/tuntun_core/bootstrap/owner_read_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
index 7d8d0ca..9deaee7 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_read_views.py
@@ -1,49 +1,53 @@
 from __future__ import annotations
 
 from typing import Never
 from uuid import UUID
 
 from tuntun_contracts.ports import ClockPort
 from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
 from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
 from tuntun_core.adapters.sqlcipher.owner_backup_views import SqlOwnerBackupReader
+from tuntun_core.adapters.sqlcipher.owner_consent_views import SqlOwnerConsentReader
 from tuntun_core.adapters.sqlcipher.owner_memory_views import SqlOwnerMemoryReader
 from tuntun_core.adapters.sqlcipher.owner_metadata_views import SqlOwnerMetadataReader
 from tuntun_core.api.auth_dtos import PasskeyListView
 from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
 from tuntun_core.api.owner_reads import OwnerReadPorts
 from tuntun_core.services.actions.proposals import ActionProposalService
 from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
+from tuntun_core.services.identity.consent import ConsentService
 from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
 
 
 def build_owner_read_ports(
     *,
     household_id: UUID,
     async_uow_factory: AsyncUnitOfWorkFactory,
     clock: ClockPort,
     keys: Task1IdentityKeyBundle,
     auth: OwnerAuthPorts,
     memory_queries: LocalMemoryQueryService,
     action_proposals: ActionProposalService,
+    consents: ConsentService,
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
+        or type(consents) is not ConsentService
     ):
         raise TypeError("owner read composition is incomplete")
     service = auth.sessions
     if type(service) is not ProductionOwnerPasskeyAuthService or any(
         slot is not service
         for slot in (auth.login, auth.loopback_proofs, auth.step_up, auth.credentials)
     ):
         raise TypeError("owner read composition authority is incomplete")
 
     metadata = SqlOwnerMetadataReader(
@@ -62,20 +66,27 @@ def build_owner_read_ports(
     )
     memories = SqlOwnerMemoryReader(
         household_id=household_id,
         async_uow_factory=async_uow_factory,
         clock=clock,
         keys=keys,
         authority=service,
         memory_queries=memory_queries,
         action_proposals=action_proposals,
     )
+    consent_reader = SqlOwnerConsentReader(
+        household_id=household_id,
+        async_uow_factory=async_uow_factory,
+        clock=clock,
+        authority=service,
+        consents=consents,
+    )
 
     async def passkeys(context: OwnerRequestContext) -> PasskeyListView:
         if type(context) is not OwnerRequestContext or (
             context.principal.household_id != household_id
         ):
             raise PermissionError("owner_read_household_mismatch")
         return await service.passkeys(context)
 
     async def unavailable(*args: object) -> Never:
         del args
@@ -84,21 +95,21 @@ def build_owner_read_ports(
     return OwnerReadPorts(
         overview_reader=unavailable,
         provider_list_reader=unavailable,
         budget_reader=unavailable,
         reachy_reader=unavailable,
         offline_capability_reader=unavailable,
         privacy_reader=unavailable,
         access_config_reader=unavailable,
         passkey_list_reader=passkeys,
         profile_reader=metadata.profile,
-        consent_list_reader=unavailable,
+        consent_list_reader=consent_reader.consents,
         enrollment_reader=metadata.enrollment,
         memory_reader=memories.memory,
         backup_list_reader=backups.backups,
         profile_list_reader=metadata.profiles,
         memory_list_reader=memories.memories,
         approval_list_reader=unavailable,
         owner_search_reader=unavailable,
         search_status_reader=unavailable,
         audit_list_reader=unavailable,
     )

## apps/core/src/tuntun_core/bootstrap/owner_mutations.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/core/src/tuntun_core/bootstrap/owner_mutations.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
index 433fb3c..821a201 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/bootstrap/owner_mutations.py
@@ -24,20 +24,21 @@ from tuntun_core.bootstrap.action_memory import (
     require_lifecycle_external_action_provider_ready,
 )
 from tuntun_core.bootstrap.owner_read_views import build_owner_read_ports
 from tuntun_core.services.actions.executor import ActionMutationCoordinatorPort
 from tuntun_core.services.auth.local import LocalAuthenticationService
 from tuntun_core.services.auth.owner_passkeys import (
     ProductionOwnerPasskeyAuthService,
     build_production_owner_auth_ports,
 )
 from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
+from tuntun_core.services.identity.consent import ConsentService
 from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle
 from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope
 
 
 @dataclass(frozen=True, slots=True)
 class OwnerProfileMutationRuntime:
     auth: OwnerAuthPorts
     reads: OwnerReadPorts
     mutations: MutationCoordinator
     profile_mutations: OwnerProfileMutationPorts
@@ -78,20 +79,21 @@ def build_owner_profile_mutation_runtime(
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
+        or type(action_memory.child_memory_consents) is not ConsentService
         or type(authentication) is not LocalAuthenticationService
         or type(relying_party) is not WebAuthnRelyingParty
     ):
         raise TypeError("owner profile composition is incomplete")
     require_lifecycle_external_action_provider_ready(action_memory.action_provider_registry)
     ports = build_production_owner_auth_ports(
         uow_factory=async_uow_factory,
         clock=clock,
         relying_party=relying_party,
         local_authentication=authentication,
@@ -104,20 +106,21 @@ def build_owner_profile_mutation_runtime(
     ):
         raise TypeError("owner profile composition authority is incomplete")
     reads = build_owner_read_ports(
         household_id=household_id,
         async_uow_factory=async_uow_factory,
         clock=clock,
         keys=keys,
         auth=ports,
         memory_queries=action_memory.memory_queries,
         action_proposals=action_memory.action_proposals,
+        consents=action_memory.child_memory_consents,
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

## apps/core/src/tuntun_core/api/owner_reads.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/core/src/tuntun_core/api/owner_reads.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_reads.py
index dfdd8d4..6689b41 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/core/src/tuntun_core/api/owner_reads.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_reads.py
@@ -36,20 +36,21 @@ from tuntun_core.api.owner_admin_dtos import (
     ApprovalFilter,
     ApprovalListView,
     BudgetView,
     OwnerSearchFilter,
     OwnerSearchView,
     ProviderListView,
 )
 from tuntun_core.api.owner_auth import OwnerRequestContext, revalidate_owner_request_context
 from tuntun_core.api.profile_consent_dtos import (
     ConsentListView,
+    ConsentView,
     OverviewView,
     ProfileFilter,
     ProfileListView,
     ProfileView,
 )
 from tuntun_core.api.search_dtos import SearchStatusV1
 
 _CANONICAL_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
 _RFC3339_QUERY = re.compile(
     r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
@@ -315,20 +316,59 @@ async def require_exact_owner_argument_read_model[ReadArgument, OwnerReadModel:
     try:
         bound_argument = result_argument(result)
     except Exception as error:
         raise owner_read_unavailable() from error
     if type(bound_argument) is not type(argument) or bound_argument != argument:
         raise owner_read_unavailable()
     await revalidate_owner_request_context(request, context)
     return result
 
 
+async def require_exact_owner_consent_read(
+    request: Request,
+    reader: ConsentListReader,
+    context: OwnerRequestContext,
+    profile_id: UUID,
+) -> ConsentListView:
+    try:
+        result = await reader(context, profile_id)
+        if type(result) is not ConsentListView:
+            raise TypeError("exact consent list required")
+        if set(result.__dict__) != set(ConsentListView.model_fields):
+            raise ValueError("exact consent list fields required")
+        if type(result.profile_id) is not UUID or result.profile_id != profile_id:
+            raise ValueError("consent list profile mismatch")
+        if type(result.consents) is not tuple or any(
+            type(item) is not ConsentView for item in result.consents
+        ):
+            raise TypeError("exact consent tuple required")
+        if any(set(item.__dict__) != set(ConsentView.model_fields) for item in result.consents):
+            raise ValueError("exact consent item fields required")
+        rebuilt = ConsentListView.model_validate(
+            result.model_dump(mode="python", warnings="error"),
+            strict=True,
+        )
+        exact_result = type(rebuilt) is ConsentListView and rebuilt == result
+        if (
+            not exact_result
+            or type(rebuilt.profile_id) is not UUID
+            or rebuilt.profile_id != profile_id
+            or type(rebuilt.consents) is not tuple
+            or any(type(item) is not ConsentView for item in rebuilt.consents)
+        ):
+            raise ValueError("consent result reconstruction changed")
+    except Exception as error:
+        raise owner_read_unavailable() from error
+    await revalidate_owner_request_context(request, context)
+    return rebuilt
+
+
 async def require_exact_owner_memory_read(
     request: Request,
     reader: MemoryReader,
     context: OwnerRequestContext,
     memory_handle: str,
 ) -> MemoryView:
     try:
         result = await reader(context, memory_handle)
     except Exception as error:
         raise owner_read_unavailable() from error
@@ -443,15 +483,16 @@ __all__ = (
     "ProfileReader",
     "ProfileListReader",
     "ProviderListReader",
     "ReachyReader",
     "SearchStatusReader",
     "owner_read_ports_from_request",
     "owner_read_request_invalid",
     "owner_read_unavailable",
     "reject_owner_read_request_authority",
     "require_exact_owner_argument_read_model",
+    "require_exact_owner_consent_read",
     "require_exact_owner_filter_query",
     "require_exact_owner_filtered_read_model",
     "require_exact_owner_memory_read",
     "require_exact_owner_read_model",
 )

## apps/core/src/tuntun_core/api/routes/owner_reads.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/core/src/tuntun_core/api/routes/owner_reads.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/routes/owner_reads.py
index bb26f8f..a11dd99 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/apps/core/src/tuntun_core/api/routes/owner_reads.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/routes/owner_reads.py
@@ -41,20 +41,21 @@ from tuntun_core.api.owner_auth import (
     OwnerRequestContext,
     owner_context,
     revalidate_owner_request_context,
 )
 from tuntun_core.api.owner_reads import (
     CanonicalUuidPath,
     OpaqueMemoryHandlePath,
     owner_read_ports_from_request,
     reject_owner_read_request_authority,
     require_exact_owner_argument_read_model,
+    require_exact_owner_consent_read,
     require_exact_owner_filter_query,
     require_exact_owner_filtered_read_model,
     require_exact_owner_memory_read,
     require_exact_owner_read_model,
 )
 from tuntun_core.api.profile_consent_dtos import (
     ConsentListView,
     OverviewView,
     ProfileFilter,
     ProfileListView,
@@ -233,27 +234,25 @@ def register_owner_read_routes(app: FastAPI) -> None:
             lambda result: result.profile_id,
         )
 
     async def consents(
         profile_id: CanonicalUuidPath,
         request: Request,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
     ) -> ConsentListView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
-        return await require_exact_owner_argument_read_model(
+        return await require_exact_owner_consent_read(
             request,
             ports.consents,
             context,
             profile_id,
-            ConsentListView,
-            lambda result: result.profile_id,
         )
 
     async def enrollment(
         enrollment_id: CanonicalUuidPath,
         request: Request,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
     ) -> EnrollmentView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
         return await require_exact_owner_argument_read_model(

## tests/integration/storage/test_owner_consent_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/tests/integration/storage/test_owner_consent_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_consent_views.py
index e69de29..61cb7de 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/tests/integration/storage/test_owner_consent_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_consent_views.py
@@ -0,0 +1,643 @@
+from __future__ import annotations
+
+import importlib
+import importlib.util
+from datetime import timedelta
+from typing import Any
+from uuid import uuid4
+
+import pytest
+from tuntun_contracts.policy import AdminSessionPrincipal
+from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.bootstrap.container import build_task1_identity_container
+from tuntun_core.domain.profile import ConsentPurpose, ConsentReceipt
+from tuntun_core.services.identity.consent import (
+    ConsentDenied,
+    ConsentService,
+    _subject_consent_receipt_fields,
+)
+from tuntun_core.services.identity.runtime import HmacReceiptSigner
+from tuntun_core.services.storage_time import utc_storage
+
+from tests.integration.storage import test_owner_metadata_views as metadata_support
+
+pytestmark = pytest.mark.asyncio
+metadata_runtime = metadata_support.runtime
+_COMMON = ("face", "voice", "personalization", "cloud_stt", "cloud_reasoning", "cloud_tts")
+
+
+def _service(rt: Any) -> Any:
+    return build_task1_identity_container(rt.factory, rt.clock, rt.keys).identity_services.consents
+
+
+def _reader(rt: Any, **overrides: Any) -> Any:
+    module = "tuntun_core.adapters.sqlcipher.owner_consent_views"
+    assert importlib.util.find_spec(module) is not None, "real owner consent reader is required"
+    consents = overrides.pop("consents", None)
+    values = {
+        "household_id": rt.household,
+        "async_uow_factory": rt.factory,
+        "clock": rt.clock,
+        "authority": rt.service,
+        "consents": _service(rt) if consents is None else consents,
+    }
+    return importlib.import_module(module).SqlOwnerConsentReader(**{**values, **overrides})
+
+
+def _receipt(rt: Any, subject: Any, *, child: bool = False, **changes: Any) -> ConsentReceipt:
+    now = rt.clock.now()
+    fields = {
+        "household_id": rt.household,
+        "subject_id": subject,
+        "actor_id": rt.owner if child else subject,
+        "guardian_id": rt.owner if child else None,
+        "guardian_generation": 1 if child else None,
+        "purpose": ConsentPurpose.FACE,
+        "granted": True,
+        "policy_version": "phase1-v1",
+        "disclosure_version": "phase1-disclosure-v1",
+        "created_at": now - timedelta(minutes=1),
+        "expires_at": now + timedelta(days=1),
+    }
+    fields.update(changes)
+    signer = HmacReceiptSigner(rt.keys.receipt.root_key, key_id=rt.keys.receipt.key_id)
+    key_id, signature = signer.sign_fields(
+        "subject_consent_receipt", _subject_consent_receipt_fields(**fields)
+    )
+    receipt = ConsentReceipt(id=uuid4(), commitment_key_id=key_id, receipt_hmac=signature, **fields)
+    with rt.engine.begin() as tx:
+        tx.exec_driver_sql(
+            "INSERT INTO consent_receipts "
+            "(id,household_id,subject_id,actor_id,guardian_id,guardian_generation,purpose,"
+            "granted,policy_version,disclosure_version,commitment_key_id,receipt_hmac,"
+            "created_at,expires_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
+            (
+                str(receipt.id),
+                str(receipt.household_id),
+                str(receipt.subject_id),
+                str(receipt.actor_id),
+                None if receipt.guardian_id is None else str(receipt.guardian_id),
+                receipt.guardian_generation,
+                receipt.purpose.value,
+                int(receipt.granted),
+                receipt.policy_version,
+                receipt.disclosure_version,
+                receipt.commitment_key_id,
+                receipt.receipt_hmac,
+                utc_storage(receipt.created_at),
+                None if receipt.expires_at is None else utc_storage(receipt.expires_at),
+            ),
+        )
+    return receipt
+
+
+async def test_real_consent_fixture_authenticates_without_current_pointer(
+    metadata_runtime: Any,
+) -> None:
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt, "k2")
+    receipt = _receipt(rt, subject, child=True)
+    service = _service(rt)
+    async with rt.factory() as uow:
+        current = await service.require_current_in_uow(
+            uow, subject, ConsentPurpose.FACE, rt.clock.now()
+        )
+        assert current == receipt
+        assert (await uow.profiles.get(subject)).current_consent_receipt_ids == ()
+        await uow.rollback()
+
+
+@pytest.mark.parametrize(
+    ("case", "expected"),
+    (
+        ("missing", "missing"),
+        ("granted", "granted"),
+        ("unbounded", "granted"),
+        ("revoked", "revoked"),
+        ("expired", "expired"),
+        ("not_yet_valid", "not_yet_valid"),
+        ("authority_changed", "authority_changed"),
+    ),
+)
+async def test_real_sql_fixture_produces_each_authenticated_latest_state(
+    metadata_runtime: Any,
+    case: str,
+    expected: str,
+) -> None:
+    """Prove the private SQL/signing fixture itself before exercising the new reader."""
+
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt, "k2")
+    now = rt.clock.now()
+    receipt = None
+    if case != "missing":
+        changes = {
+            "unbounded": {"expires_at": None},
+            "revoked": {"granted": False, "expires_at": now - timedelta(minutes=1)},
+            "expired": {"expires_at": now},
+            "not_yet_valid": {"created_at": now + timedelta(hours=1)},
+            "authority_changed": {"guardian_generation": 2},
+        }.get(case, {})
+        receipt = _receipt(rt, subject, child=True, **changes)
+
+    service = _service(rt)
+    async with rt.factory() as uow:
+        result = await service.assess_latest_in_uow(
+            uow,
+            subject,
+            ConsentPurpose.FACE,
+            now,
+        )
+        assert result.state == expected
+        assert result.latest_receipt == receipt
+        assert result.observed_at == now
+        await uow.rollback()
+
+
+async def test_real_sql_fixture_rejects_corrupt_latest_without_older_fallback(
+    metadata_runtime: Any,
+) -> None:
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt, "k2")
+    _receipt(
+        rt,
+        subject,
+        child=True,
+        created_at=rt.clock.now() - timedelta(hours=1),
+    )
+    latest = _receipt(rt, subject, child=True)
+    with rt.engine.begin() as tx:
+        tx.exec_driver_sql(
+            "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?",
+            (b"x" * 32, str(latest.id)),
+        )
+    service = _service(rt)
+    async with rt.factory() as uow:
+        with pytest.raises(ConsentDenied, match="^consent_receipt_hmac_invalid$"):
+            await service.assess_latest_in_uow(
+                uow,
+                subject,
+                ConsentPurpose.FACE,
+                rt.clock.now(),
+            )
+        await uow.rollback()
+
+
+@pytest.mark.parametrize("profile_class", ("owner", "adult", "k2", "n1"))
+async def test_all_applicable_missing_consents_are_read_only_and_have_no_invented_dates(
+    metadata_runtime: Any, profile_class: str, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    rt = metadata_runtime
+    subject = rt.owner if profile_class == "owner" else metadata_support._profile(rt, profile_class)
+
+    def no_decryption(*args: Any, **kwargs: Any) -> None:
+        raise AssertionError("consent status decrypted profile content")
+
+    monkeypatch.setattr(ProfileCrypto, "open_display_label", no_decryption)
+    reader = _reader(rt)
+    rt.statements.clear()
+    result = await reader.consents(rt.context, subject)
+    expected = _COMMON + (
+        ("web_search",)
+        if profile_class in {"owner", "adult"}
+        else (
+            "child_durable_memory_v1",
+            "private_beta_child_trial",
+        )
+    )
+    assert result.profile_id == subject
+    assert tuple(row.purpose.value for row in result.consents) == expected
+    assert all(row.state == "missing" for row in result.consents)
+    assert all(
+        row.granted_at is row.expires_at is row.updated_at is None for row in result.consents
+    )
+    expected_labels = (
+        "Face recognition",
+        "Voice recognition",
+        "Personalization",
+        "Cloud speech recognition",
+        "Cloud reasoning",
+        "Cloud speech output",
+        *(
+            ("Web search",)
+            if profile_class in {"owner", "adult"}
+            else ("Child durable memory", "Private-beta child trial")
+        ),
+    )
+    assert tuple(row.display_text for row in result.consents) == tuple(
+        f"{label}: No consent decision is recorded." for label in expected_labels
+    )
+    assert not any(
+        sql.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE", "REPLACE"))
+        for sql in rt.statements
+    )
+    assert not any("memory_records" in sql or "biometric_templates" in sql for sql in rt.statements)
+
+
+@pytest.mark.parametrize(
+    "case",
+    (
+        "granted",
+        "unbounded",
+        "revoked",
+        "expired",
+        "not_yet_valid",
+        "authority_changed",
+        "authority_changed_revoked",
+    ),
+)
+async def test_latest_authenticated_states_and_timestamps(
+    metadata_runtime: Any,
+    case: str,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt, "k2")
+    now = rt.clock.now()
+    changes = {
+        "unbounded": {"expires_at": None},
+        "revoked": {"granted": False, "expires_at": now - timedelta(minutes=1)},
+        "expired": {"expires_at": now},
+        "not_yet_valid": {"created_at": now + timedelta(hours=1)},
+        "authority_changed": {"guardian_generation": 2},
+        "authority_changed_revoked": {
+            "guardian_generation": 2,
+            "granted": False,
+            "expires_at": now - timedelta(minutes=1),
+        },
+    }.get(case, {})
+    receipt = _receipt(rt, subject, child=True, **changes)
+
+    def no_decryption(*args: Any, **kwargs: Any) -> None:
+        raise AssertionError("consent status decrypted profile content")
+
+    monkeypatch.setattr(ProfileCrypto, "open_display_label", no_decryption)
+    service = _service(rt)
+    rt.statements.clear()
+    result = await _reader(rt, consents=service).consents(rt.context, subject)
+    read_statements = tuple(rt.statements)
+    row = result.consents[0]
+    expected_state = (
+        "granted"
+        if case == "unbounded"
+        else "authority_changed"
+        if case == "authority_changed_revoked"
+        else case
+    )
+    assert row.state == expected_state
+    assert row.updated_at == receipt.created_at
+    assert row.granted_at == (receipt.created_at if receipt.granted else None)
+    assert row.expires_at == (receipt.expires_at if receipt.granted else None)
+    assert len(result.consents) == 8
+    expected_sentence = {
+        "granted": "Consent is current.",
+        "unbounded": "Consent is current.",
+        "revoked": "Consent was revoked.",
+        "expired": "Consent has expired.",
+        "not_yet_valid": "Consent is not yet valid.",
+        "authority_changed": "Guardian authority has changed.",
+        "authority_changed_revoked": "Guardian authority has changed.",
+    }[case]
+    assert row.display_text == f"Face recognition: {expected_sentence}"
+    for forbidden in (str(receipt.id), receipt.commitment_key_id, str(rt.owner)):
+        assert forbidden not in result.model_dump_json()
+    assert not any(
+        sql.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE", "REPLACE"))
+        for sql in read_statements
+    )
+    assert not any(
+        table in sql.lower()
+        for table in ("memory_records", "biometric_templates", "encrypted_display_label")
+        for sql in read_statements
+    )
+    async with rt.factory() as uow:
+        if row.state == "granted":
+            assert (
+                await service.require_current_in_uow(uow, subject, receipt.purpose, now) == receipt
+            )
+        else:
+            with pytest.raises(ConsentDenied):
+                await service.require_current_in_uow(uow, subject, receipt.purpose, now)
+        await uow.rollback()
+
+
+async def test_complete_child_list_includes_current_trial_and_durable_memory(
+    metadata_runtime: Any,
+) -> None:
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt, "n1")
+    purposes = _COMMON + ("child_durable_memory_v1", "private_beta_child_trial")
+    for purpose in purposes:
+        _receipt(rt, subject, child=True, purpose=ConsentPurpose(purpose))
+    result = await _reader(rt).consents(rt.context, subject)
+    assert tuple(row.purpose.value for row in result.consents) == purposes
+    assert all(row.state == "granted" for row in result.consents)
+
+
+@pytest.mark.parametrize("case", ("future", "revoked", "corrupt"))
+async def test_latest_decision_never_resurrects_older_grant(
+    metadata_runtime: Any, case: str
+) -> None:
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt)
+    _receipt(rt, subject, created_at=rt.clock.now() - timedelta(hours=1))
+    latest = _receipt(
+        rt,
+        subject,
+        **{
+            "future": {"created_at": rt.clock.now() + timedelta(hours=1)},
+            "revoked": {"granted": False, "expires_at": rt.clock.now() - timedelta(minutes=1)},
+            "corrupt": {},
+        }[case],
+    )
+    if case == "corrupt":
+        with rt.engine.begin() as tx:
+            tx.exec_driver_sql(
+                "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?", (b"x" * 32, str(latest.id))
+            )
+        with pytest.raises(PermissionError):
+            await _reader(rt).consents(rt.context, subject)
+    else:
+        result = await _reader(rt).consents(rt.context, subject)
+        assert result.consents[0].state == ("not_yet_valid" if case == "future" else "revoked")
+        assert result.consents[0].updated_at == latest.created_at
+
+
+@pytest.mark.parametrize("case", ("missing", "inactive", "revoked", "wrong_household"))
+async def test_target_scope_and_lifecycle_deny_read(metadata_runtime: Any, case: str) -> None:
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt)
+    if case == "missing":
+        subject = uuid4()
+    else:
+        with rt.engine.begin() as tx:
+            if case == "inactive":
+                tx.exec_driver_sql("UPDATE subjects SET active=0 WHERE id=?", (str(subject),))
+            elif case == "revoked":
+                tx.exec_driver_sql(
+                    "UPDATE subjects SET active=0,revoked_at=? WHERE id=?",
+                    (utc_storage(rt.clock.now()), str(subject)),
+                )
+            else:
+                other = uuid4()
+                tx.exec_driver_sql(
+                    "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
+                    "VALUES(?,?,?,?)",
+                    (str(other), b"not-read", "Asia/Singapore", utc_storage(rt.clock.now())),
+                )
+                tx.exec_driver_sql(
+                    "UPDATE subjects SET household_id=? WHERE id=?", (str(other), str(subject))
+                )
+    with pytest.raises(PermissionError):
+        await _reader(rt).consents(rt.context, subject)
+
+
+@pytest.mark.parametrize(
+    "case", ("owner_epoch", "credential_revoked", "session_version", "expired")
+)
+async def test_current_owner_authority_is_required(metadata_runtime: Any, case: str) -> None:
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt)
+    with rt.engine.begin() as tx:
+        if case == "owner_epoch":
+            tx.exec_driver_sql(
+                "UPDATE current_owner_authority SET owner_generation=2 WHERE household_id=?",
+                (str(rt.household),),
+            )
+        elif case == "credential_revoked":
+            tx.exec_driver_sql(
+                "UPDATE webauthn_credentials SET revoked_at=?", (utc_storage(rt.clock.now()),)
+            )
+        elif case == "session_version":
+            tx.exec_driver_sql(
+                "UPDATE admin_sessions SET session_version=2 WHERE id=?",
+                (str(rt.context.principal.admin_session_id),),
+            )
+    if case == "expired":
+        rt.clock.now = lambda: rt.context.principal.absolute_expires_at
+    with pytest.raises(PermissionError):
+        await _reader(rt).consents(rt.context, subject)
+
+
+@pytest.mark.parametrize("case", ("expiry", "future_start", "backward"))
+async def test_read_rejects_time_transition_before_publication(
+    metadata_runtime: Any, case: str
+) -> None:
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt)
+    now = rt.clock.now()
+    boundary = now + timedelta(seconds=1)
+    _receipt(
+        rt,
+        subject,
+        **{
+            "expiry": {"expires_at": boundary},
+            "future_start": {"created_at": boundary},
+            "backward": {},
+        }[case],
+    )
+    service = _service(rt)
+    original = service.assess_latest_in_uow
+    observed_uows: list[Any] = []
+
+    async def advance_clock(uow: Any, target: Any, purpose: Any, observed: Any) -> Any:
+        result = await original(uow, target, purpose, observed)
+        observed_uows.append(uow)
+        assert observed == now
+        rt.clock.now = lambda: now - timedelta(seconds=1) if case == "backward" else boundary
+        return result
+
+    service.assess_latest_in_uow = advance_clock
+    with pytest.raises(PermissionError):
+        await _reader(rt, consents=service).consents(rt.context, subject)
+    assert len(observed_uows) == 7
+    assert all(uow is observed_uows[0] for uow in observed_uows)
+    assert rt.factory._active_owner is None
+
+
+async def test_read_uses_earliest_next_change_across_all_purposes(
+    metadata_runtime: Any,
+) -> None:
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt)
+    now = rt.clock.now()
+    _receipt(rt, subject, purpose=ConsentPurpose.FACE, expires_at=now + timedelta(seconds=2))
+    _receipt(rt, subject, purpose=ConsentPurpose.VOICE, expires_at=now + timedelta(seconds=1))
+    service = _service(rt)
+    original = service.assess_latest_in_uow
+    observed: list[tuple[Any, ConsentPurpose, Any]] = []
+
+    async def cross_second_boundary(
+        uow: Any,
+        target: Any,
+        purpose: ConsentPurpose,
+        fixed_now: Any,
+    ) -> Any:
+        result = await original(uow, target, purpose, fixed_now)
+        observed.append((uow, purpose, fixed_now))
+        if purpose is ConsentPurpose.CLOUD_TTS:
+            rt.clock.now = lambda: now + timedelta(seconds=1)
+        return result
+
+    service.assess_latest_in_uow = cross_second_boundary
+    with pytest.raises(PermissionError):
+        await _reader(rt, consents=service).consents(rt.context, subject)
+    assert [purpose for _, purpose, _ in observed] == [
+        ConsentPurpose.FACE,
+        ConsentPurpose.VOICE,
+        ConsentPurpose.PERSONALIZATION,
+        ConsentPurpose.CLOUD_STT,
+        ConsentPurpose.CLOUD_REASONING,
+        ConsentPurpose.CLOUD_TTS,
+        ConsentPurpose.WEB_SEARCH,
+    ]
+    assert all(uow is observed[0][0] and fixed_now == now for uow, _, fixed_now in observed)
+    assert rt.factory._active_owner is None
+
+
+async def test_reader_revalidates_owner_in_same_uow_after_assessment(
+    metadata_runtime: Any,
+) -> None:
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt)
+    service = rt.service
+    original = service.require_current_in_uow
+    calls: list[tuple[Any, OwnerRequestContext, Any]] = []
+
+    async def reject_terminal_revalidation(
+        uow: Any,
+        context: OwnerRequestContext,
+        now: Any,
+    ) -> OwnerRequestContext:
+        calls.append((uow, context, now))
+        if len(calls) == 2:
+            raise PermissionError("synthetic terminal owner change")
+        return await original(uow, context, now)
+
+    service.require_current_in_uow = reject_terminal_revalidation
+    with pytest.raises(PermissionError, match="synthetic terminal owner change"):
+        await _reader(rt, authority=service).consents(rt.context, subject)
+    assert len(calls) == 2
+    assert calls[0][0] is calls[1][0]
+    assert calls[0][1] is calls[1][1] is rt.context
+    assert calls[0][2] == calls[1][2] == rt.clock.now()
+    assert rt.factory._active_owner is None
+
+
+@pytest.mark.parametrize("case", ("consent_boundary", "owner_expiry"))
+async def test_publication_time_is_sampled_after_terminal_authority_await(
+    metadata_runtime: Any,
+    case: str,
+) -> None:
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt)
+    now = rt.clock.now()
+    if case == "consent_boundary":
+        boundary = now + timedelta(seconds=1)
+        _receipt(rt, subject, expires_at=boundary)
+    else:
+        boundary = rt.context.principal.idle_expires_at
+    service = rt.service
+    original = service.require_current_in_uow
+    calls = 0
+
+    async def cross_during_terminal_authority(
+        uow: Any,
+        context: OwnerRequestContext,
+        checked_at: Any,
+    ) -> OwnerRequestContext:
+        nonlocal calls
+        calls += 1
+        current = await original(uow, context, checked_at)
+        if calls == 2:
+            rt.clock.now = lambda: boundary
+        return current
+
+    service.require_current_in_uow = cross_during_terminal_authority
+    with pytest.raises(PermissionError):
+        await _reader(rt, authority=service).consents(rt.context, subject)
+    assert calls == 2
+    assert rt.factory._active_owner is None
+
+
+async def test_one_corrupt_purpose_denies_other_valid_purposes(metadata_runtime: Any) -> None:
+    rt = metadata_runtime
+    subject = metadata_support._profile(rt)
+    _receipt(rt, subject)
+    latest = _receipt(rt, subject, purpose=ConsentPurpose.CLOUD_TTS)
+    with rt.engine.begin() as tx:
+        tx.exec_driver_sql(
+            "UPDATE consent_receipts SET receipt_hmac=? WHERE id=?", (b"x" * 32, str(latest.id))
+        )
+    reader = _reader(rt)
+    rt.statements.clear()
+    with pytest.raises(PermissionError):
+        await reader.consents(rt.context, subject)
+    assert rt.factory._active_owner is None
+    assert not any(
+        sql.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE", "REPLACE"))
+        for sql in rt.statements
+    )
+
+
+async def test_exact_context_profile_id_and_epoch_are_required_before_sql(
+    metadata_runtime: Any,
+) -> None:
+    rt = metadata_runtime
+    reader = _reader(rt)
+    wrong_household = OwnerRequestContext(
+        principal=rt.context.principal.model_copy(update={"household_id": uuid4()})
+    )
+    unsafe_epoch_principal = AdminSessionPrincipal.model_construct(
+        **{
+            **rt.context.principal.model_dump(mode="python"),
+            "owner_generation": True,
+        }
+    )
+    unsafe_epoch = OwnerRequestContext(principal=unsafe_epoch_principal)
+
+    class ContextSubclass(OwnerRequestContext):
+        pass
+
+    rt.statements.clear()
+    attempts = (
+        (wrong_household, rt.owner),
+        (unsafe_epoch, rt.owner),
+        (ContextSubclass(principal=rt.context.principal), rt.owner),
+        (rt.context, str(rt.owner)),
+        (object(), rt.owner),
+    )
+    for context, profile_id in attempts:
+        with pytest.raises((PermissionError, TypeError, ValueError)):
+            await reader.consents(context, profile_id)
+    assert rt.statements == []
+
+
+async def test_reader_constructor_rejects_incomplete_composition_before_sql(
+    metadata_runtime: Any,
+) -> None:
+    rt = metadata_runtime
+    valid = {
+        "household_id": rt.household,
+        "async_uow_factory": rt.factory,
+        "clock": rt.clock,
+        "authority": rt.service,
+        "consents": _service(rt),
+    }
+    replacements = (
+        {"household_id": str(rt.household)},
+        {"async_uow_factory": object()},
+        {"clock": object()},
+        {"authority": object()},
+        {"consents": object()},
+        {"consents": ConsentService},
+    )
+    module = "tuntun_core.adapters.sqlcipher.owner_consent_views"
+    assert importlib.util.find_spec(module) is not None, "real owner consent reader is required"
+    reader_type = importlib.import_module(module).SqlOwnerConsentReader
+    rt.statements.clear()
+    for replacement in replacements:
+        with pytest.raises(TypeError):
+            reader_type(**{**valid, **replacement})
+    assert rt.statements == []

## tests/unit/api/test_owner_read_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/tests/unit/api/test_owner_read_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
index 7245103..d9c58ed 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/tests/unit/api/test_owner_read_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/api/test_owner_read_composition.py
@@ -16,20 +16,21 @@ from tuntun_core.adapters.sqlcipher.local_memory import LocalMemoryQueryService
 from tuntun_core.api.lifecycle_dtos import BackupFilter
 from tuntun_core.api.owner_auth import OwnerAuthPorts, OwnerRequestContext
 from tuntun_core.api.owner_reads import OwnerReadPorts
 from tuntun_core.bootstrap import owner_mutations
 from tuntun_core.bootstrap.action_memory import ActionMemoryRuntime
 from tuntun_core.bootstrap.owner_mutations import OwnerProfileMutationRuntime
 from tuntun_core.services.actions.proposals import ActionProposalService
 from tuntun_core.services.auth.local import LocalAuthenticationService
 from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
 from tuntun_core.services.auth.webauthn import WebAuthnRelyingParty
+from tuntun_core.services.identity.consent import ConsentService
 from tuntun_core.services.identity.runtime import (
     Task1IdentityKeyBundle,
     Task1IdentityKeyMaterial,
 )
 
 _NOW = datetime(2026, 9, 20, 8, 0, tzinfo=UTC)
 
 
 class _Clock:
     def now(self) -> datetime:
@@ -94,40 +95,44 @@ def _service_with_passkey_spy(
 def _auth(service: ProductionOwnerPasskeyAuthService) -> OwnerAuthPorts:
     return OwnerAuthPorts(
         login=service,
         loopback_proofs=service,
         sessions=service,
         step_up=service,
         credentials=service,
     )
 
 
+def _consents() -> ConsentService:
+    return object.__new__(ConsentService)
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
     reads = object.__new__(OwnerReadPorts)
     action_memory = object.__new__(ActionMemoryRuntime)
-    child_memory_consents = object()
+    child_memory_consents = _consents()
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
     for name in (
         "action_provider_registry",
         "action_results",
         "action_provenance",
         "local_action_sources",
         "action_parameter_commitments",
         "action_mutations",
     ):
@@ -175,20 +180,34 @@ def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
         lambda _: None,
     )
     monkeypatch.setattr(owner_mutations, "build_production_owner_auth_ports", lambda **_: auth)
     monkeypatch.setattr(owner_mutations, "build_owner_read_ports", build_reads)
     monkeypatch.setattr(owner_mutations, "SqlMemoryApprovalLocatorService", build_locator)
     monkeypatch.setattr(owner_mutations, "ProfileLifecycleActionMapper", lambda **_: object())
     monkeypatch.setattr(owner_mutations, "AtomicMutationScope", lambda _: object())
     monkeypatch.setattr(owner_mutations, "MutationCoordinator", lambda **_: coordinator)
     monkeypatch.setattr(owner_mutations, "OwnerProfileExportResults", lambda **_: results)
 
+    object.__setattr__(action_memory, "child_memory_consents", object())
+    with pytest.raises(TypeError, match="owner profile composition is incomplete"):
+        owner_mutations.build_owner_profile_mutation_runtime(
+            household_id=household_id,
+            async_uow_factory=factory,
+            clock=clock,
+            keys=keys,
+            action_memory=action_memory,
+            authentication=authentication,
+            relying_party=relying_party,
+        )
+    assert read_calls == []
+    object.__setattr__(action_memory, "child_memory_consents", child_memory_consents)
+
     runtime = owner_mutations.build_owner_profile_mutation_runtime(
         household_id=household_id,
         async_uow_factory=factory,
         clock=clock,
         keys=keys,
         action_memory=action_memory,
         authentication=authentication,
         relying_party=relying_party,
     )
 
@@ -202,42 +221,45 @@ def test_owner_profile_runtime_builds_reads_once_from_existing_sources(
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
+        "consents": child_memory_consents,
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
+    consents = _consents()
     metadata_captured: dict[str, object] = {}
     backup_captured: dict[str, object] = {}
     memory_captured: dict[str, object] = {}
+    consent_captured: dict[str, object] = {}
     backup_result = object()
 
     class _Metadata:
         def __init__(self, **dependencies: object) -> None:
             metadata_captured.update(dependencies)
 
         async def profile(self, context: OwnerRequestContext, profile_id: UUID) -> object:
             return (context, profile_id)
 
         async def profiles(self, context: OwnerRequestContext, filters: object) -> object:
@@ -261,75 +283,92 @@ async def test_owner_read_builder_reuses_exact_sources_and_fails_closed(
     class _Memories:
         def __init__(self, **dependencies: object) -> None:
             memory_captured.update(dependencies)
 
         async def memory(self, context: OwnerRequestContext, handle: str) -> object:
             return (context, handle)
 
         async def memories(self, context: OwnerRequestContext, filters: object) -> object:
             return (context, filters)
 
+    class _Consents:
+        def __init__(self, **dependencies: object) -> None:
+            consent_captured.update(dependencies)
+
+        async def consents(self, context: OwnerRequestContext, profile_id: UUID) -> object:
+            return (context, profile_id)
+
     monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
     monkeypatch.setattr(module, "SqlOwnerBackupReader", _Backups, raising=False)
     monkeypatch.setattr(module, "SqlOwnerMemoryReader", _Memories, raising=False)
+    monkeypatch.setattr(module, "SqlOwnerConsentReader", _Consents, raising=False)
     reads = module.build_owner_read_ports(
         household_id=household_id,
         async_uow_factory=factory,
         clock=clock,
         keys=keys,
         auth=auth,
         memory_queries=memory_queries,
         action_proposals=action_proposals,
+        consents=consents,
     )
 
     assert type(reads) is OwnerReadPorts
     expected_dependencies = {
         "household_id": household_id,
         "async_uow_factory": factory,
         "clock": clock,
         "keys": keys,
         "authority": service,
     }
     assert metadata_captured == expected_dependencies
     assert backup_captured == expected_dependencies
     assert memory_captured == {
         **expected_dependencies,
         "memory_queries": memory_queries,
         "action_proposals": action_proposals,
     }
+    assert consent_captured == {
+        "household_id": household_id,
+        "async_uow_factory": factory,
+        "clock": clock,
+        "authority": service,
+        "consents": consents,
+    }
     assert reads.memory_reader.__self__ is reads.memory_list_reader.__self__
     context = OwnerRequestContext(principal=_principal(household_id))
     await reads.passkeys(context)
     assert passkey_calls == [context]
     filters = BackupFilter()
     assert await reads.backups(context, filters) == (context, filters, backup_result)
+    profile_id = uuid4()
+    assert await reads.consents(context, profile_id) == (context, profile_id)
 
     wrong_context = OwnerRequestContext(principal=_principal(uuid4()))
     with pytest.raises(PermissionError, match="owner_read_household_mismatch"):
         await reads.passkeys(wrong_context)
     assert passkey_calls == [context]
 
     unsupported_calls = (
         (reads.overview_reader, (context,)),
         (reads.provider_list_reader, (context,)),
         (reads.budget_reader, (context,)),
         (reads.reachy_reader, (context,)),
         (reads.offline_capability_reader, (context,)),
         (reads.privacy_reader, (context,)),
         (reads.access_config_reader, (context,)),
-        (reads.consent_list_reader, (context, uuid4())),
         (reads.approval_list_reader, (context, object())),
         (reads.owner_search_reader, (context, object())),
         (reads.search_status_reader, (context,)),
         (reads.audit_list_reader, (context, object())),
     )
-    assert len(unsupported_calls) == 12
+    assert len(unsupported_calls) == 11
     for reader, arguments in unsupported_calls:
         with pytest.raises(PermissionError, match="^owner_read_source_unavailable$"):
             await reader(*arguments)
 
 
 @pytest.mark.parametrize(
     "replacement",
     [
         OwnerAuthPorts(login=None, loopback_proofs=None, sessions=None),
         OwnerAuthPorts(
@@ -348,101 +387,119 @@ def test_owner_read_builder_rejects_incomplete_authority_before_source(
     module = _composition_module()
     source_calls: list[object] = []
 
     class _Metadata:
         def __init__(self, **dependencies: object) -> None:
             source_calls.append(dependencies)
 
     monkeypatch.setattr(module, "SqlOwnerMetadataReader", _Metadata)
     memory_queries = object.__new__(LocalMemoryQueryService)
     action_proposals = object.__new__(ActionProposalService)
+    consents = _consents()
     with pytest.raises(TypeError, match="owner read composition authority is incomplete"):
         module.build_owner_read_ports(
             household_id=uuid4(),
             async_uow_factory=object.__new__(AsyncUnitOfWorkFactory),
             clock=_Clock(),
             keys=_keys(),
             auth=replacement,
             memory_queries=memory_queries,
             action_proposals=action_proposals,
+            consents=consents,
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
+    consents = _consents()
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
+            consents=consents,
         )
     assert source_calls == []
 
 
-def test_owner_read_builder_requires_exact_memory_dependencies() -> None:
+def test_owner_read_builder_requires_exact_runtime_dependencies() -> None:
     module = _composition_module()
     parameters = inspect.signature(module.build_owner_read_ports).parameters
-    for name in ("memory_queries", "action_proposals"):
+    for name in ("memory_queries", "action_proposals", "consents"):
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
+    consents = _consents()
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
+            consents=consents,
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
+            consents=consents,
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
+            consents=cast(Any, object()),
         )

## tests/integration/storage/test_owner_read_runtime.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/tests/integration/storage/test_owner_read_runtime.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_read_runtime.py
index 0341e5c..faee79b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/tests/integration/storage/test_owner_read_runtime.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_read_runtime.py
@@ -15,21 +15,26 @@ from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
     AsyncUnitOfWork,
     AsyncUnitOfWorkFactory,
 )
 from tuntun_core.adapters.sqlcipher.data_lifecycle import SqlManagedBackupCatalog
 from tuntun_core.adapters.sqlcipher.owner_auth_repositories import owner_auth_repository_facades
 from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
 from tuntun_core.api.auth_dtos import PasskeyListView
 from tuntun_core.api.identity_memory_dtos import EnrollmentView
 from tuntun_core.api.lifecycle_dtos import BackupFilter, BackupListView
 from tuntun_core.api.owner_auth import OwnerRequestContext
-from tuntun_core.api.profile_consent_dtos import ProfileFilter, ProfileListView, ProfileView
+from tuntun_core.api.profile_consent_dtos import (
+    ConsentListView,
+    ProfileFilter,
+    ProfileListView,
+    ProfileView,
+)
 from tuntun_core.services.storage_time import utc_storage
 
 from tests.integration.storage import test_production_owner_passkeys as passkey_support
 
 pytestmark = pytest.mark.asyncio
 
 
 async def test_direct_passkey_read_rejects_authority_before_credential_projection() -> None:
     principal = passkey_support._principal(
         passkey_support._uuid(9401),
@@ -175,41 +180,49 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
     from tests.integration.storage import test_owner_profile_mutations as mutation_support
     from tests.security.test_loopback_dpop import _proof
 
     engine = migrated_database.engine
     private_key = ec.generate_private_key(ec.SECP256R1())
     household_id, owner_id = passkey_support._seed_owner_and_passkey(engine, private_key)
     principal = passkey_support._principal(household_id, owner_id)
     context = OwnerRequestContext(principal=principal)
     passkey_support._seed_admin_session(engine, principal)
     passkey_support._seed_webauthn_session_authority(engine, principal)
-    profile_id, enrollment_id, consent_id = uuid4(), uuid4(), uuid4()
+    profile_id, child_id, enrollment_id, consent_id = uuid4(), uuid4(), uuid4(), uuid4()
     profile_label = "Shalini e\u0301 🌻"
     keys, clock = _task1_test_keys(), mutation_support.Clock()
     profile_crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
     with engine.begin() as connection:
         connection.exec_driver_sql(
             "UPDATE webauthn_credentials SET rp_id=?,origin=?",
             (mutation_support._HTTP_RP_ID, mutation_support._HTTP_ORIGIN),
         )
         connection.exec_driver_sql(
             "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
             (
                 profile_crypto.seal_display_label(household_id, owner_id, 1, "Owner"),
                 str(owner_id),
             ),
         )
         _insert_lifecycle_subject(
             connection,
             household_id=household_id,
             subject_id=profile_id,
         )
+        _insert_lifecycle_subject(
+            connection,
+            household_id=household_id,
+            subject_id=child_id,
+            profile_class="k2",
+            guardian_id=owner_id,
+            guardian_generation=1,
+        )
         connection.exec_driver_sql(
             "UPDATE subjects SET encrypted_display_label=? WHERE id=?",
             (
                 profile_crypto.seal_display_label(
                     household_id,
                     profile_id,
                     3,
                     profile_label,
                 ),
                 str(profile_id),
@@ -447,46 +460,54 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
         with engine.begin() as connection:
             connection.exec_driver_sql(
                 "UPDATE admin_sessions SET session_version=1 WHERE id=?",
                 (str(principal.admin_session_id),),
             )
 
         passkey_result = await runtime.reads.passkeys(context)
         profile_result = await runtime.reads.profile(context, profile_id)
         enrollment_result = await runtime.reads.enrollment(context, enrollment_id)
         profile_list_result = await runtime.reads.profiles(context, ProfileFilter())
+        before_rollbacks = len(rollback_events)
+        owner_consent_result = await runtime.reads.consents(context, owner_id)
+        child_consent_result = await runtime.reads.consents(context, child_id)
         assert type(passkey_result) is PasskeyListView
         assert type(profile_result) is ProfileView
         assert type(enrollment_result) is EnrollmentView
         assert type(profile_list_result) is ProfileListView
+        assert type(owner_consent_result) is ConsentListView
+        assert type(child_consent_result) is ConsentListView
+        assert len(owner_consent_result.consents) == 7
+        assert len(child_consent_result.consents) == 8
+        assert len(rollback_events) == before_rollbacks + 2
         assert profile_result.display_label == profile_label
         assert enrollment_result.profile_id == profile_id
         assert {item.profile_id for item in profile_list_result.profiles} == {
             owner_id,
             profile_id,
+            child_id,
         }
 
         unsupported_calls = (
             (runtime.reads.overview_reader, (context,)),
             (runtime.reads.provider_list_reader, (context,)),
             (runtime.reads.budget_reader, (context,)),
             (runtime.reads.reachy_reader, (context,)),
             (runtime.reads.offline_capability_reader, (context,)),
             (runtime.reads.privacy_reader, (context,)),
             (runtime.reads.access_config_reader, (context,)),
-            (runtime.reads.consent_list_reader, (context, profile_id)),
             (runtime.reads.approval_list_reader, (context, object())),
             (runtime.reads.owner_search_reader, (context, object())),
             (runtime.reads.search_status_reader, (context,)),
             (runtime.reads.audit_list_reader, (context, object())),
         )
-        assert len(unsupported_calls) == 12
+        assert len(unsupported_calls) == 11
         for reader, arguments in unsupported_calls:
             with pytest.raises(PermissionError, match="^owner_read_source_unavailable$"):
                 await reader(*arguments)
 
         app = create_owner_app(
             OwnerAppDependencies(
                 boundary=OwnerApiBoundaryConfig(
                     access_mode="loopback",
                     allowed_host="127.0.0.1:8787",
                     allowed_origin=mutation_support._HTTP_ORIGIN,
@@ -571,20 +592,81 @@ async def test_owner_mutation_runtime_exposes_real_reads_and_http_routes(
                 if field == "profile_id":
                     assert response.json()["display_label"] == profile_label
                 if field == "profiles":
                     profile_json = next(
                         item
                         for item in response.json()["profiles"]
                         if item["profile_id"] == str(profile_id)
                     )
                     assert profile_json["display_label"] == profile_label
 
+            before_rollbacks = len(rollback_events)
+            owner_consents = await signed(f"/api/v1/profiles/{owner_id}/consents")
+            assert owner_consents.status_code == 200, owner_consents.text
+            assert owner_consents.headers["cache-control"] == "no-store"
+            consent_body = owner_consents.json()
+            assert consent_body["profile_id"] == str(owner_id)
+            assert [item["purpose"] for item in consent_body["consents"]] == [
+                "face",
+                "voice",
+                "personalization",
+                "cloud_stt",
+                "cloud_reasoning",
+                "cloud_tts",
+                "web_search",
+            ]
+            assert all(
+                item["state"] == "missing"
+                and item["updated_at"] is None
+                and item["granted_at"] is None
+                and item["expires_at"] is None
+                for item in consent_body["consents"]
+            )
+            assert len(rollback_events) == before_rollbacks + 1
+
+            before_rollbacks = len(rollback_events)
+            child_consents = await signed(f"/api/v1/profiles/{child_id}/consents")
+            assert child_consents.status_code == 200, child_consents.text
+            assert child_consents.headers["cache-control"] == "no-store"
+            child_consent_body = child_consents.json()
+            assert child_consent_body["profile_id"] == str(child_id)
+            assert [item["purpose"] for item in child_consent_body["consents"]] == [
+                "face",
+                "voice",
+                "personalization",
+                "cloud_stt",
+                "cloud_reasoning",
+                "cloud_tts",
+                "child_durable_memory_v1",
+                "private_beta_child_trial",
+            ]
+            assert all(
+                item["state"] == "missing"
+                and item["updated_at"] is None
+                and item["granted_at"] is None
+                and item["expires_at"] is None
+                for item in child_consent_body["consents"]
+            )
+            assert len(rollback_events) == before_rollbacks + 1
+
+            consent_reader = runtime.reads.consent_list_reader.__self__
+            assert consent_reader._household_id == household_id
+            assert consent_reader._factory is factory
+            assert consent_reader._clock is clock
+            assert consent_reader._authority is service
+            assert consent_reader._consents is actions.child_memory_consents
+            # This separate legacy enrollment fixture deliberately has an invalid
+            # consent signature. Enabling the reader must not turn it into a grant.
+            corrupt_consents = await signed(f"/api/v1/profiles/{profile_id}/consents")
+            assert corrupt_consents.status_code == 503
+            assert corrupt_consents.json() == {"detail": {"code": "owner_read_unavailable"}}
+
             before_rollbacks = len(rollback_events)
             backup_response_first = await signed("/api/v1/backups")
             assert backup_response_first.status_code == 200, backup_response_first.text
             assert backup_response_first.headers["cache-control"] == "no-store"
             backup_body_first = backup_response_first.json()
             assert len(backup_body_first["items"]) == 100
             assert backup_body_first["next_cursor"] is not None
             assert len(rollback_events) == before_rollbacks + 1
 
             before_rollbacks = len(rollback_events)

## tests/integration/api/test_owner_app_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/tests/integration/api/test_owner_app_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_app_composition.py
index ab4d8e6..ddc18b7 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-consent-reader-review-before/tests/integration/api/test_owner_app_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_app_composition.py
@@ -67,28 +67,30 @@ from tuntun_core.api.owner_reads import (
     OverviewReader,
     OwnerReadPorts,
     OwnerSearchReader,
     PrivacyReader,
     ProviderListReader,
     ReachyReader,
     SearchStatusReader,
 )
 from tuntun_core.api.profile_consent_dtos import (
     ConsentListView,
+    ConsentView,
     OverviewView,
     ProfileClass,
     ProfileFilter,
     ProfileListView,
     ProfileSummaryView,
     ProfileView,
 )
 from tuntun_core.api.search_dtos import SearchModeSummaryV1, SearchStatusV1
+from tuntun_core.domain.profile import ConsentPurpose
 
 type _ReadOverride = (
     OverviewReader
     | ProviderListReader
     | BudgetReader
     | ReachyReader
     | OfflineCapabilityReader
     | PrivacyReader
     | AccessConfigReader
     | OwnerSearchReader
@@ -1505,20 +1507,40 @@ async def test_owner_entity_read_revalidates_session_before_result_publication()
     )
 
     assert "profile" in reads.contexts
     assert sessions.current_principal_calls == 2
     assert response.status_code == 401
     assert response.headers["cache-control"] == "no-store"
     assert response.headers["dpop-nonce"] == _NEXT_NONCE
     assert "Adult profile" not in response.text
 
 
+@pytest.mark.asyncio
+async def test_owner_consent_read_revalidates_session_after_nested_validation() -> None:
+    app, _login, sessions, reads = _app()
+    sessions.reject_current_principal_after = 2
+
+    response = await _request(
+        app,
+        "GET",
+        f"/api/v1/profiles/{_PROFILE_ID}/consents",
+        headers=_owner_headers(),
+    )
+
+    assert "consents" in reads.contexts
+    assert sessions.current_principal_calls == 2
+    assert response.status_code == 401
+    assert response.headers["cache-control"] == "no-store"
+    assert response.headers["dpop-nonce"] == _NEXT_NONCE
+    assert str(_PROFILE_ID) not in response.text
+
+
 @pytest.mark.asyncio
 async def test_owner_entity_read_wrong_result_fails_closed_without_leakage() -> None:
     reads = _Reads()
     sentinel = "entity-result-private-sentinel"
 
     async def wrong_profile(
         context: OwnerRequestContext,
         profile_id: UUID,
     ) -> ProfileView:
         reads._record("profile", context)
@@ -1629,20 +1651,82 @@ async def test_owner_entity_reads_reject_cross_resource_result_substitution() ->
             headers=_owner_headers(),
         )
 
         assert response.status_code == 503
         assert response.headers["cache-control"] == "no-store"
         assert response.headers["dpop-nonce"] == _NEXT_NONCE
         assert str(other_uuid) not in response.text
         assert other_memory not in response.text
 
 
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "malformation",
+    (
+        "nested_dict",
+        "nested_subclass",
+        "list",
+        "missing_time",
+        "bad_state",
+        "duplicate",
+        "extra_field",
+        "equality",
+    ),
+)
+async def test_owner_consent_read_rejects_malformed_nested_projection(malformation: str) -> None:
+    reads = _Reads()
+    sentinel = "consent-private-result-sentinel"
+
+    async def malformed_consents(context: OwnerRequestContext, profile_id: UUID) -> ConsentListView:
+        reads._record("consents", context)
+        row = ConsentView(
+            purpose=ConsentPurpose.FACE,
+            state="granted",
+            display_text=sentinel,
+            granted_at=_NOW,
+            updated_at=_NOW,
+        )
+        items: object = (row,)
+        if malformation == "nested_dict":
+            items = (row.model_dump(mode="python"),)
+        elif malformation == "nested_subclass":
+
+            class Subclass(ConsentView):
+                pass
+
+            items = (Subclass.model_validate(row.model_dump(mode="python")),)
+        elif malformation == "list":
+            items = [row]
+        elif malformation == "missing_time":
+            object.__delattr__(row, "updated_at")
+        elif malformation == "bad_state":
+            items = (row.model_copy(update={"state": "secret-unrecognized-state"}),)
+        elif malformation == "duplicate":
+            items = (row, row)
+        elif malformation == "extra_field":
+            row.__dict__["private_result"] = sentinel
+        result = ConsentListView.model_construct(profile_id=profile_id, consents=items)
+        if malformation == "equality":
+            object.__delattr__(result, "__pydantic_extra__")
+        return result
+
+    app = _app_with_read_ports(replace(_read_ports(reads), consent_list_reader=malformed_consents))
+    response = await _request(
+        app, "GET", f"/api/v1/profiles/{_PROFILE_ID}/consents", headers=_owner_headers()
+    )
+    assert response.status_code == 503
+    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
+    assert response.headers["cache-control"] == "no-store"
+    assert response.headers["dpop-nonce"] == _NEXT_NONCE
+    assert sentinel not in response.text
+
+
 def test_owner_entity_read_openapi_has_only_exact_path_authority() -> None:
     app, _login, _sessions, _reads = _app()
 
     schema = app.openapi()
 
     for _name, _path, schema_path in _ENTITY_READ_ROUTE_CASES:
         operation = schema["paths"][schema_path]["get"]
         assert "requestBody" not in operation
         parameters = operation.get("parameters", [])
         if "{" not in schema_path:
