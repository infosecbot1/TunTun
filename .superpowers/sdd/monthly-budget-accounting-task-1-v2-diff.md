# monthly-budget-accounting incremental review task-1-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/services/budget/accounting.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/monthly-budget-accounting-review-before/apps/core/src/tuntun_core/services/budget/accounting.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/budget/accounting.py
index e69de29..d77eb03 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/monthly-budget-accounting-review-before/apps/core/src/tuntun_core/services/budget/accounting.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/budget/accounting.py
@@ -0,0 +1,128 @@
+from __future__ import annotations
+
+import re
+from dataclasses import dataclass
+from datetime import datetime, timedelta
+from uuid import UUID
+
+from tuntun_contracts.budget import MAX_CHARGE_MICROS_SGD
+from tuntun_core.services.budget.month import singapore_month_key
+from tuntun_core.services.budget.pricing import MAX_AGGREGATE_MICROS_SGD, checked_add
+from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol
+
+
+class BudgetAccountingUnavailable(PermissionError):
+    pass
+
+
+def _require_month(month_key: str) -> None:
+    if type(month_key) is not str or re.fullmatch(r"[0-9]{4}-(?:0[1-9]|1[0-2])", month_key) is None:
+        raise ValueError("budget_month_key_invalid")
+    if month_key.startswith("0000-"):
+        raise ValueError("budget_month_key_invalid")
+
+
+def _require_time(observed_at: datetime) -> None:
+    if type(observed_at) is not datetime or observed_at.utcoffset() != timedelta(0):
+        raise ValueError("budget_observation_time_invalid")
+
+
+@dataclass(frozen=True, slots=True)
+class MonthlyCommitments:
+    settled_charges_micros_sgd: int
+    outstanding_reservations_micros_sgd: int
+
+    def __post_init__(self) -> None:
+        for value in (
+            self.settled_charges_micros_sgd,
+            self.outstanding_reservations_micros_sgd,
+        ):
+            if type(value) is not int or not 0 <= value <= MAX_AGGREGATE_MICROS_SGD:
+                raise ValueError("budget_accounting_total_invalid")
+        checked_add(
+            self.settled_charges_micros_sgd,
+            self.outstanding_reservations_micros_sgd,
+        )
+
+    @property
+    def committed_micros_sgd(self) -> int:
+        return checked_add(
+            self.settled_charges_micros_sgd,
+            self.outstanding_reservations_micros_sgd,
+        )
+
+
+@dataclass(frozen=True, slots=True)
+class BudgetAccountingSnapshot:
+    month_key: str
+    observed_at: datetime
+    commitments: MonthlyCommitments
+    cloud_egress_frozen: bool
+
+    def __post_init__(self) -> None:
+        _require_month(self.month_key)
+        _require_time(self.observed_at)
+        if self.month_key != singapore_month_key(self.observed_at):
+            raise ValueError("budget_snapshot_month_mismatch")
+        if (
+            type(self.commitments) is not MonthlyCommitments
+            or type(self.cloud_egress_frozen) is not bool
+        ):
+            raise TypeError("budget_snapshot_shape_invalid")
+
+
+def select_monthly_commitments(
+    transaction: UnitOfWorkProtocol,
+    *,
+    month_key: str,
+    exclude_reservation_id: UUID | None = None,
+) -> MonthlyCommitments:
+    _require_month(month_key)
+    if exclude_reservation_id is not None and type(exclude_reservation_id) is not UUID:
+        raise TypeError("budget_excluded_reservation_invalid")
+    query = (
+        "SELECT state,reserved_micros_sgd,charged_micros_sgd "
+        "FROM budget_reservations WHERE month_key=? "
+        "AND state IN ('reserved','sent','settled')"
+    )
+    parameters: tuple[object, ...] = (month_key,)
+    if exclude_reservation_id is not None:
+        query += " AND id<>?"
+        parameters += (str(exclude_reservation_id),)
+    cursor = transaction.exec_driver_sql(query, parameters)
+    settled = outstanding = 0
+    try:
+        while rows := cursor.fetchmany(256):
+            for state, reserved, charged in rows:
+                amount = charged if state == "settled" else reserved
+                if amount is None:
+                    raise BudgetAccountingUnavailable("budget_terminal_amount_missing")
+                if type(amount) is not int or not 0 <= amount <= MAX_CHARGE_MICROS_SGD:
+                    raise BudgetAccountingUnavailable("budget_accounting_amount_invalid")
+                if state == "settled":
+                    settled = checked_add(settled, amount)
+                else:
+                    outstanding = checked_add(outstanding, amount)
+                checked_add(settled, outstanding)
+    finally:
+        cursor.close()
+    return MonthlyCommitments(settled, outstanding)
+
+
+def read_budget_accounting_snapshot(
+    transaction: UnitOfWorkProtocol,
+    *,
+    observed_at: datetime,
+) -> BudgetAccountingSnapshot:
+    _require_time(observed_at)
+    month_key = singapore_month_key(observed_at)
+    commitments = select_monthly_commitments(transaction, month_key=month_key)
+    cursor = transaction.exec_driver_sql(
+        "SELECT 1 FROM runtime_settings WHERE key=?",
+        (f"budget.cloud_egress_freeze.{month_key}",),
+    )
+    try:
+        frozen = cursor.fetchone() is not None
+    finally:
+        cursor.close()
+    return BudgetAccountingSnapshot(month_key, observed_at, commitments, frozen)

## tests/unit/budget/test_accounting.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/monthly-budget-accounting-review-before/tests/unit/budget/test_accounting.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/budget/test_accounting.py
index e69de29..c291591 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/monthly-budget-accounting-review-before/tests/unit/budget/test_accounting.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/budget/test_accounting.py
@@ -0,0 +1,319 @@
+from __future__ import annotations
+
+from collections.abc import Generator
+from contextlib import contextmanager
+from datetime import UTC, datetime, timedelta, timezone
+from uuid import UUID, uuid4
+
+import pytest
+import sqlalchemy as sa
+from tuntun_contracts.budget import MAX_CHARGE_MICROS_SGD
+from tuntun_core.services.budget.accounting import (
+    BudgetAccountingSnapshot,
+    BudgetAccountingUnavailable,
+    MonthlyCommitments,
+    read_budget_accounting_snapshot,
+    select_monthly_commitments,
+)
+from tuntun_core.services.budget.pricing import MAX_AGGREGATE_MICROS_SGD
+
+MONTH = "2026-09"
+
+
+@pytest.fixture
+def connection() -> Generator[sa.Connection, None, None]:
+    engine = sa.create_engine("sqlite+pysqlite:///:memory:")
+    conn = engine.connect()
+    conn.exec_driver_sql(
+        "CREATE TABLE budget_reservations ("
+        "id TEXT PRIMARY KEY, month_key TEXT NOT NULL, state TEXT NOT NULL, "
+        "reserved_micros_sgd, charged_micros_sgd)"
+    )
+    conn.exec_driver_sql(
+        "CREATE TABLE runtime_settings (key TEXT PRIMARY KEY, value_json TEXT NOT NULL)"
+    )
+    conn.commit()
+    try:
+        yield conn
+    finally:
+        conn.close()
+        engine.dispose()
+
+
+def _insert(
+    connection: sa.Connection,
+    *,
+    state: str,
+    reserved: object = 0,
+    charged: object = 0,
+    month: str = MONTH,
+    reservation_id: UUID | None = None,
+) -> UUID:
+    reservation_id = reservation_id or uuid4()
+    connection.exec_driver_sql(
+        "INSERT INTO budget_reservations "
+        "(id,month_key,state,reserved_micros_sgd,charged_micros_sgd) "
+        "VALUES (?,?,?,?,?)",
+        (str(reservation_id), month, state, reserved, charged),
+    )
+    return reservation_id
+
+
+@contextmanager
+def _sql_observer(connection: sa.Connection) -> Generator[list[str], None, None]:
+    statements: list[str] = []
+
+    def before_execute(
+        _conn: object,
+        _cursor: object,
+        statement: str,
+        _parameters: object,
+        _context: object,
+        _executemany: bool,
+    ) -> None:
+        statements.append(statement)
+
+    sa.event.listen(connection, "before_cursor_execute", before_execute)
+    try:
+        yield statements
+    finally:
+        sa.event.remove(connection, "before_cursor_execute", before_execute)
+
+
+def test_mixed_month_accounting_counts_only_canonical_states(connection: sa.Connection) -> None:
+    _insert(connection, state="settled", charged=13)
+    _insert(connection, state="reserved", reserved=7)
+    _insert(connection, state="sent", reserved=11)
+    _insert(connection, state="released", reserved=99, charged=99)
+    _insert(connection, state="denied", reserved=99, charged=99)
+    _insert(connection, state="settled", charged=100, month="2026-08")
+
+    result = select_monthly_commitments(connection, month_key=MONTH)
+
+    assert result == MonthlyCommitments(13, 18)
+    assert result.committed_micros_sgd == 31
+
+
+def test_empty_month_returns_zero(connection: sa.Connection) -> None:
+    assert select_monthly_commitments(connection, month_key=MONTH) == MonthlyCommitments(0, 0)
+
+
+def test_exact_exclusion_removes_one_typed_reservation(connection: sa.Connection) -> None:
+    excluded = _insert(connection, state="reserved", reserved=7)
+    _insert(connection, state="reserved", reserved=11)
+    _insert(connection, state="settled", charged=13)
+
+    result = select_monthly_commitments(
+        connection, month_key=MONTH, exclude_reservation_id=excluded
+    )
+
+    assert result == MonthlyCommitments(13, 11)
+
+
+@pytest.mark.parametrize(
+    "state, column", [("reserved", "reserved"), ("sent", "reserved"), ("settled", "charged")]
+)
+def test_each_contributing_state_uses_its_canonical_amount(
+    connection: sa.Connection, state: str, column: str
+) -> None:
+    if column == "reserved":
+        _insert(connection, state=state, reserved=17)
+    else:
+        _insert(connection, state=state, charged=17)
+
+    assert select_monthly_commitments(connection, month_key=MONTH).committed_micros_sgd == 17
+
+
+@pytest.mark.parametrize(
+    "column,state",
+    [("charged", "settled"), ("reserved", "reserved"), ("reserved", "sent")],
+)
+def test_missing_contributing_amount_fails_closed(
+    connection: sa.Connection, column: str, state: str
+) -> None:
+    if column == "reserved":
+        _insert(connection, state=state, reserved=None, charged=0)
+    else:
+        _insert(connection, state=state, reserved=0, charged=None)
+
+    with pytest.raises(BudgetAccountingUnavailable, match="budget_terminal_amount_missing"):
+        select_monthly_commitments(connection, month_key=MONTH)
+
+
+@pytest.mark.parametrize("amount", [1.5, "17", -1, MAX_CHARGE_MICROS_SGD + 1])
+def test_malformed_contributing_amount_fails_closed(
+    connection: sa.Connection, amount: object
+) -> None:
+    _insert(connection, state="settled", charged=amount)
+
+    with pytest.raises(BudgetAccountingUnavailable, match="budget_accounting_amount_invalid"):
+        select_monthly_commitments(connection, month_key=MONTH)
+
+
+@pytest.mark.parametrize("row_count", [257, 5_001])
+def test_selector_streams_large_result_without_truncation(
+    connection: sa.Connection, row_count: int
+) -> None:
+    for _ in range(row_count):
+        _insert(connection, state="reserved", reserved=1)
+
+    assert select_monthly_commitments(connection, month_key=MONTH) == MonthlyCommitments(
+        0, row_count
+    )
+
+
+def test_overflow_is_all_or_error(connection: sa.Connection) -> None:
+    rows = [(str(uuid4()), MONTH, "settled", 0, MAX_CHARGE_MICROS_SGD) for _ in range(9_000)]
+    connection.exec_driver_sql(
+        "INSERT INTO budget_reservations "
+        "(id,month_key,state,reserved_micros_sgd,charged_micros_sgd) "
+        "VALUES (?,?,?,?,?)",
+        rows,
+    )
+
+    assert select_monthly_commitments(connection, month_key=MONTH) == MonthlyCommitments(
+        MAX_AGGREGATE_MICROS_SGD, 0
+    )
+
+    _insert(connection, state="settled", charged=MAX_CHARGE_MICROS_SGD)
+
+    with pytest.raises(OverflowError, match="budget_arithmetic_out_of_bounds"):
+        select_monthly_commitments(connection, month_key=MONTH)
+
+
+@pytest.mark.parametrize("month", ["", "2026-00", "2026-13", "0000-01", "20260-01", True])
+def test_month_validation_happens_before_sql(connection: sa.Connection, month: object) -> None:
+    with (
+        _sql_observer(connection) as statements,
+        pytest.raises(ValueError, match="budget_month_key_invalid"),
+    ):
+        select_monthly_commitments(connection, month_key=month)  # type: ignore[arg-type]
+    assert statements == []
+
+
+def test_excluded_reservation_id_is_strictly_typed(connection: sa.Connection) -> None:
+    with (
+        _sql_observer(connection) as statements,
+        pytest.raises(TypeError, match="budget_excluded_reservation_invalid"),
+    ):
+        select_monthly_commitments(
+            connection,
+            month_key=MONTH,
+            exclude_reservation_id="id",  # type: ignore[arg-type]
+        )
+    assert statements == []
+
+
+def test_dataclass_construction_is_strict_and_checked() -> None:
+    with pytest.raises(ValueError, match="budget_accounting_total_invalid"):
+        MonthlyCommitments(True, 0)
+    with pytest.raises(ValueError, match="budget_accounting_total_invalid"):
+        MonthlyCommitments(MAX_AGGREGATE_MICROS_SGD + 1, 0)
+    with pytest.raises(OverflowError, match="budget_arithmetic_out_of_bounds"):
+        MonthlyCommitments(MAX_AGGREGATE_MICROS_SGD, 1)
+
+
+@pytest.mark.parametrize(
+    "observed_at",
+    [
+        datetime(2026, 9, 1),
+        datetime(2026, 9, 1, tzinfo=timezone(timedelta(hours=1))),
+        "2026-09-01T00:00:00Z",
+    ],
+)
+def test_snapshot_observation_time_requires_exact_utc_datetime(
+    connection: sa.Connection, observed_at: object
+) -> None:
+    with (
+        _sql_observer(connection) as statements,
+        pytest.raises(ValueError, match="budget_observation_time_invalid"),
+    ):
+        read_budget_accounting_snapshot(connection, observed_at=observed_at)  # type: ignore[arg-type]
+    assert statements == []
+
+
+def test_snapshot_month_and_shape_are_strict() -> None:
+    commitments = MonthlyCommitments(1, 2)
+    with pytest.raises(ValueError, match="budget_snapshot_month_mismatch"):
+        BudgetAccountingSnapshot("2026-08", datetime(2026, 9, 1, tzinfo=UTC), commitments, False)
+    with pytest.raises(TypeError, match="budget_snapshot_shape_invalid"):
+        BudgetAccountingSnapshot(
+            MONTH,
+            datetime(2026, 9, 1, tzinfo=UTC),
+            commitments,
+            0,  # type: ignore[arg-type]
+        )
+
+
+def test_snapshot_uses_singapore_month_and_presence_freezes_even_malformed_payload(
+    connection: sa.Connection,
+) -> None:
+    observed_at = datetime(2026, 8, 31, 16, 0, tzinfo=UTC)
+    connection.exec_driver_sql(
+        "INSERT INTO runtime_settings(key,value_json) VALUES(?,?)",
+        ("budget.cloud_egress_freeze.2026-09", "not-json"),
+    )
+
+    snapshot = read_budget_accounting_snapshot(connection, observed_at=observed_at)
+
+    assert snapshot.month_key == "2026-09"
+    assert snapshot.observed_at == observed_at
+    assert snapshot.commitments == MonthlyCommitments(0, 0)
+    assert snapshot.cloud_egress_frozen is True
+
+
+def test_different_month_freeze_marker_does_not_freeze(connection: sa.Connection) -> None:
+    connection.exec_driver_sql(
+        "INSERT INTO runtime_settings(key,value_json) VALUES(?,?)",
+        ("budget.cloud_egress_freeze.2026-08", "true"),
+    )
+
+    snapshot = read_budget_accounting_snapshot(
+        connection, observed_at=datetime(2026, 9, 1, tzinfo=UTC)
+    )
+
+    assert snapshot.cloud_egress_frozen is False
+
+
+def test_selector_only_reads_and_does_not_end_callers_transaction(
+    connection: sa.Connection,
+) -> None:
+    statements: list[str] = []
+    transaction_events: list[str] = []
+
+    def before_execute(
+        _conn: object,
+        _cursor: object,
+        statement: str,
+        _parameters: object,
+        _context: object,
+        _executemany: bool,
+    ) -> None:
+        statements.append(statement)
+
+    def on_commit(_conn: object) -> None:
+        transaction_events.append("commit")
+
+    def on_rollback(_conn: object) -> None:
+        transaction_events.append("rollback")
+
+    sa.event.listen(connection, "before_cursor_execute", before_execute)
+    sa.event.listen(connection, "commit", on_commit)
+    sa.event.listen(connection, "rollback", on_rollback)
+    try:
+        select_monthly_commitments(connection, month_key=MONTH)
+    finally:
+        sa.event.remove(connection, "before_cursor_execute", before_execute)
+        sa.event.remove(connection, "commit", on_commit)
+        sa.event.remove(connection, "rollback", on_rollback)
+
+    assert statements
+    assert all(statement.lstrip().upper().startswith("SELECT") for statement in statements)
+    assert transaction_events == []
+    assert connection.in_transaction()
+
+
+def test_accounting_module_exists() -> None:
+    import importlib.util
+
+    assert importlib.util.find_spec("tuntun_core.services.budget.accounting") is not None
