### Task 2: Real guards and shared cleanup owners

**Files:** Modify `apps/core/src/tuntun_core/services/poc/deadlines.py`,
`apps/core/src/tuntun_core/services/poc/voice_turn.py`,
`tests/unit/poc/test_session_deadlines.py`, `tests/unit/poc/test_voice_turn.py`.
Create `apps/core/src/tuntun_core/services/poc/operation_tasks.py` for the shared
private gated-task primitives used by the guards and execution phase.
**Report:** `.superpowers/sdd/ptt-operation-lifetime-task-2-report.md`.
**Consumes:** frozen Task1 capability/ticket API.
**Produces:** `DeadlineGuard(clock, *, operation_attachments=None)` and private
generic `_create_attached_task(coroutine, *, name=None, before_start=None)` /
`_ensure_attached_future(operation, *, before_start=None)` helpers, genuine return
Task/Future and synchronous typed pre-start callback.
The private module functions have the same names and an additional keyword
`operation_attachments: OperationAttachments | None`; guard methods forward it.
This keeps the phase close task on the identical primitive without a dummy clock.

- [ ] Write actual guard RED with the existing `_Clock`, real tracker and
  unhashable pending Future: invalid deadline/discard or canceled relay returns
  while original Future is live. Close lexical body/seal and assert drain stays
  pending until actual input completion; prove original Future was not canceled.
  Use the guard itself, not a replacement timeout or direct private quarantine.
- [ ] Add optional attachments; attach genuine incoming Future before first await
  in run/cancel-one/cancel-many after current-owner rejection. Keep ordinary
  cleanup when a hook faults. Reserve a completion ticket once at the actual
  guard record_completion registration and process its bookkeeping inside it.

  ```python
  # Rename the existing record_completion callback body to process_completion;
  # keep its exact existing state updates, and let its failures reach this wrapper.
  # process_completion is a local Callable[[asyncio.Future[Any]], None].
  ticket = attachments.retain(task, completion=True)
  def record_completion(done):
      def process(scoped):
          process_completion(done)
      if ticket is None:
          process(None)
      else:
          ticket.finish(process)
  ```

  Factor the actual current completion logic into the private processor; do not
  duplicate it. Hook failures must still run the existing processor/quarantine
  and leave a sticky fault. Failed ordinary processor cannot be hidden as success.
- [ ] Implement tracked task-start gate before coroutine execution, invoking each
  original asyncio factory once. Retain returned Task, reserve processing via
  before_start, then release gate. No-registry helpers use the original raw call.
  Incoming Future preserves identity; nonawaitable validation stays synchronous.
  Close locally owned unstarted coroutine on creation or pre-start cancellation;
  preserve operation_started/discard, scalar errors and first cancellation.
  Apply at all nine existing guard creation sites (cancel-one, observe-quarantine,
  cancel-many, two discard ensures, discard cleanup, work, timer, final cleanup).
- [ ] In shared voice close helpers, replace the actual three creation sites with
  guard helpers; attach accepted target itself before its observer, preserve
  protected-task rejection and never cancel borrowed Future because of tracking.
  Also retain actual Future returned by timer/close operations before wrapping.
  Do not retain inert notification gates or add observers to their own quarantine.
- [ ] Verify real default/custom/eager factories, hook/base-registration failure,
  tiny capacities and repeated turnover; enforce same factory calls/names and no
  early body execution. Existing fan-out/deadline/fallback/exception/scrubbing
  cases stay intact. Run both owned suites plus registry and
  `tests/unit/poc/test_live_voice_turn.py`; Ruff/format5files/strict3sources.
  Freeze/report and get independent spec/quality review.

