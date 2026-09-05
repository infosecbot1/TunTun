from __future__ import annotations

import inspect
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID

import pytest
from pydantic import ValidationError
from tuntun_contracts.budget import BudgetReservationRequest, WebSearchUsageUnits
from tuntun_core.services.budget.catalog import PriceRecord
from tuntun_core.services.budget.pricing import Pricing
from tuntun_core.services.search.consent_budget import SearchBudgetService

pytest_plugins = ("tests.fixtures.budget",)


class Budget:
    def __init__(self) -> None:
        self.requests = []

    async def reserve(self, request: BudgetReservationRequest):
        self.requests.append(request)
        return SimpleNamespace(
            reservation_id=UUID(int=99),
            usage_ceiling=request.usage_ceiling,
            price_snapshot=SimpleNamespace(
                web_search_micro_usd_per_call=10_000,
                primary_accounting_basis="provider_reported_exact",
                missing_evidence_policy="conservative_full_reservation",
            ),
        )


@pytest.fixture
def route_clock():
    return SimpleNamespace(now=lambda: datetime(2026, 8, 27, 12, 0, tzinfo=UTC))


@pytest.mark.asyncio
async def test_search_call_count_is_server_issued_and_exactly_one() -> None:
    budget = Budget()
    service = SearchBudgetService(budget)
    assert "web_search_calls" not in inspect.signature(service.reserve_one_call).parameters
    reservation = await service.reserve_one_call(
        context=SimpleNamespace(
            household_id=UUID(int=1),
            turn_id=UUID(int=2),
            request_id=UUID(int=3),
            attempt_id=UUID(int=4),
            month_key="2026-08",
        ),
        input_token_ceiling=2_000,
        output_token_ceiling=1_000,
    )
    assert reservation.usage_ceiling == WebSearchUsageUnits(
        category="web_search",
        input_tokens=2_000,
        output_tokens=1_000,
        web_search_calls=1,
    )
    assert budget.requests[0].usage_ceiling.web_search_calls == 1
    assert reservation.price_snapshot.web_search_micro_usd_per_call > 0
    assert reservation.price_snapshot.primary_accounting_basis == "provider_reported_exact"
    assert reservation.price_snapshot.missing_evidence_policy == "conservative_full_reservation"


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
