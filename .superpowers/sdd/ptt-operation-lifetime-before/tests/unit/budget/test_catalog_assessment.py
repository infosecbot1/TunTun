from __future__ import annotations

import importlib
from dataclasses import replace
from datetime import UTC, datetime, timedelta, tzinfo
from pathlib import Path
from typing import Any

import pytest
from tuntun_core.api.provider_budget_read_dtos import (
    OwnerFxEvidenceView,
    OwnerPriceEvidenceView,
)
from tuntun_core.services.budget.catalog import FxRecord, PriceCatalog, PriceRecord

try:
    assessment_module = importlib.import_module("tuntun_core.services.budget.catalog_assessment")
except ModuleNotFoundError:
    assessment_module = None

NOW = datetime(2026, 9, 21, 12, 0, tzinfo=UTC)


class TimeCallbackFailure(RuntimeError):
    pass


class TimeControlFlow(BaseException):
    pass


class ThrowingTimezone(tzinfo):
    def __init__(self, failure: BaseException) -> None:
        self.failure = failure

    def utcoffset(self, value: datetime | None) -> timedelta:
        del value
        raise self.failure

    def dst(self, value: datetime | None) -> timedelta:
        del value
        return timedelta(0)

    def tzname(self, value: datetime | None) -> str:
        del value
        return "throwing"


class ReentrantThrowingTimezone(tzinfo):
    def __init__(self) -> None:
        self.calls = 0

    def utcoffset(self, value: datetime | None) -> timedelta:
        del value
        self.calls += 1
        if self.calls > 1:
            raise TimeCallbackFailure("source time comparison failed")
        return timedelta(0)

    def dst(self, value: datetime | None) -> timedelta:
        del value
        return timedelta(0)

    def tzname(self, value: datetime | None) -> str:
        del value
        return "reentrant"


def _assess_prices(catalog: object, **changes: object) -> Any:
    implementation = getattr(assessment_module, "assess_route_prices", None)
    assert callable(implementation), "assess_route_prices interface is missing"
    values: dict[str, object] = {
        "provider": "openai",
        "model": "gpt-5.6-sol",
        "category": "llm",
        "observed_at": NOW,
    }
    values.update(changes)
    return implementation(catalog, **values)


def _assess_fx(catalog: object, **changes: object) -> Any:
    implementation = getattr(assessment_module, "assess_fx", None)
    assert callable(implementation), "assess_fx interface is missing"
    return implementation(catalog, observed_at=changes.get("observed_at", NOW))


def _flat(
    *,
    version: str = "price-v1",
    effective_at: datetime = NOW - timedelta(days=1),
    expires_at: datetime = NOW + timedelta(days=1),
    digest: str = "a" * 64,
) -> PriceRecord:
    return PriceRecord(
        provider="openai",
        model="gpt-5.6-sol",
        category="llm",
        native_currency="USD",
        input_micro_usd_per_million=4_000_000,
        output_micro_usd_per_million=20_000_000,
        audio_micro_usd_per_minute=0,
        web_search_micro_usd_per_call=0,
        primary_accounting_basis="provider_reported_exact",
        missing_evidence_policy="freeze_unknown_overage",
        pricing_version=version,
        effective_at=effective_at,
        expires_at=expires_at,
        source_url="https://developers.openai.com/api/docs/models/gpt-5.6-sol",
        source_sha256=digest,
    )


def _fx(
    *,
    effective_at: datetime = NOW - timedelta(days=1),
    expires_at: datetime = NOW + timedelta(days=1),
) -> FxRecord:
    return FxRecord(
        micros_sgd_per_usd=1_500_000,
        fx_version="fx-v1",
        effective_at=effective_at,
        expires_at=expires_at,
        source="owner_policy",
        source_sha256="e" * 64,
    )


def _catalog(*prices: PriceRecord, fx: FxRecord | None = None) -> PriceCatalog:
    return PriceCatalog(prices=prices, fx=_fx() if fx is None else fx)


def _assert_no_price_metadata(result: Any, state: str) -> None:
    assert (result.state, result.records, result.next_change_at) == (state, (), None)


def _assert_no_fx_metadata(result: Any, state: str) -> None:
    assert (result.state, result.record, result.next_change_at) == (state, None, None)


def _price_view(result: Any) -> OwnerPriceEvidenceView:
    record = result.records[0] if result.records else None
    return OwnerPriceEvidenceView.model_validate(
        {
            "state": result.state,
            "pricing_version": None if record is None else record.pricing_version,
            "effective_at": None if record is None else record.effective_at,
            "expires_at": None if record is None else record.expires_at,
            "source_sha256": None if record is None else record.source_sha256,
        }
    )


def _fx_view(result: Any) -> OwnerFxEvidenceView:
    record = result.record
    return OwnerFxEvidenceView.model_validate(
        {
            "state": result.state,
            "fx_version": None if record is None else record.fx_version,
            "effective_at": None if record is None else record.effective_at,
            "expires_at": None if record is None else record.expires_at,
            "source_sha256": None if record is None else record.source_sha256,
            "micros_sgd_per_usd": None if record is None else record.micros_sgd_per_usd,
        }
    )


def test_real_openai_routes_retain_their_three_distinct_source_digests() -> None:
    catalog = PriceCatalog.load(
        Path("config/providers/prices/openai-2026-08-27.yaml"),
        Path("config/providers/fx/bootstrap-safety-factor-2026-08-27.yaml"),
    )

    results = (
        _assess_prices(catalog),
        _assess_prices(catalog, model="gpt-transcribe", category="stt"),
        _assess_prices(catalog, model="tts-1", category="tts"),
    )

    assert [result.state for result in results] == ["current", "current", "current"]
    assert [result.records[0].source_sha256 for result in results] == [
        "c028e5b0700e60f80e0f5bdb59bc9653e3c3543d5436287d5337f7488d62dafa",
        "4682df2d8f9ccee74d7b983ae891ca1daa11b0ab7a413d200e5710c1166b1648",
        "0ec6885e9e7b8efeff2a66784f6d7e490a85a97ff85eeb26a7b375b9962bed89",
    ]


def test_missing_route_and_missing_fx_are_independent() -> None:
    catalog = PriceCatalog(prices=(), fx=None)

    _assert_no_price_metadata(_assess_prices(catalog), "missing")
    _assert_no_fx_metadata(_assess_fx(catalog), "missing")


def test_current_schedule_reuses_catalog_selection_and_reports_expiry() -> None:
    catalog = _catalog(_flat())
    result = _assess_prices(catalog)

    assert result.state == "current"
    assert result.records == catalog.current_prices("openai", "gpt-5.6-sol", "llm", NOW)
    assert result.next_change_at == NOW + timedelta(days=1)


def test_bounded_unicode_version_and_fx_source_are_valid_catalog_text() -> None:
    price = replace(_flat(), pricing_version="價格-v1")
    fx = replace(_fx(), fx_version="匯率-v1", source="擁有者政策")
    catalog = _catalog(price, fx=fx)

    assert _assess_prices(catalog).state == "current"
    assert _assess_fx(catalog).state == "current"


def test_control_characters_in_bounded_catalog_text_are_invalid() -> None:
    price = replace(_flat(), pricing_version="price\nversion")
    _assert_no_price_metadata(_assess_prices(_catalog(price)), "invalid")

    fx = replace(_fx(), source="owner\x7fpolicy")
    _assert_no_fx_metadata(_assess_fx(_catalog(_flat(), fx=fx)), "invalid")


@pytest.mark.parametrize("control", ("\x00", "\x1f", "\x7f", "\x85", "\x9f"))
def test_price_version_controls_never_reach_strict_get_view(control: str) -> None:
    price_result = _assess_prices(
        _catalog(replace(_flat(), pricing_version=f"price{control}version"))
    )

    assert _price_view(price_result).state == "invalid"


@pytest.mark.parametrize("control", ("\x00", "\x1f", "\x7f", "\x85", "\x9f"))
def test_fx_version_controls_never_reach_strict_get_view(control: str) -> None:
    fx_result = _assess_fx(_catalog(_flat(), fx=replace(_fx(), fx_version=f"fx{control}version")))

    assert _fx_view(fx_result).state == "invalid"


def test_zero_price_digest_never_reaches_strict_get_view() -> None:
    price_result = _assess_prices(_catalog(_flat(digest="0" * 64)))

    assert _price_view(price_result).state == "invalid"


def test_zero_fx_digest_never_reaches_strict_get_view() -> None:
    fx_result = _assess_fx(_catalog(_flat(), fx=replace(_fx(), source_sha256="0" * 64)))

    assert _fx_view(fx_result).state == "invalid"


def test_nonzero_digest_boundary_remains_current_and_projectable() -> None:
    digest = "0" * 63 + "1"
    price_result = _assess_prices(_catalog(_flat(digest=digest)))
    fx_result = _assess_fx(_catalog(_flat(), fx=replace(_fx(), source_sha256=digest)))

    assert _price_view(price_result).state == "current"
    assert _fx_view(fx_result).state == "current"


def test_different_current_schedules_are_ambiguous_without_metadata() -> None:
    catalog = _catalog(_flat(), _flat(version="price-v2", digest="b" * 64))

    _assert_no_price_metadata(_assess_prices(catalog), "ambiguous")


def test_future_overlap_start_is_the_current_schedules_next_change() -> None:
    future_start = NOW + timedelta(hours=1)
    catalog = _catalog(
        _flat(expires_at=NOW + timedelta(days=2)),
        _flat(
            version="price-v2",
            effective_at=future_start,
            expires_at=NOW + timedelta(days=3),
            digest="b" * 64,
        ),
    )

    result = _assess_prices(catalog)

    assert result.state == "current"
    assert result.records == (_flat(expires_at=NOW + timedelta(days=2)),)
    assert result.next_change_at == future_start
    _assert_no_price_metadata(
        _assess_prices(catalog, observed_at=future_start),
        "ambiguous",
    )


def test_unique_earliest_future_schedule_is_not_yet_valid() -> None:
    earliest = _flat(
        version="future-1",
        effective_at=NOW + timedelta(hours=1),
        expires_at=NOW + timedelta(days=1),
    )
    later = _flat(
        version="future-2",
        effective_at=NOW + timedelta(hours=2),
        expires_at=NOW + timedelta(days=2),
        digest="b" * 64,
    )

    result = _assess_prices(_catalog(later, earliest))

    assert (result.state, result.records, result.next_change_at) == (
        "not_yet_valid",
        (earliest,),
        earliest.effective_at,
    )


def test_unique_latest_expired_schedule_is_stale() -> None:
    earlier = _flat(
        version="old-1",
        effective_at=NOW - timedelta(days=4),
        expires_at=NOW - timedelta(days=3),
    )
    latest = _flat(
        version="old-2",
        effective_at=NOW - timedelta(days=2),
        expires_at=NOW - timedelta(days=1),
        digest="b" * 64,
    )

    result = _assess_prices(_catalog(earlier, latest))

    assert (result.state, result.records, result.next_change_at) == ("stale", (latest,), None)


@pytest.mark.parametrize("temporal", ("future", "expired"))
def test_equal_temporal_candidates_are_ambiguous(temporal: str) -> None:
    if temporal == "future":
        start, end = NOW + timedelta(hours=1), NOW + timedelta(days=1)
    else:
        start, end = NOW - timedelta(days=2), NOW - timedelta(days=1)
    catalog = _catalog(
        _flat(version="one", effective_at=start, expires_at=end),
        _flat(version="two", effective_at=start, expires_at=end, digest="b" * 64),
    )

    _assert_no_price_metadata(_assess_prices(catalog), "ambiguous")


def test_current_fx_reuses_catalog_selection_and_temporal_states_are_exact() -> None:
    current = _catalog(_flat())
    result = _assess_fx(current)
    assert (result.state, result.record, result.next_change_at) == (
        "current",
        current.current_fx(NOW),
        NOW + timedelta(days=1),
    )

    future_fx = _fx(
        effective_at=NOW + timedelta(microseconds=1), expires_at=NOW + timedelta(days=1)
    )
    result = _assess_fx(_catalog(_flat(), fx=future_fx))
    assert (result.state, result.record, result.next_change_at) == (
        "not_yet_valid",
        future_fx,
        future_fx.effective_at,
    )

    stale_fx = _fx(effective_at=NOW - timedelta(days=2), expires_at=NOW)
    result = _assess_fx(_catalog(_flat(), fx=stale_fx))
    assert (result.state, result.record, result.next_change_at) == ("stale", stale_fx, None)


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("input_micro_usd_per_million", True),
        ("tier_min_input_tokens", False),
        ("pricing_version", ""),
        ("effective_at", datetime(2026, 9, 20, 12, 0)),
        ("source_url", "https://example.com:not-a-port"),
    ),
)
def test_tampered_price_primitive_or_timestamp_is_invalid(field: str, value: object) -> None:
    row = _flat()
    object.__setattr__(row, field, value)

    _assert_no_price_metadata(_assess_prices(_catalog(row)), "invalid")


def test_tampered_catalog_tuple_or_tier_schedule_is_invalid() -> None:
    catalog = _catalog(_flat())
    object.__setattr__(catalog, "prices", [_flat()])
    _assert_no_price_metadata(_assess_prices(catalog), "invalid")

    source = PriceCatalog.load_many(
        (Path("config/providers/prices/qwen3.7-plus-sg-2026-09-05.yaml"),),
        Path("config/providers/fx/bootstrap-safety-factor-2026-08-27.yaml"),
    )
    object.__setattr__(source.prices[1], "tier_min_input_tokens", 256_002)
    _assert_no_price_metadata(_assess_prices(source), "invalid")


def test_partially_uninitialized_price_catalog_is_invalid_not_an_attribute_error() -> None:
    row = _flat()
    object.__delattr__(row, "source_sha256")
    catalog = object.__new__(PriceCatalog)
    object.__setattr__(catalog, "prices", (row,))
    object.__setattr__(catalog, "fx", _fx())

    _assert_no_price_metadata(_assess_prices(catalog), "invalid")


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("micros_sgd_per_usd", True),
        ("fx_version", ""),
        ("source_sha256", "f"),
        ("expires_at", datetime(2026, 9, 22, 12, 0)),
    ),
)
def test_tampered_fx_is_invalid(field: str, value: object) -> None:
    fx = _fx()
    object.__setattr__(fx, field, value)
    catalog = _catalog(_flat(), fx=fx)

    _assert_no_fx_metadata(_assess_fx(catalog), "invalid")


def test_partially_uninitialized_fx_and_catalog_are_invalid() -> None:
    fx = _fx()
    object.__delattr__(fx, "source")
    _assert_no_fx_metadata(_assess_fx(_catalog(_flat(), fx=fx)), "invalid")

    catalog = object.__new__(PriceCatalog)
    _assert_no_fx_metadata(_assess_fx(catalog), "invalid")


def test_throwing_source_time_callbacks_are_invalid_including_reentry() -> None:
    price = _flat()
    price_catalog = _catalog(price)
    object.__setattr__(
        price,
        "effective_at",
        datetime(2026, 9, 20, tzinfo=ThrowingTimezone(TimeCallbackFailure("price time failed"))),
    )
    _assert_no_price_metadata(_assess_prices(price_catalog), "invalid")

    reentrant = _flat()
    reentrant_catalog = _catalog(reentrant)
    object.__setattr__(
        reentrant,
        "effective_at",
        datetime(2026, 9, 20, tzinfo=ReentrantThrowingTimezone()),
    )
    _assert_no_price_metadata(_assess_prices(reentrant_catalog), "invalid")

    fx = _fx()
    object.__setattr__(
        fx,
        "effective_at",
        datetime(2026, 9, 20, tzinfo=ThrowingTimezone(TimeCallbackFailure("FX time failed"))),
    )
    _assert_no_fx_metadata(_assess_fx(_catalog(_flat(), fx=fx)), "invalid")


def test_throwing_caller_time_callbacks_are_argument_errors() -> None:
    observed_at = datetime(
        2026,
        9,
        21,
        tzinfo=ThrowingTimezone(TimeCallbackFailure("caller time failed")),
    )
    with pytest.raises(TypeError, match="catalog assessment arguments invalid"):
        _assess_prices(_catalog(_flat()), observed_at=observed_at)
    with pytest.raises(TypeError, match="catalog assessment arguments invalid"):
        _assess_fx(_catalog(_flat()), observed_at=observed_at)


def test_time_control_flow_is_never_swallowed() -> None:
    observed_at = datetime(
        2026,
        9,
        21,
        tzinfo=ThrowingTimezone(TimeControlFlow("caller control flow")),
    )
    with pytest.raises(TimeControlFlow, match="caller control flow"):
        _assess_prices(_catalog(_flat()), observed_at=observed_at)

    price = _flat()
    catalog = _catalog(price)
    object.__setattr__(
        price,
        "effective_at",
        datetime(
            2026,
            9,
            20,
            tzinfo=ThrowingTimezone(TimeControlFlow("source control flow")),
        ),
    )
    with pytest.raises(TimeControlFlow, match="source control flow"):
        _assess_prices(catalog)


@pytest.mark.parametrize(
    "changes",
    (
        {"provider": True},
        {"model": None},
        {"category": "unknown"},
        {"observed_at": "2026-09-21T12:00:00.000000Z"},
        {"observed_at": datetime(2026, 9, 21, 12, 0)},
    ),
)
def test_price_caller_types_are_argument_errors(changes: dict[str, object]) -> None:
    with pytest.raises(TypeError, match="catalog assessment arguments invalid"):
        _assess_prices(_catalog(_flat()), **changes)


@pytest.mark.parametrize(
    "changes",
    (
        {"provider": "qwen", "model": "qwen3.7-plus", "category": "llm"},
        {"provider": "openai", "model": "gpt-transcribe", "category": "llm"},
        {"provider": "openai", "model": "gpt-5.6-sol", "category": "web_search"},
    ),
)
def test_only_three_configured_price_routes_are_public_arguments(
    changes: dict[str, object],
) -> None:
    with pytest.raises(TypeError, match="catalog assessment arguments invalid"):
        _assess_prices(_catalog(_flat()), **changes)


def test_fx_caller_time_type_is_an_argument_error() -> None:
    with pytest.raises(TypeError, match="catalog assessment arguments invalid"):
        _assess_fx(_catalog(_flat()), observed_at=True)
