# Route-persistence final body handoff

Source implementation DONE and frozen under `search-route-persistence-final-brief.md`. Only the owned route-persistence module and this report changed. ROOT owns probe expansion and all runtime/import/collection/lint/format.

## Frozen source

`tests/integration/search/test_search_route_persistence.py`, 1,221 lines.

- Current pre-edit file and `.superpowers/sdd/route-persistence-final-before/test_search_route_persistence.py` both verified SHA-256 `7250a54e677acbcb438a961169e86e8916f08e18c897fe4ccb8a51c1ae4a3e72`.
- Frozen final SHA-256 `2f4bcd39bdc67f11e9472a1e483cc25a4d62c088bf74e5bbd6b28ae7cbcbb46e`.

## Exact authorized delta

The original unsent public function now takes only tmp_path and consumed; False selects unsent_unconsumed and True selects unsent_consumed. Its original asyncio marker and False/True parametrization/IDs remain exact. The original in-flight public function now takes only tmp_path and selects in_flight. Its asyncio marker and node name remain exact. Removed only the temporary test_route_persistence_capture_representative_unsent parent.

All private helpers/bodies/evidence, optional helper defaults, existing assertions, SQL, cleanup/finally logic and four other native identities are byte-identical. Complete read-only text comparison removed only the two public function spans and temporary parent from before/after, then matched every remaining byte, including markers. The full diff below contains only those three changes.

No runtime/import/collection/lint/format/Git/network/dependency/native or cleanup action was performed. Representative evidence belongs to ROOT; final two/new full module claims await ROOT's actual gates. No interface concerns and no further source edits until explicit release.

## Full source diff

```diff
--- .superpowers/sdd/route-persistence-final-before/test_search_route_persistence.py	2026-09-24 12:48:21
+++ tests/integration/search/test_search_route_persistence.py	2026-09-24 12:48:43
@@ -798,11 +798,9 @@
 @pytest.mark.asyncio
 @pytest.mark.parametrize("consumed", (False, True))
 async def test_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity(
-    database, route_clock, catalog, budget_evidence, consumed, monkeypatch
+    tmp_path, consumed
 ):
-    await _run_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity(
-        database, route_clock, catalog, budget_evidence, consumed, monkeypatch
-    )
+    run_capture_child(tmp_path, "unsent_consumed" if consumed else "unsent_unconsumed")
 
 
 async def _run_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity(
@@ -992,11 +990,9 @@
 
 @pytest.mark.asyncio
 async def test_turn_lifecycle_reconciles_real_in_flight_route_without_unsent_release(
-    database, route_clock, catalog, budget_evidence, monkeypatch
+    tmp_path,
 ):
-    await _run_turn_lifecycle_reconciles_real_in_flight_route_without_unsent_release(
-        database, route_clock, catalog, budget_evidence, monkeypatch
-    )
+    run_capture_child(tmp_path, "in_flight")
 
 
 async def _run_turn_lifecycle_reconciles_real_in_flight_route_without_unsent_release(
@@ -1127,11 +1123,6 @@
 
 
 @pytest.mark.asyncio
-async def test_route_persistence_capture_representative_unsent(tmp_path):
-    run_capture_child(tmp_path, "unsent_unconsumed")
-
-
-@pytest.mark.asyncio
 async def test_persist_rejects_route_budget_attempt_mismatch(
     database, route_clock, catalog, budget_evidence
 ):
```

