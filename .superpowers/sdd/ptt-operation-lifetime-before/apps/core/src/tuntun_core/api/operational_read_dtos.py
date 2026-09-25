from __future__ import annotations

from datetime import datetime, timedelta
from typing import Annotated, Final, Literal, Self

from pydantic import AfterValidator, AwareDatetime, Field, model_validator
from tuntun_core.api.dtos import OwnerApiModel
from tuntun_core.api.operational_dtos import (
    OFFLINE_PROMPT_TEST_REGISTRY,
    REACHY_GESTURE_TEST_REGISTRY,
    OfflinePromptOptionView,
    ReachyGestureOptionView,
    ReachyState,
)


def _require_utc(value: datetime) -> datetime:
    if value.utcoffset() != timedelta(0):
        raise ValueError("timestamp must be UTC")
    return value


type UtcDatetime = Annotated[AwareDatetime, AfterValidator(_require_utc)]

type OfflineAsrInitializationState = Literal[
    "not_configured", "unverified", "checking", "ready", "unavailable", "stale", "stopped"
]


class OwnerReachyStatusView(OwnerApiModel):
    state: ReachyState
    transport_configured: bool
    transport_ready: bool | None
    authenticated_session_available: bool | None
    privacy_closed: bool | None
    gesture_tests: Annotated[
        tuple[ReachyGestureOptionView, ...],
        Field(min_length=1, max_length=8),
    ]
    observed_at: UtcDatetime

    @model_validator(mode="after")
    def truthful_observed_state(self) -> Self:
        if not self.transport_configured:
            expected = "not_configured"
            if self.transport_ready is not None or self.authenticated_session_available is not None:
                raise ValueError("unconfigured transport facts must be absent")
        elif self.transport_ready is False:
            expected = "degraded"
        elif (
            self.transport_ready is not True
            or self.authenticated_session_available is not True
            or self.privacy_closed is None
        ):
            expected = "unavailable"
        else:
            expected = "privacy_blocked" if self.privacy_closed else "ready"
        if self.state != expected:
            raise ValueError("Reachy observed state is inconsistent")
        if self.gesture_tests != REACHY_GESTURE_TEST_REGISTRY:
            raise ValueError("Reachy gesture registry must be exact")
        return self


class OwnerAccessStatusView(OwnerApiModel):
    access_mode: Literal["loopback"]
    lan_https: None
    observed_at: UtcDatetime


class OwnerOfflineStatusView(OwnerApiModel):
    state: Literal["ready", "privacy_blocked", "unavailable"]
    initialization_state: OfflineAsrInitializationState
    offline_asr_available: bool
    privacy_closed: bool | None
    asr_observed_at: UtcDatetime
    observed_at: UtcDatetime
    prompt_catalog_version: Literal["guest-1"]
    prompt_tests: Annotated[tuple[OfflinePromptOptionView, ...], Field(min_length=9, max_length=9)]

    @model_validator(mode="after")
    def truthful_observed_state(self) -> Self:
        available = self.initialization_state == "ready" and self.privacy_closed is not None
        expected = (
            ("privacy_blocked" if self.privacy_closed else "ready") if available else "unavailable"
        )
        if self.state != expected or self.offline_asr_available is not available:
            raise ValueError("offline observed state is inconsistent")
        if self.asr_observed_at > self.observed_at:
            raise ValueError("ASR observation cannot follow response observation")
        if self.prompt_tests != OFFLINE_PROMPT_TEST_REGISTRY:
            raise ValueError("offline prompt registry must be exact")
        return self


OWNER_OPERATIONAL_READ_DTO_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
    OwnerReachyStatusView,
    OwnerAccessStatusView,
    OwnerOfflineStatusView,
)


__all__ = (
    "OWNER_OPERATIONAL_READ_DTO_MODELS",
    "OwnerAccessStatusView",
    "OwnerOfflineStatusView",
    "OfflineAsrInitializationState",
    "OwnerReachyStatusView",
    "UtcDatetime",
)
