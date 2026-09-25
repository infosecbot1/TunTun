# Task3 minimal behavioral test sketches

Design/brief read 2026-09-21. Preflight only: no source/tests changed or run. Use reviewed Task1 API names and Task2 real reconciler; do not mock journal publication or import the existing worker test module wholesale.

## Small local fixture, not a second worker framework

Construct real `PrivacyAuthorityStore(..., observation_clock=clock)`, its real store, `PrivacyComponentReconciler(ports, observation_store=store)` (adjust constructor keyword to accepted Task2 API), real `PrivacyPostResponseWorker`, real receipt factory, and actual `PrivacyPostResponseJobRow`/`PrivacyPostResponseJobClaim`/component row dataclasses. For narrow retry tests call actual `_run_effects_once(claim, asyncio.Event())`; this isolates the relevant first await without unrelated process heartbeat/retry loops. Mark transport/budget/audit flags true in the row. Use one pending component `identity_buffers` unless testing Reachy. No SQL is needed to prove telemetry ordering; existing connected private-SQL tests remain the persistence regression.

Local recording repository needs only `pending_components(claim, now)`, `mark_component_once(claim, receipt, now)`, and `complete(claim, now)` for this path. It records receipts/counts, offers `pending_entered/pending_release` and `marker_entered/marker_release` events, and can raise a fixed marker error. Preserve exact production method signatures. It returns real component row objects with the existing canonical `privacy-job:{job_id}:component:{code}` idempotency key. This fixture models persisted data, not SQL semantics; do not claim otherwise.

Use a minimal local scope boundary with exact `authority` property, `require_caller_not_producing`, `issue_scope(target, observation, deadline)` and `require_current(scope)` validating authority token and owner. Keep all observation producers real. For connected coverage retain the existing real `PrivacyReconciliationBoundary` runtime tests; do not reconstruct their entire SQL/provider graph in this unit module.

Each synthetic port implements actual `acknowledge_privacy_component(request)`: append exact request; set `entered`; optionally await `release`; return an exact `PrivacyComponentAckReceipt` with matching job/component/generation/key and deterministic downstream UUID. Reachy additionally returns exact `SafetyReceipt(turn_id=request.turn_id, playback_stopped=True, motion_stopped=True, buffers_cleared=True)`. Create all nine canonical ports to satisfy central constructor even for one-component jobs. Track cancellation in `except CancelledError: ...; raise` and signal `returned` immediately before return. Port `returned` alone does not prove central publication; await the central task or a later worker marker gate before reading accepted evidence.

Clock `now()` returns a fixed aware UTC instant until explicitly advanced; `monotonic()` uses loop monotonic and `sleep()` can use asyncio sleep only for worker's existing mechanism. Tests use events for race sequencing. Wrap gate waits in bounded `asyncio.wait_for` to make failure finite.

## 1. Existing registration authorizes an actual retry

Close real authority; make row IDs from that seed, matching native generation and activation turn. Register `activation` with exact observation and row identity. Run `_run_effects_once` with identity-buffer port gated. At `port.entered`, assert one request observation, no ACK, no marker. Advance UTC, release port, await worker completion. Assert exact request and downstream receipt in component observation, requested time preceding/equal ACK time, exactly one marker and one complete. This test must fail before worker handle propagation even though adapter/marker succeeds.

Parametrize registration absent: use the SAME deterministic current IDs/generation/turn with no registration (stronger than merely old generation). Invocation and durable marker/complete still succeed, but store components stay empty and revision equals authority-only baseline. This witnesses that persisted identity is insufficient to self-register. Optionally add a fresh authority with identical injected epoch/generation and repeat, ensuring no cross-instance handle rescue.

## 2. Decisive capture-before-await witness plus generation drift

The negative generation race alone is insufficient: a buggy post-await lookup also sees a generation mismatch and returns None. Include both cases:

```python
# A: no handle existed at method entry
task = create_task(worker._run_effects_once(claim, Event()))
await wait_for(repo.pending_entered.wait(), timeout)
op = store.register_operation(origin='activation', job_id=job.job_id,
    turn_id=job.activation.turn_id, observation=authority.state_snapshot())
assert op is not None
repo.pending_release.set()
await wait_for(task, timeout)
assert port.calls == [expected_request]
assert repo.mark_count == 1
assert no_component_observations(store.snapshot())
```

A late lookup would acquire the newly registered operation and produce evidence, so A is an actual ordering witness without spying on the source implementation.

Case B starts with a matching registration. Wait for `pending_entered`, native-close again, capture the fresh snapshot, optionally register its different job/turn. Release pending; let old adapter return valid old-job ACK. Assert actual request/marker still happen while the new-token snapshot remains authority-only. Old job effects are already marked complete in fixture, avoiding unrelated transport scope failure. Current worker reconciliation scope can be new-token for accounting while its component request remains historical; this distinction is intentional. Do not expect generation drift to cancel component execution.

## 3. Central ACK precedes SQL marker; marker alone never creates ACK

Positive separation: configured store + matching registration + real reconciler. Repository `mark_component_once` sets `marker_entered`, then waits. At that gate the central task already returned, so assert accepted observation exists. Release marker in failing mode; await expected `PrivacyEffectBatchError`; ACK survives unchanged although mark/complete failed. This excludes accidental ownership of evidence by durable commit.

Decisive negative separation: retain worker's configured store and matching registration, but construct this test's real central reconciler WITHOUT store. Start its gated actual reconcile task with legacy call, adopt using `worker.adopt_inflight_nowait(job.activation_receipt_id, {'identity_buffers': underlying_task})`, run worker, release port, await marker/completion. Assert valid durable marker and zero component observations. This intentionally mixed unit graph tests absence of an observer in worker harvesting/marking; it is not a valid production composition. Both central matcher and adapter remain real. An implementation that publishes ACK from adopted receipt/marker fails this test.

Also return no pending component for an already completed persisted component row; snapshot revision stays unchanged with zero adapter calls. That is a useful persisted-marker case, but alone cannot expose an erroneous publication inside a marker method that was never called.

## 4. Global partial failure retains validated ACKs

Use all real central ports immediate; local transport/budget/audit ports return exact `PrivacyPostResponseEffectReceipt` values with incoming generation/idempotency key. Audit port can fail deterministically; do not use generic objects for successful effects. Global matcher accepts its normal global receipt contract; mirror production parameters, not job-component receipt shapes.

Call `global_reconcile_once(authority, 'startup_recovery')`, expect `PrivacyEffectBatchError` due audit. Assert all nine component records have exact request identity, `turn_id=None`, and `request.job_id == retained_attempt.receipt.receipt_id`; ACK times exist. Assert global/startup success counters remain zero and attempt/operation retained. Fix audit and retry same source; assert same retained attempt receipt ID used, success count advances once, operation retires, and first winning ACK pairs/timestamps remain unchanged despite repeated fresh invocations for already-finished ports.

## 5. Adopted late global Reachy and reused retry

Gate only Reachy. Use bounded existing `global_effect_timeout_seconds` to trigger the actual timeout path; await the first call's expected partial error (no test sleep). Assert Reachy started once, not cancelled, one live ACK ownership entry for the retained receipt, requested evidence without Reachy ACK, other ACKs retained. Repeat timeout once while still gated; assert same receipt/operation, one Reachy call and no growing `_owned_tasks`/waiters after completion of the retry call.

For successful retry start a third global call. Gate that retry's audit port on a per-invocation `entered` event so it cannot finish before inspection; wait for that event, release Reachy, await the actual underlying task from the existing live ACK map (capture its reference before worker may forget it), then inspect Reachy ACK while audit still blocked. This proves central late publication independent of all-work completion. Release audit and await retry. Assert one Reachy invocation, retained request/ACK pair, no live ACK key, one global success, bounded registrations/components.

Stale variant: while Reachy gated close authority again, capture new snapshot, release underlying task, await it, assert no old receipt/request appears under new token. Drain/finish the worker's retry/failure branch; do not infer task cancellation from stale observation rejection. A startup-pending attempt plus periodic attempt can occupy separate slots; startup completion retains its original source handle and cannot attach to periodic handle merely because both share the token.

## Cleanup and implementation gate

Each test owns explicit lists of created outer tasks and retained underlying adopted tasks. In `finally`, release every repository/adapter/audit gate first; await known tasks with bounded timeout and collect expected exceptions. Cancel and gather only remaining owned test tasks if a failure prevented normal drain; assert no pending owned tasks on successful path. Never rely on session-wide task scans, wall-clock sleeps or test-loop destruction. For cancelled wrapper tests, release and await shielded underlying Reachy separately.

Task3 remains blocked on root authorization and reviewed Task1/Task2 signatures. These are proposed behavioral tests, not execution results. First RED should be the current retry observation and global observation cases; the pre-await registration witness protects the exact placement once propagation is introduced.
