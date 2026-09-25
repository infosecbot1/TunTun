# owner-offline-readiness incremental review task-3-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/api/operational_read_dtos.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/api/operational_read_dtos.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/operational_read_dtos.py
index b181283..182a224 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/api/operational_read_dtos.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/operational_read_dtos.py
@@ -1,32 +1,38 @@
 from __future__ import annotations
 
 from datetime import datetime, timedelta
 from typing import Annotated, Final, Literal, Self
 
 from pydantic import AfterValidator, AwareDatetime, Field, model_validator
 from tuntun_core.api.dtos import OwnerApiModel
 from tuntun_core.api.operational_dtos import (
+    OFFLINE_PROMPT_TEST_REGISTRY,
     REACHY_GESTURE_TEST_REGISTRY,
+    OfflinePromptOptionView,
     ReachyGestureOptionView,
     ReachyState,
 )
 
 
 def _require_utc(value: datetime) -> datetime:
     if value.utcoffset() != timedelta(0):
         raise ValueError("timestamp must be UTC")
     return value
 
 
 type UtcDatetime = Annotated[AwareDatetime, AfterValidator(_require_utc)]
 
+type OfflineAsrInitializationState = Literal[
+    "not_configured", "unverified", "checking", "ready", "unavailable", "stale", "stopped"
+]
+
 
 class OwnerReachyStatusView(OwnerApiModel):
     state: ReachyState
     transport_configured: bool
     transport_ready: bool | None
     authenticated_session_available: bool | None
     privacy_closed: bool | None
     gesture_tests: Annotated[
         tuple[ReachyGestureOptionView, ...],
         Field(min_length=1, max_length=8),
@@ -55,22 +61,50 @@ class OwnerReachyStatusView(OwnerApiModel):
             raise ValueError("Reachy gesture registry must be exact")
         return self
 
 
 class OwnerAccessStatusView(OwnerApiModel):
     access_mode: Literal["loopback"]
     lan_https: None
     observed_at: UtcDatetime
 
 
+class OwnerOfflineStatusView(OwnerApiModel):
+    state: Literal["ready", "privacy_blocked", "unavailable"]
+    initialization_state: OfflineAsrInitializationState
+    offline_asr_available: bool
+    privacy_closed: bool | None
+    asr_observed_at: UtcDatetime
+    observed_at: UtcDatetime
+    prompt_catalog_version: Literal["guest-1"]
+    prompt_tests: Annotated[tuple[OfflinePromptOptionView, ...], Field(min_length=9, max_length=9)]
+
+    @model_validator(mode="after")
+    def truthful_observed_state(self) -> Self:
+        available = self.initialization_state == "ready" and self.privacy_closed is not None
+        expected = (
+            ("privacy_blocked" if self.privacy_closed else "ready") if available else "unavailable"
+        )
+        if self.state != expected or self.offline_asr_available is not available:
+            raise ValueError("offline observed state is inconsistent")
+        if self.asr_observed_at > self.observed_at:
+            raise ValueError("ASR observation cannot follow response observation")
+        if self.prompt_tests != OFFLINE_PROMPT_TEST_REGISTRY:
+            raise ValueError("offline prompt registry must be exact")
+        return self
+
+
 OWNER_OPERATIONAL_READ_DTO_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
     OwnerReachyStatusView,
     OwnerAccessStatusView,
+    OwnerOfflineStatusView,
 )
 
 
 __all__ = (
     "OWNER_OPERATIONAL_READ_DTO_MODELS",
     "OwnerAccessStatusView",
+    "OwnerOfflineStatusView",
+    "OfflineAsrInitializationState",
     "OwnerReachyStatusView",
     "UtcDatetime",
 )

## apps/core/src/tuntun_core/api/route_contract.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/api/route_contract.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/route_contract.py
index bf825e1..876e1ca 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/api/route_contract.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/route_contract.py
@@ -187,21 +187,21 @@ OWNER_API_V1_ROUTES: Final[tuple[OwnerApiRoute, ...]] = (
     ),
     _route("GET", "/budget", "Empty", "OwnerBudgetView"),
     _route("PATCH", "/budget", "BudgetPatchRequest", "BudgetView"),
     _route("GET", "/reachy", "Empty", "OwnerReachyStatusView"),
     _route(
         "POST",
         "/reachy/gestures/{gesture}/test",
         "GestureTestRequest",
         "AcceptedOperationView",
     ),
-    _route("GET", "/offline", "Empty", "OfflineCapabilityView"),
+    _route("GET", "/offline", "Empty", "OwnerOfflineStatusView"),
     _route(
         "POST",
         "/offline/prompts/test",
         "OfflinePromptTestRequest",
         "AcceptedOperationView",
     ),
     _route("GET", "/privacy", "Empty", "PrivacyView"),
     _route("POST", "/privacy/activate", "PrivacyActivateRequest", "PrivacyView"),
     _route("POST", "/privacy/deactivate", "PrivacyDeactivateRequest", "PrivacyView"),
     _route("GET", "/access", "Empty", "OwnerAccessStatusView"),

## apps/core/src/tuntun_core/api/owner_reads.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/api/owner_reads.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_reads.py
index 07ed343..de07ef0 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/api/owner_reads.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_reads.py
@@ -1,12 +1,13 @@
 from __future__ import annotations
 
+import inspect
 import re
 from collections.abc import Awaitable, Callable
 from dataclasses import dataclass, fields
 from datetime import datetime
 from enum import Enum
 from typing import Annotated, cast
 from uuid import UUID
 
 from fastapi import HTTPException, Request
 from pydantic import BeforeValidator, Field
@@ -20,29 +21,34 @@ from tuntun_core.api.identity_memory_dtos import (
     MemoryView,
     OpaqueAdminMemoryView,
 )
 from tuntun_core.api.lifecycle_dtos import (
     AuditFilter,
     AuditListView,
     BackupFilter,
     BackupListView,
 )
 from tuntun_core.api.middleware import OwnerApiBoundaryConfig
-from tuntun_core.api.operational_dtos import OfflineCapabilityView, PrivacyView
-from tuntun_core.api.operational_read_dtos import OwnerAccessStatusView, OwnerReachyStatusView
+from tuntun_core.api.operational_dtos import OfflinePromptOptionView, PrivacyView
+from tuntun_core.api.operational_read_dtos import (
+    OwnerAccessStatusView,
+    OwnerOfflineStatusView,
+    OwnerReachyStatusView,
+)
 from tuntun_core.api.owner_admin_dtos import (
     ApprovalFilter,
     ApprovalListView,
     OwnerSearchFilter,
     OwnerSearchView,
 )
 from tuntun_core.api.owner_auth import OwnerRequestContext, revalidate_owner_request_context
+from tuntun_core.api.owner_offline_read import OwnerOfflineReadResult
 from tuntun_core.api.profile_consent_dtos import (
     ConsentListView,
     ConsentView,
     OverviewView,
     ProfileFilter,
     ProfileListView,
     ProfileView,
 )
 from tuntun_core.api.provider_budget_read_dtos import OwnerBudgetView, OwnerProviderListView
 from tuntun_core.api.search_dtos import SearchStatusV1
@@ -69,21 +75,21 @@ def _parse_canonical_uuid_path(value: object) -> UUID:
 type CanonicalUuidPath = Annotated[UUID, BeforeValidator(_parse_canonical_uuid_path)]
 type OpaqueMemoryHandlePath = Annotated[
     str,
     Field(min_length=16, max_length=128, pattern=r"^memh_v1_[A-Za-z0-9_]+$"),
 ]
 
 type OverviewReader = Callable[[OwnerRequestContext], Awaitable[OverviewView]]
 type ProviderListReader = Callable[[OwnerRequestContext], Awaitable[OwnerProviderListView]]
 type BudgetReader = Callable[[OwnerRequestContext], Awaitable[OwnerBudgetView]]
 type ReachyReader = Callable[[OwnerRequestContext], Awaitable[OwnerReachyStatusView]]
-type OfflineCapabilityReader = Callable[[OwnerRequestContext], Awaitable[OfflineCapabilityView]]
+type OfflineCapabilityReader = Callable[[OwnerRequestContext], Awaitable[OwnerOfflineReadResult]]
 type PrivacyReader = Callable[[OwnerRequestContext], Awaitable[PrivacyView]]
 type AccessConfigReader = Callable[[OwnerRequestContext], Awaitable[OwnerAccessStatusView]]
 type PasskeyListReader = Callable[[OwnerRequestContext], Awaitable[PasskeyListView]]
 type ProfileReader = Callable[[OwnerRequestContext, UUID], Awaitable[ProfileView]]
 type ConsentListReader = Callable[[OwnerRequestContext, UUID], Awaitable[ConsentListView]]
 type EnrollmentReader = Callable[[OwnerRequestContext, UUID], Awaitable[EnrollmentView]]
 type MemoryReader = Callable[[OwnerRequestContext, str], Awaitable[MemoryView]]
 type BackupListReader = Callable[[OwnerRequestContext, BackupFilter], Awaitable[BackupListView]]
 type ProfileListReader = Callable[[OwnerRequestContext, ProfileFilter], Awaitable[ProfileListView]]
 type MemoryListReader = Callable[[OwnerRequestContext, MemoryFilter], Awaitable[MemoryListView]]
@@ -139,21 +145,21 @@ class OwnerReadPorts:
 
     async def providers(self, context: OwnerRequestContext) -> OwnerProviderListView:
         return await self.provider_list_reader(context)
 
     async def budget(self, context: OwnerRequestContext) -> OwnerBudgetView:
         return await self.budget_reader(context)
 
     async def reachy(self, context: OwnerRequestContext) -> OwnerReachyStatusView:
         return await self.reachy_reader(context)
 
-    async def offline(self, context: OwnerRequestContext) -> OfflineCapabilityView:
+    async def offline(self, context: OwnerRequestContext) -> OwnerOfflineReadResult:
         return await self.offline_capability_reader(context)
 
     async def privacy(self, context: OwnerRequestContext) -> PrivacyView:
         return await self.privacy_reader(context)
 
     async def access(self, context: OwnerRequestContext) -> OwnerAccessStatusView:
         return await self.access_config_reader(context)
 
     async def passkeys(self, context: OwnerRequestContext) -> PasskeyListView:
         return await self.passkey_list_reader(context)
@@ -280,20 +286,57 @@ async def require_exact_owner_filter_query[
 
     try:
         result = model_type.model_validate(query.model_dump(mode="python"), strict=True)
     except Exception as error:
         raise owner_read_request_invalid() from error
     if type(result) is not model_type:
         raise owner_read_request_invalid()
     return result
 
 
+async def require_exact_owner_offline_read(
+    request: Request,
+    reader: OfflineCapabilityReader,
+    context: OwnerRequestContext,
+) -> OwnerOfflineStatusView:
+    try:
+        pending = await reader(context)
+        if type(pending) is not OwnerOfflineReadResult:
+            raise TypeError("exact offline read result required")
+        pending.__post_init__()
+    except Exception as error:
+        raise owner_read_unavailable() from error
+    await revalidate_owner_request_context(request, context)
+    try:
+        result = pending.finalize()
+        if inspect.iscoroutine(result):
+            result.close()
+        if type(result) is not OwnerOfflineStatusView:
+            raise TypeError("exact offline status required")
+        if set(result.__dict__) != set(OwnerOfflineStatusView.model_fields):
+            raise ValueError("exact offline fields required")
+        if type(result.prompt_tests) is not tuple or any(
+            type(item) is not OfflinePromptOptionView
+            or set(item.__dict__) != set(OfflinePromptOptionView.model_fields)
+            for item in result.prompt_tests
+        ):
+            raise ValueError("exact offline prompt fields required")
+        payload = dict(result.__dict__)
+        payload["prompt_tests"] = tuple(
+            OfflinePromptOptionView.model_validate(dict(item.__dict__), strict=True)
+            for item in result.prompt_tests
+        )
+        return OwnerOfflineStatusView.model_validate(payload, strict=True)
+    except Exception as error:
+        raise owner_read_unavailable() from error
+
+
 async def require_exact_owner_read_model[OwnerReadModel: OwnerApiModel](
     request: Request,
     reader: Callable[[OwnerRequestContext], Awaitable[OwnerReadModel]],
     context: OwnerRequestContext,
     model_type: type[OwnerReadModel],
 ) -> OwnerReadModel:
     try:
         result = await reader(context)
     except Exception as error:
         raise owner_read_unavailable() from error
@@ -491,12 +534,13 @@ __all__ = (
     "SearchStatusReader",
     "owner_read_ports_from_request",
     "owner_read_request_invalid",
     "owner_read_unavailable",
     "reject_owner_read_request_authority",
     "require_exact_owner_argument_read_model",
     "require_exact_owner_consent_read",
     "require_exact_owner_filter_query",
     "require_exact_owner_filtered_read_model",
     "require_exact_owner_memory_read",
+    "require_exact_owner_offline_read",
     "require_exact_owner_read_model",
 )

## apps/core/src/tuntun_core/api/routes/owner_reads.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/api/routes/owner_reads.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/routes/owner_reads.py
index 71f4cf2..ef36514 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/api/routes/owner_reads.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/routes/owner_reads.py
@@ -13,22 +13,26 @@ from tuntun_core.api.identity_memory_dtos import (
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
-from tuntun_core.api.operational_dtos import OfflineCapabilityView, PrivacyView
-from tuntun_core.api.operational_read_dtos import OwnerAccessStatusView, OwnerReachyStatusView
+from tuntun_core.api.operational_dtos import PrivacyView
+from tuntun_core.api.operational_read_dtos import (
+    OwnerAccessStatusView,
+    OwnerOfflineStatusView,
+    OwnerReachyStatusView,
+)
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
@@ -39,20 +43,21 @@ from tuntun_core.api.owner_auth import (
 from tuntun_core.api.owner_reads import (
     CanonicalUuidPath,
     OpaqueMemoryHandlePath,
     owner_read_ports_from_request,
     reject_owner_read_request_authority,
     require_exact_owner_argument_read_model,
     require_exact_owner_consent_read,
     require_exact_owner_filter_query,
     require_exact_owner_filtered_read_model,
     require_exact_owner_memory_read,
+    require_exact_owner_offline_read,
     require_exact_owner_read_model,
 )
 from tuntun_core.api.profile_consent_dtos import (
     ConsentListView,
     OverviewView,
     ProfileFilter,
     ProfileListView,
     ProfileSummaryView,
     ProfileView,
 )
@@ -167,28 +172,27 @@ def register_owner_read_routes(app: FastAPI) -> None:
     ) -> OwnerReachyStatusView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
         return await require_exact_owner_read_model(
             request, ports.reachy, context, OwnerReachyStatusView
         )
 
     async def offline(
         request: Request,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
-    ) -> OfflineCapabilityView:
+    ) -> OwnerOfflineStatusView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
-        return await require_exact_owner_read_model(
+        return await require_exact_owner_offline_read(
             request,
             ports.offline,
             context,
-            OfflineCapabilityView,
         )
 
     async def privacy(
         request: Request,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
     ) -> PrivacyView:
         await reject_owner_read_request_authority(request)
         ports = owner_read_ports_from_request(request)
         return await require_exact_owner_read_model(request, ports.privacy, context, PrivacyView)
 
@@ -409,21 +413,21 @@ def register_owner_read_routes(app: FastAPI) -> None:
         "/api/v1/reachy",
         reachy,
         methods=["GET"],
         response_model=OwnerReachyStatusView,
         name="owner_reads.reachy",
     )
     app.add_api_route(
         "/api/v1/offline",
         offline,
         methods=["GET"],
-        response_model=OfflineCapabilityView,
+        response_model=OwnerOfflineStatusView,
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

## apps/core/src/tuntun_core/api/owner_offline_read.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/api/owner_offline_read.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_offline_read.py
index e69de29..a61d768 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/api/owner_offline_read.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_offline_read.py
@@ -0,0 +1,23 @@
+"""Internal synchronous publication seam; never an HTTP request or response DTO."""
+
+from __future__ import annotations
+
+from collections.abc import Callable
+from dataclasses import dataclass
+
+from tuntun_core.api.operational_read_dtos import OwnerOfflineStatusView
+
+
+@dataclass(frozen=True, slots=True, repr=False)
+class OwnerOfflineReadResult:
+    finalize: Callable[[], OwnerOfflineStatusView]
+
+    def __post_init__(self) -> None:
+        if not callable(self.finalize):
+            raise TypeError("owner offline finalizer must be callable")
+
+    def __repr__(self) -> str:
+        return "OwnerOfflineReadResult()"
+
+
+__all__ = ("OwnerOfflineReadResult",)

## tests/contract/test_owner_operational_read_dtos.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/contract/test_owner_operational_read_dtos.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_operational_read_dtos.py
index e8eba09..eec421a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/contract/test_owner_operational_read_dtos.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_operational_read_dtos.py
@@ -1,20 +1,27 @@
 from __future__ import annotations
 
 import hashlib
 import json
 from datetime import UTC, datetime, timedelta, timezone
 from typing import Any
 
 import pytest
 from pydantic import ValidationError
-from tuntun_core.api.operational_dtos import AccessConfigView, ReachyView
+from tuntun_core.api.operational_dtos import (
+    OFFLINE_PROMPT_TEST_REGISTRY,
+    AccessConfigView,
+    OfflineCapabilityView,
+    OfflinePromptOptionView,
+    OfflinePromptTestRequest,
+    ReachyView,
+)
 
 _OBSERVED_AT = datetime(2026, 9, 21, 4, 30, tzinfo=UTC)
 _STATES = (
     "not_configured",
     "ready",
     "privacy_blocked",
     "unavailable",
     "degraded",
 )
 
@@ -267,26 +274,28 @@ def test_access_status_is_exact_loopback_observation_with_required_null() -> Non
     for payload in invalid_payloads:
         with pytest.raises(ValidationError):
             OwnerAccessStatusView.model_validate(payload)
 
 
 def test_operational_read_registry_contains_only_new_closed_models() -> None:
     from tuntun_core.api.dtos import OwnerApiModel
     from tuntun_core.api.operational_read_dtos import (
         OWNER_OPERATIONAL_READ_DTO_MODELS,
         OwnerAccessStatusView,
+        OwnerOfflineStatusView,
         OwnerReachyStatusView,
     )
 
     assert (
         OwnerReachyStatusView,
         OwnerAccessStatusView,
+        OwnerOfflineStatusView,
     ) == OWNER_OPERATIONAL_READ_DTO_MODELS
     for model in OWNER_OPERATIONAL_READ_DTO_MODELS:
         assert issubclass(model, OwnerApiModel)
         assert model.model_config.get("strict") is True
         assert model.model_config.get("extra") == "forbid"
         assert model.model_config.get("frozen") is True
 
     assert tuple(OwnerReachyStatusView.model_fields) == (
         "state",
         "transport_configured",
@@ -300,27 +309,150 @@ def test_operational_read_registry_contains_only_new_closed_models() -> None:
         "access_mode",
         "lan_https",
         "observed_at",
     )
 
 
 def test_reachy_and_access_mutation_era_schemas_remain_unchanged() -> None:
     expected_hashes = {
         "ReachyView": "c1b058ea389019d8d7c18b95a123aa21ec056cc37f57c31905a8691b93ceac5b",
         "AccessConfigView": "6b5f9258a503f563be9e597229a3ec633d503b930e243f9b1b23757676dfa615",
+        "OfflineCapabilityView": "e0542d1d942658e7303e994ceec4753ba293a50bc74250f4ee3a0dab4e9450d7",
+        "OfflinePromptTestRequest": (
+            "dcf018559ad5179cb5159da509d002a20c768cee5da3d6ff38e0ef56e0dd3950"
+        ),
+        "OfflinePromptOptionView": (
+            "1e0d1edc505009a8785eb2d799b1c922168de136d91d0c0661a495e3764795ee"
+        ),
     }
     actual_hashes: dict[str, str] = {}
-    for model in (ReachyView, AccessConfigView):
+    for model in (
+        ReachyView,
+        AccessConfigView,
+        OfflineCapabilityView,
+        OfflinePromptTestRequest,
+        OfflinePromptOptionView,
+    ):
         canonical = json.dumps(
             model.model_json_schema(), sort_keys=True, separators=(",", ":")
         ).encode()
         actual_hashes[model.__name__] = hashlib.sha256(canonical).hexdigest()
     assert actual_hashes == expected_hashes
 
 
 def test_reachy_get_does_not_reuse_mutation_era_state() -> None:
     from tuntun_core.api.route_contract import OWNER_API_V1_ROUTES
 
     rows = {(route.method, route.path): route.response for route in OWNER_API_V1_ROUTES}
     assert rows["GET", "/api/v1/reachy"] == "OwnerReachyStatusView"
     assert rows["GET", "/api/v1/access"] == "OwnerAccessStatusView"
     assert rows["PATCH", "/api/v1/access"] == "AccessConfigView"
+
+
+def _offline_payload(**overrides: object) -> dict[str, object]:
+    payload: dict[str, object] = {
+        "state": "ready",
+        "initialization_state": "ready",
+        "offline_asr_available": True,
+        "privacy_closed": False,
+        "asr_observed_at": _OBSERVED_AT,
+        "observed_at": _OBSERVED_AT + timedelta(seconds=1),
+        "prompt_catalog_version": "guest-1",
+        "prompt_tests": OFFLINE_PROMPT_TEST_REGISTRY,
+    }
+    payload.update(overrides)
+    return payload
+
+
+@pytest.mark.parametrize(
+    "initialization",
+    (
+        "not_configured",
+        "unverified",
+        "checking",
+        "ready",
+        "unavailable",
+        "stale",
+        "stopped",
+    ),
+)
+@pytest.mark.parametrize("privacy", (True, False, None))
+def test_offline_observation_state_matrix(initialization: str, privacy: bool | None) -> None:
+    from tuntun_core.api.operational_read_dtos import OwnerOfflineStatusView
+
+    available = initialization == "ready" and privacy is not None
+    state = ("privacy_blocked" if privacy else "ready") if available else "unavailable"
+    payload = _offline_payload(
+        initialization_state=initialization,
+        privacy_closed=privacy,
+        state=state,
+        offline_asr_available=available,
+    )
+    view = OwnerOfflineStatusView.model_validate(payload)
+    assert view.initialization_state == initialization
+    assert view.privacy_closed is privacy
+    assert view.offline_asr_available is available
+    assert view.asr_observed_at == _OBSERVED_AT
+    for wrong_state in {"ready", "privacy_blocked", "unavailable"} - {state}:
+        with pytest.raises(ValidationError):
+            OwnerOfflineStatusView.model_validate({**payload, "state": wrong_state})
+    with pytest.raises(ValidationError):
+        OwnerOfflineStatusView.model_validate({**payload, "offline_asr_available": not available})
+
+
+def test_offline_observation_requires_exact_fields_types_times_and_registry() -> None:
+    from tuntun_core.api.operational_read_dtos import OwnerOfflineStatusView
+
+    payload = _offline_payload()
+    assert tuple(OwnerOfflineStatusView.model_fields) == tuple(payload)
+    for name in payload:
+        with pytest.raises(ValidationError):
+            OwnerOfflineStatusView.model_validate(
+                {key: val for key, val in payload.items() if key != name}
+            )
+    invalid = (
+        {"privacy_closed": 0},
+        {"privacy_closed": "false"},
+        {"offline_asr_available": 1},
+        {"offline_asr_available": "true"},
+        {"initialization_state": "initialized"},
+        {"state": "ok"},
+        {"observed_at": _OBSERVED_AT - timedelta(microseconds=1)},
+        {"asr_observed_at": _OBSERVED_AT.replace(tzinfo=None)},
+        {"observed_at": _OBSERVED_AT.astimezone(timezone(timedelta(hours=8)))},
+        {"prompt_catalog_version": "guest-2"},
+        {"prompt_tests": ()},
+        {"prompt_tests": OFFLINE_PROMPT_TEST_REGISTRY[:1]},
+        {"prompt_tests": tuple(reversed(OFFLINE_PROMPT_TEST_REGISTRY))},
+        {"prompt_tests": (OFFLINE_PROMPT_TEST_REGISTRY[0],) * 9},
+        {
+            "prompt_tests": (
+                OFFLINE_PROMPT_TEST_REGISTRY[0].model_copy(update={"display_text": "Changed"}),
+                *OFFLINE_PROMPT_TEST_REGISTRY[1:],
+            )
+        },
+        {"updated_at": _OBSERVED_AT},
+        {"private": "must-not-serialize"},
+    )
+    for override in invalid:
+        with pytest.raises(ValidationError):
+            OwnerOfflineStatusView.model_validate(_offline_payload(**override))
+    encoded = OwnerOfflineStatusView.model_validate(payload).model_dump(mode="json")
+    for name in ("asr_observed_at", "observed_at"):
+        for timestamp in (
+            "not-a-date",
+            "2026-02-30T00:00:00Z",
+            "2026-09-21T00:00:00",
+            "2026-09-21T08:00:00+08:00",
+        ):
+            with pytest.raises(ValidationError):
+                OwnerOfflineStatusView.model_validate_json(json.dumps({**encoded, name: timestamp}))
+    with pytest.raises(ValidationError):
+        OwnerOfflineStatusView.model_validate(
+            OfflineCapabilityView(
+                state="ready",
+                offline_asr_available=True,
+                prompt_catalog_version="guest-1",
+                prompt_tests=OFFLINE_PROMPT_TEST_REGISTRY,
+                updated_at=_OBSERVED_AT,
+            ).model_dump()
+        )

## tests/contract/test_owner_operational_dtos.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/contract/test_owner_operational_dtos.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_operational_dtos.py
index 7c6342a..38f7151 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/contract/test_owner_operational_dtos.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_operational_dtos.py
@@ -12,21 +12,21 @@ from pydantic import ValidationError
 from tuntun_contracts.base import ContractModel
 
 TARGET_OPERATIONAL_ROWS = (
     ("GET", "/api/v1/reachy", "Empty", "OwnerReachyStatusView"),
     (
         "POST",
         "/api/v1/reachy/gestures/{gesture}/test",
         "GestureTestRequest",
         "AcceptedOperationView",
     ),
-    ("GET", "/api/v1/offline", "Empty", "OfflineCapabilityView"),
+    ("GET", "/api/v1/offline", "Empty", "OwnerOfflineStatusView"),
     (
         "POST",
         "/api/v1/offline/prompts/test",
         "OfflinePromptTestRequest",
         "AcceptedOperationView",
     ),
     ("GET", "/api/v1/privacy", "Empty", "PrivacyView"),
     ("POST", "/api/v1/privacy/activate", "PrivacyActivateRequest", "PrivacyView"),
     ("POST", "/api/v1/privacy/deactivate", "PrivacyDeactivateRequest", "PrivacyView"),
     ("GET", "/api/v1/access", "Empty", "OwnerAccessStatusView"),
@@ -278,35 +278,35 @@ def test_current_operational_route_names_and_legacy_registry_are_exact() -> None
         "AccessConfigView",
         "AccessConfigPatchRequest",
     )
     route_names = {row[2] for row in TARGET_OPERATIONAL_ROWS if row[2] != "Empty"} | {
         row[3] for row in TARGET_OPERATIONAL_ROWS if row[3] not in {"204", "Empty"}
     }
     assert route_names == {
         "OwnerReachyStatusView",
         "GestureTestRequest",
         "AcceptedOperationView",
-        "OfflineCapabilityView",
+        "OwnerOfflineStatusView",
         "OfflinePromptTestRequest",
         "PrivacyView",
         "PrivacyActivateRequest",
         "PrivacyDeactivateRequest",
         "OwnerAccessStatusView",
         "AccessConfigPatchRequest",
         "AccessConfigView",
     }
     read_dtos = _module("tuntun_core.api.operational_read_dtos")
     registry = _module("tuntun_core.api.owner_dto_registry")
-    for name in ("OwnerReachyStatusView", "OwnerAccessStatusView"):
+    for name in ("OwnerReachyStatusView", "OwnerAccessStatusView", "OwnerOfflineStatusView"):
         assert registry.OWNER_API_ROUTE_DTO_MODELS_BY_NAME[name] is getattr(read_dtos, name)
 
-    # The legacy registry remains exact even though the two GETs use new DTOs.
+    # The legacy registry remains exact even though the three GETs use new DTOs.
     assert set(expected_names) <= set(operational_dtos.__all__)
 
     routed_models = operational_dtos.OPERATIONAL_ROUTE_DTO_MODELS
     assert type(routed_models) is tuple
     assert tuple(model.__name__ for model in routed_models) == expected_names
     assert len(routed_models) == len(set(routed_models)) == len(expected_names)
     assert {getattr(operational_dtos, name) for name in expected_names} == set(routed_models)
     assert routed_models.count(operational_dtos.AcceptedOperationView) == 1
     assert routed_models.count(operational_dtos.PrivacyActivateRequest) == 1
     assert routed_models.count(operational_dtos.PrivacyDeactivateRequest) == 1

## tests/contract/test_owner_api_contract.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/contract/test_owner_api_contract.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_contract.py
index 48caebe..f6e9b09 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/contract/test_owner_api_contract.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_contract.py
@@ -163,21 +163,21 @@ EXPECTED_OWNER_API_V1_ROUTES: tuple[tuple[str, str, str, str], ...] = (
     ),
     ("GET", "/api/v1/budget", "Empty", "OwnerBudgetView"),
     ("PATCH", "/api/v1/budget", "BudgetPatchRequest", "BudgetView"),
     ("GET", "/api/v1/reachy", "Empty", "OwnerReachyStatusView"),
     (
         "POST",
         "/api/v1/reachy/gestures/{gesture}/test",
         "GestureTestRequest",
         "AcceptedOperationView",
     ),
-    ("GET", "/api/v1/offline", "Empty", "OfflineCapabilityView"),
+    ("GET", "/api/v1/offline", "Empty", "OwnerOfflineStatusView"),
     (
         "POST",
         "/api/v1/offline/prompts/test",
         "OfflinePromptTestRequest",
         "AcceptedOperationView",
     ),
     ("GET", "/api/v1/privacy", "Empty", "PrivacyView"),
     ("POST", "/api/v1/privacy/activate", "PrivacyActivateRequest", "PrivacyView"),
     ("POST", "/api/v1/privacy/deactivate", "PrivacyDeactivateRequest", "PrivacyView"),
     ("GET", "/api/v1/access", "Empty", "OwnerAccessStatusView"),

## tests/integration/api/test_owner_app_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/api/test_owner_app_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_app_composition.py
index 2d6e420..5e849b8 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/api/test_owner_app_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_app_composition.py
@@ -36,38 +36,43 @@ from tuntun_core.api.lifecycle_dtos import (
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
-from tuntun_core.api.operational_read_dtos import OwnerAccessStatusView, OwnerReachyStatusView
+from tuntun_core.api.operational_read_dtos import (
+    OwnerAccessStatusView,
+    OwnerOfflineStatusView,
+    OwnerReachyStatusView,
+)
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
 from tuntun_core.api.owner_app import OwnerApiApplication, OwnerAppDependencies, create_owner_app
 from tuntun_core.api.owner_auth import (
     LoopbackProofRequest,
     LoopbackProofVerification,
     OwnerAuthPorts,
     OwnerRequestContext,
 )
+from tuntun_core.api.owner_offline_read import OwnerOfflineReadResult
 from tuntun_core.api.owner_reads import (
     AccessConfigReader,
     BudgetReader,
     OfflineCapabilityReader,
     OverviewReader,
     OwnerReadPorts,
     OwnerSearchReader,
     PrivacyReader,
     ProviderListReader,
     ReachyReader,
@@ -362,28 +367,33 @@ class _Reads:
         return OwnerReachyStatusView(
             state="ready",
             transport_configured=True,
             transport_ready=True,
             authenticated_session_available=True,
             privacy_closed=False,
             gesture_tests=REACHY_GESTURE_TEST_REGISTRY,
             observed_at=_NOW,
         )
 
-    async def offline(self, context: OwnerRequestContext) -> OfflineCapabilityView:
+    async def offline(self, context: OwnerRequestContext) -> OwnerOfflineReadResult:
         self._record("offline", context)
-        return OfflineCapabilityView(
-            state="ready",
-            offline_asr_available=True,
-            prompt_catalog_version="guest-1",
-            prompt_tests=OFFLINE_PROMPT_TEST_REGISTRY,
-            updated_at=_NOW,
+        return OwnerOfflineReadResult(
+            finalize=lambda: OwnerOfflineStatusView(
+                state="ready",
+                initialization_state="ready",
+                offline_asr_available=True,
+                privacy_closed=False,
+                prompt_catalog_version="guest-1",
+                prompt_tests=OFFLINE_PROMPT_TEST_REGISTRY,
+                asr_observed_at=_NOW,
+                observed_at=_NOW,
+            )
         )
 
     async def privacy(self, context: OwnerRequestContext) -> PrivacyView:
         self._record("privacy", context)
         return PrivacyView(
             state="inactive",
             local_authority_closed=False,
             edge_acknowledged=False,
             missing_acknowledgements=(),
             updated_at=_NOW,
@@ -1860,20 +1870,181 @@ async def test_owner_read_revalidates_session_after_read_before_publication() ->
     )
 
     assert "overview" in reads.contexts
     assert sessions.current_principal_calls == 2
     assert response.status_code == 401
     assert response.headers["cache-control"] == "no-store"
     assert response.headers["dpop-nonce"] == _NEXT_NONCE
     assert "profile_count" not in response.text
 
 
+@pytest.mark.asyncio
+@pytest.mark.parametrize("revoked", (False, True))
+async def test_offline_finalizes_only_after_terminal_owner_revalidation(revoked: bool) -> None:
+    from tuntun_core.api.operational_read_dtos import OwnerOfflineStatusView
+    from tuntun_core.api.owner_offline_read import OwnerOfflineReadResult
+
+    sessions = _Sessions()
+    if revoked:
+        sessions.reject_current_principal_after = 2
+    finalization_calls: list[int] = []
+
+    def finalize() -> OwnerOfflineStatusView:
+        finalization_calls.append(sessions.current_principal_calls)
+        return OwnerOfflineStatusView(
+            state="ready",
+            initialization_state="ready",
+            offline_asr_available=True,
+            privacy_closed=False,
+            asr_observed_at=_NOW,
+            observed_at=_NOW,
+            prompt_catalog_version="guest-1",
+            prompt_tests=OFFLINE_PROMPT_TEST_REGISTRY,
+        )
+
+    async def offline(context: OwnerRequestContext) -> OwnerOfflineReadResult:
+        assert sessions.current_principal_calls == 1
+        return OwnerOfflineReadResult(finalize=finalize)
+
+    app = create_owner_app(
+        _dependencies(
+            login=_Login(),
+            sessions=sessions,
+            reads=replace(_read_ports(_Reads()), offline_capability_reader=offline),
+        )
+    )
+    response = await _request(app, "GET", "/api/v1/offline", headers=_owner_headers())
+    assert response.status_code == (401 if revoked else 200)
+    assert finalization_calls == ([] if revoked else [2])
+    assert response.headers["cache-control"] == "no-store"
+    if not revoked:
+        assert response.json()["initialization_state"] == "ready"
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "kind",
+    (
+        "exception",
+        "dict",
+        "legacy",
+        "constructed",
+        "extra",
+        "envelope",
+        "subclass",
+        "nested_extra",
+        "nested_value",
+    ),
+)
+async def test_offline_finalizer_rejects_malformed_results_without_leakage(kind: str) -> None:
+    from tuntun_core.api.operational_read_dtos import OwnerOfflineStatusView
+    from tuntun_core.api.owner_offline_read import OwnerOfflineReadResult
+
+    def finalize() -> OwnerOfflineStatusView:
+        if kind == "exception":
+            raise RuntimeError("private-offline-detail")
+        if kind == "dict":
+            return cast(OwnerOfflineStatusView, {"private": "private-offline-detail"})
+        if kind == "legacy":
+            return cast(
+                OwnerOfflineStatusView,
+                OfflineCapabilityView(
+                    state="ready",
+                    offline_asr_available=True,
+                    prompt_catalog_version="guest-1",
+                    prompt_tests=OFFLINE_PROMPT_TEST_REGISTRY,
+                    updated_at=_NOW,
+                ),
+            )
+        view = OwnerOfflineStatusView(
+            state="ready",
+            initialization_state="ready",
+            offline_asr_available=True,
+            privacy_closed=False,
+            asr_observed_at=_NOW,
+            observed_at=_NOW,
+            prompt_catalog_version="guest-1",
+            prompt_tests=OFFLINE_PROMPT_TEST_REGISTRY,
+        )
+        if kind == "constructed":
+            return view.model_copy(update={"offline_asr_available": "true"})
+        if kind == "subclass":
+
+            class Subclass(OwnerOfflineStatusView):
+                pass
+
+            return Subclass(**view.model_dump())
+        if kind in {"nested_extra", "nested_value"}:
+            option = OFFLINE_PROMPT_TEST_REGISTRY[0].model_copy()
+            if kind == "nested_extra":
+                option.__dict__["private"] = "private-offline-detail"
+            else:
+
+                class NonString:
+                    def __eq__(self, other: object) -> bool:
+                        return True
+
+                option.__dict__["catalog_version"] = NonString()
+            return view.model_copy(
+                update={"prompt_tests": (option, *OFFLINE_PROMPT_TEST_REGISTRY[1:])}
+            )
+        view.__dict__["private"] = "private-offline-detail"
+        return view
+
+    async def offline(context: OwnerRequestContext) -> OwnerOfflineReadResult:
+        result = OwnerOfflineReadResult(finalize=finalize)
+        if kind == "envelope":
+            object.__setattr__(result, "finalize", "private-offline-detail")
+        return result
+
+    app = _app_with_read_ports(replace(_read_ports(_Reads()), offline_capability_reader=offline))
+    response = await _request(app, "GET", "/api/v1/offline", headers=_owner_headers())
+    assert response.status_code == 503
+    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
+    assert "private-offline-detail" not in response.text
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("stage", ("reader", "finalizer"))
+async def test_offline_cancellation_is_not_an_unavailable_response(stage: str) -> None:
+    import asyncio
+
+    def finalize() -> OwnerOfflineStatusView:
+        raise asyncio.CancelledError()
+
+    async def offline(context: OwnerRequestContext) -> OwnerOfflineReadResult:
+        if stage == "reader":
+            raise asyncio.CancelledError()
+        return OwnerOfflineReadResult(finalize=finalize)
+
+    app = _app_with_read_ports(replace(_read_ports(_Reads()), offline_capability_reader=offline))
+    with pytest.raises(asyncio.CancelledError):
+        await _request(app, "GET", "/api/v1/offline", headers=_owner_headers())
+
+
+@pytest.mark.asyncio
+async def test_offline_rejects_async_finalizer_without_executing_it() -> None:
+    calls: list[str] = []
+
+    async def finalize() -> OwnerOfflineStatusView:
+        calls.append("unexpected async work")
+        raise AssertionError("must not execute")
+
+    async def offline(context: OwnerRequestContext) -> OwnerOfflineReadResult:
+        return OwnerOfflineReadResult(finalize=cast(object, finalize))  # type: ignore[arg-type]
+
+    app = _app_with_read_ports(replace(_read_ports(_Reads()), offline_capability_reader=offline))
+    response = await _request(app, "GET", "/api/v1/offline", headers=_owner_headers())
+    assert response.status_code == 503
+    assert calls == []
+
+
 @pytest.mark.asyncio
 @pytest.mark.parametrize(("name", "path"), _READ_ROUTE_CASES)
 async def test_owner_read_routes_reject_query_and_body_before_reader_invocation(
     name: str,
     path: str,
 ) -> None:
     app, _login, _sessions, reads = _app()
 
     query_response = await _request(
         app,
@@ -2080,22 +2251,22 @@ async def test_owner_read_route_wrong_result_fails_closed_without_detail_leakage
 
     async def wrong_providers(context: OwnerRequestContext) -> OwnerProviderListView:
         return cast(OwnerProviderListView, await wrong_result(context))
 
     async def wrong_budget(context: OwnerRequestContext) -> OwnerBudgetView:
         return cast(OwnerBudgetView, await wrong_result(context))
 
     async def wrong_reachy(context: OwnerRequestContext) -> OwnerReachyStatusView:
         return cast(OwnerReachyStatusView, await wrong_result(context))
 
-    async def wrong_offline(context: OwnerRequestContext) -> OfflineCapabilityView:
-        return cast(OfflineCapabilityView, await wrong_result(context))
+    async def wrong_offline(context: OwnerRequestContext) -> OwnerOfflineReadResult:
+        return cast(OwnerOfflineReadResult, await wrong_result(context))
 
     async def wrong_privacy(context: OwnerRequestContext) -> PrivacyView:
         return cast(PrivacyView, await wrong_result(context))
 
     async def wrong_access(context: OwnerRequestContext) -> OwnerAccessStatusView:
         return cast(OwnerAccessStatusView, await wrong_result(context))
 
     async def wrong_search_status(context: OwnerRequestContext) -> SearchStatusV1:
         return cast(SearchStatusV1, await wrong_result(context))
 

## apps/admin/src/api/owner-console-client.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/api/owner-console-client.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.ts
index 99e8af6..3f846d0 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/api/owner-console-client.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.ts
@@ -1515,34 +1515,21 @@ function isValidAdminRead(key: AdminReadKey, value: unknown): boolean {
     case "profiles":
       return (
         hasExactKeys(value, ["next_cursor", "profiles"]) &&
         (value.next_cursor === null || (typeof value.next_cursor === "string" &&
           /^[A-Za-z0-9_-]{16,512}$/u.test(value.next_cursor))) &&
         isArrayOf(value.profiles, isProfileSummaryView)
       );
     case "budget":
       return isOwnerBudgetView(value);
     case "offline":
-      return (
-        hasExactKeys(value, [
-          "offline_asr_available",
-          "prompt_catalog_version",
-          "prompt_tests",
-          "state",
-          "updated_at",
-        ]) &&
-        typeof value.offline_asr_available === "boolean" &&
-        typeof value.prompt_catalog_version === "string" &&
-        Array.isArray(value.prompt_tests) &&
-        typeof value.state === "string" &&
-        typeof value.updated_at === "string"
-      );
+      return isOwnerOfflineStatusView(value);
     case "overview":
       return (
         hasExactKeys(value, [
           "active_profile_count",
           "consent_health",
           "generated_at",
           "pending_operation_count",
           "profile_count",
         ]) &&
         Number.isSafeInteger(value.active_profile_count) &&
@@ -1562,20 +1549,59 @@ function isValidAdminRead(key: AdminReadKey, value: unknown): boolean {
       return isPrivacyView(value);
     case "providers":
       return isOwnerProviderListView(value);
     case "reachy":
       return isOwnerReachyStatusView(value);
     case "searchStatus":
       return isSearchStatusView(value);
   }
 }
 
+const offlineInitializationStates = [
+  "not_configured", "unverified", "checking", "ready", "unavailable", "stale", "stopped",
+];
+const offlinePromptRegistry = ([
+  ["guest_cloud_stt", "STT"],
+  ["guest_cloud_reasoning", "reasoning"],
+  ["guest_cloud_tts", "TTS"],
+] as const).flatMap(([prompt_id, label]) => ([
+  ["en", ""], ["hi", " Hindi"], ["hinglish", " Hinglish"],
+] as const).map(([language, languageLabel]) => ({
+  prompt_id, language, catalog_version: "guest-1",
+  display_text: `Cloud ${label}${languageLabel} consent prompt.`,
+})));
+
+function isOwnerOfflineStatusView(value: Record<string, unknown>): boolean {
+  if (!hasExactKeys(value, [
+    "state", "initialization_state", "offline_asr_available", "privacy_closed",
+    "asr_observed_at", "observed_at", "prompt_catalog_version", "prompt_tests",
+  ]) || typeof value.initialization_state !== "string" ||
+    !offlineInitializationStates.includes(value.initialization_state) ||
+    typeof value.offline_asr_available !== "boolean" ||
+    !(value.privacy_closed === null || typeof value.privacy_closed === "boolean") ||
+    !isUtcRfc3339Timestamp(value.asr_observed_at) ||
+    !isUtcRfc3339Timestamp(value.observed_at) ||
+    compareAwareRfc3339Timestamps(value.asr_observed_at, value.observed_at) > 0 ||
+    value.prompt_catalog_version !== "guest-1" ||
+    !Array.isArray(value.prompt_tests) || value.prompt_tests.length !== offlinePromptRegistry.length ||
+    !value.prompt_tests.every((item: unknown, index: number) => {
+      const expected = offlinePromptRegistry[index];
+      return expected !== undefined && isRecord(item) &&
+        hasExactKeys(item, ["prompt_id", "language", "catalog_version", "display_text"]) &&
+        item.prompt_id === expected.prompt_id && item.language === expected.language &&
+        item.catalog_version === expected.catalog_version && item.display_text === expected.display_text;
+    })) return false;
+  const available = value.initialization_state === "ready" && value.privacy_closed !== null;
+  const expected = available ? (value.privacy_closed ? "privacy_blocked" : "ready") : "unavailable";
+  return value.offline_asr_available === available && value.state === expected;
+}
+
 function isOwnerAccessStatusView(value: Record<string, unknown>): boolean {
   return hasExactKeys(value, ["access_mode", "lan_https", "observed_at"]) &&
     value.access_mode === "loopback" &&
     value.lan_https === null &&
     isUtcRfc3339Timestamp(value.observed_at);
 }
 
 function isOwnerReachyStatusView(value: Record<string, unknown>): boolean {
   if (!hasExactKeys(value, [
     "authenticated_session_available",

## apps/admin/src/api/owner-console-client.test.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/api/owner-console-client.test.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.test.ts
index abfbaae..8620d90 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/api/owner-console-client.test.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/owner-console-client.test.ts
@@ -160,20 +160,39 @@ function reachyStatusFixture(overrides: Record<string, unknown> = {}) {
     gesture_tests: [{display_text: "Nod once.", gesture: "nod"}],
     observed_at: "2026-09-21T04:30:00Z",
     privacy_closed: false,
     state: "ready",
     transport_configured: true,
     transport_ready: true,
     ...overrides,
   };
 }
 
+function offlineStatusFixture(overrides: Record<string, unknown> = {}) {
+  const prompt_tests = ([
+    ["guest_cloud_stt", "STT"],
+    ["guest_cloud_reasoning", "reasoning"],
+    ["guest_cloud_tts", "TTS"],
+  ] as const).flatMap(([prompt_id, label]) => ([
+    ["en", ""], ["hi", " Hindi"], ["hinglish", " Hinglish"],
+  ] as const).map(([language, languageLabel]) => ({
+    prompt_id, language, catalog_version: "guest-1",
+    display_text: `Cloud ${label}${languageLabel} consent prompt.`,
+  })));
+  return {
+    state: "ready", initialization_state: "ready", offline_asr_available: true,
+    privacy_closed: false, prompt_catalog_version: "guest-1", prompt_tests,
+    asr_observed_at: "2026-09-21T04:30:00Z", observed_at: "2026-09-21T04:31:00Z",
+    ...overrides,
+  };
+}
+
 const reachyStates = [
   "not_configured",
   "ready",
   "privacy_blocked",
   "unavailable",
   "degraded",
 ] as const;
 
 function truthfulReachyStatusFixtures() {
   return [
@@ -2629,20 +2648,76 @@ describe("owner console browser client", () => {
     };
     const client = createAdminApiClient({
       baseOrigin: "http://127.0.0.1:4173",
       fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, access, secondNonce)),
       initialSession: session(),
       signProof: async () => "proof.signature",
     });
     await expect(client.read("access")).resolves.toEqual(access);
   });
 
+  it("accepts only consistent offline initialization and privacy observations", async () => {
+    for (const initialization_state of ["not_configured", "unverified", "checking", "ready", "unavailable", "stale", "stopped"]) {
+      for (const privacy_closed of [true, false, null]) {
+        const offline_asr_available = initialization_state === "ready" && privacy_closed !== null;
+        const state = offline_asr_available ? (privacy_closed ? "privacy_blocked" : "ready") : "unavailable";
+        const payload = offlineStatusFixture({initialization_state, privacy_closed, offline_asr_available, state});
+        const client = createAdminApiClient({baseOrigin: "http://127.0.0.1:4173",
+          fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, payload, secondNonce)),
+          initialSession: session(), signProof: async () => "proof.signature"});
+        await expect(client.read("offline")).resolves.toEqual(payload);
+      }
+    }
+  });
+
+  it("rejects malformed offline observations, contradictory facts and legacy GETs", async () => {
+    const invalid: Record<string, unknown>[] = [];
+    for (const initialization_state of ["not_configured", "unverified", "checking", "ready", "unavailable", "stale", "stopped"]) {
+      for (const privacy_closed of [true, false, null]) {
+        const available = initialization_state === "ready" && privacy_closed !== null;
+        const state = available ? (privacy_closed ? "privacy_blocked" : "ready") : "unavailable";
+        for (const wrong of ["ready", "privacy_blocked", "unavailable"].filter(value => value !== state)) {
+          invalid.push(offlineStatusFixture({initialization_state, privacy_closed, state: wrong, offline_asr_available: available}));
+        }
+        invalid.push(offlineStatusFixture({initialization_state, privacy_closed, state, offline_asr_available: !available}));
+      }
+    }
+    const canonical = offlineStatusFixture();
+    for (const key of Object.keys(canonical)) {
+      const missing = {...canonical}; Reflect.deleteProperty(missing, key); invalid.push(missing);
+    }
+    invalid.push(
+      offlineStatusFixture({privacy_closed: 0}), offlineStatusFixture({offline_asr_available: "true"}),
+      offlineStatusFixture({initialization_state: "initialized"}), offlineStatusFixture({state: "ok"}),
+      offlineStatusFixture({observed_at: "2026-09-21T04:29:59.999999Z"}),
+      offlineStatusFixture({asr_observed_at: "2026-09-21T04:31:00.000001Z"}),
+      offlineStatusFixture({observed_at: "2026-02-30T00:00:00Z"}),
+      offlineStatusFixture({observed_at: "2026-09-21T12:31:00+08:00"}),
+      offlineStatusFixture({asr_observed_at: "2026-09-21T04:30:00"}),
+      offlineStatusFixture({asr_observed_at: "garbage"}),
+      offlineStatusFixture({prompt_catalog_version: "guest-2"}),
+      offlineStatusFixture({prompt_tests: canonical.prompt_tests.slice(0, 1)}),
+      offlineStatusFixture({prompt_tests: [...canonical.prompt_tests].reverse()}),
+      offlineStatusFixture({prompt_tests: canonical.prompt_tests.map(item => ({...item, display_text: "Changed"}))}),
+      offlineStatusFixture({prompt_tests: canonical.prompt_tests.map(item => ({...item, private: "secret"}))}),
+      offlineStatusFixture({private: "secret"}), offlineStatusFixture({updated_at: canonical.observed_at}),
+      {state: "ready", offline_asr_available: true, prompt_catalog_version: "guest-1",
+        prompt_tests: canonical.prompt_tests, updated_at: canonical.observed_at},
+    );
+    for (const payload of invalid) {
+      const client = createAdminApiClient({baseOrigin: "http://127.0.0.1:4173",
+        fetch: vi.fn().mockResolvedValueOnce(jsonResponse(200, payload, secondNonce)),
+        initialSession: session(), signProof: async () => "proof.signature"});
+      await expect(client.read("offline")).rejects.toThrow("offline response is invalid");
+    }
+  });
+
   it("rejects illegal Reachy facts, non-UTC times, malformed registries, and legacy GET shapes", async () => {
     const invalidReachy: Record<string, unknown>[] = [];
     for (const truthful of truthfulReachyStatusFixtures()) {
       for (const state of reachyStates) {
         if (state !== truthful.state) invalidReachy.push({...truthful, state});
       }
     }
     invalidReachy.push(
       reachyStatusFixture({
         authenticated_session_available: null,

## packages/contracts/openapi/admin-v1.yaml

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/packages/contracts/openapi/admin-v1.yaml b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/openapi/admin-v1.yaml
index 4900563..2a4eed1 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/packages/contracts/openapi/admin-v1.yaml
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/openapi/admin-v1.yaml
@@ -1515,31 +1515,31 @@ paths:
         '428':
           description: Exact action-bound step-up is required
           content:
             application/json:
               schema:
                 $ref: '#/components/schemas/tuntun_core.api.dtos.StepUpRequiredView'
   /api/v1/offline:
     get:
       operationId: owner_get_offline
       x-tuntun-request-dto: Empty
-      x-tuntun-response-dto: OfflineCapabilityView
+      x-tuntun-response-dto: OwnerOfflineStatusView
       security:
       - TuntunAuthorization: []
         TuntunDPoP: []
       responses:
         '200':
-          description: OfflineCapabilityView
+          description: OwnerOfflineStatusView
           content:
             application/json:
               schema:
-                $ref: '#/components/schemas/tuntun_core.api.operational_dtos.OfflineCapabilityView'
+                $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView'
   /api/v1/offline/prompts/test:
     post:
       operationId: owner_post_offline_prompts_test
       x-tuntun-request-dto: OfflinePromptTestRequest
       x-tuntun-response-dto: AcceptedOperationView
       security:
       - TuntunAuthorization: []
         TuntunDPoP: []
       requestBody:
         required: true
@@ -23023,20 +23023,114 @@ components:
           title: Lan Https
           type: 'null'
         observed_at:
           $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerAccessStatusView/$defs/UtcDatetime'
       required:
       - access_mode
       - lan_https
       - observed_at
       title: OwnerAccessStatusView
       type: object
+    tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView:
+      $defs:
+        DisplayText:
+          maxLength: 256
+          minLength: 1
+          type: string
+        OfflineAsrInitializationState:
+          enum:
+          - not_configured
+          - unverified
+          - checking
+          - ready
+          - unavailable
+          - stale
+          - stopped
+          type: string
+        OfflinePromptOptionView:
+          additionalProperties: false
+          properties:
+            prompt_id:
+              enum:
+              - guest_cloud_stt
+              - guest_cloud_reasoning
+              - guest_cloud_tts
+              title: Prompt Id
+              type: string
+            language:
+              enum:
+              - en
+              - hi
+              - hinglish
+              title: Language
+              type: string
+            catalog_version:
+              const: guest-1
+              title: Catalog Version
+              type: string
+            display_text:
+              $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView/$defs/DisplayText'
+          required:
+          - prompt_id
+          - language
+          - catalog_version
+          - display_text
+          title: OfflinePromptOptionView
+          type: object
+        UtcDatetime:
+          format: date-time
+          type: string
+      additionalProperties: false
+      properties:
+        state:
+          enum:
+          - ready
+          - privacy_blocked
+          - unavailable
+          title: State
+          type: string
+        initialization_state:
+          $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView/$defs/OfflineAsrInitializationState'
+        offline_asr_available:
+          title: Offline Asr Available
+          type: boolean
+        privacy_closed:
+          anyOf:
+          - type: boolean
+          - type: 'null'
+          title: Privacy Closed
+        asr_observed_at:
+          $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView/$defs/UtcDatetime'
+        observed_at:
+          $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView/$defs/UtcDatetime'
+        prompt_catalog_version:
+          const: guest-1
+          title: Prompt Catalog Version
+          type: string
+        prompt_tests:
+          items:
+            $ref: '#/components/schemas/tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView/$defs/OfflinePromptOptionView'
+          maxItems: 9
+          minItems: 9
+          title: Prompt Tests
+          type: array
+      required:
+      - state
+      - initialization_state
+      - offline_asr_available
+      - privacy_closed
+      - asr_observed_at
+      - observed_at
+      - prompt_catalog_version
+      - prompt_tests
+      title: OwnerOfflineStatusView
+      type: object
     tuntun_core.api.operational_read_dtos.OwnerReachyStatusView:
       $defs:
         DisplayText:
           maxLength: 256
           minLength: 1
           type: string
         ReachyGestureId:
           const: nod
           type: string
         ReachyGestureOptionView:

## apps/admin/src/api/generated/admin-v1.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/api/generated/admin-v1.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/generated/admin-v1.ts
index b22893a..977bd3d 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/admin/src/api/generated/admin-v1.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/generated/admin-v1.ts
@@ -12563,20 +12563,68 @@ export interface components {
              */
             access_mode: "loopback";
             /** Lan Https */
             lan_https: null;
             observed_at: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerAccessStatusView"]["$defs"]["UtcDatetime"];
             $defs: {
                 /** Format: date-time */
                 UtcDatetime: string;
             };
         };
+        /** OwnerOfflineStatusView */
+        "tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView": {
+            /**
+             * State
+             * @enum {string}
+             */
+            state: "ready" | "privacy_blocked" | "unavailable";
+            initialization_state: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView"]["$defs"]["OfflineAsrInitializationState"];
+            /** Offline Asr Available */
+            offline_asr_available: boolean;
+            /** Privacy Closed */
+            privacy_closed: boolean | null;
+            asr_observed_at: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView"]["$defs"]["UtcDatetime"];
+            observed_at: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView"]["$defs"]["UtcDatetime"];
+            /**
+             * Prompt Catalog Version
+             * @constant
+             */
+            prompt_catalog_version: "guest-1";
+            /** Prompt Tests */
+            prompt_tests: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView"]["$defs"]["OfflinePromptOptionView"][];
+            $defs: {
+                DisplayText: string;
+                /** @enum {string} */
+                OfflineAsrInitializationState: "not_configured" | "unverified" | "checking" | "ready" | "unavailable" | "stale" | "stopped";
+                /** OfflinePromptOptionView */
+                OfflinePromptOptionView: {
+                    /**
+                     * Prompt Id
+                     * @enum {string}
+                     */
+                    prompt_id: "guest_cloud_stt" | "guest_cloud_reasoning" | "guest_cloud_tts";
+                    /**
+                     * Language
+                     * @enum {string}
+                     */
+                    language: "en" | "hi" | "hinglish";
+                    /**
+                     * Catalog Version
+                     * @constant
+                     */
+                    catalog_version: "guest-1";
+                    display_text: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView"]["$defs"]["DisplayText"];
+                };
+                /** Format: date-time */
+                UtcDatetime: string;
+            };
+        };
         /** OwnerReachyStatusView */
         "tuntun_core.api.operational_read_dtos.OwnerReachyStatusView": {
             state: components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerReachyStatusView"]["$defs"]["ReachyState"];
             /** Transport Configured */
             transport_configured: boolean;
             /** Transport Ready */
             transport_ready: boolean | null;
             /** Authenticated Session Available */
             authenticated_session_available: boolean | null;
             /** Privacy Closed */
@@ -18284,27 +18332,27 @@ export interface operations {
     };
     owner_get_offline: {
         parameters: {
             query?: never;
             header?: never;
             path?: never;
             cookie?: never;
         };
         requestBody?: never;
         responses: {
-            /** @description OfflineCapabilityView */
+            /** @description OwnerOfflineStatusView */
             200: {
                 headers: {
                     [name: string]: unknown;
                 };
                 content: {
-                    "application/json": components["schemas"]["tuntun_core.api.operational_dtos.OfflineCapabilityView"];
+                    "application/json": components["schemas"]["tuntun_core.api.operational_read_dtos.OwnerOfflineStatusView"];
                 };
             };
         };
     };
     owner_post_offline_prompts_test: {
         parameters: {
             query?: never;
             header: {
                 "Idempotency-Key": string;
             };
