# Incremental owner-backup task 2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty paths compared with captured turn baseline, clean paths with HEAD, new paths with empty.


## apps/core/src/tuntun_core/api/lifecycle_dtos.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/api/lifecycle_dtos.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/lifecycle_dtos.py
index 587913e..78b0bef 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/api/lifecycle_dtos.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/lifecycle_dtos.py
@@ -40,21 +40,24 @@ type BackupLifecycleState = Literal[
     "failed",
     "expired",
 ]
 type BackupIntegrityState = Literal["not_verified", "verified", "failed", "unavailable"]
 type BackupCreateScope = Literal["owner_private_data"]
 type BackupConfirmationLabel = Annotated[
     str,
     Field(
         min_length=8,
         max_length=128,
-        pattern=r"^backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}$",
+        pattern=(
+            r"^(?:backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}"
+            r"|post-deletion-[0-9a-f]{12}-[0-9a-f]{12})$"
+        ),
     ),
 ]
 type LifecycleCountBand = Literal["none", "single", "few", "many"]
 type LifecycleSizeBand = Literal["empty", "small", "medium", "large"]
 type SafeLifecycleCode = Annotated[
     str,
     Field(min_length=1, max_length=128, pattern=_NO_CONTROL_CHARS_PATTERN),
 ]
 type IntegrityHashHex = Annotated[
     str,
@@ -182,34 +185,51 @@ class AuditVerificationView(LifecycleOwnerApiModel):
             raise ValueError("unavailable audit verification must not expose chain details")
         return self
 
 
 class AuditExportRequest(LifecycleBoundMutationRequest):
     format: AuditExportFormat
     start_audit_handle: OpaqueAuditHandle | None = None
     end_audit_handle: OpaqueAuditHandle | None = None
 
 
+class BackupFilter(LifecycleOwnerApiModel):
+    cursor: OpaqueLifecycleCursor | None = None
+
+
 class BackupSummaryView(LifecycleOwnerApiModel):
     backup_handle: OpaqueBackupHandle
-    confirmation_label: BackupConfirmationLabel
+    confirmation_label: BackupConfirmationLabel | None
     state: BackupLifecycleState
     created_at: AwareDatetime
     completed_at: AwareDatetime | None
     expires_at: AwareDatetime | None
-    size_band: LifecycleSizeBand
-    chunk_count_band: LifecycleCountBand
+    size_band: LifecycleSizeBand | None
+    chunk_count_band: LifecycleCountBand | None
     integrity_state: BackupIntegrityState
     manifest_hash_hex: IntegrityHashHex | None
 
     @model_validator(mode="after")
     def backup_lifecycle_summary_is_consistent(self) -> Self:
+        public_metadata = (
+            self.confirmation_label,
+            self.size_band,
+            self.chunk_count_band,
+        )
+        if any(value is None for value in public_metadata):
+            if not all(value is None for value in public_metadata):
+                raise ValueError("backup public metadata must be wholly present or unavailable")
+            allowed_incomplete_state = (
+                self.state == "creating" and self.integrity_state == "unavailable"
+            ) or (self.state == "failed" and self.integrity_state == "failed")
+            if not allowed_incomplete_state or self.manifest_hash_hex is not None:
+                raise ValueError("unavailable backup metadata requires an incomplete backup state")
         if self.completed_at is not None and self.completed_at < self.created_at:
             raise ValueError("backup completion must not precede creation")
         if self.expires_at is not None and self.expires_at <= self.created_at:
             raise ValueError("backup expiry must be after creation")
         if (
             self.completed_at is not None
             and self.expires_at is not None
             and self.expires_at <= self.completed_at
         ):
             raise ValueError("backup expiry must be after completion")
@@ -228,42 +248,50 @@ class BackupSummaryView(LifecycleOwnerApiModel):
         }
         if self.state in active_states and self.completed_at is not None:
             raise ValueError("in-progress backup must not carry a completion time")
         if self.state in terminal_or_available_states and self.completed_at is None:
             raise ValueError("available or terminal backup state requires completion time")
         if self.integrity_state == "verified" and self.manifest_hash_hex is None:
             raise ValueError("verified backup integrity requires a manifest hash summary")
         if self.integrity_state != "verified" and self.manifest_hash_hex is not None:
             raise ValueError("unverified backup integrity must not expose manifest hash")
         if (
-            self.state in {"verified", "restore_pending", "restore_running", "restored"}
+            self.state in {"verified", "restore_pending", "restored"}
             and self.integrity_state != "verified"
         ):
             raise ValueError("verified or restoring backup requires verified integrity")
         return self
 
 
 class BackupListView(LifecycleOwnerApiModel):
     items: Annotated[tuple[BackupSummaryView, ...], Field(min_length=0, max_length=100)]
     next_cursor: OpaqueLifecycleCursor | None
 
 
 class BackupCreateRequest(LifecycleBoundMutationRequest):
     scope: BackupCreateScope
 
 
 class BackupView(BackupSummaryView):
+    confirmation_label: BackupConfirmationLabel
+    size_band: LifecycleSizeBand
+    chunk_count_band: LifecycleCountBand
     verified_at: AwareDatetime | None
     restore_available: bool
 
     @model_validator(mode="after")
     def backup_detail_summary_is_consistent(self) -> Self:
+        if (
+            self.state in {"verified", "restore_pending", "restore_running", "restored"}
+            and self.integrity_state != "verified"
+        ):
+            raise ValueError("verified or restoring backup requires verified integrity")
         if self.verified_at is not None and self.verified_at < self.created_at:
             raise ValueError("backup verification must not precede creation")
         if (
             self.verified_at is not None
             and self.completed_at is not None
             and self.verified_at < self.completed_at
         ):
             raise ValueError("backup verification must not precede completion")
         if (
             self.verified_at is not None
@@ -321,20 +349,21 @@ LIFECYCLE_DOMAIN_MUTATION_REQUEST_MODELS: Final[tuple[type[LifecycleBoundMutatio
     AuditExportRequest,
     BackupCreateRequest,
     BackupVerifyRequest,
     BackupRestoreRequest,
 )
 
 LIFECYCLE_ROUTE_REQUEST_MODELS: Final[tuple[type[LifecycleOwnerApiModel], ...]] = (
     AuditFilter,
     AuditVerifyRequest,
     AuditExportRequest,
+    BackupFilter,
     BackupCreateRequest,
     BackupVerifyRequest,
     BackupRestoreRequest,
 )
 
 LIFECYCLE_ROUTE_RESPONSE_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
     AuditListView,
     AuditVerificationView,
     OneTimeDownloadView,
     BackupListView,
@@ -343,20 +372,21 @@ LIFECYCLE_ROUTE_RESPONSE_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
     AcceptedOperationView,
 )
 
 LIFECYCLE_PUBLIC_DTO_MODELS: Final[tuple[type[LifecycleOwnerApiModel], ...]] = (
     AuditFilter,
     AuditEventSummaryView,
     AuditListView,
     AuditVerifyRequest,
     AuditVerificationView,
     AuditExportRequest,
+    BackupFilter,
     BackupSummaryView,
     BackupListView,
     BackupCreateRequest,
     BackupView,
     BackupVerifyRequest,
     BackupVerificationView,
     BackupRestoreRequest,
 )
 
 __all__ = (
@@ -367,20 +397,21 @@ __all__ = (
     "AuditExportRequest",
     "AuditFilter",
     "AuditIntegrityState",
     "AuditListView",
     "AuditOutcome",
     "AuditVerificationView",
     "AuditVerifyRequest",
     "BackupCreateRequest",
     "BackupCreateScope",
     "BackupConfirmationLabel",
+    "BackupFilter",
     "BackupIntegrityState",
     "BackupLifecycleState",
     "BackupListView",
     "BackupRestoreRequest",
     "BackupSummaryView",
     "BackupVerificationView",
     "BackupVerifyRequest",
     "BackupView",
     "BoundMutationRequest",
     "IntegrityHashHex",

## apps/core/src/tuntun_core/api/owner_reads.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/api/owner_reads.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_reads.py
index f59a58b..7ea5719 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/api/owner_reads.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/owner_reads.py
@@ -13,21 +13,26 @@ from pydantic import BeforeValidator, Field
 from tuntun_core.api.auth_dtos import PasskeyListView
 from tuntun_core.api.dtos import OwnerApiModel
 from tuntun_core.api.identity_memory_dtos import (
     EnrollmentView,
     MemoryBodyView,
     MemoryFilter,
     MemoryListView,
     MemoryView,
     OpaqueAdminMemoryView,
 )
-from tuntun_core.api.lifecycle_dtos import AuditFilter, AuditListView, BackupListView
+from tuntun_core.api.lifecycle_dtos import (
+    AuditFilter,
+    AuditListView,
+    BackupFilter,
+    BackupListView,
+)
 from tuntun_core.api.operational_dtos import (
     AccessConfigView,
     OfflineCapabilityView,
     PrivacyView,
     ReachyView,
 )
 from tuntun_core.api.owner_admin_dtos import (
     ApprovalFilter,
     ApprovalListView,
     BudgetView,
@@ -75,21 +80,21 @@ type ProviderListReader = Callable[[OwnerRequestContext], Awaitable[ProviderList
 type BudgetReader = Callable[[OwnerRequestContext], Awaitable[BudgetView]]
 type ReachyReader = Callable[[OwnerRequestContext], Awaitable[ReachyView]]
 type OfflineCapabilityReader = Callable[[OwnerRequestContext], Awaitable[OfflineCapabilityView]]
 type PrivacyReader = Callable[[OwnerRequestContext], Awaitable[PrivacyView]]
 type AccessConfigReader = Callable[[OwnerRequestContext], Awaitable[AccessConfigView]]
 type PasskeyListReader = Callable[[OwnerRequestContext], Awaitable[PasskeyListView]]
 type ProfileReader = Callable[[OwnerRequestContext, UUID], Awaitable[ProfileView]]
 type ConsentListReader = Callable[[OwnerRequestContext, UUID], Awaitable[ConsentListView]]
 type EnrollmentReader = Callable[[OwnerRequestContext, UUID], Awaitable[EnrollmentView]]
 type MemoryReader = Callable[[OwnerRequestContext, str], Awaitable[MemoryView]]
-type BackupListReader = Callable[[OwnerRequestContext], Awaitable[BackupListView]]
+type BackupListReader = Callable[[OwnerRequestContext, BackupFilter], Awaitable[BackupListView]]
 type ProfileListReader = Callable[[OwnerRequestContext, ProfileFilter], Awaitable[ProfileListView]]
 type MemoryListReader = Callable[[OwnerRequestContext, MemoryFilter], Awaitable[MemoryListView]]
 type ApprovalListReader = Callable[
     [OwnerRequestContext, ApprovalFilter], Awaitable[ApprovalListView]
 ]
 type OwnerSearchReader = Callable[
     [OwnerRequestContext, OwnerSearchFilter], Awaitable[OwnerSearchView]
 ]
 type SearchStatusReader = Callable[[OwnerRequestContext], Awaitable[SearchStatusV1]]
 type AuditListReader = Callable[[OwnerRequestContext, AuditFilter], Awaitable[AuditListView]]
@@ -157,22 +162,26 @@ class OwnerReadPorts:
     async def enrollment(
         self,
         context: OwnerRequestContext,
         enrollment_id: UUID,
     ) -> EnrollmentView:
         return await self.enrollment_reader(context, enrollment_id)
 
     async def memory(self, context: OwnerRequestContext, memory_handle: str) -> MemoryView:
         return await self.memory_reader(context, memory_handle)
 
-    async def backups(self, context: OwnerRequestContext) -> BackupListView:
-        return await self.backup_list_reader(context)
+    async def backups(
+        self,
+        context: OwnerRequestContext,
+        filters: BackupFilter,
+    ) -> BackupListView:
+        return await self.backup_list_reader(context, filters)
 
     async def profiles(
         self,
         context: OwnerRequestContext,
         filters: ProfileFilter,
     ) -> ProfileListView:
         return await self.profile_list_reader(context, filters)
 
     async def memories(
         self,

## apps/core/src/tuntun_core/api/route_contract.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/api/route_contract.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/route_contract.py
index 1fccbe1..933950a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/api/route_contract.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/route_contract.py
@@ -202,21 +202,21 @@ OWNER_API_V1_ROUTES: Final[tuple[OwnerApiRoute, ...]] = (
         "AcceptedOperationView",
     ),
     _route("GET", "/privacy", "Empty", "PrivacyView"),
     _route("POST", "/privacy/activate", "PrivacyActivateRequest", "PrivacyView"),
     _route("POST", "/privacy/deactivate", "PrivacyDeactivateRequest", "PrivacyView"),
     _route("GET", "/access", "Empty", "AccessConfigView"),
     _route("PATCH", "/access", "AccessConfigPatchRequest", "AccessConfigView"),
     _route("GET", "/audit", "AuditFilter", "AuditListView"),
     _route("POST", "/audit/verify", "AuditVerifyRequest", "AuditVerificationView"),
     _route("POST", "/audit/exports", "AuditExportRequest", "OneTimeDownloadView"),
-    _route("GET", "/backups", "Empty", "BackupListView"),
+    _route("GET", "/backups", "BackupFilter", "BackupListView"),
     _route("POST", "/backups", "BackupCreateRequest", "BackupView"),
     _route(
         "POST",
         "/backups/{backup_id}/verify",
         "BackupVerifyRequest",
         "BackupVerificationView",
     ),
     _route(
         "POST",
         "/backups/{backup_id}/restore",

## apps/core/src/tuntun_core/api/routes/owner_reads.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/api/routes/owner_reads.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/routes/owner_reads.py
index e15c711..18786e1 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/core/src/tuntun_core/api/routes/owner_reads.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/api/routes/owner_reads.py
@@ -10,21 +10,23 @@ from tuntun_core.api.identity_memory_dtos import (
     MemoryBodyView,
     MemoryFilter,
     MemoryListView,
     MemoryView,
     OpaqueAdminMemoryView,
 )
 from tuntun_core.api.lifecycle_dtos import (
     AuditEventSummaryView,
     AuditFilter,
     AuditListView,
+    BackupFilter,
     BackupListView,
+    BackupSummaryView,
 )
 from tuntun_core.api.operational_dtos import (
     AccessConfigView,
     OfflineCapabilityView,
     PrivacyView,
     ReachyView,
 )
 from tuntun_core.api.owner_admin_dtos import (
     ApprovalFilter,
     ApprovalListView,
@@ -77,25 +79,30 @@ class _ApprovalFilterQuery(ApprovalFilter):
 
 
 class _OwnerSearchFilterQuery(OwnerSearchFilter):
     model_config = ConfigDict(strict=False)
 
 
 class _AuditFilterQuery(AuditFilter):
     model_config = ConfigDict(strict=False)
 
 
+class _BackupFilterQuery(BackupFilter):
+    model_config = ConfigDict(strict=False)
+
+
 type _ProfileFilterQueryParameter = Annotated[_ProfileFilterQuery, Query()]
 type _MemoryFilterQueryParameter = Annotated[_MemoryFilterQuery, Query()]
 type _ApprovalFilterQueryParameter = Annotated[_ApprovalFilterQuery, Query()]
 type _OwnerSearchFilterQueryParameter = Annotated[_OwnerSearchFilterQuery, Query()]
 type _AuditFilterQueryParameter = Annotated[_AuditFilterQuery, Query()]
+type _BackupFilterQueryParameter = Annotated[_BackupFilterQuery, Query()]
 
 _COMPOSED_READ_PATHS = (
     "/api/v1/access",
     "/api/v1/approvals",
     "/api/v1/audit",
     "/api/v1/backups",
     "/api/v1/budget",
     "/api/v1/capabilities",
     "/api/v1/credentials/passkeys",
     "/api/v1/identity/enrollments/{enrollment_id}",
@@ -268,29 +275,33 @@ def register_owner_read_routes(app: FastAPI) -> None:
         ports = owner_read_ports_from_request(request)
         return await require_exact_owner_memory_read(
             request,
             ports.memory,
             context,
             memory_id,
         )
 
     async def backups(
         request: Request,
+        query: _BackupFilterQueryParameter,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
     ) -> BackupListView:
-        await reject_owner_read_request_authority(request)
+        filters = await require_exact_owner_filter_query(request, query, BackupFilter)
         ports = owner_read_ports_from_request(request)
-        return await require_exact_owner_read_model(
+        return await require_exact_owner_filtered_read_model(
             request,
             ports.backups,
             context,
+            filters,
             BackupListView,
+            lambda result: result.items,
+            (BackupSummaryView,),
         )
 
     async def profiles(
         request: Request,
         query: _ProfileFilterQueryParameter,
         context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
     ) -> ProfileListView:
         filters = await require_exact_owner_filter_query(request, query, ProfileFilter)
         ports = owner_read_ports_from_request(request)
         return await require_exact_owner_filtered_read_model(

## tests/contract/test_owner_api_contract.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/contract/test_owner_api_contract.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_contract.py
index 57e6c3c..46cf12b 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/contract/test_owner_api_contract.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_contract.py
@@ -178,21 +178,21 @@ EXPECTED_OWNER_API_V1_ROUTES: tuple[tuple[str, str, str, str], ...] = (
         "AcceptedOperationView",
     ),
     ("GET", "/api/v1/privacy", "Empty", "PrivacyView"),
     ("POST", "/api/v1/privacy/activate", "PrivacyActivateRequest", "PrivacyView"),
     ("POST", "/api/v1/privacy/deactivate", "PrivacyDeactivateRequest", "PrivacyView"),
     ("GET", "/api/v1/access", "Empty", "AccessConfigView"),
     ("PATCH", "/api/v1/access", "AccessConfigPatchRequest", "AccessConfigView"),
     ("GET", "/api/v1/audit", "AuditFilter", "AuditListView"),
     ("POST", "/api/v1/audit/verify", "AuditVerifyRequest", "AuditVerificationView"),
     ("POST", "/api/v1/audit/exports", "AuditExportRequest", "OneTimeDownloadView"),
-    ("GET", "/api/v1/backups", "Empty", "BackupListView"),
+    ("GET", "/api/v1/backups", "BackupFilter", "BackupListView"),
     ("POST", "/api/v1/backups", "BackupCreateRequest", "BackupView"),
     (
         "POST",
         "/api/v1/backups/{backup_id}/verify",
         "BackupVerifyRequest",
         "BackupVerificationView",
     ),
     (
         "POST",
         "/api/v1/backups/{backup_id}/restore",

## tests/contract/test_owner_api_lifecycle_dtos.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/contract/test_owner_api_lifecycle_dtos.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_lifecycle_dtos.py
index c31640e..970d1ba 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/contract/test_owner_api_lifecycle_dtos.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_lifecycle_dtos.py
@@ -8,21 +8,21 @@ from uuid import UUID
 import pytest
 from pydantic import ValidationError
 from tuntun_contracts.base import ContractModel
 
 from tests.contract.test_owner_api_contract import FORBIDDEN_CLIENT_AUTHORITY_FIELDS
 
 LIFECYCLE_ROUTE_ROWS: tuple[tuple[str, str, str, str], ...] = (
     ("GET", "/api/v1/audit", "AuditFilter", "AuditListView"),
     ("POST", "/api/v1/audit/verify", "AuditVerifyRequest", "AuditVerificationView"),
     ("POST", "/api/v1/audit/exports", "AuditExportRequest", "OneTimeDownloadView"),
-    ("GET", "/api/v1/backups", "Empty", "BackupListView"),
+    ("GET", "/api/v1/backups", "BackupFilter", "BackupListView"),
     ("POST", "/api/v1/backups", "BackupCreateRequest", "BackupView"),
     (
         "POST",
         "/api/v1/backups/{backup_id}/verify",
         "BackupVerifyRequest",
         "BackupVerificationView",
     ),
     (
         "POST",
         "/api/v1/backups/{backup_id}/restore",
@@ -37,20 +37,21 @@ LIFECYCLE_ROUTE_ROWS: tuple[tuple[str, str, str, str], ...] = (
     ),
 )
 
 EXPECTED_PUBLIC_MODEL_NAMES: tuple[str, ...] = (
     "AuditFilter",
     "AuditEventSummaryView",
     "AuditListView",
     "AuditVerifyRequest",
     "AuditVerificationView",
     "AuditExportRequest",
+    "BackupFilter",
     "BackupSummaryView",
     "BackupListView",
     "BackupCreateRequest",
     "BackupView",
     "BackupVerifyRequest",
     "BackupVerificationView",
     "BackupRestoreRequest",
 )
 
 EXPECTED_DOMAIN_MUTATION_MODEL_NAMES: tuple[str, ...] = (
@@ -58,20 +59,21 @@ EXPECTED_DOMAIN_MUTATION_MODEL_NAMES: tuple[str, ...] = (
     "AuditExportRequest",
     "BackupCreateRequest",
     "BackupVerifyRequest",
     "BackupRestoreRequest",
 )
 
 EXPECTED_ROUTE_REQUEST_MODEL_NAMES: tuple[str, ...] = (
     "AuditFilter",
     "AuditVerifyRequest",
     "AuditExportRequest",
+    "BackupFilter",
     "BackupCreateRequest",
     "BackupVerifyRequest",
     "BackupRestoreRequest",
 )
 
 EXPECTED_ROUTE_RESPONSE_MODEL_NAMES: tuple[str, ...] = (
     "AuditListView",
     "AuditVerificationView",
     "OneTimeDownloadView",
     "BackupListView",
@@ -209,20 +211,23 @@ def _valid_payloads() -> dict[str, dict[str, object]]:
             "first_audit_handle": "audh_v1_0123456789abcdea",
             "last_audit_handle": "audh_v1_0123456789abcdef",
             "root_hash_hex": "c" * 64,
         },
         "AuditExportRequest": {
             **_mutation_base(),
             "format": "json",
             "start_audit_handle": "audh_v1_0123456789abcdea",
             "end_audit_handle": "audh_v1_0123456789abcdef",
         },
+        "BackupFilter": {
+            "cursor": None,
+        },
         "BackupSummaryView": backup_summary,
         "BackupListView": {
             "items": (backup_summary,),
             "next_cursor": "curh_v1_0123456789abcdef",
         },
         "BackupCreateRequest": {
             **_mutation_base(),
             "scope": "owner_private_data",
         },
         "BackupView": {

## tests/contract/test_owner_api_openapi.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/contract/test_owner_api_openapi.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_openapi.py
index 786ed1a..cbde9c9 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/contract/test_owner_api_openapi.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_api_openapi.py
@@ -203,20 +203,56 @@ def test_owner_openapi_pins_array_query_serialization() -> None:
         parameters = {
             item["name"]: item for item in operation.get("parameters", []) if item["in"] == "query"
         }
         for name in names:
             parameter = parameters[name]
             assert parameter["schema"]["type"] == "array"
             assert parameter["style"] == "form"
             assert parameter["explode"] is True
 
 
+def test_owner_backup_list_openapi_exposes_only_optional_cursor_query() -> None:
+    document = _document()
+    operation = document["paths"]["/api/v1/backups"]["get"]
+
+    assert "requestBody" not in operation
+    parameters = operation["parameters"]
+    assert len(parameters) == 1
+    assert parameters[0]["name"] == "cursor"
+    assert parameters[0]["in"] == "query"
+    assert parameters[0]["required"] is False
+    cursor_schema = parameters[0]["schema"]
+    assert cursor_schema["default"] is None
+    assert cursor_schema["anyOf"][1] == {"type": "null"}
+    assert _resolve(document, cursor_schema["anyOf"][0]["$ref"]) == {
+        "maxLength": 512,
+        "minLength": 16,
+        "pattern": "^curh_v1_[A-Za-z0-9_]+$",
+        "type": "string",
+    }
+
+    list_schema = document["components"]["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]
+    summary = list_schema["$defs"]["BackupSummaryView"]
+    assert {"confirmation_label", "size_band", "chunk_count_band"}.issubset(summary["required"])
+    for field_name in ("confirmation_label", "size_band", "chunk_count_band"):
+        assert summary["properties"][field_name]["anyOf"][1] == {"type": "null"}
+
+    detail = document["components"]["schemas"]["tuntun_core.api.lifecycle_dtos.BackupView"]
+    for field_name in ("confirmation_label", "size_band", "chunk_count_band"):
+        assert "anyOf" not in detail["properties"][field_name]
+
+    generated = (_ROOT / "apps/admin/src/api/generated/admin-v1.ts").read_text(encoding="utf-8")
+    assert "owner_get_backups: {\n        parameters: {\n            query?: {" in generated
+    assert "confirmation_label:" in generated
+    assert 'BackupConfirmationLabel"] | null;' in generated
+
+
 def test_profile_mutation_openapi_keeps_exact_schemas_header_and_step_up() -> None:
     document = _document()
     expected_requests = {
         ("delete", "/api/v1/profiles/{profile_id}"): "ProfileDeleteRequest",
         ("post", "/api/v1/profiles/{profile_id}/exports"): "ProfileExportRequest",
     }
 
     for (method, path), request_name in expected_requests.items():
         operation = document["paths"][path][method]
         request_schema = operation["requestBody"]["content"]["application/json"]["schema"]

## tests/integration/api/test_owner_app_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/api/test_owner_app_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_app_composition.py
index 4eb7bc5..bc87a66 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/api/test_owner_app_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_app_composition.py
@@ -22,20 +22,21 @@ from tuntun_core.api.identity_memory_dtos import (
     MemoryCountImpactView,
     MemoryFilter,
     MemoryListView,
     MemoryStorageImpactView,
     OpaqueAdminMemoryView,
 )
 from tuntun_core.api.lifecycle_dtos import (
     AuditEventSummaryView,
     AuditFilter,
     AuditListView,
+    BackupFilter,
     BackupListView,
 )
 from tuntun_core.api.middleware import OwnerApiBoundaryConfig
 from tuntun_core.api.operational_dtos import (
     OFFLINE_PROMPT_TEST_REGISTRY,
     REACHY_GESTURE_TEST_REGISTRY,
     AccessConfigView,
     OfflineCapabilityView,
     PrivacyView,
     ReachyView,
@@ -125,27 +126,27 @@ _ENTITY_READ_ROUTE_CASES = (
     (
         "enrollment",
         f"/api/v1/identity/enrollments/{_ENROLLMENT_ID}",
         "/api/v1/identity/enrollments/{enrollment_id}",
     ),
     (
         "memory",
         f"/api/v1/memories/{_MEMORY_HANDLE}",
         "/api/v1/memories/{memory_id}",
     ),
-    ("backups", "/api/v1/backups", "/api/v1/backups"),
 )
 _FILTERED_READ_ROUTE_CASES = (
     ("profiles", "/api/v1/profiles"),
     ("memories", "/api/v1/memories"),
     ("approvals", "/api/v1/approvals"),
     ("audit", "/api/v1/audit"),
+    ("backups", "/api/v1/backups"),
 )
 
 
 def _b64(raw: bytes) -> str:
     return base64.b64encode(raw).decode("ascii")
 
 
 class _Login:
     def __init__(self) -> None:
         self.option_calls = 0
@@ -387,22 +388,27 @@ class _Reads:
             count_impact=MemoryCountImpactView(
                 related_count_band="single",
                 pending_lifecycle_actions=0,
             ),
             consent_health=MemoryConsentHealthView(
                 state="current",
                 next_review_at=_NOW + timedelta(days=30),
             ),
         )
 
-    async def backups(self, context: OwnerRequestContext) -> BackupListView:
+    async def backups(
+        self,
+        context: OwnerRequestContext,
+        filters: BackupFilter,
+    ) -> BackupListView:
         self._record("backups", context)
+        self.arguments["backups"] = filters
         return BackupListView(items=(), next_cursor=None)
 
     async def profiles(
         self,
         context: OwnerRequestContext,
         filters: ProfileFilter,
     ) -> ProfileListView:
         self._record("profiles", context)
         self.arguments["profiles"] = filters
         return ProfileListView(profiles=(), next_cursor=None)
@@ -747,20 +753,21 @@ async def test_owner_filtered_read_routes_delegate_default_filter(
     assert response.status_code == 200
     assert response.headers["cache-control"] == "no-store"
     assert response.headers["dpop-nonce"] == _NEXT_NONCE
     assert name in reads.contexts
     filters = reads.arguments[name]
     expected_types = {
         "profiles": ProfileFilter,
         "memories": MemoryFilter,
         "approvals": ApprovalFilter,
         "audit": AuditFilter,
+        "backups": BackupFilter,
     }
     assert type(filters) is expected_types[name]
 
 
 @pytest.mark.asyncio
 @pytest.mark.parametrize(
     ("name", "path", "expected"),
     (
         (
             "profiles",
@@ -1152,20 +1159,21 @@ def test_owner_filtered_read_openapi_has_exact_query_authority() -> None:
         },
         "/api/v1/approvals": {"state", "kind", "risk", "limit", "cursor"},
         "/api/v1/audit": {
             "categories",
             "outcomes",
             "occurred_after",
             "occurred_before",
             "limit",
             "cursor",
         },
+        "/api/v1/backups": {"cursor"},
     }
 
     schema = app.openapi()
 
     for path, names in expected_names.items():
         operation = schema["paths"][path]["get"]
         assert "requestBody" not in operation
         parameters = operation["parameters"]
         assert {parameter["name"] for parameter in parameters} == names
         assert {parameter["in"] for parameter in parameters} == {"query"}

## packages/contracts/openapi/admin-v1.yaml

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/packages/contracts/openapi/admin-v1.yaml b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/openapi/admin-v1.yaml
index 691c892..df4e378 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/packages/contracts/openapi/admin-v1.yaml
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/packages/contracts/openapi/admin-v1.yaml
@@ -1835,25 +1835,34 @@ paths:
                 $ref: '#/components/schemas/tuntun_core.api.dtos.OneTimeDownloadView'
         '428':
           description: Exact action-bound step-up is required
           content:
             application/json:
               schema:
                 $ref: '#/components/schemas/tuntun_core.api.dtos.StepUpRequiredView'
   /api/v1/backups:
     get:
       operationId: owner_get_backups
-      x-tuntun-request-dto: Empty
+      x-tuntun-request-dto: BackupFilter
       x-tuntun-response-dto: BackupListView
       security:
       - TuntunAuthorization: []
         TuntunDPoP: []
+      parameters:
+      - name: cursor
+        in: query
+        required: false
+        schema:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupFilter/$defs/OpaqueLifecycleCursor'
+          - type: 'null'
+          default: null
       responses:
         '200':
           description: BackupListView
           content:
             application/json:
               schema:
                 $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupListView'
     post:
       operationId: owner_post_backups
       x-tuntun-request-dto: BackupCreateRequest
@@ -21980,26 +21989,42 @@ components:
           - type: 'null'
           title: Step Up Grant Id
         scope:
           $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupCreateRequest/$defs/BackupCreateScope'
       required:
       - idempotency_key
       - step_up_grant_id
       - scope
       title: BackupCreateRequest
       type: object
+    tuntun_core.api.lifecycle_dtos.BackupFilter:
+      $defs:
+        OpaqueLifecycleCursor:
+          maxLength: 512
+          minLength: 16
+          pattern: ^curh_v1_[A-Za-z0-9_]+$
+          type: string
+      additionalProperties: false
+      properties:
+        cursor:
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupFilter/$defs/OpaqueLifecycleCursor'
+          - type: 'null'
+          default: null
+      title: BackupFilter
+      type: object
     tuntun_core.api.lifecycle_dtos.BackupListView:
       $defs:
         BackupConfirmationLabel:
           maxLength: 128
           minLength: 8
-          pattern: ^backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}$
+          pattern: ^(?:backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}|post-deletion-[0-9a-f]{12}-[0-9a-f]{12})$
           type: string
         BackupIntegrityState:
           enum:
           - not_verified
           - verified
           - failed
           - unavailable
           type: string
         BackupLifecycleState:
           enum:
@@ -22012,43 +22037,49 @@ components:
           - restored
           - failed
           - expired
           type: string
         BackupSummaryView:
           additionalProperties: false
           properties:
             backup_handle:
               $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupListView/$defs/OpaqueBackupHandle'
             confirmation_label:
-              $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupListView/$defs/BackupConfirmationLabel'
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupListView/$defs/BackupConfirmationLabel'
+              - type: 'null'
             state:
               $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupListView/$defs/BackupLifecycleState'
             created_at:
               format: date-time
               title: Created At
               type: string
             completed_at:
               anyOf:
               - format: date-time
                 type: string
               - type: 'null'
               title: Completed At
             expires_at:
               anyOf:
               - format: date-time
                 type: string
               - type: 'null'
               title: Expires At
             size_band:
-              $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupListView/$defs/LifecycleSizeBand'
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupListView/$defs/LifecycleSizeBand'
+              - type: 'null'
             chunk_count_band:
-              $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupListView/$defs/LifecycleCountBand'
+              anyOf:
+              - $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupListView/$defs/LifecycleCountBand'
+              - type: 'null'
             integrity_state:
               $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupListView/$defs/BackupIntegrityState'
             manifest_hash_hex:
               anyOf:
               - $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupListView/$defs/IntegrityHashHex'
               - type: 'null'
           required:
           - backup_handle
           - confirmation_label
           - state
@@ -22106,21 +22137,21 @@ components:
       required:
       - items
       - next_cursor
       title: BackupListView
       type: object
     tuntun_core.api.lifecycle_dtos.BackupRestoreRequest:
       $defs:
         BackupConfirmationLabel:
           maxLength: 128
           minLength: 8
-          pattern: ^backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}$
+          pattern: ^(?:backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}|post-deletion-[0-9a-f]{12}-[0-9a-f]{12})$
           type: string
       additionalProperties: false
       properties:
         idempotency_key:
           format: uuid
           title: Idempotency Key
           type: string
         step_up_grant_id:
           anyOf:
           - format: uuid
@@ -22133,21 +22164,21 @@ components:
       - idempotency_key
       - step_up_grant_id
       - exact_label
       title: BackupRestoreRequest
       type: object
     tuntun_core.api.lifecycle_dtos.BackupSummaryView:
       $defs:
         BackupConfirmationLabel:
           maxLength: 128
           minLength: 8
-          pattern: ^backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}$
+          pattern: ^(?:backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}|post-deletion-[0-9a-f]{12}-[0-9a-f]{12})$
           type: string
         BackupIntegrityState:
           enum:
           - not_verified
           - verified
           - failed
           - unavailable
           type: string
         BackupLifecycleState:
           enum:
@@ -22183,43 +22214,49 @@ components:
         OpaqueBackupHandle:
           maxLength: 128
           minLength: 16
           pattern: ^backh_v1_[A-Za-z0-9_]+$
           type: string
       additionalProperties: false
       properties:
         backup_handle:
           $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupSummaryView/$defs/OpaqueBackupHandle'
         confirmation_label:
-          $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupSummaryView/$defs/BackupConfirmationLabel'
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupSummaryView/$defs/BackupConfirmationLabel'
+          - type: 'null'
         state:
           $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupSummaryView/$defs/BackupLifecycleState'
         created_at:
           format: date-time
           title: Created At
           type: string
         completed_at:
           anyOf:
           - format: date-time
             type: string
           - type: 'null'
           title: Completed At
         expires_at:
           anyOf:
           - format: date-time
             type: string
           - type: 'null'
           title: Expires At
         size_band:
-          $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupSummaryView/$defs/LifecycleSizeBand'
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupSummaryView/$defs/LifecycleSizeBand'
+          - type: 'null'
         chunk_count_band:
-          $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupSummaryView/$defs/LifecycleCountBand'
+          anyOf:
+          - $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupSummaryView/$defs/LifecycleCountBand'
+          - type: 'null'
         integrity_state:
           $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupSummaryView/$defs/BackupIntegrityState'
         manifest_hash_hex:
           anyOf:
           - $ref: '#/components/schemas/tuntun_core.api.lifecycle_dtos.BackupSummaryView/$defs/IntegrityHashHex'
           - type: 'null'
       required:
       - backup_handle
       - confirmation_label
       - state
@@ -22308,21 +22345,21 @@ components:
       required:
       - idempotency_key
       - step_up_grant_id
       title: BackupVerifyRequest
       type: object
     tuntun_core.api.lifecycle_dtos.BackupView:
       $defs:
         BackupConfirmationLabel:
           maxLength: 128
           minLength: 8
-          pattern: ^backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}$
+          pattern: ^(?:backup-[A-Za-z0-9][A-Za-z0-9._-]{0,120}|post-deletion-[0-9a-f]{12}-[0-9a-f]{12})$
           type: string
         BackupIntegrityState:
           enum:
           - not_verified
           - verified
           - failed
           - unavailable
           type: string
         BackupLifecycleState:
           enum:

## apps/admin/src/api/generated/admin-v1.ts

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/api/generated/admin-v1.ts b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/generated/admin-v1.ts
index b4a50ae..9bc1701 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/apps/admin/src/api/generated/admin-v1.ts
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/admin/src/api/generated/admin-v1.ts
@@ -12058,47 +12058,55 @@ export interface components {
              */
             idempotency_key: string;
             /** Step Up Grant Id */
             step_up_grant_id: string | null;
             scope: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupCreateRequest"]["$defs"]["BackupCreateScope"];
             $defs: {
                 /** @constant */
                 BackupCreateScope: "owner_private_data";
             };
         };
+        /** BackupFilter */
+        "tuntun_core.api.lifecycle_dtos.BackupFilter": {
+            /** @default null */
+            cursor: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupFilter"]["$defs"]["OpaqueLifecycleCursor"] | null;
+            $defs: {
+                OpaqueLifecycleCursor: string;
+            };
+        };
         /** BackupListView */
         "tuntun_core.api.lifecycle_dtos.BackupListView": {
             /** Items */
             items: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]["$defs"]["BackupSummaryView"][];
             next_cursor: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]["$defs"]["OpaqueLifecycleCursor"] | null;
             $defs: {
                 BackupConfirmationLabel: string;
                 /** @enum {string} */
                 BackupIntegrityState: "not_verified" | "verified" | "failed" | "unavailable";
                 /** @enum {string} */
                 BackupLifecycleState: "available" | "creating" | "verifying" | "verified" | "restore_pending" | "restore_running" | "restored" | "failed" | "expired";
                 /** BackupSummaryView */
                 BackupSummaryView: {
                     backup_handle: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]["$defs"]["OpaqueBackupHandle"];
-                    confirmation_label: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]["$defs"]["BackupConfirmationLabel"];
+                    confirmation_label: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]["$defs"]["BackupConfirmationLabel"] | null;
                     state: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]["$defs"]["BackupLifecycleState"];
                     /**
                      * Created At
                      * Format: date-time
                      */
                     created_at: string;
                     /** Completed At */
                     completed_at: string | null;
                     /** Expires At */
                     expires_at: string | null;
-                    size_band: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]["$defs"]["LifecycleSizeBand"];
-                    chunk_count_band: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]["$defs"]["LifecycleCountBand"];
+                    size_band: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]["$defs"]["LifecycleSizeBand"] | null;
+                    chunk_count_band: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]["$defs"]["LifecycleCountBand"] | null;
                     integrity_state: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]["$defs"]["BackupIntegrityState"];
                     manifest_hash_hex: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]["$defs"]["IntegrityHashHex"] | null;
                 };
                 IntegrityHashHex: string;
                 /** @enum {string} */
                 LifecycleCountBand: "none" | "single" | "few" | "many";
                 /** @enum {string} */
                 LifecycleSizeBand: "empty" | "small" | "medium" | "large";
                 OpaqueBackupHandle: string;
                 OpaqueLifecycleCursor: string;
@@ -12114,33 +12122,33 @@ export interface components {
             /** Step Up Grant Id */
             step_up_grant_id: string | null;
             exact_label: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupRestoreRequest"]["$defs"]["BackupConfirmationLabel"];
             $defs: {
                 BackupConfirmationLabel: string;
             };
         };
         /** BackupSummaryView */
         "tuntun_core.api.lifecycle_dtos.BackupSummaryView": {
             backup_handle: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupSummaryView"]["$defs"]["OpaqueBackupHandle"];
-            confirmation_label: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupSummaryView"]["$defs"]["BackupConfirmationLabel"];
+            confirmation_label: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupSummaryView"]["$defs"]["BackupConfirmationLabel"] | null;
             state: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupSummaryView"]["$defs"]["BackupLifecycleState"];
             /**
              * Created At
              * Format: date-time
              */
             created_at: string;
             /** Completed At */
             completed_at: string | null;
             /** Expires At */
             expires_at: string | null;
-            size_band: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupSummaryView"]["$defs"]["LifecycleSizeBand"];
-            chunk_count_band: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupSummaryView"]["$defs"]["LifecycleCountBand"];
+            size_band: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupSummaryView"]["$defs"]["LifecycleSizeBand"] | null;
+            chunk_count_band: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupSummaryView"]["$defs"]["LifecycleCountBand"] | null;
             integrity_state: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupSummaryView"]["$defs"]["BackupIntegrityState"];
             manifest_hash_hex: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupSummaryView"]["$defs"]["IntegrityHashHex"] | null;
             $defs: {
                 BackupConfirmationLabel: string;
                 /** @enum {string} */
                 BackupIntegrityState: "not_verified" | "verified" | "failed" | "unavailable";
                 /** @enum {string} */
                 BackupLifecycleState: "available" | "creating" | "verifying" | "verified" | "restore_pending" | "restore_running" | "restored" | "failed" | "expired";
                 IntegrityHashHex: string;
                 /** @enum {string} */
@@ -18315,21 +18323,23 @@ export interface operations {
                     [name: string]: unknown;
                 };
                 content: {
                     "application/json": components["schemas"]["tuntun_core.api.dtos.StepUpRequiredView"];
                 };
             };
         };
     };
     owner_get_backups: {
         parameters: {
-            query?: never;
+            query?: {
+                cursor?: components["schemas"]["tuntun_core.api.lifecycle_dtos.BackupFilter"]["$defs"]["OpaqueLifecycleCursor"] | null;
+            };
             header?: never;
             path?: never;
             cookie?: never;
         };
         requestBody?: never;
         responses: {
             /** @description BackupListView */
             200: {
                 headers: {
                     [name: string]: unknown;

## tests/contract/test_owner_backup_list_dtos.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/contract/test_owner_backup_list_dtos.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_backup_list_dtos.py
index e69de29..dcac080 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/contract/test_owner_backup_list_dtos.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_backup_list_dtos.py
@@ -0,0 +1,197 @@
+from __future__ import annotations
+
+import json
+from datetime import UTC, datetime, timedelta
+from uuid import UUID
+
+import pytest
+from pydantic import ValidationError
+from tuntun_core.api import lifecycle_dtos as dtos
+
+_NOW = datetime(2026, 9, 20, 8, 0, tzinfo=UTC)
+
+
+def _complete_summary(**overrides: object) -> dict[str, object]:
+    payload: dict[str, object] = {
+        "backup_handle": "backh_v1_0123456789abcdef",
+        "confirmation_label": "backup-Cafe_2026.09.20",
+        "state": "available",
+        "created_at": _NOW.isoformat().replace("+00:00", "Z"),
+        "completed_at": (_NOW + timedelta(minutes=1)).isoformat().replace("+00:00", "Z"),
+        "expires_at": None,
+        "size_band": "small",
+        "chunk_count_band": "few",
+        "integrity_state": "not_verified",
+        "manifest_hash_hex": None,
+    }
+    payload.update(overrides)
+    return payload
+
+
+def _incomplete_creating() -> dict[str, object]:
+    return _complete_summary(
+        confirmation_label=None,
+        state="creating",
+        completed_at=None,
+        size_band=None,
+        chunk_count_band=None,
+        integrity_state="unavailable",
+    )
+
+
+def _incomplete_failed() -> dict[str, object]:
+    return _complete_summary(
+        confirmation_label=None,
+        state="failed",
+        size_band=None,
+        chunk_count_band=None,
+        integrity_state="failed",
+    )
+
+
+def test_backup_filter_is_cursor_only_strict_and_defaultable() -> None:
+    backup_filter = dtos.BackupFilter
+
+    assert backup_filter() == backup_filter(cursor=None)
+    assert backup_filter(cursor="curh_v1_abcdefghijkl") == backup_filter.model_validate_json(
+        '{"cursor":"curh_v1_abcdefghijkl"}'
+    )
+    with pytest.raises(ValidationError):
+        backup_filter.model_validate({"limit": 100})
+
+
+@pytest.mark.parametrize("payload", (_incomplete_creating(), _incomplete_failed()))
+def test_backup_summary_accepts_explicit_all_null_incomplete_metadata(
+    payload: dict[str, object],
+) -> None:
+    summary = dtos.BackupSummaryView.model_validate_json(json.dumps(payload))
+
+    assert summary.confirmation_label is None
+    assert summary.size_band is None
+    assert summary.chunk_count_band is None
+    assert summary.manifest_hash_hex is None
+
+
+@pytest.mark.parametrize("field", ("confirmation_label", "size_band", "chunk_count_band"))
+def test_backup_summary_requires_nullable_metadata_keys(field: str) -> None:
+    payload = _incomplete_failed()
+    payload.pop(field)
+
+    with pytest.raises(ValidationError):
+        dtos.BackupSummaryView.model_validate_json(json.dumps(payload))
+
+
+@pytest.mark.parametrize("field", ("confirmation_label", "size_band", "chunk_count_band"))
+def test_backup_summary_rejects_mixed_null_metadata(field: str) -> None:
+    payload = _complete_summary(**{field: None})
+
+    with pytest.raises(ValidationError):
+        dtos.BackupSummaryView.model_validate_json(json.dumps(payload))
+
+
+@pytest.mark.parametrize(
+    "overrides",
+    (
+        {"state": "available", "integrity_state": "unavailable"},
+        {"state": "creating", "integrity_state": "not_verified"},
+        {"state": "failed", "integrity_state": "unavailable"},
+        {"state": "failed", "integrity_state": "failed", "manifest_hash_hex": "a" * 64},
+    ),
+)
+def test_backup_summary_rejects_null_metadata_outside_exact_incomplete_states(
+    overrides: dict[str, object],
+) -> None:
+    payload = {**_incomplete_failed(), **overrides}
+    if payload["state"] == "creating":
+        payload["completed_at"] = None
+
+    with pytest.raises(ValidationError):
+        dtos.BackupSummaryView.model_validate_json(json.dumps(payload))
+
+
+def test_backup_summary_keeps_complete_creating_compatibility() -> None:
+    payload = _complete_summary(state="creating", completed_at=None)
+
+    summary = dtos.BackupSummaryView.model_validate_json(json.dumps(payload))
+    detail = dtos.BackupView.model_validate_json(
+        json.dumps({**payload, "verified_at": None, "restore_available": False})
+    )
+
+    assert summary.confirmation_label == "backup-Cafe_2026.09.20"
+    assert detail.confirmation_label == summary.confirmation_label
+
+
+def test_backup_summary_allows_real_restore_running_without_verified_integrity() -> None:
+    summary = dtos.BackupSummaryView.model_validate_json(
+        json.dumps(_complete_summary(state="restore_running"))
+    )
+
+    assert summary.state == "restore_running"
+    assert summary.integrity_state == "not_verified"
+
+
+def test_backup_detail_keeps_nonnull_fields_and_original_restore_predicate() -> None:
+    incomplete_failed = _incomplete_failed()
+    with pytest.raises(ValidationError):
+        dtos.BackupView.model_validate_json(
+            json.dumps({**incomplete_failed, "verified_at": None, "restore_available": False})
+        )
+
+    with pytest.raises(ValidationError):
+        dtos.BackupView.model_validate_json(
+            json.dumps(
+                {
+                    **_complete_summary(state="restore_running"),
+                    "verified_at": None,
+                    "restore_available": True,
+                }
+            )
+        )
+
+    verified_running = _complete_summary(
+        state="restore_running",
+        integrity_state="verified",
+        manifest_hash_hex="a" * 64,
+    )
+    detail = dtos.BackupView.model_validate_json(
+        json.dumps(
+            {
+                **verified_running,
+                "verified_at": (_NOW + timedelta(minutes=2)).isoformat().replace("+00:00", "Z"),
+                "restore_available": True,
+            }
+        )
+    )
+    assert detail.restore_available is True
+
+
+def test_backup_labels_accept_exact_post_deletion_grammar_without_normalization() -> None:
+    post_deletion = "post-deletion-0123456789ab-cdef01234567"
+    summary = dtos.BackupSummaryView.model_validate_json(
+        json.dumps(_complete_summary(confirmation_label=post_deletion))
+    )
+    restore = dtos.BackupRestoreRequest.model_validate(
+        {
+            "idempotency_key": UUID(int=1),
+            "step_up_grant_id": None,
+            "exact_label": post_deletion,
+        }
+    )
+
+    assert summary.confirmation_label == post_deletion
+    assert restore.exact_label == post_deletion
+    assert (
+        dtos.BackupSummaryView.model_validate_json(
+            json.dumps(_complete_summary(confirmation_label="backup-Cafe_2026.09.20"))
+        ).confirmation_label
+        == "backup-Cafe_2026.09.20"
+    )
+    for invalid in (
+        "post-deletion-0123456789AB-cdef01234567",
+        "post-deletion-0123456789ab-cdef0123456",
+        "post-deletion-0123456789ab-cdef012345678",
+    ):
+        with pytest.raises(ValidationError):
+            dtos.BackupSummaryView.model_validate_json(
+                json.dumps(_complete_summary(confirmation_label=invalid))
+            )

## tests/integration/api/test_owner_backup_list_routes.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/api/test_owner_backup_list_routes.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_backup_list_routes.py
index e69de29..318b4a4 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/backup-view-review-before/tests/integration/api/test_owner_backup_list_routes.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_backup_list_routes.py
@@ -0,0 +1,136 @@
+from __future__ import annotations
+
+from dataclasses import replace
+from typing import cast
+
+import pytest
+from tuntun_core.api.lifecycle_dtos import BackupFilter, BackupListView, BackupSummaryView
+from tuntun_core.api.owner_app import create_owner_app
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.api.owner_reads import BackupListReader
+
+from tests.integration.api.test_owner_app_composition import (
+    _NOW,
+    _app_with_read_ports,
+    _dependencies,
+    _Login,
+    _owner_headers,
+    _read_ports,
+    _Reads,
+    _request,
+    _Sessions,
+)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    "path",
+    (
+        "/api/v1/backups?unknown=private-query-sentinel",
+        "/api/v1/backups?limit=100",
+        "/api/v1/backups?cursor=curh_v1_abcdefghijkl&cursor=curh_v1_qrstuvwxyzab",
+    ),
+)
+async def test_backup_list_rejects_noncontract_queries_before_reader(path: str) -> None:
+    reads = _Reads()
+    app = _app_with_read_ports(_read_ports(reads))
+
+    response = await _request(app, "GET", path, headers=_owner_headers())
+
+    assert response.status_code == 422
+    assert response.headers["cache-control"] == "no-store"
+    assert "private-query-sentinel" not in response.text
+    assert "backups" not in reads.contexts
+
+
+@pytest.mark.asyncio
+async def test_backup_list_passes_exact_cursor_filter_to_reader() -> None:
+    reads = _Reads()
+    app = _app_with_read_ports(_read_ports(reads))
+    cursor = "curh_v1_abcdefghijkl"
+
+    response = await _request(
+        app,
+        "GET",
+        f"/api/v1/backups?cursor={cursor}",
+        headers=_owner_headers(),
+    )
+
+    assert response.status_code == 200
+    assert type(reads.arguments["backups"]) is BackupFilter
+    assert reads.arguments["backups"] == BackupFilter(cursor=cursor)
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("failure_kind", ("result_subclass", "invalid_row", "row_subclass"))
+async def test_backup_list_rejects_nonexact_reader_results(failure_kind: str) -> None:
+    reads = _Reads()
+
+    class _BackupListSubclass(BackupListView):
+        pass
+
+    class _BackupSummarySubclass(BackupSummaryView):
+        pass
+
+    async def wrong_backups(
+        context: OwnerRequestContext,
+        filters: object,
+    ) -> BackupListView:
+        reads._record("backups", context)
+        reads.arguments["backups"] = filters
+        if failure_kind == "result_subclass":
+            return _BackupListSubclass(items=(), next_cursor=None)
+        if failure_kind == "invalid_row":
+            return BackupListView.model_construct(
+                items=({"private": "backup-row-sentinel"},),
+                next_cursor=None,
+            )
+        row = _BackupSummarySubclass(
+            backup_handle="backh_v1_0123456789abcdef",
+            confirmation_label="backup-2026-09-20",
+            state="available",
+            created_at=_NOW,
+            completed_at=_NOW,
+            expires_at=None,
+            size_band="small",
+            chunk_count_band="few",
+            integrity_state="not_verified",
+            manifest_hash_hex=None,
+        )
+        return BackupListView(items=(row,), next_cursor=None)
+
+    ports = replace(
+        _read_ports(reads),
+        backup_list_reader=cast(BackupListReader, wrong_backups),
+    )
+    response = await _request(
+        _app_with_read_ports(ports),
+        "GET",
+        "/api/v1/backups",
+        headers=_owner_headers(),
+    )
+
+    assert response.status_code == 503
+    assert response.headers["cache-control"] == "no-store"
+    assert "backup-row-sentinel" not in response.text
+
+
+@pytest.mark.asyncio
+async def test_backup_list_revalidates_authority_after_reader_await() -> None:
+    login = _Login()
+    sessions = _Sessions()
+    sessions.reject_current_principal_after = 2
+    reads = _Reads()
+    app = create_owner_app(_dependencies(login=login, sessions=sessions, reads=_read_ports(reads)))
+
+    response = await _request(
+        app,
+        "GET",
+        "/api/v1/backups",
+        headers=_owner_headers(),
+    )
+
+    assert "backups" in reads.contexts
+    assert sessions.current_principal_calls == 2
+    assert response.status_code == 401
+    assert response.headers["cache-control"] == "no-store"
