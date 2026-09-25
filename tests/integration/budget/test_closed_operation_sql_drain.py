from __future__ import annotations

import asyncio
import sys
import threading
from collections.abc import Callable, Coroutine
from dataclasses import replace
from typing import Any, Literal
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.base import canonical_bytes
from tuntun_contracts.budget import BudgetReconciliationRequest
from tuntun_contracts.provider import (
    RouteAuthorization,
    RouteAuthorizationRequest,
    RouteConsumption,
)
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.services.budget.guard import BudgetGuard, BudgetTurnBindingV1
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
from tuntun_core.services.privacy.operation_lifetime import (
    ClosedOperationProof,
    PrivacyOperationTracker,
)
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


async def _reservation_for_request(
    factory: AsyncUnitOfWorkFactory, request_id: UUID
) -> tuple[UUID, UUID]:
    async with factory() as uow:

        def read(db: Any) -> tuple[str, str]:
            row = db.exec_driver_sql(
                "SELECT id,attempt_id FROM budget_reservations WHERE request_id=?",
                (str(request_id),),
            ).one()
            return str(row[0]), str(row[1])

        row = await uow.run_sync(read)
        await uow.rollback()
    return UUID(row[0]), UUID(row[1])


@pytest.mark.asyncio
async def test_closed_observation_waits_for_cancelled_real_sql_commit_and_cleanup(
    route_uow_factory: AsyncUnitOfWorkFactory,
    route_clock: Any,
    catalog: Any,
    provider_reviews: Any,
    budget_evidence: Any,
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
    authority = PrivacyAuthorityStore(uuid4())
    if authority.is_closed:
        authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    tracker = PrivacyOperationTracker(authority)
    coordinator = TurnCoordinator(
        guard,
        _SyntheticReachy(),
        route_clock,
        privacy_authority=authority,
        operations=tracker,
    )
    sessions = SessionManager(coordinator)
    cancellation_owners: list[asyncio.Task[Any]] = []
    original_spawn_operation = sessions._spawn_operation

    def retain_cancellation_owner(
        turn_id: UUID,
        kind: Literal["finish", "cancel"],
        factory: Callable[[], Coroutine[Any, Any, Any]],
        *,
        name: str,
    ) -> asyncio.Task[Any]:
        task = original_spawn_operation(turn_id, kind, factory, name=name)
        if kind == "cancel":
            cancellation_owners.append(task)
        return task

    monkeypatch.setattr(sessions, "_spawn_operation", retain_cancellation_owner)
    template = replace(_reasoning_template(), month_key=singapore_month_key(route_clock.now()))
    authorizer = RecordingRouteAuthorizer(route_clock)
    authorization_reached: list[RouteAuthorizationRequest] = []
    provider_reached: list[tuple[RouteAuthorization, RouteConsumption]] = []

    async def reject_authorization(request: RouteAuthorizationRequest) -> RouteAuthorization:
        authorization_reached.append(request)
        raise AssertionError("cancelled reserve must never reach route authorization")

    async def reject_provider(route: RouteAuthorization, consumption: RouteConsumption) -> str:
        provider_reached.append((route, consumption))
        raise AssertionError("cancelled reserve must never reach a provider")

    monkeypatch.setattr(authorizer, "authorize", reject_authorization)
    runner = AttemptRunner(
        authorizer,
        guard,
        coordinator,
        route_clock,
        operations=tracker,
    )
    loop = asyncio.get_running_loop()
    commit_entered = asyncio.Event()
    allow_commit = threading.Event()
    proof_wait_entered = asyncio.Event()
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
    work: asyncio.Task[str] | None = None
    proof_waiter: asyncio.Task[ClosedOperationProof] | None = None
    try:
        await sessions.open(template.household_id, template.turn_id)
        work = asyncio.create_task(
            runner.run(template, RetryPolicy(1, 0), reject_provider),
            name="cancelled_real_sql_attempt",
        )
        await _event(commit_entered)

        authority.close_and_capture()
        observed = authority.state_snapshot()
        drain = tracker.observe_closed(observed)
        drain.require_current()
        assert work.cancel()

        async def wait_for_proof() -> ClosedOperationProof:
            proof_wait_entered.set()
            return await drain.wait(deadline=loop.time() + 5.0)

        proof_waiter = asyncio.create_task(wait_for_proof(), name="closed_operation_sql_proof")
        await _event(proof_wait_entered)
        assert held and not allow_commit.is_set()
        assert not work.done() and not proof_waiter.done()
        assert coordinator.tracked_attempts(template.turn_id) == frozenset()

        allow_commit.set()
        async with asyncio.timeout(10.0):
            with pytest.raises(asyncio.CancelledError):
                await work
            proof = await proof_waiter
        assert work.cancelled() and proof_waiter.done() and not proof_waiter.cancelled()
        proof.require_current(tracker=tracker)

        reservation_id, attempt_id = await _reservation_for_request(
            route_uow_factory, template.request_id
        )
        expected_binding = canonical_bytes(
            BudgetTurnBindingV1(
                household_id=template.household_id,
                turn_id=template.turn_id,
                request_id=template.request_id,
                attempt_id=attempt_id,
            )
        ).decode("utf-8")
        before = await _durable_state(route_uow_factory, reservation_id)
        assert before == (
            ("reserved", "not_claimed", 1, None, None),
            expected_binding,
            0,
            0,
        )
        assert not authorization_reached and not authorizer.attempt_ids and not provider_reached
        assert coordinator.tracked_attempts(template.turn_id) == frozenset()

        await sessions.cancel(template.turn_id, "privacy")
        after = await _durable_state(route_uow_factory, reservation_id)
        assert after[0][:2] == ("released", "finished")
        assert after[0][2:4] == (1, None)
        assert after[0][4] is not None
        assert after[1:] == (expected_binding, 0, 0)
        assert (
            await guard.reconcile_turn(
                BudgetReconciliationRequest(turn_id=template.turn_id, proofs=())
            )
            == ()
        )
        assert await _durable_state(route_uow_factory, reservation_id) == after
        assert sessions.active is None
        proof.require_current(tracker=tracker)
    finally:
        primary_error = sys.exception()
        cleanup_failures: list[BaseException] = []
        cleanup_failure_ids: set[int] = set()

        def retain_cleanup_failure(error: BaseException) -> None:
            if id(error) in cleanup_failure_ids:
                return
            cleanup_failure_ids.add(id(error))
            cleanup_failures.append(error)

        def retain_cleanup_results(results: list[Any]) -> None:
            for result in results:
                if isinstance(result, BaseException) and not isinstance(
                    result, asyncio.CancelledError
                ):
                    retain_cleanup_failure(result)

        allow_commit.set()
        if work is not None and not work.done():
            work.cancel()
        tasks = [task for task in (work, proof_waiter) if task is not None]
        if tasks:
            try:
                async with asyncio.timeout(10.0):
                    await asyncio.gather(*tasks, return_exceptions=True)
            except BaseException as error:
                retain_cleanup_failure(error)
            finally:
                try:
                    results = await asyncio.gather(*tasks, return_exceptions=True)
                except BaseException as error:
                    retain_cleanup_failure(error)
                else:
                    retain_cleanup_results(results)

        cancellation_waiter: asyncio.Task[None] | None = None
        try:
            active = sessions.active
            if active is not None:
                cancellation_waiter = asyncio.create_task(
                    sessions.cancel(active.turn_id, "test_cleanup"),
                    name="closed_operation_sql_session_cleanup",
                )
                try:
                    async with asyncio.timeout(10.0):
                        await asyncio.shield(cancellation_waiter)
                except BaseException as error:
                    retain_cleanup_failure(error)
        except BaseException as error:
            retain_cleanup_failure(error)
        finally:
            try:
                if cancellation_waiter is not None:
                    try:
                        results = await asyncio.gather(cancellation_waiter, return_exceptions=True)
                    except BaseException as error:
                        retain_cleanup_failure(error)
                    else:
                        retain_cleanup_results(results)
            finally:
                if cancellation_owners:
                    try:
                        results = await asyncio.gather(*cancellation_owners, return_exceptions=True)
                    except BaseException as error:
                        retain_cleanup_failure(error)
                    else:
                        retain_cleanup_results(results)

        if cleanup_failures:
            if primary_error is not None:
                for failure in cleanup_failures:
                    primary_error.add_note(
                        "additional closed-operation SQL witness cleanup failure: "
                        f"{type(failure).__name__}: {failure}"
                    )
            else:
                first, *additional = cleanup_failures
                for failure in additional:
                    first.add_note(
                        "additional closed-operation SQL witness cleanup failure: "
                        f"{type(failure).__name__}: {failure}"
                    )
                raise first
