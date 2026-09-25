# Privacy observation integration patch inputs

Source checked 2026-09-21; design only. Names align with root's proposed authority-owned journal. No production/test changes or test execution.

## Constructor and ownership patch

```python
PrivacyAuthorityStore(process_epoch, initial_generation=1, *, observation_clock=None)
# read-only observations -> PrivacyObservationStore | None
PrivacyComponentReconciler(ports, *, observations=None)
PrivacySupervisor(..., observation_store=None)
PrivacyPostResponseWorker(..., observation_store=None)
```

Authority constructs its optional journal and binds it to `self`, then records `initial_closed` immediately after native initialization and lock-free validation, before publishing the authority object. Journal clock/read failures are contained. Construction must not activate, increment, fan out, or mint a receipt. `close_and_capture` records the resulting exact raw token after decoding, including its post-CAS exception path and missing tick, before returning `PrivacyNativeClose`. Successful `reopen_after_verified_owner` retires closed evidence only after native reopen succeeds. No supervisor duplicate close producer. Exhausted repeated raw token does not replace the first establishment event.

Actual construction is `bootstrap/container.py` around 2314, NOT the later runtime builder around 2993. Pass the existing injected `clock` as `observation_clock` only in the enabled constructor branch. Later retrieve `authority.observations` and pass that identical instance to central reconciler, worker and supervisor. Validate enabled graph identity once at composition. Disabled path creates none. The seven-field `PrivacyPostResponseProductionRuntime` need not gain a field: expose the source via authority or a property; if root needs a dataclass field, append it with `None` default so existing direct test constructions work.

## Supervisor signatures and capture

```python
async def _finish(..., *, publish=True, force_degraded=False,
                  observation_operation=None): ...
async def _finish_without_registry(..., *, observation_operation=None): ...
def _start_ack_task(name, request, *, observation_operation=None): ...
```

In `activate`, after `close_and_capture` and before any await, capture registration for `origin='activation'`, `seed.job_id`, activation `turn_id`, and exact CLOSED observation matching the seed AND authority instance. Registration failure yields `None` only. Capture before deadline early exits if those activations should remain eligible for genuine worker retry; no component evidence is created at registration. An early-exit activation without a later exact job invocation remains authority-only.

Thread that local handle through the finish-registry lambda, exception fallback `_finish_without_registry`, its `_finish` coroutine, and `_start_ack_task`. The asynchronous activation lock must not cause `_finish` to look up a new current handle. Each `for_job` request remains unchanged. The handle must cover all exact expected component requests, including components not reached before the deadline; derive/validate their idempotency keys through the existing request constructor, not from durable arbitrary input.

## Central reconcile boundary

```python
async def reconcile(self, request, *, observation_operation=None):
    # existing exact request and selected port validation
    request_handle = safe_request_started(observation_operation, request)
    receipt = await port.acknowledge_privacy_component(request)
    require_component_receipt_matches_request(request, receipt)
    safe_acknowledgement_received(request_handle, request, receipt)
    return receipt
```

`request_started` checks same journal/authority, exact current raw token, operation registration and exact request identity. Capture its result locally before the await. No receipt-based registration, no current-operation lookup on completion. An invalid/missing handle disables telemetry, never invocation. The request event means invocation begins, not network dispatch. Receipt publication must not throw or change a valid return. Do not catch/wrap the adapter await or central receipt validator as observer work; their exceptions and cancellation semantics stay unchanged.

Add the optional keyword to `PrivacyComponentReconcilerPort.reconcile` in `workers/privacy_post_response_worker.py`. At supervisor and worker call sites, call legacy `reconcile(request)` when the handle is `None`; only pass the keyword with a real configured handle. This preserves structural doubles without introspection, TypeError retry, or double invocation. Observation-enabled tests use the real reconciler.

## Worker durable retry and adoption

At entry to `_run_effects_once`, before its FIRST await (`repository.pending_components`), use `claim.job` to capture ONLY an existing handle with `operation_for_activation(job_id, authority_generation, activation.turn_id)`. Lookup must check same instance, current raw token, activation origin and exact registered request family. It never creates a handle. Keep that local through the database await. A newer close during that await makes the captured handle inert.

```python
def _component_operation_factory(self, request, *, observation_operation=None):
    def run():
        if observation_operation is None:
            return self._components.reconcile(request)
        return self._components.reconcile(
            request, observation_operation=observation_operation)
    return run
```

Use it only for fresh actual component calls. `_adopted_ack_operation_factory`, `adopt_inflight_nowait`, `_await_adopted_ack`, durable `mark_component` and receipt harvesting need NO observation API changes. The underlying central coroutine already owns its request handle; adoption only changes its waiter. Loading a persisted receipt never publishes acceptance. A same-instance current activation handle may authorize a genuine exact retry even when the job came through SQL; absent/mismatched handle means no provenance, regardless of equal UUID/generation.

## Worker global attempt patch

Append `observation_operation: OperationHandle | None = None` to frozen `_GlobalPrivacyAttempt`. In `global_reconcile_once`, within the existing new-attempt branch, register only after the existing observation validation and receipt creation; use bounded `receipt.source`, **receipt.receipt_id** as job ID, `turn_id=None`, exact `observation`. Save that handle in the attempt before launching work. Existing attempt branch reuses the stored handle, never registers a replacement. Pass it into fresh component factories. The first await occurs later in `_start_and_collect`, so this capture naturally precedes it.

Do not thread new handles into adopted tasks: their existing central request handles survive timeout, caller cancellation, orphaning and source changes. Reopen/reclose invalidates them. Preserve current scope/accounting/receipt checks and counters verbatim. Optional global-accounting observation belongs after full batch validation and final `require_current(scope)`; it is separate from component ACK evidence and cannot erase valid partial ACKs.

## Bounds and handle lifetime constraint

Three registration origins are sufficient, but three replaceable slots are not automatically sufficient for live handles. Repeated successful same-origin sweeps and concurrency must not accumulate registrations. Reuse the exact existing global attempt; terminal success can retire its registration after the validated batch (all component tasks have completed). A partial/timeout attempt retains its registration while live adopted tasks or exact retries remain. Token replacement clears all registrations and makes retained coroutine handles inert.

If the root uses one slot per origin, a different registration while that slot still owns live work must return `None` for telemetry rather than overwrite the old live registration. This changes observation availability only, never scheduling, cancellation, success or accounting. An activation slot remains available for exact current-token retry even after supervisor returns. Current-token reactivation ordinarily changes native generation, clearing all slots; repeated exhausted close must not authorize different turn/request identity through the old slot. Immutable published winning request/ACK pairs survive handle retirement until token replacement. Never merge an invocation from one request handle with another handle's ACK.

## Task boundaries and connected checks

1. Journal + authority constructor/close/reopen instrumentation: bounded registrations, immutable snapshot/version, clock-fault containment, same-instance raw-token checks. Tests prove native results and counts unchanged with raising/rollback clock; post-CAS missing tick retained; identical epoch replacement authority rejected.
2. Reconciler + supervisor propagation: optional defaults and legacy calls; pre-await capture; invalid receipts never publish. Test real reconciler for immediate, deadline-tail adopted, queue failure, caller cancellation, task creation failure and close during activation-lock await.
3. Worker propagation: existing-only pre-await activation lookup, global attempt field and factory keyword; no adoption/marker observer. Test old durable row collision, same-instance genuine retry, persisted-ACK-only path, retry reuse, source changes, timeout/live Reachy preservation and stale completion. Include registration capacity behavior without changed execution outcomes.
4. Production wiring + reader handoff: construction-time injection and exact shared source identity, disabled path, structural fixtures. Root owns reader/projection implementation; hand it authority-owned journal and immutable snapshot/version only.

Keep existing ManualClock/independent monotonic seams; use real central reconciler for observation assertions. Constructor defaults preserve `StaticAuthority`, `NativeDomainAuthority`, lifecycle-only workers, worker factory, SQL/e2e harnesses and manual runtime DTO construction. Add optional observation arguments to shared test factories only where a test opts in. Run mapped authority, worker/supervisor, global-runtime, SQL-lifetime and production-wiring regressions after implementation; this note does not claim those passed.
