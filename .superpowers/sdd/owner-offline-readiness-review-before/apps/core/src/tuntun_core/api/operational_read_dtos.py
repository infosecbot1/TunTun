from __future__ import annotations

from datetime import datetime, timedelta
from typing import Annotated, Final, Literal, Self

from pydantic import AfterValidator, AwareDatetime, Field, model_validator
from tuntun_core.api.dtos import OwnerApiModel
from tuntun_core.api.operational_dtos import (
    REACHY_GESTURE_TEST_REGISTRY,
    ReachyGestureOptionView,
    ReachyState,
)


def _require_utc(value: datetime) -> datetime:
    if value.utcoffset() != timedelta(0):
        raise ValueError("timestamp must be UTC")
    return value


type UtcDatetime = Annotated[AwareDatetime, AfterValidator(_require_utc)]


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


OWNER_OPERATIONAL_READ_DTO_MODELS: Final[tuple[type[OwnerApiModel], ...]] = (
    OwnerReachyStatusView,
    OwnerAccessStatusView,
)


__all__ = (
    "OWNER_OPERATIONAL_READ_DTO_MODELS",
    "OwnerAccessStatusView",
    "OwnerReachyStatusView",
    "UtcDatetime",
)
