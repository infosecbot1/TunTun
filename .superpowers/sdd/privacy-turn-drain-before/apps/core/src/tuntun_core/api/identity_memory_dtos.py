from __future__ import annotations

from typing import Annotated, Final, Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, Field, field_validator, model_validator
from tuntun_core.api.dtos import BoundMutationRequest, OneTimeDownloadView, OwnerApiModel

_NO_CONTROL_CHARS_PATTERN: Final = r"^[^\x00-\x1F\x7F]*$"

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
type MemoryAudienceValue = Literal[
    "subject_private",
    "guardian_child",
    "household_adults",
    "household_all",
]
type MemorySensitivityBand = Literal["low", "personal", "high"]
type MemorySensitivityValue = Literal["public", "household", "personal", "sensitive", "restricted"]
type MemoryConsentHealthState = Literal[
    "current",
    "review_due",
    "stale",
    "blocked",
    "unavailable",
]
type MemoryStorageBand = Literal["none", "low", "moderate", "high", "unavailable"]
type MemoryCountBand = Literal["none", "single", "few", "many", "unavailable"]
type SafeMemoryText128 = Annotated[
    str,
    Field(min_length=1, max_length=128, pattern=_NO_CONTROL_CHARS_PATTERN),
]
type SafeMemoryText256 = Annotated[
    str,
    Field(min_length=1, max_length=256, pattern=_NO_CONTROL_CHARS_PATTERN),
]
type SafeMemoryText512 = Annotated[
    str,
    Field(min_length=1, max_length=512, pattern=_NO_CONTROL_CHARS_PATTERN),
]
type SafeMemoryText1000 = Annotated[
    str,
    Field(min_length=1, max_length=1_000, pattern=_NO_CONTROL_CHARS_PATTERN),
]
type SafeMemoryText2000 = Annotated[
    str,
    Field(min_length=1, max_length=2_000, pattern=_NO_CONTROL_CHARS_PATTERN),
]
type OwnerApiCursor = Annotated[
    str,
    Field(min_length=1, max_length=512, pattern=r"^[A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=%-]+$"),
]
type OpaqueMemoryHandle = Annotated[
    str,
    Field(min_length=16, max_length=128, pattern=r"^memh_v1_[A-Za-z0-9_]+$"),
]
type OpaqueProfileHandle = Annotated[
    str,
    Field(min_length=16, max_length=128, pattern=r"^profh_v1_[A-Za-z0-9_]+$"),
]
type OpaqueParticipantHandle = Annotated[
    str,
    Field(min_length=16, max_length=128, pattern=r"^parth_v1_[A-Za-z0-9_]+$"),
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
        active_states = {"requested", "capturing", "calibrating"}
        terminal_states = {"approved", "cancelled", "expired"}
        if self.state in active_states and self.closed_at is not None:
            raise ValueError("active enrollment states must not carry a close time")
        if self.state in terminal_states and self.closed_at is None:
            raise ValueError("terminal enrollment states require a close time")
        child_schedule_values = (
            self.next_reenrollment_reminder_at,
            self.biometric_hard_expires_at,
        )
        if (
            self.state == "approved"
            and sum(value is not None for value in child_schedule_values) == 1
        ):
            raise ValueError("approved child enrollment requires a complete reenrollment schedule")
        if self.state != "approved" and any(value is not None for value in child_schedule_values):
            raise ValueError("only approved enrollment may carry a reenrollment schedule")
        if (
            self.state in {"approved", "cancelled"}
            and self.closed_at is not None
            and self.closed_at > self.expires_at
        ):
            raise ValueError("approved or cancelled enrollment must close by expiry")
        if (
            self.state == "expired"
            and self.closed_at is not None
            and self.closed_at < self.expires_at
        ):
            raise ValueError("expired enrollment close time must not precede expiry")
        if self.next_reenrollment_reminder_at is not None:
            if self.state != "approved":
                raise ValueError("reenrollment reminder requires approved enrollment")
            if self.next_reenrollment_reminder_at < self.created_at:
                raise ValueError("reenrollment reminder must not precede creation")
            if self.closed_at is not None and self.next_reenrollment_reminder_at <= self.closed_at:
                raise ValueError("reenrollment reminder must be after approval close")
            if (
                self.biometric_hard_expires_at is not None
                and self.next_reenrollment_reminder_at >= self.biometric_hard_expires_at
            ):
                raise ValueError("reenrollment reminder must precede biometric hard expiry")
        if (
            self.biometric_hard_expires_at is not None
            and self.biometric_hard_expires_at <= self.created_at
        ):
            raise ValueError("biometric hard expiry must be after creation")
        if (
            self.state == "approved"
            and self.closed_at is not None
            and self.biometric_hard_expires_at is not None
            and self.biometric_hard_expires_at <= self.closed_at
        ):
            raise ValueError("biometric hard expiry must be after approval close")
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
        Field(min_length=0, max_length=5),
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
    memory_handle: OpaqueMemoryHandle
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


class WorkingMemoryContentView(IdentityMemoryOwnerApiModel):
    kind: Literal["working"]
    state_summary: SafeMemoryText2000
    unresolved_intents: Annotated[
        tuple[
            Annotated[
                str,
                Field(min_length=1, max_length=256, pattern=_NO_CONTROL_CHARS_PATTERN),
            ],
            ...,
        ],
        Field(min_length=0, max_length=8),
    ]

    @field_validator("unresolved_intents")
    @classmethod
    def unique_unresolved_intents(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if len(set(value)) != len(value):
            raise ValueError("duplicate unresolved intent")
        return value


class EpisodicMemoryContentView(IdentityMemoryOwnerApiModel):
    kind: Literal["episodic"]
    event_summary: SafeMemoryText2000
    occurred_at: AwareDatetime
    participant_handles: Annotated[
        tuple[OpaqueParticipantHandle, ...],
        Field(min_length=0, max_length=16),
    ]

    @field_validator("participant_handles")
    @classmethod
    def unique_participants(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if len(set(value)) != len(value):
            raise ValueError("duplicate participant")
        return value


class SemanticMemoryContentView(IdentityMemoryOwnerApiModel):
    kind: Literal["semantic"]
    subject: SafeMemoryText256
    predicate: SafeMemoryText128
    object: SafeMemoryText2000


class PreferenceMemoryContentView(IdentityMemoryOwnerApiModel):
    kind: Literal["preference"]
    category: SafeMemoryText128
    key: SafeMemoryText128
    value: SafeMemoryText2000
    strength_micros: Annotated[int, Field(ge=0, le=1_000_000)]


class ProceduralMemoryContentView(IdentityMemoryOwnerApiModel):
    kind: Literal["procedural"]
    name: SafeMemoryText256
    steps: Annotated[
        tuple[
            Annotated[
                str,
                Field(min_length=1, max_length=512, pattern=_NO_CONTROL_CHARS_PATTERN),
            ],
            ...,
        ],
        Field(min_length=1, max_length=32),
    ]
    tool_label: SafeMemoryText128 | None = None


class RelationalMemoryContentView(IdentityMemoryOwnerApiModel):
    kind: Literal["relational"]
    subject_profile_handle: OpaqueProfileHandle
    relation: SafeMemoryText128
    object_profile_handle: OpaqueProfileHandle
    note: SafeMemoryText1000 | None = None


class PolicyMemoryContentView(IdentityMemoryOwnerApiModel):
    kind: Literal["policy"]
    key: SafeMemoryText128
    value: SafeMemoryText2000 | bool | int


type MemoryContentView = Annotated[
    WorkingMemoryContentView
    | EpisodicMemoryContentView
    | SemanticMemoryContentView
    | PreferenceMemoryContentView
    | ProceduralMemoryContentView
    | RelationalMemoryContentView
    | PolicyMemoryContentView,
    Field(discriminator="kind"),
]


def _validate_memory_lifecycle(
    *,
    state: str,
    created_at: AwareDatetime,
    review_at: AwareDatetime | None,
    expires_at: AwareDatetime | None,
    storage_impact: MemoryStorageImpactView,
    count_impact: MemoryCountImpactView,
    consent_health: MemoryConsentHealthView,
) -> None:
    if review_at is not None and review_at < created_at:
        raise ValueError("memory review time must not precede creation")
    if expires_at is not None and expires_at < created_at:
        raise ValueError("memory expiry must not precede creation")
    if review_at is not None and expires_at is not None and expires_at < review_at:
        raise ValueError("memory expiry must not precede review")
    if state == "expired" and expires_at is None:
        raise ValueError("expired memory requires expiry time")
    if state != "pending_delete" and storage_impact.pending_erasure:
        raise ValueError("pending erasure requires pending-delete state")
    if (
        state == "pending_delete"
        and not storage_impact.pending_erasure
        and count_impact.pending_lifecycle_actions == 0
    ):
        raise ValueError("pending-delete memory requires a pending erasure or lifecycle action")
    next_review_at = consent_health.next_review_at
    if consent_health.state in {"review_due", "stale"} and next_review_at is None:
        raise ValueError("review-due or stale consent requires next review time")
    if consent_health.state in {"blocked", "unavailable"} and next_review_at is not None:
        raise ValueError("blocked or unavailable consent cannot carry next review time")
    if next_review_at is not None and next_review_at < created_at:
        raise ValueError("consent review time must not precede memory creation")


class OpaqueAdminMemoryView(IdentityMemoryOwnerApiModel):
    projection_kind: Literal["opaque_admin"]
    memory_handle: OpaqueMemoryHandle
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
        _validate_memory_lifecycle(
            state=self.state,
            created_at=self.created_at,
            review_at=self.review_at,
            expires_at=self.expires_at,
            storage_impact=self.storage_impact,
            count_impact=self.count_impact,
            consent_health=self.consent_health,
        )
        return self


class MemoryBodyView(IdentityMemoryOwnerApiModel):
    projection_kind: Literal["authorized_body"]
    memory_handle: OpaqueMemoryHandle
    kind: MemoryKindValue
    state: MemoryLifecycleState
    audience: MemoryAudienceValue
    sensitivity: MemorySensitivityValue
    created_at: AwareDatetime
    review_at: AwareDatetime | None
    expires_at: AwareDatetime | None
    storage_impact: MemoryStorageImpactView
    count_impact: MemoryCountImpactView
    consent_health: MemoryConsentHealthView
    content: MemoryContentView

    @model_validator(mode="after")
    def body_projection_is_consistent(self) -> Self:
        _validate_memory_lifecycle(
            state=self.state,
            created_at=self.created_at,
            review_at=self.review_at,
            expires_at=self.expires_at,
            storage_impact=self.storage_impact,
            count_impact=self.count_impact,
            consent_health=self.consent_health,
        )
        if self.content.kind != self.kind:
            raise ValueError("memory body content kind must match projection kind")
        return self


type MemoryView = Annotated[
    OpaqueAdminMemoryView | MemoryBodyView,
    Field(discriminator="projection_kind"),
]


class MemoryListView(IdentityMemoryOwnerApiModel):
    items: Annotated[tuple[OpaqueAdminMemoryView, ...], Field(min_length=0, max_length=100)]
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

IDENTITY_MEMORY_ROUTE_RESPONSE_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
    EnrollmentView,
    OpaqueAdminMemoryView,
    MemoryBodyView,
    MemoryListView,
    OneTimeDownloadView,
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
    WorkingMemoryContentView,
    EpisodicMemoryContentView,
    SemanticMemoryContentView,
    PreferenceMemoryContentView,
    ProceduralMemoryContentView,
    RelationalMemoryContentView,
    PolicyMemoryContentView,
    OpaqueAdminMemoryView,
    MemoryBodyView,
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
    "MemoryAudienceValue",
    "MemoryConsentHealthState",
    "MemoryConsentHealthView",
    "MemoryContentView",
    "MemoryCountBand",
    "MemoryCountImpactView",
    "MemoryDeleteRequest",
    "MemoryEditRequest",
    "MemoryExpireRequest",
    "MemoryExportRequest",
    "MemoryFilter",
    "MemoryBodyView",
    "MemoryKindValue",
    "MemoryLifecycleState",
    "MemoryListView",
    "MemorySensitivityValue",
    "MemorySensitivityBand",
    "MemoryStorageBand",
    "MemoryStorageImpactView",
    "MemoryView",
    "OneTimeDownloadView",
    "OpaqueAdminMemoryView",
    "OpaqueMemoryHandle",
    "OpaqueParticipantHandle",
    "OpaqueProfileHandle",
    "OwnerApiCursor",
    "PolicyMemoryContentView",
    "PreferenceMemoryContentView",
    "ProceduralMemoryContentView",
    "RelationalMemoryContentView",
    "SafeMemoryText128",
    "SafeMemoryText256",
    "SafeMemoryText512",
    "SafeMemoryText1000",
    "SafeMemoryText2000",
    "SemanticMemoryContentView",
    "WorkingMemoryContentView",
)
