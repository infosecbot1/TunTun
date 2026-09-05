from __future__ import annotations

from typing import Annotated, Final, Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, Field, field_validator, model_validator
from tuntun_core.api.dtos import BoundMutationRequest, OwnerApiModel

type IdentityEnrollmentModality = Literal["face", "voice"]
type IdentityEnrollmentState = Literal[
    "requested",
    "capturing",
    "calibrating",
    "approved",
    "cancelled",
    "expired",
]
type MemoryKindValue = Literal[
    "working",
    "episodic",
    "semantic",
    "preference",
    "procedural",
    "relational",
    "policy",
]
type MemoryLifecycleState = Literal["active", "expired", "suspended", "pending_delete"]
type MemorySensitivityBand = Literal["low", "personal", "high"]
type MemoryConsentHealthState = Literal["current", "review_due", "stale", "blocked"]
type MemoryStorageBand = Literal["none", "low", "moderate", "high"]
type MemoryCountBand = Literal["none", "single", "few", "many"]
type OwnerApiCursor = Annotated[
    str,
    Field(min_length=1, max_length=512, pattern=r"^[A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=%-]+$"),
]
type OpaqueMemoryId = Annotated[
    str,
    Field(min_length=16, max_length=128, pattern=r"^[A-Za-z0-9_-]+$"),
]


class IdentityMemoryOwnerApiModel(OwnerApiModel):
    """Base class for the C13 identity/memory owner-console DTO slice."""


class IdentityMemoryBoundMutationRequest(BoundMutationRequest, IdentityMemoryOwnerApiModel):
    """Identity/memory mutations all use the shared required-nullable grant boundary."""


class EnrollmentCreateRequest(IdentityMemoryBoundMutationRequest):
    profile_id: UUID
    modality: IdentityEnrollmentModality
    reenrollment_days: Annotated[int, Field(ge=30, le=365)] = 180


class EnrollmentCancelRequest(IdentityMemoryBoundMutationRequest):
    pass


class EnrollmentView(IdentityMemoryOwnerApiModel):
    enrollment_id: UUID
    profile_id: UUID
    modality: IdentityEnrollmentModality
    state: IdentityEnrollmentState
    reenrollment_days: Annotated[int, Field(ge=30, le=365)]
    created_at: AwareDatetime
    expires_at: AwareDatetime
    closed_at: AwareDatetime | None
    next_reenrollment_reminder_at: AwareDatetime | None
    biometric_hard_expires_at: AwareDatetime | None

    @model_validator(mode="after")
    def enrollment_times_are_ordered(self) -> Self:
        if self.expires_at <= self.created_at:
            raise ValueError("enrollment expiry must be after creation")
        if self.closed_at is not None and self.closed_at < self.created_at:
            raise ValueError("enrollment close time must not precede creation")
        return self


class MemoryFilter(IdentityMemoryOwnerApiModel):
    profile_id: UUID | None = None
    kinds: Annotated[tuple[MemoryKindValue, ...], Field(min_length=0, max_length=7)] = ()
    states: Annotated[tuple[MemoryLifecycleState, ...], Field(min_length=0, max_length=4)] = ()
    sensitivity_bands: Annotated[
        tuple[MemorySensitivityBand, ...],
        Field(min_length=0, max_length=3),
    ] = ()
    consent_health: Annotated[
        tuple[MemoryConsentHealthState, ...],
        Field(min_length=0, max_length=4),
    ] = ()
    created_after: AwareDatetime | None = None
    created_before: AwareDatetime | None = None
    review_before: AwareDatetime | None = None
    expires_before: AwareDatetime | None = None
    limit: Annotated[int, Field(ge=1, le=100)] = 50
    cursor: OwnerApiCursor | None = None

    @field_validator("kinds", "states", "sensitivity_bands", "consent_health")
    @classmethod
    def unique_filter_values(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if len(set(value)) != len(value):
            raise ValueError("duplicate filter value")
        return value

    @model_validator(mode="after")
    def time_window_is_ordered(self) -> Self:
        if (
            self.created_after is not None
            and self.created_before is not None
            and self.created_before < self.created_after
        ):
            raise ValueError("memory filter creation window is inverted")
        return self


class MemoryEditRequest(IdentityMemoryBoundMutationRequest):
    review_at: AwareDatetime | None = None
    expires_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def requires_a_safe_lifecycle_change(self) -> Self:
        if self.review_at is None and self.expires_at is None:
            raise ValueError("memory edit requires a safe lifecycle value")
        if (
            self.review_at is not None
            and self.expires_at is not None
            and self.expires_at < self.review_at
        ):
            raise ValueError("memory expiry must not precede review")
        return self


class MemoryExpireRequest(IdentityMemoryBoundMutationRequest):
    pass


class MemoryDeleteRequest(IdentityMemoryBoundMutationRequest):
    pass


class MemoryExportRequest(IdentityMemoryBoundMutationRequest):
    memory_id: UUID
    format: Literal["json"] = "json"


class MemoryStorageImpactView(IdentityMemoryOwnerApiModel):
    storage_band: MemoryStorageBand
    pending_erasure: bool


class MemoryCountImpactView(IdentityMemoryOwnerApiModel):
    related_count_band: MemoryCountBand
    pending_lifecycle_actions: Annotated[int, Field(ge=0, le=64)]


class MemoryConsentHealthView(IdentityMemoryOwnerApiModel):
    state: MemoryConsentHealthState
    next_review_at: AwareDatetime | None


class MemoryView(IdentityMemoryOwnerApiModel):
    projection_kind: Literal["opaque_admin"]
    opaque_id: OpaqueMemoryId
    kind: MemoryKindValue
    state: MemoryLifecycleState
    sensitivity_band: MemorySensitivityBand
    created_at: AwareDatetime
    review_at: AwareDatetime | None
    expires_at: AwareDatetime | None
    storage_impact: MemoryStorageImpactView
    count_impact: MemoryCountImpactView
    consent_health: MemoryConsentHealthView

    @model_validator(mode="after")
    def memory_lifecycle_times_are_ordered(self) -> Self:
        if self.review_at is not None and self.review_at < self.created_at:
            raise ValueError("memory review time must not precede creation")
        if self.expires_at is not None and self.expires_at < self.created_at:
            raise ValueError("memory expiry must not precede creation")
        return self


class MemoryListView(IdentityMemoryOwnerApiModel):
    items: Annotated[tuple[MemoryView, ...], Field(min_length=0, max_length=100)]
    next_cursor: OwnerApiCursor | None


IDENTITY_MEMORY_DOMAIN_MUTATION_REQUEST_MODELS: Final[
    tuple[type[IdentityMemoryBoundMutationRequest], ...]
] = (
    EnrollmentCreateRequest,
    EnrollmentCancelRequest,
    MemoryEditRequest,
    MemoryExpireRequest,
    MemoryDeleteRequest,
    MemoryExportRequest,
)

IDENTITY_MEMORY_ROUTE_REQUEST_MODELS: Final[tuple[type[IdentityMemoryOwnerApiModel], ...]] = (
    EnrollmentCreateRequest,
    EnrollmentCancelRequest,
    MemoryFilter,
    MemoryEditRequest,
    MemoryExpireRequest,
    MemoryDeleteRequest,
    MemoryExportRequest,
)

IDENTITY_MEMORY_ROUTE_RESPONSE_MODELS: Final[tuple[type[IdentityMemoryOwnerApiModel], ...]] = (
    EnrollmentView,
    MemoryView,
    MemoryListView,
)

IDENTITY_MEMORY_PUBLIC_DTO_MODELS: Final[tuple[type[IdentityMemoryOwnerApiModel], ...]] = (
    EnrollmentCreateRequest,
    EnrollmentCancelRequest,
    EnrollmentView,
    MemoryFilter,
    MemoryEditRequest,
    MemoryExpireRequest,
    MemoryDeleteRequest,
    MemoryExportRequest,
    MemoryStorageImpactView,
    MemoryCountImpactView,
    MemoryConsentHealthView,
    MemoryView,
    MemoryListView,
)

__all__ = (
    "BoundMutationRequest",
    "EnrollmentCancelRequest",
    "EnrollmentCreateRequest",
    "EnrollmentView",
    "IDENTITY_MEMORY_DOMAIN_MUTATION_REQUEST_MODELS",
    "IDENTITY_MEMORY_PUBLIC_DTO_MODELS",
    "IDENTITY_MEMORY_ROUTE_REQUEST_MODELS",
    "IDENTITY_MEMORY_ROUTE_RESPONSE_MODELS",
    "IdentityEnrollmentModality",
    "IdentityEnrollmentState",
    "IdentityMemoryBoundMutationRequest",
    "IdentityMemoryOwnerApiModel",
    "MemoryConsentHealthState",
    "MemoryConsentHealthView",
    "MemoryCountBand",
    "MemoryCountImpactView",
    "MemoryDeleteRequest",
    "MemoryEditRequest",
    "MemoryExpireRequest",
    "MemoryExportRequest",
    "MemoryFilter",
    "MemoryKindValue",
    "MemoryLifecycleState",
    "MemoryListView",
    "MemorySensitivityBand",
    "MemoryStorageBand",
    "MemoryStorageImpactView",
    "MemoryView",
    "OpaqueMemoryId",
    "OwnerApiCursor",
)
