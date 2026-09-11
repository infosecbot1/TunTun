from __future__ import annotations

import asyncio
from uuid import UUID

import pytest
from tuntun_edge.audio.buffer import AudioRing
from tuntun_edge.audio.session import (
    DEFAULT_MAX_POST_WAKE_FRAMES,
    PostWakeAudio,
    TurnCancelled,
    TurnFinished,
    TurnStarted,
    WakeSessionCoordinatorError,
    WakeVadSessionCoordinator,
)
from tuntun_edge.audio.vad import VAD_FRAME_BYTES, VadResult
from tuntun_edge.audio.wakeword import WAKE_FRAME_BYTES, WakeFrameDecision

TURN_ID = UUID("12345678-1234-5678-1234-567812345678")
WAKE_FRAME = b"w" * WAKE_FRAME_BYTES
PRE_WAKE_FRAME = b"p" * WAKE_FRAME_BYTES


class _WakeDetector:
    def __init__(self, decisions: tuple[WakeFrameDecision, ...]) -> None:
        self._decisions = list(decisions)

    def process_with_score(self, frame: bytes) -> WakeFrameDecision:
        assert len(frame) == WAKE_FRAME_BYTES
        return self._decisions.pop(0)


class _StopDetector(_WakeDetector):
    pass


class _FaultingStopDetector:
    def process_with_score(self, frame: bytes) -> WakeFrameDecision:
        raise WakeSessionCoordinatorError


class _Vad:
    def process(self, frame: bytes) -> VadResult:
        return VadResult(is_voice=True, started=False, ended=False)


class _SequenceVad:
    def __init__(self, results: tuple[VadResult, ...]) -> None:
        self._results = list(results)

    def process(self, frame: bytes) -> VadResult:
        assert len(frame) == VAD_FRAME_BYTES
        return self._results.pop(0)


class _FailingAfterWakeVad:
    def __init__(self) -> None:
        self._remaining_ok_frames = 4

    def process(self, frame: bytes) -> VadResult:
        if self._remaining_ok_frames > 0:
            self._remaining_ok_frames -= 1
            return VadResult(is_voice=True, started=False, ended=False)
        raise RuntimeError("private child voice bytes")


class _PrivateDetectorBaseException(BaseException):
    pass


class _BaseExceptionAfterWakeVad:
    def __init__(self) -> None:
        self._remaining_ok_frames = 4

    def process(self, frame: bytes) -> VadResult:
        if self._remaining_ok_frames > 0:
            self._remaining_ok_frames -= 1
            return VadResult(is_voice=True, started=False, ended=False)
        raise _PrivateDetectorBaseException("private base child voice bytes")


class _CancellingAfterWakeVad:
    def __init__(self) -> None:
        self._remaining_ok_frames = 4

    def process(self, frame: bytes) -> VadResult:
        if self._remaining_ok_frames > 0:
            self._remaining_ok_frames -= 1
            return VadResult(is_voice=True, started=False, ended=False)
        raise asyncio.CancelledError


def test_wake_opens_one_turn_and_emits_only_post_wake_audio() -> None:
    coordinator = WakeVadSessionCoordinator(
        ring=AudioRing(bytes_per_second=32_000, pre_roll_seconds=3, turn_limit_bytes=8192),
        wake_detector=_WakeDetector(
            (
                WakeFrameDecision(detected=False, score_micros=100_000),
                WakeFrameDecision(detected=True, score_micros=900_000),
            ),
        ),
        vad=_Vad(),
        turn_id_factory=lambda: TURN_ID,
    )

    assert coordinator.process_frame(PRE_WAKE_FRAME) == ()

    events = coordinator.process_frame(WAKE_FRAME)

    assert events == (
        TurnStarted(turn_id=TURN_ID, wake_score_micros=900_000),
        PostWakeAudio(turn_id=TURN_ID, pcm=WAKE_FRAME),
    )


def test_vad_end_finishes_turn_and_clears_buffer_without_emitting_trailing_silence() -> None:
    ring = AudioRing(bytes_per_second=32_000, pre_roll_seconds=3, turn_limit_bytes=8192)
    coordinator = WakeVadSessionCoordinator(
        ring=ring,
        wake_detector=_WakeDetector(
            (
                WakeFrameDecision(detected=True, score_micros=900_000),
                WakeFrameDecision(detected=False, score_micros=0),
            ),
        ),
        vad=_SequenceVad(
            (
                *(VadResult(is_voice=True, started=True, ended=False) for _ in range(4)),
                VadResult(is_voice=False, started=False, ended=True),
            ),
        ),
        turn_id_factory=lambda: TURN_ID,
    )
    assert coordinator.process_frame(WAKE_FRAME)[0] == TurnStarted(
        turn_id=TURN_ID,
        wake_score_micros=900_000,
    )

    events = coordinator.process_frame(b"s" * WAKE_FRAME_BYTES)

    assert events == (TurnFinished(turn_id=TURN_ID, reason="vad_end"),)
    assert ring.pre_wake_size == 0
    assert ring.post_wake_size == 0
    assert coordinator.process_frame(PRE_WAKE_FRAME) == ()


def test_detector_cancellation_clears_active_turn_before_reraising() -> None:
    ring = AudioRing(bytes_per_second=32_000, pre_roll_seconds=3, turn_limit_bytes=8192)
    coordinator = WakeVadSessionCoordinator(
        ring=ring,
        wake_detector=_WakeDetector(
            (
                WakeFrameDecision(detected=True, score_micros=900_000),
                WakeFrameDecision(detected=False, score_micros=0),
            ),
        ),
        vad=_CancellingAfterWakeVad(),
        turn_id_factory=lambda: TURN_ID,
    )
    assert coordinator.process_frame(WAKE_FRAME)[0] == TurnStarted(
        turn_id=TURN_ID,
        wake_score_micros=900_000,
    )

    try:
        coordinator.process_frame(b"c" * WAKE_FRAME_BYTES)
    except asyncio.CancelledError:
        pass
    else:
        raise AssertionError("detector cancellation was not re-raised")

    assert ring.pre_wake_size == 0
    assert ring.post_wake_size == 0
    assert coordinator.process_frame(PRE_WAKE_FRAME) == ()


def test_stop_keyword_cancels_turn_clears_buffer_and_does_not_emit_stop_audio() -> None:
    ring = AudioRing(bytes_per_second=32_000, pre_roll_seconds=3, turn_limit_bytes=8192)
    coordinator = WakeVadSessionCoordinator(
        ring=ring,
        wake_detector=_WakeDetector((WakeFrameDecision(detected=True, score_micros=900_000),)),
        vad=_Vad(),
        stop_detector=_StopDetector(
            (WakeFrameDecision(detected=True, score_micros=950_000),),
        ),
        turn_id_factory=lambda: TURN_ID,
    )
    assert coordinator.process_frame(WAKE_FRAME)[0] == TurnStarted(
        turn_id=TURN_ID,
        wake_score_micros=900_000,
    )

    events = coordinator.process_frame(b"x" * WAKE_FRAME_BYTES)

    assert events == (TurnCancelled(turn_id=TURN_ID, reason="stop"),)
    assert ring.pre_wake_size == 0
    assert ring.post_wake_size == 0


def test_detector_exception_clears_active_turn_and_raises_content_free_fault() -> None:
    ring = AudioRing(bytes_per_second=32_000, pre_roll_seconds=3, turn_limit_bytes=8192)
    coordinator = WakeVadSessionCoordinator(
        ring=ring,
        wake_detector=_WakeDetector(
            (
                WakeFrameDecision(detected=True, score_micros=900_000),
                WakeFrameDecision(detected=False, score_micros=0),
            ),
        ),
        vad=_FailingAfterWakeVad(),
        turn_id_factory=lambda: TURN_ID,
    )
    assert coordinator.process_frame(WAKE_FRAME)[0] == TurnStarted(
        turn_id=TURN_ID,
        wake_score_micros=900_000,
    )

    try:
        coordinator.process_frame(b"f" * WAKE_FRAME_BYTES)
    except WakeSessionCoordinatorError as error:
        assert str(error) == "wake-session-detector-fault"
    else:
        raise AssertionError("detector fault was not raised")

    assert ring.pre_wake_size == 0
    assert ring.post_wake_size == 0
    assert coordinator.process_frame(PRE_WAKE_FRAME) == ()


def test_dependency_raised_coordinator_error_still_clears_active_turn() -> None:
    ring = AudioRing(bytes_per_second=32_000, pre_roll_seconds=3, turn_limit_bytes=8192)
    coordinator = WakeVadSessionCoordinator(
        ring=ring,
        wake_detector=_WakeDetector(
            (
                WakeFrameDecision(detected=True, score_micros=900_000),
                WakeFrameDecision(detected=False, score_micros=0),
            ),
        ),
        vad=_Vad(),
        stop_detector=_FaultingStopDetector(),
        turn_id_factory=lambda: TURN_ID,
    )
    assert coordinator.process_frame(WAKE_FRAME)[0] == TurnStarted(
        turn_id=TURN_ID,
        wake_score_micros=900_000,
    )

    with pytest.raises(WakeSessionCoordinatorError, match="^wake-session-detector-fault$"):
        coordinator.process_frame(b"e" * WAKE_FRAME_BYTES)

    assert ring.pre_wake_size == 0
    assert ring.post_wake_size == 0
    assert coordinator.process_frame(PRE_WAKE_FRAME) == ()


def test_dependency_base_exception_clears_active_turn_and_raises_content_free_fault() -> None:
    ring = AudioRing(bytes_per_second=32_000, pre_roll_seconds=3, turn_limit_bytes=8192)
    coordinator = WakeVadSessionCoordinator(
        ring=ring,
        wake_detector=_WakeDetector(
            (
                WakeFrameDecision(detected=True, score_micros=900_000),
                WakeFrameDecision(detected=False, score_micros=0),
            ),
        ),
        vad=_BaseExceptionAfterWakeVad(),
        turn_id_factory=lambda: TURN_ID,
    )
    assert coordinator.process_frame(WAKE_FRAME)[0] == TurnStarted(
        turn_id=TURN_ID,
        wake_score_micros=900_000,
    )

    with pytest.raises(WakeSessionCoordinatorError, match="^wake-session-detector-fault$"):
        coordinator.process_frame(b"g" * WAKE_FRAME_BYTES)

    assert ring.pre_wake_size == 0
    assert ring.post_wake_size == 0
    assert coordinator.process_frame(PRE_WAKE_FRAME) == ()


def test_malformed_frame_during_active_turn_clears_state_and_raises_content_free_fault() -> None:
    ring = AudioRing(bytes_per_second=32_000, pre_roll_seconds=3, turn_limit_bytes=8192)
    coordinator = WakeVadSessionCoordinator(
        ring=ring,
        wake_detector=_WakeDetector(
            (
                WakeFrameDecision(detected=True, score_micros=900_000),
                WakeFrameDecision(detected=False, score_micros=0),
            ),
        ),
        vad=_Vad(),
        turn_id_factory=lambda: TURN_ID,
    )
    assert coordinator.process_frame(WAKE_FRAME)[0] == TurnStarted(
        turn_id=TURN_ID,
        wake_score_micros=900_000,
    )

    with pytest.raises(WakeSessionCoordinatorError, match="^wake-session-detector-fault$"):
        coordinator.process_frame(b"too-short")

    assert ring.pre_wake_size == 0
    assert ring.post_wake_size == 0
    assert coordinator.process_frame(PRE_WAKE_FRAME) == ()


def test_privacy_preempts_active_turn_and_is_idempotent_when_idle() -> None:
    ring = AudioRing(bytes_per_second=32_000, pre_roll_seconds=3, turn_limit_bytes=8192)
    coordinator = WakeVadSessionCoordinator(
        ring=ring,
        wake_detector=_WakeDetector((WakeFrameDecision(detected=True, score_micros=900_000),)),
        vad=_Vad(),
        turn_id_factory=lambda: TURN_ID,
    )
    assert coordinator.process_frame(WAKE_FRAME)[0] == TurnStarted(
        turn_id=TURN_ID,
        wake_score_micros=900_000,
    )
    assert ring.post_wake_size == WAKE_FRAME_BYTES

    assert coordinator.privacy() == (TurnCancelled(turn_id=TURN_ID, reason="privacy"),)
    assert ring.pre_wake_size == 0
    assert ring.post_wake_size == 0
    assert coordinator.privacy() == ()


def test_cancel_preempts_active_turn_and_is_idempotent_when_idle() -> None:
    ring = AudioRing(bytes_per_second=32_000, pre_roll_seconds=3, turn_limit_bytes=8192)
    coordinator = WakeVadSessionCoordinator(
        ring=ring,
        wake_detector=_WakeDetector((WakeFrameDecision(detected=True, score_micros=900_000),)),
        vad=_Vad(),
        turn_id_factory=lambda: TURN_ID,
    )
    assert coordinator.process_frame(WAKE_FRAME)[0] == TurnStarted(
        turn_id=TURN_ID,
        wake_score_micros=900_000,
    )

    assert coordinator.cancel() == (TurnCancelled(turn_id=TURN_ID, reason="cancel"),)
    assert ring.pre_wake_size == 0
    assert ring.post_wake_size == 0
    assert coordinator.cancel() == ()


def test_post_wake_byte_cap_cancels_turn_and_clears_buffer_before_returning() -> None:
    ring = AudioRing(
        bytes_per_second=32_000,
        pre_roll_seconds=3,
        turn_limit_bytes=WAKE_FRAME_BYTES * 2,
    )
    coordinator = WakeVadSessionCoordinator(
        ring=ring,
        wake_detector=_WakeDetector((WakeFrameDecision(detected=True, score_micros=900_000),)),
        vad=_Vad(),
        turn_id_factory=lambda: TURN_ID,
    )
    coordinator.process_frame(WAKE_FRAME)
    exact_limit_events = coordinator.process_frame(b"a" * WAKE_FRAME_BYTES)
    assert exact_limit_events == (PostWakeAudio(turn_id=TURN_ID, pcm=b"a" * WAKE_FRAME_BYTES),)

    events = coordinator.process_frame(b"b" * WAKE_FRAME_BYTES)

    assert events == (TurnCancelled(turn_id=TURN_ID, reason="turn_byte_limit"),)
    assert ring.pre_wake_size == 0
    assert ring.post_wake_size == 0


def test_post_wake_frame_limit_allows_exact_limit_then_cancels_next_frame() -> None:
    ring = AudioRing(bytes_per_second=32_000, pre_roll_seconds=3, turn_limit_bytes=8192)
    coordinator = WakeVadSessionCoordinator(
        ring=ring,
        wake_detector=_WakeDetector((WakeFrameDecision(detected=True, score_micros=900_000),)),
        vad=_Vad(),
        max_post_wake_frames=2,
        turn_id_factory=lambda: TURN_ID,
    )
    coordinator.process_frame(WAKE_FRAME)
    exact_limit_events = coordinator.process_frame(b"a" * WAKE_FRAME_BYTES)
    assert exact_limit_events == (PostWakeAudio(turn_id=TURN_ID, pcm=b"a" * WAKE_FRAME_BYTES),)

    events = coordinator.process_frame(b"b" * WAKE_FRAME_BYTES)

    assert events == (TurnCancelled(turn_id=TURN_ID, reason="turn_time_limit"),)
    assert ring.pre_wake_size == 0
    assert ring.post_wake_size == 0


def test_post_wake_frame_limit_rejects_bool_and_values_above_policy_ceiling() -> None:
    with pytest.raises(ValueError, match="^wake-session-frame-limit$"):
        WakeVadSessionCoordinator(
            ring=AudioRing(bytes_per_second=32_000, pre_roll_seconds=3, turn_limit_bytes=8192),
            wake_detector=_WakeDetector((WakeFrameDecision(detected=True, score_micros=900_000),)),
            vad=_Vad(),
            max_post_wake_frames=True,
            turn_id_factory=lambda: TURN_ID,
        )

    with pytest.raises(ValueError, match="^wake-session-frame-limit$"):
        WakeVadSessionCoordinator(
            ring=AudioRing(bytes_per_second=32_000, pre_roll_seconds=3, turn_limit_bytes=8192),
            wake_detector=_WakeDetector((WakeFrameDecision(detected=True, score_micros=900_000),)),
            vad=_Vad(),
            max_post_wake_frames=DEFAULT_MAX_POST_WAKE_FRAMES + 1,
            turn_id_factory=lambda: TURN_ID,
        )


def test_stop_preempts_vad_end_when_both_are_observed_in_same_frame() -> None:
    ring = AudioRing(bytes_per_second=32_000, pre_roll_seconds=3, turn_limit_bytes=8192)
    coordinator = WakeVadSessionCoordinator(
        ring=ring,
        wake_detector=_WakeDetector((WakeFrameDecision(detected=True, score_micros=900_000),)),
        vad=_SequenceVad(
            (
                *(VadResult(is_voice=True, started=True, ended=False) for _ in range(4)),
                VadResult(is_voice=True, started=False, ended=False),
                VadResult(is_voice=False, started=False, ended=True),
            ),
        ),
        stop_detector=_StopDetector((WakeFrameDecision(detected=True, score_micros=980_000),)),
        turn_id_factory=lambda: TURN_ID,
    )
    coordinator.process_frame(WAKE_FRAME)

    events = coordinator.process_frame(b"z" * WAKE_FRAME_BYTES)

    assert events == (TurnCancelled(turn_id=TURN_ID, reason="stop"),)
    assert ring.pre_wake_size == 0
    assert ring.post_wake_size == 0
