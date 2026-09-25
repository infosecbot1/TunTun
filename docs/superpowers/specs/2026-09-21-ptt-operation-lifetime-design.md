# Connected PTT operation lifetime

## Scope and decision

Internal ownership/correctness work under the user's standing small-design
approval. Connect the existing passive operation tracker to actual PTT factory,
execution, provider transport close, both DeadlineGuards and retained cleanup.
Accept only the connected production path, not an unused registry extension.

No Git writes, installs, dependencies, network/listener/browser/SSH/VPN/Reachy/
provider calls, installed DB/Keychain/credentials, recording or commissioning.
Existing offline tools and private synthetic boundaries only. Preserve all405
captured dirty paths except assigned overlaps; prefix `ptt-operation-lifetime`.
Full Phase1, search handoff/router work and global privacy sweep remain open.

Options considered:

1. Keep one exact same-task execution lease through resource close, attach real
   descendant work and reserved completion processors; existing coordinator owns
   cancellation. Selected: covers preparation and late work without self-joining
   the outer session finalizer.
2. Register the entire caller/finalizer Task as coordinator work. Rejected: that
   task awaits session cancellation, creating a join cycle.
3. Infer completion from quarantine size, relay/shield completion or another loop
   tick. Rejected: these do not prove actual Future completion or late PCM wipe.

## Passive retained-work contract

Extend `services/privacy/operation_lifetime.py`; keep the registry passive. It
must not create/cancel work, consume results, run async cleanup or reopen privacy.
Keep exact authority/permit/turn identities, affinity and lexical stream behavior.

```python
lease.attachments  # one opaque OperationAttachments capability for this entry
attachments.retain(future, *, completion=False) -> CompletionTicket | None
attachments.coverage_failed(*, code: CoverageFaultCode) -> None
ticket.finish(process: Callable[[OperationAttachments], None]) -> None
lease.finish_body()  # closes body, not any remaining attached work
```

No public retained-owner handle: consumers need no operation on such a handle.
Only genuine asyncio.Future/Task instances on the bound loop can be retained.
Use base Future descriptors for loop/done/callbacks, identity integer keys and
strong `is`-checked references; never Future hashing/equality/subclass overrides.
Keep body-open state separate from entry lifetime. Body finish unbinds the task;
remove the entry only after body closed and all retained records discharged.
Suspend/resume remains legal only for an open body. Finished body cannot resume.

Every retain checks actual authority: currently bound body Task, a genuinely
unfinished retained Task of this entry, or the distinct short-lived capability
passed to a running ticket processor. Possessing the ordinary capability or a
copied ContextVar is not authority. A plain Future authorizes descendants only
through its reserved processor. A live admitted child may attach cleanup after
seal/body finish without rechecking new-work admission. Never revive a removed
entry or use a completed Task as a live parent. Include live retained Tasks in
self-join checks; do not bind the outer finalizer because it once ran a body.

Retain duplicates share one identity record. `completion=True` reserves a new,
distinct ticket atomically before completion callback installation; one consumer
cannot discharge another's processing. A record is released only after trusted
Future completion and every ticket has finished. Already-done input follows the
same rule. No delayed-tick assumption. Reclaim terminal records/tickets immediately
when conditions hold; stale tickets/capabilities cannot mutate a reused record.

`ticket.finish` requires the original Future truly done, an exact pending ticket
and correct loop/thread. It invokes the synchronous processor with a new scoped
capability, invalidates that capability on exit, then removes the ticket only on
successful None return. Processor attaches any real async child before returning.
Exception or awaitable/non-None return faults coverage; never count it completed.
Repeated ticket use rejects without running the processor twice. The registry
does not close returned coroutines or consume returned Futures to hide misuse.

Add constructor capacities `max_retained_records=128` per entry and
`max_pending_completion_tickets=8` per record, exact ints in1..128 and1..8.
Existing turn/operation/waiter bounds1/16/4 remain. These are conservative live
thresholds, not proven maxima: repeated accepted cleanup controls can burst new
Tasks. More than128 cumulative frame/heartbeat tasks is ordinary and must not
exhaust capacity after genuine completion. Duplicate record admission works when
record capacity is full; distinct tickets still obey ticket capacity.

Add closed codes RETAINED_CAPACITY, ATTACHMENT_FAILED, COMPLETION_PROCESSING_FAILED,
and CLEANUP_REQUEST_FAILED. Registration failure uses CALLBACK_REGISTRATION;
unproven transport/data teardown uses SOURCE_CLOSE_UNPROVEN. Invalid retain,
capacity/registration/processing failure latches the existing bounded sticky fault
before raising; never evict work or roll back into healthy empty coverage. Even
after a fault, existing owners may retain/complete cleanup within capacity; new
lexical admission and all drain qualification stay denied. Wrong-thread/loop
calls reject before mutation; they cannot mutate the owner loop's fault state.

## Guard attachment and task-start ordering

`DeadlineGuard(clock, *, operation_attachments=None)` preserves explicit legacy
behavior when None. Production pipeline and supervisor receive the same exact
capability, including native-authority-None production composition.

For incoming Future arguments to run/cancel-one/cancel-many, attach the substantive
original Future after self-owner rejection and before the first await, including
invalid deadline/clock/discard exits. A relay or shield is never a substitute.
Private notification Futures, startup gates and registry waiters are not resources
and must not become independent retention obligations.

Add private guard helpers `_create_attached_task(coroutine, *, name=None,
before_start=None, on_unstarted=None)` and
`_ensure_attached_future(operation, *, before_start=None)`.
They delegate to the matching private functions in `services/poc/operation_tasks.py`,
which take the additional keyword `operation_attachments`. The execution phase
uses that same private task primitive without constructing an unrelated clock.
The former returns the genuine Task; the latter preserves genuine Future identity.
`before_start` is a synchronous callback registering actual completion processing.
In tracked mode gate coroutine execution on one initially pending private Future,
call the configured current-loop task factory once, retain the returned real owner,
install required processing callbacks/tickets, then release the gate. After genuine
Future passthrough and awaitable normalization, tracked ensure uses create_task
for its native gated wrapper: this avoids ensure_future's RuntimeError handler
closing an already-started wrapper before local failure handling can run.
Use this on every real explicit creation site in guards/supervisor/shared close
helpers. This supports default, custom non-eager and eager task factories without
rejecting all custom factories, bypassing them or retrying their side effects.
Preserve original validation for non-awaitables. No-registry mode uses raw paths.
An explicit synchronous `on_unstarted` hook opts task creation into once-only
nested-original disposal even without a registry. Tracked disposal runs inside
the existing reserved completion ticket; creation rejection disposes synchronously.
Close only locally owned native coroutines still unstarted, never borrowed running
ones. Hook failure faults unproved closure without replacing an earlier primary
error/cancellation. Normal cleanup that could not start remains unproved even if
the nested coroutine was disposed. No-hook legacy mode keeps its raw factory path.

Attachment failures fault coverage but do not suppress ordinary existing cleanup
or quarantine registration. Release a successfully created gate after hook failure
so the existing owner can perform its ordinary cleanup; never manufacture a proof.
On task creation failure close only locally owned unstarted wrappers/coroutines,
preserve original exception/cancellation identity and existing fallback policy.
Cancel the private startup gate even when the factory raises after starting its
wrapper. Never close that live wrapper directly; it must terminate through its
gate/finally. If the factory started an owner without returning its identity,
latch ATTACHMENT_FAILED rather than claiming healthy terminal coverage.
Cancellation before gate startup cannot leak or accidentally execute an unstarted
coroutine; retain the existing operation_started/discard semantics.

Guard `_retain` always performs existing completion registration/passive marking/
quarantine or id-keyed unhashable fallback even when privacy attachment fails.
Reserve a ticket once per actual completion callback, not on every duplicate
retain. Run record_completion's real bookkeeping in that processor; swallowed
callback errors must also fault coverage. Guard cleanup/observer Tasks are retained
so their later child attachments have actual authority. Do not put a guard's
quarantine observer into that same quarantine merely because it is retained in
the operation registry; that would self-join.

Shared `voice_turn._await_untrusted` and `_close` are used by the live pipeline:
attach actual accepted target, passive observer and close-capture Task. Preserve
protected-task rejection, borrowed-Future non-cancellation, dedupe, error precedence
and existing cleanup semantics. Future-returning timer/close operations must retain
the actual returned Future before an observing wrapper can finish independently.

## Execution phase and session cleanup registration

Create `services/poc/ptt_execution.py` with `PttExecutionPhase` and an immutable
`ExecutionCloseReport(complete, error, cancellation, seal_requested)`; error and
cancellation are ephemeral existing-owner outcomes, never registry history.

```python
phase = PttExecutionPhase(tracker=tracker, binding=binding,
                         register_cleanup=register_cleanup)
phase.install_transport(transport.aclose)
phase.ready()
phase.begin_execution()
phase.attachments
phase.bind_supervisor(turn_id=turn_id, supervisor=supervisor)
report = await phase.close_execution()
report = phase.require_closed()  # finalizer only, no transport retry
```

Constructor enters the exact binding on the current Task and synchronously
registers before any client allocation. The registrar is
`Callable[[Callable[[float], None]], PttCleanupRegistration]`; factory binds its
actual SessionManager and exact TurnBinding. Failed registration faults and closes
the just-entered body before rethrowing. No alternate or UUID-only admission.
States FACTORY -> READY -> RUNNING -> CLOSING -> CLOSED; factory/ready may close
directly. Same actual Task/loop owns the factory return and execution/close;
no suspend/resume handoff. ready/begin/bind/install are one-shot and reject foreign
Task/repeated use without dropping ownership. Abandoned returned resource leaves
the body open; creator Task exit triggers existing OWNER_EXIT_WITH_OPEN_BODY.
Explicit close from READY is abandonment cleanup. No GC witness or silent expiry.

`SessionManager.register_ptt_cleanup(binding, request)` forwards synchronously to
the coordinator's single-slot identity-bound registration. Reject mismatched/
sealed binding or occupied slot. `PttCleanupRegistration.dispose()` synchronously
removes only that exact slot and returns its sealed bit; disposal is idempotent.
Read-only registration binding/turn_id identify the exact registration to the
phase. The installed SqlGuestVoiceSessions wrapper forwards registration only
for its currently owned active durable turn to the same real SessionManager;
terminal or foreign wrapper state must not gain another turn's registration.
Coordinator seal marks the captured registration sealed without calling user code.
In the existing cancellation barrier, deliver `request(loop.time())` only after
the first Reachy stop attempt is confirmed started, before tracked cancellations.
Delivery is once and synchronous; callback failure faults and leaves the barrier
blocked while existing safety/join work still proceeds. No provider Future cancel
or session release from this callback. Disposal is the race cutoff: requests after
disposal cannot alter the closed phase. Dispose/finish-body has no await gap.

Phase caches delivered request and its original timestamp until an initialized
supervisor binds. Supervisor exposes task-free `request_operation_cleanup(*,
turn_id, triggered_at)` to latch cancellation/output fence/interrupt while
respecting stronger signals. It must not call current task-spawning `_set_signal`
wholesale. Bind inside run's existing try after initialization and before first
await; start required cleanup machinery, then check pending interrupt before
normal handshake/capture/provider work. Keep async lane cleanup in existing owner.

Pre-bind request is coverage, not guaranteed prompt interruption of bridge spawn.
If startup exceeds existing operation-drain timeout, remain SAFETY_BLOCKED; later
cleanup does not automatically retire/reopen. Do not extend any deadline.

## Close, finalization and failure handling

Actual factory enters phase after validated admission, before client construction;
install the wrapped close method, pass attachments to pipeline, mark ready and
return phase in `ReachyLiveVoiceTurn.execution`. Field defaults to None only for
explicit untracked legacy fixtures/factories. Installed production must supply it.
If a returned client cannot be wrapped/closed, latch SOURCE_CLOSE_UNPROVEN. An
exception inside the client factory remains that factory's cleanup contract.
The actual OpenAI transport receives the exact phase attachments at construction.
If client.close returns a Future, retain/cache that original and observe trusted
base-Future completion, not its overridable await protocol. Borrower cancellation
must not cancel it or cause another client.close invocation. Mark transport closed
only after genuine terminal success; explicit legacy None remains direct-await.

Both actual callers begin execution immediately after accepting the returned turn,
before clock checks, simulated bridge spawn, input or supervisor construction.
Their outer finally closes execution in that SAME Task, always then performs
existing finalization/bridge/safety-binding cleanup even if phase close fails.
Aggregate errors/cancellation only after all existing cleanup attempts.
The two callers share one private same-task close-report/outcome/error helper;
it creates no Task and preserves legacy None-phase behavior. Diagnostic notes
must be best-effort and cannot replace primary failure or skip later cleanup,
including the factory's failure-path session cancellation.

Phase close retains an actual gated transport-close Task, observes it despite
repeated caller cancellation, and returns a report rather than raising terminal
close/cancellation outcomes before other cleanup. Preserve the first cancellation
object. Task creation failure closes the unstarted wrapper and attempts close in
the same body; interrupted/unproven fallback faults, never silently proves close.
No new task-factory bypass/retry. After terminal close attempt, synchronously
dispose registration and finish body; retained descendants can keep drain pending.
Failed close faults before body exit. Repeated close returns cached report without
reopening transport. Programmer misuse still rejects; callers' finally must still
attempt remaining cleanup. Finalizer requires CLOSED; never retain the separate
session-finalizer/production cleanup Task as a child of this operation.

Normal coordinator.finish also executes its barrier, so release registration/body
before either finish or cancel. Session success needs original COMPLETED, proven
close, no close error/cancellation and no sealed bit; otherwise use cancel. If a
seal was observed before phase disposal, normalize a returned COMPLETED to
CANCELLED in both callers. Never upgrade any other outcome. Finalizer retry may
retry session release but never transport close. Legacy None-phase behavior stays.

## Supervisor data and completion obligations

All actual Task creation sites use guard gating/retention, including final teardown,
cleanup, writer/reader/heartbeat, provider, waits/interrupts, send/latch, iterator,
bridge/input/provider close and both quarantine observers. `_track` reserves a
ticket before registering its settled callback; preserve ordinary task tracking
on attachment failure. Timestamp processing and separate late-close processing
each get their own ticket. Future completion alone cannot discharge these.

Reserve a distinct provider-result disposal ticket before provider can execute or
completion callbacks register. Keep ticket independent of `_provider_task` pointer.
Normal success transfers playback to the still-open body (`self._playback`) before
discharging the ticket. Error/late path wipes actual bytearray and clears owned
pointers inside the reserved processor. Never wipe successful playback early or
infer wipe from callback order. Callback registration/processor failure faults
while leaving ordinary disposal ownership intact.

Provider task creation occurs after capture ownership moved: on failure, close
unstarted wrappers and clear the actual CapturedTurn synchronously, not just empty
self._capture. Final teardown Task is retained before execution. If its creation
fails, attempt actual teardown in the same body; abrupt/unproved teardown faults
SOURCE_CLOSE_UNPROVEN even when provider transport close succeeds. Preserve
ordinary cancellation/scalar-error precedence and content-free outward errors.

## Shared bridge cleanup settlement (installed regression followup)

The actual installed Event-gated diagnostic established that EOF makes the reader
own bridge/process cleanup; the supervisor then cancels that reader while its
explicit close returns early on `_closed`. Edge already accepted the final ACK.
This is a concrete matching causal reproduction, not proof of the original failed
run's exact interleaving. Preserve the accepted receipt/batch/decoder fixes.

Selected internal fix: one cached bridge cleanup owner/result, with `_closed`
remaining only the send/receive admission fence. Every `close` and `_fail_closed`
joins the same terminal cleanup, including repeated waiter cancellation. A lock-only
change still cancels the reader-owned cleanup; fixture-only shielding still leaves
production bridge settlement false. Neither is sufficient. No fixture shielding,
protocol/timeout change, tracker API or new authority is part of this repair.

The first requester chooses reason and publishes startup state before work runs,
including eager factories. The owner performs existing protocol cleanup and actual
process close once, captures BaseException as benign private result and never
awaits a caller. No lock held while joining. Every waiter observes trusted terminal
state, remembers its first cancellation and restores it only after the owner ends.
Waiter cancellation alone cannot poison a healthy cleanup; internal cleanup failure
still makes CLEANUP_INCOMPLETE sticky. `_fail_closed` preserves its caller primary
and existing send-commit/receive-error semantics; annotation uses base add_note
best-effort. Internal non-cancellation failures, including scalar failures, map to
content-free SshPttBridgeError at the public close boundary, so the actual safety
authority's raw close Task cannot leak SystemExit/KeyboardInterrupt. Internal
CancelledError remains a failure, not successful waiter cancellation.

Cached exceptional cleanup is replayed to every later observer without retrying
protocol/process close. This intentionally refines the old second-close no-raise
test: a failure consumed by the reader must still reach the supervisor's existing
source-close fault callback. Negative/missing receipt outcome semantics stay.

Normal ownership is transitive: retained actual reader/dedicated bridge-close
Tasks cannot finish before their nested cleanup owner. An outer observation
deadline still returns unproved; cancelling the waiter leaves it retained until
cleanup terminal. Late completion never reopens a blocked session. No detached
work can outlive every waiter under this contract.

Factory rejection or cancellation before the new owner starts disposes only
unstarted local coroutines, caches setup failure and attempts one same-caller
cleanup fallback. Concurrent callers join its benign settlement Future; publish
terminal failure in finally even if fallback is interrupted. This fallback cannot
claim cancellation isolation or proven terminal process cleanup. Its cached error
must reach the source-close callback and deny healthy qualification. Do not retry
the task factory or bypass it with direct Task construction. Reject self-join,
including by the inline fallback driver. Immediate public setup-failure state
must not make the private protocol cleanup short-circuit its required fallback
ABORT/receipt/ACK attempt; the final public outcome remains incomplete throughout.

Unit proof covers EOF and explicit-close races, repeated/tie cancellation, exactly
one close, failed-close replay, factory/prestart fallback, internal scalar through
actual safety authority, and existing malformed/sticky receipt cases. Root adds
an installed SQL/actual Core+Edge regression gated by EOF/cleanup events, verifies
ACK acceptance, uncancelled completed Edge, one ACK/process close, idle coordinator,
healthy empty registry, and managed resource release before loop exit.

## Acceptance matrix

- [x] Real retained Future/Task, completed callback with blocked descendant,
  tickets, already-done input, stale scope, duplicate/full capacity, turnover,
  affinity, self-join and faults establish passive lifetime without cancellation.
- [x] Both real guards and shared close helpers preserve original Future identity,
  fallback quarantine and disposal under invalid deadline, cancellation, eager
  startup, callback rejection, hook failure and tiny capacity.
- [x] Actual supervisor normal transfer and late PCM wipe precede successful drain;
  final-teardown/provider-task creation failures never erase data obligations.
- [x] Both real callers/factory preserve exact phase/capability identity, preparation,
  close and separate-finalizer order with native-enabled and authority-None paths.
- [x] Coordinator Reachy-first request, normal finish, pre-bind timeout, final-ACK
  race, stale disposal and callback failure preserve blocked/recovery semantics.
- [x] Actual bridge shared cleanup joins through reader cancellation and exposes
  cached failures; installed EOF/teardown ordering regression releases real owners.
- [x] Real installed SQL/offline path plus all affected existing suites, statics,
  independent task/final reviews, reviewed hashes and405path preservation pass.

Self-review: all choices are internal ownership/failure behavior, not new consent,
provider authority, timeout, public protocol, controller or installed activation.
Registry, guard consumers, phase/session split and actual supervisor/caller wiring
form one connected acceptance increment. Search/global worker coverage is separate.
