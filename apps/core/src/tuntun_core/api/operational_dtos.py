from __future__ import annotations

from datetime import datetime, timezone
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
from tuntun_core.services.privacy.component_reconciliation import ACK_NAMES

type AccessMode = Literal["loopback", "lan_https"]
type DisplayText = Annotated[str, Field(min_length=1, max_length=256)]
type OfflineCapabilityState = Literal["ready", "privacy_blocked", "unavailable"]
type PrivacyAcknowledgementComponent = Literal[
    "reachy",
    "stt",
    "llm",
    "tts",
    "outputs",
    "graph",
    "ephemeral",
    "identity_buffers",
    "admin_cache",
]
type PrivacyShieldState = Literal[
    "inactive",
    "active",
    "degraded_local_blocked",
    "failed_local_authority",
]
type PrivacyEffectId = Literal[
    "p1.conversation_capture",
    "p2.tuntun_home_dispatch",
    "p3.camera_outcomes",
    "p4.room_media_display",
    "p5.private_ai_desktop_robot",
    "p6.remote_plugin",
    "shared_display_projection",
]
type PrivacyEffectState = Literal[
    "authority_revoked",
    "stop_requested",
    "acknowledged",
    "physically_verified",
    "unverified",
]
type ReachyGestureId = Literal["nod"]
type ReachyState = Literal["not_configured", "ready", "privacy_blocked", "unavailable", "degraded"]

_PROMPT_CATALOG_VERSION: Final[PromptVersion] = "guest-1"
PRIVACY_EFFECT_IDS: Final[tuple[PrivacyEffectId, ...]] = (
    "p1.conversation_capture",
    "p2.tuntun_home_dispatch",
    "p3.camera_outcomes",
    "p4.room_media_display",
    "p5.private_ai_desktop_robot",
    "p6.remote_plugin",
    "shared_display_projection",
)

if PROMPT_CATALOG_VERSION != _PROMPT_CATALOG_VERSION:
    raise RuntimeError("offline_prompt_catalog_version_mismatch")
if ACK_NAMES != (
    "reachy",
    "stt",
    "llm",
    "tts",
    "outputs",
    "graph",
    "ephemeral",
    "identity_buffers",
    "admin_cache",
):
    raise RuntimeError("privacy_acknowledgement_registry_mismatch")


def _validate_display_text(value: str) -> str:
    if value != value.strip() or any(
        category(character).startswith("C") or (character.isspace() and character != " ")
        for character in value
    ):
        raise ValueError("owner operational display text must be bounded canonical text")
    return value


def _fixed_offset_datetime(value: datetime) -> datetime:
    offset = value.utcoffset()
    if offset is None:
        raise ValueError("privacy effect timestamps must be aware")
    return value.replace(tzinfo=timezone(offset))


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

    @model_validator(mode="after")
    def truthful_state_flags(self) -> Self:
        expected = {
            "not_configured": (False, False),
            "ready": (True, False),
            "privacy_blocked": (False, True),
            "unavailable": (False, False),
            "degraded": (False, False),
        }[self.state]
        if (self.ready, self.privacy_blocked) != expected:
            raise ValueError("Reachy state flags must be truthful")
        gestures = tuple(option.gesture for option in self.gesture_tests)
        if len(gestures) != len(set(gestures)):
            raise ValueError("Reachy gesture options must be unique")
        return self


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

    @model_validator(mode="after")
    def unique_current_prompt_options(self) -> Self:
        expected_offline_asr_available = {
            "ready": True,
            "privacy_blocked": True,
            "unavailable": False,
        }[self.state]
        if self.offline_asr_available is not expected_offline_asr_available:
            raise ValueError("offline capability state flags must be truthful")
        keys = tuple((option.prompt_id, option.language) for option in self.prompt_tests)
        if len(keys) != len(set(keys)):
            raise ValueError("offline prompt options must be unique")
        if any(
            option.catalog_version != self.prompt_catalog_version for option in self.prompt_tests
        ):
            raise ValueError("offline prompt option catalog version mismatch")
        return self


class OfflinePromptTestRequest(BoundMutationRequest):
    pass


class PrivacyEffectStatusView(OperationalRouteModel):
    effect_id: PrivacyEffectId
    privacy_generation: Annotated[int, Field(ge=0, le=9_007_199_254_740_991)]
    state: PrivacyEffectState
    authority_revoked_at: AwareDatetime
    stop_requested_at: AwareDatetime | None = None
    acknowledged_at: AwareDatetime | None = None
    physically_verified_at: AwareDatetime | None = None
    deadline_at: AwareDatetime | None = None
    controller: DisplayText
    reason_code: DisplayText
    safe_message_id: DisplayText

    @field_validator("controller", "reason_code", "safe_message_id")
    @classmethod
    def effect_text_is_safe(cls, value: str) -> str:
        return _validate_display_text(value)

    @model_validator(mode="after")
    def truthful_effect_progress(self) -> Self:
        ordered = tuple(
            _fixed_offset_datetime(value)
            for value in (
                self.authority_revoked_at,
                self.stop_requested_at,
                self.acknowledged_at,
                self.physically_verified_at,
            )
            if value is not None
        )
        if ordered != tuple(sorted(ordered)):
            raise ValueError("privacy effect timestamps must be chronological")
        required = {
            "authority_revoked": (False, False, False),
            "stop_requested": (True, False, False),
            "acknowledged": (True, True, False),
            "physically_verified": (True, True, True),
        }.get(self.state)
        present = (
            self.stop_requested_at is not None,
            self.acknowledged_at is not None,
            self.physically_verified_at is not None,
        )
        if required is not None and present != required:
            raise ValueError("privacy effect state and evidence must agree")
        if self.deadline_at is not None and _fixed_offset_datetime(
            self.deadline_at
        ) < _fixed_offset_datetime(self.authority_revoked_at):
            raise ValueError("privacy effect deadline cannot precede revocation")
        return self


class PrivacyView(OperationalRouteModel):
    state: PrivacyShieldState
    local_authority_closed: bool
    edge_acknowledged: bool
    missing_acknowledgements: Annotated[
        tuple[PrivacyAcknowledgementComponent, ...],
        Field(max_length=9),
    ] = ()
    privacy_effects: Annotated[
        tuple[PrivacyEffectStatusView, ...],
        Field(max_length=7),
    ] = ()
    updated_at: AwareDatetime

    @model_validator(mode="after")
    def truthful_state_and_acknowledgements(self) -> Self:
        selected = set(self.missing_acknowledgements)
        canonical_missing = tuple(name for name in ACK_NAMES if name in selected)
        if canonical_missing != self.missing_acknowledgements:
            raise ValueError("privacy acknowledgement list must be unique and canonical")
        if self.state == "inactive":
            if (
                self.local_authority_closed
                or self.edge_acknowledged
                or canonical_missing
                or self.privacy_effects
            ):
                raise ValueError("inactive privacy state cannot claim blocking acknowledgements")
            return self
        if self.state == "failed_local_authority":
            if (
                self.local_authority_closed
                or self.edge_acknowledged
                or canonical_missing
                or self.privacy_effects
            ):
                raise ValueError("failed privacy authority cannot claim blocking acknowledgements")
            return self
        if not self.local_authority_closed:
            raise ValueError("active privacy state requires closed local authority")
        effect_ids = tuple(effect.effect_id for effect in self.privacy_effects)
        if effect_ids != PRIVACY_EFFECT_IDS:
            raise ValueError("active privacy state requires the complete canonical effect registry")
        if self.state == "active":
            if not self.edge_acknowledged or canonical_missing:
                raise ValueError("active privacy state requires every acknowledgement")
            return self
        if not canonical_missing:
            raise ValueError("degraded privacy state requires a missing acknowledgement")
        if self.edge_acknowledged is ("reachy" in selected):
            raise ValueError("Reachy acknowledgement flag contradicts missing acknowledgements")
        return self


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
    ReachyGestureOptionView(gesture="nod", display_text="Nod once."),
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
    PrivacyEffectStatusView,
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
    "PRIVACY_EFFECT_IDS",
    "PrivacyAcknowledgementComponent",
    "PrivacyActivateRequest",
    "PrivacyDeactivateRequest",
    "PrivacyEffectId",
    "PrivacyEffectState",
    "PrivacyEffectStatusView",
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
