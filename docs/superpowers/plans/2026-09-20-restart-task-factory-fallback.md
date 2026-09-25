# Restart task-factory fallback implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make restart recovery retain owned cleanup work when the configured asyncio task factory rejects task creation, restoring the four existing budget lifecycle acceptance tests.

**Architecture:** Pass recovery operation factories into the bounded runner. Schedule a fresh wrapper coroutine through the normal task factory, then use the already established direct loop-bound Task fallback only when construction fails. Keep operation timeout, cancellation precedence, detached exception observation and error-safe latching unchanged.

**Tech Stack:** Python asyncio, existing pytest fault/lifecycle tests. No new dependencies.

**Status:** Completed and independently approved on2026-09-20, uncommitted. Root final246-case lifecycle/fault selection and static checks passed. Evidence: `.superpowers/sdd/restart-task-factory-checkpoint.md`.

## Global Constraints

- Preserve existing dirty work; do not stage or commit.
- Only synthetic asyncio failures and temporary test state. No real provider, hardware, database, Keychain, service activation, network install or deployment.
- Preserve configured healthy task factories; do not unconditionally bypass them.
- Do not reuse a coroutine rejected or closed by task construction, eagerly invoke operations before the owned wrapper runs, or lose timeout/cancellation/detached-task observation.
- Preserve configured operation ordering, concurrent-call deduplication, retry-after-failure, content-free errors and error-safe latching.
- Cancellation or other non-Exception control flow during task construction remains primary: close the rejected wrapper and re-raise it without invoking the operation or attempting fallback. The fallback is for ordinary Exception construction failures only.
- Do not change completed prepared-expiry or budget process-lease gates to accommodate the tests.

### Task 1: Restore owned restart task fallback

**Files:**
- Modify: `apps/core/src/tuntun_core/services/resilience/recovery.py`
- Existing acceptance: `tests/integration/budget/test_expiry_reconciliation.py`
- Test additions if needed: `tests/integration/faults/test_disk_and_key_failures.py`

**Interfaces:** `RecoveryOperation = Callable[[], Awaitable[None]]` remains unchanged. `_run_bounded` is private and changes from accepting an Awaitable to accepting RecoveryOperation. No public contract changes.

- [x] Read `.superpowers/sdd/budget-task-factory-audit.md` and the complete recovery module. The audit's current-tree RED evidence is 4 failed /30 deselected for the command below; run it once before editing for your own recorded baseline.

```sh
.venv/bin/python -m pytest tests/integration/budget/test_expiry_reconciliation.py -k 'cleanup_uses_task_fallback' -q --tb=short
```

- [x] Implement a private owned-task constructor in recovery.py, keeping the healthy factory as the primary path. Use a wrapper so arbitrary Awaitable-returning operations still work and rejected wrapper creation does not invoke the operation. The existing lifecycle helper provides the compatible close/fallback pattern:

```python
from contextlib import suppress

def _spawn_recovery_operation(operation: RecoveryOperation) -> asyncio.Task[None]:
    async def invoke() -> None:
        await operation()

    coroutine = invoke()
    try:
        return asyncio.create_task(coroutine, name="restart-recovery-operation")
    except BaseException as error:
        with suppress(BaseException):
            coroutine.close()
        if not isinstance(error, Exception):
            raise
        fallback = invoke()
        try:
            return asyncio.Task(
                fallback,
                loop=asyncio.get_running_loop(),
                name="restart-recovery-operation",
            )
        except BaseException:
            with suppress(BaseException):
                fallback.close()
            raise
```

- [x] Update only the two private call sites and runner signature/task creation. Leave the runner's timeout/cancellation/observation body unchanged.

```python
await self._run_bounded(operation)
await self._run_bounded(lambda: self._error_safe.enter_error_safe(self._REASON))

async def _run_bounded(self, operation: RecoveryOperation) -> None:
    task = _spawn_recovery_operation(operation)
```

- [x] Rerun the four tests; expected all4 pass. Check that initial-drain errors stay primary, cancellation stays primary, owned startup/worker work is joined, and process leases remain held until their owners finish. Do not weaken these assertions.
- [x] Run both full budget/fault files, which include dual task-construction failure with no unawaited-coroutine warning, retry, bounded hung work, cancellation-suppressing tasks, and detached observation.

```sh
.venv/bin/python -m pytest tests/integration/budget/test_expiry_reconciliation.py tests/integration/faults/test_disk_and_key_failures.py -q --tb=short
.venv/bin/ruff check apps/core/src/tuntun_core/services/resilience/recovery.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/resilience/recovery.py
.venv/bin/mypy --strict apps/core/src/tuntun_core/services/resilience/recovery.py
git diff --check
```

- [x] Add focused coverage only if required to verify the wrapper's healthy-factory and arbitrary-Awaitable compatibility. For new behavior, use test-first; never rely solely on mock call counts or alter existing tests to hide a real failure.
- [x] Self-review and write `.superpowers/sdd/restart-task-factory-report.md` with RED/GREEN command evidence, files, warnings and concerns. Do not commit. Controller generates an isolated review packet, obtains independent spec/quality review, and verifies adjacent expiry/lifecycle tests before acceptance.
