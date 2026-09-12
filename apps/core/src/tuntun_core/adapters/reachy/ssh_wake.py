"""Wake bridge that receives a post-ready handoff over pinned SSH dispatcher stdout."""

from __future__ import annotations

import asyncio
import math
from collections.abc import Awaitable, Callable
from typing import Final
from uuid import UUID

from tuntun_contracts.poc.framing import PttInputMode
from tuntun_core.services.poc.ports import CapturedTurn
from tuntun_core.services.poc.wake_handoff import read_captured_wake_handoff

from .commissioning import (
    ReachyA05CommissioningRepository,
    ReachyA05StateExpectation,
    ReachyA05StateStatus,
)
from .ssh_forced import (
    SSH_KILL_SECONDS,
    SSH_STDIN_CLOSE_SECONDS,
    SSH_TERM_SECONDS,
    DispatchVerb,
    ProcessFactory,
    SshForcedCommandProcess,
)

WAKE_CAPTURE_TIMEOUT_SECONDS: Final = 10.0
WAKE_CAPTURE_HARD_TIMEOUT_SECONDS: Final = 30.0
WAKE_PROCESS_CLEANUP_SECONDS: Final = (
    2 * SSH_STDIN_CLOSE_SECONDS + SSH_TERM_SECONDS + 2 * SSH_KILL_SECONDS + 0.5
)
WAKE_STDOUT_READ_CHUNK_BYTES: Final = 8192

_CONTROL_FLOW_ERRORS: tuple[type[BaseException], ...] = (
    asyncio.CancelledError,
    KeyboardInterrupt,
    SystemExit,
    GeneratorExit,
)
ReadAtMost = Callable[[int], Awaitable[bytes]]


class SshWakeBridgeError(PermissionError):
    """Content-free wake bridge rejection."""

    def __init__(self) -> None:
        super().__init__("ssh-wake-bridge-rejected")

    def __repr__(self) -> str:
        return "SshWakeBridgeError()"


class SshWakeBridge:
    def __init__(
        self,
        *,
        process: SshForcedCommandProcess,
        expected_generation: int,
        capture_timeout_seconds: float,
    ) -> None:
        if (
            type(process) is not SshForcedCommandProcess
            or type(expected_generation) is not int
            or expected_generation < 1
            or not _valid_capture_timeout(capture_timeout_seconds)
        ):
            raise SshWakeBridgeError()
        self._process = process
        self._expected_generation = expected_generation
        self._capture_timeout_seconds = float(capture_timeout_seconds)
        self._receive_started = False
        self._closed = False
        self._close_lock = asyncio.Lock()

    @classmethod
    async def connect(
        cls,
        repository: ReachyA05CommissioningRepository,
        *,
        operation_id: UUID,
        expectation: ReachyA05StateExpectation,
        process_factory: ProcessFactory | None = None,
        capture_timeout_seconds: float = WAKE_CAPTURE_TIMEOUT_SECONDS,
    ) -> SshWakeBridge:
        if (
            type(repository) is not ReachyA05CommissioningRepository
            or type(operation_id) is not UUID
            or type(expectation) is not ReachyA05StateExpectation
            or (process_factory is not None and not callable(process_factory))
            or not _valid_capture_timeout(capture_timeout_seconds)
        ):
            raise SshWakeBridgeError()
        process: SshForcedCommandProcess | None = None
        failed = False
        try:
            process = await SshForcedCommandProcess.spawn(
                repository,
                expectation=expectation,
                process_factory=process_factory,
            )
            if (
                process.target.status is not ReachyA05StateStatus.ACTIVE
                or process.target.ptt_input_mode is not PttInputMode.REACHY_LOCAL
            ):
                raise SshWakeBridgeError()
            expected_generation = process.target.state_generation
            response = await process.dispatch(
                DispatchVerb.RUN_WAKE,
                operation_id=operation_id,
                expected_generation=expected_generation,
                payload={},
            )
            if response.payload != {
                "input_mode": PttInputMode.REACHY_LOCAL.value,
                "ready": True,
            }:
                raise SshWakeBridgeError()
            return cls(
                process=process,
                expected_generation=expected_generation,
                capture_timeout_seconds=float(capture_timeout_seconds),
            )
        except _CONTROL_FLOW_ERRORS:
            if process is not None:
                await _cleanup_process(process)
            raise
        except BaseException:
            if process is not None:
                await _cleanup_process(process)
            failed = True
        if failed:
            raise SshWakeBridgeError()
        raise SshWakeBridgeError()

    @classmethod
    async def capture(
        cls,
        repository: ReachyA05CommissioningRepository,
        *,
        operation_id: UUID,
        expectation: ReachyA05StateExpectation,
        process_factory: ProcessFactory | None = None,
        capture_timeout_seconds: float = WAKE_CAPTURE_TIMEOUT_SECONDS,
    ) -> CapturedTurn:
        bridge = await cls.connect(
            repository,
            operation_id=operation_id,
            expectation=expectation,
            process_factory=process_factory,
            capture_timeout_seconds=capture_timeout_seconds,
        )
        return await bridge.receive()

    async def receive(self) -> CapturedTurn:
        if self._closed or self._receive_started:
            raise SshWakeBridgeError()
        self._receive_started = True
        captured: CapturedTurn | None = None
        failed = False
        try:
            captured = await read_captured_wake_handoff(
                self._read_exactly_from_process_stdout,
                self._read_at_most_from_process_stdout,
                expected_handoff_generation=self._expected_generation,
                timeout_seconds=self._capture_timeout_seconds,
            )
            if not await self._close_and_require_clean_exit(captured):
                failed = True
        except _CONTROL_FLOW_ERRORS:
            await _cleanup_process(self._process)
            self._closed = True
            raise
        except BaseException:
            if captured is not None:
                captured.clear()
            await _cleanup_process(self._process)
            self._closed = True
            failed = True
        if failed:
            raise SshWakeBridgeError()
        if captured is None:
            raise SshWakeBridgeError()
        return captured

    async def close(self) -> None:
        async with self._close_lock:
            if self._closed:
                return
            self._closed = True
            await _cleanup_process(self._process)

    async def _read_exactly_from_process_stdout(self, size: int) -> bytes:
        return await _read_exactly_from_at_most(self._read_at_most_from_process_stdout, size)

    async def _read_at_most_from_process_stdout(self, size: int) -> bytes:
        return await self._process.read_post_dispatch_stdout_at_most(size)

    async def _close_and_require_clean_exit(self, captured: CapturedTurn) -> bool:
        async with self._close_lock:
            self._closed = True
            try:
                await asyncio.wait_for(
                    self._process.close(),
                    timeout=WAKE_PROCESS_CLEANUP_SECONDS,
                )
            except _CONTROL_FLOW_ERRORS:
                captured.clear()
                raise
            except BaseException:
                captured.clear()
                return False
            if self._process.returncode != 0:
                captured.clear()
                return False
            return True


async def _read_exactly_from_at_most(read_at_most: ReadAtMost, size: int) -> bytes:
    if not callable(read_at_most) or type(size) is not int or size <= 0:
        raise SshWakeBridgeError()
    chunks = bytearray()
    while len(chunks) < size:
        remaining = size - len(chunks)
        request_size = min(remaining, WAKE_STDOUT_READ_CHUNK_BYTES)
        raw = await read_at_most(request_size)
        if type(raw) is not bytes or not raw or len(raw) > request_size:
            raise SshWakeBridgeError()
        chunks.extend(raw)
    return bytes(chunks)


async def _cleanup_process(process: SshForcedCommandProcess) -> bool:
    try:
        await asyncio.wait_for(process.close(), timeout=WAKE_PROCESS_CLEANUP_SECONDS)
    except _CONTROL_FLOW_ERRORS:
        raise
    except BaseException:
        return False
    return process.returncode == 0


def _valid_capture_timeout(value: object) -> bool:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return False
    numeric = float(value)
    return math.isfinite(numeric) and 0.0 < numeric <= WAKE_CAPTURE_HARD_TIMEOUT_SECONDS
