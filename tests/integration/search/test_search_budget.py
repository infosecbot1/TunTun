from __future__ import annotations

import inspect
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID

import pytest
from pydantic import ValidationError
from tuntun_contracts.budget import BudgetReservationRequest, WebSearchUsageUnits
from tuntun_core.services.budget.catalog import PriceRecord
from tuntun_core.services.budget.evidence import parse_usage_units_json
from tuntun_core.services.budget.pricing import Pricing

from tests.fixtures.search_status_owned import _owner, _review, _setting, start_deciding
from tests.integration.search.test_search_status_budget_writes import database as search_database

__all__ = ["search_database"]

pytest_plugins = ("tests.fixtures.provider_egress",)


@pytest.fixture
def route_clock():
    return SimpleNamespace(now=lambda: datetime(2026, 8, 27, 12, 0, tzinfo=UTC))


@pytest.mark.asyncio
async def test_search_call_count_is_server_issued_and_exactly_one(
    search_database,
    route_clock,
    catalog,
    budget_evidence,
) -> None:
    async_uow_factory = search_database.factory
    database = search_database
    async with _owner(database, route_clock, catalog, budget_evidence) as owner:
        await _setting(
            database, "provider.review.openai", _review(route_clock.now()), route_clock.now()
        )
        await start_deciding(database, owner)
        service = owner.service
        assert "web_search_calls" not in inspect.signature(service.reserve_one_call).parameters
        reservation = await service.reserve_one_call(
            context=SimpleNamespace(
                household_id=owner.record.admission.household_id,
                turn_id=owner.record.admission.turn_id,
                request_id=UUID(int=3),
                attempt_id=UUID(int=4),
                month_key="2026-08",
            ),
            input_token_ceiling=2_000,
            output_token_ceiling=1_000,
            handoff=owner.handoff,
            record=owner.record,
        )

        def read(db):
            row = (
                db.exec_driver_sql(
                    "SELECT * FROM budget_reservations WHERE id=?",
                    (str(reservation.reservation_id),),
                )
                .mappings()
                .one()
            )
            price = budget_evidence.require_pricing_snapshot(row)
            assert parse_usage_units_json(row["usage_ceiling_json"]) == WebSearchUsageUnits(
                category="web_search",
                input_tokens=2_000,
                output_tokens=1_000,
                web_search_calls=1,
            )
            assert price.web_search_micro_usd_per_call > 0
            assert price.primary_accounting_basis == "provider_reported_exact"
            assert price.missing_evidence_policy == "conservative_full_reservation"

        async with async_uow_factory() as original:
            await original.run_sync(read)


@pytest.mark.parametrize("calls", (0, 2, -1, 17))
def test_direct_search_reservation_cannot_understate_or_expand_call_ceiling(calls: int) -> None:
    with pytest.raises((ValidationError, ValueError)):
        BudgetReservationRequest(
            household_id=UUID(int=1),
            turn_id=UUID(int=2),
            request_id=UUID(int=3),
            attempt_id=UUID(int=4),
            provider="openai",
            model="gpt-5.6-sol",
            category="web_search",
            usage_ceiling={
                "category": "web_search",
                "input_tokens": 1,
                "output_tokens": 1,
                "web_search_calls": calls,
            },
            month_key="2026-08",
        )


def test_web_search_quote_adds_model_tokens_and_fixed_call_rate(catalog, route_clock) -> None:
    pricing = Pricing(catalog, route_clock)
    quote = pricing.quote(
        "openai",
        "gpt-5.6-sol",
        WebSearchUsageUnits(
            category="web_search",
            input_tokens=1_000_000,
            output_tokens=1_000_000,
            web_search_calls=1,
        ),
    )
    assert quote.web_search_micro_usd_per_call == 10_000
    search_price_record = next(row for row in catalog.prices if row.category == "web_search")
    assert pricing._native(
        search_price_record,
        WebSearchUsageUnits(
            category="web_search",
            input_tokens=1_000_000,
            output_tokens=1_000_000,
            web_search_calls=1,
        ),
    ) == (
        search_price_record.input_micro_usd_per_million
        + search_price_record.output_micro_usd_per_million
        + search_price_record.web_search_micro_usd_per_call
    )


@pytest.mark.parametrize("missing_rate", ("input", "output", "tool_call"))
def test_web_search_price_requires_all_model_and_tool_rate_components(
    catalog, missing_rate
) -> None:
    from dataclasses import replace

    search_price_record = next(row for row in catalog.prices if row.category == "web_search")
    with pytest.raises(ValueError, match="invalid provider price"):
        replace(
            search_price_record,
            **{
                {
                    "input": "input_micro_usd_per_million",
                    "output": "output_micro_usd_per_million",
                    "tool_call": "web_search_micro_usd_per_call",
                }[missing_rate]: 0,
            },
        )


def test_search_config_is_registered_as_separate_provider_category() -> None:
    config = PriceRecord(
        provider="openai",
        model="gpt-5.6-sol",
        category="web_search",
        native_currency="USD",
        input_micro_usd_per_million=4_000_000,
        output_micro_usd_per_million=20_000_000,
        audio_micro_usd_per_minute=0,
        web_search_micro_usd_per_call=10_000,
        primary_accounting_basis="provider_reported_exact",
        missing_evidence_policy="conservative_full_reservation",
        pricing_version="openai-web-search-2026-08-27",
        effective_at=datetime(2026, 8, 1, tzinfo=UTC),
        expires_at=datetime(2026, 9, 26, tzinfo=UTC),
        source_url="https://developers.openai.com/api/docs/pricing",
        source_sha256="d" * 64,
    )
    assert config.category == "web_search"
