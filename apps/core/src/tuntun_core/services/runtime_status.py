from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol, cast

from tuntun_core.services.health import (
    Clock,
    HealthService,
    HealthStatus,
    _is_safe_label,
    _require_aware_time,
)

RuntimeActivity = Literal["active", "idle", "listening", "unknown"]
PrivacyRuntimeState = Literal["authority_open", "authority_closed", "authority_unknown"]
_MISSING_SIGNAL = object()


class RuntimeSignalPort(Protocol):
    edge_listening: bool
    identity_camera_active: bool
    provider_egress_active: bool


@dataclass(frozen=True, slots=True)
class RuntimeStatusView:
    schema_version: Literal["tuntun.runtime-status-view.v1"]
    generated_at: datetime
    status: HealthStatus
    microphone: RuntimeActivity
    camera_processing: RuntimeActivity
    cloud_transmission: RuntimeActivity
    privacy: PrivacyRuntimeState
    component_reason_codes: tuple[str, ...]


class RuntimeStatusService:
    def __init__(
        self,
        *,
        health: HealthService,
        runtime_signal: RuntimeSignalPort,
        clock: Clock,
    ) -> None:
        self._health = health
        self._runtime_signal = runtime_signal
        self._clock = clock

    async def view(self) -> RuntimeStatusView:
        health = await self._health.view()
        now = _require_aware_time(self._clock.now(), "runtime status clock")
        return RuntimeStatusView(
            schema_version="tuntun.runtime-status-view.v1",
            generated_at=now,
            status=health.status,
            microphone=_safe_bool_state("edge_listening", self._runtime_signal, truthy="listening"),
            camera_processing=_safe_bool_state(
                "identity_camera_active",
                self._runtime_signal,
                truthy="active",
            ),
            cloud_transmission=_safe_bool_state(
                "provider_egress_active",
                self._runtime_signal,
                truthy="active",
            ),
            privacy=_safe_privacy_state(self._runtime_signal),
            component_reason_codes=tuple(
                code for code in health.reason_codes if _is_safe_runtime_reason(code)
            ),
        )


def _safe_bool_state(
    name: str,
    signal: object,
    *,
    truthy: Literal["active", "listening"],
) -> RuntimeActivity:
    value = _safe_signal_value(signal, name)
    if type(value) is not bool:
        return "unknown"
    if value:
        return truthy
    return "idle"


def _safe_privacy_state(signal: object) -> PrivacyRuntimeState:
    value = _safe_signal_value(signal, "privacy_state")
    if type(value) is str and value in {"authority_open", "authority_closed", "authority_unknown"}:
        return cast(PrivacyRuntimeState, value)
    return "authority_unknown"


def _safe_signal_value(signal: object, name: str) -> object:
    try:
        return getattr(signal, name)
    except Exception:
        return _MISSING_SIGNAL


def _is_safe_runtime_reason(value: str) -> bool:
    parts = value.split(":", 1)
    return len(parts) == 2 and _is_safe_label(parts[0]) and _is_safe_label(parts[1])
