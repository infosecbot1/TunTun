# Final-v2 fix: rejected eager task creation

Read `.superpowers/sdd/ptt-operation-lifetime-final-review-v2.md` completely. It
contains the entire one-Important finding and a terminal, self-cleaning actual
Task reproduction. This is the final corrective delta of the existing connected
PTT lifetime plan, not a new architecture or full Phase 1 qualification.

## Ownership and constraints

Work only in the existing `live-cloud-production-composition` linked worktree.
Own `apps/core/src/tuntun_core/services/poc/operation_tasks.py` and
`tests/unit/poc/test_session_deadlines.py`, plus your named scratch report. If a
real phase-close regression needs `tests/integration/test_ptt_execution_lifetime.py`,
request that bounded addition before editing it. Preserve all prior uncommitted
changes. No Git writes, installs/dependencies, network/listeners, hardware/providers,
credentials, production DB, process discovery/killing, or timeout loosening.
Use existing .venv and apply_patch. Minor internal choices are preapproved.

## Required behavior

On creation failure, settle/cancel the private startup gate without closing a
running/suspended wrapper. Dispose the unstarted original and its optional nested
hook exactly once. Preserve the exact initial factory error or cancellation.
Do not retry or bypass the configured task factory. If an owner has actually
started but its identity is not returned and completion coverage cannot be proven,
latch the existing appropriate coverage fault; a healthy drain is forbidden.
No global Task discovery, new cancellation owner, admission change or new API.
Root-confirmed stdlib nuance: ensure_future closes a supplied native coroutine
on RuntimeError from loop.create_task. After genuine Future passthrough and
awaitable normalization, tracked ensure may use asyncio.create_task for its gated
wrapper, invoking the same configured factory once. This small internal correction
is approved; raw legacy behavior and synchronous argument validation stay intact.
Keep the no-attachments/no-hook legacy path and ordinary preallocation-rejection
and prestart-cancellation contracts intact. Read the current helper, actual guard
and phase callers, existing final-fix regressions, and Task 6's analogous local
gate/coroutine-state handling before choosing the minimal fix.

## TDD and acceptance

First reproduce through actual eager asyncio.Task creation followed by a factory
raise, and capture a genuine RED before source edits. Retain the actual created
Task as witness. Assert it becomes terminal without diagnostic cancellation or
loop shutdown on GREEN; bounded failure-only teardown must not make assertions
pass. Verify original coroutine/hook disposition once, exception identity, no
original operation execution, no factory retry, and failed coverage where needed.
Cover original RuntimeError and CancelledError, with/no hook where meaningful;
preserve non-eager reject and prestart cancellation controls. Use Events/loop
turns rather than wall-clock delays. Test helpers must restore the factory and
clean up their own synthetic Tasks even on RED.

Run focused tests while iterating, then one covering selection:
`tests/unit/poc/test_session_deadlines.py`, `tests/unit/poc/test_voice_turn.py`,
`tests/unit/privacy/test_operation_lifetime.py`,
`tests/integration/test_ptt_execution_lifetime.py`,
`tests/unit/poc/test_session_supervisor.py`, and the actual live_voice_turn unit
test path if present. Record exact command/output and use a unique JUnit XML path.
Run Ruff check and format check for edited Python, strict mypy on helper, and
full git diff --check. Do not repeat installed/full-root gate; root owns it.

Write `.superpowers/sdd/ptt-operation-lifetime-eager-rejection-report.md` with
root cause, RED/GREEN commands and terminal results, covering command/output,
all changed paths and frozen SHA-256 hashes, self-review and concerns. Report
DONE only when all relevant checks are terminal. No commits. Return under 15 lines.
