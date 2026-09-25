# Restart task-factory fallback report — 2026-09-20

## Outcome

Implemented the bounded restart-owned-task fallback in
`apps/core/src/tuntun_core/services/resilience/recovery.py`.

The recovery runner now accepts operation factories, schedules a fresh wrapper through
the configured task factory first, and falls back to a direct loop-bound `asyncio.Task`
only when task construction raises. A rejected wrapper is closed, and the fallback uses
a new wrapper so the recovery operation is not invoked eagerly or reused after rejection.

No public interface changed. The existing timeout, cancellation precedence, detached
observation, ordering, deduplication, retry, and error-safe behavior in `_run_bounded`
was left unchanged. No prepared-expiry, lifecycle lease-gate, owner issuance, provider,
hardware, database, Keychain, deployment, or network code was changed.

## Files

- Modified: `apps/core/src/tuntun_core/services/resilience/recovery.py`
- Modified: `tests/integration/faults/test_disk_and_key_failures.py`
- Added: `.superpowers/sdd/restart-task-factory-report.md`

## RED evidence

Before the production edit:

```sh
.venv/bin/python -m pytest tests/integration/budget/test_expiry_reconciliation.py -k 'cleanup_uses_task_fallback' -q --tb=short
```

Result: **4 failed, 30 deselected, 2 warnings in 10.39s**.

The failures matched the independent audit:

- failed-start cleanup surfaced `startup_turn_recovery_unhealthy` instead of the
  downstream `budget_reconciliation_unhealthy`;
- cancelled-start cleanup timed out waiting for startup work to begin;
- live-start cleanup timed out waiting for the initial drain to begin;
- live-worker cleanup failed during startup with `startup_turn_recovery_unhealthy`.

## GREEN evidence

Exact four-test acceptance command after the edit:

```sh
.venv/bin/python -m pytest tests/integration/budget/test_expiry_reconciliation.py -k 'cleanup_uses_task_fallback' -q --tb=short
```

Result: **4 passed, 30 deselected, 2 warnings in 0.24s**.

Full budget and restart-fault regression files:

```sh
.venv/bin/python -m pytest tests/integration/budget/test_expiry_reconciliation.py tests/integration/faults/test_disk_and_key_failures.py -q --tb=short
```

Result: **53 passed, 2 warnings in 6.89s**.

Focused dual-construction failure and coroutine-warning guard:

```sh
.venv/bin/python -m pytest tests/integration/budget/test_expiry_reconciliation.py -k 'cleanup_task_construction_failure_fails_closed_without_coroutine_warning' -q --tb=short
```

Result: **1 passed, 33 deselected, 2 warnings in 0.28s**.

Static checks:

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/services/resilience/recovery.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/resilience/recovery.py
.venv/bin/mypy --strict apps/core/src/tuntun_core/services/resilience/recovery.py
git diff --check
```

Results:

- Ruff check: `All checks passed!`
- Ruff format: `1 file already formatted`
- Strict mypy: `Success: no issues found in 1 source file`
- Diff check: exit 0

## Self-review

- The healthy configured factory remains the primary path through
  `asyncio.create_task`.
- The operation is called only inside the running wrapper, so rejected primary task
  construction does not invoke it.
- The direct fallback receives a newly created wrapper; it never reuses the rejected
  coroutine.
- Both rejected wrappers are closed on their respective construction failures,
  preserving the no-unawaited-coroutine guarantee.
- The wrapper awaits the operation's declared `Awaitable[None]` return, retaining
  compatibility beyond coroutine-only operations.
- Only the two private call sites, private runner signature/task creation, new private
  helper, and required import changed. The timeout/cancel/detached-observation body is
  byte-for-byte unchanged.
- Existing full-suite healthy-path tests exercise the normal factory path. A focused
  public reconciliation regression now also protects task-factory cancellation
  precedence.

## Warnings and concerns

The passing pytest runs emitted two pre-existing warnings:

- LangGraph `allowed_objects` pending-deprecation warning;
- pytest assertion-rewrite warning for the already imported
  `tests.fixtures.provider_routes` module.

No new runtime warnings or unawaited-coroutine warnings appeared. No implementation
concerns remain within this task's scope. Adjacent prepared-expiry/lifecycle validation
is owned by the controller and is not claimed here.

No files were staged or committed.

## Independent review repair — task-factory cancellation precedence

Independent review identified that the primary task-construction `except
BaseException` handler also sent task-factory `CancelledError` through the direct
fallback. That could execute recovery operations while swallowing cancellation.

### Focused RED

A public `RestartRecovery.reconcile()` regression was added first. Its configured
task factory raises one specific `CancelledError` instance, and the test requires that
same object to remain primary, zero recovery operations to execute, the configured
factory to be restored in `finally`, and no `was never awaited` warning to appear.

```sh
.venv/bin/python -m pytest tests/integration/faults/test_disk_and_key_failures.py -k 'task_factory_cancellation_remains_primary_without_invoking_recovery' -q --tb=short
```

Pre-fix result: **1 failed, 19 deselected, 1 warning in 0.38s**. The diagnostic was
the intended failure: `caught` was `None` rather than the configured factory's exact
`CancelledError`, proving fallback had swallowed cancellation and allowed
reconciliation to return.

### Repair

The primary constructor handler still closes the rejected wrapper on every
`BaseException`. It now immediately re-raises values that are not ordinary
`Exception` instances. Only ordinary construction failures create a fresh wrapper and
attempt the direct loop-bound `Task` fallback. The fallback's own close-and-raise path
and the bounded runner remain unchanged.

### Focused GREEN

```sh
.venv/bin/python -m pytest tests/integration/faults/test_disk_and_key_failures.py -k 'task_factory_cancellation_remains_primary_without_invoking_recovery' -q --tb=short
```

Post-fix result: **1 passed, 19 deselected, 1 warning in 0.14s**.

The passing assertions establish that the exact cancellation instance propagates,
the operation/error-safe event list remains empty, and no unawaited-coroutine warning
is captured.

### Review-repair regression matrix

Original four fallback acceptance cases:

```sh
.venv/bin/python -m pytest tests/integration/budget/test_expiry_reconciliation.py -k 'cleanup_uses_task_fallback' -q --tb=short
```

Result: **4 passed, 30 deselected, 2 warnings in 0.22s**.

Full budget and fault files with the new regression:

```sh
.venv/bin/python -m pytest tests/integration/budget/test_expiry_reconciliation.py tests/integration/faults/test_disk_and_key_failures.py -q --tb=short
```

Result: **54 passed, 2 warnings in 7.49s**.

Static verification covered both changed source/test files where applicable:

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/services/resilience/recovery.py tests/integration/faults/test_disk_and_key_failures.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/resilience/recovery.py tests/integration/faults/test_disk_and_key_failures.py
.venv/bin/mypy --strict apps/core/src/tuntun_core/services/resilience/recovery.py
git diff --check
```

Results:

- Ruff check: `All checks passed!`
- Ruff format: `2 files already formatted`
- Strict mypy: `Success: no issues found in 1 source file`
- Diff check: exit 0

### Repair self-review

- The rejected primary wrapper is closed before any error classification.
- `raise` inside the active handler preserves the original non-`Exception`
  control-flow object and traceback; cancellation is not replaced or wrapped.
- No fallback wrapper is created for cancellation, `SystemExit`, `KeyboardInterrupt`,
  or other non-`Exception` control flow.
- Ordinary task-factory failures still take the previously verified fresh-wrapper
  direct fallback.
- The regression exercises the public reconciliation API with real event-loop task
  factory behavior; it does not weaken or bypass existing acceptance assertions.
- The original timeout, caller-cancellation, detached-observation, retry, ordering,
  error-safe, lease, and prepared-expiry behavior remains untouched.

The same two pre-existing pytest warnings remain. No unawaited-coroutine warning was
captured. The repair is source-frozen for controller adjacent lifecycle validation and
independent re-review; it is not self-classified as accepted.

## Re-review test-quality repair — warning collection reachability

Re-review confirmed the production repair with no Critical or Important findings, but
identified that the test's retained `CancelledError` traceback kept the helper frame
and rejected wrapper reachable through `gc.collect()`. That could allow the
no-unawaited-coroutine assertion to pass even if the wrapper were not closed.

The test now clears `cancellation.__traceback__` after restoring the configured task
factory and before forcing collection. The same exception object remains in `caught`,
so the identity assertion is preserved while the rejected wrapper becomes collectible
inside the warning-capture scope. No production code changed for this repair.

Focused cancellation/warning regression:

```sh
.venv/bin/python -m pytest tests/integration/faults/test_disk_and_key_failures.py -k 'task_factory_cancellation_remains_primary_without_invoking_recovery' -q --tb=short
```

Result: **1 passed, 19 deselected, 1 warning in 0.26s**.

Full budget and fault files:

```sh
.venv/bin/python -m pytest tests/integration/budget/test_expiry_reconciliation.py tests/integration/faults/test_disk_and_key_failures.py -q --tb=short
```

Result: **54 passed, 2 warnings in 6.75s**.

Test-file static verification:

```sh
.venv/bin/ruff check tests/integration/faults/test_disk_and_key_failures.py
.venv/bin/ruff format --check tests/integration/faults/test_disk_and_key_failures.py
git diff --check
```

Results:

- Ruff check: `All checks passed!`
- Ruff format: `1 file already formatted`
- Diff check: exit 0

The only code delta in this re-review round is the test's traceback clear. Production
remains source-frozen. No files were staged or committed.
