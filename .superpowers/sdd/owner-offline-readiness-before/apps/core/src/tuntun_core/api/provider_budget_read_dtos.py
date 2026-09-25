from __future__ import annotations

from datetime import datetime, timedelta
from typing import Annotated, Final, Literal, Self
from zoneinfo import ZoneInfo

from pydantic import AfterValidator, AwareDatetime, Field, model_validator
from tuntun_core.api.dtos import OwnerApiModel

_HEX_SHA256_PATTERN: Final = r"^[0-9a-f]{64}$"
_MODEL_SLUG_PATTERN: Final = r"^[A-Za-z0-9_.:-]+$"
_VERSION_PATTERN: Final = r"^[^\x00-\x1f\x7f-\x9f]+$"
_MAX_REVIEW_LIFETIME: Final = timedelta(days=90)
_MAX_PROVIDER_HARD_LIMIT_MICROS_USD: Final = 100_000_000
_MAX_FX_MICROS_SGD_PER_USD: Final = 10_000_000
_MAX_LOCAL_HARD_LIMIT_MICROS_SGD: Final = 150_000_000
_MAX_AGGREGATE_MICROS_SGD: Final = 9_000_000_000_000_000
_SINGAPORE: Final = ZoneInfo("Asia/Singapore")

type ReviewState = Literal[
    "missing",
    "invalid",
    "not_yet_valid",
    "stale",
    "not_covered",
    "unavailable",
    "drifted",
    "current",
]
type PriceState = Literal[
    "current",
    "missing",
    "stale",
    "not_yet_valid",
    "ambiguous",
    "invalid",
]
type FxState = Literal["current", "missing", "stale", "not_yet_valid", "invalid"]
type ActivationState = Literal["current", "missing", "unavailable", "not_required"]
type ProviderRouteAvailability = Literal["ready", "blocked", "unavailable"]
type ProviderAvailability = Literal["ready", "blocked", "disabled", "unavailable"]
type AccountingState = Literal["recorded", "unknown", "unavailable"]
type BudgetState = Literal["ok", "soft_warning", "hard_stopped", "unavailable"]
type FreezeState = Literal["none", "present", "invalid", "unavailable"]
type FreezeReasonCode = Literal[
    "provider_usage_partial_unknown_overage",
    "provider_usage_missing_unknown_overage",
    "provider_usage_out_of_range_unknown_overage",
    "budget_total_missing_unknown_overage",
    "budget_total_invalid_unknown_overage",
    "hard_cap_actual_exceeded",
    "estimate_overrun",
    "privacy_shield",
    "deployment_lifecycle",
]
type ProviderPurpose = Literal["cloud_stt", "cloud_reasoning", "cloud_tts"]
type ProviderCategory = Literal["stt", "llm", "tts"]


def _require_utc(value: datetime) -> datetime:
    if value.utcoffset() != timedelta(0):
        raise ValueError("timestamp must be UTC")
    return value


def _require_nonzero_digest(value: str) -> str:
    if value == "0" * 64:
        raise ValueError("digest must not be all zeroes")
    return value


type UtcDatetime = Annotated[AwareDatetime, AfterValidator(_require_utc)]
type HexSha256 = Annotated[
    str,
    Field(pattern=_HEX_SHA256_PATTERN),
    AfterValidator(_require_nonzero_digest),
]
type Version = Annotated[
    str,
    Field(min_length=1, max_length=128, pattern=_VERSION_PATTERN),
]
type ModelSlug = Annotated[
    str,
    Field(min_length=1, max_length=128, pattern=_MODEL_SLUG_PATTERN),
]
type AggregateMicrosSgd = Annotated[int, Field(ge=0, le=_MAX_AGGREGATE_MICROS_SGD)]


class OwnerReviewEvidenceView(OwnerApiModel):
    state: ReviewState
    reviewed_at: UtcDatetime | None
    expires_at: UtcDatetime | None
    source_sha256: HexSha256 | None
    dashboard_sha256: HexSha256 | None
    hard_limit_micros_usd: (
        Annotated[
            int,
            Field(ge=1, le=_MAX_PROVIDER_HARD_LIMIT_MICROS_USD),
        ]
        | None
    )

    @model_validator(mode="after")
    def evidence_matches_state(self) -> Self:
        values = (
            self.reviewed_at,
            self.expires_at,
            self.source_sha256,
            self.dashboard_sha256,
            self.hard_limit_micros_usd,
        )
        if self.state in {"missing", "invalid"}:
            if any(value is not None for value in values):
                raise ValueError("missing or invalid review evidence must be absent")
            return self
        if any(value is None for value in values):
            raise ValueError("review evidence must be complete")
        if self.reviewed_at is None or self.expires_at is None:
            raise ValueError("review evidence must be complete")
        lifetime = self.expires_at - self.reviewed_at
        if lifetime <= timedelta(0):
            raise ValueError("reviewed_at must be before expires_at")
        if lifetime > _MAX_REVIEW_LIFETIME:
            raise ValueError("review evidence lifetime must not exceed 90 days")
        return self


class OwnerPriceEvidenceView(OwnerApiModel):
    state: PriceState
    pricing_version: Version | None
    effective_at: UtcDatetime | None
    expires_at: UtcDatetime | None
    source_sha256: HexSha256 | None

    @model_validator(mode="after")
    def evidence_matches_state(self) -> Self:
        values = (
            self.pricing_version,
            self.effective_at,
            self.expires_at,
            self.source_sha256,
        )
        if self.state in {"missing", "ambiguous", "invalid"}:
            if any(value is not None for value in values):
                raise ValueError("missing, ambiguous or invalid price evidence must be absent")
            return self
        if any(value is None for value in values):
            raise ValueError("price evidence must be complete")
        if self.effective_at is None or self.expires_at is None:
            raise ValueError("price evidence must be complete")
        if self.effective_at >= self.expires_at:
            raise ValueError("price effective_at must be before expires_at")
        return self


class OwnerFxEvidenceView(OwnerApiModel):
    state: FxState
    fx_version: Version | None
    effective_at: UtcDatetime | None
    expires_at: UtcDatetime | None
    source_sha256: HexSha256 | None
    micros_sgd_per_usd: (
        Annotated[
            int,
            Field(ge=1, le=_MAX_FX_MICROS_SGD_PER_USD),
        ]
        | None
    )

    @model_validator(mode="after")
    def evidence_matches_state(self) -> Self:
        values = (
            self.fx_version,
            self.effective_at,
            self.expires_at,
            self.source_sha256,
            self.micros_sgd_per_usd,
        )
        if self.state in {"missing", "invalid"}:
            if any(value is not None for value in values):
                raise ValueError("missing or invalid FX evidence must be absent")
            return self
        if any(value is None for value in values):
            raise ValueError("FX evidence must be complete")
        if self.effective_at is None or self.expires_at is None:
            raise ValueError("FX evidence must be complete")
        if self.effective_at >= self.expires_at:
            raise ValueError("FX effective_at must be before expires_at")
        return self


class OwnerActivationEvidenceView(OwnerApiModel):
    state: ActivationState
    issued_at: UtcDatetime | None
    expires_at: UtcDatetime | None

    @model_validator(mode="after")
    def evidence_matches_state(self) -> Self:
        if self.state == "current":
            if self.issued_at is None or self.expires_at is None:
                raise ValueError("current activation requires complete evidence")
            if self.issued_at >= self.expires_at:
                raise ValueError("activation issued_at must be before expires_at")
            return self
        if self.issued_at is not None or self.expires_at is not None:
            raise ValueError("non-current activation evidence must be absent")
        return self


_ROUTE_BY_PURPOSE: Final[dict[str, tuple[str, str]]] = {
    "cloud_stt": ("stt", "gpt-transcribe"),
    "cloud_reasoning": ("llm", "gpt-5.6-sol"),
    "cloud_tts": ("tts", "tts-1"),
}


class OwnerProviderRouteView(OwnerApiModel):
    purpose: ProviderPurpose
    category: ProviderCategory
    model: ModelSlug
    availability: ProviderRouteAvailability
    review_state: ReviewState
    pricing: OwnerPriceEvidenceView
    activation: OwnerActivationEvidenceView

    @model_validator(mode="after")
    def route_is_frozen_and_locally_consistent(self) -> Self:
        if (self.category, self.model) != _ROUTE_BY_PURPOSE[self.purpose]:
            raise ValueError("route is outside the frozen OpenAI route matrix")
        if self.purpose == "cloud_reasoning":
            if self.activation.state != "not_required":
                raise ValueError("reasoning activation must be not_required")
        elif self.activation.state == "not_required":
            raise ValueError("speech activation cannot be not_required")

        unavailable = self.review_state == "unavailable" or self.activation.state == "unavailable"
        locally_ready = (
            self.review_state == "current"
            and self.pricing.state == "current"
            and self.activation.state in {"current", "not_required"}
        )
        if unavailable and self.availability != "unavailable":
            raise ValueError("unverifiable route evidence requires unavailable availability")
        if self.availability == "unavailable" and not unavailable:
            raise ValueError("unavailable route requires unverifiable identity or activation")
        if self.availability == "ready" and not locally_ready:
            raise ValueError("ready route requires current local evidence")
        return self


class OwnerProviderView(OwnerApiModel):
    provider: Literal["openai", "qwen"]
    configuration_enabled: bool | None
    toggle_supported: bool
    availability: ProviderAvailability
    review: OwnerReviewEvidenceView | None
    routes: Annotated[tuple[OwnerProviderRouteView, ...], Field(max_length=3)]
    updated_at: None

    @model_validator(mode="after")
    def provider_shape_and_aggregate_are_exact(self) -> Self:
        if self.provider == "qwen":
            if (
                self.configuration_enabled is None
                or not self.toggle_supported
                or self.review is not None
                or self.routes
            ):
                raise ValueError("Qwen exposes only its configured toggle state")
            expected = "unavailable" if self.configuration_enabled else "disabled"
            if self.availability != expected:
                raise ValueError("Qwen availability must match configuration")
            return self

        if self.configuration_enabled is not None or self.toggle_supported or self.review is None:
            raise ValueError("OpenAI configuration and review shape is fixed")
        matrix = tuple((route.purpose, route.category, route.model) for route in self.routes)
        if matrix != (
            ("cloud_stt", "stt", "gpt-transcribe"),
            ("cloud_reasoning", "llm", "gpt-5.6-sol"),
            ("cloud_tts", "tts", "tts-1"),
        ):
            raise ValueError("provider routes must match the frozen OpenAI route matrix")
        review_precedence = (
            "invalid",
            "drifted",
            "unavailable",
            "missing",
            "not_covered",
            "not_yet_valid",
            "stale",
            "current",
        )
        aggregate_review = next(
            state
            for state in review_precedence
            if any(route.review_state == state for route in self.routes)
        )
        if self.review.state != aggregate_review:
            raise ValueError("OpenAI review evidence must match route review aggregate")
        route_states = tuple(route.availability for route in self.routes)
        expected = (
            "ready"
            if all(state == "ready" for state in route_states)
            else "unavailable"
            if "unavailable" in route_states
            else "blocked"
        )
        if self.availability != expected:
            raise ValueError("OpenAI availability must match route aggregate")
        return self


def _require_temporal_state(
    *,
    state: str,
    starts_at: datetime | None,
    expires_at: datetime | None,
    generated_at: datetime,
    label: str,
) -> None:
    if starts_at is None or expires_at is None:
        return
    if state == "not_yet_valid":
        if starts_at <= generated_at:
            raise ValueError(f"not_yet_valid {label} must start after generated_at")
    elif state == "stale":
        if expires_at > generated_at:
            raise ValueError(f"stale {label} must expire by generated_at")
    elif not (starts_at <= generated_at < expires_at):
        raise ValueError(f"current {label} interval must contain generated_at")


class OwnerProviderListView(OwnerApiModel):
    generated_at: UtcDatetime
    runtime_identity_observed_at: UtcDatetime | None
    fx: OwnerFxEvidenceView
    providers: Annotated[tuple[OwnerProviderView, ...], Field(min_length=1, max_length=2)]

    @model_validator(mode="after")
    def provider_set_and_evidence_are_coherent(self) -> Self:
        if tuple(provider.provider for provider in self.providers) not in {
            ("openai",),
            ("openai", "qwen"),
        }:
            raise ValueError("provider list must contain OpenAI and optional Qwen exactly once")
        if (
            self.runtime_identity_observed_at is not None
            and self.runtime_identity_observed_at > self.generated_at
        ):
            raise ValueError("runtime identity observation cannot follow generation")
        _require_temporal_state(
            state=self.fx.state,
            starts_at=self.fx.effective_at,
            expires_at=self.fx.expires_at,
            generated_at=self.generated_at,
            label="FX",
        )
        openai = self.providers[0]
        if openai.review is None:
            raise ValueError("OpenAI review evidence is required")
        if self.runtime_identity_observed_at is None and any(
            route.review_state in {"current", "drifted"} for route in openai.routes
        ):
            raise ValueError("current or drifted review requires runtime identity observation")
        _require_temporal_state(
            state=openai.review.state,
            starts_at=openai.review.reviewed_at,
            expires_at=openai.review.expires_at,
            generated_at=self.generated_at,
            label="review",
        )
        structural_review_states = {"missing", "invalid", "not_yet_valid", "stale"}
        route_review_states = tuple(route.review_state for route in openai.routes)
        if openai.review.state in structural_review_states:
            if any(state != openai.review.state for state in route_review_states):
                raise ValueError("structural route review states must match shared review evidence")
        elif any(state in structural_review_states for state in route_review_states):
            raise ValueError("current-interval route review states cannot be structurally stale")
        for route in openai.routes:
            _require_temporal_state(
                state=route.pricing.state,
                starts_at=route.pricing.effective_at,
                expires_at=route.pricing.expires_at,
                generated_at=self.generated_at,
                label="price",
            )
            if route.activation.state == "current" and not (
                route.activation.issued_at is not None
                and route.activation.expires_at is not None
                and route.activation.issued_at <= self.generated_at < route.activation.expires_at
            ):
                raise ValueError("current activation interval must contain generated_at")
            unavailable = (
                route.review_state == "unavailable" or route.activation.state == "unavailable"
            )
            ready = (
                route.review_state == "current"
                and route.pricing.state == "current"
                and self.fx.state == "current"
                and route.activation.state in {"current", "not_required"}
            )
            expected = "unavailable" if unavailable else "ready" if ready else "blocked"
            if route.availability != expected:
                raise ValueError(f"{expected} route availability must match FX and route evidence")
        return self


class OwnerBudgetFreezeView(OwnerApiModel):
    state: FreezeState
    reason_code: FreezeReasonCode | None
    recorded_at: UtcDatetime | None

    @model_validator(mode="after")
    def evidence_matches_state(self) -> Self:
        if self.state == "present":
            if self.reason_code is None or self.recorded_at is None:
                raise ValueError("present freeze evidence must be complete")
        elif self.reason_code is not None or self.recorded_at is not None:
            raise ValueError("non-present freeze evidence must be absent")
        return self


class OwnerBudgetView(OwnerApiModel):
    generated_at: UtcDatetime
    month_key: Annotated[str, Field(pattern=r"^[0-9]{4}-(?:0[1-9]|1[0-2])$")]
    timezone: Literal["Asia/Singapore"]
    soft_limit_micros_sgd: Annotated[int, Field(ge=0, le=_MAX_LOCAL_HARD_LIMIT_MICROS_SGD)]
    hard_limit_micros_sgd: Annotated[int, Field(ge=0, le=_MAX_LOCAL_HARD_LIMIT_MICROS_SGD)]
    spent_micros_sgd: AggregateMicrosSgd | None
    reserved_micros_sgd: AggregateMicrosSgd | None
    projected_micros_sgd: AggregateMicrosSgd | None
    accounting_state: AccountingState
    freeze: OwnerBudgetFreezeView
    state: BudgetState
    provider_review_state: ReviewState
    pricing_state: PriceState
    updated_at: None

    @model_validator(mode="after")
    def totals_and_state_are_consistent(self) -> Self:
        if self.soft_limit_micros_sgd > self.hard_limit_micros_sgd:
            raise ValueError("soft limit cannot exceed hard limit")
        expected_month = self.generated_at.astimezone(_SINGAPORE).strftime("%Y-%m")
        if self.month_key != expected_month:
            raise ValueError("month_key must match generated_at in Asia/Singapore")
        amounts = (
            self.spent_micros_sgd,
            self.reserved_micros_sgd,
            self.projected_micros_sgd,
        )
        if self.accounting_state == "unavailable":
            if any(amount is not None for amount in amounts):
                raise ValueError("unavailable accounting must omit all amounts")
        else:
            if any(amount is None for amount in amounts):
                raise ValueError("known accounting must include all amounts")
            if (
                self.spent_micros_sgd is None
                or self.reserved_micros_sgd is None
                or self.projected_micros_sgd is None
            ):
                raise ValueError("known accounting must include all amounts")
            if self.spent_micros_sgd + self.reserved_micros_sgd != self.projected_micros_sgd:
                raise ValueError("projected amount must exactly equal spent plus reserved")
        if self.freeze.recorded_at is not None and self.freeze.recorded_at > self.generated_at:
            raise ValueError("freeze recorded_at cannot follow generated_at")
        unknown_overage_reasons = {
            "provider_usage_partial_unknown_overage",
            "provider_usage_missing_unknown_overage",
            "provider_usage_out_of_range_unknown_overage",
            "budget_total_missing_unknown_overage",
            "budget_total_invalid_unknown_overage",
        }
        if (
            self.freeze.state == "invalid"
            or (
                self.freeze.state == "present"
                and self.freeze.reason_code in unknown_overage_reasons
            )
        ) and self.accounting_state == "recorded":
            raise ValueError("invalid or unknown-overage freeze requires unknown accounting")

        if self.freeze.state in {"present", "invalid"}:
            expected_state = "hard_stopped"
        elif (
            self.freeze.state == "unavailable"
            or self.accounting_state != "recorded"
            or self.projected_micros_sgd is None
        ):
            expected_state = "unavailable"
        elif self.projected_micros_sgd > self.hard_limit_micros_sgd:
            expected_state = "hard_stopped"
        elif self.provider_review_state != "current" or self.pricing_state != "current":
            expected_state = "unavailable"
        elif self.projected_micros_sgd > self.soft_limit_micros_sgd:
            expected_state = "soft_warning"
        else:
            expected_state = "ok"
        if self.state != expected_state:
            if self.provider_review_state != "current":
                raise ValueError("provider review state requires unavailable budget state")
            if self.pricing_state != "current":
                raise ValueError("pricing state requires unavailable budget state")
            if self.freeze.state != "none":
                raise ValueError("freeze state does not match budget state")
            raise ValueError("budget state does not match accounting and limits")
        return self


OWNER_PROVIDER_BUDGET_READ_DTO_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
    OwnerReviewEvidenceView,
    OwnerPriceEvidenceView,
    OwnerFxEvidenceView,
    OwnerActivationEvidenceView,
    OwnerProviderRouteView,
    OwnerProviderView,
    OwnerProviderListView,
    OwnerBudgetFreezeView,
    OwnerBudgetView,
)

__all__ = (
    "AccountingState",
    "ActivationState",
    "BudgetState",
    "FreezeReasonCode",
    "FreezeState",
    "FxState",
    "HexSha256",
    "ModelSlug",
    "OWNER_PROVIDER_BUDGET_READ_DTO_MODELS",
    "OwnerActivationEvidenceView",
    "OwnerBudgetFreezeView",
    "OwnerBudgetView",
    "OwnerFxEvidenceView",
    "OwnerPriceEvidenceView",
    "OwnerProviderListView",
    "OwnerProviderRouteView",
    "OwnerProviderView",
    "OwnerReviewEvidenceView",
    "PriceState",
    "ProviderAvailability",
    "ProviderCategory",
    "ProviderPurpose",
    "ProviderRouteAvailability",
    "ReviewState",
    "UtcDatetime",
    "Version",
)
