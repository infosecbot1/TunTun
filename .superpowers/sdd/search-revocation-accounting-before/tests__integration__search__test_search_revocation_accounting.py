from __future__ import annotations

from datetime import timedelta
from typing import cast
from uuid import uuid4

import pytest
from tuntun_contracts.budget import BudgetReservationRequest, WebSearchUsageUnits
from tuntun_contracts.search import SearchRouteAuthorization
from tuntun_core.adapters.sqlcipher.identity_repositories import SqlProviderCallsRevocationPort
from tuntun_core.services.budget.guard import BudgetGuard
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.providers.call_repository import ProviderCallRepository
from tuntun_core.services.providers.redaction_repository import RedactionReceiptRepository
from tuntun_core.services.search.route_authorization import SqlSearchRouteAuthorizations
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWorkFactory

from tests.integration.search.test_search_route_persistence import route as route_fixture

pytest_plugins = ("tests.fixtures.provider_routes", "tests.fixtures.budget")


@pytest.mark.asyncio
@pytest.mark.parametrize("transport_phase", ("marked_sent", "network_invocation_starting"))
async def test_revoked_search_call_books_conservative_settlement_atomically(
    route_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
    transport_phase: str,
) -> None:
    """A terminal reservation alone must not masquerade as booked accounting."""
    factory = route_uow_factory
    now = route_clock.now()
    guard = BudgetGuard(
        factory,
        route_clock,
        catalog,
        provider_reviews,
        budget_evidence,
        hard_limit=150_000_000,
        soft_limit=100_000_000,
    )
    request_id, attempt_id, household_id, turn_id = (uuid4() for _ in range(4))
    reservation = await guard.reserve(
        BudgetReservationRequest(
            household_id=household_id,
            turn_id=turn_id,
            request_id=request_id,
            attempt_id=attempt_id,
            provider="openai",
            model="gpt-5.6-sol",
            category="web_search",
            usage_ceiling=WebSearchUsageUnits(
                category="web_search",
                input_tokens=2_000,
                output_tokens=1_000,
                web_search_calls=1,
            ),
            month_key=singapore_month_key(now),
        )
    )
    assert reservation.outcome in {"allow", "allow_soft_warning"}
    values = route_fixture().model_dump(mode="python")
    values.update(
        route_authorization_id=uuid4(),
        request_id=request_id,
        attempt_id=attempt_id,
        household_id=household_id,
        subject_id=uuid4(),
        session_id=uuid4(),
        turn_id=turn_id,
        budget_reservation_id=reservation.reservation_id,
        idempotency_key=uuid4(),
        pricing_version=reservation.pricing_version,
        issued_at=now,
        expires_at=now + timedelta(seconds=30),
    )
    route = SearchRouteAuthorization.model_validate(values)
    routes = SqlSearchRouteAuthorizations()
    async with factory() as uow:
        await routes.persist_issued_in_uow(uow, route)
        _, claim = await routes.consume_for_adapter_in_uow(uow, route.route_authorization_id, now)
        await uow.commit()
    await guard.mark_sent(route.budget_reservation_id, route.attempt_id)
    if transport_phase == "network_invocation_starting":
        calls = ProviderCallRepository(
            factory,
            route_clock,
            RedactionReceiptRepository(factory, route_clock),
            evidence=budget_evidence,
        )
        await calls.mark_network_invocation_starting(claim.provider_call_id)

    revocations = SqlProviderCallsRevocationPort(
        cast(IdentityUnitOfWorkFactory, factory), route_clock.now
    )
    result = await revocations.reconcile_revoked_subject_once(
        event_id=uuid4(),
        family="provider_routes",
        subject_id=route.subject_id,
        through_generation=route.subject_authority_generation,
        idempotency_key=uuid4(),
    )
    assert result.reservations_settled_atomically is True
    assert result.network_started_reservation_ids == (route.budget_reservation_id,)

    async with factory() as uow:
        snapshot = await uow.run_sync(
            lambda db: {
                "reservation": dict(
                    db.exec_driver_sql(
                        "SELECT * FROM budget_reservations WHERE id=?",
                        (str(route.budget_reservation_id),),
                    ).mappings().one()
                ),
                "call": dict(
                    db.exec_driver_sql(
                        "SELECT * FROM provider_calls WHERE id=?",
                        (str(claim.provider_call_id),),
                    ).mappings().one()
                ),
                "ledger": tuple(
                    dict(row)
                    for row in db.exec_driver_sql(
                        "SELECT * FROM cost_ledger WHERE reservation_id=?",
                        (str(route.budget_reservation_id),),
                    ).mappings().all()
                ),
            }
        )
        await uow.rollback()

    booked = snapshot["reservation"]
    call = snapshot["call"]
    assert (booked["state"], booked["transport_phase"]) == ("settled", "finished")
    assert (call["outcome"], call["transport_phase"]) == ("ambiguous", "finished")
    assert len(snapshot["ledger"]) == 1, "atomic settlement must book its exact cost ledger row"
    ledger = snapshot["ledger"][0]
    assert ledger["reserved_micros_sgd"] == booked["reserved_micros_sgd"]
    assert ledger["charged_micros_sgd"] == booked["charged_micros_sgd"]
    assert ledger["charged_micros_sgd"] == ledger["reserved_micros_sgd"]
    assert ledger["conservative_estimate_used"] == 1
    assert ledger["usage_json"] == "null"
    assert ledger["provider_usage_receipt_json"] is None
    assert ledger["settled_at"] == booked["settled_at"]
    assert booked["reconciled_at"] is not None
