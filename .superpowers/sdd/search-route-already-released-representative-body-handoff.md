# Already-released representative caller handoff

Source implementation DONE and frozen under `search-route-already-released-representative-brief.md`. ROOT owns the parallel probe and all runtime/import/collection/lint/format.

## Frozen source

Owned file: `tests/integration/search/test_search_owned_route_empty_released.py`, 444 lines.

- Beforeimage `.superpowers/sdd/route-already-released-capture-before/test_search_owned_route_empty_released.py` and pre-edit current source matched `7c84f0ee954f73686357af829f1a0c84031536709027d311230f38feac7da7ed`.
- Frozen SHA-256: `3f8124b73116d0979d6f12632f0bcc692654b19730c159579c430741fb546a8c`.

Only this Python path and this report were edited. The persistence helpers/module, probe and all other frozen paths were not changed.

## Exact delta

Added the standard-library-only probe launcher import. The original pair's public function retains its original native fixture signature and consumed False/True parametrization; it delegates to the new private helper **without** evidence. The private helper preserves the original argument order (monkeypatch before consumed) and adds keyword-only capture_evidence=None.

Original body statements/assertions/SQL contexts remain exact, apart from optional dictionary forwarding to the existing two shared helpers and a passive final body dictionary. All specified keys use actual existing objects: owner/record/slot/route/cursor/phase/signals, consumed/call_id/removed_sources, before/after/events/selected. This block is outside the final read transaction but inside _real_route; body_complete=True is assigned last. No additional SQL, acknowledgment, task, lifecycle cleanup, mutation or catch was added.

One temporary tmp_path-only parent `test_owned_already_released_capture_representative` selects only `already_released_unconsumed`; it uses the unchanged module asyncio mark. Neither original pair ID nor consumed child scenario is activated at this stage. The other five empty/orphan cases remain byte-identical.

## Preservation and qualification boundary

Read the full diff below. A read-only text reconstruction reversed only the explicit import, temporary parent, private extraction/signature, two evidence-forwarding call changes and final passive block; the complete resulting text matched the entire original beforeimage byte-for-byte. This checks all original assertions/lexical contexts and every unrelated byte, including original markers/IDs and the other five case bodies.

No imports/runtime/collection/tests/lint/format/Git/network/dependency/native/cleanup operations were performed. ROOT baseline9eac58 is the genuine behavioral RED; no agent runtime proof is claimed. Source remains frozen, with strict representative proof/review required before consumed scenario or final original-pair migration. No interface uncertainty identified.

## Full source diff

```diff
--- .superpowers/sdd/route-already-released-capture-before/test_search_owned_route_empty_released.py	2026-09-24 12:52:57
+++ tests/integration/search/test_search_owned_route_empty_released.py	2026-09-24 12:55:05
@@ -12,6 +12,7 @@
 from tuntun_core.services.search.workflow import InMemoryCitationRegistryManager
 from tuntun_core.services.storage_time import utc_storage
 
+from tests.fixtures.search_route_persistence_capture_probe import run_capture_child
 from tests.fixtures.search_status_owned import _cursor, _owner, start_deciding
 from tests.integration.search.test_search_owned_route_capture_authority import (
     _trace_sql,
@@ -144,7 +145,24 @@
 async def test_owned_already_released_unsent_route_removes_only_owned_sources(
     database, route_clock, catalog, budget_evidence, monkeypatch, consumed
 ):
-    async with _real_route(database, route_clock, catalog, budget_evidence) as (
+    await _run_owned_already_released_unsent_route_removes_only_owned_sources(
+        database, route_clock, catalog, budget_evidence, monkeypatch, consumed
+    )
+
+
+async def _run_owned_already_released_unsent_route_removes_only_owned_sources(
+    database,
+    route_clock,
+    catalog,
+    budget_evidence,
+    monkeypatch,
+    consumed,
+    *,
+    capture_evidence=None,
+):
+    async with _real_route(
+        database, route_clock, catalog, budget_evidence, capture_evidence=capture_evidence
+    ) as (
         owner,
         route,
         adapter,
@@ -166,7 +184,13 @@
         before = dict(await _snapshot(database))
         removed = _SourceIds(reservation_id=route.budget_reservation_id, provider_call_id=call_id)
         await _close_through_actual_cleanup(
-            database, owner, route, route_clock, monkeypatch, removed_sources=removed
+            database,
+            owner,
+            route,
+            route_clock,
+            monkeypatch,
+            removed_sources=removed,
+            capture_evidence=capture_evidence,
         )
         after = dict(await _snapshot(database))
         assert after["budget_reservations"] == before["budget_reservations"]
@@ -187,8 +211,30 @@
                 )
             )
             assert selected == ("closing", 4, 0, None)
+        if capture_evidence is not None:
+            capture_evidence["body"] = dict(
+                owner=owner,
+                record=owner.record,
+                slot=owner.record.status,
+                route=route,
+                body_cursor=owner.record.status.cursor,
+                body_phase=owner.record.phase,
+                signals=signals,
+                consumed=consumed,
+                call_id=call_id,
+                removed_sources=removed,
+                before=before,
+                after=after,
+                events=events,
+                selected=selected,
+            )
+            capture_evidence["body_complete"] = True
 
 
+async def test_owned_already_released_capture_representative(tmp_path):
+    run_capture_child(tmp_path, "already_released_unconsumed")
+
+
 @pytest.mark.parametrize("stage", ("never_started", "rolled_back_start"))
 async def test_owned_no_cursor_orphan_receipt_rejects_empty_capture(
     database, route_clock, catalog, budget_evidence, monkeypatch, stage
```

