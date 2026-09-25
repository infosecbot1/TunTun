# Authorized Task 1 — Global Privacy Reconciliation

# Actual Global Privacy Reconciliation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement task-by-task. Implementation remains root-gated; this plan authorizes no execution. User prohibits all Git writes.

**Goal:** Make the actual privacy worker produce observation-bound transport and whole-database budget reconciliation through the composed native producer boundary.

**Architecture:** One composition-owned boundary issues explicit immutable attempt scopes. Transport joins existing cancellation and checks retained owners; budget independently drains producers and invokes the existing Guard/reconciler's finite all-open SQL sweep. The worker revalidates exact scope and registered attempt identity before credit.

**Tech Stack:** Existing Python 3.12, asyncio, native privacy authority, SQLCipher, pytest, Ruff and mypy only.

## Global Constraints

- Follow `docs/superpowers/specs/2026-09-21-global-privacy-reconciliation-design.md`.
- Existing Python 3.12, asyncio, native privacy authority, SQLCipher, pytest, Ruff and mypy only.
- No Git writes, installs, new dependencies, network, browser, listeners, SSH, VPN, Reachy hardware, paid providers, recording, installed databases, Keychain, credentials or commissioning.
- All edits use apply_patch; among the existing 430 dirty paths, change only assigned task overlaps and preserve every other path and all existing baseline artifacts.
- No native/reopen semantics, public BudgetPort, durable receipt schema or database schema changes.
- No production auto-enablement; native-unbound installed mode cannot issue usable scopes/proofs.
- Job effects retain 120 seconds; global effects retain 15 seconds; coordinator joins retain 1 second and budget reconciliation retains 2 seconds.
- Frozen operation_lifetime.py and its prerequisite tests are consumed, not edited by this plan.
- Audit/components remain independently started and retain their existing interfaces.
- Existing observe_closed work is implemented/frozen/task-reviewed; overall connected acceptance is HELD for the unexplained unchanged search cancellation timeout. Root may authorize individual tasks after the separately tracked prerequisite test-cleanup correction freezes. This does not accept the historical timing failure; its risk remains open for final qualification.
- Commands below run from the worktree root using its existing `.venv`; they are future verification instructions, not results. No commits/staging/push/PR steps apply.
- Root captures fresh `.superpowers/sdd/global-privacy-baseline.sha256` after the prerequisite test-cleanup fix freezes using expanded `--untracked-files=all` inventory. 430 was the pre-design count; do not overwrite the existing 426-path manifest or infer a current count from it.

## Ownership and dependency map

All paths below are repository-relative. Tasks 2, 3 and 4 can proceed after Task 1
acceptance with disjoint file ownership; Task 5 waits for all three; root Task 6
connects the graph. A task's reviewer can reject it without accepting neighbors.

| Task | Exclusive source ownership | Exclusive test ownership |
| --- | --- | --- |
| 1 boundary | new services/privacy/reconciliation_boundary.py | new tests/unit/privacy/test_reconciliation_boundary.py; new tests/integration/privacy/global_reconciliation_support.py |
| 2 transport | new services/privacy/transport_reconciliation.py; sessions/manager.py; sessions/turn_coordinator.py | new tests/integration/privacy/test_transport_reconciliation.py |
| 3 accounting | budget/reconciler.py; budget/privacy_reconciliation.py | new tests/integration/budget/test_privacy_all_open_reconciliation.py; tests/integration/budget/test_expiry_reconciliation.py; tests/unit/budget/test_privacy_reconciliation.py |
| 4 worker | workers/privacy_post_response_worker.py | tests/unit/privacy/test_post_response_worker_supervisor.py; tests/e2e/test_privacy_interrupt.py; tests/integration/privacy/test_post_response_audit_replay.py; tests/integration/faults/state_boundary_support.py |
| 5 composition | bootstrap/container.py; packages/testing/src/tuntun_testing/privacy_supervisor_probe.py | tests/integration/identity/test_production_container_wiring.py; tests/integration/providers/test_gateway_runtime_wiring.py |
| 6 root connected gate | no production ownership | new tests/integration/privacy/test_global_reconciliation_runtime.py; new tests/integration/privacy/test_global_reconciliation_sql_lifetime.py |

Source prefixes in the table are `apps/core/src/tuntun_core/`. Do not let Task 6
repair another task's files silently: return a focused defect to the owning task.
Per-task reports/review artifacts use new `global-privacy-task-N-*` names under
`.superpowers/sdd/`; never overwrite existing acceptance/baseline artifacts.


### Task 1: Exact composition boundary, immutable scopes and SQL-safe proof

**Files:** Create `apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py`,
`tests/unit/privacy/test_reconciliation_boundary.py`,
`tests/integration/privacy/global_reconciliation_support.py`.

**Consumes:** Existing `PrivacyOperationTracker.authority`, `_affinity()`,
`_require_not_joining_any(requester)`, `observe_closed(observed) -> ClosedOperationDrain`,
`await drain.wait(*, deadline: float) -> ClosedOperationProof`,
`proof.require_current(*, tracker) -> None`; exact composition fields listed in spec.

**Produces:** All boundary/scope/proof signatures in the spec, including classmethod
`from_production_core(*, core, sessions, coordinator, reconciler)` and the two proof
check methods. No extra native API or duplicate scope registry.

**Test support contract:** `make_native_case(*, factory, clock, catalog,
provider_reviews, budget_evidence, provider_defaults, route_request, reachy) -> NativeCase`
in the new support module synchronously constructs the exact native Core owner
graph independently of ProductionContainer's not-yet-migrated worker constructor.
`NativeCase` exposes `core`, `authority`, `tracker`, `sessions`, `coordinator`,
`reconciler`, `boundary`, and `async aclose() -> None`. It joins exact owned work;
the caller retains factory disposal. It neither acquires a process lease nor starts
lifecycle/listeners. ProductionContainer coverage remains required in Tasks 5–6;
this support graph does not claim arbitrary standalone producer coverage.

```python
authority = PrivacyAuthorityStore(uuid4())
tracker = PrivacyOperationTracker(authority)
authorizer = RouteAuthorizationService(
    factory, PrerequisitesFake(route_request), clock, privacy_authority=authority,
)
core = CoreContainer(
    sqlcipher_uow_factory=factory, clock=clock, route_authorizer=authorizer,
    price_catalog=catalog, provider_reviews=provider_reviews,
    budget_evidence=budget_evidence, provider_defaults=provider_defaults, operations=tracker,
)
reconciler = ExpiredBudgetReconciler(factory, clock, core.budget_guard)
coordinator = TurnCoordinator(
    core.budget_guard, reachy, clock, privacy_authority=authority, operations=tracker,
)
sessions = SessionManager(coordinator)
boundary = PrivacyReconciliationBoundary.from_production_core(
    core=core, sessions=sessions, coordinator=coordinator, reconciler=reconciler,
)
```

Use existing `PrerequisitesFake` from tests/fixtures/provider_routes.py and validated
provider defaults loaded from the repository fixture. No worker/effect fake is
needed for this support boundary, so Tasks 2–4 do not depend on Task 5.

- [ ] Add RED boundary tests using `route_uow_factory` and native authority fixtures.
  Build an admitted producing caller while native is OPEN, then assert:

```python
lease = case.tracker.enter(binding)
try:
    with pytest.raises(RuntimeError, match="operation_self_join"):
        case.boundary.require_caller_not_producing(asyncio.current_task())
finally:
    lease.finish_body()
scope = case.boundary.issue_scope(
    target=job, observation=None,
    deadline=asyncio.get_running_loop().time() + 1.0,
)
with pytest.raises((RuntimeError, PermissionError)):
    await case.boundary.drain(scope)
```

  Test None/OPEN scope issuance succeeds without health/drain prerequisites; actual
  consumption fails. Gate a suspended body and retained child, close native, then
  prove budget_proof cannot return before both finish. Reject foreign core Guard,
  UoW, coordinator, authority, boundary, copied scope, bool/nonfinite deadlines,
  malformed decoded observation, unbound tracker and expired empty-registry scope.
  Reopen/reclose between wait and proof use; verify old scope fails even if closed.
- [ ] Run `.venv/bin/pytest -q tests/unit/privacy/test_reconciliation_boundary.py`.
  RED must show missing boundary API or intended behavioral assertion, not fixture
  setup/import-path mistakes; record the first production absence failure.
- [ ] Implement private construction/identity and exact object graph validation.
  Scope/proof use immutable slots plus an original-object seal (`_identity is self`)
  so copying cannot create another accepted issued object. `from_production_core`
  checks the spec identity table and exact concrete types; imports Core locally.
  Scope issuance uses tracker affinity and current loop, but not tracker health.
  Reuse existing `_require_exact_closed_observation(authority, observation)` for
  native equality without editing operation_lifetime.py. It does not independently
  decode raw shape, so add boundary-local shape validation before use:

```python
if type(observation) is not PrivacyAuthorityObservation:
    raise TypeError("privacy_effect_observation_invalid")
if type(observation.process_epoch) is not UUID or type(observation.closed) is not bool:
    raise TypeError("privacy_effect_observation_invalid")
if type(observation.generation) is not int or type(observation.raw_word) is not int:
    raise TypeError("privacy_effect_observation_invalid")
closed, exhausted, generation = decode_word(observation.raw_word)
if generation < 1 or generation != observation.generation or closed is not observation.closed:
    raise ValueError("privacy_effect_observation_invalid")
if exhausted and (not closed or generation != GENERATION_MAX):
    raise ValueError("privacy_effect_observation_invalid")
```

  `decode_word`, `GENERATION_MAX` come from existing tuntun_privacy_atomic. Permit
  None only for job scope. Shape validation allows valid OPEN job observations;
  consumption/global entry separately requires CLOSED.
- [ ] Implement the drain sequence exactly:

```python
async def drain(self, scope: PrivacyEffectScope) -> ClosedOperationProof:
    self.require_current(scope)
    proof = await self._tracker.observe_closed(scope.observation).wait(
        deadline=scope.deadline,
    )
    self.require_current(scope)
    proof.require_current(tracker=self._tracker)
    return proof
```

  `budget_proof` wraps this exact proof and exact owner identities. Its on-loop
  check validates scope/current operation proof before and after identity checks.
  SQL-only `require_native_current` calls exact observation validator on its stored
  authority/observation and performs no tracker/loop access. Explicitly check
  deadline in boundary even for immediately empty registry (tracker's immediate
  proof path alone does not reject an expired deadline).
- [ ] GREEN: rerun the focused command; then
  `.venv/bin/pytest -q tests/unit/privacy/test_closed_operation_observation.py tests/unit/privacy/test_operation_lifetime.py`.
  Run Ruff on the three owned files and strict mypy on the new boundary module.
  Independent reviewer checks original caller, copied/foreign proof denial,
  whole-DB provenance and SQL-thread behavior. Release no downstream task before
  review issues are resolved.


## Controller authorization and report contract

Root authorizes only this Task 1 implementation after the prerequisite test correction froze and independently passed review. The historical connected search timing risk remains open and is not a Task 1 acceptance claim. Use the existing isolated worktree; do not change Git state or install dependencies. No other task implementation is authorized to you.

Use TDD with actual missing-API failures at test invocation, not collection mistakes. Own only the three new files above and `.superpowers/sdd/global-privacy-task-1-report.md`. Use apply_patch for edits. Preserve every baseline path. Do not run tools against live systems.

Report exact RED/GREEN commands, relevant outputs and expected failure explanation, first-green controls honestly, covering tests, Ruff/format/strict-mypy results, final hashes, self-review concerns and live/terminal process status. Return concise DONE/DONE_WITH_CONCERNS/BLOCKED/NEEDS_CONTEXT plus report path, no commits. Freeze files before reporting; request controller help for any required ownership expansion.

