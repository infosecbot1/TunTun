from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Literal, Protocol, cast

from tuntun_core.services.budget.month import singapore_month_key

UsageStatus = Literal["available", "degraded"]

_MAX_USAGE_BUCKETS = 500
_MAX_MICROS_SGD = 1_000_000_000_000_000
_MAX_COUNT = 1_000_000_000
_MONTH_RE = re.compile(r"^[0-9]{4}-(?:0[1-9]|1[0-2])$")
_LABEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_DEFAULT_ALLOWED_PROVIDERS = frozenset(("openai", "qwen"))
_DEFAULT_ALLOWED_MODELS = frozenset(("gpt-5.6-sol", "qwen3.7-plus"))
_DEFAULT_ALLOWED_PRICE_VERSIONS = frozenset(("pricing-v1",))
_ALLOWED_CATEGORIES = frozenset(("stt", "llm", "tts", "web_search"))
_ALLOWED_OUTCOMES = frozenset(
    ("settled", "blocked", "uncertain", "reserved", "projected", "failed")
)


class Clock(Protocol):
    def now(self) -> datetime: ...


class ProviderUsageLedger(Protocol):
    async def list_provider_buckets(self, query: UsageQuery) -> tuple[ProviderUsageBucket, ...]: ...


@dataclass(frozen=True, slots=True)
class UsageLabelRegistry:
    providers: tuple[str, ...]
    models: tuple[str, ...]
    price_versions: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class _AllowedUsageLabels:
    providers: frozenset[str]
    models: frozenset[str]
    price_versions: frozenset[str]


@dataclass(frozen=True, slots=True)
class UsageQuery:
    month_key: str | None = None
    limit: int = 50

    def __post_init__(self) -> None:
        if self.month_key is not None and (
            type(self.month_key) is not str or _MONTH_RE.fullmatch(self.month_key) is None
        ):
            raise ValueError("usage month key invalid")
        if type(self.limit) is not int or not 1 <= self.limit <= _MAX_USAGE_BUCKETS:
            raise ValueError("usage page size out of bounds")


@dataclass(frozen=True, slots=True)
class ProviderUsageBucket:
    provider: str
    model: str
    category: Literal["stt", "llm", "tts", "web_search"]
    outcome: str
    call_count: int
    actual_micros_sgd: int
    reserved_micros_sgd: int
    projected_micros_sgd: int
    unit_count: int
    price_version: str
    fx_date: date
    search_micros_sgd: int
    tool_micros_sgd: int
    unpriced_attempt_count: int
    uncertain_attempt_count: int


@dataclass(frozen=True, slots=True)
class UsageTotals:
    actual_micros_sgd: int
    reserved_micros_sgd: int
    projected_micros_sgd: int
    soft_cap_micros_sgd: int
    hard_cap_micros_sgd: int
    actual_display_sgd: int
    reserved_display_sgd: int
    projected_display_sgd: int
    soft_cap_display_sgd: int
    hard_cap_display_sgd: int
    search_micros_sgd: int
    tool_micros_sgd: int
    unpriced_attempt_count: int
    uncertain_attempt_count: int
    total_call_count: int


@dataclass(frozen=True, slots=True)
class UsageView:
    schema_version: Literal["tuntun.usage-view.v1"]
    generated_at: datetime
    status: UsageStatus
    month_key: str
    labels: tuple[Literal["provider", "model", "category", "outcome"], ...]
    buckets: tuple[ProviderUsageBucket, ...]
    totals: UsageTotals
    reason_codes: tuple[str, ...]


class UsageService:
    def __init__(
        self,
        *,
        ledger: ProviderUsageLedger,
        clock: Clock,
        soft_cap_micros_sgd: int = 0,
        hard_cap_micros_sgd: int = 0,
        allowed_providers: Iterable[str] = _DEFAULT_ALLOWED_PROVIDERS,
        allowed_models: Iterable[str] = _DEFAULT_ALLOWED_MODELS,
        allowed_price_versions: Iterable[str] = _DEFAULT_ALLOWED_PRICE_VERSIONS,
    ) -> None:
        self._ledger = ledger
        self._clock = clock
        self._soft_cap_micros_sgd = _require_bounded_int(
            soft_cap_micros_sgd,
            "usage soft cap",
            ceiling=_MAX_MICROS_SGD,
        )
        self._hard_cap_micros_sgd = _require_bounded_int(
            hard_cap_micros_sgd,
            "usage hard cap",
            ceiling=_MAX_MICROS_SGD,
        )
        _require_cap_relationship(self._soft_cap_micros_sgd, self._hard_cap_micros_sgd)
        self._allowed_providers = _closed_registry(allowed_providers, "usage providers")
        self._allowed_models = _closed_registry(allowed_models, "usage models")
        self._allowed_price_versions = _closed_registry(
            allowed_price_versions,
            "usage price versions",
        )

    async def view(self, query: UsageQuery | None = None) -> UsageView:
        now = _require_aware_time(self._clock.now(), "usage clock")
        bounded_query = self._bounded_query(query, now)
        month_key = _require_month_key(bounded_query.month_key)
        try:
            buckets = await self._ledger.list_provider_buckets(bounded_query)
            allowed_labels = await self._allowed_labels_for_query(bounded_query)
        except Exception:
            return self._degraded(
                now,
                month_key,
                ("usage_ledger_unavailable",),
            )
        if type(buckets) is not tuple or len(buckets) > bounded_query.limit:
            return self._degraded(now, month_key, ("usage_bucket_invalid",))
        if any(not self._bucket_is_content_safe(bucket, now, allowed_labels) for bucket in buckets):
            return self._degraded(now, month_key, ("usage_bucket_invalid",))
        if _has_duplicate_bucket_labels(buckets):
            return self._degraded(now, month_key, ("usage_bucket_duplicate",))
        try:
            totals = _totals(
                buckets,
                soft_cap_micros_sgd=self._soft_cap_micros_sgd,
                hard_cap_micros_sgd=self._hard_cap_micros_sgd,
            )
        except OverflowError:
            return self._degraded(now, month_key, ("usage_total_invalid",))
        return UsageView(
            schema_version="tuntun.usage-view.v1",
            generated_at=now,
            status="available",
            month_key=month_key,
            labels=("provider", "model", "category", "outcome"),
            buckets=buckets,
            totals=totals,
            reason_codes=(),
        )

    def _bounded_query(self, query: UsageQuery | None, now: datetime) -> UsageQuery:
        if query is None:
            return UsageQuery(month_key=singapore_month_key(now), limit=50)
        if query.month_key is None:
            return UsageQuery(month_key=singapore_month_key(now), limit=query.limit)
        return query

    def _degraded(
        self,
        now: datetime,
        month_key: str,
        reason_codes: tuple[str, ...],
    ) -> UsageView:
        return UsageView(
            schema_version="tuntun.usage-view.v1",
            generated_at=now,
            status="degraded",
            month_key=month_key,
            labels=("provider", "model", "category", "outcome"),
            buckets=(),
            totals=_totals(
                (),
                soft_cap_micros_sgd=self._soft_cap_micros_sgd,
                hard_cap_micros_sgd=self._hard_cap_micros_sgd,
            ),
            reason_codes=reason_codes,
        )

    async def _allowed_labels_for_query(self, query: UsageQuery) -> _AllowedUsageLabels:
        trusted_labels = getattr(self._ledger, "trusted_usage_labels", None)
        if trusted_labels is None:
            return _AllowedUsageLabels(
                providers=self._allowed_providers,
                models=self._allowed_models,
                price_versions=self._allowed_price_versions,
            )
        if not callable(trusted_labels):
            raise TypeError("usage trusted labels port invalid")
        registry = await cast(Any, trusted_labels)(query)
        if type(registry) is not UsageLabelRegistry:
            raise TypeError("usage trusted labels registry invalid")
        return _AllowedUsageLabels(
            providers=_closed_registry(
                (*self._allowed_providers, *registry.providers),
                "usage providers",
            ),
            models=_closed_registry(
                (*self._allowed_models, *registry.models),
                "usage models",
            ),
            price_versions=_closed_registry(
                (*self._allowed_price_versions, *registry.price_versions),
                "usage price versions",
            ),
        )

    def _bucket_is_content_safe(
        self,
        bucket: ProviderUsageBucket,
        now: datetime,
        allowed_labels: _AllowedUsageLabels,
    ) -> bool:
        if type(bucket) is not ProviderUsageBucket:
            return False
        if not _bucket_label_types_are_exact_strings(bucket):
            return False
        if bucket.provider not in allowed_labels.providers:
            return False
        if bucket.model not in allowed_labels.models:
            return False
        if bucket.category not in _ALLOWED_CATEGORIES:
            return False
        if bucket.price_version not in allowed_labels.price_versions:
            return False
        if bucket.outcome not in _ALLOWED_OUTCOMES:
            return False
        return _bucket_numbers_are_bounded(bucket) and _bucket_fx_date_is_not_future(
            bucket.fx_date,
            now,
        )


def _totals(
    buckets: Iterable[ProviderUsageBucket],
    *,
    soft_cap_micros_sgd: int,
    hard_cap_micros_sgd: int,
) -> UsageTotals:
    bucket_tuple = tuple(buckets)
    actual = _checked_sum(
        (bucket.actual_micros_sgd for bucket in bucket_tuple),
        ceiling=_MAX_MICROS_SGD,
    )
    reserved = _checked_sum(
        (bucket.reserved_micros_sgd for bucket in bucket_tuple),
        ceiling=_MAX_MICROS_SGD,
    )
    projected = _checked_sum(
        (bucket.projected_micros_sgd for bucket in bucket_tuple),
        ceiling=_MAX_MICROS_SGD,
    )
    search = _checked_sum(
        (bucket.search_micros_sgd for bucket in bucket_tuple),
        ceiling=_MAX_MICROS_SGD,
    )
    tool = _checked_sum(
        (bucket.tool_micros_sgd for bucket in bucket_tuple),
        ceiling=_MAX_MICROS_SGD,
    )
    unpriced = _checked_sum(
        (bucket.unpriced_attempt_count for bucket in bucket_tuple),
        ceiling=_MAX_COUNT,
    )
    uncertain = _checked_sum(
        (bucket.uncertain_attempt_count for bucket in bucket_tuple),
        ceiling=_MAX_COUNT,
    )
    total_calls = _checked_sum(
        (bucket.call_count for bucket in bucket_tuple),
        ceiling=_MAX_COUNT,
    )
    return UsageTotals(
        actual_micros_sgd=actual,
        reserved_micros_sgd=reserved,
        projected_micros_sgd=projected,
        soft_cap_micros_sgd=soft_cap_micros_sgd,
        hard_cap_micros_sgd=hard_cap_micros_sgd,
        actual_display_sgd=_micros_to_integer_sgd(actual),
        reserved_display_sgd=_micros_to_integer_sgd(reserved),
        projected_display_sgd=_micros_to_integer_sgd(projected),
        soft_cap_display_sgd=_micros_to_integer_sgd(soft_cap_micros_sgd),
        hard_cap_display_sgd=_micros_to_integer_sgd(hard_cap_micros_sgd),
        search_micros_sgd=search,
        tool_micros_sgd=tool,
        unpriced_attempt_count=unpriced,
        uncertain_attempt_count=uncertain,
        total_call_count=total_calls,
    )


def _bucket_numbers_are_bounded(bucket: ProviderUsageBucket) -> bool:
    if type(bucket) is not ProviderUsageBucket:
        return False
    if type(bucket.category) is not str or bucket.category not in _ALLOWED_CATEGORIES:
        return False
    if type(bucket.fx_date) is not date:
        return False
    bounded_micros = (
        bucket.actual_micros_sgd,
        bucket.reserved_micros_sgd,
        bucket.projected_micros_sgd,
        bucket.search_micros_sgd,
        bucket.tool_micros_sgd,
    )
    bounded_counts = (
        bucket.call_count,
        bucket.unit_count,
        bucket.unpriced_attempt_count,
        bucket.uncertain_attempt_count,
    )
    return all(
        type(value) is int and 0 <= value <= _MAX_MICROS_SGD for value in bounded_micros
    ) and all(type(value) is int and 0 <= value <= _MAX_COUNT for value in bounded_counts)


def _bucket_fx_date_is_not_future(fx_date: date, now: datetime) -> bool:
    if type(fx_date) is not date:
        return False
    return fx_date <= now.date()


def _checked_sum(values: Iterable[int], *, ceiling: int) -> int:
    total = 0
    for value in values:
        total = _checked_add(total, value, ceiling=ceiling)
    return total


def _checked_add(left: int, right: int, *, ceiling: int) -> int:
    if left < 0 or right < 0 or left > ceiling - right:
        raise OverflowError("usage_total_out_of_bounds")
    return left + right


def _has_duplicate_bucket_labels(buckets: tuple[ProviderUsageBucket, ...]) -> bool:
    seen: set[tuple[str, str, str, str, str, date]] = set()
    for bucket in buckets:
        if not _bucket_label_types_are_exact_strings(bucket):
            return True
        key = (
            bucket.provider,
            bucket.model,
            bucket.category,
            bucket.outcome,
            bucket.price_version,
            bucket.fx_date,
        )
        if key in seen:
            return True
        seen.add(key)
    return False


def _micros_to_integer_sgd(value: int) -> int:
    return value // 1_000_000


def _bucket_label_types_are_exact_strings(bucket: ProviderUsageBucket) -> bool:
    return (
        type(bucket.provider) is str
        and type(bucket.model) is str
        and type(bucket.category) is str
        and type(bucket.outcome) is str
        and type(bucket.price_version) is str
    )


def _closed_registry(values: Iterable[str], label: str) -> frozenset[str]:
    result = frozenset(values)
    if not result or any(
        type(value) is not str or _LABEL_RE.fullmatch(value) is None for value in result
    ):
        raise ValueError(f"{label} registry invalid")
    return result


def _require_month_key(value: str | None) -> str:
    if value is None:
        raise RuntimeError("usage query was not resolved")
    return value


def _require_bounded_int(value: int, label: str, *, ceiling: int) -> int:
    if type(value) is not int or not 0 <= value <= ceiling:
        raise ValueError(f"{label} out of bounds")
    return value


def _require_cap_relationship(soft_cap_micros_sgd: int, hard_cap_micros_sgd: int) -> None:
    if soft_cap_micros_sgd == hard_cap_micros_sgd == 0:
        return
    if soft_cap_micros_sgd == 0 or hard_cap_micros_sgd == 0:
        raise ValueError("usage cap relationship invalid")
    if soft_cap_micros_sgd > hard_cap_micros_sgd:
        raise ValueError("usage cap relationship invalid")


def _require_aware_time(value: datetime, label: str) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise TypeError(f"{label} must be timezone-aware")
    return value
