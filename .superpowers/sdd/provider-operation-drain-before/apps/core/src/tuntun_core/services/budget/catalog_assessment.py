from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal
from urllib.parse import urlsplit

from tuntun_core.services.budget.catalog import (
    MAX_FX_MICROS_SGD_PER_USD,
    MAX_RATE_MICROS_USD,
    FxRecord,
    PriceCatalog,
    PriceRecord,
)

_DIGEST = re.compile(r"^[0-9a-f]{64}$")
_MODEL = re.compile(r"^[A-Za-z0-9_.:-]+$")
_PROVIDERS = {"openai", "qwen"}
_CATEGORIES = {"stt", "llm", "tts", "web_search"}
_PUBLIC_ROUTES = {
    ("openai", "gpt-transcribe", "stt"),
    ("openai", "gpt-5.6-sol", "llm"),
    ("openai", "tts-1", "tts"),
}

type CatalogEvidenceState = Literal[
    "current", "missing", "stale", "not_yet_valid", "ambiguous", "invalid"
]


@dataclass(frozen=True, slots=True)
class PriceAssessment:
    state: CatalogEvidenceState
    records: tuple[PriceRecord, ...]
    next_change_at: datetime | None


@dataclass(frozen=True, slots=True)
class FxAssessment:
    state: Literal["current", "missing", "stale", "not_yet_valid", "invalid"]
    record: FxRecord | None
    next_change_at: datetime | None


def _assessment_time(value: datetime) -> datetime:
    if type(value) is not datetime:
        raise TypeError("catalog assessment arguments invalid")
    try:
        if value.tzinfo is None or value.utcoffset() != timedelta(0):
            raise TypeError("catalog assessment arguments invalid")
        return value.astimezone(UTC)
    except Exception:
        raise TypeError("catalog assessment arguments invalid") from None


def _bounded_string(value: object, minimum: int, maximum: int) -> bool:
    return (
        type(value) is str
        and minimum <= len(value) <= maximum
        and all(
            ord(character) >= 0x20 and not 0x7F <= ord(character) <= 0x9F for character in value
        )
    )


def _nonzero_digest(value: object) -> bool:
    return type(value) is str and _DIGEST.fullmatch(value) is not None and value != "0" * 64


def _source_time(value: object) -> bool:
    if type(value) is not datetime:
        return False
    try:
        return value.tzinfo is not None and value.utcoffset() == timedelta(0)
    except Exception:
        return False


def _https_source_is_valid(value: object) -> bool:
    if type(value) is not str or not _bounded_string(value, 8, 512):
        return False
    try:
        source = urlsplit(value)
        port = source.port
    except (TypeError, ValueError):
        return False
    return (
        source.scheme == "https"
        and bool(source.hostname)
        and source.username is None
        and source.password is None
        and port in {None, 443}
        and not source.query
        and not source.fragment
    )


def _price_record_is_valid(record: object) -> bool:
    if type(record) is not PriceRecord:
        return False
    try:
        rates = (
            record.input_micro_usd_per_million,
            record.output_micro_usd_per_million,
            record.audio_micro_usd_per_minute,
            record.web_search_micro_usd_per_call,
        )
        integers = (*rates, record.tier_min_input_tokens, record.tier_max_input_tokens)
        if (
            type(record.provider) is not str
            or record.provider not in _PROVIDERS
            or not _bounded_string(record.model, 1, 128)
            or not record.model.isascii()
            or _MODEL.fullmatch(record.model) is None
            or type(record.category) is not str
            or record.category not in _CATEGORIES
            or type(record.native_currency) is not str
            or record.native_currency != "USD"
            or not _bounded_string(record.pricing_version, 1, 128)
            or type(record.primary_accounting_basis) is not str
            or record.primary_accounting_basis
            not in {"provider_reported_exact", "request_bound_exact"}
            or type(record.missing_evidence_policy) is not str
            or record.missing_evidence_policy
            not in {"freeze_unknown_overage", "conservative_full_reservation"}
            or any(type(value) is not int for value in integers)
            or any(not 0 <= rate <= MAX_RATE_MICROS_USD for rate in rates)
            or not _source_time(record.effective_at)
            or not _source_time(record.expires_at)
            or not record.effective_at < record.expires_at
            or not _https_source_is_valid(record.source_url)
            or not _nonzero_digest(record.source_sha256)
            or type(record.tier_basis) is not str
            or record.tier_basis not in {"flat", "llm_input_tokens"}
        ):
            return False
        record.__post_init__()
    except Exception:
        return False
    return True


def _prices_are_valid(catalog: object) -> bool:
    if type(catalog) is not PriceCatalog:
        return False
    try:
        if type(catalog.prices) is not tuple or any(
            not _price_record_is_valid(record) for record in catalog.prices
        ):
            return False
        catalog.__post_init__()
    except Exception:
        return False
    return True


def _fx_is_valid(record: object) -> bool:
    if type(record) is not FxRecord:
        return False
    try:
        if (
            type(record.micros_sgd_per_usd) is not int
            or not 1 <= record.micros_sgd_per_usd <= MAX_FX_MICROS_SGD_PER_USD
            or not _bounded_string(record.fx_version, 1, 128)
            or not _source_time(record.effective_at)
            or not _source_time(record.expires_at)
            or not record.effective_at < record.expires_at
            or not _bounded_string(record.source, 1, 512)
            or not _nonzero_digest(record.source_sha256)
        ):
            return False
        record.__post_init__()
    except Exception:
        return False
    return True


def _schedule_key(record: PriceRecord) -> tuple[object, ...]:
    return (
        record.pricing_version,
        record.source_url,
        record.source_sha256,
        record.effective_at,
        record.expires_at,
        record.primary_accounting_basis,
        record.missing_evidence_policy,
        record.tier_basis,
    )


def _route_schedules(
    catalog: PriceCatalog, provider: str, model: str, category: str
) -> tuple[tuple[PriceRecord, ...], ...]:
    grouped: dict[tuple[object, ...], list[PriceRecord]] = {}
    for record in catalog.prices:
        if (record.provider, record.model, record.category) == (provider, model, category):
            grouped.setdefault(_schedule_key(record), []).append(record)
    return tuple(
        tuple(sorted(records, key=lambda record: record.tier_min_input_tokens))
        for records in grouped.values()
    )


def assess_route_prices(
    catalog: PriceCatalog,
    *,
    provider: str,
    model: str,
    category: str,
    observed_at: datetime,
) -> PriceAssessment:
    """Classify one route's exact price schedule without external reads."""
    if (
        type(provider) is not str
        or type(model) is not str
        or type(category) is not str
        or (provider, model, category) not in _PUBLIC_ROUTES
    ):
        raise TypeError("catalog assessment arguments invalid")
    normalized_observed_at = _assessment_time(observed_at)
    if not _prices_are_valid(catalog):
        return PriceAssessment("invalid", (), None)
    try:
        return _assess_valid_route_prices(
            catalog,
            provider=provider,
            model=model,
            category=category,
            observed_at=normalized_observed_at,
        )
    except Exception:
        return PriceAssessment("invalid", (), None)


def _assess_valid_route_prices(
    catalog: PriceCatalog,
    *,
    provider: str,
    model: str,
    category: str,
    observed_at: datetime,
) -> PriceAssessment:
    schedules = _route_schedules(catalog, provider, model, category)
    if not schedules:
        return PriceAssessment("missing", (), None)
    current = tuple(
        schedule
        for schedule in schedules
        if schedule[0].effective_at <= observed_at < schedule[0].expires_at
    )
    if len(current) > 1:
        return PriceAssessment("ambiguous", (), None)
    if current:
        records = catalog.current_prices(provider, model, category, observed_at)
        expiry = records[0].expires_at.astimezone(UTC)
        future_starts = tuple(
            schedule[0].effective_at.astimezone(UTC)
            for schedule in schedules
            if observed_at < schedule[0].effective_at < expiry
        )
        return PriceAssessment("current", records, min((expiry, *future_starts)))
    future = tuple(schedule for schedule in schedules if schedule[0].effective_at > observed_at)
    if future:
        earliest = min(schedule[0].effective_at for schedule in future)
        selected = tuple(schedule for schedule in future if schedule[0].effective_at == earliest)
        if len(selected) != 1:
            return PriceAssessment("ambiguous", (), None)
        return PriceAssessment("not_yet_valid", selected[0], earliest.astimezone(UTC))
    expired = tuple(schedule for schedule in schedules if schedule[0].expires_at <= observed_at)
    latest = max(schedule[0].expires_at for schedule in expired)
    selected = tuple(schedule for schedule in expired if schedule[0].expires_at == latest)
    if len(selected) != 1:
        return PriceAssessment("ambiguous", (), None)
    return PriceAssessment("stale", selected[0], None)


def assess_fx(catalog: PriceCatalog, *, observed_at: datetime) -> FxAssessment:
    """Classify the catalog's FX evidence independently from route pricing."""
    normalized_observed_at = _assessment_time(observed_at)
    if type(catalog) is not PriceCatalog:
        return FxAssessment("invalid", None, None)
    try:
        record = catalog.fx
    except AttributeError:
        return FxAssessment("invalid", None, None)
    if record is None:
        return FxAssessment("missing", None, None)
    if not _fx_is_valid(record):
        return FxAssessment("invalid", None, None)
    try:
        return _assess_valid_fx(catalog, record, normalized_observed_at)
    except Exception:
        return FxAssessment("invalid", None, None)


def _assess_valid_fx(
    catalog: PriceCatalog,
    record: FxRecord,
    observed_at: datetime,
) -> FxAssessment:
    effective_at = record.effective_at.astimezone(UTC)
    expires_at = record.expires_at.astimezone(UTC)
    if observed_at < effective_at:
        return FxAssessment("not_yet_valid", record, effective_at)
    if observed_at >= expires_at:
        return FxAssessment("stale", record, None)
    selected = catalog.current_fx(observed_at)
    return FxAssessment("current", selected, expires_at)
