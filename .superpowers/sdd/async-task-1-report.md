# Async release lifecycle repair — Task 1 report

## Status

Implemented the shared serial execution primitive and moved the persisted release-action
receipt verifier's synchronous verification, asynchronous verification, retained
`asyncio.Runner`, dependency shutdown, and never-used shutdown onto one owned worker.
No commit or staging operation was performed.

## TDD evidence

### RED — worker primitive

Command:

```text
.venv/bin/python -m pytest -q tests/unit/test_release_async.py
```

Observed before `scripts/release_async.py` existed: collection failed with
`ModuleNotFoundError: No module named 'scripts.release_async'` (1 collection error).

### GREEN — worker primitive

The focused worker suite passed after implementation. It covers repeated cancellation,
late worker failure retention, pending cancellation before admission, FIFO/single-thread
execution, close/admission races, shared finalization, cancellation during finalization,
executor joining after finalizer failure, same-worker reentry rejection, and active-loop
sync rejection.

### RED — real receipt lifetime

Command:

```text
.venv/bin/python -m pytest -q tests/integration/storage/test_release_receipt_async_lifetime.py
```

Observed against the original receipt verifier: 5 failed, 1 passed. The failures showed
that caller cancellation completed while the real SQL transaction was held, concurrent
close could re-enter a running Runner loop, sync then async verification migrated the
Runner between threads, unused close ran on the caller loop, and Runner close was skipped
when factory shutdown failed.

### Final covering verification

Command:

```text
.venv/bin/python -m pytest -q tests/unit/test_release_async.py tests/integration/storage/test_release_receipt_async_lifetime.py tests/acceptance/test_release_action_approval.py
```

Result: `28 passed, 1 warning in 9.89s`. The warning is the existing
`LangChainPendingDeprecationWarning` from the installed `langgraph` dependency.

Quality checks:

```text
.venv/bin/ruff check scripts/release_async.py scripts/release_action_approval.py tests/unit/test_release_async.py tests/integration/storage/test_release_receipt_async_lifetime.py
.venv/bin/ruff format --check scripts/release_async.py scripts/release_action_approval.py tests/unit/test_release_async.py tests/integration/storage/test_release_receipt_async_lifetime.py
.venv/bin/python -m compileall -q scripts/release_async.py scripts/release_action_approval.py tests/unit/test_release_async.py tests/integration/storage/test_release_receipt_async_lifetime.py
```

Result: Ruff checks passed, all four files were already formatted after formatting, and
compileall exited successfully without output.

## Files

- `scripts/release_async.py` — new cancellation-draining helper and lazy single-thread
  `SerialWorker` with atomic admission/terminal close.
- `scripts/release_action_approval.py` — persisted verifier now owns and uses one
  `SerialWorker`; authorization validation logic is unchanged.
- `tests/unit/test_release_async.py` — focused concurrency, cancellation, close, and
  reentry regressions.
- `tests/integration/storage/test_release_receipt_async_lifetime.py` — real migrated
  SQLCipher receipt lifetime, close-race, retained Runner, denial, unused-close, and
  cleanup-failure regressions.

## Self-review and concerns

- The actual proposal reload delegates to the production reader before each hold, so the
  cancellation regression observes a real open unit-of-work transaction rather than a
  substituted authorization path.
- Finalizer failure remains the primary exception; Runner shutdown is always attempted and
  a Runner shutdown failure is retained as its cause. `SerialWorker` also joins its
  executor before any close caller returns or receives cancellation.
- No obsolete diagnostic was executed as a passing test, no caller/composition files were
  edited, and no network, installation, external system, or real database operation was
  used.
- No Task 1 blocker remains. The only observed warning is the unrelated installed
  dependency deprecation warning noted above.

## Review v1 fix — retired worker thread identity

The review identified that retaining `threading.get_ident()` after executor shutdown can
mistake a later unrelated thread for the worker when the operating system recycles the
numeric identifier. The fix retains the actual `threading.Thread` instance and compares
it by object identity. This preserves rejection from the live owned worker without
rejecting unrelated callers after that worker exits.

### RED

Added a deterministic parameterized regression for both repeated `close()` and
`aclose()`. The test controls the numeric identity boundary so the retired executor
thread and a later distinct `Thread` object report the same identifier; it does not rely
on host thread-reuse timing.

Command:

```text
.venv/bin/python -m pytest -q tests/unit/test_release_async.py -k recycled_ident
```

Observed before the fix: `2 failed, 10 deselected, 1 warning in 0.37s`. Both cases
captured `RuntimeError: serial worker reentrant call rejected` from the unrelated later
thread.

### GREEN

Focused command:

```text
.venv/bin/python -m pytest -q tests/unit/test_release_async.py -k 'recycled_ident or reentrant'
```

Result: `3 passed, 9 deselected, 1 warning in 0.21s`. This covers both recycled-ID close
facades and the existing real-worker reentry rejection.

Final covering command:

```text
.venv/bin/python -m pytest -q tests/unit/test_release_async.py tests/integration/storage/test_release_receipt_async_lifetime.py tests/acceptance/test_release_action_approval.py
```

Result: `30 passed, 1 warning in 9.86s`. The warning remains the unrelated installed
`langgraph` deprecation warning described above.

Quality checks:

```text
.venv/bin/ruff check scripts/release_async.py scripts/release_action_approval.py tests/unit/test_release_async.py tests/integration/storage/test_release_receipt_async_lifetime.py
.venv/bin/ruff format --check scripts/release_async.py scripts/release_action_approval.py tests/unit/test_release_async.py tests/integration/storage/test_release_receipt_async_lifetime.py
.venv/bin/python -m compileall -q scripts/release_async.py scripts/release_action_approval.py tests/unit/test_release_async.py tests/integration/storage/test_release_receipt_async_lifetime.py
```

Results: Ruff reported `All checks passed!`; format reported `4 files already formatted`;
compileall exited 0 without output. No commit, staging, network, installation, or external
system operation was performed for this review fix.
