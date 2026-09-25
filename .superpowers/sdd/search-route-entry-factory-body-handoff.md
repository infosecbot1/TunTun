# Entry factory singleton caller source handoff

Caller source FROZEN. Implemented Task 1 of approved plan `cc93a58b2669d1cd31f13a818de40ee417779a3d773dbf9ad034a60412897164` under binding brief `cf3de26992b395a618416bd4b007b9092fbc1cff143eeec45da57ec166c9c78c`.

## Scope and hashes

Only edited Python path: `tests/integration/search/test_search_owned_route_entry_faults.py`.
Beforeimage: `.superpowers/sdd/entry-factory-before/test_search_owned_route_entry_faults.py`, verified equal to pre-edit source at SHA-256 `d13913bf2e0cc9681e052ea44556db09b7647c37454f209b04491ca57ee7be28`.
Frozen caller SHA-256: `6e94104629537c6525d4527e4fde0553675e6a1d0fd98df25a9b9218a5c3021f`.
ROOT separately owns the new factory probe. No other Python path was edited by this agent.

## Exact changes and checkpoint mapping

- Added only the new factory-probe `run_capture_child` import.
- Added keyword-only `capture_evidence=None` to local _entry_case and forwarded it to the already-optional _real_route. The original four-item destructuring, yield, setup, observers, patch scope and finally operations remain unchanged.
- Extracted the complete factory singleton body into `_run_owned_route_factory_failure_abandons_only_unnoted_attempt(..., *, capture_evidence=None)`, forwarding the same evidence to _entry_case.
- Original public singleton is now the brief's tmp_path-only async parent calling `run_capture_child(tmp_path, "factory_failure")`; no temporary/extra parent.
- Exactly four guarded passive blocks, with the approved plan's exact keys and mappings:
  1. `entry` after original two patch installations, before try/yield; actual case/owner/record/slot/route/adapter/signals/body task/cursor/ordinary acknowledgment/lease/producer and passive owner_items/adapter_items tuples.
  2. `harness` after the last original finally assertion, then harness_complete=True last.
  3. `cleanup` immediately after unchanged _request_cleanup(case), before original wait; actual case/cleanup/owner/settlement/C/body P.
  4. `body` after original final snapshot equality, then body_complete=True last; actual before/C/attempt/cursor/phase/native results/P notes.
- No checkpoint/interface deviations. Signature/call layout is multiline only for readability; semantics/keys are exactly the approved plan.

None remains the original default: explicit None reaches the external helper's pre-existing None guard; all added evidence blocks are skipped. No body/default behavior of other ten owned cases is changed. No external helper was rewritten.

## Preservation evidence and limits

Read-only textual reconstruction removed the unique new import, restored the original harness signature/call, removed the unique public child wrapper, restored the original body header/call, and stripped exactly four indentation-delimited evidence blocks. The resulting **entire module equals the saved beforeimage byte-for-byte**. Separately, the complete tail from the constructor test through all remaining cases/helpers is byte-identical.

This preserves original statements/assertions/comments, callbacks and exception propagation, four-item real-route yield, and default behavior except the released singleton public containment. Full diff below was read. No new await, SQL, native object, task, original allocation, acknowledgment, observer or authority write was introduced.

No imports/runtime/collection/tests/lint/format/Git/network/deletion/native operations were performed. ROOT qualification/source review remain required; no new test result or production-cleanup success is claimed. No source-interface concerns found. Source remains frozen until explicit release.

## Complete diff

```diff
--- .superpowers/sdd/entry-factory-before/test_search_owned_route_entry_faults.py	2026-09-24 13:47:57
+++ tests/integration/search/test_search_owned_route_entry_faults.py	2026-09-24 13:50:44
@@ -30,6 +30,7 @@
 from tuntun_core.services.search.workflow import InMemoryCitationRegistryManager
 from tuntun_core.services.storage_time import utc_storage
 
+from tests.fixtures.search_route_entry_factory_capture_probe import run_capture_child
 from tests.fixtures.search_status_owned import _cursor
 from tests.integration.search.test_search_route_persistence import _real_route
 from tests.integration.search.test_search_status_budget_writes import (
@@ -123,8 +124,12 @@
 
 
 @asynccontextmanager
-async def _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch):
-    async with _real_route(database, route_clock, catalog, budget_evidence) as (
+async def _entry_case(
+    database, route_clock, catalog, budget_evidence, monkeypatch, *, capture_evidence=None
+):
+    async with _real_route(
+        database, route_clock, catalog, budget_evidence, capture_evidence=capture_evidence
+    ) as (
         owner,
         route,
         adapter,
@@ -213,6 +218,24 @@
         with monkeypatch.context() as patch:
             patch.setattr(owner.handoff, "_uow_factory", observe_factory)
             patch.setattr(lifecycle, "close_owned_turn", observe_route)
+            if capture_evidence is not None:
+                capture_evidence["entry"] = dict(
+                    case=case,
+                    owner=owner,
+                    record=owner.record,
+                    slot=slot,
+                    route=route,
+                    adapter=adapter,
+                    signals=signals,
+                    body_task=asyncio.current_task(),
+                    cursor=slot.cursor,
+                    acknowledged=slot.acknowledged,
+                    acknowledgment=slot.acknowledgment,
+                    lease=owner.record.lease,
+                    producer=owner.record.producer_quiescent,
+                    owner_items=tuple(owner.originals),
+                    adapter_items=tuple(capture_evidence["route_fixture"]["adapter_originals"]),
+                )
             try:
                 yield case
             finally:
@@ -224,16 +247,44 @@
                     assert case.cleanup.owner.done()
                 # Fixture teardown cannot supply native recovery evidence.
                 assert all(original.terminal_release_complete for original in case.originals)
+                if capture_evidence is not None:
+                    capture_evidence["harness"] = dict(
+                        case=case,
+                        task=asyncio.current_task(),
+                        cleanup=case.cleanup,
+                        originals=case.originals,
+                    )
+                    capture_evidence["harness_complete"] = True
 
 
-async def test_owned_route_factory_failure_abandons_only_unnoted_attempt(
-    database, route_clock, catalog, budget_evidence, monkeypatch
+async def test_owned_route_factory_failure_abandons_only_unnoted_attempt(tmp_path):
+    run_capture_child(tmp_path, "factory_failure")
+
+
+async def _run_owned_route_factory_failure_abandons_only_unnoted_attempt(
+    database, route_clock, catalog, budget_evidence, monkeypatch, *, capture_evidence=None
 ):
-    async with _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
+    async with _entry_case(
+        database,
+        route_clock,
+        catalog,
+        budget_evidence,
+        monkeypatch,
+        capture_evidence=capture_evidence,
+    ) as case:
         before = await _snapshot(database)
         primary = _EntryFault("private factory failure")
         case.factory_fault = primary
         _request_cleanup(case)
+        if capture_evidence is not None:
+            capture_evidence["cleanup"] = dict(
+                case=case,
+                cleanup=case.cleanup,
+                cleanup_owner=case.cleanup.owner,
+                cleanup_settlement=case.cleanup.settlement,
+                primary=primary,
+                body_primary=case.body_primary,
+            )
         await _wait_event(case.route_finished)
         await _quiesce_producer_once(case)
         _assert_cleanup_error(case, primary)
@@ -247,6 +298,19 @@
         assert case.owner.record.lease is None and case.owner.record.cleanup is None
         assert case.signals == []
         assert await _snapshot(database) == before
+        if capture_evidence is not None:
+            capture_evidence["body"] = dict(
+                case=case,
+                before=before,
+                primary=primary,
+                attempt=attempt,
+                cursor=case.slot.cursor,
+                phase=case.owner.record.phase,
+                owner_result=case.cleanup.owner.result(),
+                settlement_result=case.cleanup.settlement.result(),
+                primary_notes=tuple(getattr(case.body_primary, "__notes__", ())),
+            )
+            capture_evidence["body_complete"] = True
 
 
 async def test_owned_route_constructor_failure_observes_native_no_transaction(
```

