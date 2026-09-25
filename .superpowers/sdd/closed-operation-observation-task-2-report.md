# Closed operation observation — Task 2 report

## Status

Implemented the real late-SQL-producer integration witness in
`tests/integration/budget/test_closed_operation_sql_drain.py`. No production source,
timeout, dependency, Git state, installed database, credential, provider, transport, or
robot operation was changed or used.

The witness uses the migrated temporary SQLCipher fixture and the actual
`BudgetGuard`, `TurnCoordinator`, `SessionManager`, `AttemptRunner`, native
`PrivacyAuthorityStore`, `PrivacyOperationTracker`, and `UnitOfWork.commit`. The
coordinator uses all production timeout defaults. The `RecordingRouteAuthorizer` is the
only route-authorization seam, and its patched invocation raises immediately; the
provider invocation does the same.

## TDD / first-run chronology

Task 1's exact frozen API was already present before this test could execute, so this
integration test has no fabricated missing-API RED. Its first execution was a real RED
caused by the new test helper returning a live SQLAlchemy `Row` across the async UoW
worker boundary:

```text
.venv/bin/pytest -q tests/integration/budget/test_closed_operation_sql_drain.py
```

Result: `1 failed, 1 warning in 0.89s`. The failure was
`_RejectedDeferredResult: unit-of-work operations must return a synchronous data value`
at `_reservation_for_request`; all preceding SQL-gate, cancellation, and pending-proof
assertions had passed. This was a test-harness defect, not a Task 1 behavioral RED.

The helper was corrected to convert the two selected values to immutable strings inside
the worker. The first corrected focused run was:

```text
.venv/bin/pytest -q tests/integration/budget/test_closed_operation_sql_drain.py
```

Result: `1 passed, 1 warning in 0.65s`.

After root review requested a shared private waiter helper, Task 1 changed internally
without changing the five frozen signatures. Task 1 then confirmed its final source
freeze. The final gates and hashes below were refreshed after that confirmation.

## Witness assertions

- The real session opens under an opened synthetic native authority, and the same exact
  tracker is supplied to coordinator and runner.
- The runner task is deliberately not registered with the coordinator; its only relevant
  coverage is the runner's actual lexical operation lease.
- The first real SQL commit is held in the factory's worker thread. After native close,
  the exact `state_snapshot()` is observed, runner cancellation is requested, and the
  proof waiter's first action sets a causality event.
- At that event the commit gate remains held, both runner and proof waiter are pending,
  and coordinator tracked attempts are empty. Thus neither an enclosing tracked task nor
  a recorded reservation supplies the proof obligation.
- Releasing the SQL gate commits the reservation, runner cancellation completes, the
  lexical lease terminates, and only then does the closed-operation proof complete.
- Lookup by the real request ID finds one reservation in
  `reserved/not_claimed` with gateway ordering version `1`, no reconciled timestamp,
  exact canonical `BudgetTurnBindingV1`, zero provider calls, and zero ledger rows.
  Neither authorization nor provider invocation was reached.
- Existing `sessions.cancel(turn, "privacy")` releases/finishes the orphan with no
  provider call or ledger row. A repeated direct `guard.reconcile_turn` returns `()`,
  durable state is unchanged, and the same proof remains current after session
  retirement.

## Final verification after Task 1 freeze

Required covering command:

```text
.venv/bin/pytest -q tests/integration/budget/test_closed_operation_sql_drain.py tests/integration/budget/test_provider_operation_budget_drain.py tests/integration/budget/test_turn_cancellation_drain.py --junitxml=.superpowers/sdd/closed-operation-observation-task-2-covering.xml
```

Result: `3 passed, 1 warning in 2.11s`; exit 0. The sole warning is the existing
`LangChainPendingDeprecationWarning` emitted by installed `langgraph`.

Static gates:

```text
.venv/bin/ruff check tests/integration/budget/test_closed_operation_sql_drain.py
All checks passed!

.venv/bin/ruff format --check tests/integration/budget/test_closed_operation_sql_drain.py
1 file already formatted
```

Both exited 0.

SHA-256 values taken after the final covering run:

```text
d62a97eee0859adc3a954ba660149305aa861087fcf5a54c4d5ebca40fdf4a7a  tests/integration/budget/test_closed_operation_sql_drain.py
d3c51a0cccee85416a479aab6256eb7bfbaf7f021aec91a85abb1ac3a221de9d  apps/core/src/tuntun_core/services/privacy/operation_lifetime.py
d9f9856e89ec0d05a1ce17ff0ec932253e912c4ccd5fe7f8a8e464df2e604e4d  .superpowers/sdd/closed-operation-observation-task-2-covering.xml
```

## Handle states and cleanup

- At the causal hold assertion: `allow_commit` unset, real SQL commit blocked, runner
  pending, proof waiter pending, and `tracked_attempts == frozenset()`.
- At normal completion: runner cancelled and joined; proof waiter done, not cancelled,
  and joined; session cancellation awaited; `sessions.active is None`; proof current.
- The `finally` block always releases the threading gate, cancels a still-live runner,
  joins every started runner/proof task with a bounded test timeout, and cancels any
  remaining active session. The fixture subsequently closes its actual async UoW factory
  and worker executor.

## Self-review and review handoff

The test changes only the assigned new integration file. The report changes only this
assigned report. The JUnit XML is the required generated gate artifact. No source edit,
Git write, install, live I/O, provider call, credential access, installed database, or
timeout extension occurred.

Self-review found no remaining task-local defect. Root was notified after Task 1 freeze
to arrange the separately owned spec/quality review, as required by the task brief; no
subagent was dispatched from Task 2.

## Review v1 correction — unconditional terminal cleanup

The independent review at
`.superpowers/sdd/closed-operation-observation-task-2-review-v1.md` found one P2 in the
test harness. The original linear `finally` allowed a timeout from the bounded
runner/proof gather to skip session cleanup. It also bounded a direct
`SessionManager.cancel` await even though the manager shields its internally spawned
owner, so an outer timeout could stop observing that owner while it remained live. This
supersedes the earlier self-review statement above for the pre-correction test hash.

There was no fabricated behavioral RED for the production proof and no extracted
cleanup helper requiring a separate fake-production-proof test. The defect was a direct,
review-confirmed control-flow reachability failure in the test's `finally` block. The
test-only correction:

- observes and retains every actual `session_cancel:*` owner returned by the real
  manager's unchanged `_spawn_operation` implementation;
- releases the SQL thread gate and requests runner cancellation first;
- records a bounded explicit-task join failure, then rejoins the runner/proof handles
  before proceeding;
- runs session cleanup as an independent phase even if the earlier join failed;
- shields and retains the public session-cleanup waiter, then rejoins that waiter and
  every retained actual cancellation owner after a timeout or other failure; and
- accumulates cleanup failures. If the witness already has a primary exception, cleanup
  failures are attached as notes and do not replace it; otherwise the first cleanup
  failure is raised with later failures attached.

No production API or timeout changed. The normal focused control after the correction
was:

```text
.venv/bin/pytest -q tests/integration/budget/test_closed_operation_sql_drain.py
```

Result: `1 passed, 1 warning in 0.92s`; exit 0.

The required covering command was then rerun unchanged:

```text
.venv/bin/pytest -q tests/integration/budget/test_closed_operation_sql_drain.py tests/integration/budget/test_provider_operation_budget_drain.py tests/integration/budget/test_turn_cancellation_drain.py --junitxml=.superpowers/sdd/closed-operation-observation-task-2-covering.xml
```

Result: `3 passed, 1 warning in 1.69s`; exit 0. The sole warning remains the existing
installed `langgraph` deprecation warning.

Fresh static results:

```text
.venv/bin/ruff check tests/integration/budget/test_closed_operation_sql_drain.py
All checks passed!

.venv/bin/ruff format --check tests/integration/budget/test_closed_operation_sql_drain.py
1 file already formatted
```

Both exited 0. Fresh SHA-256 values:

```text
34041dee34b7b970aed4bb89bb3b3673e7277a13f149b2c25c3e75ec0f9ceafe  tests/integration/budget/test_closed_operation_sql_drain.py
d3c51a0cccee85416a479aab6256eb7bfbaf7f021aec91a85abb1ac3a221de9d  apps/core/src/tuntun_core/services/privacy/operation_lifetime.py
0b8f8b5cba1986e83914102b7481194a12bc5f66dfb37898e6c1feee1973e1fa  .superpowers/sdd/closed-operation-observation-task-2-covering.xml
ea4d50f40787da6489f03dc30f0eb742d6f2ec1b805c5cded5fdfd689ffffe4e  .superpowers/sdd/closed-operation-observation-task-2-review-v1.md
```

At final cleanup exit, the runner and proof task have both been observed terminal. Any
public session-cleanup waiter has been observed terminal, every real retained manager
cancellation owner has been explicitly gathered, and the real session is retired on the
normal path. No task discovery, process enumeration, new task owner, live I/O, or
production change was introduced.
