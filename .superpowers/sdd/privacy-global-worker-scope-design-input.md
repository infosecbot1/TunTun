# Actual worker scope plumbing: selected integration contract

2026-09-21. DESIGN ONLY. Read actual worker, tracker, manager/coordinator, budget
adapter, container, existing fixtures and requested design/diagnostic notes.
Only this report changed; no source/test changes, execution diagnostics or tests.

## Decision and exact internal API

Choose an explicit required `scope=` keyword on the FOUR worker transport/budget
calls. No ContextVar, mutable latest-scope slot, scope registry or public BudgetPort
change. Audit/component APIs and durable receipt schemas stay as they are.
New `services/privacy/reconciliation_boundary.py` owns the private immutable scope
and composition boundary. The scope has exact issuer identity, owning event loop,
`observation: PrivacyAuthorityObservation | None`, finite absolute `deadline`, and
`target: PrivacyPostResponseJobRow | PrivacyRecoveryReceipt` (exact object).
`None` means job observation acquisition failed; it cannot yield a drain/proof.
The private constructor requires a module issuance key; copies/foreign issuers fail.

```python
boundary.require_caller_not_producing(requester: asyncio.Task | None) -> None
boundary.issue_scope(*, target, observation, deadline: float) -> PrivacyEffectScope
boundary.require_current(scope: PrivacyEffectScope) -> None
async boundary.drain(scope: PrivacyEffectScope) -> ClosedOperationProof
async boundary.budget_proof(scope: PrivacyEffectScope) -> ClosedGlobalQuiescenceProof

async adapter.reconcile_open_once(job, *, idempotency_key, scope)
async adapter.reconcile_all_open_once(*, authority_generation, idempotency_key, scope)
```

Worker constructor gains required `reconciliation_boundary=`. Its authority must
be the boundary's exact authority; `global_reconcile_once(authority, source)` also
rejects another authority object. The boundary is constructed with the exact shared
authority/tracker/SessionManager/coordinator/Guard/UoW/existing expiry reconciler;
it validates actual composed relationships. Native-unbound installed mode cannot
issue usable scopes/proofs. Tests may inject an explicit boundary test double;
production adapters reject scopes issued by that double or any other boundary.

`issue_scope` validates local shape/target/deadline, but DOES NOT require closed
native state, healthy tracker, empty operations or transport completion. This is
essential for independent job effects. `require_current` checks exact issuer/loop,
unexpired deadline, exact closed observation and tracker health/current authority.
`drain` calls existing `tracker.observe_closed(scope.observation).wait` using that
same deadline; returned proof is immediately revalidated. Each consumer may obtain
its own opaque drain/proof for the SAME captured observation; no shared drain Task
or cross-effect dependency is needed. `budget_proof` additionally binds exact
Guard/UoW/reconciler and the returned operation proof; it never awaits robot ACK.

## Caller preflight and attempt timing

In `process`, before completed-cache shortcut, `_active_claims.add` and creation of
`privacy-owned-processing`, synchronously call `require_caller_not_producing` with
the ORIGINAL current Task. Delegate to existing tracker `_require_not_joining_any`:
exact producer body/retained Future identity and affinity only; no closed-state or
tracker-health prerequisite. This catches an enclosing producer even while OPEN,
including one that would become blocked when native closes during repository work.
It raises `operation_self_join`; no wrappers/effects start. It neither retains nor
joins that caller and needs no new tracker semantics. Do the same before global
effect Task creation, at global entry. Adapter waits retain existing child checks.

Job scope capture occurs in `_run_effects_once`, after `pending_components` returns
and immediately before operation factories are built. Acquire ONE native snapshot;
ordinary acquisition/shape failure becomes `observation=None` for this job attempt
(do not swallow cancellation/SystemExit). Audit/components can still start, whereas
transport/budget reject their unusable scope. A valid OPEN observation is preserved
unchanged and similarly rejected by reconciliation consumers, never refreshed.

Use `asyncio.get_running_loop().time() + self._job_timeout` for that attempt's ONE
deadline. This is the clock domain used by `asyncio.timeout_at` and tracker waits;
the fixture ManualClock's 100.0 lease clock must not be used for this deadline.
For global work retain one entry snapshot, strictly validate exact observation
shape/raw-word decoding and CLOSED, select the cached receipt, then issue the scope
with `loop.time() + self._global_timeout` before factories, without intervening await.
Global OPEN/malformed entry remains denied before effects, as required.

`_start_and_collect` accepts `deadline=` instead of a duration and waits with
`max(0, deadline - loop.time())`. It still attempts to create EVERY independent
operation before collecting; one factory failure cannot skip others. No nested
adapter timeout resets, per-page extension or restart after an await is permitted.
Production durations remain 120s jobs/15s global; coordinator 1s joins and 2s budget
reconciliation remain unchanged. Existing cancellation cleanup may outlive the
deadline, but expired work cannot earn current completion.

## Adapter validation and cancellation lifetime

Both adapters validate exact scope issuer/type/loop and target before side effects.
For job calls require `scope.target is job`, exact row type and existing derived
job/effect key. Scan under CURRENT captured native closure, while receipt job ID,
generation and downstream idempotency identity remain the ORIGINAL durable job's.
Do not compare old job generation numerically with the current native generation;
durable jobs lack epoch. Null-turn and turn-bound jobs both use the all-open sweep.
For global calls scope.target is the worker-selected registered recovery receipt;
generation/key must equal that receipt's derived effect identity, and observation
must match the exact observation stored alongside that registered attempt.

Transport alone invokes/joins existing `sessions.cancel(active.turn_id, "privacy")`
when active, within the remaining attempt time. It then awaits `boundary.drain` and
synchronously verifies no active/blocked coordinator and no unfinished manager
finish/cancel/context-finalizer or coordinator background/tracked/reconciliation
owners. Add narrow synchronous owner-state inspection seams in manager/coordinator;
use exact retained Future identity/base terminal inspection, never Task discovery.
Pending physical owners yield retryable effect failure; no new canceller/recovery.
Budget independently awaits `budget_proof`, then existing ExpiredBudgetReconciler's
new internal all-open method with the same deadline. Failed Reachy acknowledgement
does not forbid healthy producer-drained budget progress.

Scope is an immutable argument strongly held by each operation coroutine and any
SQL callback/proof that still uses it. Worker timeout/cancellation does not delete,
reset or rebind it. `_owned_tasks` continues retaining cancelled-but-live children;
manager's existing shielded cancel owner and noncancelable Reachy adoption persist.
Cancelling budget/drain abandons only that waiter, never tracked producer owners.
Late SQL callbacks keep the old scope, check exact native observation INSIDE each
BEGIN IMMEDIATE callback before SELECT, and follow existing commit-drain ownership.
A late historical commit cannot refresh scope or cause the expired Task to return
a valid completion. No cancelled result is harvested into a later scope.

## Receipt acceptance, retries and finite retained state

For transport/budget job results revalidate scope immediately before scheduling the
corresponding repository marker call. Stale results remain pending; independently
successful audit/component results may still be durably marked. Already committed
job markers remain historical/fenced facts, not current closure proofs. An authority
change during an awaited marker transaction cannot be made atomic by observation;
do not claim it can, erase markers, or add a native lock. Existing repository
complete/lease/claim/retry semantics remain the durable completion authority.

Change `_global_attempts` keys from `(source, epoch, generation)` to
`(source, epoch, generation, raw_word)` and store the receipt with its full exact
observation. Prune other observation entries with existing orphan adoption logic;
bounded sources remain startup/periodic. Retries at unchanged observation reuse
receipt/effect keys and adopted Reachy, but mint a NEW invocation scope/deadline.
Never replace an in-flight child's old scope/deadline with the retry's scope.
Do not cache transport/budget success as sufficient proof on retry; rescan/recheck.
After global result validation and immediately before pop/counters/return, call
`boundary.require_current(scope)` synchronously, with no intervening await. Failure
raises a partial sweep error, credits no count and preserves retryability. Require
the cache entry still be that scope's registered receipt/observation before credit;
a concurrent invocation that already consumed it prevents duplicate credit.
Changed scope invalidates prior success even when generation alone matches. Native
observations are revocable checks; neither this receipt nor a job marker seals native.

## Exact migration sites and required witnesses

- Worker: constructor, `process`, `_run_effects_once`, `_start_and_collect`,
  `global_reconcile_once`, `_global_attempts` key/value handling. Four reconciliation
  calls receive scope; audit/component calls and process wrapper signatures need none.
- Container: move `_build_privacy_post_response_runtime` call below creation of
  TurnCoordinator and SessionManager (currently before both); pass boundary to worker
  and concrete transport/budget adapters. Bind existing Guard/reconciler/UoW/tracker.
- Add concrete transport adapter in privacy service; extend
  `services/budget/privacy_reconciliation.py` with both worker methods, and existing
  budget reconciler with proof-bound all-open entry. Legacy turn-only helper remains
  a legacy API; do not silently use it as the new worker's global proof.
- Worker fixture builders: `tests/unit/privacy/test_post_response_worker_supervisor.py`
  (`worker_with`, EffectPort, MismatchingEffectPort, StaticAuthority and cache assertions);
  `tests/e2e/test_privacy_interrupt.py` (_PrivacyEffectPort/runtime construction);
  `tests/integration/privacy/test_post_response_audit_replay.py` (_SyntheticOtherEffect,
  worker builder); `tests/integration/faults/state_boundary_support.py` (nested effect,
  worker builder; split append alias so audit does not require scope).
- Composition fixtures: `tests/integration/identity/test_production_container_wiring.py`
  (_PrivacyEffectReconciler); `tests/integration/providers/test_gateway_runtime_wiring.py`
  (variadic stubs still accept keyword, but assert intended boundary composition).
  Split AuditPort/_PrivacyAuditAppender forwarding helpers from scoped methods;
  require `scope` for reconciliation fixtures, no permissive default masking misses.
- Add native actual-worker witnesses for original OPEN producer caller rejection,
  old job/current CLOSED and OPEN, unhealthy tracker with independent audit/components,
  exact reopen/reclose/raw mismatch, final stale receipt/counters, shared deadline,
  child scope retention on cancellation/retry, retained physical owners, late SQL
  commit and commit-before-marker retry. Join all gated handles in test cleanup.

All tool reads terminal; no child processes/subagents or other live handles created.
