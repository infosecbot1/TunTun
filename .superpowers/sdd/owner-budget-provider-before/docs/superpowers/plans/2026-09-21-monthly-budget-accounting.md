# Monthly Budget Accounting Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans. Steps use checkbox syntax for tracking.

**Goal:** Share the live monthly accounting formula between actual budget enforcement and a read-only current-month snapshot.

**Architecture:** A transaction-scoped streaming selector returns strict frozen accounting facts. BudgetGuard consumes it inside its existing reservation/settlement transactions; a separate read-only snapshot adds observation time and freeze presence. Historical usage and public owner contracts remain unchanged.

**Tech Stack:** Existing Python 3.12, SQLAlchemy/SQLCipher, pytest, Ruff and mypy; no new packages.

## Global Constraints

- No Git writes, installs, new dependencies, listeners, real browser, live database, Keychain, provider, VPN or robot access.
- Preserve existing dirty work. Use apply_patch for edits and existing offline tools only.
- Settled charges plus outstanding reserved/sent commitments is the exact existing BudgetGuard formula; released/denied contribute nothing. Expired outstanding reservations count until reconciliation.
- Preserve exact-cap comparison, review/pricing/evidence/transaction ordering, and all unrelated guard behavior.
- The new snapshot is accounting evidence, not a provider invoice, owner authorization, endpoint implementation or Phase 1 acceptance.
- Never publish partial/degraded-zero totals, invent updated_at, release reservations during reads, or clear a freeze.
- Root owns docs, plan status and preservation bookkeeping. Task 1 owns accounting.py and its unit test. Task 2 owns guard.py and its new integration test. Task 2 may prepare tests in parallel but changes guard only after Task 1 acceptance.

## Task 1: Add the canonical selector and current-month snapshot

**Files:**
- Create `apps/core/src/tuntun_core/services/budget/accounting.py`.
- Create `tests/unit/budget/test_accounting.py`.

**Interfaces:** Consume `UnitOfWorkProtocol`, `MAX_CHARGE_MICROS_SGD`, `checked_add`, `MAX_AGGREGATE_MICROS_SGD`, and `singapore_month_key`. Produce the five interfaces defined in the design document, with exact names and keyword arguments.

- [x] **Write and observe RED.** Tests resolve the module with `importlib.util.find_spec`, assert it exists inside the test, then import it; initial failure must be the absent implementation assertion, not collection failure. Use real in-memory SQLite tables with id/month/state plus the two accounting amount columns, reserved_micros_sgd and charged_micros_sgd. A mixed-month example asserts settled=13, outstanding=18, committed=31 for one settled(13), one reserved(7), one sent(11); released/denied/other-month rows contribute zero.

```python
def test_accounting_module_exists():
    import importlib.util
    assert importlib.util.find_spec("tuntun_core.services.budget.accounting") is not None
```

Run `.venv/bin/pytest tests/unit/budget/test_accounting.py -q --tb=short` and record the intended failure.

- [x] **Implement the strict data types and SQL selectors.** Use this structure; complete strict construction follows the exact validations below, not permissive coercion:

```python
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID
import re

from tuntun_contracts.budget import MAX_CHARGE_MICROS_SGD
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.budget.pricing import MAX_AGGREGATE_MICROS_SGD, checked_add
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

class BudgetAccountingUnavailable(PermissionError):
    pass

def _require_month(month_key: str) -> None:
    if type(month_key) is not str or re.fullmatch(r"[0-9]{4}-(?:0[1-9]|1[0-2])", month_key) is None:
        raise ValueError("budget_month_key_invalid")
    if month_key.startswith("0000-"):
        raise ValueError("budget_month_key_invalid")

def _require_time(observed_at: datetime) -> None:
    if type(observed_at) is not datetime or observed_at.utcoffset() != timedelta(0):
        raise ValueError("budget_observation_time_invalid")

@dataclass(frozen=True, slots=True)
class MonthlyCommitments:
    settled_charges_micros_sgd: int
    outstanding_reservations_micros_sgd: int

    def __post_init__(self) -> None:
        for value in (self.settled_charges_micros_sgd, self.outstanding_reservations_micros_sgd):
            if type(value) is not int or not 0 <= value <= MAX_AGGREGATE_MICROS_SGD:
                raise ValueError("budget_accounting_total_invalid")
        checked_add(self.settled_charges_micros_sgd, self.outstanding_reservations_micros_sgd)

    @property
    def committed_micros_sgd(self) -> int:
        return checked_add(self.settled_charges_micros_sgd, self.outstanding_reservations_micros_sgd)

@dataclass(frozen=True, slots=True)
class BudgetAccountingSnapshot:
    month_key: str
    observed_at: datetime
    commitments: MonthlyCommitments
    cloud_egress_frozen: bool

    def __post_init__(self) -> None:
        _require_month(self.month_key)
        _require_time(self.observed_at)
        if self.month_key != singapore_month_key(self.observed_at):
            raise ValueError("budget_snapshot_month_mismatch")
        if type(self.commitments) is not MonthlyCommitments or type(self.cloud_egress_frozen) is not bool:
            raise TypeError("budget_snapshot_shape_invalid")

def select_monthly_commitments(
    transaction: UnitOfWorkProtocol, *, month_key: str,
    exclude_reservation_id: UUID | None = None,
) -> MonthlyCommitments:
    _require_month(month_key)
    if exclude_reservation_id is not None and type(exclude_reservation_id) is not UUID:
        raise TypeError("budget_excluded_reservation_invalid")
    query = (
        "SELECT state,reserved_micros_sgd,charged_micros_sgd "
        "FROM budget_reservations WHERE month_key=? "
        "AND state IN ('reserved','sent','settled')"
    )
    parameters: tuple[object, ...] = (month_key,)
    if exclude_reservation_id is not None:
        query += " AND id<>?"
        parameters += (str(exclude_reservation_id),)
    cursor = transaction.exec_driver_sql(query, parameters)
    settled = outstanding = 0
    try:
        while rows := cursor.fetchmany(256):
            for state, reserved, charged in rows:
                amount = charged if state == "settled" else reserved
                if amount is None:
                    raise BudgetAccountingUnavailable("budget_terminal_amount_missing")
                if type(amount) is not int or not 0 <= amount <= MAX_CHARGE_MICROS_SGD:
                    raise BudgetAccountingUnavailable("budget_accounting_amount_invalid")
                if state == "settled":
                    settled = checked_add(settled, amount)
                else:
                    outstanding = checked_add(outstanding, amount)
                checked_add(settled, outstanding)
    finally:
        cursor.close()
    return MonthlyCommitments(settled, outstanding)

def read_budget_accounting_snapshot(
    transaction: UnitOfWorkProtocol, *, observed_at: datetime,
) -> BudgetAccountingSnapshot:
    _require_time(observed_at)
    month_key = singapore_month_key(observed_at)
    commitments = select_monthly_commitments(transaction, month_key=month_key)
    cursor = transaction.exec_driver_sql(
        "SELECT 1 FROM runtime_settings WHERE key=?",
        (f"budget.cloud_egress_freeze.{month_key}",),
    )
    try:
        frozen = cursor.fetchone() is not None
    finally:
        cursor.close()
    return BudgetAccountingSnapshot(month_key, observed_at, commitments, frozen)
```

The code is an implementation starting point, not an exemption from correctness review. Close result resources on all selector paths. Tests must distinguish input validation before SQL, integer validation, individual bounds, combined overflow, and all-or-error behavior; fixture SQLite integer storage naturally turns Python bool into int, so strict bool construction should be tested at the dataclass boundary rather than claimed as persisted bool detection.

- [x] **Run GREEN and extend coverage.** Cover empty/zero; each state; other month; exact exclusion; 257 and 5,001 rows; 9,001 maximum-size contributions causing overflow; settled missing charge; float/text/negative/above-bound amount; canonical month/year and UTC validation; Singapore UTC-16:00 rollover; malformed freeze payload still frozen; a different-month marker not frozen; no write or transaction-end statement. Use a SQL statement observer on real SQLite for transaction ownership, not a mock-only success proof.

Run `.venv/bin/pytest tests/unit/budget/test_accounting.py -q --tb=short` plus scoped Ruff/format and strict mypy. Record exact output and warnings. Do not commit. Report to `.superpowers/sdd/monthly-budget-accounting-task-1-report.md` and freeze owned files for independent review.

## Task 2: Integrate the shared selector with actual budget transitions

**Files:**
- Modify `apps/core/src/tuntun_core/services/budget/guard.py` only at imports and the monthly aggregation loops in `reserve_locked` and `_settle_locked`.
- Create `tests/integration/budget/test_accounting_snapshot.py`.

**Interfaces:** Consume `select_monthly_commitments(transaction, *, month_key, exclude_reservation_id=None)` and the read-only snapshot from Task 1. Existing BudgetGuard APIs, budget DTOs, pricing/review/evidence contracts and historical usage behavior remain unchanged.

- [x] **Prepare RED integration coverage in parallel.** Use existing synthetic `tests.fixtures.provider_egress`/budget fixtures and private SQLCipher. Resolve the absent snapshot through a runtime assertion as in Task 1; observe a failing snapshot integration case before implementation. Own only the new test file until Task 1 is accepted. Do not import test fixtures through a new package/dependency or use installed state.

Execution note: Task 1's module became available before Task 2's first run.
The recorded behavioral RED instead proves the unchanged guard does not consume
the shared selector or map its missing/invalid errors (four focused failures).
The report separates initial test-authoring mistakes from this intended RED.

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

- [x] **After Task 1 review, replace the two monthly loops.** In reserve, preserve the existing freeze lookup/order and use:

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

- [x] **Run covering tests once source is stable.**

```text
.venv/bin/pytest tests/integration/budget/test_accounting_snapshot.py tests/unit/budget/test_accounting.py tests/unit/budget/test_boundaries.py tests/unit/budget/test_settlement.py tests/unit/budget/test_month_boundary.py tests/integration/budget/test_hard_stop.py tests/integration/budget/test_expiry_reconciliation.py tests/integration/test_usage_view.py tests/integration/test_operational_sql_views.py -q --tb=short
```

Record all results, warnings and any actual running handle; do not restart a live test on an observation timeout. Run scoped Ruff/format and strict mypy. Do not commit. Report to `.superpowers/sdd/monthly-budget-accounting-task-2-report.md` and freeze both owned files for independent review.

## Root acceptance and follow-through

- [x] Capture a unique `monthly-budget-accounting` preservation baseline before source edits; never overwrite an earlier baseline.
- [x] Read and resolve task reviews, including any cross-task evidence conditions.
- [x] Run a combined frozen-source test gate, inspect actual results, and run applicable static checks.
- [x] Obtain final integrated review, verify reviewed hashes and preservation/unchanged HEAD/index.
- [x] Record bounded offline acceptance only after those gates. Leave the full Phase 1 goal active and explicitly retain owner budget/provider API/UI, public evidence/timestamp semantics and home acceptance as unfinished work.

Plan self-review: all design requirements map to Tasks 1/2 and root gates. Ordinary internal decomposition does not change pending guardian-capability or VPN decisions. No user choice between execution modes is needed because the user already requested maximum safe parallelism. The standing keep-as-is/no-Git-write instruction overrides skill commit steps.
