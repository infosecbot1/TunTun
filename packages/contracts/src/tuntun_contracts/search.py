from __future__ import annotations

from datetime import timedelta
from typing import Annotated, Any, Final, Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, ConfigDict, Field, model_validator

from .base import Commitment, ContractModel

CloudEgressState = Literal["ONLINE_ALLOWED", "OFFLINE_ONLY"]
WebMode = Literal["controlled", "no_web", "experimental_multi_pass"]
FreshnessNeed = Literal["none", "recent", "current", "source_attribution"]
_CROSS_FIELD_INVARIANTS_EXTENSION_KEY: Final = "x-tuntun-cross-field-invariants"
_CONTROLLED_REQUEST_SCHEMA_EXTRA: Final[dict[str, Any]] = {
    _CROSS_FIELD_INVARIANTS_EXTENSION_KEY: [
        {
            "constraint": "controlled-search-request-pass-number-is-one",
            "fields": ["mode", "pass_number"],
            "runtime_authoritative": True,
        },
        {
            "constraint": "controlled-search-request-carries-consumed-route-claim",
            "fields": ["route_authorization_id", "route_consumption"],
            "runtime_authoritative": True,
        },
        {
            "constraint": "controlled-search-request-binds-route-mode-parent-and-pass",
            "fields": [
                "mode",
                "experimental_parent_capability_id",
                "pass_number",
                "route_consumption",
            ],
            "runtime_authoritative": True,
        },
    ]
}
_WEB_MODE_DECISION_SCHEMA_EXTRA: Final[dict[str, Any]] = {
    _CROSS_FIELD_INVARIANTS_EXTENSION_KEY: [
        {
            "constraint": "controlled-mode-carries-one-parentless-pass",
            "fields": ["web_mode", "search_authorization"],
            "runtime_authoritative": True,
        },
        {
            "constraint": "experimental-mode-carries-parent-capability",
            "fields": ["web_mode", "search_authorization"],
            "runtime_authoritative": True,
        },
    ]
}
_SEARCH_RECEIPT_SCHEMA_EXTRA: Final[dict[str, Any]] = {
    _CROSS_FIELD_INVARIANTS_EXTENSION_KEY: [
        {
            "constraint": "controlled-search-receipt-has-one-pass",
            "fields": [
                "mode",
                "pass_count",
                "route_authorization_ids",
                "budget_reservation_ids",
                "budget_settlement_ids",
            ],
            "runtime_authoritative": True,
        },
        {
            "constraint": "controlled-search-receipt-source-count-at-most-eight",
            "fields": ["mode", "source_count"],
            "runtime_authoritative": True,
        },
    ]
}


class SearchRouteConsumptionClaim(ContractModel):
    schema_version: Literal["1.0"]
    route_authorization_id: UUID
    consumption_receipt_id: UUID
    provider_call_id: UUID
    request_id: UUID
    attempt_id: UUID
    budget_reservation_id: UUID
    mode: Literal["controlled", "experimental_multi_pass"]
    experimental_parent_capability_id: UUID | None = None
    pass_number: Annotated[int, Field(ge=1, le=4)]
    consumed_at: AwareDatetime
    expires_at: AwareDatetime

    @model_validator(mode="after")
    def bounded_claim_lifetime(self) -> Self:
        if self.expires_at <= self.consumed_at:
            raise ValueError("search route consumption claim must expire after consumption")
        return self


class SanitizedSearchRequest(ContractModel):
    model_config = ConfigDict(json_schema_extra=_CONTROLLED_REQUEST_SCHEMA_EXTRA)

    schema_version: Literal["1.0"]
    turn_id: UUID
    query_fragment: Annotated[str, Field(min_length=1, max_length=512)]
    locale: Literal["en", "hi", "hinglish"]
    freshness_need: FreshnessNeed
    result_cap: Annotated[int, Field(ge=1, le=8)]
    mode: Literal["controlled", "experimental_multi_pass"]
    experimental_parent_capability_id: UUID | None = None
    pass_number: Annotated[int, Field(ge=1, le=4)]
    route_authorization_id: UUID
    route_consumption: SearchRouteConsumptionClaim

    @model_validator(mode="after")
    def controlled_pass_and_claim_are_closed(self) -> Self:
        if self.mode == "controlled" and (
            self.pass_number != 1 or self.experimental_parent_capability_id is not None
        ):
            raise ValueError("controlled search request must use exactly one parentless pass")
        if (
            self.mode == "experimental_multi_pass"
            and self.experimental_parent_capability_id is None
        ):
            raise ValueError("experimental search request requires parent capability")
        if self.route_consumption.route_authorization_id != self.route_authorization_id:
            raise ValueError("search route consumption claim must bind route authorization")
        if self.route_consumption.mode != self.mode:
            raise ValueError("search route consumption claim must bind route mode")
        if self.route_consumption.pass_number != self.pass_number:
            raise ValueError("search route consumption claim must bind route pass")
        if (
            self.route_consumption.experimental_parent_capability_id
            != self.experimental_parent_capability_id
        ):
            raise ValueError("search route consumption claim must bind route parent")
        return self


class SearchRouteAuthorization(ContractModel):
    schema_version: Literal["1.0"]
    route_authorization_id: UUID
    request_id: UUID
    attempt_id: UUID
    household_id: UUID
    subject_id: UUID
    subject_authority_generation: Annotated[int, Field(ge=1)]
    session_id: UUID
    turn_id: UUID
    experimental_parent_capability_id: UUID | None = None
    pass_number: Annotated[int, Field(ge=1, le=4)]
    consent_receipt_id: UUID
    consent_generation: Annotated[int, Field(ge=1)]
    privacy_generation: Annotated[int, Field(ge=1)]
    purpose: Literal["web_search"]
    provider: Literal["openai"]
    model: Annotated[str, Field(min_length=1, max_length=128)]
    provider_review_version: Annotated[str, Field(min_length=1, max_length=128)]
    policy_version: Annotated[str, Field(min_length=1, max_length=128)]
    pricing_version: Annotated[str, Field(min_length=1, max_length=128)]
    citation_review_version: Annotated[str, Field(min_length=1, max_length=128)]
    source_cap: Annotated[int, Field(ge=1, le=8)]
    pass_cap: Annotated[int, Field(ge=1, le=4)]
    budget_reservation_id: UUID
    idempotency_key: UUID
    request_commitment: Commitment
    issued_at: AwareDatetime
    expires_at: AwareDatetime

    @model_validator(mode="after")
    def short_lived(self) -> Self:
        lifetime = self.expires_at - self.issued_at
        if self.expires_at <= self.issued_at or lifetime > timedelta(seconds=30):
            raise ValueError("search route lifetime must be positive and at most 30 seconds")
        if self.experimental_parent_capability_id is None and (
            self.pass_number != 1 or self.pass_cap != 1
        ):
            raise ValueError("controlled search must be exactly one parentless pass")
        if self.experimental_parent_capability_id is not None and self.pass_number > self.pass_cap:
            raise ValueError("experimental pass exceeds parent cap")
        return self


class SearchSourceCandidate(ContractModel):
    schema_version: Literal["1.0"]
    source_url: Annotated[str, Field(min_length=1, max_length=2048)]
    observed_at: AwareDatetime
    title: Annotated[str | None, Field(max_length=256)] = None
    cited_text: Annotated[str | None, Field(max_length=2048)] = None


class SearchFirstPassResult(ContractModel):
    schema_version: Literal["1.0"]
    turn_id: UUID
    route_authorization_id: UUID
    sources: Annotated[tuple[SearchSourceCandidate, ...], Field(max_length=8)]
    response_commitment: Commitment
    observed_at: AwareDatetime


class NormalizedSearchExcerpt(ContractModel):
    schema_version: Literal["1.0"]
    citation_id: Annotated[str, Field(min_length=16, max_length=128)]
    source_commitment: Commitment
    domain_commitment: Commitment
    normalized_text: Annotated[str, Field(max_length=2048)]
    observed_at: AwareDatetime
    valid_until: AwareDatetime

    @model_validator(mode="after")
    def bounded_lifetime(self) -> Self:
        lifetime = self.valid_until - self.observed_at
        if self.valid_until <= self.observed_at or lifetime > timedelta(minutes=10):
            raise ValueError("normalized excerpt lifetime must be positive and at most 10 minutes")
        return self


class SearchAnswer(ContractModel):
    schema_version: Literal["1.0"]
    answer_text: Annotated[str, Field(max_length=12000)]
    citation_ids: Annotated[tuple[str, ...], Field(max_length=20)]


class CitationInspection(ContractModel):
    schema_version: Literal["1.0"]
    citation_id: Annotated[str, Field(min_length=16, max_length=128)]
    status: Literal["validated_copy_only", "rejected_copy_only"]
    display_url: Annotated[str, Field(min_length=1, max_length=2048)]
    inspected_at: AwareDatetime
    expires_at: AwareDatetime

    @model_validator(mode="after")
    def bounded_lifetime(self) -> Self:
        lifetime = self.expires_at - self.inspected_at
        if self.expires_at <= self.inspected_at or lifetime > timedelta(minutes=10):
            raise ValueError("citation inspection lifetime must be positive and at most 10 minutes")
        return self


class WebModeDecision(ContractModel):
    model_config = ConfigDict(json_schema_extra=_WEB_MODE_DECISION_SCHEMA_EXTRA)

    schema_version: Literal["1.0"]
    cloud_state: CloudEgressState
    web_mode: WebMode
    reason_code: Annotated[str, Field(min_length=1, max_length=128)]
    reasoning_route_allowed: bool
    search_authorization: SearchRouteAuthorization | None

    @model_validator(mode="after")
    def exact_authority_shape(self) -> Self:
        searchable = self.web_mode in {"controlled", "experimental_multi_pass"}
        if self.cloud_state == "OFFLINE_ONLY":
            if (
                self.web_mode != "no_web"
                or self.reasoning_route_allowed
                or self.search_authorization is not None
            ):
                raise ValueError("offline-only decision cannot carry cloud or search authority")
        elif searchable != (self.search_authorization is not None):
            raise ValueError("online searchable mode requires exactly one search authorization")
        elif not self.reasoning_route_allowed:
            raise ValueError(
                "online web-mode decision requires the separately authorized reasoning route"
            )
        if self.search_authorization is not None:
            route = self.search_authorization
            if self.web_mode == "controlled" and (
                route.experimental_parent_capability_id is not None
                or route.pass_number != 1
                or route.pass_cap != 1
                or route.source_cap > 8
            ):
                raise ValueError("controlled mode requires one parentless pass")
            if (
                self.web_mode == "experimental_multi_pass"
                and route.experimental_parent_capability_id is None
            ):
                raise ValueError("experimental mode requires parent capability")
        return self


class SearchReceipt(ContractModel):
    model_config = ConfigDict(json_schema_extra=_SEARCH_RECEIPT_SCHEMA_EXTRA)

    schema_version: Literal["1.0"]
    receipt_id: UUID
    route_authorization_ids: Annotated[tuple[UUID, ...], Field(min_length=1, max_length=4)]
    turn_id: UUID
    mode: Literal["controlled", "experimental_multi_pass"]
    provider_id: Annotated[str, Field(min_length=1, max_length=128)]
    provider_review_version: Annotated[str, Field(min_length=1, max_length=128)]
    source_count: Annotated[int, Field(ge=0, le=20)]
    citation_count: Annotated[int, Field(ge=0, le=20)]
    pass_count: Annotated[int, Field(ge=1, le=4)]
    request_commitment: Commitment
    source_set_commitment: Commitment
    result_commitment: Commitment
    budget_reservation_ids: Annotated[tuple[UUID, ...], Field(min_length=1, max_length=4)]
    budget_settlement_ids: Annotated[tuple[UUID, ...], Field(min_length=1, max_length=4)]
    actual_cost_micro_sgd: Annotated[int, Field(ge=0)]
    decision_code: Annotated[str, Field(min_length=1, max_length=128)]
    occurred_at: AwareDatetime

    @model_validator(mode="after")
    def one_budget_lifecycle_per_pass(self) -> Self:
        if not (
            len(self.route_authorization_ids)
            == len(self.budget_reservation_ids)
            == len(self.budget_settlement_ids)
            == self.pass_count
        ):
            raise ValueError("one route and budget lifecycle required per search pass")
        if self.mode == "controlled":
            if self.pass_count != 1:
                raise ValueError("controlled receipt requires one pass")
            if self.source_count > 8:
                raise ValueError("controlled receipt source cap exceeded")
        return self


class SearchModeSummaryV1(ContractModel):
    schema_version: Literal["1.0"]
    web_mode: WebMode
    reason_code: Annotated[str, Field(min_length=1, max_length=128)]
    controlled_available: bool
    experimental_available: bool
    source_cap: Annotated[int, Field(ge=0, le=20)]
    pass_cap: Annotated[int, Field(ge=0, le=4)]
    experimental_expires_at: AwareDatetime | None


class SearchStatusV1(ContractModel):
    schema_version: Literal["1.0"]
    cloud_state: CloudEgressState
    mode: SearchModeSummaryV1
    health: Literal["healthy", "unavailable", "disabled"]
    provider_review_version: Annotated[str | None, Field(max_length=128)]
    provider_review_age_seconds: Annotated[int | None, Field(ge=0)]
    pricing_version: Annotated[str | None, Field(max_length=128)]
    search_tool_version: Annotated[str | None, Field(max_length=128)]
    reserved_cost_micro_sgd: Annotated[int, Field(ge=0)]
    actual_cost_micro_sgd: Annotated[int, Field(ge=0)]
    citation_status: Literal["not_started", "validated", "rejected", "partial", "unavailable"]
    latest_receipt_id: UUID | None
    observed_at: AwareDatetime
    valid_until: AwareDatetime

    @model_validator(mode="after")
    def coherent_status(self) -> Self:
        if self.valid_until <= self.observed_at:
            raise ValueError("search status validity must be positive")
        if self.cloud_state == "OFFLINE_ONLY" and self.mode.web_mode != "no_web":
            raise ValueError("offline-only status cannot advertise a searchable mode")
        return self
