## Task 2: Integrate the shared selector with actual budget transitions

**Files:**
- Modify `apps/core/src/tuntun_core/services/budget/guard.py` only at imports and the monthly aggregation loops in `reserve_locked` and `_settle_locked`.
- Create `tests/integration/budget/test_accounting_snapshot.py`.

**Interfaces:** Consume `select_monthly_commitments(transaction, *, month_key, exclude_reservation_id=None)` and the read-only snapshot from Task 1. Existing BudgetGuard APIs, budget DTOs, pricing/review/evidence contracts and historical usage behavior remain unchanged.

- [ ] **Prepare RED integration coverage in parallel.** Use existing synthetic `tests.fixtures.provider_egress`/budget fixtures and private SQLCipher. Resolve the absent snapshot through a runtime assertion as in Task 1; observe a failing snapshot integration case before implementation. Own only the new test file until Task 1 is accepted. Do not import test fixtures through a new package/dependency or use installed state.

```python
def read_totals(tx):
    snapshot = read_budget_accounting_snapshot(tx, observed_at=route_clock.now())
    return (
        snapshot.commitments.outstanding_reservations_micros_sgd,
        snapshot.commitments.settled_charges_micros_sgd,
        snapshot.commitments.committed_micros_sgd,
    )

async with async_uow_factory() as uow:
    outstanding, settled, committed = await uow.run_sync(read_totals)
    await uow.rollback()
assert outstanding == reservation.amount_micros_sgd
assert settled == 0
assert committed == reservation.amount_micros_sgd
```

Consume the service dataclass inside the synchronous callback and return only
supported primitive values across the existing async UoW boundary. Its closed
result-type policy is unchanged; do not register or broaden accepted types for
this helper. The original direct-dataclass example was corrected after actual
integration demonstrated that boundary rejection.

`BudgetReservation.amount_micros_sgd` is the verified current returned contract field. Tests must prove an actual reservation, not fabricate a success DTO. Cover reserve -> mark-sent -> conservative settlement, never-sent release, exact soft/hard caps, existing open-expiry and month retention, and an actual missing-successful-usage quarantine with freeze but no settled ledger charge. Compare persisted snapshots before/after caller rollback; a snapshot read must not create rows or end the caller transaction.

- [ ] **After Task 1 review, replace the two monthly loops.** In reserve, preserve the existing freeze lookup/order and use:

```python
total = select_monthly_commitments(db, month_key=request.month_key).committed_micros_sgd
```

In settlement, preserve the new-charge bound check and existing downstream effects. Replace the old excluded-row loop with:

```python
try:
    other_commitments = select_monthly_commitments(
        db, month_key=reservation["month_key"],
        exclude_reservation_id=request.reservation_id,
    )
except BudgetAccountingUnavailable as error:
    reason = (
        "budget_total_missing_unknown_overage"
        if str(error) == "budget_terminal_amount_missing"
        else "budget_total_invalid_unknown_overage"
    )
    raise BudgetEvidenceQuarantined(reason) from error
monthly_after = checked_add(charged, other_commitments.committed_micros_sgd)
```

No changes to policy thresholds, evidence verification, reservation or ledger writes, accounting states, alerts or freeze recording. Add import names from accounting.py. Preserve OverflowError rather than replacing it with an apparently successful unavailable result.

- [ ] **Run covering tests once source is stable.**

```text
.venv/bin/pytest tests/integration/budget/test_accounting_snapshot.py tests/unit/budget/test_accounting.py tests/unit/budget/test_boundaries.py tests/unit/budget/test_settlement.py tests/unit/budget/test_month_boundary.py tests/integration/budget/test_hard_stop.py tests/integration/budget/test_expiry_reconciliation.py tests/integration/test_usage_view.py tests/integration/test_operational_sql_views.py -q --tb=short
```

Record all results, warnings and any actual running handle; do not restart a live test on an observation timeout. Run scoped Ruff/format and strict mypy. Do not commit. Report to `.superpowers/sdd/monthly-budget-accounting-task-2-report.md` and freeze both owned files for independent review.

## Root acceptance and follow-through

- [ ] Capture a unique `monthly-budget-accounting` preservation baseline before source edits; never overwrite an earlier baseline.
- [ ] Read and resolve task reviews, including any cross-task evidence conditions.
- [ ] Run a combined frozen-source test gate, inspect actual results, and run applicable static checks.
- [ ] Obtain final integrated review, verify reviewed hashes and preservation/unchanged HEAD/index.
- [ ] Record bounded offline acceptance only after those gates. Leave the full Phase 1 goal active and explicitly retain owner budget/provider API/UI, public evidence/timestamp semantics and home acceptance as unfinished work.

Plan self-review: all design requirements map to Tasks 1/2 and root gates. Ordinary internal decomposition does not change pending guardian-capability or VPN decisions. No user choice between execution modes is needed because the user already requested maximum safe parallelism. The standing keep-as-is/no-Git-write instruction overrides skill commit steps.
