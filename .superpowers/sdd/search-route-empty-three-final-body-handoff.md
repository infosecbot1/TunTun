# Empty-three final caller source handoff

Caller source FROZEN. Binding brief SHA-256: `e3d431c55f9fac93453adb7cfa0e3f7847a6b85c7d30ea827d4e1305edc5b177`.

Only edited Python path: `tests/integration/search/test_search_owned_route_empty_released.py`.
Beforeimage: `.superpowers/sdd/route-empty-three-final-before/test_search_owned_route_empty_released.py`, verified SHA-256 `708e6079b929bbf6e7b333cc195db458f19dcdb55fbdac705a5156b8a5eda3b5`.
Frozen caller SHA-256: `1cf63951491db6f021b9d31c78b6381518f5da15c698b365fb993237fbb00cf4`.

## Exact delta and preservation

- Changed only the original empty-route public wrapper to `(tmp_path, stage)` and the brief's exact three-entry child mapping, preserving the decorator and three original IDs.
- Removed exactly the two temporary representative parents.
- Private helper, default None behavior, all passive evidence, original body/assertions, imports, accepted pair and orphan tail are byte-identical to the beforeimage.
- Read-only text reconstruction performed the two exact replacements on the beforeimage and compared the resulting **entire module** to current source: equal. Both replacement targets were unique; no temporary representative names remain.
- Complete diff below was read. No other source was edited by this agent. ROOT separately owns the probe.
- No imports, runtime, collection, tests, lint, format, Git, network, native or cleanup operations were performed. Current stage has no agent runtime claim; ROOT qualification and independent review remain required. No known interface concerns. No orphan implementation is released.

## Complete diff

```diff
--- .superpowers/sdd/route-empty-three-final-before/test_search_owned_route_empty_released.py	2026-09-24 13:14:58
+++ tests/integration/search/test_search_owned_route_empty_released.py	2026-09-24 13:16:09
@@ -38,11 +38,14 @@
 
 
 @pytest.mark.parametrize("stage", ("never_started", "rolled_back_start", "deciding"))
-async def test_owned_empty_route_is_read_only_and_fully_released(
-    database, route_clock, catalog, budget_evidence, monkeypatch, stage
-):
-    await _run_owned_empty_route_is_read_only_and_fully_released(
-        database, route_clock, catalog, budget_evidence, monkeypatch, stage
+async def test_owned_empty_route_is_read_only_and_fully_released(tmp_path, stage):
+    run_empty_capture_child(
+        tmp_path,
+        {
+            "never_started": "empty_never_started",
+            "rolled_back_start": "empty_rolled_back_start",
+            "deciding": "empty_deciding",
+        }[stage],
     )
 
 
@@ -236,14 +239,6 @@
                 allocations=capture_evidence["setup"]["allocations"],
             )
             capture_evidence["body_complete"] = True
-
-
-async def test_owned_empty_route_capture_representative_never_started(tmp_path):
-    run_empty_capture_child(tmp_path, "empty_never_started")
-
-
-async def test_owned_empty_route_capture_representative_deciding(tmp_path):
-    run_empty_capture_child(tmp_path, "empty_deciding")
 
 
 @pytest.mark.parametrize("consumed", (False, True))
```

