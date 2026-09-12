from __future__ import annotations

import asyncio
import io
import math
import os
import wave
from collections import deque
from collections.abc import Callable
from contextlib import suppress
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID

import pytest
from tuntun_contracts.poc.framing import TRANSPORT_AUDIO_FORMAT, PttInputMode
from tuntun_contracts.poc.wake_handoff import (
    decode_post_wake_pcm16_mono_wav,
    decode_wake_handoff_frame,
)
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_edge.audio.buffer import AudioRing
from tuntun_edge.audio.model_adapters import (
    LocalInferenceCapabilities,
    VerifiedLocalInferenceCapability,
    _new_verified_capability,
)
from tuntun_edge.audio.session import WakeDecisionPort
from tuntun_edge.audio.vad import VAD_FRAME_BYTES, VadResult
from tuntun_edge.audio.wakeword import (
    HELLO_WAKE_MODEL_ID,
    STOP_KEYWORD_MODEL_ID,
    WAKE_FRAME_BYTES,
    WakeFrameDecision,
)
from tuntun_edge.bootstrap import wake as wake_bootstrap
from tuntun_edge.bootstrap.wake import (
    PostWakeTurn,
    WakeHandoffAdmission,
    WakeRuntime,
    WakeRuntimeError,
    WakeTurnHandoffPort,
    build_production_wake_runtime,
)

TURN_ID = UUID("12345678-1234-5678-1234-567812345678")
PRE_WAKE_FRAME = b"p" * WAKE_FRAME_BYTES
WAKE_FRAME = b"w" * WAKE_FRAME_BYTES
SPEECH_FRAME = b"s" * WAKE_FRAME_BYTES
TRAILING_FRAME = b"t" * WAKE_FRAME_BYTES
MAX_CAPTURE_CHUNK_BYTES = 65_536


class _WakeDetector:
    def __init__(self, decisions: tuple[WakeFrameDecision, ...]) -> None:
        self._decisions = deque(decisions)
        self.resets = 0

    def process_with_score(self, frame: bytes) -> WakeFrameDecision:
        assert len(frame) == WAKE_FRAME_BYTES
        return self._decisions.popleft()

    def reset(self) -> None:
        self.resets += 1


class _Vad:
    def __init__(self, results: tuple[VadResult, ...]) -> None:
        self._results = deque(results)
        self.resets = 0

    def process(self, frame: bytes) -> VadResult:
        assert len(frame) == VAD_FRAME_BYTES
        return self._results.popleft()

    def reset(self) -> None:
        self.resets += 1


class _Media:
    def __init__(self, frames: tuple[bytes | None, ...]) -> None:
        self._frames = deque(frames)
        self.capture_opened: list[tuple[object, int]] = []
        self.cleanup_calls: list[str] = []
        self.close_capture_error: BaseException | None = None

    async def open_capture(self, *, output_format: object, max_frame_bytes: int) -> None:
        self.capture_opened.append((output_format, max_frame_bytes))

    async def read_capture(self) -> bytes | None:
        return self._frames.popleft() if self._frames else None

    async def close_capture(self) -> bool:
        if self.close_capture_error is not None:
            raise self.close_capture_error
        self.cleanup_calls.append("close_capture")
        return True

    async def open_playback(self, *, input_format: object) -> None:
        del input_format

    async def write_playback(self, pcm: bytes) -> None:
        del pcm

    async def close_playback(self) -> bool:
        self.cleanup_calls.append("close_playback")
        return True

    async def stop_recording(self) -> bool:
        self.cleanup_calls.append("stop_recording")
        return True

    async def stop_playback(self) -> bool:
        self.cleanup_calls.append("stop_playback")
        return True

    async def stop_motion(self) -> bool:
        self.cleanup_calls.append("stop_motion")
        return True

    async def disable_audio_reactive(self) -> bool:
        self.cleanup_calls.append("disable_audio_reactive")
        return True


class _QueueMedia(_Media):
    def __init__(self) -> None:
        super().__init__(())
        self._queue: asyncio.Queue[bytes | None] = asyncio.Queue()
        self.waiting_for_read = asyncio.Event()

    async def read_capture(self) -> bytes | None:
        self.waiting_for_read.set()
        return await self._queue.get()

    async def close_capture(self) -> bool:
        result = await super().close_capture()
        self._queue.put_nowait(None)
        return result

    def push(self, frame: bytes | None) -> None:
        self.waiting_for_read.clear()
        self._queue.put_nowait(frame)


class _HangingCloseMedia(_Media):
    def __init__(self) -> None:
        super().__init__(())
        self.close_started = asyncio.Event()
        self.release_close = asyncio.Event()

    async def close_capture(self) -> bool:
        self.cleanup_calls.append("close_capture")
        self.close_started.set()
        await self.release_close.wait()
        self.cleanup_calls.append("close_capture_released")
        return True


class _HangingFailedCloseMedia(_HangingCloseMedia):
    async def close_capture(self) -> bool:
        self.cleanup_calls.append("close_capture")
        self.close_started.set()
        await self.release_close.wait()
        self.cleanup_calls.append("close_capture_released")
        return False


class _PendingOpenMedia(_QueueMedia):
    def __init__(self) -> None:
        super().__init__()
        self.capture_is_open = False
        self.close_called = asyncio.Event()
        self.open_finished = asyncio.Event()
        self.open_started = asyncio.Event()
        self.release_open = asyncio.Event()

    async def open_capture(self, *, output_format: object, max_frame_bytes: int) -> None:
        self.capture_opened.append((output_format, max_frame_bytes))
        self.open_started.set()
        await self.release_open.wait()
        self.capture_is_open = True
        self.open_finished.set()

    async def close_capture(self) -> bool:
        self.cleanup_calls.append("close_capture")
        self.capture_is_open = False
        self.close_called.set()
        return True


class _FailingClearRing(AudioRing):
    __slots__ = ("clear_calls",)

    def __init__(self) -> None:
        super().__init__(bytes_per_second=32_000, pre_roll_seconds=3, turn_limit_bytes=8192)
        self.clear_calls = 0

    def clear(self) -> None:
        self.clear_calls += 1
        raise RuntimeError("local audio clear failed")


class _Handoff:
    def __init__(self, *, error: BaseException | None = None) -> None:
        self.turns: list[PostWakeTurn] = []
        self.error = error

    async def handle_turn(self, turn: PostWakeTurn) -> None:
        if self.error is not None:
            raise self.error
        self.turns.append(turn)


class _WakeAck:
    def __init__(self) -> None:
        self.calls: list[tuple[UUID, int]] = []

    async def acknowledge_wake(self, *, turn_id: UUID, wake_score_micros: int) -> None:
        self.calls.append((turn_id, wake_score_micros))


class _CancellationSuppressingAck:
    def __init__(self) -> None:
        self.calls: list[tuple[UUID, int]] = []
        self.cancelled = asyncio.Event()
        self.release = asyncio.Event()

    async def acknowledge_wake(self, *, turn_id: UUID, wake_score_micros: int) -> None:
        self.calls.append((turn_id, wake_score_micros))
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            self.cancelled.set()
            await self.release.wait()


class _AckAwareHandoff(_Handoff):
    def __init__(self, ack: _WakeAck) -> None:
        super().__init__()
        self._ack = ack

    async def handle_turn(self, turn: PostWakeTurn) -> None:
        assert self._ack.calls == [(TURN_ID, 900_000)]
        await super().handle_turn(turn)


class _BlockingHandoff:
    def __init__(self) -> None:
        self.started = asyncio.Event()
        self.cancelled = False
        self.completed_after_cancel = False

    async def handle_turn(self, turn: PostWakeTurn) -> None:
        del turn
        self.started.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            self.cancelled = True
            raise
        finally:
            if self.cancelled is False:
                self.completed_after_cancel = True


class _GateCheckingCancellationSuppressingHandoff:
    def __init__(self) -> None:
        self.started = asyncio.Event()
        self.release = asyncio.Event()
        self.cancelled = False
        self.finished = False
        self.post_privacy_side_effects: list[str] = []
        self.turns: list[PostWakeTurn] = []

    async def handle_turn(self, turn: PostWakeTurn) -> None:
        self.turns.append(turn)
        self.started.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            self.cancelled = True
            await self.release.wait()
            if turn.admission.accepts_outbound_effect(
                turn_id=turn.turn_id,
                generation=turn.handoff_generation,
            ):
                self.post_privacy_side_effects.append("sent-after-privacy")
        finally:
            self.finished = True


class _WakeInference:
    model_id = "hello-tuntun-v1"
    activated = True
    runtime_download = False
    cloud_endpoint = None

    def infer_score(self, frame: bytes) -> float:
        del frame
        return 0.0

    def reset(self) -> None:
        return None


class _VadInference:
    model_id = "local-vad-v1"
    activated = True
    runtime_download = False
    cloud_endpoint = None

    def infer_voice_score(self, frame: bytes) -> int:
        del frame
        return 0

    def reset(self) -> None:
        return None


def _complete_safety_receipt(turn_id: UUID | None) -> SafetyReceipt:
    return SafetyReceipt(
        turn_id=turn_id,
        playback_stopped=True,
        motion_stopped=True,
        buffers_cleared=True,
    )


def _pcm16_mono_wav(pcm: bytes) -> bytes:
    destination = io.BytesIO()
    with wave.open(destination, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(TRANSPORT_AUDIO_FORMAT.sample_rate_hz)
        wav_file.writeframes(pcm)
    return destination.getvalue()


class _Safety:
    def __init__(self) -> None:
        self.calls: list[UUID | None] = []

    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
        self.calls.append(turn_id)
        return _complete_safety_receipt(turn_id)


class _Lease:
    @property
    def all_files_verified(self) -> bool:
        return True

    @property
    def metadata_unchanged(self) -> bool:
        return True


class _ProductionSdkAdapter:
    def __init__(self, media: _Media) -> None:
        self.media = media
        self.cleanup_turns = 0
        self.qualified_for_wake = 0

    async def qualify_for_wake_unsupervised(self) -> None:
        self.qualified_for_wake += 1

    async def cleanup_once(self) -> object:
        self.cleanup_turns += 1
        return type(
            "CleanupReceipt",
            (),
            {
                "playback_stopped": True,
                "motion_stopped": True,
                "owned_buffers_cleared": True,
            },
        )()


class _Deployment:
    state_generation = 17
    active_bundle_sha256 = "a" * 64
    input_mode = PttInputMode.REACHY_LOCAL
    runtime = SimpleNamespace(
        python_executable="/venvs/apps_venv/bin/python3",
        python_version="3.12.8",
        python_abi="cp312",
        selected_wheel_tag="py3-none-any",
        target_tag_set_sha256="1" * 64,
        sdk_version="1.2.3",
        sdk_artifact_sha256="2" * 64,
        daemon_version="4.5.6",
        daemon_artifact_sha256="3" * 64,
        runtime_inventory_sha256="4" * 64,
    )
    expires_at = datetime(2099, 1, 1, tzinfo=UTC)
    remote_root = "/home/owner/.local/share/tuntun/reachy-a05"
    executable_path = f"{remote_root}/generations/{active_bundle_sha256}/bin/python"
    executable_sha256 = "b" * 64

    @classmethod
    def build(
        cls,
        *,
        input_mode: PttInputMode = PttInputMode.REACHY_LOCAL,
        state_generation: int = 17,
        active_bundle_sha256: str = "a" * 64,
        executable_sha256: str = "b" * 64,
    ) -> object:
        from tuntun_edge.bootstrap.ptt import ActiveReachyPttDeployment

        remote_root = cls.remote_root
        return ActiveReachyPttDeployment(
            state_generation=state_generation,
            active_bundle_sha256=active_bundle_sha256,
            input_mode=input_mode,
            runtime=cls.runtime,
            expires_at=cls.expires_at,
            remote_root=remote_root,
            executable_path=f"{remote_root}/generations/{active_bundle_sha256}/bin/python",
            executable_sha256=executable_sha256,
        )


def _wake_invocation(
    *,
    state_generation: int = _Deployment.state_generation,
    active_bundle_sha256: str = _Deployment.active_bundle_sha256,
    executable_path: str = _Deployment.executable_path,
    executable_sha256: str = _Deployment.executable_sha256,
) -> object:
    from tuntun_edge.bootstrap.ptt import ReachyWakeInvocation

    return ReachyWakeInvocation(
        state_generation=state_generation,
        active_bundle_sha256=active_bundle_sha256,
        executable_path=executable_path,
        executable_sha256=executable_sha256,
    )


class _StateReader:
    def __init__(self, deployment: object | None = None) -> None:
        self.calls = 0
        self._deployment = _Deployment.build() if deployment is None else deployment

    def read(self) -> object:
        self.calls += 1
        return self._deployment


def _capability(
    *,
    model_id: str,
    frame_bytes: int,
    frame_label: str,
    method: Callable[[bytes], object],
    reset: Callable[[], object],
) -> VerifiedLocalInferenceCapability:
    return _new_verified_capability(
        lease=cast(Any, _Lease()),
        model_id=model_id,
        revision="a" * 64,
        calibration_report_sha256="b" * 64,
        frame_bytes=frame_bytes,
        frame_label=frame_label,
        method=method,
        reset=reset,
    )


def _trusted_capabilities() -> LocalInferenceCapabilities:
    return LocalInferenceCapabilities(
        wake=_capability(
            model_id=HELLO_WAKE_MODEL_ID,
            frame_bytes=WAKE_FRAME_BYTES,
            frame_label="wake-frame-contract",
            method=lambda _frame: 0.0,
            reset=lambda: None,
        ),
        stop=_capability(
            model_id=STOP_KEYWORD_MODEL_ID,
            frame_bytes=WAKE_FRAME_BYTES,
            frame_label="stop-frame-contract",
            method=lambda _frame: 0.0,
            reset=lambda: None,
        ),
        vad=_capability(
            model_id="vad-local-v1",
            frame_bytes=VAD_FRAME_BYTES,
            frame_label="vad-frame-contract",
            method=lambda _frame: 0,
            reset=lambda: None,
        ),
        state_generation=7,
        manifest_sha256="c" * 64,
        runtime_inventory_sha256="d" * 64,
    )


def _assert_pcm16_mono_wav(wav_bytes: bytes, pcm: bytes) -> None:
    with wave.open(io.BytesIO(wav_bytes), "rb") as wav_file:
        assert wav_file.getnchannels() == 1
        assert wav_file.getsampwidth() == 2
        assert wav_file.getframerate() == 16_000
        assert wav_file.readframes(wav_file.getnframes()) == pcm


def _vad_windows_after_wake_frames(frame_count: int) -> int:
    remainder = 0
    windows = 0
    for _index in range(frame_count):
        remainder += WAKE_FRAME_BYTES
        windows += remainder // VAD_FRAME_BYTES
        remainder %= VAD_FRAME_BYTES
    return windows


def _runtime(
    media: _Media,
    handoff: WakeTurnHandoffPort,
    *,
    stop_detector: WakeDecisionPort | None = None,
    wake_ack: _WakeAck | None = None,
    safety: _Safety | None = None,
) -> WakeRuntime:
    return WakeRuntime(
        media=media,
        wake_detector=_WakeDetector(
            (
                WakeFrameDecision(detected=False, score_micros=100_000),
                WakeFrameDecision(detected=True, score_micros=900_000),
            )
        ),
        vad=_Vad(
            (
                *(
                    VadResult(is_voice=True, started=True, ended=False)
                    for _ in range(_vad_windows_after_wake_frames(2))
                ),
                VadResult(is_voice=False, started=False, ended=True),
            )
        ),
        handoff=handoff,
        wake_ack=_WakeAck() if wake_ack is None else wake_ack,
        safety=_Safety() if safety is None else safety,
        stop_detector=stop_detector,
        turn_id_factory=lambda: TURN_ID,
    )


def _post_wake_turn() -> PostWakeTurn:
    admission = WakeHandoffAdmission(turn_id=TURN_ID, generation=1)
    return PostWakeTurn(
        turn_id=TURN_ID,
        wav_bytes=_pcm16_mono_wav(SPEECH_FRAME),
        handoff_generation=admission.generation,
        admission=admission,
    )


def _fill_nonblocking_fd(write_fd: int) -> None:
    os.set_blocking(write_fd, False)
    while True:
        try:
            os.write(write_fd, b"x" * 65_536)
        except BlockingIOError:
            return


@pytest.mark.asyncio
async def test_wake_runtime_reblocks_capture_and_hands_off_only_post_wake_audio_once() -> None:
    media = _Media(
        (
            PRE_WAKE_FRAME + WAKE_FRAME[:1000],
            WAKE_FRAME[1000:] + SPEECH_FRAME,
            TRAILING_FRAME,
            WAKE_FRAME,
            None,
        )
    )
    handoff = _Handoff()
    safety = _Safety()
    runtime = _runtime(media, handoff, safety=safety)

    await runtime.run_until_idle()

    assert media.capture_opened == [(TRANSPORT_AUDIO_FORMAT, WAKE_FRAME_BYTES)]
    assert len(handoff.turns) == 1
    assert handoff.turns[0].turn_id == TURN_ID
    _assert_pcm16_mono_wav(handoff.turns[0].wav_bytes, WAKE_FRAME + SPEECH_FRAME)
    assert PRE_WAKE_FRAME not in handoff.turns[0].wav_bytes
    assert media.cleanup_calls == ["close_capture"]
    assert safety.calls == [TURN_ID]


@pytest.mark.asyncio
async def test_post_wake_handoff_carries_core_compatible_wav_turn_payload() -> None:
    media = _Media(
        (
            PRE_WAKE_FRAME + WAKE_FRAME[:1000],
            WAKE_FRAME[1000:] + SPEECH_FRAME,
            TRAILING_FRAME,
            WAKE_FRAME,
            None,
        )
    )
    handoff = _Handoff()
    runtime = _runtime(media, handoff)

    await runtime.run_until_idle()

    assert handoff.turns[0].turn_id == TURN_ID
    _assert_pcm16_mono_wav(handoff.turns[0].wav_bytes, WAKE_FRAME + SPEECH_FRAME)
    assert handoff.turns[0].action_context is None
    assert handoff.turns[0].consent_challenge is None


@pytest.mark.asyncio
async def test_turn_started_sends_bounded_local_ack_before_post_wake_handoff() -> None:
    ack = _WakeAck()
    media = _Media((WAKE_FRAME, SPEECH_FRAME, TRAILING_FRAME, None))
    handoff = _AckAwareHandoff(ack)
    runtime = WakeRuntime(
        media=media,
        wake_detector=_WakeDetector((WakeFrameDecision(detected=True, score_micros=900_000),)),
        vad=_Vad(
            (
                *(VadResult(is_voice=True, started=True, ended=False) for _ in range(4)),
                VadResult(is_voice=False, started=False, ended=True),
            )
        ),
        handoff=handoff,
        wake_ack=ack,
        safety=_Safety(),
        wake_ack_timeout_seconds=0.5,
        turn_id_factory=lambda: TURN_ID,
    )

    await runtime.run_until_idle()

    assert ack.calls == [(TURN_ID, 900_000)]
    assert len(handoff.turns) == 1


@pytest.mark.asyncio
async def test_ack_timeout_observation_stays_inside_declared_ack_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_wait = asyncio.wait
    ack_wait_timeouts: list[float | None] = []

    async def wait_probe(
        fs: Any,
        *,
        timeout: float | None = None,
        return_when: Any = asyncio.ALL_COMPLETED,
    ) -> tuple[set[Any], set[Any]]:
        tasks = set(fs)
        if any(task.get_name().startswith("wake-runtime-ack:") for task in tasks):
            await asyncio.sleep(0)
            ack_wait_timeouts.append(timeout)
            await asyncio.sleep(timeout or 0.0)
            return set(), tasks
        done, pending = await original_wait(tasks, timeout=timeout, return_when=return_when)
        return set(done), set(pending)

    monkeypatch.setattr(asyncio, "wait", wait_probe)
    ack = _CancellationSuppressingAck()
    media = _Media((WAKE_FRAME, None))

    try:
        with pytest.raises(WakeRuntimeError, match="^wake-runtime-rejected$"):
            await WakeRuntime(
                media=media,
                wake_detector=_WakeDetector(
                    (WakeFrameDecision(detected=True, score_micros=900_000),)
                ),
                vad=_Vad(
                    tuple(VadResult(is_voice=True, started=True, ended=False) for _ in range(4))
                ),
                handoff=_Handoff(),
                wake_ack=ack,
                safety=_Safety(),
                wake_ack_timeout_seconds=0.01,
                turn_id_factory=lambda: TURN_ID,
            ).run_until_idle()
    finally:
        ack.release.set()
        await asyncio.sleep(0)

    assert ack.calls == [(TURN_ID, 900_000)]
    assert ack.cancelled.is_set()
    assert ack_wait_timeouts
    assert sum(timeout or 0.0 for timeout in ack_wait_timeouts) <= 0.009


@pytest.mark.asyncio
async def test_eof_before_vad_terminal_clears_coordinator_ring_without_handoff() -> None:
    ring = AudioRing(bytes_per_second=32_000, pre_roll_seconds=3, turn_limit_bytes=8192)
    media = _Media((PRE_WAKE_FRAME, WAKE_FRAME, None))
    handoff = _Handoff()
    safety = _Safety()
    runtime = WakeRuntime(
        media=media,
        wake_detector=_WakeDetector(
            (
                WakeFrameDecision(detected=False, score_micros=100_000),
                WakeFrameDecision(detected=True, score_micros=900_000),
            )
        ),
        vad=_Vad(tuple(VadResult(is_voice=True, started=True, ended=False) for _ in range(4))),
        handoff=handoff,
        wake_ack=_WakeAck(),
        safety=safety,
        ring=ring,
        turn_id_factory=lambda: TURN_ID,
    )

    await runtime.run_until_idle()

    assert handoff.turns == []
    assert ring.pre_wake_size == 0
    assert ring.post_wake_size == 0
    assert safety.calls == [TURN_ID]


@pytest.mark.asyncio
async def test_stop_keyword_cleans_up_without_handoff_or_stale_turn() -> None:
    media = _Media((PRE_WAKE_FRAME, WAKE_FRAME, SPEECH_FRAME, None))
    handoff = _Handoff()
    safety = _Safety()
    runtime = WakeRuntime(
        media=media,
        wake_detector=_WakeDetector(
            (
                WakeFrameDecision(detected=False, score_micros=100_000),
                WakeFrameDecision(detected=True, score_micros=900_000),
            )
        ),
        vad=_Vad(tuple(VadResult(is_voice=True, started=True, ended=False) for _ in range(8))),
        handoff=handoff,
        wake_ack=_WakeAck(),
        safety=safety,
        stop_detector=_WakeDetector((WakeFrameDecision(detected=True, score_micros=950_000),)),
        turn_id_factory=lambda: TURN_ID,
    )

    await runtime.run_until_idle()

    assert handoff.turns == []
    assert media.cleanup_calls == ["close_capture"]
    assert safety.calls == [TURN_ID]


@pytest.mark.asyncio
async def test_privacy_preempts_active_capture_and_unblocks_reader_without_handoff() -> None:
    media = _QueueMedia()
    handoff = _Handoff()
    safety = _Safety()
    runtime = WakeRuntime(
        media=media,
        wake_detector=_WakeDetector((WakeFrameDecision(detected=True, score_micros=900_000),)),
        vad=_Vad(tuple(VadResult(is_voice=True, started=True, ended=False) for _ in range(4))),
        handoff=handoff,
        wake_ack=_WakeAck(),
        safety=safety,
        turn_id_factory=lambda: TURN_ID,
    )
    task = asyncio.create_task(runtime.run_until_idle(), name="test-wake-runtime")
    await media.waiting_for_read.wait()
    media.push(WAKE_FRAME)
    await media.waiting_for_read.wait()

    await runtime.privacy()
    await task

    assert handoff.turns == []
    assert media.cleanup_calls.count("close_capture") == 1
    assert safety.calls == [TURN_ID]


@pytest.mark.parametrize("method_name", ("privacy", "cancel"))
@pytest.mark.asyncio
async def test_preempt_during_pending_open_capture_waits_for_late_close(
    method_name: str,
) -> None:
    media = _PendingOpenMedia()
    safety = _Safety()
    runtime = WakeRuntime(
        media=media,
        wake_detector=_WakeDetector(()),
        vad=_Vad(()),
        handoff=_Handoff(),
        wake_ack=_WakeAck(),
        safety=safety,
        turn_id_factory=lambda: TURN_ID,
    )
    task = asyncio.create_task(runtime.run_until_idle(), name=f"test-pending-open-{method_name}")
    await media.open_started.wait()
    preempt = runtime.privacy if method_name == "privacy" else runtime.cancel
    preempt_task = asyncio.create_task(preempt(), name=f"test-preempt-open-{method_name}")
    await media.close_called.wait()
    await asyncio.sleep(0)

    assert preempt_task.done() is False

    media.release_open.set()
    await asyncio.wait_for(preempt_task, timeout=0.25)
    await asyncio.wait_for(task, timeout=0.25)

    assert media.open_finished.is_set()
    assert media.capture_is_open is False
    assert media.cleanup_calls.count("close_capture") >= 2
    assert safety.calls == [None]


@pytest.mark.parametrize("method_name", ("privacy", "cancel"))
@pytest.mark.asyncio
async def test_slow_pending_open_capture_fails_preempt_but_late_closes(
    method_name: str,
) -> None:
    media = _PendingOpenMedia()
    runtime = WakeRuntime(
        media=media,
        wake_detector=_WakeDetector(()),
        vad=_Vad(()),
        handoff=_Handoff(),
        wake_ack=_WakeAck(),
        safety=_Safety(),
        cleanup_timeout_seconds=0.01,
        turn_id_factory=lambda: TURN_ID,
    )
    task = asyncio.create_task(runtime.run_until_idle(), name=f"test-slow-open-{method_name}")
    await media.open_started.wait()
    preempt = runtime.privacy if method_name == "privacy" else runtime.cancel

    with pytest.raises(WakeRuntimeError, match="^wake-runtime-rejected$"):
        await asyncio.wait_for(preempt(), timeout=0.25)

    open_task = runtime._capture_open_task
    assert open_task is not None
    assert open_task in runtime._background_tasks
    media.release_open.set()
    with suppress(WakeRuntimeError):
        await asyncio.wait_for(task, timeout=0.25)
    await asyncio.sleep(0)

    assert media.capture_is_open is False
    assert media.cleanup_calls.count("close_capture") >= 2
    assert runtime._background_tasks == set()
    leaked = [
        task.get_name()
        for task in asyncio.all_tasks()
        if task is not asyncio.current_task()
        and not task.done()
        and task.get_name().startswith("wake-runtime")
    ]
    assert leaked == []


@pytest.mark.parametrize("method_name", ("privacy", "cancel"))
@pytest.mark.asyncio
async def test_preempt_before_run_prevents_later_capture_open(method_name: str) -> None:
    media = _PendingOpenMedia()
    runtime = WakeRuntime(
        media=media,
        wake_detector=_WakeDetector(()),
        vad=_Vad(()),
        handoff=_Handoff(),
        wake_ack=_WakeAck(),
        safety=_Safety(),
        turn_id_factory=lambda: TURN_ID,
    )
    preempt = runtime.privacy if method_name == "privacy" else runtime.cancel

    await preempt()
    run_task = asyncio.create_task(runtime.run_until_idle(), name=f"test-run-after-{method_name}")
    with pytest.raises(WakeRuntimeError, match="^wake-runtime-rejected$"):
        await asyncio.wait_for(run_task, timeout=0.25)

    assert media.capture_opened == []
    assert media.open_started.is_set() is False
    assert media.capture_is_open is False


@pytest.mark.parametrize("method_name", ("privacy", "cancel"))
@pytest.mark.asyncio
async def test_preempt_wins_before_scheduled_run_opens_capture(method_name: str) -> None:
    media = _PendingOpenMedia()
    runtime = WakeRuntime(
        media=media,
        wake_detector=_WakeDetector(()),
        vad=_Vad(()),
        handoff=_Handoff(),
        wake_ack=_WakeAck(),
        safety=_Safety(),
        turn_id_factory=lambda: TURN_ID,
    )
    task = asyncio.create_task(runtime.run_until_idle(), name=f"test-scheduled-run-{method_name}")
    preempt = runtime.privacy if method_name == "privacy" else runtime.cancel

    await preempt()
    with pytest.raises(WakeRuntimeError, match="^wake-runtime-rejected$"):
        await asyncio.wait_for(task, timeout=0.25)

    assert media.capture_opened == []
    assert media.open_started.is_set() is False
    assert media.capture_is_open is False


@pytest.mark.asyncio
async def test_privacy_during_handoff_cancels_and_awaits_owned_handoff_task() -> None:
    media = _Media((WAKE_FRAME, TRAILING_FRAME, None))
    handoff = _BlockingHandoff()
    safety = _Safety()
    runtime = WakeRuntime(
        media=media,
        wake_detector=_WakeDetector((WakeFrameDecision(detected=True, score_micros=900_000),)),
        vad=_Vad(
            (
                *(VadResult(is_voice=True, started=True, ended=False) for _ in range(4)),
                VadResult(is_voice=False, started=False, ended=True),
            )
        ),
        handoff=handoff,
        wake_ack=_WakeAck(),
        safety=safety,
        turn_id_factory=lambda: TURN_ID,
    )
    task = asyncio.create_task(runtime.run_until_idle(), name="test-wake-runtime-handoff-privacy")
    await handoff.started.wait()

    await runtime.privacy()
    await task

    assert handoff.cancelled is True
    assert handoff.completed_after_cancel is False
    assert media.cleanup_calls.count("close_capture") == 1
    assert safety.calls == [TURN_ID]


@pytest.mark.asyncio
async def test_privacy_cleanup_revokes_trusted_handoff_gate_when_cancellation_is_suppressed() -> (
    None
):
    media = _Media((WAKE_FRAME, TRAILING_FRAME, None))
    handoff = _GateCheckingCancellationSuppressingHandoff()
    safety = _Safety()
    runtime = WakeRuntime(
        media=media,
        wake_detector=_WakeDetector((WakeFrameDecision(detected=True, score_micros=900_000),)),
        vad=_Vad(
            (
                *(VadResult(is_voice=True, started=True, ended=False) for _ in range(4)),
                VadResult(is_voice=False, started=False, ended=True),
            )
        ),
        handoff=handoff,
        wake_ack=_WakeAck(),
        safety=safety,
        turn_id_factory=lambda: TURN_ID,
    )
    task = asyncio.create_task(
        runtime.run_until_idle(),
        name="test-wake-runtime-hostile-handoff-privacy",
    )
    await handoff.started.wait()

    privacy_completed = False
    try:
        await asyncio.wait_for(runtime.privacy(), timeout=0.25)
        privacy_completed = True
        assert handoff.cancelled is True
        assert handoff.finished is False
        assert media.cleanup_calls == ["close_capture"]
        assert safety.calls == [TURN_ID]
    finally:
        handoff.release.set()
        if privacy_completed:
            await asyncio.wait_for(task, timeout=0.25)
        else:
            with suppress(asyncio.CancelledError, TimeoutError, WakeRuntimeError):
                await asyncio.wait_for(task, timeout=0.25)
    assert handoff.finished is True
    assert handoff.post_privacy_side_effects == []


@pytest.mark.asyncio
async def test_privacy_cleanup_attempts_safety_stop_when_capture_close_hangs() -> None:
    media = _HangingCloseMedia()
    safety = _Safety()
    runtime = WakeRuntime(
        media=media,
        wake_detector=_WakeDetector(()),
        vad=_Vad(()),
        handoff=_Handoff(),
        wake_ack=_WakeAck(),
        safety=safety,
        turn_id_factory=lambda: TURN_ID,
    )

    with pytest.raises(WakeRuntimeError, match="^wake-runtime-rejected$"):
        await asyncio.wait_for(runtime.privacy(), timeout=0.4)

    assert media.close_started.is_set()
    assert media.cleanup_calls == ["close_capture"]
    assert safety.calls == [None]
    media.release_close.set()
    await asyncio.sleep(0)


@pytest.mark.parametrize("method_name", ("privacy", "cancel"))
@pytest.mark.asyncio
async def test_cancelled_preempt_preserves_cancelled_error_after_cleanup_failure(
    method_name: str,
) -> None:
    media = _HangingFailedCloseMedia()
    safety = _Safety()
    runtime = WakeRuntime(
        media=media,
        wake_detector=_WakeDetector(()),
        vad=_Vad(()),
        handoff=_Handoff(),
        wake_ack=_WakeAck(),
        safety=safety,
        turn_id_factory=lambda: TURN_ID,
    )
    preempt = runtime.privacy if method_name == "privacy" else runtime.cancel
    task = asyncio.create_task(preempt(), name=f"test-cancelled-preempt-{method_name}")
    await media.close_started.wait()

    task.cancel()
    media.release_close.set()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert media.cleanup_calls == ["close_capture", "close_capture_released"]
    assert safety.calls == [None]


@pytest.mark.asyncio
async def test_runtime_cancellation_preserves_cancelled_error_after_cleanup() -> None:
    media = _QueueMedia()
    handoff = _Handoff()
    safety = _Safety()
    runtime = WakeRuntime(
        media=media,
        wake_detector=_WakeDetector((WakeFrameDecision(detected=False, score_micros=0),)),
        vad=_Vad(()),
        handoff=handoff,
        wake_ack=_WakeAck(),
        safety=safety,
        turn_id_factory=lambda: TURN_ID,
    )
    task = asyncio.create_task(runtime.run_until_idle(), name="test-wake-runtime-cancel")
    await media.waiting_for_read.wait()

    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert media.cleanup_calls == ["close_capture"]
    assert safety.calls == [None]


@pytest.mark.asyncio
async def test_runtime_cancellation_during_handoff_preserves_control_flow_and_cleans_up() -> None:
    media = _Media((WAKE_FRAME, TRAILING_FRAME, None))
    handoff = _BlockingHandoff()
    safety = _Safety()
    runtime = WakeRuntime(
        media=media,
        wake_detector=_WakeDetector((WakeFrameDecision(detected=True, score_micros=900_000),)),
        vad=_Vad(
            (
                *(VadResult(is_voice=True, started=True, ended=False) for _ in range(4)),
                VadResult(is_voice=False, started=False, ended=True),
            )
        ),
        handoff=handoff,
        wake_ack=_WakeAck(),
        safety=safety,
        turn_id_factory=lambda: TURN_ID,
    )
    task = asyncio.create_task(runtime.run_until_idle(), name="test-wake-runtime-handoff-cancel")
    await handoff.started.wait()

    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert handoff.cancelled is True
    assert media.cleanup_calls == ["close_capture"]
    assert safety.calls == [TURN_ID]


@pytest.mark.asyncio
async def test_cleanup_completes_all_safety_actions_before_reraising_control_flow() -> None:
    media = _Media((None,))
    safety = _Safety()
    media.close_capture_error = asyncio.CancelledError()

    with pytest.raises(asyncio.CancelledError):
        await WakeRuntime(
            media=media,
            wake_detector=_WakeDetector(()),
            vad=_Vad(()),
            handoff=_Handoff(),
            wake_ack=_WakeAck(),
            safety=safety,
        ).run_until_idle()

    assert media.cleanup_calls == []
    assert safety.calls == [None]


@pytest.mark.asyncio
async def test_cleanup_rejects_complete_safety_receipt_when_local_audio_clear_fails() -> None:
    media = _Media((None,))
    safety = _Safety()
    ring = _FailingClearRing()

    with pytest.raises(WakeRuntimeError, match="^wake-runtime-rejected$"):
        await WakeRuntime(
            media=media,
            wake_detector=_WakeDetector(()),
            vad=_Vad(()),
            handoff=_Handoff(),
            wake_ack=_WakeAck(),
            safety=safety,
            ring=ring,
        ).run_until_idle()

    assert ring.clear_calls >= 1
    assert media.cleanup_calls == ["close_capture"]
    assert safety.calls == [None]


@pytest.mark.asyncio
async def test_cleanup_failure_remains_failed_for_later_callers() -> None:
    media = _Media((None,))
    media.close_capture_error = RuntimeError("capture close failed")
    safety = _Safety()
    runtime = WakeRuntime(
        media=media,
        wake_detector=_WakeDetector(()),
        vad=_Vad(()),
        handoff=_Handoff(),
        wake_ack=_WakeAck(),
        safety=safety,
    )

    with pytest.raises(WakeRuntimeError, match="^wake-runtime-rejected$"):
        await runtime.run_until_idle()
    with pytest.raises(WakeRuntimeError, match="^wake-runtime-rejected$"):
        await runtime.privacy()

    assert safety.calls == [None]


@pytest.mark.parametrize("method_name", ("privacy", "cancel"))
@pytest.mark.asyncio
async def test_preempt_runs_cleanup_when_initial_coordinator_transition_fails(
    method_name: str,
) -> None:
    media = _QueueMedia()
    safety = _Safety()
    ring = _FailingClearRing()
    runtime = WakeRuntime(
        media=media,
        wake_detector=_WakeDetector((WakeFrameDecision(detected=True, score_micros=900_000),)),
        vad=_Vad(tuple(VadResult(is_voice=True, started=True, ended=False) for _ in range(4))),
        handoff=_Handoff(),
        wake_ack=_WakeAck(),
        safety=safety,
        ring=ring,
        turn_id_factory=lambda: TURN_ID,
    )
    task = asyncio.create_task(runtime.run_until_idle(), name=f"test-wake-runtime-{method_name}")
    await media.waiting_for_read.wait()
    media.push(WAKE_FRAME)
    await media.waiting_for_read.wait()
    preempt = runtime.privacy if method_name == "privacy" else runtime.cancel

    try:
        with pytest.raises(WakeRuntimeError, match="^wake-runtime-rejected$"):
            await preempt()

        assert ring.clear_calls >= 1
        assert media.cleanup_calls == ["close_capture"]
        assert safety.calls == [TURN_ID]
    finally:
        media.push(None)
        with suppress(asyncio.CancelledError, TimeoutError, WakeRuntimeError):
            await asyncio.wait_for(task, timeout=0.25)


@pytest.mark.asyncio
async def test_runtime_sanitizes_bad_frame_and_handoff_errors() -> None:
    for payload in (b"private prewake bytes", b"x" * (MAX_CAPTURE_CHUNK_BYTES + 2)):
        bad_frame_media = _Media((payload,))
        bad_frame_safety = _Safety()
        with pytest.raises(WakeRuntimeError, match="^wake-runtime-rejected$") as bad_frame:
            await WakeRuntime(
                media=bad_frame_media,
                wake_detector=_WakeDetector(()),
                vad=_Vad(()),
                handoff=_Handoff(),
                wake_ack=_WakeAck(),
                safety=bad_frame_safety,
            ).run_until_idle()
        assert "private" not in f"{bad_frame.value!s} {bad_frame.value!r}"
        assert "prewake" not in f"{bad_frame.value!s} {bad_frame.value!r}"
        assert bad_frame_media.cleanup_calls == ["close_capture"]
        assert bad_frame_safety.calls == [None]

    handoff_media = _Media((WAKE_FRAME, SPEECH_FRAME, None))
    handoff_safety = _Safety()
    private_error = RuntimeError("private transcript bytes")
    with pytest.raises(WakeRuntimeError, match="^wake-runtime-rejected$") as handoff_error:
        await WakeRuntime(
            media=handoff_media,
            wake_detector=_WakeDetector((WakeFrameDecision(detected=True, score_micros=900_000),)),
            vad=_Vad(
                (
                    *(VadResult(is_voice=True, started=True, ended=False) for _ in range(4)),
                    VadResult(is_voice=False, started=False, ended=True),
                )
            ),
            handoff=_Handoff(error=private_error),
            wake_ack=_WakeAck(),
            safety=handoff_safety,
            turn_id_factory=lambda: TURN_ID,
        ).run_until_idle()
    assert "private" not in f"{handoff_error.value!s} {handoff_error.value!r}"
    assert "transcript" not in f"{handoff_error.value!s} {handoff_error.value!r}"
    assert handoff_media.cleanup_calls == ["close_capture"]
    assert handoff_safety.calls == [TURN_ID]


def test_post_wake_turn_rejects_trailing_wav_payload_bytes() -> None:
    admission = WakeHandoffAdmission(turn_id=TURN_ID, generation=1)
    with pytest.raises(WakeRuntimeError, match="^wake-runtime-rejected$"):
        PostWakeTurn(
            turn_id=TURN_ID,
            wav_bytes=_pcm16_mono_wav(SPEECH_FRAME) + b"not-audio",
            handoff_generation=admission.generation,
            admission=admission,
        )


@pytest.mark.asyncio
async def test_production_stdio_handoff_uses_nonblocking_deadline_without_worker_thread(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    read_fd, write_fd = os.pipe()
    worker_threads: list[str] = []

    async def forbidden_to_thread(*args: object, **kwargs: object) -> object:
        del args, kwargs
        worker_threads.append("to_thread")
        raise RuntimeError("worker-thread write path retained audio")

    try:
        _fill_nonblocking_fd(write_fd)
        monkeypatch.setattr(cast(Any, wake_bootstrap).asyncio, "to_thread", forbidden_to_thread)
        handoff = wake_bootstrap._ProductionStdioWakeTurnHandoff(
            stdout_fd=write_fd,
            send_timeout_seconds=0.01,
        )

        with pytest.raises(WakeRuntimeError, match="^wake-runtime-rejected$"):
            await handoff.handle_turn(_post_wake_turn())
    finally:
        os.close(read_fd)
        os.close(write_fd)

    assert worker_threads == []


def test_wake_runtime_rejects_nonfinite_or_unbounded_handoff_timeout() -> None:
    media = _Media(())
    for timeout in (math.inf, math.nan, 0.0, 1_000_000.0):
        with pytest.raises(ValueError, match="^wake-runtime-handoff-timeout$"):
            WakeRuntime(
                media=media,
                wake_detector=_WakeDetector(()),
                vad=_Vad(()),
                handoff=_Handoff(),
                wake_ack=_WakeAck(),
                safety=_Safety(),
                handoff_timeout_seconds=timeout,
            )


def test_wake_runtime_rejects_nonfinite_or_unbounded_wake_ack_timeout() -> None:
    media = _Media(())
    for timeout in (math.inf, math.nan, 0.0, 0.5001, 1.0):
        with pytest.raises(ValueError, match="^wake-runtime-wake-ack-timeout$"):
            WakeRuntime(
                media=media,
                wake_detector=_WakeDetector(()),
                vad=_Vad(()),
                handoff=_Handoff(),
                wake_ack=_WakeAck(),
                safety=_Safety(),
                wake_ack_timeout_seconds=timeout,
            )


def test_default_production_wake_runtime_factory_fails_closed() -> None:
    with pytest.raises(WakeRuntimeError, match="^wake-runtime-rejected$"):
        build_production_wake_runtime()


def test_production_factory_rejects_caller_self_attested_commissioned_flag() -> None:
    with pytest.raises(WakeRuntimeError, match="^wake-runtime-rejected$"):
        build_production_wake_runtime(
            media=_Media(()),
            wake_inference=_WakeInference(),
            vad_inference=_VadInference(),
            handoff=_Handoff(),
            commissioned=True,
        )


def test_production_factory_builds_runtime_from_trusted_installed_state(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    media = _Media(())
    sdk = _ProductionSdkAdapter(media)
    state_reader = _StateReader()
    sdk_calls: list[object] = []

    monkeypatch.setattr(
        wake_bootstrap,
        "load_verified_local_inference_capabilities",
        _trusted_capabilities,
    )
    monkeypatch.setattr(wake_bootstrap, "ActiveReachyPttStateReader", lambda: state_reader)

    def sdk_factory(*, expected_runtime: object) -> object:
        sdk_calls.append(expected_runtime)
        return sdk

    monkeypatch.setattr(
        wake_bootstrap,
        "build_production_reachy_local_sdk_adapter",
        sdk_factory,
    )

    runtime = build_production_wake_runtime(invocation=_wake_invocation())

    assert isinstance(runtime, WakeRuntime)
    assert state_reader.calls == 1
    assert sdk_calls == [_Deployment.runtime]
    assert sdk.qualified_for_wake == 1
    assert media.capture_opened == []


def test_production_wake_handoff_binds_active_deployment_generation_for_core_receiver(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    read_fd, write_fd = os.pipe()
    media = _Media((PRE_WAKE_FRAME, WAKE_FRAME, SPEECH_FRAME, TRAILING_FRAME, None))
    sdk = _ProductionSdkAdapter(media)
    state_reader = _StateReader()
    original_handoff = wake_bootstrap._ProductionStdioWakeTurnHandoff

    monkeypatch.setattr(
        wake_bootstrap,
        "load_verified_local_inference_capabilities",
        _trusted_capabilities,
    )
    monkeypatch.setattr(wake_bootstrap, "ActiveReachyPttStateReader", lambda: state_reader)
    monkeypatch.setattr(
        wake_bootstrap,
        "build_production_reachy_local_sdk_adapter",
        lambda *, expected_runtime: sdk,
    )
    monkeypatch.setattr(
        wake_bootstrap,
        "WakeDetector",
        lambda *_args, **_kwargs: _WakeDetector(
            (
                WakeFrameDecision(detected=False, score_micros=100_000),
                WakeFrameDecision(detected=True, score_micros=900_000),
            )
        ),
    )
    monkeypatch.setattr(
        wake_bootstrap,
        "VoiceActivityDetector",
        lambda *_args, **_kwargs: _Vad(
            (
                *(
                    VadResult(is_voice=True, started=True, ended=False)
                    for _ in range(_vad_windows_after_wake_frames(2))
                ),
                VadResult(is_voice=False, started=False, ended=True),
            )
        ),
    )
    monkeypatch.setattr(
        wake_bootstrap,
        "StopDetector",
        lambda *_args, **_kwargs: _WakeDetector(
            tuple(WakeFrameDecision(detected=False, score_micros=100_000) for _ in range(3))
        ),
    )
    monkeypatch.setattr(
        wake_bootstrap,
        "_ProductionStdioWakeTurnHandoff",
        lambda: original_handoff(stdout_fd=write_fd),
    )

    try:
        runtime = build_production_wake_runtime(invocation=_wake_invocation())
        asyncio.run(runtime.run_until_idle())
        os.close(write_fd)
        write_fd = -1
        frame = os.read(read_fd, 1024 * 1024)
    finally:
        if write_fd >= 0:
            os.close(write_fd)
        os.close(read_fd)

    payload = decode_wake_handoff_frame(frame)
    pcm = decode_post_wake_pcm16_mono_wav(payload.wav_bytes())

    assert payload.handoff_generation == _Deployment.state_generation
    assert type(payload.turn_id) is UUID
    assert pcm == WAKE_FRAME + SPEECH_FRAME
    assert PRE_WAKE_FRAME not in pcm


def test_production_factory_rejects_private_binding_generation_drift_before_sdk(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sdk_calls: list[str] = []

    def forbidden_sdk_factory(*, expected_runtime: object) -> object:
        del expected_runtime
        sdk_calls.append("sdk")
        raise AssertionError("wake must bind dispatcher generation before SDK construction")

    monkeypatch.setattr(
        wake_bootstrap,
        "load_verified_local_inference_capabilities",
        _trusted_capabilities,
    )
    monkeypatch.setattr(wake_bootstrap, "ActiveReachyPttStateReader", lambda: _StateReader())
    monkeypatch.setattr(
        wake_bootstrap,
        "build_production_reachy_local_sdk_adapter",
        forbidden_sdk_factory,
    )

    with pytest.raises(WakeRuntimeError, match="^wake-runtime-rejected$"):
        build_production_wake_runtime(
            invocation=_wake_invocation(state_generation=_Deployment.state_generation + 1)
        )

    assert sdk_calls == []


def test_production_factory_rejects_terminal_toggle_deployment_before_sdk_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sdk_calls: list[str] = []

    def forbidden_sdk_factory(*, expected_runtime: object) -> object:
        del expected_runtime
        sdk_calls.append("sdk")
        raise AssertionError("wake must not fall back to terminal-toggle SDK construction")

    monkeypatch.setattr(
        wake_bootstrap,
        "load_verified_local_inference_capabilities",
        _trusted_capabilities,
    )
    monkeypatch.setattr(
        wake_bootstrap,
        "ActiveReachyPttStateReader",
        lambda: _StateReader(_Deployment.build(input_mode=PttInputMode.CORE_TERMINAL_TOGGLE)),
    )
    monkeypatch.setattr(
        wake_bootstrap,
        "build_production_reachy_local_sdk_adapter",
        forbidden_sdk_factory,
    )

    with pytest.raises(WakeRuntimeError, match="^wake-runtime-rejected$"):
        build_production_wake_runtime(invocation=_wake_invocation())

    assert sdk_calls == []


def test_production_factory_redacts_private_installed_state_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def private_failure() -> object:
        raise RuntimeError("private manifest path /secret/model.json")

    monkeypatch.setattr(
        wake_bootstrap,
        "load_verified_local_inference_capabilities",
        private_failure,
    )

    with pytest.raises(WakeRuntimeError, match="^wake-runtime-rejected$") as raised:
        build_production_wake_runtime(invocation=_wake_invocation())

    rendered = f"{raised.value!s} {raised.value!r}"
    assert "private" not in rendered
    assert "secret" not in rendered
    assert raised.value.__cause__ is None
