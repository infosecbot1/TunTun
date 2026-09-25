# Orphan-two representative caller source handoff

Status: caller source FROZEN. This stage adds only the never-started representative; final original-two migration and rolled-back child activation remain held.

## Hashes and scope

- Binding brief `search-route-orphan-two-representative-brief.md`: `49148a312359abfe86a2be286fde152e08b817f6756940509aff1188bccf5083`.
- Beforeimage `.superpowers/sdd/route-orphan-two-capture-before/test_search_owned_route_empty_released.py`: `1cf63951491db6f021b9d31c78b6381518f5da15c698b365fb993237fbb00cf4`, verified against current source before editing.
- Only edited Python path `tests/integration/search/test_search_owned_route_empty_released.py`: frozen SHA-256 `96736867682c380b98975e0d6c949fde454b512d961278622ea5da1dbcec5f9f`.
- ROOT separately owns the new orphan probe; this agent did not edit it.

## Exact changes

Extracted the complete original body into `_run_owned_no_cursor_orphan_receipt_rejects_empty_capture(..., stage, *, capture_evidence=None)`. Original public function retains its original native fixture signature, decorator and two parameter IDs, delegating without evidence.

Exactly four guarded passive blocks publish the brief's exact admitted/setup/cleanup/body dictionary keys and actual references. Existing lists/observers are reused unchanged; no second factory/capture/ack/SQL observer or new native object is introduced. No extra await, SQL, task, acknowledgment, cleanup or authority write was added. Final body evidence follows the original final `network_calls == []` assertion; body_complete=True is last.

Added only a distinct `run_orphan_capture_child` import alias and the tmp_path-only temporary parent `test_owned_orphan_route_capture_representative_never_started`, mapped to `orphan_never_started`. No orphan_rolled_back_start child literal exists.

## Source preservation

Read-only textual reconstruction removed the unique alias import, approved public delegation/private-header extraction, exactly four indentation-delimited passive blocks only in the orphan region, and the single temporary parent. Result: **entire module equals beforeimage byte-for-byte**.

Separately verified:
- Accepted empty/pair prefix byte-identical after removing only the new alias import.
- Complete original orphan body restored byte-for-byte, including all four observers, exception propagation, SQL contexts, assertions and comments.
- Exactly four passive blocks; no rolled-back child literal.
- Complete diff below read; no other source edits by this agent.

No imports, runtime, collection, tests, lint, format, Git, network, native operations or deletion were performed. ROOT retains runtime/format/review ownership and the disk guard; no runtime acceptance claim is made here. No source-interface uncertainties against the binding brief were found. Frozen pending ROOT qualification/release.

## Complete diff

```diff
--- .superpowers/sdd/route-orphan-two-capture-before/test_search_owned_route_empty_released.py	2026-09-24 13:24:51
+++ tests/integration/search/test_search_owned_route_empty_released.py	2026-09-24 13:25:39
@@ -15,6 +15,9 @@
 from tests.fixtures.search_route_empty_capture_probe import (
     run_capture_child as run_empty_capture_child,
 )
+from tests.fixtures.search_route_orphan_capture_probe import (
+    run_capture_child as run_orphan_capture_child,
+)
 from tests.fixtures.search_route_persistence_capture_probe import run_capture_child
 from tests.fixtures.search_status_owned import _cursor, _owner, start_deciding
 from tests.integration.search.test_search_owned_route_capture_authority import (
@@ -333,7 +336,33 @@
 async def test_owned_no_cursor_orphan_receipt_rejects_empty_capture(
     database, route_clock, catalog, budget_evidence, monkeypatch, stage
 ):
+    await _run_owned_no_cursor_orphan_receipt_rejects_empty_capture(
+        database, route_clock, catalog, budget_evidence, monkeypatch, stage
+    )
+
+
+async def _run_owned_no_cursor_orphan_receipt_rejects_empty_capture(
+    database,
+    route_clock,
+    catalog,
+    budget_evidence,
+    monkeypatch,
+    stage,
+    *,
+    capture_evidence=None,
+):
     async with _owner(database, route_clock, catalog, budget_evidence) as owner:
+        if capture_evidence is not None:
+            capture_evidence["admitted"] = dict(
+                owner=owner,
+                record=owner.record,
+                slot=owner.record.status,
+                initial_attempt=owner.record.status.attempt,
+                initial_start=owner.record.status.start,
+                initial_settlement=owner.record.status.attempt.settlement,
+                body_task=asyncio.current_task(),
+                owner_originals=owner.originals,
+            )
         handoff, record = owner.handoff, owner.record
         slot = record.status
         assert slot is not None
@@ -484,9 +513,47 @@
         monkeypatch.setattr(owner.repository, "capture_route_removal_in_uow", observe_capture)
         monkeypatch.setattr(handoff, "_status_ack_route_original", observe_ack)
         monkeypatch.setattr(lifecycle, "close_owned_turn", observe_route)
+        if capture_evidence is not None:
+            capture_evidence["setup"] = dict(
+                stage=stage,
+                owner=owner,
+                record=record,
+                slot=slot,
+                before=before,
+                receipt_key=receipt_key,
+                cursor=slot.cursor,
+                acknowledged=slot.acknowledged,
+                acknowledgment=slot.acknowledgment,
+                lease=record.lease,
+                producer=record.producer_quiescent,
+                lifecycle=lifecycle,
+                citations=handoff.citations,
+                native_factory=native_factory,
+                owned_close=owned_close,
+                real_capture=real_capture,
+                real_ack=real_ack,
+                originals=originals,
+                attempts=attempts,
+                factory_tasks=factory_tasks,
+                route_tasks=route_tasks,
+                capture_errors=capture_errors,
+                capture_returns=capture_returns,
+                capture_states=capture_states,
+                route_errors=route_errors,
+                route_returns=route_returns,
+                acknowledgments=acknowledgments,
+                network_calls=network_calls,
+            )
         cleanup = handoff._request(record, "cancel")
         assert cleanup.owner is not None and cleanup.owner is not asyncio.current_task()
         primary = asyncio.CancelledError("orphan receipt producer cancellation")
+        if capture_evidence is not None:
+            capture_evidence["cleanup"] = dict(
+                cleanup=cleanup,
+                cleanup_owner=cleanup.owner,
+                cleanup_settlement=cleanup.settlement,
+                primary=primary,
+            )
         with pytest.raises(asyncio.CancelledError) as caught:
             try:
                 raise primary
@@ -536,3 +603,29 @@
         assert slot.finish_permit is None and not slot.retired
         assert record.lease is None and record.cleanup is None
         assert network_calls == []
+        if capture_evidence is not None:
+            capture_evidence["body"] = dict(
+                owner=owner,
+                record=record,
+                slot=slot,
+                stage=stage,
+                before=before,
+                receipt_key=receipt_key,
+                cursor=slot.cursor,
+                phase=record.phase,
+                acknowledged=slot.acknowledged,
+                acknowledgment=slot.acknowledgment,
+                original=original,
+                outcome=outcome,
+                attempt=attempt,
+                result=result,
+                rejection=rejection,
+                owner_result=cleanup.owner.result(),
+                settlement_result=cleanup.settlement.result(),
+                primary_notes=tuple(getattr(primary, "__notes__", ())),
+            )
+            capture_evidence["body_complete"] = True
+
+
+async def test_owned_orphan_route_capture_representative_never_started(tmp_path):
+    run_orphan_capture_child(tmp_path, "orphan_never_started")
```

