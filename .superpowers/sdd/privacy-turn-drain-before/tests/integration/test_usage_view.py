from __future__ import annotations

import asyncio
import json
from dataclasses import asdict
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

import pytest
from tuntun_core.services.audit.retention_view import (
    AuditChainHealth,
    AuditRetentionRecord,
    AuditRetentionResult,
    AuditRetentionViewQuery,
    AuditRetentionViewService,
)
from tuntun_core.services.usage import (
    ProviderUsageBucket,
    UsageQuery,
    UsageService,
)

NOW = datetime(2026, 8, 29, 4, 5, 6, tzinfo=UTC)
SENTINELS = (
    "raw child private text",
    "memory_id_123",
    "hunter2",
    "sk-live-provider-secret",
    "biometric-vector-9",
    "TRANSCRIPT: please remember my address",
)
SAFE_ACTOR_TOKEN = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
SAFE_RESOURCE_TOKEN = "BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB="


def _render(value: object) -> str:
    return json.dumps(asdict(value), default=str, sort_keys=True)


class _Clock:
    def __init__(self, now: datetime = NOW) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now


def _bucket(
    *,
    provider: object = "openai",
    model: object = "gpt-5.6-sol",
    category: object = "llm",
    outcome: object = "settled",
    actual_micros_sgd: int = 2_000_000,
    reserved_micros_sgd: int = 3_000_000,
    projected_micros_sgd: int = 4_000_000,
    call_count: int = 2,
    unit_count: int = 55,
    price_version: object = "pricing-v1",
    search_micros_sgd: int = 100_000,
    tool_micros_sgd: int = 200_000,
    unpriced_attempt_count: int = 0,
    uncertain_attempt_count: int = 0,
    fx_date: date = date(2026, 8, 29),
) -> ProviderUsageBucket:
    return ProviderUsageBucket(
        provider=provider,  # type: ignore[arg-type]
        model=model,  # type: ignore[arg-type]
        category=category,  # type: ignore[arg-type]
        outcome=outcome,  # type: ignore[arg-type]
        call_count=call_count,
        actual_micros_sgd=actual_micros_sgd,
        reserved_micros_sgd=reserved_micros_sgd,
        projected_micros_sgd=projected_micros_sgd,
        unit_count=unit_count,
        price_version=price_version,  # type: ignore[arg-type]
        fx_date=fx_date,
        search_micros_sgd=search_micros_sgd,
        tool_micros_sgd=tool_micros_sgd,
        unpriced_attempt_count=unpriced_attempt_count,
        uncertain_attempt_count=uncertain_attempt_count,
    )


class _UsageLedger:
    async def list_provider_buckets(
        self,
        query: UsageQuery,
    ) -> tuple[ProviderUsageBucket, ...]:
        assert query.month_key == "2026-08"
        return (
            _bucket(),
            _bucket(
                provider="qwen",
                model="qwen3.7-plus",
                outcome="uncertain",
                actual_micros_sgd=0,
                reserved_micros_sgd=1_000_000,
                projected_micros_sgd=1_000_000,
                unpriced_attempt_count=1,
                uncertain_attempt_count=1,
            ),
        )


class _OverReturningUsageLedger:
    async def list_provider_buckets(
        self,
        query: UsageQuery,
    ) -> tuple[ProviderUsageBucket, ...]:
        return tuple(_bucket(model=f"gpt-5.6-sol-{index}") for index in range(query.limit + 1))


class _LeakyUsageLedger:
    async def list_provider_buckets(
        self,
        query: UsageQuery,
    ) -> tuple[ProviderUsageBucket, ...]:
        del query
        return (_bucket(model="raw child private text"),)


class _SafeLookingLeakyUsageLedger:
    async def list_provider_buckets(
        self,
        query: UsageQuery,
    ) -> tuple[ProviderUsageBucket, ...]:
        del query
        return (_bucket(model="hunter2", outcome="settled"),)


class _DuplicateUsageLedger:
    async def list_provider_buckets(
        self,
        query: UsageQuery,
    ) -> tuple[ProviderUsageBucket, ...]:
        del query
        return (_bucket(), _bucket())


class _SameMonthRotatedUsageLedger:
    async def list_provider_buckets(
        self,
        query: UsageQuery,
    ) -> tuple[ProviderUsageBucket, ...]:
        assert query.month_key == "2026-08"
        return (
            _bucket(
                price_version="pricing-v1",
                fx_date=date(2026, 8, 1),
                actual_micros_sgd=2_000_000,
            ),
            _bucket(
                price_version="pricing-v2",
                fx_date=date(2026, 8, 15),
                actual_micros_sgd=3_000_000,
            ),
        )


class _FutureFxUsageLedger:
    async def list_provider_buckets(
        self,
        query: UsageQuery,
    ) -> tuple[ProviderUsageBucket, ...]:
        del query
        return (_bucket(fx_date=NOW.date() + timedelta(days=1)),)


class _HistoricalSettledUsageLedger:
    async def list_provider_buckets(
        self,
        query: UsageQuery,
    ) -> tuple[ProviderUsageBucket, ...]:
        assert query.month_key == "2026-07"
        return (_bucket(fx_date=date(2026, 7, 15)),)


class _InvalidFxUsageLedger:
    async def list_provider_buckets(
        self,
        query: UsageQuery,
    ) -> tuple[ProviderUsageBucket, ...]:
        del query
        return (_bucket(fx_date=NOW),)  # type: ignore[arg-type]


class _AggregateOverflowUsageLedger:
    async def list_provider_buckets(
        self,
        query: UsageQuery,
    ) -> tuple[ProviderUsageBucket, ...]:
        del query
        maximum = 1_000_000_000_000_000
        return (
            _bucket(
                actual_micros_sgd=maximum,
                reserved_micros_sgd=maximum,
                projected_micros_sgd=maximum,
                search_micros_sgd=0,
                tool_micros_sgd=0,
            ),
            _bucket(
                provider="qwen",
                model="qwen3.7-plus",
                actual_micros_sgd=1,
                reserved_micros_sgd=1,
                projected_micros_sgd=1,
                search_micros_sgd=0,
                tool_micros_sgd=0,
            ),
        )


class _FailingUsageLedger:
    async def list_provider_buckets(
        self,
        query: UsageQuery,
    ) -> tuple[ProviderUsageBucket, ...]:
        del query
        raise RuntimeError("sk-live-provider-secret")


class _CancelledUsageLedger:
    async def list_provider_buckets(
        self,
        query: UsageQuery,
    ) -> tuple[ProviderUsageBucket, ...]:
        del query
        raise asyncio.CancelledError


class _MalformedExactUsageLedger:
    def __init__(self, bucket: ProviderUsageBucket) -> None:
        self._bucket = bucket

    async def list_provider_buckets(
        self,
        query: UsageQuery,
    ) -> tuple[ProviderUsageBucket, ...]:
        del query
        return (self._bucket,)


def _chain(
    *,
    status: object = "healthy",
    failure_reason: object | None = None,
    verified_through_ordinal: object = 7,
    evidence_at: datetime = NOW,
    verifier_version: object = "audit-verifier-v1",
) -> AuditChainHealth:
    return AuditChainHealth(
        status=status,  # type: ignore[arg-type]
        failure_reason=failure_reason,  # type: ignore[arg-type]
        verified_through_ordinal=verified_through_ordinal,  # type: ignore[arg-type]
        evidence_at=evidence_at,
        verifier_version=verifier_version,  # type: ignore[arg-type]
    )


def _record(
    *,
    ordinal: int = 1,
    occurred_at: datetime = NOW - timedelta(days=2),
    actor_pseudonym: str = "actor_pseudo_01",
    resource_pseudonym: str = "resource_pseudo_01",
    action_code: str = "privacy.post_response.reconciled",
    outcome: str = "degraded_local_blocked",
    reason_code: str = "privacy_post_response:queued_job",
    assurance: object = "system_verified",
    policy_version: object = "phase1-policy-v1",
    config_version: object = "phase1-config-v1",
    retention_class: str = "audit_integrity",
) -> AuditRetentionRecord:
    return AuditRetentionRecord(
        ordinal=ordinal,
        occurred_at=occurred_at,
        action_code=action_code,
        outcome=outcome,
        reason_code=reason_code,
        actor_pseudonym=actor_pseudonym,
        resource_pseudonym=resource_pseudonym,
        assurance=assurance,  # type: ignore[arg-type]
        policy_version=policy_version,  # type: ignore[arg-type]
        config_version=config_version,  # type: ignore[arg-type]
        retention_class=retention_class,
    )


class _AuditReader:
    async def list_records(
        self,
        query: AuditRetentionViewQuery,
    ) -> AuditRetentionResult:
        assert query.start_at == NOW - timedelta(days=180)
        assert query.end_at == NOW
        assert query.limit == 50
        return AuditRetentionResult(records=(_record(),), chain_health=_chain())


class _UnhealthyChainAuditReader:
    async def list_records(
        self,
        query: AuditRetentionViewQuery,
    ) -> AuditRetentionResult:
        del query
        return AuditRetentionResult(
            records=(_record(),),
            chain_health=_chain(status="unhealthy", failure_reason="ordinal_gap"),
        )


class _UnsortedAuditReader:
    async def list_records(
        self,
        query: AuditRetentionViewQuery,
    ) -> AuditRetentionResult:
        del query
        return AuditRetentionResult(
            records=(_record(ordinal=2), _record(ordinal=1)),
            chain_health=_chain(),
        )


class _DuplicateAuditReader:
    async def list_records(
        self,
        query: AuditRetentionViewQuery,
    ) -> AuditRetentionResult:
        del query
        return AuditRetentionResult(
            records=(_record(ordinal=1), _record(ordinal=1)),
            chain_health=_chain(),
        )


class _OrdinalGapAuditReader:
    async def list_records(
        self,
        query: AuditRetentionViewQuery,
    ) -> AuditRetentionResult:
        del query
        return AuditRetentionResult(
            records=(_record(ordinal=1), _record(ordinal=3)),
            chain_health=_chain(),
        )


class _CursorBeforeOrEqualAuditReader:
    async def list_records(
        self,
        query: AuditRetentionViewQuery,
    ) -> AuditRetentionResult:
        assert query.after_ordinal == 5
        return AuditRetentionResult(records=(_record(ordinal=5),), chain_health=_chain())


class _WindowEscapeAuditReader:
    def __init__(self, occurred_at: datetime) -> None:
        self._occurred_at = occurred_at

    async def list_records(
        self,
        query: AuditRetentionViewQuery,
    ) -> AuditRetentionResult:
        del query
        return AuditRetentionResult(
            records=(_record(occurred_at=self._occurred_at),),
            chain_health=_chain(),
        )


class _BeyondVerifiedAuditReader:
    async def list_records(
        self,
        query: AuditRetentionViewQuery,
    ) -> AuditRetentionResult:
        del query
        return AuditRetentionResult(
            records=(_record(ordinal=8),),
            chain_health=_chain(),
        )


class _HealthyFailureReasonAuditReader:
    async def list_records(
        self,
        query: AuditRetentionViewQuery,
    ) -> AuditRetentionResult:
        del query
        return AuditRetentionResult(
            records=(_record(),),
            chain_health=_chain(status="healthy", failure_reason="ordinal_gap"),
        )


class _FilteredGapAuditReader:
    async def list_records(
        self,
        query: AuditRetentionViewQuery,
    ) -> AuditRetentionResult:
        assert query.retention_classes == ("privacy_receipt",)
        return AuditRetentionResult(
            records=(
                _record(ordinal=2, retention_class="privacy_receipt"),
                _record(ordinal=5, retention_class="privacy_receipt"),
            ),
            chain_health=_chain(),
        )


class _EmptyAuditReader:
    async def list_records(
        self,
        query: AuditRetentionViewQuery,
    ) -> AuditRetentionResult:
        del query
        return AuditRetentionResult(records=(), chain_health=_chain())


class _ProductionLabelAuditReader:
    async def list_records(
        self,
        query: AuditRetentionViewQuery,
    ) -> AuditRetentionResult:
        del query
        return AuditRetentionResult(
            records=(
                _record(
                    ordinal=1,
                    actor_pseudonym="privacy-shield",
                    resource_pseudonym=f"resource:pseudonym:v1:{SAFE_RESOURCE_TOKEN}",
                    outcome="active",
                    reason_code="privacy_post_response:global_sweep_required",
                    retention_class="privacy_receipt",
                ),
                _record(
                    ordinal=2,
                    actor_pseudonym="provider-output",
                    resource_pseudonym=f"resource:pseudonym:v1:{SAFE_RESOURCE_TOKEN}",
                    action_code="provider.response.receipt.created",
                    outcome="succeeded",
                    reason_code="validated_assistant_turn",
                    retention_class="provider_usage",
                ),
                _record(
                    ordinal=3,
                    actor_pseudonym=f"actor:pseudonym:v1:{SAFE_ACTOR_TOKEN}",
                    resource_pseudonym=f"resource:pseudonym:v1:{SAFE_RESOURCE_TOKEN}",
                ),
            ),
            chain_health=_chain(),
        )


class _PrivacyRequestRecordAuditReader:
    async def list_records(
        self,
        query: AuditRetentionViewQuery,
    ) -> AuditRetentionResult:
        del query
        return AuditRetentionResult(
            records=(
                _record(
                    actor_pseudonym="privacy-shield",
                    resource_pseudonym=f"resource:pseudonym:v1:{SAFE_RESOURCE_TOKEN}",
                    action_code="privacy.post_response.request_recorded",
                    reason_code="privacy_post_response:queued_job",
                    retention_class="privacy_receipt",
                ),
            ),
            chain_health=_chain(),
        )


class _MixedProductionAuditReader:
    async def list_records(
        self,
        query: AuditRetentionViewQuery,
    ) -> AuditRetentionResult:
        del query
        return AuditRetentionResult(
            records=(
                _record(
                    ordinal=1,
                    actor_pseudonym="provider-output",
                    resource_pseudonym=f"resource:pseudonym:v1:{SAFE_RESOURCE_TOKEN}",
                    action_code="provider.response.receipt.created",
                    outcome="succeeded",
                    reason_code="validated_assistant_turn",
                    retention_class="provider_usage",
                ),
                _record(
                    ordinal=2,
                    actor_pseudonym="subject:00000000-0000-0000-0000-000000000123",
                    resource_pseudonym=f"resource:pseudonym:v1:{SAFE_RESOURCE_TOKEN}",
                    action_code="auth.local_presence.issued",
                    outcome="allow",
                    reason_code="local_presence_issued",
                    retention_class="security_event",
                ),
                _record(
                    ordinal=3,
                    actor_pseudonym="system",
                    resource_pseudonym=f"resource:pseudonym:v1:{SAFE_RESOURCE_TOKEN}",
                    action_code="timer.create",
                    outcome="executed",
                    reason_code="confirmed_timer_created",
                    retention_class="retention_action",
                ),
                _record(
                    ordinal=4,
                    actor_pseudonym="actor:system:identity",
                    resource_pseudonym=f"resource:pseudonym:v1:{SAFE_RESOURCE_TOKEN}",
                    action_code="identity.enrollment.approved",
                    outcome="recorded",
                    reason_code="ok",
                    retention_class="security_event",
                ),
                _record(
                    ordinal=5,
                    actor_pseudonym=f"actor:pseudonym:v1:{SAFE_ACTOR_TOKEN}",
                    resource_pseudonym=f"resource:pseudonym:v1:{SAFE_RESOURCE_TOKEN}",
                    action_code="future.writer.created",
                    outcome="future_outcome",
                    reason_code="future_reason",
                    retention_class="security_event",
                ),
            ),
            chain_health=_chain(),
        )


class _LeakyAuditReader:
    async def list_records(
        self,
        query: AuditRetentionViewQuery,
    ) -> AuditRetentionResult:
        del query
        return AuditRetentionResult(
            records=(_record(reason_code="memory_id_123"),),
            chain_health=_chain(),
        )


class _SafeLookingLeakyAuditReader:
    async def list_records(
        self,
        query: AuditRetentionViewQuery,
    ) -> AuditRetentionResult:
        del query
        return AuditRetentionResult(
            records=(_record(actor_pseudonym="hunter2"),),
            chain_health=_chain(),
        )


class _PrefixedRawUuidAuditReader:
    async def list_records(
        self,
        query: AuditRetentionViewQuery,
    ) -> AuditRetentionResult:
        del query
        return AuditRetentionResult(
            records=(
                _record(
                    actor_pseudonym=("actor:pseudonym:v1:00000000-0000-0000-0000-000000000123"),
                ),
            ),
            chain_health=_chain(),
        )


class _MalformedExactAuditReader:
    def __init__(self, records: tuple[AuditRetentionRecord, ...]) -> None:
        self._records = records

    async def list_records(
        self,
        query: AuditRetentionViewQuery,
    ) -> AuditRetentionResult:
        del query
        return AuditRetentionResult(records=self._records, chain_health=_chain())


class _MalformedExactAuditChainReader:
    def __init__(self, chain_health: AuditChainHealth) -> None:
        self._chain_health = chain_health

    async def list_records(
        self,
        query: AuditRetentionViewQuery,
    ) -> AuditRetentionResult:
        del query
        return AuditRetentionResult(records=(_record(),), chain_health=self._chain_health)


class _FailingAuditReader:
    async def list_records(
        self,
        query: AuditRetentionViewQuery,
    ) -> AuditRetentionResult:
        del query
        raise RuntimeError("raw child private text")


class _CancelledAuditReader:
    async def list_records(
        self,
        query: AuditRetentionViewQuery,
    ) -> AuditRetentionResult:
        del query
        raise asyncio.CancelledError


@pytest.mark.asyncio
async def test_usage_view_has_ui_cost_capacity_fields_and_no_private_identifiers() -> None:
    service = UsageService(
        ledger=_UsageLedger(),
        clock=_Clock(),
        soft_cap_micros_sgd=10_000_000,
        hard_cap_micros_sgd=20_000_000,
    )

    view = await service.view(UsageQuery(month_key="2026-08", limit=10))

    assert view.schema_version == "tuntun.usage-view.v1"
    assert view.status == "available"
    assert view.month_key == "2026-08"
    assert view.labels == ("provider", "model", "category", "outcome")
    assert view.totals.actual_micros_sgd == 2_000_000
    assert view.totals.reserved_micros_sgd == 4_000_000
    assert view.totals.projected_micros_sgd == 5_000_000
    assert view.totals.soft_cap_micros_sgd == 10_000_000
    assert view.totals.hard_cap_micros_sgd == 20_000_000
    assert view.totals.actual_display_sgd == 2
    assert view.totals.search_micros_sgd == 200_000
    assert view.totals.tool_micros_sgd == 400_000
    assert view.totals.unpriced_attempt_count == 1
    assert view.totals.uncertain_attempt_count == 1
    assert view.buckets[0].price_version == "pricing-v1"
    assert view.buckets[0].fx_date == date(2026, 8, 29)
    rendered = _render(view)
    for sentinel in SENTINELS:
        assert sentinel not in rendered
    assert "request_id" not in rendered
    assert "attempt_id" not in rendered
    assert "prompt" not in rendered


@pytest.mark.asyncio
async def test_usage_view_fails_closed_for_ledger_error_but_not_cancellation() -> None:
    service = UsageService(ledger=_FailingUsageLedger(), clock=_Clock())

    view = await service.view(UsageQuery(month_key="2026-08", limit=10))

    assert view.status == "degraded"
    assert view.buckets == ()
    assert view.reason_codes == ("usage_ledger_unavailable",)
    assert "sk-live-provider-secret" not in _render(view)

    with pytest.raises(asyncio.CancelledError):
        await UsageService(ledger=_CancelledUsageLedger(), clock=_Clock()).view(
            UsageQuery(month_key="2026-08", limit=10)
        )


@pytest.mark.asyncio
async def test_usage_rejects_bounds_duplicates_sensitive_labels_and_bad_amounts() -> None:
    with pytest.raises(ValueError, match="usage page size"):
        UsageQuery(month_key="2026-08", limit=501)

    class BadAmountLedger:
        async def list_provider_buckets(
            self,
            query: UsageQuery,
        ) -> tuple[ProviderUsageBucket, ...]:
            del query
            return (_bucket(actual_micros_sgd=-1),)

    bad_amounts = await UsageService(
        ledger=BadAmountLedger(),
        clock=_Clock(),
    ).view(UsageQuery(month_key="2026-08", limit=10))
    assert bad_amounts.status == "degraded"
    assert bad_amounts.reason_codes == ("usage_bucket_invalid",)

    too_many = await UsageService(
        ledger=_OverReturningUsageLedger(),
        clock=_Clock(),
    ).view(UsageQuery(month_key="2026-08", limit=10))
    assert too_many.status == "degraded"
    assert too_many.reason_codes == ("usage_bucket_invalid",)

    duplicate = await UsageService(
        ledger=_DuplicateUsageLedger(),
        clock=_Clock(),
    ).view(UsageQuery(month_key="2026-08", limit=10))
    assert duplicate.status == "degraded"
    assert duplicate.reason_codes == ("usage_bucket_duplicate",)

    leaky = await UsageService(ledger=_LeakyUsageLedger(), clock=_Clock()).view(
        UsageQuery(month_key="2026-08", limit=10)
    )
    assert leaky.status == "degraded"
    assert leaky.reason_codes == ("usage_bucket_invalid",)
    assert "raw child private text" not in _render(leaky)

    safe_looking = await UsageService(
        ledger=_SafeLookingLeakyUsageLedger(),
        clock=_Clock(),
    ).view(UsageQuery(month_key="2026-08", limit=10))
    assert safe_looking.status == "degraded"
    assert safe_looking.reason_codes == ("usage_bucket_invalid",)
    assert "hunter2" not in _render(safe_looking)


@pytest.mark.asyncio
async def test_usage_keeps_distinct_same_month_price_and_fx_rotations() -> None:
    view = await UsageService(
        ledger=_SameMonthRotatedUsageLedger(),
        clock=_Clock(),
        allowed_price_versions=("pricing-v1", "pricing-v2"),
    ).view(UsageQuery(month_key="2026-08", limit=10))

    assert view.status == "available"
    assert view.reason_codes == ()
    assert tuple((bucket.price_version, bucket.fx_date) for bucket in view.buckets) == (
        ("pricing-v1", date(2026, 8, 1)),
        ("pricing-v2", date(2026, 8, 15)),
    )
    assert view.totals.actual_micros_sgd == 5_000_000


@pytest.mark.asyncio
async def test_usage_degrades_on_aggregate_total_overflow_without_raising() -> None:
    view = await UsageService(
        ledger=_AggregateOverflowUsageLedger(),
        clock=_Clock(),
    ).view(UsageQuery(month_key="2026-08", limit=10))

    assert view.status == "degraded"
    assert view.buckets == ()
    assert view.totals.actual_micros_sgd == 0
    assert view.reason_codes == ("usage_total_invalid",)


def test_usage_caps_allow_unset_zero_pair_and_reject_inverted_or_partial_caps() -> None:
    UsageService(ledger=_UsageLedger(), clock=_Clock())

    with pytest.raises(ValueError, match="usage cap relationship"):
        UsageService(
            ledger=_UsageLedger(),
            clock=_Clock(),
            soft_cap_micros_sgd=20_000_000,
            hard_cap_micros_sgd=10_000_000,
        )
    with pytest.raises(ValueError, match="usage cap relationship"):
        UsageService(
            ledger=_UsageLedger(),
            clock=_Clock(),
            soft_cap_micros_sgd=0,
            hard_cap_micros_sgd=10_000_000,
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "ledger",
    (_FutureFxUsageLedger(), _InvalidFxUsageLedger()),
)
async def test_usage_rejects_future_or_invalid_fx_dates(ledger: object) -> None:
    view = await UsageService(ledger=ledger, clock=_Clock()).view(  # type: ignore[arg-type]
        UsageQuery(month_key="2026-08", limit=10)
    )

    assert view.status == "degraded"
    assert view.buckets == ()
    assert view.reason_codes == ("usage_bucket_invalid",)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "bucket",
    (
        _bucket(provider=["hunter2"]),
        _bucket(model=["hunter2"]),
        _bucket(category=["hunter2"]),
        _bucket(outcome=["hunter2"]),
        _bucket(price_version=["hunter2"]),
    ),
)
async def test_usage_degrades_on_malformed_exact_bucket_labels(
    bucket: ProviderUsageBucket,
) -> None:
    view = await UsageService(
        ledger=_MalformedExactUsageLedger(bucket),
        clock=_Clock(),
    ).view(UsageQuery(month_key="2026-08", limit=10))

    assert view.status == "degraded"
    assert view.buckets == ()
    assert view.reason_codes == ("usage_bucket_invalid",)
    rendered = _render(view)
    for sentinel in SENTINELS:
        assert sentinel not in rendered


@pytest.mark.asyncio
async def test_usage_renders_historical_settled_bucket_without_fx_age_inference() -> None:
    view = await UsageService(
        ledger=_HistoricalSettledUsageLedger(),
        clock=_Clock(),
    ).view(UsageQuery(month_key="2026-07", limit=10))

    assert view.status == "available"
    assert view.month_key == "2026-07"
    assert view.buckets[0].fx_date == date(2026, 7, 15)
    assert view.totals.actual_micros_sgd == 2_000_000
    assert view.reason_codes == ()


@pytest.mark.asyncio
async def test_audit_retention_view_defaults_to_180_days_and_exposes_chain_fields() -> None:
    service = AuditRetentionViewService(reader=_AuditReader(), clock=_Clock())

    view = await service.view(AuditRetentionViewQuery())

    assert view.schema_version == "tuntun.audit-retention-view.v1"
    assert view.status == "available"
    assert view.start_at == NOW - timedelta(days=180)
    assert view.end_at == NOW
    assert view.default_window_days == 180
    assert view.limit == 50
    assert view.chain_health.status == "healthy"
    assert view.chain_health.verified_through_ordinal == 7
    assert view.records[0].actor_pseudonym == "actor_pseudo_01"
    assert view.records[0].resource_pseudonym == "resource_pseudo_01"
    assert view.records[0].assurance == "system_verified"
    assert view.records[0].policy_version == "phase1-policy-v1"
    assert view.records[0].config_version == "phase1-config-v1"
    rendered = _render(view)
    for sentinel in SENTINELS:
        assert sentinel not in rendered
    assert "canonical_body_json" not in rendered
    assert "payload" not in rendered


@pytest.mark.asyncio
async def test_audit_retention_accepts_real_writer_labels_and_safe_pseudonym_forms() -> None:
    view = await AuditRetentionViewService(
        reader=_ProductionLabelAuditReader(),
        clock=_Clock(),
    ).view(AuditRetentionViewQuery(limit=25))

    assert view.status == "available"
    assert [record.actor_pseudonym for record in view.records] == [
        "privacy-shield",
        "provider-output",
        f"actor:pseudonym:v1:{SAFE_ACTOR_TOKEN}",
    ]
    assert [record.action_code for record in view.records] == [
        "privacy.post_response.reconciled",
        "provider.response.receipt.created",
        "privacy.post_response.reconciled",
    ]
    assert [record.outcome for record in view.records] == [
        "active",
        "succeeded",
        "degraded_local_blocked",
    ]
    assert [record.reason_code for record in view.records] == [
        "privacy_post_response:global_sweep_required",
        "validated_assistant_turn",
        "privacy_post_response:queued_job",
    ]
    rendered = _render(view)
    for sentinel in SENTINELS:
        assert sentinel not in rendered


@pytest.mark.asyncio
async def test_audit_retention_preserves_privacy_request_record_without_private_payload() -> None:
    view = await AuditRetentionViewService(
        reader=_PrivacyRequestRecordAuditReader(),
        clock=_Clock(),
    ).view(AuditRetentionViewQuery(limit=25))

    assert view.status == "available"
    assert view.records[0].action_code == "privacy.post_response.request_recorded"
    rendered = _render(view)
    assert "payload" not in rendered
    assert "canonical_body_json" not in rendered
    for sentinel in SENTINELS:
        assert sentinel not in rendered


@pytest.mark.asyncio
async def test_audit_retention_projects_mixed_production_history_without_emptying_page() -> None:
    view = await AuditRetentionViewService(
        reader=_MixedProductionAuditReader(),
        clock=_Clock(),
    ).view(AuditRetentionViewQuery(limit=25))

    assert view.status == "degraded"
    assert [record.ordinal for record in view.records] == [1, 2, 3, 4, 5]
    assert view.reason_codes == ("audit_retention_record_sanitized",)
    assert [record.action_code for record in view.records] == [
        "provider.response.receipt.created",
        "auth.local_presence",
        "timer",
        "identity",
        "unknown",
    ]
    assert [record.outcome for record in view.records] == [
        "succeeded",
        "allow",
        "executed",
        "recorded",
        "unknown",
    ]
    assert [record.reason_code for record in view.records] == [
        "validated_assistant_turn",
        "auth.local_presence",
        "timer",
        "ok",
        "unknown",
    ]
    assert view.records[1].actor_pseudonym == "actor:unknown"
    rendered = _render(view)
    assert "00000000-0000-0000-0000-000000000123" not in rendered
    assert "future.writer.created" not in rendered
    assert "future_outcome" not in rendered
    assert "future_reason" not in rendered
    for sentinel in SENTINELS:
        assert sentinel not in rendered


@pytest.mark.asyncio
async def test_audit_retention_chain_failure_survives_restart_view() -> None:
    service = AuditRetentionViewService(reader=_UnhealthyChainAuditReader(), clock=_Clock())

    view = await service.view(AuditRetentionViewQuery())

    assert view.status == "degraded"
    assert view.chain_health.status == "unhealthy"
    assert view.chain_health.failure_reason == "ordinal_gap"
    assert view.reason_codes == ("audit_chain_unhealthy",)


@pytest.mark.asyncio
async def test_audit_retention_fails_closed_for_reader_errors_but_not_cancellation() -> None:
    failed = await AuditRetentionViewService(reader=_FailingAuditReader(), clock=_Clock()).view(
        AuditRetentionViewQuery()
    )

    assert failed.status == "degraded"
    assert failed.records == ()
    assert failed.reason_codes == ("audit_retention_unavailable",)
    assert "raw child private text" not in _render(failed)

    with pytest.raises(asyncio.CancelledError):
        await AuditRetentionViewService(reader=_CancelledAuditReader(), clock=_Clock()).view(
            AuditRetentionViewQuery()
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "reader",
    (_UnsortedAuditReader(), _DuplicateAuditReader(), _OrdinalGapAuditReader()),
)
async def test_audit_retention_view_fails_closed_on_unsorted_duplicate_or_gapped_ordinals(
    reader: object,
) -> None:
    service = AuditRetentionViewService(reader=reader, clock=_Clock())  # type: ignore[arg-type]

    view = await service.view(AuditRetentionViewQuery(limit=25))

    assert view.status == "degraded"
    assert view.records == ()
    assert view.reason_codes == ("audit_retention_record_invalid",)


@pytest.mark.asyncio
async def test_audit_retention_view_enforces_cursor_window_and_verified_bounds() -> None:
    cursor = await AuditRetentionViewService(
        reader=_CursorBeforeOrEqualAuditReader(),
        clock=_Clock(),
    ).view(AuditRetentionViewQuery(after_ordinal=5, limit=25))
    assert cursor.status == "degraded"
    assert cursor.records == ()
    assert cursor.reason_codes == ("audit_retention_record_invalid",)

    before_window = await AuditRetentionViewService(
        reader=_WindowEscapeAuditReader(NOW - timedelta(days=181)),
        clock=_Clock(),
    ).view(AuditRetentionViewQuery(limit=25))
    assert before_window.status == "degraded"
    assert before_window.records == ()
    assert before_window.reason_codes == ("audit_retention_record_invalid",)

    future = await AuditRetentionViewService(
        reader=_WindowEscapeAuditReader(NOW + timedelta(microseconds=1)),
        clock=_Clock(),
    ).view(AuditRetentionViewQuery(limit=25))
    assert future.status == "degraded"
    assert future.records == ()
    assert future.reason_codes == ("audit_retention_record_invalid",)

    beyond_verified = await AuditRetentionViewService(
        reader=_BeyondVerifiedAuditReader(),
        clock=_Clock(),
    ).view(AuditRetentionViewQuery(limit=25))
    assert beyond_verified.status == "degraded"
    assert beyond_verified.records == ()
    assert beyond_verified.reason_codes == ("audit_retention_record_invalid",)


@pytest.mark.asyncio
async def test_audit_retention_allows_filtered_valid_global_ordinal_gaps() -> None:
    view = await AuditRetentionViewService(
        reader=_FilteredGapAuditReader(),
        clock=_Clock(),
    ).view(
        AuditRetentionViewQuery(
            limit=25,
            retention_classes=("privacy_receipt",),
        )
    )

    assert view.status == "available"
    assert [record.ordinal for record in view.records] == [2, 5]
    assert all(record.retention_class == "privacy_receipt" for record in view.records)
    assert view.reason_codes == ()


@pytest.mark.asyncio
async def test_audit_retention_empty_page_cursor_must_not_exceed_verified_chain() -> None:
    available = await AuditRetentionViewService(
        reader=_EmptyAuditReader(),
        clock=_Clock(),
    ).view(AuditRetentionViewQuery(after_ordinal=7, limit=25))
    assert available.status == "available"
    assert available.records == ()

    beyond_verified = await AuditRetentionViewService(
        reader=_EmptyAuditReader(),
        clock=_Clock(),
    ).view(AuditRetentionViewQuery(after_ordinal=8, limit=25))
    assert beyond_verified.status == "degraded"
    assert beyond_verified.records == ()
    assert beyond_verified.reason_codes == ("audit_retention_record_invalid",)


@pytest.mark.asyncio
async def test_audit_retention_rejects_healthy_chain_with_failure_reason() -> None:
    view = await AuditRetentionViewService(
        reader=_HealthyFailureReasonAuditReader(),
        clock=_Clock(),
    ).view(AuditRetentionViewQuery(limit=25))

    assert view.status == "degraded"
    assert view.records == ()
    assert view.chain_health.status == "degraded"
    assert view.chain_health.failure_reason == "chain_health_invalid"
    assert view.reason_codes == ("audit_chain_invalid",)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "chain_health",
    (
        _chain(status=["hunter2"]),
        _chain(status="unhealthy", failure_reason=["hunter2"]),
        _chain(verifier_version=["hunter2"]),
        _chain(verified_through_ordinal="7"),
        _chain(verified_through_ordinal=[]),
        _chain(verified_through_ordinal=-1),
        _chain(verified_through_ordinal=9_000_000_000_000_001),
    ),
)
async def test_audit_retention_degrades_on_malformed_exact_chain_health(
    chain_health: AuditChainHealth,
) -> None:
    view = await AuditRetentionViewService(
        reader=_MalformedExactAuditChainReader(chain_health),
        clock=_Clock(),
    ).view(AuditRetentionViewQuery(limit=25))

    assert view.status == "degraded"
    assert view.records == ()
    assert view.chain_health.status == "degraded"
    assert view.chain_health.failure_reason == "chain_health_invalid"
    assert view.reason_codes == ("audit_chain_invalid",)
    rendered = _render(view)
    for sentinel in SENTINELS:
        assert sentinel not in rendered


@pytest.mark.asyncio
async def test_audit_retention_view_fails_closed_on_sensitive_record_labels() -> None:
    service = AuditRetentionViewService(reader=_LeakyAuditReader(), clock=_Clock())

    view = await service.view(AuditRetentionViewQuery(limit=25))

    assert view.status == "degraded"
    assert view.records[0].reason_code == "unknown"
    assert view.reason_codes == ("audit_retention_record_sanitized",)
    assert "memory_id_123" not in _render(view)

    safe_looking = await AuditRetentionViewService(
        reader=_SafeLookingLeakyAuditReader(),
        clock=_Clock(),
    ).view(AuditRetentionViewQuery(limit=25))
    assert safe_looking.status == "degraded"
    assert safe_looking.records[0].actor_pseudonym == "actor:unknown"
    assert safe_looking.reason_codes == ("audit_retention_record_sanitized",)
    assert "hunter2" not in _render(safe_looking)

    prefixed_uuid = await AuditRetentionViewService(
        reader=_PrefixedRawUuidAuditReader(),
        clock=_Clock(),
    ).view(AuditRetentionViewQuery(limit=25))
    assert prefixed_uuid.status == "degraded"
    assert prefixed_uuid.records[0].actor_pseudonym == "actor:unknown"
    assert prefixed_uuid.reason_codes == ("audit_retention_record_sanitized",)
    assert "00000000-0000-0000-0000-000000000123" not in _render(prefixed_uuid)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "records",
    (
        (_record(ordinal="1"),),  # type: ignore[arg-type]
        (_record(ordinal=[]),),  # type: ignore[arg-type]
        (_record(ordinal=1), _record(ordinal="2")),  # type: ignore[arg-type]
        (_record(assurance=[]),),
        (_record(policy_version=[]),),
        (_record(config_version=[]),),
        (_record(retention_class=[]),),  # type: ignore[arg-type]
    ),
)
async def test_audit_retention_degrades_on_malformed_exact_record_fields(
    records: tuple[AuditRetentionRecord, ...],
) -> None:
    view = await AuditRetentionViewService(
        reader=_MalformedExactAuditReader(records),
        clock=_Clock(),
    ).view(AuditRetentionViewQuery(limit=25))

    assert view.status == "degraded"
    assert view.records == ()
    assert view.reason_codes == ("audit_retention_record_invalid",)
    rendered = _render(view)
    for sentinel in SENTINELS:
        assert sentinel not in rendered


def test_audit_retention_view_bounds_inputs_and_rejects_unknown_biometric_class() -> None:
    with pytest.raises(ValueError, match="audit retention page size"):
        AuditRetentionViewQuery(limit=501)
    with pytest.raises(ValueError, match="audit retention class"):
        AuditRetentionViewQuery(retention_classes=("unknown_biometric_candidate",))
    with pytest.raises(ValueError, match="audit retention window"):
        AuditRetentionViewQuery(start_at=NOW, end_at=NOW - timedelta(seconds=1))
    with pytest.raises(ValueError, match="audit retention window"):
        AuditRetentionViewQuery(start_at=NOW - timedelta(days=181), end_at=NOW)
    with pytest.raises(TypeError, match="audit retention cursor"):
        AuditRetentionViewQuery(after_ordinal=UUID(int=1))  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="timezone-aware"):
        AuditRetentionViewQuery(start_at=datetime(2026, 8, 29, 4, 5, 6), end_at=NOW)


@pytest.mark.parametrize(
    "retention_classes",
    (
        ([],),
        ["privacy_receipt"],
    ),
)
def test_audit_retention_view_rejects_malformed_retention_class_shapes(
    retention_classes: object,
) -> None:
    with pytest.raises(TypeError, match="exact tuple of strings"):
        AuditRetentionViewQuery(retention_classes=retention_classes)  # type: ignore[arg-type]
