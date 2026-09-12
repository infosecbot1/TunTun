"""Capture-free Reachy wake playback session."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine
from contextlib import suppress
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from tuntun_contracts.poc.framing import (
    MAX_FEED_BYTES,
    TRANSPORT_AUDIO_FORMAT,
    AckPayload,
    ControlFrame,
    ControlKind,
    FrameDecoder,
    FrameErrorCode,
    FrameProtocolError,
    GuardDisposition,
    PcmFrame,
    PttControl,
    PttErrorReason,
    PttInputMode,
    PttSafetyReceipt,
    PttSessionOutcome,
    PttStopSource,
    StartPayload,
    StreamDirection,
    WakePlaybackDuplexGuard,
    WireFrame,
    encode_control_frame,
)

from tuntun_edge.poc.ports import (
    CleanupTaskSpawner,
    EdgeTransportPort,
    MonotonicClock,
    MutableAudioBuffer,
    ReachyLocalMediaPort,
)

_NORMAL_QUEUE_ITEMS = 64
_SEND_SECONDS = 0.5
_HANDSHAKE_SECONDS = 5.0
_TURN_SECONDS = 310.0
_CLEANUP_OBSERVATION_SECONDS = 2.0
_RECEIPT_SEND_SECONDS = 2.5
_ACK_SECONDS = 3.5
_TEARDOWN_SECONDS = 4.0


def _is_scalar_fatal(error: BaseException) -> bool:
    return not isinstance(error, Exception) and not isinstance(
        error, (asyncio.CancelledError, BaseExceptionGroup)
    )


@dataclass(frozen=True, slots=True)
class _PlaybackDraft:
    kind: ControlKind
    pcm: bytes = b""


class ReachyWakePlaybackSession:
    """Own one bounded wake-triggered Edge playback turn with no capture input."""

    def __init__(
        self,
        *,
        turn_id: UUID,
        media: ReachyLocalMediaPort,
        transport: EdgeTransportPort,
        playback_buffer: MutableAudioBuffer,
        clock: MonotonicClock,
        task_spawner: CleanupTaskSpawner,
    ) -> None:
        self._turn_id = turn_id
        self._media = media
        self._transport = transport
        self._playback_buffer = playback_buffer
        self._clock = clock
        self._task_spawner = task_spawner
        self._lifecycle_lock = asyncio.Lock()
        self._guard_lock = asyncio.Lock()
        self._run_claimed = False
        self._terminal = False
        self._cleanup_requested = False
        self._cleanup_started_at: float | None = None
        self._semantic_outcome = PttSessionOutcome.COMPLETED
        self._final_outcome = PttSessionOutcome.CLEANUP_INCOMPLETE
        self._final_safety_receipt: PttSafetyReceipt | None = None
        self._guard: WakePlaybackDuplexGuard | None = None
        self._guard_poisoned = False
        self._decoder: FrameDecoder | None = None
        self._edge_sequence = 0
        self._outbound_queue: asyncio.Queue[bytes | None] = asyncio.Queue(
            maxsize=_NORMAL_QUEUE_ITEMS
        )
        self._playback_queue: asyncio.Queue[_PlaybackDraft | None] = asyncio.Queue(
            maxsize=_NORMAL_QUEUE_ITEMS
        )
        self._ack_received = asyncio.Event()
        self._ack_accepted: bool | None = None
        self._session_open = asyncio.Event()
        self._playback_started = asyncio.Event()
        self._playback_end_seen = asyncio.Event()
        self._playback_effect_closed = asyncio.Event()
        self._cleanup_complete = asyncio.Event()
        self._terminal_event = asyncio.Event()
        self._playback_logically_open = False
        self._playback_effect_open = False
        self._clear_result = False
        self._reader_task: asyncio.Task[None] | None = None
        self._writer_task: asyncio.Task[None] | None = None
        self._playback_task: asyncio.Task[None] | None = None
        self._cleanup_task: asyncio.Task[PttSafetyReceipt] | None = None
        self._watchdog_task: asyncio.Task[None] | None = None
        self._retained_cleanup_tasks: set[asyncio.Task[Any]] = set()
        self._fatal_error: BaseException | None = None

    @property
    def final_outcome(self) -> PttSessionOutcome:
        return self._final_outcome

    @property
    def final_safety_receipt(self) -> PttSafetyReceipt | None:
        return self._final_safety_receipt

    def _guard_instance(self) -> WakePlaybackDuplexGuard:
        if self._guard is None:
            raise RuntimeError("wake playback guard is absent")
        return self._guard

    def _decoder_instance(self) -> FrameDecoder:
        if self._decoder is None:
            raise RuntimeError("wake playback decoder is absent")
        return self._decoder

    def _now(self) -> float:
        value = self._clock.now()
        if type(value) not in {int, float}:
            raise FrameProtocolError(FrameErrorCode.INVALID_CLOCK)
        return float(value)

    async def _sleep_until(self, deadline: float) -> None:
        await self._clock.sleep_until(deadline)

    async def _wait_event_until(self, event: asyncio.Event, deadline: float) -> bool:
        if event.is_set():
            return True
        event_task = asyncio.create_task(event.wait(), name="reachy-wake-event-wait")
        deadline_task = asyncio.create_task(
            self._sleep_until(deadline), name="reachy-wake-deadline-wait"
        )
        try:
            done, pending = await asyncio.wait(
                {event_task, deadline_task}, return_when=asyncio.FIRST_COMPLETED
            )
            for task in pending:
                task.cancel()
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)
            if deadline_task in done and not event.is_set():
                return False
            return event.is_set() or event_task in done
        finally:
            for task in (event_task, deadline_task):
                if not task.done():
                    task.cancel()
            await asyncio.gather(event_task, deadline_task, return_exceptions=True)

    async def _wait_event_or_terminal_until(
        self,
        event: asyncio.Event,
        deadline: float,
    ) -> bool:
        if event.is_set():
            return True
        if self._terminal_event.is_set():
            return False
        event_task = asyncio.create_task(event.wait(), name="reachy-wake-event-wait")
        terminal_task = asyncio.create_task(
            self._terminal_event.wait(), name="reachy-wake-terminal-wait"
        )
        deadline_task = asyncio.create_task(
            self._sleep_until(deadline), name="reachy-wake-deadline-wait"
        )
        try:
            done, pending = await asyncio.wait(
                {event_task, terminal_task, deadline_task},
                return_when=asyncio.FIRST_COMPLETED,
            )
            for task in pending:
                task.cancel()
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)
            return event_task in done or event.is_set()
        finally:
            for task in (event_task, terminal_task, deadline_task):
                if not task.done():
                    task.cancel()
            await asyncio.gather(event_task, terminal_task, deadline_task, return_exceptions=True)

    def _create_runtime_task(
        self,
        operation: Coroutine[Any, Any, None],
        *,
        name: str,
    ) -> asyncio.Task[None]:
        try:
            return asyncio.create_task(operation, name=name)
        except BaseException:
            operation.close()
            raise

    def _create_cleanup_task(
        self,
        operation: Coroutine[Any, Any, PttSafetyReceipt],
        *,
        name: str,
    ) -> asyncio.Task[PttSafetyReceipt]:
        try:
            return asyncio.create_task(operation, name=name)
        except BaseException:
            operation.close()
            raise

    def _retain_cleanup_task(self, task: asyncio.Task[Any]) -> None:
        if task.done():
            return
        self._retained_cleanup_tasks.add(task)
        task.add_done_callback(self._retained_cleanup_tasks.discard)

    def _remember_scalar_fatal(self, error: BaseException) -> None:
        if _is_scalar_fatal(error) and self._fatal_error is None:
            self._fatal_error = error

    def _raise_deferred_fatal(self) -> None:
        if self._fatal_error is not None:
            raise self._fatal_error

    async def _cancel_cleanup_task(
        self,
        task: asyncio.Task[Any],
        *,
        timeout: float,
    ) -> None:
        task.cancel()
        try:
            await asyncio.wait_for(asyncio.shield(task), timeout=timeout)
        except TimeoutError:
            self._retain_cleanup_task(task)
        except asyncio.CancelledError:
            current = asyncio.current_task()
            if current is not None and current.cancelling() == 0:
                return
            self._retain_cleanup_task(task)
            raise
        except BaseException as error:
            if _is_scalar_fatal(error):
                raise

    async def _join_cancelled_tasks_bounded(
        self,
        tasks: list[asyncio.Task[Any]],
        *,
        timeout: float,
        raise_scalar_fatal: bool = True,
    ) -> BaseException | None:
        if not tasks:
            return None
        done, pending = await asyncio.wait(tasks, timeout=timeout)
        fatal: BaseException | None = None
        for task in done:
            try:
                task.result()
            except BaseException as error:
                if _is_scalar_fatal(error) and fatal is None:
                    fatal = error
        for task in pending:
            self._retain_cleanup_task(task)
        if fatal is not None and raise_scalar_fatal:
            raise fatal
        return fatal

    async def _drain_retained_cleanup_tasks(self, *, timeout: float) -> BaseException | None:
        tasks = [task for task in self._retained_cleanup_tasks if not task.done()]
        for task in tasks:
            task.cancel()
        return await self._join_cancelled_tasks_bounded(tasks, timeout=timeout)

    async def _run_bounded_cleanup(
        self,
        operation: Coroutine[Any, Any, Any],
        *,
        name: str,
        timeout: float | None = None,
    ) -> bool | None:
        timeout = _TEARDOWN_SECONDS if timeout is None else timeout
        try:
            task = asyncio.create_task(operation, name=name)
        except BaseException as error:
            operation.close()
            if _is_scalar_fatal(error):
                raise
            return False
        try:
            await asyncio.wait_for(asyncio.shield(task), timeout=timeout)
        except TimeoutError:
            await self._cancel_cleanup_task(task, timeout=timeout)
            return None
        except asyncio.CancelledError:
            await self._cancel_cleanup_task(task, timeout=timeout)
            raise
        except BaseException as error:
            if _is_scalar_fatal(error):
                raise
            return False
        return True

    async def _accept_guarded(
        self,
        direction: StreamDirection,
        frame: WireFrame,
    ) -> GuardDisposition:
        async with self._guard_lock:
            admitted = self._guard_instance().accept(direction, frame, now=self._now())
            return admitted.disposition

    async def _send_control(
        self,
        control: PttControl,
        *,
        timeout: float = _SEND_SECONDS,
        bypass_guard: bool = False,
    ) -> None:
        async with self._guard_lock:
            sequence = self._edge_sequence
            if not bypass_guard:
                frame = ControlFrame(turn_id=self._turn_id, sequence=sequence, control=control)
                self._guard_instance().accept(StreamDirection.EDGE_TO_CORE, frame, now=self._now())
            encoded = encode_control_frame(sequence=sequence, control=control)
            self._edge_sequence += 1
        await asyncio.wait_for(self._outbound_queue.put(encoded), timeout=timeout)

    async def _writer_loop(self) -> None:
        while True:
            frame = await self._outbound_queue.get()
            if frame is None:
                return
            try:
                await asyncio.wait_for(self._transport.send(frame), timeout=_SEND_SECONDS)
            except asyncio.CancelledError:
                raise
            except BaseException as error:
                self._remember_scalar_fatal(error)
                await self._request_cleanup(
                    PttStopSource.PROTOCOL_REJECTED,
                    PttSessionOutcome.CLEANUP_INCOMPLETE,
                    error_reason=PttErrorReason.CLEANUP_INCOMPLETE,
                )
                return

    async def _playback_loop(self) -> None:
        while True:
            draft = await self._playback_queue.get()
            if draft is None:
                return
            if draft.kind is ControlKind.PLAYBACK_START:
                if self._cleanup_requested:
                    continue
                try:
                    await self._media.open_playback(input_format=TRANSPORT_AUDIO_FORMAT)
                except BaseException as error:
                    self._remember_scalar_fatal(error)
                    await self._request_cleanup(
                        PttStopSource.PROTOCOL_REJECTED,
                        PttSessionOutcome.PLAYBACK_FAILED,
                        error_reason=PttErrorReason.PLAYBACK_FAILED,
                    )
                    continue
                self._playback_effect_open = True
                self._playback_started.set()
            elif draft.kind is ControlKind.HEARTBEAT:
                if self._cleanup_requested:
                    continue
                self._playback_buffer.append(draft.pcm)
                pcm = self._playback_buffer.take(len(draft.pcm))
                try:
                    await self._media.write_playback(pcm)
                except BaseException as error:
                    self._remember_scalar_fatal(error)
                    await self._request_cleanup(
                        PttStopSource.PROTOCOL_REJECTED,
                        PttSessionOutcome.PLAYBACK_FAILED,
                        error_reason=PttErrorReason.PLAYBACK_FAILED,
                    )
            elif draft.kind is ControlKind.PLAYBACK_END:
                closed = await self._close_playback_effect()
                if not closed:
                    await self._request_cleanup(
                        PttStopSource.PROTOCOL_REJECTED,
                        PttSessionOutcome.CLEANUP_INCOMPLETE,
                        error_reason=PttErrorReason.CLEANUP_INCOMPLETE,
                    )

    async def _close_playback_effect(self) -> bool:
        closed = True
        try:
            if self._playback_effect_open:
                close_result = await self._run_bounded_cleanup(
                    self._media.close_playback(),
                    name="reachy-wake-playback-close",
                )
                if close_result is None:
                    closed = False
                    await self._request_cleanup(
                        PttStopSource.PROTOCOL_REJECTED,
                        PttSessionOutcome.CLEANUP_INCOMPLETE,
                        error_reason=PttErrorReason.CLEANUP_INCOMPLETE,
                    )
                elif close_result is False:
                    closed = False
                    await self._request_cleanup(
                        PttStopSource.PROTOCOL_REJECTED,
                        PttSessionOutcome.PLAYBACK_FAILED,
                        error_reason=PttErrorReason.PLAYBACK_FAILED,
                    )
        except asyncio.CancelledError:
            raise
        except BaseException as error:
            closed = False
            if _is_scalar_fatal(error):
                self._remember_scalar_fatal(error)
                await self._request_cleanup(
                    PttStopSource.PROTOCOL_REJECTED,
                    PttSessionOutcome.CLEANUP_INCOMPLETE,
                    error_reason=PttErrorReason.CLEANUP_INCOMPLETE,
                )
            else:
                await self._request_cleanup(
                    PttStopSource.PROTOCOL_REJECTED,
                    PttSessionOutcome.PLAYBACK_FAILED,
                    error_reason=PttErrorReason.PLAYBACK_FAILED,
                )
        finally:
            self._playback_effect_open = False
            self._playback_buffer.clear()
            self._playback_effect_closed.set()
        return closed

    async def _reader_loop(self) -> None:
        while not self._terminal:
            try:
                data = await self._transport.receive(MAX_FEED_BYTES)
            except asyncio.CancelledError:
                raise
            except BaseException as error:
                self._remember_scalar_fatal(error)
                await self._request_cleanup(
                    PttStopSource.PEER_EOF,
                    PttSessionOutcome.PEER_CLOSED,
                    error_reason=PttErrorReason.PEER_CLOSED,
                )
                return
            if not data:
                await self._request_cleanup(
                    PttStopSource.PEER_EOF,
                    PttSessionOutcome.PEER_CLOSED,
                    error_reason=PttErrorReason.PEER_CLOSED,
                )
                return
            try:
                frames = self._decoder_instance().feed(data)
                for frame in frames:
                    await self._handle_core_frame(frame)
            except FrameProtocolError:
                self._guard_poisoned = True
                await self._request_cleanup(
                    PttStopSource.PROTOCOL_REJECTED,
                    PttSessionOutcome.PROTOCOL_REJECTED,
                    error_reason=PttErrorReason.PROTOCOL_REJECTED,
                )
                return
            except BaseException as error:
                self._remember_scalar_fatal(error)
                await self._request_cleanup(
                    PttStopSource.WATCHDOG,
                    PttSessionOutcome.CLEANUP_INCOMPLETE,
                    error_reason=PttErrorReason.CLEANUP_INCOMPLETE,
                )
                return

    async def _handle_core_frame(self, frame: WireFrame) -> None:
        disposition = await self._accept_guarded(StreamDirection.CORE_TO_EDGE, frame)
        if isinstance(frame, PcmFrame):
            if disposition is GuardDisposition.ACCEPTED and not self._cleanup_requested:
                await self._playback_queue.put(_PlaybackDraft(ControlKind.HEARTBEAT, frame.pcm))
            return

        control = frame.control
        if control.kind is ControlKind.SESSION_OPEN:
            self._session_open.set()
            await self._send_control(
                PttControl.session_ready(self._turn_id, PttInputMode.REACHY_LOCAL)
            )
        elif control.kind is ControlKind.PLAYBACK_START:
            if not isinstance(control.payload, StartPayload):
                raise FrameProtocolError(FrameErrorCode.INVALID_CONTROL)
            self._playback_logically_open = True
            if not self._cleanup_requested:
                await self._playback_queue.put(_PlaybackDraft(ControlKind.PLAYBACK_START))
        elif control.kind is ControlKind.PLAYBACK_END:
            self._playback_logically_open = False
            self._playback_end_seen.set()
            await self._playback_queue.put(_PlaybackDraft(ControlKind.PLAYBACK_END))
            if not self._cleanup_requested:
                await self._playback_effect_closed.wait()
                await self._request_cleanup(
                    PttStopSource.SUPERVISOR_INPUT,
                    PttSessionOutcome.COMPLETED,
                )
        elif control.kind is ControlKind.SAFETY_ACK:
            if not isinstance(control.payload, AckPayload):
                raise FrameProtocolError(FrameErrorCode.INVALID_CONTROL)
            self._ack_accepted = control.payload.accepted
            self._ack_received.set()
        elif control.kind is ControlKind.ABORT:
            await self._request_cleanup(
                PttStopSource.CORE_ABORT,
                PttSessionOutcome.CANCELLED,
                error_reason=PttErrorReason.TURN_CANCELLED,
            )
        elif control.kind is ControlKind.ERROR:
            await self._request_cleanup(
                PttStopSource.PROTOCOL_REJECTED,
                PttSessionOutcome.PROTOCOL_REJECTED,
                error_reason=PttErrorReason.PROTOCOL_REJECTED,
            )

    async def _watchdog_loop(self, deadline: float) -> None:
        await self._sleep_until(deadline)
        if not self._terminal_event.is_set():
            await self._request_cleanup(
                PttStopSource.WATCHDOG,
                PttSessionOutcome.SESSION_TIMEOUT,
                error_reason=PttErrorReason.SESSION_TIMEOUT,
            )

    def _start_cleanup_operation(
        self,
        operation: Callable[[], Coroutine[Any, Any, bool]],
        *,
        name: str,
    ) -> asyncio.Task[bool] | None:
        try:
            candidate = operation()
        except BaseException as error:
            self._remember_scalar_fatal(error)
            return None
        try:
            return self._task_spawner.start(candidate, name=name)
        except BaseException as error:
            candidate.close()
            self._remember_scalar_fatal(error)
            return None

    async def _observe_local_cleanup(self) -> PttSafetyReceipt:
        operations: tuple[tuple[str, Callable[[], Coroutine[Any, Any, bool]]], ...] = (
            ("playback", self._media.stop_playback),
            ("motion", self._media.stop_motion),
            ("audio_reactive", self._media.disable_audio_reactive),
        )
        positive_by_name = {name: False for name, _operation in operations}
        tasks: dict[str, asyncio.Task[bool]] = {}
        for name, operation in operations:
            task = self._start_cleanup_operation(operation, name=f"reachy-wake-cleanup-{name}")
            if task is not None:
                tasks[name] = task
        if tasks:
            done, pending = await asyncio.wait(
                set(tasks.values()),
                timeout=_CLEANUP_OBSERVATION_SECONDS,
            )
            for task in pending:
                task.cancel()
            if pending:
                fatal = await self._join_cancelled_tasks_bounded(
                    list(pending),
                    timeout=_TEARDOWN_SECONDS,
                    raise_scalar_fatal=False,
                )
                if fatal is not None:
                    self._remember_scalar_fatal(fatal)
            for name, task in tasks.items():
                if task in done:
                    try:
                        positive_by_name[name] = task.result() is True
                    except BaseException as error:
                        self._remember_scalar_fatal(error)
                        positive_by_name[name] = False
        return PttSafetyReceipt(
            turn_id=self._turn_id,
            new_capture_rejected=True,
            recording_stopped=True,
            playback_stopped=positive_by_name["playback"],
            motion_stopped=positive_by_name["motion"],
            audio_reactive_disabled=positive_by_name["audio_reactive"],
            owned_buffers_cleared=self._clear_result,
        )

    async def _request_cleanup(
        self,
        source: PttStopSource,
        outcome: PttSessionOutcome,
        *,
        error_reason: PttErrorReason | None = None,
        cancel_control: bool = False,
    ) -> None:
        if self._cleanup_task is not None:
            return
        self._cleanup_requested = True
        self._semantic_outcome = outcome
        self._cleanup_started_at = self._now()
        operation = self._cleanup_sequence(source, outcome, error_reason, cancel_control)
        self._cleanup_task = self._create_cleanup_task(operation, name="reachy-wake-cleanup")

    async def _cleanup_sequence(
        self,
        source: PttStopSource,
        outcome: PttSessionOutcome,
        error_reason: PttErrorReason | None,
        cancel_control: bool,
    ) -> PttSafetyReceipt:
        if source is PttStopSource.SUPERVISOR_INPUT and outcome is PttSessionOutcome.CANCELLED:
            await self._send_control(
                PttControl.cancel(self._turn_id)
                if cancel_control
                else PttControl.stop(self._turn_id)
            )
        elif error_reason is not None and source is not PttStopSource.CORE_ABORT:
            await self._send_control(
                PttControl.error(self._turn_id, error_reason),
                bypass_guard=self._guard_poisoned,
            )

        if not await self._close_playback_effect():
            outcome = PttSessionOutcome.CLEANUP_INCOMPLETE
        self._clear_result = self._playback_buffer.clear()

        cleanup_deadline = self._now() + _CLEANUP_OBSERVATION_SECONDS
        if self._playback_logically_open:
            saw_end = await self._wait_event_until(self._playback_end_seen, cleanup_deadline)
            if not saw_end:
                outcome = PttSessionOutcome.CLEANUP_INCOMPLETE

        receipt = await self._observe_local_cleanup()
        self._final_safety_receipt = receipt

        try:
            await self._send_control(
                PttControl.safety_receipt(self._turn_id, receipt),
                timeout=_RECEIPT_SEND_SECONDS,
                bypass_guard=self._guard_poisoned,
            )
        except BaseException as error:
            self._remember_scalar_fatal(error)
            outcome = PttSessionOutcome.CLEANUP_INCOMPLETE

        if self._guard_poisoned:
            outcome = PttSessionOutcome.CLEANUP_INCOMPLETE
            final = PttSessionOutcome.CLEANUP_INCOMPLETE
        else:
            ack_deadline = self._now() + _ACK_SECONDS
            if (
                not await self._wait_event_until(self._ack_received, ack_deadline)
                or self._ack_accepted is not True
            ):
                outcome = PttSessionOutcome.CLEANUP_INCOMPLETE

            try:
                final = self._guard_instance().finish()
            except FrameProtocolError:
                final = PttSessionOutcome.CLEANUP_INCOMPLETE
        if outcome is PttSessionOutcome.CLEANUP_INCOMPLETE:
            final = PttSessionOutcome.CLEANUP_INCOMPLETE
        self._final_outcome = final
        self._terminal = True
        self._cleanup_complete.set()
        self._terminal_event.set()
        return receipt

    async def _pre_run_cleanup_sequence(self, outcome: PttSessionOutcome) -> PttSafetyReceipt:
        self._cleanup_requested = True
        self._cleanup_started_at = self._now()
        self._clear_result = self._playback_buffer.clear()
        receipt = await self._observe_local_cleanup()
        self._final_safety_receipt = receipt
        self._final_outcome = (
            outcome if receipt.is_complete() else PttSessionOutcome.CLEANUP_INCOMPLETE
        )
        self._terminal = True
        self._cleanup_complete.set()
        self._terminal_event.set()
        return receipt

    async def _teardown_runtime(self) -> None:
        for queue in (self._outbound_queue, self._playback_queue):
            with suppress(asyncio.QueueFull):
                queue.put_nowait(None)
        tasks = [
            task
            for task in (
                self._reader_task,
                self._writer_task,
                self._playback_task,
                self._watchdog_task,
            )
            if task is not None and not task.done()
        ]
        tasks.extend(task for task in self._retained_cleanup_tasks if not task.done())
        for task in tasks:
            task.cancel()
        if tasks:
            await self._join_cancelled_tasks_bounded(tasks, timeout=_TEARDOWN_SECONDS)
        await self._run_bounded_cleanup(
            self._transport.close(),
            name="reachy-wake-transport-close",
        )
        await self._drain_retained_cleanup_tasks(timeout=_TEARDOWN_SECONDS)

    async def stop(self, source: PttStopSource) -> PttSafetyReceipt:
        async with self._lifecycle_lock:
            if self._cleanup_task is None:
                if not self._run_claimed:
                    self._cleanup_task = self._create_cleanup_task(
                        self._pre_run_cleanup_sequence(PttSessionOutcome.CANCELLED),
                        name="reachy-wake-cleanup",
                    )
                else:
                    await self._request_cleanup(source, PttSessionOutcome.CANCELLED)
            cleanup_task = self._cleanup_task
        if cleanup_task is None:
            raise RuntimeError("wake playback cleanup is absent")
        receipt = await cleanup_task
        self._raise_deferred_fatal()
        return receipt

    async def run(self) -> PttSessionOutcome:
        async with self._lifecycle_lock:
            if self._terminal or self._run_claimed:
                raise RuntimeError("wake playback session is terminal")
            self._run_claimed = True
            self._clear_result = self._playback_buffer.clear()
            self._guard = WakePlaybackDuplexGuard(turn_id=self._turn_id)
            self._decoder = FrameDecoder()
            run_started_at = self._now()
            turn_deadline = run_started_at + _TURN_SECONDS
            try:
                self._writer_task = self._create_runtime_task(
                    self._writer_loop(), name="reachy-wake-writer"
                )
                self._playback_task = self._create_runtime_task(
                    self._playback_loop(), name="reachy-wake-playback"
                )
                self._reader_task = self._create_runtime_task(
                    self._reader_loop(), name="reachy-wake-reader"
                )
                self._watchdog_task = self._create_runtime_task(
                    self._watchdog_loop(turn_deadline), name="reachy-wake-watchdog"
                )
            except BaseException as error:
                self._remember_scalar_fatal(error)
                self._final_outcome = PttSessionOutcome.CLEANUP_INCOMPLETE
                self._terminal = True
                self._terminal_event.set()
                await self._teardown_runtime()
                self._raise_deferred_fatal()
                return self._final_outcome

        try:
            handshake_deadline = run_started_at + _HANDSHAKE_SECONDS
            if (
                not await self._wait_event_or_terminal_until(self._session_open, handshake_deadline)
                and not self._terminal_event.is_set()
            ):
                await self._request_cleanup(
                    PttStopSource.WATCHDOG,
                    PttSessionOutcome.SESSION_TIMEOUT,
                    error_reason=PttErrorReason.SESSION_TIMEOUT,
                )
            await self._terminal_event.wait()
            if self._cleanup_task is not None:
                await self._cleanup_task
            self._raise_deferred_fatal()
            return self._final_outcome
        except asyncio.CancelledError:
            await self._request_cleanup(
                PttStopSource.SUPERVISOR_INPUT,
                PttSessionOutcome.CANCELLED,
                cancel_control=True,
            )
            if self._cleanup_task is not None:
                await self._cleanup_task
            raise
        finally:
            await self._teardown_runtime()


__all__ = ["ReachyWakePlaybackSession"]
