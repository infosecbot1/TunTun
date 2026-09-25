# Operation lifetime: implementation inputs

Design input only, 2026-09-21. Read the owner trace and reconciliation contract first; this document supplies attachment and API decisions, not another inventory. Coordinator registered-task drain-before-budget repair is taken as implemented with root337tests reported by root, acceptance pending; no tests were run here. `core/` denotes `apps/core/src/tuntun_core/`.

## Recommended shape

One passive, event-loop-confined operation registry per composed runtime, bound to the exact native `PrivacyAuthorityStore` and the actual budget/UoW ownership scope. It does not cancel tasks, close clients, reopen authority, settle budgets, lease worker jobs, or manufacture completion receipts. Existing owners initiate cancellation. Registry waiting observes actual owned lifetimes and retained cleanup; timing out leaves the fence and entries intact.

Suggested new file: `core/services/privacy/operation_lifetime.py`. Concrete signatures (new proposed APIs, not existing symbols):

```python
@dataclass(frozen=True, slots=True)
class OperationScope:
    household_id: UUID
    turn_id: UUID

class PrivacyOperationTracker:
    def __init__(self, authority: PrivacyAuthorityStore) -> None: ...
    def enter(self, *, scope: OperationScope,
              permit: RoutePrivacyPermit,
              owner: asyncio.Task[Any]) -> OperationLease: ...
    def fence_turn(self, *, turn_id: UUID) -> OperationDrain: ...
    def fence_closed(self, *, observed: PrivacyAuthorityObservation) -> OperationDrain: ...
    def require_admission(self, permit: RoutePrivacyPermit) -> None: ...

class OperationLease:
    def retain(self, task: asyncio.Future[Any]) -> None: ...
    def finish_body(self) -> None: ...

class OperationDrain:
    async def wait(self, *, deadline: float) -> None: ...
    def require_current(self) -> None: ...
```

`OperationLease` and `OperationDrain` constructors remain private; neither is a serializable proof. A lease owns the entire body and all retained children. `finish_body` only marks the lexical body finished; entry removal requires body finished AND every retained future terminal. Restrict callers to audited lifecycle owners; a public `acknowledge`/boolean/UUID completion API is excluded. Retain real task handles before they can escape; done callbacks remove only truly terminal tasks, consume/report errors through existing owners, and wake waiters. Holding an owner task reference alone is not sufficient where its cleanup is quarantined elsewhere. A failed terminal DB action may still establish quiescence once stopped; the subsequent actual budget scan must independently succeed.

`enter` and child retention are synchronous. On the runtime's bound loop: validate exact permit/authority identity, register entry, revalidate the native snapshot, remove/reject on failure, then return; there is no await in that sequence. A native close on another thread can race this sequence, but any operation that passes the final read is registered before closure is processed on the loop. Reject calls from another loop/thread; callers marshal work onto the owning loop. Do not claim native close and Python task creation form one atomic instruction. Existing gateway native admission remains the final invocation fence.

`fence_closed` loads the actual authority and compares epoch, generation, raw word and closed state with the supplied observation. It seals admission and drains **all existing entries in this runtime**, including entries admitted under the earlier open generation; filtering only entries whose admission generation equals the new closed generation is incorrect. `require_current` reloads the native word on entry, after waiting, and before accepting reconciliation. Reopen makes old handles unusable, even at zero count. If a new closure supersedes an older one, a new drain may include retained old work, but the old observation cannot authorize success. Native exhaustion handling follows the existing recovery contract; do not silently bypass `observe_closed_for_verified_owner` rejection.

`fence_turn` permanently seals that unique turn ID and captures its real entries. It is a per-turn lifecycle barrier, not evidence of closed native authority or household-wide coverage. Every producer must reject entries for that fenced turn. Waiters must never await a drain containing themselves or their enclosing parent lease. Reject such a call, rather than special-casing the caller out of the count. Cancellation of a waiter cannot cancel or erase operations. Use loop monotonic deadlines and event/future completion, not sleeps or counter polling.

Keep the initial implementation conservative: the tracker stays sealed after global closure. Wiring it into a verified native reopen owner is a separate necessary design decision before supporting in-process reopen; there must be no public registry-only reset. No change to native authority or generation allocation is proposed.

## Exact production attachment points

### AttemptRunner and detached Qwen

`core/services/providers/attempts.py`: inject `operations: PrivacyOperationTracker` in the constructor for privacy-enabled composition. `run` enters after pure argument validation but before `_admit_provider`, pre-reservation authorization, or any other await. Hold one lease across all retries, `_prepare_attempt`, invocation, terminal accounting and breaker cleanup; release in outer finally. `stream` enters when its async-generator body starts, before its first await; hold through iterator close and terminal cleanup, not merely through the last chunk. A never-started generator cannot reserve. A started but abandoned generator must remain tracked until its real owner closes it; garbage collection is not a barrier.

Keep `_shield_terminal`'s existing repeated-cancellation join behavior. If it ever permits early return, retain its task in the operation before returning. Cancellation while `budget.reserve` is in the async UoW must leave the operation counted until that await/UoW termination. This fixes the quiescence race; it does not pretend the existing preparation exception boundary has learned the identity of an unknown committed reservation. The post-drain real scan discovers that row.

Inject the SAME tracker through these actual factories:

- `core/adapters/openai/poc_voice.py`, `OpenAILiveVoiceTurnFactory.open`, `AttemptRunner(...)` at approximately line 341; factory dependency supplied by `core/bootstrap/installed_live_cloud_production.py`'s `OpenAILiveVoiceTurnFactory` construction.
- `core/bootstrap/container.py`, `_build_production_qwen_fallback_runtime`, runner at approximately line 1134. Preserve `_DetachedProviderTurnAttempts`; its no-op reservation tracking no longer prevents operation visibility. A shared runner covers primary and fallback calls; do not create a Qwen-only registry or count only fallback attempts. Enter before `_ProductionQwenPreReservationAuthorizer` awaits.
- `container.py`, controlled-search `AttemptBackedSearchOrchestratorFactory`, runner at approximately line 2875.

Capture admission from the exact shared native authority, with household/turn from the template. A registry callback may passively wait for a detached router invocation's natural completion. There is no demonstrated independent Qwen cancellation owner in these callsites; do not invent one. A stuck detached invocation keeps the drain pending. Adding prompt cancellation beyond its actual caller is a distinct owner design decision.

### PTT provider lifetime, without the outer finalizer cycle

The relevant concrete boundary is `core/services/poc/session_supervisor.py` immediately before `_provider_task = asyncio.create_task(_capture(self._collect_playback(captured)))` (approximately line 645), not the outer `production_ptt.py` task. Enter a provider-parent lease synchronously before scheduling; retain `_provider_task` immediately. If scheduling fails, close the coroutine and finish the body. The provider parent protects gaps between STT/LLM/TTS attempt leases and prevents a pre-admitted pipeline from starting another stage after a turn fence.

Propagate a small provider-operation binding from `OpenAILiveVoiceTurnFactory` through the `ReachyLiveVoiceTurn` DTO to `core/adapters/reachy/production_ptt.py`'s `CorePttSessionSupervisor(...)`. The binding carries exact household/turn, tracker and native permit; it is not a `transport_closed` flag. Fail construction of the privacy-enabled live factory if absent. Keep standalone synthetic/nonprivacy fixtures explicitly separate.

Owner cancellation remains the supervisor's `_cleanup`: cancel provider, request exact transport close, observe provider termination; `_teardown` continues to own quarantine observation. Do not register the outer PTT task with the coordinator: `_OpenAITurnFinalizer.finalize` calls session finish/cancel and would self-join. A concrete proposed bridge is `CorePttSessionSupervisor.request_cancel(*, turn_id: UUID) -> None`: validate exact active turn, invoke `_latch_requested_outcome(PttSessionOutcome.CANCELLED)` and `_set_signal(_Signal.CLEANUP)`. This wakes the existing run/cleanup path and never invokes `_cleanup` concurrently. Add scoped coordinator registration `bind_cancel_request(turn_id, request: Callable[[], None]) -> ContextManager[None]`, entered in `production_ptt.py` around supervisor run; cancellation calls the registered request after publishing CANCELLING, outside its lock. The binding must reject late registration once cancellation starts. Exit it before outer finalization. This is delegation to the existing supervisor owner, not a new canceller; joins still come from the provider/quarantine leases, not the callback's return.

Critical detail: provider task termination alone is insufficient. `LiveCloudVoiceTurnPipeline.observe_quarantine` in `core/services/poc/live_voice_turn.py` delegates to `DeadlineRunner` in `core/services/poc/deadlines.py`; deadline wrappers can return with live retained futures. Add an optional operation-retention hook at the deadline runner's actual quarantine insertion boundary (including fallback/passive retention), enabled only for this provider binding. Retain actual futures under the provider parent before a wrapper can return. The parent can finish its body after provider termination; its registry entry persists until all retained futures are terminal. The existing `_teardown` result still owns full session cleanup reporting. Neither its boolean nor the boolean from one quarantine snapshot removes a lease.

Provider-close tasks that can still mutate provider/call-state must likewise be retained before scheduling escape. Broader bridge/physical cleanup remains separately reported; accounting quiescence is not a physical-stop assertion. Deadlines do not discard retained operations. The late-provider cleanup path can eventually release references only after terminal handles; a timed-out parent is never simply erased.

### Search pre-reserve and reservation-to-answer handoff

`core/services/search/workflow.py`, `ControlledSearchWorkflow.decide` -> `WebModePolicy.decide` -> `SearchBudgetService.reserve_one_call` precedes `ActiveTaskTrackedSearchAdapter.search` registration. `decide` returns a reserved `ControlledSearchPlannedBranch`; `answer` executes later. Two independent method-scoped counters leave a genuine gap.

Use an owned per-turn entry in `ControlledSearchWorkflow` created before `decide`'s first authority/preflight await and retained across the returned plan. The existing conversation task remains the cancellation owner. Inject the shared tracker in `container.py`'s `ControlledSearchWorkflow(...)` construction. Record the exact plan identity/turn with the lease so an unrelated/replayed plan cannot consume it. `answer` requires that existing entry and retains it through adapter authorization, first-pass execution, receipt persistence and reasoning attempt cleanup. On successful answer completion, finish the body after its terminal work; citation presentation lifecycle can continue independently because it cannot create further provider reservations without new admission. On error/cancellation, finish only after owned route/accounting cleanup ends. A no-web/offline decision with no reservation work remaining can finish immediately.

For a plan never answered, the lease stays owned until `close_turn` completes and no in-flight decide/answer task remains. Existing callers are `workflows/conversation.py` and `workflows/langgraph_adapter.py`; their cancellation/error paths already invoke owned `close_turn`. Audit normal success separately: `conversation.py` does NOT unconditionally call `close_turn` after a presented answer, so release solely there would leak every successful search. If cancellation occurs during decide before a plan exists, preserve cleanup ownership by turn; do not key only by a returned route ID. Require one live decision per turn and fail duplicate entry.

`SearchFirstPassTaskCanceller` in `services/search/active_tasks.py` may add a read-only `async wait_subject(subject_id, purpose, *, deadline) -> None`/`wait_all` over retained real tasks, keeping `cancel_subject` as the existing cancellation request API. Do not discard a running task because an outer adapter await is cancelled. This is secondary first-pass ownership, not the complete pre-reserve barrier. Avoid issuing duplicate cancellation through a new registry. The coordinator owns the conversational task; first-pass consent revocation retains its existing subject-scoped cancellation behavior.

### Fresh and deferred session admission

Inject the same tracker/native admission into `SessionManager` at `container.py:2549`. Capture a native permit at fresh `open` and when a wake is queued; retain the wake's epoch/generation/raw word in a private deferred binding. Do not recapture a newer permit for an old deferred wake after reopen.

Manager-only check-before-`await coordinator.start` is insufficient. Extend `TurnCoordinator.start(turn_id, *, privacy_permit: RoutePrivacyPermit | None = None)` for configured privacy admission; check synchronously **inside its lock, immediately before assigning ACTIVE** using the same tracker. Production privacy configuration requires the permit. Both manager fresh and `_admit_deferred_if_safe_locked` paths pass their exact binding. Existing direct production start callers, if any, must use this same requirement rather than bypass it. Recheck after awaited start before publishing `SessionAdmission`; if the native word changed during admission, arrange owned cancellation after leaving the manager lock, and deny the admission. Provider entry checks independently prevent post-close reserve/send.

Deferred closed/stale admission should remain non-admitted without breaking cancellation/finalization. Recommended handling is drop the stale queued wake and require a fresh wake after verified reopen; this is an externally observable queue policy decision for root, not an assumed authorization. Never await cancel, context leases, or registry drains while holding the session lock.

## First coherent connected increment

Recommend **per-turn provider operation drain wired into the repaired coordinator**, with the AttemptRunner injections, native fresh/deferred admission fence, and PTT provider/quarantine binding above. Construct the registry with the native authority before provider factories; inject the coordinator before enabling privacy worker composition (currently the worker is built first). At cancellation publication, coordinator calls `fence_turn(turn_id)` synchronously, starts existing safety/cancellation, awaits registered task joins, then awaits that exact operation drain, then invokes its existing real `BudgetGuard.reconcile_turn`. It must not wait on a lease covering the finalizer/session cancellation itself.

This closes a concrete production gap: an unregistered PTT or detached attempt can commit after the registered-task join; now the authoritative scan waits for its actual terminal work. If PTT's existing cleanup is not triggered by the production cancellation request, the drain must time out/pending, never proceed. Include a real owner-request bridge to the supervisor's existing cleanup trigger for that scenario; do not advertise prompt PTT completion with passive tracking alone.

This increment must include a real SQLCipher assertion that reconciliation sees a reserve committed during cancellation and a real installed-factory offline composition assertion that the tracker reaches live PTT. A tracker plus unit tests without coordinator consumption is not the increment. Search's parent lease can land in the next connected increment, with global reconciliation still explicitly unavailable meanwhile; the first increment must not claim all per-turn producers are covered. If root requires complete per-turn coverage rather than this identified provider gap, include the search attachment in the same increment.

Global completion follows only after every named producer is attached, ownership scope is established, native closure is exact, global drain is consumed by the real all-open sweep, and durable worker integration succeeds. Existing worker transport/budget concurrency means the budget adapter itself must wait on the shared real drain unless worker staging is deliberately changed. No UUID receipt or successful missing-turn `cancel` substitutes for it.

## Minimal file ownership split for implementation

1. Registry/native fence owner: new `services/privacy/operation_lifetime.py`; `services/sessions/manager.py`; `services/sessions/turn_coordinator.py`. Keep the prior drain-before-budget change intact. This owner defines the opaque API first.
2. Provider/PTT lifetime owner: `services/providers/attempts.py`; `adapters/openai/poc_voice.py`; `adapters/reachy/production_ptt.py` (also defines `ReachyLiveVoiceTurn` at line 61); `services/poc/session_supervisor.py`; `services/poc/live_voice_turn.py`; `services/poc/deadlines.py`. Only add quarantine retention plumbing where required; preserve deadline cancellation ownership.
3. Search lifetime owner: `services/search/workflow.py`; `services/search/active_tasks.py` only if real wait support is needed; caller cleanup changes in `workflows/conversation.py`/`langgraph_adapter.py` only where the new retained entry reveals a missing terminal path. `mode_policy.py`/`consent_budget.py` need no isolated per-reserve counter.
4. One composition/integration owner: `bootstrap/container.py`; `bootstrap/installed_live_cloud_production.py`; real budget drain consumer and production wiring fixtures. Do not have multiple contributors independently edit container factory wiring. No job-lease ownership changes.

## Existing fixture paths and deterministic regression inputs

These are source-confirmed existing paths, not test executions or claims that today's fixture doubles already prove the new behavior.

- `tests/integration/budget/test_turn_cancellation_drain.py`: already has genuine `BudgetGuard`, `_durable_state`, `_ObservedBudget`, `route_uow_factory` and event gates. Extend with unregistered-but-operation-owned attempt, commit-after-close gate, terminal cleanup gate, exact scan order and no double charge. Provider commit cancellation needs the actual async UoW, not a recording budget.
- `tests/fixtures/provider_routes.py` (`route_database`, `route_uow_factory`, `route_clock`) and `tests/fixtures/budget.py` (`catalog`, `provider_reviews`, `budget_evidence`): reusable local SQLCipher/budget dependencies; use their temporary database, not installed state.
- `tests/integration/providers/test_attempt_runner.py`: existing `_BlockingSettlementBudget`, `_BlockingReleaseBudget` and stream cancellation tests for run/stream lifetime gates. Add real guard composition for durable evidence; recording doubles alone prove only scheduling. Cover retry gap, pre-authorizer gate, reserve commit cancellation, repeated cancellation during `_shield_terminal`, abandoned started stream until explicit close.
- `tests/unit/poc/test_session_supervisor.py`, `tests/unit/poc/test_session_deadlines.py`: provider completes/transport close returns while actual quarantine future remains blocked; drain must stay pending. Timeout retains ownership; releasing the future permits drain. Exercise failure/passive/fallback retention and no outer finalizer self-join.
- `tests/unit/poc/test_openai_poc_voice.py`, `tests/unit/poc/test_installed_live_cloud_production.py`, `tests/unit/poc/test_installed_live_cloud_admission.py`: offline installed factory passes exact registry to runner and supervisor binding; no credential/client IO is required to inspect injection. Compose real finalizer plus session/coordinator with gated synthetic physical port to prove no cycle.
- `tests/integration/search/test_controlled_search_workflow_composition.py` has `_workflow_fixture`, `_ModePolicy`, `_AdapterAuthorizer`, `_RouteLifecycle`; replace only accounting/route dependencies as needed with real local SQLCipher and `WebModePolicy`, then gate before reserve, after plan return, during answer and cleanup. `tests/integration/search/test_search_workflow_branching.py` and `test_two_pass_search.py` exercise the real caller/orchestration branches; include normal presented success (no unconditional close), cancelled decide before plan exists and plan never answered. `tests/integration/search/test_search_active_tasks.py` plus `tests/unit/search/test_mode_policy.py` cover subordinate owner behavior, not global proof.
- `tests/integration/test_session_exclusivity.py`, `tests/integration/test_turn_cancellation.py`, `tests/integration/test_live_voice_sql_sessions.py`: fresh/deferred closed admission, coordinator-lock gate, old generation wake after reopen, and session finalization without lock/join cycle. `tests/integration/providers/test_native_privacy_routes.py` and `tests/unit/providers/test_native_privacy_gateway.py` supply real native authority patterns; reject foreign authority with matching numeric generation, epoch mismatch and reopen/reclose.
- `tests/integration/identity/test_production_container_wiring.py` already inspects the real Qwen runtime runner wiring. Assert same tracker object for detached Qwen, controlled-search reasoner and live factory; exercise router attempts with offline fake invocation and real guard, never real credentials/provider calls.

Each decisive test uses two events (entered + explicit release) and observes absence of reconciliation before release, then durable reservation/settlement state after drain. A timeout test must assert retained ownership and no successful budget receipt. Task cancellation counts or generated IDs are not sufficient assertions.

## Choices requiring explicit root resolution

The passive registry, retaining terminal work and draining before accounting are internal correctness repairs; they add no authority to reopen, spend, cancel unrelated work or declare physical safety. Native session closure enforcement intentionally changes which admissions succeed and requires the queued-wake/reopen policy above to be settled. Permanent seal in the first increment means in-process reopen is unavailable until explicitly integrated; do not silently change an existing supported reopen flow. Enabling global privacy, changing audit semantics, proving database household scope, introducing a detached-Qwen cancellation owner, and expanding production readiness claims remain separate material decisions. This document does not infer authorization for any of them.
