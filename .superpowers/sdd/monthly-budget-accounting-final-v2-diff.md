# monthly-budget-accounting incremental review final-v2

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

## apps/core/src/tuntun_core/services/budget/guard.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/monthly-budget-accounting-review-before/apps/core/src/tuntun_core/services/budget/guard.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/budget/guard.py
index 6bb82ea..a125e77 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/monthly-budget-accounting-review-before/apps/core/src/tuntun_core/services/budget/guard.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/services/budget/guard.py
@@ -17,26 +17,30 @@ from tuntun_contracts.budget import (
     BudgetAccountingContext,
     BudgetReconciliationRequest,
     BudgetReservation,
     BudgetReservationRequest,
     BudgetSettlement,
     BudgetSettlementRequest,
     ProviderUsageReceiptV1,
     TransportProof,
     TtsUsageUnits,
 )
+from tuntun_core.services.budget.accounting import (
+    BudgetAccountingUnavailable,
+    select_monthly_commitments,
+)
 from tuntun_core.services.budget.evidence import (
     BudgetEvidenceQuarantined,
     parse_usage_units_json,
 )
 from tuntun_core.services.budget.month import singapore_month_key
-from tuntun_core.services.budget.pricing import MAX_AGGREGATE_MICROS_SGD, Pricing, checked_add
+from tuntun_core.services.budget.pricing import Pricing, checked_add
 from tuntun_core.services.storage_time import utc_storage
 
 BudgetOutcome = Literal[
     "allow",
     "allow_soft_warning",
     "deny_hard_limit",
     "deny_unknown_price",
     "deny_cloud_egress_frozen",
 ]
 DEFAULT_RESERVATION_EXPIRY_SECONDS = 900
@@ -111,32 +115,21 @@ class BudgetGuard:
         def reserve_locked(db: Any) -> BudgetReservation:
             self._reviews.require_current(db, request.provider, request.model, purpose, now)
             freeze_key = f"budget.cloud_egress_freeze.{request.month_key}"
             frozen = (
                 db.exec_driver_sql(
                     "SELECT 1 FROM runtime_settings WHERE key=?",
                     (freeze_key,),
                 ).fetchone()
                 is not None
             )
-            rows = db.exec_driver_sql(
-                "SELECT state,reserved_micros_sgd,charged_micros_sgd "
-                "FROM budget_reservations WHERE month_key=? "
-                "AND state IN ('reserved','sent','settled')",
-                (request.month_key,),
-            ).fetchall()
-            total = 0
-            for state, reserved, charged in rows:
-                amount = charged if state == "settled" else reserved
-                if amount is None:
-                    raise PermissionError("budget_terminal_amount_missing")
-                total = checked_add(total, int(amount))
+            total = select_monthly_commitments(db, month_key=request.month_key).committed_micros_sgd
             authoritative = 0 if quote is None else quote.amount_micros_sgd
             if not 0 <= authoritative <= MAX_CHARGE_MICROS_SGD:
                 raise OverflowError("budget_arithmetic_out_of_bounds")
             projected = checked_add(total, authoritative)
             warning_key = f"budget.soft_warning.{request.month_key}"
             warned = (
                 db.exec_driver_sql(
                     "SELECT 1 FROM runtime_settings WHERE key=?",
                     (warning_key,),
                 ).fetchone()
@@ -545,34 +538,34 @@ class BudgetGuard:
             actual = self._pricing.amount_from_snapshot(snapshot, receipt.billable_usage)
         conservative = force_conservative or actual is None or receipt_is_full_reservation
         if conservative:
             charged = max(reserved, 0 if actual is None else actual)
         elif actual is None:
             raise BudgetEvidenceQuarantined("provider_usage_missing_unknown_overage")
         else:
             charged = actual
         if not 0 <= charged <= MAX_CHARGE_MICROS_SGD:
             raise BudgetEvidenceQuarantined("provider_usage_out_of_range_unknown_overage")
-        rows = db.exec_driver_sql(
-            "SELECT id,state,reserved_micros_sgd,charged_micros_sgd "
-            "FROM budget_reservations WHERE month_key=? AND id<>? "
-            "AND state IN ('reserved','sent','settled')",
-            (reservation["month_key"], str(request.reservation_id)),
-        ).fetchall()
-        monthly_after = charged
-        if monthly_after > MAX_AGGREGATE_MICROS_SGD:
-            raise OverflowError("budget_arithmetic_out_of_bounds")
-        for _id, state, other_reserved, other_charged in rows:
-            amount = other_charged if state == "settled" else other_reserved
-            if amount is None:
-                raise BudgetEvidenceQuarantined("budget_total_missing_unknown_overage")
-            monthly_after = checked_add(monthly_after, int(amount))
+        try:
+            other_commitments = select_monthly_commitments(
+                db,
+                month_key=reservation["month_key"],
+                exclude_reservation_id=request.reservation_id,
+            )
+        except BudgetAccountingUnavailable as error:
+            reason = (
+                "budget_total_missing_unknown_overage"
+                if str(error) == "budget_terminal_amount_missing"
+                else "budget_total_invalid_unknown_overage"
+            )
+            raise BudgetEvidenceQuarantined(reason) from error
+        monthly_after = checked_add(charged, other_commitments.committed_micros_sgd)
         estimate_overrun = charged > reserved
         hard_cap_exceeded = monthly_after > self._hard_limit
         freeze_reason = (
             "hard_cap_actual_exceeded"
             if hard_cap_exceeded
             else "estimate_overrun"
             if estimate_overrun
             else None
         )
         changed = db.exec_driver_sql(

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

## tests/integration/budget/test_accounting_snapshot.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/monthly-budget-accounting-review-before/tests/integration/budget/test_accounting_snapshot.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/budget/test_accounting_snapshot.py
index e69de29..d6bc775 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/monthly-budget-accounting-review-before/tests/integration/budget/test_accounting_snapshot.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/budget/test_accounting_snapshot.py
@@ -0,0 +1,487 @@
+from __future__ import annotations
+
+import importlib
+import importlib.util
+from dataclasses import dataclass
+from datetime import timedelta
+from typing import Any
+from uuid import UUID, uuid4
+
+import pytest
+from tuntun_contracts.budget import (
+    BudgetReservationRequest,
+    LlmUsageUnits,
+    TransportProof,
+)
+from tuntun_core.services.budget.guard import BudgetGuard
+from tuntun_core.services.providers.gateway import ProviderUsageUnknownError
+from tuntun_core.services.storage_time import utc_storage
+
+pytest_plugins = ("tests.fixtures.provider_egress",)
+
+
+@dataclass(frozen=True, slots=True)
+class _Snapshot:
+    month_key: str
+    observed_at: Any
+    settled: int
+    outstanding: int
+    committed: int
+    frozen: bool
+
+    @property
+    def commitments(self) -> _Snapshot:
+        return self
+
+    @property
+    def settled_charges_micros_sgd(self) -> int:
+        return self.settled
+
+    @property
+    def outstanding_reservations_micros_sgd(self) -> int:
+        return self.outstanding
+
+    @property
+    def committed_micros_sgd(self) -> int:
+        return self.committed
+
+    @property
+    def cloud_egress_frozen(self) -> bool:
+        return self.frozen
+
+
+def _accounting_module() -> Any:
+    module_name = "tuntun_core.services.budget.accounting"
+    assert importlib.util.find_spec(module_name) is not None, (
+        "monthly budget accounting must provide the shared production snapshot module"
+    )
+    return importlib.import_module(module_name)
+
+
+def _snapshot_values(snapshot: Any) -> tuple[str, Any, int, int, int, bool]:
+    return (
+        snapshot.month_key,
+        snapshot.observed_at,
+        snapshot.commitments.settled_charges_micros_sgd,
+        snapshot.commitments.outstanding_reservations_micros_sgd,
+        snapshot.commitments.committed_micros_sgd,
+        snapshot.cloud_egress_frozen,
+    )
+
+
+async def _snapshot(async_uow_factory: Any, observed_at: Any) -> _Snapshot:
+    read_budget_accounting_snapshot = _accounting_module().read_budget_accounting_snapshot
+    async with async_uow_factory() as uow:
+        values = await uow.run_sync(
+            lambda transaction: _snapshot_values(
+                read_budget_accounting_snapshot(
+                    transaction,
+                    observed_at=observed_at,
+                )
+            )
+        )
+        await uow.rollback()
+    return _Snapshot(*values)
+
+
+def _llm_request(
+    *,
+    month_key: str,
+    household_id: UUID | None = None,
+    turn_id: UUID | None = None,
+) -> BudgetReservationRequest:
+    return BudgetReservationRequest(
+        household_id=household_id or uuid4(),
+        turn_id=turn_id or uuid4(),
+        request_id=uuid4(),
+        attempt_id=uuid4(),
+        provider="openai",
+        model="gpt-5.6-sol",
+        category="llm",
+        usage_ceiling=LlmUsageUnits(
+            category="llm",
+            input_tokens=1,
+            output_tokens=0,
+        ),
+        month_key=month_key,
+    )
+
+
+@pytest.mark.asyncio
+async def test_actual_reservation_snapshot_is_read_only_and_caller_transaction_scoped(
+    production_provider_gateway_case: Any,
+    async_uow_factory: Any,
+    route_clock: Any,
+) -> None:
+    case = await production_provider_gateway_case()
+    reservation = await case.reservation_row()
+
+    persisted_before = await _snapshot(async_uow_factory, route_clock.now())
+
+    assert persisted_before.month_key == "2026-08"
+    assert persisted_before.observed_at == route_clock.now()
+    assert persisted_before.cloud_egress_frozen is False
+    assert (
+        persisted_before.commitments.outstanding_reservations_micros_sgd
+        == reservation.reserved_micros_sgd
+        == case.exact_snapshot_price
+    )
+    assert persisted_before.commitments.settled_charges_micros_sgd == 0
+    assert persisted_before.commitments.committed_micros_sgd == reservation.reserved_micros_sgd
+
+    read_budget_accounting_snapshot = _accounting_module().read_budget_accounting_snapshot
+    freeze_key = f"budget.cloud_egress_freeze.{persisted_before.month_key}"
+    async with async_uow_factory() as uow:
+
+        def read_inside_caller_transaction(
+            transaction: Any,
+        ) -> tuple[tuple[str, Any, int, int, int, bool], tuple[int, ...]]:
+            transaction.exec_driver_sql(
+                "INSERT INTO runtime_settings(key,value_json,version,updated_at) "
+                "VALUES(?, '{}', 1, ?)",
+                (freeze_key, utc_storage(route_clock.now())),
+            )
+            counts_before = tuple(
+                int(transaction.exec_driver_sql(f"SELECT count(*) FROM {table}").scalar_one())
+                for table in ("budget_reservations", "cost_ledger", "runtime_settings")
+            )
+            snapshot = _snapshot_values(
+                read_budget_accounting_snapshot(
+                    transaction,
+                    observed_at=route_clock.now(),
+                )
+            )
+            counts_after = tuple(
+                int(transaction.exec_driver_sql(f"SELECT count(*) FROM {table}").scalar_one())
+                for table in ("budget_reservations", "cost_ledger", "runtime_settings")
+            )
+            assert counts_after == counts_before
+            return snapshot, counts_after
+
+        transactional_values, row_counts = await uow.run_sync(read_inside_caller_transaction)
+        transactional_snapshot = _Snapshot(*transactional_values)
+        assert row_counts[0] >= 1
+        assert transactional_snapshot.cloud_egress_frozen is True
+        await uow.rollback()
+
+    persisted_after = await _snapshot(async_uow_factory, route_clock.now())
+    async with async_uow_factory() as uow:
+        freeze_count = await uow.run_sync(
+            lambda transaction: int(
+                transaction.exec_driver_sql(
+                    "SELECT count(*) FROM runtime_settings WHERE key=?",
+                    (freeze_key,),
+                ).scalar_one()
+            )
+        )
+        await uow.rollback()
+
+    assert freeze_count == 0
+    assert persisted_after == persisted_before
+
+
+@pytest.mark.asyncio
+async def test_marked_sent_reservation_settles_conservatively_in_snapshot(
+    production_provider_gateway_case: Any,
+    async_uow_factory: Any,
+    route_clock: Any,
+) -> None:
+    case = await production_provider_gateway_case()
+    reserved = case.exact_snapshot_price
+
+    await case.mark_sent()
+    sent_snapshot = await _snapshot(async_uow_factory, route_clock.now())
+    settlement = await case.settle()
+    settled_snapshot = await _snapshot(async_uow_factory, route_clock.now())
+
+    assert sent_snapshot.commitments.outstanding_reservations_micros_sgd == reserved
+    assert sent_snapshot.commitments.settled_charges_micros_sgd == 0
+    assert settlement.conservative_estimate_used is True
+    assert settlement.charged_micros_sgd == reserved
+    assert settled_snapshot.commitments.outstanding_reservations_micros_sgd == 0
+    assert settled_snapshot.commitments.settled_charges_micros_sgd == reserved
+    assert settled_snapshot.commitments.committed_micros_sgd == reserved
+    assert await case.ledger_count() == 1
+
+
+@pytest.mark.asyncio
+async def test_never_sent_release_removes_actual_reservation_from_snapshot(
+    production_provider_gateway_case: Any,
+    async_uow_factory: Any,
+    route_clock: Any,
+) -> None:
+    case = await production_provider_gateway_case()
+    reserved_snapshot = await _snapshot(async_uow_factory, route_clock.now())
+    proof = TransportProof(
+        reservation_id=case.route.budget_reservation_id,
+        attempt_id=case.route.attempt_id,
+        disposition="never_sent",
+        observed_at=route_clock.now(),
+        evidence_code="synthetic_connect_failure",
+    )
+
+    await case.budget_guard.release_unsent(
+        case.route.budget_reservation_id,
+        case.route.attempt_id,
+        proof,
+    )
+    released_snapshot = await _snapshot(async_uow_factory, route_clock.now())
+
+    assert reserved_snapshot.commitments.committed_micros_sgd == case.exact_snapshot_price
+    assert released_snapshot.commitments.outstanding_reservations_micros_sgd == 0
+    assert released_snapshot.commitments.settled_charges_micros_sgd == 0
+    assert released_snapshot.commitments.committed_micros_sgd == 0
+    assert (await case.proof_rows())[0][0] == "released"
+    assert await case.ledger_count() == 0
+
+
+@pytest.mark.asyncio
+async def test_exact_soft_and_hard_caps_match_persisted_snapshot(
+    async_uow_factory: Any,
+    route_clock: Any,
+    catalog: Any,
+    provider_reviews: Any,
+    budget_evidence: Any,
+) -> None:
+    guard = BudgetGuard(
+        async_uow_factory,
+        route_clock,
+        catalog,
+        provider_reviews,
+        budget_evidence,
+        hard_limit=12,
+        soft_limit=6,
+    )
+    household_id, turn_id = uuid4(), uuid4()
+
+    exact_soft = await guard.reserve(
+        _llm_request(
+            month_key="2026-08",
+            household_id=household_id,
+            turn_id=turn_id,
+        )
+    )
+    soft_snapshot = await _snapshot(async_uow_factory, route_clock.now())
+    exact_hard = await guard.reserve(
+        _llm_request(
+            month_key="2026-08",
+            household_id=household_id,
+            turn_id=turn_id,
+        )
+    )
+    hard_snapshot = await _snapshot(async_uow_factory, route_clock.now())
+    above_hard = await guard.reserve(
+        _llm_request(
+            month_key="2026-08",
+            household_id=household_id,
+            turn_id=turn_id,
+        )
+    )
+    denied_snapshot = await _snapshot(async_uow_factory, route_clock.now())
+
+    assert exact_soft.amount_micros_sgd == 6
+    assert exact_soft.outcome == "allow"
+    assert soft_snapshot.commitments.committed_micros_sgd == 6
+    assert exact_hard.amount_micros_sgd == 6
+    assert exact_hard.outcome == "allow_soft_warning"
+    assert hard_snapshot.commitments.committed_micros_sgd == 12
+    assert above_hard.amount_micros_sgd == 0
+    assert above_hard.outcome == "deny_hard_limit"
+    assert denied_snapshot == hard_snapshot
+
+
+@pytest.mark.asyncio
+async def test_expired_open_reservation_contributes_until_reconciled_and_is_month_scoped(
+    production_provider_gateway_case: Any,
+    async_uow_factory: Any,
+    route_clock: Any,
+) -> None:
+    case = await production_provider_gateway_case()
+    route_clock.advance(timedelta(seconds=901))
+
+    expired_open = await _snapshot(async_uow_factory, route_clock.now())
+
+    assert expired_open.month_key == "2026-08"
+    assert expired_open.commitments.committed_micros_sgd == case.exact_snapshot_price
+
+    route_clock.advance(timedelta(days=5))
+    next_month = await _snapshot(async_uow_factory, route_clock.now())
+    async with async_uow_factory() as uow:
+        retained = await uow.run_sync(
+            lambda transaction: tuple(
+                transaction.exec_driver_sql(
+                    "SELECT month_key,state FROM budget_reservations WHERE id=?",
+                    (str(case.route.budget_reservation_id),),
+                ).one()
+            )
+        )
+        await uow.rollback()
+
+    assert next_month.month_key == "2026-09"
+    assert next_month.commitments.committed_micros_sgd == 0
+    assert retained == ("2026-08", "reserved")
+
+
+@pytest.mark.asyncio
+async def test_missing_successful_usage_freezes_snapshot_without_settled_charge(
+    production_provider_gateway_case: Any,
+    async_uow_factory: Any,
+    route_clock: Any,
+) -> None:
+    case = await production_provider_gateway_case(valid_usage=False)
+
+    with pytest.raises(ProviderUsageUnknownError):
+        await case.invoke()
+    with pytest.raises(PermissionError, match="provider_usage_missing_unknown_overage"):
+        await case.settle()
+
+    snapshot = await _snapshot(async_uow_factory, route_clock.now())
+
+    assert snapshot.cloud_egress_frozen is True
+    assert snapshot.commitments.outstanding_reservations_micros_sgd == (case.exact_snapshot_price)
+    assert snapshot.commitments.settled_charges_micros_sgd == 0
+    assert snapshot.commitments.committed_micros_sgd == case.exact_snapshot_price
+    assert await case.ledger_count() == 0
+    assert case.freeze_receipt.overage_known is False
+
+
+@pytest.mark.asyncio
+async def test_guard_reserve_consumes_strict_shared_selector(
+    async_uow_factory: Any,
+    route_clock: Any,
+    catalog: Any,
+    provider_reviews: Any,
+    budget_evidence: Any,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    accounting = _accounting_module()
+    guard_module = importlib.import_module("tuntun_core.services.budget.guard")
+    calls: list[tuple[str, UUID | None]] = []
+
+    def tracking_selector(
+        transaction: Any,
+        *,
+        month_key: str,
+        exclude_reservation_id: UUID | None = None,
+    ) -> Any:
+        calls.append((month_key, exclude_reservation_id))
+        return accounting.select_monthly_commitments(
+            transaction,
+            month_key=month_key,
+            exclude_reservation_id=exclude_reservation_id,
+        )
+
+    monkeypatch.setattr(
+        guard_module,
+        "select_monthly_commitments",
+        tracking_selector,
+        raising=False,
+    )
+    guard = BudgetGuard(
+        async_uow_factory,
+        route_clock,
+        catalog,
+        provider_reviews,
+        budget_evidence,
+        hard_limit=150_000_000,
+    )
+    reservation = await guard.reserve(_llm_request(month_key="2026-08"))
+
+    assert reservation.outcome == "allow"
+    assert reservation.amount_micros_sgd == 6
+    assert calls == [("2026-08", None)]
+
+
+@pytest.mark.asyncio
+async def test_guard_settlement_consumes_shared_selector_with_exact_exclusion(
+    production_provider_gateway_case: Any,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    accounting = _accounting_module()
+    guard_module = importlib.import_module("tuntun_core.services.budget.guard")
+    calls: list[tuple[str, UUID | None]] = []
+
+    def tracking_selector(
+        transaction: Any,
+        *,
+        month_key: str,
+        exclude_reservation_id: UUID | None = None,
+    ) -> Any:
+        calls.append((month_key, exclude_reservation_id))
+        return accounting.select_monthly_commitments(
+            transaction,
+            month_key=month_key,
+            exclude_reservation_id=exclude_reservation_id,
+        )
+
+    monkeypatch.setattr(
+        guard_module,
+        "select_monthly_commitments",
+        tracking_selector,
+        raising=False,
+    )
+    settling = await production_provider_gateway_case(valid_usage=True)
+    other = await production_provider_gateway_case(valid_usage=True)
+    assert other.route.budget_reservation_id != settling.route.budget_reservation_id
+    calls.clear()
+    await settling.invoke()
+    result = await settling.settle()
+
+    assert result.charged_micros_sgd > 0
+    assert calls == [("2026-08", settling.route.budget_reservation_id)]
+    assert await settling.ledger_count() == 1
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize(
+    ("selector_error", "quarantine_reason"),
+    (
+        (
+            "budget_terminal_amount_missing",
+            "budget_total_missing_unknown_overage",
+        ),
+        (
+            "budget_accounting_amount_invalid",
+            "budget_total_invalid_unknown_overage",
+        ),
+    ),
+)
+async def test_guard_settlement_maps_monthly_accounting_unavailable_and_freezes(
+    production_provider_gateway_case: Any,
+    monkeypatch: pytest.MonkeyPatch,
+    selector_error: str,
+    quarantine_reason: str,
+) -> None:
+    """Mapping-only injection; transitions and durable effects use the real guard/DB."""
+    case = await production_provider_gateway_case(valid_usage=True)
+    await case.invoke()
+    before = await case.proof_rows()
+    accounting = _accounting_module()
+    guard_module = importlib.import_module("tuntun_core.services.budget.guard")
+
+    def unavailable_selector(
+        transaction: Any,
+        *,
+        month_key: str,
+        exclude_reservation_id: UUID | None = None,
+    ) -> Any:
+        del transaction
+        assert month_key == "2026-08"
+        assert exclude_reservation_id == case.route.budget_reservation_id
+        raise accounting.BudgetAccountingUnavailable(selector_error)
+
+    monkeypatch.setattr(
+        guard_module,
+        "select_monthly_commitments",
+        unavailable_selector,
+        raising=False,
+    )
+
+    with pytest.raises(PermissionError, match=f"^{quarantine_reason}$"):
+        await case.settle()
+
+    assert await case.proof_rows() == before
+    assert await case.ledger_count() == 0
+    assert case.cloud_egress_frozen is True
+    assert case.freeze_receipt.reason_code == quarantine_reason
+    assert case.freeze_receipt.overage_known is False

## docs/superpowers/specs/2026-09-21-monthly-budget-accounting-design.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/monthly-budget-accounting-review-before/docs/superpowers/specs/2026-09-21-monthly-budget-accounting-design.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-monthly-budget-accounting-design.md
index 07f0921..027e3c5 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/monthly-budget-accounting-review-before/docs/superpowers/specs/2026-09-21-monthly-budget-accounting-design.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-monthly-budget-accounting-design.md
@@ -110,14 +110,14 @@ Independent task and integrated review are required before offline acceptance.
 No Git writes, installs, new dependencies, listener, real browser, live database,
 Keychain, provider, VPN or robot access. Preserve the dirty worktree and completed
 components. Only source/docs and existing offline validation are authorized.
 
 - [x] Existing source and accounting consumers inspected.
 - [x] Alternatives compared; shared canonical accounting selected.
 - [x] No new permissions, provider state semantics or limit policy introduced.
 - [x] No visual question; browser companion is unnecessary.
 - [x] Design presented and covered by small-change preapproval.
 - [x] Self-review: historical usage and public readiness remain separate.
-- [ ] Implementation, tests and independent reviews complete.
+- [x] Implementation, tests and independent reviews complete.
 
 Provider review/pricing/public timestamp contract reconciliation, owner API/UI
 integration and actual installed/home acceptance remain required full-goal work.

## docs/superpowers/plans/2026-09-21-monthly-budget-accounting.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/monthly-budget-accounting-review-before/docs/superpowers/plans/2026-09-21-monthly-budget-accounting.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-monthly-budget-accounting.md
index a44860a..14ba319 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/monthly-budget-accounting-review-before/docs/superpowers/plans/2026-09-21-monthly-budget-accounting.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-monthly-budget-accounting.md
@@ -19,31 +19,31 @@
 - Root owns docs, plan status and preservation bookkeeping. Task 1 owns accounting.py and its unit test. Task 2 owns guard.py and its new integration test. Task 2 may prepare tests in parallel but changes guard only after Task 1 acceptance.
 
 ## Task 1: Add the canonical selector and current-month snapshot
 
 **Files:**
 - Create `apps/core/src/tuntun_core/services/budget/accounting.py`.
 - Create `tests/unit/budget/test_accounting.py`.
 
 **Interfaces:** Consume `UnitOfWorkProtocol`, `MAX_CHARGE_MICROS_SGD`, `checked_add`, `MAX_AGGREGATE_MICROS_SGD`, and `singapore_month_key`. Produce the five interfaces defined in the design document, with exact names and keyword arguments.
 
-- [ ] **Write and observe RED.** Tests resolve the module with `importlib.util.find_spec`, assert it exists inside the test, then import it; initial failure must be the absent implementation assertion, not collection failure. Use real in-memory SQLite tables with the three accounting columns plus id/month/state. A mixed-month example asserts settled=13, outstanding=18, committed=31 for one settled(13), one reserved(7), one sent(11); released/denied/other-month rows contribute zero.
+- [x] **Write and observe RED.** Tests resolve the module with `importlib.util.find_spec`, assert it exists inside the test, then import it; initial failure must be the absent implementation assertion, not collection failure. Use real in-memory SQLite tables with id/month/state plus the two accounting amount columns, reserved_micros_sgd and charged_micros_sgd. A mixed-month example asserts settled=13, outstanding=18, committed=31 for one settled(13), one reserved(7), one sent(11); released/denied/other-month rows contribute zero.
 
 ```python
 def test_accounting_module_exists():
     import importlib.util
     assert importlib.util.find_spec("tuntun_core.services.budget.accounting") is not None
 ```
 
 Run `.venv/bin/pytest tests/unit/budget/test_accounting.py -q --tb=short` and record the intended failure.
 
-- [ ] **Implement the strict data types and SQL selectors.** Use this structure; complete strict construction follows the exact validations below, not permissive coercion:
+- [x] **Implement the strict data types and SQL selectors.** Use this structure; complete strict construction follows the exact validations below, not permissive coercion:
 
 ```python
 from dataclasses import dataclass
 from datetime import datetime, timedelta
 from uuid import UUID
 import re
 
 from tuntun_contracts.budget import MAX_CHARGE_MICROS_SGD
 from tuntun_core.services.budget.month import singapore_month_key
 from tuntun_core.services.budget.pricing import MAX_AGGREGATE_MICROS_SGD, checked_add
@@ -139,48 +139,65 @@ def read_budget_accounting_snapshot(
     )
     try:
         frozen = cursor.fetchone() is not None
     finally:
         cursor.close()
     return BudgetAccountingSnapshot(month_key, observed_at, commitments, frozen)
 ```
 
 The code is an implementation starting point, not an exemption from correctness review. Close result resources on all selector paths. Tests must distinguish input validation before SQL, integer validation, individual bounds, combined overflow, and all-or-error behavior; fixture SQLite integer storage naturally turns Python bool into int, so strict bool construction should be tested at the dataclass boundary rather than claimed as persisted bool detection.
 
-- [ ] **Run GREEN and extend coverage.** Cover empty/zero; each state; other month; exact exclusion; 257 and 5,001 rows; 9,001 maximum-size contributions causing overflow; settled missing charge; float/text/negative/above-bound amount; canonical month/year and UTC validation; Singapore UTC-16:00 rollover; malformed freeze payload still frozen; a different-month marker not frozen; no write or transaction-end statement. Use a SQL statement observer on real SQLite for transaction ownership, not a mock-only success proof.
+- [x] **Run GREEN and extend coverage.** Cover empty/zero; each state; other month; exact exclusion; 257 and 5,001 rows; 9,001 maximum-size contributions causing overflow; settled missing charge; float/text/negative/above-bound amount; canonical month/year and UTC validation; Singapore UTC-16:00 rollover; malformed freeze payload still frozen; a different-month marker not frozen; no write or transaction-end statement. Use a SQL statement observer on real SQLite for transaction ownership, not a mock-only success proof.
 
 Run `.venv/bin/pytest tests/unit/budget/test_accounting.py -q --tb=short` plus scoped Ruff/format and strict mypy. Record exact output and warnings. Do not commit. Report to `.superpowers/sdd/monthly-budget-accounting-task-1-report.md` and freeze owned files for independent review.
 
 ## Task 2: Integrate the shared selector with actual budget transitions
 
 **Files:**
 - Modify `apps/core/src/tuntun_core/services/budget/guard.py` only at imports and the monthly aggregation loops in `reserve_locked` and `_settle_locked`.
 - Create `tests/integration/budget/test_accounting_snapshot.py`.
 
 **Interfaces:** Consume `select_monthly_commitments(transaction, *, month_key, exclude_reservation_id=None)` and the read-only snapshot from Task 1. Existing BudgetGuard APIs, budget DTOs, pricing/review/evidence contracts and historical usage behavior remain unchanged.
 
-- [ ] **Prepare RED integration coverage in parallel.** Use existing synthetic `tests.fixtures.provider_egress`/budget fixtures and private SQLCipher. Resolve the absent snapshot through a runtime assertion as in Task 1; observe a failing snapshot integration case before implementation. Own only the new test file until Task 1 is accepted. Do not import test fixtures through a new package/dependency or use installed state.
+- [x] **Prepare RED integration coverage in parallel.** Use existing synthetic `tests.fixtures.provider_egress`/budget fixtures and private SQLCipher. Resolve the absent snapshot through a runtime assertion as in Task 1; observe a failing snapshot integration case before implementation. Own only the new test file until Task 1 is accepted. Do not import test fixtures through a new package/dependency or use installed state.
+
+Execution note: Task 1's module became available before Task 2's first run.
+The recorded behavioral RED instead proves the unchanged guard does not consume
+the shared selector or map its missing/invalid errors (four focused failures).
+The report separates initial test-authoring mistakes from this intended RED.
 
 ```python
-async with async_uow_factory() as uow:
-    snapshot = await uow.run_sync(
-        lambda tx: read_budget_accounting_snapshot(tx, observed_at=route_clock.now())
+def read_totals(tx):
+    snapshot = read_budget_accounting_snapshot(tx, observed_at=route_clock.now())
+    return (
+        snapshot.commitments.outstanding_reservations_micros_sgd,
+        snapshot.commitments.settled_charges_micros_sgd,
+        snapshot.commitments.committed_micros_sgd,
     )
+
+async with async_uow_factory() as uow:
+    outstanding, settled, committed = await uow.run_sync(read_totals)
     await uow.rollback()
-assert snapshot.commitments.outstanding_reservations_micros_sgd == reservation.amount_micros_sgd
-assert snapshot.commitments.settled_charges_micros_sgd == 0
-assert snapshot.commitments.committed_micros_sgd == reservation.amount_micros_sgd
+assert outstanding == reservation.amount_micros_sgd
+assert settled == 0
+assert committed == reservation.amount_micros_sgd
 ```
 
+Consume the service dataclass inside the synchronous callback and return only
+supported primitive values across the existing async UoW boundary. Its closed
+result-type policy is unchanged; do not register or broaden accepted types for
+this helper. The original direct-dataclass example was corrected after actual
+integration demonstrated that boundary rejection.
+
 `BudgetReservation.amount_micros_sgd` is the verified current returned contract field. Tests must prove an actual reservation, not fabricate a success DTO. Cover reserve -> mark-sent -> conservative settlement, never-sent release, exact soft/hard caps, existing open-expiry and month retention, and an actual missing-successful-usage quarantine with freeze but no settled ledger charge. Compare persisted snapshots before/after caller rollback; a snapshot read must not create rows or end the caller transaction.
 
-- [ ] **After Task 1 review, replace the two monthly loops.** In reserve, preserve the existing freeze lookup/order and use:
+- [x] **After Task 1 review, replace the two monthly loops.** In reserve, preserve the existing freeze lookup/order and use:
 
 ```python
 total = select_monthly_commitments(db, month_key=request.month_key).committed_micros_sgd
 ```
 
 In settlement, preserve the new-charge bound check and existing downstream effects. Replace the old excluded-row loop with:
 
 ```python
 try:
     other_commitments = select_monthly_commitments(
@@ -192,27 +209,27 @@ except BudgetAccountingUnavailable as error:
         "budget_total_missing_unknown_overage"
         if str(error) == "budget_terminal_amount_missing"
         else "budget_total_invalid_unknown_overage"
     )
     raise BudgetEvidenceQuarantined(reason) from error
 monthly_after = checked_add(charged, other_commitments.committed_micros_sgd)
 ```
 
 No changes to policy thresholds, evidence verification, reservation or ledger writes, accounting states, alerts or freeze recording. Add import names from accounting.py. Preserve OverflowError rather than replacing it with an apparently successful unavailable result.
 
-- [ ] **Run covering tests once source is stable.**
+- [x] **Run covering tests once source is stable.**
 
 ```text
 .venv/bin/pytest tests/integration/budget/test_accounting_snapshot.py tests/unit/budget/test_accounting.py tests/unit/budget/test_boundaries.py tests/unit/budget/test_settlement.py tests/unit/budget/test_month_boundary.py tests/integration/budget/test_hard_stop.py tests/integration/budget/test_expiry_reconciliation.py tests/integration/test_usage_view.py tests/integration/test_operational_sql_views.py -q --tb=short
 ```
 
 Record all results, warnings and any actual running handle; do not restart a live test on an observation timeout. Run scoped Ruff/format and strict mypy. Do not commit. Report to `.superpowers/sdd/monthly-budget-accounting-task-2-report.md` and freeze both owned files for independent review.
 
 ## Root acceptance and follow-through
 
-- [ ] Capture a unique `monthly-budget-accounting` preservation baseline before source edits; never overwrite an earlier baseline.
-- [ ] Read and resolve task reviews, including any cross-task evidence conditions.
-- [ ] Run a combined frozen-source test gate, inspect actual results, and run applicable static checks.
-- [ ] Obtain final integrated review, verify reviewed hashes and preservation/unchanged HEAD/index.
-- [ ] Record bounded offline acceptance only after those gates. Leave the full Phase 1 goal active and explicitly retain owner budget/provider API/UI, public evidence/timestamp semantics and home acceptance as unfinished work.
+- [x] Capture a unique `monthly-budget-accounting` preservation baseline before source edits; never overwrite an earlier baseline.
+- [x] Read and resolve task reviews, including any cross-task evidence conditions.
+- [x] Run a combined frozen-source test gate, inspect actual results, and run applicable static checks.
+- [x] Obtain final integrated review, verify reviewed hashes and preservation/unchanged HEAD/index.
+- [x] Record bounded offline acceptance only after those gates. Leave the full Phase 1 goal active and explicitly retain owner budget/provider API/UI, public evidence/timestamp semantics and home acceptance as unfinished work.
 
 Plan self-review: all design requirements map to Tasks 1/2 and root gates. Ordinary internal decomposition does not change pending guardian-capability or VPN decisions. No user choice between execution modes is needed because the user already requested maximum safe parallelism. The standing keep-as-is/no-Git-write instruction overrides skill commit steps.
