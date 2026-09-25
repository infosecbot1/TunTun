# Route-persistence representative body handoff

Source implementation DONE and frozen. Binding release: `search-route-persistence-representative-brief.md`. ROOT owns the new probe and all runtime/import/collection/lint/format; no such operations were performed by this source agent.

## Frozen owned source

`tests/integration/search/test_search_route_persistence.py`, 1,230 lines.

- Beforeimage `.superpowers/sdd/route-persistence-capture-before/test_search_route_persistence.py` and current pre-edit source both matched `c48bb771160f41038b5a4862a43523deccfddc71323e07e5145aa9d114d79178`.
- Frozen implementation SHA-256: `7250a54e677acbcb438a961169e86e8916f08e18c897fe4ccb8a51c1ae4a3e72`.

Only this Python path and this report were edited. All prior protected source files, production/helpers outside this module and ROOT's concurrently owned probe are untouched.

## Complete interface/delta

Both original lifecycle test functions retain their exact public signatures, asyncio markers, and original False/True parametrization. They await their new private counterparts without evidence. All three original IDs still execute native default behavior; no original child migration is activated. The sole temporary child parent is `test_route_persistence_capture_representative_unsent(tmp_path)`, explicitly asyncio-marked, calling `run_capture_child(tmp_path, "unsent_unconsumed")`. One launcher import is added.

Private helpers preserve the original argument order and append keyword-only `capture_evidence=None`. The optional dictionary is forwarded to the two explicitly released helper seams. The originals' assertions, SQL, fault/observation logic, worker calls, native transaction exits and original body ordering remain intact.

- `_real_route` adds only the optional keyword and passive `route_fixture` dictionary immediately before its unchanged four-item yield. All six specified keys hold exact existing references, including adapter and owner lists. Its original prepare/persist/bound assertions and complete finally block remain unchanged.
- `_close_through_actual_cleanup` adds only the optional keyword and two guarded blocks: exact `cleanup_evidence` references after genuine cleanup/P construction and before try/wait, then exact result/error/outcome/P-note snapshot after the entire original try/finally. Nested helper_complete is assigned last. Default None retains original implicit None return and performs no evidence work.
- Final `body` dictionary keys exactly match the brief. Unsent adds consumed/unrelated/removed_sources; in-flight adds existing before/normalized-after snapshots. Each top-level body_complete assignment occurs last, after all original assertions and real transaction exits.

No allocation, cleanup, acknowledgment, task, SQL read, provider/source change, state reset or error catch was added. Evidence preserves the actual lifecycle-originals list as an existing owner-originals subset witness; it does not append or deduplicate any custody list.

## Preservation checks and limitations

Read the complete source diff. A read-only textual reconstruction removed the five authorized passive evidence blocks, reversed only the explicit import/temporary parent, helper extraction/signatures and optional argument forwarding, then matched the full beforeimage **byte-for-byte**. This verifies all unrelated bytes/four native controls, both original bodies/assertions, original public signatures/decorators/IDs, and both original finally blocks. The initial check script's regex block counter was corrected to a line/indentation-based textual check; no source change was needed and the complete comparison then matched.

These are source preservation checks, not Python parsing/runtime proof. No imports/tests/lint/format/Git/dependency/network or cleanup activity occurred. ROOT's genuine baseline67ad0e remains the behavioral RED; strict representative C/M/task/state/finalizer outcomes await ROOT's probe qualification. No interface uncertainty identified. The new probe must be present before import/collection, and original-three child migration remains unreleased. No further edits after this freeze without explicit release.

## Full source diff

```diff
--- .superpowers/sdd/route-persistence-capture-before/test_search_route_persistence.py	2026-09-24 12:39:45
+++ tests/integration/search/test_search_route_persistence.py	2026-09-24 12:40:45
@@ -20,6 +20,7 @@
 from tuntun_core.services.search.workflow import InMemoryCitationRegistryManager
 from tuntun_core.services.storage_time import utc_storage
 
+from tests.fixtures.search_route_persistence_capture_probe import run_capture_child
 from tests.fixtures.search_status_owned import _cursor
 from tests.integration.search.test_search_status_budget_writes import (
     _snapshot,
@@ -620,7 +621,15 @@
 
 
 async def _close_through_actual_cleanup(
-    database, owner, route, route_clock, monkeypatch, *, removed_sources=None, wrong_owner=False
+    database,
+    owner,
+    route,
+    route_clock,
+    monkeypatch,
+    *,
+    removed_sources=None,
+    wrong_owner=False,
+    capture_evidence=None,
 ):
     handoff, record = owner.handoff, owner.record
     slot = record.status
@@ -712,6 +721,23 @@
     assert cleanup.owner is not None and cleanup.owner is not asyncio.current_task()
     primary = asyncio.CancelledError("original search body cancellation")
     producer_handoff_started = False
+    if capture_evidence is not None:
+        capture_evidence["cleanup_evidence"] = dict(
+            cleanup=cleanup,
+            cleanup_owner=cleanup.owner,
+            cleanup_settlement=cleanup.settlement,
+            primary=primary,
+            lifecycle=lifecycle,
+            citations=citations,
+            native_factory=native_factory,
+            lifecycle_originals=originals,
+            allocation_tasks=allocation_tasks,
+            returns=returns,
+            network_calls=network_calls,
+            before_cursor=before_cursor,
+            removed_sources=removed_sources,
+            wrong_owner=wrong_owner,
+        )
     try:
         if wrong_owner:
             with pytest.raises(PermissionError, match="^search_cleanup_owner$"):
@@ -759,6 +785,14 @@
             producer_handoff_started = True
             await handoff.failed(record, primary)
         assert cleanup.owner.done(), "actual cleanup owner must be joined before fixture exit"
+    if capture_evidence is not None:
+        capture_evidence["cleanup_evidence"].update(
+            result=result,
+            error=result.error,
+            outcome=originals[0].transaction_outcome,
+            primary_notes=tuple(getattr(primary, "__notes__", ())),
+        )
+        capture_evidence["cleanup_evidence"]["helper_complete"] = True
 
 
 @pytest.mark.asyncio
@@ -766,7 +800,24 @@
 async def test_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity(
     database, route_clock, catalog, budget_evidence, consumed, monkeypatch
 ):
-    async with _real_route(database, route_clock, catalog, budget_evidence) as (
+    await _run_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity(
+        database, route_clock, catalog, budget_evidence, consumed, monkeypatch
+    )
+
+
+async def _run_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity(
+    database,
+    route_clock,
+    catalog,
+    budget_evidence,
+    consumed,
+    monkeypatch,
+    *,
+    capture_evidence=None,
+):
+    async with _real_route(
+        database, route_clock, catalog, budget_evidence, capture_evidence=capture_evidence
+    ) as (
         owner,
         authorized_route,
         adapter,
@@ -808,6 +859,7 @@
             monkeypatch,
             removed_sources=removed_sources,
             wrong_owner=not consumed,
+            capture_evidence=capture_evidence,
         )
         assert signals == ["search_route_revocation"]
         async with database.factory() as original:
@@ -916,13 +968,49 @@
                 assert selected.search_receipt_id is None
 
             await original.run_sync(read)
+        if capture_evidence is not None:
+            capture_evidence["body"] = dict(
+                owner=owner,
+                record=owner.record,
+                slot=owner.record.status,
+                route=authorized_route,
+                body_cursor=owner.record.status.cursor,
+                body_phase=owner.record.phase,
+                key=key,
+                before_current=before_current,
+                before_household=before_household,
+                call_id=call_id,
+                ledger_id=ledger_id,
+                events=events,
+                signals=signals,
+                consumed=consumed,
+                unrelated=unrelated,
+                removed_sources=removed_sources,
+            )
+            capture_evidence["body_complete"] = True
 
 
 @pytest.mark.asyncio
 async def test_turn_lifecycle_reconciles_real_in_flight_route_without_unsent_release(
     database, route_clock, catalog, budget_evidence, monkeypatch
 ):
-    async with _real_route(database, route_clock, catalog, budget_evidence) as (
+    await _run_turn_lifecycle_reconciles_real_in_flight_route_without_unsent_release(
+        database, route_clock, catalog, budget_evidence, monkeypatch
+    )
+
+
+async def _run_turn_lifecycle_reconciles_real_in_flight_route_without_unsent_release(
+    database,
+    route_clock,
+    catalog,
+    budget_evidence,
+    monkeypatch,
+    *,
+    capture_evidence=None,
+):
+    async with _real_route(
+        database, route_clock, catalog, budget_evidence, capture_evidence=capture_evidence
+    ) as (
         owner,
         authorized_route,
         adapter,
@@ -943,7 +1031,12 @@
         assert call_id is not None and ledger_id is None
         before = dict(await _snapshot(database))
         await _close_through_actual_cleanup(
-            database, owner, authorized_route, route_clock, monkeypatch
+            database,
+            owner,
+            authorized_route,
+            route_clock,
+            monkeypatch,
+            capture_evidence=capture_evidence,
         )
         assert signals == ["search_route_revocation"]
         async with database.factory() as original:
@@ -1012,9 +1105,33 @@
             row for row in after["runtime_settings"] if row[0] != outbox_key
         )
         assert after == before
+        if capture_evidence is not None:
+            capture_evidence["body"] = dict(
+                owner=owner,
+                record=owner.record,
+                slot=owner.record.status,
+                route=authorized_route,
+                body_cursor=owner.record.status.cursor,
+                body_phase=owner.record.phase,
+                key=key,
+                before_current=before_current,
+                before_household=before_household,
+                call_id=call_id,
+                ledger_id=ledger_id,
+                events=events,
+                signals=signals,
+                before=before,
+                after=after,
+            )
+            capture_evidence["body_complete"] = True
 
 
 @pytest.mark.asyncio
+async def test_route_persistence_capture_representative_unsent(tmp_path):
+    run_capture_child(tmp_path, "unsent_unconsumed")
+
+
+@pytest.mark.asyncio
 async def test_persist_rejects_route_budget_attempt_mismatch(
     database, route_clock, catalog, budget_evidence
 ):
@@ -1074,7 +1191,7 @@
 
 
 @asynccontextmanager
-async def _real_route(database, route_clock, catalog, budget_evidence):
+async def _real_route(database, route_clock, catalog, budget_evidence, *, capture_evidence=None):
     from tests.fixtures.search_status_owned import _owner
     from tests.integration.search.test_search_status_route_writes import (
         _adapter,
@@ -1098,6 +1215,15 @@
         try:
             await _persist(adapter, owner, authorized_route, permit)
             await _assert_bound(database, owner, authorized_route, permit)
+            if capture_evidence is not None:
+                capture_evidence["route_fixture"] = dict(
+                    owner=owner,
+                    route=authorized_route,
+                    adapter=adapter,
+                    signals=signals,
+                    adapter_originals=originals,
+                    owner_originals=owner.originals,
+                )
             yield owner, authorized_route, adapter, signals
         finally:
             for original in (*originals, *owner.originals):
```

