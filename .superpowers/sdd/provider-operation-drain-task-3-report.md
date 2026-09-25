# Task 3: AttemptRunner lexical operation lifetime

Status: implemented, verified, source frozen for independent review.

Changed only assigned paths:
- `apps/core/src/tuntun_core/services/providers/attempts.py`
- `tests/integration/providers/test_attempt_operation_lifetime.py`
- this report

The optional exact `PrivacyOperationTracker` constructor parameter is `operations`.
The actual run and stream bodies enter one lexical operation after pure validation,
before their first await. Each retry checks active admission. Both real generator
yields suspend their driver binding and resume in finally, including close after
seal and task migration. No forwarding generator or task-lifetime wrapper added.
The private source lifetime becomes unproven immediately after invoke returns and
proven only after close_streams succeeds; the lexical finally faults unproven
closure before removing the operation. Joined accounting remains within the lease.

## TDD evidence

Before implementation:
`.venv/bin/pytest -q tests/integration/providers/test_attempt_operation_lifetime.py`

Result: `1 failed, 1 warning in 3.11s`. Actual preauthorization was held before any
budget reservation, then the real tracker was sealed. `drain.require_drained()`
incorrectly succeeded: `Failed: DID NOT RAISE <class 'RuntimeError'>` where
`operation_pending` was expected. For behavioral RED the test assigned the future
private constructor field to the existing runner; GREEN uses the actual constructor.

First implementation run: `7 passed, 1 warning in 2.20s` after additional lifetime
cases were added. First combined suite: `109 passed, 1 warning in 6.91s`.

## Final verification

All commands ran from the assigned worktree, without installs or network calls.

```text
.venv/bin/pytest -q tests/integration/providers/test_attempt_operation_lifetime.py tests/integration/providers/test_attempt_runner.py tests/integration/providers/test_attempt_stream_cleanup.py tests/integration/providers/test_output_pipeline.py tests/integration/providers/test_output_stream_cleanup.py tests/integration/providers/test_stream_protocol_cleanup.py
113 passed, 1 warning in 9.35s

.venv/bin/ruff check apps/core/src/tuntun_core/services/providers/attempts.py tests/integration/providers/test_attempt_operation_lifetime.py
All checks passed!

.venv/bin/ruff format --check apps/core/src/tuntun_core/services/providers/attempts.py tests/integration/providers/test_attempt_operation_lifetime.py
2 files already formatted

.venv/bin/mypy --strict --follow-imports=silent apps/core/src/tuntun_core/services/providers/attempts.py
Success: no issues found in 1 source file
```

All final commands exited 0. The test warning is the existing LangChain
`allowed_objects` pending deprecation. Mypy also reports existing unused override
sections for LocalAuthentication, Quartz and Security.

New tests cover actual preauthorization/caller lifetime, joined terminal settlement
under repeated cancellation, retry delay and sealed retry denial, suspended stream
driver migration with normal close/close failure/task factory rejection, never
started stream, actual OutputPipeline original stream handles through migrated
payload/final/error exits, and accounting callback failure after proven close.

## Self-review and limits

Original run/stream public signatures, typed provider outcomes, retry criteria and
joined cleanup implementation remain intact. Large textual indentation changes
come from wrapping the existing bodies in the lexical context. No accepted helper
or OutputPipeline implementation was changed. Missing source aclose retains the
existing port semantics. SQL/coordinator/manager/native composition proof belongs
to the root's integration work; this report does not claim those gates. Independent
review is still required. No Git mutations, live provider/DB/credential/browser/
VPN operations or unrelated source edits were performed.
