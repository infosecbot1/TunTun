# Entry constructor singleton capture implementation plan

> For agentic workers: use superpowers:executing-plans only after ROOT's explicit source release. This is a plan-only document, not authority to edit Python or run qualification.

**Goal:** Preserve the constructor-failure test's original native lock/release/None-outcome assertions and contain genuine failed capture/session/database finalization until exact child exit.

**Architecture:** First mechanically extract shared entry-capture lifetime machinery while preserving the complete factory-specific validator. Then extract only the constructor body with optional evidence and add its dedicated one-added-original validator, reusing entry/harness/route_fixture checkpoints unchanged.

**Tech stack:** Current pytest async fixtures, real SQLCipher AsyncUnitOfWork and search/session lifetimes, standard-library exact-child launcher.

## Evidence, constraints and exact scope

### ROOT topology decision (source release still pending)

ROOT selects the four-path extraction-first alternative below. This is a minor
test-infrastructure refactor within the user's preapproved design discretion,
not a production/authority change. It avoids reproducing most of a 400-line
runner while retaining separate strict factory and constructor validators.
The two-path standalone-runner candidate remains documented only as a rejected
alternative; it is not an unresolved implementation choice. Independent plan
review and separate binding releases for each stage are still mandatory.

Factory final review `8b522a51` accepted, ROOT read `8de71d`; current **63 distinct** checkpoint is accepted. Constructor inventory `search-route-entry-constructor-inventory.md` SHA `f81ad1e0a4993a29f45eabe171c29a42098b08e1f2bf7ec1addedc541ebb45bb` is the source witness, not the latest baseline.

Fresh ROOT constructor baseline `33c250` / session `38633`, terminal `cd9784`: **1 FAIL + 1 teardown ERROR + known warning in 7.16s**. Raw `search-route-entry-constructor-baseline-terminal.json` SHA `74552c4e62d8eb1bfcb5dc9cb5d97d2c68017024903d5adc6de8f89e10b4921b` inspected; ROOT fully read cd9784. Normal contextlib :217/await-anext through unchanged body/_entry_case/_real_route/_owner precedes actual capture.finish_task.result and SafetyBlockedError(provider_operations_unproven), caused by RuntimeError(operation_coverage_unproven). Thus original assertions and harness returned. Detailed additional task/state/inventory predicates and new C-first DB retention remain source-derived until qualified.

The originally requested two-path implementation candidate is:

1. Caller worker: `tests/integration/search/test_search_owned_route_entry_faults.py`.
2. ROOT/probe worker: NEW `tests/fixtures/search_route_entry_constructor_capture_probe.py`.

Only original ID `test_owned_route_constructor_failure_observes_native_no_transaction` migrates. Current entry SHA `6e94104629537c6525d4527e4fde0553675e6a1d0fd98df25a9b9218a5c3021f`. New probe absent at this read; recheck at release. Preserve accepted factory wrapper/private body and every helper, including existing optional _entry_case, **byte-identically**. Remaining nine owned cases (partial-entry1, UNKNOWN1, SQL7) remain native/held; seven unowned controls unchanged.

No production/other-helper edits, new recovery or constructor/factory observer, native authority/proof invention, source repair, added acknowledgment, fault reset or deletion. The four-path extraction alternative below proposes a mechanical accepted-factory-probe refactor only if ROOT separately chooses and releases it; it is not authorized by the original two-path scope. No agent imports/runtime/collection/tests/lint/format/Git/network/install/nativeauth/installedDB/robot/VPN. ROOT owns all runtime and disk guard. Main full plan read + independent review + explicit release must precede Python edits.

## Alternatives and staging decision

Do not widen factory probe's zero-local-original, unchanged-owner-inventory and entry_settled-false checks. A constructor-specific branch there, generic expected error, outcome None-or-empty-list predicate, or variable inventory cardinality would weaken its accepted fixed contract.

Both candidates keep a dedicated constructor-specific validator and reuse unchanged direct-probe `_observe_native_tasks`, `_check_background`, `_same_items`, `_terminal` and capture-fault `_database_roots`, imported child-locally. A full read of factory probe93fd6970 shows that these five utilities do **not** eliminate most shared launcher/root/close/finalizer orchestration. Copying that runner with a renamed checker would violate the no-clone requirement.

**Two-path tradeoff:** it avoids touching accepted source but is acceptable only if implementation can independently demonstrate compact genuinely constructor-specific orchestration without substantially reproducing the full factory runner. Do not assume two paths outrank quality or use a copied 400-line file as a starting point.

**Chosen extraction-first architecture, subject to independent review:** four total Python paths. In addition to caller + new constructor probe, mechanically refactor existing `tests/fixtures/search_route_entry_factory_capture_probe.py` and create `tests/fixtures/search_route_entry_capture_lifetime.py`. No other accepted probe/helper/production path. Caller and constructor remain untouched until this first stage is frozen, reviewed and qualified. Existing factory public API, scenario, strict domain predicates and measured behavior must be preserved, though its source bytes change only under that separate release.

Concrete proposed shared interface:

- `run_entry_capture_child(tmp_path, *, module_name, scenario, label)`: standard-library-only extraction of the existing launcher, preserving 40s/5s deadlines, exact-child kill/reap on timeout, environment/PYTHONPATH, process-group/PID/scenario JSON, zero normal exit and surviving DB-file assertions. Each tiny probe wrapper continues accepting only its one fixed scenario and supplies its own fixed `__name__`; this adds no accepted-error or native-mode parameter.
- `async run_entry_capture_probe(root, *, run_body, require_domain, retained_roots)`: mandatory body callable with the existing `(database, clock, catalog, budget_evidence, patch, capture_evidence=...)` interface; mandatory strict domain checker; mandatory owning module's retained-roots list. No optional checker, expected-exception parameter, outcome mode or suppression flag. Native dependencies remain lazy imports.
- The runner supplies `require_domain(state)` a fixed state dictionary containing `database`, `body_task`, `evidence`, `native_evidence`, `closes`, `observed`, `context`, `custody`, `engine`, `pool`, `factory`, `lease`. The domain checker returns None after assertions; **no returned boolean/witness skips common checks**. Both factory and constructor checkers are explicit module functions/closures fixed by source, not caller-selected at runtime. Constructor checker closes over the genuine constructor binding saved before calling the runner; no setup hook or second constructor observer is needed.
- Shared code owns only genuine database/root setup, exact selected capture correlation, graph/inventory identity snapshots, physical release checks, unchanged saved-close delegation, fixed real M/cause/tasks/drain/fault contract, C-first DB registration and real finalizer refusal. Domain-specific outcome acceptance is **not** moved into a generic condition: factory retains committed/rolled_back outcomes for all its pre-existing originals; constructor separately requires exactly its added object's None outcome and fixed complete outcomes for all others.
- `require_domain(state)` must run unconditionally before C/task insertion (after both completion markers), during the post-M check, and again after actual first-C DB refusal. Common validation also runs at those boundaries. No callback may bypass domain validation or provide a replacement error/task/capture; C and cleanup.owner are independently read from the actual evidence and identity-checked. Incomplete body/harness delegates original close without C insertion and fails, as today. Missing/raising checker fails qualification; it never authorizes proceeding with custody insertion or accepting M.

Mechanical extraction boundaries: keep the factory's complete `require_factory_failure` predicate body in its probe, adapted only from closure variables to `state` fields. Split `require_held_roots` into common graph/identity/physical-release assertions plus the factory-specific exact inventory outcome predicates, preserving all of them. Move unchanged close/manager/finalizer order and assertions into the shared runner; retain each stage's unconditional domain call. Keep factory `_SCENARIO`, wrapper signature/main marker and module-root retention. Before runtime, independent review must account for every original factory assertion and all call ordering; a passing test alone is not extraction proof.

**Extraction gates:** explicit four-path-plan approval, then separate release of utility+factory only; complete assertion/order preservation mapping, mechanical diff/source review, focused original factory1 native-contract qualification, immutable non-target guards and independent evidence review/freeze. The factory is the **sole consumer** of the extracted utility in that stage; caller and constructor remain unchanged/unactivated, and all factory predicates plus real close/task/finalizer behavior are exercised by that exact original test. The focused gate therefore qualifies the only affected execution path without redundantly rerunning all63 controls twice. Only then separately release caller+constructor; after newconstructor1, the entire accepted63 control union below remains mandatory. No timeout is shortened and no final coverage is dropped. This alternative does not authorize changing the factory's empty local list, unchanged owner-prefix, entry_settled-false, error args, task graph, exact outcome or database refusal predicates. Preserve the shared utility/factory bytes during constructor activation. The ROOT decision above selects this candidate, subject to independent plan review; no implementation should start before the separate binding release.

Direct migration of the original singleton ID is appropriate: fresh exact RED already proves the sole body/harness reaches native failed finish. A temporary duplicate adds no independent stage/outcome coverage. Source review remains mandatory before targeted qualification, then independent evidence review before acceptance.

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

## Task 4: source review and bounded finite gates

- [ ] ROOT full plan read, independent plan review and explicit topology choice. If extraction-first is selected, complete its separately released two-path mechanical extraction gate above before constructor activation. Then explicit caller+constructor two-path release; current beforeimage/new-file absence/all accepted guards verified.
- [ ] Freeze both sources. ROOT no-cache format/lint/full diff and exact default-None reconstruction; entry/helper/factory accepted bytes unchanged except approved constructor-region/import. Independent source review before imports/runtime.
- [ ] ROOT targeted original constructor singleton (1) first. Require its strict native contract, actual manager M and genuine first-C DB refusal. Unexpected predicates stop for source-grounded review; no acceptance broadening.
- [ ] Run accepted **63** controls in separate bounded groups, rather than repeating the prior combined36 timeout:
  - Factory original singleton: **1**.
  - Full empty/released module7 + persistence module7: **14**.
  - Full route-closing-capture module5 + seven accepted default entry controls: **12**.
  - Policy **8** via exact positive selectors in `tests/integration/search/test_search_status_route_policy.py`: `test_policy_closed_owner_blocks_release_despite_real_complete_rollback` and full parametrized `test_policy_nonaffirmative_rollback_never_releases_on_escaped_error`.
  - Policy **13** via the remaining exact positive selectors in that same module: `test_policy_issues_once_after_genuine_reservation_acknowledgment`, `test_policy_cancelled_callback_retains_exact_private_continuation_before_close`, `test_policy_completed_rollback_releases_exact_real_reservation_once_and_abandons`, `test_policy_genuine_denied_reservation_stops_before_route_and_release`, full parametrized `test_policy_genuine_first_substitution_never_releases_arbitrary_identifier`, `test_policy_valid_substituted_pricing_fails_real_source_proof_before_insert`, and full parametrized `test_policy_real_release_failure_keeps_primary_and_only_opaque_secondary_note`. No negative keyword filtering or omitted parameter IDs.
  - Full direct answer-path module: **9**.
  - Full direct answer-components module: **6**.
- [ ] Exact union = constructor1 + controls(1+14+12+8+13+9+6) = **64 distinct**. ROOT verifies actual collection counts and saves every raw terminal/manifest. All runs retain established disk guard and bounded process group. ROOT is the sole runtime owner and may run at most two independent groups concurrently, each with its own scratch directory and process group. If a bounded group times out, split its existing selectors without declaring the timed-out group a pass.
- [ ] Independent final source/evidence review plus immutable guard verification before acceptance. Other nine owned entry cases remain unrepaired/held; do not run full entry module as if expected GREEN.

Default entry controls are unchanged indexed unowned [direct_helper,turn_lifecycle,subject_purpose], mixed selected set, incomplete-proof [missing_index,incomplete_coverage], privacy-revoke rollback. Names of full modules remain the existing accepted checkpoint modules; no new scope or authority.

## Frozen dependency witnesses

- Entry module: `6e94104629537c6525d4527e4fde0553675e6a1d0fd98df25a9b9218a5c3021f`.
- Factory probe baseline (unchanged unless ROOT chooses/releases the mechanical extraction stage): `93fd69702975e8f90f4d8006e0dcfe4d1603b83ce3808a5ab3a3bee5d92488d5`. An accepted extraction requires refreshed utility/factory guards before constructor activation.
- Route-persistence helper: `2f4bcd39bdc67f11e9472a1e483cc25a4d62c088bf74e5bbd6b28ae7cbcbb46e`.
- Subject capture: `ec8a488ebf0e058d3433c3bee4d7d2595cadd67b68063a42c203f3173fa33759`.
- Shared owner: `74b69ddbc6b3b80ee4f47f31934aed37d1852e9ef56283c91d671eee640d17d0`.
- Direct native-task utility probe: `2aaa86d5e3a08863e4c74950093eab89c511d9708c4b94af6935186a01e65934`.
- Capture DB-root utility probe: `e99f421ba75bdb73aaec94173b6d684bb3ff6d1858df6af560a0cb0251b5e708`.
- Native AsyncUnitOfWork: `6a0fb07c17dc1297c222b8e721dae92d2bb173c622d546642bab6e29bc6e8963`.

No Python source was changed and no runtime was performed to prepare this plan. No production cleanup, Phase1, Gate B/D or home acceptance is supplied.
