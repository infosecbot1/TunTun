# Empty-route three: bounded capture plan

Proposal only. Implementation waits for current already-released pair acceptance, independent plan review and explicit ROOT release. No Python source or accepted probe is edited by this plan. Orphan tests are out of scope.

Basis: `search-route-empty-three-lifetime-contract.md`, SHA-256 `d5fcb4085bae9a0a46de2125196682cddf0e6093e6102075c5fcc93c84af2b19`, ROOT read `2d7ce7`. ROOT's genuine baseline `9eac58` / session `39581` proves all original bodies returned normally before actual manager SafetyBlockedError(provider_operations_unproven), caused by RuntimeError(operation_coverage_unproven). Raw SHA-256 `fb93b0c74b35514027d638e4ef33e4d0d8ddf82435c759658248bda67b482a65`. Detailed C/result/state/future/custody predicates below are source-derived qualification requirements, not additional measured baseline facts.

## Exact future paths and guarded scope

1. Existing `tests/integration/search/test_search_owned_route_empty_released.py`. Inspected current hash `3f8124b73116d0979d6f12632f0bcc692654b19730c159579c430741fb546a8c` includes the independently owned already-released representative. ROOT must first complete that slice and save the then-accepted beforeimage/hash; preserve its final changes, never restore this older snapshot.
2. NEW `tests/fixtures/search_route_empty_capture_probe.py`; verify absent before release.

Only three original IDs: `test_owned_empty_route_is_read_only_and_fully_released[never_started]`, `[rolled_back_start]`, `[deciding]`. All other caller bodies/wrappers, helpers, production and existing probes remain unchanged. Keep both orphan IDs entirely native and unchanged. Do not change the persistence probe's committed-original/nonempty-cursor contract.

Reusable immutable utilities: direct probe `2aaa86d5e3a08863e4c74950093eab89c511d9708c4b94af6935186a01e65934`; capture-root probe `e99f421ba75bdb73aaec94173b6d684bb3ff6d1858df6af560a0cb0251b5e708`; accepted subject capture `ec8a488ebf0e058d3433c3bee4d7d2595cadd67b68063a42c203f3173fa33759`. Recheck all existing guarded paths before/after each stage.

## Reuse decision

Use the four narrow direct-probe functions `_observe_native_tasks`, `_check_background`, `_same_items`, `_terminal`, and capture-root probe `_database_roots`, unchanged and imported only inside the child. They supply exact native task retention, background result checks, identity comparison and real DB-root refusal checks without requiring a route. Parent launcher remains standard-library-only.

Write an **empty-specific** small observer/checker in the new probe; do not copy the persistence `_probe`, invent its route_fixture/adapter inventory, or add `cursor is None OR ...` / `rolled_back OR committed` alternatives to its predicates. Common native tasks/DB checks are reused; new code is limited to authentic empty-body evidence, start/route/cleanup futures, exact capture graph and pre-close C retention, followed by the fixed M/finalizer contract. A shared generic callback runner/extraction would touch accepted sources and is not justified for three related stages. If unavoidable duplication beyond these narrow utilities emerges during implementation, stop for separately scoped extraction review and regression gates; no extraction is preauthorized.

All three stages use one empty-specific contract with an explicit finite stage table. No generic accepted-error parameter, boolean suppression mode or fallback success branch.

## Body interface and exact passive checkpoints

Factor the entire existing inline test into:

`async def _run_owned_empty_route_is_read_only_and_fully_released(database, route_clock, catalog, budget_evidence, monkeypatch, stage, *, capture_evidence=None)`.

Keep every original setup branch, native callback, statement/assertion, SQL context, request/failed call and inline lifecycle object. Do not introduce `_real_route` or `_close_through_actual_cleanup`. Default None executes all original behavior without evidence work. Proposed dictionary interface:

1. **Admitted:** immediately after genuine `_owner` yields, before the first setup await, set `admitted` to exact owner/record/slot, `initial_attempt`, `initial_start=slot.start`, `initial_settlement=slot.attempt.settlement`, body task, and owner_originals. This passively retains the actual unbound start attempt before it can be removed; no permit/attempt/future is constructed.
2. **Before request:** after original `before`, `before_cursor`, handoff/record/slot and inline lifecycle setup exist, but before `_request`, publish `setup`: stage, owner/record/slot, existing before snapshot and before_cursor tuple, exact cursor object, ordinary acknowledged/acknowledgment, lease, producer signal, native_factory, lifecycle, citations, original `originals` and `returned` lists. Add one empty evidence-only `allocations` list. No new original inventory or context is created.
3. **Actual allocation:** within the already-existing `native_original`, read the genuine `slot.route_removal` before delegating to native_factory. Preserve the original factory call and original `originals.append`. After it returns, append one passive tuple `(actual attempt, actual token, actual settlement, actual task, actual original)` to `allocations`. No duplicate append to owner originals and no additional factory wrapper. This captures the existing route attempt before genuine acknowledgment removes its slot reference.
4. **Cleanup before wait:** after the original `_request` and exact P construction, publish `cleanup`: actual cleanup, cleanup_owner, cleanup_settlement and primary. Do not create/wait another task, signal quiescence or cancel the body task.
5. **Resource-return observation:** after all existing `observe_owned` assertions and original `returned.append`, optionally publish `resource_return`: exact original/outcome, existing `_cleanup_completion_state` value already observed by the original callback, actual cursor, actual route_removal_ack, actual task. It is a resource-return checkpoint, never body completion; the outer scope is not applied yet.
6. **Final body:** keep the original final `assert await _snapshot(database) == before` exactly—no extra SQL or rewritten comparison is necessary. After it returns and its native transaction exits, publish `body`: owner/record/slot/stage, existing before snapshot, cursor/phase/ordinary acknowledgment, actual cleanup owner result and settlement result, exact C, P note tuple, the actual original lists/returned IDs and allocation witness. Set top-level `body_complete=True` last. The unchanged final equality assertion is proof of the after snapshot; no fabricated `after` value is put in evidence.

None of these checkpoints resets/mutates native authority. Extra fields must be actual references or immutable snapshots, not copies used as synthetic fixture roots. Preserve optional evidence dictionary names consistently between body/probe in the eventual task brief.

## Strict stage table and future distinctions

| Stage | Final cursor / ordinary acknowledgment | Exact initially retained start attempt |
| --- | --- | --- |
| never_started | cursor None; acknowledged None, acknowledgment unclaimed | Same initial unbound attempt revoked by native close; original/candidate None; its settlement stays pending/noncancelled. It no longer occupies slot.attempt. Never resolve it in observation. |
| rolled_back_start | cursor None; same actual start permit/rolled_back | Real rollback/full-exit and acknowledgment clear original/candidate; initial settlement DONE/noncancelled/None. Preserve actual start transaction proof; no new acknowledgment. |
| deciding | exact same revision-1 deciding cursor, false validation/cleanup, empty sources; same actual decision permit/committed | Initial start truly committed/acknowledged, original/candidate cleared, initial settlement DONE/noncancelled/None. The final decision acknowledgment is distinct from that start permit. |

Each retains **separate** actual route-removal and cleanup futures: route attempt settlement DONE/None following checked_empty; cleanup settlement DONE with identical native `_Result(C)`. Do not require the unrelated revoked/unbound never-started future to settle, or treat it as a retained bound original.

All rows: one native lifecycle original rolled_back/full exit/terminal release, nonzero transaction UUID; exact `returned` singleton equals its transaction ID; native allocation task is cleanup.owner. The actual retained route attempt is entry_settled/bound/capture_started/capture_stored/sealed, unclaimed, with original/capture/candidate/ownership/source_fence/expected_sources cleared by real acknowledgment. Slot route_removal None and route_removal_ack is `(same token, "checked_empty")`. This is actual successful empty source capture, not plain rolled_back rejection or fabricated empty authority.

At resource return the existing completion-state oracle remains unchanged, scope not yet applied and finish not attempted. Final cleanup is started, no setup/fallback error, causes `{cancel}`, scopes `{False: cancel}`, applied_scopes `{False}`, generation 1/acknowledged generation 0. Exact caught P is CancelledError("genuine empty route producer cancellation") with the one existing opaque PermissionError note. Cleanup owner done/noncancelled/task exception None, `_Result` shared by DONE settlement, C exact PermissionError args `("search_status_pending_recovery",)`.

Record is CLOSED/closing, lease/plan/cleanup/producer cleared; retain real producer future DONE/None. Slot body_task/attempt/route_removal/finish_permit absent, finish attempted, unretired, stage-specific cursor and ordinary acknowledgment preserved. No cursor/source/reservation is manufactured to meet this contract. All detailed predicates are strict representative qualification conditions; no alternate phase/error is accepted if one fails.

## Actual close observation and ordered custody

Child owns genuine `_database_at`/process lease/factory/epoch, clock/catalog/evidence and scoped patch context; invokes the private body in the actual child task. Keep genuine DB roots, evidence and native observations strongly held. Select only exact literal scenario names `empty_never_started`, `empty_deciding`, later `empty_rolled_back_start`; use bounded exact-child launcher/PID/group/normal-exit/reap, not a broad process cleanup.

Patch only the actual global `tests.fixtures.search_subject_capture.close_search_subject_capture` function binding used by its contextmanager; save it first. At the selected final close require exact capture/database/record/owner-originals/subject correlation, setup complete, global custody and `primary is None`. Require body_complete and validate actual C/owner/result first. Capture the exact graph, native inventories and prior state; set `native_evidence["fixture"]` to that **same capture object**, with no facade/copied provider context. Native-task observation is installed earlier and selects this graph before saved close creates manager tasks.

Append the actual cleanup owner once to database tasks and actual C once to database errors **only after all original body assertions completed** and immediately before the saved close. Then call original close **once**, same task, same record/primary arguments. No finish simulation. For an earlier body failure/nonselected graph, delegate the original close unchanged without C insertion and fail the body-completion gate; never convert its error into accepted M. The observer must not suppress or replace any original exception.

Expected native M is exact SafetyBlockedError with baseline args/cause, propagated identically by actual capture finish, manager operation and outer barrier. Preserve capture errors `[M]`, database errors `[C, M]`, tasks `[cleanup.owner, capture.finish_task]`. This ordered C insertion is new passive fixture custody, not an uninstrumented baseline claim. Actual cleanup C, body P and native manager M remain distinct objects.

Require body_released True/session_finished False, same admission/TurnBinding, coordinator SAFETY_BLOCKED with actual sealed drain, sticky tracker CLEANUP_REQUEST_FAILED. Native graph is one real finish, one barrier, three exact safety/stop/join tasks with existing qualified results, no reconciliation, task-factory fallback, timeout or new cleanup owner. Reuse narrow native checks; do not accept type-only broad errors.

Native inventories are owner originals and capture setup originals, distinct and disjoint. Inline lifecycle originals is the overlapping owner subset; there is no adapter list. Keep exact multiplicities/native outcomes and factory unlocked/unquarantined. Source predicts one owner original in these cases, but qualify actual allocation counts; direct lexical setup/read transactions are not fabricated into observed custody lists.

Invoke actual DB finalization outside M's catch and require the same first C; `_database_roots` verifies no shutdown/disposal/scratch deletion/process-lease release. Recheck held state/tasks/errors/custody and no retry/reset. Normal exact child termination is the containment boundary, not a cleanup-success assertion.

## Representative-first release gates

1. Finish/accept the already-released pair first, then ROOT saves the current caller beforeimage and confirms new probe absence. Independent review must approve this fixed stage/future contract and passive close boundary before source release.
2. Representative source stage extracts the private helper but keeps the original three public variants/signature/decorator unchanged as native default-None delegates. Add exactly two temporary tmp_path-only nodes: `test_owned_empty_route_capture_representative_never_started` and `test_owned_empty_route_capture_representative_deciding`, selecting the two matching literals. Rolled-back-start is not activated in the probe. No conditional native-fixture routing is needed at this stage.
3. Freeze both paths, perform full preservation and independent source review, then ROOT qualifies both representatives plus accepted already-released/persistence regression selectors. They must prove the None-cursor/unsettled-unbound-start and genuine deciding-cursor paths separately, exact C/DONE/CLOSED/checked_empty, real M and database first-C refusal. Unexpected contracts stop for source-grounded review, never broaden acceptance.
4. After both representative evidence reviews pass, separately release the rolled-back-start literal and migrate the original public function to `(tmp_path, stage)` with exact mapping and unchanged three IDs; remove both temporary nodes. Freeze/review, ROOT runs the new stage, all three original IDs and agreed accepted controls. Other caller tests stay byte-identical; no whole-module GREEN is expected with orphan two still separately scoped.

No production/shared helper rewrite, new route/terminal source, source binding, cleanup success, authorization or Gate B/D completion is supplied by this proposal. Any common-code extraction or orphan work requires a separate release.
