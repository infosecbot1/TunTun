# Budget task-factory fallback audit — 2026-09-20

## Outcome

The four documented `cleanup_uses_task_fallback` failures have one shared cause,
before prepared-expiry cleanup or the new lease-release gate runs:
`RestartRecovery._run_bounded()` submits each already-created recovery coroutine
through `asyncio.ensure_future()`. `ensure_future()` delegates coroutine scheduling to
the event loop, so the tests' rejecting loop task factory prevents every restart
recovery operation from starting. The supervisor therefore never reaches the initial
budget drain, the periodic worker, or the cleanup paths that the four tests are meant
to exercise.

This is not a prepared-expiry regression. The current lifecycle diff adds the
`before_lease_release` gate and formatting only; it does not change the scheduling
site that fails. The lifecycle report's isolated HEAD reproduction is therefore
consistent with the current-tree reproduction below.

## Reproduction

Working directory:

`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`

Command run against the current tree:

```sh
.venv/bin/python -m pytest tests/integration/budget/test_expiry_reconciliation.py -k 'cleanup_uses_task_fallback' -q --tb=short
```

Result: **4 failed, 30 deselected, 2 warnings in 10.33s**.

- `test_failed_start_cleanup_uses_task_fallback_and_releases_process_lease` receives
  `startup_turn_recovery_unhealthy`, not the expected downstream
  `budget_reconciliation_unhealthy` from the synthetic initial-drain failure.
- `test_cancelled_start_cleanup_uses_task_fallback_and_observes_startup_work`
  times out waiting for `reachy.started`.
- `test_stop_cleanup_uses_task_fallback_to_join_live_start_before_lease_release`
  times out waiting for `initial_drain_started`.
- `test_stop_cleanup_uses_task_fallback_to_join_live_worker_before_lease_release`
  fails during `supervisor.start()` with `startup_turn_recovery_unhealthy`.

Warnings were the already documented upstream LangGraph pending-deprecation warning
and pytest import-rewrite warning for `tests.fixtures.provider_routes`.

Other read-only commands used:

```sh
sed -n '1,260p' .superpowers/sdd/prepared-expiry-lifecycle-report.md
sed -n '1,260p' .superpowers/sdd/prepared-expiry-checkpoint.md
git status --short
git log -8 --oneline --decorate
rg -n "cleanup_uses_task_fallback|task_factory|startup_turn_recovery_unhealthy|create_task" tests/integration/budget/test_expiry_reconciliation.py apps/core/src/tuntun_core/bootstrap/lifecycle.py tests/unit/auth/test_prepared_expiry_lifecycle.py
git diff -- apps/core/src/tuntun_core/bootstrap/lifecycle.py
git show HEAD:apps/core/src/tuntun_core/bootstrap/lifecycle.py
git diff --check
```

`git diff --check` passed before this report was added. No production file, test,
staging area, or commit was changed by this audit.

## Exact causal chain

1. `StartupTurnRecovery.recover_before_ready()` calls
   `restart_recovery.reconcile()` at
   `apps/core/src/tuntun_core/bootstrap/lifecycle.py:277-292`.
2. `RestartRecovery._run_once_locked()` eagerly creates each operation awaitable and
   passes it to `_run_bounded()` at
   `apps/core/src/tuntun_core/services/resilience/recovery.py:112-139`.
3. `_run_bounded()` calls `asyncio.ensure_future(awaitable)` at
   `apps/core/src/tuntun_core/services/resilience/recovery.py:147-160`.
   For a coroutine, `ensure_future()` calls `loop.create_task()`, which invokes the
   installed `_RejectingTaskFactory` and raises
   `RuntimeError("synthetic_create_task_rejected")`.
4. `_run_once_locked()` treats that task-construction failure as an operation
   failure. None of the operation bodies run. It marks all four restart steps, then
   the error-safe latch, failed and raises `RestartRecoveryError`.
5. `StartupTurnRecovery` converts that into
   `RuntimeError("startup_turn_recovery_unhealthy")`, so the budget supervisor stops
   before its intended startup/drain/worker/cleanup transition.

The working fallback is already present at
`apps/core/src/tuntun_core/bootstrap/lifecycle.py:170-191`:
`StartupTurnRecovery._spawn_owned()` tries `asyncio.create_task()`, closes that
coroutine when construction fails, creates a fresh coroutine, and uses a direct
loop-bound `asyncio.Task`. That helper protects global-safety work, the budget worker,
and both cleanup owners at lifecycle lines 193-223, 370-384, 419-430, and 518-540.
It cannot protect the earlier `ensure_future()` call inside `RestartRecovery`.

## Smallest real fix

Confine the repair to
`apps/core/src/tuntun_core/services/resilience/recovery.py`:

1. Change `_run_bounded` to accept a `RecoveryOperation` factory, not an already
   created awaitable. Pass `operation` at line 118 and a lambda for the error-safe
   operation at line 130.
2. Create a small owned-task helper local to this module. It should:
   - wrap `await operation()` in a coroutine so every supported `Awaitable[None]`
     remains valid;
   - first use `asyncio.create_task()` so a healthy configured loop task factory is
     still honored;
   - on any task-construction failure, close that wrapper coroutine, create a fresh
     wrapper coroutine, and construct a direct loop-bound `asyncio.Task`;
   - if the direct constructor also fails, close the fresh coroutine and re-raise.
3. Leave `_run_bounded`'s existing timeout, cancellation, detached-observation, and
   exception semantics unchanged.

Passing the operation factory is necessary: Python 3.12 `asyncio.ensure_future()`
closes a coroutine when `loop.create_task()` raises `RuntimeError`, so the same
coroutine cannot safely be reused for a fallback. A direct-`Task`-only rewrite would
be smaller in lines but would bypass a healthy configured task factory unconditionally;
the primary-then-fallback pattern matches the established ownership behavior in
`StartupTurnRecovery` and preserves normal loop instrumentation.

No change is needed in prepared-expiry composition, the lease-release gate,
`BudgetReconciliationSupervisor`, or the four existing regression tests.

## Acceptance criteria

The bounded repair is accepted when all of the following hold:

1. The exact four-test command above reports **4 passed**. In particular:
   - the synthetic initial-drain failure remains the primary budget error and the
     process lease becomes reacquirable;
   - cancellation remains primary, startup-owned work finishes, and the lease is not
     released early;
   - stop joins a live initial drain before lease release;
   - stop joins a live periodic worker before lease release.
2. `test_cleanup_task_construction_failure_fails_closed_without_coroutine_warning`
   still passes, proving that failure of both the configured factory and direct task
   constructor fails closed without `was never awaited` warnings or lease release.
3. `tests/integration/faults/test_disk_and_key_failures.py` remains green, preserving
   restart recovery ordering, bounded timeout, cancellation precedence, retry,
   error-safe latching, and detached-task observation.
4. Ruff check/format and strict mypy pass for
   `apps/core/src/tuntun_core/services/resilience/recovery.py`; `git diff --check`
   passes. No unrelated lifecycle, prepared-expiry, auth, owner-passkey, provider,
   hardware, database, or test changes are included.

## Bounded next task

Implement the fresh-operation task-factory fallback only in `recovery.py`, run the
four regression tests first, then the one construction-failure test and the existing
restart-recovery integration file, and record RED/GREEN evidence. Do not alter the
prepared-expiry gate or relaunch the completed expiry task.

This task uses synthetic asyncio failures and temporary test state only; it requires
no real database, secret, Keychain, provider, hardware, network, install, deployment,
staging, or commit action.
