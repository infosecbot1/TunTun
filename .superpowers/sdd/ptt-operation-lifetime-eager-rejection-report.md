# Connected PTT eager creation rejection — corrective delta

2026-09-21. DONE. All checks below are terminal. No commits or Git writes.
Workdir: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

## Scope and causal finding

Read the assigned brief and final-review-v2 completely, the shared helper, actual
guard and execution-phase callers, existing final-fix disposal tests, and Task 6's
local gate/coroutine-state handling. Used systematic debugging, TDD and
verification-before-completion. Preserved existing work; authored only:

- `apps/core/src/tuntun_core/services/poc/operation_tasks.py`
- `tests/unit/poc/test_session_deadlines.py`
- `.superpowers/sdd/ptt-operation-lifetime-eager-rejection-report.md`

A rejecting factory can create an actual eager Task whose wrapper suspends at the
private startup gate, then raise without returning the owner identity. Directly
closing that suspended coroutine strands the Task on its unresolved gate. Because
retention never receives the Task, this also previously permitted a healthy drain.

The helper now cancels its gate on creation failure, closes the wrapper only in
`CORO_CREATED`, and otherwise latches `ATTACHMENT_FAILED`. The suspended wrapper
resumes with cancellation and becomes terminal through its own Task. The existing
disposal latch closes the unstarted original and invokes its optional hook once,
even though both synchronous rejection handling and wrapper finalization reach
disposal. Bare re-raise preserves the exact initial factory error/cancellation.

The first fix exposed a second path through the same defect: this environment's
Python 3.12 `asyncio.ensure_future` catches `RuntimeError` from `loop.create_task`
and calls the supplied coroutine's `close()` itself. Inspected its actual source
with `.venv/bin/python -c 'import asyncio, inspect; print(inspect.getsource(asyncio.ensure_future))'`.
Consequently, the already-normalized coroutine branch now passes
`asyncio.create_task` to the gate helper. It reaches the same configured loop task
factory exactly once, without retry or bypass, while keeping rejection cleanup
inside the helper. Root independently verified and approved this narrow choice.
Original Future identity, nonawaitable validation and untracked legacy branches
are unchanged.

## Behavioral evidence and TDD

The added 24-case matrix covers RuntimeError and CancelledError; actual eager
Task creation and ordinary preallocation rejection; no hook, successful nested
hook and failing nested hook; tracking and no-attachments-with-hook; direct
create, ensure and actual DeadlineGuard delegation. A forwarding coroutine probe
counts original close calls around a real native coroutine. Each eager factory
retains its real Task witness and verifies the wrapper is suspended before the
factory raises. Assertions verify primary exception identity, one factory call,
one original close, one hook invocation where applicable, no operation execution,
actual cancelled terminal Task and closed wrapper after one loop turn, and the
appropriate failed/healthy drain outcome. Bounded failure-only cancellation and
exception consumption occur after these observations in `finally`; factory and
lease cleanup also run on RED. No loop shutdown makes a success assertion pass.

An initial test run used an incorrect expected coverage error message in two
non-eager failing-hook controls: 14 failed, 10 passed, 217 deselected, one inherited
warning, 4.22s, exit 1; XML `/private/tmp/ptt-eager-rejection-red-20260921-01.xml`.
Corrected only that regex before the genuine clean RED below; source was unchanged.

```sh
.venv/bin/python -m pytest tests/unit/poc/test_session_deadlines.py -k rejected_factory_settles_actual_eager_owner -q --tb=short --junitxml=/private/tmp/ptt-eager-rejection-red-20260921-02.xml
```

Exit 1: `12 failed, 12 passed, 217 deselected, 1 warning in 1.71s`.
All twelve eager cases failed at `assert all(task.done() for task in witnesses)`
after a loop turn; the twelve preallocation controls passed. Teardown terminated
and consumed every synthetic Task, including the old closed-wrapper RuntimeError.

After the initial gate/state fix, ran:

```sh
.venv/bin/python -m pytest tests/unit/poc/test_session_deadlines.py -k 'rejected_factory_settles_actual_eager_owner or attached_factory_failure or nested_prestart_disposal or nested_disposal_failure or guard_discard_factory_rejection' -q --tb=short --junitxml=/private/tmp/ptt-eager-rejection-green-20260921-01.xml
```

Exit 1: `2 failed, 38 passed, 201 deselected, 1 warning in 1.09s`.
The ensure/RuntimeError preallocation case wrongly latched ATTACHMENT_FAILED
because ensure_future had already closed the wrapper. Its eager counterpart
reached terminal RuntimeError rather than cancellation for the same reason.
These real failures drove the normalized-coroutine creation correction.

After that correction:

```sh
.venv/bin/python -m pytest tests/unit/poc/test_session_deadlines.py -k 'rejected_factory_settles_actual_eager_owner or attached_factory_failure or nested_prestart_disposal or nested_disposal_failure or guard_discard_factory_rejection' -q --tb=short --junitxml=/private/tmp/ptt-eager-rejection-green-20260921-02.xml
```

Exit 0: `40 passed, 201 deselected, 1 warning in 0.91s`.

## Covering selection and statics

```sh
.venv/bin/python -m pytest tests/unit/poc/test_session_deadlines.py tests/unit/poc/test_voice_turn.py tests/unit/privacy/test_operation_lifetime.py tests/integration/test_ptt_execution_lifetime.py tests/unit/poc/test_session_supervisor.py tests/unit/poc/test_live_voice_turn.py -q --tb=short --junitxml=/private/tmp/ptt-eager-rejection-covering-20260921-01.xml
```

Exit 0: `679 passed, 1 warning in 17.38s`.
This includes the actual live_voice_turn unit path, ordinary/custom/eager success,
preallocation rejection, prestart cancellation, Future identity and phase-close
controls. No integration-test edit or wider ownership was needed.

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/services/poc/operation_tasks.py tests/unit/poc/test_session_deadlines.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/poc/operation_tasks.py tests/unit/poc/test_session_deadlines.py
.venv/bin/mypy --strict apps/core/src/tuntun_core/services/poc/operation_tasks.py
git diff --check
```

All exit 0. Outputs respectively: `All checks passed!`; `2 files already formatted`;
`Success: no issues found in 1 source file`; no diffcheck output. An earlier format
check requested one test-signature line reflow; that was applied before final
GREEN/covering/statics. Mypy emits only the inherited unused configuration note
for LocalAuthentication, Quartz and Security. Pytest emits only the inherited
LangChainPendingDeprecationWarning about the future allowed_objects default.

## Self-review and limits

- No live wrapper is closed by the helper, including via ensure_future's hidden
  RuntimeError cleanup. No operation can pass the cancelled private start gate.
- An unreturned started owner's identity remains unknowable to the helper, so its
  coverage fault intentionally persists after the witness becomes terminal. The
  helper cannot certify a healthy drain for that owner.
- Original/hook disposition and exact factory exception identity survive hook
  failure. The existing fault latch preserves ATTACHMENT_FAILED when it precedes
  a secondary disposal fault; preallocation hook failure remains
  SOURCE_CLOSE_UNPROVEN.
- No new API, admission logic, Task discovery, cancellation owner, factory retry,
  timeout change, dependency or infrastructure action was introduced. Task 6 is
  untouched. Root retains the installed/full gate and final integrated approval.
- Scope proves this bounded helper correction; it does not qualify full Phase 1,
  global privacy, search handoff, hardware, providers or live/home operation.
- No unresolved implementation concerns found in this bounded self-review.

## Frozen SHA-256

```text
a8a83158b987e8e305898ec3f2fb633cc6e6277c2b72c4be70be59f658b50800  apps/core/src/tuntun_core/services/poc/operation_tasks.py
2eae77789397f7a90dac8c9f9b4871414187da607744027a8a6ce661015d2fae  tests/unit/poc/test_session_deadlines.py
```

The report's own hash is returned separately to avoid a self-referential digest.
