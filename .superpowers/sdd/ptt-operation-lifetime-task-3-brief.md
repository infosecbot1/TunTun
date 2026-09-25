### Task 3: Same-task phase and Reachy-first session request

**Files:** Create `apps/core/src/tuntun_core/services/poc/ptt_execution.py` and
`tests/integration/test_ptt_execution_lifetime.py`; modify
`apps/core/src/tuntun_core/services/sessions/manager.py` and
`apps/core/src/tuntun_core/services/sessions/turn_coordinator.py`.
**Report:** `.superpowers/sdd/ptt-operation-lifetime-task-3-report.md`.
**Consumes:** Task1 lease/attachments; Task2 gated helper where used for close.
**Produces:** `PttExecutionPhase`, `ExecutionCloseReport` and
`PttCleanupRegistration`; exact spec signatures and manager registration method.

- [ ] Use real manager/coordinator/tracker with existing `_composition` scheduling
  fixture from test_provider_operation_drain. Write RED holding actual transport
  close, launch external session cancel and observe first Reachy attempt/request
  ordering and no budget scan until phase body/children finish. Also normal finish
  after phase disposal must succeed without request or original-requester self-join.
- [ ] Implement coordinator single registration and identity disposal. Seal stores
  sealed bit and captured registration only; barrier delivers original loop time
  after existing first-attempt-start gate and before tracked cancellations:

  ```python
  # Existing successful first-attempt-start check precedes this block.
  if registration is not None and registration.is_live:
      registration.deliver(triggered_at=asyncio.get_running_loop().time())
  # Existing tracked task cancellations and genuine drain follow.
  ```

  is_live/deliver are private owner methods, not public authorization. Failure
  marks CLEANUP_REQUEST_FAILED and a bounded barrier code while preserving later
  safety/join work. Skip reconciliation/retirement on failed coverage. Manager
  forwarding is synchronous. Normal finish also uses the barrier; do not change it.
- [ ] Implement spec phase state and same-task identity, one-shot transport install,
  ready/begin/bind, pending request timestamp, close report and closed assertion.
  Constructor registration failure finishes its new lease and latches fault before
  propagation. Closing returns errors/cancellation instead of bypassing later
  caller cleanup. In its terminal finally, dispose and finish_body synchronously.
  On real close task failure, preserve current fallback policy and fault unproven
  source; no factory retries/bypass. Keep explicit same-body close fallback.
- [ ] Verify wrong-task/repeated begin, abandoned factory return/task exit,
  registration/delivery failure, pre-bind request beyond existing drain timeout,
  repeated cancellation during close, actual close task creation failure, no close
  replay at finalizer retry, retained child after body exit, and stale registration
  cannot affect a new turn. Never automatically retire a timed-out blocked turn.
- [ ] Run new integration plus existing provider-operation/session/native admission
  and budget-drain suites. Ruff/format4files/strict3sources; report/freeze/review.

