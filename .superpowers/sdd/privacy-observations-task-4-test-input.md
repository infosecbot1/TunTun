# Task 4 production-composition test preflight

Read-only finding; implementation was not authorized. This is the minimal RED input for
`tests/integration/privacy/test_runtime_observation_composition.py` after the Task 2/3
consumer signatures are accepted.

## Production seams verified

- `ProductionContainer.build` creates the one native authority at
  `apps/core/src/tuntun_core/bootstrap/container.py:2310-2320`. Task 4 must pass
  `observation_clock=clock` there. Attaching a source in the later privacy builder would
  lose the prospective `initial_closed` event.
- The actual privacy graph is built at `container.py:2952-3038`: boundary authority at
  2993-3000, reconciler at 3008-3010, worker at 3011-3021, supervisor at 3022-3028,
  and the unchanged seven-field runtime at 3030-3038.
- Current RED: authority creation has no observation clock and the three consumers get
  no source. Disabled build returns at 2963-2964 and must continue to require nothing.
- Actual startup calls `worker.recover_before_ready()` through
  `apps/core/src/tuntun_core/bootstrap/lifecycle.py:593-630`; that reaches the worker's
  startup global path at `privacy_post_response_worker.py:1013-1033`. A direct call to
  `runtime.worker.recover_before_ready()` exercises exactly that path without starting
  an unrelated periodic background task.
- `test_global_reconciliation_runtime.py:66-81,124-161,244-291` provides useful design
  precedent, but its `_runtime()` creates a stand-alone `NativeCase`; do not import it
  or use it for this production-composition proof. Its SQL/global tests confirm the
  same real repository/boundary behavior at 262-291 and 314-348.

## Minimal fixture reuse

Use `pytest_plugins = ("tests.fixtures.provider_egress",)`. Its dependency chain reuses:

- head-migrated private synthetic SQL and cleanup from
  `tests/fixtures/provider_routes.py:31-62`;
- `route_clock` at `provider_routes.py:65-67`;
- real catalog/budget evidence at `tests/fixtures/budget.py:11-12,163-165`;
- `async_uow_factory` alias at `tests/fixtures/provider_egress.py:1706-1708`.

Import the non-collected fixture helpers `_copy_provider_defaults_to_private_path`,
`_ProductionReachySafety`, and `_UnusedTimerPromptPlayer` from `provider_egress`
(`:103-107,1585-1598,1614-1620`), plus `StaticTask1IdentityKeyProvider` from
`tests.identity_support` and the installed test runtime-identity helper.

Do **not** import `_build_production_container` from the collected identity wiring test;
its lines 416-466 are precedent only. A local 20-25 line `_build_container(...)` is the
smallest safe seam: use a unique `ApplicationPaths` root and call the real builder inside
the installed test identity context.

Two local helpers are genuinely needed:

1. `_RecordingAckPort`: record each exact request and return an exact
   `PrivacyComponentAckReceipt`; include a complete matching `SafetyReceipt` only for
   `reachy`. Build all nine canonical ports from `ACK_NAMES`.
2. `_privacy_audit(factory, clock)`: construct the real `PrivacyAuditReceiptAdapter`
   over `AsyncAuditLedger(AuditLedger(...))`, following
   `test_global_reconciliation_runtime.py:244-251`. Do not use the fake success appender
   from the identity wiring test.

## Concrete RED sketches

`test_enabled_graph_retains_prospective_initial_closed_and_shares_one_source`:

```python
expected_initial = route_clock.now()
production, _ports = _build_container(..., enabled=True)
try:
    runtime = production.privacy_post_response
    assert runtime is not None
    source = runtime.authority.observations
    assert source is not None
    initial = source.snapshot()
    assert initial.origin == "initial_closed"
    assert initial.authority == runtime.authority.state_snapshot()
    assert initial.authority_observed_at == expected_initial
    route_clock.advance(5)
    assert source.snapshot().authority_observed_at == expected_initial
    source.require_authority(runtime.authority)
    assert runtime.component_reconciler._observations is source
    assert runtime.worker._observation_store is source
    assert runtime.supervisor._observation_store is source
    assert tuple(field.name for field in dataclasses.fields(type(runtime))) == (
        "authority", "finish_registry", "job_repository", "component_reconciler",
        "worker", "supervisor", "lifecycle",
    )
finally:
    production.core_process_lease.release_after_shutdown()
```

The three private identity assertions are intentional connected diagnostics. Confirm the
accepted Task 2/3 storage names before writing RED; expected names from their briefs are
`_observations`, `_observation_store`, `_observation_store`. Do not add a public accessor
or an eighth runtime field solely for this test.

`test_disabled_graph_has_no_authority_or_observation_source`:

```python
production, _ = _build_container(..., enabled=False)
try:
    assert production.privacy_post_response is None
    assert production.core.operations.authority is None
finally:
    production.core_process_lease.release_after_shutdown()
```

`test_real_supervisor_then_startup_and_periodic_global_flows_update_shared_source`:

```python
runtime = production.privacy_post_response
source = runtime.authority.observations
before = source.snapshot()
receipt = await runtime.supervisor.activate(
    PrivacyActivation(source="owner_console", turn_id=UUID(int=404))
)
after_activation = source.snapshot()
assert receipt.local_authority_closed is True
assert after_activation.revision > before.revision
assert all(item is not None and item.downstream_receipt_id is not None
           for item in after_activation.components)
assert {item.request.job_id for item in after_activation.components if item} == {
    runtime.authority.job_id_for(after_activation.authority.generation)
}

await runtime.worker.recover_before_ready()
after_startup = source.snapshot()
assert runtime.worker.startup_global_sweep_count == 1
assert after_startup.revision > after_activation.revision

periodic = await runtime.worker.global_reconcile_once(
    runtime.authority, "periodic_recovery"
)
after_periodic = source.snapshot()
assert periodic.authority_generation == after_periodic.authority.generation
assert after_periodic.revision > after_startup.revision
assert source is runtime.authority.observations
assert runtime.worker.unsafe_backlog_size() == 0
```

Also assert the recording ports saw three coherent nine-request batches: activation job
ID first, one shared non-activation job ID during startup, and `periodic.receipt_id` last.
This distinguishes real supervisor/startup/periodic invocations even though the bounded
store correctly keeps the first winning component facts for the token.

## Lifecycle and risk notes

- Build each graph under a unique application-state root. Always release
  `core_process_lease` in `finally`; the shared `async_uow_factory` fixture owns async
  close and the route database fixture owns engine disposal/file deletion.
- Do not call `ProductionContainer.start()` for this test: it starts unrelated identity,
  timer, offline-ASR, and periodic tasks. `worker.recover_before_ready()` is the exact
  privacy startup action and leaves no background task to cancel.
- Immediate component ports are required so supervisor-owned tasks and finish-registry
  barriers are terminal before cleanup. Keep the real SQL repository, reconciliation
  boundary, transport/budget effects, and SQL-backed audit adapter.
- Main risk: Task 2/3 private field names may differ after review; resolve that before RED
  without weakening shared identity. Keep the audit constructor tiny instead of importing
  the collected global test.

## Root qualification after actual adapter check

The direct-audit recommendation above was incomplete. Root98ec01 confirms the
concrete PrivacyAuditReceiptAdapter has only job-audit methods, whereas the global
worker calls append_global_privacy_recovery_once. Existing runtime tests explicitly
wrap the real job adapter with a synthetic scope-free global receipt method.
Task4 may use the same minimal local wrapper: delegate append_privacy_once to the
real SQL-backed adapter; return exact canonical job/generation/key-bound receipt
only for global audit. Keep this boundary labelled synthetic in tests/report.
This does not prove durable global audit, and does not authorize production audit
changes. The real Core/native/source/worker/transport/budget/repository graph remains
required. This fixture correction does not change the producer spec or public API.
