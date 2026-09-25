# Global Privacy Task 6 SQL witness preflight

Read this before writing `test_global_reconciliation_sql_lifetime.py`. This is
test preparation only; Task 3/4 contracts in the brief/spec remain authoritative.

## Root qualification after full main-agent read

The gate/cleanup seams below are useful, but two descriptions need qualification
before implementation. The standalone production_provider_gateway_case may seed
HISTORICAL rows only. Every fresh/late producer witness must use the exact native
Core Guard/factory and its actual tracker-owned producing path; calling that
standalone fixture anew is not proof of the composed producer graph. For witness1/2,
retain a real native producing operation through its Guard.reserve commit and
post-reserve gate, then release/join it explicitly. Do not replace Core owners.

Task4 promises a required worker constructor and isolated fixture migration, not a
new shared concrete worker-composition helper. Task5 supplies ProductionContainer
wiring. Local connected-test construction using the accepted exact NativeCase graph
and worker constructor is expected; there is no missing runtime hook/fixture
contract. ProductionContainer coverage remains separately required. Root has not
adopted the two unqualified fixture suggestions in the original notes below.

## Common harness and exact seams

- Seed rows with `production_provider_gateway_case`; every returned case shares
  its migrated `AsyncUnitOfWorkFactory`. Build `NativeCase` with that exact
  factory and set `native.reconciler._batch_size = 1` where paging matters.
- Use the real `PrivacyBudgetReconciliationAdapter(native.core.budget_guard,
  reconciliation_boundary=native.boundary, reconciler=native.reconciler)`.
  Worker witnesses should use the real `PrivacyPostResponseWorker` and
  `PrivacyPostResponseJobRepository(factory)`; do not substitute a fake budget
  effect. Capture a worker-issued scope only by wrapping the concrete adapter
  method and delegating with the same arguments.
- Monkeypatch `UnitOfWork.exec_driver_sql`, delegating first/last as stated, and
  tag the exact `UnitOfWork` object by normalized SQL:
  `SELECT COUNT(*),MAX(id) ...` = snapshot; `SELECT id,request_id,attempt_id,
  state,outcome,... ORDER BY id LIMIT ?` = page; unfiltered `SELECT COUNT(*) ...
  WHERE state IN ('reserved','sent')` = final; `INSERT INTO
  budget_reservations` = producer reserve. Signal asyncio Events from this SQL
  thread only through `loop.call_soon_threadsafe(event.set)`.
- Gate an actual tagged commit by monkeypatching `UnitOfWork.commit`: signal
  `commit_entered`, block on a `threading.Event`, then call the original commit.
  This is the accepted pattern in both named SQL-drain regressions. Its bounded
  wait is a deadlock guard, not race evidence; the asyncio Event is the reached
  gate assertion.
- To gate before writer acquisition, monkeypatch `AsyncUnitOfWork.__aenter__`
  and compare `asyncio.current_task()` with the retained reconciliation task.
  Signal `scan_before_lock`, await an asyncio release Event, then delegate. This
  is before factory `_transaction_lock.acquire()` and `BEGIN IMMEDIATE`; it does
  not add a runtime seam.
- Read durable state only after all gated work terminates, using existing
  `proof_rows()`, `_open_count`, `_ledger_counts`, or a UoW query that rolls
  back. SQL trace assertions are exact query-kind counts/order, never elapsed
  time. Keep normal test deadlines; do not relax production timeouts.

## 1. Fresh producer commits before the scan writer lock

1. Seed one old open reservation, build native, issue the old closed scope/proof,
   and retain `scan_task` for concrete adapter reconciliation.
2. Pre-lock wrapper holds only `scan_task`; await `scan_before_lock` and assert no
   snapshot/page SELECT was traced.
3. Reopen native authority. Start and await a fresh
   `production_provider_gateway_case()` task (actual `BudgetGuard.reserve` and
   commit); assert its reserve INSERT and commit were traced while the scan gate
   remains closed.
4. Release scan. Expect stale-scope denial before its first reservation SELECT
   (`PermissionError`/adapter failure), with zero snapshot/page/final SELECTs.
5. Durable outcome: both the old and fresh reservations remain open, no ledger
   rows, and no budget effect receipt/global credit.

Cleanup: set the async scan release in `finally`; gather exact `producer_task`
and `scan_task` with `return_exceptions=True`; then `await native.aclose()`.

## 2. Reopen during an actual page commit; fresh writer waits

1. Seed an old unclaimed row, issue proof, trace SQL, and gate `UnitOfWork.commit`
   only when that UoW has executed the page SELECT.
2. Start `budget_effect_task`; await `page_commit_entered`. This proves selection
   and Guard mutations ran under `BEGIN IMMEDIATE` but have not committed.
3. Reopen authority. Start `fresh_producer_task`. A task-identity wrapper around
   `AsyncUnitOfWork.__aenter__` signals `fresh_enter_requested` before delegation;
   await it, then assert the task is live and no fresh reserve INSERT occurred.
   The concrete factory lock/active reconciliation transaction is the wait cause.
4. Release commit. Old commit is historical; postcommit scope validation denies
   the effect. Await the fresh producer, which then commits under the reopened
   generation.
5. Durable outcome: old row is released (or settled exactly once if seeded
   ambiguous), fresh row is still `reserved/not_claimed`, fresh ledger count is
   zero, and no budget success receipt/global counter exists.

Cleanup: set commit release; gather both tasks; assert the tagged UoW is closed
and factory `_active_owner is None`; then `native.aclose()`.

## 3. Reopen/reclose between pages

1. Seed two old unclaimed rows, batch size one, issue proof. Wrap the existing
   `_checked_all_open_transaction`, delegate, count completed transaction kinds
   from the SQL tags, and after the first page commit signal `page1_committed`
   then await `continue_after_transition` before returning to the loop.
2. Await that Event and assert exactly snapshot + one page commit, one old row
   terminal, the other open, and no final-absence SELECT.
3. Reopen with the captured old observation, immediately close/capture the next
   generation, then release the wrapper. The on-loop current check must deny
   before page 2; assert exactly one page SELECT total.
4. Durable outcome: page-1 historical release persists; page-2 row remains open;
   no ledger rows, effect receipt, final receipt, `global_sweep_count`, or startup
   count increment. If driven through the worker, `_global_attempts` retains the
   failed attempt for retry.

Cleanup: set wrapper release; gather retained adapter/worker task and every exact
worker-owned effect task snapshot; then `native.aclose()`.

## 4. Late actual `Guard.reserve` commit after producer cancellation

Reuse `test_closed_operation_sql_drain.py` structurally: actual `AttemptRunner`,
shared native tracker/Guard, retained session cancel owner, and a commit gate
tagged by the producer reserve INSERT (never “first commit”). Start while OPEN;
await reserve-commit entry; close/capture; cancel the enclosing attempt; start the
budget effect/global worker and prove it is pending in boundary drain with no
snapshot/page SELECT. Assert producer and drain are both live. Release commit;
`AsyncUnitOfWork._terminal_call` must finish the real commit before re-raising
cancellation and the tracker lease may drain. Reconciliation then terminalizes
that reservation. Durable outcome: producer is cancelled, reservation is no
longer open, any ambiguous ledger row is unique, and final absence is zero.

Cleanup handles: commit release; attempt task; proof/effect/global task; explicit
session cleanup task; retained cancellation-owner tasks from `_spawn_operation`;
snapshot of worker `_owned_tasks`; finally `native.aclose()`. Gather all exact
handles even after a timeout and attach cleanup failures as in the accepted SQL
drain test.

## 5. Late reconciliation commit after worker/effect cancellation

Use the real worker plus concrete budget adapter; wrap/delegate the adapter only
to record the exact old scope. Gate the page-tagged `UnitOfWork.commit`. Start
`global_task`, await `page_commit_entered`, identify the exact named
`privacy-effect:budget` task from `worker._owned_tasks`, then cancel
`global_task`. Await its cancellation and assert the budget task is still in
`_owned_tasks`, `asyncio.Future.done(task)` is false, the captured old scope is
unchanged, the attempt cache has one entry, and both global counters are zero.
Reopen/reclose before releasing the SQL commit. Release it and await the retained
budget task: the historical row transition may persist, but terminal-call
cancellation/stale validation yields no effect receipt or global success.
Only after task termination may its done callback remove it from `_owned_tasks`.

Cleanup: always set SQL release; gather `global_task`, captured budget effect,
and the exact snapshot of all worker-owned effects; release any component gates;
assert no retained live task, then `native.aclose()`.

## Contract note

No new production hook is needed. Do not use the current call-count-only injection
in `test_privacy_all_open_reconciliation.py` as proof for races 1/2/5: SQL tagging
is required to distinguish snapshot, page, final, producer, and unrelated commits.
The only fragile point is constructing a fully concrete global worker: Task 4's
composition helper/public fixture is still in flight. Until it lands, keep worker
construction local to the test with the accepted constructor contract; do not
invent a new runtime factory or weaken the concrete budget/repository identities.
