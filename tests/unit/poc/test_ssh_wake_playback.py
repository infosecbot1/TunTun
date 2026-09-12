from __future__ import annotations

import asyncio
from pathlib import Path
from uuid import UUID

import pytest
from tuntun_contracts.poc.framing import (
    MAX_FEED_BYTES,
    TRANSPORT_AUDIO_FORMAT,
    ControlFrame,
    FrameDecoder,
    PcmFrame,
    PttControl,
    PttInputMode,
    PttSafetyReceipt,
    PttSessionOutcome,
    encode_control_frame,
    encode_pcm_frame,
)
from tuntun_core.adapters.reachy.commissioning import (
    ReachyA05CommissioningRepository,
    ReachyA05CommissioningStateV1,
    ReachyA05StateStatus,
)
from tuntun_core.adapters.reachy.ssh_forced import SshDispatcherResponse
from tuntun_core.adapters.reachy.ssh_wake_playback import (
    SshWakePlaybackBridge,
    SshWakePlaybackBridgeError,
)
from tuntun_core.services.poc.ports import PttSendCommit

from tests.fixtures.reachy_a05_commissioning import (
    private_repository,
    publish_state_with_status,
    valid_expectation,
)

TURN_ID = UUID("69000000-0000-4000-8000-abcdef000001")
OPERATION_ID = UUID("69000000-0000-4000-8000-abcdef000002")


def _active_repository(
    tmp_path: Path,
) -> tuple[ReachyA05CommissioningRepository, ReachyA05CommissioningStateV1]:
    repository = private_repository(tmp_path)
    state = publish_state_with_status(repository, ReachyA05StateStatus.ACTIVE)
    return repository, state


def _complete_receipt() -> PttSafetyReceipt:
    return PttSafetyReceipt(
        turn_id=TURN_ID,
        new_capture_rejected=True,
        recording_stopped=True,
        playback_stopped=True,
        motion_stopped=True,
        audio_reactive_disabled=True,
        owned_buffers_cleared=True,
    )


class _DuplexProcess:
    def __init__(self, inbound: list[bytes]) -> None:
        self.inbound = list(inbound)
        self.writes: list[bytes] = []
        self.closed = 0

    async def write(self, data: bytes) -> None:
        self.writes.append(data)

    async def read(self, max_bytes: int) -> bytes:
        assert 1 <= max_bytes <= MAX_FEED_BYTES
        if not self.inbound:
            return b""
        return self.inbound.pop(0)

    async def close(self) -> None:
        self.closed += 1


class _CloseFailingProcess(_DuplexProcess):
    async def close(self) -> None:
        self.closed += 1
        raise RuntimeError("private close detail")


class _AdmittedThenCancelledProcess(_DuplexProcess):
    async def write(self, data: bytes) -> None:
        self.writes.append(data)
        if len(self.writes) == 1:
            raise asyncio.CancelledError


class _FatalSignal(BaseException):
    pass


class _FatalReadProcess(_DuplexProcess):
    def __init__(self, fatal: BaseException) -> None:
        super().__init__([])
        self.fatal = fatal

    async def read(self, max_bytes: int) -> bytes:
        assert 1 <= max_bytes <= MAX_FEED_BYTES
        raise self.fatal


class _FatalWriteProcess(_DuplexProcess):
    def __init__(self, fatal: BaseException) -> None:
        super().__init__([])
        self.fatal = fatal

    async def write(self, data: bytes) -> None:
        self.writes.append(data)
        raise self.fatal


class _BlockingCloseProcess(_DuplexProcess):
    def __init__(self, inbound: list[bytes]) -> None:
        super().__init__(inbound)
        self.close_started = asyncio.Event()
        self.release_close = asyncio.Event()

    async def close(self) -> None:
        self.closed += 1
        self.close_started.set()
        await self.release_close.wait()


class _WriteFailureFatalCloseProcess(_DuplexProcess):
    def __init__(self, fatal: BaseException) -> None:
        super().__init__([])
        self.fatal = fatal

    async def write(self, data: bytes) -> None:
        self.writes.append(data)
        raise RuntimeError("private write detail")

    async def close(self) -> None:
        self.closed += 1
        raise self.fatal


class _FakeStdin:
    def __init__(self) -> None:
        self.writes: list[bytes] = []
        self.events: list[str] = []

    def write(self, data: bytes) -> None:
        self.events.append("write")
        self.writes.append(data)

    async def drain(self) -> None:
        self.events.append("drain")

    def close(self) -> None:
        self.events.append("stdin.close")

    async def wait_closed(self) -> None:
        self.events.append("stdin.wait_closed")


class _BytesStdout:
    def __init__(self, body: bytes) -> None:
        self.body = bytearray(body)

    async def readexactly(self, count: int) -> bytes:
        if len(self.body) < count:
            partial = bytes(self.body)
            self.body.clear()
            raise asyncio.IncompleteReadError(partial=partial, expected=count)
        result = bytes(self.body[:count])
        del self.body[:count]
        return result

    async def read(self, count: int = -1) -> bytes:
        if not self.body:
            return b""
        if count < 0:
            count = len(self.body)
        result = bytes(self.body[:count])
        del self.body[:count]
        return result


class _SpawnedProcess:
    def __init__(self, stdout: bytes) -> None:
        self.stdin = _FakeStdin()
        self.stdout = _BytesStdout(stdout)
        self.stderr = _BytesStdout(b"private child stderr")
        self.pid = 99682
        self.returncode: int | None = None

    async def wait(self) -> int:
        if self.returncode is None:
            self.returncode = 0
        return self.returncode


def _ready_response(*, generation: int, turn_id: UUID = TURN_ID) -> bytes:
    return SshDispatcherResponse(
        version=1,
        operation_id=OPERATION_ID,
        ok=True,
        state_generation=generation,
        status="active",
        payload={
            "input_mode": PttInputMode.REACHY_LOCAL.value,
            "ready": True,
            "turn_id": str(turn_id),
        },
    ).to_wire_bytes()


def _decode_one(raw: bytes) -> ControlFrame | PcmFrame:
    decoder = FrameDecoder()
    frames = decoder.feed(raw)
    decoder.finish()
    assert len(frames) == 1
    return frames[0]


@pytest.mark.asyncio
async def test_connect_binds_run_wake_playback_to_exact_turn_and_generation(
    tmp_path: Path,
) -> None:
    repository, state = _active_repository(tmp_path)
    generation = state.deployment.state_generation
    cleanup_receipt = encode_control_frame(
        sequence=0,
        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
    )
    process = _SpawnedProcess(_ready_response(generation=generation) + cleanup_receipt)

    async def factory(*_argv: str, **_kwargs: object) -> _SpawnedProcess:
        return process

    bridge = await SshWakePlaybackBridge.connect(
        repository,
        turn_id=TURN_ID,
        operation_id=OPERATION_ID,
        expected_state_generation=generation,
        expectation=valid_expectation(state),
        process_factory=factory,
    )

    assert len(process.stdin.writes) == 1
    request = process.stdin.writes[0]
    assert b'"verb":"run_wake_playback"' in request
    assert f'"expected_state_generation":{generation}'.encode() in request
    assert f'"turn_id":"{TURN_ID}"'.encode() in request
    assert "stdin.close" not in process.stdin.events

    await bridge.close()
    assert "stdin.close" in process.stdin.events


@pytest.mark.asyncio
async def test_connect_rejects_stale_captured_generation_before_dispatch(
    tmp_path: Path,
) -> None:
    repository, state = _active_repository(tmp_path)
    generation = state.deployment.state_generation
    process = _SpawnedProcess(b"")

    async def factory(*_argv: str, **_kwargs: object) -> _SpawnedProcess:
        return process

    with pytest.raises(SshWakePlaybackBridgeError):
        await SshWakePlaybackBridge.connect(
            repository,
            turn_id=TURN_ID,
            operation_id=OPERATION_ID,
            expected_state_generation=generation + 1,
            expectation=valid_expectation(state),
            process_factory=factory,
        )

    assert process.stdin.writes == []
    assert "stdin.close" in process.stdin.events


@pytest.mark.asyncio
async def test_connect_rejects_invalid_generation_without_spawning(tmp_path: Path) -> None:
    repository, state = _active_repository(tmp_path)
    spawned = False

    async def factory(*_argv: str, **_kwargs: object) -> _SpawnedProcess:
        nonlocal spawned
        spawned = True
        return _SpawnedProcess(b"")

    with pytest.raises(SshWakePlaybackBridgeError):
        await SshWakePlaybackBridge.connect(
            repository,
            turn_id=TURN_ID,
            operation_id=OPERATION_ID,
            expected_state_generation=0,
            expectation=valid_expectation(state),
            process_factory=factory,
        )

    assert spawned is False


@pytest.mark.asyncio
async def test_wake_playback_bridge_admits_only_exact_playback_flow() -> None:
    session_ready = encode_control_frame(
        sequence=0,
        control=PttControl.session_ready(TURN_ID, PttInputMode.REACHY_LOCAL),
    )
    receipt = encode_control_frame(
        sequence=1,
        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
    )
    process = _DuplexProcess([session_ready, receipt])
    bridge = SshWakePlaybackBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        expected_generation=7,
    )
    core_frames = (
        encode_control_frame(
            sequence=0,
            control=PttControl.session_open(TURN_ID, PttInputMode.REACHY_LOCAL),
        ),
        encode_control_frame(
            sequence=1,
            control=PttControl.playback_start(TURN_ID, TRANSPORT_AUDIO_FORMAT),
        ),
        encode_pcm_frame(turn_id=TURN_ID, sequence=2, pcm=b"\x01\x00\x02\x00"),
        encode_control_frame(sequence=3, control=PttControl.playback_end(TURN_ID)),
    )

    assert await bridge.send(core_frames[0], priority=True) is PttSendCommit.COMMITTED
    assert await bridge.receive(MAX_FEED_BYTES) == session_ready
    for frame in core_frames[1:]:
        assert await bridge.send(frame, priority=False) is PttSendCommit.COMMITTED
    assert await bridge.receive(MAX_FEED_BYTES) == receipt
    final_ack = encode_control_frame(
        sequence=4,
        control=PttControl.safety_ack(TURN_ID, accepted=True),
    )
    assert await bridge.send(final_ack, priority=True) is PttSendCommit.COMMITTED

    assert bridge.final_outcome is PttSessionOutcome.COMPLETED
    assert bridge.final_safety_receipt == _complete_receipt()
    assert [_decode_one(frame) for frame in process.writes] == [
        *(_decode_one(frame) for frame in core_frames),
        _decode_one(final_ack),
    ]
    await bridge.close()
    await bridge.close()
    assert process.closed == 1


@pytest.mark.asyncio
async def test_wake_playback_bridge_rejects_capture_control_and_closes() -> None:
    process = _DuplexProcess([])
    bridge = SshWakePlaybackBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        expected_generation=7,
    )
    capture = encode_control_frame(
        sequence=0,
        control=PttControl.capture_start(TURN_ID, TRANSPORT_AUDIO_FORMAT),
    )

    with pytest.raises(SshWakePlaybackBridgeError):
        await bridge.send(capture, priority=False)

    assert process.closed == 1


@pytest.mark.asyncio
async def test_wake_playback_bridge_rejects_edge_pcm_and_closes() -> None:
    edge_pcm = encode_pcm_frame(
        turn_id=TURN_ID,
        sequence=0,
        pcm=b"\x01\x00",
    )
    process = _DuplexProcess([edge_pcm])
    bridge = SshWakePlaybackBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        expected_generation=7,
    )

    with pytest.raises(SshWakePlaybackBridgeError):
        await bridge.receive(MAX_FEED_BYTES)

    assert process.closed == 1


@pytest.mark.asyncio
async def test_wake_playback_bridge_preserves_edge_stop_outcome_after_ack() -> None:
    session_ready = encode_control_frame(
        sequence=0,
        control=PttControl.session_ready(TURN_ID, PttInputMode.REACHY_LOCAL),
    )
    stop_and_receipt = encode_control_frame(
        sequence=1,
        control=PttControl.stop(TURN_ID),
    ) + encode_control_frame(
        sequence=2,
        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
    )
    process = _DuplexProcess([session_ready, stop_and_receipt])
    bridge = SshWakePlaybackBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        expected_generation=7,
    )
    session_open = encode_control_frame(
        sequence=0,
        control=PttControl.session_open(TURN_ID, PttInputMode.REACHY_LOCAL),
    )

    await bridge.send(session_open, priority=True)
    await bridge.receive(MAX_FEED_BYTES)
    await bridge.receive(MAX_FEED_BYTES)
    final_ack = encode_control_frame(
        sequence=1,
        control=PttControl.safety_ack(TURN_ID, accepted=True),
    )
    await bridge.send(final_ack, priority=True)

    assert bridge.final_outcome is PttSessionOutcome.CANCELLED
    await bridge.close()
    assert process.closed == 1


@pytest.mark.asyncio
async def test_wake_playback_send_cancellation_after_admission_is_committed() -> None:
    receipt = encode_control_frame(
        sequence=0,
        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
    )
    process = _AdmittedThenCancelledProcess([receipt])
    bridge = SshWakePlaybackBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        expected_generation=7,
    )
    session_open = encode_control_frame(
        sequence=0,
        control=PttControl.session_open(TURN_ID, PttInputMode.REACHY_LOCAL),
    )

    result = await bridge.send(session_open, priority=False)

    assert result is PttSendCommit.COMMITTED
    assert process.writes[0] == session_open
    assert process.closed == 1


@pytest.mark.asyncio
async def test_wake_playback_public_close_surfaces_process_close_failure() -> None:
    receipt = encode_control_frame(
        sequence=0,
        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
    )
    process = _CloseFailingProcess([receipt])
    bridge = SshWakePlaybackBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        expected_generation=7,
    )

    with pytest.raises(SshWakePlaybackBridgeError) as rejected:
        await bridge.close()

    assert "private close detail" not in repr(rejected.value)
    assert process.closed == 1
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE


@pytest.mark.asyncio
async def test_close_acknowledges_already_received_incomplete_receipt_as_negative() -> None:
    incomplete = _complete_receipt().model_copy(update={"motion_stopped": False})
    session_ready = encode_control_frame(
        sequence=0,
        control=PttControl.session_ready(TURN_ID, PttInputMode.REACHY_LOCAL),
    )
    receipt = encode_control_frame(
        sequence=1,
        control=PttControl.safety_receipt(TURN_ID, incomplete),
    )
    process = _DuplexProcess([session_ready, receipt])
    bridge = SshWakePlaybackBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        expected_generation=7,
    )
    core_frames = (
        encode_control_frame(
            sequence=0,
            control=PttControl.session_open(TURN_ID, PttInputMode.REACHY_LOCAL),
        ),
        encode_control_frame(
            sequence=1,
            control=PttControl.playback_start(TURN_ID, TRANSPORT_AUDIO_FORMAT),
        ),
        encode_pcm_frame(turn_id=TURN_ID, sequence=2, pcm=b"\x01\x00"),
        encode_control_frame(sequence=3, control=PttControl.playback_end(TURN_ID)),
    )

    await bridge.send(core_frames[0], priority=True)
    await bridge.receive(MAX_FEED_BYTES)
    for frame in core_frames[1:]:
        await bridge.send(frame, priority=False)
    await bridge.receive(MAX_FEED_BYTES)
    with pytest.raises(SshWakePlaybackBridgeError):
        await bridge.close()

    final = _decode_one(process.writes[-1])
    assert isinstance(final, ControlFrame)
    assert final.control == PttControl.safety_ack(TURN_ID, accepted=False)
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert process.closed == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ("read", "write"))
async def test_scalar_fatal_stream_failure_is_rethrown_after_process_cleanup(
    operation: str,
) -> None:
    fatal = _FatalSignal()
    process: _DuplexProcess = (
        _FatalReadProcess(fatal) if operation == "read" else _FatalWriteProcess(fatal)
    )
    bridge = SshWakePlaybackBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        expected_generation=7,
    )
    session_open = encode_control_frame(
        sequence=0,
        control=PttControl.session_open(TURN_ID, PttInputMode.REACHY_LOCAL),
    )

    with pytest.raises(_FatalSignal) as raised:
        if operation == "read":
            await bridge.receive(MAX_FEED_BYTES)
        else:
            await bridge.send(session_open, priority=True)

    assert raised.value is fatal
    assert process.closed == 1
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE


@pytest.mark.asyncio
async def test_calling_close_synchronously_fences_future_send_before_await() -> None:
    receipt = encode_control_frame(
        sequence=0,
        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
    )
    process = _DuplexProcess([receipt])
    bridge = SshWakePlaybackBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        expected_generation=7,
    )
    frame = encode_control_frame(
        sequence=0,
        control=PttControl.session_open(TURN_ID, PttInputMode.REACHY_LOCAL),
    )

    close_awaitable = bridge.close()
    with pytest.raises(SshWakePlaybackBridgeError):
        await bridge.send(frame, priority=True)
    await close_awaitable

    assert process.writes[0] != frame
    assert process.closed == 1


@pytest.mark.asyncio
async def test_cancelled_close_waiter_cannot_cancel_shared_process_cleanup() -> None:
    receipt = encode_control_frame(
        sequence=0,
        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
    )
    process = _BlockingCloseProcess([receipt])
    bridge = SshWakePlaybackBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        expected_generation=7,
    )
    first = asyncio.create_task(bridge.close())
    await asyncio.wait_for(process.close_started.wait(), timeout=0.2)

    first.cancel()
    with pytest.raises(asyncio.CancelledError):
        await first
    assert process.closed == 1

    second = asyncio.create_task(bridge.close())
    await asyncio.sleep(0)
    assert not second.done()
    process.release_close.set()
    await asyncio.wait_for(second, timeout=0.2)

    assert process.closed == 1


@pytest.mark.asyncio
async def test_public_close_without_safety_receipt_reports_cleanup_incomplete() -> None:
    process = _DuplexProcess([])
    bridge = SshWakePlaybackBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        expected_generation=7,
    )

    with pytest.raises(SshWakePlaybackBridgeError):
        await bridge.close()

    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert process.closed == 1


@pytest.mark.asyncio
async def test_scalar_fatal_cleanup_failure_displaces_ordinary_stream_error() -> None:
    fatal = _FatalSignal()
    process = _WriteFailureFatalCloseProcess(fatal)
    bridge = SshWakePlaybackBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        expected_generation=7,
    )
    session_open = encode_control_frame(
        sequence=0,
        control=PttControl.session_open(TURN_ID, PttInputMode.REACHY_LOCAL),
    )

    with pytest.raises(_FatalSignal) as raised:
        await bridge.send(session_open, priority=True)

    assert raised.value is fatal
    assert process.closed == 1
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE


@pytest.mark.asyncio
async def test_peer_eof_returns_empty_after_fail_closed_process_cleanup() -> None:
    process = _DuplexProcess([])
    bridge = SshWakePlaybackBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        expected_generation=7,
    )

    received = await bridge.receive(MAX_FEED_BYTES)

    assert received == b""
    assert process.closed == 1
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE


@pytest.mark.asyncio
async def test_close_discards_partial_inbound_decoder_state() -> None:
    partial = encode_pcm_frame(turn_id=TURN_ID, sequence=0, pcm=b"\x01\x00")[:-1]
    process = _DuplexProcess([partial])
    bridge = SshWakePlaybackBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        expected_generation=7,
    )

    assert await bridge.receive(MAX_FEED_BYTES) == partial

    with pytest.raises(SshWakePlaybackBridgeError):
        await bridge.close()

    assert process.closed == 1
    assert bridge._receive_decoder._buffer == bytearray()  # noqa: SLF001
    assert bridge._receive_decoder._header is None  # noqa: SLF001
