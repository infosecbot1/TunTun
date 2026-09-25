# Global Privacy — Task 2 Brief

## Global Constraints

- Follow `docs/superpowers/specs/2026-09-21-global-privacy-reconciliation-design.md`.
- Existing Python 3.12, asyncio, native privacy authority, SQLCipher, pytest, Ruff and mypy only.
- No Git writes, installs, new dependencies, network, browser, listeners, SSH, VPN, Reachy hardware, paid providers, recording, installed databases, Keychain, credentials or commissioning.
- All edits use apply_patch; among the existing 430 dirty paths, change only assigned task overlaps and preserve every other path and all existing baseline artifacts.
- No native/reopen semantics, public BudgetPort, durable receipt schema or database schema changes.
- No production auto-enablement; native-unbound installed mode cannot issue usable scopes/proofs.
- Job effects retain 120 seconds; global effects retain 15 seconds; coordinator joins retain 1 second and budget reconciliation retains 2 seconds.
- Frozen operation_lifetime.py and its prerequisite tests are consumed, not edited by this plan.
- Audit/components remain independently started and retain their existing interfaces.
- Existing observe_closed work is implemented/frozen/task-reviewed; overall connected acceptance is HELD for the unexplained unchanged search cancellation timeout. Root may authorize individual tasks after the separately tracked prerequisite test-cleanup correction freezes. This does not accept the historical timing failure; its risk remains open for final qualification.
- Commands below run from the worktree root using its existing `.venv`; they are future verification instructions, not results. No commits/staging/push/PR steps apply.
- Root captures fresh `.superpowers/sdd/global-privacy-baseline.sha256` after the prerequisite test-cleanup fix freezes using expanded `--untracked-files=all` inventory. 430 was the pre-design count; do not overwrite the existing 426-path manifest or infer a current count from it.


### Task 2: Actual transport cleanup and retained-owner quiescence

**Files:** Create `apps/core/src/tuntun_core/services/privacy/transport_reconciliation.py`
and `tests/integration/privacy/test_transport_reconciliation.py`; modify
`apps/core/src/tuntun_core/services/sessions/manager.py` and
`apps/core/src/tuntun_core/services/sessions/turn_coordinator.py` only.

**Consumes:** Task 1 exact `boundary.issue_scope`, `require_current`, `drain`,
boundary-bound manager/coordinator; existing `sessions.active`,
`await sessions.cancel(turn_id, "privacy")`; existing receipt/key helpers.
**Produces:** `PrivacyTransportReconciliationAdapter(boundary)` with the two
required-scoped methods in spec, and the two `require_closed_cleanup_idle(observed)`
synchronous owner seams. Downstream IDs are `uuid5(target_id, idempotency_key)`;
target_id is job.job_id or recovery receipt.receipt_id. Use existing receipt
constructors/validators; global effect receipt carries target receipt UUID.

- [ ] Add RED real-owner tests: no-active but retained lexical body; no-active but
  old cancellation-resistant Reachy attempt in coordinator._background; concurrent
  manager finish finalizer/context lease; SAFETY_BLOCKED; live reconciliation owner;
  misleading Task subclass `.done()`; foreign scope/wrong exact job/key before
  cancel; cancellation of adapter waiter leaves real manager cancel owner live.
  Actual cancellation must unblock controlled search/PTT through existing edges;
  unregistered lexical owner stays pending until its own release gate.

```python
proof = await case.boundary.drain(scope)
proof.require_current(tracker=case.tracker)
assert case.sessions.active is None
assert not asyncio.Future.done(old_reachy_attempt)
with pytest.raises(RuntimeError, match="privacy_transport_cleanup_pending"):
    case.sessions.require_closed_cleanup_idle(scope.observation)
release_old_attempt.set()
await old_reachy_attempt
case.sessions.require_closed_cleanup_idle(scope.observation)
```

- [ ] Run `.venv/bin/pytest -q tests/integration/privacy/test_transport_reconciliation.py`.
  RED requires missing concrete adapter/seam or erroneous early completion.
- [ ] Add owner seams with observation checks before and after inspection:

```python
live = any(not asyncio.Future.done(task) for task in self._background)
live |= any(not asyncio.Future.done(task) for tasks in self._tasks.values() for task in tasks)
live |= any(not asyncio.Future.done(task) for task in self._cancelling.values())
live |= any(not asyncio.Future.done(task) for tasks in self._reconciliation_tasks.values()
            for task in tasks)
if live or self._active is not None or self._state is not CoordinatorState.IDLE:
    raise RuntimeError("privacy_transport_cleanup_pending")
```

  Also reject restart-required/blocked state. Manager checks actual retained
  `_operations` by base Future.done, `_context_leases` values, `_ending_turns`,
  `_ending_context_sessions`, active and delegates to its exact coordinator.
  Empty dict entries/terminal tasks alone must not cause perpetual denial.
- [ ] Add scoped receipt validation before side effects, then:

```python
self._boundary.require_current(scope)
async with asyncio.timeout_at(scope.deadline):
    active = self._boundary._sessions.active
    if active is not None:
        await self._boundary._sessions.cancel(active.turn_id, "privacy")
        self._boundary.require_current(scope)
    await self._boundary.drain(scope)
self._boundary.require_current(scope)
self._boundary._sessions.require_closed_cleanup_idle(scope.observation)
self._boundary.require_current(scope)
```

  Construct receipt only after these checks; do not cache success or add owner
  discovery/cancellation/recovery. Retain manager's shielding semantics.
- [ ] GREEN focused tests, then
  `.venv/bin/pytest -q tests/integration/test_turn_cancellation.py tests/integration/test_provider_operation_drain.py tests/integration/test_ptt_execution_lifetime.py`.
  Ruff owned files; independent reviewer verifies no-active is insufficient and
  no Reachy/background/task handles escaped cleanup.


## Execution and report contract

Do not discover, list, or kill OS processes. Track and poll exact tool-provided
process/session handles only; no process-list fallback for cleanup verification.

This extracted brief is not task authorization; wait for root dispatch. Work only the paths named in this task. TDD applies to new behavior, with genuine failing behavior/API invocation and honest first-green reporting where prior accepted tasks already implement a requirement. Never fabricate RED by weakening production. Use apply_patch; preserve other agents' work and all baseline artifacts. Source ownership expansion requires root coordination. Do not commit, stage, install or access live systems.

Write `.superpowers/sdd/global-privacy-task-2-report.md` with actual RED/GREEN commands/results, test selectors and warnings, files/hashes, self-review findings, unresolved concerns and terminal/live handle status. Rerun the named covering tests after fixes. Freeze owned files before reporting; return concise DONE/DONE_WITH_CONCERNS/BLOCKED/NEEDS_CONTEXT and report path. The root owns independent review and cross-task acceptance. Original historical search timing risk remains separately open.
