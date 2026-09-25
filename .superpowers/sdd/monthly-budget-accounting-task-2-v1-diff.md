# monthly-budget-accounting incremental review task-2-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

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
