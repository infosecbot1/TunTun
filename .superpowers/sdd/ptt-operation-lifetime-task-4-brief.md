### Task 4: Supervisor owners and actual late disposal

**Files:** Modify `apps/core/src/tuntun_core/services/poc/session_supervisor.py`
and `tests/unit/poc/test_session_supervisor.py`.
**Report:** `.superpowers/sdd/ptt-operation-lifetime-task-4-report.md`.
**Consumes:** Task2 guard helpers and Task3 optional phase.
**Produces:** supervisor optional `execution: PttExecutionPhase | None = None`,
same-capability guard and synchronous `request_operation_cleanup(*, turn_id,
triggered_at)`; no additional public cancellation owner.

- [ ] RED actual late provider result: gate a real provider Task, allow existing
  supervisor teardown/phase body to exit, settle provider before late callback
  dispatch and assert operation drain is still pending until actual PCM is wiped.
  Add normal successful playback transfer control so premature wiping fails.
- [ ] Bind initialized supervisor inside run's try before first await; task-free
  request only latches stronger-signal-preserving cleanup/output fence/interrupt.
  After needed writer/reader setup explicitly `_raise_interrupt()` before normal
  work. Factor synchronous signal latching, keep existing async lane cleanup owner.
- [ ] Route every explicit create_task through guard's tracked gate, retaining
  actual owners before execution. Keep ordinary `_tasks` semantics distinct from
  registry observation. Reserve settled/timestamp/late-close processor tickets
  before callback registration. _wait_task retains underlying Task before shield.
  `_track` uses a ticket processor around existing terminal/error logic.
- [ ] Reserve provider disposal ticket before startup and keep it independently
  of `_provider_task`. On success first assign self._playback then discharge; on
  error/late completion wipe and clear pointer inside its processor:

  ```python
  def dispose(scoped):
      self._wipe_completed_provider_result(done)
      if self._provider_task is done:
          self._provider_task = None
  disposal_ticket.finish(dispose)
  ```

  Run original cleanup even if ticket installation failed; fault prevents false
  qualification. CapturedTurn handed off before provider creation must be cleared
  if creation fails. Close unstarted wrappers, not a live foreign coroutine.
- [ ] Retain final teardown before execution. Creation failure attempts same-task
  teardown; abrupt/unproven teardown faults even if transport closed. Verify
  final-teardown factory failure, provider creation with captured PCM, final ACK
  cancellation, hooks/capacity/callback failures and repeated signals. Preserve
  all legacy unit behavior in None mode. Run supervisor, deadlines, voice/live
  pipeline and phase suites; Ruff/format2files/strict supervisor; report/review.

