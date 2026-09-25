### Task 2: Coordinator/session consumer and durable pre-reserve regression

**Files:** Modify services/sessions/turn_coordinator.py and manager.py under
apps/core/src/tuntun_core; create tests/integration/test_provider_operation_drain.py
and tests/integration/budget/test_provider_operation_budget_drain.py. Report
.superpowers/sdd/provider-operation-drain-task-2-report.md.

- [ ] First record behavioral RED with actual coordinator/AttemptRunner/real
  BudgetGuard, private SQLCipher UoW and synthetic physical port. Gate first actual
  reserve commit/exit while runner has no registered reservation/task; cancel turn
  and prove scan currently precedes producer terminal. Keep original UoW/runner
  identities; Events release/real task joins in finally. Assert durable row/binding
  and scan order, not only task counts. Initially test uses current constructors;
  add new explicit tracker arguments after Task1 API exists.
- [ ] Extend coordinator constructor operations optional, exact authority pairing,
  start household_id optional (required with tracker), binding/drain lifecycle and
  require_operation_join_allowed. Manager passes household for tracked fresh and
  deferred start, checks original requester before owned finish/cancel paths.

```python
self.require_operation_join_allowed(turn_id)
drain = self._operations.seal_turn(self._operation_binding)
self._operation_drain = drain
self._state = CoordinatorState.CANCELLING
```

Preserve untracked legacy behavior; call no new drain method under lock that waits.
After actual registered-task join, await drain using loop.time()+tracked timeout;
require_drained immediately before budget task spawn. Any drain fault/timeout
skips reconciliation and latches SAFETY_BLOCKED with content-free code. Retire
healthy sealed empty binding before IDLE release. Recovery reuses sealed binding.
- [ ] Add actual session regressions for normal finish, original requester direct/
  manager self-join including existing operation, blocked drain, cancelled waiter,
  timeout and recovery after true completion, wrong authority/household and native
  stale deferred behavior. Complete SQL test once runner integration is present;
  cancellation during genuine UoW must not lose the committed row from scan.
- [ ] Run new suites plus test_turn_cancellation.py, test_session_exclusivity.py,
  test_native_session_admission.py, test_native_session_admission_queue.py and old
  budget/test_turn_cancellation_drain.py; Ruff/format ownedfiles/strict2sources.
  Freeze exact task packet and independently review spec/quality.

