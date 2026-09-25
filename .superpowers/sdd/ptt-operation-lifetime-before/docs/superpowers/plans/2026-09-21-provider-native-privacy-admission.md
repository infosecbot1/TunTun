# Provider Native Privacy Admission Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkbox syntax. User prohibits commits and preapproves small internal design changes.

**Goal:** Fence generic cloud route issuance, consumption and gateway invocation
with the actual production native privacy epoch/generation.

**Architecture:** An immutable internal binding travels in the persisted route
envelope and an exact in-process permit travels from consumption to dispatch.
The production factory injects its existing native authority; SQL checks remain.

**Tech Stack:** Existing Python, strict Pydantic contracts, native atomic privacy
store, private SQLCipher, pytest, Ruff and mypy. No new dependency.

## Global Constraints

- Follow `../specs/2026-09-21-provider-native-privacy-admission-design.md` exactly.
- No public route/HTTP DTO change; no activation of disabled privacy runtimes.
- Bind the same exact native store; reject closed/stale/missing/cross-epoch bindings.
- Preserve SQL consent/privacy/provider/budget gates, one-use semantics, durable
  cleanup, conservative accounting and preclaimed controlled-search behavior.
- Check after final asynchronous UoW exit, not merely before commit.
- Gateway invocation fencing is not a physical stop or first-socket-write proof.
- No Git writes, installs, new dependencies or live-system operations. Apply-patch
  edits only; preserve unrelated dirty work using captured 359-path baseline.

### Task 1: Native binding through route lifecycle and gateway

**Owner:** fresh implementer. Root owns Task 2; do not edit its files.

**Files:**
- Create `apps/core/src/tuntun_core/services/providers/privacy_admission.py`.
- Modify `apps/core/src/tuntun_core/services/providers/route_authorization.py`.
- Modify `apps/core/src/tuntun_core/services/providers/gateway.py`.
- Create `tests/integration/providers/test_native_privacy_routes.py` using existing
  `tests.fixtures.provider_routes` and real SQL route helpers where useful.
- Create `tests/unit/providers/test_native_privacy_gateway.py`.

**Interfaces:**
`RoutePrivacyBindingV1(process_epoch, generation, raw_word)` and immutable
`RoutePrivacyPermit(authority, binding)` in the new module; expose
`capture_privacy_permit(authority: PrivacyAuthorityStore | None) -> RoutePrivacyPermit | None`
and `require_privacy_binding(permit, binding) -> None`. The latter requires both
absent or exact equality plus `permit.require_current()`; mismatches use the
stable privacy PermissionError. Optional constructor keyword on route service is
`privacy_authority: PrivacyAuthorityStore | None = None`; consume returns the permit.
Generation and raw word use canonical bounded ASCII decimal strings in the private
binding, preserving full native integers outside RFC8785's safe numeric domain.

- [x] Write a failing native-closed route case before production edits. Start with
  the existing successful SQL route fixture and assert the authority exception:

```python
with pytest.raises(PermissionError, match="route_invalidated:privacy"):
    await service.authorize(request)
```

  Exercise the same real service with an opened store for its positive control.
  Add deterministic hooks in test prerequisites/UoW wrappers for closure or
  close/reopen during subject/consent/commit/context-exit awaits. Check persisted
  envelope binding and deny cross-epoch/unbound consumption.
- [x] Run `.venv/bin/pytest tests/integration/providers/test_native_privacy_routes.py -q --tb=short`;
  distinguish initial missing-interface errors from behavioral RED proof.
- [x] Implement strict native binding/permit. Its freshness rule is:

```python
snapshot = self.authority.state_snapshot()
if (snapshot.closed or snapshot.process_epoch != self.binding.process_epoch
        or str(snapshot.generation) != self.binding.generation
        or str(snapshot.raw_word) != self.binding.raw_word):
    raise PermissionError("route_invalidated:privacy")
```

  Validate exact types at construction; mint only from an open store. Capture at
  service entry; put `permit.binding` or None in the envelope. Recheck before SQL
  insert and after commit/context exit; return outside the async-with statement.
  Consumption additionally compares the stored binding and returns that permit.
- [x] Add behavioral RED tests for gateway send/stream with a real native permit:
  mutate it during accounting or network-start await, parameterizing close-only
  and close/reopen; assert the network/context is never entered and terminal
  cleanup remains recorded. Include open-positive and None-compatible paths.
- [x] Carry permit in `_claim`'s result and into send/open_stream. Require exact
  type for non-None results. Before and after the network-start await invoke
  `permit.require_current()` if present; use existing error terminalization.
  Leave `send_preclaimed` controlled-search call independent/unmodified in policy.
- [x] Run both new suites plus route-once/gateway-ordering/attempt-runner suites;
  Ruff check/format all five paths, strict mypy all three production paths.
- [x] Write `.superpowers/sdd/privacy-provider-admission-task-1-report.md` with
  RED/GREEN commands/results, exact files and limitations. Freeze edits for review.

### Task 2: Actual production composition and regression

**Owner:** root. Test preparation can run alongside Task 1; production edits only
after its interface is implemented and reviewed.

**Files:** `apps/core/src/tuntun_core/bootstrap/container.py` and
`tests/integration/providers/test_gateway_runtime_wiring.py`.

- [x] Add optional exact `privacy_authority` parameter to the private route builder;
  pass through to `RouteAuthorizationService`. At its ProductionContainer call:

```python
privacy_authority=privacy_authority,
```

  Reuse the store created before identity/action-memory composition. Do not change
  default enablement, worker ports, feature registration or installed entrypoints.
- [x] First add production-container RED coverage using enabled synthetic privacy
  component/reconciliation ports. Assert the route authorizer holds the same
  store as `production.privacy_post_response.authority`, and prove valid SQL
  receipt state cannot permit authorization while that store is closed. Reopen
  only through the native verified-owner test method and exercise successful
  issuance, closure-before-consume rejection, and zero network callback.
- [x] Run the production-gateway wiring suite and existing production-container,
  privacy post-response, installed guest PTT and route/gateway suites. Capture
  exact results; no physical provider/device calls are permitted.
- [x] Independent task review, integrated source review, fresh combined covering
  run and changed-source statics. Reuse artifact helper with
  `TUNTUN_ARTIFACT_PREFIX=privacy-provider-admission`, unique review labels.
- [x] Verify preservation, unchanged HEAD and empty index. Update progress/recovery
  with actual results; leave full Phase 1 and privacy GET acceptance open.
