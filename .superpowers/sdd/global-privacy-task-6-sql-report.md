# Global Privacy Task 6 — SQL connected witness report

Date: 2026-09-21

Status: `DONE_WITH_CONCERNS`

## Scope

Created only:

- `tests/integration/privacy/test_global_reconciliation_sql_lifetime.py`
- `.superpowers/sdd/global-privacy-task-6-sql-report.md`

No production, accepted fixture, runtime-partition, migration, schema, dependency,
Git, network, live-system, process-discovery, or process-control change was made.
The final test module is 733 lines, below the approximately 800-line coordination
threshold.

## Connected coverage

The six tests cover the SQL partition assigned by the authorized brief:

1. A stale all-open scan is held before `AsyncUnitOfWork.__aenter__`; a fresh
   operation retained by the exact `NativeCase` tracker commits through the exact
   Core `BudgetGuard` and shared factory; release denies the scan before any
   snapshot/page/final reservation SELECT and preserves both open rows.
2. An old page transaction is held in its tagged actual commit. Reopen occurs,
   the exact native producer requests UoW entry and remains live without an INSERT,
   then the historical page commits, stale credit is denied, and the fresh writer
   commits only after the old writer releases the shared lock.
3. Batch size one commits page one, then an Event holds the loop between pages.
   Reopen/reclose makes the original observation stale; page two and the final
   absence SELECT do not execute, page-one progress persists, and no ledger row is
   created.
4. An actual `AttemptRunner` using the exact Core Guard, coordinator, tracker and
   factory is cancelled while the INSERT-tagged reserve commit executor is held.
   The boundary drain reaches an explicit Event and performs no reservation scan
   until the terminal commit/cancel owner exits. The global budget reconciliation
   then reaches snapshot/final absence and leaves no open reservation.
5. A real `PrivacyPostResponseWorker`, real SQL repository, concrete transport,
   concrete captured/delegated budget adapter and exact native boundary are used.
   Cancelling the global owner while the page commit executor is held leaves the
   named `privacy-effect:budget` task in `_owned_tasks`, live with its original
   scope and retry cache. Reopen/reclose plus commit release permits historical
   row progress but no global count/receipt credit. The explicitly synthetic
   scope-free global audit isolates worker bookkeeping and makes no durable audit
   implementation claim.
6. Exact retained tasks concurrently run all-open reconciliation, expiry and
   turn-identity reconciliation against one ambiguous sent row. Exactly one
   terminalizer accounts for it, one ledger row remains, the unfiltered final
   absence SELECT executes once, and no open reservation remains.

SQL tracing tags and retains actual `UnitOfWork` objects, rather than storing only
reusable integer IDs. All commit gates key off the tagged object's normalized SQL
kind (`reserve`, `snapshot`, `page`, or `final`). Every scheduling assertion uses
a reached `asyncio.Event`; bounded thread waits are deadlock guards only.

## TDD / execution chronology

No accepted production correction was required. The first behavioral run was
GREEN wherever the accepted Tasks 1–5 already implemented the requirement.

- Fresh producer before lock, first run:
  `.venv/bin/pytest -q tests/integration/privacy/test_global_reconciliation_sql_lifetime.py::test_fresh_native_producer_commits_before_scan_lock_and_stale_scan_selects_nothing`
  — `1 passed, 1 warning in 0.48s`.
- Reopen during page commit, first run: `1 failed, 1 warning in 1.18s` because the
  test incorrectly asserted that factory `_active_owner` remained the producer
  after its SQL transaction had committed. The producer intentionally waits at a
  tracker-owned post-reserve gate after UoW close. The assertion was corrected to
  the required `_active_owner is None`; unchanged selector then returned
  `1 passed, 1 warning in 0.50s`. This was a test defect, not RED production
  behavior.
- Between pages, first run: `1 passed, 1 warning in 0.98s`.
- Late actual reserve commit, first run: `1 passed, 1 warning in 0.55s`.
- Late worker reconciliation commit, first run: `1 passed, 1 warning in 0.69s`.
- Concurrent all-open/expiry/identity settlement, first run:
  `1 passed, 1 warning in 0.85s`.
- Initial whole-module run: `6 passed, 1 warning in 3.00s`.

Self-review replaced one `asyncio.sleep(0)` scheduling yield in the late-producer
test with an explicit `budget_proof` reached Event and made the recovery fixture's
idempotency key use its exact receipt ID. The first whole-module run after that
test-only change reported `4 passed, 2 failed, 1 error`: an attempted instance
monkeypatch of the slot-sealed boundary method was read-only, its failed teardown
temporarily left the commit wrapper installed for the next test, and no production
assertion failed. A class-level exact-boundary wrapper corrected the harness. The
late-producer selector returned `1 passed, 1 warning in 0.53s`; the whole module
returned `6 passed, 1 warning in 2.93s`.

Root review then requested three bounded fidelity fixes:

- replace the worker witness's synthetic transport with the concrete
  `PrivacyTransportReconciliationAdapter(native.boundary)`;
- retain actual `UnitOfWork` objects in SQL tags to prevent object-ID reuse;
- create and finally join exact handles for all three concurrent terminalizers.

After those changes, the two affected selectors returned
`2 passed, 1 warning in 1.21s`.

## Final verification

Final covering command:

```text
.venv/bin/pytest -q tests/integration/privacy/test_global_reconciliation_sql_lifetime.py tests/integration/budget/test_closed_operation_sql_drain.py tests/integration/budget/test_provider_operation_budget_drain.py
```

The first post-review invocation exited 0 with
`8 passed, 1 warning in 2.37s`. The final frozen re-verification exited 0 with
`8 passed, 1 warning in 3.96s`.

Final static commands:

```text
.venv/bin/ruff check tests/integration/privacy/test_global_reconciliation_sql_lifetime.py
.venv/bin/ruff format --check tests/integration/privacy/test_global_reconciliation_sql_lifetime.py
```

Exit 0: `All checks passed!` and `1 file already formatted`.

The only observed warning in every pytest invocation was the inherited
`LangChainPendingDeprecationWarning` from
`.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17`
about the future `allowed_objects` default. No task-created warning or stray
runtime output was observed.

## Frozen hash and self-review

```text
4bff71d62fdbb72500eb1087a0f8b6c043526b2d6056f607112317d9395182aa  tests/integration/privacy/test_global_reconciliation_sql_lifetime.py
```

Self-review confirmed exact scope target/observation reuse, original old scope
retention, loop-clock deadlines, native checks inside tagged SQL transactions,
unfiltered final absence, ledger uniqueness, exact Core Guard/factory/tracker
identity for fresh and late producers, concrete worker budget/transport wiring,
and cleanup around every gate. No production defect was found.

## Cleanup and concerns

Every async gate is released in `finally`. All retained scan, producer,
`AttemptRunner`, session cancellation, global worker, worker-owned effect and
three-way terminalizer task handles are gathered by exact identity. Thread commit
gates are unconditionally released before joins. Assertions verify factory
`_active_owner is None` and no worker-owned task remains live where applicable.
All command invocations completed; no tool-provided terminal/session/process
handle remains live. The interrupted pre-verification Ruff command returned
SIGTERM without a tool-provided handle, so there was no handle to poll or kill.

The runtime/Qwen/search/PTT witness module, root connected/regression gates and
independent review remain root/other-partition owned. The separately tracked
historical search cancellation timing risk remains open. This report does not
claim full global privacy or Phase 1 acceptance.

## Review-v1 correction

Status remains `DONE_WITH_CONCERNS`. Root authorized the coherent 886-line local
module after the review-required error-preserving cleanup expanded it beyond the
original approximately 800-line coordination threshold. No support file or shared
ownership was added.

The three Important review findings were test-oracle/cleanup defects, not observed
production defects:

1. The late actual producer witness now forwards the real
   `PrivacyReconciliationBoundary.budget_proof` call and separately signals its
   completion. While the INSERT-tagged reserve commit is blocked, it asserts the
   exact `AttemptRunner` task is the task stored in the native tracker's real
   entry, the proof has not completed, the reconciliation task has not attempted
   `AsyncUnitOfWork.__aenter__`, and reservation snapshot/page/final SQL counts
   remain zero. After release it awaits the producer's exact `CancelledError`,
   then observes `proof_completed` before `scan_enter_attempted` and finally the
   successful budget receipt. This distinguishes tracker drain from merely
   waiting on the SQL writer lock.
2. The cancelled-worker witness now awaits the exact retained
   `privacy-effect:budget` task after releasing the commit gate and requires an
   exact `asyncio.CancelledError`. A normal receipt return now fails at that
   assertion. The old scope, retry cache, zero counters and historical row
   transition assertions remain.
3. `_Cleanup` now preserves the active body exception, deduplicates and records
   unexpected cleanup failures, adds them as notes to a primary failure or raises
   the first cleanup failure when no primary exists. Each of the six witnesses
   starts its cleanup guard outside fixture/native/proof setup, releases every
   gate unconditionally, attempts each exact task group and native close
   independently, performs final exact joins after close, and suppresses only the
   task outcomes explicitly expected by that witness. Producer retirement,
   session cancellation, worker effects and three concurrent terminalizers can no
   longer fail silently or skip later cleanup branches.

Focused correction evidence:

```text
.venv/bin/pytest -q tests/integration/privacy/test_global_reconciliation_sql_lifetime.py::test_cancelled_attempt_reserve_commit_remains_owned_until_global_drain_finishes
```

Exit 0: `1 passed, 1 warning in 0.54s`.

```text
.venv/bin/pytest -q tests/integration/privacy/test_global_reconciliation_sql_lifetime.py::test_cancelled_global_worker_retains_page_commit_owner_and_old_scope
```

The first corrected run exited 0 with `1 passed, 1 warning in 0.58s`. After
tightening the permitted tuple to the exact observed cancellation outcome, the
unchanged selector exited 0 with `1 passed, 1 warning in 0.59s`.

Whole corrected module:

```text
.venv/bin/pytest -q tests/integration/privacy/test_global_reconciliation_sql_lifetime.py
```

Exit 0: `6 passed, 1 warning in 2.16s`.

Corrected module plus both named SQL drain controls:

```text
.venv/bin/pytest -q tests/integration/privacy/test_global_reconciliation_sql_lifetime.py tests/integration/budget/test_closed_operation_sql_drain.py tests/integration/budget/test_provider_operation_budget_drain.py
```

The first corrected covering run exited 0 with `8 passed, 1 warning in 4.12s`.
The final frozen verification exited 0 with `8 passed, 1 warning in 2.76s`.

Ruff check and format-check both exited 0 (`All checks passed!`,
`1 file already formatted`). The sole warning remains the inherited LangGraph
pending-deprecation warning already classified above. No mutation/fault-injection
run was fabricated: failure sensitivity is established by the new causal negative
assertions and error-preserving cleanup paths, while the behavioral runs exercise
the accepted production implementation unchanged.

Final corrected test hash:

```text
971600b79ca93b84ebe9303d1d8bca6acd7687fb1bd3e056e267c328068fc513  tests/integration/privacy/test_global_reconciliation_sql_lifetime.py
```

Every final test/tool invocation completed. All exact test tasks, worker effects,
session cleanup owners, SQL executor gates and tool-provided command handles are
terminal; no live handle remains.
