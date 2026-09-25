# Task 3 — same-task execution phase and Reachy-first cleanup request

Implemented and frozen for independent review; not connected acceptance.

## Scope and behavior

Four assigned paths only: new `services/poc/ptt_execution.py`, new
`tests/integration/test_ptt_execution_lifetime.py`, and existing session manager
and coordinator modules. All paths are under the current worktree; no Git writes
or live-system actions. Existing unrelated changes remain untouched.

The exact binding registration is synchronous, one-slot and identity-disposed.
It validates registry loop/binding before mutation, captures seal separately from
delivery, and delivers once after the existing first Reachy stop attempt gate,
before tracked cancellation. A failed request faults coverage and retains safety
cleanup while blocking reconciliation. Read-only binding/turn_id properties allow
the phase to validate the actual registration rather than trust UUID-only input.

The phase enters its lexical operation before factory resources exist and stays
on its original Task through preparation, execution and close. It retains the
actual gated transport-close Task and any original returned Future. It waits
through repeated caller cancellation, preserves the first cancellation, reports
close outcomes without skipping downstream caller cleanup, and disposes/finishes
the body without an await gap. Same-body fallback after task-creation failure
does not retry a factory. Unproved source close faults. Repeated close/require_closed
uses a cached report, never transport replay. Actual retained descendants remain
the registry's responsibility after lexical body exit.

## TDD evidence

- Root39453: five expected failures for missing manager registration API.
- Root62114: four registration tests passed; one then depended on the pending
  Task1 CLEANUP_REQUEST_FAILED enum. That dependency is implemented now.
- Root20783: four expected phase behavior failures for the missing phase module.
- Root95970: initial nine tests passed.
- Root97923: thirteen passed, one real foreign-loop registration failure proved
  that the initial implementation mutated the coordinator before affinity check.
  The fix reuses `require_not_joining(binding, None)` before slot mutation.
- Root30246: fourteen phase/registration tests passed; four-file Ruff/format and
  strict typing on three source files passed.
- Two additional controls prove late close does not auto-recover a timed-out
  blocked turn, and interrupted same-body fallback faults before body exit.

Sixteen current tests also cover genuine transport hold against real session
cancel, no budget scan before disposal, normal finish with no delivered request,
wrong task/repeated begin, first cancellation identity, terminal close failure,
stale/duplicate registration, seal-versus-disposal, pre-bind timestamp preservation,
registration failure cleanup, factory failure and creator abandonment.

## Final component verification

Root95077 terminal exit0, **156 passed**, one inherited LangChain deprecation
warning, 1.02s reported pytest duration. Structured XML inspection confirms156
tests, zero errors/failures/skips in
`.superpowers/sdd/ptt-operation-lifetime-task-3-covering-v1.xml`.

```text
.venv/bin/pytest -q tests/integration/test_ptt_execution_lifetime.py tests/integration/test_provider_operation_drain.py tests/integration/test_turn_cancellation.py tests/integration/test_session_exclusivity.py tests/integration/test_native_session_admission.py tests/integration/test_native_session_admission_queue.py tests/integration/budget/test_turn_cancellation_drain.py tests/integration/budget/test_provider_operation_budget_drain.py --junitxml=.superpowers/sdd/ptt-operation-lifetime-task-3-covering-v1.xml
```

Root71515 terminal exit0 (polled in following status turn): Ruff format4files,
Ruff check4files, mypy `--follow-imports=silent` on phase/manager/coordinator,
and scoped git diffcheck passed. Strict mode is configured in pyproject.toml;
only the inherited unused macOS override note appeared. Formatter changed only
test layout after the156-case run, no behavior.

Remaining: independent Task3 review, all real factory/wrapper/caller wiring,
full frozen connected gate and final review. No installed/home/global privacy or
Phase1 completion claim is supported by this component report.

## Review v1 fixes — 2026-09-21 frozen component revision

Both Important findings in `ptt-operation-lifetime-task-3-review-v1.md` were
reproduced before changing production code. This revision changes only the phase,
its integration tests, and this appended report. Session manager/coordinator
hashes remain identical to the reviewed manifest. No Git writes, installs,
network, credentials, live services or hardware were used.

The retained transport-close owner now catches `BaseException` inside its own
coroutine and returns the original exception as a benign result. `close_execution`
uses that result for the report, preventing `SystemExit`/`KeyboardInterrupt` from
reaching asyncio Task's runner-escape handling. Unsuccessful close still faults
`SOURCE_CLOSE_UNPROVEN` before lexical body exit; the existing shield/wait and
same-body creation-failure fallback remain in place. The nonessential `add_note`
call was removed, so an overridable diagnostic hook cannot replace the original
creation error or cancellation or bypass the returned report.

### Actual RED and GREEN

Exact regression command, run before the production fix (session 27948,
chunk f8964e, exit 1):

```text
.venv/bin/pytest -q tests/integration/test_ptt_execution_lifetime.py -k 'scalar_close_stays_inside_runner or note_hook_cannot_replace_creation_error'
```

Result: **10 failed, 16 deselected**. Eight scalar cases covered coroutine and
original Future close under default/eager loop factories, each with `SystemExit`
and `KeyboardInterrupt`. Every case escaped `asyncio.run` with that scalar and
empty caller-cleanup progress; runner shutdown injected cancellation. Two actual
loop-factory rejection cases (RuntimeError and CancelledError subclasses) escaped
with `synthetic note hook failure`, replacing the original creation error.

The exact command after the minimal fix (session 89310, chunk 391f12, exit 0)
returned **10 passed, 16 deselected**. Scalar cases now complete report handling
and real remaining session cancellation inside the same runner. They assert exact
original error identity, absent synthetic caller cancellation, cached report
identity, sticky coverage failure, Reachy cleanup, and no budget reconciliation.
Creation-failure cases assert exact original error/cancellation identity, no hook
invocation, one same-body fallback, one creation attempt, and a closed unstarted
creation coroutine.

Additional controls cover original pending Future retention and success,
RuntimeError, and CancelledError identity under default/eager scheduling. They
assert the actual original Future is retained, terminal completion is awaited,
close is called once, and normal finish/failure budget outcomes are preserved.
Repeated caller cancellation now runs with both factories. A genuine gated child
is also held beyond the phase body and original owner Task exit under both
factories; normal finish waits on that retained child before budget reconciliation.

The first child-control attempt incorrectly awaited the cancellation-only
`cancel_started` event during normal finish (session 77085: 33 passed, 2 failed).
It was corrected to observe and delegate the real `TurnDrain.wait`, matching the
existing real-composition scheduling fixture. No deadline or production behavior
was changed for this test correction. The corrected component run passed 35 tests
(session 56373), then the final formatter and observer-cleanup robustness adjustment
were covered by the complete gate below.

### Final covering verification

Exact eight suites from the original report, on the frozen sources below
(session 79884, chunk e41d53, exit 0): **175 passed**, one inherited LangChain
pending-deprecation warning, 1.56s pytest duration. The old v1 XML was not
overwritten; this revision's evidence is the terminal result.

```text
.venv/bin/pytest -q tests/integration/test_ptt_execution_lifetime.py tests/integration/test_provider_operation_drain.py tests/integration/test_turn_cancellation.py tests/integration/test_session_exclusivity.py tests/integration/test_native_session_admission.py tests/integration/test_native_session_admission_queue.py tests/integration/budget/test_turn_cancellation_drain.py tests/integration/budget/test_provider_operation_budget_drain.py
.venv/bin/ruff check apps/core/src/tuntun_core/services/poc/ptt_execution.py tests/integration/test_ptt_execution_lifetime.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/poc/ptt_execution.py tests/integration/test_ptt_execution_lifetime.py
.venv/bin/mypy --strict --follow-imports=silent apps/core/src/tuntun_core/services/poc/ptt_execution.py
.venv/bin/pytest -q tests/integration/test_ptt_execution_lifetime.py -W error::RuntimeWarning -W error::pytest.PytestUnraisableExceptionWarning
```

Ruff check and format on two files passed (chunk c48495, exit 0). Strict phase
mypy passed (session 27933, chunk 898f5a, exit 0), with only the inherited unused
macOS override note. The warning-as-error component run passed **35 tests**
(session 50571, chunk a412ce, exit 0); no coroutine RuntimeWarning or unraisable
warning appeared.
The inherited LangChain warning is not suppressed and remains nonblocking.

Frozen SHA-256 manifest (chunk 096c15):

| Path | SHA-256 |
| --- | --- |
| `apps/core/src/tuntun_core/services/poc/ptt_execution.py` | `900ccfd560277cabd11b13f34d4218040b7d15a9fc8fd7b1aeae604023e1fa06` |
| `tests/integration/test_ptt_execution_lifetime.py` | `e5e5b0ac38d8e47db90d7f04cb985b01bd3ef75901787d9297dd146262ad0846` |
| `apps/core/src/tuntun_core/services/sessions/manager.py` (unchanged) | `5c5ed04d2e6334e4db4b3fe78b65d18c7d4f4b48334ca73c17f43734bf6d83a7` |
| `apps/core/src/tuntun_core/services/sessions/turn_coordinator.py` (unchanged) | `5f9d658e796d78d77d858b4072afb91cccaedbbc4548f703a6221e8e030bfb6b` |

This closes the two Important phase findings and adds the previously missing
Task3-local original Future and post-body child controls. Independent review and
the connected factory/wrapper/caller/supervisor acceptance gate remain root-owned;
this report does not claim full goal or production acceptance.
