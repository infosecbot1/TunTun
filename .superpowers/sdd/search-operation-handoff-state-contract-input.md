# Search private operation state and close contract input

2026-09-21. Bounded design input only; not an approved specification, source change,
test result, or completed search/privacy/home qualification. Read root-notes first,
then contract-input. The actual ContractConversationWorkflow wrapper is the finish
boundary; the earlier proposal to make engine ports.finish drain is superseded.
No engine diagnostics or tests were repeated. Only this report was written.

## Recommendation and minimal production seam

Use approach A: retain the existing lease, suspend between actual producer bodies,
and keep a private record identified by the exact opaque TurnBinding returned by
the already shared PrivacyOperationTracker. Neither plans nor graph state carry
leases, records, completion Futures, or admission identity.

Add two constructor dependencies to ControlledSearchWorkflow:

- `operations: PrivacyOperationTracker`, the exact `self.core.operations` instance.
- A synchronous `resolve_admission(turn_id) -> SessionAdmission` callable. Its
  production closure reads `SessionManager.active`, checks the requested turn,
  and returns that existing admission. No async context lease, admission call,
  permit capture/refresh, or new cancellation capability is part of this seam.

At decide entry, validate arguments, resolve admission, require the exact current
household/turn through `operations.require_active_turn`, reject duplicate binding,
enter its lease, and install DECIDING before the first await. These actions form
one uninterrupted event-loop segment. Validate returned authority household,
turn, and session against that snapshot; validate route household/session/turn
against the same snapshot. Binding errors remain outside existing preparation
fallback catches. Answer repeats the active admission/binding check before resume
and uses `lease.require_active()` after resume, before adapter authorization.

The existing singleton SessionManager justifies **one current binding slot** for
this production workflow, including its terminal duplicate-decision latch. A new,
different exact active binding may replace that slot only after its old lease and
shared cleanup task are terminal. A live old record is never evicted: reject an
inconsistent overlap before prepare. The resolver does not authorize multi-turn
concurrency. Supporting another admission model would require an explicitly bounded
multi-slot variant, not silently growing a dictionary.

That rule is settled for provider-producing/lease-owned cleanup. For a later,
standalone metadata close overlapping an already admitted replacement turn, it is
only a conservative candidate: see the explicit remaining conflict below. Do not
implement a new rejection of a valid replacement admission on this input alone.

Keep a compact terminal marker in that slot after no-web, failure, success, or
close: binding identity, turn/household/session, disposition, and completed cleanup
scope/error status. Clear plan/authority/lease references and completed task/error
tracebacks when no existing waiter needs them. This is one bounded current-binding
latch, not a historical UUID set. On a different admitted binding replace it; an
old plan then fails because no identical plan is pending. UUID reuse/reopening is
not granted here. Require the new binding from the existing admission boundary;
never treat a different UUID or plan possession as admission.

## Record and state transitions

Minimum live fields: binding and admission snapshot, lease, phase, exact plan or
None, `closing` fence, current producer-quiescent signal, one shared cleanup task
or None, and bounded requested/applied close scopes. Store no enclosing caller
Task as a completion dependency. The signal has no cancellation side effects.

`closing` is orthogonal to DECIDING/ANSWERING: setting it cannot pretend the active
producer has stopped. CLEANING means the lease has actually been suspended and
adopted by the cleanup task. Terminal dispositions are NO_WEB/OFFLINE, SUCCEEDED,
CLOSED/FAILED, or CLEANUP_FAILED; all retain the same duplicate-decision latch.

| Start / event | Synchronous transition and required completion |
| --- | --- |
| Empty or replaceable terminal slot / decide | Resolve existing binding; reject same binding; enter lease; DECIDING with an unresolved producer signal. |
| DECIDING / valid controlled result, no close | Construct and retain the exact returned plan; suspend lease; resolve decision producer signal; PENDING_PLAN; return. No await separates publication, suspension, and state update. |
| DECIDING / ordinary no-web or offline, no close | After awaited preparation/policy work and its mandatory cleanup are terminal, finish lease and resolve producer signal synchronously; terminal NO_WEB/OFFLINE; return. No citation dismissal is added to normal fallback. |
| PENDING_PLAN / answer | Check exact plan `is`, issuing record, requested turn, exact active binding, not closing, unconsumed state; consume once, create fresh unresolved producer signal, resume lease, require active, set ANSWERING, then authorize. All before the first await. |
| ANSWERING / successful result, no close | Finish all provider/source/receipt/accounting work owned by this producer; form the answer; finish lease and resolve producer signal synchronously; terminal SUCCEEDED; return without closing citations. |
| DECIDING or ANSWERING / exception, cancellation, or closing noticed at terminal boundary | Establish closing synchronously; retain the primary outcome; ensure a shared cleanup task; after actual producer-owned work terminates, suspend lease and resolve producer signal; await shared cleanup; then re-raise original error/cancellation, or reject an otherwise successful result as closed. |
| PENDING_PLAN / close | Fence and invalidate answer synchronously; ensure shared cleanup task; producer signal is already resolved; cleanup resumes the suspended lease without an active-admission check and becomes CLEANING. |
| CLEANING / terminal cleanup succeeds | Finish adopted lease from cleanup Task; mark terminal CLOSED/FAILED, preserving method primary outcome. Close waiters can complete only after this. |
| SUCCEEDED or NO_WEB/OFFLINE / later explicit close | Fence already-terminal record; perform existing lifecycle cleanup as described below. Never resume its finished lease or enter a new provider operation. |
| Any retained binding / another decide | Reject synchronously before prepare, including after no-web, successful answer, failure, or close. |

If close wins while decide or answer is still producing, neither a new plan nor a
successful answer may subsequently escape the method. Check the fence after each
await before beginning the next producing stage and at final publication. An await
already in progress must reach its actual cleanup boundary; the fence cannot undo
it. Use an internal closed-operation rejection for an otherwise successful result;
do not fabricate Task cancellation or route it through a no-web downgrade catch.

If answer admission fails before resumption (copied/foreign/stale plan, active
binding failure), no provider call occurs. A legitimate pending lease remains
available to its existing close owner; a forged caller does not consume it. If a
failure occurs after resumption, the answer producer owns the handoff/cleanup path.

An explicit close before decide may install a terminal closed latch only if the
synchronous resolver and tracker still identify that exact already-active binding;
it opens no lease. With no active binding, use existing metadata cleanup only.
A sealed binding cannot subsequently enter decide anyway. Never create a binding
from close's UUID. Existing live records are closable without resolver success,
because their already-issued lease must be cleanable after seal.

## Producer handoff is not method return

`producer_quiescent` means: this decide/answer invocation has reached its final
producer boundary; every awaited operation/source/UoW it owns has actually ended;
it can perform no further reservation, route persistence, provider work, source
publication, or citation issue; and its lease is suspended or finished.

It does **not** mean the public method returned or the invoking Task completed.
On failure, the method can resolve that signal and remain in its finally awaiting
cleanup. A linear engine may keep using the same Task after answer returns and
await close from its own finally. LangGraph may use another Task for each method.
None of those caller Tasks is joined, retained as a synthetic attachment, or
cancelled by this state machine. The signal is synchronization for ownership
transfer, not a fabricated descendant Future used to bridge separate leases.

Use one small workflow-private cleanup coroutine/task per live close operation.
The public producer executes in its existing engine Task; do not introduce a
new worker Task for the entire decide/answer merely to get a join handle. On
method-owned failure, start/join exactly the same cleanup task used by external
close, but **suspend and resolve the producer signal before awaiting that task**.
The cleanup task never calls public close recursively or waits for method return.

All waiters shield the shared task from their own cancellation. A cancelled method
must continue joining necessary cleanup while preserving its original cancellation;
repeated cancellation cannot detach live cleanup or falsely report completion.
Use the project's existing cancellation-preserving terminal-join pattern. Do not
extend session/coordinator deadlines. If an external waiter stops waiting because
its existing deadline expires, the private cleanup task and lease remain retained;
that timeout is not successful close. Infrastructure inability to start/retain the
task must fail coverage, not discard an open body.

## External close while a producer is active

Before close's first await, set `closing`, record its requested scope, select the
current producer signal, and publish exactly one shared cleanup task. Another
answer cannot consume PENDING_PLAN after that fence. A simultaneous failure joins
the already-published task rather than installing a second cleanup owner.

The cleanup task may first call the **existing route lifecycle** while the producer
still runs, to request its established revocation effects promptly. It cannot yet
resume or finish the producer's bound lease, and it performs no provider work.
The record guarantees the original lease remains open until this task finishes:
the producer sees closing and hands it over instead of taking its ordinary finish
path. This is a joined cleanup chain, not an attachment-capability expansion.

Then the task awaits the captured producer-quiescent signal, resumes the suspended
lease, and performs a final route close followed by final citation close. It uses
`resume_body`, **not** `require_active`, for cleanup after sealing. If the producer
was already suspended at close entry, skip the preliminary scan and do just the
final sequence. If a preliminary scan races a late reserve/persist, the final scan
must see it. Citation cleanup occurs after possible final citation publication.
No session/coordinator lock is held while waiting for the producer.

An early route error does not skip the producer join or either final cleanup
attempt. Preserve primary/secondary errors using existing close's error aggregation
convention. If required final cleanup remains unproven, report failure and record
`CLEANUP_REQUEST_FAILED` through the existing tracker fault channel; do not claim
a successful drain. Once all cleanup Tasks/UoW workers have actually terminated,
the cleanup owner may finish the body even on failure, with the tracker fault
preserving the failed proof. A terminated cleanup error and a still-live cleanup
operation are different conditions.

The preliminary scan can itself wait behind the producer's transaction lock. That
is acceptable while the worker transaction can terminate independently. No helper
may make worker termination depend on the cleanup task that is waiting for it.

## Actual close effects and after-success cleanup

`workflow.py:512-520` delegates citation close to registry `dismiss` or `close`.
The inspected citation registry is memory-only. `cancel`/`error` dismiss the target
turn; `privacy_shield`, `restart`, `session_end`, and `stop` close all manager-held
session registries. Preserve these existing effects. Merely marking a record
closed does not dismiss citations, and calling close on normal success would
change existing inspection behavior.

`route_authorization.py:553-584` opens a real AsyncUnitOfWork, scans routes, releases
and deletes routes proven unsent (also deletes matching already-terminal settled
or released routes), schedules subject-purpose effects, and commits. The release
helper at :825 is **not** an unconditional delete or universal reconciliation.
For nonterminal sent routes it can leave the route in place while scheduling an
event with no released IDs. The effects at :449-471 enqueue and signal; worker
`:366-383` later requests active-task cancellation and conservative reconciliation.
Close returning does not prove that worker completed or that provider recall occurred.

Therefore after SUCCEEDED, explicit close is separate **existing lifecycle cleanup**:
await route lifecycle and citation cleanup, including the UoW's real terminal
worker join. It requires no active provider lease, new permit, new admission, or
resurrection of the finished body. It is not wholly in-memory metadata work: it
may settle/delete durable route metadata and schedule independently owned effects.
Those existing effects remain owned by the outbox worker and cancellation registry.
Do not convert this later cleanup into a claim that the earlier operation drain
waited for a future user citation dismissal or every outbox event.

For the retained current terminal record, concurrent explicit closes share one
cleanup task. After its successful completion, repeating an already-applied scope
can return without another scan: duplicate decide/answer is prohibited, so this
binding cannot publish more routes/citations. A genuinely broader requested citation
scope must still be honored. Store bounded requested/applied scope bits: target
turn dismissal and manager-wide registry close, using the first actual caller's
reason for each. Do not let an earlier cancel suppress a concurrent stop. Recheck
new scope requests after any await before declaring shared cleanup complete.

After the current slot has been replaced, old-turn close has no live search producer
to join and uses the existing directly awaited lifecycle path. Do not retain an
unbounded completed-close history just to suppress these repeated legacy requests.
Such repeated calls are resource-idempotent to the extent the existing lifecycle
is, **not guaranteed exactly-once outbox emission**: separate scans of surviving
sent routes can enqueue distinct events. The early/final two-scan protocol can do
the same. Tests must not assume one callback/event means one completed cancellation.

## Required witnesses for approval/implementation

1. Direct façade gates inside prepare, real policy/reserve, authorize, and actual
   orchestrator: pre-await admission coverage; exact household/session/binding
   validation; drain blocked while each producer runs; pending-plan gap covered;
   exact-plan identity/replay/concurrent-answer rejection. No test-created caller
   Task should be counted as the body after method handoff.
2. A failure starts shared cleanup, resolves producer quiescence while the method
   still awaits it, and then exits with the original error/cancellation. An external
   close racing the same failure coalesces. Repeated cancellation does not cancel
   shared cleanup. Assert ordering of producer signal, cleanup entry, lease finish,
   method return, and unrelated caller continuation independently.
3. External close before late route persistence and before late citation issue:
   early scan may see nothing; final scan/dismiss after producer handoff removes
   late publishable authority/citations. A blocked producer keeps close pending;
   do not unblock it by a fake close implementation or a second invented canceller.
4. Real SQLCipher reserve commit held during cancellation, with actual policy and
   AsyncUnitOfWork terminal cancellation join. Session/coordinator reconciliation
   must not begin while the commit worker is live. After release, verify exact
   durable request/attempt/household/turn binding, zero provider calls, no usable
   late route, and existing budget reconciliation's terminal/idempotent result.
5. Both actual engines through actual ContractConversationWorkflow and actual
   session/coordinator admission/finalization: success releases search lease before
   wrapper finish; citations remain inspectable; cancellation before plan, in the
   pending gap, and during answer reaches cleanup without joining engine callers.
   Root's Task-identity evidence is accepted; do not repeat it as a substitute for
   these composed behavior tests. Keep ports.finish's actual cleanup meaning.
6. No-web then duplicate decide, success then duplicate decide, failure/close then
   duplicate decide all reject the exact still-admitted binding before prepare.
   A legitimately admitted replacement binding can replace only a terminal slot;
   old equal/copied plans stay rejected; retained bookkeeping stays constant-size.
7. Close after success/retirement works with no active binding and does not reopen
   the old lease; route/citation effects remain real. Concurrent cancel plus stop
   preserves wider registry cleanup. Two scans/coalesced close do not double-release
   budget, while acknowledging that outbox event counts may exceed one.

## Precise limits and remaining conflicts

- Passive close cannot promise prompt termination of authority preparation or
  pre-registration work with no existing canceller. It may wait for natural exit
  or existing session/engine cancellation. The narrow LangGraph predicate already
  established by root (published plan OR decision-started with branch None) is
  necessary to request close during decide; it is not cancellation authority.
- Cancellation can occur after reserve commits but before a route exists. The
  façade's final route scan cannot release a reservation it cannot discover via a
  route. Its proof is producer/UoW termination **before existing coordinator budget
  reconciliation**, not all reservations released by close alone. A requirement
  that close alone reconcile this gap would need a separately approved owner/API.
- Final route cleanup plus producer quiescence does not imply every outbox event
  has drained. A requirement that privacy/session close globally await those effects
  needs their existing owner barrier examined separately; never add wait_all or a
  second canceller here to make a fixture finish.
- Wider citation reasons currently clear all registries. Coalescing must preserve
  that behavior even for an old-turn close; narrowing it to one session is product
  policy outside this slice. Concurrent cross-admission old-turn close/reused UUID
  semantics are not established by the current production path and are not invented.
- The terminal latch is intentionally bounded to the singleton current admission.
  It cannot prove durable anti-replay across process restart, UUID reuse, or a new
  native admission. Those remain native authority/reopening questions.
- **Standalone metadata-close overlap needs one final lifecycle decision.** A
  successful old turn can have a finished provider lease yet a later explicit
  route/citation close still running when a new turn is admitted. Singleton active
  admission alone does not rule this out. Blocking replacement of the one slot
  until that standalone task completes would introduce a new search rejection
  for an otherwise admitted turn. Prefer decoupling the old metadata-only close
  from the producer slot under its existing awaiting close caller, while replacing
  only the terminal admission latch; but retained/coalesced metadata tasks then
  need an explicitly bounded owner if callers are allowed to stop waiting. Verify
  the actual close caller's existing cancellation/deadline ownership before choosing
  that small bookkeeping variant. Do not revive the provider lease, manufacture
  a provider operation, or silently evict a still-running task to resolve it.

These limits do not prevent the bounded private state machine. They prevent
overstating it as global cleanup, new consent authority, or completed production
search/privacy/readiness coverage.

## Follow-up addendum: resolve terminal metadata-close overlap

2026-09-21. Targeted source tracing only; no engine diagnostics or tests repeated.
**Recommendation: preserve direct await for terminal/retired metadata cleanup.**
The façade creates/coalesces a private cleanup task only for an unfinished producer
lease. Once that lease-owned cleanup is terminal, no new private metadata task,
metadata-task registry, or completed-scope cache is needed. This supersedes the
earlier terminal-close coalescing proposal and resolves its overlap conflict.

### Actual callers and existing ownership

An exact `close_turn` reference inventory under `apps/core/src/tuntun_core` found
only two façade call sites: linear engine `conversation.py:502` and LangGraph
`langgraph_adapter.py:230`. Other occurrences are definitions, protocols/interface
validation, and the façade's own calls into route/citation lifecycle dependencies.
No production callback registration captures `workflow.close_turn` indirectly.

| Actual owner | Observed cancellation/finalization contract |
| --- | --- |
| Linear engine finally, `conversation.py:481-503` | Closes a failed pre-branch decision or unpresented controlled plan. `_await_owned_cleanup` at :345-362 owns an ensured cleanup Task and repeatedly shields/joins it through caller cancellation. The engine cannot finish this finally until close is terminal; existing port finish follows it. Reasons passed are cancel/error. Successful search answer followed by failed synthesis/playback is already a terminal-provider metadata-close case. |
| LangGraph finalizer, `langgraph_adapter.py:312-336` | Same failed/unpresented condition. `_close_controlled_search_once` at :221-232 owns an existing engine-level per-turn Task, and `_await_task_owned` at :127-147 shields and observes it through cancellation. Finalization later removes its per-turn mapping at :376-377. No second façade task is necessary for terminal metadata work. |
| LangGraph explicit cancel, `langgraph_adapter.py:406-430` | While active, marks cancellation and joins the same engine-owned close Task when its current ownership predicate matches. Its local awaited Task remains a strong owner even if another engine path later removes the mapping. It then owns checkpoint cleanup. Neither repeated caller cancellation nor removing the mapping cancels the shared Task or turns acknowledgement into quiescence. |
| ContractConversationWorkflow, `contract_workflow.py:87-168` | Has no direct search-close call. Owns/tracks the execute Task containing the engine and awaits it shielded. Normal finalization untracks only terminal execute work before session/coordinator finish. Cancellation runs `_complete_cancel_barrier` (:64-74), which shields/joins the existing coordinator cancellation operation despite repeated outer cancellation. |

The wrapper does not impose a separate close timeout. The coordinator's existing
tracked-task join bound remains authoritative: `turn_coordinator.py:689-719,856-877`
cancels tracked execution, waits its configured join timeout, retains stubborn
Tasks, and refuses reconciliation/release on unproven completion (:760-803). A
metadata close stuck in an engine finalizer therefore keeps that tracked execute
Task incomplete. Preserving direct await does not permit the wrapper to silently
release an unfinished finalizer, and adding a façade Task would not cure a deadline
failure. Existing bounds and error behavior stay unchanged.

Session end does not supply another search owner: the actual registrations in
`container.py:3316` and `installed_live_cloud_production.py:859` install
`contexts.on_session_ended`; `personalized_turn_context.py:192-193` only clears
language state. `SessionManager` awaits its finish/cancel barriers, context leases,
and registered handlers (`manager.py:251-346,551-575`). The simulated-end route
calls `end_context_session` through `api/dependencies.py:101-108`; it adds no
search-close call. The installed live-cloud builder has no controlled-search
reference; it is not evidence for a further hidden search-close owner.

Shutdown at `bootstrap/lifecycle.py:24-31` awaits coordinator cancellation for an
active turn, thereby reaching engine-finalizer ownership through tracked execution.
`container.py:3105-3146` stops existing subsystem lifecycles without calling the
search façade. Startup restart recovery (`lifecycle.py:133-144,278-295`) wires
stale-media discard, ambiguous settlement, idempotency reconciliation, and proposal
preservation; it never calls this process-local façade. The close reason literal
`restart` (or `session_end`/`stop`) is supported behavior, not proof that a production
lifecycle hook invokes it today. This addendum does not add any such hook or claim
successful-turn citations are cleared by those hooks.

### Smallest bounded dispatch rule

1. With a matching unfinished producer lease, fence and join the existing private
   shared cleanup task exactly as previously specified. Do not replace/evict the
   live producer record. A caller that enters while this cleanup is running joins
   it, even if the producer itself has already handed off.
2. With a terminal provider record or no matching record, directly await the
   existing route-close/citation-close sequence in the current close invocation.
   Preserve its two-attempt BaseException aggregation (`workflow.py:926-941`).
   No `create_task`, private coalescing, applied-scope suppression, new permit, or
   provider lease is introduced on this branch. For a currently active exact
   binding that has not decided, a closed admission latch can still fence future
   decide; that latch owns no metadata Task.
3. A new exact admitted binding may replace the previous terminal latch even while
   an old invocation is directly awaiting metadata cleanup. That invocation owns
   only its local turn/reason and the awaited lifecycle dependencies. It must not
   mutate the replacement record after its awaits. An unfinished producer lease
   or its unfinished adopted cleanup is the only live-record eviction prohibition.

This leaves one bounded current-admission latch and at most its one lease-owned
cleanup task. Ordinary coroutine locals owned by existing close callers require
no new persistent workflow registry. Terminal/retired close calls do not enter
the latch for historical turns, so they cannot block or overwrite an unrelated
replacement admission. Lease-owned task terminal publication must have no await
between final body finish and completing its record transition.

Repeated terminal calls each perform the existing lifecycle sequence. Separate
calls with cancel and stop retain their separate existing effects; no new reason
precedence or exactly-once metadata scan promise is needed. Two calls can race or
enqueue multiple outbox events just as before. The lifecycle UoW still owns and
joins its real workers (`async_unit_of_work.py:147-190,345-358,390-442`); direct await
does not detach database work. The real citation-close implementation has no
suspending await and changes its in-memory registry synchronously when awaited.

No inspected production caller provides a counterexample requiring a second
private metadata owner. A future caller that deliberately fire-and-forgets close
would need its own explicit lifetime contract, as it does today. Likewise, direct
await alone does not promise success under cancellation: the existing caller
observes an error/cancellation after cleanup attempts. An old stop-like close can
still clear manager-wide registries created by another turn; that is the already
identified global registry behavior, not a new ownership reason to reject that
turn or to retain the old producer lease.

The focused witness needed for this resolved corner is an old terminal direct
route-close blocked at its actual lifecycle await while a separately legitimate
new binding enters decide: new admission is accepted, old close finishes under
its original caller, new record remains unchanged, and no new façade metadata
Task or unbounded history appears. Keep existing real-engine cancellation/finalizer
witnesses; no separate exactly-once metadata/coalescing requirement remains.
