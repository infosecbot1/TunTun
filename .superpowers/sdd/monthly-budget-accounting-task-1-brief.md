## Task 1: Add the canonical selector and current-month snapshot

**Files:**
- Create `apps/core/src/tuntun_core/services/budget/accounting.py`.
- Create `tests/unit/budget/test_accounting.py`.

**Interfaces:** Consume `UnitOfWorkProtocol`, `MAX_CHARGE_MICROS_SGD`, `checked_add`, `MAX_AGGREGATE_MICROS_SGD`, and `singapore_month_key`. Produce the five interfaces defined in the design document, with exact names and keyword arguments.

- [ ] **Write and observe RED.** Tests resolve the module with `importlib.util.find_spec`, assert it exists inside the test, then import it; initial failure must be the absent implementation assertion, not collection failure. Use real in-memory SQLite tables with id/month/state plus the two accounting amount columns, reserved_micros_sgd and charged_micros_sgd. A mixed-month example asserts settled=13, outstanding=18, committed=31 for one settled(13), one reserved(7), one sent(11); released/denied/other-month rows contribute zero.

```python
def test_accounting_module_exists():
    import importlib.util
    assert importlib.util.find_spec("tuntun_core.services.budget.accounting") is not None
```

Run `.venv/bin/pytest tests/unit/budget/test_accounting.py -q --tb=short` and record the intended failure.

- [ ] **Implement the strict data types and SQL selectors.** Use this structure; complete strict construction follows the exact validations below, not permissive coercion:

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

- [ ] **Run GREEN and extend coverage.** Cover empty/zero; each state; other month; exact exclusion; 257 and 5,001 rows; 9,001 maximum-size contributions causing overflow; settled missing charge; float/text/negative/above-bound amount; canonical month/year and UTC validation; Singapore UTC-16:00 rollover; malformed freeze payload still frozen; a different-month marker not frozen; no write or transaction-end statement. Use a SQL statement observer on real SQLite for transaction ownership, not a mock-only success proof.

Run `.venv/bin/pytest tests/unit/budget/test_accounting.py -q --tb=short` plus scoped Ruff/format and strict mypy. Record exact output and warnings. Do not commit. Report to `.superpowers/sdd/monthly-budget-accounting-task-1-report.md` and freeze owned files for independent review.
