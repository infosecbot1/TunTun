# Task 4 implementation report

Status: implementation frozen for independent review. This is component evidence,
not final acceptance of the connected operation-lifetime change.

## Scope

Edited only:

- `apps/core/src/tuntun_core/services/poc/session_supervisor.py`
- `tests/unit/poc/test_session_supervisor.py`
- this report

No Git writes, installs, dependencies, live/provider/network/hardware/database or
credential access. All fixtures are offline. Existing source/test changes outside
the assigned paths were untouched.

## Implementation

- Optional execution phase supplies the exact same attachments to the supervisor
  and its DeadlineGuard. Initialized supervisor binds inside run's try, before
  its first await. Pending interrupts are checked after runtime owners exist.
- Task-free `request_operation_cleanup` checks exact turn/value and finite float
  timestamp, latches the existing output fence/interrupt, preserves the original
  deadline anchor and stronger signals. Async lane cleanup remains in its owner.
- All explicit task/Future creation sites route through guard helpers. Ordinary
  `_tasks` tracking remains separate from operation retention. Tracking,
  timestamp, unstarted-coroutine cleanup, terminal source-close, and late-close
  callbacks have distinct reserved completion tickets, installed before startup.
- A provider disposal ticket is reserved before provider execution and stored
  independently of its pointer. Success transfers to `_playback` before finishing
  its ticket. Late/error disposal wipes the real bytearray and clears the pointer
  within that ticket processor. Original cleanup still runs on attachment or
  callback-installation failure, with sticky coverage faults denying qualification.
- Failed provider task creation and cancellation before its first instruction
  clear the handed-off CapturedTurn. Locally unstarted wrappers are closed;
  state checks avoid closing already-running borrowed coroutines.
- Actual final teardown is retained before execution. Factory rejection attempts
  teardown in the same body. Canceled-before-start/abrupt teardown faults coverage
  and attempts remaining teardown. Terminal source-close failures fault coverage,
  including failures encoded as incomplete teardown rather than raised errors.
  A genuine unfinished retained provider plus disposal ticket stays pending and
  can qualify only after its actual late PCM wipe.
- Future-returning close operations retain the original Future and a distinct
  source-close processor, including a deliberately early-returning Future subclass.
  A later actual close error cannot qualify drain.

## TDD evidence

Initial three behavioral REDs:

1. Actual cancellation-suppressing provider, completed with its genuine late
   callback held: old supervisor lacked retained-owner coverage and could not
   provide healthy pending-to-wiped qualification.
2. Provider task creation rejection left captured PCM unchanged.
3. Final teardown task creation rejection escaped without actual teardown.

Subsequent observed REDs established terminal input-close returning incomplete
could leave healthy drain, canceled-before-start final teardown lacked its fault,
the original early-returning close Future was not retained, its later error could
qualify drain, synchronous provider transport-close failure lacked its fault,
and failed bridge-close task creation left an unstarted coroutine open.

Controls cover successful playback transfer under default/eager factories,
callback rejection, one-ticket capacity, a failing startup hook, provider
pre-start cancellation/capture clearing, repeated cleanup signals, and a real
PttExecutionPhase/SessionManager/coordinator path both before supervisor binding
and during final ACK. Normal media remains intact until playback consumes it;
final ACK has no duplicate ACK or post-ACK abort.

The late-provider test holds only callback dispatch on a real Task; the provider,
supervisor teardown, operation registry, actual bytearray, and disposal processor
all remain real. The connected phase tests use the real session registration and
coordinator with existing offline budget/Reachy port fixtures.

## Final verification

Command:

```text
.venv/bin/pytest -q tests/unit/poc/test_session_supervisor.py tests/unit/poc/test_session_deadlines.py tests/unit/poc/test_voice_turn.py tests/unit/poc/test_live_voice_turn.py tests/integration/test_ptt_execution_lifetime.py
```

Result: **529 passed**, one pre-existing LangChain pending-deprecation warning,
12.01 seconds. No coroutine/resource warnings in final verification.

```text
.venv/bin/ruff format apps/core/src/tuntun_core/services/poc/session_supervisor.py tests/unit/poc/test_session_supervisor.py
# 2 files left unchanged
.venv/bin/ruff check apps/core/src/tuntun_core/services/poc/session_supervisor.py tests/unit/poc/test_session_supervisor.py
# All checks passed!
.venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/services/poc/session_supervisor.py
# Success: no issues found in 1 source file
```

Strict mode is configured in pyproject.toml. Mypy reports the existing unused
macOS module override note. The source has no raw asyncio create_task/ensure_future
sites remaining; its only callback-installation site is the guarded helper.

Frozen SHA-256:

```text
a083209f70b149c394bd8e3032b53978ca7fd7ae6fa2c9ef574faec839b6e644  apps/core/src/tuntun_core/services/poc/session_supervisor.py
3a432802202e2b5d0f64cb0ebafa6fdec47dd1200a73dc629cd54ca268ffa9bc  tests/unit/poc/test_session_supervisor.py
```

Independent task/final review and the root's full connected caller/factory
acceptance remain required. No claim is made for installed/live commissioning,
global privacy worker coverage, search handoff, or the remaining Phase 1 scope.

## Review v1 remediation / v2 freeze

Read `.superpowers/sdd/ptt-operation-lifetime-task-4-review-v1.md` completely and
addressed both Important findings. The two assigned source/test files are frozen
again. The corrected final covering rerun passed; independent rereview remains
required.

### Finding 1: nested send/provider-close operation disposal

Disposition: fixed. `_create_task` can reserve an independent synchronous
unstarted-candidate disposal processor before releasing the owner startup gate.
Both wire-send and provider-close paths supply state-checked candidate disposal.
Creation failure also performs this disposal synchronously. The PCM send closure
captures its exact candidate rather than a subsequently reassigned loop variable.

Observed behavioral RED command:

```text
.venv/bin/pytest -q tests/unit/poc/test_session_supervisor.py -k nested_operation_is_disposed
# 4 failed: pcm_send/provider_close × creation/pre_start_cancel;
# each actual original coroutine remained CORO_CREATED.
```

The identical command after the implementation: **4 passed**. Tests require
CORO_CLOSED and a cleared coroutine frame; send failure can qualify only after
actual disposal, while provider-close failure remains coverage-faulted. Two
additional real borrowed-coroutine controls prove already-running candidates
remain suspended, uncanceled, and finish through their existing owner.

### Finding 2: observer errors masked by other pending work

Disposition: fixed. Actual teardown exceptions latch SOURCE_CLOSE_UNPROVEN
independently of other pending owners. Pipeline and deadline quarantine owners
reserve terminal source-close processors before execution, so exceptions that
arrive after teardown returns remain sticky. Original Future-returning pipeline
observers receive the same source-close processing. Merely unfinished work and
false quarantine observations do not become terminal exceptions by inference.

The deadline-observer creation path now records its error and continues the
remaining teardown. This is necessary to install real late-provider PCM disposal
even when that observer factory fails synchronously.

Observed behavioral RED command (after fixing fixture collection/monkeypatch
issues, before production observer changes):

```text
.venv/bin/pytest -q tests/unit/poc/test_session_supervisor.py -k observer_failure_cannot_be_masked --tb=short
# 6 failed: pipeline/deadline × factory/immediate/late.
# Five had no sticky fault after the provider settled; the deadline-factory
# case additionally left the real returned playback buffer unwiped.
```

After implementation, those six cases plus the original healthy pending/late
PCM-disposal control passed (**7 passed**). A broader targeted run containing
both findings, borrowed-coroutine controls, normal/eager playback transfer,
callback/capacity/hook failures, and the original late-provider control passed
**18 tests**.

### Verification and known cross-component failures

The full required covering command was executed twice during remediation:

```text
.venv/bin/pytest -q tests/unit/poc/test_session_supervisor.py tests/unit/poc/test_session_deadlines.py tests/unit/poc/test_voice_turn.py tests/unit/poc/test_live_voice_turn.py tests/integration/test_ptt_execution_lifetime.py
```

- First run: **551 passed**, 13.47 seconds.
- Final exact-source rerun after replacing a lambda with its typed equivalent:
  **558 passed, 2 failed**, 23.25 seconds. Concurrent phase additions expanded
  the collected set. Both failures were
  `test_execution_phase_retained_child_outlives_body[False/True]`, timing out on
  an event in `tests/integration/test_ptt_execution_lifetime.py`. Neither test
  invokes the supervisor. The failures were reported to the root and delegated
  phase owner; those files were not edited here. This failed run is retained as
  evidence and is not a green covering result.

Independent supervisor/deadline/voice/live confirmation:

```text
.venv/bin/pytest -q tests/unit/poc/test_session_supervisor.py tests/unit/poc/test_session_deadlines.py tests/unit/poc/test_voice_turn.py tests/unit/poc/test_live_voice_turn.py
# 525 passed, 13.41 seconds.
.venv/bin/ruff check apps/core/src/tuntun_core/services/poc/session_supervisor.py tests/unit/poc/test_session_supervisor.py
# All checks passed!
.venv/bin/ruff format apps/core/src/tuntun_core/services/poc/session_supervisor.py tests/unit/poc/test_session_supervisor.py
# 2 files left unchanged
.venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/services/poc/session_supervisor.py
# Success: no issues found in 1 source file
```

Every pytest run above emitted the existing LangChain pending-deprecation
warning; strict mypy emitted the existing unused macOS override note. These are
disclosed, separately ledger-owned conditions, not new Task 4 acceptance evidence.
Final green runs emitted no unawaited-coroutine/resource warnings.

V2 frozen SHA-256 (supersedes the V1 source/test hashes above):

```text
41a00ebd5b0f795791ddbc48c1ad62589add7076441d25ca9e3fb5935f7a7e3f  apps/core/src/tuntun_core/services/poc/session_supervisor.py
002636650797444ee94e3d12ab6e20d54bd1ab90d8fa1dca603c68380d2b1072  tests/unit/poc/test_session_supervisor.py
```

### Corrected final covering gate

The phase owner reported that the two failing phase fixtures had used a
cancellation-only event during normal finish; they were corrected to observe
the actual `TurnDrain.wait` call and delegate to the original implementation.
No Task 4 source/test changes were made during that correction. On the root's
cue, the same full required covering command was rerun:

```text
.venv/bin/pytest -q tests/unit/poc/test_session_supervisor.py tests/unit/poc/test_session_deadlines.py tests/unit/poc/test_voice_turn.py tests/unit/poc/test_live_voice_turn.py tests/integration/test_ptt_execution_lifetime.py
# 560 passed, 1 known LangChain pending-deprecation warning, 12.61 seconds.
```

Both V2 SHA-256 hashes above were rechecked immediately before this final gate
and matched. The earlier 558-pass/2-failure result remains recorded above.
The assigned implementation, tests, and report are now frozen for independent
Task 4 rereview; full connected acceptance remains with the root.
