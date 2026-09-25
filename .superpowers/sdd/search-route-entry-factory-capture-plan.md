# Entry factory-failure capture implementation plan

> For agentic workers: use superpowers:executing-plans only after explicit ROOT release. This document is a proposal, not permission to edit Python or execute tests.

**Goal:** Preserve the singleton factory-failure test's complete original assertions while containing its authentic failed capture/session close through exact child exit.

**Architecture:** Directly migrate the single original public ID to a narrowly named child probe. Add optional passive evidence only to the local entry harness and extracted body; forward to the already-optional real-route helper without changing any external helper.

**Tech stack:** Existing pytest async/native SQLCipher fixtures, genuine search/session lifetime objects, standard-library child launcher.

## Authority, measured baseline, and two-path scope

Orphan pair/current 62 controls accepted by ROOT at `999e64d2`, read `be3d50`. Entry inventory `search-route-entry-next-inventory.md` SHA `f0c39b4b7c5716b1a734ab78683d33d6759589d8054759ef85bf0aeabffe120c` remains source background, not a release for the other ten owned cases.

Fresh ROOT exact baseline `edca58` / session `18940`, terminal `b68ae9`: **1 FAIL + 1 teardown ERROR in 3.19s**. Raw `search-route-entry-factory-baseline-terminal.json` SHA-256 `a596bea7c2f0969a79b7c25f4d94d476ef32568ee7ea41536163f6c389d65192` was inspected; ROOT read full trace `24b8cd`. Both traces take normal contextlib :217/await-anext through public body, _entry_case, _real_route and _owner before genuine capture.finish_task.result and manager SafetyBlockedError(provider_operations_unproven), caused by RuntimeError(operation_coverage_unproven). Original body/harness completion is measured. Detailed proposed state/task multiplicities and new C-first database custody below still require qualification.

Only future Python paths:

1. Modify `tests/integration/search/test_search_owned_route_entry_faults.py` (caller worker).
2. Create `tests/fixtures/search_route_entry_factory_capture_probe.py` (ROOT/probe worker).

Exact public selector: `tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_factory_failure_abandons_only_unnoted_attempt`. Current entry SHA `d13913bf2e0cc9681e052ea44556db09b7647c37454f209b04491ca57ee7be28`; new probe absent at this read. ROOT must save/recheck beforeimage and all frozen guards at release. No constructor, recovered-entry, UNKNOWN or SQL-stage activation; seven accepted unowned controls remain ordinary defaults. No whole entry-module GREEN claim.

No production/external helper/accepted probe edits, imports/runtime/collection/lint/format by agents, Git/install/network/native/installed DB/robot/VPN/deletion, fault resets, invented authority or cleanup-success claim. ROOT owns all execution and disk guard. Follow-on code waits for main full read, independent plan review and explicit source release.

## Alternatives and stage choice

Extending orphan/empty/persistence probes would mix exact SourceUnavailable or pending-recovery errors, route-original outcomes and cursor contracts with an unnoted preparation/no lifecycle UoW. Reject generic expected-error/phase switches. Extracting a common domain runner adds accepted source paths and regression risk; not justified for this singleton.

Choose a dedicated factory-specific checker/close observer with immutable child-local imports of direct probe `_observe_native_tasks`, `_check_background`, `_same_items`, `_terminal` and capture-fault probe `_database_roots`. Do not clone a full existing probe or call its domain _probe/retry-close. Launcher remains standard-library-only, fixed literal `factory_failure`, bounded exact-child timeout/reap and PID/scenario/process-group/zero-normal-exit verification.

Direct public-ID migration is preferable here: fresh original RED already proves body completion, and a temporary parent would run the identical singleton/private body without a second distinct branch. Source review precedes targeted runtime, then evidence review gates acceptance. This does not authorize the other owned cases.

## Task 1: optional local harness and exact evidence contract

- [ ] Change only local harness signature to:
  `async def _entry_case(database, route_clock, catalog, budget_evidence, monkeypatch, *, capture_evidence=None)`.
- [ ] Forward the same optional object to existing `_real_route(database, route_clock, catalog, budget_evidence, capture_evidence=capture_evidence)`. Keep its exact four-item `(owner, route, adapter, signals)` destructure and existing yield case. No external helper edit or wrapper/factory substitution.
- [ ] Preserve all current lifecycle/case setup, existing factory/route observers, patch context and original finally statements/comments. Add only the guarded entry and harness checkpoints described below.
- [ ] Extract complete singleton body to `async def _run_owned_route_factory_failure_abandons_only_unnoted_attempt(database, route_clock, catalog, budget_evidence, monkeypatch, *, capture_evidence=None)`, passing evidence to _entry_case. Preserve every original body statement/assertion and final snapshot comparison.
- [ ] Replace original public test with async `(tmp_path)` parent calling new `run_capture_child(tmp_path, "factory_failure")`. Add only new launcher import; no temporary parent.

Exact evidence keys, with every local addition guarded by `capture_evidence is not None`:

| Location | Exact fields |
| --- | --- |
| Existing _real_route passive yield | Existing `route_fixture` untouched: owner, route, adapter, signals, actual adapter_originals and owner_originals lists. |
| In _entry_case after its two original patch installations, immediately before try/yield | `entry=dict(case=case, owner=owner, record=owner.record, slot=slot, route=route, adapter=adapter, signals=signals, body_task=asyncio.current_task(), cursor=slot.cursor, acknowledged=slot.acknowledged, acknowledgment=slot.acknowledgment, lease=owner.record.lease, producer=owner.record.producer_quiescent, owner_items=tuple(owner.originals), adapter_items=tuple(capture_evidence["route_fixture"]["adapter_originals"]))`. The tuple fields are passive identity/multiplicity snapshots, not substitute native custody. |
| In extracted body immediately after unchanged _request_cleanup(case), before original wait | `cleanup=dict(case=case, cleanup=case.cleanup, cleanup_owner=case.cleanup.owner, cleanup_settlement=case.cleanup.settlement, primary=primary, body_primary=case.body_primary)`. Do not replace original ignored return with another request. |
| In extracted body after unchanged final `assert await _snapshot(database) == before` | `body=dict(case=case, before=before, primary=primary, attempt=attempt, cursor=case.slot.cursor, phase=case.owner.record.phase, owner_result=case.cleanup.owner.result(), settlement_result=case.cleanup.settlement.result(), primary_notes=tuple(getattr(case.body_primary, "__notes__", ())))`; top-level `body_complete=True` LAST. |
| In existing _entry_case finally after its last original `assert all(original.terminal_release_complete ...)` | `harness=dict(case=case, task=asyncio.current_task(), cleanup=case.cleanup, originals=case.originals)`; top-level `harness_complete=True` LAST. |

The final harness marker alone is not successful body proof: finally can run on an earlier failure. Child requires both complete markers and exact references. No extra await/SQL/native object/task/acknowledgment or duplicate observer. Existing case retains all original task/preparation/error/network lists and exact factory; no new list custodian.

**Default None preservation:** _entry_case's old callers pass no evidence. External _real_route already gates all observation on None; explicit keyword None is semantically its former omitted default. New guards do no work; original case setup/patch/yield/finally and all other public bodies remain intact. The extracted private body with None is the original body apart from this equivalent keyword. Textual reconstruction must prove that claim for the full module. The seven accepted controls mostly use _real_route directly; they are not sufficient runtime proof for untouched owned defaults, so source reconstruction is an explicit gate, not inferred from those passes.

## Task 2: fixed factory/body/native contract

Factory failure is **no lifecycle original**, not a synthetic None-outcome original. Existing observe_factory records the real preparation/current task, then raises the actual case.factory_fault before case.original_factory is called.

- C is the same exact `_EntryFault("private factory failure")` created by the body, case.factory_fault, route_errors[0] and actual native cleanup _Result.error. Its overridden add_note must not be invoked or bypassed through a replacement error.
- Body P is exact case.body_primary, CancelledError args `("original body cancellation",)`, already caught by unchanged _quiesce_producer_once. Its single note is `additional search cleanup failure: _EntryFault`; C and P remain distinct.
- Exactly one actual cleanup.owner (not body task), terminal/noncancelled/exception None; same real _Result from owner and DONE/noncancelled cleanup settlement, error C. No setup error/fallback or second owner. Producer handoff happened once; route_finished set; route_tasks and factory_tasks identity lists each [cleanup.owner].
- case.originals remains [] and preparations singleton. Its actual attempt owner is cleanup.owner; cursor is the retained real reserved cursor. original/candidate/capture/ownership/source_fence/expected_sources/transaction_id remain None; entry_settled/bound/capture_started/capture_stored/sealed/claimed all false. Actual abandonment gives slot.route_removal None and exact (attempt.token, no_transaction), attempt settlement DONE/noncancelled/None distinct from cleanup settlement. There was no entry/recovery/native lifecycle transaction to manufacture.
- Cleanup causes cancel, generation 1/acknowledged 0, scopes {False: cancel}, applied_scopes empty, started true. Final record CLEANUP_FAILED/closing; lease/cleanup/plan/producer_quiescent cleared, retained producer DONE/None. Slot body_task/attempt/route_removal/finish_permit absent, finish_attempted true, unretired; sticky CLEANUP_REQUEST_FAILED.
- Preserve exact cursor object/ordinary acknowledgment and original _cursor tuple: revision3/reserved, false validation/cleanup, original reservation/route sources. case.route and actual canonical/accounting state remain unchanged; the full original snapshot assertion and signals[]/network_calls[] must return. No receipt/route removal/release or status completion is invented.

Source witnesses: lifecycle `route_authorization.py:609–628` invokes genuine _status_abandon_route_preparation on real factory failure; status attempt defaults :398–420, construction :2025–2076 and abandonment :2486–2507 establish the fixed never-noted attempt; handoff finish :576–606 and cleanup :674–839 establish failed scope/result/state. Additional predicates are source-derived until the child qualifies them.

## Task 3: four boundaries and genuine ordered custody

1. **Body complete:** after every original body assertion including final snapshot context exit; cleanup/result evidence exists.
2. **Harness complete:** original _entry_case finally ran after body, no second failed call, owner done and local originals check passed. Its patch context then exits unchanged.
3. **Real-route unwind:** unchanged _real_route finally calls actual aclose for its actual adapter/owner originals. Do not replace these calls or add a synthetic “unwound” flag. Reaching the selected actual capture-close binding after both markers, with genuine released inventories, proves this call-chain boundary; no observer can declare it before execution.
4. **Actual capture close:** child patches only `search_subject_capture.close_search_subject_capture` binding, saves it first, correlates exact database/record/owner-originals/subject/capture, requires primary None and complete body/harness, then delegates saved close exactly once in the same task with identical arguments. Earlier/nonselected/incomplete paths delegate unchanged with no C insertion and cannot pass qualification.

Child owns actual _database_at/process lease/factory/epoch and genuine existing clock/catalog/evidence. Install native-task observation before body with empty native_evidence, then set native_evidence["fixture"] to the **same** selected CapturedSearchSubject before manager creation. Retain actual roots/evidence/errors/tasks globally through child exit; no facade/context copier.

Inventories: local originals [] is only the failed lifecycle allocation inventory. Real _real_route already reserved/persisted a route. Require owner and adapter lists to remain identity/multiplicity-equal to their entry snapshots, and actual capture.originals is route_fixture.owner_originals. Capture setup originals are separate and disjoint; keep each native original/outcome/release and exact list. Do not assert every inventory empty, append objects twice, deduplicate, or adopt lexical snapshot transactions. At close all actual originals must already be released, factory unlocked/unquarantined. This also preserves the no-call-to-original-factory consequence without a new wrapper.

Only after validating full body/harness, require DB error/task lists empty; append actual cleanup.owner once and actual C once immediately before saved close. This is new explicit passive C-first custody, not an existing baseline claim. Expected actual M is exact SafetyBlockedError args `("turn_safety_blocked:provider_operations_unproven",)`, caused by exact RuntimeError args `("operation_coverage_unproven",)`; P/C/M distinct. Actual capture.finish_task, manager finish operation and coordinator outer barrier propagate that same M; retain tasks before registry removal. Exactly one finish/barrier and genuine reachy_safety/reachy_attempt/tracked_task_join tasks, normal qualified results, no reconciliation, fallback, timeout or extra cleanup. Reuse immutable checks with reconciled=False.

After M: capture body_released true/session_finished false, capture errors [M], DB errors [C,M], DB tasks [cleanup.owner,capture.finish_task] by identity/order. Capture/global DB roots, same admission/TurnBinding/sealed drain, SAFETY_BLOCKED coordinator and tracker fault remain held/sticky. Process lease/binding is distinct from TurnBinding. No release/reset/reopen to make the fixture clean.

Actual DB finalization must run outside the M catch and raise the **same first C**, before shutdown/disposal/scratch deletion/lease release. Recheck _database_roots, inventories, task/error identities and fixed body state after refusal; no second close. Normal exact child exit is containment, not successful production cleanup. Unexpected errors or outcomes fail qualification; no broad alternate accepted-error branch.

## Task 4: finite review and qualification gates

- [ ] ROOT full plan read + independent plan review + explicit two-path source release; save entry beforeimage and verify new probe absence/accepted guards.
- [ ] Freeze two sources; ROOT no-cache lint/format, full diff and exact reconstruction: only optional local harness forwarding/checkpoints, private extraction/body checkpoints, new import and single public wrapper may differ. All other entry bodies/helpers and external helpers byte-identical. Independent source review before runtime.
- [ ] ROOT targeted new original singleton first: `pytest -q tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_factory_failure_abandons_only_unnoted_attempt`. Require actual body/harness/unwind/native M and C-first DB refusal; one pass is a test-contract qualification, not resource-cleanup success.
- [ ] ROOT runs the full already accepted **62 distinct controls**, without the new singleton: full empty/released module7, persistence7, closing-capture5, seven default entry controls, policy21, direct answer-path/components15. Seven entry controls are indexed unowned callers [direct_helper,turn_lifecycle,subject_purpose], mixed selected-set rejection, incomplete-proof [missing_index,incomplete_coverage], privacy-revoke rollback. Preserve exact current selectors/collection counts, not full entry-module execution including unrepaired ten.
- [ ] Save raw results/guards and independent final source/evidence review. New singleton plus accepted controls = **63 distinct**. Maintain runtime disk guard. Any failed fixed predicate requires source-grounded correction/review, not broadening acceptance.

No constructor/recovered/UNKNOWN/SQL activation follows automatically. No production lifetime success, Phase1/GateB/D/home acceptance is claimed.

## Immutable helper guard witnesses

- `test_search_route_persistence.py`: `2f4bcd39bdc67f11e9472a1e483cc25a4d62c088bf74e5bbd6b28ae7cbcbb46e`.
- `search_status_owned.py`: `74b69ddbc6b3b80ee4f47f31934aed37d1852e9ef56283c91d671eee640d17d0`.
- `search_subject_capture.py`: `ec8a488ebf0e058d3433c3bee4d7d2595cadd67b68063a42c203f3173fa33759`.
- `search_answer_direct_capture_probe.py`: `2aaa86d5e3a08863e4c74950093eab89c511d9708c4b94af6935186a01e65934`.
- `search_capture_fault_probe.py`: `e99f421ba75bdb73aaec94173b6d684bb3ff6d1858df6af560a0cb0251b5e708`.

All are read/reuse dependencies only, never edit targets for this slice.

