# Search capture support implementation report

Date: 2026-09-24

## Scope completed

Created only the authorized test-support helper:

- `tests/fixtures/search_subject_capture.py`

The helper is the complete Task 1 source from the pinned capture-fixture plan. It:

- creates a persisted adult with the caller's real SQLCipher unit-of-work factory;
- opens the requested admission through the real `SessionManager` and `TurnCoordinator`;
- obtains the subject through `_ProductionSearchTurnAuthorityProvider` and the personalized context provider;
- keeps the exact provider context and production-issued subject for handoff transfer;
- keeps setup transaction originals separate from the caller's operation originals;
- reuses and validates a real tracker authority without reopening it, or creates a source-only isolated authority when the tracker authority is `None`;
- retains setup roots globally before the first await and registers original setup failures in shared database cleanup errors;
- creates and registers the real session finish task before its first wait, retains it across timeout/cancellation, and preserves a primary body error while noting cleanup failure;
- does not synthesize a subject snapshot, cleanup receipt, cloud consent, private reset, process guard, factory, epoch, or durable search-cleanup proof.

No production, migration, callsite, existing test, dependency, or Git state was changed by this implementation task.

## Exact source hashes

- Pinned plan SHA-256: `8dd014420576a83cef84c3a56934a3d419401f5e7b4f70400edcbf0a6db8b206`
- `tests/fixtures/search_subject_capture.py` SHA-256: `7a12539b61b850b3e9ada38d227a5dd745515a047bd7cd6caa507e4eac3d1605`

## Source concerns and remaining ownership

No actual API mismatch was identified while transcribing the approved helper source. The helper intentionally refers to private production surfaces named by the pinned plan; their runtime compatibility remains for ROOT's independently owned test module and released verification gates to establish.

ROOT still owns the support tests, `_owner`/callsite adaptation, process-binding compatibility review, finite runtime/static verification, and the full durable integration. This helper alone does not establish cloud consent, authenticate a human, complete durable cleanup, quiesce deletion, qualify hardware, or recover a restart. Phase 1 and the durable repair remain unfinished.

## Verification status

Source checkpoint only. Per the task gate, no Python execution, import, formatter, linter, type check, or test command was run. The helper has not been runtime-validated. ROOT must explicitly release and run the finite checks described in the task brief using the existing environment and bounded runner.

## Review fix: isolated failure-custody source checkpoint

Added only the two authorized fault-test paths:

- `tests/fixtures/search_capture_fault_probe.py`
- `tests/integration/search/test_search_subject_capture_fixture_faults.py`

The five child scenarios cover projection setup failure after genuine SQL seed and
session admission; an entered real writer held across rejected close and then
rolled back/exited; cancellation of only a capture-close waiter; the helper's real
ten-second wait timeout; and targeted finish-coroutine task-construction failure.
Primary body exceptions are preserved for waiter and construction failures. The
actual rejected coroutine is checked closed; retries use actual session barriers,
and wait retries retain the same helper task with exactly one database registration.

Each probe explicitly drives the actual `_database_at.__aexit__` and requires the
exact first sticky shared error. After refusal it checks the original database
custody, engine/pool, factory, process lease, present scratch database, empty
shutdown list, and unclosed factory registration. No sticky error is cleared.
Retained database roots stay reachable until normal process exit; the parent reaps
the exact child PID, verifies normal return code and inherited process group, and
checks the refused-finalizer scratch file remains. Child stderr is preserved.
The parent has a 40-second communicate bound and a five-second kill/reap fallback;
no child creates a separate process group.

ROOT superseded the brief's Reachy gate for the two wait scenarios after source
inspection found the real coordinator's short safety-attempt timeout prevents a
ten-second stop gate. The implementation instead holds a real
`SessionManager.active_context_lease`, passively observes and delegates the exact
manager `_wait_for_context_leases`, and verifies both the genuine internal manager
finish operation and helper finish task remain pending. It then exits that exact
context lease before retry. No safety threshold, fake wait outcome, production
source, or helper source is altered.

Source SHA-256 at this checkpoint:

- Fault probe: `e4ebfbca3b24f0e16be5428f9113f341c54fd34cd1a1708f6a7bae661634b500`
- Five-case parent: `6d201f3195bdc4ce2a94b6b881abab0879e9152d0c9ac6ca9dcd929042380505`

No Python execution/import, runtime test, static check, formatter, Git operation,
dependency operation, network action, or deletion was performed by this subtask.
ROOT owns release and all finite runtime/static verification. There is no runtime
passing claim at this source-only checkpoint, no in-process database cleanup
claim, and no change to the fullgoal/Phase 1/durable acceptance holds.

### ROOT source-review correction before runtime

Removed the incorrect universal assertion that factory registration stays open:
the real factory closes original registration on first allocation independently
of shutdown. The probe now requires `_shutdown_task is None` alongside the
existing unclosed/unclosing factory and empty custody shutdowns, and checks that
registration state is unchanged across the actual database finalizer attempt.
This supersedes the earlier report's "unclosed factory registration" wording.

Corrected probe SHA-256:
`d1dc4e28ac8b03ef2dbe6c3d488336af2a871a3f533a73df20da7ff214c4afda`.
The parent source hash is unchanged. This correction remains source-only; no
runtime/import/static/formatting command was run.
