### Task 1: Passive descendants and explicit terminal processors

**Files:** Modify `apps/core/src/tuntun_core/services/privacy/operation_lifetime.py`
and `tests/unit/privacy/test_operation_lifetime.py` only.
**Report:** `.superpowers/sdd/ptt-operation-lifetime-task-1-report.md`.
**Consumes:** existing tracker/binding/lease/drain and exact native authority.
**Produces:** `OperationAttachments`, `CompletionTicket`, `OperationLease.attachments`;
retain/coverage_failed/ticket.finish signatures and capacities exactly as spec.

- [ ] Add real-Future behavioral RED using existing `admit` test helper:

  ```python
  @pytest.mark.asyncio
  async def test_retained_future_keeps_closed_body_pending():
      tracker = PrivacyOperationTracker(None)
      binding = admit(tracker)
      lease = tracker.enter(binding)
      future = asyncio.get_running_loop().create_future()
      ticket = lease.attachments.retain(future, completion=True)
      drain = tracker.seal_turn(binding)
      lease.finish_body()
      with pytest.raises(RuntimeError, match="operation_pending"):
          drain.require_drained()
      future.set_result(None)
      with pytest.raises(RuntimeError, match="operation_pending"):
          drain.require_drained()
      assert ticket is not None
      ticket.finish(lambda scoped: None)
      await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
      tracker.retire_turn(binding)
  ```

  Run `.venv/bin/pytest -q tests/unit/privacy/test_operation_lifetime.py -k retained`.
  Record missing attachment behavior before implementation, not a passing mock.
- [ ] Implement identity records and tickets. Keep existing entry map, add body-open
  state and retained-record dictionary; only retire the entry when both are empty.
  Base Future descriptors establish loop, done and callbacks. Insert record and
  ticket before callback installation, notify on actual state changes, and check
  trusted done again when ticket processing completes. The release predicate is:

  ```python
  record_releasable = asyncio.Future.done(record.future) and not record.tickets
  entry_releasable = not entry.body_open and not entry.retained
  ```

  These are private record fields, not new public diagnostics. Use opaque keyed
  handles and generation/identity checks; duplicate retention shares a record.
  Authorize body Task/live retained Task/distinct active processor capability.
  Complete processors after seal/body finish without rechecking admission. Reject
  future result consumption, ContextVar authority, stale scope and closed revival.
- [ ] Add RED/GREEN focused cases for blocked descendant attached in completion
  processing, two tickets on the same already-done Future, body-task migration,
  live retained-task self-join, dead-parent rejection, no ticket replay, foreign
  loop/thread, unhashable/hooked Future, wrong callback owner and base callback
  installation failure. Processor raising or returning awaitable/non-None must
  fault before successful zero; callers explicitly dispose any test coroutine.
- [ ] Add tiny-capacity tests (duplicate at capacity still succeeds), ticket limit,
  >128 sequential records with no growth, postfault ordinary cleanup, and healthy
  retirement/native reopen after genuine drain. Existing old lexical tests remain.
  Capacity/identity/processing failures preserve records and latch closed fault
  codes; registration uses existing CALLBACK_REGISTRATION. Wrong affinity cannot
  mutate the owner loop. No extra retained-owner public handle is required.
- [ ] Run full registry suite plus `tests/integration/providers/test_attempt_operation_lifetime.py`
  and `tests/integration/test_provider_operation_drain.py`; Ruff/format2files,
  strict source mypy. Write exact RED/GREEN/statics, freeze for independent review.

