# SSH Wake Bridge Report

## Summary

- Added `tuntun_core.adapters.reachy.ssh_wake.SshWakeBridge`, a one-shot Core receiver for `RUN_WAKE`.
- The bridge spawns the pinned `SshForcedCommandProcess`, requires an active `reachy_local` target, dispatches `RUN_WAKE` with an empty payload and current state generation, validates the ready response through the existing dispatch contract, drains exactly one post-ready wake handoff frame, requires EOF on the subprocess stdout, closes/reaps the process, and requires return code `0`.
- Added `SshForcedCommandProcess.read_post_dispatch_stdout_at_most()` so buffered stdout can be drained after process exit without reopening normal read/write operations.
- Failure paths raise content-free `SshWakeBridgeError`; cancellation propagates after cleanup.

## Tests Added

- `tests/unit/poc/test_ssh_wake.py`
  - happy path with local fake dispatcher stream after `RUN_WAKE` ready
  - byte-fragmented handoff success
  - truncation, zero-progress, trailing byte, oversize, malformed frame, and mismatched generation rejection
  - nonzero exit after valid capture rejection
  - inactive/wrong-mode target, invalid timeouts, duplicate receive, repeated close, cancellation cleanup, and private-content redaction
- `tests/unit/poc/test_ssh_forced.py`
  - post-dispatch stdout drain succeeds after process exit while normal reads remain closed

## Verification

- `.venv/bin/python -m pytest tests/unit/poc/test_wake_handoff_receiver.py tests/unit/poc/test_ssh_wake.py tests/unit/poc/test_ssh_forced.py tests/unit/poc/test_ssh_ptt.py -q`
- `.venv/bin/python -m pytest tests/integration/test_wake_handoff_contract.py -q`
- `.venv/bin/python -m ruff format --check apps/core/src/tuntun_core/adapters/reachy/ssh_wake.py apps/core/src/tuntun_core/adapters/reachy/ssh_forced.py tests/unit/poc/test_ssh_wake.py tests/unit/poc/test_ssh_forced.py`
- `.venv/bin/python -m ruff check apps/core/src/tuntun_core/adapters/reachy/ssh_wake.py apps/core/src/tuntun_core/adapters/reachy/ssh_forced.py tests/unit/poc/test_ssh_wake.py tests/unit/poc/test_ssh_forced.py`
- `.venv/bin/python -m mypy apps/core/src/tuntun_core/adapters/reachy/ssh_wake.py apps/core/src/tuntun_core/adapters/reachy/ssh_forced.py tests/unit/poc/test_ssh_wake.py tests/unit/poc/test_ssh_forced.py --strict`
- `.venv/bin/python -m py_compile apps/core/src/tuntun_core/adapters/reachy/ssh_wake.py apps/core/src/tuntun_core/adapters/reachy/ssh_forced.py tests/unit/poc/test_ssh_wake.py tests/unit/poc/test_ssh_forced.py`
- `git diff --check`

## Concerns

- I did not wire `SshWakeBridge` into a higher-level runtime/composition because this slice requested the production Core receiver/adapter and there was no existing Core wake composition surface to update narrowly.
- The worktree contains unrelated pre-existing dirty files outside this slice; they were left untouched and are not part of the intended commit.

## Review Fix: 8123d66 P1 Cleanup Cancellation

### Summary

- Moved forced-process cleanup ownership into `SshForcedCommandProcess.close()` via one retained `_close_task`.
- `close()` now coalesces all callers onto the same shielded cleanup task, preserves caller cancellation, and keeps the task observed even when callers cancel.
- Logical closed state is set when owned cleanup starts so concurrent dispatch/read/write remain fail-closed during teardown.
- `SshWakeBridge` cleanup timeout now covers the forced close worst-case budget instead of timing out earlier than forced close can complete.

### Regression Coverage

- `test_cancelled_close_keeps_forced_cleanup_retryable_and_observed`
  - reproduces caller cancellation while the raw process has `returncode is None`
  - verifies logical closed state is true during unreaped cleanup
  - verifies the raw wait is not cancelled by caller cancellation
  - verifies a subsequent close coalesces onto the retained cleanup and completes
- `test_forced_close_observer_suppresses_base_exception_results`
  - verifies retained-task observer callbacks cannot leak private/control-flow `BaseException`
- `test_wake_bridge_cleanup_timeout_covers_forced_close_budget`
  - guards the bridge cleanup timeout against falling below forced close's documented wait budget

### Verification

- `.venv/bin/python -m pytest tests/unit/poc/test_wake_handoff_receiver.py tests/unit/poc/test_ssh_wake.py tests/unit/poc/test_ssh_forced.py tests/unit/poc/test_ssh_ptt.py -q` → `66 passed`
- `.venv/bin/python -m pytest tests/integration/test_wake_handoff_contract.py -q` → `1 passed`
- `.venv/bin/python -m ruff format --check apps/core/src/tuntun_core/adapters/reachy/ssh_wake.py apps/core/src/tuntun_core/adapters/reachy/ssh_forced.py tests/unit/poc/test_ssh_wake.py tests/unit/poc/test_ssh_forced.py`
- `.venv/bin/python -m ruff check apps/core/src/tuntun_core/adapters/reachy/ssh_wake.py apps/core/src/tuntun_core/adapters/reachy/ssh_forced.py tests/unit/poc/test_ssh_wake.py tests/unit/poc/test_ssh_forced.py`
- `.venv/bin/python -m mypy apps/core/src/tuntun_core/adapters/reachy/ssh_wake.py apps/core/src/tuntun_core/adapters/reachy/ssh_forced.py tests/unit/poc/test_ssh_wake.py tests/unit/poc/test_ssh_forced.py --strict`
- `.venv/bin/python -m py_compile apps/core/src/tuntun_core/adapters/reachy/ssh_wake.py apps/core/src/tuntun_core/adapters/reachy/ssh_forced.py tests/unit/poc/test_ssh_wake.py tests/unit/poc/test_ssh_forced.py`
- `git diff --check`

## Review Fix: Post-dispatch Read/Close Race

### Summary

- Closed the scheduling window where `read_post_dispatch_stdout_at_most()` could drain bytes after `close()` had published an owned cleanup task but before `_close_once()` had run.
- Added a shared closed-or-closing predicate so normal operations and the post-dispatch drain fail with `CLOSED` as soon as `_close_task` exists, while preserving the intended buffered drain after raw process exit and before close begins.
- Hardened `_close_once()` so arbitrary `BaseException` from stderr drain is captured, lease/state cleanup still runs, `_close_task` is cleared, and the original fatal/control-flow exception semantics are preserved for the caller.
- The fatal-drain regression uses a local `PrivateCloseBaseError(BaseException)`, not `SystemExit`, to avoid asyncio's special top-level `SystemExit` handling while still proving fatal `BaseException` propagation after cleanup.

### Regression Coverage

- `test_post_dispatch_stdout_read_rejects_published_close_task_window`
  - deterministically publishes `_close_task` while `_closed` is still false
  - verifies post-dispatch stdout reads raise `SshBridgeErrorCode.CLOSED`
  - verifies the intentional buffered-drain behavior remains covered separately by `test_post_dispatch_stdout_read_drains_buffer_after_process_exit`
- `test_close_releases_lease_state_when_stderr_drain_raises_base_exception`
  - forces `_finish_stderr_drain()` to raise a private fatal `BaseException`
  - verifies close re-raises that fatal exception only after marking closed, clearing the retained close task, and releasing lease state

### Exact Focused Regression Output

Command:

`.venv/bin/python -m pytest tests/unit/poc/test_ssh_forced.py::test_post_dispatch_stdout_read_rejects_published_close_task_window tests/unit/poc/test_ssh_forced.py::test_close_releases_lease_state_when_stderr_drain_raises_base_exception -q`

Output:

```text
..                                                                       [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
2 passed, 1 warning in 11.50s
```

### Verification

- `.venv/bin/python -m pytest tests/unit/poc/test_ssh_forced.py::test_post_dispatch_stdout_read_rejects_published_close_task_window tests/unit/poc/test_ssh_forced.py::test_close_releases_lease_state_when_stderr_drain_raises_base_exception -q` → `2 passed, 1 warning in 11.50s`
- `.venv/bin/python -m pytest tests/unit/poc/test_wake_handoff_receiver.py tests/unit/poc/test_ssh_wake.py tests/unit/poc/test_ssh_forced.py tests/unit/poc/test_ssh_ptt.py -q` → `68 passed, 1 warning in 161.72s`
- `.venv/bin/python -m pytest tests/integration/test_wake_handoff_contract.py -q` → `1 passed, 1 warning in 0.49s`
- `.venv/bin/python -m ruff format --check apps/core/src/tuntun_core/adapters/reachy/ssh_wake.py apps/core/src/tuntun_core/adapters/reachy/ssh_forced.py tests/unit/poc/test_ssh_wake.py tests/unit/poc/test_ssh_forced.py` → `4 files already formatted`
- `.venv/bin/python -m ruff check apps/core/src/tuntun_core/adapters/reachy/ssh_wake.py apps/core/src/tuntun_core/adapters/reachy/ssh_forced.py tests/unit/poc/test_ssh_wake.py tests/unit/poc/test_ssh_forced.py` → `All checks passed!`
- `.venv/bin/python -m mypy apps/core/src/tuntun_core/adapters/reachy/ssh_wake.py apps/core/src/tuntun_core/adapters/reachy/ssh_forced.py tests/unit/poc/test_ssh_wake.py tests/unit/poc/test_ssh_forced.py --strict` → `Success: no issues found in 4 source files`
- `.venv/bin/python -m py_compile apps/core/src/tuntun_core/adapters/reachy/ssh_wake.py apps/core/src/tuntun_core/adapters/reachy/ssh_forced.py tests/unit/poc/test_ssh_wake.py tests/unit/poc/test_ssh_forced.py` → exit `0`
- `git diff --check` → exit `0`
