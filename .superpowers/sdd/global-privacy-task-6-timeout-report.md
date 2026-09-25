# Task 6 bounded historical timeout-containment witness — 2026-09-21

## Outcome

The new connected selector
`test_receipt_langgraph_sql_timeout_retains_ownership_until_terminal` passes on
the unchanged runtime. It intentionally crosses the production 1.0-second
tracked-task join deadline while the first real cleanup SQL query remains held
inside the SQLCipher executor. After the real timeout result, the test proves
that publication/admission stay closed, reconciliation has not started, and the
actual independent cleanup owner still owns both the privacy-operation lease and
the SQL transaction/lock. It then releases the SQL gate, observes both required
route-lifecycle closes, joins every retained handle, proves cleanup and citation
revocation, and only then shuts down the UOW factory.

This is evidence of **bounded safety containment with unresolved
availability/latency risk** for the injected delayed-SQL branch. It does not
explain or repair the historical natural timeout and does not change the HOLD or
FullPhase1 acceptance decision, which remain with root/reviewer.

## Scope and changes

- Added only
  `tests/integration/search/test_search_timeout_ownership.py` and this report.
- Reused the actual `receipt-langgraph` fixture and helpers from
  `tests/integration/search/test_search_operation_engine_handoff.py`; no harness
  copy was introduced.
- No production source, accepted test/support file, default timeout, dependency,
  Git state, live system, network, process, credential, or installed database was
  changed or accessed.
- The test uses the existing private synthetic SQLCipher database and existing
  `.venv` only.

## TDD and command evidence

The first pytest invocation did not reach behavior: pytest reported a setup
ERROR because importing the accepted `harness` fixture does not automatically
import that source module's `pytest_plugins`. The narrow correction was to expose
the accepted module's existing plugin tuple in the new module. This was fixture
wiring, not a manufactured behavioral RED.

1. Initial selector invocation:

   ```text
   .venv/bin/python -m pytest -q tests/integration/search/test_search_timeout_ownership.py::test_receipt_langgraph_sql_timeout_retains_ownership_until_terminal
   ERROR: fixture 'route_uow_factory' not found
   1 warning, 1 error in 0.72s
   ```

2. First behavioral execution after the fixture-only correction:

   ```text
   .venv/bin/python -m pytest -q tests/integration/search/test_search_timeout_ownership.py::test_receipt_langgraph_sql_timeout_retains_ownership_until_terminal
   1 passed, 1 warning in 1.74s
   ```

   This is the honest first behavioral GREEN for unchanged runtime behavior.

3. Focused execution after final cleanup assertions:

   ```text
   .venv/bin/python -m pytest -q tests/integration/search/test_search_timeout_ownership.py::test_receipt_langgraph_sql_timeout_retains_ownership_until_terminal
   1 passed, 1 warning in 1.47s
   ```

4. Final static and covering verification:

   ```text
   .venv/bin/ruff check tests/integration/search/test_search_timeout_ownership.py
   All checks passed!

   .venv/bin/ruff format --check tests/integration/search/test_search_timeout_ownership.py
   1 file already formatted

   .venv/bin/python -m pytest -q tests/integration/search/test_search_timeout_ownership.py tests/integration/search/test_search_operation_engine_handoff.py
   16 passed, 1 warning in 6.88s
   ```

The only warning on every pytest run was the existing
`LangChainPendingDeprecationWarning` from
`.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17`
about the future `allowed_objects` default. There were no test cleanup warnings,
unraisable exceptions, pending-task warnings, or teardown errors.

## Connected witness evidence

All line references below are to the frozen witness unless another file is
named.

### Real receipt/LangGraph path and exact handles

- Lines 17–20 import the accepted module, reuse its `harness`, and reuse its
  fixture plugin tuple. Line 132 starts the accepted `langgraph` composition.
- Lines 53–55 gate the real receipt writer; lines 138–141 prove the actual
  reasoner/citation path was reached and that the citation was inspectable before
  cancellation.
- Lines 57–85 forward the real coordinator registration, manager cancellation
  operation, coordinator-owned task factory, handoff cleanup request, and route
  lifecycle close while retaining the exact returned tasks/owners.
- Lines 112–120 forward `AsyncUnitOfWork._call` and retain the exact asyncio task
  that owns the gated executor call. This is handle capture at creation/use
  boundaries, not task/process discovery.

### Actual SQL gate retained after the unchanged timeout

- Lines 91–110 wrap only the first `run_sync` after receipt is reached. The
  wrapped synchronous operation executes in the existing SQLCipher executor,
  sets `sql_entered` from that worker, waits on a thread `Event`, and then forwards
  the original real SQL operation unchanged.
- Lines 142 and 147–166 assert the coordinator deadline is exactly `1.0`, arm the
  gate only after receipt, observe actual SQL entry, retain the cleanup and SQL
  call owners, and await the real
  `turn_safety_blocked:tracked_task_restart_required` result without releasing
  the SQL gate.
- Lines 168–196 run while that gate is still closed. They assert the recorded
  `tracked_tasks:timeout`, `SAFETY_BLOCKED`, no process-restart latch, same active
  coordinator turn and same manager admission, rejected results/context and new
  admission, no budget reconciliation request, live exact cleanup/SQL owners,
  SQL lock and factory ownership by that cleanup owner, tracker ownership of the
  same owner, retained conversation registration/background ownership, active
  LangGraph engine state, no public result, and no completed route close.

The live descendant proof does not depend on the conversation ancestor staying
pending in principle: the separately captured cleanup owner is independently
identified as the handoff cleanup task, the tracker execution owner, and the
factory transaction owner, while its exact SQL child task is also non-terminal.
The current unchanged implementation additionally retained the conversation in
the coordinator task/background sets during this observation.

### Cleanup, fencing, accounting, and shutdown

- Lines 197–211 release both gates unconditionally and gather the exact public
  run, conversation, handoff cleanup, SQL-call, manager cancellation, coordinator
  barrier/safety/join tasks, and external cancellation handle under a bounded
  diagnostic wait.
- Lines 213–233 prove no completed/cited answer escaped, exactly two forwarded
  real route-lifecycle closes reached terminality, receipt and handoff cleanup
  reached terminal state, citation inspection was revoked, reconciliation never
  began, the turn remained safety blocked with the same admission, every captured
  owner was terminal, the operation tracker was empty, and SQL transaction
  ownership/lock were released.
- Lines 235–238 call factory shutdown only after those path assertions and prove
  its exact shutdown task and factory are terminal/closed.

Relevant unchanged source behavior corroborated by this connected execution:

- `apps/core/src/tuntun_core/services/sessions/turn_coordinator.py:275` defines
  the production 1.0-second tracked join; `:885–906` retains and re-cancels
  pending tasks; `:745–773` prevents operation drain/reconciliation when the join
  is non-empty; `:984–999` latches `SAFETY_BLOCKED` instead of releasing.
- `turn_coordinator.py:481–485` rejects results outside `ACTIVE`, and
  `apps/core/src/tuntun_core/services/sessions/manager.py:327–348` retains manager
  finalization ownership until coordinator release.
- `apps/core/src/tuntun_core/services/search/operation_handoff.py:224–248`
  creates the independent cleanup owner, `:264–304` joins it despite waiter
  cancellation, and `:306–342` owns both route/citation cleanup and finishes the
  lease only afterward.
- `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:147–192`
  defers cancellation until the executor call is terminal, `:258–300` releases
  SQL/lock ownership only after close, and `:644–672` makes factory shutdown wait
  for the transaction lock and executor.

## Qualification boundary

This witness bounds the selected delayed-cleanup failure mode: a real
receipt/LangGraph cancellation that misses the tracked-task deadline because the
first cleanup SQL call is delayed does not release session admission, reopen
result publication, start coordinator accounting, lose the cleanup/SQL owner,
or emit a successful cited answer. Once the finite injected delay is released,
the actual path closes twice, revokes citation access, drains all retained
handles, releases SQL ownership, and shuts down terminally.

It does **not**:

- identify the cause of historical root-final-v3 or provide its missing trace;
- estimate natural timeout frequency or establish a worst-case cleanup latency;
- prove cleanup under a permanent SQL/worker stall;
- prove reliable completion within one second;
- restore the historical 374/374 result;
- change runtime recovery policy or exercise owner recovery (the test correctly
  leaves the timed-out turn safety blocked after all delayed work becomes
  terminal); or
- lift any unrelated acceptance hold or complete FullPhase1.

## Frozen artifact

Final SHA-256 of
`tests/integration/search/test_search_timeout_ownership.py`:

```text
726b454cc0a25e0c4ca326bcb4c463edf4681017f9ef918304eb16f04d938b94
```

At freeze, all command invocations had terminal exit results and all
test-captured runtime handles were terminal. No external process handle was
created.

## I1 review follow-up — 2026-09-21

Review file `global-privacy-task-6-timeout-review-v1.md` identified one
assertion blind spot: the route-close observer recorded terminal exits in a
`finally` block, so a failing second route close could satisfy the two-terminal
close assertion. The review explicitly classified this as an assertion gap, not
an observed production failure. The accepted source check showed that LangGraph
can retain such a second-close error as `controlled_search_close_failed` while
the public workflow still returns a non-completed result.

The witness now maintains three separate ledgers:

- every actual lifecycle invocation and its exact owner;
- successful normal returns only; and
- raised `BaseException` instances with their exact owner, while re-raising the
  original error.

In the normal witness variant, both actual route-lifecycle invocations must be
present in the successful-return ledger, the error ledger must be empty, and the
LangGraph engine cleanup reason list must be empty
(`test_search_timeout_ownership.py:230–247`). The expected consequence of the
intentional coordinator timeout is asserted separately on the public wrapper as
exactly `coordinator_cancel_barrier_failed` (`:248`); it is not treated as an
unexpected engine close failure.

A bounded failure-sensitivity variant uses the same real receipt/LangGraph and
first-close SQL-timeout path, but raises
`injected_second_route_close_failure` on the second actual lifecycle invocation
before forwarding into its SQL body (`:23–30`, `:85–100`). It proves that only
the first close is recorded successful, the second exact owner/error is
preserved, and the engine records exactly `controlled_search_close_failed`
(`:236–243`). Both variants retain the unconditional Event release and exact
handle gathering at `:214–228`; both assert terminal owners, empty operation
tracker, released SQL lock/owner, and terminal factory shutdown at `:256–268`.

### Follow-up execution chronology

No production RED was created or claimed. The first execution of the amended
test was GREEN for both unchanged-runtime success and deliberate
failure-sensitivity variants:

```text
.venv/bin/python -m pytest -q tests/integration/search/test_search_timeout_ownership.py::test_receipt_langgraph_sql_timeout_retains_ownership_until_terminal
2 passed, 1 warning in 2.64s
```

Static checks after the I1 change:

```text
.venv/bin/ruff check tests/integration/search/test_search_timeout_ownership.py
All checks passed!

.venv/bin/ruff format --check tests/integration/search/test_search_timeout_ownership.py
1 file already formatted
```

Required amended module plus accepted engine-handoff covering run:

```text
.venv/bin/python -m pytest -q tests/integration/search/test_search_timeout_ownership.py tests/integration/search/test_search_operation_engine_handoff.py
17 passed, 1 warning in 9.66s
```

The sole warning remained the already disclosed dependency
`LangChainPendingDeprecationWarning`; the runs emitted no pending-task,
unraisable-exception, cleanup, or teardown warning. Both parametrized variants
completed their unconditional cleanup, every captured conversation, cleanup,
SQL-call, manager-cancel, coordinator-owned, external-cancel, and public-run
handle was terminal, the SQL transaction lock/owner were released, and the UOW
factory shutdown task was terminal before each test returned.

### Follow-up hashes and qualification

The v1 reviewed test hash was:

```text
726b454cc0a25e0c4ca326bcb4c463edf4681017f9ef918304eb16f04d938b94
```

The I1-amended final test hash is:

```text
82fa2e52d2c044d9bad30b84534eb741d4810454a2335747887cdd9a41671ada
```

This follow-up closes I1 for the successful two-close assertion and demonstrates
its bounded sensitivity to a second-close failure before SQL. It does not change
the earlier qualification boundary: historical natural cause/frequency/latency,
permanent-stall cleanup, one-second availability, owner recovery, FullPhase1,
and every unrelated acceptance hold remain unresolved.
