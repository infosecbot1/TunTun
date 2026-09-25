from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from typing import Annotated, Any, Final, Literal, cast
from uuid import UUID

from pydantic import (
    AwareDatetime,
    Field,
    TypeAdapter,
    ValidationInfo,
    field_validator,
    model_validator,
)
from tuntun_core.api.dtos import (
    AcceptedOperationView,
    BoundMutationRequest,
    ExactLabelMutationRequest,
    OneTimeDownloadView,
    OwnerApiModel,
    ProfileDeleteRequest,
)
from tuntun_core.domain.profile import ConsentPurpose, ProfileClass

_NO_CONTROL_CHARS_PATTERN: Final = r"^[^\x00-\x1f\x7f]+$"
_OPAQUE_CURSOR_PATTERN: Final = r"^[A-Za-z0-9_-]+$"

type ConsentDecision = Literal["granted", "revoked"]
type ConsentHealth = Literal["ok", "needs_attention", "unavailable"]
type ConsentState = Literal["granted", "revoked", "expired", "missing"]
type ConsentListState = Literal[
    "granted",
    "revoked",
    "expired",
    "missing",
    "not_yet_valid",
    "authority_changed",
]
type CreatableProfileClass = Literal[ProfileClass.ADULT, ProfileClass.K2, ProfileClass.N1]
type ProfileExportFormat = Literal["ttbk"]
type ProfileExportScope = Literal["whole_profile"]
type StatusEventKind = Literal[
    "overview_changed",
    "operation_state_changed",
    "profile_created",
    "profile_deleted",
    "profile_export_ready",
    "profile_updated",
    "consent_granted",
    "consent_revoked",
    "approval_state_changed",
    "budget_changed",
    "provider_review_changed",
    "provider_state_changed",
]

type DisplayLabel = Annotated[
    str,
    Field(min_length=1, max_length=128, pattern=_NO_CONTROL_CHARS_PATTERN),
]
type DisplayText = Annotated[
    str,
    Field(min_length=1, max_length=256, pattern=_NO_CONTROL_CHARS_PATTERN),
]
type OpaquePageCursor = Annotated[
    str,
    Field(min_length=16, max_length=512, pattern=_OPAQUE_CURSOR_PATTERN),
]


class ProfileCreateFields(OwnerApiModel):
    profile_class: CreatableProfileClass
    display_label: DisplayLabel


class ProfilePatchFields(OwnerApiModel):
    display_label: DisplayLabel


class ConsentGrantFields(OwnerApiModel):
    purpose: ConsentPurpose
    disclosure_acknowledged: Literal[True]


class ConsentRevokeFields(OwnerApiModel):
    revoked: Literal[True]


class ProfileExportFields(OwnerApiModel):
    format: ProfileExportFormat
    scope: ProfileExportScope


class ProfileFilter(OwnerApiModel):
    profile_class: ProfileClass | None = None
    active: bool | None = None
    limit: Annotated[int, Field(ge=1, le=100)] = 50
    cursor: OpaquePageCursor | None = None


class ProfileCreateRequest(BoundMutationRequest):
    desired_profile: ProfileCreateFields


class ProfilePatchRequest(BoundMutationRequest):
    desired_profile: ProfilePatchFields


class ConsentGrantRequest(BoundMutationRequest):
    desired_consent: ConsentGrantFields


class ConsentRevokeRequest(BoundMutationRequest):
    desired_consent: ConsentRevokeFields


class ProfileExportRequest(ExactLabelMutationRequest):
    desired_export: ProfileExportFields


class OverviewView(OwnerApiModel):
    generated_at: AwareDatetime
    profile_count: Annotated[int, Field(ge=0, le=16)]
    active_profile_count: Annotated[int, Field(ge=0, le=16)]
    consent_health: ConsentHealth
    pending_operation_count: Annotated[int, Field(ge=0, le=128)]

    @model_validator(mode="after")
    def active_profile_count_cannot_exceed_total(self) -> OverviewView:
        if self.active_profile_count > self.profile_count:
            raise ValueError("active_profile_count cannot exceed profile_count")
        return self


class ProfileSummaryView(OwnerApiModel):
    profile_id: UUID
    profile_class: ProfileClass
    display_label: DisplayLabel
    active: bool
    consent_health: ConsentHealth
    updated_at: AwareDatetime

    @model_validator(mode="before")
    @classmethod
    def normalize_and_validate_contract_value(
        cls,
        value: Any,
        info: ValidationInfo,
    ) -> Any:
        normalize = cast(
            Callable[[Any, ValidationInfo], Any],
            super().normalize_and_validate_contract_value,
        )
        if not isinstance(value, Mapping) or "display_label" not in value:
            return normalize(value, info)
        raw_display_label = value["display_label"]
        normalized_input = dict(value)
        del normalized_input["display_label"]
        normalized = normalize(normalized_input, info)
        if not isinstance(normalized, Mapping):
            return normalized
        result = dict(normalized)
        result["display_label"] = raw_display_label
        return result

    @field_validator("display_label")
    @classmethod
    def display_label_is_utf8_encodable(cls, value: str) -> str:
        try:
            value.encode("utf-8")
        except UnicodeEncodeError as error:
            raise ValueError("display_label must be UTF-8 encodable") from error
        return value


class ProfileView(ProfileSummaryView):
    created_at: AwareDatetime
    revoked_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def revoked_profiles_are_inactive(self) -> ProfileView:
        if self.revoked_at is not None and self.active:
            raise ValueError("revoked profiles must be inactive")
        return self


class ProfileListView(OwnerApiModel):
    profiles: Annotated[tuple[ProfileSummaryView, ...], Field(max_length=100)] = ()
    next_cursor: OpaquePageCursor | None = None

    @model_validator(mode="before")
    @classmethod
    def normalize_and_validate_contract_value(
        cls,
        value: Any,
        info: ValidationInfo,
    ) -> Any:
        normalize = cast(
            Callable[[Any, ValidationInfo], Any],
            super().normalize_and_validate_contract_value,
        )
        if not isinstance(value, Mapping) or "profiles" not in value:
            return normalize(value, info)
        raw_profiles = value["profiles"]
        normalized_input = dict(value)
        del normalized_input["profiles"]
        normalized = normalize(normalized_input, info)
        if not isinstance(normalized, Mapping):
            return normalized
        result = dict(normalized)
        if info.mode == "json":
            profiles_json = json.dumps(
                raw_profiles,
                allow_nan=False,
                ensure_ascii=True,
                separators=(",", ":"),
            )
            profiles_field = cls.model_fields["profiles"]
            result["profiles"] = TypeAdapter(profiles_field.rebuild_annotation()).validate_json(
                profiles_json,
                strict=True,
                context=info.context,
            )
        else:
            result["profiles"] = raw_profiles
        return result


class ConsentView(OwnerApiModel):
    purpose: ConsentPurpose
    state: ConsentListState
    display_text: DisplayText
    granted_at: AwareDatetime | None = None
    expires_at: AwareDatetime | None = None
    updated_at: AwareDatetime | None

    @field_validator("display_text")
    @classmethod
    def display_text_is_utf8_encodable(cls, value: str) -> str:
        try:
            value.encode("utf-8")
        except UnicodeEncodeError as error:
            raise ValueError("display_text must be UTF-8 encodable") from error
        return value

    @model_validator(mode="after")
    def dates_match_projection_state(self) -> ConsentView:
        if self.state == "missing":
            if any(
                value is not None for value in (self.granted_at, self.expires_at, self.updated_at)
            ):
                raise ValueError("missing consent cannot have decision dates")
            return self

        if self.updated_at is None:
            raise ValueError("recorded consent requires updated_at")

        if self.state == "revoked":
            if self.granted_at is not None or self.expires_at is not None:
                raise ValueError("revoked consent cannot have grant dates")
            return self

        if self.state == "authority_changed" and self.granted_at is None:
            if self.expires_at is not None:
                raise ValueError("revoked authority change cannot have expires_at")
            return self

        if self.granted_at is None or self.granted_at != self.updated_at:
            raise ValueError("grant-bearing consent requires matching decision dates")
        if self.expires_at is not None and self.expires_at <= self.granted_at:
            raise ValueError("consent expiry must be later than grant")
        if self.state == "expired" and self.expires_at is None:
            raise ValueError("expired consent requires expires_at")
        return self


class ConsentListView(OwnerApiModel):
    profile_id: UUID
    consents: Annotated[tuple[ConsentView, ...], Field(max_length=8)] = ()

    @model_validator(mode="after")
    def consent_purposes_are_unique(self) -> ConsentListView:
        purposes = tuple(consent.purpose for consent in self.consents)
        if len(purposes) != len(set(purposes)):
            raise ValueError("duplicate consent purpose")
        return self


class ConsentReceiptView(OwnerApiModel):
    purpose: ConsentPurpose
    decision: ConsentDecision
    state: ConsentState
    display_text: DisplayText
    issued_at: AwareDatetime
    expires_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def receipt_state_matches_decision(self) -> ConsentReceiptView:
        if self.decision == "granted" and self.state != "granted":
            raise ValueError("granted consent receipt must have granted state")
        if self.decision == "revoked" and self.state != "revoked":
            raise ValueError("revoked consent receipt must have revoked state")
        return self


class StatusEventView(OwnerApiModel):
    event_id: UUID
    sequence: Annotated[int, Field(ge=0)]
    kind: StatusEventKind
    occurred_at: AwareDatetime
    profile_id: UUID | None = None
    profile_class: ProfileClass | None = None
    summary: DisplayText


PROFILE_CONSENT_ROUTE_DTO_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
    OverviewView,
    StatusEventView,
    ProfileFilter,
    ProfileListView,
    ProfileCreateRequest,
    ProfileView,
    ProfilePatchRequest,
    ProfileDeleteRequest,
    AcceptedOperationView,
    ConsentListView,
    ConsentGrantRequest,
    ConsentReceiptView,
    ConsentRevokeRequest,
    ProfileExportRequest,
    OneTimeDownloadView,
)

PROFILE_CONSENT_SUPPORTING_DTO_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
    ProfileCreateFields,
    ProfilePatchFields,
    ConsentGrantFields,
    ConsentRevokeFields,
    ProfileExportFields,
    ConsentView,
    ProfileSummaryView,
)

PROFILE_CONSENT_SHARED_BASE_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
    OwnerApiModel,
    BoundMutationRequest,
    ExactLabelMutationRequest,
)

PROFILE_CONSENT_DOMAIN_MUTATION_REQUEST_MODELS: Final[tuple[type[BoundMutationRequest], ...]] = (
    ProfileCreateRequest,
    ProfilePatchRequest,
    ProfileDeleteRequest,
    ConsentGrantRequest,
    ConsentRevokeRequest,
    ProfileExportRequest,
)

PROFILE_CONSENT_OWNER_DTO_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
    PROFILE_CONSENT_ROUTE_DTO_MODELS + PROFILE_CONSENT_SUPPORTING_DTO_MODELS
)

__all__ = (
    "AcceptedOperationView",
    "BoundMutationRequest",
    "ConsentDecision",
    "ConsentGrantFields",
    "ConsentGrantRequest",
    "ConsentHealth",
    "ConsentListState",
    "ConsentListView",
    "ConsentPurpose",
    "ConsentReceiptView",
    "ConsentRevokeFields",
    "ConsentRevokeRequest",
    "ConsentState",
    "ConsentView",
    "CreatableProfileClass",
    "DisplayLabel",
    "DisplayText",
    "ExactLabelMutationRequest",
    "OneTimeDownloadView",
    "OpaquePageCursor",
    "OwnerApiModel",
    "OverviewView",
    "PROFILE_CONSENT_DOMAIN_MUTATION_REQUEST_MODELS",
    "PROFILE_CONSENT_OWNER_DTO_MODELS",
    "PROFILE_CONSENT_ROUTE_DTO_MODELS",
    "PROFILE_CONSENT_SHARED_BASE_MODELS",
    "PROFILE_CONSENT_SUPPORTING_DTO_MODELS",
    "ProfileClass",
    "ProfileCreateFields",
    "ProfileCreateRequest",
    "ProfileDeleteRequest",
    "ProfileExportFields",
    "ProfileExportFormat",
    "ProfileExportRequest",
    "ProfileExportScope",
    "ProfileFilter",
    "ProfileListView",
    "ProfilePatchFields",
    "ProfilePatchRequest",
    "ProfileSummaryView",
    "ProfileView",
    "StatusEventKind",
    "StatusEventView",
)
