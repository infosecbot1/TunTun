# privacy-turn-drain incremental review task-2-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## tests/integration/budget/test_turn_cancellation_drain.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-turn-drain-review-before/tests/integration/budget/test_turn_cancellation_drain.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/budget/test_turn_cancellation_drain.py
index e69de29..bd2765a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/privacy-turn-drain-review-before/tests/integration/budget/test_turn_cancellation_drain.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/budget/test_turn_cancellation_drain.py
@@ -0,0 +1,221 @@
+from __future__ import annotations
+
+import asyncio
+from collections.abc import Callable, Coroutine
+from typing import Any
+from uuid import UUID, uuid4
+
+import pytest
+from tuntun_contracts.base import canonical_bytes
+from tuntun_contracts.budget import (
+    BudgetReconciliationRequest,
+    BudgetReservation,
+    BudgetReservationRequest,
+    BudgetSettlement,
+    LlmUsageUnits,
+)
+from tuntun_contracts.reachy import SafetyReceipt
+from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
+from tuntun_core.services.budget.guard import BudgetGuard, BudgetTurnBindingV1
+from tuntun_core.services.budget.month import singapore_month_key
+from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, TurnCoordinator
+
+pytest_plugins = ("tests.fixtures.provider_routes", "tests.fixtures.budget")
+
+
+class _SyntheticReachy:
+    """Only the physical port is synthetic; this test cannot qualify robot safety."""
+
+    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
+        return SafetyReceipt(
+            turn_id=turn_id,
+            playback_stopped=True,
+            motion_stopped=True,
+            buffers_cleared=True,
+        )
+
+
+class _ObservedBudget:
+    def __init__(self, guard: BudgetGuard, work: asyncio.Task[None]) -> None:
+        self.guard = guard
+        self.work = work
+        self.scan_observed_terminal: list[bool] = []
+        self.requests: list[BudgetReconciliationRequest] = []
+        self.scan_completed = asyncio.Event()
+
+    async def reconcile_turn(
+        self, request: BudgetReconciliationRequest
+    ) -> tuple[BudgetSettlement, ...]:
+        self.scan_observed_terminal.append(self.work.done())
+        self.requests.append(request)
+        result = await self.guard.reconcile_turn(request)
+        self.scan_completed.set()
+        return result
+
+
+async def _durable_state(
+    factory: AsyncUnitOfWorkFactory, reservation_id: UUID
+) -> tuple[tuple[Any, ...], str, int, int]:
+    async with factory() as uow:
+
+        def read(db: Any) -> tuple[tuple[Any, ...], str, int, int]:
+            row = db.exec_driver_sql(
+                "SELECT state,transport_phase,gateway_ordering_version,"
+                "charged_micros_sgd,reconciled_at FROM budget_reservations WHERE id=?",
+                (str(reservation_id),),
+            ).one()
+            binding = db.exec_driver_sql(
+                "SELECT value_json FROM runtime_settings WHERE key=?",
+                (f"budget.turn.{reservation_id}",),
+            ).scalar_one()
+            calls = db.exec_driver_sql("SELECT count(*) FROM provider_calls").scalar_one()
+            charges = db.exec_driver_sql("SELECT count(*) FROM cost_ledger").scalar_one()
+            return tuple(row), binding, calls, charges
+
+        state = await uow.run_sync(read)
+        await uow.rollback()
+    return state
+
+
+async def _event(event: asyncio.Event) -> None:
+    async with asyncio.timeout(5.0):
+        await event.wait()
+
+
+@pytest.mark.asyncio
+async def test_cancellation_discovers_real_reservation_committed_during_tracked_cleanup(
+    route_uow_factory,
+    route_clock,
+    catalog,
+    provider_reviews,
+    budget_evidence,
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    guard = BudgetGuard(
+        route_uow_factory,
+        route_clock,
+        catalog,
+        provider_reviews,
+        budget_evidence,
+        hard_limit=150_000_000,
+        soft_limit=100_000_000,
+    )
+    turn_id = uuid4()
+    request = BudgetReservationRequest(
+        household_id=uuid4(),
+        turn_id=turn_id,
+        request_id=uuid4(),
+        attempt_id=uuid4(),
+        provider="openai",
+        model="gpt-5.6-sol",
+        category="llm",
+        usage_ceiling=LlmUsageUnits(category="llm", input_tokens=2, output_tokens=2),
+        month_key=singapore_month_key(route_clock.now()),
+    )
+    work_entered = asyncio.Event()
+    cleanup_entered = asyncio.Event()
+    allow_reserve = asyncio.Event()
+    allow_cleanup_finish = asyncio.Event()
+    reservation_committed = asyncio.Event()
+    join_entered = asyncio.Event()
+    reservations: list[BudgetReservation] = []
+
+    async def admitted_work() -> None:
+        work_entered.set()
+        try:
+            await asyncio.Event().wait()
+        except asyncio.CancelledError:
+            cleanup_entered.set()
+            await allow_reserve.wait()
+            reservations.append(await guard.reserve(request))
+            reservation_committed.set()
+            await allow_cleanup_finish.wait()
+
+    work = asyncio.create_task(admitted_work(), name="late_reservation_cleanup")
+    observed_budget = _ObservedBudget(guard, work)
+    coordinator = TurnCoordinator(
+        budget=observed_budget,
+        reachy=_SyntheticReachy(),
+        clock=route_clock,
+        tracked_join_timeout=5.0,
+    )
+    original_spawn = coordinator._spawn_owned
+    original_join = coordinator._join_tracked
+    created_before_drain: list[bool] = []
+
+    def observe_spawn(
+        factory: Callable[[], Coroutine[Any, Any, Any]], *, name: str
+    ) -> asyncio.Task[Any]:
+        if name.startswith("budget_reconciliation:"):
+            created_before_drain.append(not work.done())
+        return original_spawn(factory, name=name)
+
+    async def observe_join(
+        joined_turn_id: UUID, tasks: tuple[asyncio.Task[Any], ...]
+    ) -> tuple[asyncio.Task[Any], ...]:
+        join_entered.set()
+        return await original_join(joined_turn_id, tasks)
+
+    monkeypatch.setattr(coordinator, "_spawn_owned", observe_spawn)
+    monkeypatch.setattr(coordinator, "_join_tracked", observe_join)
+    cancellation: asyncio.Task[None] | None = None
+    try:
+        await _event(work_entered)
+        await coordinator.start(turn_id)
+        coordinator.track_task(turn_id, work)
+        cancellation = asyncio.create_task(coordinator.cancel(turn_id, "privacy"))
+        await _event(join_entered)
+        await _event(cleanup_entered)
+        # In the old barrier, synchronous creation precedes the join task's first
+        # execution. Make that premature real scan finish before reserving. The
+        # fixed barrier has no scan yet and can independently release cleanup.
+        if created_before_drain:
+            await _event(observed_budget.scan_completed)
+        allow_reserve.set()
+        await _event(reservation_committed)
+        reservation = reservations[0]
+        assert reservation.outcome in {"allow", "allow_soft_warning"}
+        expected_binding = canonical_bytes(
+            BudgetTurnBindingV1(
+                household_id=request.household_id,
+                turn_id=turn_id,
+                request_id=request.request_id,
+                attempt_id=request.attempt_id,
+            )
+        ).decode("utf-8")
+        before = await _durable_state(route_uow_factory, reservation.reservation_id)
+        assert before == (("reserved", "not_claimed", 1, None, None), expected_binding, 0, 0)
+        assert not work.done()
+        allow_cleanup_finish.set()
+        async with asyncio.timeout(10.0):
+            await asyncio.gather(work, cancellation)
+        after = await _durable_state(route_uow_factory, reservation.reservation_id)
+        # Check both actual scan ordering and durable outcome in the RED output.
+        assert (observed_budget.scan_observed_terminal, after[0][:2]) == (
+            [True],
+            ("released", "finished"),
+        )
+        assert created_before_drain == [False]
+        assert after[0][2:4] == (1, None)
+        assert after[0][4] is not None
+        assert after[1:] == (expected_binding, 0, 0)
+        assert len(observed_budget.requests) == 1
+        assert observed_budget.requests[0] == BudgetReconciliationRequest(
+            turn_id=turn_id, proofs=()
+        )
+        assert coordinator.state is CoordinatorState.IDLE
+        assert coordinator.active_turn_id() is None
+        assert coordinator.tracked_attempts(turn_id) == frozenset()
+        assert (
+            await guard.reconcile_turn(BudgetReconciliationRequest(turn_id=turn_id, proofs=()))
+            == ()
+        )
+        assert await _durable_state(route_uow_factory, reservation.reservation_id) == after
+    finally:
+        allow_reserve.set()
+        allow_cleanup_finish.set()
+        if cancellation is None:
+            work.cancel()
+        cleanup_tasks = [work] if cancellation is None else [work, cancellation]
+        async with asyncio.timeout(10.0):
+            await asyncio.gather(*cleanup_tasks, return_exceptions=True)
