# Borrowed session capture — Task 1 release brief

Read this first. This is helper qualification only, not activation of the five native search callers or authenticated terminal SQL cleanup.

## Stage authority

First release is TESTS-ONLY: create the three new qualification paths listed below, then freeze and report. Do not append helper implementation until ROOT has run and inspected the genuine RED and explicitly releases that step. ROOT owns all runtime/import/collection/lint/format, no agent runtime. Keep test construction source-only.

- tests/integration/search/test_search_borrowed_subject_capture_fixture.py
- tests/fixtures/search_borrowed_capture_fault_probe.py
- tests/integration/search/test_search_borrowed_capture_fixture_faults.py

After ROOT RED release, the sole existing Python path allowed is tests/fixtures/search_subject_capture.py, append-only. Its exact saved beforeimage is .superpowers/sdd/borrowed-session-capture-before/search_subject_capture.py (SHA a80e9f94b55926692d0b05f18d44e9b1ea7e3fe47535c4d0853d1489f4d6182b). Preserve every accepted existing byte. No caller/database/NativeCase/production modifications.

Use apply_patch for source and report edits. Preserve unrelated dirty work. No Git writes, dependency operations, network/listeners/browser/SSH, native auth, installed DB/credentials/settings, robot or VPN operations. Use source-linked real originals, outcomes, native tasks and correlated authority. No fake proofs or clearing sticky custody. Exact failure scenarios must run only in child containment with a real finalizer refusal and normal reap; ROOT runs them.

Report stages to .superpowers/sdd/search-borrowed-session-capture-source-handoff.md. Include files/hashes, test selectors, expected failure reason for RED, ownership/self-review concerns, and explicitly say runtime remains ROOT-owned/not yet run. Subsequent implementation/fix report must carry ROOT's exact verification evidence; do not invent results.

Plan revision: e8a47028f77635bbd13af4192b8b080729af2c878c769f3870486e7789aaadfc. Requirements follow verbatim.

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


## ROOT gates

Tests-only freeze → genuine missing-API RED → exact helper implementation release → focused record-free GREEN → all positive/fault/constructor cases → prior standalone/existing-adult/series/workflow/answer helper regression → source manifest and independent spec/quality review → no-cache Ruff/format check and final frozen runtime. Each ROOT command has its existing 180-second process-group cap and scratch checks; no agent invocation is allowed.

Task 2 / five caller migration remains outside scope. Non-None record or occupied slot must refuse because terminal-source/Gate B choices are not implemented here.
