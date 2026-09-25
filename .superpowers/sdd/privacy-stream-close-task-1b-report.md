# Task 1B report: actual runner protocol-exit regression matrix

## Scope and outcome

Added the test-only complementary protocol-exit matrix for the real
`AttemptRunner`. No production or shared test files were edited.

The matrix uses the existing `RecordingBudget`, `RecordingTurnAttempts`,
`RecordingRouteAuthorizer`, `FakeClock`, and `_tts_template`. Its synthetic
iterators keep strong references, do not self-close when iteration raises, expose
explicit close counts/history, and assert from `aclose()` that provider closure
precedes budget terminalization and turn completion.

Covered cases:

- malformed chunk type;
- request-id mismatch and sequence mismatch;
- empty non-final chunk;
- final chunk carrying bytes and final chunk without a preceding payload;
- missing terminal and an extra item after terminal;
- ordinary, typed-not-sent, transient, and cancellation failures during terminal
  lookahead;
- ordinary consumer exception injected with `athrow()` at a payload yield;
- `__aiter__` failure after source acquisition;
- distinct iterator/source owners, including iterator-then-source close order,
  exactly-once closure, and an equality/hash trap proving identity-based
  deduplication;
- a legal async iterator without `aclose`, retaining successful stream accounting.

Every close-success error case checks the stable exception, one invocation (and
therefore no retry after payload where applicable), exactly one financial terminal
pair, `completed == tracked`, and completion after budget commit. The successful
distinct-owner case checks both owner closes and terminal accounting before the
final marker is visible to the consumer.

## TDD/source-state note

The runner was actively repaired in parallel and had a runnable in-progress
version when this module was first executed. Consequently, these new tests
passed on their first available run; I did not revert or patch production code to
manufacture a RED. The parent task already held the required actual behavioral RED
from the pre-refactor runner. This report records the source state honestly rather
than claiming an independent red/green cycle for this slice.

## Commands and results

Focused iteration:

```text
.venv/bin/ruff format tests/integration/providers/test_stream_protocol_cleanup.py
.venv/bin/ruff check tests/integration/providers/test_stream_protocol_cleanup.py
.venv/bin/pytest -q tests/integration/providers/test_stream_protocol_cleanup.py

1 file reformatted
All checks passed!
16 passed, 1 warning in 0.78s
```

Required final new-module plus existing-runner gate:

```text
.venv/bin/ruff format --check tests/integration/providers/test_stream_protocol_cleanup.py
.venv/bin/ruff check tests/integration/providers/test_stream_protocol_cleanup.py
.venv/bin/pytest -q tests/integration/providers/test_stream_protocol_cleanup.py tests/integration/providers/test_attempt_runner.py

1 file already formatted
All checks passed!
74 passed, 1 warning in 0.39s
```

The sole warning is the existing `LangChainPendingDeprecationWarning` emitted from
the installed `langgraph.checkpoint.base` package; the new test module does not
introduce it.

## Changed files

- `tests/integration/providers/test_stream_protocol_cleanup.py`
- `.superpowers/sdd/privacy-stream-close-task-1b-report.md`

## Concerns

No Task 1B defect was observed in the exercised runner version. Factory failures,
close failures, repeated-cancellation races, typed/transient injected-yield
handling, and production helper behavior remain deliberately outside this parallel
slice as assigned to the Task 1 source owner.
