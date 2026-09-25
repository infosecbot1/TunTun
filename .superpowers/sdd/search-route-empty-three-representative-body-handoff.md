# Empty-three representative caller source handoff

Status: caller source FROZEN for ROOT qualification. Only the released caller Python path was edited. No imports, collection, tests, lint, format, Git, or native operations were run by this agent. This is source preservation evidence, not a runtime acceptance claim.

## Files and hashes

- Binding brief: `.superpowers/sdd/search-route-empty-three-representative-brief.md`, SHA-256 `55318bc8bc6493cb037df0a4f347b8602a8ebccb9e1e0ccbf4da389748839858`.
- Beforeimage: `.superpowers/sdd/route-empty-three-capture-before/test_search_owned_route_empty_released.py`, SHA-256 `a55ba67cd67149e5bca352132e7c36817818994312b78993da9321e15401961e`.
- Frozen caller: `tests/integration/search/test_search_owned_route_empty_released.py`, SHA-256 `708e6079b929bbf6e7b333cc195db458f19dcdb55fbdac705a5156b8a5eda3b5`.
- ROOT independently owns the new `tests/fixtures/search_route_empty_capture_probe.py`; this agent did not edit it.

## Exact change and interface

The original empty-route public function retains its original parameter decorator, three stage IDs, native fixture signature, and default unprepared behavior. It delegates without evidence to the extracted `_run_owned_empty_route_is_read_only_and_fully_released(..., stage, *, capture_evidence=None)`.

Seven guarded passive blocks publish the brief's exact nested `admitted`, `setup`, `cleanup`, `resource_return`, and final `body` evidence; two of the seven blocks record the pre-allocation route attempt and post-allocation tuple within the existing callback. Every value refers to actual native objects/results. The evidence-only allocations list is created before the original request. No extra await, SQL, acknowledgment, task, original allocation, or native state write was added. The final body checkpoint follows the original final snapshot assertion, with `body_complete=True` last.

A separate launcher alias leaves the accepted pair's launcher binding unchanged. Exactly two temporary tmp_path-only async parents were added:

- `test_owned_empty_route_capture_representative_never_started` → `empty_never_started`.
- `test_owned_empty_route_capture_representative_deciding` → `empty_deciding`.

There is no rolled-back child scenario or activation of the original three public IDs. Final-three migration remains HOLD.

## Preservation checks

Read-only textual reconstruction removed only the new alias import, public delegation/private header change, seven explicitly indentation-delimited passive blocks in the target region, and two temporary nodes. The reconstructed entire module is byte-identical to the saved beforeimage. Checks returned:

- Passive target evidence blocks: exactly 7.
- Original prefix and complete original empty body restored byte-for-byte: true.
- Entire tail starting at the accepted consumed-pair decorator, including its private helper and both orphan cases: byte-identical.
- Full reconstructed module equals beforeimage: true.

The complete unified diff below was read. No original assertion, SQL context, callback, inline lifecycle operation, existing fixture behavior, or accepted pair/orphan source was changed. There are no known source-interface uncertainties against the binding brief. Actual native evidence predicates and child behavior still require ROOT's qualification and independent review; no manager or cleanup success is asserted here.

## Complete diff

```diff
--- .superpowers/sdd/route-empty-three-capture-before/test_search_owned_route_empty_released.py	2026-09-24 13:05:40
+++ tests/integration/search/test_search_owned_route_empty_released.py	2026-09-24 13:07:34
@@ -12,6 +12,9 @@
 from tuntun_core.services.search.workflow import InMemoryCitationRegistryManager
 from tuntun_core.services.storage_time import utc_storage
 
+from tests.fixtures.search_route_empty_capture_probe import (
+    run_capture_child as run_empty_capture_child,
+)
 from tests.fixtures.search_route_persistence_capture_probe import run_capture_child
 from tests.fixtures.search_status_owned import _cursor, _owner, start_deciding
 from tests.integration.search.test_search_owned_route_capture_authority import (
@@ -38,7 +41,33 @@
 async def test_owned_empty_route_is_read_only_and_fully_released(
     database, route_clock, catalog, budget_evidence, monkeypatch, stage
 ):
+    await _run_owned_empty_route_is_read_only_and_fully_released(
+        database, route_clock, catalog, budget_evidence, monkeypatch, stage
+    )
+
+
+async def _run_owned_empty_route_is_read_only_and_fully_released(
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
         if stage == "deciding":
             await start_deciding(database, owner)
         else:
@@ -100,8 +129,20 @@
 
         def native_original():
             assert asyncio.current_task() is cleanup.owner
+            if capture_evidence is not None:
+                capture_attempt = slot.route_removal
             original = native_factory()
             originals.append(original)
+            if capture_evidence is not None:
+                capture_evidence["setup"]["allocations"].append(
+                    (
+                        capture_attempt,
+                        capture_attempt.token,
+                        capture_attempt.settlement,
+                        asyncio.current_task(),
+                        original,
+                    )
+                )
             return original
 
         async def observe_owned(*, handoff, record, cleanup, reason):
@@ -119,12 +160,48 @@
             assert originals[0].terminal_release_complete is True
             assert originals[0]._task_owner is None and originals[0]._sync is None
             returned.append(outcome.transaction_id)
+            if capture_evidence is not None:
+                capture_evidence["resource_return"] = dict(
+                    original=originals[0],
+                    outcome=outcome,
+                    completion=completion,
+                    cursor=slot.cursor,
+                    route_ack=slot.route_removal_ack,
+                    task=asyncio.current_task(),
+                )
 
         monkeypatch.setattr(handoff, "_uow_factory", native_original)
         monkeypatch.setattr(lifecycle, "close_owned_turn", observe_owned)
+        if capture_evidence is not None:
+            capture_evidence["setup"] = dict(
+                stage=stage,
+                owner=owner,
+                record=record,
+                slot=slot,
+                before=before,
+                before_cursor=before_cursor,
+                cursor=slot.cursor,
+                acknowledged=slot.acknowledged,
+                acknowledgment=slot.acknowledgment,
+                lease=record.lease,
+                producer=record.producer_quiescent,
+                native_factory=native_factory,
+                lifecycle=lifecycle,
+                citations=handoff.citations,
+                originals=originals,
+                returned=returned,
+                allocations=[],
+            )
         cleanup = handoff._request(record, "cancel")
         assert cleanup.owner is not None
         primary = asyncio.CancelledError("genuine empty route producer cancellation")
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
@@ -139,8 +216,36 @@
         assert slot.acknowledged_cause_generation == 0
         assert cleanup.acknowledged_cause_generation == 0
         assert await _snapshot(database) == before
+        if capture_evidence is not None:
+            capture_evidence["body"] = dict(
+                owner=owner,
+                record=record,
+                slot=slot,
+                stage=stage,
+                before=before,
+                cursor=slot.cursor,
+                phase=record.phase,
+                acknowledged=slot.acknowledged,
+                acknowledgment=slot.acknowledgment,
+                owner_result=cleanup.owner.result(),
+                settlement_result=cleanup.settlement.result(),
+                error=cleanup.owner.result().error,
+                primary_notes=tuple(getattr(primary, "__notes__", ())),
+                originals=originals,
+                returned=returned,
+                allocations=capture_evidence["setup"]["allocations"],
+            )
+            capture_evidence["body_complete"] = True
+
+
+async def test_owned_empty_route_capture_representative_never_started(tmp_path):
+    run_empty_capture_child(tmp_path, "empty_never_started")
 
 
+async def test_owned_empty_route_capture_representative_deciding(tmp_path):
+    run_empty_capture_child(tmp_path, "empty_deciding")
+
+
 @pytest.mark.parametrize("consumed", (False, True))
 async def test_owned_already_released_unsent_route_removes_only_owned_sources(tmp_path, consumed):
     run_capture_child(
```

