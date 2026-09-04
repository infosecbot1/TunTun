from __future__ import annotations

import math


class CoreWatchdog:
    def __init__(self, *, timeout_seconds: float = 2.0) -> None:
        if type(timeout_seconds) not in {int, float}:
            raise TypeError("watchdog timeout must be numeric")
        value = float(timeout_seconds)
        if not math.isfinite(value) or value <= 0:
            raise ValueError("watchdog timeout invalid")
        self._timeout_seconds = value
        self._last_heartbeat: float | None = None

    def heartbeat(self, now_mono: float) -> None:
        self._last_heartbeat = _strict_monotonic(now_mono)

    def expired(self, now_mono: float) -> bool:
        now = _strict_monotonic(now_mono)
        if self._last_heartbeat is None:
            return True
        if now < self._last_heartbeat:
            return True
        return now - self._last_heartbeat > self._timeout_seconds


def _strict_monotonic(value: float) -> float:
    if type(value) not in {int, float}:
        raise TypeError("monotonic timestamp must be numeric")
    numeric = float(value)
    if not math.isfinite(numeric):
        raise ValueError("monotonic timestamp invalid")
    return numeric


__all__ = ["CoreWatchdog"]
