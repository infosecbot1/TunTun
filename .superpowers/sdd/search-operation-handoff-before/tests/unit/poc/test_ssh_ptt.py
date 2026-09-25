from __future__ import annotations

import asyncio
import inspect
import os
import signal
from pathlib import Path
from uuid import UUID

import pytest
from tuntun_contracts.poc.framing import (
    PREFIX,
    ControlFrame,
    FrameDecoder,
    FrameKind,
    PttControl,
    PttErrorReason,
    PttInputMode,
    PttSafetyReceipt,
    PttSessionOutcome,
    encode_control_frame,
)
from tuntun_core.adapters.reachy.commissioning import (
    ReachyA05CommissioningRepository,
    ReachyA05CommissioningStateV1,
    ReachyA05StateStatus,
)
from tuntun_core.adapters.reachy.production_ptt import (
    ReachyLivePttSafetyAuthority,
    ReachyLivePttSafetyError,
)
from tuntun_core.adapters.reachy.ssh_forced import (
    SshBridgeError,
    SshBridgeErrorCode,
    SshDispatcherResponse,
)
from tuntun_core.adapters.reachy.ssh_ptt import SshPttBridge, SshPttBridgeError
from tuntun_core.services.poc.deadlines import DeadlineGuard
from tuntun_core.services.poc.ports import PttSendCommit
from tuntun_core.services.poc.session_supervisor import CorePttSessionSupervisor
from tuntun_core.services.privacy.operation_lifetime import (
    CoverageFaultCode,
    PrivacyOperationTracker,
)

from tests.fixtures.reachy_a05_commissioning import (
    private_repository,
    publish_state_with_status,
    valid_expectation,
)

OPERATION_ID = UUID("51000000-0000-4000-8000-000000000001")
TURN_ID = UUID("52000000-0000-4000-8000-000000000001")


def _active_repository(
    tmp_path: Path,
) -> tuple[ReachyA05CommissioningRepository, ReachyA05CommissioningStateV1]:
    repository = private_repository(tmp_path)
    state = publish_state_with_status(repository, ReachyA05StateStatus.ACTIVE)
    return repository, state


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


class _AckFailingStdin(_FakeStdin):
    def write(self, data: bytes) -> None:
        if b'"kind":"safety_ack"' in data:
            self.events.append("ack.write_failed")
            raise BrokenPipeError
        super().write(data)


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


class _CancelOnReadStdout(_BytesStdout):
    async def read(self, count: int = -1) -> bytes:
        if self.body:
            return await super().read(count)
        raise asyncio.CancelledError


class _FakeProcess:
    def __init__(self, stdout: bytes) -> None:
        self.stdin = _FakeStdin()
        self.stdout = _BytesStdout(stdout)
        self.stderr = _BytesStdout(b"edge secret stderr")
        self.pid = 99661
        self.returncode: int | None = None
        self.wait_calls = 0

    async def wait(self) -> int:
        self.wait_calls += 1
        if self.returncode is None:
            raise TimeoutError
        return self.returncode


class _AckFailingProcess(_FakeProcess):
    def __init__(self, stdout: bytes) -> None:
        super().__init__(stdout)
        self.stdin = _AckFailingStdin()


class _CancelOnReadProcess(_FakeProcess):
    def __init__(self, stdout: bytes) -> None:
        super().__init__(stdout)
        self.stdout = _CancelOnReadStdout(stdout)


class _SyntheticBridgeProcess:
    def __init__(
        self,
        reads: list[bytes],
        *,
        ack_error: BaseException | None = None,
    ) -> None:
        self.reads = reads
        self.ack_error = ack_error
        self.writes: list[bytes] = []
        self.events: list[tuple[str, bytes | None]] = []
        self.read_calls = 0
        self.close_calls = 0

    async def write(self, data: bytes) -> None:
        if (
            self.ack_error is not None
            and _decode_control_frame(data).control.kind.value == "safety_ack"
        ):
            self.events.append(("ack_error", data))
            raise self.ack_error
        self.events.append(("write", data))
        self.writes.append(data)

    async def read(self, _max_bytes: int) -> bytes:
        self.events.append(("read", None))
        self.read_calls += 1
        return self.reads.pop(0) if self.reads else b""

    async def close(self) -> None:
        self.events.append(("close", None))
        self.close_calls += 1


class _PendingAckCloseFailingProcess(_SyntheticBridgeProcess):
    def __init__(self, reads: list[bytes], *, cancel_ack: bool) -> None:
        super().__init__(reads)
        self.cancel_ack = cancel_ack
        self.ack_started = asyncio.Event()
        self.release_ack = asyncio.Event()

    async def write(self, data: bytes) -> None:
        if _decode_control_frame(data).control.kind.value != "safety_ack":
            await super().write(data)
            return
        self.events.append(("ack_pending", data))
        self.writes.append(data)
        self.ack_started.set()
        await self.release_ack.wait()
        if self.cancel_ack:
            raise asyncio.CancelledError
        self.events.append(("ack_complete", data))

    async def close(self) -> None:
        self.events.append(("close", None))
        self.close_calls += 1
        raise SshBridgeError(SshBridgeErrorCode.IO_TIMEOUT)


def _exit_after_sigkill(
    monkeypatch: pytest.MonkeyPatch,
    fake_process: _FakeProcess,
    signals: list[int] | None = None,
) -> None:
    def killpg(_pid: int, sig: int) -> None:
        if signals is not None:
            signals.append(sig)
        if sig == signal.SIGKILL:
            fake_process.returncode = -sig

    monkeypatch.setattr(os, "getpgid", lambda pid: pid)
    monkeypatch.setattr(os, "killpg", killpg)


def _ready_response(
    *,
    operation_id: UUID = OPERATION_ID,
    state_generation: int = 3,
) -> bytes:
    return SshDispatcherResponse(
        version=1,
        operation_id=operation_id,
        ok=True,
        state_generation=state_generation,
        status="active",
        payload={"ready": True, "input_mode": PttInputMode.REACHY_LOCAL.value},
    ).to_wire_bytes()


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


def _decode_control_frame(raw: bytes) -> ControlFrame:
    decoder = FrameDecoder()
    frames = decoder.feed(raw)
    decoder.finish()
    assert len(frames) == 1
    frame = frames[0]
    assert isinstance(frame, ControlFrame)
    return frame


def _accepted_safety_acks(writes: list[bytes]) -> list[bytes]:
    return [
        raw
        for raw in writes
        if _decode_control_frame(raw).control == PttControl.safety_ack(TURN_ID, accepted=True)
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("finish", ("eof", "explicit_close"))
async def test_ptt_bridge_retains_received_receipt_until_cleanup_ack(finish: str) -> None:
    error = encode_control_frame(
        sequence=0,
        control=PttControl.error(TURN_ID, PttErrorReason.PLAYBACK_FAILED),
    )
    receipt = encode_control_frame(
        sequence=0,
        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
    )
    process = _SyntheticBridgeProcess([receipt])
    bridge = SshPttBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        input_mode=PttInputMode.REACHY_LOCAL,
        expected_generation=3,
    )

    assert await bridge.send(error, priority=True) is PttSendCommit.COMMITTED
    assert await bridge.receive(65_536) == receipt
    assert bridge.final_safety_receipt == _complete_receipt()

    if finish == "eof":
        assert await bridge.receive(65_536) == b""
    else:
        await bridge.close(reason=PttErrorReason.PLAYBACK_FAILED)

    assert bridge.final_safety_receipt == _complete_receipt()
    accepted_acks = _accepted_safety_acks(process.writes)
    assert len(accepted_acks) == 1
    ack_event = process.events.index(("write", accepted_acks[0]))
    assert ack_event < process.events.index(("close", None))
    assert bridge.final_outcome is not PttSessionOutcome.CLEANUP_INCOMPLETE
    assert process.read_calls == (2 if finish == "eof" else 1)
    assert process.close_calls == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("poison", ("wrong_turn", "duplicate", "bad_sequence", "malformed"))
async def test_ptt_bridge_never_reuses_cached_receipt_after_protocol_poison(
    poison: str,
) -> None:
    other_turn = UUID("52000000-0000-4000-8000-000000000002")
    error = encode_control_frame(
        sequence=0,
        control=PttControl.error(TURN_ID, PttErrorReason.PLAYBACK_FAILED),
    )
    receipt = encode_control_frame(
        sequence=0,
        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
    )
    poison_frames = {
        "wrong_turn": encode_control_frame(
            sequence=1,
            control=PttControl.cancel(other_turn),
        ),
        "duplicate": receipt,
        "bad_sequence": encode_control_frame(
            sequence=2,
            control=PttControl.cancel(TURN_ID),
        ),
        "malformed": PREFIX.pack(
            b"BAD!",
            1,
            FrameKind.CONTROL,
            0,
            1,
            1,
            TURN_ID.bytes,
        )
        + b"x",
    }
    process = _SyntheticBridgeProcess([receipt, poison_frames[poison]])
    bridge = SshPttBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        input_mode=PttInputMode.REACHY_LOCAL,
        expected_generation=3,
    )

    await bridge.send(error, priority=True)
    await bridge.receive(65_536)
    with pytest.raises(SshPttBridgeError):
        await bridge.receive(65_536)

    assert bridge.final_safety_receipt == _complete_receipt()
    assert _accepted_safety_acks(process.writes) == []
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert process.close_calls == 1


@pytest.mark.asyncio
async def test_ptt_bridge_never_reuses_cached_receipt_after_send_decode_error() -> None:
    error = encode_control_frame(
        sequence=0,
        control=PttControl.error(TURN_ID, PttErrorReason.PLAYBACK_FAILED),
    )
    receipt = encode_control_frame(
        sequence=0,
        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
    )
    malformed = (
        PREFIX.pack(
            b"BAD!",
            1,
            FrameKind.CONTROL,
            0,
            1,
            1,
            TURN_ID.bytes,
        )
        + b"x"
    )
    process = _SyntheticBridgeProcess([receipt])
    bridge = SshPttBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        input_mode=PttInputMode.REACHY_LOCAL,
        expected_generation=3,
    )

    await bridge.send(error, priority=True)
    await bridge.receive(65_536)
    with pytest.raises(SshPttBridgeError):
        await bridge.send(malformed, priority=True)

    assert bridge.final_safety_receipt == _complete_receipt()
    assert _accepted_safety_acks(process.writes) == []
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert process.close_calls == 1


@pytest.mark.asyncio
async def test_ptt_bridge_never_reuses_cached_receipt_after_truncated_frame_at_eof() -> None:
    error = encode_control_frame(
        sequence=0,
        control=PttControl.error(TURN_ID, PttErrorReason.PLAYBACK_FAILED),
    )
    receipt = encode_control_frame(
        sequence=0,
        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
    )
    process = _SyntheticBridgeProcess([receipt, receipt[:10]])
    bridge = SshPttBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        input_mode=PttInputMode.REACHY_LOCAL,
        expected_generation=3,
    )

    await bridge.send(error, priority=True)
    await bridge.receive(65_536)
    assert await bridge.receive(65_536) == receipt[:10]
    with pytest.raises(SshPttBridgeError):
        await bridge.receive(65_536)

    assert bridge.final_safety_receipt == _complete_receipt()
    assert _accepted_safety_acks(process.writes) == []
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert process.close_calls == 1


@pytest.mark.asyncio
async def test_ptt_bridge_never_reuses_cached_receipt_after_truncated_frame_at_close() -> None:
    error = encode_control_frame(
        sequence=0,
        control=PttControl.error(TURN_ID, PttErrorReason.PLAYBACK_FAILED),
    )
    receipt = encode_control_frame(
        sequence=0,
        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
    )
    process = _SyntheticBridgeProcess([receipt, receipt[:10]])
    bridge = SshPttBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        input_mode=PttInputMode.REACHY_LOCAL,
        expected_generation=3,
    )

    await bridge.send(error, priority=True)
    await bridge.receive(65_536)
    assert await bridge.receive(65_536) == receipt[:10]
    await bridge.close(reason=PttErrorReason.PLAYBACK_FAILED)

    assert bridge.final_safety_receipt == _complete_receipt()
    assert _accepted_safety_acks(process.writes) == []
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert process.close_calls == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("poison", ("wrong_turn", "duplicate", "bad_sequence"))
async def test_ptt_bridge_validates_trailing_frames_in_cleanup_receipt_batch(
    poison: str,
) -> None:
    other_turn = UUID("52000000-0000-4000-8000-000000000999")
    receipt = encode_control_frame(
        sequence=0,
        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
    )
    poison_frames = {
        "wrong_turn": encode_control_frame(
            sequence=1,
            control=PttControl.cancel(other_turn),
        ),
        "duplicate": encode_control_frame(
            sequence=1,
            control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
        ),
        "bad_sequence": encode_control_frame(
            sequence=2,
            control=PttControl.cancel(TURN_ID),
        ),
    }
    process = _SyntheticBridgeProcess([receipt + poison_frames[poison]])
    bridge = SshPttBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        input_mode=PttInputMode.REACHY_LOCAL,
        expected_generation=3,
    )

    await bridge.close(reason=PttErrorReason.TURN_CANCELLED)

    assert bridge.final_safety_receipt == _complete_receipt()
    assert _accepted_safety_acks(process.writes) == []
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert process.read_calls == 1
    assert process.close_calls == 1


@pytest.mark.asyncio
async def test_ptt_bridge_accepts_fragmented_receipt_with_valid_trailing_control() -> None:
    receipt = encode_control_frame(
        sequence=0,
        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
    )
    cancel = encode_control_frame(
        sequence=1,
        control=PttControl.cancel(TURN_ID),
    )
    process = _SyntheticBridgeProcess([receipt[:10], receipt[10:] + cancel])
    bridge = SshPttBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        input_mode=PttInputMode.REACHY_LOCAL,
        expected_generation=3,
    )

    await bridge.close(reason=PttErrorReason.TURN_CANCELLED)

    assert bridge.final_safety_receipt == _complete_receipt()
    assert len(_accepted_safety_acks(process.writes)) == 1
    assert bridge.final_outcome is PttSessionOutcome.CANCELLED
    assert process.read_calls == 2
    assert process.close_calls == 1


@pytest.mark.asyncio
async def test_ptt_bridge_missing_receipt_cannot_produce_positive_ack() -> None:
    process = _SyntheticBridgeProcess([])
    bridge = SshPttBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        input_mode=PttInputMode.REACHY_LOCAL,
        expected_generation=3,
    )

    await bridge.close(reason=PttErrorReason.TURN_CANCELLED)

    assert bridge.final_safety_receipt is None
    assert _accepted_safety_acks(process.writes) == []
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert process.close_calls == 1


@pytest.mark.asyncio
async def test_ptt_bridge_cached_incomplete_receipt_is_only_acknowledged_negative() -> None:
    incomplete = _complete_receipt().model_copy(update={"motion_stopped": False})
    error = encode_control_frame(
        sequence=0,
        control=PttControl.error(TURN_ID, PttErrorReason.PLAYBACK_FAILED),
    )
    receipt = encode_control_frame(
        sequence=0,
        control=PttControl.safety_receipt(TURN_ID, incomplete),
    )
    process = _SyntheticBridgeProcess([receipt])
    bridge = SshPttBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        input_mode=PttInputMode.REACHY_LOCAL,
        expected_generation=3,
    )

    await bridge.send(error, priority=True)
    await bridge.receive(65_536)
    await bridge.close(reason=PttErrorReason.PLAYBACK_FAILED)

    safety_acks = [
        _decode_control_frame(raw).control
        for raw in process.writes
        if _decode_control_frame(raw).control.kind.value == "safety_ack"
    ]
    assert safety_acks == [PttControl.safety_ack(TURN_ID, accepted=False)]
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert process.read_calls == 1
    assert process.close_calls == 1


@pytest.mark.asyncio
async def test_ptt_bridge_public_ack_write_error_cannot_retain_success() -> None:
    error = encode_control_frame(
        sequence=0,
        control=PttControl.error(TURN_ID, PttErrorReason.PLAYBACK_FAILED),
    )
    receipt = encode_control_frame(
        sequence=0,
        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
    )
    process = _SyntheticBridgeProcess(
        [receipt],
        ack_error=SshBridgeError(SshBridgeErrorCode.IO_TIMEOUT),
    )
    bridge = SshPttBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        input_mode=PttInputMode.REACHY_LOCAL,
        expected_generation=3,
    )
    ack = encode_control_frame(
        sequence=1,
        control=PttControl.safety_ack(TURN_ID, accepted=True),
    )

    await bridge.send(error, priority=True)
    await bridge.receive(65_536)
    with pytest.raises(SshPttBridgeError):
        await bridge.send(ack, priority=True)

    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert _accepted_safety_acks(process.writes) == []
    assert process.close_calls == 1


@pytest.mark.asyncio
async def test_ptt_bridge_cleanup_ack_cancellation_is_cleanup_incomplete() -> None:
    error = encode_control_frame(
        sequence=0,
        control=PttControl.error(TURN_ID, PttErrorReason.PLAYBACK_FAILED),
    )
    receipt = encode_control_frame(
        sequence=0,
        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
    )
    process = _SyntheticBridgeProcess([receipt], ack_error=asyncio.CancelledError())
    bridge = SshPttBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        input_mode=PttInputMode.REACHY_LOCAL,
        expected_generation=3,
    )

    await bridge.send(error, priority=True)
    await bridge.receive(65_536)
    with pytest.raises(asyncio.CancelledError):
        await bridge.close(reason=PttErrorReason.PLAYBACK_FAILED)

    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert process.close_calls == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("cancel_ack", (False, True))
async def test_ptt_bridge_late_ack_completion_cannot_overwrite_failed_close(
    cancel_ack: bool,
) -> None:
    error = encode_control_frame(
        sequence=0,
        control=PttControl.error(TURN_ID, PttErrorReason.PLAYBACK_FAILED),
    )
    receipt = encode_control_frame(
        sequence=0,
        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
    )
    process = _PendingAckCloseFailingProcess([receipt], cancel_ack=cancel_ack)
    bridge = SshPttBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        input_mode=PttInputMode.REACHY_LOCAL,
        expected_generation=3,
    )
    ack = encode_control_frame(
        sequence=1,
        control=PttControl.safety_ack(TURN_ID, accepted=True),
    )

    await bridge.send(error, priority=True)
    await bridge.receive(65_536)
    ack_task = asyncio.create_task(bridge.send(ack, priority=True))
    await process.ack_started.wait()

    with pytest.raises(SshPttBridgeError):
        await bridge.close(reason=PttErrorReason.PLAYBACK_FAILED)
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE

    process.release_ack.set()
    assert await ack_task is PttSendCommit.COMMITTED
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert process.close_calls == 1


@pytest.mark.asyncio
async def test_ptt_bridge_sends_run_ptt_then_switches_stdio_to_wire_frames(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    edge_ready = encode_control_frame(
        sequence=0,
        control=PttControl.session_ready(TURN_ID, PttInputMode.REACHY_LOCAL),
    )
    repository, state = _active_repository(tmp_path)
    generation = state.deployment.state_generation
    fake_process = _FakeProcess(_ready_response(state_generation=generation) + edge_ready)

    async def factory(*_argv: str, **_kwargs: object) -> _FakeProcess:
        return fake_process

    bridge = await SshPttBridge.connect(
        repository,
        turn_id=TURN_ID,
        input_mode=PttInputMode.REACHY_LOCAL,
        operation_id=OPERATION_ID,
        expectation=valid_expectation(state),
        process_factory=factory,
    )
    session_open = encode_control_frame(
        sequence=0,
        control=PttControl.session_open(TURN_ID, PttInputMode.REACHY_LOCAL),
    )

    send_commit = await bridge.send(session_open, priority=True)
    received = await bridge.receive(65_536)

    assert b'"verb":"run_ptt"' in fake_process.stdin.writes[0]
    assert b'"operation_id":"51000000-0000-4000-8000-000000000001"' in fake_process.stdin.writes[0]
    assert fake_process.stdin.writes[1] == session_open
    assert send_commit is PttSendCommit.COMMITTED
    assert received == edge_ready
    assert bridge.final_outcome is None
    _exit_after_sigkill(monkeypatch, fake_process)
    await bridge.close(reason=PttErrorReason.TURN_CANCELLED)


@pytest.mark.asyncio
async def test_ptt_bridge_resolves_cancel_after_stream_admission_as_committed() -> None:
    safety_receipt = encode_control_frame(
        sequence=0,
        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
    )

    class AdmittedThenCancelledProcess:
        def __init__(self) -> None:
            self.writes: list[bytes] = []
            self.reads = [safety_receipt]
            self.closed = False

        async def write(self, data: bytes) -> None:
            self.writes.append(data)
            if len(self.writes) == 1:
                raise asyncio.CancelledError

        async def read(self, _max_bytes: int) -> bytes:
            return self.reads.pop(0) if self.reads else b""

        async def close(self) -> None:
            self.closed = True

    process = AdmittedThenCancelledProcess()
    bridge = SshPttBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        input_mode=PttInputMode.REACHY_LOCAL,
        expected_generation=3,
    )
    session_open = encode_control_frame(
        sequence=0,
        control=PttControl.session_open(TURN_ID, PttInputMode.REACHY_LOCAL),
    )

    resolution = await bridge.send(session_open, priority=False)

    assert resolution is PttSendCommit.COMMITTED
    assert process.writes[0] == session_open
    assert process.closed is True


@pytest.mark.asyncio
async def test_ptt_bridge_rejects_malformed_frame_and_sends_protocol_abort_before_close(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bad_frame = PREFIX.pack(b"BAD!", 1, FrameKind.CONTROL, 0, 0, 1, TURN_ID.bytes) + b"x"
    repository, state = _active_repository(tmp_path)
    generation = state.deployment.state_generation
    fake_process = _FakeProcess(_ready_response(state_generation=generation) + bad_frame)

    async def factory(*_argv: str, **_kwargs: object) -> _FakeProcess:
        return fake_process

    bridge = await SshPttBridge.connect(
        repository,
        turn_id=TURN_ID,
        input_mode=PttInputMode.REACHY_LOCAL,
        operation_id=OPERATION_ID,
        expectation=valid_expectation(state),
        process_factory=factory,
    )
    _exit_after_sigkill(monkeypatch, fake_process)

    with pytest.raises(SshPttBridgeError):
        await bridge.receive(65_536)

    abort = _decode_control_frame(fake_process.stdin.writes[-1])
    assert abort.control == PttControl.abort(TURN_ID, PttErrorReason.PROTOCOL_REJECTED)
    assert "stdin.close" in fake_process.stdin.events
    assert "edge secret stderr" not in repr(bridge.stderr_summary)


@pytest.mark.asyncio
async def test_ptt_bridge_local_validation_error_fails_closed_and_tears_down(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository, state = _active_repository(tmp_path)
    generation = state.deployment.state_generation
    fake_process = _FakeProcess(_ready_response(state_generation=generation))
    signals: list[int] = []

    async def factory(*_argv: str, **_kwargs: object) -> _FakeProcess:
        return fake_process

    def killpg(_pid: int, sig: int) -> None:
        signals.append(sig)
        if sig == signal.SIGKILL:
            fake_process.returncode = -sig

    monkeypatch.setattr(os, "getpgid", lambda pid: pid)
    monkeypatch.setattr(os, "killpg", killpg)

    bridge = await SshPttBridge.connect(
        repository,
        turn_id=TURN_ID,
        input_mode=PttInputMode.REACHY_LOCAL,
        operation_id=OPERATION_ID,
        expectation=valid_expectation(state),
        process_factory=factory,
    )

    with pytest.raises(SshPttBridgeError):
        await bridge.receive(0)

    assert "stdin.close" in fake_process.stdin.events
    assert signals == [signal.SIGTERM, signal.SIGKILL]
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE


@pytest.mark.asyncio
async def test_ptt_bridge_close_acknowledges_receipt_before_process_teardown(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    receipt = encode_control_frame(
        sequence=0,
        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
    )
    repository, state = _active_repository(tmp_path)
    generation = state.deployment.state_generation
    fake_process = _FakeProcess(_ready_response(state_generation=generation) + receipt)
    signals: list[int] = []

    async def factory(*_argv: str, **_kwargs: object) -> _FakeProcess:
        return fake_process

    def killpg(_pid: int, sig: int) -> None:
        signals.append(sig)
        if sig == signal.SIGKILL:
            fake_process.returncode = -sig

    monkeypatch.setattr(os, "getpgid", lambda pid: pid)
    monkeypatch.setattr(os, "killpg", killpg)

    bridge = await SshPttBridge.connect(
        repository,
        turn_id=TURN_ID,
        input_mode=PttInputMode.REACHY_LOCAL,
        operation_id=OPERATION_ID,
        expectation=valid_expectation(state),
        process_factory=factory,
    )
    await bridge.close(reason=PttErrorReason.TURN_CANCELLED)
    await bridge.close(reason=PttErrorReason.TURN_CANCELLED)

    abort = _decode_control_frame(fake_process.stdin.writes[1])
    ack = _decode_control_frame(fake_process.stdin.writes[2])
    close_index = fake_process.stdin.events.index("stdin.close")
    assert abort.control == PttControl.abort(TURN_ID, PttErrorReason.TURN_CANCELLED)
    assert ack.control == PttControl.safety_ack(TURN_ID, accepted=True)
    assert fake_process.stdin.events.index("write", 2) < close_index
    assert signals == [signal.SIGTERM, signal.SIGKILL]
    assert bridge.final_outcome is PttSessionOutcome.CANCELLED


@pytest.mark.asyncio
async def test_ptt_bridge_failed_safety_ack_is_cleanup_incomplete(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    receipt = encode_control_frame(
        sequence=0,
        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
    )
    repository, state = _active_repository(tmp_path)
    generation = state.deployment.state_generation
    fake_process = _AckFailingProcess(_ready_response(state_generation=generation) + receipt)

    async def factory(*_argv: str, **_kwargs: object) -> _AckFailingProcess:
        return fake_process

    _exit_after_sigkill(monkeypatch, fake_process)
    bridge = await SshPttBridge.connect(
        repository,
        turn_id=TURN_ID,
        input_mode=PttInputMode.REACHY_LOCAL,
        operation_id=OPERATION_ID,
        expectation=valid_expectation(state),
        process_factory=factory,
    )

    await bridge.close(reason=PttErrorReason.TURN_CANCELLED)

    assert "ack.write_failed" in fake_process.stdin.events
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE


@pytest.mark.asyncio
async def test_ptt_bridge_cancelled_cleanup_closes_process_without_masking_cancellation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository, state = _active_repository(tmp_path)
    generation = state.deployment.state_generation
    fake_process = _CancelOnReadProcess(_ready_response(state_generation=generation))
    signals: list[int] = []

    async def factory(*_argv: str, **_kwargs: object) -> _CancelOnReadProcess:
        return fake_process

    def killpg(_pid: int, sig: int) -> None:
        signals.append(sig)

    monkeypatch.setattr(os, "getpgid", lambda pid: pid)
    monkeypatch.setattr(os, "killpg", killpg)
    bridge = await SshPttBridge.connect(
        repository,
        turn_id=TURN_ID,
        input_mode=PttInputMode.REACHY_LOCAL,
        operation_id=OPERATION_ID,
        expectation=valid_expectation(state),
        process_factory=factory,
    )

    with pytest.raises(asyncio.CancelledError) as cancelled:
        await bridge.close(reason=PttErrorReason.TURN_CANCELLED)

    assert signals == [signal.SIGTERM, signal.SIGKILL]
    assert "stdin.close" in fake_process.stdin.events
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert any("additional SSH process close failure" in note for note in cancelled.value.__notes__)


@pytest.mark.asyncio
async def test_ptt_bridge_close_failure_cannot_later_look_successful(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    receipt = encode_control_frame(
        sequence=0,
        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
    )
    repository, state = _active_repository(tmp_path)
    generation = state.deployment.state_generation
    fake_process = _FakeProcess(_ready_response(state_generation=generation) + receipt)
    signals: list[int] = []

    async def factory(*_argv: str, **_kwargs: object) -> _FakeProcess:
        return fake_process

    monkeypatch.setattr(os, "getpgid", lambda pid: pid)
    monkeypatch.setattr(os, "killpg", lambda _pid, sig: signals.append(sig))
    bridge = await SshPttBridge.connect(
        repository,
        turn_id=TURN_ID,
        input_mode=PttInputMode.REACHY_LOCAL,
        operation_id=OPERATION_ID,
        expectation=valid_expectation(state),
        process_factory=factory,
    )

    with pytest.raises(SshPttBridgeError):
        await bridge.close(reason=PttErrorReason.TURN_CANCELLED)
    with pytest.raises(SshPttBridgeError):
        await bridge.close(reason=PttErrorReason.TURN_CANCELLED)

    assert signals == [signal.SIGTERM, signal.SIGKILL]
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE


class _HeldCloseProcess(_SyntheticBridgeProcess):
    def __init__(self, *, close_error: BaseException | None = None) -> None:
        super().__init__(
            [
                encode_control_frame(
                    sequence=0,
                    control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
                )
            ]
        )
        self.close_entered = asyncio.Event()
        self.close_release = asyncio.Event()
        self.close_cancelled = False
        self.close_error = close_error

    async def close(self) -> None:
        self.close_calls += 1
        self.close_entered.set()
        try:
            await self.close_release.wait()
        except asyncio.CancelledError:
            self.close_cancelled = True
            raise
        if self.close_error is not None:
            raise self.close_error


async def _completed_bridge(process: _SyntheticBridgeProcess) -> SshPttBridge:
    bridge = SshPttBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        input_mode=PttInputMode.REACHY_LOCAL,
        expected_generation=3,
    )
    await bridge.send(
        encode_control_frame(
            sequence=0,
            control=PttControl.error(TURN_ID, PttErrorReason.PLAYBACK_FAILED),
        )
    )
    await bridge.receive(65_536)
    await bridge.send(
        encode_control_frame(
            sequence=1,
            control=PttControl.safety_ack(TURN_ID, accepted=True),
        )
    )
    assert bridge.final_outcome is PttSessionOutcome.COMPLETED
    return bridge


async def _event_loop_turn() -> None:
    reached = asyncio.Event()
    asyncio.get_running_loop().call_soon(reached.set)
    await reached.wait()


@pytest.mark.asyncio
async def test_shared_cleanup_eof_and_explicit_close_join_through_reader_cancellation() -> None:
    process = _HeldCloseProcess()
    bridge = await _completed_bridge(process)
    reader = asyncio.create_task(bridge.receive(65_536))
    await process.close_entered.wait()
    closer = asyncio.create_task(bridge.close())
    try:
        await _event_loop_turn()
        assert not closer.done(), "explicit close returned before EOF cleanup settled"
        reader.cancel("first-reader-cancel")
        await _event_loop_turn()
        reader.cancel("second-reader-cancel")
        await _event_loop_turn()
        assert not reader.done(), "cancelled reader released live cleanup ownership"
        assert not closer.done()
        assert not process.close_cancelled
        assert process.close_calls == 1
    finally:
        process.close_release.set()
        results = await asyncio.gather(reader, closer, return_exceptions=True)
    assert isinstance(results[0], asyncio.CancelledError)
    assert results[1] is None
    assert bridge.final_outcome is PttSessionOutcome.COMPLETED
    assert len(_accepted_safety_acks(process.writes)) == 1


@pytest.mark.asyncio
async def test_shared_cleanup_two_cancelled_waiters_keep_first_cancellation_and_late_failure() -> (
    None
):
    process = _HeldCloseProcess(close_error=RuntimeError("private process detail"))
    bridge = await _completed_bridge(process)
    first = asyncio.create_task(bridge.close())
    await process.close_entered.wait()
    second = asyncio.create_task(bridge.close())
    try:
        await _event_loop_turn()
        for task in (first, second):
            task.cancel("first cancellation")
        await _event_loop_turn()
        for task in (first, second):
            task.cancel("later cancellation")
        await _event_loop_turn()
        assert not first.done()
        assert not second.done()
        assert not process.close_cancelled
    finally:
        process.close_release.set()
        for task in (first, second):
            with pytest.raises(asyncio.CancelledError) as caught:
                await task
            assert caught.value.args == ("first cancellation",)
    with pytest.raises(SshPttBridgeError, match="^ssh-ptt-bridge-rejected$"):
        await bridge.close()
    assert process.close_calls == 1
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE


@pytest.mark.asyncio
@pytest.mark.parametrize("cancel_before_release", (False, True))
async def test_shared_cleanup_completion_cancellation_tie(cancel_before_release: bool) -> None:
    process = _HeldCloseProcess()
    bridge = await _completed_bridge(process)
    closer = asyncio.create_task(bridge.close())
    await process.close_entered.wait()
    if cancel_before_release:
        closer.cancel("completion tie")
        process.close_release.set()
    else:
        process.close_release.set()
        closer.cancel("completion tie")
    with pytest.raises(asyncio.CancelledError) as caught:
        await closer
    assert caught.value.args == ("completion tie",)
    await bridge.close()
    assert not process.close_cancelled
    assert process.close_calls == 1
    assert bridge.final_outcome is PttSessionOutcome.COMPLETED


@pytest.mark.asyncio
@pytest.mark.parametrize("prestart_cancel", (False, True))
async def test_shared_cleanup_setup_failure_uses_one_shared_failed_fallback(
    prestart_cancel: bool,
) -> None:
    process = _HeldCloseProcess()
    bridge = await _completed_bridge(process)
    loop = asyncio.get_running_loop()
    original_factory = loop.get_task_factory()
    factory_calls = 0

    def factory(loop, coroutine, **kwargs):
        nonlocal factory_calls
        factory_calls += 1
        loop.set_task_factory(original_factory)
        if not prestart_cancel:
            raise RuntimeError("private factory detail")
        task = asyncio.Task(coroutine, loop=loop, **kwargs)
        task.cancel()
        return task

    async def close_with_factory() -> None:
        loop.set_task_factory(factory)
        try:
            await bridge.close()
        finally:
            loop.set_task_factory(original_factory)

    closer = asyncio.create_task(close_with_factory())
    await process.close_entered.wait()
    loop.set_task_factory(original_factory)
    observer = asyncio.create_task(bridge.close())
    try:
        await _event_loop_turn()
        assert factory_calls == 1, "bridge did not acquire its shared owner"
        assert not observer.done(), "fallback observer skipped unsettled cleanup"
    finally:
        process.close_release.set()
        results = await asyncio.gather(closer, observer, return_exceptions=True)
        loop.set_task_factory(original_factory)
    assert all(isinstance(result, SshPttBridgeError) for result in results)
    with pytest.raises(SshPttBridgeError):
        await bridge.close()
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert process.close_calls == 1


@pytest.mark.parametrize("scalar", (SystemExit, KeyboardInterrupt))
def test_shared_cleanup_scalar_is_contained_by_actual_safety_authority(scalar) -> None:
    async def scenario() -> None:
        process = _SyntheticBridgeProcess(
            [
                encode_control_frame(
                    sequence=0,
                    control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
                )
            ],
            ack_error=scalar("private cleanup detail"),
        )
        bridge = SshPttBridge(
            process=process,  # type: ignore[arg-type]
            turn_id=TURN_ID,
            input_mode=PttInputMode.REACHY_LOCAL,
            expected_generation=3,
        )
        authority = ReachyLivePttSafetyAuthority()
        # Both stop and binding release must see the cached failure through the
        # authority's actual raw close Task, without terminating this event loop.
        with pytest.raises(ReachyLivePttSafetyError):
            async with authority.bind(turn_id=TURN_ID, bridge=bridge):
                with pytest.raises(ReachyLivePttSafetyError):
                    await authority.stop_all(TURN_ID)
        with pytest.raises(SshPttBridgeError, match="^ssh-ptt-bridge-rejected$"):
            await bridge.close()
        assert process.close_calls == 1
        assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE

    try:
        asyncio.run(scenario())
    except (SystemExit, KeyboardInterrupt):
        pytest.fail("internal cleanup scalar escaped the actual authority close Task")


@pytest.mark.asyncio
async def test_shared_cleanup_retained_parent_keeps_sealed_drain_pending() -> None:
    class Clock:
        def now(self) -> float:
            return asyncio.get_running_loop().time()

        async def sleep_until(self, deadline: float) -> None:
            await asyncio.sleep(max(0, deadline - self.now()))

    process = _HeldCloseProcess()
    bridge = await _completed_bridge(process)
    tracker = PrivacyOperationTracker(None)
    binding = tracker.admit_turn(household_id=OPERATION_ID, turn_id=TURN_ID, permit=None)
    lease = tracker.enter(binding)
    guard = DeadlineGuard(Clock(), operation_attachments=lease.attachments)
    parent = guard._create_attached_task(bridge.close())
    await process.close_entered.wait()
    drain = tracker.seal_turn(binding)
    lease.finish_body()
    try:
        parent.cancel("outer close deadline")
        await _event_loop_turn()
        await _event_loop_turn()
        assert not parent.done(), "retained parent lost its nested cleanup owner"
        with pytest.raises(RuntimeError, match="operation_pending"):
            drain.require_drained()
        assert not process.close_cancelled
    finally:
        process.close_release.set()
        await asyncio.gather(parent, return_exceptions=True)
    await drain.wait(deadline=asyncio.get_running_loop().time() + 1)
    tracker.retire_turn(binding)
    assert tracker._fault is None
    assert not tracker._entries
    assert process.close_calls == 1


@pytest.mark.asyncio
async def test_shared_cleanup_replay_reaches_actual_source_close_fault_callback() -> None:
    process = _HeldCloseProcess(close_error=RuntimeError("private process detail"))
    process.close_release.set()
    bridge = await _completed_bridge(process)
    with pytest.raises(SshPttBridgeError):
        await bridge.receive(65_536)
    tracker = PrivacyOperationTracker(None)
    binding = tracker.admit_turn(household_id=OPERATION_ID, turn_id=TURN_ID, permit=None)
    lease = tracker.enter(binding)
    # Exercise the actual completion-ticket callback independently of the full
    # supervisor's turn startup; its only required state is the exact attachment.
    supervisor = object.__new__(CorePttSessionSupervisor)
    supervisor._operation_attachments = lease.attachments
    parent = asyncio.create_task(bridge.close())
    lease.attachments.retain(parent)
    supervisor._register_source_close(parent)
    drain = tracker.seal_turn(binding)
    lease.finish_body()
    await asyncio.gather(parent, return_exceptions=True)
    await _event_loop_turn()
    with pytest.raises(RuntimeError, match="operation_coverage_unproven"):
        drain.require_drained()
    assert tracker._fault is CoverageFaultCode.SOURCE_CLOSE_UNPROVEN
    assert process.close_calls == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("eager", (False, True))
async def test_shared_cleanup_trusts_terminal_state_including_eager_factory(eager: bool) -> None:
    process = _HeldCloseProcess()
    bridge = await _completed_bridge(process)
    loop = asyncio.get_running_loop()
    original_factory = loop.get_task_factory()
    owner_tasks = []

    class EarlyAwaitTask(asyncio.Task):
        def __await__(self):
            raise AssertionError("owner __await__ must not substitute terminal proof")

    def factory(loop, coroutine, **kwargs):
        task = EarlyAwaitTask(coroutine, loop=loop, eager_start=eager, **kwargs)
        owner_tasks.append(task)
        return task

    async def close_with_factory() -> None:
        loop.set_task_factory(factory)
        try:
            await bridge.close()
        finally:
            loop.set_task_factory(original_factory)

    closer = asyncio.create_task(close_with_factory())
    await process.close_entered.wait()
    loop.set_task_factory(original_factory)
    try:
        assert len(owner_tasks) == 1
        assert not asyncio.Future.done(owner_tasks[0])
        assert not closer.done()
    finally:
        process.close_release.set()
        await closer
        loop.set_task_factory(original_factory)
    assert asyncio.Future.done(owner_tasks[0])
    assert process.close_calls == 1


@pytest.mark.asyncio
async def test_shared_cleanup_internal_owner_cancellation_is_cached_failure() -> None:
    process = _HeldCloseProcess()
    bridge = await _completed_bridge(process)
    closer = asyncio.create_task(bridge.close())
    await process.close_entered.wait()
    assert bridge._cleanup is not None
    assert bridge._cleanup.owner is not None
    bridge._cleanup.owner.cancel("internal cleanup cancellation")
    with pytest.raises(asyncio.CancelledError) as first:
        await closer
    with pytest.raises(asyncio.CancelledError) as replay:
        await bridge.close()
    assert first.value is replay.value
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert process.close_calls == 1


@pytest.mark.asyncio
async def test_shared_cleanup_interrupted_fallback_settles_as_failed_for_observers() -> None:
    process = _HeldCloseProcess()
    bridge = await _completed_bridge(process)
    loop = asyncio.get_running_loop()
    original_factory = loop.get_task_factory()

    def factory(loop, coroutine, **kwargs):
        loop.set_task_factory(original_factory)
        raise RuntimeError("private setup detail")

    async def close_with_factory() -> None:
        loop.set_task_factory(factory)
        try:
            await bridge.close()
        finally:
            loop.set_task_factory(original_factory)

    closer = asyncio.create_task(close_with_factory())
    await process.close_entered.wait()
    observer = asyncio.create_task(bridge.close())
    try:
        await _event_loop_turn()
        assert not observer.done()
        closer.cancel("fallback interrupted")
        with pytest.raises(asyncio.CancelledError) as caught:
            await closer
        assert caught.value.args == ("fallback interrupted",)
        with pytest.raises(SshPttBridgeError):
            await observer
    finally:
        process.close_release.set()
        await asyncio.gather(closer, observer, return_exceptions=True)
        loop.set_task_factory(original_factory)
    with pytest.raises(SshPttBridgeError):
        await bridge.close()
    assert process.close_cancelled
    assert process.close_calls == 1
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE


@pytest.mark.asyncio
async def test_shared_cleanup_primary_error_survives_cancellation_and_hostile_note() -> None:
    class PrimaryError(Exception):
        def add_note(self, _note: str) -> None:
            raise AssertionError("overridden annotation hook must not run")

    primary = PrimaryError("caller-owned detail")
    process = _HeldCloseProcess(close_error=RuntimeError("cleanup detail"))
    bridge = await _completed_bridge(process)

    async def failing_caller() -> None:
        try:
            raise primary
        except PrimaryError:
            await bridge._fail_closed(PttErrorReason.PROTOCOL_REJECTED, primary_error=primary)
            raise

    caller = asyncio.create_task(failing_caller())
    await process.close_entered.wait()
    try:
        caller.cancel("secondary caller cancellation")
        await _event_loop_turn()
        assert not caller.done()
        assert not process.close_cancelled
    finally:
        process.close_release.set()
        result = (await asyncio.gather(caller, return_exceptions=True))[0]
    assert result is primary
    assert primary.__notes__ == ["additional PTT cleanup failure"]
    assert process.close_calls == 1
    with pytest.raises(SshPttBridgeError):
        await bridge.close()


@pytest.mark.asyncio
async def test_shared_cleanup_rejected_eager_factory_does_not_close_live_coroutine() -> None:
    process = _HeldCloseProcess()
    bridge = await _completed_bridge(process)
    loop = asyncio.get_running_loop()
    original_factory = loop.get_task_factory()
    rejected_tasks = []

    def factory(loop, coroutine, **kwargs):
        loop.set_task_factory(original_factory)
        rejected_tasks.append(asyncio.Task(coroutine, loop=loop, eager_start=True, **kwargs))
        raise RuntimeError("rejected after eager start")

    async def close_with_factory() -> None:
        loop.set_task_factory(factory)
        try:
            await bridge.close()
        finally:
            loop.set_task_factory(original_factory)

    closer = asyncio.create_task(close_with_factory())
    await process.close_entered.wait()
    try:
        assert len(rejected_tasks) == 1
        rejected = rejected_tasks[0]
        assert rejected.done() or inspect.getcoroutinestate(rejected.get_coro()) != "CORO_CLOSED"
    finally:
        process.close_release.set()
        await asyncio.gather(closer, return_exceptions=True)
        for task in rejected_tasks:
            if not task.done():
                task.cancel()
        rejected_results = await asyncio.gather(*rejected_tasks, return_exceptions=True)
        loop.set_task_factory(original_factory)
    assert not any(isinstance(result, BaseException) for result in rejected_results)
    assert process.close_calls == 1
    with pytest.raises(SshPttBridgeError):
        await bridge.close()


@pytest.mark.asyncio
async def test_shared_cleanup_eager_owner_cancelled_at_start_gate_uses_failed_fallback() -> None:
    process = _HeldCloseProcess()
    process.close_release.set()
    bridge = await _completed_bridge(process)
    loop = asyncio.get_running_loop()
    original_factory = loop.get_task_factory()
    owner_tasks = []

    def factory(loop, coroutine, **kwargs):
        loop.set_task_factory(original_factory)
        task = asyncio.Task(coroutine, loop=loop, eager_start=True, **kwargs)
        owner_tasks.append(task)
        task.cancel()
        return task

    loop.set_task_factory(factory)
    try:
        with pytest.raises(SshPttBridgeError):
            await bridge.close()
    finally:
        loop.set_task_factory(original_factory)
        await asyncio.gather(*owner_tasks, return_exceptions=True)
    assert len(owner_tasks) == 1
    assert process.close_calls == 1
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE


@pytest.mark.asyncio
@pytest.mark.parametrize("reject_factory", (False, True))
async def test_shared_cleanup_rejects_owner_and_fallback_self_join(reject_factory: bool) -> None:
    class ReentrantProcess(_HeldCloseProcess):
        async def close(self) -> None:
            self.close_calls += 1
            self.close_entered.set()
            await bridge.close()

    process = ReentrantProcess()
    bridge = await _completed_bridge(process)
    loop = asyncio.get_running_loop()
    original_factory = loop.get_task_factory()

    def factory(loop, coroutine, **kwargs):
        loop.set_task_factory(original_factory)
        raise RuntimeError("private setup detail")

    async def close_with_factory() -> None:
        if reject_factory:
            loop.set_task_factory(factory)
        try:
            await bridge.close()
        finally:
            loop.set_task_factory(original_factory)

    closer = asyncio.create_task(close_with_factory())
    await process.close_entered.wait()
    try:
        for _ in range(4):
            await _event_loop_turn()
        assert closer.done(), "cleanup driver recursively joined its own settlement"
        with pytest.raises(SshPttBridgeError):
            await closer
    finally:
        if not closer.done() and bridge._cleanup is not None:
            # Failed RED teardown only: a self-join cannot be unwound by caller
            # cancellation because the production join deliberately resists it.
            bridge._cleanup.settlement.cancel()
        closer.cancel()
        await asyncio.gather(closer, return_exceptions=True)
        loop.set_task_factory(original_factory)
    assert process.close_calls == 1
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE


@pytest.mark.asyncio
@pytest.mark.parametrize("prestart_cancel", (False, True))
async def test_shared_cleanup_failed_setup_still_attempts_protocol_before_process_close(
    prestart_cancel: bool,
) -> None:
    process = _HeldCloseProcess()
    bridge = SshPttBridge(
        process=process,  # type: ignore[arg-type]
        turn_id=TURN_ID,
        input_mode=PttInputMode.REACHY_LOCAL,
        expected_generation=3,
    )
    loop = asyncio.get_running_loop()
    original_factory = loop.get_task_factory()
    factory_calls = 0

    def factory(loop, coroutine, **kwargs):
        nonlocal factory_calls
        factory_calls += 1
        loop.set_task_factory(original_factory)
        if not prestart_cancel:
            raise RuntimeError("private setup detail")
        task = asyncio.Task(coroutine, loop=loop, eager_start=True, **kwargs)
        task.cancel()
        return task

    async def close_with_factory() -> None:
        loop.set_task_factory(factory)
        try:
            await bridge.close()
        finally:
            loop.set_task_factory(original_factory)

    closer = asyncio.create_task(close_with_factory())
    await process.close_entered.wait()
    observer = asyncio.create_task(bridge.close())
    try:
        await _event_loop_turn()
        assert [_decode_control_frame(raw).control.kind.value for raw in process.writes] == [
            "abort",
            "safety_ack",
        ]
        assert bridge.final_safety_receipt == _complete_receipt()
        assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
        assert not observer.done()
    finally:
        process.close_release.set()
        results = await asyncio.gather(closer, observer, return_exceptions=True)
        loop.set_task_factory(original_factory)
    assert all(isinstance(result, SshPttBridgeError) for result in results)
    assert factory_calls == 1
    assert process.close_calls == 1
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE


@pytest.mark.asyncio
async def test_ptt_bridge_negative_or_missing_receipt_fails_closed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    incomplete = _complete_receipt().model_copy(update={"motion_stopped": False})
    receipt = encode_control_frame(
        sequence=0,
        control=PttControl.safety_receipt(TURN_ID, incomplete),
    )
    repository, state = _active_repository(tmp_path)
    generation = state.deployment.state_generation
    fake_process = _FakeProcess(_ready_response(state_generation=generation) + receipt)

    async def factory(*_argv: str, **_kwargs: object) -> _FakeProcess:
        return fake_process

    bridge = await SshPttBridge.connect(
        repository,
        turn_id=TURN_ID,
        input_mode=PttInputMode.REACHY_LOCAL,
        operation_id=OPERATION_ID,
        expectation=valid_expectation(state),
        process_factory=factory,
    )
    _exit_after_sigkill(monkeypatch, fake_process)
    await bridge.close(reason=PttErrorReason.TURN_CANCELLED)

    ack = _decode_control_frame(fake_process.stdin.writes[2])
    assert ack.control == PttControl.safety_ack(TURN_ID, accepted=False)
    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
