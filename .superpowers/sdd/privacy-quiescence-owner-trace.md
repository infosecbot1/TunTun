# Privacy budget quiescence: concrete owner trace

Read-only design trace, 2026-09-21. Only this report was written. No source/tests changed, tests run, Git writes, network, installed data, hardware or keys accessed. Line references reflect the inspected worktree and may move with root's active changes. `core/` abbreviates `apps/core/src/tuntun_core/`.

## Finding and independent increment boundary

There is no existing callable production barrier that proves all reservation-producing work has stopped. The native admission permit prevents new provider invocation after invalidation; it does not track or await budget reservation creation. `TurnCoordinator.cancel` is a real cancellation owner, but its current budget reconciliation starts concurrently with task joining. Live PTT's provider task is owned separately by its session supervisor. Thus neither a closed native bit, `active_turn_id() is None`, a transport-close return, nor an arbitrary successful `cancel(old_turn)` can authorize an all-open budget completion receipt.

A cohesive **internal, job-scoped integration increment can ship independently**: connect the genuine budget/audit row APIs to the actual worker, fix audit replay, retain real repository lease ownership, and verify them through real SQLCipher/worker fixtures. It must leave unsupported null-turn/global calls explicitly failing/pending and keep production privacy enablement/readiness incomplete. A live per-turn budget effect can only be marked complete after an actual scoped quiescence prerequisite; until that binding exists, reject that scope rather than marking an unfenced scan complete. Audit of immutable accepted activation facts can run independently of transport completion. This increment is valuable internal integration, but is not a production-live per-turn cleanup or global privacy acceptance claim.

## Facts: reservation creation and send ownership

| Existing code | What it owns / proves | Limit relevant to the barrier |
|---|---|---|
| `core/services/providers/attempts.py:175,242,399` — `AttemptRunner.run`, `stream`, `_prepare_attempt` | Runs provider attempts and terminal accounting. `_prepare_attempt` awaits optional pre-reservation authorization, then `budget.reserve`; only after it returns calls `turn_attempts.track_reservation` (`:427`). Preparation failures invoke `_release_or_settle`; `_shield_terminal` (`:691`) retains terminal cleanup. | A reservation can commit before coordinator registration. Cancellation can arrive during reserve; the enclosing preparation `try` begins after reserve. A coordinator's tracked-attempt snapshot is not a complete list of in-flight reservation writes. |
| `core/services/budget/guard.py:94,248` — `BudgetGuard.reserve` | Inserts reservation plus canonical `budget.turn.{reservation_id}` binding and commits in the same UoW. | No native privacy admission or task-drain contract here. The shared guard serves multiple callers. |
| `core/adapters/sqlcipher/async_unit_of_work.py:147,345,390` — `_terminal_call`, `run_sync`, `commit` | Defers cancellation while owned worker operations finish, and performs transactional cleanup. | Calling `task.cancel()` does not imply its DB operation has ceased. A barrier must await operation completion/UoW exit; it cannot assume cancelled means no commit. |
| `core/services/providers/privacy_admission.py:41,70` — `RoutePrivacyPermit.require_current`, `capture_privacy_permit` | Checks exact native authority, epoch, generation and raw word; rejects closed/stale scope. | A permit contains no outstanding-work counter, reservation ownership, join handle or cleanup proof. |
| `core/services/providers/gateway.py:130,280,316` — `_claim`, `_send_claimed`, `open_stream` | Consumes route, begins durable call, marks budget sent, then guards provider invocation with the native permit. Records terminal provider outcomes durably. | Reservation is earlier than this boundary. A gateway-only work registry would miss pre-reservation/route preparation work. `send_preclaimed` serves search and needs its own real owner coverage. |
| `core/services/search/consent_budget.py:32` / `mode_policy.py:192` | `SearchBudgetService.reserve_one_call` calls the same budget guard; mode policy reserves before persisting/dispatching the search route. | This path bypasses `AttemptRunner.track_reservation`. Waiting for conversational provider tasks alone misses it. |
| `core/bootstrap/container.py:685,1134` | Qwen attempt composition uses `_DetachedProviderTurnAttempts`; its track/complete methods intentionally do nothing. | Coordinator attempt inventory is not process-wide inventory. Coverage must include this actual operation owner if composed, rather than treating it as a tracked conversational turn. |
| `core/bootstrap/container.py:2875` | Controlled-search reasoning constructs `AttemptRunner` with the real guard and coordinator. | This covers reasoning attempts, not the earlier first-pass search reservation/dispatch operation. |

The explicit failure sequence is: reservation coroutine begins and waits inside UoW; privacy closes; a turn/global scan observes no reservation; scan returns success; outstanding reserve commits later. The native provider guard may correctly deny its later network invocation, but the budget-success observation was still false. A second race allows already-admitted gateway/call-state updates to overlap a scan that classifies a reservation as unsent. Both reservation creation and send/terminal-accounting lifetimes must be covered.

## Facts: existing cancellation owners

`core/services/sessions/turn_coordinator.py`:

- `start` (`:258`) sets one active turn under its lock; it has no privacy argument. `track_task` (`:271`) and `track_reservation` (`:291`) reject registrations after cancellation starts. `complete_reservation` only removes a tracked pair after its durable settle/release.
- `cancel` (`:367`) publishes CANCELLING and creates/reuses one shielded barrier. A non-active turn returns immediately. That is idempotent cancellation behavior, not durable evidence that an arbitrary historical turn was drained.
- `_run_cancellation_barrier` (`:490`) snapshots registered tasks, starts Reachy safety, requests task cancellation, starts `_join_tracked`, **then immediately starts `budget.reconcile_turn`** (`:539–549`). It later awaits safety, join and reconciliation. Stubborn tasks or reconciliation failure latch safety-blocked state; verified completion releases the turn. The barrier's success does not rescan for reservations committed after its early budget scan.
- `core/workflows/contract_workflow.py:86–115` registers its engine task before work executes, and cancels/joins it if registration fails. This is a useful existing registration pattern, but applies to that workflow, not automatically every provider path.

`core/services/sessions/manager.py`:

- `SessionManager.open` (`:141`) serializes conversational admission and calls coordinator start (`:174`). `cancel` (`:244`) reuses a shielded owned operation. `_cancel_and_finalize` (`:272`) awaits coordinator cancellation and context leases, then may admit a deferred wake (`:289`). `_admit_deferred_if_safe_locked` (`:363`) calls coordinator start (`:383`).
- Therefore a privacy-wide drain must fence both fresh admission and deferred admission. Calling session cancellation without adding that fence can admit new work during the drain. The fence must not wait while holding the session lock across cancellation/context cleanup.

Installed live PTT:

- `core/bootstrap/installed_live_cloud_production.py:750–813` injects the actual container guard, gateway, route authorizer, session admission and coordinator into `OpenAILiveVoiceTurnFactory`.
- `core/adapters/openai/poc_voice.py:309–418` opens a session, creates one client/`OpenAITurnTransport`, constructs the attempt runner/pipeline, and returns a `ReachyLiveVoiceTurn` containing pipeline, cancellation port and finalizer.
- `OpenAITurnTransport.close_active_transport` (`:89`) validates the exact turn and closes that client once under its lock (`:97`). It does not await all code that could reserve or finish accounting.
- `core/adapters/reachy/production_ptt.py:405–428` creates `CorePttSessionSupervisor` with that cancellation port and awaits `run(turn_id)`. Its outer finally runs `_run_turn_cleanup_uninterrupted` (`:442,470`), which owns finalization/bridge cleanup.
- `core/services/poc/session_supervisor.py:337` owns the session run; `_provider_task` is created privately at `:645`, with no coordinator `track_task` call in this module. `_cleanup` (`:1665`) cancels that task, requests exact transport close (`:1704`), observes close and provider joining under deadlines (`:1727–1750`). Teardown (`:1968–2085`) cancels/observes other owned tasks and pipeline/deadline quarantine, and only reports complete when no owned work remains. A live provider is retained for late cleanup when deadlines expire.
- `_OpenAITurnFinalizer.finalize` (`poc_voice.py:129`) closes transport then calls session finish/cancel. This is called from the outer PTT owner. Registering that **outer owner task** as a coordinator task would create a possible join cycle: outer finalizer awaits `sessions.cancel`, whose coordinator barrier awaits the outer task. Do not do that.

Search:

- `core/services/search/active_tasks.py:41–74` tracks first-pass tasks by subject/purpose and `cancel_subject` merely requests cancellation. `ActiveTaskTrackedSearchAdapter.search` (`:98`) registers only after route lookup, then discards on completion. There is no global join operation or coverage of prior mode-policy reservation creation. Extend this actual owner/operation scope; do not call `cancel_subject` and manufacture a global completion receipt.

## Proposal: smallest truthful binding

Introduce one runtime-owned **admission/work tracker** scoped to the exact database/household ownership and native authority epoch. It is an internal lifecycle registry, not a second transport canceller, worker job lease or fabricated claim. Its purpose is to prove that operations which can create/advance budget work have ended. Minimum operations:

```python
enter_operation(scope, turn_id, owner) -> operation_token
leave_operation(operation_token)  # only after actual work/UoW cleanup terminates
close_scope(native_closed_observation) -> drain_handle
await drain_handle.wait_for_operations(deadline)
```

These names are proposed, not existing APIs. Admission validation plus registry insertion must have no await gap on the event loop: either insert under a scope lock then validate native state, removing/rejecting if closed/stale, or use equivalent ordered entry. After native closure any later entry rejects; operations admitted before closure are already counted. If other threads can enter, synchronization must cover those entries too; an asyncio assumption must be explicit and enforced. A close observation alone does not create a completed drain handle.

Count the **whole admitted operation**, not only `reserve()` or the network await: it must encompass preparation, reservation, route issuance/claim, gateway/stream lifetime and terminal cleanup, including retained children. Place registration before the first await that can lead to reserve. Core callsites are `AttemptRunner.run/stream` and search mode-selection-through-first-pass completion; hold a single operation token across search reservation→route persistence→dispatch, or an explicitly owned parent token across that handoff. A bare counter around `BudgetGuard.reserve` blocks late row creation but does not cover in-flight mark-sent/provider finalization, so is insufficient by itself. A defensive guard-level admission check is useful only in addition to operation lifetime ownership; it must not stop required release/settle cleanup.

Bind owners through real composition. The tracker asks the PTT session supervisor's existing cleanup path to cancel/close/join, asks the existing search owner to cancel **and join**, and uses coordinator cancellation for its registered workflow tasks. Expose narrow owner methods to initiate cleanup and observe quiescence; do not expose a public method that simply says “acknowledged.” The PTT owner must report separately that provider/pipeline/UoW work is drained, even if broader bridge/physical cleanup failed. Such failure remains a failed transport/component effect, never promoted to a physical stop assertion.

Sequence a global budget operation:

1. Verify exact authority/scope and close/fence admission, including fresh/deferred sessions and detached/composed operation paths.
2. Initiate existing owner cancellation/cleanup; join admitted operation tokens through their terminal DB cleanup. No session/registry lock is held while awaiting owners. Do not make an owner await a drain that includes itself.
3. If timeout, unknown owner coverage or late/quarantined live work remains, fail pending. The native authority stays closed. Do not settle an all-open sweep and emit its completion while operations remain.
4. Once the drain handle proves zero admitted operations and no admission reopening, run the real all-open bounded budget sweep and final zero-open check. Revalidate scope/generation before returning the bound budget effect. New current-generation operations cannot start until the owner deliberately reopens after recovery.

For a per-turn operation, fence new operations for that exact turn, drain the same tracked lifetimes, then invoke the genuine `BudgetGuard.reconcile_turn`. A historical turn can be processed after validated startup-wide quiescence or retained exact completion evidence; `coordinator.cancel` returning on a missing active turn is not that evidence. A per-turn scan is a subset of accounting work, not proof that the entire household privacy scope is quiet.

Minimal coordinator adjustment if its barrier is used as a quiescence source: keep Reachy safety initiation early, cancel tasks, **await their actual join before the authoritative budget scan**, and fail on stubborn tasks. Existing reconciliation tasks still require their live-task checks. This improves its own tracked scope, but does not eliminate the PTT/search/detached coverage gaps, so do not export it as the global barrier alone.

Avoid circular dependencies in composition: build real cancellation owners/tracker before enabling worker adapters; budget depends on the drain observation, not on its own reconciliation completion. PTT finalization may already call coordinator cancellation/budget; the privacy adapter waits for that owner to finish, then performs its idempotent scan. It must not ask the coordinator to await a PTT owner which is itself awaiting coordinator finalization.

## Concrete event-gated fixtures for implementation

Use real repository/guard state with explicit `asyncio.Event` gates; no timing-only sleeps or success inferred from request counts.

1. Extend `tests/integration/providers/test_attempt_runner.py`: hold actual reservation commit before `track_reservation`, close privacy, request drain, and show completion remains blocked. Release the DB gate; observe committed row and terminal cleanup, then verify the real reconciliation sees it. Repeat cancellation during commit so registry removal cannot precede UoW termination.
2. Gate `_prepare_attempt` before reserve begins, after reserve commit, and in authorization/mark-sent. Closed scope rejects new entry and drains prior entry. For streaming, block terminal accounting after stream cancellation and verify no budget receipt until it finishes.
3. Coordinator cancellation fixture: a tracked task catches cancellation, waits on an event, then commits a reservation before terminating. Existing concurrent scan is insufficient; repaired ordering sees/settles the row. A task that never drains leaves safety/worker incomplete, not successful.
4. Extend `tests/unit/poc/test_session_supervisor.py` with a real owner-bound operation tracker: provider task remains live after client `close` returns, and pipeline quarantine remains live after provider cancellation. Neither close nor normal outer cancellation produces quiescence; release each gate and observe true drain. Exercise cleanup timeout and late retained task. Test finalizer/session-cancel composition for no self-join cycle.
5. Extend `tests/integration/search/test_search_active_tasks.py` and `tests/unit/search/test_mode_policy.py`: pause first-pass reservation before task-canceller registration, then close scope. Global drain includes it; subject cancellation count alone does not finish. Cover reservation-to-dispatch handoff and Qwen's detached attempt tracker through the common operation lifetime.
6. Session admission fixture: queue deferred wake, begin privacy cancellation, finish old turn; deferred/fresh open must remain fenced. Opening with old epoch/generation fails even if all counters are zero.
7. Real worker/SQLCipher fixture: non-null job waits for its exact drain; null-turn/global adapter explicitly unsupported stays pending in the independent increment. Audit commits/replays independently without implying cleanup success. Once genuine global integration exists, hold an operation gate while worker transport returns: concurrent budget completion must still wait. Wrong scope/generation and foreign turn completion evidence reject.

These fixtures establish accounting quiescence only. Physical safety acknowledgements, global owner inventory and production enablement require their separate genuine contracts and must remain explicitly unfinished when absent.
