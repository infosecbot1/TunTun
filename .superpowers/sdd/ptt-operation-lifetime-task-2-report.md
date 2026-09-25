# Task 2 — guard and shared cleanup ownership

Status: implementation and focused/covering verification complete; frozen for
independent review. This is not full connected acceptance.

## RED

Ran `.venv/bin/pytest -q tests/unit/poc/test_session_deadlines.py -k original_future_survives`
before production changes. One real guard regression failed at the intended
assertion: `drain.require_drained()` did not raise `operation_pending` after an
invalid deadline returned while the unhashable original Future remained pending
and uncancelled. Used `_Clock`, `PrivacyOperationTracker(None)`, actual
`DeadlineGuard.run`, lexical finish and seal. Task 1 had not yet added attachments,
so the initial diagnostic used the existing constructor; the fixture now supplies
the frozen `lease.attachments` capability.

Two further focused REDs were captured before correction:

- Real `guard.run` work-factory failure left the original operation coroutine's
  `cr_frame` alive after returning the exact factory exception.
- Actual shared-helper pre-start cancellation let the real registry done callback
  report drained before the original coroutine was closed (`premature == [True]`).
  The fixture inserts its inspection immediately after the registry's registered
  done callback, without assuming another loop tick or replacing task cancellation.

Both subsequently passed. The latter now proves a distinct disposal ticket keeps
the operation pending regardless of registry/disposal callback order.

## Implementation

Added shared `operation_tasks.py` primitives and optional guard attachments. All
nine explicit guard creation sites and three shared voice-close sites use the
helpers. Real incoming Futures are attached before first await and keep identity.
Current-task rejection precedes attachment. Guard timestamp processing reserves a
separate ticket at actual callback installation; ordinary processing, quarantine,
and unhashable fallback continue after hook failure. Processing failure faults.

Tracked task creation invokes the original factory once behind a private gate,
retains the actual returned owner, installs completion processing, invokes
`before_start`, then releases the gate. Untracked helpers use raw asyncio paths.
Unstarted locally owned coroutines close after creation failure or pre-start
cancellation. Shared close helpers retain borrowed targets before observers.
Unstarted disposal has its own reserved completion ticket. Disposal exceptions
fault SOURCE_CLOSE_UNPROVEN, failed processing does not discharge the ticket, and
the first task cancellation is preserved. Work-factory failure also closes the
guard's original unstarted input coroutine before reraising the exact error.

## Frozen helper signatures

`_create_attached_task[T](coroutine: Coroutine[Any, Any, T], *, operation_attachments:
OperationAttachments | None, name: str | None = None, before_start:
Callable[[asyncio.Task[T]], None] | None = None) -> asyncio.Task[T]`.

`_ensure_attached_future[T](operation: Awaitable[T], *, operation_attachments:
OperationAttachments | None, before_start: Callable[[asyncio.Future[T]], None] |
None = None) -> asyncio.Future[T]`.

Guard methods expose the same signatures without `operation_attachments`.
In tracked mode guard methods install their own completion timestamp ticket before
the supplied callback. Execution phase uses the shared module directly.

## Verification

After Task 1's types landed:

- Focused attached/original-Future/shared-close run: 21 passed, 337 deselected.
- `.venv/bin/pytest -q tests/unit/poc/test_session_deadlines.py tests/unit/poc/test_voice_turn.py tests/unit/privacy/test_operation_lifetime.py tests/unit/poc/test_live_voice_turn.py`:
  443 passed in 5.77s before the last two focused edge fixtures were added.
- Final edge fixtures cover failed unstarted disposal and foreign-loop input:
  2 passed, 189 deselected. Final covering rerun: **448 passed in 5.76s** (includes
  additional registry fixtures landing concurrently). Ruff final check passed,
  all five files already formatted, strict three-source mypy passed.
- Ruff check passes for the three owned sources and two owned tests; formatting
  applied only to those five files.
- `.venv/bin/mypy --strict apps/core/src/tuntun_core/services/poc/operation_tasks.py apps/core/src/tuntun_core/services/poc/deadlines.py apps/core/src/tuntun_core/services/poc/voice_turn.py`:
  Success, no issues in three source files.

Test output retains one preexisting LangChainPendingDeprecationWarning. Mypy
reports the existing unused platform-module override note.

Fixtures cover original pending unhashable Future, borrowed close Future after
observer cancellation, actual default/custom/eager factory execution, exact one
factory invocation and names, pre-start cancellation, creation failure identity
and cleanup, hook failure with ordinary fallback quarantine, completion callback
and processor failure, current-owner rejection, and 140-task turnover at one
retained-record capacity.

Future-returning `ensure_future` legacy semantics were checked against installed
Python 3.12: the loop=None path preserves Future identity without cross-loop
validation. Tracked foreign-loop input faults at the registry boundary while
ordinary ownership proceeds and never cancels the borrowed Future. No new
untracked policy was introduced.

No Git writes, installs, external services, or live dependencies were used.
