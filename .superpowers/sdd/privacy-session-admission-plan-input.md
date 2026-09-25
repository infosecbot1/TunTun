# Native session admission: concrete integration input

Read-only source inspection, 2026-09-21; no tests run. Read the session section of `privacy-operation-lifetime-plan-input.md` and `privacy-operation-lifetime-root-notes.md`. This input supersedes the former's suggestion that stale deferred disposal necessarily needs a new external policy.

## Minimal boundary and signatures

Use the shared tracker as the exact authority-bound validator. Proposed signatures, aligned with the pending tracker API:

```python
TurnCoordinator(..., *, operations: PrivacyOperationTracker | None = None, ...)
async def TurnCoordinator.start(
    self, turn_id: UUID, *, privacy_permit: RoutePrivacyPermit | None = None,
) -> None: ...
SessionManager(coordinator: TurnCoordinator, *,
               operations: PrivacyOperationTracker | None = None)
```

Both constructors must bind the same tracker (validate identity or expose a coordinator read-only binding); mismatched/missing manager configuration against a configured coordinator must fail construction. A configured coordinator requires a permit even for direct `start`; absent/foreign/stale/closed permits fail with `PermissionError("route_invalidated:privacy")`. An explicitly unconfigured coordinator preserves existing synthetic fixtures. Tracker admission must compare `permit.authority is tracker.authority` before `permit.require_current()`; matching numeric fields on another native authority are insufficient.

Fresh `open` captures `capture_privacy_permit(shared_authority)` after pure UUID checks and before its first lock await. That preserves the request's original generation even when manager-lock contention spans close/reopen. The private deferred slot adds `_deferred_privacy_permit: RoutePrivacyPermit | None`, cleared wherever `_deferred` and `_deferred_for_turn` are cleared. Capture once for an eligible wake before its first lock await, then validate again immediately before storing the queue slot. Never recapture on promotion. Non-wake transitions still return False before capture, and duplicate eligible wakes still coalesce to the first queued request when authority is unchanged.

Inside `TurnCoordinator.start`'s lock, retain existing safety/busy checks, then call synchronous tracker admission immediately before assigning `_active` and ACTIVE. No await between validation and these assignments. Manager rechecks the same permit immediately after awaited `start`, before assigning `_active` or any context maps; there is no await between this validation and the complete publication block. A check before `await start` alone does not suffice. Optional prechecks avoid unnecessary work but do not replace either final check.

This removes coroutine scheduling gaps, not the possibility of native closure on another thread between Python instructions. Admission linearizes at the last native read; native provider gateway fencing and operation entry revalidation remain mandatory. Do not claim Python field publication and native CAS are one atomic instruction.

## Denial and cleanup without lock cycles

Add `privacy_blocked` to `SessionRejected.reason`, with `retry_after_ms=None`. It accurately describes native denial without falsely claiming coordinator SAFETY_BLOCKED. `api/routes/session.py:45` already maps any non-busy SessionRejected to unavailable/503, so no public HTTP payload change is needed. Catch the native `PermissionError` separately from existing RuntimeError-to-busy handling. Fresh capture/start/publication denial is typed SessionRejected; do not leak raw PermissionError into that endpoint. Queueing a newly invalid wake may use the same typed rejection (SessionRejected is already a RuntimeError); existing stale-turn/context checks and non-wake False behavior remain intact.

There are two distinct promotion failure cases:

1. Stale permit before coordinator ACTIVE: clear the three queue fields and return None. `finish`/`cancel` must preserve their successful result and not raise due solely to a now-invalid optional next wake. Explicit `admit_deferred_if_safe` returns None. This matches existing disposal of a deferred wake whose context ended.
2. Native invalidation detected after `start` succeeded but before manager publication: do not publish an admission or its context maps. Clear the deferred slot if applicable. Arrange a retained coordinator-owned cancellation for that exact newly started turn after releasing the manager lock. Do not call `manager.cancel` for this unpublished turn: its active guard would return without cleanup. Do not await coordinator cancellation, a registry drain, or context leases while holding manager lock.

The second path needs a small private rejected-start cleanup helper. Reuse the manager's retained operation machinery (`_spawn_operation(turn_id, "cancel", ...)`) with a factory calling `coordinator.cancel(turn_id, "privacy")` directly; the task is strongly retained and exceptions observed. The helper must preserve the existing task-factory fallback/capacity handling, with synchronous fallback awaiting only after leaving manager lock. Do not rely on an unretained create_task. If helper schedules while under the lock, its coroutine must first acquire/release the manager lock before calling coordinator cancellation so even an eager task factory cannot execute cancellation inline under that lock. Prefer passing a pending cleanup result out of the locked helper and dispatching after lock exit. All callers of `_admit_deferred_if_safe_locked` need this propagation: open, explicit deferred admission, finish finalization, and cancel finalization. Finalization must clear its own ending-turn/context bookkeeping before dispatching the rejected next turn's cleanup.

During rejected-start cleanup the coordinator still owns the unpublished turn, so concurrent opens remain busy and cannot overwrite ownership. Cancellation failure retains existing SAFETY_BLOCKED/restart behavior and health recording; never force IDLE or erase real ownership. Cancellation of the original open/promoter must not cancel the retained cleanup. Do not insert the outer admission/finalizer task into the operation drain merely to track this cleanup: that creates a join cycle.

Fresh open can dispose a stale queued wake, then proceed with its independently captured current permit. It must not proceed while a rejected deferred start still owns the coordinator. Existing successful deferred promotion continues to win over fresh open exactly as before.

## Actual production binding and absence of reopen authority

`bootstrap/container.py` currently creates TurnCoordinator around line 2481 and SessionManager at line 2549. Inject the same tracker built from the exact `privacy_authority` already passed to route authorization/provider composition. Do this whenever the production native authority exists, not only when public post-response privacy runtime is enabled: that feature flag cannot create an admission bypass. Preserve None only for actual nonprivacy synthetic composition. Production constructor requirements and factory assertions should prove coordinator, manager, provider runners and factory share the object.

Source search across `apps/core/src` found exactly two direct session-coordinator `start` calls, both in manager.py (fresh line 174 and deferred line 383). `bootstrap/timers.py:109` is a different timer coordinator. Workflow `ports.start` calls in conversation.py/nodes.py are protocol calls, not an additional concrete direct session-coordinator start binding; no production `start=turn_coordinator.start` assignment was found.

The actual native class is `PrivacyAuthorityStore`, backed by `NativeAuthorityWord`; there is no Python `NativeAuthorityStore` class. `reopen_after_verified_owner` and `observe_closed_for_verified_owner` have definitions but no production callers under apps/. Existing tests call them directly. This repair adds no caller, registry reset, permanent global seal, owner verification policy, automatic retry, or replay. If a legitimate native reopening is supplied externally in a fixture, an independently captured fresh request may succeed, but a prior deferred permit remains invalid.

No major new policy is unavoidable: dropping generation-invalid pending work is the existing native revocation rule applied to the queue. Keeping it indefinitely would occupy the single coalescing slot without any legal promotion; replay with a new permit would grant new authority. A future product feature that intentionally replays prior wake intent after owner reopening would be a separate policy requiring explicit design.

## Exact regression fixtures and deterministic additions

Reuse `tests/integration/test_session_exclusivity.py`'s `_coordinator`, `_ReachyFake`, and SessionManager integration, adding real PrivacyAuthorityStore + tracker configuration rather than replacing native state with booleans. Preserve these exact successful tests under unchanged authority:

- `test_manager_admits_only_one_household_turn_and_returns_typed_busy`, `test_manager_releases_only_after_full_finish`, and `test_concurrent_manager_open_has_exactly_one_winner`.
- `test_speaking_wake_is_admitted_only_after_prior_safe_idle` and `test_repeated_deferred_wakes_coalesce_to_the_first_request`.
- `test_cancelled_manager_waiter_cannot_skip_deferred_wake_admission`, `test_tracked_manager_waiter_can_terminate_before_owned_finalization`, and `test_cancelled_finish_waiter_cannot_skip_deferred_wake_admission`.
- `test_manager_operation_factory_failure_uses_owned_fallback`, `test_manager_operation_capacity_falls_through_to_fail_closed_cancel`, and `test_unavailable_manager_operation_owner_still_latches_restart_only` for rejected-start cleanup ownership as well.

Add closed fresh open (typed rejection, no ACTIVE/context publication), permit stale while waiting on manager lock, and permit stale while waiting on coordinator lock. Gate lock acquisition with entered/release events; close/reopen before release and prove old request is rejected while a distinct fresh request can succeed. Direct configured coordinator.start without a permit and with a foreign same-generation authority must fail before ACTIVE.

Queue under open authority; close before finish/cancel completes; prove prior turn still finalizes, queue and permit clear, no deferred ACTIVE. Repeat with close/reopen, explicit promotion, fresh-open-triggered promotion, and cancelled finalization waiter. Under unchanged authority all previous promotion/coalescing behavior must remain.

Inject closure synchronously immediately after successful start returns (wrapper around the exact coordinator instance's start; SessionManager rejects subclass coordinators) to deterministically exercise manager's final validation. Assert no manager admission/context maps, eventual exact coordinator cancellation, no lock deadlock, no new turn overtakes pending cleanup, and cleanup remains retained after caller cancellation. Include task-factory/capacity faults and safety failure. No artificial sleep-based race test is needed.

`tests/integration/test_live_voice_sql_sessions.py`: retain `test_guest_voice_open_creates_exact_durable_active_session`, `test_guest_voice_supports_fresh_multi_turn_context`, `test_guest_voice_open_cancellation_after_commit_closes_durable_session`, and `test_guest_voice_failed_open_does_not_end_safety_blocked_context`. Add native admission denial before SQL session creation and confirm no durable active session/context is published. `_sessions`, `_manager`, `migrated_sqlcipher_engine`, and `_session_row` are concrete fixture helpers.

`tests/integration/providers/test_native_privacy_routes.py` demonstrates real close/reopen fixtures and `RoutePrivacyPermit`; use these native patterns, including foreign authority and changed raw-word checks. Production identity/factory wiring fixtures should assert same tracker/native binding without credentials or external IO. These are proposed checks, not executed verification.
