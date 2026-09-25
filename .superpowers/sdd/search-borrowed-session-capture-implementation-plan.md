# Borrowed-session search capture implementation plan

> **For agentic workers:** Use superpowers:executing-plans after explicit source release, with ROOT-owned RED/GREEN checkpoints. This document authorizes no implementation or caller activation.

**Goal:** Qualify a test-only SQL subject capture that borrows an already admitted native session without acquiring its lifecycle ownership.

**Architecture:** Add a separate borrowed owner beside the accepted standalone, existing-adult and series owners. Preserve exact native manager/coordinator/tracker/authority roots and connect failure custody to the existing leased database. Caller activation is a later gate dependent on authenticated terminal-source/Gate B decisions.

**Tech stack:** Existing asyncio/pytest, SQLCipher repository/UOW, production subject source, PersonalizedTurnContextProvider and native session/operation APIs; no new dependency.

## Current-state boundaries

Source-only revalidation, 2026-09-24; no runtime claim. The older inventory correctly identifies the five native callers but is not a current implementation checklist:

- `test_search_status_workflow_shell.py::_case` already supports standalone and existing-adult capture, exact context observation, real source selection and retained native cleanup. `search_answer_path.py::answer_fixture(subject_mode="captured")` already uses existing encrypted adults, actual identity/consent services and the production source. Do not reimplement either wrapper or change default unprepared behavior.
- `search_subject_capture.py` has qualified standalone/existing-adult/series APIs. Each creates its own manager and owns finish; none can borrow by swapping its manager afterward.
- Legacy composition `_workflow_fixture`/`_tracking_dependencies` remain synthetic. `_status_graph` remains constructor kwargs only. Constructor-only missing/wrong-dependency tests must stay unchanged.
- Budget-drain `search_harness` presently constructs `PrivacyOperationTracker(None)` and a coordinator with no authority. Global/transport use an actual, caller-opened `PrivacyAuthorityStore`. Strict correlated borrowing therefore requires an explicit **pre-admission budget-harness construction change** at later caller activation, not helper-created authority or post-admission replacement.

## Path ownership and sequence

1. **Helper qualification release:** append separate borrowed definitions to `tests/fixtures/search_subject_capture.py`, preserving every accepted API byte; create `tests/integration/search/test_search_borrowed_subject_capture_fixture.py`, `tests/fixtures/search_borrowed_capture_fault_probe.py`, and `tests/integration/search/test_search_borrowed_capture_fixture_faults.py`. No caller, database, NativeCase or production edits.
2. **Separate terminal-source decision/implementation:** ROOT owns approval and exact production scope. This plan supplies none. Qualified successful receipt mechanics do not automatically authenticate a cancelled/unsent operation's terminal source or approve audit lineage.
3. **Later caller release:** modify `tests/integration/search/test_search_operation_budget_drain.py`, `tests/integration/privacy/test_global_reconciliation_runtime.py`, `tests/integration/privacy/test_transport_reconciliation.py`; narrowly extend exact-context observation ports in `tests/integration/search/test_controlled_search_workflow_composition.py`. No blanket conversion of composition/handoff tests. Keep `global_reconciliation_support.py`, shared database and accepted wrappers unchanged unless a separately reviewed necessity appears.

## Task 1: Define and qualify borrowed custody before activation

- [ ] ROOT saves fresh beforeimages and confirms new paths absent; reviewer checks the contract below before source release.
- [ ] Add focused tests first; ROOT observes genuine missing-API RED. Implement only the borrowed owner and rerun those tests before any caller migration.

Proposed minimal interfaces (test-only):

```python
async def prepare_borrowed_search_subject_capture(
    *, database, clock, bridge, sessions, coordinator, tracker, privacy,
    admission, originals, monkeypatch,
) -> BorrowedSearchSubject: ...

def release_borrowed_search_subject_context(capture) -> None: ...

@contextmanager
def observe_borrowed_cleanup_tasks(capture, monkeypatch): ...

# Methods on BorrowedSearchSubject; called immediately after task construction.
def retain_cleanup_task(self, task, *, role): ...
def retain_body_task(self, task): ...

async def close_borrowed_search_subject_capture(capture, *, record, primary=None): ...
```

`BorrowedSearchSubject` retains the database, all supplied roots, exact active admission/binding, source/provider/context/SQL subject, separate setup originals and caller-owned operation originals, exact caller/native tasks, and sticky errors. There is **no helper finish task**.

### Exact preflight and setup insertion ownership

Check exact types first (`AsyncUnitOfWorkFactory`, `_SearchStatusBridge`, `SessionManager`, `TurnCoordinator`, `PrivacyOperationTracker`, `PrivacyAuthorityStore`, `SessionAdmission`, `_SearchProcessBinding`). Early mismatch checks read identity fields only: `sessions._coordinator is coordinator`, `sessions._active is admission`, `coordinator._operations is tracker`, `coordinator._privacy_authority is tracker.authority is privacy`, `coordinator._clock is clock`, `coordinator._active == admission.turn_id`, state ACTIVE, and no `_operation_drain`. Require `bridge.clock is clock`; `bridge.process_epoch == database.process_epoch == privacy.state_snapshot().process_epoch`; `process_binding = bridge._process_binding` has `_lease is database.process_lease`, `_factory is database.factory`, `_database == database.path`, `_epoch == database.process_epoch`; bridge `_subject_source`, `_subject_preparation`, `_slot` all None. Reject factory `_closing`, `_closed`, quarantine, `_active_owner`, or locked `_transaction_lock`. Check exact admission household/turn/context IDs and one-turn context rule. Call `privacy.require_open()` and `database.process_lease.require_held()` without reopening either.

Only after these correlations, require the already-admitted tracker's `_loop is asyncio.get_running_loop()` and `_thread == threading.get_ident()` without binding either field. Obtain `turn_binding = tracker.require_active_turn(household_id=admission.household_id, turn_id=admission.turn_id)` and require this `TurnBinding` is `coordinator._operation_binding`; then validate `sessions.active is admission`. The latter property calls `_synchronize_release()` and is **not** an early non-mutating mismatch test; tracker `_affinity()` can also bind previously empty affinity fields. Rejection snapshots therefore cover **both supplied and actual roots**, private active/turn-binding fields, tracker `_loop`, `_thread`, turns/entries/fault, authority observation, process_binding, bridge and SQL. Never conflate process_binding with turn_binding. No lifecycle, admission/retirement, reset or root replacement is permitted.

Retain the owner before first native await. The scoped allocation observer is the **sole appender** to `capture.setup_originals`: invoke the original `AsyncUnitOfWorkFactory.__call__`, filter exact database factory and setup owner task, assert the returned original has zero identity occurrences in every capture original list, append once synchronously **before returning it to any `__aenter__`**, then return the same object. A separate passive pre-entry witness asserts exactly one occurrence; duplicates fail immediately and become sticky custody errors. Never deduplicate afterward or accept "at least once."

Do not call existing seed/projection adapters that append the same original: add borrowed-only seed/projection routines using the already qualified `SqlProfileRepository`, `ProfileCrypto`, commitment and neutral-projection logic, but with **no list append of their own**. In particular, unchanged `_NeutralProfiles` cannot be reused here because it appends. The observer covers seed, source's hidden subject SQL read, and borrowed projection read alike; setup counts remain separate from caller operation counts. No edits to accepted definitions.

Construct the genuine source/provider once using the supplied native roots. `source._uow_factory is database.factory` throughout; scoped pre-entry observation is the only SQL interception, with unchanged return objects/native behavior. No source/provider/factory swapping, engine replacement, fabricated snapshot or alternate process lease. Prepare once under the existing bounded deadline. Return the exact context/SQL subject. Release only via this producer's `on_turn_ended`; never finish the handoff body or acknowledge cleanup.

### Concrete caller task handoff and successful close

Caller enters `observe_borrowed_cleanup_tasks` **before starting any cleanup**, keeps it installed through native completion, constructs its real outer cancellation/adapter task, and immediately calls `capture.retain_cleanup_task(task, role="outer")` before awaiting/yielding. Body work uses `retain_body_task` instead. The observation scope calls unchanged native methods and returns their identical task objects:

- After exact manager `_spawn_operation(turn_id, kind, ...)` returns, capture its actual return before `finish`/`cancel` reaches `asyncio.shield`; validate it is `sessions._operations[(turn_id, kind)]`, register role `manager` in both custody and database cleanup tasks.
- After exact coordinator `_create_barrier(turn_id, reason)` returns, capture its return before coordinator shield; validate `coordinator._cancelling[turn_id] is task`, register role `barrier` in both lists.
- Observe exact coordinator `_retain_reconciliation(turn_id, task)` to register role `reconciliation` before its native wait. `_retain_background(task)` separately retains safety/join/reconciliation auxiliaries in an auxiliary list, without double-registering reconciliation in the database. Keep each seam's insertion responsibility explicit and assert identity multiplicity, never repair duplicates.

Observers are synchronous, identity/turn-scoped, call originals exactly once and alter no task/coroutine/result, await, cancellation or lifecycle behavior. No task-name inference or late registry polling: manager done callbacks pop `_operations` (capacity four); barrier completion pops `_cancelling`; reconciliation/background callbacks likewise remove entries. Qualification must show capture before those removals, including actual native fallback-created tasks. If observation cannot precede task entry under the active task factory, reject that qualification environment rather than install a replacement task factory. An already-running cleanup at scope entry is rejected, not retroactively claimed covered.

The helper does not initiate/join caller cleanup. Caller performs its existing bounded joins; close requires **nonempty outer, manager and barrier evidence** and checks retained outer/manager/barrier/reconciliation tasks are done, not cancelled, observing actual `result()` (manager cancel and barrier return None; other results remain native and are asserted by their caller). Every auxiliary and body task must be terminal; intentionally cancelled body tasks stay outside the database-success task list and retain their original caller cancellation assertions. Successful outer/barrier results are mandatory, not inferred from empty registries. Expected safety-retry auxiliary errors require explicit source-linked qualification; otherwise retain the error and refuse close. No broad exception suppression.

Distinguish native construction branches: `_spawn_operation` first calls `asyncio.create_task`; on failure it records `session_cancel`/`session_finish` health and tries a direct `asyncio.Task`. If that succeeds, capture the **returned real task**, not the first failed construction. If both constructors fail, `_spawn_operation` raises but public manager cancel/finish catches that failure and executes `_cancel_and_finalize`/`_finish_and_finalize` **inline**. A real coordinator barrier may still complete successfully, but there is no manager operation task. The mandatory-manager-evidence contract must sticky-refuse this case with `search_borrowed_capture_manager_task_unproven`; never label the outer task as manager or synthesize a substitute. Scoped observers preserve the original exceptions and native fallback flow. Observe exact `coordinator.health.record_task_factory_failure` calls before its implementation discards the error argument, call it unchanged, and retain each actual construction error in capture/database custody; also retain the distinct error escaping `_spawn_operation`. Neither native eventual success nor inline completion clears these errors.

**Task 1 successful-close proof is deliberately record-free:** require `record is None` and `bridge._slot is None`; released producer preparation; all retained originals terminal with observed native outcomes; factory unquarantined, unlocked and inactive; retained cleanup-task evidence above; manager `_active is None`, no live operation/context leases or ending-turn work; coordinator IDLE, `_active/_operation_binding/_operation_drain` None; borrowed binding absent from tracker turns/entries, with no tracker fault; no sticky capture/database errors. Caller handles explicit context-session end. Only then remove borrowed custody. Any non-None record or slot is rejected with `search_borrowed_capture_terminal_proof_unavailable`, **not** guessed terminal from cursor/retired flags. Task 2 must separately specify and qualify an authenticated record completion extension after Gate B approval. This keeps helper qualification useful without claiming durable search cleanup.

Any post-retention setup/close failure, timeout or caller cancellation appends the exact error to borrowed and database custody before propagation; preserve primary identity with the established base-exception note pattern. Retain actual pending tasks/originals and all roots. Late completion or repeated close cannot clear sticky database errors or remove failed custody. Successful close removes only this borrowed owner, never session handlers belonging to others. Avoid registering a permanent extra session-end handler: explicit producer release suffices for this single-turn helper and cannot consume caller context-session lifecycle.

### Finite helper qualifications

New positive module:

1. `test_borrowed_capture_keeps_exact_native_roots` — real authority/tracker/coordinator/manager, caller opens the session; parameterize one-turn versus explicit context session. SQL encrypted adult/read outcomes, complete pre-entry single-insertion audit, unchanged factory/process roots, same admission/binding, exact context accepted and dataclass copy rejected. No search record/provider invocation. Caller itself cancels successfully, explicitly ends its multi-turn context session if needed, then releases/closes capture. Witness outer/manager/barrier/reconciliation task identities before registry removal, retain auxiliary outcomes, and prove the helper never invokes manager lifecycle methods. No deliberate duplicate-custody injection in this normal-process module.
2. `test_borrowed_capture_rejects_uncorrelated_roots_before_mutation` — exact foreign manager/coordinator/tracker/authority/admission/process binding cases, including None authority; source/SQL/native admission snapshots unchanged.
3. `test_borrowed_capture_rejects_closed_authority_without_reopening` — caller closes real authority before attempting capture; same observation/generation afterward, no source/profile writes; caller owns native cleanup.

New exact-child fault parent/probe, **six** scenarios: preserve `source_read_release_error`, `prepare_caller_cancel`, `operation_original_pending`, `native_cancel_failure`, `native_cancel_pending`; add `duplicate_setup_original`. The first five remain genuine read release failure, exact caller cancellation during preparation, held operation original, native coordinator safety failure, and manager cancellation held by an active context lease. In the sixth, inject one extra append of the identical setup original after the sole owner insertion but before native entry; require the real pre-entry witness raises its exact multiplicity error, the retained original occurs **twice**, and no native entry occurred. Keep both occurrences and the exact error; no deduplication, reset or later clean-close claim.

All six require exact native error identity/args, original/task identities and outcomes; pending close must not cancel native work, and late completion must not clear custody. The actual database context exit refuses finalization with its first retained error, keeping factory/SQL path/process lease until exact normal child exit. Parent validates PID/PGID/JSON/zero exit and reaps the exact child; timeout is failure. These tests never replace the five positive native callers.

Add a separate child-parent qualification `test_borrowed_native_manager_constructor_fallback` parameterized `returned_task`/`inline_after_two_failures` (same new probe/parent paths, separate from the six-scenario list). After real capture, use one-shot constructor fault seams restricted to the actual manager `session_cancel` construction: fail its `asyncio.create_task`; in the inline variant also fail its direct `asyncio.Task`. Restore each constructor before raising from its one-shot seam so coordinator/native subsequent constructions run unchanged; retain original native type references. Do not stub `_spawn_operation`, manager cancel, or coordinator barrier outcomes. Witness the real health call/error and `task_factory_failure_points` delta `("session_cancel",)`. Returned-task variant must retain the genuine direct-Task fallback and its actual native result; inline variant must retain both distinct constructor errors, zero manager tasks, actual outer/coordinator outcome and mandatory missing-task refusal. Observe actual outcomes; if source-predicted successful native cancellation is not obtained, report the mismatch rather than accepting any exception. Both construction cases are isolated because the helper retains these exact construction errors as sticky custody: actual finalizer raises the first construction error even if native cancellation ultimately succeeds. Require unchanged health/error evidence, held database and exact normal child reap in both; no clean-success inference.

## Task 2: Later exact caller migration, blocked on terminal authority

- [ ] ROOT separately approves terminal-source/Gate B semantics and their source-linked qualification. If unavailable, stop after Task 1: do not activate callers, xfail them, or turn cleanup success into expected failure.
- [ ] ROOT captures five fresh behavioral baselines, releases only the caller paths, and reviews exact diffs against their original oracles.

All five capture **after their existing caller session open and before starting search**. Preserve constructor-only graph shape. Narrow optional capture inputs on composition authority/intent ports verify `provider_context is capture.context`; derive household/subject/session/generation/reasoning fields from actual capture/admission/authority, not fixed SUBJECT_ID/generation3. Keep intent bytes, commitment derivation and event oracles. Native policy-generated route identity must follow those same inputs. No fabricated cloud authority: synthetic observation ports remain explicitly synthetic.

| Exact selector (module prefix below) | Required ordering/oracles |
| --- | --- |
| budget `test_actual_wrapper_joins_search_reserve_worker_before_reconciliation` | Keep real public workflow, exact observed-budget coordinator, native commit gate and tracked join. Replace `_Context` only with an adapter returning the once-issued exact context. Cancellation/public work remain pending before commit release; then cancellation and public result succeed, audio streams close, no baseline/provider call, `_assert_settled` unchanged. |
| budget `test_unregistered_search_drain_covers_late_reserve_commit` | Work stays unregistered; commit enters before cancellation/drain; no budget scan while worker pending; work cancellation remains actual CancelledError; release commit, join cancellation, preserve `_assert_settled`. |
| budget `test_unregistered_search_drain_covers_queued_reserve_before_claim` | Keep exact retained drain/owners, before-claim gate and owner-error propagation. Actual `operation_turn_sealed`, same reserve error object, zero allocated reservation originals/SQL production, cancellation success, drained tracker, scans `[(False, True)]`, empty reconciliation and idle manager all remain. |
| global `test_controlled_search_pending_handoff_is_covered_before_budget_scan` | Borrow NativeCase; caller opens authority then session, captures before search and authority close. Preserve pending handoff, actual closed drain and zero SELECTs before native `facade.close_turn`; then budget probe succeeds and tracker clears. Never reopen closed authority. |
| transport `test_adapter_cancellation_closes_real_controlled_search_owner` | Borrow NativeCase; capture before held policy. Preserve actual `sessions.track_task`, owner-finally `facade.close_turn`, authority close, exact adapter job/scope and authenticated matching transport receipt, owner done/tracker empty/session absent. |

Module prefixes: budget=`tests/integration/search/test_search_operation_budget_drain.py::`; global=`tests/integration/privacy/test_global_reconciliation_runtime.py::`; transport=`tests/integration/privacy/test_transport_reconciliation.py::`.

Budget harness construction must explicitly create/open one real epoch-matching authority before constructing tracker/coordinator and before caller admission; retain `_ObservedBudget`, guard, reachy, coordinator and manager identities throughout. Opening remains caller fixture ownership. Global/transport already have correlated roots: no replacement. Collect actual setup/operation originals without disturbing existing count witnesses. Preserve all finally-block ordering (release reserve/commit gates before joining; facade/native cancellation stays caller-owned). Record cleanup errors separately rather than treating task drain as status completion. If any proposed observation changes native ordering, stop and review rather than weakening an assertion.

## ROOT-owned finite gates / handoff

- [ ] Helper RED then GREEN: approved interpreter's `pytest -q tests/integration/search/test_search_borrowed_subject_capture_fixture.py tests/integration/search/test_search_borrowed_capture_fixture_faults.py`. Require all three positive test families, exactly six primary fault scenarios and the two separately parameterized native constructor-fallback cases; report actual counts, not predicted passes.
- [ ] Regress accepted standalone/existing-adult/series/workflow-shell/answer capture qualification modules and their fault parents; freeze hashes, independent source review, approved lint/format. Helper-only acceptance says nothing about the five callers.
- [ ] After the distinct terminal-source and caller releases: run the exact five selectors above, then all three owning modules; require original positive cleanup outcomes, not expected negatives. Finish with ROOT's existing approved broader gate, source manifest and independent review. No Git/install/network operations follow implicitly from this plan.

Source questions needing runtime evidence: complete passive allocation coverage and strict single insertion; exact task registration before native completion/removal, including fallback construction; precise native error/task ordering under cancellation; and whether an authenticated terminal path can satisfy each existing positive cleanup without a new policy choice. None is presumed resolved by this document.

## Read-only beforeimage anchors (SHA-256)

```text
tests/fixtures/search_subject_capture.py a80e9f94b55926692d0b05f18d44e9b1ea7e3fe47535c4d0853d1489f4d6182b
tests/integration/search/test_search_operation_budget_drain.py 2db443f7749fe5f167db7e0600b836fb9c272b754b8cc6175b0213d788e88143
tests/integration/privacy/test_global_reconciliation_runtime.py d1a3d0d929899f74cf7795345691d2a092d5710140fcac786c49f3bf340584ff
tests/integration/privacy/test_transport_reconciliation.py 0cba2df3e203efef7b64fe083a40645a3262c2296a6850e6e76f68fbf1c6168b
tests/integration/search/test_controlled_search_workflow_composition.py f3409f5bea22d59c92db95d6d5ecbda09d70375d05cb1017bfea15357b8c5551
tests/integration/privacy/global_reconciliation_support.py 2b794cf9c7ed446f5c8ad30f19b8e239e2510fdb2b0f6467717a55f07d9b0fcb
tests/integration/search/test_search_status_workflow_shell.py 0a8f83982df791baf6141138e93f182f0093b1cd0b744cce6b79e47a05a05fc8
tests/fixtures/search_answer_path.py 28668eec4c7585288097fa3fdb8a1a90edc0f868bac956f04d9848c715b6b754
```

Only this plan was written. No Python, production/helper/caller change, import, runtime gate, or activation authority is claimed.
