from __future__ import annotations

import asyncio
import gc
from collections.abc import Coroutine
from typing import Any
from uuid import UUID

import pytest
import tuntun_edge.poc.reachy_wake_playback as wake_playback_module
from tuntun_contracts.poc.framing import (
    MAX_FEED_BYTES,
    TRANSPORT_AUDIO_FORMAT,
    ControlFrame,
    ControlKind,
    ErrorPayload,
    FrameDecoder,
    PcmFrame,
    PttControl,
    PttErrorReason,
    PttInputMode,
    PttSafetyReceipt,
    PttSessionOutcome,
    PttStopSource,
    SafetyPayload,
    StreamDirection,
    WakePlaybackDuplexGuard,
    encode_control_frame,
    encode_pcm_frame,
)
from tuntun_contracts.speech import AudioFormat
from tuntun_edge.poc.reachy_wake_playback import ReachyWakePlaybackSession

TURN_ID = UUID("12345678-1234-5678-1234-567812345678")


class _FatalProbe(BaseException):
    pass


class FakeClock:
    def __init__(self) -> None:
        self.value = 10.0
        self.deadlines: list[float] = []
        self._waiters: list[tuple[float, asyncio.Event]] = []

    def now(self) -> float:
        return self.value

    async def sleep_until(self, deadline: float) -> None:
        self.deadlines.append(deadline)
        if self.value >= deadline:
            return
        event = asyncio.Event()
        self._waiters.append((deadline, event))
        await event.wait()

    def advance_to(self, value: float) -> None:
        self.value = value
        for deadline, event in self._waiters:
            if value >= deadline:
                event.set()


class FakeBuffer:
    def __init__(self, initial: bytes = b"stale") -> None:
        self.data = bytearray(initial)
        self.clear_calls = 0

    def append(self, data: bytes) -> None:
        self.data.extend(data)

    def take(self, max_bytes: int) -> bytes:
        chunk = bytes(self.data[:max_bytes])
        del self.data[:max_bytes]
        return chunk

    def clear(self) -> bool:
        self.clear_calls += 1
        self.data.clear()
        return True

    def is_empty(self) -> bool:
        return not self.data


class FakeTaskSpawner:
    def __init__(self) -> None:
        self.names: list[str] = []

    def start(
        self,
        operation: Coroutine[Any, Any, bool],
        *,
        name: str,
    ) -> asyncio.Task[bool]:
        self.names.append(name)
        return asyncio.create_task(operation, name=name)


class CaptureForbiddenMedia:
    def __init__(self) -> None:
        self.events: list[str] = []
        self.writes: list[bytes] = []
        self.playback_opened = asyncio.Event()

    async def open_capture(
        self,
        *,
        output_format: AudioFormat,
        max_frame_bytes: int,
    ) -> None:
        raise AssertionError("wake playback must not open capture")

    async def read_capture(self) -> bytes | None:
        raise AssertionError("wake playback must not read capture")

    async def close_capture(self) -> bool:
        raise AssertionError("wake playback must not close capture")

    async def open_playback(self, *, input_format: AudioFormat) -> None:
        assert input_format == TRANSPORT_AUDIO_FORMAT
        self.events.append("open_playback")
        self.playback_opened.set()

    async def write_playback(self, pcm: bytes) -> None:
        self.events.append(f"write_playback:{len(pcm)}")
        self.writes.append(pcm)

    async def close_playback(self) -> bool:
        self.events.append("close_playback")
        return True

    async def stop_recording(self) -> bool:
        raise AssertionError("wake playback must not stop capture recording")

    async def stop_playback(self) -> bool:
        self.events.append("stop_playback")
        return True

    async def stop_motion(self) -> bool:
        self.events.append("stop_motion")
        return True

    async def disable_audio_reactive(self) -> bool:
        self.events.append("disable_audio_reactive")
        return True


class FailingPlaybackMedia(CaptureForbiddenMedia):
    def __init__(self, stage: str) -> None:
        super().__init__()
        self.stage = stage

    async def open_playback(self, *, input_format: AudioFormat) -> None:
        self.events.append("open_playback")
        self.playback_opened.set()
        if self.stage == "open":
            raise OSError("injected playback failure")

    async def write_playback(self, pcm: bytes) -> None:
        self.events.append(f"write_playback:{len(pcm)}")
        if self.stage == "write":
            raise OSError("injected playback failure")
        self.writes.append(pcm)

    async def close_playback(self) -> bool:
        self.events.append("close_playback")
        if self.stage == "close":
            raise OSError("injected playback failure")
        return True


class CleanupFailureMedia(CaptureForbiddenMedia):
    def __init__(self, operation: str, failure: str) -> None:
        super().__init__()
        self.operation = operation
        self.failure = failure

    async def _cleanup_result(self, name: str) -> bool:
        self.events.append(f"stop_{name}" if name in {"playback", "motion"} else name)
        if self.operation != name:
            return True
        if self.failure == "false":
            return False
        if self.failure == "raise":
            raise OSError("injected cleanup failure")
        await asyncio.Event().wait()
        raise AssertionError("unreachable cleanup hang returned")

    async def stop_playback(self) -> bool:
        return await self._cleanup_result("playback")

    async def stop_motion(self) -> bool:
        return await self._cleanup_result("motion")

    async def disable_audio_reactive(self) -> bool:
        return await self._cleanup_result("audio_reactive")


class HangingClosePlaybackMedia(CaptureForbiddenMedia):
    async def close_playback(self) -> bool:
        self.events.append("close_playback")
        await asyncio.Event().wait()
        raise AssertionError("unreachable hanging close returned")


class CancellationResistantClosePlaybackMedia(CaptureForbiddenMedia):
    def __init__(self) -> None:
        super().__init__()
        self.cancel_seen = asyncio.Event()
        self.release_close = asyncio.Event()
        self.close_finished = asyncio.Event()

    async def close_playback(self) -> bool:
        self.events.append("close_playback")
        try:
            while not self.release_close.is_set():
                try:
                    await self.release_close.wait()
                except asyncio.CancelledError:
                    self.cancel_seen.set()
        finally:
            self.close_finished.set()
        return True


class CleanupCoroutineTrackingMedia(CaptureForbiddenMedia):
    def __init__(self) -> None:
        super().__init__()
        self.closed_cleanup_coroutines: list[str] = []

    async def _tracked_cleanup(self, name: str) -> bool:
        try:
            await asyncio.sleep(0)
            return True
        finally:
            self.closed_cleanup_coroutines.append(name)

    async def stop_playback(self) -> bool:
        return await self._tracked_cleanup("playback")

    async def stop_motion(self) -> bool:
        return await self._tracked_cleanup("motion")

    async def disable_audio_reactive(self) -> bool:
        return await self._tracked_cleanup("audio_reactive")


class CancellationResistantCleanupMedia(CaptureForbiddenMedia):
    def __init__(self, operation: str) -> None:
        super().__init__()
        self.operation = operation
        self.cancel_seen = asyncio.Event()
        self.release_cleanup = asyncio.Event()
        self.cleanup_finished = asyncio.Event()

    async def _cleanup_result(self, name: str) -> bool:
        self.events.append(f"stop_{name}" if name in {"playback", "motion"} else name)
        if self.operation != name:
            return True
        try:
            while not self.release_cleanup.is_set():
                try:
                    await self.release_cleanup.wait()
                except asyncio.CancelledError:
                    self.cancel_seen.set()
        finally:
            self.cleanup_finished.set()
        return True

    async def stop_playback(self) -> bool:
        return await self._cleanup_result("playback")

    async def stop_motion(self) -> bool:
        return await self._cleanup_result("motion")

    async def disable_audio_reactive(self) -> bool:
        return await self._cleanup_result("audio_reactive")


class FatalCleanupMedia(CaptureForbiddenMedia):
    def __init__(self, fatal: BaseException) -> None:
        super().__init__()
        self.fatal = fatal

    async def stop_playback(self) -> bool:
        self.events.append("stop_playback")
        raise self.fatal


class FatalClosePlaybackMedia(CaptureForbiddenMedia):
    def __init__(self, fatal: BaseException) -> None:
        super().__init__()
        self.fatal = fatal

    async def close_playback(self) -> bool:
        self.events.append("close_playback")
        raise self.fatal


class FatalPlaybackMedia(CaptureForbiddenMedia):
    def __init__(self, stage: str, fatal: BaseException) -> None:
        super().__init__()
        self.stage = stage
        self.fatal = fatal

    async def open_playback(self, *, input_format: AudioFormat) -> None:
        assert input_format == TRANSPORT_AUDIO_FORMAT
        self.events.append("open_playback")
        self.playback_opened.set()
        if self.stage == "open":
            raise self.fatal

    async def write_playback(self, pcm: bytes) -> None:
        self.events.append(f"write_playback:{len(pcm)}")
        if self.stage == "write":
            raise self.fatal
        self.writes.append(pcm)


class HappyWakeTransport:
    def __init__(self, playback_pcm: bytes) -> None:
        self.inbound: asyncio.Queue[bytes] = asyncio.Queue()
        self.edge_decoder = FrameDecoder()
        self.edge_frames: list[ControlFrame | PcmFrame] = []
        self.sent: list[bytes] = []
        self.closed = False
        self.core_sequence = 0
        self._playback_pcm = playback_pcm
        self._queue_control(PttControl.session_open(TURN_ID, PttInputMode.REACHY_LOCAL))

    def _encoded_control(self, control: PttControl) -> bytes:
        encoded = encode_control_frame(sequence=self.core_sequence, control=control)
        self.core_sequence += 1
        return encoded

    def _queue_control(self, control: PttControl) -> None:
        self.inbound.put_nowait(self._encoded_control(control))

    async def receive(self, max_bytes: int) -> bytes:
        assert max_bytes == MAX_FEED_BYTES
        return await self.inbound.get()

    async def send(self, frame: bytes) -> None:
        self.sent.append(frame)
        decoded = self.edge_decoder.feed(frame)
        assert len(decoded) == 1
        item = decoded[0]
        self.edge_frames.append(item)
        if not isinstance(item, ControlFrame):
            return
        if item.control.kind is ControlKind.SESSION_READY:
            playback = self._encoded_control(
                PttControl.playback_start(TURN_ID, TRANSPORT_AUDIO_FORMAT)
            )
            playback += encode_pcm_frame(
                turn_id=TURN_ID,
                sequence=self.core_sequence,
                pcm=self._playback_pcm,
            )
            self.core_sequence += 1
            playback += self._encoded_control(PttControl.playback_end(TURN_ID))
            self.inbound.put_nowait(playback)
        elif item.control.kind is ControlKind.SAFETY_RECEIPT:
            self._queue_control(PttControl.safety_ack(TURN_ID, accepted=True))

    async def close(self) -> None:
        self.closed = True
        self.inbound.put_nowait(b"")


class ReceiptAckWakeTransport(HappyWakeTransport):
    def __init__(self, playback_pcm: bytes, *, accepted: bool | None) -> None:
        super().__init__(playback_pcm)
        self.accepted = accepted
        self.receipt_sent = asyncio.Event()

    async def send(self, frame: bytes) -> None:
        self.sent.append(frame)
        decoded = self.edge_decoder.feed(frame)
        assert len(decoded) == 1
        item = decoded[0]
        self.edge_frames.append(item)
        if not isinstance(item, ControlFrame):
            return
        if item.control.kind is ControlKind.SESSION_READY:
            playback = self._encoded_control(
                PttControl.playback_start(TURN_ID, TRANSPORT_AUDIO_FORMAT)
            )
            playback += encode_pcm_frame(
                turn_id=TURN_ID,
                sequence=self.core_sequence,
                pcm=self._playback_pcm,
            )
            self.core_sequence += 1
            playback += self._encoded_control(PttControl.playback_end(TURN_ID))
            self.inbound.put_nowait(playback)
        elif item.control.kind is ControlKind.SAFETY_RECEIPT:
            self.receipt_sent.set()
            if self.accepted is not None:
                self._queue_control(PttControl.safety_ack(TURN_ID, accepted=self.accepted))


class ReceiptMirroringWakeTransport(ReceiptAckWakeTransport):
    def __init__(self, playback_pcm: bytes) -> None:
        super().__init__(playback_pcm, accepted=None)

    async def send(self, frame: bytes) -> None:
        self.sent.append(frame)
        decoded = self.edge_decoder.feed(frame)
        assert len(decoded) == 1
        item = decoded[0]
        self.edge_frames.append(item)
        if not isinstance(item, ControlFrame):
            return
        if item.control.kind is ControlKind.SESSION_READY:
            playback = self._encoded_control(
                PttControl.playback_start(TURN_ID, TRANSPORT_AUDIO_FORMAT)
            )
            playback += encode_pcm_frame(
                turn_id=TURN_ID,
                sequence=self.core_sequence,
                pcm=self._playback_pcm,
            )
            self.core_sequence += 1
            playback += self._encoded_control(PttControl.playback_end(TURN_ID))
            self.inbound.put_nowait(playback)
        elif item.control.kind is ControlKind.SAFETY_RECEIPT:
            assert isinstance(item.control.payload, SafetyPayload)
            self.receipt_sent.set()
            self._queue_control(
                PttControl.safety_ack(
                    TURN_ID,
                    accepted=item.control.payload.receipt.is_complete(),
                )
            )


class EofBeforeOpenTransport(ReceiptAckWakeTransport):
    def __init__(self) -> None:
        super().__init__(b"\x00\x00", accepted=True)
        while not self.inbound.empty():
            self.inbound.get_nowait()

    async def receive(self, max_bytes: int) -> bytes:
        assert max_bytes == MAX_FEED_BYTES
        return b""

    async def send(self, frame: bytes) -> None:
        self.sent.append(frame)
        decoded = self.edge_decoder.feed(frame)
        assert len(decoded) == 1
        item = decoded[0]
        self.edge_frames.append(item)
        if isinstance(item, ControlFrame) and item.control.kind is ControlKind.SAFETY_RECEIPT:
            self.receipt_sent.set()
            self._queue_control(PttControl.safety_ack(TURN_ID, accepted=True))


class MaliciousControlTransport(HappyWakeTransport):
    def __init__(self, control: PttControl) -> None:
        super().__init__(b"\x00\x00")
        self._control = control

    async def send(self, frame: bytes) -> None:
        self.sent.append(frame)
        decoded = self.edge_decoder.feed(frame)
        assert len(decoded) == 1
        item = decoded[0]
        self.edge_frames.append(item)
        if not isinstance(item, ControlFrame):
            return
        if item.control.kind is ControlKind.SESSION_READY:
            self._queue_control(self._control)


class ProviderDelayTransport(HappyWakeTransport):
    def __init__(self) -> None:
        super().__init__(b"\x00\x00")
        self.ready_sent = asyncio.Event()
        self.stop_sent = asyncio.Event()
        self.receipt_sent = asyncio.Event()

    async def send(self, frame: bytes) -> None:
        self.sent.append(frame)
        decoded = self.edge_decoder.feed(frame)
        assert len(decoded) == 1
        item = decoded[0]
        self.edge_frames.append(item)
        if not isinstance(item, ControlFrame):
            return
        if item.control.kind is ControlKind.SESSION_READY:
            self.ready_sent.set()
        elif item.control.kind is ControlKind.STOP:
            self.stop_sent.set()
        elif item.control.kind is ControlKind.SAFETY_RECEIPT:
            self.receipt_sent.set()
            self._queue_control(PttControl.safety_ack(TURN_ID, accepted=True))

    def queue_late_playback_start(self) -> None:
        self._queue_control(PttControl.playback_start(TURN_ID, TRANSPORT_AUDIO_FORMAT))


class CancelAwareProviderDelayTransport(ProviderDelayTransport):
    def __init__(self) -> None:
        super().__init__()
        self.cancel_sent = asyncio.Event()

    async def send(self, frame: bytes) -> None:
        self.sent.append(frame)
        decoded = self.edge_decoder.feed(frame)
        assert len(decoded) == 1
        item = decoded[0]
        self.edge_frames.append(item)
        if not isinstance(item, ControlFrame):
            return
        if item.control.kind is ControlKind.SESSION_READY:
            self.ready_sent.set()
        elif item.control.kind is ControlKind.CANCEL:
            self.cancel_sent.set()
        elif item.control.kind is ControlKind.SAFETY_RECEIPT:
            self.receipt_sent.set()
            self._queue_control(PttControl.safety_ack(TURN_ID, accepted=True))


class StopDuringPlaybackTransport(ProviderDelayTransport):
    def __init__(self) -> None:
        super().__init__()
        self._late_pcm = b"\x03\x00\x04\x00"

    async def send(self, frame: bytes) -> None:
        self.sent.append(frame)
        decoded = self.edge_decoder.feed(frame)
        assert len(decoded) == 1
        item = decoded[0]
        self.edge_frames.append(item)
        if not isinstance(item, ControlFrame):
            return
        if item.control.kind is ControlKind.SESSION_READY:
            self.ready_sent.set()
            self._queue_control(PttControl.playback_start(TURN_ID, TRANSPORT_AUDIO_FORMAT))
        elif item.control.kind is ControlKind.STOP:
            self.stop_sent.set()
        elif item.control.kind is ControlKind.SAFETY_RECEIPT:
            self.receipt_sent.set()
            self._queue_control(PttControl.safety_ack(TURN_ID, accepted=True))

    def queue_late_playback_end(self) -> None:
        self.inbound.put_nowait(
            encode_pcm_frame(
                turn_id=TURN_ID,
                sequence=self.core_sequence,
                pcm=self._late_pcm,
            )
        )
        self.core_sequence += 1
        self._queue_control(PttControl.playback_end(TURN_ID))


class HangingCloseTransport(HappyWakeTransport):
    def __init__(self, playback_pcm: bytes) -> None:
        super().__init__(playback_pcm)
        self.close_started = asyncio.Event()

    async def close(self) -> None:
        self.close_started.set()
        await asyncio.Event().wait()


class DelayedCancellationResistantCloseTransport(HappyWakeTransport):
    def __init__(self, playback_pcm: bytes) -> None:
        super().__init__(playback_pcm)
        self.close_started = asyncio.Event()
        self.cancel_seen = asyncio.Event()
        self.close_finished = asyncio.Event()
        self.cancel_count = 0

    async def close(self) -> None:
        self.close_started.set()
        try:
            while self.cancel_count < 2:
                try:
                    await asyncio.Event().wait()
                except asyncio.CancelledError:
                    self.cancel_count += 1
                    self.cancel_seen.set()
        finally:
            self.close_finished.set()


class FatalSafetyReceiptSendTransport(HappyWakeTransport):
    def __init__(self, playback_pcm: bytes, fatal: BaseException) -> None:
        super().__init__(playback_pcm)
        self.fatal = fatal
        self.receipt_send_attempted = asyncio.Event()

    async def send(self, frame: bytes) -> None:
        self.sent.append(frame)
        decoded = self.edge_decoder.feed(frame)
        assert len(decoded) == 1
        item = decoded[0]
        self.edge_frames.append(item)
        if not isinstance(item, ControlFrame):
            return
        if item.control.kind is ControlKind.SESSION_READY:
            playback = self._encoded_control(
                PttControl.playback_start(TURN_ID, TRANSPORT_AUDIO_FORMAT)
            )
            playback += encode_pcm_frame(
                turn_id=TURN_ID,
                sequence=self.core_sequence,
                pcm=self._playback_pcm,
            )
            self.core_sequence += 1
            playback += self._encoded_control(PttControl.playback_end(TURN_ID))
            self.inbound.put_nowait(playback)
        elif item.control.kind is ControlKind.SAFETY_RECEIPT:
            self.receipt_send_attempted.set()
            raise self.fatal


class FatalReceiveTransport(ReceiptAckWakeTransport):
    def __init__(self, fatal: BaseException) -> None:
        super().__init__(b"\x00\x00", accepted=True)
        self.fatal = fatal

    async def receive(self, max_bytes: int) -> bytes:
        assert max_bytes == MAX_FEED_BYTES
        raise self.fatal


class RaisingTaskSpawner:
    def __init__(self) -> None:
        self.candidates: list[Coroutine[Any, Any, bool]] = []

    def start(
        self,
        operation: Coroutine[Any, Any, bool],
        *,
        name: str,
    ) -> asyncio.Task[bool]:
        del name
        self.candidates.append(operation)
        raise RuntimeError("injected cleanup spawn failure")


class SilentOpenTransport(ProviderDelayTransport):
    def __init__(self) -> None:
        super().__init__()
        while not self.inbound.empty():
            self.inbound.get_nowait()
        self.core_sequence = 0

    async def receive(self, max_bytes: int) -> bytes:
        assert max_bytes == MAX_FEED_BYTES
        return await self.inbound.get()

    async def send(self, frame: bytes) -> None:
        self.sent.append(frame)
        decoded = self.edge_decoder.feed(frame)
        assert len(decoded) == 1
        item = decoded[0]
        self.edge_frames.append(item)
        if isinstance(item, ControlFrame) and item.control.kind is ControlKind.SAFETY_RECEIPT:
            self.receipt_sent.set()
            self._queue_control(PttControl.safety_ack(TURN_ID, accepted=True))


def _edge_controls(transport: HappyWakeTransport) -> list[ControlKind]:
    return [
        frame.control.kind for frame in transport.edge_frames if isinstance(frame, ControlFrame)
    ]


async def _advance_when_waiting_for(clock: FakeClock, deadline: float) -> None:
    for _ in range(50):
        if any(abs(observed - deadline) < 0.001 for observed in clock.deadlines):
            clock.advance_to(deadline)
            return
        await asyncio.sleep(0)
    raise AssertionError(f"deadline {deadline} was not observed; saw {clock.deadlines!r}")


def _fail_edge_control_encoding_on(
    monkeypatch: pytest.MonkeyPatch,
    kind: ControlKind,
    fatal: BaseException,
) -> asyncio.Event:
    attempted = asyncio.Event()
    original_encode_control_frame = encode_control_frame

    def fail_selected_control(
        *,
        sequence: int,
        control: PttControl,
    ) -> bytes:
        if control.kind is kind:
            attempted.set()
            raise fatal
        return original_encode_control_frame(sequence=sequence, control=control)

    monkeypatch.setattr(wake_playback_module, "encode_control_frame", fail_selected_control)
    return attempted


@pytest.mark.asyncio
async def test_happy_path_plays_core_pcm_and_never_touches_capture() -> None:
    playback_pcm = b"\x01\x00\x02\x00"
    media = CaptureForbiddenMedia()
    transport = HappyWakeTransport(playback_pcm)
    playback_buffer = FakeBuffer()
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=transport,
        playback_buffer=playback_buffer,
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )

    outcome = await asyncio.wait_for(session.run(), timeout=0.5)

    assert outcome is PttSessionOutcome.COMPLETED
    assert session.final_outcome is PttSessionOutcome.COMPLETED
    assert media.writes == [playback_pcm]
    assert media.events == [
        "open_playback",
        "write_playback:4",
        "close_playback",
        "stop_playback",
        "stop_motion",
        "disable_audio_reactive",
    ]
    assert playback_buffer.is_empty()
    assert playback_buffer.clear_calls >= 1
    assert _edge_controls(transport) == [
        ControlKind.SESSION_READY,
        ControlKind.SAFETY_RECEIPT,
    ]
    assert all(
        not isinstance(frame, PcmFrame)
        and frame.control.kind
        not in {
            ControlKind.CAPTURE_START,
            ControlKind.CAPTURE_END,
            ControlKind.PTT_START,
            ControlKind.PTT_SUBMIT,
        }
        for frame in transport.edge_frames
    )
    assert isinstance(session.final_safety_receipt, PttSafetyReceipt)
    assert session.final_safety_receipt.is_complete()
    assert transport.closed


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "malicious",
    (
        PttControl.capture_start(TURN_ID, TRANSPORT_AUDIO_FORMAT),
        PttControl.ptt_start(TURN_ID),
    ),
)
async def test_malicious_capture_or_ptt_control_fails_closed_without_media_effects(
    malicious: PttControl,
) -> None:
    media = CaptureForbiddenMedia()
    transport = MaliciousControlTransport(malicious)
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )

    outcome = await asyncio.wait_for(session.run(), timeout=0.5)

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert media.writes == []
    assert media.events == [
        "stop_playback",
        "stop_motion",
        "disable_audio_reactive",
    ]
    controls = _edge_controls(transport)
    assert controls == [
        ControlKind.SESSION_READY,
        ControlKind.ERROR,
        ControlKind.SAFETY_RECEIPT,
    ]
    assert session.final_safety_receipt is not None
    assert session.final_safety_receipt.is_complete()


@pytest.mark.asyncio
async def test_stop_before_provider_playback_cannot_later_start_playback() -> None:
    media = CaptureForbiddenMedia()
    transport = ProviderDelayTransport()
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )
    run_task = asyncio.create_task(session.run(), name="test-wake-run")
    try:
        await asyncio.wait_for(transport.ready_sent.wait(), timeout=0.2)

        receipt = await asyncio.wait_for(session.stop(PttStopSource.SUPERVISOR_INPUT), timeout=0.5)
        outcome = await asyncio.wait_for(run_task, timeout=0.5)
        transport.queue_late_playback_start()
        await asyncio.sleep(0)

        assert outcome is PttSessionOutcome.CANCELLED
        assert receipt.is_complete()
        assert media.writes == []
        assert "open_playback" not in media.events
        assert _edge_controls(transport) == [
            ControlKind.SESSION_READY,
            ControlKind.STOP,
            ControlKind.SAFETY_RECEIPT,
        ]
    finally:
        if not run_task.done():
            run_task.cancel()
            await asyncio.gather(run_task, return_exceptions=True)


@pytest.mark.asyncio
async def test_stop_during_playback_waits_for_late_playback_end_before_receipt() -> None:
    media = CaptureForbiddenMedia()
    transport = StopDuringPlaybackTransport()
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )
    run_task = asyncio.create_task(session.run(), name="test-wake-run")
    try:
        await asyncio.wait_for(media.playback_opened.wait(), timeout=0.2)
        stop_task = asyncio.create_task(session.stop(PttStopSource.SUPERVISOR_INPUT))
        await asyncio.wait_for(transport.stop_sent.wait(), timeout=0.2)
        await asyncio.sleep(0)

        assert ControlKind.SAFETY_RECEIPT not in _edge_controls(transport)

        transport.queue_late_playback_end()
        receipt = await asyncio.wait_for(stop_task, timeout=0.5)
        outcome = await asyncio.wait_for(run_task, timeout=0.5)

        assert outcome is PttSessionOutcome.CANCELLED
        assert receipt.is_complete()
        assert media.writes == []
        assert media.events.count("close_playback") == 1
        assert _edge_controls(transport) == [
            ControlKind.SESSION_READY,
            ControlKind.STOP,
            ControlKind.SAFETY_RECEIPT,
        ]
    finally:
        if not run_task.done():
            run_task.cancel()
            await asyncio.gather(run_task, return_exceptions=True)


@pytest.mark.asyncio
async def test_missing_safety_ack_returns_cleanup_incomplete() -> None:
    clock = FakeClock()
    transport = ReceiptAckWakeTransport(b"\x05\x00\x06\x00", accepted=None)
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=clock,
        task_spawner=FakeTaskSpawner(),
    )
    run_task = asyncio.create_task(session.run(), name="test-wake-run")
    try:
        await asyncio.wait_for(transport.receipt_sent.wait(), timeout=0.5)
        await _advance_when_waiting_for(clock, 13.5)

        outcome = await asyncio.wait_for(run_task, timeout=0.5)

        assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
        assert session.final_safety_receipt is not None
        assert session.final_safety_receipt.is_complete()
    finally:
        if not run_task.done():
            run_task.cancel()
            await asyncio.gather(run_task, return_exceptions=True)


@pytest.mark.asyncio
async def test_negative_safety_ack_returns_cleanup_incomplete() -> None:
    transport = ReceiptAckWakeTransport(b"\x07\x00\x08\x00", accepted=False)
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )

    outcome = await asyncio.wait_for(session.run(), timeout=0.5)

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert session.final_safety_receipt is not None
    assert session.final_safety_receipt.is_complete()


@pytest.mark.asyncio
async def test_peer_eof_before_session_open_fails_closed_without_capture() -> None:
    clock = FakeClock()
    transport = EofBeforeOpenTransport()
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=clock,
        task_spawner=FakeTaskSpawner(),
    )

    run_task = asyncio.create_task(session.run(), name="test-wake-run")
    try:
        await asyncio.wait_for(transport.receipt_sent.wait(), timeout=0.5)
        await _advance_when_waiting_for(clock, 13.5)

        outcome = await asyncio.wait_for(run_task, timeout=0.5)

        assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
        assert _edge_controls(transport) == [ControlKind.ERROR, ControlKind.SAFETY_RECEIPT]
        errors = [
            frame.control.payload
            for frame in transport.edge_frames
            if isinstance(frame, ControlFrame) and frame.control.kind is ControlKind.ERROR
        ]
        assert len(errors) == 1
        assert isinstance(errors[0], ErrorPayload)
        assert errors[0].reason_code is PttErrorReason.PEER_CLOSED
        assert session.final_safety_receipt is not None
        assert session.final_safety_receipt.is_complete()
    finally:
        if not run_task.done():
            run_task.cancel()
            await asyncio.gather(run_task, return_exceptions=True)


@pytest.mark.asyncio
async def test_missing_late_playback_end_after_stop_finishes_cleanup_incomplete() -> None:
    clock = FakeClock()
    media = CaptureForbiddenMedia()
    transport = StopDuringPlaybackTransport()
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=clock,
        task_spawner=FakeTaskSpawner(),
    )
    run_task = asyncio.create_task(session.run(), name="test-wake-run")
    stop_task: asyncio.Task[PttSafetyReceipt] | None = None
    try:
        await asyncio.wait_for(media.playback_opened.wait(), timeout=0.2)
        stop_task = asyncio.create_task(session.stop(PttStopSource.SUPERVISOR_INPUT))
        await asyncio.wait_for(transport.stop_sent.wait(), timeout=0.2)

        await _advance_when_waiting_for(clock, 12.0)
        await _advance_when_waiting_for(clock, 15.5)
        receipt = await asyncio.wait_for(stop_task, timeout=0.5)
        outcome = await asyncio.wait_for(run_task, timeout=0.5)

        assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
        assert receipt.is_complete()
        assert ControlKind.SAFETY_RECEIPT not in _edge_controls(transport)
        assert media.writes == []
    finally:
        if stop_task is not None and not stop_task.done():
            stop_task.cancel()
        if not run_task.done():
            run_task.cancel()
        await asyncio.gather(
            *(task for task in (stop_task, run_task) if task is not None),
            return_exceptions=True,
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("stage", ("open", "write", "close"))
async def test_playback_stage_failures_fail_closed_with_playback_failed(stage: str) -> None:
    media = FailingPlaybackMedia(stage)
    transport = ReceiptAckWakeTransport(b"\x09\x00\x0a\x00", accepted=True)
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )

    outcome = await asyncio.wait_for(session.run(), timeout=0.5)

    assert outcome is PttSessionOutcome.PLAYBACK_FAILED
    assert session.final_safety_receipt is not None
    assert session.final_safety_receipt.is_complete()
    assert ControlKind.ERROR in _edge_controls(transport)


@pytest.mark.asyncio
async def test_session_open_deadline_emits_timeout_error_and_receipt() -> None:
    clock = FakeClock()
    transport = SilentOpenTransport()
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=clock,
        task_spawner=FakeTaskSpawner(),
    )
    run_task = asyncio.create_task(session.run(), name="test-wake-run")
    try:
        await _advance_when_waiting_for(clock, 15.0)
        outcome = await asyncio.wait_for(run_task, timeout=0.5)

        assert outcome is PttSessionOutcome.SESSION_TIMEOUT
        assert _edge_controls(transport) == [ControlKind.ERROR, ControlKind.SAFETY_RECEIPT]
    finally:
        if not run_task.done():
            run_task.cancel()
            await asyncio.gather(run_task, return_exceptions=True)


@pytest.mark.asyncio
async def test_absolute_turn_deadline_times_out_after_session_ready() -> None:
    clock = FakeClock()
    transport = ProviderDelayTransport()
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=clock,
        task_spawner=FakeTaskSpawner(),
    )
    run_task = asyncio.create_task(session.run(), name="test-wake-run")
    try:
        await asyncio.wait_for(transport.ready_sent.wait(), timeout=0.2)
        await _advance_when_waiting_for(clock, 320.0)

        outcome = await asyncio.wait_for(run_task, timeout=0.5)

        assert outcome is PttSessionOutcome.SESSION_TIMEOUT
        assert _edge_controls(transport) == [
            ControlKind.SESSION_READY,
            ControlKind.ERROR,
            ControlKind.SAFETY_RECEIPT,
        ]
    finally:
        if not run_task.done():
            run_task.cancel()
            await asyncio.gather(run_task, return_exceptions=True)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "failing_task_name",
    (
        "reachy-wake-writer",
        "reachy-wake-playback",
        "reachy-wake-reader",
        "reachy-wake-watchdog",
    ),
)
async def test_task_construction_failure_fails_closed_without_leaking_tasks(
    monkeypatch: pytest.MonkeyPatch,
    failing_task_name: str,
) -> None:
    original_create_task = asyncio.create_task

    def fail_wake_writer(
        coro: Coroutine[Any, Any, Any],
        *,
        name: str | None = None,
        context: object | None = None,
    ) -> asyncio.Task[Any]:
        del context
        if name == failing_task_name:
            coro.close()
            raise RuntimeError("injected task construction failure")
        return original_create_task(coro, name=name)

    monkeypatch.setattr(asyncio, "create_task", fail_wake_writer)
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=HappyWakeTransport(b"\x0b\x00\x0c\x00"),
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )

    outcome = await session.run()

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    leaked = [
        task
        for task in asyncio.all_tasks()
        if task is not asyncio.current_task()
        and task.get_name().startswith("reachy-wake-")
        and not task.done()
    ]
    assert leaked == []


@pytest.mark.asyncio
async def test_scalar_fatal_runtime_task_construction_is_preserved_after_teardown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fatal = _FatalProbe("private-runtime-task-fatal")
    original_create_task = asyncio.create_task

    def fail_wake_reader(
        coro: Coroutine[Any, Any, Any],
        *,
        name: str | None = None,
        context: object | None = None,
    ) -> asyncio.Task[Any]:
        del context
        if name == "reachy-wake-reader":
            coro.close()
            raise fatal
        return original_create_task(coro, name=name)

    monkeypatch.setattr(asyncio, "create_task", fail_wake_reader)
    transport = HappyWakeTransport(b"\x0b\x00\x0c\x00")
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )

    with pytest.raises(_FatalProbe) as failure:
        await session.run()

    assert failure.value is fatal
    assert session.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert transport.closed
    leaked = [
        task
        for task in asyncio.all_tasks()
        if task is not asyncio.current_task()
        and task.get_name().startswith("reachy-wake-")
        and not task.done()
    ]
    assert leaked == []


@pytest.mark.asyncio
async def test_stop_before_run_is_local_only_idempotent_and_bounded() -> None:
    media = CaptureForbiddenMedia()
    transport = HappyWakeTransport(b"\x0d\x00\x0e\x00")
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )

    first = await asyncio.wait_for(session.stop(PttStopSource.SUPERVISOR_INPUT), timeout=0.5)
    second = await asyncio.wait_for(session.stop(PttStopSource.SUPERVISOR_INPUT), timeout=0.5)

    assert first is second
    assert first.is_complete()
    assert session.final_outcome is PttSessionOutcome.CANCELLED
    assert transport.edge_frames == []
    assert media.events == ["stop_playback", "stop_motion", "disable_audio_reactive"]


@pytest.mark.asyncio
async def test_concurrent_stop_calls_share_one_cleanup_receipt() -> None:
    transport = ProviderDelayTransport()
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )
    run_task = asyncio.create_task(session.run(), name="test-wake-run")
    try:
        await asyncio.wait_for(transport.ready_sent.wait(), timeout=0.2)
        first = asyncio.create_task(session.stop(PttStopSource.SUPERVISOR_INPUT))
        second = asyncio.create_task(session.stop(PttStopSource.SUPERVISOR_INPUT))

        first_receipt, second_receipt = await asyncio.wait_for(
            asyncio.gather(first, second), timeout=0.5
        )
        outcome = await asyncio.wait_for(run_task, timeout=0.5)

        assert first_receipt is second_receipt
        assert outcome is PttSessionOutcome.CANCELLED
        assert _edge_controls(transport) == [
            ControlKind.SESSION_READY,
            ControlKind.STOP,
            ControlKind.SAFETY_RECEIPT,
        ]
    finally:
        if not run_task.done():
            run_task.cancel()
            await asyncio.gather(run_task, return_exceptions=True)


@pytest.mark.asyncio
async def test_run_cancellation_emits_cancel_and_completes_cleanup() -> None:
    transport = CancelAwareProviderDelayTransport()
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )
    run_task = asyncio.create_task(session.run(), name="test-wake-run")
    await asyncio.wait_for(transport.ready_sent.wait(), timeout=0.2)

    run_task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(run_task, timeout=0.5)
    assert _edge_controls(transport) == [
        ControlKind.SESSION_READY,
        ControlKind.CANCEL,
        ControlKind.SAFETY_RECEIPT,
    ]
    assert session.final_safety_receipt is not None
    assert session.final_safety_receipt.is_complete()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("operation", "failure"),
    (
        ("playback", "false"),
        ("motion", "raise"),
        ("audio_reactive", "hang"),
    ),
)
async def test_cleanup_leg_failures_make_receipt_incomplete(
    monkeypatch: pytest.MonkeyPatch,
    operation: str,
    failure: str,
) -> None:
    monkeypatch.setattr(wake_playback_module, "_CLEANUP_OBSERVATION_SECONDS", 0.01)
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CleanupFailureMedia(operation, failure),
        transport=ReceiptMirroringWakeTransport(b"\x0f\x00\x10\x00"),
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )

    outcome = await asyncio.wait_for(session.run(), timeout=0.5)

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert session.final_safety_receipt is not None
    assert not session.final_safety_receipt.is_complete()


@pytest.mark.asyncio
async def test_cancellation_resistant_cleanup_leg_timeout_is_bounded_and_retained(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(wake_playback_module, "_CLEANUP_OBSERVATION_SECONDS", 0.01)
    monkeypatch.setattr(wake_playback_module, "_TEARDOWN_SECONDS", 0.01)
    media = CancellationResistantCleanupMedia("playback")
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=ReceiptMirroringWakeTransport(b"\x15\x00\x16\x00"),
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )
    run_task = asyncio.create_task(session.run(), name="test-wake-run")
    try:
        done, _pending = await asyncio.wait({run_task}, timeout=0.5)

        assert run_task in done
        assert run_task.result() is PttSessionOutcome.CLEANUP_INCOMPLETE
        assert session.final_safety_receipt is not None
        assert not session.final_safety_receipt.is_complete()
        assert media.cancel_seen.is_set()
        assert not media.cleanup_finished.is_set()

        media.release_cleanup.set()
        await asyncio.wait_for(media.cleanup_finished.wait(), timeout=0.5)
        await asyncio.sleep(0)
        leaked = [
            task
            for task in asyncio.all_tasks()
            if task is not asyncio.current_task()
            and task.get_name().startswith("reachy-wake-")
            and not task.done()
        ]
        assert leaked == []
    finally:
        media.release_cleanup.set()
        if not run_task.done():
            await asyncio.wait_for(run_task, timeout=0.5)


@pytest.mark.asyncio
async def test_scalar_fatal_cleanup_leg_is_preserved_after_safe_receipt() -> None:
    fatal = _FatalProbe("private-cleanup-fatal")
    transport = ReceiptMirroringWakeTransport(b"\x17\x00\x18\x00")
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=FatalCleanupMedia(fatal),
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )

    with pytest.raises(_FatalProbe) as failure:
        await asyncio.wait_for(session.run(), timeout=0.5)

    assert failure.value is fatal
    assert session.final_safety_receipt is not None
    assert not session.final_safety_receipt.is_complete()
    assert ControlKind.SAFETY_RECEIPT in _edge_controls(transport)


@pytest.mark.asyncio
async def test_scalar_fatal_close_playback_is_preserved_after_safe_receipt() -> None:
    fatal = _FatalProbe("private-close-playback-fatal")
    transport = ReceiptMirroringWakeTransport(b"\x19\x00\x1a\x00")
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=FatalClosePlaybackMedia(fatal),
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )

    with pytest.raises(_FatalProbe) as failure:
        await asyncio.wait_for(session.run(), timeout=0.5)

    assert failure.value is fatal
    assert session.final_safety_receipt is not None
    assert ControlKind.SAFETY_RECEIPT in _edge_controls(transport)


@pytest.mark.asyncio
async def test_scalar_fatal_transport_send_is_preserved_after_safe_teardown() -> None:
    fatal = _FatalProbe("private-send-fatal")
    clock = FakeClock()
    transport = FatalSafetyReceiptSendTransport(b"\x1d\x00\x1e\x00", fatal)
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=clock,
        task_spawner=FakeTaskSpawner(),
    )
    run_task = asyncio.create_task(session.run(), name="test-wake-run")
    try:
        await asyncio.wait_for(transport.receipt_send_attempted.wait(), timeout=0.5)
        await _advance_when_waiting_for(clock, 13.5)

        with pytest.raises(_FatalProbe) as failure:
            await asyncio.wait_for(run_task, timeout=0.5)

        assert failure.value is fatal
        assert session.final_safety_receipt is not None
        assert session.final_safety_receipt.is_complete()
        assert ControlKind.SAFETY_RECEIPT in _edge_controls(transport)
        assert transport.closed
    finally:
        if not run_task.done():
            run_task.cancel()
            await asyncio.gather(run_task, return_exceptions=True)


@pytest.mark.asyncio
async def test_scalar_fatal_frame_handling_is_preserved_after_safe_receipt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fatal = _FatalProbe("private-frame-handling-fatal")
    clock = FakeClock()
    original_accept = WakePlaybackDuplexGuard.accept

    def fail_inbound_accept(
        guard: Any,
        direction: StreamDirection,
        frame: ControlFrame | PcmFrame,
        *,
        now: float,
    ) -> Any:
        if direction is StreamDirection.CORE_TO_EDGE:
            raise fatal
        return original_accept(guard, direction, frame, now=now)

    monkeypatch.setattr(
        WakePlaybackDuplexGuard,
        "accept",
        fail_inbound_accept,
    )
    transport = ReceiptAckWakeTransport(b"\x1f\x00\x20\x00", accepted=True)
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=clock,
        task_spawner=FakeTaskSpawner(),
    )
    run_task = asyncio.create_task(session.run(), name="test-wake-run")
    try:
        await asyncio.wait_for(transport.receipt_sent.wait(), timeout=0.5)
        await _advance_when_waiting_for(clock, 13.5)

        with pytest.raises(_FatalProbe) as failure:
            await asyncio.wait_for(run_task, timeout=0.5)

        assert failure.value is fatal
        assert session.final_safety_receipt is not None
        assert session.final_safety_receipt.is_complete()
        assert _edge_controls(transport) == [ControlKind.ERROR, ControlKind.SAFETY_RECEIPT]
        assert transport.closed
    finally:
        if not run_task.done():
            run_task.cancel()
            await asyncio.gather(run_task, return_exceptions=True)


@pytest.mark.asyncio
async def test_scalar_fatal_receipt_enqueue_is_preserved_after_local_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fatal = _FatalProbe("private-receipt-enqueue-fatal")
    clock = FakeClock()
    receipt_send_attempted = _fail_edge_control_encoding_on(
        monkeypatch,
        ControlKind.SAFETY_RECEIPT,
        fatal,
    )
    transport = HappyWakeTransport(b"\x21\x00\x22\x00")
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=clock,
        task_spawner=FakeTaskSpawner(),
    )
    run_task = asyncio.create_task(session.run(), name="test-wake-run")
    try:
        await asyncio.wait_for(receipt_send_attempted.wait(), timeout=0.5)
        await _advance_when_waiting_for(clock, 13.5)

        with pytest.raises(_FatalProbe) as failure:
            await asyncio.wait_for(run_task, timeout=0.5)

        assert failure.value is fatal
        assert session.final_safety_receipt is not None
        assert session.final_safety_receipt.is_complete()
        assert _edge_controls(transport) == [ControlKind.SESSION_READY]
        assert transport.closed
    finally:
        if not run_task.done():
            run_task.cancel()
            await asyncio.gather(run_task, return_exceptions=True)


@pytest.mark.asyncio
@pytest.mark.parametrize("stage", ("open", "write"))
async def test_scalar_fatal_playback_operation_is_preserved_after_safe_receipt(
    stage: str,
) -> None:
    fatal = _FatalProbe(f"private-playback-{stage}-fatal")
    transport = ReceiptMirroringWakeTransport(b"\x1f\x00\x20\x00")
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=FatalPlaybackMedia(stage, fatal),
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )

    with pytest.raises(_FatalProbe) as failure:
        await asyncio.wait_for(session.run(), timeout=0.5)

    assert failure.value is fatal
    assert session.final_safety_receipt is not None
    assert ControlKind.SAFETY_RECEIPT in _edge_controls(transport)
    assert transport.closed


@pytest.mark.asyncio
async def test_scalar_fatal_transport_receive_is_preserved_after_safe_receipt() -> None:
    fatal = _FatalProbe("private-receive-fatal")
    clock = FakeClock()
    transport = FatalReceiveTransport(fatal)
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=clock,
        task_spawner=FakeTaskSpawner(),
    )
    run_task = asyncio.create_task(session.run(), name="test-wake-run")
    try:
        await asyncio.wait_for(transport.receipt_sent.wait(), timeout=0.5)
        await _advance_when_waiting_for(clock, 13.5)

        with pytest.raises(_FatalProbe) as failure:
            await asyncio.wait_for(run_task, timeout=0.5)

        assert failure.value is fatal
        assert session.final_safety_receipt is not None
        assert session.final_safety_receipt.is_complete()
        assert _edge_controls(transport) == [ControlKind.ERROR, ControlKind.SAFETY_RECEIPT]
        assert transport.closed
    finally:
        if not run_task.done():
            run_task.cancel()
            await asyncio.gather(run_task, return_exceptions=True)


@pytest.mark.asyncio
async def test_hanging_close_playback_is_bounded_and_does_not_leak_tasks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(wake_playback_module, "_TEARDOWN_SECONDS", 0.01)
    media = HangingClosePlaybackMedia()
    transport = StopDuringPlaybackTransport()
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )
    run_task = asyncio.create_task(session.run(), name="test-wake-run")
    try:
        await asyncio.wait_for(media.playback_opened.wait(), timeout=0.2)
        stop_task = asyncio.create_task(session.stop(PttStopSource.SUPERVISOR_INPUT))
        await asyncio.wait_for(transport.stop_sent.wait(), timeout=0.2)
        transport.queue_late_playback_end()

        receipt = await asyncio.wait_for(stop_task, timeout=0.5)
        outcome = await asyncio.wait_for(run_task, timeout=0.5)

        assert receipt.is_complete()
        assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
        leaked = [
            task
            for task in asyncio.all_tasks()
            if task is not asyncio.current_task()
            and task.get_name().startswith("reachy-wake-")
            and not task.done()
        ]
        assert leaked == []
    finally:
        if not run_task.done():
            run_task.cancel()
            await asyncio.gather(run_task, return_exceptions=True)


@pytest.mark.asyncio
async def test_cancellation_resistant_close_playback_is_retained_without_blocking(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(wake_playback_module, "_TEARDOWN_SECONDS", 0.01)
    media = CancellationResistantClosePlaybackMedia()
    transport = StopDuringPlaybackTransport()
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )
    run_task = asyncio.create_task(session.run(), name="test-wake-run")
    try:
        await asyncio.wait_for(media.playback_opened.wait(), timeout=0.2)
        stop_task = asyncio.create_task(session.stop(PttStopSource.SUPERVISOR_INPUT))
        await asyncio.wait_for(transport.stop_sent.wait(), timeout=0.2)
        transport.queue_late_playback_end()

        receipt = await asyncio.wait_for(stop_task, timeout=0.5)
        outcome = await asyncio.wait_for(run_task, timeout=0.5)

        assert receipt.is_complete()
        assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
        assert media.cancel_seen.is_set()
        assert not media.close_finished.is_set()

        media.release_close.set()
        await asyncio.wait_for(media.close_finished.wait(), timeout=0.5)
        await asyncio.sleep(0)
        leaked = [
            task
            for task in asyncio.all_tasks()
            if task is not asyncio.current_task()
            and task.get_name().startswith("reachy-wake-")
            and not task.done()
        ]
        assert leaked == []
    finally:
        media.release_close.set()
        if not run_task.done():
            run_task.cancel()
            await asyncio.gather(run_task, return_exceptions=True)


@pytest.mark.asyncio
async def test_hanging_transport_close_is_bounded_after_completed_turn(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(wake_playback_module, "_TEARDOWN_SECONDS", 0.01)
    transport = HangingCloseTransport(b"\x11\x00\x12\x00")
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )

    outcome = await asyncio.wait_for(session.run(), timeout=0.5)

    assert outcome is PttSessionOutcome.COMPLETED
    assert transport.close_started.is_set()


@pytest.mark.asyncio
async def test_cancellation_resistant_transport_close_gets_final_bounded_drain(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(wake_playback_module, "_TEARDOWN_SECONDS", 0.02)
    transport = DelayedCancellationResistantCloseTransport(b"\x1b\x00\x1c\x00")
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )
    try:
        outcome = await asyncio.wait_for(session.run(), timeout=0.5)

        assert outcome is PttSessionOutcome.COMPLETED
        assert transport.close_started.is_set()
        assert transport.cancel_seen.is_set()
        assert transport.close_finished.is_set()
        leaked = [
            task
            for task in asyncio.all_tasks()
            if task is not asyncio.current_task()
            and task.get_name().startswith("reachy-wake-")
            and not task.done()
        ]
        assert leaked == []
    finally:
        if transport.close_started.is_set() and not transport.close_finished.is_set():
            for task in asyncio.all_tasks():
                if task.get_name() == "reachy-wake-transport-close" and not task.done():
                    task.cancel()
            await asyncio.wait_for(transport.close_finished.wait(), timeout=0.5)


@pytest.mark.asyncio
@pytest.mark.filterwarnings("error:coroutine .* was never awaited:RuntimeWarning")
async def test_failed_cleanup_task_spawn_closes_candidate_coroutines() -> None:
    media = CleanupCoroutineTrackingMedia()
    spawner = RaisingTaskSpawner()
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=HappyWakeTransport(b"\x13\x00\x14\x00"),
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=spawner,
    )

    receipt = await asyncio.wait_for(session.stop(PttStopSource.SUPERVISOR_INPUT), timeout=0.5)
    gc.collect()

    assert not receipt.is_complete()
    assert len(spawner.candidates) == 3
    assert all(getattr(candidate, "cr_frame", None) is None for candidate in spawner.candidates)
