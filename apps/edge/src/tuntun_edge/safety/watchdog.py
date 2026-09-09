from __future__ import annotations

import math


class CoreWatchdog:
    """Fail-closed monotonic heartbeat watchdog for the Core connection."""

    __slots__ = ("_last_heartbeat", "_last_observed", "_timeout")

    def __init__(self, timeout_seconds: float = 2.0) -> None:
        if (
            type(timeout_seconds) not in {int, float}
            or isinstance(timeout_seconds, bool)
            or not math.isfinite(timeout_seconds)
            or not 0.0 < timeout_seconds <= 60.0
        ):
            raise ValueError("watchdog_timeout_invalid")
        self._timeout = float(timeout_seconds)
        self._last_heartbeat: float | None = None
        self._last_observed: float | None = None

    def heartbeat(self, now_mono: float) -> None:
        now = self._require_time(now_mono)
        self._last_heartbeat = now

    def expired(self, now_mono: float) -> bool:
        now = self._require_time(now_mono)
        heartbeat = self._last_heartbeat
        return heartbeat is None or now - heartbeat >= self._timeout

    def _require_time(self, candidate: object) -> float:
        if (
            type(candidate) is not float
            or not math.isfinite(candidate)
            or candidate < 0.0
            or (self._last_observed is not None and candidate < self._last_observed)
        ):
            raise ValueError("watchdog_time_invalid")
        value = candidate
        self._last_observed = value
        return value


__all__ = ["CoreWatchdog"]
