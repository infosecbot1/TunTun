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
acceptance with disjoint file ownership. Task 5 source work may overlap the remaining
Task 3/4 test and review work once Task 2 is accepted and their specified interfaces
exist; its acceptance still waits for all three. Root Task 6 connects the accepted
graph. A task's reviewer can reject it without accepting neighbors.

Root sequencing adjustment, 2026-09-21: the user preauthorizes small internal
design decisions and requests maximum useful parallelism. The four Task 5 files
are disjoint from Tasks 3/4, and their required constructor/method contracts are
already implemented. This overlap changes no interface, feature, safety rule,
timeout, authority or acceptance gate. Implementers must coordinate interface
corrections; root does not accept Task 5 or start Task 6 against unreviewed owners.

| Task | Exclusive source ownership | Exclusive test ownership |
| --- | --- | --- |
| 1 boundary | new services/privacy/reconciliation_boundary.py | new tests/unit/privacy/test_reconciliation_boundary.py; new tests/integration/privacy/global_reconciliation_support.py |
| 2 transport | new services/privacy/transport_reconciliation.py; sessions/manager.py; sessions/turn_coordinator.py | new tests/integration/privacy/test_transport_reconciliation.py |
| 3 accounting | budget/reconciler.py; budget/privacy_reconciliation.py | new tests/integration/budget/test_privacy_all_open_reconciliation.py; tests/integration/budget/test_expiry_reconciliation.py; tests/unit/budget/test_privacy_reconciliation.py |
| 4 worker | workers/privacy_post_response_worker.py | tests/unit/privacy/test_post_response_worker_supervisor.py; tests/e2e/test_privacy_interrupt.py; tests/integration/privacy/test_post_response_audit_replay.py; tests/integration/faults/state_boundary_support.py; new tests/fixtures/privacy_worker_boundary.py |
| 5 composition | bootstrap/container.py; packages/testing/src/tuntun_testing/privacy_supervisor_probe.py | tests/integration/identity/test_production_container_wiring.py; tests/integration/providers/test_gateway_runtime_wiring.py |
| 6 root connected gate | no production ownership | new tests/integration/privacy/test_global_reconciliation_runtime.py; new tests/integration/privacy/test_global_reconciliation_sql_lifetime.py; new tests/integration/search/test_search_timeout_ownership.py |

Source prefixes in the table are `apps/core/src/tuntun_core/`. Do not let Task 6
repair another task's files silently: return a focused defect to the owning task.
Per-task reports/review artifacts use new `global-privacy-task-N-*` names under
`.superpowers/sdd/`; never overwrite existing acceptance/baseline artifacts.

Root review sequencing adjustment, 2026-09-21: once Tasks1–5 and disjoint Task6
SQL/timeout partitions are frozen and individually reviewed, the final reviewer
may inspect those immutable files while the remaining runtime-test-only review
fix finishes. The same final reviewer must also inspect that final runtime diff
and the fresh connected evidence before issuing any whole-increment verdict.
Any subsequent change to an inspected file requires a new diff and review.
This overlap changes no acceptance criterion, ownership, deadline or authority.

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

- [x] Add RED boundary tests using `route_uow_factory` and native authority fixtures.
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
- [x] Run `.venv/bin/pytest -q tests/unit/privacy/test_reconciliation_boundary.py`.
  RED must show missing boundary API or intended behavioral assertion, not fixture
  setup/import-path mistakes; record the first production absence failure.
- [x] Implement private construction/identity and exact object graph validation.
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
- [x] Implement the drain sequence exactly:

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
- [x] GREEN: rerun the focused command; then
  `.venv/bin/pytest -q tests/unit/privacy/test_closed_operation_observation.py tests/unit/privacy/test_operation_lifetime.py`.
  Run Ruff on the three owned files and strict mypy on the new boundary module.
  Independent reviewer checks original caller, copied/foreign proof denial,
  whole-DB provenance and SQL-thread behavior. Release no downstream task before
  review issues are resolved.

### Task 2: Actual transport cleanup and retained-owner quiescence

**Files:** Create `apps/core/src/tuntun_core/services/privacy/transport_reconciliation.py`
and `tests/integration/privacy/test_transport_reconciliation.py`; modify
`apps/core/src/tuntun_core/services/sessions/manager.py` and
`apps/core/src/tuntun_core/services/sessions/turn_coordinator.py` only.

**Consumes:** Task 1 exact `boundary.issue_scope`, `require_current`, `drain`,
boundary-bound manager/coordinator; existing `sessions.active`,
`await sessions.cancel(turn_id, "privacy")`; existing receipt/key helpers.
**Produces:** `PrivacyTransportReconciliationAdapter(boundary)` with the two
required-scoped methods in spec, and the two `require_closed_cleanup_idle(observed)`
synchronous owner seams. Downstream IDs are `uuid5(target_id, idempotency_key)`;
target_id is job.job_id or recovery receipt.receipt_id. Use existing receipt
constructors/validators; global effect receipt carries target receipt UUID.

- [x] Add RED real-owner tests: no-active but retained lexical body; no-active but
  old cancellation-resistant Reachy attempt in coordinator._background; concurrent
  manager finish finalizer/context lease; SAFETY_BLOCKED; live reconciliation owner;
  misleading Task subclass `.done()`; foreign scope/wrong exact job/key before
  cancel; cancellation of adapter waiter leaves real manager cancel owner live.
  Actual cancellation must unblock controlled search/PTT through existing edges;
  unregistered lexical owner stays pending until its own release gate.

```python
proof = await case.boundary.drain(scope)
proof.require_current(tracker=case.tracker)
assert case.sessions.active is None
assert not asyncio.Future.done(old_reachy_attempt)
with pytest.raises(RuntimeError, match="privacy_transport_cleanup_pending"):
    case.sessions.require_closed_cleanup_idle(scope.observation)
release_old_attempt.set()
await old_reachy_attempt
case.sessions.require_closed_cleanup_idle(scope.observation)
```

- [x] Run `.venv/bin/pytest -q tests/integration/privacy/test_transport_reconciliation.py`.
  RED requires missing concrete adapter/seam or erroneous early completion.
- [x] Add owner seams with observation checks before and after inspection:

```python
live = any(not asyncio.Future.done(task) for task in self._background)
live |= any(not asyncio.Future.done(task) for tasks in self._tasks.values() for task in tasks)
live |= any(not asyncio.Future.done(task) for task in self._cancelling.values())
live |= any(not asyncio.Future.done(task) for tasks in self._reconciliation_tasks.values()
            for task in tasks)
if live or self._active is not None or self._state is not CoordinatorState.IDLE:
    raise RuntimeError("privacy_transport_cleanup_pending")
```

  Also reject restart-required/blocked state. Manager checks actual retained
  `_operations` by base Future.done, `_context_leases` values, `_ending_turns`,
  `_ending_context_sessions`, active and delegates to its exact coordinator.
  Empty dict entries/terminal tasks alone must not cause perpetual denial.
- [x] Add scoped receipt validation before side effects, then:

```python
self._boundary.require_current(scope)
async with asyncio.timeout_at(scope.deadline):
    active = self._boundary._sessions.active
    if active is not None:
        await self._boundary._sessions.cancel(active.turn_id, "privacy")
        self._boundary.require_current(scope)
    await self._boundary.drain(scope)
self._boundary.require_current(scope)
self._boundary._sessions.require_closed_cleanup_idle(scope.observation)
self._boundary.require_current(scope)
```

  Construct receipt only after these checks; do not cache success or add owner
  discovery/cancellation/recovery. Retain manager's shielding semantics.
- [x] GREEN focused tests, then
  `.venv/bin/pytest -q tests/integration/test_turn_cancellation.py tests/integration/test_provider_operation_drain.py tests/integration/test_ptt_execution_lifetime.py`.
  Ruff owned files; independent reviewer verifies no-active is insufficient and
  no Reachy/background/task handles escaped cleanup.

### Task 3: Proof-bound all-open SQL and concrete budget adapter

**Files:** Modify `apps/core/src/tuntun_core/services/budget/reconciler.py`,
`apps/core/src/tuntun_core/services/budget/privacy_reconciliation.py`,
`tests/integration/budget/test_expiry_reconciliation.py`; create
`tests/integration/budget/test_privacy_all_open_reconciliation.py`.
Modify confirmed existing legacy adapter tests
`tests/unit/budget/test_privacy_reconciliation.py` to preserve old constructor and
claim helper behavior while covering required configuration on the new methods.

**Consumes:** Task 1 `await boundary.budget_proof(scope)`,
`quiescence.require_current(reconciler=self)`, `require_native_current`,
`quiescence.scope.deadline`; existing Guard `_release_unsent_locked`,
`_settle_locked`, `_freeze_evidence_quarantine(request, now, reason)`;
`BudgetTurnBindingV1`, `parse_contract_json`, `BudgetEvidenceQuarantined`,
`ReconciliationEvidenceQuarantined`; existing UoW.run_sync/commit ownership.
**Produces:** `BudgetAllOpenCompletion(quiescence, selected, released, settled,
remaining_open)`, `ExpiredBudgetReconciler.reconcile_all_open(*, quiescence, deadline)`
and both scoped adapter methods. Existing positional budget constructor/legacy
`reconcile_privacy_budget(claim)` remains supported; the optional new pair must
either both be absent or both exact-bound and present. New entrypoints require it.

- [x] Add RED SQL tests against temporary migrated SQLCipher and real Guard.
  Use actual Guard.reserve and existing `production_provider_gateway_case` evidence
  setup, not handcrafted pricing that bypasses Guard. Matrix: unexpired multiple
  turns, null-turn job, older job/current native closure, not_claimed/no-call,
  claim_begun/started/no-usage, marked_sent/network_invocation_starting ambiguity,
  authenticated success, overage/quarantine, three pages at batch_size=1, repeat
  and zero rows. Assert one ledger per settled reservation, zero for releases,
  preserved mappings, and original job receipt identity.

```python
result = await case.reconciler.reconcile_all_open(
    quiescence=proof, deadline=proof.scope.deadline,
)
assert result.quiescence is proof
assert (result.selected, result.released, result.settled, result.remaining_open) == (3, 2, 1, 0)
second = await case.reconciler.reconcile_all_open(
    quiescence=proof, deadline=proof.scope.deadline,
)
assert (second.selected, second.remaining_open) == (0, 0)
assert await ledger_counts(factory) == {sent_id: 1}
```

  `ledger_counts(factory)` is a local test helper performing a real checked read
  `SELECT reservation_id,COUNT(*) FROM cost_ledger GROUP BY reservation_id` through
  `async with factory() as uow`, `await uow.run_sync(read)` and rollback;
  no new shared production helper is needed.
- [x] Run `.venv/bin/pytest -q tests/integration/budget/test_privacy_all_open_reconciliation.py`.
  RED should show missing reconcile_all_open/worker adapter API or open rows left.
- [x] Factor existing `_reconcile_batch` row dispatch into private
  `_reconcile_rows_locked(db, rows, now) -> tuple[int, int]` returning release/settle
  counts. Both old selector and new selector supply the same existing six evidence
  columns. Existing evidence error/overflow conversion and rollback-then-freeze
  behavior remain unchanged; new mapping validation occurs before any row dispatch.
- [x] Add checked snapshot/page/final SQL callbacks. Exact SQL selection forms:

```python
quiescence.require_native_current()
count, high_water = db.exec_driver_sql(
    "SELECT COUNT(*),MAX(id) FROM budget_reservations WHERE state IN ('reserved','sent')"
).one()
rows = db.exec_driver_sql(
    "SELECT id,request_id,attempt_id,state,outcome,gateway_ordering_version,transport_phase "
    "FROM budget_reservations WHERE state IN ('reserved','sent') "
    "AND id>? AND id<=? ORDER BY id LIMIT ?", (cursor, high_water, self._batch_size),
).fetchall()
```

  These columns were checked against foundation_0001.py and existing reconciler.py:
  reservations have id/request_id/attempt_id/state/outcome/gateway_ordering_version/
  transport_phase; BudgetTurnBindingV1 has household_id/turn_id/request_id/attempt_id.
  Snapshot and page are separate callbacks/transactions; each begins with its own
  native check. For every row validate exact canonical UUID strings and load:

```python
mapping = db.exec_driver_sql(
    "SELECT value_json FROM runtime_settings WHERE key=?",
    (f"budget.turn.{reservation_id}",),
).fetchone()
binding = parse_contract_json(
    BudgetTurnBindingV1, mapping[0].encode("utf-8", errors="strict"),
    max_bytes=1_024, require_canonical=True,
)
if binding.request_id != UUID(request_id) or binding.attempt_id != UUID(attempt_id):
    raise ReconciliationEvidenceQuarantined(
        BudgetSettlementRequest(reservation_id=UUID(reservation_id), attempt_id=UUID(attempt_id)),
        "reservation_turn_binding_corrupt",
    )
```

  Missing/non-text/corrupt mapping converts to the same error for that selected
  reservation. No JSON extraction before bounded parse. Validate all page mappings
  before dispatching rows. Existing quarantine catch runs only AFTER rollback and
  freezes the reservation's actual month. Do not relabel ordinary transport shape
  errors as authenticated usage failures.
- [x] Bound orchestration with `asyncio.timeout_at(deadline)`, finite exact deadline
  equality and exact-int batch size 1..1000. After snapshot use
  `page_limit = (count + self._batch_size - 1) // self._batch_size + 1`.
  Reject nonprogress, over-budget page count or selected total above N. Check proof
  after every await; check native inside each snapshot/page/final-absence callback
  before its reservation SELECT and after mutations,
  before commit, then proof after actual commit. A deadline expires completion even
  if cancellation-safe UoW cleanup runs longer. The held BEGIN IMMEDIATE writer
  lock covers mapping reads and existing Guard accounting reads/mutations; no
  proxy wrapping or changes to every internal Guard query are required.
- [x] Finish with a separate checked transaction:

```python
quiescence.require_native_current()
remaining = db.exec_driver_sql(
    "SELECT COUNT(*) FROM budget_reservations WHERE state IN ('reserved','sent')"
).scalar_one()
if remaining != 0:
    raise RuntimeError("privacy_budget_open_reservations_remain")
quiescence.require_native_current()
```

  Await commit and recheck proof before completion; no cursor/high-water filter
  appears in this final query. N=0 cannot return before it.
- [x] Add adapter exact target/key/generation validation before drain; both job
  variants call the same all-open method. Require completion.quiescence is proof,
  exact completion type and remaining_open == 0, recheck boundary, then use stable
  `uuid5(target_id, idempotency_key)` downstream identity. No transport dependency.
- [x] GREEN with malformed/missing/mismatched/oversized/noncanonical mapping and
  other-turn tests; final unexpected open row; wrong Guard/factory/issuer; concurrent
  expiry; unchanged expiry/restart tests. Run
  `.venv/bin/pytest -q tests/integration/budget/test_privacy_all_open_reconciliation.py tests/integration/budget/test_expiry_reconciliation.py tests/unit/budget/test_privacy_reconciliation.py`.
  Ruff/mypy owned production modules. Independent accounting reviewer checks SQL
  ordering, mappings, whole-DB scope, ledger counts and no stale completion.

### Task 4: Actual worker scope plumbing, independent effects and final credit

**Files:** Modify `apps/core/src/tuntun_core/workers/privacy_post_response_worker.py`,
`tests/unit/privacy/test_post_response_worker_supervisor.py`,
`tests/e2e/test_privacy_interrupt.py`,
`tests/integration/privacy/test_post_response_audit_replay.py`,
`tests/integration/faults/state_boundary_support.py`. Create
`tests/fixtures/privacy_worker_boundary.py` for shared worker-only fixture scope
validation (root-authorized review correction; no production boundary claim).

**Consumes:** Task 1 boundary methods; Task 2/3 scoped method contracts (explicit
worker test doubles may implement these without production adapter construction).
**Produces:** required worker constructor `reconciliation_boundary=`,
`_start_and_collect(operations, *, deadline: float, noncancelable=frozenset(), drain_cancelled=frozenset(),
preserve_noncancelable=None)` retaining its existing typed return and existing
callback type; `_GlobalPrivacyAttempt(receipt: PrivacyRecoveryReceipt,
observation: PrivacyAuthorityObservation)` and four-part cache keys.
No process/global public wrapper signature change.

- [x] First add RED genuine behavioral tests to existing supervisor tests for a
  native gate reopening/reclosing after effects start and for duplicate concurrent
  global invocation credit. Before signature migration these fail because worker
  returns success/counts under stale scope. Assert final count zero and retry entry
  retained for stale native; duplicate invocation yields only one credited return.
- [x] Run `.venv/bin/pytest -q tests/unit/privacy/test_post_response_worker_supervisor.py -k 'global and (stale or concurrent)'`
  with exact added test names recorded in report; ensure tests are collected.
- [x] Require boundary and authority identity in constructor; prepend preflight
  to process before all cache/claim/wrapper work and to global entry before effects.
  Capture job observation after pending_components; ordinary shape/acquisition
  errors become None. Do not catch BaseException. Snapshot once, never recapture
  newer native closure after a failed observation.

```python
deadline = asyncio.get_running_loop().time() + self._job_timeout
scope = self._reconciliation_boundary.issue_scope(
    target=job, observation=observation, deadline=deadline,
)
operations["budget"] = lambda: self._budget.reconcile_open_once(
    job, idempotency_key=privacy_effect_idempotency_key(job.job_id, "budget"), scope=scope,
)
```

  Repeat required keyword for transport and both global calls. All factories start
  even if scope is unusable or another factory raises. Keep audit/components APIs.
- [x] Replace duration collection with keyword deadline and remaining loop time:

```python
done, pending = await asyncio.wait(
    set(tasks.values()),
    timeout=max(0.0, deadline - asyncio.get_running_loop().time()),
)
```

  Preserve `_owned_tasks`, cancellation handling, adopted Reachy, heartbeat and
  repository cleanup ownership. Before scheduling a transport/budget marker call,
  call `boundary.require_current(scope)` in that effect's try block. Other effect
  markers must still be attempted when it fails.
- [x] Store exact observation/receipt attempt values; prune stale full observations
  with orphan adoption. Derive keys `(source, epoch, generation, raw_word)`. Validate
  exact global closed observation and authority identity before creating receipt;
  scope deadline is one loop-time + global timeout before factories. Final credit:

```python
try:
    if self._global_attempts.get(attempt_key) is not attempt:
        raise RuntimeError("privacy_global_attempt_consumed")
    if attempt.receipt is not scope.target or attempt.observation != scope.observation:
        raise RuntimeError("privacy_global_attempt_scope_mismatch")
    self._reconciliation_boundary.require_current(scope)
except (RuntimeError, PermissionError, TimeoutError, TypeError, ValueError) as error:
    raise PrivacyEffectBatchError("privacy_global_sweep_partial:scope") from error
self._global_attempts.pop(attempt_key)
self.global_sweep_count += 1
if source == "startup_recovery":
    self.startup_global_sweep_count += 1
return receipt
```

  No await in this final block. Retries mint new scope while preserving old task
  scope and receipt key, with no transport/budget success cache.
- [x] Migrate all four worker fixture builders and every direct collection test.
  `EffectPort`, `MismatchingEffectPort`, `_PrivacyEffectPort`, `_SyntheticOtherEffect`
  and state-boundary nested effect methods require `scope` keyword. Split AuditPort
  and aliases into scope-free shared receipt helpers; do not pass fake None scopes
  through a now-required adapter. StaticAuthority returns exact
  PrivacyAuthorityObservation with valid raw bits. Test-only boundary explicitly
  checks selected scope without claiming database coverage; it is not accepted by
  concrete adapters. Cache assertions use `.receipt` on attempt values.
- [x] Add tests for producing original caller while OPEN (including completed-cache
  shortcut), snapshot exception/OPEN/unhealthy tracker with independent audit and
  component marks, old job/new epoch, malformed raw state, foreign authority,
  ManualClock=100 vs actual loop deadline, timeout child retaining original scope,
  retry fresh scope with same effect IDs, final no-await stale check and marker
  transaction historical limitation. Join all gate owners in finally.
- [x] GREEN:
  `.venv/bin/pytest -q tests/unit/privacy/test_post_response_worker_supervisor.py tests/e2e/test_privacy_interrupt.py tests/integration/privacy/test_post_response_audit_replay.py`.
  Production-backed fault scenarios wait for Task 5's builder migration; Task 4
  verifies state_boundary_support through its worker-only scenarios.
  Ruff owned files; independent reviewer checks all four scope call sites and that
  audit independence isn't hidden by a permissive default fixture argument.

### Task 5: Production composition and every build/probe migration

**Files:** Modify `apps/core/src/tuntun_core/bootstrap/container.py`,
`packages/testing/src/tuntun_testing/privacy_supervisor_probe.py`,
`tests/integration/identity/test_production_container_wiring.py`,
`tests/integration/providers/test_gateway_runtime_wiring.py`.

**Consumes:** Existing `core`, `reconciler`, `turn_coordinator`, `session_manager`;
Task 1 boundary factory, Task 2 concrete transport, Task 3 concrete budget, Task 4
required worker boundary. **Produces:** native-enabled runtime constructed with
those exact objects; disabled behavior unchanged; no prebuilt transport/budget
override arguments in build or its helper. Components/audit injection remains.

- [x] Add RED native-enabled production wiring assertion with temporary factory:

```python
worker = container.privacy_post_response.worker
boundary = worker._reconciliation_boundary
assert type(worker._transport) is PrivacyTransportReconciliationAdapter
assert type(worker._budget) is PrivacyBudgetReconciliationAdapter
assert worker._transport._boundary is boundary
assert worker._budget._reconciliation_boundary is boundary
assert boundary._tracker is container.core.operations
assert boundary._guard is container.core.budget_guard
assert boundary._uow_factory is container.core.sqlcipher_uow_factory
assert boundary._reconciler is worker._budget._reconciler
assert boundary._sessions._coordinator is boundary._coordinator
```

  Native disabled cannot issue proof. Foreign pair construction fails. Real worker
  global call with zero rows actually enters SQL through this shared factory.
- [x] Run `.venv/bin/pytest -q tests/integration/identity/test_production_container_wiring.py -k privacy`.
  RED is old missing/default concrete composition, not unrelated live setup.
- [x] Remove `privacy_transport_reconciler`/`privacy_budget_reconciler` from internal
  build and helper signatures and missing-adapter list. Move helper call below
  `session_manager = SessionManager(turn_coordinator)` and pass exact owners:

```python
boundary = PrivacyReconciliationBoundary.from_production_core(
    core=core, sessions=session_manager, coordinator=turn_coordinator, reconciler=reconciler,
)
transport = PrivacyTransportReconciliationAdapter(boundary)
budget = PrivacyBudgetReconciliationAdapter(
    core.budget_guard, reconciliation_boundary=boundary, reconciler=reconciler,
)
```

  Disabled helper returns None before boundary construction. Worker receives these
  concrete adapters and required boundary. Keep one existing expiry reconciler;
  do not create a second reconciler/Guard. Runtime helper now accepts `core`,
  `sessions`, `coordinator`, `reconciler` with the concrete types above.
- [x] Remove build override arguments at exactly the two wiring fixture files and
  packages/testing privacy_supervisor_probe. Probe still injects synthetic audit
  and component/Reachy boundaries but now exercises real transport/budget. Remove
  only obsolete transport/budget probe branches; preserve unrelated audit behavior.
  Update missing-adapter tests to require components/audit, not the removed inputs.
  Variadic provider fixture stubs must no longer mask actual scoped wiring.
- [x] Verify source migration with
  `rg -n 'privacy_transport_reconciler|privacy_budget_reconciler' apps tests packages scripts`.
  Expected: no live callers/definitions (documentation references may remain).
  Run `.venv/bin/pytest -q tests/integration/identity/test_production_container_wiring.py tests/integration/providers/test_gateway_runtime_wiring.py tests/integration/faults/test_scenario_gate.py`.
  Synthetic tests only; do not execute external commissioning/probe programs.
  Ruff/mypy changed production modules; independent reviewer verifies the complete
  graph and unchanged disabled/native authority policy.

### Task 6: Root connected runtime/SQL lifetime gate and independent review

**Files:** Create `tests/integration/privacy/test_global_reconciliation_runtime.py`
and `tests/integration/privacy/test_global_reconciliation_sql_lifetime.py`.
Also create `tests/integration/search/test_search_timeout_ownership.py` for the
bounded historical-timeout containment witness specified below; no existing
producer/prerequisite source or tests may be changed.
**Consumes:** Accepted Tasks 1–5; actual worker/concrete adapters/native owner graph;
existing migrated SQLCipher factory, Guard, repository and commit gate pattern from
`tests/integration/budget/test_closed_operation_sql_drain.py` and
`tests/integration/budget/test_provider_operation_budget_drain.py`.
**Produces:** connected proof of spec requirements plus root verification and
independent review reports; no new runtime seam/public API.

- [x] Add RED connected assertions before claiming root acceptance. Each test must
  prove the intended gate is reached with Events, then release it in finally and
  await all exact retained handles. Do not use arbitrary sleeps as race evidence.
  Use actual `PrivacyPostResponseJobRepository` claims/markers and real audit
  adapter where its replay behavior is asserted.

| Witness | Controlled interleaving | Required durable/worker outcome |
| --- | --- | --- |
| Independence | actual coordinator Reachy stop/ACK fails and coordinator remains blocked; operations healthy/empty | budget settles real row, audit marks; transport remains pending; component ACK failure alone does not imply transport failure |
| Coverage fault | tracker sticky fault with empty entries | no budget SQL/marker; audit/components still progress |
| Fresh producer before lock | hold writer; reopen and commit fresh reserve before scan acquires lock | native check denies SELECT; fresh row untouched |
| Reopen during page commit | select old rows in BEGIN IMMEDIATE; reopen; fresh producer waits | old historical commit allowed; no success; fresh row excluded |
| Between pages | commit page 1, reopen/reclose before page 2 | page 2 denied, no final receipt or counters |
| Late producer commit | gated actual Guard.reserve/SQL commit with enclosing operation cancelled | drain cannot finish until actual SQL and retained cleanup terminate |
| Late reconciliation commit | cancel effect/worker while commit executor is gated | `_owned_tasks` remains live; old scope retained; no success after release |
| Marker failure | real all-open commit succeeds, repository marker transaction fails | reclaimed original job rescans; same downstream ID; at most one ledger row |
| Final stale scope | all adapters finish; final authority validation observes changed word | global counters unchanged and cache retryable |
| Concurrent same attempt | two global calls await one gated receipt identity | one credits; second partial failure; no duplicate increment |
| Physical orphan | no active turn, old Reachy/background owner still nonterminal | producer proof can pass, transport cannot |

  Additional coverage must hold real provider/Qwen runner, controlled-search pending
  handoff and PTT retained-close descendant before reserve/SQL completion; proof
  cannot certify a producer missing from the actual tracker. Reuse existing real
  path fixtures; do not replace the tracked producer with a single fake Future and
  call that complete coverage. Concurrent expiry/identity terminal settlement must
  leave ledger uniqueness and final absence intact.

  Root clarification2026-09-21: the independent timing qualification identifies
  one missing connected safety-containment witness. In the third new test module,
  reuse the real receipt/LangGraph harness and hold actual cleanup SQL through
  the unchanged1.0s join. Assert retained descendant/SQL ownership, blocked
  admission/results and no coordinator budget scan after timeout; release/join
  exact owners, observe required closes, and verify SQL shutdown/explicit recovery
  semantics. This test-only ownership expansion is a small internal verification
  decision, not a timeout or acceptance relaxation. A passing witness can bound
  safety containment but cannot establish the original natural cause, frequency,
  reliable1s availability or fullPhase1/home acceptance. Root and final reviewer
  must separately evaluate the historical hold with its unresolved facts.
- [x] Run each new node before its owning correction and record intended RED. If
  accepted tasks already satisfy it, record first-run GREEN honestly; do not create
  artificial production regressions. Root returns genuine defects to task owner,
  then reruns the exact failing witness to GREEN before the connected batch.
- [x] Run connected gate:

```sh
.venv/bin/pytest -q tests/unit/privacy/test_reconciliation_boundary.py tests/integration/privacy/test_transport_reconciliation.py tests/integration/budget/test_privacy_all_open_reconciliation.py tests/unit/privacy/test_post_response_worker_supervisor.py tests/integration/privacy/test_global_reconciliation_runtime.py tests/integration/privacy/test_global_reconciliation_sql_lifetime.py tests/integration/search/test_search_timeout_ownership.py tests/integration/privacy/test_post_response_audit_replay.py tests/integration/identity/test_production_container_wiring.py tests/integration/providers/test_gateway_runtime_wiring.py tests/e2e/test_privacy_interrupt.py tests/integration/faults/test_scenario_gate.py --junitxml=.superpowers/sdd/global-privacy-connected-gate.xml
```

- [x] Run prerequisite/producer/accounting regressions while tracking the held
  historical search timeout separately; final qualification still requires root
  evidence sufficient to explain or bound that risk, not an invented past trace:

```sh
.venv/bin/pytest -q tests/unit/privacy/test_closed_operation_observation.py tests/unit/privacy/test_operation_lifetime.py tests/integration/search/test_search_operation_handoff.py tests/integration/search/test_search_operation_engine_handoff.py tests/integration/search/test_search_operation_budget_drain.py tests/integration/test_ptt_execution_lifetime.py tests/integration/budget/test_closed_operation_sql_drain.py tests/integration/budget/test_provider_operation_budget_drain.py tests/integration/budget/test_turn_cancellation_drain.py tests/integration/budget/test_expiry_reconciliation.py --junitxml=.superpowers/sdd/global-privacy-producer-regressions.xml
```

- [x] Independently review the actual diff and connected evidence, not reports
  alone: scope issuance provenance, original caller, clock domain, observation
  shape/epoch/raw word, factory/Guard identity, native-inside-SQL ordering, final
  unfiltered absence, quarantine/ledger semantics, cancellation ownership, final
  cache identity, production callers and every fixture. Ruff check/format-check all
  changed Python files and strict mypy changed production modules using existing
  repository settings. Do not overwrite baseline artifacts or broaden diagnostics
  into live systems. Record command exits and cleanup evidence.
- [x] Root issues acceptance only after independent findings resolved and all
  connected tests pass. Report this bounded feature's status; do not equate it with
  full Phase 1 completion or silently lift unrelated acceptance holds.

## Spec coverage and design self-review

Scope/proof/whole-DB composition: Tasks 1 and 5. Physical cleanup: Task 2.
All-open accounting/quarantine/keyset/final absence: Task 3. Original caller,
independence/deadline/cache/markers: Task 4. All callers/probe: Task 5. Actual worker,
late SQL, retained producer owners, retry and final current proof: Task 6.

The selected design supersedes older unscoped/ContextVar notes. Root selected
removal of impossible-to-prebind internal build overrides. No new policy decision
is deferred to an implementer. Execution requires root task authorization after
the separate cleanup fix freezes; it does not require retroactively tracing an
unrecorded historical delay before independent engineering. Overall acceptance
and original search-timing risk remain held/open until sufficient root evidence.
No repeat user approval of small internal design choices is required.
