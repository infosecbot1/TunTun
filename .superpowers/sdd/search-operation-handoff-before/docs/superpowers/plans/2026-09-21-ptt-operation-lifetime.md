# Connected PTT Operation Lifetime Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Keep actual PTT preparation, execution, transport and retained cleanup
visible until real terminal processing, before existing session reconciliation.

**Architecture:** Extend the passive registry with owned descendants and explicit
completion tickets. One same-task execution phase ends before the separate session
finalizer; existing coordinator delivers a task-free Reachy-first cleanup request.
Both real guards and every actual PTT producer use the same attachment capability.

**Tech Stack:** Existing Python3.12/asyncio, SQLCipher/native synthetic fixtures,
pytest, Ruff and strict mypy. No new dependencies.

## Global Constraints

- No Git writes, installs, dependencies, network/listener/browser/SSH/VPN/Reachy/provider calls, installed DB/Keychain/credentials, recording or commissioning.
- Existing offline tools and private synthetic boundaries only; apply_patch for source/docs.
- Preserve all405 captured dirty paths except assigned overlaps; prefix ptt-operation-lifetime.
- Registry is passive: no work creation/cancellation, result consumption, transport/DB ownership, reset or privacy reopen.
- Capacities: existing1live turn/16operations/4waiters; new128live retained records per entry and8pending tickets per record, downward configurable exact integers only.
- No timeout, protocol, physical safety, consent or provider authority relaxation.
- Actual production shares the same exact attachments in both guards even with native authority None; explicit legacy untracked composition stays distinct.
- No entire caller/finalizer Task retention; close execution before session finish/cancel and preserve original requester self-join checks.
- Connected production acceptance required; search handoff/router/global privacy/fullPhase1/home qualification remain open.

## Execution ownership

Task1 owns registry/test. Task2 owns DeadlineGuard/shared voice-close helper and
their tests. Task3 owns new phase, session registration and new integration test.
Task4 owns supervisor and its tests. Task5 owns factory, actual callers, pipeline
forwarding and production tests. Never edit another task's files concurrently.
Task1 interface freezes before dependent implementation; Task3 test preparation
can proceed alongside it. Task2 and Task3 then have disjoint editing domains.
Task4 depends on Task1–3; Task5 depends on the frozen cross-component signatures.
Each task gets independent spec/quality review and fixes before its consumers
are accepted. Root performs final connected gate and preservation audit.

Full contract: `docs/superpowers/specs/2026-09-21-ptt-operation-lifetime-design.md`.
No commits. Task briefs/reports/packets use unique ptt-operation-lifetime names in
`.superpowers/sdd/`; do not overwrite prior baselines or review versions.

### Task 1: Passive descendants and explicit terminal processors

**Files:** Modify `apps/core/src/tuntun_core/services/privacy/operation_lifetime.py`
and `tests/unit/privacy/test_operation_lifetime.py` only.
**Report:** `.superpowers/sdd/ptt-operation-lifetime-task-1-report.md`.
**Consumes:** existing tracker/binding/lease/drain and exact native authority.
**Produces:** `OperationAttachments`, `CompletionTicket`, `OperationLease.attachments`;
retain/coverage_failed/ticket.finish signatures and capacities exactly as spec.

- [x] Add real-Future behavioral RED using existing `admit` test helper:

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
- [x] Implement identity records and tickets. Keep existing entry map, add body-open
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
- [x] Add RED/GREEN focused cases for blocked descendant attached in completion
  processing, two tickets on the same already-done Future, body-task migration,
  live retained-task self-join, dead-parent rejection, no ticket replay, foreign
  loop/thread, unhashable/hooked Future, wrong callback owner and base callback
  installation failure. Processor raising or returning awaitable/non-None must
  fault before successful zero; callers explicitly dispose any test coroutine.
- [x] Add tiny-capacity tests (duplicate at capacity still succeeds), ticket limit,
  >128 sequential records with no growth, postfault ordinary cleanup, and healthy
  retirement/native reopen after genuine drain. Existing old lexical tests remain.
  Capacity/identity/processing failures preserve records and latch closed fault
  codes; registration uses existing CALLBACK_REGISTRATION. Wrong affinity cannot
  mutate the owner loop. No extra retained-owner public handle is required.
- [x] Run full registry suite plus `tests/integration/providers/test_attempt_operation_lifetime.py`
  and `tests/integration/test_provider_operation_drain.py`; Ruff/format2files,
  strict source mypy. Write exact RED/GREEN/statics, freeze for independent review.

### Task 2: Real guards and shared cleanup owners

**Files:** Modify `apps/core/src/tuntun_core/services/poc/deadlines.py`,
`apps/core/src/tuntun_core/services/poc/voice_turn.py`,
`tests/unit/poc/test_session_deadlines.py`, `tests/unit/poc/test_voice_turn.py`.
Create `apps/core/src/tuntun_core/services/poc/operation_tasks.py` for the shared
private gated-task primitives used by the guards and execution phase.
**Report:** `.superpowers/sdd/ptt-operation-lifetime-task-2-report.md`.
**Consumes:** frozen Task1 capability/ticket API.
**Produces:** `DeadlineGuard(clock, *, operation_attachments=None)` and private
generic `_create_attached_task(coroutine, *, name=None, before_start=None, on_unstarted=None)` /
`_ensure_attached_future(operation, *, before_start=None)` helpers, genuine return
Task/Future and synchronous typed pre-start callback.
The private module functions have the same names and an additional keyword
`operation_attachments: OperationAttachments | None`; guard methods forward it.
This keeps the phase close task on the identical primitive without a dummy clock.

- [x] Write actual guard RED with the existing `_Clock`, real tracker and
  unhashable pending Future: invalid deadline/discard or canceled relay returns
  while original Future is live. Close lexical body/seal and assert drain stays
  pending until actual input completion; prove original Future was not canceled.
  Use the guard itself, not a replacement timeout or direct private quarantine.
- [x] Add optional attachments; attach genuine incoming Future before first await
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
- [x] Implement tracked task-start gate before coroutine execution, invoking each
  configured current-loop task factory once. Retain returned Task, reserve processing via
  before_start, then release gate. No-registry helpers use the original raw call.
  Incoming Future preserves identity; nonawaitable validation stays synchronous.
  Close locally owned unstarted coroutine on creation or pre-start cancellation;
  preserve operation_started/discard, scalar errors and first cancellation.
  Optional synchronous on_unstarted disposes the nested original once, in the
  existing completion ticket or synchronously on creation rejection. Explicit
  hook mode is gated even without tracking; no-hook legacy factory behavior stays.
  After original Future passthrough and awaitable normalization, tracked ensure
  supplies its gated native coroutine to asyncio.create_task, avoiding the stdlib
  ensure_future RuntimeError handler that closes an already-started wrapper.
  This still invokes the same configured factory exactly once, without bypass.
  Unproved/failed normal cleanup faults; never close borrowed started coroutines
  or replace earlier primary errors with cleanup-factory failures.
  For a factory that eagerly starts an owner and then raises, cancel the private
  start gate, close only an unstarted wrapper, and latch ATTACHMENT_FAILED for
  the unreturned owner identity. Actual eager-Task RED/GREEN must prove terminal
  cleanup without loop shutdown, once-only original/hook disposal, exact primary
  identity, no retry, and no healthy drain. Keep ordinary rejection controls.
  Apply at all nine existing guard creation sites (cancel-one, observe-quarantine,
  cancel-many, two discard ensures, discard cleanup, work, timer, final cleanup).
- [x] In shared voice close helpers, replace the actual three creation sites with
  guard helpers; attach accepted target itself before its observer, preserve
  protected-task rejection and never cancel borrowed Future because of tracking.
  Also retain actual Future returned by timer/close operations before wrapping.
  Do not retain inert notification gates or add observers to their own quarantine.
- [x] Verify real default/custom/eager factories, hook/base-registration failure,
  tiny capacities and repeated turnover; enforce same factory calls/names and no
  early body execution. Existing fan-out/deadline/fallback/exception/scrubbing
  cases stay intact. Run both owned suites plus registry and
  `tests/unit/poc/test_live_voice_turn.py`; Ruff/format5files/strict3sources.
  Freeze/report and get independent spec/quality review.

### Task 3: Same-task phase and Reachy-first session request

**Files:** Create `apps/core/src/tuntun_core/services/poc/ptt_execution.py` and
`tests/integration/test_ptt_execution_lifetime.py`; modify
`apps/core/src/tuntun_core/services/sessions/manager.py` and
`apps/core/src/tuntun_core/services/sessions/turn_coordinator.py`.
**Report:** `.superpowers/sdd/ptt-operation-lifetime-task-3-report.md`.
**Consumes:** Task1 lease/attachments; Task2 gated helper where used for close.
**Produces:** `PttExecutionPhase`, `ExecutionCloseReport` and
`PttCleanupRegistration`; exact spec signatures and manager registration method.

- [x] Use real manager/coordinator/tracker with existing `_composition` scheduling
  fixture from test_provider_operation_drain. Write RED holding actual transport
  close, launch external session cancel and observe first Reachy attempt/request
  ordering and no budget scan until phase body/children finish. Also normal finish
  after phase disposal must succeed without request or original-requester self-join.
- [x] Implement coordinator single registration and identity disposal. Seal stores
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
- [x] Implement spec phase state and same-task identity, one-shot transport install,
  ready/begin/bind, pending request timestamp, close report and closed assertion.
  Constructor registration failure finishes its new lease and latches fault before
  propagation. Closing returns errors/cancellation instead of bypassing later
  caller cleanup. In its terminal finally, dispose and finish_body synchronously.
  On real close task failure, preserve current fallback policy and fault unproven
  source; no factory retries/bypass. Keep explicit same-body close fallback.
- [x] Verify wrong-task/repeated begin, abandoned factory return/task exit,
  registration/delivery failure, pre-bind request beyond existing drain timeout,
  repeated cancellation during close, actual close task creation failure, no close
  replay at finalizer retry, retained child after body exit, and stale registration
  cannot affect a new turn. Never automatically retire a timed-out blocked turn.
- [x] Run new integration plus existing provider-operation/session/native admission
  and budget-drain suites. Ruff/format4files/strict3sources; report/freeze/review.

### Task 4: Supervisor owners and actual late disposal

**Files:** Modify `apps/core/src/tuntun_core/services/poc/session_supervisor.py`
and `tests/unit/poc/test_session_supervisor.py`.
**Report:** `.superpowers/sdd/ptt-operation-lifetime-task-4-report.md`.
**Consumes:** Task2 guard helpers and Task3 optional phase.
**Produces:** supervisor optional `execution: PttExecutionPhase | None = None`,
same-capability guard and synchronous `request_operation_cleanup(*, turn_id,
triggered_at)`; no additional public cancellation owner.

- [x] RED actual late provider result: gate a real provider Task, allow existing
  supervisor teardown/phase body to exit, settle provider before late callback
  dispatch and assert operation drain is still pending until actual PCM is wiped.
  Add normal successful playback transfer control so premature wiping fails.
- [x] Bind initialized supervisor inside run's try before first await; task-free
  request only latches stronger-signal-preserving cleanup/output fence/interrupt.
  After needed writer/reader setup explicitly `_raise_interrupt()` before normal
  work. Factor synchronous signal latching, keep existing async lane cleanup owner.
- [x] Route every explicit create_task through guard's tracked gate, retaining
  actual owners before execution. Keep ordinary `_tasks` semantics distinct from
  registry observation. Reserve settled/timestamp/late-close processor tickets
  before callback registration. _wait_task retains underlying Task before shield.
  `_track` uses a ticket processor around existing terminal/error logic.
- [x] Reserve provider disposal ticket before startup and keep it independently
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
- [x] Retain final teardown before execution. Creation failure attempts same-task
  teardown; abrupt/unproven teardown faults even if transport closed. Verify
  final-teardown factory failure, provider creation with captured PCM, final ACK
  cancellation, hooks/capacity/callback failures and repeated signals. Preserve
  all legacy unit behavior in None mode. Run supervisor, deadlines, voice/live
  pipeline and phase suites; Ruff/format2files/strict supervisor; report/review.

### Task 5: Actual factory/callers and connected acceptance

**Files:** Modify `apps/core/src/tuntun_core/adapters/openai/poc_voice.py`,
`apps/core/src/tuntun_core/adapters/reachy/production_ptt.py`,
`apps/core/src/tuntun_core/services/poc/live_voice_turn.py`,
`apps/core/src/tuntun_core/bootstrap/live_voice.py`;
`tests/unit/poc/test_openai_poc_voice.py`,
`tests/unit/poc/test_reachy_a05_talk_runtime.py`,
`tests/unit/poc/test_live_voice_turn.py`,
`tests/integration/test_installed_guest_ptt_offline.py` and
`tests/integration/test_managed_reachy_ptt_cleanup.py` and
`tests/integration/test_live_voice_sql_sessions.py` where required.
Root owns spec/plan/checkpoint/reviews/verification/progress/handoff records.
**Report:** `.superpowers/sdd/ptt-operation-lifetime-task-5-report.md`.
**Consumes:** all frozen APIs above.
**Produces:** `ReachyLiveVoiceTurn.execution: PttExecutionPhase | None = None`,
actual installed phase and both real guard capability identities.

- [x] RED real factory enters ownership before client construction, carries exact
  capability through pipeline/supervisor and blocks real session release during
  final transport close. Use actual production tracker for both native/None paths,
  not a substitute finalizer mock. Capture lost-owner factory-return failure.
- [x] After validated sessions.open, require exact active binding and construct
  phase before client allocation. Install transport, forward attachments into
  pipeline, call ready and return phase. Preserve explicit legacy None tracking.
  On client wrapping failure fault; phase close/body exit precedes _cancel_open.
  Pass exact phase attachments into actual OpenAITurnTransport. Cache/retain any
  substantive original client-close Future and use trusted base-Future observation;
  cancellation of a borrower must neither cancel it nor replay client.close.
  Verify actual factory/phase/session with ordinary and early-await Futures,
  success/late-error/cancellation, attachment failure and explicit legacy None.
- [x] Forward synchronous cleanup registration through actual SqlGuestVoiceSessions
  to its real SessionManager for the exact currently owned durable turn. Preserve
  opaque binding validation; terminal/foreign wrapper cannot register against a
  different active turn. Actual installed RED established the missing method;
  verify real SQL wrapper scope and both installed guest cases after repair.
- [x] Both real runners call begin immediately after candidate acceptance and
  pass execution to supervisor. In finally always run existing remaining cleanup:

  ```python
  outcome, failure = await _close_live_voice_execution(live_voice, outcome, failure)
  cleanup_error, cleanup_cancellation = await _run_turn_cleanup_uninterrupted(
      live_voice=live_voice,
      outcome=outcome if failure is None else None,
      bridge=bridge,
      safety_binding=safety_binding,
      safety_binding_entered=safety_binding_entered,
  )
  ```

  This is the production caller's existing-variable shape; preserve its following
  concrete error aggregation. One private helper in production_ptt.py performs
  the same-task close and report/outcome/error fold, and poc_voice.py imports it
  alongside its existing Reachy turn DTO dependency. No new cleanup Task. In the
  simulated caller pass its `lease` variable and preserve existing finalize/
  bridge-close blocks. None-phase returns the original outcome/failure unchanged.
  Preserve first failure/cancellation identity, normalize only COMPLETED after
  observed seal, and ensure diagnostic annotation cannot throw before remaining
  cleanup (including factory failure before _cancel_open). This minor internal
  consolidation resolves the review's plan-mandated duplication under the user's
  standing small-design approval; it does not change external behavior/authority.
  Move real transport closure out of tracked finalizer; require_closed, choose
  finish only for completed/proven/unsealed/no-error/no-cancellation, else cancel.
  Session retry does not reclose transport. Normalize only COMPLETED to CANCELLED
  for seal before disposal. Production separate cleanup Task remains unretained.
- [x] Verify clock/constructor/bridge-spawn failures, cancellation before bind,
  transport close repeated cancellation/factory failure, separate finalizer,
  final ACK/seal race and all installed fixture owner teardown before loop exit.
  Keep original successful guest and delayed-timeout receipt assertions unchanged.
- [x] Run combined original35-suite receipt/operation gate plus new phase,
  session_deadlines, voice_turn, managed cleanup and simulated voice suites. Save
  unique JUnit, compare all original914 case IDs, exact frozen hashes, Ruff/format
  all scoped Python and strict changed-source mypy/full diffcheck. Obtain task
  and fresh final integrated reviews; audit405baseline with only scoped overlaps.
- [x] Close only verified checkboxes, record source/offline acceptance and remaining
  search/global/privacy/home work. Keep full goal active and Git untouched.

### Task 6: Shared bridge cleanup and installed EOF/teardown regression

**Files:** Worker owns `apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py` and
`tests/unit/poc/test_ssh_ptt.py`. Root owns the disjoint actual installed regression
in `tests/integration/test_installed_guest_ptt_offline.py` and these documents.
**Report:** `.superpowers/sdd/ptt-operation-lifetime-bridge-close-report.md`.
**Consumes:** unchanged process protocol, existing retained supervisor callers and
source-close callback. **Produces:** unchanged public bridge API with shared terminal
close semantics, no new tracker binding or detached-child API.

- [x] Write actual bridge RED for EOF reader owning close, held process settlement,
  concurrent explicit close and reader cancellation. Assert second waiter cannot
  complete early; cancellation must not reach actual cleanup; close count is one.
  Run `.venv/bin/pytest -q tests/unit/poc/test_ssh_ptt.py -k shared_cleanup`.
- [x] Implement one cached owner plus benign terminal result, published before
  startup, no join-held lock. Structure the owner as:

  ```python
  async def capture_cleanup():
      try:
          await existing_cleanup_and_process_close()
      except BaseException as error:
          return CleanupResult(error=error)
      return CleanupResult(error=None)
  ```

  Factor existing logic instead of duplicating it. Observe true terminal state
  through shield; cache first per-waiter cancellation and restore only after join.
  Preserve caller primary separately; safe notes cannot skip process close.
  Cache/replay exceptional failure without redoing cleanup. Internal scalar errors
  become content-free bridge errors at public close, not raw Task exceptions.
- [x] Add genuine RED/GREEN for repeated cancellation/completion tie, two callers,
  late failure, actual authority scalar containment, rejected owner creation and
  prestart cancellation. Setup failure remains cached/sticky, one same-caller
  fallback with shared settlement in finally, no factory retry/bypass. Keep all
  existing receipt negatives; explicitly revise only failed second-close no-raise
  expectation to failed replay while preserving close-once/outcome assertions.
- [x] Root converts diagnostic into installed Event-gated regression, with Edge
  transport EOF held until Core teardown observes reader cleanup entry. Release
  using loop.call_soon, no arbitrary timing or enlarged deadline. Existing actual
  managed rehearsal must return COMPLETED with Edge completed/uncancelled, exactly
  one ACK/process close and actual idle manager/empty healthy operation registry.
  Add content-free bridge/task states to failure snapshots before fallback cleanup.
- [x] Worker runs bridge unit + offline boundary + supervisor + installed/managed
  cleanup covering suites once after focused GREEN; Ruff/format two files, strict
  bridge mypy and diffcheck. Freeze/report, independent spec/quality review.
  Root full gate then includes these three added paths, all original914 IDs and
  existing increment tests, statics/hash review/405path preservation. No acceptance
  merely because a later combined run passes; record demonstrated race disposition
  and the remaining uncertainty about the original run's initiating interleaving.

Self-review: all spec sections map to Tasks1–6; methods/types are shared exactly,
no new owner authority or timeout. Connected acceptance cannot be inferred from
Task1 utility or an isolated successful turn. Use actual callbacks/Tasks and
Events for temporal claims; tests clean up owners before event-loop shutdown.
