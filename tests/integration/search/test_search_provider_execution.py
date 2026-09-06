from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

import pytest
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.budget import (
    BudgetReservationRequest,
    BudgetSettlementRequest,
    WebSearchUsageUnits,
)
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.search import SearchRouteAuthorization
from tuntun_core.services.budget.guard import BudgetGuard
from tuntun_core.services.budget.month import singapore_month_key
from tuntun_core.services.providers.call_repository import ProviderCallRepository
from tuntun_core.services.providers.redaction_repository import RedactionReceiptRepository
from tuntun_core.services.search.route_authorization import SqlSearchRouteAuthorizations

from tests.integration.search.test_search_route_persistence import route as route_fixture

pytest_plugins = ("tests.fixtures.provider_egress",)


@pytest.mark.asyncio
async def test_preclaimed_search_call_can_attest_finish_and_settle_on_real_storage(
    async_uow_factory,
    route_clock,
    catalog,
    provider_reviews,
    budget_evidence,
) -> None:
    now = route_clock.now()
    request_id = uuid4()
    attempt_id = uuid4()
    household_id = uuid4()
    turn_id = uuid4()
    guard = BudgetGuard(
        async_uow_factory,
        route_clock,
        catalog,
        provider_reviews,
        budget_evidence,
        hard_limit=150_000_000,
        soft_limit=100_000_000,
    )
    ceiling = WebSearchUsageUnits(
        category="web_search",
        input_tokens=2_000,
        output_tokens=1_000,
        web_search_calls=1,
    )
    reservation = await guard.reserve(
        BudgetReservationRequest(
            household_id=household_id,
            turn_id=turn_id,
            request_id=request_id,
            attempt_id=attempt_id,
            provider="openai",
            model="gpt-5.6-sol",
            category="web_search",
            usage_ceiling=ceiling,
            month_key=singapore_month_key(now),
        )
    )
    assert reservation.outcome in {"allow", "allow_soft_warning"}
    base = route_fixture().model_dump(mode="python")
    base.update(
        {
            "route_authorization_id": uuid4(),
            "request_id": request_id,
            "attempt_id": attempt_id,
            "household_id": household_id,
            "subject_id": uuid4(),
            "session_id": uuid4(),
            "turn_id": turn_id,
            "consent_receipt_id": uuid4(),
            "budget_reservation_id": reservation.reservation_id,
            "idempotency_key": uuid4(),
            "pricing_version": reservation.pricing_version,
            "request_commitment": commit_private(
                b"r" * 32,
                "search-request-v1",
                "provider.request.web_search",
                canonical_mapping_bytes({"synthetic": "bounded"}),
            ),
            "issued_at": now,
            "expires_at": now + timedelta(seconds=30),
        }
    )
    route = SearchRouteAuthorization.model_validate(base)
    routes = SqlSearchRouteAuthorizations()
    async with async_uow_factory() as uow:
        await routes.persist_issued_in_uow(uow, route)
        _, claim = await routes.consume_for_adapter_in_uow(
            uow,
            route.route_authorization_id,
            now,
        )
        await uow.commit()

    await guard.mark_sent(route.budget_reservation_id, route.attempt_id)
    calls = ProviderCallRepository(
        async_uow_factory,
        route_clock,
        RedactionReceiptRepository(async_uow_factory, route_clock),
        evidence=budget_evidence,
    )
    await calls.mark_network_invocation_starting(claim.provider_call_id)
    receipt = budget_evidence.attest_provider_usage(
        call_id=claim.provider_call_id,
        route=route,
        category="web_search",
        accounting_basis="provider_reported_exact",
        billable_usage=WebSearchUsageUnits(
            category="web_search",
            input_tokens=11,
            output_tokens=7,
            web_search_calls=1,
        ),
        provider_response_identifier="resp_search_1",
    )

    await calls.finish(claim.provider_call_id, "succeeded", route, receipt)
    settlement = await guard.settle(
        BudgetSettlementRequest(
            reservation_id=route.budget_reservation_id,
            attempt_id=route.attempt_id,
        )
    )

    assert settlement.reservation_id == route.budget_reservation_id
    assert settlement.conservative_estimate_used is False

    def proof(db):
        reservation_row = db.exec_driver_sql(
            "SELECT state,transport_phase FROM budget_reservations WHERE id=?",
            (str(route.budget_reservation_id),),
        ).fetchone()
        call_row = db.exec_driver_sql(
            "SELECT outcome,transport_phase,provider_usage_json FROM provider_calls WHERE id=?",
            (str(claim.provider_call_id),),
        ).fetchone()
        if reservation_row is None or call_row is None:
            raise AssertionError("provider execution evidence rows missing")
        return (
            tuple(reservation_row),
            tuple(call_row),
        )

    async with async_uow_factory() as uow:
        reservation_row, call_row = await uow.run_sync(proof)
        await uow.rollback()
    assert tuple(reservation_row[:2]) == ("settled", "finished")
    assert tuple(call_row[:2]) == ("succeeded", "finished")
    assert call_row[2] == budget_evidence.canonical_receipt(receipt)
