from __future__ import annotations

# Unique module name permits collection alongside the session drain regressions.
import asyncio
import threading
from dataclasses import replace
from uuid import UUID

import pytest
from tuntun_contracts.base import canonical_bytes
from tuntun_contracts.budget import BudgetReconciliationRequest, BudgetReservationRequest
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.services.budget.guard import BudgetGuard, BudgetTurnBindingV1
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker, TurnDrain
from tuntun_core.services.providers.attempts import AttemptRunner, RetryPolicy
from tuntun_core.services.sessions.manager import SessionManager
from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator
from tuntun_testing.fake_providers import RecordingRouteAuthorizer

from tests.integration.budget.test_turn_cancellation_drain import (
    _durable_state,
    _event,
    _SyntheticReachy,
)
from tests.integration.providers.test_attempt_runner import _reasoning_template

pytest_plugins = ("tests.fixtures.provider_routes", "tests.fixtures.budget")


class _ObservedBudget:
    def __init__(self, guard: BudgetGuard, terminal: asyncio.Event) -> None:
        self.guard = guard
        self.terminal = terminal
        self.scans_after_terminal: list[bool] = []
        self.reservations: list[BudgetReservationRequest] = []

    async def reserve(self, request: BudgetReservationRequest):
        self.reservations.append(request)
        return await self.guard.reserve(request)

    async def reconcile_turn(self, request: BudgetReconciliationRequest):
        self.scans_after_terminal.append(self.terminal.is_set())
        return await self.guard.reconcile_turn(request)


@pytest.mark.asyncio
async def test_unregistered_runner_drain_discovers_commit_after_cancelled_reserve(
    route_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard = BudgetGuard(
        route_uow_factory,
        route_clock,
        catalog,
        provider_reviews,
        budget_evidence,
        hard_limit=150_000_000,
        soft_limit=100_000_000,
    )
    template = replace(_reasoning_template(), month_key=singapore_month_key(route_clock.now()))
    entered = asyncio.Event()
    allow_reserve = asyncio.Event()
    commit_entered = asyncio.Event()
    allow_commit = threading.Event()
    terminal = asyncio.Event()
    drain_entered = asyncio.Event()
    tracker = PrivacyOperationTracker(None)
    budget = _ObservedBudget(guard, terminal)
    coordinator = TurnCoordinator(
        budget, _SyntheticReachy(), route_clock, operations=tracker, tracked_join_timeout=5.0
    )
    sessions = SessionManager(coordinator)

    async def before_reserve(_template) -> None:
        entered.set()
        await allow_reserve.wait()

    runner = AttemptRunner(
        RecordingRouteAuthorizer(route_clock),
        budget,
        coordinator,
        route_clock,
        pre_reservation_authorizer=before_reserve,
        operations=tracker,
    )
    invoked: list[bool] = []

    async def invoke(_route, _consumption) -> str:
        invoked.append(True)
        raise AssertionError("cancelled reserve must never reach a provider")

    async def run_attempt() -> None:
        try:
            await runner.run(template, RetryPolicy(1, 0), invoke)
        finally:
            terminal.set()

    loop = asyncio.get_running_loop()
    original_commit = UnitOfWork.commit
    held = False

    def gated_commit(uow: UnitOfWork) -> None:
        nonlocal held
        if not held:
            held = True
            loop.call_soon_threadsafe(commit_entered.set)
            if not allow_commit.wait(5.0):
                raise TimeoutError("test commit gate was not released")
        original_commit(uow)

    monkeypatch.setattr(UnitOfWork, "commit", gated_commit)
    original_wait = TurnDrain.wait

    async def observed_wait(drain: TurnDrain, *, deadline: float) -> None:
        drain_entered.set()
        await original_wait(drain, deadline=deadline)

    monkeypatch.setattr(TurnDrain, "wait", observed_wait)
    work: asyncio.Task[None] | None = None
    cancellation: asyncio.Task[None] | None = None
    try:
        await sessions.open(template.household_id, template.turn_id)
        work = asyncio.create_task(run_attempt())
        await _event(entered)
        cancellation = asyncio.create_task(sessions.cancel(template.turn_id, "privacy"))
        await _event(drain_entered)
        assert not budget.scans_after_terminal and not cancellation.done()
        assert coordinator.tracked_attempts(template.turn_id) == frozenset()
        allow_reserve.set()
        await _event(commit_entered)
        work.cancel()
        allow_commit.set()
        with pytest.raises(asyncio.CancelledError):
            await work
        await cancellation
        request = budget.reservations[0]
        async with route_uow_factory() as uow:
            reservation_id = await uow.run_sync(
                lambda db: UUID(
                    db.exec_driver_sql(
                        "SELECT id FROM budget_reservations WHERE request_id=? AND attempt_id=?",
                        (str(request.request_id), str(request.attempt_id)),
                    ).scalar_one()
                )
            )
            await uow.rollback()
        after = await _durable_state(route_uow_factory, reservation_id)
        expected_binding = canonical_bytes(
            BudgetTurnBindingV1(
                household_id=template.household_id,
                turn_id=template.turn_id,
                request_id=request.request_id,
                attempt_id=request.attempt_id,
            )
        ).decode("utf-8")
        assert (budget.scans_after_terminal, after[0][:2]) == (
            [True],
            ("released", "finished"),
        )
        assert after[1:] == (expected_binding, 0, 0)
        assert not invoked
        assert coordinator.tracked_attempts(template.turn_id) == frozenset()
        assert (
            await guard.reconcile_turn(
                BudgetReconciliationRequest(turn_id=template.turn_id, proofs=())
            )
            == ()
        )
        assert await _durable_state(route_uow_factory, reservation_id) == after
    finally:
        allow_reserve.set()
        allow_commit.set()
        if work is not None and not work.done():
            work.cancel()
        tasks = [task for task in (work, cancellation) if task is not None]
        if tasks:
            async with asyncio.timeout(10.0):
                await asyncio.gather(*tasks, return_exceptions=True)
