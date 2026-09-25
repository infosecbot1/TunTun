# Controlled search operation handoff

## Scope and choice

Internal Phase1 async/privacy ownership repair under the user's standing
small-design approval. Cover the actual ControlledSearchWorkflow from before
authority preparation and budget reservation through the pending-plan gap,
answer production and terminal cleanup. The existing SessionManager,
TurnCoordinator, privacy tracker and cancellation owners remain authoritative.

No Git writes, installs/dependencies, network/listeners/browser/SSH/VPN/Reachy,
provider calls, recording, installed DB/Keychain/credentials or commissioning.
Existing offline tools and private synthetic boundaries only. Preserve the417
dirty paths captured by `search-operation-handoff-baseline.json`, except assigned
overlaps. Accepted PTT/provider lifetime work is a dependency, not work to repeat.
Full Phase1, global worker/transport privacy, enrollment and home readiness remain
open. This increment does not add product authority or qualify a live deployment.

Approaches considered:

1. One private exact-binding record and the existing lease's suspend/resume APIs.
   Selected: covers the cross-task handoff without changing graph/public plans.
2. Pass leases through both engines and graph state. Rejected: unnecessarily
   widens orchestration/checkpoint contracts and risks retaining private state.
3. Separate decision/answer leases bridged by a synthetic retained Future.
   Rejected: the already-open body directly models this gap; another synthetic
   descendant is not evidence of actual work.

## Admission and bounded ownership

ControlledSearchWorkflow gains required keyword dependencies:

```python
operations: PrivacyOperationTracker
resolve_admission: Callable[[UUID], SessionAdmission]
```

Require the exact tracker type and a callable resolver. The production builder
passes `self.core.operations`; its synchronous resolver reads the existing
SessionManager.active and rejects missing/wrong-turn admission. No new admission,
native permit refresh/capture, context lease or authority from caller UUIDs.
Production has no optional untracked mode; the two direct test constructors must
explicitly supply real admitted tracking fixtures.

After existing argument validation, decide resolves the exact SessionAdmission,
requires its matching turn and non-null context_session_id, obtains the exact
active TurnBinding for its household/turn, rejects an already-used binding,
enters one lease and publishes DECIDING before the first await. Validate prepared
authority household/session/turn and issued route household/session/turn against
that admission; retain all existing subject/provider/model/commitment validation.
Binding rejection is outside existing no-web/offline preparation downgrade catches.

One current record follows the singleton admitted turn. Keep a compact terminal
duplicate-decision latch for that same exact binding, including no-web, success,
failure and explicit close. A new exact admitted binding may replace a terminal
record, never an unfinished lease/lease-owned cleanup. Do not keep historical UUID
sets, admit another turn, change tracker capacity, or accept possession of a plan
as admission. Clear terminal plan/authority/lease references and completed private
outcomes when current waiters no longer need them; no unbounded task/error history.

Use a private `services/search/operation_handoff.py` module for lifecycle records
and cleanup mechanics; keep search authority/decision/answer logic in workflow.py.
No record, lease, private signal or Task enters public DTOs, graph state/checkpoints,
route persistence or external APIs. Helpers remain workflow-private and must not
depend on PTT-specific modules.

## State and producer handoff

| Event | Required transition |
| --- | --- |
| New admitted decide | Enter lease on existing caller Task; DECIDING; fresh pending producer signal. |
| Controlled decision | Store exact returned plan object; suspend lease; resolve producer signal; PENDING_PLAN; return without an intervening await. |
| Normal no-web/offline decision | Finish awaited owned work, finish lease, resolve signal, retain terminal latch; preserve existing branch behavior. |
| Answer | Before await, require exact plan `is`, same record/turn and current active binding; consume once, resume lease, require active, set ANSWERING and fresh signal. |
| Successful answer | Complete real orchestrator/provider/source/receipt/accounting work; construct result; finish lease and signal synchronously before returning; keep citations inspectable. |
| Active producer error/cancel or observed close | Fence publication, preserve primary outcome; terminate owned producer work, suspend lease and resolve signal before awaiting shared cleanup. |
| Pending-plan close | Fence answer synchronously; cleanup adopts the already-suspended lease. |
| Cleanup completion | Finish adopted body and publish terminal state without an await gap; keep failed proof sticky when cleanup is unproven. |

`producer_quiescent` means no further reservation, route persistence, provider
work, source publication or citation issue can emerge from that producer, and
the body has been suspended/finished. It is not method return or whole caller
Task completion. A failing method may signal quiescence and still await cleanup.
Never join/retain the enclosing engine/caller as a synthetic search child. Linear
uses one Task across methods; LangGraph uses distinct node Tasks; both must work.

Check the closing fence and lease.require_active after each façade-owned await,
before starting its next producing stage and before publishing success/plan.
An already-awaited policy/UoW/orchestrator may finish internal work, including late
reserve/persist, before its real terminal boundary; the final cleanup handles it.
Do not claim the fence cancels that operation or add another canceller. A close
that wins must prevent a subsequently returned plan or successful answer. Raise
a content-free private closed-operation error, not fabricated cancellation or a
no-web downgrade. Existing substantive errors and cancellations retain identity.

Invalid/copied/foreign/stale plan rejection before resumption performs no provider
call and does not consume the legitimate pending plan or its cleanup authority.
Failures after resumption follow producer handoff and mandatory cleanup.

## Shared cleanup while the lease is unfinished

Before close's first await, fence the matching record, invalidate answer, record
requested citation scope/reason, and publish one private shared cleanup operation.
Producer failure and simultaneous external close must join that same operation.
Its actual Task never waits for method return/caller termination or calls public
close recursively. Existing callers keep owning their ordinary engine cleanup.

If a producer is running, perform an early existing route-lifecycle close to
request current revocation effects, then join producer_quiescent. An early error
cannot skip the producer join or final route/citation attempts. If already
suspended, skip the early scan. Resume the lease for cleanup with resume_body,
not require_active: cleanup must work after seal. Perform final route close then
final citation close after all possible late persistence/publication. No session
or coordinator lock is held while joining. A preliminary DB scan may wait for
the producer's independent transaction lock; no worker may depend on this closer.

Preserve citation scope: cancel/error dismiss the target turn; privacy_shield,
restart, session_end and stop clear the manager's registries as existing code does.
For concurrent unfinished-lease closers, bounded turn/all scope bits retain the
first reason requesting each scope. A narrow request cannot suppress a concurrent
wide request. Recheck scope additions after awaits before terminal publication;
perform only the additional existing effects required by the new scope. Multiple
route scans may enqueue multiple outbox events; exactly-once event emission is
not a contract. Existing budget settlement remains idempotent.

Capture actual cleanup BaseException in a benign private result so a Task cannot
leak SystemExit/KeyboardInterrupt into loop shutdown. Observe actual Task terminal
state using trusted base-Future operations. Waiter cancellation must not cancel
shared cleanup; preserve the first caller cancellation and join through repeated
cancellation. Producer's earlier failure/cancellation remains primary; secondary
errors use safe base add_note, never an overridable hook that can skip cleanup.
An otherwise successful producer cannot publish success if its required cleanup
or closing state forbids it. Internal cleanup cancellation is failure, not success.

Task setup is synchronous and published before startup; gate the actual owner
until its identity/record is installed, respecting default/custom/eager factories.
On rejected creation cancel the startup gate and close only unstarted native
wrappers; never close a live wrapper or retry/bypass the configured factory.
Failed creation or prestart cancellation latches CLEANUP_REQUEST_FAILED and
permits one same-caller fallback after the producer signal, with a published
fallback-driver identity and shared terminal settlement in finally. Reject
normal-owner/fallback-driver self-join. Fallback must not leave an open suspended
body abandoned, claim cancellation isolation, or erase failed coverage. Preserve
primary setup/caller cancellation even when fallback also fails. No Task discovery.

Final cleanup failure latches CLEANUP_REQUEST_FAILED through the shared tracker.
Once actual cleanup work has terminated, finish the body even on failure, with
the fault denying healthy drain. Still-running work and terminated failed proof
are distinct; neither timeout nor an empty route scan is successful completion.
Do not extend coordinator/engine deadlines or auto-reopen a blocked turn.

## Terminal or retired metadata cleanup

After provider success/no-web or completed lease-owned cleanup, explicit close
uses the existing directly awaited route-close/citation-close sequence. No new
private metadata Task, coalescing cache, lease revival or provider operation.
Actual linear/LangGraph callers already shield and join their cleanup owners;
ContractConversationWorkflow/coordinator still owns engine execution.

A current active binding closed before decide may receive a terminal closed latch
only when the existing resolver/tracker identify that exact active binding; close
does not create a binding. Retired/unknown turn close remains existing lifecycle
cleanup. Existing live records remain closable after seal without resolver success.

A genuinely new admitted binding may replace an old terminal latch while a prior
direct metadata close is awaiting its own lifecycle operation. That old invocation
uses local turn/reason only and must not mutate the replacement record after its
awaits. No new search rejection, unbounded history or live-record eviction.
Repeated terminal calls keep existing separate lifecycle effects; a wide reason
may clear newer manager-wide citations exactly as before, not a new policy here.

Route close can commit unsent releases/deletions and enqueue subject-purpose
revocation/reconciliation. Its return is not worker-drain proof. A reservation
committed before any route exists cannot be found by a final route scan; the
coverage proof is that the producer/UoW terminates before existing coordinator
budget reconciliation. Do not add another reconciler or a global wait_all.

## Actual composition and evidence

The one production ControlledSearchWorkflow constructor injects exact shared
tracker and synchronous current SessionAdmission resolver. Existing build_workflow
already accepts controlled_search and session_manager; do not widen it. Successful
search body ends before actual ContractConversationWorkflow finalization. Tests
must not turn ports.finish into a substitute session/coordinator barrier.

LangGraph explicit cancellation owns search when a controlled plan is published,
or when decision-started is true and branch is still None. Started alone is wrong:
it remains true after completed no-web/offline decisions. Keep graph state free
of private ownership. Verify with actual engines/façade, not fake close that
unblocks its own producer. No new explicit-cancel promptness promise is made.

Required witnesses:

- [x] Actual prepare/policy-reserve/authorize/orchestrator gates keep drain pending;
  exact admission and plan identity/replay checks precede provider calls.
- [x] Cross-task pending-plan handoff, same-binding terminal duplicate rejection,
  legitimate replacement and bounded bookkeeping work without caller self-join.
- [x] Producer failure/external close coalesce; late routes/citations are removed
  only after real producer quiescence; wider cleanup reasons remain effective.
- [x] Actual eager/custom task startup rejection, prestart/internal/repeated waiter
  cancellation, scalar errors and setup fallback preserve primary/fail-closed proof.
- [x] Real BudgetGuard/SQLCipher/AsyncUnitOfWork commit held through cancellation
  prevents coordinator reconciliation until terminal; exact durable bindings and
  no-provider result are checked, including reserve-before-route absence.
- [x] Both real engines through actual ContractConversationWorkflow and manager
  release successful bodies before finalization, preserve inspectable citations,
  and close correctly before plan, in the gap and during answer.
- [x] Old terminal direct cleanup can overlap valid replacement without mutating
  the new record or introducing private metadata Tasks.
- [x] All366 baseline cases plus new affected/security/contract tests, scoped
  statics, independent task/final reviews, exact hashes and417path preservation.

Self-review: this is one connected internal handoff repair; admission, cancellation,
consent, provider routing, global outbox ownership and privacy reopen policy do
not change. Each new lifetime claim requires actual production-bound evidence.
