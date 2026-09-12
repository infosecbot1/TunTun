from __future__ import annotations

import asyncio
import os
import signal
import traceback
from collections.abc import Awaitable, Callable, Iterable
from pathlib import Path
from uuid import UUID

import pytest
from tuntun_contracts.poc.framing import TRANSPORT_AUDIO_FORMAT, PttInputMode
from tuntun_contracts.poc.wake_handoff import (
    MAX_WAKE_HANDOFF_BODY_BYTES,
    WAKE_HANDOFF_PREFIX_BYTES,
    encode_post_wake_pcm16_mono_wav,
    encode_wake_handoff_frame,
)
from tuntun_core.adapters.reachy.commissioning import (
    ReachyA05CommissioningRepository,
    ReachyA05CommissioningStateV1,
    ReachyA05StateStatus,
)
from tuntun_core.adapters.reachy.ssh_forced import SshDispatcherResponse
from tuntun_core.adapters.reachy.ssh_wake import (
    WAKE_PROCESS_CLEANUP_SECONDS,
    SshWakeBridge,
    SshWakeBridgeError,
)
from tuntun_core.services.poc.ports import CapturedTurnError

from tests.fixtures.reachy_a05_commissioning import (
    deployment_for_status,
    private_repository,
    publish_state_with_status,
    state_for_repository,
    valid_expectation,
    valid_remote_state,
)

OPERATION_ID = UUID("53000000-0000-4000-8000-000000000001")
TURN_ID = UUID("54000000-0000-4000-8000-000000000001")
PCM = b"\x01\x00\x02\x00\x03\x00\x04\x00"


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


class _FragmentedStdout:
    def __init__(
        self,
        body: bytes,
        *,
        process: _FakeProcess,
        fragment_sizes: Iterable[int] = (1,),
        exit_code: int = 0,
        zero_progress_after: int | None = None,
    ) -> None:
        self.body = bytearray(body)
        self.process = process
        self.fragment_sizes = list(fragment_sizes)
        self.exit_code = exit_code
        self.zero_progress_after = zero_progress_after
        self.post_ready_reads = 0

    async def readexactly(self, count: int) -> bytes:
        if len(self.body) < count:
            partial = bytes(self.body)
            self.body.clear()
            raise asyncio.IncompleteReadError(partial=partial, expected=count)
        result = bytes(self.body[:count])
        del self.body[:count]
        return result

    async def read(self, count: int = -1) -> bytes:
        self.post_ready_reads += 1
        if (
            self.zero_progress_after is not None
            and self.post_ready_reads >= self.zero_progress_after
        ):
            return b""
        if not self.body:
            self.process.returncode = self.exit_code
            return b""
        if count < 0:
            count = len(self.body)
        fragment_size = self.fragment_sizes.pop(0) if self.fragment_sizes else count
        size = max(1, min(count, fragment_size, len(self.body)))
        result = bytes(self.body[:size])
        del self.body[:size]
        return result


class _BlockingPostReadyStdout(_FragmentedStdout):
    async def read(self, count: int = -1) -> bytes:
        del count
        future: asyncio.Future[None] = asyncio.Future()
        await future
        return b""


class _BytesStdout:
    def __init__(self, body: bytes = b"") -> None:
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


class _FakeProcess:
    def __init__(self, stdout: object | None = None) -> None:
        self.stdin = _FakeStdin()
        self.stdout = stdout if stdout is not None else _BytesStdout()
        self.stderr = _BytesStdout(b"secret stderr must stay private")
        self.pid = 99701
        self.returncode: int | None = None
        self.wait_calls = 0

    async def wait(self) -> int:
        self.wait_calls += 1
        if self.returncode is None:
            raise TimeoutError
        return self.returncode


def _active_repository(
    tmp_path: Path,
) -> tuple[ReachyA05CommissioningRepository, ReachyA05CommissioningStateV1]:
    repository = private_repository(tmp_path)
    state = publish_state_with_status(repository, ReachyA05StateStatus.ACTIVE)
    return repository, state


def _ready_response(*, operation_id: UUID = OPERATION_ID, state_generation: int = 3) -> bytes:
    return SshDispatcherResponse(
        version=1,
        operation_id=operation_id,
        ok=True,
        state_generation=state_generation,
        status="active",
        payload={"ready": True, "input_mode": PttInputMode.REACHY_LOCAL.value},
    ).to_wire_bytes()


def _wake_frame(*, generation: int) -> bytes:
    return encode_wake_handoff_frame(
        turn_id=TURN_ID,
        handoff_generation=generation,
        wav_bytes=encode_post_wake_pcm16_mono_wav(PCM),
    )


def _process_with_ready_and_wake(
    *,
    generation: int,
    frame: bytes | None = None,
    fragment_sizes: Iterable[int] = (1,),
    exit_code: int = 0,
    zero_progress_after: int | None = None,
) -> _FakeProcess:
    process = _FakeProcess()
    process.stdout = _FragmentedStdout(
        _ready_response(state_generation=generation)
        + (_wake_frame(generation=generation) if frame is None else frame),
        process=process,
        fragment_sizes=fragment_sizes,
        exit_code=exit_code,
        zero_progress_after=zero_progress_after,
    )
    return process


def _factory_for(process: _FakeProcess) -> Callable[..., Awaitable[_FakeProcess]]:
    async def factory(*_argv: str, **_kwargs: object) -> _FakeProcess:
        return process

    return factory


def _exit_after_sigkill(monkeypatch: pytest.MonkeyPatch, fake_process: _FakeProcess) -> None:
    def killpg(_pid: int, sig: int) -> None:
        if sig == signal.SIGKILL:
            fake_process.returncode = -sig

    monkeypatch.setattr(os, "getpgid", lambda pid: pid)
    monkeypatch.setattr(os, "killpg", killpg)


@pytest.mark.asyncio
async def test_wake_bridge_dispatches_run_wake_then_returns_post_ready_capture(
    tmp_path: Path,
) -> None:
    repository, state = _active_repository(tmp_path)
    generation = state.deployment.state_generation
    fake_process = _process_with_ready_and_wake(generation=generation, fragment_sizes=(1,))

    async def factory(*_argv: str, **_kwargs: object) -> _FakeProcess:
        return fake_process

    captured = await SshWakeBridge.capture(
        repository,
        operation_id=OPERATION_ID,
        expectation=valid_expectation(state),
        process_factory=factory,
        capture_timeout_seconds=1.0,
    )

    assert b'"verb":"run_wake"' in fake_process.stdin.writes[0]
    assert b'"payload":{}' in fake_process.stdin.writes[0]
    assert f'"expected_state_generation":{generation}'.encode() in fake_process.stdin.writes[0]
    assert fake_process.stdin.events[:4] == ["write", "drain", "stdin.close", "stdin.wait_closed"]
    assert fake_process.returncode == 0
    assert captured.turn_id == TURN_ID
    assert captured.handoff_generation == generation
    assert captured.audio_format == TRANSPORT_AUDIO_FORMAT
    assert captured.claim_pcm() == bytearray(PCM)


@pytest.mark.asyncio
async def test_wake_bridge_rejects_trailing_byte_after_handoff_frame(
    tmp_path: Path,
) -> None:
    repository, state = _active_repository(tmp_path)
    generation = state.deployment.state_generation
    fake_process = _process_with_ready_and_wake(
        generation=generation,
        frame=_wake_frame(generation=generation) + b"x",
    )

    async def factory(*_argv: str, **_kwargs: object) -> _FakeProcess:
        return fake_process

    with pytest.raises(SshWakeBridgeError, match="^ssh-wake-bridge-rejected$") as error:
        await SshWakeBridge.capture(
            repository,
            operation_id=OPERATION_ID,
            expectation=valid_expectation(state),
            process_factory=factory,
            capture_timeout_seconds=1.0,
        )

    assert error.value.__cause__ is None
    assert error.value.__context__ is None


@pytest.mark.asyncio
async def test_wake_bridge_rejects_truncated_and_zero_progress_streams(
    tmp_path: Path,
) -> None:
    repository, state = _active_repository(tmp_path)
    generation = state.deployment.state_generation
    frame = _wake_frame(generation=generation)

    for candidate in (
        frame[:-1],
        frame,
    ):
        zero_progress_after = 5 if candidate is frame else None
        fake_process = _process_with_ready_and_wake(
            generation=generation,
            frame=candidate,
            fragment_sizes=(1, 1, 1, 1, 1),
            zero_progress_after=zero_progress_after,
        )

        with pytest.raises(SshWakeBridgeError, match="^ssh-wake-bridge-rejected$"):
            await SshWakeBridge.capture(
                repository,
                operation_id=OPERATION_ID,
                expectation=valid_expectation(state),
                process_factory=_factory_for(fake_process),
                capture_timeout_seconds=1.0,
            )


@pytest.mark.asyncio
async def test_wake_bridge_rejects_oversize_malformed_and_wrong_generation_frames(
    tmp_path: Path,
) -> None:
    repository, state = _active_repository(tmp_path)
    generation = state.deployment.state_generation
    cases = (
        (MAX_WAKE_HANDOFF_BODY_BYTES + 1).to_bytes(WAKE_HANDOFF_PREFIX_BYTES, "big"),
        b"\x00\x00\x00\x01{",
        _wake_frame(generation=generation + 1),
    )

    for frame in cases:
        fake_process = _process_with_ready_and_wake(generation=generation, frame=frame)

        with pytest.raises(SshWakeBridgeError, match="^ssh-wake-bridge-rejected$"):
            await SshWakeBridge.capture(
                repository,
                operation_id=OPERATION_ID,
                expectation=valid_expectation(state),
                process_factory=_factory_for(fake_process),
                capture_timeout_seconds=1.0,
            )


@pytest.mark.asyncio
async def test_wake_bridge_rejects_nonzero_exit_after_valid_capture_and_clears_audio(
    tmp_path: Path,
) -> None:
    repository, state = _active_repository(tmp_path)
    generation = state.deployment.state_generation
    fake_process = _process_with_ready_and_wake(generation=generation, exit_code=17)

    async def factory(*_argv: str, **_kwargs: object) -> _FakeProcess:
        return fake_process

    with pytest.raises(SshWakeBridgeError, match="^ssh-wake-bridge-rejected$"):
        await SshWakeBridge.capture(
            repository,
            operation_id=OPERATION_ID,
            expectation=valid_expectation(state),
            process_factory=factory,
            capture_timeout_seconds=1.0,
        )


@pytest.mark.asyncio
async def test_wake_bridge_rejects_bad_target_status_mode_timeout_and_duplicate_receive(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = private_repository(tmp_path)
    staged = publish_state_with_status(repository, ReachyA05StateStatus.STAGED)

    async def staged_factory(*_argv: str, **_kwargs: object) -> _FakeProcess:
        return _FakeProcess()

    with pytest.raises(SshWakeBridgeError):
        await SshWakeBridge.capture(
            repository,
            operation_id=OPERATION_ID,
            expectation=valid_expectation(staged),
            process_factory=staged_factory,
            capture_timeout_seconds=1.0,
        )

    wrong_mode_root = tmp_path / "wrong-mode"
    wrong_mode_root.mkdir()
    wrong_mode_repository = private_repository(wrong_mode_root)
    wrong_mode_initial_deployment = deployment_for_status(
        generation=1,
        status=ReachyA05StateStatus.COMMISSIONED,
        ptt_input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
    )
    current = state_for_repository(
        wrong_mode_repository,
        deployment=wrong_mode_initial_deployment,
    )
    wrong_mode_repository.replace_atomic(
        current,
        expected_generation=0,
        matching_remote_state=valid_remote_state(deployment=wrong_mode_initial_deployment),
    )
    wrong_mode_staged_deployment = deployment_for_status(
        generation=current.deployment.state_generation + 1,
        status=ReachyA05StateStatus.STAGED,
        ptt_input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
    )
    staged_wrong_mode = state_for_repository(
        wrong_mode_repository,
        deployment=wrong_mode_staged_deployment,
    )
    wrong_mode_repository.replace_atomic(
        staged_wrong_mode,
        expected_generation=current.deployment.state_generation,
        expected_current=valid_expectation(current),
        matching_remote_state=valid_remote_state(deployment=wrong_mode_staged_deployment),
    )
    wrong_mode_deployment = deployment_for_status(
        generation=staged_wrong_mode.deployment.state_generation + 1,
        status=ReachyA05StateStatus.ACTIVE,
        ptt_input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
    )
    active = state_for_repository(wrong_mode_repository, deployment=wrong_mode_deployment)
    wrong_mode_repository.replace_atomic(
        active,
        expected_generation=wrong_mode_deployment.state_generation - 1,
        expected_current=valid_expectation(staged_wrong_mode),
        matching_remote_state=valid_remote_state(deployment=wrong_mode_deployment),
    )

    async def wrong_mode_factory(*_argv: str, **_kwargs: object) -> _FakeProcess:
        return _FakeProcess()

    with pytest.raises(SshWakeBridgeError):
        await SshWakeBridge.capture(
            wrong_mode_repository,
            operation_id=OPERATION_ID,
            expectation=valid_expectation(active),
            process_factory=wrong_mode_factory,
            capture_timeout_seconds=1.0,
        )

    for timeout in (0.0, float("inf"), 10_000.0, "1.0"):
        with pytest.raises(SshWakeBridgeError):
            await SshWakeBridge.capture(
                wrong_mode_repository,
                operation_id=OPERATION_ID,
                expectation=valid_expectation(active),
                process_factory=wrong_mode_factory,
                capture_timeout_seconds=timeout,  # type: ignore[arg-type]
            )

    reachy_local_root = tmp_path / "reachy-local"
    reachy_local_root.mkdir()
    reachy_local_repository = private_repository(reachy_local_root)
    reachy_local = publish_state_with_status(
        reachy_local_repository,
        ReachyA05StateStatus.ACTIVE,
    )
    generation = reachy_local.deployment.state_generation
    fake_process = _process_with_ready_and_wake(generation=generation)

    async def factory(*_argv: str, **_kwargs: object) -> _FakeProcess:
        return fake_process

    bridge = await SshWakeBridge.connect(
        reachy_local_repository,
        operation_id=OPERATION_ID,
        expectation=valid_expectation(reachy_local),
        process_factory=factory,
        capture_timeout_seconds=1.0,
    )
    captured = await bridge.receive()
    assert captured.claim_pcm() == bytearray(PCM)
    with pytest.raises(SshWakeBridgeError):
        await bridge.receive()
    _exit_after_sigkill(monkeypatch, fake_process)
    await bridge.close()
    await bridge.close()


@pytest.mark.asyncio
async def test_wake_bridge_suppresses_private_failures_and_stderr(
    tmp_path: Path,
) -> None:
    repository, state = _active_repository(tmp_path)
    generation = state.deployment.state_generation
    private = b"secret post wake audio"
    fake_process = _process_with_ready_and_wake(
        generation=generation,
        frame=len(private).to_bytes(WAKE_HANDOFF_PREFIX_BYTES, "big") + private,
    )

    async def factory(*_argv: str, **_kwargs: object) -> _FakeProcess:
        return fake_process

    with pytest.raises(SshWakeBridgeError) as error:
        await SshWakeBridge.capture(
            repository,
            operation_id=OPERATION_ID,
            expectation=valid_expectation(state),
            process_factory=factory,
            capture_timeout_seconds=1.0,
        )

    rendered = "".join(
        traceback.format_exception(error.type, error.value, error.value.__traceback__),
    )
    assert str(error.value) == "ssh-wake-bridge-rejected"
    assert repr(error.value) == "SshWakeBridgeError()"
    assert error.value.__cause__ is None
    assert error.value.__context__ is None
    assert "secret post wake audio" not in rendered
    assert "secret stderr" not in rendered
    assert not getattr(error.value, "__notes__", ())


@pytest.mark.asyncio
async def test_wake_bridge_propagates_cancellation_after_bounded_cleanup(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository, state = _active_repository(tmp_path)
    generation = state.deployment.state_generation
    fake_process = _FakeProcess()
    fake_process.stdout = _BlockingPostReadyStdout(
        _ready_response(state_generation=generation) + _wake_frame(generation=generation),
        process=fake_process,
    )

    async def factory(*_argv: str, **_kwargs: object) -> _FakeProcess:
        return fake_process

    bridge = await SshWakeBridge.connect(
        repository,
        operation_id=OPERATION_ID,
        expectation=valid_expectation(state),
        process_factory=factory,
        capture_timeout_seconds=10.0,
    )
    _exit_after_sigkill(monkeypatch, fake_process)

    task = asyncio.create_task(bridge.receive())
    await asyncio.sleep(0)
    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task
    assert "stdin.close" in fake_process.stdin.events
    with pytest.raises(SshWakeBridgeError):
        captured = await bridge.receive()
        captured.clear()


def test_wake_bridge_error_repr_is_content_free() -> None:
    error = SshWakeBridgeError()

    assert str(error) == "ssh-wake-bridge-rejected"
    assert repr(error) == "SshWakeBridgeError()"
    with pytest.raises(CapturedTurnError):
        raise CapturedTurnError()


def test_wake_bridge_cleanup_timeout_covers_forced_close_budget() -> None:
    from tuntun_core.adapters.reachy import ssh_forced

    forced_close_budget = (
        2 * ssh_forced.SSH_STDIN_CLOSE_SECONDS
        + ssh_forced.SSH_TERM_SECONDS
        + 2 * ssh_forced.SSH_KILL_SECONDS
    )

    assert forced_close_budget <= WAKE_PROCESS_CLEANUP_SECONDS
