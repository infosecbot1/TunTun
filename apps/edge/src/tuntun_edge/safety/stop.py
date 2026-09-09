from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Final, NoReturn, Protocol

from tuntun_edge.audio.wakeword import WAKE_FRAME_BYTES
from tuntun_edge.safety.control_flow import partition_control_flow

_STOP_THRESHOLD_MICROS: Final = 900_000
_SCORE_MAX: Final = 1_000_000


class Playback(Protocol):
    @property
    def is_playing(self) -> bool: ...

    async def stop(self) -> None: ...


class StopSupervisionError(RuntimeError):
    def __init__(self) -> None:
        super().__init__("stop_supervision_rejected")


class StopSupervisor:
    """Gate acoustic stop inference on measured echo-cancellation capability."""

    __slots__ = (
        "_aec_available",
        "_infer_stop",
        "_physical_stop_available",
        "_playback",
    )

    def __init__(
        self,
        *,
        aec_available: bool,
        physical_stop_available: bool,
        playback: Playback,
        infer_stop: Callable[[bytes], Awaitable[int]],
    ) -> None:
        if type(aec_available) is not bool or type(physical_stop_available) is not bool:
            raise TypeError("stop_capability_invalid")
        if not aec_available and not physical_stop_available:
            raise RuntimeError("physical_stop_required_without_aec")
        if not callable(infer_stop) or not callable(getattr(playback, "stop", None)):
            raise TypeError("stop_dependency_invalid")
        self._aec_available = aec_available
        self._physical_stop_available = physical_stop_available
        self._playback = playback
        self._infer_stop = infer_stop

    @property
    def physical_stop_available(self) -> bool:
        return self._physical_stop_available

    async def process_frame(self, frame: bytes, *, vad_active: bool) -> bool:
        if type(frame) is not bytes or len(frame) != WAKE_FRAME_BYTES:
            raise ValueError("stop_frame_invalid")
        if type(vad_active) is not bool:
            raise TypeError("stop_vad_state_invalid")
        if not vad_active:
            return False
        try:
            playing = self._playback.is_playing
        except BaseException as error:
            _raise_stop_failure(error)
        if type(playing) is not bool:
            raise TypeError("playback_state_invalid")
        if playing and not self._aec_available:
            return False
        try:
            score = await self._infer_stop(frame)
        except BaseException as error:
            _raise_stop_failure(error)
        if type(score) is not int:
            raise TypeError("stop_score_invalid")
        if not 0 <= score <= _SCORE_MAX:
            raise ValueError("stop_score_invalid")
        if score < _STOP_THRESHOLD_MICROS:
            return False
        try:
            await self._playback.stop()
        except BaseException as error:
            _raise_stop_failure(error)
        return True


def _raise_stop_failure(error: BaseException) -> NoReturn:
    control_flow, has_failure = partition_control_flow(error)
    if not control_flow:
        raise StopSupervisionError() from None
    primary = control_flow[0]
    for _additional in control_flow[1:]:
        primary.add_note("additional stop supervision control-flow failure")
    if has_failure:
        primary.add_note("additional stop supervision failure")
    raise primary from None


__all__ = ["Playback", "StopSupervisionError", "StopSupervisor"]
