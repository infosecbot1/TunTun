from __future__ import annotations

import asyncio
import gc
from collections.abc import Coroutine, Iterable
from typing import Any, cast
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


class FailingSleepClock(FakeClock):
    def __init__(self, failure: BaseException, *, fail_deadline: float) -> None:
        super().__init__()
        self.failure = failure
        self.fail_deadline = fail_deadline

    async def sleep_until(self, deadline: float) -> None:
        self.deadlines.append(deadline)
        if abs(deadline - self.fail_deadline) < 0.001:
            raise self.failure
        await super().sleep_until(deadline)


class FailingNowClock(FakeClock):
    def __init__(self, failure: BaseException, *, fail_on_call: int) -> None:
        super().__init__()
        self.failure = failure
        self.fail_on_call = fail_on_call
        self.now_calls = 0

    def now(self) -> float:
        self.now_calls += 1
        if self.now_calls == self.fail_on_call:
            raise self.failure
        return super().now()


class CancellationResistantWaitEvent:
    def __init__(self, late_failure: BaseException) -> None:
        self.late_failure = late_failure
        self.started = asyncio.Event()
        self.cancel_seen = asyncio.Event()
        self.release = asyncio.Event()
        self.finished = asyncio.Event()

    def is_set(self) -> bool:
        return False

    async def wait(self) -> None:
        self.started.set()
        try:
            while not self.release.is_set():
                try:
                    await self.release.wait()
                except asyncio.CancelledError:
                    self.cancel_seen.set()
            raise self.late_failure
        finally:
            self.finished.set()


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


class FailingClearBuffer(FakeBuffer):
    def __init__(self, *, fail_on_call: int) -> None:
        super().__init__()
        self.fail_on_call = fail_on_call

    def clear(self) -> bool:
        self.clear_calls += 1
        if self.clear_calls == self.fail_on_call:
            raise OSError("injected buffer clear failure")
        self.data.clear()
        return True


class FailingAppendBuffer(FakeBuffer):
    def __init__(self, failure: BaseException) -> None:
        super().__init__()
        self.failure = failure

    def append(self, data: bytes) -> None:
        del data
        raise self.failure


class FailingTakeBuffer(FakeBuffer):
    def __init__(self, failure: BaseException) -> None:
        super().__init__()
        self.failure = failure

    def take(self, max_bytes: int) -> bytes:
        del max_bytes
        raise self.failure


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


class LateFailingCancellationResistantCleanupMedia(CancellationResistantCleanupMedia):
    def __init__(self, operation: str, late_failure: BaseException) -> None:
        super().__init__(operation)
        self.late_failure = late_failure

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
            raise self.late_failure
        finally:
            self.cleanup_finished.set()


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


class FalseClosePlaybackMedia(CaptureForbiddenMedia):
    async def close_playback(self) -> bool:
        self.events.append("close_playback")
        return False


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


class CloseOrderEofBeforeOpenTransport(EofBeforeOpenTransport):
    def __init__(self) -> None:
        super().__init__()
        self.closed_before_receipt = False

    async def close(self) -> None:
        self.closed_before_receipt = not self.receipt_sent.is_set()
        await super().close()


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


class CloseOrderProviderDelayTransport(ProviderDelayTransport):
    def __init__(self) -> None:
        super().__init__()
        self.closed_before_receipt = False

    async def close(self) -> None:
        self.closed_before_receipt = not self.receipt_sent.is_set()
        await super().close()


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


class FatalCloseCancelAwareTransport(CancelAwareProviderDelayTransport):
    def __init__(self, fatal: BaseException) -> None:
        super().__init__()
        self.fatal = fatal
        self.close_started = asyncio.Event()

    async def close(self) -> None:
        self.close_started.set()
        raise self.fatal


class FatalCloseReceiptMirroringTransport(ReceiptMirroringWakeTransport):
    def __init__(self, playback_pcm: bytes, fatal: BaseException) -> None:
        super().__init__(playback_pcm)
        self.fatal = fatal
        self.close_started = asyncio.Event()

    async def close(self) -> None:
        self.close_started.set()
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


async def _wait_for_media_event(media: CaptureForbiddenMedia, event: str) -> None:
    for _ in range(50):
        if event in media.events:
            return
        await asyncio.sleep(0)
    raise AssertionError(f"media event {event!r} was not observed; saw {media.events!r}")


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


def _make_wait_helper_factory_failure(kind: str) -> BaseException:
    if kind == "runtime":
        return RuntimeError("injected wait-helper task factory failure")
    if kind == "cancelled":
        return asyncio.CancelledError()
    if kind == "fatal":
        return _FatalProbe("private-wait-helper-task-fatal")
    raise AssertionError(f"unknown wait-helper failure kind: {kind}")


def _fail_named_wait_helper_task_creation(
    monkeypatch: pytest.MonkeyPatch,
    *,
    failing_name: str,
    failure: BaseException,
) -> tuple[list[asyncio.Task[Any]], list[Any]]:
    original_create_task = asyncio.create_task
    adopted: list[asyncio.Task[Any]] = []
    rejected: list[Any] = []

    def fail_selected_task(
        coro: Coroutine[Any, Any, Any],
        *,
        name: str | None = None,
        context: object | None = None,
    ) -> asyncio.Task[Any]:
        del context
        if name == failing_name:
            rejected.append(coro)
            raise failure
        task = original_create_task(coro, name=name)
        if name is not None and name.startswith("reachy-wake-"):
            adopted.append(task)
        return task

    monkeypatch.setattr(asyncio, "create_task", fail_selected_task)
    return adopted, rejected


def _fail_cleanup_task_creation(
    monkeypatch: pytest.MonkeyPatch,
    failure: BaseException,
) -> list[Any]:
    original_create_task = asyncio.create_task
    captured: list[Any] = []

    def fail_cleanup_task(
        coro: Coroutine[Any, Any, Any],
        *,
        name: str | None = None,
        context: object | None = None,
    ) -> asyncio.Task[Any]:
        del context
        if name == "reachy-wake-cleanup":
            captured.append(coro)
            raise failure
        return original_create_task(coro, name=name)

    monkeypatch.setattr(asyncio, "create_task", fail_cleanup_task)
    return captured


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("helper_name", "failing_task_name", "expected_adopted_names"),
    (
        ("event", "reachy-wake-event-wait", ()),
        ("event", "reachy-wake-deadline-wait", ("reachy-wake-event-wait",)),
        ("event_or_terminal", "reachy-wake-event-wait", ()),
        ("event_or_terminal", "reachy-wake-terminal-wait", ("reachy-wake-event-wait",)),
        (
            "event_or_terminal",
            "reachy-wake-deadline-wait",
            ("reachy-wake-event-wait", "reachy-wake-terminal-wait"),
        ),
    ),
)
@pytest.mark.parametrize("failure_kind", ("runtime", "cancelled", "fatal"))
async def test_wait_helper_task_creation_failure_cleans_partial_batch(
    monkeypatch: pytest.MonkeyPatch,
    helper_name: str,
    failing_task_name: str,
    expected_adopted_names: tuple[str, ...],
    failure_kind: str,
) -> None:
    factory_failure = _make_wait_helper_factory_failure(failure_kind)
    adopted, rejected = _fail_named_wait_helper_task_creation(
        monkeypatch,
        failing_name=failing_task_name,
        failure=factory_failure,
    )
    loop = asyncio.get_running_loop()
    original_exception_handler = loop.get_exception_handler()
    late_contexts: list[dict[str, Any]] = []

    def record_late_exception(
        event_loop: asyncio.AbstractEventLoop,
        context: dict[str, Any],
    ) -> None:
        del event_loop
        late_contexts.append(context)

    loop.set_exception_handler(record_late_exception)
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=HappyWakeTransport(b"\x51\x00\x52\x00"),
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )
    event = asyncio.Event()
    try:
        with pytest.raises(type(factory_failure)) as raised:
            if helper_name == "event":
                await session._wait_event_until(event, 20.0)
            else:
                await session._wait_event_or_terminal_until(event, 20.0)

        await asyncio.sleep(0)

        assert raised.value is factory_failure
        assert len(rejected) == 1
        assert rejected[0].cr_frame is None
        assert [task.get_name() for task in adopted] == list(expected_adopted_names)
        assert all(task.done() and task.cancelled() for task in adopted)
        assert late_contexts == []
        pending_wake_tasks = [
            task
            for task in asyncio.all_tasks()
            if task is not asyncio.current_task()
            and task.get_name().startswith("reachy-wake-")
            and not task.done()
        ]
        assert pending_wake_tasks == []
    finally:
        loop.set_exception_handler(original_exception_handler)
        for task in adopted:
            if not task.done():
                task.cancel()
        if adopted:
            await asyncio.gather(*adopted, return_exceptions=True)
        for coro in rejected:
            coro.close()


@pytest.mark.asyncio
async def test_wait_helper_task_creation_failure_retains_timeout_pending_adopted_task(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(wake_playback_module, "_TEARDOWN_SECONDS", 0.01)
    factory_failure = RuntimeError("injected wait-helper deadline task factory failure")
    adopted, rejected = _fail_named_wait_helper_task_creation(
        monkeypatch,
        failing_name="reachy-wake-deadline-wait",
        failure=factory_failure,
    )
    loop = asyncio.get_running_loop()
    original_exception_handler = loop.get_exception_handler()
    original_task_factory = loop.get_task_factory()
    late_contexts: list[dict[str, Any]] = []

    def record_late_exception(
        event_loop: asyncio.AbstractEventLoop,
        context: dict[str, Any],
    ) -> None:
        del event_loop
        late_contexts.append(context)

    loop.set_exception_handler(record_late_exception)
    loop.set_task_factory(asyncio.eager_task_factory)
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=HappyWakeTransport(b"\x53\x00\x54\x00"),
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )
    event = CancellationResistantWaitEvent(_FatalProbe("private-late-wait-task-fatal"))
    try:
        with pytest.raises(RuntimeError) as raised:
            await session._wait_event_until(cast(asyncio.Event, event), 20.0)

        assert raised.value is factory_failure
        assert len(rejected) == 1
        assert rejected[0].cr_frame is None
        assert [task.get_name() for task in adopted] == ["reachy-wake-event-wait"]
        assert event.cancel_seen.is_set()
        assert len(adopted) == 1
        assert not adopted[0].done()
        assert adopted[0] in session._retained_cleanup_tasks

        event.release.set()
        await asyncio.wait_for(event.finished.wait(), timeout=0.5)
        await asyncio.sleep(0)
        gc.collect()
        await asyncio.sleep(0)

        assert adopted[0].done()
        assert adopted[0] not in session._retained_cleanup_tasks
        assert late_contexts == []
        pending_wake_tasks = [
            task
            for task in asyncio.all_tasks()
            if task is not asyncio.current_task()
            and task.get_name().startswith("reachy-wake-")
            and not task.done()
        ]
        assert pending_wake_tasks == []
    finally:
        loop.set_task_factory(original_task_factory)
        loop.set_exception_handler(original_exception_handler)
        event.release.set()
        for task in adopted:
            if not task.done():
                task.cancel()
        if adopted:
            await asyncio.gather(*adopted, return_exceptions=True)
        for coro in rejected:
            coro.close()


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
async def test_run_start_task_construction_failure_publishes_receipt_for_later_stop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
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
            raise RuntimeError("injected task construction failure")
        return original_create_task(coro, name=name)

    monkeypatch.setattr(asyncio, "create_task", fail_wake_reader)
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=HappyWakeTransport(b"\x0b\x00\x0c\x00"),
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )

    outcome = await asyncio.wait_for(session.run(), timeout=0.5)
    inline_receipt = session.final_safety_receipt
    stop_receipt = await asyncio.wait_for(
        session.stop(PttStopSource.SUPERVISOR_INPUT),
        timeout=0.5,
    )

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert inline_receipt is not None
    assert stop_receipt is inline_receipt


@pytest.mark.asyncio
async def test_stop_waiter_after_run_start_task_failure_reuses_inline_cleanup_receipt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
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
            raise RuntimeError("injected task construction failure")
        return original_create_task(coro, name=name)

    monkeypatch.setattr(asyncio, "create_task", fail_wake_reader)
    media = CancellationResistantCleanupMedia("playback")
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=HappyWakeTransport(b"\x0b\x00\x0c\x00"),
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )
    run_task = asyncio.create_task(session.run(), name="test-wake-run")
    try:
        await _wait_for_media_event(media, "stop_playback")
        stop_task = asyncio.create_task(session.stop(PttStopSource.SUPERVISOR_INPUT))
        await asyncio.sleep(0)

        assert not stop_task.done()

        media.release_cleanup.set()
        outcome, stop_receipt = await asyncio.wait_for(
            asyncio.gather(run_task, stop_task),
            timeout=0.5,
        )

        assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
        assert stop_receipt is session.final_safety_receipt
        assert media.events == ["stop_playback", "stop_motion", "audio_reactive"]
    finally:
        media.release_cleanup.set()
        if not run_task.done():
            run_task.cancel()
            await asyncio.gather(run_task, return_exceptions=True)


@pytest.mark.asyncio
async def test_run_start_clock_failure_publishes_receipt_for_later_stop() -> None:
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=HappyWakeTransport(b"\x0b\x00\x0c\x00"),
        playback_buffer=FakeBuffer(),
        clock=FailingNowClock(OSError("injected start clock failure"), fail_on_call=1),
        task_spawner=FakeTaskSpawner(),
    )

    outcome = await asyncio.wait_for(session.run(), timeout=0.5)
    inline_receipt = session.final_safety_receipt
    stop_receipt = await asyncio.wait_for(
        session.stop(PttStopSource.SUPERVISOR_INPUT),
        timeout=0.5,
    )

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert inline_receipt is not None
    assert stop_receipt is inline_receipt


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
async def test_run_rejects_stop_before_run_cleanup_in_progress() -> None:
    media = CancellationResistantCleanupMedia("playback")
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=HappyWakeTransport(b"\x0d\x00\x0e\x00"),
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )
    stop_task = asyncio.create_task(session.stop(PttStopSource.SUPERVISOR_INPUT))
    try:
        await _wait_for_media_event(media, "stop_playback")

        with pytest.raises(RuntimeError, match="terminal"):
            await asyncio.wait_for(session.run(), timeout=0.5)

        media.release_cleanup.set()
        receipt = await asyncio.wait_for(stop_task, timeout=0.5)

        assert receipt.is_complete()
        assert session.final_outcome is PttSessionOutcome.CANCELLED
    finally:
        media.release_cleanup.set()
        if not stop_task.done():
            stop_task.cancel()
            await asyncio.gather(stop_task, return_exceptions=True)


@pytest.mark.asyncio
async def test_stop_before_run_cleanup_task_spawn_failure_runs_inline_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured = _fail_cleanup_task_creation(
        monkeypatch,
        RuntimeError("injected pre-run cleanup task creation failure"),
    )
    media = CaptureForbiddenMedia()
    playback_buffer = FakeBuffer()
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=HappyWakeTransport(b"\x2d\x00\x2e\x00"),
        playback_buffer=playback_buffer,
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )

    first = await asyncio.wait_for(session.stop(PttStopSource.SUPERVISOR_INPUT), timeout=0.5)
    second = await asyncio.wait_for(session.stop(PttStopSource.SUPERVISOR_INPUT), timeout=0.5)

    assert first is second
    assert first is session.final_safety_receipt
    assert first.is_complete()
    assert session.final_outcome is PttSessionOutcome.CANCELLED
    assert media.events == ["stop_playback", "stop_motion", "disable_audio_reactive"]
    assert playback_buffer.clear_calls == 1
    assert len(captured) == 1
    assert captured[0].cr_frame is None


@pytest.mark.asyncio
async def test_stop_before_run_cleanup_task_factory_cancelled_error_runs_inline_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured = _fail_cleanup_task_creation(monkeypatch, asyncio.CancelledError())
    media = CaptureForbiddenMedia()
    playback_buffer = FakeBuffer()
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=HappyWakeTransport(b"\x35\x00\x36\x00"),
        playback_buffer=playback_buffer,
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )

    first = await asyncio.wait_for(session.stop(PttStopSource.SUPERVISOR_INPUT), timeout=0.5)
    second = await asyncio.wait_for(session.stop(PttStopSource.SUPERVISOR_INPUT), timeout=0.5)

    assert first is second
    assert first is session.final_safety_receipt
    assert first.is_complete()
    assert session.final_outcome is PttSessionOutcome.CANCELLED
    assert media.events == ["stop_playback", "stop_motion", "disable_audio_reactive"]
    assert playback_buffer.clear_calls == 1
    assert len(captured) == 1
    assert captured[0].cr_frame is None


@pytest.mark.asyncio
async def test_stop_before_run_buffer_clear_failure_terminalizes() -> None:
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=HappyWakeTransport(b"\x2f\x00\x30\x00"),
        playback_buffer=FailingClearBuffer(fail_on_call=1),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )

    receipt = await asyncio.wait_for(session.stop(PttStopSource.SUPERVISOR_INPUT), timeout=0.5)

    assert not receipt.owned_buffers_cleared
    assert session.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE


@pytest.mark.asyncio
async def test_stop_before_run_clock_failure_terminalizes() -> None:
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=HappyWakeTransport(b"\x31\x00\x32\x00"),
        playback_buffer=FakeBuffer(),
        clock=FailingNowClock(OSError("injected pre-run clock failure"), fail_on_call=1),
        task_spawner=FakeTaskSpawner(),
    )

    receipt = await asyncio.wait_for(session.stop(PttStopSource.SUPERVISOR_INPUT), timeout=0.5)

    assert not receipt.is_complete()
    assert session.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE


@pytest.mark.asyncio
async def test_stop_before_run_cleanup_observer_failure_terminalizes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_wait = asyncio.wait

    async def fail_cleanup_wait(
        fs: Iterable[asyncio.Future[Any]],
        *,
        timeout: float | None = None,
        return_when: str = asyncio.ALL_COMPLETED,
    ) -> tuple[set[asyncio.Future[Any]], set[asyncio.Future[Any]]]:
        tasks = set(fs)
        if tasks and all(
            isinstance(task, asyncio.Task) and task.get_name().startswith("reachy-wake-cleanup-")
            for task in tasks
        ):
            raise OSError("injected pre-run cleanup wait failure")
        return await original_wait(tasks, timeout=timeout, return_when=return_when)

    monkeypatch.setattr(asyncio, "wait", fail_cleanup_wait)
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=HappyWakeTransport(b"\x33\x00\x34\x00"),
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )

    receipt = await asyncio.wait_for(session.stop(PttStopSource.SUPERVISOR_INPUT), timeout=0.5)

    assert not receipt.is_complete()
    assert session.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE


@pytest.mark.asyncio
async def test_run_start_buffer_clear_failure_runs_local_cleanup_and_terminalizes() -> None:
    media = CaptureForbiddenMedia()
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=HappyWakeTransport(b"\x37\x00\x38\x00"),
        playback_buffer=FailingClearBuffer(fail_on_call=1),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )

    outcome = await asyncio.wait_for(session.run(), timeout=0.5)

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert session.final_safety_receipt is not None
    assert not session.final_safety_receipt.owned_buffers_cleared
    assert media.events == ["stop_playback", "stop_motion", "disable_audio_reactive"]
    with pytest.raises(RuntimeError, match="terminal"):
        await session.run()


@pytest.mark.asyncio
async def test_run_start_clock_failure_runs_local_cleanup_and_terminalizes() -> None:
    media = CaptureForbiddenMedia()
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=HappyWakeTransport(b"\x39\x00\x3a\x00"),
        playback_buffer=FakeBuffer(),
        clock=FailingNowClock(OSError("injected run-start clock failure"), fail_on_call=1),
        task_spawner=FakeTaskSpawner(),
    )

    outcome = await asyncio.wait_for(session.run(), timeout=0.5)

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert session.final_safety_receipt is not None
    assert media.events == ["stop_playback", "stop_motion", "disable_audio_reactive"]
    with pytest.raises(RuntimeError, match="terminal"):
        await session.run()


@pytest.mark.asyncio
async def test_run_start_guard_creation_failure_runs_local_cleanup_and_terminalizes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_guard(*args: Any, **kwargs: Any) -> WakePlaybackDuplexGuard:
        del args, kwargs
        raise RuntimeError("injected guard creation failure")

    monkeypatch.setattr(wake_playback_module, "WakePlaybackDuplexGuard", fail_guard)
    media = CaptureForbiddenMedia()
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=HappyWakeTransport(b"\x3b\x00\x3c\x00"),
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )

    outcome = await asyncio.wait_for(session.run(), timeout=0.5)

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert session.final_safety_receipt is not None
    assert session.final_safety_receipt.is_complete()
    assert media.events == ["stop_playback", "stop_motion", "disable_audio_reactive"]


@pytest.mark.asyncio
async def test_run_start_task_setup_failure_runs_local_cleanup_and_terminalizes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_create_task = asyncio.create_task
    captured: list[Any] = []

    def fail_writer_task(
        coro: Coroutine[Any, Any, Any],
        *,
        name: str | None = None,
        context: object | None = None,
    ) -> asyncio.Task[Any]:
        del context
        if name == "reachy-wake-writer":
            captured.append(coro)
            raise RuntimeError("injected writer task creation failure")
        return original_create_task(coro, name=name)

    monkeypatch.setattr(asyncio, "create_task", fail_writer_task)
    media = CaptureForbiddenMedia()
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=HappyWakeTransport(b"\x3d\x00\x3e\x00"),
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )

    outcome = await asyncio.wait_for(session.run(), timeout=0.5)

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert session.final_safety_receipt is not None
    assert session.final_safety_receipt.is_complete()
    assert media.events == ["stop_playback", "stop_motion", "disable_audio_reactive"]
    assert captured
    assert captured[0].cr_frame is None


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
@pytest.mark.parametrize(
    "factory_failure",
    (
        RuntimeError("injected cleanup task creation failure"),
        asyncio.CancelledError(),
    ),
)
async def test_active_concurrent_stop_cleanup_spawn_failure_shares_inline_receipt(
    monkeypatch: pytest.MonkeyPatch,
    factory_failure: BaseException,
) -> None:
    captured = _fail_cleanup_task_creation(monkeypatch, factory_failure)
    transport = CloseOrderProviderDelayTransport()
    media = CaptureForbiddenMedia()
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
        first = asyncio.create_task(session.stop(PttStopSource.SUPERVISOR_INPUT))
        second = asyncio.create_task(session.stop(PttStopSource.SUPERVISOR_INPUT))

        first_receipt, second_receipt = await asyncio.wait_for(
            asyncio.gather(first, second), timeout=0.5
        )
        outcome = await asyncio.wait_for(run_task, timeout=0.5)

        assert first_receipt is second_receipt
        assert first_receipt is session.final_safety_receipt
        assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
        assert session.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
        assert not transport.closed_before_receipt
        assert media.events == ["stop_playback", "stop_motion", "disable_audio_reactive"]
        expected_cleanup_control = (
            ControlKind.ERROR
            if isinstance(factory_failure, asyncio.CancelledError)
            else ControlKind.STOP
        )
        assert _edge_controls(transport) == [
            ControlKind.SESSION_READY,
            expected_cleanup_control,
            ControlKind.SAFETY_RECEIPT,
        ]
        assert len(captured) == 1
        assert captured[0].cr_frame is None
    finally:
        if not run_task.done():
            run_task.cancel()
            await asyncio.gather(run_task, return_exceptions=True)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "factory_failure",
    (
        RuntimeError("injected cleanup task creation failure"),
        asyncio.CancelledError(),
    ),
)
async def test_active_stop_waits_for_runtime_inline_cleanup_spawn_failure(
    monkeypatch: pytest.MonkeyPatch,
    factory_failure: BaseException,
) -> None:
    captured = _fail_cleanup_task_creation(monkeypatch, factory_failure)
    transport = CloseOrderEofBeforeOpenTransport()
    media = CancellationResistantCleanupMedia("playback")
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
        await _wait_for_media_event(media, "stop_playback")
        first = asyncio.create_task(session.stop(PttStopSource.SUPERVISOR_INPUT))
        second = asyncio.create_task(session.stop(PttStopSource.SUPERVISOR_INPUT))
        await asyncio.sleep(0)

        assert not first.done()
        assert not second.done()

        media.release_cleanup.set()
        first_receipt, second_receipt = await asyncio.wait_for(
            asyncio.gather(first, second), timeout=0.5
        )
        outcome = await asyncio.wait_for(run_task, timeout=0.5)

        assert first_receipt is second_receipt
        assert first_receipt is session.final_safety_receipt
        assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
        assert session.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
        assert not transport.closed_before_receipt
        assert media.events == ["stop_playback", "stop_motion", "audio_reactive"]
        assert _edge_controls(transport) == [ControlKind.ERROR, ControlKind.SAFETY_RECEIPT]
        assert len(captured) == 1
        assert captured[0].cr_frame is None
    finally:
        media.release_cleanup.set()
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
async def test_run_cancellation_during_cleanup_does_not_cancel_cleanup_task(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(wake_playback_module, "_TEARDOWN_SECONDS", 0.01)
    media = CancellationResistantCleanupMedia("playback")
    transport = CancelAwareProviderDelayTransport()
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

        run_task.cancel()

        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(run_task, timeout=0.5)
        assert not media.cancel_seen.is_set()

        media.release_cleanup.set()
        await asyncio.wait_for(media.cleanup_finished.wait(), timeout=0.5)
    finally:
        media.release_cleanup.set()
        if not run_task.done():
            run_task.cancel()
            await asyncio.gather(run_task, return_exceptions=True)


@pytest.mark.asyncio
async def test_request_cleanup_factory_cancelled_error_runs_inline_and_preserves_cancellation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_create_task = asyncio.create_task
    captured: list[Any] = []

    def cancel_cleanup_task(
        coro: Coroutine[Any, Any, Any],
        *,
        name: str | None = None,
        context: object | None = None,
    ) -> asyncio.Task[Any]:
        del context
        if name == "reachy-wake-cleanup":
            captured.append(coro)
            raise asyncio.CancelledError()
        return original_create_task(coro, name=name)

    monkeypatch.setattr(asyncio, "create_task", cancel_cleanup_task)
    transport = CancelAwareProviderDelayTransport()
    media = CaptureForbiddenMedia()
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

        run_task.cancel()

        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(run_task, timeout=0.5)
        assert session.final_outcome is PttSessionOutcome.CANCELLED
        assert session.final_safety_receipt is not None
        assert session.final_safety_receipt.is_complete()
        assert media.events == ["stop_playback", "stop_motion", "disable_audio_reactive"]
        assert captured
        assert captured[0].cr_frame is None
        assert _edge_controls(transport) == [
            ControlKind.SESSION_READY,
            ControlKind.CANCEL,
            ControlKind.SAFETY_RECEIPT,
        ]
    finally:
        if not run_task.done():
            run_task.cancel()
            await asyncio.gather(run_task, return_exceptions=True)


@pytest.mark.asyncio
async def test_cancelled_stop_waiter_does_not_cancel_shared_cleanup() -> None:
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
        stop_task = asyncio.create_task(session.stop(PttStopSource.SUPERVISOR_INPUT))
        await asyncio.wait_for(transport.stop_sent.wait(), timeout=0.2)

        stop_task.cancel()

        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(stop_task, timeout=0.5)
        outcome = await asyncio.wait_for(run_task, timeout=0.5)

        assert outcome is PttSessionOutcome.CANCELLED
        assert session.final_safety_receipt is not None
        assert session.final_safety_receipt.is_complete()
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
async def test_cleanup_control_send_failure_continues_local_cleanup_and_receipt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stop_send_attempted = _fail_edge_control_encoding_on(
        monkeypatch,
        ControlKind.STOP,
        OSError("injected cleanup control send failure"),
    )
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

        receipt = await asyncio.wait_for(
            session.stop(PttStopSource.SUPERVISOR_INPUT),
            timeout=0.5,
        )
        outcome = await asyncio.wait_for(run_task, timeout=0.5)

        assert stop_send_attempted.is_set()
        assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
        assert receipt.is_complete()
        assert session.final_safety_receipt is receipt
        assert media.events == ["stop_playback", "stop_motion", "disable_audio_reactive"]
        assert _edge_controls(transport) == [
            ControlKind.SESSION_READY,
            ControlKind.SAFETY_RECEIPT,
        ]
    finally:
        if not run_task.done():
            run_task.cancel()
            await asyncio.gather(run_task, return_exceptions=True)


@pytest.mark.asyncio
async def test_scalar_fatal_cleanup_control_send_is_preserved_after_receipt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fatal = _FatalProbe("private-cleanup-control-fatal")
    error_send_attempted = _fail_edge_control_encoding_on(
        monkeypatch,
        ControlKind.ERROR,
        fatal,
    )
    media = CaptureForbiddenMedia()
    transport = EofBeforeOpenTransport()
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )

    with pytest.raises(_FatalProbe) as failure:
        await asyncio.wait_for(session.run(), timeout=0.5)

    assert failure.value is fatal
    assert error_send_attempted.is_set()
    assert session.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert session.final_safety_receipt is not None
    assert session.final_safety_receipt.is_complete()
    assert media.events == ["stop_playback", "stop_motion", "disable_audio_reactive"]
    assert _edge_controls(transport) == [ControlKind.SAFETY_RECEIPT]
    assert transport.closed


@pytest.mark.asyncio
async def test_run_cancellation_keeps_priority_over_scalar_fatal_transport_close() -> None:
    fatal = _FatalProbe("private-cancel-close-fatal")
    transport = FatalCloseCancelAwareTransport(fatal)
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
    assert transport.close_started.is_set()
    assert session.final_outcome is PttSessionOutcome.CANCELLED
    assert session.final_safety_receipt is not None
    assert session.final_safety_receipt.is_complete()
    assert _edge_controls(transport) == [
        ControlKind.SESSION_READY,
        ControlKind.CANCEL,
        ControlKind.SAFETY_RECEIPT,
    ]


@pytest.mark.asyncio
async def test_first_scalar_fatal_keeps_priority_over_teardown_transport_close() -> None:
    original = _FatalProbe("private-open-playback-fatal")
    teardown = _FatalProbe("private-teardown-close-fatal")
    transport = FatalCloseReceiptMirroringTransport(b"\x23\x00\x24\x00", teardown)
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=FatalPlaybackMedia("open", original),
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )

    with pytest.raises(_FatalProbe) as failure:
        await asyncio.wait_for(session.run(), timeout=0.5)

    assert failure.value is original
    assert transport.close_started.is_set()
    assert session.final_outcome is PttSessionOutcome.PLAYBACK_FAILED
    assert session.final_safety_receipt is not None
    assert session.final_safety_receipt.is_complete()
    assert ControlKind.SAFETY_RECEIPT in _edge_controls(transport)


@pytest.mark.asyncio
async def test_cleanup_task_creation_failure_terminalizes_conservatively(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_create_task = asyncio.create_task

    def fail_cleanup_task(
        coro: Coroutine[Any, Any, Any],
        *,
        name: str | None = None,
        context: object | None = None,
    ) -> asyncio.Task[Any]:
        del context
        if name == "reachy-wake-cleanup":
            coro.close()
            raise RuntimeError("injected cleanup task creation failure")
        return original_create_task(coro, name=name)

    monkeypatch.setattr(asyncio, "create_task", fail_cleanup_task)
    media = CaptureForbiddenMedia()
    transport = EofBeforeOpenTransport()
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
    assert session.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert session.final_safety_receipt is not None
    assert session.final_safety_receipt.is_complete()
    assert media.events == ["stop_playback", "stop_motion", "disable_audio_reactive"]
    assert _edge_controls(transport) == [ControlKind.ERROR, ControlKind.SAFETY_RECEIPT]


@pytest.mark.asyncio
async def test_cleanup_sequence_buffer_clear_failure_terminalizes_after_local_cleanup() -> None:
    media = CaptureForbiddenMedia()
    transport = ReceiptAckWakeTransport(b"\x29\x00\x2a\x00", accepted=True)
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=transport,
        playback_buffer=FailingClearBuffer(fail_on_call=2),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )

    outcome = await asyncio.wait_for(session.run(), timeout=0.5)

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert session.final_safety_receipt is not None
    assert not session.final_safety_receipt.owned_buffers_cleared
    assert media.events == [
        "open_playback",
        "write_playback:4",
        "close_playback",
        "stop_playback",
        "stop_motion",
        "disable_audio_reactive",
    ]
    assert ControlKind.SAFETY_RECEIPT in _edge_controls(transport)


@pytest.mark.asyncio
async def test_cleanup_observer_wait_failure_terminalizes_without_leaking_tasks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_wait = asyncio.wait

    async def fail_cleanup_wait(
        fs: Iterable[asyncio.Future[Any]],
        *,
        timeout: float | None = None,
        return_when: str = asyncio.ALL_COMPLETED,
    ) -> tuple[set[asyncio.Future[Any]], set[asyncio.Future[Any]]]:
        tasks = set(fs)
        if tasks and all(
            isinstance(task, asyncio.Task) and task.get_name().startswith("reachy-wake-cleanup-")
            for task in tasks
        ):
            raise OSError("injected cleanup wait failure")
        return await original_wait(tasks, timeout=timeout, return_when=return_when)

    monkeypatch.setattr(asyncio, "wait", fail_cleanup_wait)
    transport = ReceiptAckWakeTransport(b"\x2b\x00\x2c\x00", accepted=True)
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
    assert not session.final_safety_receipt.is_complete()
    assert ControlKind.SAFETY_RECEIPT in _edge_controls(transport)
    leaked = [
        task
        for task in asyncio.all_tasks()
        if task is not asyncio.current_task()
        and task.get_name().startswith("reachy-wake-cleanup-")
        and not task.done()
    ]
    assert leaked == []


@pytest.mark.asyncio
async def test_cleanup_observer_wait_failure_retains_cancellation_resistant_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(wake_playback_module, "_TEARDOWN_SECONDS", 0.01)
    original_wait = asyncio.wait
    cleanup_wait_failures = 0

    async def fail_initial_cleanup_wait(
        fs: Iterable[asyncio.Future[Any]],
        *,
        timeout: float | None = None,
        return_when: str = asyncio.ALL_COMPLETED,
    ) -> tuple[set[asyncio.Future[Any]], set[asyncio.Future[Any]]]:
        nonlocal cleanup_wait_failures
        tasks = set(fs)
        if (
            cleanup_wait_failures == 0
            and tasks
            and all(
                isinstance(task, asyncio.Task)
                and task.get_name().startswith("reachy-wake-cleanup-")
                for task in tasks
            )
        ):
            cleanup_wait_failures += 1
            await asyncio.sleep(0)
            raise OSError("injected cleanup wait failure")
        return await original_wait(tasks, timeout=timeout, return_when=return_when)

    monkeypatch.setattr(asyncio, "wait", fail_initial_cleanup_wait)
    media = CancellationResistantCleanupMedia("playback")
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=HappyWakeTransport(b"\x3f\x00\x40\x00"),
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )
    stop_task = asyncio.create_task(session.stop(PttStopSource.SUPERVISOR_INPUT))
    try:
        receipt = await asyncio.wait_for(stop_task, timeout=0.5)

        assert not receipt.is_complete()
        assert session.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
        assert media.cancel_seen.is_set()
        assert not media.cleanup_finished.is_set()

        media.release_cleanup.set()
        await asyncio.wait_for(media.cleanup_finished.wait(), timeout=0.5)
    finally:
        media.release_cleanup.set()
        if not stop_task.done():
            stop_task.cancel()
            await asyncio.gather(stop_task, return_exceptions=True)


@pytest.mark.asyncio
async def test_retained_cleanup_late_ordinary_exception_is_observed_without_loop_leak(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(wake_playback_module, "_TEARDOWN_SECONDS", 0.01)
    original_wait = asyncio.wait
    cleanup_wait_failures = 0

    async def fail_initial_cleanup_wait(
        fs: Iterable[asyncio.Future[Any]],
        *,
        timeout: float | None = None,
        return_when: str = asyncio.ALL_COMPLETED,
    ) -> tuple[set[asyncio.Future[Any]], set[asyncio.Future[Any]]]:
        nonlocal cleanup_wait_failures
        tasks = set(fs)
        if (
            cleanup_wait_failures == 0
            and tasks
            and all(
                isinstance(task, asyncio.Task)
                and task.get_name().startswith("reachy-wake-cleanup-")
                for task in tasks
            )
        ):
            cleanup_wait_failures += 1
            await asyncio.sleep(0)
            raise OSError("injected cleanup wait failure")
        return await original_wait(tasks, timeout=timeout, return_when=return_when)

    monkeypatch.setattr(asyncio, "wait", fail_initial_cleanup_wait)
    loop = asyncio.get_running_loop()
    original_exception_handler = loop.get_exception_handler()
    late_contexts: list[dict[str, Any]] = []

    def record_late_exception(
        event_loop: asyncio.AbstractEventLoop,
        context: dict[str, Any],
    ) -> None:
        del event_loop
        late_contexts.append(context)

    loop.set_exception_handler(record_late_exception)
    media = LateFailingCancellationResistantCleanupMedia(
        "playback",
        OSError("injected retained cleanup late failure"),
    )
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=HappyWakeTransport(b"\x57\x00\x58\x00"),
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )
    stop_task = asyncio.create_task(session.stop(PttStopSource.SUPERVISOR_INPUT))
    try:
        receipt = await asyncio.wait_for(stop_task, timeout=0.5)

        assert not receipt.is_complete()
        assert session.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
        assert media.cancel_seen.is_set()
        retained_task = next(iter(session._retained_cleanup_tasks))
        assert retained_task.get_name() == "reachy-wake-cleanup-playback"
        assert not retained_task.done()

        media.release_cleanup.set()
        await asyncio.wait_for(media.cleanup_finished.wait(), timeout=0.5)
        await asyncio.sleep(0)

        assert retained_task.done()
        assert retained_task not in session._retained_cleanup_tasks
        repeat = await asyncio.wait_for(
            session.stop(PttStopSource.SUPERVISOR_INPUT),
            timeout=0.5,
        )
        assert repeat is receipt

        del retained_task
        gc.collect()
        await asyncio.sleep(0)

        assert late_contexts == []
    finally:
        loop.set_exception_handler(original_exception_handler)
        media.release_cleanup.set()
        if not stop_task.done():
            stop_task.cancel()
            await asyncio.gather(stop_task, return_exceptions=True)
        retained_tasks = list(session._retained_cleanup_tasks)
        for task in retained_tasks:
            if not task.done():
                task.cancel()
        if retained_tasks:
            await asyncio.gather(*retained_tasks, return_exceptions=True)


@pytest.mark.asyncio
async def test_retained_cleanup_late_scalar_fatal_is_observed_and_deferred(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(wake_playback_module, "_TEARDOWN_SECONDS", 0.01)
    original_wait = asyncio.wait
    cleanup_wait_failures = 0

    async def fail_initial_cleanup_wait(
        fs: Iterable[asyncio.Future[Any]],
        *,
        timeout: float | None = None,
        return_when: str = asyncio.ALL_COMPLETED,
    ) -> tuple[set[asyncio.Future[Any]], set[asyncio.Future[Any]]]:
        nonlocal cleanup_wait_failures
        tasks = set(fs)
        if (
            cleanup_wait_failures == 0
            and tasks
            and all(
                isinstance(task, asyncio.Task)
                and task.get_name().startswith("reachy-wake-cleanup-")
                for task in tasks
            )
        ):
            cleanup_wait_failures += 1
            await asyncio.sleep(0)
            raise OSError("injected cleanup wait failure")
        return await original_wait(tasks, timeout=timeout, return_when=return_when)

    monkeypatch.setattr(asyncio, "wait", fail_initial_cleanup_wait)
    loop = asyncio.get_running_loop()
    original_exception_handler = loop.get_exception_handler()
    late_contexts: list[dict[str, Any]] = []

    def record_late_exception(
        event_loop: asyncio.AbstractEventLoop,
        context: dict[str, Any],
    ) -> None:
        del event_loop
        late_contexts.append(context)

    loop.set_exception_handler(record_late_exception)
    late_fatal = _FatalProbe("private-retained-cleanup-late-fatal")
    media = LateFailingCancellationResistantCleanupMedia("playback", late_fatal)
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=HappyWakeTransport(b"\x59\x00\x5a\x00"),
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )
    stop_task = asyncio.create_task(session.stop(PttStopSource.SUPERVISOR_INPUT))
    try:
        receipt = await asyncio.wait_for(stop_task, timeout=0.5)

        assert not receipt.is_complete()
        assert session.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
        assert media.cancel_seen.is_set()
        retained_task = next(iter(session._retained_cleanup_tasks))
        assert retained_task.get_name() == "reachy-wake-cleanup-playback"
        assert not retained_task.done()

        media.release_cleanup.set()
        await asyncio.wait_for(media.cleanup_finished.wait(), timeout=0.5)
        await asyncio.sleep(0)

        assert retained_task.done()
        assert retained_task not in session._retained_cleanup_tasks
        with pytest.raises(_FatalProbe) as failure:
            await asyncio.wait_for(
                session.stop(PttStopSource.SUPERVISOR_INPUT),
                timeout=0.5,
            )
        assert failure.value is late_fatal

        del retained_task
        gc.collect()
        await asyncio.sleep(0)

        assert late_contexts == []
    finally:
        loop.set_exception_handler(original_exception_handler)
        media.release_cleanup.set()
        if not stop_task.done():
            stop_task.cancel()
            await asyncio.gather(stop_task, return_exceptions=True)
        retained_tasks = list(session._retained_cleanup_tasks)
        for task in retained_tasks:
            if not task.done():
                task.cancel()
        if retained_tasks:
            await asyncio.gather(*retained_tasks, return_exceptions=True)


@pytest.mark.asyncio
async def test_cleanup_observer_cancellation_retains_cancellation_resistant_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(wake_playback_module, "_TEARDOWN_SECONDS", 0.01)
    media = CancellationResistantCleanupMedia("playback")
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=HappyWakeTransport(b"\x41\x00\x42\x00"),
        playback_buffer=FakeBuffer(),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )
    stop_task = asyncio.create_task(session.stop(PttStopSource.SUPERVISOR_INPUT))
    try:
        await _wait_for_media_event(media, "stop_playback")

        cleanup_task = session._cleanup_task  # pyright: ignore[reportPrivateUsage]
        assert cleanup_task is not None
        cleanup_task.cancel()

        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(stop_task, timeout=0.5)
        assert media.cancel_seen.is_set()
        assert not media.cleanup_finished.is_set()

        media.release_cleanup.set()
        await asyncio.wait_for(media.cleanup_finished.wait(), timeout=0.5)
    finally:
        media.release_cleanup.set()
        if not stop_task.done():
            stop_task.cancel()
            await asyncio.gather(stop_task, return_exceptions=True)


@pytest.mark.asyncio
async def test_false_close_playback_result_fails_playback_cleanup() -> None:
    transport = ReceiptMirroringWakeTransport(b"\x25\x00\x26\x00")
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=FalseClosePlaybackMedia(),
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
async def test_playback_buffer_append_error_requests_cleanup() -> None:
    media = CaptureForbiddenMedia()
    transport = ReceiptAckWakeTransport(b"\x43\x00\x44\x00", accepted=True)
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=media,
        transport=transport,
        playback_buffer=FailingAppendBuffer(OSError("injected append failure")),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )

    outcome = await asyncio.wait_for(session.run(), timeout=0.5)

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert session.final_safety_receipt is not None
    assert session.final_safety_receipt.is_complete()
    assert media.events == [
        "open_playback",
        "close_playback",
        "stop_playback",
        "stop_motion",
        "disable_audio_reactive",
    ]
    assert ControlKind.ERROR in _edge_controls(transport)


@pytest.mark.asyncio
async def test_playback_buffer_take_scalar_fatal_keeps_priority_over_teardown_close() -> None:
    original = _FatalProbe("private-buffer-take-fatal")
    teardown = _FatalProbe("private-buffer-take-teardown-fatal")
    transport = FatalCloseReceiptMirroringTransport(b"\x45\x00\x46\x00", teardown)
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=transport,
        playback_buffer=FailingTakeBuffer(original),
        clock=FakeClock(),
        task_spawner=FakeTaskSpawner(),
    )

    with pytest.raises(_FatalProbe) as failure:
        await asyncio.wait_for(session.run(), timeout=0.5)

    assert failure.value is original
    assert transport.close_started.is_set()
    assert session.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert session.final_safety_receipt is not None
    assert session.final_safety_receipt.is_complete()
    assert ControlKind.ERROR in _edge_controls(transport)


@pytest.mark.asyncio
async def test_scalar_fatal_ack_deadline_clock_failure_is_preserved_after_receipt() -> None:
    fatal = _FatalProbe("private-ack-clock-fatal")
    transport = ReceiptAckWakeTransport(b"\x27\x00\x28\x00", accepted=None)
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=FailingSleepClock(fatal, fail_deadline=13.5),
        task_spawner=FakeTaskSpawner(),
    )

    with pytest.raises(_FatalProbe) as failure:
        await asyncio.wait_for(session.run(), timeout=0.5)

    assert failure.value is fatal
    assert session.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert session.final_safety_receipt is not None
    assert session.final_safety_receipt.is_complete()


@pytest.mark.asyncio
async def test_handshake_deadline_clock_error_sanitizes_cleanup_incomplete() -> None:
    transport = SilentOpenTransport()
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=FailingSleepClock(OSError("injected handshake clock failure"), fail_deadline=15.0),
        task_spawner=FakeTaskSpawner(),
    )

    outcome = await asyncio.wait_for(session.run(), timeout=0.5)

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert session.final_safety_receipt is not None
    assert session.final_safety_receipt.is_complete()
    assert _edge_controls(transport) == [ControlKind.ERROR, ControlKind.SAFETY_RECEIPT]


@pytest.mark.asyncio
async def test_watchdog_clock_error_sanitizes_cleanup_incomplete() -> None:
    transport = SilentOpenTransport()
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=FailingSleepClock(OSError("injected watchdog clock failure"), fail_deadline=320.0),
        task_spawner=FakeTaskSpawner(),
    )

    outcome = await asyncio.wait_for(session.run(), timeout=0.5)

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert session.final_safety_receipt is not None
    assert session.final_safety_receipt.is_complete()
    assert _edge_controls(transport) == [ControlKind.ERROR, ControlKind.SAFETY_RECEIPT]


@pytest.mark.asyncio
async def test_watchdog_scalar_fatal_keeps_priority_over_teardown_transport_close() -> None:
    original = _FatalProbe("private-watchdog-clock-fatal")
    teardown = _FatalProbe("private-watchdog-teardown-close-fatal")
    transport = FatalCloseCancelAwareTransport(teardown)
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=transport,
        playback_buffer=FakeBuffer(),
        clock=FailingSleepClock(original, fail_deadline=320.0),
        task_spawner=FakeTaskSpawner(),
    )

    with pytest.raises(_FatalProbe) as failure:
        await asyncio.wait_for(session.run(), timeout=0.5)

    assert failure.value is original
    assert transport.close_started.is_set()
    assert session.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert session.final_safety_receipt is not None
    assert session.final_safety_receipt.is_complete()


@pytest.mark.asyncio
async def test_request_cleanup_clock_failure_terminalizes_conservatively() -> None:
    session = ReachyWakePlaybackSession(
        turn_id=TURN_ID,
        media=CaptureForbiddenMedia(),
        transport=EofBeforeOpenTransport(),
        playback_buffer=FakeBuffer(),
        clock=FailingNowClock(OSError("injected cleanup clock failure"), fail_on_call=2),
        task_spawner=FakeTaskSpawner(),
    )

    outcome = await asyncio.wait_for(session.run(), timeout=0.5)

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert session.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert session.final_safety_receipt is not None
    assert session.final_safety_receipt.is_complete()


@pytest.mark.asyncio
async def test_teardown_wait_failure_does_not_override_caller_cancellation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_wait = asyncio.wait

    async def fail_teardown_wait(
        fs: Iterable[asyncio.Future[Any]],
        *,
        timeout: float | None = None,
        return_when: str = asyncio.ALL_COMPLETED,
    ) -> tuple[set[asyncio.Future[Any]], set[asyncio.Future[Any]]]:
        tasks = set(fs)
        if tasks and any(
            isinstance(task, asyncio.Task)
            and task.get_name()
            in {
                "reachy-wake-reader",
                "reachy-wake-writer",
                "reachy-wake-playback",
                "reachy-wake-watchdog",
            }
            for task in tasks
        ):
            raise OSError("injected teardown wait failure")
        return await original_wait(tasks, timeout=timeout, return_when=return_when)

    monkeypatch.setattr(asyncio, "wait", fail_teardown_wait)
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
