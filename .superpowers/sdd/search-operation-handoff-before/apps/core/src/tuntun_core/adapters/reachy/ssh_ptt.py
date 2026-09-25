"""PTT bridge that upgrades a pinned SSH dispatcher stdio stream into Task 1 frames."""

from __future__ import annotations

import asyncio
import contextlib
import inspect
from collections.abc import Mapping
from dataclasses import dataclass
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
    PttDuplexGuard,
    PttErrorReason,
    PttInputMode,
    PttSafetyReceipt,
    PttSessionOutcome,
    SafetyPayload,
    StreamDirection,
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

PTT_CLEANUP_SECONDS = 3.5


class SshPttBridgeError(PermissionError):
    """Content-free PTT bridge failure."""

    def __init__(self) -> None:
        super().__init__("ssh-ptt-bridge-rejected")

    def __repr__(self) -> str:
        return "SshPttBridgeError()"


@dataclass(frozen=True, slots=True)
class _CleanupResult:
    error: BaseException | None = None


@dataclass(slots=True)
class _BridgeCleanup:
    reason: PttErrorReason
    settlement: asyncio.Future[_CleanupResult]
    owner: asyncio.Task[_CleanupResult] | None = None
    started: bool = False
    setup_error: BaseException | None = None
    fallback_started: bool = False
    fallback_driver: asyncio.Task[object] | None = None


class SshPttBridge:
    def __init__(
        self,
        *,
        process: SshForcedCommandProcess,
        turn_id: UUID,
        input_mode: PttInputMode,
        expected_generation: int,
    ) -> None:
        self._process = process
        self._turn_id = turn_id
        self._input_mode = input_mode
        self._expected_generation = expected_generation
        self._guard = PttDuplexGuard(turn_id=turn_id, input_mode=input_mode)
        self._receive_decoder = FrameDecoder()
        self._receive_decoder_finished = False
        self._closed = False
        self._cleanup_started = False
        self._final_outcome: PttSessionOutcome | None = None
        self._final_safety_receipt: PttSafetyReceipt | None = None
        self._next_core_sequence = 0
        self._next_edge_sequence = 0
        self._now = 0.0
        self._cleanup: _BridgeCleanup | None = None

    @classmethod
    async def connect(
        cls,
        repository: ReachyA05CommissioningRepository,
        *,
        turn_id: UUID,
        input_mode: PttInputMode,
        operation_id: UUID,
        expectation: ReachyA05StateExpectation,
        process_factory: ProcessFactory | None = None,
    ) -> SshPttBridge:
        process = await SshForcedCommandProcess.spawn(
            repository,
            expectation=expectation,
            process_factory=process_factory,
        )
        if (
            process.target.status is not ReachyA05StateStatus.ACTIVE
            or process.target.ptt_input_mode is not input_mode
        ):
            await process.close()
            raise SshPttBridgeError()
        bridge = cls(
            process=process,
            turn_id=turn_id,
            input_mode=input_mode,
            expected_generation=process.target.state_generation,
        )
        try:
            response = await process.dispatch(
                DispatchVerb.RUN_PTT,
                operation_id=operation_id,
                expected_generation=process.target.state_generation,
                payload={"turn_id": str(turn_id), "input_mode": input_mode.value},
            )
            if response.payload != {"input_mode": input_mode.value, "ready": True}:
                raise SshPttBridgeError()
        except BaseException as error:
            await bridge._fail_closed(
                PttErrorReason.PROTOCOL_REJECTED,
                primary_error=error,
            )
            raise
        return bridge

    @property
    def final_outcome(self) -> PttSessionOutcome | None:
        if self._cleanup is not None and self._cleanup.setup_error is not None:
            # Setup failure is publicly sticky while the inline fallback still
            # needs the original protocol state for its one best-effort attempt.
            return PttSessionOutcome.CLEANUP_INCOMPLETE
        return self._final_outcome

    @property
    def final_safety_receipt(self) -> PttSafetyReceipt | None:
        return self._final_safety_receipt

    @property
    def stderr_summary(self) -> SshStderrSummary:
        return self._process.stderr_summary

    async def send(
        self,
        frame: bytes,
        *,
        priority: bool = False,
    ) -> PttSendCommit:
        if self._closed:
            raise SshPttBridgeError()
        if type(priority) is not bool:
            raise SshPttBridgeError()
        committed_outcome: PttSessionOutcome | None = None
        try:
            try:
                parsed = _decode_one_frame(frame)
            except (SshPttBridgeError, FrameProtocolError):
                self._guard.abort()
                raise
            self._guard.accept(StreamDirection.CORE_TO_EDGE, parsed, now=self._tick())
            self._next_core_sequence = max(self._next_core_sequence, parsed.sequence + 1)
            if isinstance(parsed, ControlFrame):
                if parsed.control.kind in {
                    ControlKind.ABORT,
                    ControlKind.ERROR,
                    ControlKind.SAFETY_ACK,
                }:
                    self._cleanup_started = True
                if parsed.control.kind is ControlKind.SAFETY_ACK:
                    if not isinstance(parsed.control.payload, AckPayload):
                        raise SshPttBridgeError()
                    committed_outcome = (
                        PttSessionOutcome.COMPLETED
                        if parsed.control.payload.accepted
                        else PttSessionOutcome.CLEANUP_INCOMPLETE
                    )
            await self._process.write(frame)
            if committed_outcome is not None:
                self._publish_committed_outcome(committed_outcome)
            return PttSendCommit.COMMITTED
        except asyncio.CancelledError as error:
            if committed_outcome is not None:
                self._publish_committed_outcome(committed_outcome)
            await self._fail_closed(PttErrorReason.PROTOCOL_REJECTED, primary_error=error)
            # SshForcedCommandProcess.write admits the complete frame synchronously before its
            # first cancellation point (the drain).  Resolve this cancellation tie as committed
            # so the supervisor cannot roll back its duplex guard after bytes entered the pipe.
            return PttSendCommit.COMMITTED
        except (SshPttBridgeError, FrameProtocolError, SshBridgeError):
            bridge_error = SshPttBridgeError()
            await self._fail_closed(
                PttErrorReason.PROTOCOL_REJECTED,
                primary_error=bridge_error,
            )
            raise bridge_error from None

    async def receive(self, max_bytes: int) -> bytes:
        if self._closed:
            raise SshPttBridgeError()
        try:
            if type(max_bytes) is not int or not 1 <= max_bytes <= MAX_FEED_BYTES:
                raise SshPttBridgeError()
            raw = await self._process.read(max_bytes)
            if not raw:
                self._finish_receive_decoder()
                await self._fail_closed(PttErrorReason.PEER_CLOSED)
                return b""
            try:
                frames = self._receive_decoder.feed(raw)
            except FrameProtocolError:
                self._guard.abort()
                raise
            for frame in frames:
                self._guard.accept(StreamDirection.EDGE_TO_CORE, frame, now=self._tick())
                self._next_edge_sequence = max(self._next_edge_sequence, frame.sequence + 1)
                if isinstance(frame, ControlFrame):
                    self._observe_edge_control(frame.control)
            return raw
        except asyncio.CancelledError as error:
            await self._fail_closed(PttErrorReason.PROTOCOL_REJECTED, primary_error=error)
            raise
        except (SshPttBridgeError, FrameProtocolError, SshBridgeError):
            bridge_error = SshPttBridgeError()
            await self._fail_closed(
                PttErrorReason.PROTOCOL_REJECTED,
                primary_error=bridge_error,
            )
            raise bridge_error from None

    async def close(self, *, reason: PttErrorReason = PttErrorReason.TURN_CANCELLED) -> None:
        await self._fail_closed(reason)

    async def _fail_closed(
        self,
        reason: PttErrorReason,
        *,
        primary_error: BaseException | None = None,
    ) -> None:
        cleanup = self._get_cleanup(reason)
        current = asyncio.current_task()
        if current is not None and (current is cleanup.owner or current is cleanup.fallback_driver):
            self._force_cleanup_incomplete()
            raise SshPttBridgeError()
        cancellation: asyncio.CancelledError | None = None
        if cleanup.owner is not None:
            cancellation = await _join_terminal(cleanup.owner)
            if not asyncio.Future.done(cleanup.settlement):
                try:
                    result = asyncio.Future.result(cleanup.owner)
                except BaseException as error:
                    result = _CleanupResult(error)
                if cleanup.started:
                    cleanup.settlement.set_result(result)
                else:
                    cleanup.setup_error = SshPttBridgeError()

        if cleanup.setup_error is not None and not cleanup.fallback_started:
            cleanup.fallback_started = True
            cleanup.fallback_driver = current
            # Rejected/unstarted owners get one inline attempt. It is not
            # cancellation-isolated and can never establish healthy closure.
            try:
                await self._cleanup_and_close(cleanup.reason)
            except asyncio.CancelledError as error:
                if cancellation is None:
                    cancellation = error
            except BaseException:
                pass
            finally:
                cleanup.fallback_driver = None
                self._force_cleanup_incomplete()
                cleanup.settlement.set_result(_CleanupResult(cleanup.setup_error))

        later_cancellation = await _join_terminal(cleanup.settlement)
        if cancellation is None:
            cancellation = later_cancellation
        result = asyncio.Future.result(cleanup.settlement)
        if primary_error is not None:
            if result.error is not None:
                _safe_note(primary_error, "additional PTT cleanup failure")
            return
        if cancellation is not None:
            raise cancellation
        if result.error is not None:
            if isinstance(result.error, asyncio.CancelledError):
                raise result.error
            raise SshPttBridgeError() from None

    def _get_cleanup(self, reason: PttErrorReason) -> _BridgeCleanup:
        if self._cleanup is not None:
            return self._cleanup
        self._closed = True
        loop = asyncio.get_running_loop()
        cleanup = _BridgeCleanup(reason=reason, settlement=loop.create_future())
        self._cleanup = cleanup
        gate: asyncio.Future[None] = loop.create_future()
        coroutine = self._capture_cleanup(cleanup, gate)
        try:
            cleanup.owner = asyncio.create_task(coroutine, name="ssh-ptt-cleanup")
        except BaseException as error:
            # The start gate prevents eager factories from beginning cleanup
            # before its identity is published. No nested coroutine exists yet.
            cleanup.setup_error = error
            gate.cancel()
            if inspect.getcoroutinestate(coroutine) == inspect.CORO_CREATED:
                coroutine.close()
        else:
            if not gate.done():
                gate.set_result(None)
        return cleanup

    async def _capture_cleanup(
        self, cleanup: _BridgeCleanup, gate: asyncio.Future[None]
    ) -> _CleanupResult:
        try:
            await gate
            cleanup.started = True
            await self._cleanup_and_close(cleanup.reason)
        except BaseException as error:
            if cleanup.started:
                self._force_cleanup_incomplete()
            elif cleanup.setup_error is None:
                cleanup.setup_error = SshPttBridgeError()
            return _CleanupResult(error)
        return _CleanupResult()

    async def _cleanup_and_close(
        self,
        reason: PttErrorReason,
    ) -> None:
        local_error: BaseException | None = None
        try:
            await self._cleanup_protocol(reason)
        except BaseException as error:
            self._force_cleanup_incomplete()
            local_error = error
        try:
            await self._process.close()
        except BaseException as close_error:
            self._force_cleanup_incomplete()
            if local_error is not None:
                _safe_note(local_error, "additional SSH process close failure")
            else:
                local_error = close_error
        if local_error is not None:
            raise local_error

    def _force_cleanup_incomplete(self) -> None:
        self._final_outcome = PttSessionOutcome.CLEANUP_INCOMPLETE

    def _publish_committed_outcome(self, outcome: PttSessionOutcome) -> None:
        if self._final_outcome is not PttSessionOutcome.CLEANUP_INCOMPLETE:
            self._final_outcome = outcome

    async def _cleanup_protocol(self, reason: PttErrorReason) -> None:
        if self._final_outcome is not None:
            return
        if not self._cleanup_started:
            abort = encode_control_frame(
                sequence=self._next_core_sequence,
                control=PttControl.abort(self._turn_id, reason),
            )
            with contextlib.suppress(SshPttBridgeError, FrameProtocolError):
                self._guard.accept(
                    StreamDirection.CORE_TO_EDGE,
                    _decode_one_frame(abort),
                    now=self._tick(),
                )
            self._next_core_sequence += 1
            self._cleanup_started = True
            with contextlib.suppress(SshBridgeError):
                await self._process.write(abort)
        received_receipt = self._final_safety_receipt
        if received_receipt is None:
            try:
                receipt = await asyncio.wait_for(
                    self._read_until_receipt(),
                    timeout=PTT_CLEANUP_SECONDS,
                )
            except (TimeoutError, SshBridgeError, FrameProtocolError):
                self._force_cleanup_incomplete()
                return
            if receipt is None:
                self._force_cleanup_incomplete()
                return
            received_receipt = receipt.receipt
        try:
            self._finish_receive_decoder()
        except FrameProtocolError:
            self._force_cleanup_incomplete()
            return
        accepted = received_receipt.is_complete()
        ack = encode_control_frame(
            sequence=self._next_core_sequence,
            control=PttControl.safety_ack(self._turn_id, accepted=accepted),
        )
        try:
            self._guard.accept(
                StreamDirection.CORE_TO_EDGE,
                _decode_one_frame(ack),
                now=self._tick(),
            )
            self._next_core_sequence += 1
            await self._process.write(ack)
        except (SshBridgeError, FrameProtocolError):
            self._force_cleanup_incomplete()
            return
        self._final_outcome = (
            _reason_to_outcome(reason) if accepted else PttSessionOutcome.CLEANUP_INCOMPLETE
        )

    async def _read_until_receipt(self) -> SafetyPayload | None:
        while True:
            raw = await self._process.read(MAX_FEED_BYTES)
            if not raw:
                self._finish_receive_decoder()
                return None
            try:
                frames = self._receive_decoder.feed(raw)
            except FrameProtocolError:
                self._guard.abort()
                raise
            received_receipt: SafetyPayload | None = None
            for frame in frames:
                self._guard.accept(StreamDirection.EDGE_TO_CORE, frame, now=self._tick())
                self._next_edge_sequence = max(self._next_edge_sequence, frame.sequence + 1)
                if isinstance(frame, ControlFrame):
                    self._observe_edge_control(frame.control)
                    if frame.control.kind is ControlKind.SAFETY_RECEIPT:
                        if not isinstance(frame.control.payload, SafetyPayload):
                            raise FrameProtocolError(FrameErrorCode.INVALID_CONTROL)
                        received_receipt = frame.control.payload
            if received_receipt is not None:
                return received_receipt

    def _observe_edge_control(self, control: PttControl) -> None:
        if control.kind in {ControlKind.STOP, ControlKind.CANCEL, ControlKind.ERROR}:
            self._cleanup_started = True
        if control.kind is ControlKind.SAFETY_RECEIPT and isinstance(
            control.payload, SafetyPayload
        ):
            self._final_safety_receipt = control.payload.receipt

    def _tick(self) -> float:
        self._now += 0.001
        return self._now

    def _finish_receive_decoder(self) -> None:
        if self._receive_decoder_finished:
            return
        try:
            self._receive_decoder.finish()
        except FrameProtocolError:
            self._guard.abort()
            raise
        self._receive_decoder_finished = True


async def _join_terminal[T](future: asyncio.Future[T]) -> asyncio.CancelledError | None:
    """Join trusted terminal state without cancelling the shared operation."""
    cancellation: asyncio.CancelledError | None = None
    wake: asyncio.Future[None] = asyncio.get_running_loop().create_future()

    def terminal(_done: asyncio.Future[T]) -> None:
        if not wake.done():
            wake.set_result(None)

    asyncio.Future.add_done_callback(future, terminal)
    try:
        while not asyncio.Future.done(future):
            try:
                await asyncio.shield(wake)
            except asyncio.CancelledError as error:
                if cancellation is None:
                    cancellation = error
        # Deliver cancellation already requested at the terminal-completion tie,
        # even when a factory returned an already-terminal Task.
        try:
            await asyncio.sleep(0)
        except asyncio.CancelledError as error:
            if cancellation is None:
                cancellation = error
    finally:
        asyncio.Future.remove_done_callback(future, terminal)
    return cancellation


def _safe_note(error: BaseException, note: str) -> None:
    with contextlib.suppress(BaseException):
        BaseException.add_note(error, note)


def _decode_one_frame(raw: bytes) -> ControlFrame | PcmFrame:
    decoder = FrameDecoder()
    frames = decoder.feed(raw)
    decoder.finish()
    if len(frames) != 1:
        raise SshPttBridgeError()
    return frames[0]


def _reason_to_outcome(reason: PttErrorReason) -> PttSessionOutcome:
    mapping: Mapping[PttErrorReason, PttSessionOutcome] = {
        PttErrorReason.PROTOCOL_REJECTED: PttSessionOutcome.PROTOCOL_REJECTED,
        PttErrorReason.TURN_CANCELLED: PttSessionOutcome.CANCELLED,
        PttErrorReason.CAPTURE_FAILED: PttSessionOutcome.CAPTURE_FAILED,
        PttErrorReason.PROVIDER_FAILED: PttSessionOutcome.PROVIDER_FAILED,
        PttErrorReason.PLAYBACK_FAILED: PttSessionOutcome.PLAYBACK_FAILED,
        PttErrorReason.CLEANUP_INCOMPLETE: PttSessionOutcome.CLEANUP_INCOMPLETE,
        PttErrorReason.PEER_CLOSED: PttSessionOutcome.PEER_CLOSED,
        PttErrorReason.SESSION_TIMEOUT: PttSessionOutcome.SESSION_TIMEOUT,
    }
    return mapping[reason]
