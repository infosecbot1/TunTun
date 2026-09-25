# owner-reachy-access incremental review task-1-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/api/operational_read_dtos.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/api/operational_read_dtos.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/operational_read_dtos.py
index e69de29..b181283 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/api/operational_read_dtos.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/operational_read_dtos.py
@@ -0,0 +1,76 @@
+from __future__ import annotations
+
+from datetime import datetime, timedelta
+from typing import Annotated, Final, Literal, Self
+
+from pydantic import AfterValidator, AwareDatetime, Field, model_validator
+from tuntun_core.api.dtos import OwnerApiModel
+from tuntun_core.api.operational_dtos import (
+    REACHY_GESTURE_TEST_REGISTRY,
+    ReachyGestureOptionView,
+    ReachyState,
+)
+
+
+def _require_utc(value: datetime) -> datetime:
+    if value.utcoffset() != timedelta(0):
+        raise ValueError("timestamp must be UTC")
+    return value
+
+
+type UtcDatetime = Annotated[AwareDatetime, AfterValidator(_require_utc)]
+
+
+class OwnerReachyStatusView(OwnerApiModel):
+    state: ReachyState
+    transport_configured: bool
+    transport_ready: bool | None
+    authenticated_session_available: bool | None
+    privacy_closed: bool | None
+    gesture_tests: Annotated[
+        tuple[ReachyGestureOptionView, ...],
+        Field(min_length=1, max_length=8),
+    ]
+    observed_at: UtcDatetime
+
+    @model_validator(mode="after")
+    def truthful_observed_state(self) -> Self:
+        if not self.transport_configured:
+            expected = "not_configured"
+            if self.transport_ready is not None or self.authenticated_session_available is not None:
+                raise ValueError("unconfigured transport facts must be absent")
+        elif self.transport_ready is False:
+            expected = "degraded"
+        elif (
+            self.transport_ready is not True
+            or self.authenticated_session_available is not True
+            or self.privacy_closed is None
+        ):
+            expected = "unavailable"
+        else:
+            expected = "privacy_blocked" if self.privacy_closed else "ready"
+        if self.state != expected:
+            raise ValueError("Reachy observed state is inconsistent")
+        if self.gesture_tests != REACHY_GESTURE_TEST_REGISTRY:
+            raise ValueError("Reachy gesture registry must be exact")
+        return self
+
+
+class OwnerAccessStatusView(OwnerApiModel):
+    access_mode: Literal["loopback"]
+    lan_https: None
+    observed_at: UtcDatetime
+
+
+OWNER_OPERATIONAL_READ_DTO_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
+    OwnerReachyStatusView,
+    OwnerAccessStatusView,
+)
+
+
+__all__ = (
+    "OWNER_OPERATIONAL_READ_DTO_MODELS",
+    "OwnerAccessStatusView",
+    "OwnerReachyStatusView",
+    "UtcDatetime",
+)

## apps/core/src/tuntun_core/api/owner_dto_registry.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/api/owner_dto_registry.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_dto_registry.py
index 149bc3b..d70e17f 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/api/owner_dto_registry.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_dto_registry.py
@@ -3,20 +3,21 @@ from __future__ import annotations
 from collections.abc import Iterable, Mapping
 from dataclasses import dataclass
 from types import MappingProxyType
 from typing import Final, Literal
 
 from tuntun_core.api import (
     auth_dtos,
     identity_memory_dtos,
     lifecycle_dtos,
     operational_dtos,
+    operational_read_dtos,
     owner_admin_dtos,
     profile_consent_dtos,
     provider_budget_read_dtos,
     search_dtos,
 )
 from tuntun_core.api.dtos import (
     DOMAIN_MUTATION_REQUEST_MODELS,
     PREEMPTIVE_PRIVACY_REQUEST_MODELS,
     AcceptedOperationView,
     BoundMutationRequest,
@@ -388,20 +389,21 @@ _CONCRETE_DTO_MODEL_SOURCES: Final[tuple[tuple[type[OwnerApiModel], ...], ...]]
     (
         auth_dtos.PasskeyAssertionApi,
         auth_dtos.PasskeyRegistrationApi,
     ),
     _owner_model_tuple(profile_consent_dtos.PROFILE_CONSENT_OWNER_DTO_MODELS),
     _owner_model_tuple(identity_memory_dtos.IDENTITY_MEMORY_PUBLIC_DTO_MODELS),
     _owner_model_tuple(owner_admin_dtos.OWNER_ADMIN_OWNER_DTO_MODELS),
     _owner_model_tuple(provider_budget_read_dtos.OWNER_PROVIDER_BUDGET_READ_DTO_MODELS),
     _owner_model_tuple(search_dtos.SEARCH_OWNER_DTO_MODELS),
     _owner_model_tuple(operational_dtos.OPERATIONAL_OWNER_DTO_MODELS),
+    _owner_model_tuple(operational_read_dtos.OWNER_OPERATIONAL_READ_DTO_MODELS),
     _owner_model_tuple(lifecycle_dtos.LIFECYCLE_PUBLIC_DTO_MODELS),
 )
 
 OWNER_API_CONCRETE_DTO_MODELS, OWNER_API_CONCRETE_DTO_MODELS_BY_NAME = _unique_model_registry(
     _flatten_model_sources(_CONCRETE_DTO_MODEL_SOURCES)
 )
 
 _ROUTE_TARGET_NAMES: Final[tuple[str, ...]] = _route_target_names()
 OWNER_API_ROUTE_DTO_MODELS, OWNER_API_ROUTE_DTO_MODELS_BY_NAME = _build_route_dto_registry(
     _ROUTE_TARGET_NAMES,

## apps/core/src/tuntun_core/api/route_contract.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/api/route_contract.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/route_contract.py
index cb471c8..bf825e1 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/api/route_contract.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/route_contract.py
@@ -180,38 +180,38 @@ OWNER_API_V1_ROUTES: Final[tuple[OwnerApiRoute, ...]] = (
     _route("GET", "/providers", "Empty", "OwnerProviderListView"),
     _route("PATCH", "/providers/{provider}", "ProviderPatchRequest", "ProviderView"),
     _route(
         "POST",
         "/providers/{provider}/review",
         "ProviderReviewRequest",
         "ProviderReviewView",
     ),
     _route("GET", "/budget", "Empty", "OwnerBudgetView"),
     _route("PATCH", "/budget", "BudgetPatchRequest", "BudgetView"),
-    _route("GET", "/reachy", "Empty", "ReachyView"),
+    _route("GET", "/reachy", "Empty", "OwnerReachyStatusView"),
     _route(
         "POST",
         "/reachy/gestures/{gesture}/test",
         "GestureTestRequest",
         "AcceptedOperationView",
     ),
     _route("GET", "/offline", "Empty", "OfflineCapabilityView"),
     _route(
         "POST",
         "/offline/prompts/test",
         "OfflinePromptTestRequest",
         "AcceptedOperationView",
     ),
     _route("GET", "/privacy", "Empty", "PrivacyView"),
     _route("POST", "/privacy/activate", "PrivacyActivateRequest", "PrivacyView"),
     _route("POST", "/privacy/deactivate", "PrivacyDeactivateRequest", "PrivacyView"),
-    _route("GET", "/access", "Empty", "AccessConfigView"),
+    _route("GET", "/access", "Empty", "OwnerAccessStatusView"),
     _route("PATCH", "/access", "AccessConfigPatchRequest", "AccessConfigView"),
     _route("GET", "/audit", "AuditFilter", "AuditListView"),
     _route("POST", "/audit/verify", "AuditVerifyRequest", "AuditVerificationView"),
     _route("POST", "/audit/exports", "AuditExportRequest", "OneTimeDownloadView"),
     _route("GET", "/backups", "BackupFilter", "BackupListView"),
     _route("POST", "/backups", "BackupCreateRequest", "BackupView"),
     _route(
         "POST",
         "/backups/{backup_id}/verify",
         "BackupVerifyRequest",

## apps/core/src/tuntun_core/api/owner_reads.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/api/owner_reads.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_reads.py
index a072afa..07ed343 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/api/owner_reads.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_reads.py
@@ -19,26 +19,23 @@ from tuntun_core.api.identity_memory_dtos import (
     MemoryListView,
     MemoryView,
     OpaqueAdminMemoryView,
 )
 from tuntun_core.api.lifecycle_dtos import (
     AuditFilter,
     AuditListView,
     BackupFilter,
     BackupListView,
 )
-from tuntun_core.api.operational_dtos import (
-    AccessConfigView,
-    OfflineCapabilityView,
-    PrivacyView,
-    ReachyView,
-)
+from tuntun_core.api.middleware import OwnerApiBoundaryConfig
+from tuntun_core.api.operational_dtos import OfflineCapabilityView, PrivacyView
+from tuntun_core.api.operational_read_dtos import OwnerAccessStatusView, OwnerReachyStatusView
 from tuntun_core.api.owner_admin_dtos import (
     ApprovalFilter,
     ApprovalListView,
     OwnerSearchFilter,
     OwnerSearchView,
 )
 from tuntun_core.api.owner_auth import OwnerRequestContext, revalidate_owner_request_context
 from tuntun_core.api.profile_consent_dtos import (
     ConsentListView,
     ConsentView,
@@ -71,24 +68,24 @@ def _parse_canonical_uuid_path(value: object) -> UUID:
 
 type CanonicalUuidPath = Annotated[UUID, BeforeValidator(_parse_canonical_uuid_path)]
 type OpaqueMemoryHandlePath = Annotated[
     str,
     Field(min_length=16, max_length=128, pattern=r"^memh_v1_[A-Za-z0-9_]+$"),
 ]
 
 type OverviewReader = Callable[[OwnerRequestContext], Awaitable[OverviewView]]
 type ProviderListReader = Callable[[OwnerRequestContext], Awaitable[OwnerProviderListView]]
 type BudgetReader = Callable[[OwnerRequestContext], Awaitable[OwnerBudgetView]]
-type ReachyReader = Callable[[OwnerRequestContext], Awaitable[ReachyView]]
+type ReachyReader = Callable[[OwnerRequestContext], Awaitable[OwnerReachyStatusView]]
 type OfflineCapabilityReader = Callable[[OwnerRequestContext], Awaitable[OfflineCapabilityView]]
 type PrivacyReader = Callable[[OwnerRequestContext], Awaitable[PrivacyView]]
-type AccessConfigReader = Callable[[OwnerRequestContext], Awaitable[AccessConfigView]]
+type AccessConfigReader = Callable[[OwnerRequestContext], Awaitable[OwnerAccessStatusView]]
 type PasskeyListReader = Callable[[OwnerRequestContext], Awaitable[PasskeyListView]]
 type ProfileReader = Callable[[OwnerRequestContext, UUID], Awaitable[ProfileView]]
 type ConsentListReader = Callable[[OwnerRequestContext, UUID], Awaitable[ConsentListView]]
 type EnrollmentReader = Callable[[OwnerRequestContext, UUID], Awaitable[EnrollmentView]]
 type MemoryReader = Callable[[OwnerRequestContext, str], Awaitable[MemoryView]]
 type BackupListReader = Callable[[OwnerRequestContext, BackupFilter], Awaitable[BackupListView]]
 type ProfileListReader = Callable[[OwnerRequestContext, ProfileFilter], Awaitable[ProfileListView]]
 type MemoryListReader = Callable[[OwnerRequestContext, MemoryFilter], Awaitable[MemoryListView]]
 type ApprovalListReader = Callable[
     [OwnerRequestContext, ApprovalFilter], Awaitable[ApprovalListView]
@@ -116,45 +113,53 @@ class OwnerReadPorts:
     consent_list_reader: ConsentListReader
     enrollment_reader: EnrollmentReader
     memory_reader: MemoryReader
     backup_list_reader: BackupListReader
     profile_list_reader: ProfileListReader
     memory_list_reader: MemoryListReader
     approval_list_reader: ApprovalListReader
     owner_search_reader: OwnerSearchReader
     search_status_reader: SearchStatusReader
     audit_list_reader: AuditListReader
+    bound_boundary: OwnerApiBoundaryConfig | None = None
 
     def __post_init__(self) -> None:
         for dependency in fields(self):
+            if dependency.name == "bound_boundary":
+                continue
             if not callable(getattr(self, dependency.name)):
                 raise TypeError("owner read ports must be callable")
+        if (
+            self.bound_boundary is not None
+            and type(self.bound_boundary) is not OwnerApiBoundaryConfig
+        ):
+            raise TypeError("owner read boundary metadata must be exact")
 
     async def overview(self, context: OwnerRequestContext) -> OverviewView:
         return await self.overview_reader(context)
 
     async def providers(self, context: OwnerRequestContext) -> OwnerProviderListView:
         return await self.provider_list_reader(context)
 
     async def budget(self, context: OwnerRequestContext) -> OwnerBudgetView:
         return await self.budget_reader(context)
 
-    async def reachy(self, context: OwnerRequestContext) -> ReachyView:
+    async def reachy(self, context: OwnerRequestContext) -> OwnerReachyStatusView:
         return await self.reachy_reader(context)
 
     async def offline(self, context: OwnerRequestContext) -> OfflineCapabilityView:
         return await self.offline_capability_reader(context)
 
     async def privacy(self, context: OwnerRequestContext) -> PrivacyView:
         return await self.privacy_reader(context)
 
-    async def access(self, context: OwnerRequestContext) -> AccessConfigView:
+    async def access(self, context: OwnerRequestContext) -> OwnerAccessStatusView:
         return await self.access_config_reader(context)
 
     async def passkeys(self, context: OwnerRequestContext) -> PasskeyListView:
         return await self.passkey_list_reader(context)
 
     async def profile(self, context: OwnerRequestContext, profile_id: UUID) -> ProfileView:
         return await self.profile_reader(context, profile_id)
 
     async def consents(self, context: OwnerRequestContext, profile_id: UUID) -> ConsentListView:
         return await self.consent_list_reader(context, profile_id)

## apps/core/src/tuntun_core/api/routes/owner_reads.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/api/routes/owner_reads.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/routes/owner_reads.py
index c12dac4..71f4cf2 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/api/routes/owner_reads.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/routes/owner_reads.py
@@ -13,26 +13,22 @@ from tuntun_core.api.identity_memory_dtos import (
     OpaqueAdminMemoryView,
 )
 from tuntun_core.api.lifecycle_dtos import (
     AuditEventSummaryView,
     AuditFilter,
     AuditListView,
     BackupFilter,
     BackupListView,
     BackupSummaryView,
 )
-from tuntun_core.api.operational_dtos import (
-    AccessConfigView,
-    OfflineCapabilityView,
-    PrivacyView,
-    ReachyView,
-)
+from tuntun_core.api.operational_dtos import OfflineCapabilityView, PrivacyView
+from tuntun_core.api.operational_read_dtos import OwnerAccessStatusView, OwnerReachyStatusView
 from tuntun_core.api.owner_admin_dtos import (
     ApprovalFilter,
     ApprovalListView,
     ApprovalSummaryView,
     OwnerConsoleCapabilitiesView,
     OwnerSearchFilter,
     OwnerSearchResultView,
     OwnerSearchView,
 )
 from tuntun_core.api.owner_auth import (
@@ -161,24 +157,26 @@ def register_owner_read_routes(app: FastAPI) -> None:
         request: Request,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
     ) -> OwnerBudgetView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
         return await require_exact_owner_read_model(request, ports.budget, context, OwnerBudgetView)
 
     async def reachy(
         request: Request,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
-    ) -> ReachyView:
+    ) -> OwnerReachyStatusView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
-        return await require_exact_owner_read_model(request, ports.reachy, context, ReachyView)
+        return await require_exact_owner_read_model(
+            request, ports.reachy, context, OwnerReachyStatusView
+        )
 
     async def offline(
         request: Request,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
     ) -> OfflineCapabilityView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
         return await require_exact_owner_read_model(
             request,
             ports.offline,
@@ -190,25 +188,25 @@ def register_owner_read_routes(app: FastAPI) -> None:
         request: Request,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
     ) -> PrivacyView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
         return await require_exact_owner_read_model(request, ports.privacy, context, PrivacyView)
 
     async def access(
         request: Request,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
-    ) -> AccessConfigView:
+    ) -> OwnerAccessStatusView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
         return await require_exact_owner_read_model(
-            request, ports.access, context, AccessConfigView
+            request, ports.access, context, OwnerAccessStatusView
         )
 
     async def passkeys(
         request: Request,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
     ) -> PasskeyListView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
         return await require_exact_owner_read_model(
             request,
@@ -404,42 +402,42 @@ def register_owner_read_routes(app: FastAPI) -> None:
         "/api/v1/budget",
         budget,
         methods=["GET"],
         response_model=OwnerBudgetView,
         name="owner_reads.budget",
     )
     app.add_api_route(
         "/api/v1/reachy",
         reachy,
         methods=["GET"],
-        response_model=ReachyView,
+        response_model=OwnerReachyStatusView,
         name="owner_reads.reachy",
     )
     app.add_api_route(
         "/api/v1/offline",
         offline,
         methods=["GET"],
         response_model=OfflineCapabilityView,
         name="owner_reads.offline",
     )
     app.add_api_route(
         "/api/v1/privacy",
         privacy,
         methods=["GET"],
         response_model=PrivacyView,
         name="owner_reads.privacy",
     )
     app.add_api_route(
         "/api/v1/access",
         access,
         methods=["GET"],
-        response_model=AccessConfigView,
+        response_model=OwnerAccessStatusView,
         name="owner_reads.access",
     )
     app.add_api_route(
         "/api/v1/credentials/passkeys",
         passkeys,
         methods=["GET"],
         response_model=PasskeyListView,
         name="owner_reads.passkeys",
     )
     app.add_api_route(

## apps/core/src/tuntun_core/api/owner_app.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/api/owner_app.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_app.py
index 0fea9a0..16b791e 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/core/src/tuntun_core/api/owner_app.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_app.py
@@ -34,20 +34,22 @@ class OwnerAppDependencies:
 
     def __post_init__(self) -> None:
         if type(self.boundary) is not OwnerApiBoundaryConfig:
             raise TypeError("owner boundary configuration must be exact")
         if self.boundary.access_mode != "loopback":
             raise ValueError("only loopback owner application composition is available")
         if type(self.auth) is not OwnerAuthPorts:
             raise TypeError("owner authentication ports must be exact")
         if type(self.reads) is not OwnerReadPorts:
             raise TypeError("owner read ports must be exact")
+        if self.reads.bound_boundary is not None and self.reads.bound_boundary is not self.boundary:
+            raise ValueError("owner read boundary metadata must match the application boundary")
         if type(self.downloads) is not OwnerDownloadPorts:
             raise TypeError("owner download ports must be exact")
         if type(self.profile_mutations) is not OwnerProfileMutationPorts:
             raise TypeError("owner profile mutation ports must be exact")
         if type(self.status) is not OwnerStatusPorts:
             raise TypeError("owner status ports must be exact")
         if self.static is not None and type(self.static) is not AdminStaticBundle:
             raise TypeError("owner static bundle must be exact")
 
 

## packages/contracts/openapi/admin-v1.yaml

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/packages/contracts/openapi/admin-v1.yaml b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/openapi/admin-v1.yaml
index 9e5dba8..4900563 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/packages/contracts/openapi/admin-v1.yaml
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/openapi/admin-v1.yaml
@@ -1459,31 +1459,31 @@ paths:
         '428':
           description: Exact action-bound step-up is required
           content:
             application/json:
               schema:
                 $ref: '#/components/schemas/tuntun_core.api.dtos.StepUpRequiredView'
   /api/v1/reachy:
     get:
       operationId: owner_get_reachy
       x-tuntun-request-dto: Empty
-      x-tuntun-response-dto: ReachyView
+      x-tuntun-response-dto: OwnerReachyStatusView
       security:
       - TuntunAuthorization: []
         TuntunDPoP: []
       responses:
         '200':
-          description: ReachyView
+          description: OwnerReachyStatusView
           content:
             application/json:
               schema:
-                $ref: '#/components/schemas/tuntun_core.api.operational_dtos.ReachyView'
+                $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerReachyStatusView'
   /api/v1/reachy/gestures/{gesture}/test:
     post:
       operationId: owner_post_reachy_gestures_by_gesture_test
       x-tuntun-request-dto: GestureTestRequest
       x-tuntun-response-dto: AcceptedOperationView
       security:
       - TuntunAuthorization: []
         TuntunDPoP: []
       requestBody:
         required: true
@@ -1641,31 +1641,31 @@ paths:
         '428':
           description: Exact action-bound step-up is required
           content:
             application/json:
               schema:
                 $ref: '#/components/schemas/tuntun_core.api.dtos.StepUpRequiredView'
   /api/v1/access:
     get:
       operationId: owner_get_access
       x-tuntun-request-dto: Empty
-      x-tuntun-response-dto: AccessConfigView
+      x-tuntun-response-dto: OwnerAccessStatusView
       security:
       - TuntunAuthorization: []
         TuntunDPoP: []
       responses:
         '200':
-          description: AccessConfigView
+          description: OwnerAccessStatusView
           content:
             application/json:
               schema:
-                $ref: '#/components/schemas/tuntun_core.api.operational_dtos.AccessConfigView'
+                $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerAccessStatusView'
     patch:
       operationId: owner_patch_access
       x-tuntun-request-dto: AccessConfigPatchRequest
       x-tuntun-response-dto: AccessConfigView
       security:
       - TuntunAuthorization: []
         TuntunDPoP: []
       requestBody:
         required: true
         content:
@@ -23001,20 +23001,115 @@ components:
           title: Updated At
           type: string
       required:
       - state
       - ready
       - privacy_blocked
       - gesture_tests
       - updated_at
       title: ReachyView
       type: object
+    tuntun_core.api.operational_read_dtos.OwnerAccessStatusView:
+      $defs:
+        UtcDatetime:
+          format: date-time
+          type: string
+      additionalProperties: false
+      properties:
+        access_mode:
+          const: loopback
+          title: Access Mode
+          type: string
+        lan_https:
+          title: Lan Https
+          type: 'null'
+        observed_at:
+          $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerAccessStatusView/$defs/UtcDatetime'
+      required:
+      - access_mode
+      - lan_https
+      - observed_at
+      title: OwnerAccessStatusView
+      type: object
+    tuntun_core.api.operational_read_dtos.OwnerReachyStatusView:
+      $defs:
+        DisplayText:
+          maxLength: 256
+          minLength: 1
+          type: string
+        ReachyGestureId:
+          const: nod
+          type: string
+        ReachyGestureOptionView:
+          additionalProperties: false
+          properties:
+            gesture:
+              $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerReachyStatusView/$defs/ReachyGestureId'
+            display_text:
+              $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerReachyStatusView/$defs/DisplayText'
+          required:
+          - gesture
+          - display_text
+          title: ReachyGestureOptionView
+          type: object
+        ReachyState:
+          enum:
+          - not_configured
+          - ready
+          - privacy_blocked
+          - unavailable
+          - degraded
+          type: string
+        UtcDatetime:
+          format: date-time
+          type: string
+      additionalProperties: false
+      properties:
+        state:
+          $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerReachyStatusView/$defs/ReachyState'
+        transport_configured:
+          title: Transport Configured
+          type: boolean
+        transport_ready:
+          anyOf:
+          - type: boolean
+          - type: 'null'
+          title: Transport Ready
+        authenticated_session_available:
+          anyOf:
+          - type: boolean
+          - type: 'null'
+          title: Authenticated Session Available
+        privacy_closed:
+          anyOf:
+          - type: boolean
+          - type: 'null'
+          title: Privacy Closed
+        gesture_tests:
+          items:
+            $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerReachyStatusView/$defs/ReachyGestureOptionView'
+          maxItems: 8
+          minItems: 1
+          title: Gesture Tests
+          type: array
+        observed_at:
+          $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerReachyStatusView/$defs/UtcDatetime'
+      required:
+      - state
+      - transport_configured
+      - transport_ready
+      - authenticated_session_available
+      - privacy_closed
+      - gesture_tests
+      - observed_at
+      title: OwnerReachyStatusView
+      type: object
     tuntun_core.api.owner_admin_dtos.ApprovalDecisionFields:
       additionalProperties: false
       properties:
         confirmed:
           const: true
           title: Confirmed
           type: boolean
       required:
       - confirmed
       title: ApprovalDecisionFields

## apps/admin/src/api/generated/admin-v1.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/api/generated/admin-v1.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/generated/admin-v1.ts
index 58a191e..b22893a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/api/generated/admin-v1.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/generated/admin-v1.ts
@@ -12548,20 +12548,64 @@ export interface components {
                 ReachyGestureId: "nod";
                 /** ReachyGestureOptionView */
                 ReachyGestureOptionView: {
                     gesture: components["schemas"]["tuntun_core.api.operational_dtos.ReachyView"]["$defs"]["ReachyGestureId"];
                     display_text: components["schemas"]["tuntun_core.api.operational_dtos.ReachyView"]["$defs"]["DisplayText"];
                 };
                 /** @enum {string} */
                 ReachyState: "not_configured" | "ready" | "privacy_blocked" | "unavailable" | "degraded";
             };
         };
+        /** OwnerAccessStatusView */
+        "tuntun_core.api.operational_read_dtos.OwnerAccessStatusView": {
+            /**
+             * Access Mode
+             * @constant
+             */
+            access_mode: "loopback";
+            /** Lan Https */
+            lan_https: null;
+            observed_at: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerAccessStatusView"]["$defs"]["UtcDatetime"];
+            $defs: {
+                /** Format: date-time */
+                UtcDatetime: string;
+            };
+        };
+        /** OwnerReachyStatusView */
+        "tuntun_core.api.operational_read_dtos.OwnerReachyStatusView": {
+            state: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerReachyStatusView"]["$defs"]["ReachyState"];
+            /** Transport Configured */
+            transport_configured: boolean;
+            /** Transport Ready */
+            transport_ready: boolean | null;
+            /** Authenticated Session Available */
+            authenticated_session_available: boolean | null;
+            /** Privacy Closed */
+            privacy_closed: boolean | null;
+            /** Gesture Tests */
+            gesture_tests: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerReachyStatusView"]["$defs"]["ReachyGestureOptionView"][];
+            observed_at: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerReachyStatusView"]["$defs"]["UtcDatetime"];
+            $defs: {
+                DisplayText: string;
+                /** @constant */
+                ReachyGestureId: "nod";
+                /** ReachyGestureOptionView */
+                ReachyGestureOptionView: {
+                    gesture: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerReachyStatusView"]["$defs"]["ReachyGestureId"];
+                    display_text: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerReachyStatusView"]["$defs"]["DisplayText"];
+                };
+                /** @enum {string} */
+                ReachyState: "not_configured" | "ready" | "privacy_blocked" | "unavailable" | "degraded";
+                /** Format: date-time */
+                UtcDatetime: string;
+            };
+        };
         /** ApprovalDecisionFields */
         "tuntun_core.api.owner_admin_dtos.ApprovalDecisionFields": {
             /**
              * Confirmed
              * @constant
              */
             confirmed: true;
         };
         /** ApprovalDecisionRequest */
         "tuntun_core.api.owner_admin_dtos.ApprovalDecisionRequest": {
@@ -18183,27 +18227,27 @@ export interface operations {
     };
     owner_get_reachy: {
         parameters: {
             query?: never;
             header?: never;
             path?: never;
             cookie?: never;
         };
         requestBody?: never;
         responses: {
-            /** @description ReachyView */
+            /** @description OwnerReachyStatusView */
             200: {
                 headers: {
                     [name: string]: unknown;
                 };
                 content: {
-                    "application/json": components["schemas"]["tuntun_core.api.operational_dtos.ReachyView"];
+                    "application/json": components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerReachyStatusView"];
                 };
             };
         };
     };
     owner_post_reachy_gestures_by_gesture_test: {
         parameters: {
             query?: never;
             header: {
                 "Idempotency-Key": string;
             };
@@ -18376,27 +18420,27 @@ export interface operations {
     };
     owner_get_access: {
         parameters: {
             query?: never;
             header?: never;
             path?: never;
             cookie?: never;
         };
         requestBody?: never;
         responses: {
-            /** @description AccessConfigView */
+            /** @description OwnerAccessStatusView */
             200: {
                 headers: {
                     [name: string]: unknown;
                 };
                 content: {
-                    "application/json": components["schemas"]["tuntun_core.api.operational_dtos.AccessConfigView"];
+                    "application/json": components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerAccessStatusView"];
                 };
             };
         };
     };
     owner_patch_access: {
         parameters: {
             query?: never;
             header: {
                 "Idempotency-Key": string;
             };

## apps/admin/src/api/owner-console-client.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/api/owner-console-client.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.ts
index ef949f2..99e8af6 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/api/owner-console-client.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.ts
@@ -1488,26 +1488,21 @@ function validateAdminRead<Key extends AdminReadKey>(
   if (!isValidAdminRead(key, value)) {
     throw new TuntunClientProtocolError(`${key} response is invalid`);
   }
   return value as AdminReadViews[Key];
 }
 
 function isValidAdminRead(key: AdminReadKey, value: unknown): boolean {
   if (!isRecord(value)) return false;
   switch (key) {
     case "access":
-      return (
-        hasExactKeys(value, ["access_mode", "lan_https", "updated_at"]) &&
-        (value.access_mode === "loopback" || value.access_mode === "lan_https") &&
-        (value.lan_https === null || isRecord(value.lan_https)) &&
-        typeof value.updated_at === "string"
-      );
+      return isOwnerAccessStatusView(value);
     case "approvals":
       return isPagedItemsView(value, isApprovalSummaryView);
     case "audit":
       return isPagedItemsView(value, isAuditEventSummaryView);
     case "backups":
       return (
         hasExactKeys(value, ["items", "next_cursor"]) &&
         (value.next_cursor === null ||
           (typeof value.next_cursor === "string" &&
             value.next_cursor.length >= 16 &&
@@ -1561,39 +1556,75 @@ function isValidAdminRead(key: AdminReadKey, value: unknown): boolean {
         hasExactKeys(value, ["passkeys"]) &&
         Array.isArray(value.passkeys) &&
         value.passkeys.length <= 32 &&
         value.passkeys.every(isPasskeyView)
       );
     case "privacy":
       return isPrivacyView(value);
     case "providers":
       return isOwnerProviderListView(value);
     case "reachy":
-      return (
-        hasExactKeys(value, [
-          "gesture_tests",
-          "privacy_blocked",
-          "ready",
-          "state",
-          "updated_at",
-        ]) &&
-        Array.isArray(value.gesture_tests) &&
-        typeof value.privacy_blocked === "boolean" &&
-        typeof value.ready === "boolean" &&
-        typeof value.state === "string" &&
-        typeof value.updated_at === "string"
-      );
+      return isOwnerReachyStatusView(value);
     case "searchStatus":
       return isSearchStatusView(value);
   }
 }
 
+function isOwnerAccessStatusView(value: Record<string, unknown>): boolean {
+  return hasExactKeys(value, ["access_mode", "lan_https", "observed_at"]) &&
+    value.access_mode === "loopback" &&
+    value.lan_https === null &&
+    isUtcRfc3339Timestamp(value.observed_at);
+}
+
+function isOwnerReachyStatusView(value: Record<string, unknown>): boolean {
+  if (!hasExactKeys(value, [
+    "authenticated_session_available",
+    "gesture_tests",
+    "observed_at",
+    "privacy_closed",
+    "state",
+    "transport_configured",
+    "transport_ready",
+  ]) || typeof value.transport_configured !== "boolean" ||
+    !(value.transport_ready === null || typeof value.transport_ready === "boolean") ||
+    !(value.authenticated_session_available === null ||
+      typeof value.authenticated_session_available === "boolean") ||
+    !(value.privacy_closed === null || typeof value.privacy_closed === "boolean") ||
+    !isExactReachyGestureRegistry(value.gesture_tests) ||
+    !isUtcRfc3339Timestamp(value.observed_at)) {
+    return false;
+  }
+
+  let expected: string;
+  if (!value.transport_configured) {
+    expected = "not_configured";
+    if (value.transport_ready !== null ||
+      value.authenticated_session_available !== null) return false;
+  } else if (value.transport_ready === false) {
+    expected = "degraded";
+  } else if (value.transport_ready !== true ||
+    value.authenticated_session_available !== true ||
+    value.privacy_closed === null) {
+    expected = "unavailable";
+  } else {
+    expected = value.privacy_closed ? "privacy_blocked" : "ready";
+  }
+  return value.state === expected;
+}
+
+function isExactReachyGestureRegistry(value: unknown): boolean {
+  return Array.isArray(value) && value.length === 1 && isRecord(value[0]) &&
+    hasExactKeys(value[0], ["display_text", "gesture"]) &&
+    value[0].gesture === "nod" && value[0].display_text === "Nod once.";
+}
+
 function isSearchStatusView(value: Record<string, unknown>): boolean {
   if (
     !hasExactKeys(value, [
       "actual_cost_micro_sgd",
       "citation_status",
       "cloud_state",
       "health",
       "latest_receipt_id",
       "mode",
       "observed_at",

## apps/admin/src/api/owner-console-client.test.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/api/owner-console-client.test.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.test.ts
index 4f23906..abfbaae 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/apps/admin/src/api/owner-console-client.test.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.test.ts
@@ -147,20 +147,114 @@ function searchStatusFixture() {
     pricing_version: "openai-search-pricing-v1",
     provider_review_age_seconds: 60,
     provider_review_version: "openai-search-review-v1",
     reserved_cost_micro_sgd: 2_000,
     schema_version: "1.0",
     search_tool_version: "web-search-v1",
     valid_until: "2026-08-27T09:00:30Z",
   };
 }
 
+function reachyStatusFixture(overrides: Record<string, unknown> = {}) {
+  return {
+    authenticated_session_available: true,
+    gesture_tests: [{display_text: "Nod once.", gesture: "nod"}],
+    observed_at: "2026-09-21T04:30:00Z",
+    privacy_closed: false,
+    state: "ready",
+    transport_configured: true,
+    transport_ready: true,
+    ...overrides,
+  };
+}
+
+const reachyStates = [
+  "not_configured",
+  "ready",
+  "privacy_blocked",
+  "unavailable",
+  "degraded",
+] as const;
+
+function truthfulReachyStatusFixtures() {
+  return [
+    reachyStatusFixture({
+      authenticated_session_available: null,
+      privacy_closed: null,
+      state: "not_configured",
+      transport_configured: false,
+      transport_ready: null,
+    }),
+    reachyStatusFixture({
+      authenticated_session_available: null,
+      privacy_closed: false,
+      state: "not_configured",
+      transport_configured: false,
+      transport_ready: null,
+    }),
+    reachyStatusFixture({
+      authenticated_session_available: null,
+      privacy_closed: true,
+      state: "not_configured",
+      transport_configured: false,
+      transport_ready: null,
+    }),
+    reachyStatusFixture({
+      authenticated_session_available: null,
+      privacy_closed: null,
+      state: "degraded",
+      transport_ready: false,
+    }),
+    reachyStatusFixture({
+      authenticated_session_available: false,
+      privacy_closed: true,
+      state: "degraded",
+      transport_ready: false,
+    }),
+    reachyStatusFixture({
+      authenticated_session_available: true,
+      privacy_closed: false,
+      state: "degraded",
+      transport_ready: false,
+    }),
+    reachyStatusFixture({
+      authenticated_session_available: null,
+      privacy_closed: null,
+      state: "unavailable",
+      transport_ready: null,
+    }),
+    reachyStatusFixture({
+      authenticated_session_available: true,
+      privacy_closed: true,
+      state: "unavailable",
+      transport_ready: null,
+    }),
+    reachyStatusFixture({
+      authenticated_session_available: false,
+      privacy_closed: false,
+      state: "unavailable",
+    }),
+    reachyStatusFixture({
+      authenticated_session_available: null,
+      privacy_closed: true,
+      state: "unavailable",
+    }),
+    reachyStatusFixture({
+      authenticated_session_available: true,
+      privacy_closed: null,
+      state: "unavailable",
+    }),
+    reachyStatusFixture({privacy_closed: true, state: "privacy_blocked"}),
+    reachyStatusFixture(),
+  ];
+}
+
 function providerListFixture() {
   const review = {
     dashboard_sha256: "b".repeat(64),
     expires_at: "2026-12-19T08:00:00.123456Z",
     hard_limit_micros_usd: 100_000_000,
     reviewed_at: "2026-09-20T08:00:00.123456Z",
     source_sha256: "a".repeat(64),
     state: "current",
   };
   const price = (source: string) => ({
@@ -2510,20 +2604,126 @@ describe("owner console browser client", () => {
     const cancelled = vi.fn();
     const client = createAdminApiClient({baseOrigin: "http://127.0.0.1:4173", initialSession: session(),
       signProof: async () => "proof.signature", fetch: async () => new Response(new ReadableStream({cancel: cancelled}), {
         headers: {"Content-Type": "application/octet-stream", "Content-Disposition": 'attachment; filename="backup.ttbk"',
           "Content-Length": String(512 * 1024 * 1024 + 1), "DPoP-Nonce": secondNonce},
       })});
     await expect(client.downloadOneTime(token, {signal: new AbortController().signal})).rejects.toThrow("download exceeds the fixed byte limit");
     expect(cancelled).toHaveBeenCalledOnce(); expect(client.isAuthenticated()).toBe(true);
   });
 
+  it("accepts every truthful Reachy observation state and exact loopback access observation", async () => {
+    for (const payload of truthfulReachyStatusFixtures()) {
+      const client = createAdminApiClient({
+        baseOrigin: "http://127.0.0.1:4173",
+        fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, payload, secondNonce)),
+        initialSession: session(),
+        signProof: async () => "proof.signature",
+      });
+      await expect(client.read("reachy")).resolves.toEqual(payload);
+    }
+
+    const access = {
+      access_mode: "loopback",
+      lan_https: null,
+      observed_at: "2026-09-21T04:30:00+00:00",
+    };
+    const client = createAdminApiClient({
+      baseOrigin: "http://127.0.0.1:4173",
+      fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, access, secondNonce)),
+      initialSession: session(),
+      signProof: async () => "proof.signature",
+    });
+    await expect(client.read("access")).resolves.toEqual(access);
+  });
+
+  it("rejects illegal Reachy facts, non-UTC times, malformed registries, and legacy GET shapes", async () => {
+    const invalidReachy: Record<string, unknown>[] = [];
+    for (const truthful of truthfulReachyStatusFixtures()) {
+      for (const state of reachyStates) {
+        if (state !== truthful.state) invalidReachy.push({...truthful, state});
+      }
+    }
+    invalidReachy.push(
+      reachyStatusFixture({
+        authenticated_session_available: null,
+        state: "not_configured",
+        transport_configured: false,
+        transport_ready: true,
+      }),
+      reachyStatusFixture({transport_configured: 1}),
+      reachyStatusFixture({transport_ready: "true"}),
+      reachyStatusFixture({authenticated_session_available: 1}),
+      reachyStatusFixture({privacy_closed: 0}),
+      reachyStatusFixture({gesture_tests: []}),
+      reachyStatusFixture({
+        gesture_tests: [{display_text: "Wrong label.", gesture: "nod"}],
+      }),
+      reachyStatusFixture({
+        gesture_tests: [
+          {display_text: "Nod once.", gesture: "nod"},
+          {display_text: "Nod once.", gesture: "nod"},
+        ],
+      }),
+      reachyStatusFixture({observed_at: "2026-09-21T12:30:00+08:00"}),
+      reachyStatusFixture({observed_at: "2026-02-30T04:30:00Z"}),
+      reachyStatusFixture({ready: true}),
+      {
+        gesture_tests: [{display_text: "Nod once.", gesture: "nod"}],
+        privacy_blocked: false,
+        ready: true,
+        state: "ready",
+        updated_at: "2026-09-21T04:30:00Z",
+      },
+    );
+    for (const field of [
+      "transport_ready",
+      "authenticated_session_available",
+      "privacy_closed",
+    ] as const) {
+      const missingNullable = reachyStatusFixture();
+      Reflect.deleteProperty(missingNullable, field);
+      invalidReachy.push(missingNullable);
+    }
+
+    for (const payload of invalidReachy) {
+      const client = createAdminApiClient({
+        baseOrigin: "http://127.0.0.1:4173",
+        fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, payload, secondNonce)),
+        initialSession: session(),
+        signProof: async () => "proof.signature",
+      });
+      await expect(client.read("reachy")).rejects.toThrow(
+        "reachy response is invalid",
+      );
+    }
+
+    const invalidAccess = [
+      {access_mode: "lan_https", lan_https: null, observed_at: "2026-09-21T04:30:00Z"},
+      {access_mode: "loopback", observed_at: "2026-09-21T04:30:00Z"},
+      {access_mode: "loopback", lan_https: {}, observed_at: "2026-09-21T04:30:00Z"},
+      {access_mode: "loopback", lan_https: null, observed_at: "2026-09-21T12:30:00+08:00"},
+      {access_mode: "loopback", lan_https: null, updated_at: "2026-09-21T04:30:00Z"},
+    ];
+    for (const payload of invalidAccess) {
+      const client = createAdminApiClient({
+        baseOrigin: "http://127.0.0.1:4173",
+        fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, payload, secondNonce)),
+        initialSession: session(),
+        signProof: async () => "proof.signature",
+      });
+      await expect(client.read("access")).rejects.toThrow(
+        "access response is invalid",
+      );
+    }
+  });
+
   it("reports unauthenticated after the low-level session is cleared", async () => {
     const client = createAdminApiClient({
       baseOrigin: "http://127.0.0.1:4173",
       fetch: vi.fn().mockRejectedValue(new Error("transport failed")),
       initialSession: session(),
       signProof: async () => "proof.signature",
     });
 
     expect(client.isAuthenticated()).toBe(true);
     await expect(client.read("overview")).rejects.toThrow(

## tests/contract/test_owner_operational_read_dtos.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/contract/test_owner_operational_read_dtos.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_operational_read_dtos.py
index e69de29..e8eba09 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/contract/test_owner_operational_read_dtos.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_operational_read_dtos.py
@@ -0,0 +1,326 @@
+from __future__ import annotations
+
+import hashlib
+import json
+from datetime import UTC, datetime, timedelta, timezone
+from typing import Any
+
+import pytest
+from pydantic import ValidationError
+from tuntun_core.api.operational_dtos import AccessConfigView, ReachyView
+
+_OBSERVED_AT = datetime(2026, 9, 21, 4, 30, tzinfo=UTC)
+_STATES = (
+    "not_configured",
+    "ready",
+    "privacy_blocked",
+    "unavailable",
+    "degraded",
+)
+
+
+def _reachy_payload(**overrides: object) -> dict[str, object]:
+    from tuntun_core.api.operational_dtos import REACHY_GESTURE_TEST_REGISTRY
+
+    payload: dict[str, object] = {
+        "state": "ready",
+        "transport_configured": True,
+        "transport_ready": True,
+        "authenticated_session_available": True,
+        "privacy_closed": False,
+        "gesture_tests": REACHY_GESTURE_TEST_REGISTRY,
+        "observed_at": _OBSERVED_AT,
+    }
+    payload.update(overrides)
+    return payload
+
+
+@pytest.mark.parametrize(
+    (
+        "state",
+        "transport_configured",
+        "transport_ready",
+        "authenticated_session_available",
+        "privacy_closed",
+    ),
+    (
+        ("not_configured", False, None, None, None),
+        ("not_configured", False, None, None, False),
+        ("not_configured", False, None, None, True),
+        ("degraded", True, False, None, None),
+        ("degraded", True, False, False, True),
+        ("degraded", True, False, True, False),
+        ("unavailable", True, None, None, None),
+        ("unavailable", True, None, True, True),
+        ("unavailable", True, True, False, False),
+        ("unavailable", True, True, None, True),
+        ("unavailable", True, True, True, None),
+        ("privacy_blocked", True, True, True, True),
+        ("ready", True, True, True, False),
+    ),
+)
+def test_reachy_status_accepts_every_meaningful_first_matching_state_row(
+    state: str,
+    transport_configured: bool,
+    transport_ready: bool | None,
+    authenticated_session_available: bool | None,
+    privacy_closed: bool | None,
+) -> None:
+    from tuntun_core.api.operational_read_dtos import OwnerReachyStatusView
+
+    view = OwnerReachyStatusView.model_validate(
+        _reachy_payload(
+            state=state,
+            transport_configured=transport_configured,
+            transport_ready=transport_ready,
+            authenticated_session_available=authenticated_session_available,
+            privacy_closed=privacy_closed,
+        )
+    )
+
+    assert view.state == state
+    assert view.transport_ready is transport_ready
+    assert view.authenticated_session_available is authenticated_session_available
+    assert view.privacy_closed is privacy_closed
+    assert view.observed_at == _OBSERVED_AT
+
+
+@pytest.mark.parametrize(
+    (
+        "expected_state",
+        "transport_configured",
+        "transport_ready",
+        "authenticated_session_available",
+        "privacy_closed",
+    ),
+    (
+        ("not_configured", False, None, None, True),
+        ("degraded", True, False, True, True),
+        ("unavailable", True, None, True, False),
+        ("unavailable", True, True, False, True),
+        ("unavailable", True, True, True, None),
+        ("privacy_blocked", True, True, True, True),
+        ("ready", True, True, True, False),
+    ),
+)
+def test_reachy_status_rejects_every_illegal_state_for_observed_facts(
+    expected_state: str,
+    transport_configured: bool,
+    transport_ready: bool | None,
+    authenticated_session_available: bool | None,
+    privacy_closed: bool | None,
+) -> None:
+    from tuntun_core.api.operational_read_dtos import OwnerReachyStatusView
+
+    for wrong_state in set(_STATES) - {expected_state}:
+        with pytest.raises(ValidationError, match="inconsistent"):
+            OwnerReachyStatusView.model_validate(
+                _reachy_payload(
+                    state=wrong_state,
+                    transport_configured=transport_configured,
+                    transport_ready=transport_ready,
+                    authenticated_session_available=authenticated_session_available,
+                    privacy_closed=privacy_closed,
+                )
+            )
+
+
+@pytest.mark.parametrize(
+    ("transport_ready", "authenticated_session_available"),
+    ((False, None), (True, None), (None, False), (None, True)),
+)
+def test_unconfigured_reachy_transport_rejects_transport_or_session_facts(
+    transport_ready: bool | None,
+    authenticated_session_available: bool | None,
+) -> None:
+    from tuntun_core.api.operational_read_dtos import OwnerReachyStatusView
+
+    with pytest.raises(ValidationError, match="unconfigured transport facts"):
+        OwnerReachyStatusView.model_validate(
+            _reachy_payload(
+                state="not_configured",
+                transport_configured=False,
+                transport_ready=transport_ready,
+                authenticated_session_available=authenticated_session_available,
+            )
+        )
+
+
+def test_reachy_status_requires_exact_fields_strict_booleans_and_gesture_registry() -> None:
+    from tuntun_core.api.operational_read_dtos import OwnerReachyStatusView
+
+    required_nullable = (
+        "transport_ready",
+        "authenticated_session_available",
+        "privacy_closed",
+    )
+    for field_name in required_nullable:
+        payload = _reachy_payload()
+        del payload[field_name]
+        with pytest.raises(ValidationError, match=field_name):
+            OwnerReachyStatusView.model_validate(payload)
+
+    for field_name in (
+        "transport_configured",
+        "transport_ready",
+        "authenticated_session_available",
+        "privacy_closed",
+    ):
+        for non_bool in (0, 1, "false", "true"):
+            with pytest.raises(ValidationError, match=field_name):
+                OwnerReachyStatusView.model_validate(_reachy_payload(**{field_name: non_bool}))
+
+    invalid_registries: tuple[object, ...] = (
+        (),
+        ({"gesture": "nod", "display_text": "Wrong label."},),
+        ({"gesture": "nod", "display_text": "Nod once."},) * 2,
+        ({"gesture": "wave", "display_text": "Nod once."},),
+    )
+    for gesture_tests in invalid_registries:
+        with pytest.raises(ValidationError):
+            OwnerReachyStatusView.model_validate(_reachy_payload(gesture_tests=gesture_tests))
+
+    for legacy_field in ("ready", "privacy_blocked", "updated_at"):
+        with pytest.raises(ValidationError, match=legacy_field):
+            OwnerReachyStatusView.model_validate(_reachy_payload(**{legacy_field: False}))
+
+
+@pytest.mark.parametrize(
+    "timestamp",
+    (
+        datetime(2026, 9, 21, 4, 30),
+        datetime(2026, 9, 21, 12, 30, tzinfo=timezone(timedelta(hours=8))),
+    ),
+)
+def test_operational_read_models_reject_non_utc_datetime_objects(timestamp: datetime) -> None:
+    from tuntun_core.api.operational_read_dtos import OwnerAccessStatusView, OwnerReachyStatusView
+
+    with pytest.raises(ValidationError, match="UTC|timezone-aware"):
+        OwnerReachyStatusView.model_validate(_reachy_payload(observed_at=timestamp))
+    with pytest.raises(ValidationError, match="UTC|timezone-aware"):
+        OwnerAccessStatusView(
+            access_mode="loopback",
+            lan_https=None,
+            observed_at=timestamp,
+        )
+
+
+@pytest.mark.parametrize(
+    "timestamp",
+    (
+        "2026-09-21T04:30:00",
+        "2026-09-21T12:30:00+08:00",
+        "2026-02-30T04:30:00Z",
+        "not-a-time",
+    ),
+)
+def test_operational_read_models_reject_malformed_or_non_utc_json_datetime(
+    timestamp: str,
+) -> None:
+    from tuntun_core.api.operational_read_dtos import OwnerAccessStatusView, OwnerReachyStatusView
+
+    reachy = _reachy_payload(observed_at=timestamp)
+    reachy["gesture_tests"] = [{"gesture": "nod", "display_text": "Nod once."}]
+    with pytest.raises(ValidationError):
+        OwnerReachyStatusView.model_validate_json(json.dumps(reachy))
+    with pytest.raises(ValidationError):
+        OwnerAccessStatusView.model_validate_json(
+            json.dumps(
+                {
+                    "access_mode": "loopback",
+                    "lan_https": None,
+                    "observed_at": timestamp,
+                }
+            )
+        )
+
+
+def test_access_status_is_exact_loopback_observation_with_required_null() -> None:
+    from tuntun_core.api.operational_read_dtos import OwnerAccessStatusView
+
+    view = OwnerAccessStatusView(
+        access_mode="loopback",
+        lan_https=None,
+        observed_at=_OBSERVED_AT,
+    )
+    assert view.model_dump(mode="json") == {
+        "access_mode": "loopback",
+        "lan_https": None,
+        "observed_at": "2026-09-21T04:30:00Z",
+    }
+
+    invalid_payloads: tuple[dict[str, Any], ...] = (
+        {"access_mode": "lan_https", "lan_https": None, "observed_at": _OBSERVED_AT},
+        {"access_mode": "loopback", "observed_at": _OBSERVED_AT},
+        {
+            "access_mode": "loopback",
+            "lan_https": {},
+            "observed_at": _OBSERVED_AT,
+        },
+        {
+            "access_mode": "loopback",
+            "lan_https": None,
+            "observed_at": _OBSERVED_AT,
+            "updated_at": _OBSERVED_AT,
+        },
+    )
+    for payload in invalid_payloads:
+        with pytest.raises(ValidationError):
+            OwnerAccessStatusView.model_validate(payload)
+
+
+def test_operational_read_registry_contains_only_new_closed_models() -> None:
+    from tuntun_core.api.dtos import OwnerApiModel
+    from tuntun_core.api.operational_read_dtos import (
+        OWNER_OPERATIONAL_READ_DTO_MODELS,
+        OwnerAccessStatusView,
+        OwnerReachyStatusView,
+    )
+
+    assert (
+        OwnerReachyStatusView,
+        OwnerAccessStatusView,
+    ) == OWNER_OPERATIONAL_READ_DTO_MODELS
+    for model in OWNER_OPERATIONAL_READ_DTO_MODELS:
+        assert issubclass(model, OwnerApiModel)
+        assert model.model_config.get("strict") is True
+        assert model.model_config.get("extra") == "forbid"
+        assert model.model_config.get("frozen") is True
+
+    assert tuple(OwnerReachyStatusView.model_fields) == (
+        "state",
+        "transport_configured",
+        "transport_ready",
+        "authenticated_session_available",
+        "privacy_closed",
+        "gesture_tests",
+        "observed_at",
+    )
+    assert tuple(OwnerAccessStatusView.model_fields) == (
+        "access_mode",
+        "lan_https",
+        "observed_at",
+    )
+
+
+def test_reachy_and_access_mutation_era_schemas_remain_unchanged() -> None:
+    expected_hashes = {
+        "ReachyView": "c1b058ea389019d8d7c18b95a123aa21ec056cc37f57c31905a8691b93ceac5b",
+        "AccessConfigView": "6b5f9258a503f563be9e597229a3ec633d503b930e243f9b1b23757676dfa615",
+    }
+    actual_hashes: dict[str, str] = {}
+    for model in (ReachyView, AccessConfigView):
+        canonical = json.dumps(
+            model.model_json_schema(), sort_keys=True, separators=(",", ":")
+        ).encode()
+        actual_hashes[model.__name__] = hashlib.sha256(canonical).hexdigest()
+    assert actual_hashes == expected_hashes
+
+
+def test_reachy_get_does_not_reuse_mutation_era_state() -> None:
+    from tuntun_core.api.route_contract import OWNER_API_V1_ROUTES
+
+    rows = {(route.method, route.path): route.response for route in OWNER_API_V1_ROUTES}
+    assert rows["GET", "/api/v1/reachy"] == "OwnerReachyStatusView"
+    assert rows["GET", "/api/v1/access"] == "OwnerAccessStatusView"
+    assert rows["PATCH", "/api/v1/access"] == "AccessConfigView"

## tests/contract/test_owner_api_contract.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/contract/test_owner_api_contract.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_contract.py
index 85941c4..48caebe 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/contract/test_owner_api_contract.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_contract.py
@@ -156,38 +156,38 @@ EXPECTED_OWNER_API_V1_ROUTES: tuple[tuple[str, str, str, str], ...] = (
     ("GET", "/api/v1/providers", "Empty", "OwnerProviderListView"),
     ("PATCH", "/api/v1/providers/{provider}", "ProviderPatchRequest", "ProviderView"),
     (
         "POST",
         "/api/v1/providers/{provider}/review",
         "ProviderReviewRequest",
         "ProviderReviewView",
     ),
     ("GET", "/api/v1/budget", "Empty", "OwnerBudgetView"),
     ("PATCH", "/api/v1/budget", "BudgetPatchRequest", "BudgetView"),
-    ("GET", "/api/v1/reachy", "Empty", "ReachyView"),
+    ("GET", "/api/v1/reachy", "Empty", "OwnerReachyStatusView"),
     (
         "POST",
         "/api/v1/reachy/gestures/{gesture}/test",
         "GestureTestRequest",
         "AcceptedOperationView",
     ),
     ("GET", "/api/v1/offline", "Empty", "OfflineCapabilityView"),
     (
         "POST",
         "/api/v1/offline/prompts/test",
         "OfflinePromptTestRequest",
         "AcceptedOperationView",
     ),
     ("GET", "/api/v1/privacy", "Empty", "PrivacyView"),
     ("POST", "/api/v1/privacy/activate", "PrivacyActivateRequest", "PrivacyView"),
     ("POST", "/api/v1/privacy/deactivate", "PrivacyDeactivateRequest", "PrivacyView"),
-    ("GET", "/api/v1/access", "Empty", "AccessConfigView"),
+    ("GET", "/api/v1/access", "Empty", "OwnerAccessStatusView"),
     ("PATCH", "/api/v1/access", "AccessConfigPatchRequest", "AccessConfigView"),
     ("GET", "/api/v1/audit", "AuditFilter", "AuditListView"),
     ("POST", "/api/v1/audit/verify", "AuditVerifyRequest", "AuditVerificationView"),
     ("POST", "/api/v1/audit/exports", "AuditExportRequest", "OneTimeDownloadView"),
     ("GET", "/api/v1/backups", "BackupFilter", "BackupListView"),
     ("POST", "/api/v1/backups", "BackupCreateRequest", "BackupView"),
     (
         "POST",
         "/api/v1/backups/{backup_id}/verify",
         "BackupVerifyRequest",

## tests/integration/api/test_owner_app_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/api/test_owner_app_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_app_composition.py
index 9b1ccea..2d6e420 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/integration/api/test_owner_app_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_app_composition.py
@@ -36,20 +36,21 @@ from tuntun_core.api.lifecycle_dtos import (
 )
 from tuntun_core.api.middleware import OwnerApiBoundaryConfig
 from tuntun_core.api.operational_dtos import (
     OFFLINE_PROMPT_TEST_REGISTRY,
     REACHY_GESTURE_TEST_REGISTRY,
     AccessConfigView,
     OfflineCapabilityView,
     PrivacyView,
     ReachyView,
 )
+from tuntun_core.api.operational_read_dtos import OwnerAccessStatusView, OwnerReachyStatusView
 from tuntun_core.api.owner_admin_dtos import (
     ApprovalFilter,
     ApprovalListView,
     ApprovalSummaryView,
     BudgetView,
     OwnerSearchFilter,
     OwnerSearchResultView,
     OwnerSearchView,
     ProviderListView,
 )
@@ -349,28 +350,30 @@ class _Reads:
             reserved_micros_sgd=2_000_000,
             projected_micros_sgd=3_000_000,
             accounting_state="recorded",
             freeze={"state": "none", "reason_code": None, "recorded_at": None},
             state="ok",
             provider_review_state="current",
             pricing_state="current",
             updated_at=None,
         )
 
-    async def reachy(self, context: OwnerRequestContext) -> ReachyView:
+    async def reachy(self, context: OwnerRequestContext) -> OwnerReachyStatusView:
         self._record("reachy", context)
-        return ReachyView(
+        return OwnerReachyStatusView(
             state="ready",
-            ready=True,
-            privacy_blocked=False,
+            transport_configured=True,
+            transport_ready=True,
+            authenticated_session_available=True,
+            privacy_closed=False,
             gesture_tests=REACHY_GESTURE_TEST_REGISTRY,
-            updated_at=_NOW,
+            observed_at=_NOW,
         )
 
     async def offline(self, context: OwnerRequestContext) -> OfflineCapabilityView:
         self._record("offline", context)
         return OfflineCapabilityView(
             state="ready",
             offline_asr_available=True,
             prompt_catalog_version="guest-1",
             prompt_tests=OFFLINE_PROMPT_TEST_REGISTRY,
             updated_at=_NOW,
@@ -379,23 +382,27 @@ class _Reads:
     async def privacy(self, context: OwnerRequestContext) -> PrivacyView:
         self._record("privacy", context)
         return PrivacyView(
             state="inactive",
             local_authority_closed=False,
             edge_acknowledged=False,
             missing_acknowledgements=(),
             updated_at=_NOW,
         )
 
-    async def access(self, context: OwnerRequestContext) -> AccessConfigView:
+    async def access(self, context: OwnerRequestContext) -> OwnerAccessStatusView:
         self._record("access", context)
-        return AccessConfigView(access_mode="loopback", lan_https=None, updated_at=_NOW)
+        return OwnerAccessStatusView(
+            access_mode="loopback",
+            lan_https=None,
+            observed_at=_NOW,
+        )
 
     async def search_status(self, context: OwnerRequestContext) -> SearchStatusV1:
         self._record("search_status", context)
         return SearchStatusV1(
             schema_version="1.0",
             cloud_state="ONLINE_ALLOWED",
             mode=SearchModeSummaryV1(
                 schema_version="1.0",
                 web_mode="controlled",
                 reason_code="search_authorized",
@@ -615,27 +622,29 @@ def _read_ports_with_override(
         ),
         audit_list_reader=reads.audit,
     )
 
 
 def _dependencies(
     *,
     login: _Login,
     sessions: _Sessions,
     reads: OwnerReadPorts,
+    boundary: OwnerApiBoundaryConfig | None = None,
 ) -> OwnerAppDependencies:
+    selected_boundary = boundary or OwnerApiBoundaryConfig(
+        access_mode="loopback",
+        allowed_host="127.0.0.1:8787",
+        allowed_origin="http://127.0.0.1:8787",
+    )
     return OwnerAppDependencies(
-        boundary=OwnerApiBoundaryConfig(
-            access_mode="loopback",
-            allowed_host="127.0.0.1:8787",
-            allowed_origin="http://127.0.0.1:8787",
-        ),
+        boundary=selected_boundary,
         auth=OwnerAuthPorts(
             login=login,
             loopback_proofs=_Proofs(),
             sessions=sessions,
         ),
         reads=reads,
     )
 
 
 def _app() -> tuple[OwnerApiApplication, _Login, _Sessions, _Reads]:
@@ -1924,20 +1933,110 @@ def test_owner_read_routes_expose_no_request_body_or_query_authority() -> None:
 
 def test_owner_app_requires_exact_read_port_bundle() -> None:
     with pytest.raises(TypeError, match="owner read ports"):
         _dependencies(
             login=_Login(),
             sessions=_Sessions(),
             reads=cast(OwnerReadPorts, object()),
         )
 
 
+def test_owner_read_ports_accept_null_or_exact_boundary_metadata() -> None:
+    reads = _Reads()
+    ordinary = _read_ports(reads)
+    boundary = OwnerApiBoundaryConfig(
+        access_mode="loopback",
+        allowed_host="127.0.0.1:8787",
+        allowed_origin="http://127.0.0.1:8787",
+    )
+    bound = replace(ordinary, bound_boundary=boundary)
+
+    assert ordinary.bound_boundary is None
+    assert bound.bound_boundary is boundary
+
+
+def test_owner_read_ports_reject_wrong_type_boundary_metadata() -> None:
+    with pytest.raises(TypeError, match="boundary metadata"):
+        replace(
+            _read_ports(_Reads()),
+            bound_boundary=cast(OwnerApiBoundaryConfig, object()),
+        )
+
+
+def test_owner_app_accepts_matching_read_boundary_identity_without_source_reads() -> None:
+    reads = _Reads()
+    boundary = OwnerApiBoundaryConfig(
+        access_mode="loopback",
+        allowed_host="127.0.0.1:8787",
+        allowed_origin="http://127.0.0.1:8787",
+    )
+    dependencies = _dependencies(
+        login=_Login(),
+        sessions=_Sessions(),
+        reads=replace(_read_ports(reads), bound_boundary=boundary),
+        boundary=boundary,
+    )
+
+    create_owner_app(dependencies)
+
+    assert reads.contexts == {}
+
+
+def test_owner_app_rejects_equal_but_distinct_read_boundary() -> None:
+    app_boundary = OwnerApiBoundaryConfig(
+        access_mode="loopback",
+        allowed_host="127.0.0.1:8787",
+        allowed_origin="http://127.0.0.1:8787",
+    )
+    reads_boundary = OwnerApiBoundaryConfig(
+        access_mode="loopback",
+        allowed_host="127.0.0.1:8787",
+        allowed_origin="http://127.0.0.1:8787",
+    )
+    assert reads_boundary == app_boundary
+    assert reads_boundary is not app_boundary
+
+    with pytest.raises(ValueError, match="boundary metadata"):
+        _dependencies(
+            login=_Login(),
+            sessions=_Sessions(),
+            reads=replace(
+                _read_ports(_Reads()),
+                bound_boundary=reads_boundary,
+            ),
+            boundary=app_boundary,
+        )
+
+
+@pytest.mark.asyncio
+async def test_matching_read_boundary_metadata_does_not_bypass_owner_authentication() -> None:
+    reads = _Reads()
+    boundary = OwnerApiBoundaryConfig(
+        access_mode="loopback",
+        allowed_host="127.0.0.1:8787",
+        allowed_origin="http://127.0.0.1:8787",
+    )
+    app = create_owner_app(
+        _dependencies(
+            login=_Login(),
+            sessions=_Sessions(),
+            reads=replace(_read_ports(reads), bound_boundary=boundary),
+            boundary=boundary,
+        )
+    )
+
+    response = await _request(app, "GET", "/api/v1/reachy")
+
+    assert response.status_code == 401
+    assert "reachy" not in reads.contexts
+
+
 @pytest.mark.asyncio
 @pytest.mark.parametrize(("name", "path"), _READ_ROUTE_CASES)
 async def test_owner_read_route_wrong_port_bundle_fails_closed_without_detail_leakage(
     name: str,
     path: str,
 ) -> None:
     app, _login, _sessions, _reads = _app()
     sentinel = f"wrong-port-bundle-leak-{name}"
 
     class _WrongReadPorts:
@@ -1978,31 +2077,31 @@ async def test_owner_read_route_wrong_result_fails_closed_without_detail_leakage
 
     async def wrong_overview(context: OwnerRequestContext) -> OverviewView:
         return cast(OverviewView, await wrong_result(context))
 
     async def wrong_providers(context: OwnerRequestContext) -> OwnerProviderListView:
         return cast(OwnerProviderListView, await wrong_result(context))
 
     async def wrong_budget(context: OwnerRequestContext) -> OwnerBudgetView:
         return cast(OwnerBudgetView, await wrong_result(context))
 
-    async def wrong_reachy(context: OwnerRequestContext) -> ReachyView:
-        return cast(ReachyView, await wrong_result(context))
+    async def wrong_reachy(context: OwnerRequestContext) -> OwnerReachyStatusView:
+        return cast(OwnerReachyStatusView, await wrong_result(context))
 
     async def wrong_offline(context: OwnerRequestContext) -> OfflineCapabilityView:
         return cast(OfflineCapabilityView, await wrong_result(context))
 
     async def wrong_privacy(context: OwnerRequestContext) -> PrivacyView:
         return cast(PrivacyView, await wrong_result(context))
 
-    async def wrong_access(context: OwnerRequestContext) -> AccessConfigView:
-        return cast(AccessConfigView, await wrong_result(context))
+    async def wrong_access(context: OwnerRequestContext) -> OwnerAccessStatusView:
+        return cast(OwnerAccessStatusView, await wrong_result(context))
 
     async def wrong_search_status(context: OwnerRequestContext) -> SearchStatusV1:
         return cast(SearchStatusV1, await wrong_result(context))
 
     overrides: dict[str, _ReadOverride] = {
         "overview": wrong_overview,
         "providers": wrong_providers,
         "budget": wrong_budget,
         "reachy": wrong_reachy,
         "offline": wrong_offline,
@@ -2078,20 +2177,71 @@ async def test_owner_provider_budget_reads_reject_legacy_mutation_dtos(
 
     response = await _request(app, "GET", path, headers=_owner_headers())
 
     assert response.status_code == 503
     assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
     assert response.headers["cache-control"] == "no-store"
     assert response.headers["dpop-nonce"] == _NEXT_NONCE
     assert name in reads.contexts
 
 
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    ("name", "path"),
+    (
+        ("reachy", "/api/v1/reachy"),
+        ("access", "/api/v1/access"),
+    ),
+)
+async def test_owner_operational_reads_reject_legacy_mutation_dtos(
+    name: str,
+    path: str,
+) -> None:
+    reads = _Reads()
+
+    async def legacy_reachy(context: OwnerRequestContext) -> OwnerReachyStatusView:
+        reads._record("reachy", context)
+        return cast(
+            OwnerReachyStatusView,
+            ReachyView(
+                state="ready",
+                ready=True,
+                privacy_blocked=False,
+                gesture_tests=REACHY_GESTURE_TEST_REGISTRY,
+                updated_at=_NOW,
+            ),
+        )
+
+    async def legacy_access(context: OwnerRequestContext) -> OwnerAccessStatusView:
+        reads._record("access", context)
+        return cast(
+            OwnerAccessStatusView,
+            AccessConfigView(
+                access_mode="loopback",
+                lan_https=None,
+                updated_at=_NOW,
+            ),
+        )
+
+    readers: dict[str, _ReadOverride] = {
+        "reachy": legacy_reachy,
+        "access": legacy_access,
+    }
+    app = _app_with_read_ports(_read_ports_with_override(reads, name=name, reader=readers[name]))
+
+    response = await _request(app, "GET", path, headers=_owner_headers())
+
+    assert response.status_code == 503
+    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
+    assert name in reads.contexts
+
+
 @pytest.mark.asyncio
 async def test_owner_read_route_subclass_result_fails_closed_without_detail_leakage() -> None:
     reads = _Reads()
     sentinel = "subclass-result-leak"
 
     class _OverviewSubclass(OverviewView):
         pass
 
     async def wrong_overview(context: OwnerRequestContext) -> OverviewView:
         reads._record("overview", context)
