# owner-budget-provider incremental review fixture-fix-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## tests/integration/api/test_owner_app_composition.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/api/test_owner_app_composition.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_app_composition.py
index ddc18b7..9b1ccea 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-budget-provider-review-before/tests/integration/api/test_owner_app_composition.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/api/test_owner_app_composition.py
@@ -75,20 +75,21 @@ from tuntun_core.api.owner_reads import (
 from tuntun_core.api.profile_consent_dtos import (
     ConsentListView,
     ConsentView,
     OverviewView,
     ProfileClass,
     ProfileFilter,
     ProfileListView,
     ProfileSummaryView,
     ProfileView,
 )
+from tuntun_core.api.provider_budget_read_dtos import OwnerBudgetView, OwnerProviderListView
 from tuntun_core.api.search_dtos import SearchModeSummaryV1, SearchStatusV1
 from tuntun_core.domain.profile import ConsentPurpose
 
 type _ReadOverride = (
     OverviewReader
     | ProviderListReader
     | BudgetReader
     | ReachyReader
     | OfflineCapabilityReader
     | PrivacyReader
@@ -236,39 +237,130 @@ class _Reads:
     async def overview(self, context: OwnerRequestContext) -> OverviewView:
         self._record("overview", context)
         return OverviewView(
             generated_at=_NOW,
             profile_count=2,
             active_profile_count=2,
             consent_health="ok",
             pending_operation_count=0,
         )
 
-    async def providers(self, context: OwnerRequestContext) -> ProviderListView:
+    async def providers(self, context: OwnerRequestContext) -> OwnerProviderListView:
         self._record("providers", context)
-        return ProviderListView()
+        return OwnerProviderListView.model_validate(
+            {
+                "generated_at": _NOW,
+                "runtime_identity_observed_at": _NOW - timedelta(seconds=1),
+                "fx": {
+                    "state": "current",
+                    "fx_version": "mas-2026-09-05",
+                    "effective_at": _NOW - timedelta(days=1),
+                    "expires_at": _NOW + timedelta(days=1),
+                    "source_sha256": "f" * 64,
+                    "micros_sgd_per_usd": 1_350_000,
+                },
+                "providers": (
+                    {
+                        "provider": "openai",
+                        "configuration_enabled": None,
+                        "toggle_supported": False,
+                        "availability": "ready",
+                        "review": {
+                            "state": "current",
+                            "reviewed_at": _NOW - timedelta(days=1),
+                            "expires_at": _NOW + timedelta(days=30),
+                            "source_sha256": "a" * 64,
+                            "dashboard_sha256": "b" * 64,
+                            "hard_limit_micros_usd": 100_000_000,
+                        },
+                        "routes": (
+                            {
+                                "purpose": "cloud_stt",
+                                "category": "stt",
+                                "model": "gpt-transcribe",
+                                "availability": "ready",
+                                "review_state": "current",
+                                "pricing": {
+                                    "state": "current",
+                                    "pricing_version": "openai-2026-09-05",
+                                    "effective_at": _NOW - timedelta(days=1),
+                                    "expires_at": _NOW + timedelta(days=1),
+                                    "source_sha256": "c" * 64,
+                                },
+                                "activation": {
+                                    "state": "current",
+                                    "issued_at": _NOW - timedelta(hours=1),
+                                    "expires_at": _NOW + timedelta(hours=1),
+                                },
+                            },
+                            {
+                                "purpose": "cloud_reasoning",
+                                "category": "llm",
+                                "model": "gpt-5.6-sol",
+                                "availability": "ready",
+                                "review_state": "current",
+                                "pricing": {
+                                    "state": "current",
+                                    "pricing_version": "openai-2026-09-05",
+                                    "effective_at": _NOW - timedelta(days=1),
+                                    "expires_at": _NOW + timedelta(days=1),
+                                    "source_sha256": "d" * 64,
+                                },
+                                "activation": {
+                                    "state": "not_required",
+                                    "issued_at": None,
+                                    "expires_at": None,
+                                },
+                            },
+                            {
+                                "purpose": "cloud_tts",
+                                "category": "tts",
+                                "model": "tts-1",
+                                "availability": "ready",
+                                "review_state": "current",
+                                "pricing": {
+                                    "state": "current",
+                                    "pricing_version": "openai-2026-09-05",
+                                    "effective_at": _NOW - timedelta(days=1),
+                                    "expires_at": _NOW + timedelta(days=1),
+                                    "source_sha256": "e" * 64,
+                                },
+                                "activation": {
+                                    "state": "current",
+                                    "issued_at": _NOW - timedelta(hours=1),
+                                    "expires_at": _NOW + timedelta(hours=1),
+                                },
+                            },
+                        ),
+                        "updated_at": None,
+                    },
+                ),
+            }
+        )
 
-    async def budget(self, context: OwnerRequestContext) -> BudgetView:
+    async def budget(self, context: OwnerRequestContext) -> OwnerBudgetView:
         self._record("budget", context)
-        return BudgetView(
+        return OwnerBudgetView(
             generated_at=_NOW,
             month_key="2026-09",
             timezone="Asia/Singapore",
             soft_limit_micros_sgd=100_000_000,
             hard_limit_micros_sgd=150_000_000,
             spent_micros_sgd=1_000_000,
             reserved_micros_sgd=2_000_000,
             projected_micros_sgd=3_000_000,
+            accounting_state="recorded",
+            freeze={"state": "none", "reason_code": None, "recorded_at": None},
             state="ok",
             provider_review_state="current",
             pricing_state="current",
-            updated_at=_NOW,
+            updated_at=None,
         )
 
     async def reachy(self, context: OwnerRequestContext) -> ReachyView:
         self._record("reachy", context)
         return ReachyView(
             state="ready",
             ready=True,
             privacy_blocked=False,
             gesture_tests=REACHY_GESTURE_TEST_REGISTRY,
             updated_at=_NOW,
@@ -1880,25 +1972,25 @@ async def test_owner_read_route_wrong_result_fails_closed_without_detail_leakage
 
     async def wrong_result(context: OwnerRequestContext) -> object:
         reads._record(name, context)
         if failure_kind == "dict":
             return {"private": sentinel}
         raise RuntimeError(sentinel)
 
     async def wrong_overview(context: OwnerRequestContext) -> OverviewView:
         return cast(OverviewView, await wrong_result(context))
 
-    async def wrong_providers(context: OwnerRequestContext) -> ProviderListView:
-        return cast(ProviderListView, await wrong_result(context))
+    async def wrong_providers(context: OwnerRequestContext) -> OwnerProviderListView:
+        return cast(OwnerProviderListView, await wrong_result(context))
 
-    async def wrong_budget(context: OwnerRequestContext) -> BudgetView:
-        return cast(BudgetView, await wrong_result(context))
+    async def wrong_budget(context: OwnerRequestContext) -> OwnerBudgetView:
+        return cast(OwnerBudgetView, await wrong_result(context))
 
     async def wrong_reachy(context: OwnerRequestContext) -> ReachyView:
         return cast(ReachyView, await wrong_result(context))
 
     async def wrong_offline(context: OwnerRequestContext) -> OfflineCapabilityView:
         return cast(OfflineCapabilityView, await wrong_result(context))
 
     async def wrong_privacy(context: OwnerRequestContext) -> PrivacyView:
         return cast(PrivacyView, await wrong_result(context))
 
@@ -1933,20 +2025,73 @@ async def test_owner_read_route_wrong_result_fails_closed_without_detail_leakage
         path,
         headers=_owner_headers(),
     )
 
     assert response.status_code == 503
     assert response.headers["cache-control"] == "no-store"
     assert response.headers["dpop-nonce"] == _NEXT_NONCE
     assert sentinel not in response.text
 
 
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    ("name", "path"),
+    (
+        ("providers", "/api/v1/providers"),
+        ("budget", "/api/v1/budget"),
+    ),
+)
+async def test_owner_provider_budget_reads_reject_legacy_mutation_dtos(
+    name: str,
+    path: str,
+) -> None:
+    reads = _Reads()
+
+    async def legacy_providers(context: OwnerRequestContext) -> OwnerProviderListView:
+        reads._record("providers", context)
+        return cast(OwnerProviderListView, ProviderListView())
+
+    async def legacy_budget(context: OwnerRequestContext) -> OwnerBudgetView:
+        reads._record("budget", context)
+        return cast(
+            OwnerBudgetView,
+            BudgetView(
+                generated_at=_NOW,
+                month_key="2026-09",
+                timezone="Asia/Singapore",
+                soft_limit_micros_sgd=100_000_000,
+                hard_limit_micros_sgd=150_000_000,
+                spent_micros_sgd=1_000_000,
+                reserved_micros_sgd=2_000_000,
+                projected_micros_sgd=3_000_000,
+                state="ok",
+                provider_review_state="current",
+                pricing_state="current",
+                updated_at=_NOW,
+            ),
+        )
+
+    readers: dict[str, _ReadOverride] = {
+        "providers": legacy_providers,
+        "budget": legacy_budget,
+    }
+    app = _app_with_read_ports(_read_ports_with_override(reads, name=name, reader=readers[name]))
+
+    response = await _request(app, "GET", path, headers=_owner_headers())
+
+    assert response.status_code == 503
+    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
+    assert response.headers["cache-control"] == "no-store"
+    assert response.headers["dpop-nonce"] == _NEXT_NONCE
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
