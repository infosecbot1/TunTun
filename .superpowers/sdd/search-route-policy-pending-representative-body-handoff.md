# Pending-original representative body handoff

Source implementation DONE and frozen. No runtime qualification claimed. Binding release: `search-route-policy-pending-representative-brief.md`; representative activation is limited to `unknown` and `committed_incomplete`.

## Frozen owned source

`tests/integration/search/test_search_status_route_policy.py`, 889 lines.

- Beforeimage `.superpowers/sdd/route-policy-pending-before/test_search_status_route_policy.py` matched current pre-edit SHA-256 `98caef299155edb12fd61bf95f9ed7b7ccf45ca2e6aef6d35bd0f8e2159d86a7`.
- Frozen implementation SHA-256 `317687076f9a5c04d513e2d878e3c9684eb2f9bd254f3f66f5612ded0e4273db`.
- ROOT owns the parallel probe; no edits were made to it or any other Python path.

## Interface and scope

`_POLICY_PENDING_CAPTURE_SCENARIOS` has exactly two entries: unknown → route_unknown; committed_incomplete → route_committed_incomplete. Both the synchronous conditional fixture and public dispatcher consult this same mapping. The fixture resolves no native input for these two child IDs. For the other five IDs it requests the existing database, route_clock, catalog, budget_evidence and monkeypatch fixtures in original order during fixture setup, returning their exact objects.

The original seven-ID public node and parameter declaration remain. Its native branch awaits `_run_policy_nonaffirmative_rollback_never_releases_on_escaped_error(database, route_clock, catalog, budget_evidence, monkeypatch, stage, *, capture_evidence=None)` with the default None. The child branch calls the existing launcher with the exact mapped scenario. No activation of unknown_incomplete or rollback_incomplete.

The private helper contains the entire original body and three optional passive checkpoints: case immediately at yield; the agreed pre_reclose dictionary immediately before the original aclose; all agreed final fields after the last original assertion, with body_complete assigned last. Primary notes are tuple snapshots of existing notes, not formatted or mutated. No new acknowledgment, read, transaction, cleanup, body release or task is introduced.

## Read-only preservation checks

Compared the complete unified diff and used read-only text comparison (no Python imports/execution) to verify:

- The seven-value parameter decorator is byte-identical.
- Original body from docstring to final assertion is byte-identical after subtracting exactly three optional evidence blocks.
- Every unrelated source byte before/after the modified target region is identical, including the complete closed-owner parent/private helper and all other policy functions.
- Exactly the authorized mapping/fixture, public dispatch, private-helper signature and passive evidence were added.

No runtime/import/collection/lint/format/Git/network or cleanup was performed. The fresh four-case baseline is ROOT's a3aa39 evidence, not an agent test. The setup-time dynamic-fixture topology and exact representative child outcomes remain ROOT qualification gates; no passing claims follow from source checks. No interface uncertainty identified beyond that explicitly planned runtime gate. Source stays frozen pending explicit release.

## Full source diff

```diff
--- .superpowers/sdd/route-policy-pending-before/test_search_status_route_policy.py	2026-09-24 12:24:51
+++ tests/integration/search/test_search_status_route_policy.py	2026-09-24 12:25:50
@@ -463,6 +463,22 @@
         await _accounting(database, case, "released")
 
 
+_POLICY_PENDING_CAPTURE_SCENARIOS = {
+    "unknown": "route_unknown",
+    "committed_incomplete": "route_committed_incomplete",
+}
+
+
+@pytest.fixture
+def _policy_nonaffirmative_inputs(request, stage):
+    if stage in _POLICY_PENDING_CAPTURE_SCENARIOS:
+        return None
+    return tuple(
+        request.getfixturevalue(name)
+        for name in ("database", "route_clock", "catalog", "budget_evidence", "monkeypatch")
+    )
+
+
 @pytest.mark.parametrize(
     "stage",
     (
@@ -476,15 +492,32 @@
     ),
 )
 async def test_policy_nonaffirmative_rollback_never_releases_on_escaped_error(
+    tmp_path,
+    stage,
+    _policy_nonaffirmative_inputs,
+):
+    if stage in _POLICY_PENDING_CAPTURE_SCENARIOS:
+        run_capture_child(tmp_path, _POLICY_PENDING_CAPTURE_SCENARIOS[stage])
+    else:
+        await _run_policy_nonaffirmative_rollback_never_releases_on_escaped_error(
+            *_policy_nonaffirmative_inputs, stage
+        )
+
+
+async def _run_policy_nonaffirmative_rollback_never_releases_on_escaped_error(
     database,
     route_clock,
     catalog,
     budget_evidence,
     monkeypatch,
     stage,
+    *,
+    capture_evidence=None,
 ):
     """native facts govern finance; unknown writes may really be committed."""
     async with _case(database, route_clock, catalog, budget_evidence, monkeypatch) as case:
+        if capture_evidence is not None:
+            capture_evidence["case"] = case
         primary = _PrimaryFailure("route native failure")
         case.route_fault = lambda: _route_fault(monkeypatch, case, stage, primary)
         with pytest.raises(_PrimaryFailure) as caught:
@@ -514,6 +547,23 @@
                 case.owner.handoff._status_route_attempt(case.owner.record)
             assert _cursor(case.owner) == case.after_reservation
         # Driver hooks restored by persist wrapper; close SAME object/task BEFORE any reader.
+        if capture_evidence is not None:
+            slot = case.owner.record.status
+            attempt = slot.attempt
+            capture_evidence["pre_reclose"] = dict(
+                primary=primary,
+                original=original,
+                attempt=attempt,
+                permit=permit,
+                candidate=attempt.candidate,
+                settlement=attempt.settlement,
+                acknowledged=slot.acknowledged,
+                acknowledgment=slot.acknowledgment,
+                cursor=slot.cursor,
+                outcome=original.transaction_outcome,
+                writer_locked=database.factory._transaction_lock.locked(),
+                primary_notes=tuple(getattr(primary, "__notes__", ())),
+            )
         await original.aclose()
         assert original.transaction_outcome.exit_complete
         assert not database.factory._transaction_lock.locked()
@@ -530,6 +580,32 @@
                     handoff=case.owner.handoff, record=case.owner.record
                 )
         assert case.releases == []
+        if capture_evidence is not None:
+            owner = case.owner
+            record = owner.record
+            slot = record.status
+            attempt = slot.attempt
+            capture_evidence.update(
+                primary=primary,
+                owner=owner,
+                record=record,
+                slot=slot,
+                route=route,
+                permit=permit,
+                original=original,
+                adapter_originals=case.originals,
+                owner_originals=owner.originals,
+                attempt=attempt,
+                candidate=attempt.candidate,
+                settlement=attempt.settlement,
+                outcome=original.transaction_outcome,
+                body_cursor=slot.cursor,
+                body_phase=record.phase,
+                acknowledged=slot.acknowledged,
+                acknowledgment=slot.acknowledgment,
+                primary_notes=tuple(getattr(primary, "__notes__", ())),
+            )
+            capture_evidence["body_complete"] = True
 
 
 async def test_policy_closed_owner_blocks_release_despite_real_complete_rollback(
```

