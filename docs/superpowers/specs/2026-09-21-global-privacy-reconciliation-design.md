# Actual Global Privacy Reconciliation Design

2026-09-21. Selected design; implementation is root-gated. This document does not
accept the preceding closed-operation observation task or complete Phase 1.
`operation_lifetime.observe_closed` is implemented, frozen and task-reviewed;
root acceptance remains HELD for an unexplained unchanged search cancellation
timeout. Root is diagnosing that prerequisite independently.

## Objective and authority

Connect the actual `PrivacyPostResponseWorker` to concrete transport cleanup and
reservation-driven all-open accounting in native-enabled `ProductionContainer`.
A successful global receipt must describe the same exact native observation at
capture, operation drain, every reservation-selection transaction, adapter return and final worker
credit. It is revocable evidence, not a native lock or admission permission.

Selected inputs, in precedence order:

1. `.superpowers/sdd/privacy-global-worker-scope-design-input.md` (selected explicit scope).
2. `.superpowers/sdd/privacy-global-worker-boundary-next-design.md` selected update.
3. `.superpowers/sdd/privacy-global-scope-contract.md` (frozen tracker interface).
4. `.superpowers/sdd/privacy-all-open-budget-design-input.md` (accounting algorithm).
5. `.superpowers/sdd/privacy-global-database-coverage.md` (production graph coverage).

The older budget note's signatures without `scope` and wording suggesting a shared
drain task are superseded: transport and budget each await their own drain under
the same immutable scope. The historical ContextVar alternative is not selected.
Serial transport-then-budget was rejected because robot failure must not prevent
healthy, producer-drained budget progress. A second accounting owner/public budget
API was rejected because the existing Guard and expiry reconciler own accounting.

## Constraints

- Existing Python 3.12, asyncio, native privacy authority, SQLCipher, pytest, Ruff and mypy only.
- No Git writes, installs, new dependencies, network, browser, listeners, SSH, VPN, Reachy hardware, paid providers, recording, installed databases, Keychain, credentials or commissioning.
- All edits use apply_patch; among the existing 430 dirty paths, change only assigned task overlaps and preserve every other path and all existing baseline artifacts.
- No native/reopen semantics, public BudgetPort, durable receipt schema or database schema changes.
- No production auto-enablement; native-unbound installed mode cannot issue usable scopes/proofs.
- Job effects retain 120 seconds; global effects retain 15 seconds; coordinator joins retain 1 second and budget reconciliation retains 2 seconds.
- Frozen operation_lifetime.py and its prerequisite tests are consumed, not edited by this plan.
- Audit/components remain independently started and retain their existing interfaces.

430 is the observed pre-design count, not a new manifest. Root captures fresh
`.superpowers/sdd/global-privacy-baseline.sha256` after the prerequisite test-cleanup
fix freezes, using expanded `--untracked-files=all` inventory. Do not overwrite
the existing 426-path manifest or infer present status counts from these documents.

## Exact internal interfaces

New `apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py` owns
`PrivacyReconciliationBoundary`, immutable `PrivacyEffectScope` and opaque
`ClosedGlobalQuiescenceProof`. Imports of worker receipt types must be local or
TYPE_CHECKING imports to avoid a worker/boundary import cycle.

```python
PrivacyReconciliationBoundary.from_production_core(
    *, core: CoreContainer, sessions: SessionManager,
    coordinator: TurnCoordinator, reconciler: ExpiredBudgetReconciler,
) -> PrivacyReconciliationBoundary

boundary.authority: PrivacyAuthorityStore
boundary.require_caller_not_producing(requester: asyncio.Task[object] | None) -> None
boundary.issue_scope(
    *, target: PrivacyPostResponseJobRow | PrivacyRecoveryReceipt,
    observation: PrivacyAuthorityObservation | None, deadline: float,
) -> PrivacyEffectScope
boundary.require_current(scope: PrivacyEffectScope) -> None
async boundary.drain(scope: PrivacyEffectScope) -> ClosedOperationProof
async boundary.budget_proof(scope: PrivacyEffectScope) -> ClosedGlobalQuiescenceProof

proof.require_current(*, reconciler: ExpiredBudgetReconciler) -> None
proof.require_native_current() -> None  # SQL-thread-safe observation check only
proof.scope: PrivacyEffectScope

SessionManager.require_closed_cleanup_idle(observed: PrivacyAuthorityObservation) -> None
TurnCoordinator.require_closed_cleanup_idle(observed: PrivacyAuthorityObservation) -> None

PrivacyTransportReconciliationAdapter(boundary: PrivacyReconciliationBoundary)
PrivacyBudgetReconciliationAdapter(
    budget: BudgetTurnReconciler, *,
    reconciliation_boundary: PrivacyReconciliationBoundary | None = None,
    reconciler: ExpiredBudgetReconciler | None = None,
)

# Identical required keyword on both concrete adapters; four worker calls total:
async adapter.reconcile_open_once(
    job: PrivacyPostResponseJobRow, *, idempotency_key: str, scope: PrivacyEffectScope,
) -> PrivacyPostResponseEffectReceipt
async adapter.reconcile_all_open_once(
    *, authority_generation: int, idempotency_key: str, scope: PrivacyEffectScope,
) -> PrivacyPostResponseEffectReceipt

async ExpiredBudgetReconciler.reconcile_all_open(
    *, quiescence: ClosedGlobalQuiescenceProof, deadline: float,
) -> BudgetAllOpenCompletion
```

The optional pair on the existing budget adapter constructor preserves only its
legacy `reconcile_privacy_budget(claim)` API. Supplying exactly one is invalid.
Either new worker entrypoint rejects absence of the pair before work. Production
always supplies both and verifies the exact existing Guard/reconciler identities.
The legacy turn-only helper never substitutes for a global proof.

`BudgetAllOpenCompletion` is an immutable internal dataclass in
`services/budget/reconciler.py`, containing `quiescence: ClosedGlobalQuiescenceProof`,
`selected: int`, `released: int`, `settled: int`, `remaining_open: int` (exactly zero).
Its identity is checked against the argument proof before creating an effect
receipt. It is not a ledger or durable accounting receipt.

## Composition and issuance

`from_production_core` accepts exact CoreContainer/SessionManager/TurnCoordinator/
ExpiredBudgetReconciler objects, validates the actual graph and mints the boundary
through a private module key. Required identity relations include:

| Relationship | Exact required identity |
| --- | --- |
| Authority | `core.operations.authority is core.route_authorizer._privacy_authority is coordinator.privacy_authority` |
| Operations | `core.operations is coordinator.operations` |
| Manager | `sessions._coordinator is coordinator` |
| Accounting owner | `core.budget_guard is coordinator._budget is reconciler._guard is core.provider_gateway._budget` |
| Call owner | `core.provider_gateway.calls is core.provider_call_repository` |
| Database | `core.sqlcipher_uow_factory is core.budget_guard._uow_factory is core.provider_call_repository.uow_factory is reconciler._uow_factory` |

The repository's existing `uow_factory` property was verified in source.
Boundaries are composition-owned; an arbitrary separately
assembled tracker/Guard with a matching database path cannot assert coverage.
The constructor does not bind an event loop during synchronous container build;
scope issuance/preflight use the tracker's existing lazy affinity checks.

Coverage is the ENTIRE composed reservation database. Provider AttemptRunner,
Qwen fallback, controlled search including pending handoff, and installed PTT
reserve/transport-evidence/usage lifetimes use the exact shared tracker. Existing
AsyncUnitOfWork cancellation joins actual SQL worker completion. Terminal-only
expiry/revocation writers serialize on the same writer boundary. This does not
cover arbitrary processes, all SQL writers or commissioning traffic, and does not
prove independently authenticated household provenance absent from the schema.

A scope retains exact issuer, loop, target object, observation and finite absolute
deadline. Its private constructor and self-identity seal reject copies/foreign
issuers without an unbounded issuance registry. `issue_scope` checks local shape,
target and deadline; it MUST NOT require CLOSED, healthy tracker or empty entries.
Observation=None is permitted only as an unusable job scope; global entry rejects
missing/malformed/OPEN observations. Exact observation validation rejects bool
generation/raw-word, malformed raw decoding and mismatched closed/generation bits.

`require_current` checks seal/type/issuer/loop, deadline, exact native observation
and tracker health. `drain` calls the existing observe_closed(observation).wait
with scope.deadline and immediately revalidates proof and scope. `budget_proof`
wraps that operation proof plus exact Guard/UoW/reconciler identities. It never
waits for transport receipt or robot acknowledgement. On the loop its current
check repeats operation-proof health/emptiness and deadline. Its SQL-thread method
checks only immutable identity and exact native observation; it never calls
loop-affine tracker methods or reads loop.time from the SQL thread.

## Worker attempt and completion

Worker constructor gains required `reconciliation_boundary=` and requires its
authority to be that boundary's authority. Explicit boundary doubles are allowed
only in isolated worker tests; concrete adapters never accept their scopes.

At `process` entry call original-current-task preflight BEFORE completed-cache
shortcut, `_active_claims.add` or `privacy-owned-processing` creation. Global entry
does the same before effect task creation and rejects a foreign authority object.
Preflight delegates `_require_not_joining_any`; it has no closed/health prerequisite
and raises operation_self_join for the exact producing caller even while OPEN.

After `pending_components` returns, `_run_effects_once` captures one native
observation immediately before factories. Ordinary snapshot/shape errors become
None; cancellation/SystemExit propagate. Valid OPEN observations remain OPEN.
Issue one scope with `get_running_loop().time() + self._job_timeout`. Four
transport/budget calls receive required `scope=`; audit/components do not.
`_start_and_collect(operations, *, deadline, ...)` starts every factory independently
and waits for `max(0.0, deadline - loop.time())`; it never resets duration.
ManualClock.monotonic remains the lease/health clock, not this timeout clock.

Revalidate transport/budget scope immediately before scheduling each matching
repository marker. Stale results remain pending while successful audit/component
results may mark. Repository leases/fences/retry/complete remain authoritative.
A native transition during an awaited marker transaction cannot be made atomic
by another observation; committed markers are historical facts, not current proof.
Old jobs use current closure for work but ORIGINAL job ID/generation/effect key
for receipts, including null-turn jobs. Do not numerically compare durable job
generation with the current generation or invent missing epoch lineage.

Global cache key is `(source, epoch, generation, raw_word)`. The value is an
immutable `_GlobalPrivacyAttempt(receipt, observation)` defined in the worker.
Before scope issuance the worker verifies target is that registered receipt and
the cached exact observation equals the captured one; adapters consume this
issuer-bound identity, not arbitrary idempotency-key parsing. The worker is the
sole registry owner; the boundary adds no duplicate receipt registry.
Prune changed observations through existing orphan adoption. Unchanged retries
reuse receipt/effect identities and Reachy adoption, but always issue a fresh scope
and deadline and rescan transport/budget. Existing children keep their old scope.

After result validation, immediately before pop/count/return, synchronously check
`cache.get(key) is attempt`, exact `attempt.receipt is scope.target`, observation
equality and `boundary.require_current(scope)`. No await separates this block from
credit. Failure raises `PrivacyEffectBatchError` with partial sweep semantics,
credits no count and preserves retryability. Two concurrent invocations cannot
credit the same registered attempt twice.

## Transport owner completion

New `services/privacy/transport_reconciliation.py` validates exact job/global
scope and derived key before side effects. Under `asyncio.timeout_at(scope.deadline)`
it calls existing `sessions.cancel(active.turn_id, "privacy")` if active, then
awaits its own boundary drain. Afterwards manager/coordinator synchronous seams
require current closed observation and no unfinished physical cleanup owners.

Manager checks `_operations`, nonzero `_context_leases`, `_ending_turns`,
`_ending_context_sessions` and actual active state; coordinator checks IDLE/no
active/blocked/restart-required state, `_background`, `_tasks`, `_cancelling`,
`_reconciliation_tasks`. Inspect retained objects with base `asyncio.Future.done`
and exact identity, never overridable `.done()` or task discovery. Recheck native
observation after the owner scan. A terminated owner awaiting its discard callback
does not count as live. An old Reachy attempt can remain pending with no active
turn; its presence denies transport success. Pending means retryable failure,
not a new cancel/recovery mechanism. Orphan lexical operations remain pending.

## Reservation-driven all-open algorithm

Both job variants and global calls use the existing ExpiredBudgetReconciler and
Guard; no synthetic claim, new periodic worker or public BudgetPort method.
Validate exact proof/reconciler and `deadline == proof.scope.deadline` (finite),
and positive exact-int bounded batch size (1..1000). Existing expiry/restart
selectors retain their present timestamp filtering and behavior.

1. On-loop proof check. Enter the SAME factory UoW, whose transaction uses BEGIN
   IMMEDIATE. Inside every snapshot/page/final-absence callback check native
   observation BEFORE that callback's reservation SELECT. The writer lock then
   covers mapping reads and existing Guard queries/mutations; no SQL proxy or
   changes to every internal Guard query are required. Recheck after mutations
   inside the callback and before commit, then on-loop after actual commit.
2. Initial checked transaction reads count N and max open ID. Iterate bounded
   ordered `id > cursor AND id <= high_water` pages; first cursor is empty text.
   Permit at most ceil(N/batch_size)+1 page calls. No OFFSET, deadline extension,
   silent proof refresh or repeated-ID progress. Concurrent terminal writers may
   reduce selected rows. N=0 still performs checked SQL and final absence check.
3. Select reservations first, with no household/turn/expiry/parse/join filter.
   For every selected row load its exact `budget.turn.<reservation_id>` mapping
   in that transaction. Bounded canonical parse of BudgetTurnBindingV1 (1024
   bytes), canonical UUID text, and request/attempt equality are mandatory.
   Other-turn mappings are included. Missing/corrupt/mismatched mapping rolls
   back the batch, then uses Guard._freeze_evidence_quarantine with that row's
   reservation/attempt and reason `reservation_turn_binding_corrupt`; no success.
4. Share existing row evidence dispatch with expiry/restart. Proven unsent reserved
   not_claimed/no-call or exact claim_begun/started/no-usage rows release through
   `_release_unsent_locked` without ledger. Sent/ambiguous rows settle through
   `_settle_locked`; authenticated usage/pricing, conservative charging, overflow,
   unknown-overage/hard-cap freeze and atomic ledger rules remain intact. Ordinary
   transport-shape failure retains its existing semantics.
5. Check native before commit, await actual commit, then revalidate proof on-loop.
   Quarantine rolls back selected batch before freeze. Cancellation/commit error/
   stale scope never produces completion, even if earlier batches committed.
6. Final checked UoW executes unfiltered `WHERE state IN ('reserved','sent')`
   absence check. Any remainder fails; commit the final read transaction, recheck
   proof/deadline, then return completion with remaining_open=0.

The inside-transaction check is essential: reopening before acquiring the writer
lock denies SELECT, so fresh live reservations cannot be settled. Reopening after
selection makes fresh writers wait behind this transaction; committed old-row
settlement is historical progress and postcommit rejection denies current credit.
All later pages use the original observation. Unique reservation ledger and
terminal transitions make retries/concurrent expiry settle at most once.

## Cancellation and retained state

Scope lifetime follows coroutine/proof/SQL callback ownership, not worker timeout.
Existing `_owned_tasks` retains cancelled-but-live children; manager shielded cancel
owners, Reachy adoption and UoW commit-drain ownership persist. Abandoning a drain
wait never cancels producer owners. No later attempt harvests an expired child's
result or rewrites its scope. Late callbacks still check old native observation
inside transaction; a late historical commit cannot earn fresh completion.

## Production wiring and migration

Move `_build_privacy_post_response_runtime` invocation below TurnCoordinator and
SessionManager construction; pass the existing Core and existing expiry reconciler.
Create boundary and both concrete adapters there. Remove internal build arguments
`privacy_transport_reconciler` and `privacy_budget_reconciler`; prebuilt adapters
cannot match a boundary whose owners are constructed inside build. Components and
audit retain explicit injection and missing-adapter failure behavior. Disabled
runtime remains None. Migrate every in-repository build caller, including
`packages/testing/src/tuntun_testing/privacy_supervisor_probe.py`.

Worker fixture migrations include unit supervisor, e2e interrupt, audit replay and
state_boundary_support; production wiring fixtures include identity/container and
provider gateway wiring. Split audit forwarding from scoped fixture methods so
audit never needs scope. Reconciliation fixture keywords have no permissive default.

## Acceptance

Task-local RED/GREEN tests are necessary but insufficient. Root connected tests
must use actual worker, native authority/tracker, manager/coordinator, concrete
adapters, existing Guard/reconciler and migrated temporary SQLCipher, proving
independence, whole-DB coverage, retained-owner denial, stale/final-cache denial,
one deadline, late SQL ownership and commit-before-marker retry. Independent
review checks source coverage and lifetime/accounting semantics after each task
and the connected gate. All gated tasks/events/executors must terminate in cleanup.
Root may authorize individual tasks against the frozen, independently reviewed
proof after the separately tracked prerequisite test-cleanup correction is frozen.
That does not retroactively accept the unexplained historical search timing
failure. Its root risk remains open; final global/Phase 1 qualification requires
sufficient resolution and connected evidence. No deadline or safety rule is relaxed.
