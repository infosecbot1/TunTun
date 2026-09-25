# Task 1 report: owned installed application loop

Status: DONE. No commits or staging.

## Owned changes

- `apps/core/src/tuntun_core/deploy/service_application.py` (new).
- `tests/unit/deploy/test_service_application.py` (new; 45 tests including parameterized cases).
- This report, `.superpowers/sdd/installed-loop-task-1-report.md`.

Read the task brief first, then the entire design specification and preflight. Used the
test-driven-development skill. Did not edit runtime/listeners, factories, dependencies,
installed resources, or other agents' files. Tests use only in-process threads and loops;
no sockets, services, subprocess application runners, hardware, or installed databases.

## Delivered API and behavior

`OwnedServiceApplication(app)` implements the agreed `start`, generic coroutine-factory
`call`, `close_admission`, `stop`, `healthy`, `closed`, and loop-only shallow `scope_state`
API. Lifespan startup, requests, and lifespan shutdown execute on one persistent owned
event loop. Start is single-use, stop is concurrent/shareable and joins the owned thread.
Request errors (including BaseException) propagate to the synchronous caller after the
request task completes without killing the application loop. Lifespan errors close
admission and are reported after terminal cleanup. Repeated stop reports the same stored
lifecycle failure, if any.

Admission and cross-thread callback submission share one lock; factories run only inside
tracked asyncio request tasks after loop-side admission/liveness checks. The drain cancels
actual request tasks once and awaits their finalizers before lifespan shutdown. Task
construction failure settles its waiter and closes the unused coroutine. Blocking API
reentry from the loop is rejected; state reads are confined to the loop.

Strict ASGI transitions reject wrong/duplicate messages and premature termination. Valid
startup/shutdown failed messages allow the application to finish cleanup and re-raise its
original exception (matching Starlette/FastAPI behavior). A failure message followed by
ordinary return produces a generic lifecycle error. Shutdown completion alone does not
end ownership: the invocation must actually terminate. Startup cancellation uses a
once-only guard so finalizers are not interrupted by repeated cancellation.

Thread finalization drains residual tasks, finalizes async generators and the default
executor, closes the loop, settles pending callers, and makes terminal state observable.
Failure of async-generator cleanup does not skip executor cleanup. Loop-close errors are
recorded without stranding synchronous waiters, and `closed` reflects actual loop closure
and thread termination, not merely an attempted cleanup.

## RED/GREEN evidence

All commands ran from:
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
Output excerpts below preserve exact relevant lines; pytest's recurring dependency
warning is summarized separately.

Initial behavior test was written before the source module. Exact command:

```sh
.venv/bin/pytest -q tests/unit/deploy/test_service_application.py
```

Expected missing-feature RED (not a dependency/environment error):

```text
E   ModuleNotFoundError: No module named 'tuntun_core.deploy.service_application'
ERROR tests/unit/deploy/test_service_application.py
1 warning, 1 error in 0.27s
```

The initial failure matrix was added before implementation and the same command again
failed with the missing module (1 warning, 1 error in 0.31s). After implementation:

```text
31 passed, 1 warning in 0.28s
```

Deterministic acquisition/queue/worker tests were then added. Exact command:

```sh
.venv/bin/pytest -q tests/unit/deploy/test_service_application.py -k 'acquisition or thread_start or queued or worker'
```

RED:

```text
FAILED tests/unit/deploy/test_service_application.py::test_loop_acquisition_failure_remains_terminal
1 failed, 3 passed, 31 deselected, 1 warning in 0.26s
```

Root review identified additional partial-start/task-construction/close boundaries.
Focused tests were added before fixes. Exact command:

```sh
.venv/bin/pytest -q tests/unit/deploy/test_service_application.py -k 'acquisition or before_loop or creation_failure or close_failure'
```

RED:

```text
FAILED tests/unit/deploy/test_service_application.py::test_loop_acquisition_failure_remains_terminal
FAILED tests/unit/deploy/test_service_application.py::test_stop_queued_before_loop_initialization_is_owned
FAILED tests/unit/deploy/test_service_application.py::test_request_task_creation_failure_settles_waiter
FAILED tests/unit/deploy/test_service_application.py::test_loop_close_failure_does_not_strand_waiters
4 failed, 34 deselected, 3 warnings in 2.46s
```

Observed failures were respectively nonterminal acquisition state; missing
`_stop_requested` on a pre-initialization callback; stranded waiter and unawaited coroutine
after task creation failure; and stranded stop after loop-close failure. These RED runs
included the expected unhandled-thread/unawaited-coroutine warnings. They are absent in
GREEN. After fixes, the full focused suite passed:

```text
38 passed, 1 warning in 0.23s
```

Self-review added startup-finalizer cancellation and explicit generator/executor cleanup
tests. Exact command:

```sh
.venv/bin/pytest -q tests/unit/deploy/test_service_application.py -k 'finalizer_twice or finalization_closes'
```

RED exposed a second cancellation interrupting the lifespan finalizer:

```text
FAILED tests/unit/deploy/test_service_application.py::test_stop_during_startup_does_not_cancel_lifespan_finalizer_twice
1 failed, 1 passed, 38 deselected, 1 warning in 0.35s
```

After the once-only cancellation guard, the same command produced:

```text
2 passed, 38 deselected, 1 warning in 0.14s
```

Root review identified valid ASGI failure-message compatibility. Exact RED command:

```sh
.venv/bin/pytest -q tests/unit/deploy/test_service_application.py -k failed_message_preserves
```

```text
FAILED tests/unit/deploy/test_service_application.py::test_failed_message_preserves_application_exception_and_cleanup[ValueError-startup]
FAILED tests/unit/deploy/test_service_application.py::test_failed_message_preserves_application_exception_and_cleanup[ValueError-shutdown]
FAILED tests/unit/deploy/test_service_application.py::test_failed_message_preserves_application_exception_and_cleanup[SystemExit-startup]
FAILED tests/unit/deploy/test_service_application.py::test_failed_message_preserves_application_exception_and_cleanup[SystemExit-shutdown]
4 failed, 40 deselected, 1 warning in 0.39s
```

After separating valid failure messages from invalid transitions:

```sh
.venv/bin/pytest -q tests/unit/deploy/test_service_application.py -k 'failed_message_preserves or startup_failure or shutdown_failure'
```

```text
19 passed, 25 deselected, 1 warning in 0.22s
```

Final self-review added an executor-cleanup continuation test. Exact RED command:

```sh
.venv/bin/pytest -q tests/unit/deploy/test_service_application.py -k async_generator_shutdown_failure
```

```text
FAILED tests/unit/deploy/test_service_application.py::test_async_generator_shutdown_failure_still_attempts_executor_cleanup
1 failed, 44 deselected, 1 warning in 0.26s
```

The executor cleanup had been skipped after async-generator shutdown raised. The cleanup
stages now each run with owned error recording.

## Final verification

Exact final command:

```sh
.venv/bin/pytest -q tests/unit/deploy/test_service_application.py && .venv/bin/ruff check apps/core/src/tuntun_core/deploy/service_application.py tests/unit/deploy/test_service_application.py && .venv/bin/ruff format --check apps/core/src/tuntun_core/deploy/service_application.py tests/unit/deploy/test_service_application.py && MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --strict --follow-imports=silent apps/core/src/tuntun_core/deploy/service_application.py tests/unit/deploy/test_service_application.py
```

Exit status 0. Exact result lines:

```text
.............................................                            [100%]
45 passed, 1 warning in 0.27s
All checks passed!
2 files already formatted
pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']
Success: no issues found in 2 source files
```

The one recurring pytest warning is the existing
`LangChainPendingDeprecationWarning` from
`.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17`
about the future default value of `allowed_objects`.

## Self-review and scope limits

Checked queue/closure ordering, no admission lock held during waiting/join, same-loop
factory invocation, actual-task settlement after finalizers, concurrent stop, terminal
startup failures, acquisition failures, strict lifespan protocol and liveness, preservation
of framework failure causes, and truthful closed state. Tests use finally cleanup so
assertion failures release owned threads. Some fault-injection tests use narrow private
loop hooks to make otherwise rare boundaries deterministic.

No unresolved issue identified for the agreed readiness-only scope. Arbitrary detached
application workers remain unsupported as a resource-ownership model, as specified.
Cooperative application cleanup can wait indefinitely by design. If the loop's own close
operation fails before actually closing, `closed` stays false and the owner reference must
be retained by the runtime; the test specifically covers close-then-raise without losing
waiter settlement. This does not claim production owner/Edge assembly or socket behavior.

The runtime integration agent was informed of the unchanged API, stop failure semantics,
and the original-exception preservation behavior for framework startup failures.

## Review follow-up: cleanup failure diagnostics

Status: DONE. No commits, staging, installs, or out-of-scope production edits.

The Important review finding was reproducible: `_fail()` retained the first lifecycle
exception but discarded later cleanup exceptions. Added a focused regression in which a
startup `ValueError` is observed through the normal repeated lifecycle catch path, then
async-generator cleanup raises `OSError` and default-executor cleanup raises
`RuntimeError`. The test proves both cleanup stages are attempted, the exact primary
object is re-raised, and only the two independent cleanup failures are attached.

Exact RED command:

```sh
.venv/bin/pytest -q tests/unit/deploy/test_service_application.py -k startup_primary_retains_distinct_cleanup_failure_diagnostics
```

Exit status 1. Exact result lines:

```text
FAILED tests/unit/deploy/test_service_application.py::test_startup_primary_retains_distinct_cleanup_failure_diagnostics
E           AssertionError: assert [] == ['secondary a...RuntimeError']
1 failed, 45 deselected, 1 warning in 0.31s
```

After the minimal implementation, the same command exited 0:

```text
1 passed, 45 deselected, 1 warning in 0.17s
```

`_fail()` now preserves the primary by identity, ignores repeat observations of that
same object, deduplicates secondary objects by identity, and retains at most eight
secondary exceptions. Its notes contain only an ordinal, controlled lifecycle stage,
and exception type name; secondary exception messages such as the test's private details
are not copied. The synthetic startup-stop consequence is not reported when a real
primary already exists. Every `_fail()` call site supplies a controlled stage.

The first combined verification run proved all 46 tests passed, then exited 1 at Ruff's
SIM102 nested-condition finding. The condition was flattened with no behavior change.
Exact final verification command:

```sh
.venv/bin/pytest -q tests/unit/deploy/test_service_application.py && .venv/bin/ruff check apps/core/src/tuntun_core/deploy/service_application.py tests/unit/deploy/test_service_application.py && .venv/bin/ruff format --check apps/core/src/tuntun_core/deploy/service_application.py tests/unit/deploy/test_service_application.py && MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --strict --follow-imports=silent apps/core/src/tuntun_core/deploy/service_application.py tests/unit/deploy/test_service_application.py
```

Exit status 0. Exact result lines:

```text
..............................................                           [100%]
46 passed, 1 warning in 0.34s
All checks passed!
2 files already formatted
pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']
Success: no issues found in 2 source files
```

The one pytest warning remains the pre-existing `LangChainPendingDeprecationWarning`
documented above. Concern assessment: the bounded diagnostic list retains at most eight
secondary exception objects until owner release, an intentionally small cost that makes
identity deduplication reliable. Beyond the cap, cleanup still runs and the primary still
wins, but additional diagnostics are deliberately omitted. No unresolved correctness or
scope concern was found for this review item.

## Reproduction follow-up: failure reported after the owned thread starts

Status: DONE. Modified only this report, `service_application.py`, and its unit tests.
Preserved the approved bounded, identity-deduplicated cleanup diagnostics. No commits,
staging, installs, sockets, external services, or runtime/listener edits.

The root reproduction was confirmed: `Thread.start()` can run its original implementation
and then raise, after the lifespan has entered. The acquisition error handler previously
attempted to close the running loop and settled `_finished` on the caller thread. Actual
thread finalization subsequently raised `InvalidStateError` by settling that future again;
`start()` returned before its owned cleanup was terminal.

Added three deterministic cases before changing production code. A wrapper calls the real
thread start, waits on an application-startup Event, then raises the exact injected primary;
the two running-lifespan cases cover successful cleanup and an independent `OSError` from
the lifespan finalizer. A third case blocks the target before loop initialization and
releases it only when the owner queues stop, proving a non-running loop is still owned by
an actually started thread. All cases capture `threading.excepthook`, check exact primary
identity, require cleanup and truthful `closed` before `start()` returns, and verify no
live owned thread remains. Synchronization uses Events; there are no scheduling sleeps.

Exact RED command (exit 1):

```sh
.venv/bin/pytest -q tests/unit/deploy/test_service_application.py -k 'thread_start_failure_after or thread_start_failure_before'
```

Exact relevant output:

```text
FAILED tests/unit/deploy/test_service_application.py::test_thread_start_failure_after_lifespan_entry_drains_owned_thread[False]
FAILED tests/unit/deploy/test_service_application.py::test_thread_start_failure_after_lifespan_entry_drains_owned_thread[True]
FAILED tests/unit/deploy/test_service_application.py::test_thread_start_failure_before_target_initialization_retains_ownership
3 failed, 46 deselected, 1 warning in 0.31s
sys:1: RuntimeWarning: coroutine 'OwnedServiceApplication._finalize' was never awaited
sys:1: RuntimeWarning: coroutine 'OwnedServiceApplication._serve' was never awaited
```

Each failed assertion exposed a captured `concurrent.futures.InvalidStateError`. The
unawaited coroutine warnings came from the delayed target encountering its prematurely
closed loop. The same focused command after the fix exited 0:

```text
3 passed, 46 deselected, 1 warning in 0.17s
```

The acquisition catch now checks whether the thread has an identity, which bootstrap sets
before target entry. If so, it records the injected error as primary and leaves loop
closure and `_finished` settlement with that thread. The common start-failure cleanup then
requests stop, drains, and joins outside the admission lock. This also covers a target
whose loop has not yet started running. Genuine loop/thread acquisition failures without
a started thread keep their direct cleanup path. No timeout substitutes for completion.

Final verification ran the following independent commands; all exited 0:

```sh
.venv/bin/pytest -q tests/unit/deploy/test_service_application.py
```

```text
.................................................                        [100%]
49 passed, 1 warning in 0.23s
```

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/deploy/service_application.py tests/unit/deploy/test_service_application.py && .venv/bin/ruff format --check apps/core/src/tuntun_core/deploy/service_application.py tests/unit/deploy/test_service_application.py
```

```text
All checks passed!
2 files already formatted
```

```sh
MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --strict --follow-imports=silent apps/core/src/tuntun_core/deploy/service_application.py tests/unit/deploy/test_service_application.py
```

```text
pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']
Success: no issues found in 2 source files
```

The remaining pytest warning is the existing LangChain deprecation warning documented
above. No unhandled-thread or unawaited-coroutine warnings occurred in GREEN. The complete
suite also verifies the genuine no-thread-start acquisition failure remains terminal.
