# PTT cleanup task 1 independent review

Date: 2026-09-20

Reviewed the task brief, implementation report, supplied unstaged diff, current
production source, new integration tests, and the real OpenAI transport/finalizer.
HEAD remains `f779ee813929fdcf142d4adc681d2704c83f3a09`.

## Spec Compliance

**Verdict: Changes required.** The retained, shielded, joined owner and ordered
provider/bridge/binding cleanup satisfy the central lifetime requirement. The
implementation leaves readiness, authority, Stop receipt, and outcome checks
intact. However, secondary notes are not always sanitized (Important 1), and task
creation can erase cancellation/process-control semantics (Important 2).

## Task Quality

**Verdict: Changes required before acceptance.** Ownership is localized to the
adapter, the three stages continue after ordinary cleanup failures, and the
event-gated managed integration tests use the required real cleanup owners.
Repeated caller cancellation is absorbed while the retained task drains. The
ordinary factory-rejection fallback closes the unused coroutine, creates a fresh
direct task, drains it, and fails closed. The two error-handling cases below need
correction and regression coverage.

## Critical

None identified.

## Important

### 1. Arbitrary cleanup exception notes are copied onto an earlier primary

Evidence: `apps/core/src/tuntun_core/adapters/reachy/production_ptt.py:602-603`
copies every `cleanup_error.__notes__` entry verbatim. Cleanup errors of type
`CancelledError` and errors outside the normal sanitized exception tuple retain
their original object at lines 541-543 and 551-553 (with equivalent paths for
bridge and binding cleanup). The real OpenAI finalizer also retains the original
provider exception at `apps/core/src/tuntun_core/adapters/openai/poc_voice.py:138-139`
and re-raises it at line 159.

Consequently, a provider-added diagnostic note can be exposed on a pre-existing
operation error or caller cancellation even though the primary itself is
preserved. This violates the explicit sanitized-secondary-notes requirement and
regresses the original behavior, which attached only a fixed cleanup-stage note
when an earlier primary existed. Standard traceback formatting prints these
notes; checking only `repr(exception)` will not detect this.

Focused in-memory diagnostic: raised a `CancelledError` with the synthetic note
`synthetic provider-only detail` from finalization, drained cleanup, and attached
the result to an earlier `LookupError`. The primary remained a `LookupError`,
bridge cleanup completed, and the synthetic provider note appeared unchanged in
the primary's `__notes__`.

Fix: carry only adapter-owned fixed diagnostic notes into an earlier primary.
Do not copy arbitrary exception notes. Add a regression with a provider/internal
cancellation (and preferably an arbitrary exception) bearing a synthetic note;
assert the original primary identity and absence of the marker in both notes and
formatted exception output. Current coverage at
`tests/integration/test_managed_reachy_ptt_cleanup.py:565-589` supplies no notes and
checks message sanitization mainly through `repr`, so it misses this case.

### 2. Task creation converts cancellation and process-control exceptions to application errors

Evidence: `apps/core/src/tuntun_core/adapters/reachy/production_ptt.py:488-491`
catches every `BaseException` and unconditionally constructs `ReachyTalkError`.
The analogous direct-task-construction handler at lines 505-508 also discards the
exception. The later caller-cancellation slot starts empty at line 510, so a
`CancelledError` raised by task creation cannot regain cancellation precedence.

Focused in-memory diagnostics separately made `asyncio.create_task` reject with
`CancelledError`, `KeyboardInterrupt`, and `SystemExit`. In all three cases the
fallback completed bridge cleanup, but the helper returned `ReachyTalkError`,
with `cancellation is None` and original exception identity lost. With no earlier
operation primary, `_run_turn` therefore reports an ordinary application failure
instead of cancellation, interrupt, or exit. This changes control-flow semantics
and can prevent callers from recognizing cancellation or process shutdown.

Fix: retain cancellation/process-control exceptions through the fallback and
drain, preserving the specified earlier-primary precedence; sanitize ordinary
creation failures separately. Cover these exception classes in factory-rejection
tests while asserting that cleanup still completes before propagation. The
current factory-rejection test at
`tests/integration/test_managed_reachy_ptt_cleanup.py:641-651` exercises only
`RuntimeError`.

## Minor

None raised as separate acceptance issues. The broader matrix could also cover
an existing operation primary plus *external caller* cancellation while cleanup
is gated; current operation-primary cases use provider-internal cancellation.
The implementation's corresponding precedence branches are correct by inspection
at `production_ptt.py:454-460`.

## Verification and limits

Accepted the report's existing 79-test scoped GREEN result, Ruff/format, and
strict mypy evidence without repeating the covered suite. Ran one focused
in-memory diagnostic invocation using the existing `.venv`, with bytecode writes
disabled; it exited 0 and confirmed both findings above. No installs, network,
listeners, hardware, Keychain, real database, secrets, provider calls, production
or test edits, or git mutations were used. This review file is the only change
made by the reviewer.
