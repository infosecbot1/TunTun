# Stage B binding release — constructor singleton

ROOT releases the exact two Python paths below. StageA independent source0f225ccb and evidence2b38517e PASS; main fullyread evidencee6d7d4 and accepts extraction. Exactfactory1 terminal850149 PASS8.45s, raw212ca01a. All53manifest5b072419 guards pass; helperab8d2453/factory1d7bbe61 are frozen. Caller6e941046 matches beforeimage; constructor path remains absent at evidence review43f15a. No wider release is implied.

Exactly two future Python paths: tests/integration/search/test_search_owned_route_entry_faults.py and new tests/fixtures/search_route_entry_constructor_capture_probe.py. Existing shared lifetime/factory files will be frozen after Stage A. Source-only implementation, ROOT sole runtime; no Git writes/install/network/native/installed DB/robot/VPN/deletion. Use apply_patch. Preserve unrelated work.

Fresh constructor RED is .superpowers/sdd/search-route-entry-constructor-baseline-terminal.json SHA74552c4e62d8eb1bfcb5dc9cb5d97d2c68017024903d5adc6de8f89e10b4921b (1FAIL+1ERROR7.16s, native failed capture completion). Complete caller beforeimage is .superpowers/sdd/entry-constructor-before/test_search_owned_route_entry_faults.py SHA6e94104629537c6525d4527e4fde0553675e6a1d0fd98df25a9b9218a5c3021f. Body/default helpers preserved exactly except below. Plan fbc6fcaa independently accepted e268921c.

New probe uses mandatory shared APIs run_entry_capture_child(tmp_path, *, module_name, scenario, label) and async run_entry_capture_probe(root, *, run_body, require_domain, retained_roots); read frozen helper upon release. Fixed state keys: database, body_task, evidence, native_evidence, closes, observed, context, custody, engine, pool, factory, lease. Strict constructor checker returns None after assertions; no predicate return skips common checks. Save genuine constructor class in child before run; no setup hook or new observer. Parent wrapper standard-library-only with fixed constructor_failure and module name. Preserve40s/5s child bounds/main JSON/PID/PGID/survivingDB; exactlabel 'entry constructor'. Native imports child-local.

## Task 1: minimum caller extraction and exact dictionary interface

- [ ] Add only constructor launcher's alias:
  `from tests.fixtures.search_route_entry_constructor_capture_probe import run_capture_child as run_constructor_capture_child`.
- [ ] Original public function becomes async `(tmp_path)`, calling `run_constructor_capture_child(tmp_path, "constructor_failure")`. No extra parent/node.
- [ ] Extract entire original body into
  `async def _run_owned_route_constructor_failure_observes_native_no_transaction(database, route_clock, catalog, budget_evidence, monkeypatch, *, capture_evidence=None)`.
  Its existing _entry_case invocation only adds `capture_evidence=capture_evidence`; unchanged four-tuple/source graph is provided by the existing helper.
- [ ] Preserve all original statements, assertions, constructors[] list, fail_constructor callback, monkeypatch scope, request/waits and final snapshot exactly. No new observer or saved constructor symbol inside the body.
- [ ] Add only these **two** guarded blocks:

| Placement | Exact dictionary keys/values |
| --- | --- |
| Immediately after original `cleanup = _request_cleanup(case)`, inside original constructor patch and before first wait | `capture_evidence["cleanup"] = dict(case=case, cleanup=cleanup, cleanup_owner=cleanup.owner, cleanup_settlement=cleanup.settlement, primary=primary, body_primary=case.body_primary, constructors=constructors)`. The empty-at-that-time actual list is retained by reference and populated only by original callback. |
| After original final `assert await _snapshot(database) == before`, outside restored constructor patch | `capture_evidence["body"] = dict(case=case, before=before, primary=primary, constructors=constructors, original=original, outcome=original.transaction_outcome, attempt=attempt, cursor=case.slot.cursor, phase=case.owner.record.phase, owner_result=cleanup.owner.result(), settlement_result=cleanup.settlement.result(), primary_notes=tuple(getattr(case.body_primary, "__notes__", ())), constructor=async_uow_module.UnitOfWork)`; top-level `body_complete=True` LAST. |

Use `if capture_evidence is not None` for each block. No extra await/SQL/task/native allocation or acknowledgment. There is no manufactured after snapshot; the original equality is preserved.

Reuse these existing evidence maps without changing their producer:

- route_fixture: exact owner, route, adapter, signals, adapter_originals, owner_originals at genuine _real_route yield.
- entry: actual case/owner/record/slot/route/adapter/signals/body_task/cursor/ordinary acknowledgment/lease/producer and owner_items/adapter_items identity tuples taken before constructor body.
- harness: same case/task/cleanup/local originals, harness_complete after every original harness-finally assertion.

Default None skips both new blocks and flows to the existing helper's None guard. Textual reconstruction must restore the original body/header/call and remove only alias/public wrapper/two blocks, yielding the full beforeimage byte-for-byte. In particular, do not modify already-accepted entry/harness maps to suit the new child.

## Task 2: constructor-specific fixed native predicates

**Exact original C and fault:** C is same body.primary, exact _EntryFault args `("private constructor failure",)`, same route_errors[0] and actual native _Result.error. case.factory_fault is None. P is exact case.body_primary CancelledError args `("original body cancellation",)`; original helper catches that P and adds exactly `additional search cleanup failure: _EntryFault`. C/P distinct; no replacement exception or overridden C.add_note invocation.

The original callback already proves its sole call occurs on cleanup.owner while factory lock is locked, active owner is that task, noted original is case.originals[0], original owns lock/owner and _sync is None, engine is database.engine. Require `evidence["cleanup"]["constructors"]` and `evidence["body"]["constructors"]` are the same original list, contents identity [cleanup.owner]. Do not add a second constructor/factory observer. Child saves `async_uow_module.UnitOfWork` before invoking body and at selected close requires body.constructor and current binding are that same saved genuine class; original scope restoration precedes final snapshot/body_complete.

**One genuine wrapper / no SQL transaction:** local originals singleton, exact AsyncUnitOfWork type, same object as body.original. Native __aenter__ fails at constructor assignment before sync object/BEGIN exists; after actual native release transaction_outcome remains **None**, not not_started/rolled_back/unknown and not a fabricated outcome. _sync/_task_owner None, terminal_release_complete true, _owns_lock/_owner_claimed false, factory unlocked/_active_owner None; native terminal close is genuine. No new physical UUID can be asserted for this original.

**Real status entry failure, not abandonment:** preparations singleton, attempt.owner is actual cleanup.owner, entry_settled true, bound/claimed/capture_started/capture_stored/sealed false. transaction_id None, original/candidate/capture/ownership/source_fence/expected_sources None after genuine ack. Attempt cursor is same real reserved cursor. Actual route attempt settlement DONE/noncancelled/None; slot.route_removal None and route_removal_ack (same token, no_transaction). It is distinct from cleanup settlement. Factory abandonment's entry_settled-false contract is not accepted.

**Cleanup/state:** route/factory tasks exactly [cleanup.owner]; route_finished set; producer handoff once; pending_probes[] and probe_unknown false. Cleanup is started, no setup/fallback, exact task done/noncancelled/exception None; same native _Result from owner and DONE/noncancelled settlement, error C. Scopes {False: cancel}, applied empty, causes cancel, generation1/ack0. Record CLEANUP_FAILED/closing, lease/plan/cleanup/producer_quiescent None, retained producer DONE/None; slot body_task/attempt/route_removal/finish_permit absent, finish_attempted true, not retired. Real cursor object and ordinary acknowledgment preserved; original _cursor tuple revision3/reserved with original source IDs, false validation/cleanup. Signals/network lists empty and original full snapshot unchanged; no route/source/accounting mutation is invented.

Source basis: async_unit_of_work :330–371 invokes real _finish_exit :305–328 after constructor throws; native _release_terminal_ownership :278–303 releases owner/lock/task and leaves _last_outcome None. Lifecycle :635–685 notes original, marks native failed entry and calls genuine same-owner aclose. Status :2119–2151 sets entry_settled without inventing UUID; :2431–2434 reads genuine no-transaction result and :2469–2483 clears/settles exact attempt. Handoff :576–621,674–839 preserves C and performs failed-scope finish. Detailed newly added predicates require actual qualification, not assumed passing.

## Task 3: inventory identities and genuine failed-close containment

**Inventory change is exact:** owner originals must equal the saved entry.owner_items prefix followed by **one** actual body.original; prefix order/identity/multiplicity unchanged, new object absent from prefix and appended once by the existing owner factory. route_fixture.owner_originals is actual owner.originals and capture.originals, not a copy. Local singleton overlaps that final owner element; never count it as a separate disjoint custodian or append/deduplicate it in observation.

Adapter originals stay identity/multiplicity-equal to entry.adapter_items. Capture setup originals remain separate/disjoint and unchanged through close/refusal; retain actual list and close-entry identity tuple. Retain actual outcomes of prior owner/adapter/setup objects separately; the new wrapper's None outcome is its own strict predicate, not a generic relaxation of original verification. All actual originals physically released; factory unquarantined/unlocked. Lexical snapshot UoWs are not added to invented custody inventories.

Four boundaries remain distinct: final original body completion after constructor restoration and final snapshot; existing harness complete; unchanged _real_route native aclose unwind; genuine captured close. Reaching the actual selected close binding after both markers plus released inventory establishes the unwind path; do not publish a synthetic “unwound” flag or perform another recovery.

Use genuine _database_at/process lease/factory/epoch and clock/catalog/evidence in actual child task. Keep roots/evidence/task/error lists held until child exit. Install immutable native-task observation initially with empty native_evidence; when exact selected capture is observed, set native_evidence["fixture"] to that same object. Patch only actual capture_support.close_search_subject_capture binding, select exact database/record/subject/owner-original graph and primary None; require complete body+harness and fixed constructor contract first. Earlier/incomplete/nonselected paths delegate saved close unchanged without C insertion and cannot pass.

Only after complete validation require DB error/task lists empty, append actual cleanup.owner and C each once, then await saved close once in same task/arguments. This C-first registration is **new passive custody**, not an uninstrumented baseline claim.

M is separately actual SafetyBlockedError args `("turn_safety_blocked:provider_operations_unproven",)`, cause exact RuntimeError args `("operation_coverage_unproven",)`, distinct from P/C. Retain actual capture.finish_task, manager finish operation and coordinator outer barrier before native registry removal; identical M on each terminal/noncancelled task. Exactly one finish/barrier, native outer_barrier/reachy_safety/reachy_attempt/tracked_task_join graph and qualified background results; no reconciliation/fallback/timeouts/second cleanup accepted. Reuse _check_background(..., reconciled=False).

Require capture body_released true/session_finished false, cleanup_errors [M], DB errors identity-ordered [C,M], tasks [cleanup.owner,capture.finish_task]; global roots/custody and same admission/TurnBinding/sealed drain held, coordinator SAFETY_BLOCKED and tracker CLEANUP_REQUEST_FAILED sticky. Process binding/lease is distinct from TurnBinding.

Exit real database context outside M's catch; actual finalizer must raise identical first C before shutdown/disposal/scratch deletion/process-lease release. Recheck _database_roots and all state/inventory/task/error identities after refusal, including new object's None outcome/native release and restored constructor binding. No second close/reset/reopen or success fabrication. Standard-library parent accepts only exact literal `constructor_failure`, matching child PID/scenario/group and normal zero exit/reap. Timeout fails and targets only that exact child. Normal child termination is containment, not cleanup success.


## Report and ROOT tests

Report .superpowers/sdd/search-route-entry-constructor-implementation-report.md, with exact changed blocks, original-body preservation, all strict constructor predicates and source self-review. Tests pending ROOT, not green. ROOT will reconstruct full beforeimage and inspect every assertion, Ruff/diff, independent sourcegate before runtime, then constructor1 and full63 controls (64 distinct). Do not add a duplicate test or run remaining9heldowned cases. Known final close failure remains genuine; this repair contains test lifetime, not productioncleanup/home readiness.
