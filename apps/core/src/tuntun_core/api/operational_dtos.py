from __future__ import annotations

from typing import Annotated, Final, Literal, Self
from unicodedata import category

from pydantic import AwareDatetime, Field, field_validator, model_validator
from tuntun_core.api.dtos import (
    AcceptedOperationView,
    BoundMutationRequest,
    OwnerApiModel,
    PreemptivePrivacyMutationRequest,
    PrivacyActivateRequest,
    PrivacyDeactivateRequest,
)
from tuntun_core.offline.prompts import PROMPT_CATALOG_VERSION, PromptLanguage, PromptVersion
from tuntun_core.offline.prompts import PromptId as OfflinePromptId

type AccessMode = Literal["loopback", "lan_https"]
type DisplayText = Annotated[str, Field(min_length=1, max_length=256)]
type OfflineCapabilityState = Literal["ready", "privacy_blocked", "unavailable"]
type PrivacyAcknowledgementComponent = Literal["reachy", "transport", "budget", "audit"]
type PrivacyShieldState = Literal[
    "inactive",
    "active",
    "degraded_local_blocked",
    "failed_local_authority",
]
type ReachyGestureId = Literal["wave", "nod_yes", "shake_no", "look_left", "look_right"]
type ReachyState = Literal["not_configured", "ready", "privacy_blocked", "unavailable", "degraded"]

_PROMPT_CATALOG_VERSION: Final[PromptVersion] = "guest-1"

if PROMPT_CATALOG_VERSION != _PROMPT_CATALOG_VERSION:
    raise RuntimeError("offline_prompt_catalog_version_mismatch")


def _validate_display_text(value: str) -> str:
    if value != value.strip() or any(
        category(character).startswith("C") or (character.isspace() and character != " ")
        for character in value
    ):
        raise ValueError("owner operational display text must be bounded canonical text")
    return value


class OperationalRouteModel(OwnerApiModel):
    """Base class for Reachy/offline/privacy/access owner route DTOs."""


class ReachyGestureOptionView(OperationalRouteModel):
    gesture: ReachyGestureId
    display_text: DisplayText

    @field_validator("display_text")
    @classmethod
    def display_text_is_safe(cls, value: str) -> str:
        return _validate_display_text(value)


class ReachyView(OperationalRouteModel):
    state: ReachyState
    ready: bool
    privacy_blocked: bool
    gesture_tests: Annotated[tuple[ReachyGestureOptionView, ...], Field(min_length=1, max_length=8)]
    updated_at: AwareDatetime


class GestureTestRequest(BoundMutationRequest):
    pass


class OfflinePromptSelection(OperationalRouteModel):
    prompt_id: OfflinePromptId
    language: PromptLanguage


class OfflinePromptOptionView(OfflinePromptSelection):
    catalog_version: PromptVersion
    display_text: DisplayText

    @field_validator("display_text")
    @classmethod
    def display_text_is_safe(cls, value: str) -> str:
        return _validate_display_text(value)


class OfflineCapabilityView(OperationalRouteModel):
    state: OfflineCapabilityState
    offline_asr_available: bool
    prompt_catalog_version: PromptVersion
    prompt_tests: Annotated[tuple[OfflinePromptOptionView, ...], Field(min_length=1, max_length=12)]
    updated_at: AwareDatetime


class OfflinePromptTestRequest(BoundMutationRequest):
    desired_prompt: OfflinePromptSelection


class PrivacyView(OperationalRouteModel):
    state: PrivacyShieldState
    capture_blocked: bool
    cloud_blocked: bool
    local_authority_closed: bool
    missing_acknowledgements: Annotated[
        tuple[PrivacyAcknowledgementComponent, ...],
        Field(max_length=8),
    ] = ()
    updated_at: AwareDatetime


class LanHttpsAccessView(OperationalRouteModel):
    https_required: Literal[True]
    passkey_required: Literal[True]
    csrf_required: Literal[True]


class AccessConfigSelection(OperationalRouteModel):
    access_mode: AccessMode


class AccessConfigPatchRequest(BoundMutationRequest):
    desired_access: AccessConfigSelection


class AccessConfigView(OperationalRouteModel):
    access_mode: AccessMode = "loopback"
    lan_https: LanHttpsAccessView | None = None
    updated_at: AwareDatetime

    @model_validator(mode="after")
    def exact_transport_shape(self) -> Self:
        if self.access_mode == "loopback":
            if self.lan_https is not None:
                raise ValueError("loopback owner API access must not carry LAN configuration")
            return self
        if self.lan_https is None:
            raise ValueError("LAN owner API access must carry HTTPS/passkey-only shape")
        return self


REACHY_GESTURE_TEST_REGISTRY: Final[tuple[ReachyGestureOptionView, ...]] = (
    ReachyGestureOptionView(gesture="wave", display_text="Wave hello."),
    ReachyGestureOptionView(gesture="nod_yes", display_text="Nod yes."),
    ReachyGestureOptionView(gesture="shake_no", display_text="Shake no."),
    ReachyGestureOptionView(gesture="look_left", display_text="Look left."),
    ReachyGestureOptionView(gesture="look_right", display_text="Look right."),
)

OFFLINE_PROMPT_TEST_REGISTRY: Final[tuple[OfflinePromptOptionView, ...]] = (
    OfflinePromptOptionView(
        prompt_id="guest_cloud_stt",
        language="en",
        catalog_version=_PROMPT_CATALOG_VERSION,
        display_text="Cloud STT consent prompt.",
    ),
    OfflinePromptOptionView(
        prompt_id="guest_cloud_stt",
        language="hi",
        catalog_version=_PROMPT_CATALOG_VERSION,
        display_text="Cloud STT Hindi consent prompt.",
    ),
    OfflinePromptOptionView(
        prompt_id="guest_cloud_stt",
        language="hinglish",
        catalog_version=_PROMPT_CATALOG_VERSION,
        display_text="Cloud STT Hinglish consent prompt.",
    ),
    OfflinePromptOptionView(
        prompt_id="guest_cloud_reasoning",
        language="en",
        catalog_version=_PROMPT_CATALOG_VERSION,
        display_text="Cloud reasoning consent prompt.",
    ),
    OfflinePromptOptionView(
        prompt_id="guest_cloud_reasoning",
        language="hi",
        catalog_version=_PROMPT_CATALOG_VERSION,
        display_text="Cloud reasoning Hindi consent prompt.",
    ),
    OfflinePromptOptionView(
        prompt_id="guest_cloud_reasoning",
        language="hinglish",
        catalog_version=_PROMPT_CATALOG_VERSION,
        display_text="Cloud reasoning Hinglish consent prompt.",
    ),
    OfflinePromptOptionView(
        prompt_id="guest_cloud_tts",
        language="en",
        catalog_version=_PROMPT_CATALOG_VERSION,
        display_text="Cloud TTS consent prompt.",
    ),
    OfflinePromptOptionView(
        prompt_id="guest_cloud_tts",
        language="hi",
        catalog_version=_PROMPT_CATALOG_VERSION,
        display_text="Cloud TTS Hindi consent prompt.",
    ),
    OfflinePromptOptionView(
        prompt_id="guest_cloud_tts",
        language="hinglish",
        catalog_version=_PROMPT_CATALOG_VERSION,
        display_text="Cloud TTS Hinglish consent prompt.",
    ),
)

OPERATIONAL_ROUTE_DTO_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
    ReachyView,
    GestureTestRequest,
    AcceptedOperationView,
    OfflineCapabilityView,
    OfflinePromptTestRequest,
    PrivacyView,
    PrivacyActivateRequest,
    PrivacyDeactivateRequest,
    AccessConfigView,
    AccessConfigPatchRequest,
)

OPERATIONAL_SUPPORTING_DTO_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
    ReachyGestureOptionView,
    OfflinePromptOptionView,
    OfflinePromptSelection,
    LanHttpsAccessView,
    AccessConfigSelection,
)

OPERATIONAL_SHARED_BASE_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
    OwnerApiModel,
    BoundMutationRequest,
    PreemptivePrivacyMutationRequest,
)

OPERATIONAL_BOUND_MUTATION_REQUEST_MODELS: Final[tuple[type[BoundMutationRequest], ...]] = (
    GestureTestRequest,
    OfflinePromptTestRequest,
    PrivacyDeactivateRequest,
    AccessConfigPatchRequest,
)

OPERATIONAL_DOMAIN_MUTATION_REQUEST_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
    GestureTestRequest,
    OfflinePromptTestRequest,
    PrivacyActivateRequest,
    PrivacyDeactivateRequest,
    AccessConfigPatchRequest,
)

OPERATIONAL_OWNER_DTO_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
    OPERATIONAL_ROUTE_DTO_MODELS + OPERATIONAL_SUPPORTING_DTO_MODELS
)

__all__ = (
    "AccessConfigPatchRequest",
    "AccessConfigSelection",
    "AccessConfigView",
    "AccessMode",
    "AcceptedOperationView",
    "BoundMutationRequest",
    "DisplayText",
    "GestureTestRequest",
    "LanHttpsAccessView",
    "OFFLINE_PROMPT_TEST_REGISTRY",
    "OPERATIONAL_BOUND_MUTATION_REQUEST_MODELS",
    "OPERATIONAL_DOMAIN_MUTATION_REQUEST_MODELS",
    "OPERATIONAL_OWNER_DTO_MODELS",
    "OPERATIONAL_ROUTE_DTO_MODELS",
    "OPERATIONAL_SHARED_BASE_MODELS",
    "OPERATIONAL_SUPPORTING_DTO_MODELS",
    "OfflineCapabilityState",
    "OfflineCapabilityView",
    "OfflinePromptId",
    "OfflinePromptOptionView",
    "OfflinePromptSelection",
    "OfflinePromptTestRequest",
    "OperationalRouteModel",
    "OwnerApiModel",
    "PreemptivePrivacyMutationRequest",
    "PrivacyAcknowledgementComponent",
    "PrivacyActivateRequest",
    "PrivacyDeactivateRequest",
    "PrivacyShieldState",
    "PrivacyView",
    "PromptLanguage",
    "PromptVersion",
    "REACHY_GESTURE_TEST_REGISTRY",
    "ReachyGestureId",
    "ReachyGestureOptionView",
    "ReachyState",
    "ReachyView",
)
