from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Protocol

_STOP_THRESHOLD_MICROS = 900_000


class PlaybackPort(Protocol):
    is_playing: bool

    async def stop(self) -> None: ...


class StopSupervisor:
    def __init__(
        self,
        *,
        aec_available: bool,
        physical_stop_available: bool,
        playback: PlaybackPort,
        infer_stop: Callable[[bytes], Awaitable[int]],
        stop_all: Callable[[], Awaitable[None]],
        threshold_micros: int = _STOP_THRESHOLD_MICROS,
    ) -> None:
        if type(aec_available) is not bool or type(physical_stop_available) is not bool:
            raise TypeError("stop supervisor gates must be booleans")
        if not aec_available and not physical_stop_available:
            raise RuntimeError("physical_stop_required_without_aec")
        if type(threshold_micros) is not int or not 0 <= threshold_micros <= 1_000_000:
            raise ValueError("stop threshold is invalid")
        self._aec_available = aec_available
        self._playback = playback
        self._infer_stop = infer_stop
        self._stop_all = stop_all
        self._threshold_micros = threshold_micros

    async def process_frame(self, frame: bytes, *, vad_active: bool) -> bool:
        if type(frame) is not bytes or not frame:
            raise ValueError("stop frame must be non-empty bytes")
        if type(vad_active) is not bool:
            raise TypeError("vad_active must be a boolean")
        if not vad_active:
            return False
        if self._playback.is_playing and not self._aec_available:
            return False
        score = await self._infer_stop(frame)
        if type(score) is not int or not 0 <= score <= 1_000_000:
            raise ValueError("stop model score is invalid")
        if score < self._threshold_micros:
            return False
        await self._stop_all()
        return True


__all__ = ["StopSupervisor"]
