# Global Privacy — Task 3 Brief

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

- [ ] Add RED SQL tests against temporary migrated SQLCipher and real Guard.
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
- [ ] Run `.venv/bin/pytest -q tests/integration/budget/test_privacy_all_open_reconciliation.py`.
  RED should show missing reconcile_all_open/worker adapter API or open rows left.
- [ ] Factor existing `_reconcile_batch` row dispatch into private
  `_reconcile_rows_locked(db, rows, now) -> tuple[int, int]` returning release/settle
  counts. Both old selector and new selector supply the same existing six evidence
  columns. Existing evidence error/overflow conversion and rollback-then-freeze
  behavior remain unchanged; new mapping validation occurs before any row dispatch.
- [ ] Add checked snapshot/page/final SQL callbacks. Exact SQL selection forms:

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
- [ ] Bound orchestration with `asyncio.timeout_at(deadline)`, finite exact deadline
  equality and exact-int batch size 1..1000. After snapshot use
  `page_limit = (count + self._batch_size - 1) // self._batch_size + 1`.
  Reject nonprogress, over-budget page count or selected total above N. Check proof
  after every await; check native inside each snapshot/page/final-absence callback
  before its reservation SELECT and after mutations,
  before commit, then proof after actual commit. A deadline expires completion even
  if cancellation-safe UoW cleanup runs longer. The held BEGIN IMMEDIATE writer
  lock covers mapping reads and existing Guard accounting reads/mutations; no
  proxy wrapping or changes to every internal Guard query are required.
- [ ] Finish with a separate checked transaction:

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
- [ ] Add adapter exact target/key/generation validation before drain; both job
  variants call the same all-open method. Require completion.quiescence is proof,
  exact completion type and remaining_open == 0, recheck boundary, then use stable
  `uuid5(target_id, idempotency_key)` downstream identity. No transport dependency.
- [ ] GREEN with malformed/missing/mismatched/oversized/noncanonical mapping and
  other-turn tests; final unexpected open row; wrong Guard/factory/issuer; concurrent
  expiry; unchanged expiry/restart tests. Run
  `.venv/bin/pytest -q tests/integration/budget/test_privacy_all_open_reconciliation.py tests/integration/budget/test_expiry_reconciliation.py tests/unit/budget/test_privacy_reconciliation.py`.
  Ruff/mypy owned production modules. Independent accounting reviewer checks SQL
  ordering, mappings, whole-DB scope, ledger counts and no stale completion.


## Execution and report contract

### Controller clarification: selected row identity

Read global-privacy-row-identity-preflight.md for exact source basis. Canonical
selected id plus canonical selected attempt_id form the existing quarantine key.
If those are valid, malformed/noncanonical selected request_id or any invalid
mapping must roll back and use reservation_turn_binding_corrupt with that selected
pair. Never use the mapping's attempt ID or month. Non-text/unparseable/noncanonical
selected id or attempt_id cannot be represented by the existing UUID-typed request
without changing the actual stored lookup identity: reject before dispatch, roll
back and return no completion. Do not normalize and claim a successful freeze,
recover identity from the corrupt mapping, or add another accounting owner/API.

Do not discover, list, or kill OS processes. Track and poll exact tool-provided
process/session handles only; no process-list fallback for cleanup verification.

This extracted brief is not task authorization; wait for root dispatch. Work only the paths named in this task. TDD applies to new behavior, with genuine failing behavior/API invocation and honest first-green reporting where prior accepted tasks already implement a requirement. Never fabricate RED by weakening production. Use apply_patch; preserve other agents' work and all baseline artifacts. Source ownership expansion requires root coordination. Do not commit, stage, install or access live systems.

Write `.superpowers/sdd/global-privacy-task-3-report.md` with actual RED/GREEN commands/results, test selectors and warnings, files/hashes, self-review findings, unresolved concerns and terminal/live handle status. Rerun the named covering tests after fixes. Freeze owned files before reporting; return concise DONE/DONE_WITH_CONCERNS/BLOCKED/NEEDS_CONTEXT and report path. The root owns independent review and cross-task acceptance. Original historical search timing risk remains separately open.
