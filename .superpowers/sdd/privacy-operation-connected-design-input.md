# Connected operation-lifetime implementation input

2026-09-21. Read-only source inspection; no tests, provider calls, installation,
Git writes or production/test edits. This report is the sole added file. Paths
below are relative to this worktree; `core/` means `apps/core/src/tuntun_core/`.
Read all three assigned inputs. The API refinement supersedes the original
permanent global seal. Root supplied the final scope decisions recorded below.

## Recommended first deliverable

Implement a **lexical provider-operation registry consumed by the actual turn
coordinator before its real budget scan**, injected into every actual production
AttemptRunner factory. It closes the specific gap in which cancellation sees no
registered task/reservation while an already-running runner can still commit its
first reservation. It is not complete PTT/search/global operation coverage.

Omit retained-future APIs and global closed-drain APIs from this increment. There
is no current consumer for those APIs in this narrow increment. Existing joined
runner cleanup and SQLCipher UoW cancellation joins make the lexical region a
useful actual boundary. Add retention only together with its real deadline/PTT
consumer in the next connected deliverable. Do not implement an unused general
task framework, new cancellation owner, receipt adapter or registry reset.

Root's composition decision is essential: build the tracker for **every
ProductionContainer**, including `privacy_post_response_enabled=False`, which is
the default/first-home path. The constructor accepts the actual
`PrivacyAuthorityStore | None`; `permit=None` is valid exactly when authority is
None. Native-enabled instances require exact authority identity/current permit.
This tracks lifecycle in ordinary production without inventing native authority.
Standalone legacy CoreContainer/runner fixtures may explicitly omit tracking;
ProductionContainer core/coordinator/search/live composition may not.

## Current source findings that change earlier input

1. Native admission is already repaired. `services/sessions/manager.py:152–209`
   captures a permit before locks; `406–469` retains the deferred permit, drops
   stale deferred work, rechecks after start and arranges rejected-start cleanup
   outside the lock. `turn_coordinator.py:266–290` validates inside its lock before
   ACTIVE publication. Preserve this behavior; add household/operation binding,
   not a second admission policy or another stale-wake decision.
2. `turn_coordinator.py:511–636` already joins registered tasks before the real
   reconciliation task. Insert the passive operation drain between those phases.
   `finish` already uses the same cancellation/safety barrier (`374–403`).
3. `manager.py:211–305` creates owned finish/cancel tasks before the coordinator
   sees the requester. Checking only the barrier or manager child misses a cycle
   requester -> manager child -> barrier -> requester's open operation. Check the
   original requester before creating **or awaiting an existing** manager task.
4. Runner source closure/accounting is now joined. Preserve the accepted stream
   repair, owner-side error propagation and optional-aclose protocol. Never
   substitute a new forwarding async generator unless it also explicitly owns
   and joins the real inner generator on every exit.
5. `adapters/sqlcipher/async_unit_of_work.py:_terminal_call` repeatedly shields
   the actual executor-call task; exit/commit paths use it. Waiting for the runner
   body to finish therefore covers this actual UoW work. A recording budget alone
   cannot demonstrate that property or discover an unknown committed row.

## Minimal API and invariants

New file: `core/services/privacy/operation_lifetime.py`. Proposed private APIs:

```python
class PrivacyOperationTracker:
    def __init__(self, authority: PrivacyAuthorityStore | None, *,
                 max_turns: int = 1, max_operations: int = 16,
                 max_waiters: int = 4) -> None: ...
    def admit_turn(self, *, household_id: UUID, turn_id: UUID,
                   permit: RoutePrivacyPermit | None) -> TurnBinding: ...
    def require_active_turn(self, *, household_id: UUID,
                            turn_id: UUID) -> TurnBinding: ...
    def enter(self, turn: TurnBinding) -> OperationLease: ...
    def require_not_joining(self, turn: TurnBinding,
                            requester: asyncio.Task[Any]) -> None: ...
    def seal_turn(self, turn: TurnBinding) -> TurnDrain: ...
    def retire_turn(self, turn: TurnBinding) -> None: ...
    def coverage_failed(self, *, code: CoverageFaultCode) -> None: ...

class OperationLease:
    def suspend_body(self) -> None: ...
    def resume_body(self) -> None: ...
    def finish_body(self) -> None: ...

class TurnDrain:
    def require_not_joining(self, requester: asyncio.Task[Any]) -> None: ...
    async def wait(self, *, deadline: float) -> None: ...
    def require_drained(self) -> None: ...
```

Opaque bindings/leases/drains have private construction. All mutation is
synchronous on the runtime's one event loop/thread. Unknown UUID lookup cannot
auto-admit a turn. Bounds count live bindings/operations/private waiters. Retire
only sealed, empty, successfully released turns; invalidate retained old binding
objects and remove map entries, rather than accumulate historical UUID tombstones.
Root's 1/16/4 limits are explicit initial composition limits, not a proof derived
from eight reservation attempts: pre-reservation operation concurrency can exceed
reservation inventory. Stress tests must demonstrate expected production overlap;
exhaustion before entry denies before work, without evicting live work.

`admit_turn` and `enter` insert then synchronously recheck the current native permit
(when configured), rolling back failed admission. Native closure never installs a
permanent registry-global seal. Old bindings keep their original permit; new turns
may use genuinely current permits after a legitimate native reopen. No reopening
owner is added here. A sticky, content-free bounded coverage fault disqualifies
subsequent drains even if known entries reach zero. Physical terminal entries may
still be removed so failure does not require retaining arbitrary data forever.

Wait on private notification futures using loop-monotonic deadlines. Recheck
identity, sealed state, fault and zero before accepting completion. Cancel/timeout
only the private waiter; never cancel operations or remove them to satisfy a
deadline. Coalescing remains the coordinator's existing responsibility. There is
no `retain`, `observe_closed`, worker lease or budget method in this first API.

### Stream execution is not one caller-task lifetime

At each payload yield a caller may be a short-lived `wait_for(anext(stream))` task;
the next resume/aclose may run in another task. Recording the first task until
whole-generator completion falsely diagnoses legitimate task exit and misses
self-join after task migration. `suspend_body` clears the current execution-task
binding and its defensive done callback **without closing the operation**.
`resume_body` binds the actual current task, including GeneratorExit/athrow paths.
Use a `try/finally` around each yield so resume occurs on every continuation.
Resumption for cleanup must work after seal/native closure: it is continuation of
admitted ownership, not a new operation admission. Duplicate concurrent execution
is rejected, preserving async-generator exclusivity. `finish_body` is idempotent.

Direct self-join checks cover current executing operation tasks; they cannot infer
arbitrary dependencies on a suspended stream. A consumer must explicitly close its
started stream before awaiting finalization. Otherwise drain times out/fails
closed, never excludes that lease. Never-started generators enter nothing. A
terminal marker already follows close/accounting; conservative first implementation
may keep the lease through final-yield resume/close, with no duplicate accounting.

## Implementation decomposition and exact connected files

### A. Registry plus coordinator/session ownership

Own new `operation_lifetime.py`, `services/sessions/turn_coordinator.py` and
`services/sessions/manager.py` together to establish the API.

- Add constructor `operations: PrivacyOperationTracker | None` to coordinator;
  validate its authority pairing against the coordinator's actual native authority.
- Extend `start(turn_id, *, household_id: UUID | None = None,
  privacy_permit: RoutePrivacyPermit | None = None)`. Tracking-enabled start requires
  household ID and admits/stores its binding inside the existing lock immediately
  before ACTIVE. Manager passes the fresh or deferred admission's actual household
  into `_start_with_privacy`; existing native permit paths remain intact.
- Add `require_operation_join_allowed(turn_id: UUID) -> None` on coordinator,
  inspecting `asyncio.current_task()` against its current binding. Call at entry to
  both manager `finish`/`cancel`, before locks, spawning, fallback or shield-await;
  repeat in direct coordinator entrypoints and the barrier itself. Include recovery
  entry where it can await the same selected operation set. Reject before changing
  state where possible. Never omit requester entries from the drain.
- Seal synchronously when publishing CANCELLING in finish/cancel; reuse the same
  sealed drain for recovery. After existing registered-task join succeeds, await
  the exact operation drain with a bounded deadline, require it drained immediately
  before creating the actual reconcile task, then keep existing budget/safety
  success conditions. Operation timeout/fault means no reconciliation success and
  retained SAFETY_BLOCKED lifecycle state. Do not hold coordinator/manager locks
  across drain awaits. Retire the binding in successful `_release_turn` only.
- Keep `complete_reservation` semantics unchanged. It currently rejects CANCELLING
  completions; that can surface an attempt error even after durable settlement.
  A terminal runner body still permits the real scan to reconcile inventory. Do
  not accidentally translate that error into a coverage fault or hide it.

### B. Actual runner lifetime and unresolved-source failure

Own `services/providers/attempts.py`; preserve `_stream_cleanup.py` and
`output_pipeline.py` behavior unless a demonstrably necessary private integration
change is identified.

- Constructor adds `operations: PrivacyOperationTracker | None = None`. Resolve
  exact household/turn binding from the real template and enter after pure argument
  validation, before `_admit_provider`, pre-authorizer or reserve awaits in run and
  stream. One operation spans all retries and all terminal effects. `finally`
  closes the lexical body, not the entire conversation task.
- Preserve public run/stream signatures and all typed errors, retry rules,
  validation and accounting. Stream uses the suspend/resume boundary above and
  retains actual source identities through the already accepted owner sequence.
- Add a small private per-attempt source-ownership state: unproven immediately
  after `invoke` returns; proven only after `close_streams(iterator, source)`
  succeeds. Outer exceptional escape while acquired closure is unproven latches
  coverage fault before lexical removal. This includes task-factory rejection
  before cleanup scheduling, not just exceptions inside `_finish_stream_attempt`.
  A close failure must not let a zero registry plus budget sweep manufacture a
  claim that the provider stopped. Keep the original close failure visible and
  its reservation unresolved. A rejected invocation with no acquired source has
  no such source-lifetime fault. Budget failure after proven close is an accounting
  failure for the real scan, not by itself evidence of hidden provider execution.
- Missing aclose remains legal under the existing port; the increment cannot prove
  arbitrary hidden background work behind such an iterator. No broader guarantee
  is inferred from an absent hook. The joined helper's child does not require a
  registry retain method while the owning runner always joins it before exit.

### C. Single production composition owner and decisive integration

Own `bootstrap/container.py`, `bootstrap/installed_live_cloud_production.py` and
`adapters/openai/poc_voice.py` wiring plus connected fixtures.

- Construct one tracker in ProductionContainer beside native-authority selection
  (`container.py:2293`), even when that selection is None. Pass it into CoreContainer
  through an explicit constructor dependency, its `_build_production_qwen_fallback_runtime`
  (`1053`, runner `1134`), coordinator (`2492`) and controlled-search reasoner runner
  (`2876`). Add explicit slots/fields where current slotted classes require them.
- Expose the same object through the actual runtime access used by
  `installed_live_cloud_production.py:793` to create `OpenAILiveVoiceTurnFactory`;
  inject it into that factory and its per-turn runner (`poc_voice.py:341`). Assert
  identities in production composition tests, not only that a constructor accepts
  an optional argument. No privacy-worker composition change is necessary for
  this per-turn consumer; global worker integration remains absent.
- Preserve `_DetachedProviderTurnAttempts`: passive operation visibility does not
  depend on that object's no-op reservation callbacks. Unknown/inactive turn calls
  now fail before reserve in production; do not auto-create bindings. Source search
  finds construction of the Qwen router, but no demonstrated active-session caller
  provenance that justifies independently admitting detached calls. Exercise the
  real router under a legitimately manager-admitted turn; document unresolved
  external invocation provenance instead of adding a cancellation owner.

A+B+C together are the first deliverable. A alone is not an accepted repair.

## Deterministic acceptance tests for that deliverable

1. Extend `tests/integration/budget/test_turn_cancellation_drain.py` using actual
   AttemptRunner + SessionManager/TurnCoordinator + actual BudgetGuard and local
   AsyncUnitOfWorkFactory fixture. The attempt is deliberately **not** registered
   via `track_task`. Gate its first reserve's real UoW commit/exit after work enters,
   request cancellation, prove no scan before gate release, then permit commit and
   runner/UoW termination. The existing reservation inventory must not be the
   witness. Query `_durable_state`: reconcile discovers the real committed row,
   exact binding is preserved, and charge/call rows are not duplicated. Include
   cancellation delivered during reserve so reservation return may be lost; do
   not replace that UoW with a RecordingBudget. Use entered/release Events and
   bounded watchdogs; only synthetic physical/provider boundary IO.
2. Gate `_pre_reservation_authorizer` and retry delay separately: cancellation
   drain remains pending until actual runner unwind; retry/new attempt cannot
   escape the one lease. Show finish_body happens while the caller task remains
   alive, followed by successful session finalization.
3. Actual runner+OutputPipeline stream regression: consume with one
   `wait_for(anext(...))` task and close from another; no false owner-exit fault.
   Hold payload suspension open and assert drain cannot complete; explicit outer
   close joins the real source/accounting and permits drain. Repeated cancellation
   through source-close and settlement gates stays pending. Never-started stream
   acquires nothing; final-marker resume/close does not double-account.
4. Provider close failure and cleanup create_task rejection after acquisition:
   error remains visible, coverage fault sticks, no successful coordinator budget
   barrier even at zero known entries. Contrast a settled-but-completion-callback
   failure: real scan can handle terminal durable state after actual work stops.
5. From inside run invocation call actual manager.cancel/finish, including the
   existing-manager-operation branch; assert immediate self-join rejection before
   waiting/spawning and no permanently stuck barrier. Also exercise direct
   coordinator calls. Then unwind operation and finalize normally.
6. Native authority tests: foreign authority/same numeric generation rejects;
   old binding after seal/retirement rejects; native reopen permits a genuinely new
   lifecycle-owned turn while old permits remain stale. Reuse existing
   `test_native_session_admission.py` and `test_native_session_admission_queue.py`
   behavior. Authority-None production still drains real operations.
7. Factory wiring tests in `test_installed_live_cloud_production.py`,
   `test_openai_poc_voice.py`, `test_production_container_wiring.py`: all actual
   runner factories/coordinator share one object in both native-enabled and
   disabled production. Search reasoning and primary/fallback routing cannot
   reserve with unknown bindings. Repeated normal turns retire map state; operation
   and waiter exhaustion fail closed without evicting live entries.

## Subsequent connected deliverables, explicitly not covered by A+B+C

**PTT parent/quarantine:** `services/poc/session_supervisor.py:645` creates the real
provider task; `_collect_playback:953` and `_collect_playback_owned` own pipeline
stream close. `live_voice_turn.py:182` and supervisor `:316` own separate
DeadlineGuards. Add passive retained-future APIs only when hooking their actual
`deadlines.py:_retain`/`retain_passive` boundaries, including fallback identity
retention. Retain real inner futures, not cancelled wrappers; preserve existing
owner cleanup on hook failure and latch coverage before wrappers can return.

An unresolved detail in the earlier proposed parent design is significant:
`_collect_playback` can return before `_cleanup:1665` creates provider transport
close work, and `_teardown:1943` creates quarantine observation/cleanup work later.
A lease already closed at zero cannot be revived to attach those futures. A
provider-only parent therefore does not by itself cover all supervisor-created
provider cleanup. The next design must identify the concrete non-finalizer owner
region that stays live through that cleanup, or prove particular later operations
cannot mutate provider/budget state. Do not silently add a fake unfinished Future
or retain the whole outer finalizer task to bridge the interval. This is a real
attachment decision, not solved by adding a generic retain API now.

Propagate explicit binding through `ReachyLiveVoiceTurn`, both production and
simulated CorePttSessionSupervisor construction (`production_ptt.py:420`,
`poc_voice.py:480`), and delegate cancel requests to the existing supervisor signal
path. A proposed scoped coordinator request registration may call
`request_cancel(turn_id=...)`, which only latches outcome/wakes cleanup, never
runs concurrent cleanup. Bind around supervisor execution and remove before
`_OpenAITurnFinalizer.finalize`, which itself awaits sessions.finish/cancel
(`poc_voice.py:129–147`). No outer-task registration or prompt-cancellation claim
from passive tracking. Test real finalizer/supervisor/coordinator with queued
provider startup, provider-return-before-close, late retained cleanup and quarantine
future outliving a wrapper. Fail/timeout cannot yield successful drain receipts.

**Search parent:** `workflow.py:788–875` reserves in decide through WebModePolicy
before answer; `877–924` runs answer and `926` performs turn close. First-pass task
tracking begins only inside adapter.search (`active_tasks.py:106`), too late for
the reserve/handoff gap. Add actual per-turn workflow ownership across decide ->
returned exact plan -> answer/close, including cancellation before a plan exists.
Reject replay/concurrent plan use, finish normal successful answer ownership even
though conversation does not always call close_turn, and await actual cleanup
before removal. This requires an explicit handoff owner; do not apply coroutine
done callbacks unchanged across two separate method tasks. Test genuine
WebModePolicy/SearchBudgetService/UoW with blocked decide, abandoned plan, normal
answer and cancelled-before-plan. Preserve existing subject-revocation canceller.

**Router/global:** Runner tracking covers primary/fallback attempts, not route
claim/gate awaits outside them (`providers/router.py:46–137`). Search parent and
PTT deadline work likewise remain uncovered. Actual all-open budget sweep,
shared household/UoW scope, exact native closed observation, audit and durable
privacy-worker consumer must be connected after producer coverage. A zero
per-turn registry is not a global privacy receipt. Native recovery/reopen still
requires its established authorized owner; no new authority or deployment claim
is supplied by this decomposition.
