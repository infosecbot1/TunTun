"""Fail-closed Reachy-local wake/VAD composition."""

from __future__ import annotations

import asyncio
import base64
import io
import json
import math
import os
import wave
from collections.abc import Callable, Coroutine
from contextlib import suppress
from dataclasses import dataclass, field
from typing import Any, Final, Protocol, TypeVar, cast
from uuid import UUID, uuid4

from tuntun_contracts.poc.framing import TRANSPORT_AUDIO_FORMAT
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_contracts.speech import PCM16_MONO_WAV_HEADER_BYTES

from tuntun_edge.audio.buffer import MAX_TURN_BYTES, AudioRing
from tuntun_edge.audio.model_adapters import (
    LocalStopInferenceAdapter,
    LocalVadInferenceAdapter,
    LocalWakeInferenceAdapter,
    load_verified_local_inference_capabilities,
)
from tuntun_edge.audio.session import (
    DEFAULT_MAX_POST_WAKE_FRAMES,
    PostWakeAudio,
    TurnCancelled,
    TurnFinished,
    TurnStarted,
    VadPort,
    WakeDecisionPort,
    WakeVadSessionCoordinator,
)
from tuntun_edge.audio.vad import GovernedVadInference, VoiceActivityDetector
from tuntun_edge.audio.wakeword import (
    WAKE_FRAME_BYTES,
    GovernedWakeInference,
    StopDetector,
    WakeDetector,
)
from tuntun_edge.poc.ports import ReachyLocalMediaPort
from tuntun_edge.safety.control_flow import partition_control_flow

_BYTES_PER_SECOND: Final = 32_000
_PRE_ROLL_SECONDS: Final = 3
_DEFAULT_HANDOFF_SECONDS: Final = 120.0
_MAX_HANDOFF_SECONDS: Final = 310.0
_MAX_CAPTURE_CHUNK_BYTES: Final = 65_536
_DEFAULT_WAKE_ACK_SECONDS: Final = 0.5
_MAX_WAKE_ACK_SECONDS: Final = 0.5
_WAKE_ACK_SCHEDULER_HEADROOM_SECONDS: Final = 0.025
_DEFAULT_STDIO_HANDOFF_SEND_SECONDS: Final = 0.5
_MAX_STDIO_HANDOFF_SEND_SECONDS: Final = 0.5
_HANDOFF_CANCEL_OBSERVE_SECONDS: Final = 0.05
_DEFAULT_CLEANUP_SECONDS: Final = 0.25
_MAX_CLEANUP_SECONDS: Final = 0.25
_DEFAULT_WAKE_THRESHOLD: Final = 0.8
_DEFAULT_STOP_THRESHOLD: Final = 0.8
_DEFAULT_VAD_THRESHOLD: Final = 500_000
_WAKE_HANDOFF_STDOUT_FD: Final = 1
_MAX_WAKE_HANDOFF_ENVELOPE_BYTES: Final = 12 * 1024 * 1024
_CONTROL_FLOW_ERRORS: tuple[type[BaseException], ...] = (
    asyncio.CancelledError,
    KeyboardInterrupt,
    SystemExit,
    GeneratorExit,
)
_TaskT = TypeVar("_TaskT")


class WakeRuntimeError(RuntimeError):
    """Content-free wake runtime rejection."""

    def __init__(self) -> None:
        super().__init__("wake-runtime-rejected")

    def __repr__(self) -> str:
        return "WakeRuntimeError()"


class WakeHandoffAdmission:
    """Cooperative gate for trusted handoffs; not an atomic transport dispatcher."""

    __slots__ = ("_generation", "_revoked", "_turn_id")

    def __init__(self, *, turn_id: UUID, generation: int) -> None:
        if type(turn_id) is not UUID or type(generation) is not int or generation < 1:
            raise WakeRuntimeError
        self._turn_id = turn_id
        self._generation = generation
        self._revoked = False

    @property
    def generation(self) -> int:
        return self._generation

    def revoke(self) -> None:
        self._revoked = True

    def accepts_outbound_effect(self, *, turn_id: UUID, generation: int) -> bool:
        return (
            self._revoked is False
            and type(turn_id) is UUID
            and type(generation) is int
            and turn_id == self._turn_id
            and generation == self._generation
        )

    def require_outbound_effect(self, *, turn_id: UUID, generation: int) -> None:
        if not self.accepts_outbound_effect(turn_id=turn_id, generation=generation):
            raise WakeRuntimeError


@dataclass(frozen=True, repr=False, slots=True)
class PostWakeTurn:
    turn_id: UUID
    wav_bytes: bytes = field(repr=False)
    handoff_generation: int
    admission: WakeHandoffAdmission = field(repr=False)
    action_context: object | None = None
    consent_challenge: object | None = None

    def __post_init__(self) -> None:
        if (
            type(self.turn_id) is not UUID
            or type(self.handoff_generation) is not int
            or type(self.admission) is not WakeHandoffAdmission
            or not self.admission.accepts_outbound_effect(
                turn_id=self.turn_id,
                generation=self.handoff_generation,
            )
        ):
            raise WakeRuntimeError
        _require_pcm16_mono_wav(self.wav_bytes)


class WakeAckPort(Protocol):
    async def acknowledge_wake(self, *, turn_id: UUID, wake_score_micros: int) -> None: ...


class WakeTurnHandoffPort(Protocol):
    """Trusted local handoff that must check turn.admission at outbound boundaries."""

    async def handle_turn(self, turn: PostWakeTurn) -> None: ...


class WakeSafetyPort(Protocol):
    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt: ...


def _require_pcm16_mono_wav(payload: object) -> bytes:
    if type(payload) is not bytes:
        raise WakeRuntimeError
    wav_bytes = payload
    if (
        not wav_bytes
        or len(wav_bytes) <= PCM16_MONO_WAV_HEADER_BYTES
        or len(wav_bytes) > MAX_TURN_BYTES + PCM16_MONO_WAV_HEADER_BYTES
    ):
        raise WakeRuntimeError
    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as wav_file:
            if (
                wav_file.getnchannels() != 1
                or wav_file.getsampwidth() != 2
                or wav_file.getframerate() != TRANSPORT_AUDIO_FORMAT.sample_rate_hz
            ):
                raise WakeRuntimeError
            pcm = wav_file.readframes(wav_file.getnframes())
            if not pcm or len(pcm) > MAX_TURN_BYTES or len(pcm) % 2 != 0:
                raise WakeRuntimeError
            if wav_bytes != _canonical_pcm16_mono_wav(pcm):
                raise WakeRuntimeError
    except WakeRuntimeError:
        raise
    except (EOFError, OSError, TypeError, ValueError, wave.Error):
        raise WakeRuntimeError from None
    return wav_bytes


def _canonical_pcm16_mono_wav(pcm: bytes) -> bytes:
    destination = io.BytesIO()
    try:
        with wave.open(destination, "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(TRANSPORT_AUDIO_FORMAT.sample_rate_hz)
            wav_file.writeframes(pcm)
    except Exception:
        raise WakeRuntimeError from None
    return destination.getvalue()


def _pcm16_mono_wav(pcm: object) -> bytes:
    checked = _require_turn_pcm(pcm)
    return _require_pcm16_mono_wav(_canonical_pcm16_mono_wav(checked))


def _require_turn_pcm(pcm: object) -> bytes:
    if type(pcm) is not bytes or not pcm or len(pcm) > MAX_TURN_BYTES or len(pcm) % 2 != 0:
        raise WakeRuntimeError
    return pcm


class WakeRuntime:
    """Consume exact Reachy capture frames and hand off one bounded post-wake turn."""

    __slots__ = (
        "_cleanup_failed",
        "_cleanup_lock",
        "_cleanup_started",
        "_active_turn_id",
        "_background_tasks",
        "_cleanup_timeout_seconds",
        "_coordinator",
        "_capture_late_close_deadline",
        "_capture_late_close_required",
        "_capture_open",
        "_capture_open_task",
        "_capture_remainder",
        "_handoff",
        "_handoff_admission",
        "_handoff_generation",
        "_handoff_started",
        "_handoff_task",
        "_handoff_timeout_seconds",
        "_media",
        "_post_wake",
        "_ring",
        "_run_claimed",
        "_safety",
        "_stop_requested",
        "_wake_ack",
        "_wake_ack_timeout_seconds",
    )

    def __init__(
        self,
        *,
        media: ReachyLocalMediaPort,
        wake_detector: WakeDecisionPort,
        vad: VadPort,
        handoff: WakeTurnHandoffPort,
        wake_ack: WakeAckPort,
        safety: WakeSafetyPort,
        stop_detector: WakeDecisionPort | None = None,
        ring: AudioRing | None = None,
        max_post_wake_frames: int = DEFAULT_MAX_POST_WAKE_FRAMES,
        turn_id_factory: Callable[[], UUID] = uuid4,
        handoff_timeout_seconds: float = _DEFAULT_HANDOFF_SECONDS,
        wake_ack_timeout_seconds: float = _DEFAULT_WAKE_ACK_SECONDS,
        cleanup_timeout_seconds: float = _DEFAULT_CLEANUP_SECONDS,
    ) -> None:
        if not isinstance(media, ReachyLocalMediaPort):
            raise TypeError("wake-runtime-media-port")
        if not callable(getattr(handoff, "handle_turn", None)):
            raise TypeError("wake-runtime-handoff-port")
        if not callable(getattr(wake_ack, "acknowledge_wake", None)):
            raise TypeError("wake-runtime-wake-ack-port")
        if not callable(getattr(safety, "stop_all", None)):
            raise TypeError("wake-runtime-safety-port")
        if (
            type(handoff_timeout_seconds) not in {int, float}
            or not math.isfinite(float(handoff_timeout_seconds))
            or not 0 < float(handoff_timeout_seconds) <= _MAX_HANDOFF_SECONDS
        ):
            raise ValueError("wake-runtime-handoff-timeout")
        if (
            type(wake_ack_timeout_seconds) not in {int, float}
            or not math.isfinite(float(wake_ack_timeout_seconds))
            or not 0 < float(wake_ack_timeout_seconds) <= _MAX_WAKE_ACK_SECONDS
        ):
            raise ValueError("wake-runtime-wake-ack-timeout")
        if (
            type(cleanup_timeout_seconds) not in {int, float}
            or not math.isfinite(float(cleanup_timeout_seconds))
            or not 0 < float(cleanup_timeout_seconds) <= _MAX_CLEANUP_SECONDS
        ):
            raise ValueError("wake-runtime-cleanup-timeout")
        runtime_ring = (
            AudioRing(
                bytes_per_second=_BYTES_PER_SECOND,
                pre_roll_seconds=_PRE_ROLL_SECONDS,
                turn_limit_bytes=MAX_TURN_BYTES,
            )
            if ring is None
            else ring
        )
        self._media = media
        self._handoff = handoff
        self._handoff_timeout_seconds = float(handoff_timeout_seconds)
        self._wake_ack = wake_ack
        self._wake_ack_timeout_seconds = float(wake_ack_timeout_seconds)
        self._safety = safety
        self._cleanup_timeout_seconds = float(cleanup_timeout_seconds)
        self._ring = runtime_ring
        self._coordinator = WakeVadSessionCoordinator(
            ring=runtime_ring,
            wake_detector=wake_detector,
            vad=vad,
            stop_detector=stop_detector,
            max_post_wake_frames=max_post_wake_frames,
            turn_id_factory=turn_id_factory,
        )
        self._post_wake = bytearray()
        self._capture_remainder = bytearray()
        self._capture_open = False
        self._capture_open_task: asyncio.Task[None] | None = None
        self._capture_late_close_required = False
        self._capture_late_close_deadline: float | None = None
        self._active_turn_id: UUID | None = None
        self._run_claimed = False
        self._handoff_started = False
        self._handoff_generation = 0
        self._handoff_admission: WakeHandoffAdmission | None = None
        self._handoff_task: asyncio.Task[None] | None = None
        self._stop_requested = False
        self._cleanup_failed = False
        self._cleanup_started = False
        self._background_tasks: set[asyncio.Task[Any]] = set()
        self._cleanup_lock = asyncio.Lock()

    async def run_until_idle(self) -> None:
        if self._run_claimed:
            raise WakeRuntimeError
        self._run_claimed = True
        primary: BaseException | None = None
        try:
            await self._open_capture_once()
            await self._read_until_terminal()
        except BaseException as error:
            primary = error
        cleanup_error: BaseException | None = None
        try:
            await self._cleanup_once()
        except BaseException as error:
            cleanup_error = error
        if primary is not None:
            _raise_preserving_control_flow(primary, cleanup_error=cleanup_error)
            raise WakeRuntimeError from None
        if cleanup_error is not None:
            _raise_preserving_control_flow(cleanup_error)
            raise WakeRuntimeError from None

    async def _open_capture_once(self) -> None:
        if self._stop_requested or self._cleanup_started:
            raise WakeRuntimeError
        task = _create_task(
            self._open_capture_guarded(),
            name="wake-runtime-open-capture",
        )
        self._capture_open_task = task
        try:
            await task
        finally:
            if self._capture_open_task is task:
                self._capture_open_task = None

    async def _open_capture_guarded(self) -> None:
        await self._media.open_capture(
            output_format=TRANSPORT_AUDIO_FORMAT,
            max_frame_bytes=WAKE_FRAME_BYTES,
        )
        self._capture_open = True
        if self._stop_requested or self._cleanup_started:
            self._capture_late_close_required = True
        if not self._capture_late_close_required:
            return
        timeout = (
            self._cleanup_timeout_seconds
            if self._capture_late_close_deadline is None
            else _remaining_seconds(self._capture_late_close_deadline)
        )
        if timeout <= 0.0:
            timeout = self._cleanup_timeout_seconds
        if not await self._close_capture_once(
            timeout=timeout,
            task_name="wake-runtime-late-close-capture",
        ):
            raise WakeRuntimeError
        self._capture_late_close_required = False
        self._capture_late_close_deadline = None

    async def _close_capture_once(self, *, timeout: float, task_name: str) -> bool:
        task = _create_task(self._media.close_capture(), name=task_name)
        done, pending = await asyncio.wait({task}, timeout=max(0.0, timeout))
        if pending:
            task.cancel()
            if not await _observe_task_bounded(task, timeout=0.0):
                self._retain_background_task(task)
            return False
        try:
            result = task.result()
        except BaseException as error:
            _raise_preserving_control_flow(error)
            raise WakeRuntimeError from None
        if result is True:
            self._capture_open = False
            return True
        return False

    async def privacy(self) -> None:
        await self._preempt_active_turn("privacy")

    async def cancel(self) -> None:
        await self._preempt_active_turn("cancel")

    async def stop(self) -> None:
        await self._preempt_active_turn("cancel")

    async def _preempt_active_turn(self, reason: str) -> None:
        if reason not in {"privacy", "cancel"}:
            raise WakeRuntimeError
        self._stop_requested = True
        self._revoke_handoff_admission()
        preempt_error: BaseException | None = None
        if reason == "privacy":
            try:
                self._coordinator.privacy()
            except BaseException as error:
                preempt_error = error
        else:
            try:
                self._coordinator.cancel()
            except BaseException as error:
                preempt_error = error
        local_audio_error = _local_audio_clear_error(self._clear_local_audio_state())
        handoff_task = self._request_handoff_cancel_for_preemption()
        handoff_observe_task: asyncio.Task[bool] | None = None
        if handoff_task is not None:
            handoff_observe_task = _create_task(
                _observe_task_bounded(handoff_task, timeout=_HANDOFF_CANCEL_OBSERVE_SECONDS),
                name=f"wake-runtime-preempt-handoff-observe:{reason}",
            )
        cleanup_task = _create_task(
            self._cleanup_once(),
            name=f"wake-runtime-preempt-cleanup:{reason}",
        )
        cleanup_error: BaseException | None = None
        handoff_error: BaseException | None = None
        try:
            await _await_shielded_task(cleanup_task)
        except BaseException as error:
            cleanup_error = error
        if handoff_observe_task is not None:
            try:
                await _await_shielded_task(handoff_observe_task)
            except BaseException as error:
                handoff_error = error
        if any(
            error is not None
            for error in (preempt_error, local_audio_error, cleanup_error, handoff_error)
        ):
            _raise_control_flow_from_errors(
                (preempt_error, local_audio_error, cleanup_error, handoff_error),
                control_flow_note="additional wake runtime control-flow failure",
                failure_note="additional wake runtime failure",
            )
            raise WakeRuntimeError from None

    async def _read_until_terminal(self) -> None:
        while not self._stop_requested:
            chunk = await self._media.read_capture()
            if chunk is None:
                return
            self._append_capture_chunk(chunk)
            while not self._stop_requested and len(self._capture_remainder) >= WAKE_FRAME_BYTES:
                checked_frame = self._pop_next_wake_frame()
                events = self._coordinator.process_frame(checked_frame)
                for event in events:
                    if isinstance(event, TurnStarted):
                        self._active_turn_id = event.turn_id
                        await self._ack_wake(event)
                        _wipe(self._post_wake)
                        continue
                    if isinstance(event, PostWakeAudio):
                        self._append_post_wake(event.pcm)
                        continue
                    if isinstance(event, TurnFinished):
                        await self._handoff_once(event.turn_id)
                        self._stop_requested = True
                        return
                    if isinstance(event, TurnCancelled):
                        _raise_local_audio_clear_failure(self._clear_local_audio_state())
                        self._stop_requested = True
                        return

    def _append_capture_chunk(self, chunk: object) -> None:
        if (
            type(chunk) is not bytes
            or not chunk
            or len(chunk) > _MAX_CAPTURE_CHUNK_BYTES
            or len(chunk) % 2 != 0
            or len(self._capture_remainder) > _MAX_CAPTURE_CHUNK_BYTES - len(chunk)
        ):
            raise WakeRuntimeError
        self._capture_remainder.extend(chunk)

    def _pop_next_wake_frame(self) -> bytes:
        frame = bytes(self._capture_remainder[:WAKE_FRAME_BYTES])
        self._capture_remainder[:WAKE_FRAME_BYTES] = b"\x00" * WAKE_FRAME_BYTES
        del self._capture_remainder[:WAKE_FRAME_BYTES]
        return frame

    def _append_post_wake(self, pcm: bytes) -> None:
        checked = _require_exact_wake_frame(pcm)
        if len(self._post_wake) > MAX_TURN_BYTES - len(checked):
            raise WakeRuntimeError
        self._post_wake.extend(checked)

    async def _handoff_once(self, turn_id: UUID) -> None:
        if self._handoff_started:
            raise WakeRuntimeError
        self._handoff_started = True
        admission = self._new_handoff_admission(turn_id)
        turn = PostWakeTurn(
            turn_id=turn_id,
            wav_bytes=_pcm16_mono_wav(bytes(self._post_wake)),
            handoff_generation=admission.generation,
            admission=admission,
        )
        deadline = _deadline_after(self._handoff_timeout_seconds)
        task = _create_task(self._handoff.handle_turn(turn), name=f"wake-runtime-handoff:{turn_id}")
        self._handoff_task = task
        try:
            done, _pending = await asyncio.wait(
                {task},
                timeout=_initial_wait_seconds(
                    deadline,
                    cancellation_observe_seconds=_HANDOFF_CANCEL_OBSERVE_SECONDS,
                ),
            )
            if not done:
                task.cancel()
                if not await _observe_task_bounded(
                    task,
                    timeout=min(
                        _HANDOFF_CANCEL_OBSERVE_SECONDS,
                        _remaining_seconds(deadline),
                    ),
                ):
                    self._retain_background_task(task)
                raise WakeRuntimeError
            task.result()
        except asyncio.CancelledError:
            if self._stop_requested and task.cancelled():
                return
            task.cancel()
            if not await _observe_task_bounded(
                task,
                timeout=min(_HANDOFF_CANCEL_OBSERVE_SECONDS, _remaining_seconds(deadline)),
            ):
                self._retain_background_task(task)
            raise
        except BaseException as error:
            _raise_preserving_control_flow(error)
            raise WakeRuntimeError from None
        finally:
            admission.revoke()
            if self._handoff_admission is admission:
                self._handoff_admission = None
            if self._handoff_task is task:
                if not task.done():
                    self._retain_background_task(task)
                self._handoff_task = None

    def _new_handoff_admission(self, turn_id: UUID) -> WakeHandoffAdmission:
        if self._handoff_generation >= 2**31 - 1:
            raise WakeRuntimeError
        self._handoff_generation += 1
        admission = WakeHandoffAdmission(turn_id=turn_id, generation=self._handoff_generation)
        self._handoff_admission = admission
        return admission

    def _revoke_handoff_admission(self) -> None:
        admission = self._handoff_admission
        if admission is not None:
            admission.revoke()

    async def _ack_wake(self, event: TurnStarted) -> None:
        deadline = _deadline_after(
            self._wake_ack_timeout_seconds
            - min(
                _WAKE_ACK_SCHEDULER_HEADROOM_SECONDS,
                self._wake_ack_timeout_seconds / 10,
            )
        )
        task = _create_task(
            self._wake_ack.acknowledge_wake(
                turn_id=event.turn_id,
                wake_score_micros=event.wake_score_micros,
            ),
            name=f"wake-runtime-ack:{event.turn_id}",
        )
        try:
            done, _pending = await asyncio.wait(
                {task},
                timeout=_initial_wait_seconds(
                    deadline,
                    cancellation_observe_seconds=_HANDOFF_CANCEL_OBSERVE_SECONDS,
                ),
            )
            if not done:
                task.cancel()
                if not await _observe_task_bounded(
                    task,
                    timeout=min(
                        _HANDOFF_CANCEL_OBSERVE_SECONDS,
                        _remaining_seconds(deadline),
                    ),
                ):
                    self._retain_background_task(task)
                raise WakeRuntimeError
            task.result()
        except asyncio.CancelledError:
            task.cancel()
            if not await _observe_task_bounded(
                task,
                timeout=min(_HANDOFF_CANCEL_OBSERVE_SECONDS, _remaining_seconds(deadline)),
            ):
                self._retain_background_task(task)
            raise
        except BaseException as error:
            _raise_preserving_control_flow(error)
            raise WakeRuntimeError from None

    def _request_handoff_cancel_for_preemption(self) -> asyncio.Task[None] | None:
        task = self._handoff_task
        if task is None or task.done():
            return None
        task.cancel()
        return task

    def _retain_background_task(self, task: asyncio.Task[Any]) -> None:
        if task.done() or task in self._background_tasks:
            return
        self._background_tasks.add(task)
        task.add_done_callback(self._observe_background_task)

    def _observe_background_task(self, task: asyncio.Task[Any]) -> None:
        self._background_tasks.discard(task)
        try:
            task.result()
        except BaseException:
            return

    async def _cleanup_once(self) -> None:
        async with self._cleanup_lock:
            if self._cleanup_started:
                if self._cleanup_failed:
                    raise WakeRuntimeError
                return
            self._cleanup_started = True
            self._stop_requested = True
            cleanup_turn_id = self._active_turn_id
            cleanup_deadline = _deadline_after(self._cleanup_timeout_seconds)
            open_task = self._capture_open_task
            if open_task is not None and not open_task.done():
                self._capture_late_close_required = True
                self._capture_late_close_deadline = cleanup_deadline
            failures = False
            control_flow_errors: list[BaseException] = []
            failures = (
                _record_cleanup_failures(
                    self._clear_local_audio_state(),
                    control_flow_errors,
                )
                or failures
            )
            operations: dict[str, asyncio.Task[Any]] = {}
            for name, operation in (
                ("close_capture", self._media.close_capture),
                ("stop_all", lambda: self._safety.stop_all(cleanup_turn_id)),
            ):
                try:
                    task = _create_task(operation(), name=f"wake-runtime-cleanup:{name}")
                except BaseException as error:
                    control_flow, has_failure = partition_control_flow(error)
                    control_flow_errors.extend(control_flow)
                    failures = failures or has_failure
                else:
                    operations[name] = task
                    self._retain_background_task(task)
            done: set[asyncio.Task[Any]] = set()
            pending: set[asyncio.Task[Any]] = set()
            if operations:
                done, pending = await asyncio.wait(
                    set(operations.values()),
                    timeout=_remaining_seconds(cleanup_deadline),
                )
            if pending:
                failures = True
                for task in pending:
                    task.cancel()
                for task in pending:
                    if not await _observe_task_bounded(task, timeout=0.0):
                        self._retain_background_task(task)
            for name, task in operations.items():
                if task not in done:
                    continue
                try:
                    result = task.result()
                except BaseException as error:
                    control_flow, has_failure = partition_control_flow(error)
                    control_flow_errors.extend(control_flow)
                    failures = failures or has_failure
                else:
                    if name == "close_capture" and result is not True:
                        failures = True
                    if name == "close_capture" and result is True:
                        self._capture_open = False
                    if name == "stop_all" and not _complete_safety_receipt(
                        result,
                        turn_id=cleanup_turn_id,
                    ):
                        failures = True
            failures = (
                await self._await_pending_open_capture_cleanup(
                    open_task,
                    deadline=cleanup_deadline,
                    control_flow_errors=control_flow_errors,
                )
                or failures
            )
            failures = self._capture_open or failures
            failures = (
                _record_cleanup_failures(
                    self._clear_local_audio_state(),
                    control_flow_errors,
                )
                or failures
            )
            self._active_turn_id = None
            if control_flow_errors:
                self._cleanup_failed = True
                primary = control_flow_errors[0]
                for _additional in control_flow_errors[1:]:
                    primary.add_note("additional wake runtime cleanup control-flow failure")
                if failures:
                    primary.add_note("additional wake runtime cleanup failure")
                raise primary from None
            if failures:
                self._cleanup_failed = True
                raise WakeRuntimeError

    async def _await_pending_open_capture_cleanup(
        self,
        task: asyncio.Task[None] | None,
        *,
        deadline: float,
        control_flow_errors: list[BaseException],
    ) -> bool:
        if task is None:
            return False
        if not task.done():
            done, _pending = await asyncio.wait({task}, timeout=_remaining_seconds(deadline))
            if not done:
                self._retain_background_task(task)
                return True
        try:
            task.result()
        except BaseException as error:
            control_flow, has_failure = partition_control_flow(error)
            control_flow_errors.extend(control_flow)
            return has_failure
        return False

    def _clear_local_audio_state(self) -> tuple[BaseException, ...]:
        errors: list[BaseException] = []
        self._revoke_handoff_admission()
        for operation in (self._coordinator.cancel, self._ring.clear):
            try:
                operation()
            except BaseException as error:
                errors.append(error)
        _wipe(self._post_wake)
        _wipe(self._capture_remainder)
        return tuple(errors)


class ActiveReachyPttStateReader:
    """Lazy wrapper to keep wake imports free of Core/PTT state dependencies until used."""

    __slots__ = ("_reader",)

    def __init__(self) -> None:
        try:
            from tuntun_edge.bootstrap.ptt import ActiveReachyPttStateReader as Reader
        except _CONTROL_FLOW_ERRORS:
            raise
        except BaseException:
            raise WakeRuntimeError from None
        self._reader = Reader()

    def read(self) -> object:
        try:
            return self._reader.read()
        except _CONTROL_FLOW_ERRORS:
            raise
        except BaseException:
            raise WakeRuntimeError from None


def build_production_reachy_local_sdk_adapter(*, expected_runtime: object) -> object:
    """Lazy wrapper around the Reachy production SDK/media composer."""

    try:
        from tuntun_edge.adapters.reachy.local_sdk import (
            build_production_reachy_local_sdk_adapter as factory,
        )

        return cast(object, factory(expected_runtime=cast(Any, expected_runtime)))
    except _CONTROL_FLOW_ERRORS:
        raise
    except BaseException:
        raise WakeRuntimeError from None


class _ProductionWakeSafety:
    __slots__ = ("_cleanup_once",)

    def __init__(self, sdk: object) -> None:
        cleanup_once = getattr(sdk, "cleanup_once", None)
        if not callable(cleanup_once):
            raise WakeRuntimeError
        self._cleanup_once = cast(Callable[[], Coroutine[Any, Any, object]], cleanup_once)

    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
        try:
            receipt = await self._cleanup_once()
            return SafetyReceipt(
                turn_id=turn_id,
                playback_stopped=getattr(receipt, "playback_stopped", None) is True,
                motion_stopped=getattr(receipt, "motion_stopped", None) is True,
                buffers_cleared=getattr(receipt, "owned_buffers_cleared", None) is True,
            )
        except _CONTROL_FLOW_ERRORS:
            raise
        except BaseException:
            raise WakeRuntimeError from None


class _ProductionWakeAck:
    __slots__ = ("_media", "_pcm")

    def __init__(self, media: ReachyLocalMediaPort) -> None:
        if not isinstance(media, ReachyLocalMediaPort):
            raise WakeRuntimeError
        self._media = media
        self._pcm = _fixed_ack_tone_pcm()

    async def acknowledge_wake(self, *, turn_id: UUID, wake_score_micros: int) -> None:
        if type(turn_id) is not UUID or type(wake_score_micros) is not int:
            raise WakeRuntimeError
        playback_open = False
        primary: BaseException | None = None
        try:
            await self._media.open_playback(input_format=TRANSPORT_AUDIO_FORMAT)
            playback_open = True
            await self._media.write_playback(self._pcm)
        except BaseException as error:
            primary = error
        finally:
            close_ok = True
            if playback_open:
                try:
                    closed = await self._media.close_playback()
                except _CONTROL_FLOW_ERRORS:
                    raise
                except BaseException:
                    closed = False
                close_ok = closed is True
        if isinstance(primary, _CONTROL_FLOW_ERRORS):
            raise primary
        if primary is not None or not close_ok:
            raise WakeRuntimeError from None


class _ProductionStdioWakeTurnHandoff:
    __slots__ = ("_send_timeout_seconds", "_stdout_fd", "_write_waiter")

    def __init__(
        self,
        *,
        stdout_fd: int = _WAKE_HANDOFF_STDOUT_FD,
        send_timeout_seconds: float = _DEFAULT_STDIO_HANDOFF_SEND_SECONDS,
    ) -> None:
        if type(stdout_fd) is not int or stdout_fd < 0:
            raise WakeRuntimeError
        if (
            type(send_timeout_seconds) is not float and type(send_timeout_seconds) is not int
        ) or not 0.0 < float(send_timeout_seconds) <= _MAX_STDIO_HANDOFF_SEND_SECONDS:
            raise WakeRuntimeError
        _make_nonblocking(stdout_fd)
        self._stdout_fd = stdout_fd
        self._send_timeout_seconds = float(send_timeout_seconds)
        self._write_waiter: asyncio.Future[None] | None = None

    async def handle_turn(self, turn: PostWakeTurn) -> None:
        try:
            turn.admission.require_outbound_effect(
                turn_id=turn.turn_id,
                generation=turn.handoff_generation,
            )
            payload = _encode_wake_handoff_payload(turn)
            await self._send_payload(payload)
        except _CONTROL_FLOW_ERRORS:
            raise
        except BaseException:
            raise WakeRuntimeError from None

    async def _send_payload(self, payload: bytes) -> None:
        if type(payload) is not bytes or not payload:
            raise WakeRuntimeError
        deadline = _deadline_after(self._send_timeout_seconds)
        offset = 0
        while offset < len(payload):
            if _remaining_seconds(deadline) <= 0.0:
                raise WakeRuntimeError
            try:
                written = os.write(self._stdout_fd, payload[offset:])
            except BlockingIOError:
                await self._wait_for_write(deadline)
                continue
            except InterruptedError:
                continue
            except OSError:
                raise WakeRuntimeError from None
            if written <= 0:
                raise WakeRuntimeError
            offset += written

    async def _wait_for_write(self, deadline: float) -> None:
        loop = asyncio.get_running_loop()
        if self._write_waiter is not None:
            raise WakeRuntimeError
        waiter = loop.create_future()
        self._write_waiter = waiter

        def wake() -> None:
            _wake_waiter(waiter)

        try:
            loop.add_writer(self._stdout_fd, wake)
        except (NotImplementedError, OSError, RuntimeError):
            self._write_waiter = None
            raise WakeRuntimeError from None
        try:
            await asyncio.wait_for(waiter, timeout=_remaining_seconds(deadline))
        except TimeoutError:
            raise WakeRuntimeError from None
        finally:
            with suppress(OSError, RuntimeError):
                loop.remove_writer(self._stdout_fd)
            if self._write_waiter is waiter:
                self._write_waiter = None


def build_production_wake_runtime(
    *args: object,
    invocation: object | None = None,
    **kwargs: object,
) -> WakeRuntime:
    if args or kwargs or invocation is None:
        raise WakeRuntimeError
    try:
        capabilities = load_verified_local_inference_capabilities()
        deployment = ActiveReachyPttStateReader().read()
        _require_bound_wake_deployment(deployment, invocation)
        expected_runtime = getattr(deployment, "runtime", None)
        if expected_runtime is None:
            raise WakeRuntimeError
        sdk = build_production_reachy_local_sdk_adapter(expected_runtime=expected_runtime)
        _qualify_sdk_for_wake_unsupervised(sdk)
        media = getattr(sdk, "media", None)
        if not isinstance(media, ReachyLocalMediaPort):
            raise WakeRuntimeError
        wake_inference = LocalWakeInferenceAdapter(capabilities.wake)
        stop_inference = LocalStopInferenceAdapter(capabilities.stop)
        vad_inference = LocalVadInferenceAdapter(
            capabilities.vad,
            expected_model_id=capabilities.vad.model_id,
        )
        return WakeRuntime(
            media=media,
            wake_detector=WakeDetector(
                cast(GovernedWakeInference, wake_inference),
                threshold=_DEFAULT_WAKE_THRESHOLD,
            ),
            vad=VoiceActivityDetector(
                cast(GovernedVadInference, vad_inference),
                threshold=_DEFAULT_VAD_THRESHOLD,
            ),
            handoff=_ProductionStdioWakeTurnHandoff(),
            wake_ack=_ProductionWakeAck(media),
            safety=_ProductionWakeSafety(sdk),
            stop_detector=StopDetector(
                cast(GovernedWakeInference, stop_inference),
                threshold=_DEFAULT_STOP_THRESHOLD,
            ),
        )
    except WakeRuntimeError:
        raise
    except _CONTROL_FLOW_ERRORS:
        raise
    except BaseException:
        raise WakeRuntimeError from None


def _require_bound_wake_deployment(deployment: object, invocation: object) -> None:
    try:
        from tuntun_edge.bootstrap.ptt import require_bound_wake_deployment

        require_bound_wake_deployment(deployment, invocation)  # type: ignore[arg-type]
    except _CONTROL_FLOW_ERRORS:
        raise
    except BaseException:
        raise WakeRuntimeError from None


async def _qualify_sdk_for_wake_unsupervised_async(sdk: object) -> None:
    qualifier = getattr(sdk, "qualify_for_wake_unsupervised", None)
    if not callable(qualifier):
        raise WakeRuntimeError
    try:
        await cast(Callable[[], Coroutine[Any, Any, None]], qualifier)()
    except WakeRuntimeError:
        raise
    except _CONTROL_FLOW_ERRORS:
        raise
    except BaseException:
        raise WakeRuntimeError from None


def _qualify_sdk_for_wake_unsupervised(sdk: object) -> None:
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop is not None and loop.is_running():
        raise WakeRuntimeError
    try:
        asyncio.run(_qualify_sdk_for_wake_unsupervised_async(sdk))
    except WakeRuntimeError:
        raise
    except _CONTROL_FLOW_ERRORS:
        raise
    except BaseException:
        raise WakeRuntimeError from None


def _fixed_ack_tone_pcm() -> bytes:
    sample_rate = TRANSPORT_AUDIO_FORMAT.sample_rate_hz
    samples = sample_rate // 10
    amplitude = 5_000
    frequency = 660.0
    frame = bytearray()
    for index in range(samples):
        value = int(amplitude * math.sin(2.0 * math.pi * frequency * index / sample_rate))
        frame.extend(value.to_bytes(2, "little", signed=True))
    return bytes(frame)


def _encode_wake_handoff_payload(turn: PostWakeTurn) -> bytes:
    body = {
        "handoff_generation": turn.handoff_generation,
        "turn_id": str(turn.turn_id),
        "wav_b64": base64.b64encode(turn.wav_bytes).decode("ascii"),
    }
    try:
        payload = json.dumps(body, separators=(",", ":"), sort_keys=True).encode("utf-8")
    except (TypeError, ValueError):
        raise WakeRuntimeError from None
    if not 1 <= len(payload) <= _MAX_WAKE_HANDOFF_ENVELOPE_BYTES:
        raise WakeRuntimeError
    return len(payload).to_bytes(4, "big") + payload


def _make_nonblocking(fd: int) -> None:
    try:
        os.set_blocking(fd, False)
    except (OSError, ValueError):
        raise WakeRuntimeError from None


def _wake_waiter(waiter: asyncio.Future[None] | None) -> None:
    if waiter is not None and not waiter.done():
        waiter.set_result(None)


def _require_exact_wake_frame(frame: object) -> bytes:
    if type(frame) is not bytes or len(frame) != WAKE_FRAME_BYTES:
        raise WakeRuntimeError
    return frame


def _wipe(buffer: bytearray) -> None:
    buffer[:] = b"\x00" * len(buffer)
    buffer.clear()


def _deadline_after(seconds: float) -> float:
    return asyncio.get_running_loop().time() + seconds


def _remaining_seconds(deadline: float) -> float:
    return max(0.0, deadline - asyncio.get_running_loop().time())


def _initial_wait_seconds(
    deadline: float,
    *,
    cancellation_observe_seconds: float,
) -> float:
    remaining = _remaining_seconds(deadline)
    reserved = min(cancellation_observe_seconds, remaining / 2)
    return max(0.0, remaining - reserved)


def _record_cleanup_failures(
    errors: tuple[BaseException, ...],
    control_flow_errors: list[BaseException],
) -> bool:
    failures = False
    for error in errors:
        control_flow, has_failure = partition_control_flow(error)
        control_flow_errors.extend(control_flow)
        failures = failures or has_failure
    return failures


def _local_audio_clear_error(errors: tuple[BaseException, ...]) -> BaseException | None:
    if not errors:
        return None
    control_flow_errors: list[BaseException] = []
    failures = _record_cleanup_failures(errors, control_flow_errors)
    if control_flow_errors:
        primary = control_flow_errors[0]
        for _additional in control_flow_errors[1:]:
            primary.add_note("additional wake runtime local audio cleanup control-flow failure")
        if failures:
            primary.add_note("additional wake runtime local audio cleanup failure")
        return primary
    return WakeRuntimeError()


def _raise_local_audio_clear_failure(errors: tuple[BaseException, ...]) -> None:
    error = _local_audio_clear_error(errors)
    if error is None:
        return
    _raise_preserving_control_flow(error)
    raise WakeRuntimeError from None


def _create_task(  # noqa: UP047 - Edge package keeps its Python 3.11 floor.
    operation: Coroutine[Any, Any, _TaskT],
    *,
    name: str,
) -> asyncio.Task[_TaskT]:
    try:
        return asyncio.create_task(operation, name=name)
    except BaseException:
        operation.close()
        raise


async def _observe_task_bounded(task: asyncio.Task[Any], *, timeout: float) -> bool:
    done, _pending = await asyncio.wait({task}, timeout=timeout)
    if not done:
        return False
    try:
        task.result()
    except asyncio.CancelledError:
        return True
    except BaseException as error:
        _raise_preserving_control_flow(error)
        raise WakeRuntimeError from None
    return True


async def _await_shielded_task(task: asyncio.Task[Any]) -> None:
    cancelled = False
    while not task.done():
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError:
            cancelled = True
        except BaseException:
            # Read the owned task's terminal error below so a concurrent caller
            # cancellation can remain the primary control-flow outcome.
            pass
    current_task = asyncio.current_task()
    cancelled = cancelled or (current_task is not None and current_task.cancelling() > 0)
    try:
        task.result()
    except asyncio.CancelledError:
        raise
    except BaseException as error:
        if cancelled:
            control_flow, has_failure = partition_control_flow(error)
            if control_flow:
                primary = control_flow[0]
                for _additional in control_flow[1:]:
                    primary.add_note("additional wake runtime shielded control-flow failure")
                if has_failure:
                    primary.add_note("additional wake runtime shielded failure")
                raise primary from None
            cancelled_error = asyncio.CancelledError()
            cancelled_error.add_note("additional wake runtime shielded failure")
            raise cancelled_error from None
        raise
    if cancelled:
        raise asyncio.CancelledError


def _complete_safety_receipt(receipt: object, *, turn_id: UUID | None) -> bool:
    return (
        type(receipt) is SafetyReceipt
        and receipt.turn_id == turn_id
        and receipt.playback_stopped is True
        and receipt.motion_stopped is True
        and receipt.buffers_cleared is True
    )


def _raise_preserving_control_flow(
    error: BaseException,
    *,
    cleanup_error: BaseException | None = None,
) -> None:
    _raise_control_flow_from_errors(
        (error, cleanup_error),
        control_flow_note="additional wake runtime control-flow failure",
        failure_note="additional wake runtime failure",
    )


def _raise_control_flow_from_errors(
    errors: tuple[BaseException | None, ...],
    *,
    control_flow_note: str,
    failure_note: str,
) -> None:
    control_flow: tuple[BaseException, ...] = ()
    has_failure = False
    for error in errors:
        if error is None:
            continue
        next_control_flow, next_has_failure = partition_control_flow(error)
        control_flow = (*control_flow, *next_control_flow)
        has_failure = has_failure or next_has_failure
    if not control_flow:
        return
    primary = control_flow[0]
    for _additional in control_flow[1:]:
        primary.add_note(control_flow_note)
    if has_failure:
        primary.add_note(failure_note)
    raise primary from None


__all__ = [
    "PostWakeTurn",
    "WakeHandoffAdmission",
    "WakeRuntime",
    "WakeRuntimeError",
    "WakeAckPort",
    "WakeSafetyPort",
    "WakeTurnHandoffPort",
    "build_production_wake_runtime",
]
