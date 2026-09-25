# Task 2 test preflight: real supervisor observation fixture

This is a read-only preflight for `tests/unit/privacy/test_supervisor_observations.py`.
It does not authorize Task 2 implementation. It is based on the selected design,
the Task 2 brief, the integration-plan input, the current Task 1 store API, and the
existing supervisor/reconciler seams.

## Smallest fixture that exercises the real boundaries

Keep all helpers local to the new module. In particular, do **not** import helpers
from `test_post_response_worker_supervisor.py`: importing a test module creates
collection coupling, and its `StaticAuthority`/`ScriptedComponents` bypass the two
boundaries this module must prove. The only production objects needed are:

- real `PrivacyAuthorityStore` (therefore the real native atomic word and native
  monotonic close timestamp);
- its exact `authority.observations` instance;
- real `PrivacyComponentReconciler` configured with that same store;
- real `PrivacySupervisor` configured with that same store;
- real `PrivacyFinishRegistry`, except for the explicit start-failure test;
- nine local synthetic component ports and a local capture-only post-response sink.

Start the authority in its native CLOSED state, then genuinely reopen it before
calling `activate`:

```python
authority = PrivacyAuthorityStore(PROCESS_EPOCH, observation_clock=utc_clock)
authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
source = authority.observations
assert source is not None
ports = {name: AckPort(name) for name in ACK_NAMES}
components = PrivacyComponentReconciler(ports, observations=source)
post_response = CapturingPostResponse()
registry = PrivacyFinishRegistry()
supervisor = PrivacySupervisor(
    authority=authority,
    finish_registry=registry,
    post_response=post_response,
    components=components,
    activation_lock=CancellationSafePrivacyActivationLock(),
    observation_store=source,
)
```

Reopening matters: it ensures the supervisor's native close establishes a new,
unambiguous `activation_close` token instead of testing a repeated close of the
constructor's initial CLOSED token. Do not inject a monotonic fake into the real
authority; its `monotonic()` must remain in the same native clock domain as
`close_with_monotonic_ns()`.

Use a deterministic aware-UTC observation clock, separate from the native
monotonic clock:

```python
class UtcClock:
    def __init__(self, *, fail_after: int | None = None) -> None:
        self.value = datetime(2026, 9, 21, tzinfo=UTC)
        self.calls = 0
        self.fail_after = fail_after

    def now(self) -> datetime:
        self.calls += 1
        if self.fail_after is not None and self.calls > self.fail_after:
            raise RuntimeError("diagnostic clock unavailable")
        result = self.value
        self.value += timedelta(microseconds=1)
        return result
```

`AckPort` needs only `calls`, `started`, `release`, and a mode of `ok`, `gate`, or
`wrong_generation`. It must construct a real `PrivacyComponentAckReceipt`; for
`reachy`, include a complete real `SafetyReceipt` bound to `request.turn_id`.
`gate` sets `started` and awaits `release`. `wrong_generation` returns an otherwise
well-formed receipt whose generation is `request.authority_generation + 1`.
Use deterministic receipt IDs such as `UUID(int=50_000 + ACK_NAMES.index(code))`.

`CapturingPostResponse` should contain only:

```python
class CapturingPostResponse:
    def __init__(self) -> None:
        self.offers: list[tuple[object, PrivacyActivation, PrivacyActivationReceipt]] = []
        self.adopted: dict[UUID, dict[str, asyncio.Task[object]]] = {}
        self.orphaned: list[UUID] = []
        self.sweeps: list[tuple[str, object | None]] = []

    def offer_nowait(self, seed, activation, receipt) -> bool:
        self.offers.append((seed, activation, receipt))
        return True

    def adopt_inflight_nowait(self, receipt_id, tasks) -> None:
        self.adopted.setdefault(receipt_id, {}).update(tasks)

    def mark_adoption_orphaned_nowait(self, receipt_id) -> None:
        self.orphaned.append(receipt_id)

    def request_global_sweep_nowait(self, reason, incident_id=None) -> None:
        self.sweeps.append((reason, incident_id))
```

It deliberately does no SQL or worker accounting. It retains adopted tasks strongly
so the real central coroutine can finish after the supervisor response. A
`FailingStartRegistry(PrivacyFinishRegistry)` whose `start` raises `MemoryError`
is sufficient for the no-registry path.

## Exact observation helpers and no-duplicate assertions

Use the canonical fixed slots, not a set-only assertion:

```python
def observed_by_name(snapshot):
    return dict(zip(ACK_NAMES, snapshot.components, strict=True))

def assert_one_winning_ack_per_component(snapshot, ports) -> None:
    assert len(snapshot.components) == len(ACK_NAMES) == 9
    assert tuple(
        None if item is None else item.request.component_code
        for item in snapshot.components
    ) == ACK_NAMES
    assert all(item is not None for item in snapshot.components)
    assert all(ports[name].calls == 1 for name in ACK_NAMES)
    assert len(
        {
            item.downstream_receipt_id
            for item in snapshot.components
            if item is not None
        }
    ) == 9
```

The tuple equality proves canonical slot ownership and excludes a component being
reported in another component's slot. The nine distinct expected receipt IDs plus
`port.calls == 1` prove one actual downstream invocation and one winning ACK per
component. For late completion, additionally retain the pending record and assert
that completion changes only that slot from `(same request, same requested_at,
None, None)` to `(same request, same requested_at, acknowledged_at,
expected_receipt_id)`. Do not use revision alone as a duplicate proxy: revisions
also represent clock-health and authority publications.

## Six diagnostic tests

### 1. Immediate ACK: real native close, real reconciler, real supervisor

`test_supervisor_immediate_acks_publish_exact_canonical_observations`

1. Build the fixture with nine `ok` ports and activate a real
   `PrivacyActivation(source="owner_console", turn_id=TURN_ID)`.
2. Assert the native/public outcome first: authority is closed, native close count
   is one, receipt state is `active`, `edge_acknowledged is True`, and
   `missing_acknowledgements == ()`.
3. Assert exactly one offered job and no adopted tasks.
4. Snapshot the source and assert `origin == "activation_close"`, exact authority
   generation/raw token equality with `authority.state_snapshot()`, and the full
   no-duplicate helper above.
5. For every slot, assert exact job ID, generation, turn ID, idempotency key,
   non-`None` requested/acknowledged timestamps, and the deterministic downstream
   receipt ID.

This is the main propagation test: without supervisor registration or threading,
all native outcomes can still pass while all nine observation slots remain empty.

### 2. Invalid central receipt never becomes an ACK fact

`test_supervisor_invalid_receipt_keeps_request_fact_without_ack_fact`

Configure only `graph` as `wrong_generation`. Activate normally. Assert the native
outcome is unchanged from existing semantics: `graph` is missing, state is
`degraded_local_blocked`, the job is offered, and all ports were invoked once.
Assert the `graph` observation exists because invocation really began, but has
`acknowledged_at is None` and `downstream_receipt_id is None`. The other eight
slots have their expected ACKs. This catches accidental publication before the
real central matcher or observer code that swallows/changes matcher failure.

### 3. Actual token replacement before gated completion makes the handle stale

`test_supervisor_completion_after_real_native_reclose_cannot_publish_stale_ack`

Configure `graph` as `gate`, create the activation task, and await
`ports["graph"].started`. Yield once with `await asyncio.sleep(0)` so the other
zero-await ports can complete; assert the pre-reclose snapshot has a pending graph
request (request present, no receipt). Call the **real**
`authority.close_and_capture()` before releasing the graph port and assert its raw
token/generation differs from the operation's activation token. Release graph and
await activation.

The component receipt and supervisor receipt must still be valid: the activation
returns `active` with no missing ACKs and `graph.calls == 1`. Observation is the
only stale result: the current-token snapshot has `(None,) * 9`, and remains so
after the gated central coroutine completes. This directly proves the captured
request handle is checked against the real current native token, and that telemetry
staleness does not rewrite adapter or supervisor outcomes.

### 4. Deadline-tail adopted ACK publishes once when its original coroutine ends

`test_supervisor_adopted_late_ack_uses_original_handle_once`

Configure `identity_buffers` as `gate`. For test speed only, monkeypatch
`supervisor_module.RECEIPT_TAIL_SECONDS = 0.450`; retain the real 0.500-second
response deadline and native clock. Start activation, await the gate's `started`,
then await the supervisor response without releasing it. Assert the response is
degraded with exactly `identity_buffers` missing, the captured post-response sink
owns that exact task, and the slot records the exact request/requested timestamp
but no ACK.

Release the port and await the retained adopted task with a bounded
`asyncio.wait_for`. Snapshot again and assert:

- the request object/value and `requested_at` are unchanged;
- `acknowledged_at` and the expected downstream receipt ID are now present;
- every other component slot is byte-for-byte/value-equal to its before snapshot;
- `identity_buffers.calls == 1` and all other ports also have one call;
- the original supervisor receipt remains degraded (late telemetry must not mutate
  an already returned receipt).

Do not call any adoption observer API: completion in the original real reconciler
must be the sole ACK producer.

### 5. Registry start failure uses inline fallback without duplicate observation

`test_supervisor_registry_failure_runs_one_observed_inline_finish`

Use `FailingStartRegistry` and nine immediate ports. Assert existing fallback
semantics exactly: one native close, returned `degraded_local_blocked` receipt,
`recovery_state == "global_sweep_required"`, `missing_acknowledgements == ()`,
`edge_acknowledged is True`, one job offer, and a recorded global sweep request.
Then run the full no-duplicate
helper: all nine ports were called once and all nine canonical ACK facts exist
once. This diagnoses a bad implementation that invokes the finish factory before
`start`, then retries it inline after `start` raises.

### 6. Observer clock failure preserves valid component/native receipts

`test_supervisor_clock_fault_marks_timeline_unhealthy_but_preserves_valid_receipts`

Use `UtcClock(fail_after=3)`: the successful samples are constructor
`initial_closed`, verified-owner reopen, and supervisor `activation_close`; every
component request/ACK sample then raises. With nine immediate valid ports, assert
the normal native/supervisor outcome remains fully active with no missing ACKs,
all ports called once, and one offered job. The observation snapshot must have
`clock_healthy is False`; all nine records must still retain their exact requests
and downstream receipt IDs, while their request/ACK timestamps are `None` under
the sticky unhealthy timeline. The authority's known activation timestamp remains
the previously captured valid value. This proves observer clock faults are
contained and do not discard a centrally validated receipt.

## Cleanup and isolation

- In the adopted and stale tests, keep the activation task and every retained ACK
  task in local variables. In `finally`, set every port release event, cancel only
  tasks still pending, then `await asyncio.gather(..., return_exceptions=True)`.
- Do not leave a `PrivacyFinishRegistry` barrier pending. On cancellation tests,
  use `wait_finished(receipt_id)` before assertions; none of the six sketches above
  needs caller cancellation.
- Prefer events and task completion over sleeps. The single `sleep(0)` in the
  stale test is only a scheduler yield after an observed gate, not a timing oracle.
  Bound externally awaited tasks with the existing one-second test convention.
- Monkeypatching `RECEIPT_TAIL_SECONDS` is automatically restored by pytest. Do not
  monkeypatch the real authority's monotonic function or native word.
- Do not call `finish_operation` from these tests. Activation registrations are
  intentionally retained for genuine durable retry; native token replacement is
  the cleanup/invalidation boundary.
- Each test constructs a fresh authority/process epoch, observation clock,
  registry, ports, and sink. No module-global event/task/store state.

## Suggested RED order

Implement tests in this order: immediate propagation, invalid receipt, registry
fallback, adopted completion, actual stale completion, clock fault. Run each test
alone and confirm it fails because the Task 2 constructor/keyword/propagation is
missing, not because of a fixture error. Only after those behavioral REDs should
Task 2 production files be changed.
