# Task 1: joined provider-attempt completion

## RED

Command:

`.venv/bin/pytest tests/integration/providers/test_attempt_stream_cleanup.py -q --tb=short`

Result: exit 1; 1 failed, 1 warning in 0.59s.

Expected behavioral failure:

`test_attempt_stream_closes_source_before_failed_read_accounting` consumed one real
`AttemptRunner` payload and then observed `ValueError("source read failed")`. The
reservation was terminalized, but the retained provider source still had
`source.closed is False`; the assertion failed at line 81. The warning is the
repository's existing LangChain pending-deprecation warning.

A later targeted RED caught a separate payload-yield classification defect before
its fix. Commanding the same focused module produced exit 1 with `2 failed, 7
passed, 1 warning in 0.48s`: injected `ProviderNotSentError` and
`TransientProviderError` were swallowed, and the subsequent
`ValueError("source read failed")` escaped instead. The payload-yield branch now
raises the original typed cause/error only after joined provider close and terminal
accounting.

## Implementation

- Added private `join_cleanup` with pre-scheduling coroutine disposal, repeated
  cancellation deferral, cleanup-result priority, and no escaping cleanup task.
- Added private `close_streams` with identity deduplication, iterator/source order,
  one hook acquisition, direct awaiting, missing-hook support, and first-failure
  priority while retaining the later close failure.
- Refactored the actual `AttemptRunner.stream` acquisition/read/validation/yield/
  lookahead/success/retry exits through one joined `_finish_stream_attempt` owner.
  Provider handles close before budget terminalization, turn completion, and
  breaker outcome. Close failure attempts breaker abort, remains primary, retains
  later-close and body errors, and leaves budget/completion unresolved.
- Reused `join_cleanup` from `_shield_terminal`; removed the obsolete `_aclose`.
- Preserved the existing typed cause, transient retry, retry ceiling, budget,
  breaker, validation-message, final-marker barrier, and backpressure behavior.

## GREEN and covering

Focused GREEN:

`.venv/bin/pytest tests/integration/providers/test_attempt_stream_cleanup.py -q --tb=short`

Result: exit 0; 12 passed, 1 warning in 0.32s.

Required Task 1 covering:

`.venv/bin/pytest tests/integration/providers/test_attempt_stream_cleanup.py tests/integration/providers/test_attempt_runner.py -q --tb=short`

Result: exit 0; 70 passed, 1 warning in 1.10s.

Combined covering with the independently owned complementary protocol matrix:

`.venv/bin/pytest tests/integration/providers/test_attempt_stream_cleanup.py tests/integration/providers/test_stream_protocol_cleanup.py tests/integration/providers/test_attempt_runner.py -q --tb=short`

Result: exit 0; 86 passed, 1 warning in 0.66s. The separate matrix/report are
`tests/integration/providers/test_stream_protocol_cleanup.py` and
`.superpowers/sdd/privacy-stream-close-task-1b-report.md`; they cover malformed
chunks, final/lookahead exits, acquisition failure, distinct handles, no-hook
success, and injected ordinary yield failure.

All pytest runs emitted only the repository's existing installed-LangChain
`LangChainPendingDeprecationWarning`.

## Statics

Commands:

- `.venv/bin/ruff check apps/core/src/tuntun_core/services/providers/attempts.py apps/core/src/tuntun_core/services/providers/_stream_cleanup.py tests/integration/providers/test_attempt_stream_cleanup.py`
- `.venv/bin/ruff format --check apps/core/src/tuntun_core/services/providers/attempts.py apps/core/src/tuntun_core/services/providers/_stream_cleanup.py tests/integration/providers/test_attempt_stream_cleanup.py`
- `.venv/bin/mypy --strict apps/core/src/tuntun_core/services/providers/attempts.py apps/core/src/tuntun_core/services/providers/_stream_cleanup.py`

Results: exit 0; `All checks passed!`; `3 files already formatted`; `Success: no
issues found in 2 source files`. Mypy also printed the pre-existing note that the
configured LocalAuthentication/Quartz/Security override section was unused.

## Changed paths

- `apps/core/src/tuntun_core/services/providers/attempts.py`
- `apps/core/src/tuntun_core/services/providers/_stream_cleanup.py`
- `tests/integration/providers/test_attempt_stream_cleanup.py`
- `.superpowers/sdd/privacy-stream-close-task-1-report.md`

## Self-review and concerns

Self-review specifically rechecked retry-after-payload, typed-cause propagation,
iterator-before-source ordering, hook lookup failure, invalid/noncallable close,
multiple close failures plus body context, cancellation during both close and
settlement, and factory rejection without an unawaited-coroutine warning. The
targeted injected-yield defect and close-context overwrite found during review are
both covered and resolved.

No Task 1 defect remains in the exercised scope. This primitive establishes local
provider-attempt ownership only; the design's future global operation tracker and
full quiescence accounting remain outside Task 1. No Git writes, dependencies,
network, listeners, browser, external provider, credentials, or installed state
were used.

## Cross-owner RED and final GREEN

The first stable combined pipeline run exposed a real nested-owner regression after
the initial Task 1 freeze:

- `.superpowers/sdd/privacy-stream-close-task-2-stable.xml`: 102 tests, 3 failed,
  99 passed in 0.58s (JUnit time 0.473s).
- The failures were pipeline payload close, injected consumer error, and repeated
  cancellation. `GeneratorExit` was raised by `_finish_stream_attempt` inside the
  cleanup child task, so the runner's own async-generator close could not consume
  it; cleanup then reported `aclose(): asynchronous generator is already running`,
  and the child failure displaced deferred caller cancellation.
- The broader frozen-byte gate independently reproduced the same three failures:
  3 failed, 243 passed, 2 warnings in 18.98s.

The repair keeps `_finish_stream_attempt` responsible only for ordered close,
accounting, completion, and breaker effects. It now returns after ordinary and
control-flow body outcomes. The owning runner raises the original error after
`join_cleanup` returns; validation branches likewise explicitly raise from the
owner. No special `GeneratorExit` return was required: owner-side rethrow lets
normal async-generator `aclose()` consume it, while injected ordinary/typed errors
and `CancelledError` retain their existing propagation. Cleanup/accounting failure
still originates in the joined child and therefore retains priority.

Focused cross-owner GREEN:

`.venv/bin/pytest tests/integration/providers/test_output_stream_cleanup.py -q --tb=short`

Result: exit 0; 7 passed, 1 warning in 0.39s.

Final five-module covering:

`.venv/bin/pytest tests/integration/providers/test_attempt_stream_cleanup.py tests/integration/providers/test_stream_protocol_cleanup.py tests/integration/providers/test_attempt_runner.py tests/integration/providers/test_output_stream_cleanup.py tests/integration/providers/test_output_pipeline.py -q --tb=short`

Result: exit 0; 102 passed, 1 warning in 0.84s.

Post-repair statics remained green: Ruff check passed, all three owned files were
already formatted, and strict mypy found no issues in the two source files. The
only pytest warning remained the existing installed-LangChain deprecation warning;
the only mypy note remained the pre-existing unused override-section note.
