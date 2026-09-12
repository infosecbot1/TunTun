from __future__ import annotations

import asyncio
from collections.abc import Awaitable
from contextlib import suppress
from typing import Literal
from uuid import UUID

import pytest
from tuntun_contracts.poc.framing import (
    MAX_FEED_BYTES,
    ControlFrame,
    ControlKind,
    FrameDecoder,
    PcmFrame,
    PttSessionOutcome,
    WireFrame,
)
from tuntun_contracts.poc.wake_handoff import (
    encode_post_wake_pcm16_mono_wav,
    encode_wake_handoff_frame,
)
from tuntun_contracts.speech import AudioFormat, AuthorizedTranscriptionRequest
from tuntun_core.adapters.poc.fake_voice import (
    FakeVoiceRuntime,
    FakeVoiceScript,
    fake_voice_pipeline,
)
from tuntun_core.services.poc.ports import CapturedTurnError, PttSendCommit
from tuntun_core.services.poc.wake_handoff import captured_turn_from_wake_handoff_frame
from tuntun_core.services.poc.wake_playback_supervisor import CoreWakePlaybackSupervisor
from tuntun_edge.bootstrap.ptt import (
    AsyncioCleanupTaskSpawner,
    OwnedAudioBuffer,
    ProductionMonotonicClock,
)
from tuntun_edge.poc.reachy_wake_playback import ReachyWakePlaybackSession

TURN_ID = UUID("72000000-0000-4000-8000-abcdef000001")
HANDOFF_GENERATION = 17
CAPTURE_PCM = b"\x11\x00\x22\x00\x33\x00\x44\x00"


class _DuplexWire:
    def __init__(self) -> None:
        self.core_to_edge: asyncio.Queue[bytes] = asyncio.Queue()
        self.edge_to_core: asyncio.Queue[bytes] = asyncio.Queue()
        self.core_frames: list[bytes] = []
        self.edge_frames: list[bytes] = []
        self.core_closed = False
        self.edge_closed = False


class _CoreBridge:
    def __init__(self, wire: _DuplexWire) -> None:
        self._wire = wire

    async def receive(self, max_bytes: int) -> bytes:
        assert max_bytes == MAX_FEED_BYTES
        return await self._wire.edge_to_core.get()

    async def send(self, frame: bytes, *, priority: bool) -> PttSendCommit:
        del priority
        if self._wire.core_closed:
            return PttSendCommit.UNCOMMITTED
        self._wire.core_frames.append(frame)
        await self._wire.core_to_edge.put(frame)
        return PttSendCommit.COMMITTED

    def close(self) -> Awaitable[None]:
        first_close = not self._wire.core_closed
        self._wire.core_closed = True

        async def settle() -> None:
            if first_close:
                await self._wire.core_to_edge.put(b"")

        return settle()


class _EdgeTransport:
    def __init__(self, wire: _DuplexWire) -> None:
        self._wire = wire

    async def receive(self, max_bytes: int) -> bytes:
        assert max_bytes == MAX_FEED_BYTES
        return await self._wire.core_to_edge.get()

    async def send(self, frame: bytes) -> None:
        if self._wire.edge_closed:
            raise RuntimeError("test duplex is closed")
        self._wire.edge_frames.append(frame)
        await self._wire.edge_to_core.put(frame)

    async def close(self) -> None:
        if not self._wire.edge_closed:
            self._wire.edge_closed = True
            await self._wire.edge_to_core.put(b"")


class _PlaybackOnlyMedia:
    def __init__(self) -> None:
        self.capture_calls: list[str] = []
        self.playback_calls: list[str] = []
        self.writes: list[bytes] = []

    async def open_capture(self, *, output_format: AudioFormat, max_frame_bytes: int) -> None:
        del output_format, max_frame_bytes
        self.capture_calls.append("open_capture")
        raise AssertionError("wake playback must not open capture")

    async def read_capture(self) -> bytes | None:
        self.capture_calls.append("read_capture")
        raise AssertionError("wake playback must not read capture")

    async def close_capture(self) -> bool:
        self.capture_calls.append("close_capture")
        raise AssertionError("wake playback must not close capture")

    async def open_playback(self, *, input_format: AudioFormat) -> None:
        self.playback_calls.append(f"open:{input_format.sample_rate_hz}")

    async def write_playback(self, pcm: bytes) -> None:
        self.playback_calls.append("write")
        self.writes.append(pcm)

    async def close_playback(self) -> bool:
        self.playback_calls.append("close")
        return True

    async def stop_recording(self) -> bool:
        self.capture_calls.append("stop_recording")
        raise AssertionError("wake playback must not stop an unopened capture")

    async def stop_playback(self) -> bool:
        self.playback_calls.append("stop")
        return True

    async def stop_motion(self) -> bool:
        self.playback_calls.append("stop_motion")
        return True

    async def disable_audio_reactive(self) -> bool:
        self.playback_calls.append("disable_audio_reactive")
        return True


def _decode_stream(chunks: list[bytes]) -> list[WireFrame]:
    decoder = FrameDecoder()
    frames: list[WireFrame] = []
    for chunk in chunks:
        frames.extend(decoder.feed(chunk))
    decoder.finish()
    return frames


@pytest.mark.asyncio
async def test_fake_wake_handoff_runs_one_capture_through_real_core_edge_playback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    authorized_pcm: list[bytes] = []
    original_authorize_transcription = FakeVoiceRuntime.authorize_transcription

    async def record_authorized_capture(
        runtime: FakeVoiceRuntime,
        *,
        turn_id: UUID,
        audio_format: AudioFormat,
        pcm: memoryview,
        duration_ms: int,
        language_hints: tuple[Literal["en", "hi"], ...],
    ) -> AuthorizedTranscriptionRequest:
        authorized_pcm.append(bytes(pcm))
        return await original_authorize_transcription(
            runtime,
            turn_id=turn_id,
            audio_format=audio_format,
            pcm=pcm,
            duration_ms=duration_ms,
            language_hints=language_hints,
        )

    monkeypatch.setattr(
        FakeVoiceRuntime,
        "authorize_transcription",
        record_authorized_capture,
    )
    handoff = encode_wake_handoff_frame(
        turn_id=TURN_ID,
        handoff_generation=HANDOFF_GENERATION,
        wav_bytes=encode_post_wake_pcm16_mono_wav(CAPTURE_PCM),
    )
    captured = captured_turn_from_wake_handoff_frame(
        handoff,
        expected_handoff_generation=HANDOFF_GENERATION,
    )
    wire = _DuplexWire()
    media = _PlaybackOnlyMedia()
    playback_buffer = OwnedAudioBuffer()
    clock = ProductionMonotonicClock()
    provider_events: list[str] = []
    pipeline, provider_cancellation = fake_voice_pipeline(
        FakeVoiceScript(),
        events=provider_events,
        clock=clock,
    )
    edge_session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=_EdgeTransport(wire),
        playback_buffer=playback_buffer,
        clock=clock,
        task_spawner=AsyncioCleanupTaskSpawner(),
    )
    core_supervisor = CoreWakePlaybackSupervisor(
        bridge=_CoreBridge(wire),
        pipeline=pipeline,
        provider_cancellation=provider_cancellation,
        clock=clock,
    )
    baseline_tasks = set(asyncio.all_tasks())
    edge_task = asyncio.create_task(edge_session.run(), name="test-real-edge-wake-playback")
    try:
        core_outcome = await asyncio.wait_for(core_supervisor.run(captured), timeout=3.0)
        edge_outcome = await asyncio.wait_for(edge_task, timeout=3.0)
    finally:
        if not edge_task.done():
            edge_task.cancel()
            with suppress(asyncio.CancelledError):
                await edge_task

    assert core_outcome is PttSessionOutcome.COMPLETED
    assert edge_outcome is PttSessionOutcome.COMPLETED
    assert edge_session.final_safety_receipt is not None
    assert edge_session.final_safety_receipt.is_complete()
    assert wire.core_closed is True
    assert wire.edge_closed is True
    assert media.capture_calls == []
    assert authorized_pcm == [CAPTURE_PCM]
    assert media.writes and all(chunk and len(chunk) % 2 == 0 for chunk in media.writes)
    assert playback_buffer.is_empty()
    for event in (
        "authorize.stt",
        "stt",
        "authorize.reasoning",
        "llm",
        "authorize.synthesis",
        "tts",
    ):
        assert provider_events.count(event) == 1

    core_frames = _decode_stream(wire.core_frames)
    edge_frames = _decode_stream(wire.edge_frames)
    core_controls = [frame.control.kind for frame in core_frames if isinstance(frame, ControlFrame)]
    edge_controls = [frame.control.kind for frame in edge_frames if isinstance(frame, ControlFrame)]
    assert core_controls == [
        ControlKind.SESSION_OPEN,
        ControlKind.PLAYBACK_START,
        ControlKind.PLAYBACK_END,
        ControlKind.SAFETY_ACK,
    ]
    assert edge_controls == [ControlKind.SESSION_READY, ControlKind.SAFETY_RECEIPT]
    assert any(isinstance(frame, PcmFrame) for frame in core_frames)
    assert not any(isinstance(frame, PcmFrame) for frame in edge_frames)
    assert not {
        ControlKind.PTT_START,
        ControlKind.PTT_SUBMIT,
        ControlKind.CAPTURE_START,
        ControlKind.CAPTURE_END,
        ControlKind.HEARTBEAT,
    }.intersection(core_controls + edge_controls)
    with pytest.raises(CapturedTurnError):
        captured.claim_pcm()

    await asyncio.sleep(0)
    owned_prefixes = (
        "core-wake-playback",
        "reachy-wake",
        "test-real-edge-wake-playback",
        "voice-turn-",
    )
    leaked = {
        task.get_name()
        for task in asyncio.all_tasks()
        if task not in baseline_tasks
        and not task.done()
        and task.get_name().startswith(owned_prefixes)
    }
    assert leaked == set()
