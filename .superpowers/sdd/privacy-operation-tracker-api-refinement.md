# Passive operation tracker API refinement

Read `privacy-operation-lifetime-root-notes.md` first. This supersedes the earlier permanent global seal and permanent turn UUID tombstone suggestions. Design only; no source/tests or external operations changed/run. Scope is the connected per-turn provider drain prerequisite, not global production enablement.

## Smallest usable API

All mutation methods below are synchronous and confined to one bound asyncio loop/thread. No registry method cancels a task, closes transport, reopens native authority, creates a job claim or reconciles a budget. Constructors of returned handles are private. Types below are proposed implementation interfaces.

```python
class PrivacyOperationTracker:
    def __init__(self, authority: PrivacyAuthorityStore, *,
                 max_turns: int, max_operations: int,
                 max_retained_futures: int) -> None: ...

    # Lifecycle-owner interface; coordinator alone issues ordinary session turns.
    def admit_turn(self, *, household_id: UUID, turn_id: UUID,
                   permit: RoutePrivacyPermit) -> TurnBinding: ...
    def require_active_turn(self, *, household_id: UUID,
                            turn_id: UUID) -> TurnBinding: ...
    def seal_turn(self, turn: TurnBinding) -> TurnDrain: ...
    def retire_turn(self, turn: TurnBinding) -> None: ...

    # Producer interface.
    def enter(self, turn: TurnBinding) -> OperationLease: ...

    # Internal fail-closed notification; cannot clear a fault.
    def coverage_failed(self, *, code: CoverageFaultCode) -> None: ...

    # Optional shared primitive for subsequent global consumer, not enablement.
    def observe_closed(self, observed: PrivacyAuthorityObservation) -> ClosedDrain: ...

class OperationLease:
    def retain(self, future: asyncio.Future[Any]) -> None: ...
    def finish_body(self) -> None: ...

class TurnDrain:
    def require_not_joining(self, task: asyncio.Task[Any]) -> None: ...
    async def wait(self, *, deadline: float) -> None: ...
    def require_drained(self) -> None: ...

class ClosedDrain:
    def require_current(self) -> None: ...
    def require_not_joining(self, task: asyncio.Task[Any]) -> None: ...
    async def wait(self, *, deadline: float) -> None: ...
    def require_drained(self) -> None: ...
```

`CoverageFaultCode` is a closed enum of content-free diagnostic codes, e.g. RETENTION_CAPACITY, CALLBACK_REGISTRATION, INVALID_FUTURE, LATE_REGISTRATION, OWNER_EXIT_WITH_OPEN_BODY. Store the first fault plus a bounded count; never retain unbounded exception objects or per-fault history. A coverage fault means no subsequent drain can qualify in this tracker instance. Existing owners continue cleanup. No reset API; restarting via the established process owner is the conservative recovery, not permission to restart autonomously. If an existing verified recovery owner is later authorized to clear this state, that requires a separate proof covering the omitted work.

The initial `max_*` values are explicit composition constants selected against existing producer limits and offline stress fixtures, not silently invented here. Bounds count live state, not historical operations. Turn/operation admission capacity is checked **before** work starts: clean denial there needs no coverage fault because no work was admitted. Retention capacity failure occurs after an actual task may exist and therefore latches a coverage fault.

## Minimal data structures and retention

The tracker holds authority identity, owning loop/thread identity, immutable limits, a bounded first-fault record, and these dictionaries:

```python
turns: dict[UUID, TurnBinding]             # only live lifecycle-owned bindings
operations: dict[int, _OperationEntry]     # id(entry), entry held strongly
retained: dict[int, _RetainedFuture]      # id(future), future held strongly
waiters: set[asyncio.Future[None]]         # one per bounded owner drain wait
```

Use an explicit bounded waiter count or coalesced coordinator wait rather than an unlimited subscriber API. A turn binding stores tracker identity, household/turn, exact admission permit, phase ACTIVE/SEALED/RETIRED and the set of its live entry keys. It need not store completed entries. An operation stores its binding, `body_open`, actual body task, retained-future keys, and a terminal/closed flag. A retained future record stores the actual future plus referencing operation keys (or prohibit cross-operation retention and give the PTT parent sole ownership of a particular quarantine future). Prefer the latter in this increment: each retained future belongs to one operation lease; repeated retain on that same lease is idempotent, competing ownership latches fault. Separate AttemptRunner lexical bodies still appear as independent entries; this is conservative nesting, not a need to retain the same future twice.

Use integer identity keys with strong reference identity checks. Do not use arbitrary Future equality/hash implementations as ownership identity. Once a completed future is observed and removed, drop its references. Once a body is closed and its retained set is empty, remove its entry and its turn's entry key. Lease objects held by callers become terminal and cannot revive their removed entry. Closed handles retain their own invalid state; tracker memory does not need to remember every retired UUID. A sealed turn retires only at actual zero and successful lifecycle-owner release; a faulted tracker may remove physically terminal records to avoid a leak but can never qualify a drain.

The tracker cannot accept UUID-only producer entry and also forget old turn UUIDs while promising that arbitrarily late work for those UUIDs will always reject. Therefore `enter` takes an opaque binding, and `require_active_turn` resolves only the currently owner-admitted binding. It never auto-creates one from an AttemptTemplate UUID. On retirement remove the map entry and mark the retained binding object RETIRED; old bindings keep rejecting without registry tombstones. Ordinary coordinator turn IDs are fresh by the existing lifecycle contract. A deliberately reissued identical UUID is not safely distinguishable to a stale UUID-only caller; for strict protection across that misuse, pass the original binding explicitly through the request context, not just a lookup. Do not claim a bounded UUID map proves universal historical UUID uniqueness.

## Authority and admission algorithm

`admit_turn` checks exact `PrivacyAuthorityStore` and permit authority identity, household/turn types, capacity and absence of that live turn. Register the binding then synchronously recheck `permit.require_current()` and remove on failure. `enter` checks tracker/binding identity, ACTIVE phase, current permit, capacity, then inserts the entry and revalidates the native permit before returning. There is no await in insertion/validation. Native closure on another thread is allowed: an operation passing the last check is already visible to a later loop-side drain. Gateway native admission remains the final provider invocation fence.

Both `admit_turn` and `enter` fail when the sticky coverage latch is set. Retention/terminal cleanup remains allowed so work can end. A native close does not mutate the registry into a permanent globally sealed state. `seal_turn` is a lifecycle fence for one binding; it does not change native authority. `observe_closed` verifies the supplied closed observation against a fresh actual snapshot and produces an observational handle over all currently live runtime entries, including entries admitted in the previous open generation. It does not grant reopening power.

Closed-handle validation compares authority object identity, process epoch, raw word, generation and closed state every time. Reopening/reclosing invalidates the old handle even if its operations are now zero. A new legitimate native open permit may admit a new lifecycle-owned turn without a registry reset. Old turn bindings keep their original permit; they cannot silently acquire the new epoch/generation. This supports the native model without inventing a composed reopen owner. The current production absence of a completed reopen owner remains an integration limitation.

A turn drain is bound to that exact turn object and its SEALED state, not an assertion of global closure. It can finish ordinary turn cancellation while native authority remains open. A privacy budget adapter still must separately validate its exact native closed scope before accepting a privacy effect.

## Body and actual future semantics

An AttemptRunner body is a lexical operation region, **not the lifetime of its whole conversational caller task**. `enter` records `asyncio.current_task()` for direct self-join checks, then `finish_body` closes the region in the outer finally only after reserve/UoW completion, retries, stream close and terminal cleanup. The caller may continue or call session finalization after this region closes; the registry must not wait for the entire caller task.

`retain` is for actual asynchronous work that can outlive this lexical region. The existing owner still retains and handles the task; the tracker is a passive observer. Accept genuine asyncio Future/Task objects on the bound loop, using base descriptors for loop/done/callback operations so a hostile Future subclass cannot claim completion or replace callback behavior. For example, use `asyncio.Future.done(future)` and the corresponding base `get_loop`/`add_done_callback` operations rather than `future.done()` or overridden await. Exact allowed asyncio Future/Task implementation support should match the existing DeadlineGuard substrate. Any descriptor/callback failure latches coverage failure and must not authorize removal as terminal. Do not inspect provider results in this registry; real owners consume errors and scrub sensitive exception content.

On `retain`: check the lease still has a registered live entry; prune truly done retained futures; require either an open body or at least one still-live retained future (the existing producer chain); enforce capacity; insert the strong reference before installing the callback; install a callback that checks base completion and prunes; recheck base completion in case it completed during registration. Never remove a live retained future to make space. If already actually done, no new live slot is needed. A cancelled asyncio Future is terminal as a Future, but this says nothing about external work hidden behind it: retain the real inner future that the existing deadline owner uses for quarantined work. If a wrapper future can terminate while its UoW/inner work continues, retaining only the wrapper is incorrect.

Late child registration is allowed while the body is closed **and an already retained producer future remains live**. Thus a quarantined worker may attach its own still-running cleanup before it completes, using the same lease. Registration after the entire entry reached zero cannot reopen it: latch coverage failure and let the existing owner retain/finish the task. Producers must register escaping work before their last tracked predecessor completes. A done callback that launches new work after final task termination without prior registration violates this contract; no passive counter can infer that future work from a zero snapshot.

`finish_body` is synchronous, idempotent for that same lease, and closes only the body. It prunes actually done futures and removes the operation iff no live retained work remains. A body task unexpectedly terminating without `finish_body` is a coverage fault; add a base task completion callback for this defensive detection and remove it on body close. This is diagnostic/fail-closed behavior, not using whole-task completion as the normal operation boundary.

PTT attachment should create its lexical parent **inside the actual provider task's `_collect_playback` wrapper**, before its first provider/preparation await, and finish it when that wrapper returns, with escaping quarantine futures retained. The creator must install the provider task in the actual supervisor before yielding, and the coordinator fence/owner request must prevent a queued provider task from entering after seal. This avoids adding a generic task-creation API merely to cover a task that has not started and cannot yet reserve. In the race where cancellation precedes provider startup, entry rejects; there is no untracked reservation. The provider-parent entry spans stage gaps once work starts. The outer supervisor/finalizer task is never a provider operation body or retained child.

## Capacity fault versus two-phase child slots

Recommend the minimal sticky-fault version for this repair. At `DeadlineGuard._retain`/`retain_passive`, the existing owner has the actual future and its quarantine ownership. Call the passive lease hook there, preserving the existing owner retention regardless of hook result. On registration failure/capacity exhaustion, latch the registry fault **before any owning wrapper can return**; no drain may subsequently succeed. Do not swallow a hook failure and continue as if coverage exists. The bounded registry can omit adding the overflowing future because the existing owner retains it and the tracker has permanently disqualified completion; this is explicit failed coverage, not a silent claim that all work is tracked.

At AttemptRunner `_shield_terminal`, the existing method already joins its child despite repeated cancellation. No extra retained future is necessary while that property holds. At PTT provider parent, use the deadline owner's actual retained handles plus any transport-close task that can outlive the parent and advance call state. Owner-local bounded quarantine/task limits remain enforced by the existing owners; registry capacity does not replace them. A small diagnostic count can record rejected registrations without retaining unbounded task references.

Two-phase `reserve_child_slot` -> create -> bind could prevent capacity failure before new task creation, but would require restructuring all task-creation sites and arbitrary already-created Futures accepted by DeadlineGuard. It is not required to fail safely here. It becomes useful only if the product requires continuing recovery after capacity exhaustion without restart or forbids an unqualified-drain latch. Neither requirement authorizes a general child-task framework in this increment.

## Drain algorithm and self-join guard

`seal_turn` marks the exact binding SEALED synchronously before coordinator cancellation owners run. Existing entries may retain cleanup children, but no new operation may enter. `TurnDrain.wait` repeatedly: validate handle/fault; prune actual done futures; reject self-join; return only when the turn has no entries; otherwise install a private notification future with no await gap between the zero check and waiter registration, then await notification under the monotonic deadline. Completion/retention/fault changes wake notification waiters. Waiting never awaits/cancels the owned provider futures directly. On caller cancellation or timeout, detach/cancel only the private notification waiter; actual operations remain retained. Recheck fault and handle validity before return and after timeout/wakeup. `require_drained` is the same synchronous zero/fault/identity check for use immediately before the budget scan.

`ClosedDrain.wait` uses the same algorithm over all live entries and additionally reloads native state before/after each await and before return. Native change need not have a dedicated Python notification; if no registry event occurs, the bounded deadline wakes the waiter and it revalidates. Do not promise instantaneous wakeup on an external native word change. A caller may choose the existing bounded recovery retry cadence.

Direct self-join means the waiting/requesting task is an open operation body's task or any live retained future of the selected drain. `require_not_joining` rejects it, never omits its entry. Coordinator `cancel` must perform this check on the **requesting task before creating/awaiting its shielded barrier**, because checking only the newly created barrier task misses requester -> barrier -> requester cycles. The barrier itself checks again. If a registered workflow task tries to synchronously cancel and await itself while still inside an operation, reject the join; its owner must unwind the operation before awaiting finalization, or request cancellation without waiting via an already existing owner path. Do not invent an independent cleanup owner to repair that cycle.

These checks do not solve arbitrary asyncio dependency graphs: a retained child that awaits the finalizer can create an indirect cycle without sharing task identity. The concrete integration invariant is therefore essential: PTT provider/quarantine tasks must not await the outer finalizer/coordinator budget barrier; operation bodies close before their caller invokes session finalization; existing registered-workflow cancellation ordering must remain acyclic. Inspect/test those actual paths. Do not advertise generic self-join detection from a counter or context variable. No contextvar-inherited lease is treated as proof that an unrelated task belongs to a drain.

## Intended connected call sequences

**Fresh session.** SessionManager captures the native permit before its relevant awaits. Coordinator.start under its own lock validates that permit and calls `admit_turn` immediately before publishing ACTIVE, storing the returned binding. The manager passes household identity into this start boundary (new internal argument if needed). After start returns, manager rechecks before publishing admission; on stale authority it denies and arranges existing cancellation outside the manager lock. Deferred work uses its captured original permit and cannot be silently refreshed.

**Attempt and normal finish.** Production AttemptRunner resolves the current exact household/turn binding before its first await, enters, performs all attempt work, then finishes its body. The installed PTT provider parent enters inside its actual task and wires its lease to that pipeline's deadline-retention hooks. Normal coordinator finish seals the binding and refuses release while entries remain (or uses its existing owned finish operation to wait, without holding its lock across joins). After genuine zero and existing lifecycle completion, `retire_turn` removes the binding. It is not correct to seal and release immediately based only on coordinator's reservation inventory. Exiting AttemptRunner alone need not mean the provider-parent pipeline is finished.

**Cancellation.** Coordinator validates requester is outside its own selected operations, synchronously seals the binding when publishing CANCELLING, then invokes existing safety/cancellation owners. PTT receives a narrow request delegated to its existing supervisor interrupt/cleanup path. Await existing registered task joins, then exact operation drain, then the existing actual budget scan. Recheck drain immediately before scanning. It cannot become nonzero again unless ownership contract fails, which latches a fault. Retire after successful lifecycle release; timeout/fault leaves failure state and retained work, with no successful budget receipt. Repeated cancellation coalesces through the existing coordinator barrier.

**Late cleanup/recovery.** Actual future completions remove retained records even after the caller timed out. This may make an unfaulted sealed turn eligible for the existing authorized recovery/retry path. A coverage fault stays disqualifying even at zero known records because some work was not proven covered. Native reopen does not clear the fault or revive old turn bindings. No new cancellation or reopen authority is introduced.

**Detached Qwen.** Its no-op reservation registration is unrelated to obtaining the real operation binding. For a request originating in the active session, resolve/pass that session's binding into the shared runner and keep passive lifetime tracking; coordinator can drain it without cancelling it directly. If actual production invocation can originate outside any owner-admitted session, do not auto-admit from its template UUID or declare it covered by the per-turn API. Either its existing caller lifecycle must explicitly own a binding, or this is a separately identified producer-attachment gap that prevents broader coverage claims. Root must verify that callsite provenance before wiring a mandatory resolver; the passive registry API does not authorize a new independent turn/cancellation owner.

## Acceptance implications

The first connected implementation needs tests for body-return while caller remains live; queued PTT provider not yet entered when turn seals; retained future created during late cleanup; actual inner future outliving cancelled wrapper; registration failure/capacity latch; requester-to-barrier self-join rejection; zero followed by illegal late registration never yielding success; old binding after retirement; native reopen/reclose invalidating old global handles without denying legitimate new permits; and bounded repeated normal-turn retirement. Use the already identified local SQLCipher/coordinator/PTT fixtures. Source/test implementation, final thresholds, global adapter enablement and any unsupported detached caller provenance remain root decisions.
