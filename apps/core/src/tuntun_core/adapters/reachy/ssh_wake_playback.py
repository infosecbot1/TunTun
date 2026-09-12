"""Playback-only bridge over a pinned Reachy forced-command SSH process."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Awaitable
from uuid import UUID

from tuntun_contracts.poc.framing import (
    MAX_FEED_BYTES,
    AckPayload,
    ControlFrame,
    ControlKind,
    FrameDecoder,
    FrameErrorCode,
    FrameProtocolError,
    PcmFrame,
    PttControl,
    PttErrorReason,
    PttInputMode,
    PttSafetyReceipt,
    PttSessionOutcome,
    SafetyPayload,
    StreamDirection,
    WakePlaybackDuplexGuard,
    encode_control_frame,
)
from tuntun_core.services.poc.ports import PttSendCommit

from .commissioning import (
    ReachyA05CommissioningRepository,
    ReachyA05StateExpectation,
    ReachyA05StateStatus,
)
from .ssh_forced import (
    DispatchVerb,
    ProcessFactory,
    SshBridgeError,
    SshForcedCommandProcess,
    SshStderrSummary,
)

WAKE_PLAYBACK_CLEANUP_SECONDS = 3.5


class SshWakePlaybackBridgeError(PermissionError):
    """Content-free wake-playback bridge failure."""

    def __init__(self) -> None:
        super().__init__("ssh-wake-playback-bridge-rejected")

    def __repr__(self) -> str:
        return "SshWakePlaybackBridgeError()"


class SshWakePlaybackBridge:
    """Validate a capture-free playback stream bound to one turn/generation."""

    def __init__(
        self,
        *,
        process: SshForcedCommandProcess,
        turn_id: UUID,
        expected_generation: int,
    ) -> None:
        if (
            type(turn_id) is not UUID
            or type(expected_generation) is not int
            or expected_generation < 1
        ):
            raise SshWakePlaybackBridgeError()
        self._process = process
        self._turn_id = turn_id
        self._expected_generation = expected_generation
        self._guard = WakePlaybackDuplexGuard(turn_id=turn_id)
        self._receive_decoder = FrameDecoder()
        self._closed = False
        self._cleanup_started = False
        self._guard_poisoned = False
        self._final_outcome: PttSessionOutcome | None = None
        self._final_safety_receipt: PttSafetyReceipt | None = None
        self._next_core_sequence = 0
        self._next_edge_sequence = 0
        self._now = 0.0
        self._close_task: asyncio.Task[None] | None = None

    @classmethod
    async def connect(
        cls,
        repository: ReachyA05CommissioningRepository,
        *,
        turn_id: UUID,
        operation_id: UUID,
        expected_state_generation: int,
        expectation: ReachyA05StateExpectation,
        process_factory: ProcessFactory | None = None,
    ) -> SshWakePlaybackBridge:
        if (
            type(repository) is not ReachyA05CommissioningRepository
            or type(turn_id) is not UUID
            or type(operation_id) is not UUID
            or type(expected_state_generation) is not int
            or expected_state_generation < 1
            or type(expectation) is not ReachyA05StateExpectation
            or (process_factory is not None and not callable(process_factory))
        ):
            raise SshWakePlaybackBridgeError()
        process: SshForcedCommandProcess | None = None
        try:
            process = await SshForcedCommandProcess.spawn(
                repository,
                expectation=expectation,
                process_factory=process_factory,
            )
            if (
                process.target.status is not ReachyA05StateStatus.ACTIVE
                or process.target.ptt_input_mode is not PttInputMode.REACHY_LOCAL
                or process.target.state_generation != expected_state_generation
            ):
                raise SshWakePlaybackBridgeError()
            bridge = cls(
                process=process,
                turn_id=turn_id,
                expected_generation=expected_state_generation,
            )
            response = await process.dispatch(
                DispatchVerb.RUN_WAKE_PLAYBACK,
                operation_id=operation_id,
                expected_generation=expected_state_generation,
                payload={"turn_id": str(turn_id)},
            )
            if response.payload != {
                "input_mode": PttInputMode.REACHY_LOCAL.value,
                "ready": True,
                "turn_id": str(turn_id),
            }:
                raise SshWakePlaybackBridgeError()
            return bridge
        except asyncio.CancelledError:
            if process is not None:
                await _close_process(process)
            raise
        except BaseException as error:
            if process is not None:
                await _close_process(process)
            if not isinstance(error, Exception):
                raise
            raise SshWakePlaybackBridgeError() from None

    @property
    def final_outcome(self) -> PttSessionOutcome | None:
        return self._final_outcome

    @property
    def final_safety_receipt(self) -> PttSafetyReceipt | None:
        return self._final_safety_receipt

    @property
    def stderr_summary(self) -> SshStderrSummary:
        return self._process.stderr_summary

    async def send(self, frame: bytes, *, priority: bool = False) -> PttSendCommit:
        if self._closed or type(priority) is not bool:
            raise SshWakePlaybackBridgeError()
        parsed: ControlFrame | PcmFrame | None = None
        try:
            parsed = _decode_one_frame(frame)
            self._guard.accept(StreamDirection.CORE_TO_EDGE, parsed, now=self._tick())
            self._next_core_sequence = max(self._next_core_sequence, parsed.sequence + 1)
            await self._process.write(frame)
            self._observe_committed_core_frame(parsed)
            return PttSendCommit.COMMITTED
        except asyncio.CancelledError as error:
            if parsed is not None:
                self._observe_committed_core_frame(parsed)
            await self._fail_closed(primary_error=error)
            return PttSendCommit.COMMITTED
        except (SshWakePlaybackBridgeError, FrameProtocolError, SshBridgeError):
            bridge_error = SshWakePlaybackBridgeError()
            self._guard_poisoned = True
            await self._fail_closed(primary_error=bridge_error)
            raise bridge_error from None
        except BaseException as error:
            self._guard_poisoned = True
            await self._fail_closed(primary_error=error)
            if not isinstance(error, Exception):
                raise
            raise SshWakePlaybackBridgeError() from None

    async def receive(self, max_bytes: int) -> bytes:
        if self._closed:
            raise SshWakePlaybackBridgeError()
        try:
            if type(max_bytes) is not int or not 1 <= max_bytes <= MAX_FEED_BYTES:
                raise SshWakePlaybackBridgeError()
            raw = await self._process.read(max_bytes)
            if not raw:
                await self._fail_closed(primary_error=SshWakePlaybackBridgeError())
                return b""
            frames = self._receive_decoder.feed(raw)
            for frame in frames:
                self._guard.accept(StreamDirection.EDGE_TO_CORE, frame, now=self._tick())
                self._next_edge_sequence = max(self._next_edge_sequence, frame.sequence + 1)
                if isinstance(frame, ControlFrame):
                    self._observe_edge_control(frame.control)
            return raw
        except asyncio.CancelledError as error:
            await self._fail_closed(primary_error=error)
            raise
        except (SshWakePlaybackBridgeError, FrameProtocolError, SshBridgeError):
            bridge_error = SshWakePlaybackBridgeError()
            self._guard_poisoned = True
            await self._fail_closed(primary_error=bridge_error)
            raise bridge_error from None
        except BaseException as error:
            self._guard_poisoned = True
            await self._fail_closed(primary_error=error)
            if not isinstance(error, Exception):
                raise
            raise SshWakePlaybackBridgeError() from None

    def close(
        self,
        *,
        reason: PttErrorReason = PttErrorReason.TURN_CANCELLED,
    ) -> Awaitable[None]:
        task = self._claim_close(reason=reason, primary_error=None)
        return self._await_close(task)

    @staticmethod
    async def _await_close(task: asyncio.Task[None]) -> None:
        await asyncio.shield(task)

    async def _fail_closed(self, *, primary_error: BaseException | None = None) -> None:
        task = self._claim_close(
            reason=PttErrorReason.PROTOCOL_REJECTED,
            primary_error=primary_error,
        )
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError:
            if primary_error is not None:
                return
            raise

    def _claim_close(
        self,
        *,
        reason: PttErrorReason,
        primary_error: BaseException | None,
    ) -> asyncio.Task[None]:
        if self._close_task is None:
            self._closed = True
            operation = self._cleanup_and_close(reason, primary_error=primary_error)
            try:
                self._close_task = asyncio.create_task(
                    operation,
                    name="ssh-wake-playback-close",
                )
            except BaseException:
                operation.close()
                self._receive_decoder.abort()
                raise
        return self._close_task

    async def _cleanup_and_close(
        self,
        reason: PttErrorReason,
        *,
        primary_error: BaseException | None,
    ) -> None:
        local_error = primary_error
        caller_cancelled = isinstance(primary_error, asyncio.CancelledError)
        fatal_error = (
            primary_error if primary_error is not None and _is_scalar_fatal(primary_error) else None
        )
        try:
            await self._cleanup_protocol(reason)
        except BaseException as error:
            self._force_cleanup_incomplete()
            if fatal_error is None and not caller_cancelled and _is_scalar_fatal(error):
                fatal_error = error
            if local_error is None:
                local_error = error
            else:
                local_error.add_note("additional wake playback cleanup failure")
        try:
            await self._process.close()
        except BaseException as error:
            self._force_cleanup_incomplete()
            if fatal_error is None and not caller_cancelled and _is_scalar_fatal(error):
                fatal_error = error
            if local_error is None:
                local_error = error
            else:
                local_error.add_note("additional SSH process close failure")
        self._receive_decoder.abort()
        if fatal_error is not None:
            raise fatal_error
        if local_error is not None and primary_error is None:
            if not isinstance(local_error, Exception):
                raise local_error
            raise SshWakePlaybackBridgeError() from None
        if primary_error is None and self._final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE:
            raise SshWakePlaybackBridgeError() from None

    def _force_cleanup_incomplete(self) -> None:
        self._final_outcome = PttSessionOutcome.CLEANUP_INCOMPLETE

    async def _cleanup_protocol(self, reason: PttErrorReason) -> None:
        if self._final_outcome is not None:
            return
        if self._guard_poisoned:
            self._force_cleanup_incomplete()
            return
        if not self._cleanup_started:
            abort = encode_control_frame(
                sequence=self._next_core_sequence,
                control=PttControl.abort(self._turn_id, reason),
            )
            try:
                parsed_abort = _decode_one_frame(abort)
                self._guard.accept(
                    StreamDirection.CORE_TO_EDGE,
                    parsed_abort,
                    now=self._tick(),
                )
                self._next_core_sequence += 1
                self._cleanup_started = True
                await self._process.write(abort)
            except (SshBridgeError, FrameProtocolError):
                self._force_cleanup_incomplete()
                return
        received_receipt = self._final_safety_receipt
        if received_receipt is None:
            try:
                receipt = await asyncio.wait_for(
                    self._read_until_receipt(),
                    timeout=WAKE_PLAYBACK_CLEANUP_SECONDS,
                )
            except (TimeoutError, SshBridgeError, FrameProtocolError):
                self._force_cleanup_incomplete()
                return
            if receipt is None:
                self._force_cleanup_incomplete()
                return
            received_receipt = receipt.receipt
        accepted = received_receipt.is_complete()
        ack = encode_control_frame(
            sequence=self._next_core_sequence,
            control=PttControl.safety_ack(self._turn_id, accepted=accepted),
        )
        try:
            parsed_ack = _decode_one_frame(ack)
            self._guard.accept(StreamDirection.CORE_TO_EDGE, parsed_ack, now=self._tick())
            self._next_core_sequence += 1
            await self._process.write(ack)
            self._observe_committed_core_frame(parsed_ack)
        except (SshBridgeError, FrameProtocolError):
            self._force_cleanup_incomplete()

    async def _read_until_receipt(self) -> SafetyPayload | None:
        while True:
            raw = await self._process.read(MAX_FEED_BYTES)
            if not raw:
                return None
            frames = self._receive_decoder.feed(raw)
            for frame in frames:
                self._guard.accept(StreamDirection.EDGE_TO_CORE, frame, now=self._tick())
                self._next_edge_sequence = max(self._next_edge_sequence, frame.sequence + 1)
                if isinstance(frame, ControlFrame):
                    self._observe_edge_control(frame.control)
                    if frame.control.kind is ControlKind.SAFETY_RECEIPT:
                        if not isinstance(frame.control.payload, SafetyPayload):
                            raise FrameProtocolError(FrameErrorCode.INVALID_CONTROL)
                        return frame.control.payload

    def _observe_edge_control(self, control: PttControl) -> None:
        if control.kind in {
            ControlKind.STOP,
            ControlKind.CANCEL,
            ControlKind.ERROR,
            ControlKind.SAFETY_RECEIPT,
        }:
            self._cleanup_started = True
        if control.kind is ControlKind.SAFETY_RECEIPT and isinstance(
            control.payload, SafetyPayload
        ):
            self._final_safety_receipt = control.payload.receipt

    def _observe_committed_core_frame(self, frame: ControlFrame | PcmFrame) -> None:
        if not isinstance(frame, ControlFrame):
            return
        if frame.control.kind in {ControlKind.ABORT, ControlKind.ERROR}:
            self._cleanup_started = True
        if frame.control.kind is not ControlKind.SAFETY_ACK:
            return
        if not isinstance(frame.control.payload, AckPayload):
            self._force_cleanup_incomplete()
            return
        try:
            self._final_outcome = self._guard.finish()
        except FrameProtocolError:
            self._force_cleanup_incomplete()

    def _tick(self) -> float:
        self._now += 0.001
        return self._now


def _decode_one_frame(raw: bytes) -> ControlFrame | PcmFrame:
    if type(raw) is not bytes:
        raise SshWakePlaybackBridgeError()
    decoder = FrameDecoder()
    frames = decoder.feed(raw)
    decoder.finish()
    if len(frames) != 1:
        raise SshWakePlaybackBridgeError()
    return frames[0]


async def _close_process(process: SshForcedCommandProcess) -> None:
    with contextlib.suppress(Exception):
        await process.close()


def _is_scalar_fatal(error: BaseException) -> bool:
    return not isinstance(error, (Exception, asyncio.CancelledError, BaseExceptionGroup))


__all__ = ["SshWakePlaybackBridge", "SshWakePlaybackBridgeError"]
