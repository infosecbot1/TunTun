# owner-reachy-access incremental review legacy-fixture-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## tests/contract/test_owner_operational_dtos.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/contract/test_owner_operational_dtos.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_operational_dtos.py
index 4cc8738..7c6342a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-reachy-access-review-before/tests/contract/test_owner_operational_dtos.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/contract/test_owner_operational_dtos.py
@@ -5,38 +5,38 @@ import importlib
 from datetime import UTC, datetime
 from types import ModuleType
 from typing import cast
 from uuid import UUID
 
 import pytest
 from pydantic import ValidationError
 from tuntun_contracts.base import ContractModel
 
 TARGET_OPERATIONAL_ROWS = (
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
 )
 
 SERVER_OWNED_AUTHORITY_FIELDS = frozenset(
     {
         "action_binding",
         "action_name",
         "actor_subject_id",
         "audience_authority",
         "consent_generation",
@@ -257,38 +257,56 @@ def _valid_payloads(operational_dtos: ModuleType) -> dict[str, dict[str, object]
     }
 
 
 def test_operational_slice_route_rows_are_exact_and_stop_before_audit() -> None:
     rows = _route_rows()
     start = rows.index(TARGET_OPERATIONAL_ROWS[0])
     end = rows.index(("GET", "/api/v1/audit", "AuditFilter", "AuditListView"))
     assert rows[start:end] == TARGET_OPERATIONAL_ROWS
 
 
-def test_operational_route_dtos_cover_exact_route_contract_names_without_duplicates() -> None:
+def test_current_operational_route_names_and_legacy_registry_are_exact() -> None:
     operational_dtos = _operational_dtos()
     expected_names = (
         "ReachyView",
         "GestureTestRequest",
         "AcceptedOperationView",
         "OfflineCapabilityView",
         "OfflinePromptTestRequest",
         "PrivacyView",
         "PrivacyActivateRequest",
         "PrivacyDeactivateRequest",
         "AccessConfigView",
         "AccessConfigPatchRequest",
     )
     route_names = {row[2] for row in TARGET_OPERATIONAL_ROWS if row[2] != "Empty"} | {
         row[3] for row in TARGET_OPERATIONAL_ROWS if row[3] not in {"204", "Empty"}
     }
-    assert route_names == set(expected_names)
+    assert route_names == {
+        "OwnerReachyStatusView",
+        "GestureTestRequest",
+        "AcceptedOperationView",
+        "OfflineCapabilityView",
+        "OfflinePromptTestRequest",
+        "PrivacyView",
+        "PrivacyActivateRequest",
+        "PrivacyDeactivateRequest",
+        "OwnerAccessStatusView",
+        "AccessConfigPatchRequest",
+        "AccessConfigView",
+    }
+    read_dtos = _module("tuntun_core.api.operational_read_dtos")
+    registry = _module("tuntun_core.api.owner_dto_registry")
+    for name in ("OwnerReachyStatusView", "OwnerAccessStatusView"):
+        assert registry.OWNER_API_ROUTE_DTO_MODELS_BY_NAME[name] is getattr(read_dtos, name)
+
+    # The legacy registry remains exact even though the two GETs use new DTOs.
     assert set(expected_names) <= set(operational_dtos.__all__)
 
     routed_models = operational_dtos.OPERATIONAL_ROUTE_DTO_MODELS
     assert type(routed_models) is tuple
     assert tuple(model.__name__ for model in routed_models) == expected_names
     assert len(routed_models) == len(set(routed_models)) == len(expected_names)
     assert {getattr(operational_dtos, name) for name in expected_names} == set(routed_models)
     assert routed_models.count(operational_dtos.AcceptedOperationView) == 1
     assert routed_models.count(operational_dtos.PrivacyActivateRequest) == 1
     assert routed_models.count(operational_dtos.PrivacyDeactivateRequest) == 1
