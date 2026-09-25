from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Coroutine
from dataclasses import dataclass, field
from typing import Any

import pytest
import tuntun_core.adapters.reachy.production_ptt as production_ptt
from tuntun_contracts.poc.framing import (
    MAX_FEED_BYTES,
    MAX_TRANSPORT_PCM_FRAME_BYTES,
    TRANSPORT_AUDIO_FORMAT,
    ControlFrame,
    FrameDecoder,
    PcmFrame,
    PttInputMode,
    PttSessionOutcome,
)
from tuntun_core.adapters.reachy.ssh_forced import SshStderrSummary
from tuntun_core.adapters.reachy.ssh_ptt import SshPttBridge
from tuntun_core.services.poc.ports import CorePttEvent
from tuntun_edge.poc.reachy_ptt import ReachyPttSession

_CAPTURE_20MS_PCM16 = b"\x01\x00" * 320


class _BytePipe:
    def __init__(self) -> None:
        self._queue: asyncio.Queue[bytes] = asyncio.Queue()
        self._pending = b""
        self._eof_sent = False
        self._eof_received = False

    async def write(self, data: bytes) -> None:
        if type(data) is not bytes or not data or self._eof_sent:
            raise RuntimeError("offline PTT pipe is closed")
        await self._queue.put(data)

    async def read(self, max_bytes: int) -> bytes:
        if type(max_bytes) is not int or not 1 <= max_bytes <= MAX_FEED_BYTES:
            raise RuntimeError("invalid offline PTT read size")
        if self._eof_received:
            return b""
        if not self._pending:
            self._pending = await self._queue.get()
        if not self._pending:
            self._eof_received = True
            return b""
        result = self._pending[:max_bytes]
        self._pending = self._pending[max_bytes:]
        return result

    async def close_writer(self) -> None:
        if self._eof_sent:
            return
        self._eof_sent = True
        await self._queue.put(b"")


class _BoundaryBuffer:
    def __init__(self) -> None:
        self._data = bytearray()

    def append(self, data: bytes) -> None:
        self._data.extend(data)

    def take(self, max_bytes: int) -> bytes:
        result = bytes(self._data[:max_bytes])
        del self._data[:max_bytes]
        return result

    def clear(self) -> bool:
        self._data.clear()
        return True

    def is_empty(self) -> bool:
        return not self._data


class _BoundaryClock:
    def now(self) -> float:
        return asyncio.get_running_loop().time()

    async def sleep_until(self, deadline: float) -> None:
        await asyncio.sleep(max(0.0, deadline - self.now()))


class _BoundarySpawner:
    def start(
        self,
        operation: Coroutine[Any, Any, bool],
        *,
        name: str,
    ) -> asyncio.Task[bool]:
        return asyncio.create_task(operation, name=name)


class BoundaryMedia:
    def __init__(self) -> None:
        self._capture = deque((_CAPTURE_20MS_PCM16,))
        self.playback: list[bytes] = []

    async def open_capture(self, *, output_format: object, max_frame_bytes: int) -> None:
        if output_format != TRANSPORT_AUDIO_FORMAT:
            raise RuntimeError("unexpected offline capture format")
        if max_frame_bytes != MAX_TRANSPORT_PCM_FRAME_BYTES:
            raise RuntimeError("unexpected offline capture frame size")

    async def read_capture(self) -> bytes | None:
        if self._capture:
            return self._capture.popleft()
        await asyncio.Event().wait()
        raise AssertionError("unreachable")

    async def close_capture(self) -> bool:
        return True

    async def open_playback(self, *, input_format: object) -> None:
        if input_format != TRANSPORT_AUDIO_FORMAT:
            raise RuntimeError("unexpected offline playback format")

    async def write_playback(self, pcm: bytes) -> None:
        self.playback.append(pcm)

    async def close_playback(self) -> bool:
        return True

    async def stop_recording(self) -> bool:
        return True

    async def stop_playback(self) -> bool:
        return True

    async def stop_motion(self) -> bool:
        return True

    async def disable_audio_reactive(self) -> bool:
        return True


class ScriptedBoundaryInput:
    def __init__(self, capture_pcm_committed: asyncio.Event) -> None:
        self._capture_pcm_committed = capture_pcm_committed
        self._call_count = 0
        self.closed = False

    async def receive(self) -> CorePttEvent:
        self._call_count += 1
        if self._call_count == 1:
            return CorePttEvent.START
        if self._call_count == 2:
            await self._capture_pcm_committed.wait()
            return CorePttEvent.SUBMIT
        await asyncio.Event().wait()
        raise AssertionError("unreachable")

    async def close(self) -> None:
        self.closed = True


class _BoundaryEdgeTransport:
    def __init__(
        self,
        *,
        core_to_edge: _BytePipe,
        edge_to_core: _BytePipe,
        edge_frames: list[ControlFrame | PcmFrame],
        capture_pcm_committed: asyncio.Event,
    ) -> None:
        self._core_to_edge = core_to_edge
        self._edge_to_core = edge_to_core
        self._edge_frames = edge_frames
        self._capture_pcm_committed = capture_pcm_committed
        self._decoder = FrameDecoder()
        self.closed = False

    async def receive(self, max_bytes: int) -> bytes:
        return await self._core_to_edge.read(max_bytes)

    async def send(self, frame: bytes) -> None:
        decoded = self._decoder.feed(frame)
        self._edge_frames.extend(decoded)
        await self._edge_to_core.write(frame)
        if any(isinstance(item, PcmFrame) for item in decoded):
            self._capture_pcm_committed.set()

    async def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        await self._edge_to_core.close_writer()


class InMemoryPttProcess:
    def __init__(
        self,
        *,
        core_to_edge: _BytePipe,
        edge_to_core: _BytePipe,
        core_frames: list[ControlFrame | PcmFrame],
        edge_frames: list[ControlFrame | PcmFrame],
        capture_pcm_committed: asyncio.Event,
    ) -> None:
        self._core_to_edge = core_to_edge
        self._edge_to_core = edge_to_core
        self._decoder = FrameDecoder()
        self._edge_task: asyncio.Task[PttSessionOutcome] | None = None
        self.capture_pcm_committed = capture_pcm_committed
        self.core_frames = core_frames
        self.edge_frames = edge_frames
        self.closed = False
        self.close_calls = 0

    @property
    def stderr_summary(self) -> SshStderrSummary:
        return SshStderrSummary("empty", 0)

    def own_edge_task(self, task: asyncio.Task[PttSessionOutcome]) -> None:
        if self._edge_task is not None:
            raise RuntimeError("offline edge task already owned")
        self._edge_task = task

    async def write(self, data: bytes) -> None:
        if self.closed:
            raise RuntimeError("offline PTT process is closed")
        self.core_frames.extend(self._decoder.feed(data))
        await self._core_to_edge.write(data)

    async def read(self, max_bytes: int) -> bytes:
        if self.closed:
            raise RuntimeError("offline PTT process is closed")
        return await self._edge_to_core.read(max_bytes)

    async def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        self.close_calls += 1
        await self._core_to_edge.close_writer()
        edge_task = self._edge_task
        if edge_task is None:
            raise RuntimeError("offline edge task is absent")
        await edge_task


@dataclass(slots=True)
class OfflinePttBoundary:
    bridges: list[SshPttBridge] = field(default_factory=list)
    inputs: list[ScriptedBoundaryInput] = field(default_factory=list)
    processes: list[InMemoryPttProcess] = field(default_factory=list)
    media: list[BoundaryMedia] = field(default_factory=list)
    edge_tasks: list[asyncio.Task[PttSessionOutcome]] = field(default_factory=list)
    edge_outcomes: list[PttSessionOutcome] = field(default_factory=list)
    input_created: asyncio.Event = field(default_factory=asyncio.Event)


def install_offline_ptt_boundary(monkeypatch: pytest.MonkeyPatch) -> OfflinePttBoundary:
    boundary = OfflinePttBoundary()

    async def connect(
        _repository: object,
        *,
        turn_id: object,
        input_mode: PttInputMode,
        operation_id: object,
        expectation: object,
        process_factory: object = None,
    ) -> SshPttBridge:
        del operation_id, process_factory
        core_to_edge = _BytePipe()
        edge_to_core = _BytePipe()
        core_frames: list[ControlFrame | PcmFrame] = []
        edge_frames: list[ControlFrame | PcmFrame] = []
        capture_pcm_committed = asyncio.Event()
        media = BoundaryMedia()
        transport = _BoundaryEdgeTransport(
            core_to_edge=core_to_edge,
            edge_to_core=edge_to_core,
            edge_frames=edge_frames,
            capture_pcm_committed=capture_pcm_committed,
        )
        process = InMemoryPttProcess(
            core_to_edge=core_to_edge,
            edge_to_core=edge_to_core,
            core_frames=core_frames,
            edge_frames=edge_frames,
            capture_pcm_committed=capture_pcm_committed,
        )
        edge = ReachyPttSession(
            turn_id=turn_id,  # type: ignore[arg-type]
            input_mode=input_mode,
            media=media,
            transport=transport,
            capture_input=None,
            stop_input=None,
            capture_buffer=_BoundaryBuffer(),
            playback_buffer=_BoundaryBuffer(),
            clock=_BoundaryClock(),
            task_spawner=_BoundarySpawner(),
        )

        async def run_edge() -> PttSessionOutcome:
            outcome = await edge.run()
            boundary.edge_outcomes.append(outcome)
            return outcome

        edge_task = asyncio.create_task(run_edge(), name=f"offline-reachy-ptt:{turn_id}")
        process.own_edge_task(edge_task)
        bridge = SshPttBridge(
            process=process,  # type: ignore[arg-type]
            turn_id=turn_id,  # type: ignore[arg-type]
            input_mode=input_mode,
            expected_generation=expectation.state_generation,  # type: ignore[union-attr]
        )
        boundary.bridges.append(bridge)
        boundary.processes.append(process)
        boundary.media.append(media)
        boundary.edge_tasks.append(edge_task)
        return bridge

    def terminal_input() -> ScriptedBoundaryInput:
        if not boundary.processes:
            raise RuntimeError("offline PTT process is absent")
        input_port = ScriptedBoundaryInput(boundary.processes[-1].capture_pcm_committed)
        boundary.inputs.append(input_port)
        boundary.input_created.set()
        return input_port

    monkeypatch.setattr(production_ptt.SshPttBridge, "connect", connect)
    monkeypatch.setattr(production_ptt, "TerminalPttInput", terminal_input)
    return boundary


__all__ = ["OfflinePttBoundary", "install_offline_ptt_boundary"]
