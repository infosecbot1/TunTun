# Global Privacy Task 2 — Preflight

Status: prepared; no source/test edits or test runs performed.

## Exact implementation seams

- Create `apps/core/src/tuntun_core/services/privacy/transport_reconciliation.py` with
  `PrivacyTransportReconciliationAdapter(boundary)` and the two spec signatures. Require
  exact `PrivacyReconciliationBoundary`/`PrivacyEffectScope`, exact target identity
  (`scope.target is job` or the scoped `PrivacyRecoveryReceipt`), and validate the supplied
  key before any session cancellation.
- Existing helpers in `services/privacy/post_response_jobs.py`:
  `privacy_effect_idempotency_key`, `privacy_global_effect_idempotency_key`,
  `PrivacyPostResponseEffectReceipt.for_job`, `require_effect_receipt_matches_job`, and
  `require_global_effect_receipt_matches`. Downstream IDs are
  `uuid5(job.job_id, idempotency_key)` and
  `uuid5(scope.target.receipt_id, idempotency_key)`. The global receipt's `job_id` carries
  the scoped recovery `receipt_id`.
- Adapter order: validate scope target/generation/key; `boundary.require_current(scope)`;
  within `asyncio.timeout_at(scope.deadline)`, cancel `boundary._sessions.active` with
  reason `"privacy"` if present, recheck current, then `await boundary.drain(scope)`;
  outside the timeout recheck current, call
  `boundary._sessions.require_closed_cleanup_idle(scope.observation)`, recheck current,
  then construct and validate the effect receipt. Do not cache or discover/cancel owners.
- Add `SessionManager.require_closed_cleanup_idle(observed)` in
  `services/sessions/manager.py`. Bracket inspection with delegation to its exact
  coordinator. Pending means: any `_operations` value for which
  `not asyncio.Future.done(task)`, any nonzero `_context_leases` value, either ending set,
  or `_active is not None`. Terminal retained tasks and empty dict entries do not block.
- Add `TurnCoordinator.require_closed_cleanup_idle(observed)` in
  `services/sessions/turn_coordinator.py`. Use
  `operation_lifetime._require_exact_closed_observation` before and after the synchronous
  scan. Reject non-IDLE state, `_active`, `_process_restart_required`, or a live task in
  `_background`, `_tasks`, `_cancelling`, or `_reconciliation_tasks`, always using the
  base `asyncio.Future.done(task)` descriptor (never overridable `task.done()`). Raise only
  `RuntimeError("privacy_transport_cleanup_pending")` for non-quiescent owner state.

## Focused real-owner tests

- Create `tests/integration/privacy/test_transport_reconciliation.py` on the Task 1
  `NativeCase`/`make_native_case` harness in
  `tests/integration/privacy/global_reconciliation_support.py`; use bounded asyncio
  timeouts and always release/join every task in cleanup.
- Cover job and global receipt identities/UUID5s plus foreign scope, equal-but-not-identical
  job, wrong key, and wrong global generation before `cancel_started`/Reachy side effects.
- No-active tracker lease: admit directly on the composed tracker, enter an unregistered
  lexical body, close/capture, and prove adapter drain stays pending until its release.
- Actual search edge: reuse the lightweight fake dependency assembly from
  `tests/integration/search/test_search_operation_handoff.py`, replace its tracker and
  admission resolver with the native case, track the real `ControlledSearchWorkflow`
  caller on the coordinator, and prove adapter cancellation drives its existing failure/
  close path to tracker quiescence.
- Actual PTT edge: use real `PttExecutionPhase`; bind a small supervisor that signals its
  owner to call `close_execution`. The coordinator's sealed PTT cleanup registration must
  deliver that signal, and the adapter must wait for the gated transport close.
- Produce an old Reachy owner naturally: first `stop_all` attempt ignores cancellation
  until a gate, second succeeds. Cancellation reaches IDLE/no-active while the first task
  remains in `_background`; adapter must fail pending until that exact task terminates.
- Direct seam cases: manager finish finalizer held by `active_context_lease`, induced or
  explicit SAFETY_BLOCKED/restart-required state, live `_reconciliation_tasks` owner,
  terminal-only retained entries, and an `asyncio.Task` subclass whose overridden
  `.done()` lies. A cancelled adapter waiter must leave the real shielded manager cancel
  operation live; releasing its lexical owner lets that operation finish and a fresh
  attempt succeed.

## Known interfaces/risks

- Task 1 boundary is present with the published `issue_scope`, `require_current`, and
  `drain` interfaces and retains exact `_sessions`/`_coordinator` owners.
- `PrivacyRecoveryReceipt` is currently a plain dataclass with no dedicated validator;
  use exact type/identity and its exact `receipt_id`, `authority_generation`,
  `local_authority_closed`, and base idempotency key, then the existing global effect-key
  helper/receipt validator.
- The current worker still calls transport/budget adapters without `scope`; that is the
  later worker-integration task, not a Task 2 source expansion. Task 2 should implement
  only the published scoped signatures.
- Manager/coordinator done callbacks can lag task completion by one loop turn. Filtering
  retained objects with base `Future.done` is required to avoid both false pending and a
  misleading Task-subclass bypass.

Future verification: focused new integration file, then the three brief-named regression
files, then Ruff on the four owned source/test paths. No command has been run in preflight.
