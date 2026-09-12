from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Final, Literal, Protocol, TypeAlias
from uuid import UUID, uuid4

from tuntun_edge.audio.buffer import AudioRing
from tuntun_edge.audio.vad import VAD_FRAME_BYTES, VadResult
from tuntun_edge.audio.wakeword import WAKE_FRAME_BYTES, WakeFrameDecision

WAKE_FRAME_DURATION_MS: Final = 80
DEFAULT_MAX_POST_WAKE_FRAMES: Final = 90_000 // WAKE_FRAME_DURATION_MS

_CONTROL_FLOW_ERRORS: tuple[type[BaseException], ...] = (
    asyncio.CancelledError,
    KeyboardInterrupt,
    SystemExit,
    GeneratorExit,
)


class WakeDecisionPort(Protocol):
    def process_with_score(self, frame: bytes) -> WakeFrameDecision: ...

    def reset(self) -> None: ...


class VadPort(Protocol):
    def process(self, frame: bytes) -> VadResult: ...

    def reset(self) -> None: ...


@dataclass(frozen=True, slots=True)
class TurnStarted:
    turn_id: UUID
    wake_score_micros: int


@dataclass(frozen=True, slots=True)
class PostWakeAudio:
    turn_id: UUID
    pcm: bytes = field(repr=False)


TurnFinishReason: TypeAlias = Literal["vad_end"]  # noqa: UP040 -- Edge supports Python 3.11.
TurnCancelReason: TypeAlias = Literal[  # noqa: UP040 -- Edge supports Python 3.11.
    "stop",
    "privacy",
    "cancel",
    "turn_byte_limit",
    "turn_time_limit",
]


@dataclass(frozen=True, slots=True)
class TurnFinished:
    turn_id: UUID
    reason: TurnFinishReason


@dataclass(frozen=True, slots=True)
class TurnCancelled:
    turn_id: UUID
    reason: TurnCancelReason


WakeSessionEvent: TypeAlias = (  # noqa: UP040 -- Edge supports Python 3.11.
    TurnStarted | PostWakeAudio | TurnFinished | TurnCancelled
)


class WakeSessionCoordinatorError(RuntimeError):
    def __init__(self) -> None:
        super().__init__("wake-session-detector-fault")


class WakeVadSessionCoordinator:
    """Pure local coordinator from wake detection to bounded post-wake audio."""

    __slots__ = (
        "_active_turn_id",
        "_max_post_wake_frames",
        "_poisoned",
        "_post_wake_frames",
        "_ring",
        "_stop_detector",
        "_turn_id_factory",
        "_vad",
        "_vad_remainder",
        "_wake_detector",
    )

    def __init__(
        self,
        *,
        ring: AudioRing,
        wake_detector: WakeDecisionPort,
        vad: VadPort,
        stop_detector: WakeDecisionPort | None = None,
        max_post_wake_frames: int = DEFAULT_MAX_POST_WAKE_FRAMES,
        turn_id_factory: Callable[[], UUID] = uuid4,
    ) -> None:
        if not callable(getattr(wake_detector, "process_with_score", None)):
            raise TypeError("wake-session-wake-port")
        if not callable(getattr(wake_detector, "reset", None)):
            raise TypeError("wake-session-wake-port")
        if not callable(getattr(vad, "process", None)):
            raise TypeError("wake-session-vad-port")
        if not callable(getattr(vad, "reset", None)):
            raise TypeError("wake-session-vad-port")
        if not callable(turn_id_factory):
            raise TypeError("wake-session-turn-id-factory")
        if stop_detector is not None and not callable(
            getattr(stop_detector, "process_with_score", None),
        ):
            raise TypeError("wake-session-stop-port")
        if stop_detector is not None and not callable(getattr(stop_detector, "reset", None)):
            raise TypeError("wake-session-stop-port")
        if (
            type(max_post_wake_frames) is not int
            or not 1 <= max_post_wake_frames <= DEFAULT_MAX_POST_WAKE_FRAMES
        ):
            raise ValueError("wake-session-frame-limit")
        self._ring = ring
        self._wake_detector = wake_detector
        self._vad = vad
        self._stop_detector = stop_detector
        self._max_post_wake_frames = max_post_wake_frames
        self._post_wake_frames = 0
        self._poisoned = False
        self._turn_id_factory = turn_id_factory
        self._active_turn_id: UUID | None = None
        self._vad_remainder = bytearray()

    def process_frame(self, frame: bytes) -> tuple[WakeSessionEvent, ...]:
        if self._poisoned:
            raise WakeSessionCoordinatorError()
        had_active_turn = self._active_turn_id is not None
        try:
            if type(frame) is not bytes or len(frame) != WAKE_FRAME_BYTES:
                raise ValueError("wake-session-frame-contract")
            return self._process_valid_frame(frame)
        except _CONTROL_FLOW_ERRORS:
            self._clear_active_turn()
            raise
        except BaseException as error:
            self._clear_active_turn()
            if (
                not had_active_turn
                and type(error) is ValueError
                and str(error) == "wake-session-frame-contract"
            ):
                raise
            raise WakeSessionCoordinatorError() from None

    def _process_valid_frame(self, frame: bytes) -> tuple[WakeSessionEvent, ...]:
        active_turn_id = self._active_turn_id
        if active_turn_id is not None:
            vad_ended, vad_active = self._observe_vad_frame(frame)
            if self._stop_detected(frame, vad_active=vad_active):
                return (self._cancel_turn("stop"),)
            if vad_ended:
                return (self._finish_turn("vad_end"),)
            if self._post_wake_frames >= self._max_post_wake_frames:
                return (self._cancel_turn("turn_time_limit"),)
            if not self._append_post_wake(frame):
                return (self._cancel_turn("turn_byte_limit"),)
            return (PostWakeAudio(turn_id=active_turn_id, pcm=frame),)

        self._ring.append_pre_wake(frame)
        decision = self._wake_detector.process_with_score(frame)
        if not decision.detected:
            return ()

        turn_id = self._turn_id_factory()
        if type(turn_id) is not UUID:
            raise TypeError("wake-session-turn-id")
        self._ring.begin_turn()
        self._active_turn_id = turn_id
        if not self._append_post_wake(frame):
            return (
                TurnStarted(turn_id=turn_id, wake_score_micros=decision.score_micros),
                self._cancel_turn("turn_byte_limit"),
            )
        vad_ended, _vad_active = self._observe_vad_frame(frame)
        if vad_ended:
            return (
                TurnStarted(turn_id=turn_id, wake_score_micros=decision.score_micros),
                self._finish_turn("vad_end"),
            )
        return (
            TurnStarted(turn_id=turn_id, wake_score_micros=decision.score_micros),
            PostWakeAudio(turn_id=turn_id, pcm=frame),
        )

    def privacy(self) -> tuple[TurnCancelled, ...]:
        if self._poisoned:
            raise WakeSessionCoordinatorError()
        if self._active_turn_id is None:
            self._reset_detectors_or_poison(fail_closed=True)
            return ()
        return (self._cancel_turn("privacy"),)

    def cancel(self) -> tuple[TurnCancelled, ...]:
        if self._poisoned:
            raise WakeSessionCoordinatorError()
        if self._active_turn_id is None:
            self._reset_detectors_or_poison(fail_closed=True)
            return ()
        return (self._cancel_turn("cancel"),)

    def _observe_vad_frame(self, frame: bytes) -> tuple[bool, bool]:
        self._vad_remainder.extend(frame)
        vad_active = False
        while len(self._vad_remainder) >= VAD_FRAME_BYTES:
            window = bytes(self._vad_remainder[:VAD_FRAME_BYTES])
            self._wipe_vad_prefix(VAD_FRAME_BYTES)
            result = self._vad.process(window)
            vad_active = vad_active or result.is_voice or result.started
            if result.ended:
                return True, vad_active
        return False, vad_active

    def _stop_detected(self, frame: bytes, *, vad_active: bool) -> bool:
        if not vad_active or self._stop_detector is None:
            return False
        return self._stop_detector.process_with_score(frame).detected

    def _append_post_wake(self, frame: bytes) -> bool:
        try:
            self._ring.append_post_wake(frame)
        except ValueError as error:
            if str(error) != "audio-ring-turn-limit":
                raise
            return False
        self._post_wake_frames += 1
        return True

    def _finish_turn(self, reason: TurnFinishReason) -> TurnFinished:
        turn_id = self._active_turn_id
        if turn_id is None:
            raise RuntimeError("wake-session-no-active-turn")
        try:
            self._ring.clear()
            self._wipe_vad_remainder()
            self._reset_detectors_or_poison(fail_closed=True)
        finally:
            self._active_turn_id = None
            self._post_wake_frames = 0
        return TurnFinished(turn_id=turn_id, reason=reason)

    def _cancel_turn(self, reason: TurnCancelReason) -> TurnCancelled:
        turn_id = self._active_turn_id
        if turn_id is None:
            raise RuntimeError("wake-session-no-active-turn")
        try:
            self._ring.clear()
            self._wipe_vad_remainder()
            self._reset_detectors_or_poison(fail_closed=True)
        finally:
            self._active_turn_id = None
            self._post_wake_frames = 0
        return TurnCancelled(turn_id=turn_id, reason=reason)

    def _clear_active_turn(self) -> None:
        self._ring.clear()
        self._wipe_vad_remainder()
        if self._reset_detectors(fail_closed=False):
            self._poisoned = True
        self._active_turn_id = None
        self._post_wake_frames = 0

    def _wipe_vad_prefix(self, count: int) -> None:
        for index in range(count):
            self._vad_remainder[index] = 0
        del self._vad_remainder[:count]

    def _wipe_vad_remainder(self) -> None:
        for index in range(len(self._vad_remainder)):
            self._vad_remainder[index] = 0
        self._vad_remainder.clear()

    def _reset_detectors_or_poison(self, *, fail_closed: bool) -> None:
        try:
            self._reset_detectors(fail_closed=fail_closed)
        except _CONTROL_FLOW_ERRORS:
            self._poisoned = True
            raise
        except BaseException:
            self._poisoned = True
            raise

    def _reset_detectors(self, *, fail_closed: bool) -> bool:
        detectors: tuple[object, ...]
        if self._stop_detector is None:
            detectors = (self._wake_detector, self._vad)
        else:
            detectors = (self._wake_detector, self._stop_detector, self._vad)
        failed = False
        control_flow_error: BaseException | None = None
        for detector in detectors:
            try:
                detector.reset()
            except _CONTROL_FLOW_ERRORS as error:
                if control_flow_error is None:
                    control_flow_error = error
                failed = True
            except BaseException:
                failed = True
        if control_flow_error is not None and fail_closed:
            raise control_flow_error
        if failed and fail_closed:
            raise WakeSessionCoordinatorError() from None
        return failed


__all__ = [
    "PostWakeAudio",
    "DEFAULT_MAX_POST_WAKE_FRAMES",
    "TurnCancelled",
    "TurnCancelReason",
    "TurnFinished",
    "TurnFinishReason",
    "TurnStarted",
    "VadPort",
    "WakeDecisionPort",
    "WAKE_FRAME_DURATION_MS",
    "WakeSessionCoordinatorError",
    "WakeSessionEvent",
    "WakeVadSessionCoordinator",
]
