from __future__ import annotations

from datetime import timedelta
from typing import Annotated, Final, Literal, Self

from pydantic import AfterValidator, AwareDatetime, Field, model_validator
from tuntun_contracts.provider import ProviderName
from tuntun_core.api.dtos import (
    BUDGET_HARD_LIMIT_MICROS_SGD,
    BUDGET_SOFT_LIMIT_MICROS_SGD,
    BoundMutationRequest,
    BudgetPatchRequest,
    OwnerApiModel,
)
from tuntun_core.api.profile_consent_dtos import (
    ConsentHealth,
    OverviewView,
    StatusEventView,
)

_NO_CONTROL_CHARS_PATTERN: Final = r"^[^\x00-\x1f\x7f]+$"
_OPAQUE_APPROVAL_ID_PATTERN: Final = r"^appr_[A-Za-z0-9_-]{11,123}$"
_OPAQUE_CURSOR_PATTERN: Final = r"^[A-Za-z0-9_-]+$"
_HEX_SHA256_PATTERN: Final = r"^[0-9a-f]{64}$"
_MODEL_SLUG_PATTERN: Final = r"^[A-Za-z0-9_.:-]+$"
_MONTH_KEY_PATTERN: Final = r"^[0-9]{4}-(?:0[1-9]|1[0-2])$"
_OWNER_API_PATH_PATTERN: Final = r"^/api/v1(?:/[A-Za-z0-9{}_-]+)+$"
_SEARCH_RESULT_ID_PATTERN: Final = r"^[A-Za-z0-9_.:-]+$"
_PROVIDER_REVIEW_MAX_AGE: Final = timedelta(days=90)
_PURPOSE_TO_CATEGORY: Final[dict[str, str]] = {
    "cloud_stt": "stt",
    "cloud_reasoning": "llm",
    "cloud_tts": "tts",
}
_OPENAI_ENABLED_ROUTES: Final[frozenset[tuple[str, str]]] = frozenset(
    {
        ("cloud_stt", "gpt-transcribe"),
        ("cloud_reasoning", "gpt-5.6-sol"),
        ("cloud_tts", "tts-1"),
    }
)


def _require_nonzero_digest(value: str) -> str:
    if value == "0" * 64:
        raise ValueError("digest must not be all zeroes")
    return value


type AdminDisplayText = Annotated[
    str,
    Field(min_length=1, max_length=256, pattern=_NO_CONTROL_CHARS_PATTERN),
]
type AdminDisplayText512 = Annotated[
    str,
    Field(min_length=1, max_length=512, pattern=_NO_CONTROL_CHARS_PATTERN),
]
type ApprovalHandle = Annotated[
    str,
    Field(min_length=16, max_length=128, pattern=_OPAQUE_APPROVAL_ID_PATTERN),
]
type OpaquePageCursor = Annotated[
    str,
    Field(min_length=16, max_length=512, pattern=_OPAQUE_CURSOR_PATTERN),
]
type HexSha256 = Annotated[
    str,
    Field(pattern=_HEX_SHA256_PATTERN),
    AfterValidator(_require_nonzero_digest),
]
type ModelSlug = Annotated[str, Field(min_length=1, max_length=128, pattern=_MODEL_SLUG_PATTERN)]
type MonthKey = Annotated[str, Field(pattern=_MONTH_KEY_PATTERN)]
type MicrosSgd = Annotated[int, Field(ge=0, le=1_000_000_000_000)]
type ApprovalStorageImpact = Literal["none", "low", "moderate", "high"]
type ApprovalCountImpact = Literal["none", "single", "few", "many"]
type OwnerApiSurfacePath = Annotated[
    str,
    Field(min_length=7, max_length=128, pattern=_OWNER_API_PATH_PATTERN),
]
type OwnerConsoleRouteId = Literal[
    "home",
    "family",
    "approvals",
    "people-identity",
    "memory",
    "ai-budget",
    "reachy-offline",
    "privacy",
    "privacy-access",
    "backups",
    "audit",
    "system",
]
type OwnerSearchResultKind = Literal["owner_record", "device", "route"]
type OwnerSearchQuery = Annotated[
    str,
    Field(min_length=1, max_length=64, pattern=_NO_CONTROL_CHARS_PATTERN),
]
type OwnerSearchResultId = Annotated[
    str,
    Field(min_length=8, max_length=128, pattern=_SEARCH_RESULT_ID_PATTERN),
]

type ApprovalKind = Literal[
    "memory",
    "identity_enrollment",
    "sensitive_change",
    "budget",
    "provider",
]
type ApprovalState = Literal["pending", "approved", "rejected", "expired"]
type ApprovalRisk = Literal["low", "medium", "high", "critical"]
type ApprovalSensitivityBand = Literal["low", "moderate", "high", "restricted"]
type ProviderPurpose = Literal["cloud_stt", "cloud_reasoning", "cloud_tts"]
type ProviderCategory = Literal["stt", "llm", "tts"]
type ProviderFreshnessState = Literal["current", "stale", "missing", "drifted"]
type ProviderReviewState = Literal["current", "stale", "missing", "drifted", "rejected"]
type ProviderAvailability = Literal[
    "enabled",
    "disabled",
    "review_required",
    "pricing_required",
    "unavailable",
]
type BudgetState = Literal["ok", "soft_warning", "hard_stopped", "unavailable"]


class ApprovalDecisionFields(OwnerApiModel):
    confirmed: Literal[True]


class ApprovalEditFields(OwnerApiModel):
    confirmed: Literal[True]
    replacement_summary: AdminDisplayText512


class ApprovalFilter(OwnerApiModel):
    state: ApprovalState | None = None
    kind: ApprovalKind | None = None
    risk: ApprovalRisk | None = None
    limit: Annotated[int, Field(ge=1, le=100)] = 50
    cursor: OpaquePageCursor | None = None


class OwnerSearchFilter(OwnerApiModel):
    query: OwnerSearchQuery
    limit: Annotated[int, Field(ge=1, le=20)] = 8


class OwnerSearchResultView(OwnerApiModel):
    result_id: OwnerSearchResultId
    kind: OwnerSearchResultKind
    label: AdminDisplayText
    target_route: OwnerConsoleRouteId
    description: AdminDisplayText512 | None = None


class OwnerSearchView(OwnerApiModel):
    query: OwnerSearchQuery
    results: Annotated[tuple[OwnerSearchResultView, ...], Field(max_length=20)] = ()
    truncated: bool

    @model_validator(mode="after")
    def result_ids_are_unique(self) -> Self:
        result_ids = tuple(result.result_id for result in self.results)
        if len(result_ids) != len(set(result_ids)):
            raise ValueError("duplicate owner search result")
        return self


class OwnerConsoleCapabilitiesView(OwnerApiModel):
    access_mode: Literal["loopback", "lan_https"]
    read_paths: Annotated[tuple[OwnerApiSurfacePath, ...], Field(max_length=64)] = ()
    mutation_paths: Annotated[tuple[OwnerApiSurfacePath, ...], Field(max_length=64)] = ()
    event_stream_paths: Annotated[tuple[OwnerApiSurfacePath, ...], Field(max_length=16)] = ()
    lan_https_available: bool
    owner_search_available: bool
    feature_manifest_available: bool
    generated_at: AwareDatetime

    @model_validator(mode="after")
    def paths_are_unique_and_truthful(self) -> Self:
        for paths in (self.read_paths, self.mutation_paths, self.event_stream_paths):
            if len(paths) != len(set(paths)):
                raise ValueError("owner capability paths must be unique")
        if self.owner_search_available is ("/api/v1/search" not in self.read_paths):
            raise ValueError("owner search capability must match read paths")
        if self.lan_https_available and "/api/v1/access" not in self.mutation_paths:
            raise ValueError("LAN HTTPS capability requires access mutation path")
        if self.feature_manifest_available and "/api/v1/feature-manifest" not in self.read_paths:
            raise ValueError("feature manifest capability requires manifest read path")
        return self


class ApprovalDecisionRequest(BoundMutationRequest):
    desired_decision: ApprovalDecisionFields


class ApprovalEditDecisionRequest(BoundMutationRequest):
    desired_edit: ApprovalEditFields


class ApprovalSummaryView(OwnerApiModel):
    approval_id: ApprovalHandle
    kind: ApprovalKind
    state: ApprovalState
    risk: ApprovalRisk
    sensitivity: ApprovalSensitivityBand
    summary: AdminDisplayText
    created_at: AwareDatetime
    reviewed_at: AwareDatetime | None = None
    expires_at: AwareDatetime | None = None
    storage_impact: ApprovalStorageImpact
    count_impact: ApprovalCountImpact
    consent_health: ConsentHealth
    requires_step_up: bool

    @model_validator(mode="after")
    def lifecycle_state_matches_timestamps(self) -> Self:
        if self.expires_at is not None and self.expires_at <= self.created_at:
            raise ValueError("approval expiry must be after created_at")
        if self.state == "pending":
            if self.reviewed_at is not None:
                raise ValueError("pending approvals cannot have reviewed_at")
            if self.expires_at is None:
                raise ValueError("pending approvals require expires_at")
        elif self.state == "expired":
            if self.reviewed_at is not None:
                raise ValueError("expired approvals cannot have reviewed_at")
            if self.expires_at is None:
                raise ValueError("expired approvals require expires_at")
        else:
            if self.reviewed_at is None:
                raise ValueError("reviewed_at is required for decided approvals")
            if self.reviewed_at < self.created_at:
                raise ValueError("reviewed_at cannot be before created_at")
            if self.expires_at is not None and self.reviewed_at >= self.expires_at:
                raise ValueError("reviewed_at must precede approval expiry")
        return self


class ApprovalView(ApprovalSummaryView):
    updated_at: AwareDatetime

    @model_validator(mode="after")
    def updated_at_follows_lifecycle(self) -> Self:
        if self.updated_at < self.created_at:
            raise ValueError("updated_at cannot be before created_at")
        if self.reviewed_at is not None and self.updated_at < self.reviewed_at:
            raise ValueError("updated_at cannot be before reviewed_at")
        return self


class ApprovalListView(OwnerApiModel):
    items: Annotated[tuple[ApprovalSummaryView, ...], Field(max_length=100)] = ()
    next_cursor: OpaquePageCursor | None = None


class ProviderPatchFields(OwnerApiModel):
    enabled: bool


class ProviderReviewFields(OwnerApiModel):
    accept_current_evidence: Literal[True]
    acknowledge_non_zdr_processing: Literal[True]
    acknowledge_provider_limit_is_defense_in_depth: Literal[True]


class ProviderPatchRequest(BoundMutationRequest):
    desired_provider: ProviderPatchFields


class ProviderReviewRequest(BoundMutationRequest):
    desired_review: ProviderReviewFields


class ProviderReviewStatusView(OwnerApiModel):
    state: ProviderReviewState
    accepted: bool
    reviewed_at: AwareDatetime | None = None
    expires_at: AwareDatetime | None = None
    source_sha256: HexSha256 | None = None
    dashboard_sha256: HexSha256 | None = None

    @model_validator(mode="after")
    def review_state_matches_timestamp_and_source_shape(self) -> Self:
        evidence_values = (
            self.reviewed_at,
            self.expires_at,
            self.source_sha256,
            self.dashboard_sha256,
        )
        if self.state == "missing":
            if self.accepted or any(value is not None for value in evidence_values):
                raise ValueError("missing provider review must not carry review evidence")
            return self

        if self.state == "current":
            if not self.accepted:
                raise ValueError("current provider review must be accepted")
            if self.reviewed_at is None:
                raise ValueError("reviewed_at is required for current provider review")
            if self.expires_at is None:
                raise ValueError("expires_at is required for current provider review")
            if self.source_sha256 is None or self.dashboard_sha256 is None:
                raise ValueError("current provider review requires source evidence")
        else:
            if self.accepted:
                raise ValueError("non-current provider review cannot be accepted")
            if any(value is None for value in evidence_values):
                raise ValueError("provider review evidence must be complete for this state")
        if self.reviewed_at is None or self.expires_at is None:
            raise ValueError("provider review evidence must be complete for this state")
        if self.source_sha256 is None or self.dashboard_sha256 is None:
            raise ValueError("provider review evidence must be complete for this state")
        if self.reviewed_at >= self.expires_at:
            raise ValueError("reviewed_at must be before expires_at")
        if self.expires_at - self.reviewed_at > _PROVIDER_REVIEW_MAX_AGE:
            raise ValueError("provider review expires_at must be within 90 days")
        return self


class ProviderPricingStatusView(OwnerApiModel):
    state: ProviderFreshnessState
    pricing_version: ModelSlug | None = None
    fx_version: ModelSlug | None = None
    effective_at: AwareDatetime | None = None
    expires_at: AwareDatetime | None = None
    price_source_sha256: HexSha256 | None = None
    fx_source_sha256: HexSha256 | None = None

    @model_validator(mode="after")
    def pricing_state_matches_timestamp_and_source_shape(self) -> Self:
        values = (
            self.pricing_version,
            self.fx_version,
            self.effective_at,
            self.expires_at,
            self.price_source_sha256,
            self.fx_source_sha256,
        )
        if self.state == "missing":
            if any(value is not None for value in values):
                raise ValueError("missing provider pricing must not carry pricing evidence")
            return self

        if any(value is None for value in values):
            if self.state == "current":
                raise ValueError("current provider pricing requires complete evidence")
            raise ValueError("provider pricing evidence must be complete for this state")
        if self.effective_at is None or self.expires_at is None:
            raise ValueError("provider pricing evidence must be complete for this state")
        if self.effective_at >= self.expires_at:
            raise ValueError("effective_at must be before expires_at")
        return self


class ProviderHardLimitView(OwnerApiModel):
    threshold_micros_usd: Annotated[int, Field(ge=1, le=100_000_000)]
    currency: Literal["USD"]
    interval: Literal["provider_month"]
    enforcement_status: Literal["enforcing"]
    runtime_credential_kind: Literal["project_service_account"]
    runtime_admin_key_present: Literal[False]
    project_identity_state: Literal["bound"]


class ProviderRouteView(OwnerApiModel):
    purpose: ProviderPurpose
    category: ProviderCategory
    configured_model: ModelSlug
    availability: ProviderAvailability
    review_state: ProviderReviewState
    pricing_state: ProviderFreshnessState

    @model_validator(mode="after")
    def route_state_is_exact_and_current_when_enabled(self) -> Self:
        if self.category != _PURPOSE_TO_CATEGORY[self.purpose]:
            raise ValueError("provider route purpose/category mismatch")
        if self.availability == "enabled" and (
            self.review_state != "current" or self.pricing_state != "current"
        ):
            raise ValueError("enabled provider route requires current review and pricing")
        return self


class ProviderView(OwnerApiModel):
    provider: ProviderName
    enabled: bool
    availability: ProviderAvailability
    review: ProviderReviewStatusView
    pricing: ProviderPricingStatusView
    hard_limit: ProviderHardLimitView | None = None
    routes: Annotated[tuple[ProviderRouteView, ...], Field(max_length=8)] = ()
    updated_at: AwareDatetime

    @model_validator(mode="after")
    def enabled_state_requires_current_gates(self) -> Self:
        if self.provider is not ProviderName.OPENAI and self.hard_limit is not None:
            raise ValueError("non-OpenAI provider cannot carry OpenAI hard limit evidence")
        if (
            self.provider is ProviderName.OPENAI
            and self.review.state == "current"
            and self.hard_limit is None
        ):
            raise ValueError("current OpenAI review requires OpenAI hard limit evidence")
        purposes = tuple(route.purpose for route in self.routes)
        if len(purposes) != len(set(purposes)):
            raise ValueError("duplicate provider route purpose")
        enabled_routes = tuple(route for route in self.routes if route.availability == "enabled")
        if self.provider is ProviderName.QWEN and (self.availability == "enabled" or self.routes):
            raise ValueError("Qwen route is not commissioned")
        if self.provider is ProviderName.OPENAI and any(
            (route.purpose, route.configured_model) not in _OPENAI_ENABLED_ROUTES
            for route in self.routes
        ):
            raise ValueError("provider route is outside the frozen OpenAI route matrix")
        if enabled_routes and (not self.enabled or self.availability != "enabled"):
            raise ValueError("disabled provider cannot expose enabled routes")
        if self.availability != "enabled":
            return self
        if not self.enabled:
            raise ValueError("provider gate cannot report enabled while disabled")
        if not enabled_routes:
            raise ValueError("enabled provider requires an enabled route")
        if self.review.state != "current" or self.pricing.state != "current":
            raise ValueError("provider gate cannot report enabled without current gates")
        return self


class ProviderListView(OwnerApiModel):
    providers: Annotated[tuple[ProviderView, ...], Field(max_length=8)] = ()

    @model_validator(mode="after")
    def providers_are_unique(self) -> Self:
        names = tuple(provider.provider for provider in self.providers)
        if len(names) != len(set(names)):
            raise ValueError("duplicate provider")
        return self


class ProviderReviewView(OwnerApiModel):
    provider: ProviderName
    review: ProviderReviewStatusView
    hard_limit: ProviderHardLimitView | None = None
    updated_at: AwareDatetime

    @model_validator(mode="after")
    def accepted_openai_review_requires_hard_limit(self) -> Self:
        if self.provider is not ProviderName.OPENAI and self.hard_limit is not None:
            raise ValueError("non-OpenAI provider cannot carry OpenAI hard limit evidence")
        if (
            self.provider is ProviderName.OPENAI
            and self.review.state == "current"
            and self.hard_limit is None
        ):
            raise ValueError("provider review requires the OpenAI hard limit evidence")
        return self


class BudgetView(OwnerApiModel):
    generated_at: AwareDatetime
    month_key: MonthKey
    timezone: Literal["Asia/Singapore"]
    soft_limit_micros_sgd: Literal[100_000_000]
    hard_limit_micros_sgd: Annotated[
        int,
        Field(ge=BUDGET_SOFT_LIMIT_MICROS_SGD, le=BUDGET_HARD_LIMIT_MICROS_SGD),
    ]
    spent_micros_sgd: MicrosSgd
    reserved_micros_sgd: MicrosSgd
    projected_micros_sgd: MicrosSgd
    state: BudgetState
    provider_review_state: ProviderReviewState
    pricing_state: ProviderFreshnessState
    updated_at: AwareDatetime

    @model_validator(mode="after")
    def budget_totals_and_state_are_consistent(self) -> Self:
        minimum_projected = self.spent_micros_sgd + self.reserved_micros_sgd
        if self.projected_micros_sgd < minimum_projected:
            raise ValueError("projected_micros_sgd cannot be below spent plus reserved")
        if self.updated_at > self.generated_at:
            raise ValueError("updated_at cannot be after generated_at")
        if self.state != "unavailable" and (
            self.provider_review_state != "current" or self.pricing_state != "current"
        ):
            raise ValueError("non-current provider gates require unavailable budget state")
        if self.state == "ok" and self.projected_micros_sgd > BUDGET_SOFT_LIMIT_MICROS_SGD:
            raise ValueError("soft_warning is required above the soft limit")
        if self.state == "soft_warning" and not (
            BUDGET_SOFT_LIMIT_MICROS_SGD < self.projected_micros_sgd <= self.hard_limit_micros_sgd
        ):
            raise ValueError("soft_warning requires projected spend within warning range")
        if self.state == "hard_stopped" and (
            self.projected_micros_sgd <= self.hard_limit_micros_sgd
        ):
            raise ValueError("hard_stopped requires projected spend above the hard limit")
        return self


OWNER_ADMIN_SHARED_ROUTE_DTO_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
    OverviewView,
    StatusEventView,
    BudgetPatchRequest,
)

OWNER_ADMIN_ROUTE_DTO_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
    OverviewView,
    StatusEventView,
    OwnerConsoleCapabilitiesView,
    OwnerSearchFilter,
    OwnerSearchView,
    ApprovalFilter,
    ApprovalListView,
    ApprovalDecisionRequest,
    ApprovalView,
    ApprovalEditDecisionRequest,
    ProviderListView,
    ProviderPatchRequest,
    ProviderView,
    ProviderReviewRequest,
    ProviderReviewView,
    BudgetView,
    BudgetPatchRequest,
)

OWNER_ADMIN_SUPPORTING_DTO_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
    ApprovalDecisionFields,
    ApprovalEditFields,
    ApprovalSummaryView,
    OwnerSearchResultView,
    ProviderPatchFields,
    ProviderReviewFields,
    ProviderReviewStatusView,
    ProviderPricingStatusView,
    ProviderHardLimitView,
    ProviderRouteView,
)

OWNER_ADMIN_DOMAIN_MUTATION_REQUEST_MODELS: Final[tuple[type[BoundMutationRequest], ...]] = (
    ApprovalDecisionRequest,
    ApprovalEditDecisionRequest,
    ProviderPatchRequest,
    ProviderReviewRequest,
    BudgetPatchRequest,
)

OWNER_ADMIN_OWNER_DTO_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
    OWNER_ADMIN_ROUTE_DTO_MODELS + OWNER_ADMIN_SUPPORTING_DTO_MODELS
)

__all__ = (
    "AdminDisplayText",
    "AdminDisplayText512",
    "ApprovalDecisionFields",
    "ApprovalDecisionRequest",
    "ApprovalEditDecisionRequest",
    "ApprovalEditFields",
    "ApprovalFilter",
    "ApprovalHandle",
    "ApprovalCountImpact",
    "ApprovalKind",
    "ApprovalListView",
    "ApprovalRisk",
    "ApprovalSensitivityBand",
    "ApprovalState",
    "ApprovalSummaryView",
    "ApprovalStorageImpact",
    "ApprovalView",
    "BUDGET_HARD_LIMIT_MICROS_SGD",
    "BUDGET_SOFT_LIMIT_MICROS_SGD",
    "BoundMutationRequest",
    "BudgetPatchRequest",
    "BudgetState",
    "BudgetView",
    "ConsentHealth",
    "HexSha256",
    "MicrosSgd",
    "ModelSlug",
    "MonthKey",
    "OwnerApiSurfacePath",
    "OwnerConsoleCapabilitiesView",
    "OwnerConsoleRouteId",
    "OwnerSearchFilter",
    "OwnerSearchQuery",
    "OwnerSearchResultId",
    "OwnerSearchResultKind",
    "OwnerSearchResultView",
    "OwnerSearchView",
    "OWNER_ADMIN_DOMAIN_MUTATION_REQUEST_MODELS",
    "OWNER_ADMIN_OWNER_DTO_MODELS",
    "OWNER_ADMIN_ROUTE_DTO_MODELS",
    "OWNER_ADMIN_SHARED_ROUTE_DTO_MODELS",
    "OWNER_ADMIN_SUPPORTING_DTO_MODELS",
    "OpaquePageCursor",
    "OverviewView",
    "OwnerApiModel",
    "ProviderAvailability",
    "ProviderCategory",
    "ProviderFreshnessState",
    "ProviderHardLimitView",
    "ProviderListView",
    "ProviderName",
    "ProviderPatchFields",
    "ProviderPatchRequest",
    "ProviderPricingStatusView",
    "ProviderPurpose",
    "ProviderReviewFields",
    "ProviderReviewRequest",
    "ProviderReviewState",
    "ProviderReviewStatusView",
    "ProviderReviewView",
    "ProviderRouteView",
    "ProviderView",
    "StatusEventView",
)
