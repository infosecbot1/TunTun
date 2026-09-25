"""Production Reachy SSH composition for the supervised fake-provider PTT diagnostic."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine
from contextlib import AbstractAsyncContextManager, asynccontextmanager, suppress
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable
from uuid import UUID, uuid4, uuid5
from weakref import WeakSet, ref

from tuntun_contracts.poc.framing import (
    PttErrorReason,
    PttInputMode,
    PttSafetyReceipt,
    PttSessionOutcome,
)
from tuntun_contracts.reachy import ReachyCommand, ReachyHealth, ReachyReceipt, SafetyReceipt
from tuntun_core.adapters.poc.fake_voice import FakeVoiceScript, fake_voice_pipeline
from tuntun_core.adapters.poc.terminal_ptt import TerminalPttInput
from tuntun_core.adapters.reachy.commissioning import (
    ReachyA05CommissioningRepository,
    ReachyA05RepositoryError,
    ReachyA05StateStatus,
    state_expectation,
)
from tuntun_core.adapters.reachy.ssh_forced import ProcessFactory, SshBridgeError
from tuntun_core.adapters.reachy.ssh_ptt import SshPttBridge, SshPttBridgeError
from tuntun_core.services.poc.ports import (
    MonotonicClock,
    ProviderCancellationPort,
    VoiceTurnPort,
)
from tuntun_core.services.poc.ptt_execution import PttExecutionPhase
from tuntun_core.services.poc.session_supervisor import CorePttSessionSupervisor

_RUN_OPERATION_NAMESPACE = UUID("b949d21b-e00e-5197-bb3f-2d0ca30a5b7c")


class ReachyTalkError(PermissionError):
    def __init__(self) -> None:
        super().__init__("reachy-talk-rejected")

    def __repr__(self) -> str:
        return "ReachyTalkError()"


@dataclass(frozen=True, slots=True)
class ReachyTalkReadiness:
    deployment_active: bool
    input_mode: PttInputMode | None

    def __post_init__(self) -> None:
        if type(self.deployment_active) is not bool or self.deployment_active is not (
            type(self.input_mode) is PttInputMode
        ):
            raise ValueError("invalid Reachy talk readiness")


@dataclass(frozen=True, repr=False, slots=True)
class ReachyLiveVoiceTurn:
    """One turn-scoped live pipeline and the transport cleanup that owns it."""

    pipeline: VoiceTurnPort
    provider_cancellation: ProviderCancellationPort
    finalizer: Callable[[PttSessionOutcome | None], Awaitable[None]]
    execution: PttExecutionPhase | None = None

    def __post_init__(self) -> None:
        if (
            not isinstance(self.pipeline, VoiceTurnPort)
            or not isinstance(self.provider_cancellation, ProviderCancellationPort)
            or not callable(self.finalizer)
            or (self.execution is not None and type(self.execution) is not PttExecutionPhase)
        ):
            raise ValueError("invalid Reachy live voice turn")

    async def finalize(self, outcome: PttSessionOutcome | None) -> None:
        if outcome is not None and type(outcome) is not PttSessionOutcome:
            raise ValueError("invalid Reachy live voice outcome")
        await self.finalizer(outcome)


class ReachyLivePttSafetyError(PermissionError):
    def __init__(self) -> None:
        super().__init__("reachy-live-ptt-safety-rejected")

    def __repr__(self) -> str:
        return "ReachyLivePttSafetyError()"


@runtime_checkable
class ReachyLivePttSafetyBridge(Protocol):
    @property
    def final_outcome(self) -> PttSessionOutcome | None: ...

    @property
    def final_safety_receipt(self) -> PttSafetyReceipt | None: ...

    async def close(
        self,
        *,
        reason: PttErrorReason = PttErrorReason.TURN_CANCELLED,
    ) -> None: ...


class ReachyLivePttSafetyAuthority:
    """Single-turn ReachyPort that delegates safety to the authenticated PTT bridge."""

    __slots__ = (
        "_active_bridge",
        "_active_turn_id",
        "_close_task",
        "_close_task_failed",
        "_lock",
        "_retired_bridges",
    )

    def __init__(self) -> None:
        self._active_bridge: ReachyLivePttSafetyBridge | None = None
        self._active_turn_id: UUID | None = None
        self._close_task: asyncio.Task[None] | None = None
        self._close_task_failed = False
        self._retired_bridges: WeakSet[object] = WeakSet()
        self._lock = asyncio.Lock()

    async def send(self, command: ReachyCommand) -> ReachyReceipt:
        del command
        raise ReachyLivePttSafetyError

    async def health(self) -> ReachyHealth:
        raise ReachyLivePttSafetyError

    @asynccontextmanager
    async def bind(
        self,
        *,
        turn_id: UUID,
        bridge: ReachyLivePttSafetyBridge,
    ) -> AsyncIterator[None]:
        await self._bind(turn_id=turn_id, bridge=bridge)
        try:
            yield
        finally:
            await self._release(turn_id=turn_id, bridge=bridge)

    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
        if turn_id is None:
            return await self._stop_all_when_globally_idle()
        if type(turn_id) is not UUID or turn_id.int == 0:
            raise ReachyLivePttSafetyError
        async with self._lock:
            if self._active_turn_id != turn_id or self._active_bridge is None:
                raise ReachyLivePttSafetyError
            bridge = self._active_bridge
            close_task = self._close_task
            if close_task is None:
                if self._close_task_failed:
                    raise ReachyLivePttSafetyError
                try:
                    close_task = self._create_close_task(turn_id=turn_id, bridge=bridge)
                except ReachyLivePttSafetyError:
                    self._close_task_failed = True
                    raise
                self._close_task = close_task
        try:
            await asyncio.shield(close_task)
        except asyncio.CancelledError:
            raise
        except BaseException:
            raise ReachyLivePttSafetyError from None
        return _safety_receipt_from_ptt(turn_id=turn_id, bridge=bridge)

    async def _stop_all_when_globally_idle(self) -> SafetyReceipt:
        async with self._lock:
            if (
                self._active_turn_id is not None
                or self._active_bridge is not None
                or self._close_task is not None
                or self._close_task_failed is not False
            ):
                raise ReachyLivePttSafetyError
            return SafetyReceipt(
                turn_id=None,
                playback_stopped=True,
                motion_stopped=True,
                buffers_cleared=True,
            )

    def _create_close_task(
        self,
        *,
        turn_id: UUID,
        bridge: ReachyLivePttSafetyBridge,
    ) -> asyncio.Task[None]:
        try:
            coroutine: Coroutine[Any, Any, None] = bridge.close(
                reason=PttErrorReason.TURN_CANCELLED,
            )
        except BaseException:
            raise ReachyLivePttSafetyError from None
        try:
            task = asyncio.create_task(coroutine, name=f"reachy_live_ptt_close:{turn_id}")
        except BaseException:
            coroutine.close()
            raise ReachyLivePttSafetyError from None
        task.add_done_callback(_observe_live_ptt_close_task)
        return task

    async def _bind(
        self,
        *,
        turn_id: UUID,
        bridge: ReachyLivePttSafetyBridge,
    ) -> None:
        if (
            type(turn_id) is not UUID
            or turn_id.int == 0
            or not isinstance(bridge, ReachyLivePttSafetyBridge)
        ):
            raise ReachyLivePttSafetyError
        try:
            ref(bridge)
            hash(bridge)
        except TypeError:
            raise ReachyLivePttSafetyError from None
        async with self._lock:
            try:
                if self._active_turn_id is not None or bridge in self._retired_bridges:
                    raise ReachyLivePttSafetyError
            except TypeError:
                raise ReachyLivePttSafetyError from None
            self._active_turn_id = turn_id
            self._active_bridge = bridge
            self._close_task = None
            self._close_task_failed = False

    async def _release(
        self,
        *,
        turn_id: UUID,
        bridge: ReachyLivePttSafetyBridge,
    ) -> None:
        close_task: asyncio.Task[None] | None = None
        close_task_failed = False
        async with self._lock:
            if self._active_turn_id == turn_id and self._active_bridge is bridge:
                close_task = self._close_task
                close_task_failed = self._close_task_failed

        release_error: BaseException | None = (
            ReachyLivePttSafetyError() if close_task_failed else None
        )
        if close_task is not None:
            try:
                await asyncio.shield(close_task)
            except asyncio.CancelledError:
                if close_task.cancelled():
                    release_error = ReachyLivePttSafetyError()
                else:
                    raise
            except BaseException:
                release_error = ReachyLivePttSafetyError()
            if release_error is None:
                try:
                    _safety_receipt_from_ptt(turn_id=turn_id, bridge=bridge)
                except ReachyLivePttSafetyError as error:
                    release_error = error

        async with self._lock:
            if self._active_turn_id == turn_id and self._active_bridge is bridge:
                try:
                    self._retired_bridges.add(bridge)
                except TypeError:
                    if release_error is None:
                        release_error = ReachyLivePttSafetyError()
                self._active_turn_id = None
                self._active_bridge = None
                self._close_task = None
                self._close_task_failed = False
        if release_error is not None:
            raise release_error

    def __repr__(self) -> str:
        return "ReachyLivePttSafetyAuthority()"


@runtime_checkable
class ReachyLiveVoiceTurnFactory(Protocol):
    async def open(
        self,
        *,
        turn_id: UUID,
        clock: MonotonicClock,
    ) -> ReachyLiveVoiceTurn: ...


@runtime_checkable
class ReachyLivePttSafetyBindingFactory(ReachyLiveVoiceTurnFactory, Protocol):
    def bind_live_ptt_bridge(
        self,
        *,
        turn_id: UUID,
        bridge: ReachyLivePttSafetyBridge,
    ) -> AbstractAsyncContextManager[None]: ...


class _SystemMonotonicClock:
    def __init__(self) -> None:
        self._loop = asyncio.get_running_loop()

    def now(self) -> float:
        return self._loop.time()

    async def sleep_until(self, deadline: float) -> None:
        await asyncio.sleep(max(0.0, deadline - self.now()))


class ReachyA05TalkRuntime:
    def __init__(
        self,
        repository: ReachyA05CommissioningRepository,
        *,
        process_factory: ProcessFactory | None = None,
    ) -> None:
        if type(repository) is not ReachyA05CommissioningRepository:
            raise TypeError("invalid Reachy A0.5 repository")
        self._repository = repository
        self._process_factory = process_factory

    @classmethod
    def from_login_home(cls) -> ReachyA05TalkRuntime:
        return cls(ReachyA05CommissioningRepository.from_login_home())

    def readiness(self) -> ReachyTalkReadiness:
        try:
            state = self._repository.observe_current_bound_state()
        except ReachyA05RepositoryError:
            raise ReachyTalkError from None
        if state.deployment.status is not ReachyA05StateStatus.ACTIVE:
            return ReachyTalkReadiness(deployment_active=False, input_mode=None)
        return ReachyTalkReadiness(
            deployment_active=True,
            input_mode=state.deployment.ptt_input_mode,
        )

    async def run_fake_turn(self) -> PttSessionOutcome:
        return await self._run_turn(live_factory=None)

    async def run_live_cloud_turn(
        self,
        factory: ReachyLiveVoiceTurnFactory,
    ) -> PttSessionOutcome:
        if not isinstance(factory, ReachyLiveVoiceTurnFactory):
            raise ReachyTalkError
        return await self._run_turn(live_factory=factory)

    async def _run_turn(
        self,
        *,
        live_factory: ReachyLiveVoiceTurnFactory | None,
    ) -> PttSessionOutcome:
        bridge: SshPttBridge | None = None
        live_voice: ReachyLiveVoiceTurn | None = None
        safety_binding: AbstractAsyncContextManager[None] | None = None
        safety_binding_entered = False
        outcome: PttSessionOutcome | None = None
        failure: BaseException | None = None
        try:
            state = self._repository.observe_current_bound_state()
            deployment = state.deployment
            if (
                deployment.status is not ReachyA05StateStatus.ACTIVE
                or deployment.active_bundle_sha256 is None
            ):
                raise ReachyTalkError
            turn_id = uuid4()
            bridge = await SshPttBridge.connect(
                self._repository,
                turn_id=turn_id,
                input_mode=deployment.ptt_input_mode,
                operation_id=_run_operation_id(
                    deployment.commissioning_id,
                    deployment.state_generation,
                    turn_id,
                ),
                expectation=state_expectation(state),
                process_factory=self._process_factory,
            )
            clock = _SystemMonotonicClock()
            pipeline: VoiceTurnPort
            provider_cancellation: ProviderCancellationPort
            if live_factory is None:
                fake_pipeline, fake_cancellation = fake_voice_pipeline(
                    FakeVoiceScript(),
                    clock=clock,
                )
                pipeline = fake_pipeline
                provider_cancellation = fake_cancellation
            else:
                if not isinstance(live_factory, ReachyLivePttSafetyBindingFactory):
                    raise ReachyTalkError
                safety_binding = live_factory.bind_live_ptt_bridge(
                    turn_id=turn_id,
                    bridge=bridge,
                )
                await safety_binding.__aenter__()
                safety_binding_entered = True
                candidate = await live_factory.open(turn_id=turn_id, clock=clock)
                if type(candidate) is not ReachyLiveVoiceTurn:
                    raise ReachyTalkError
                live_voice = candidate
                if live_voice.execution is not None:
                    live_voice.execution.begin_execution()
                if live_voice.pipeline.clock is not clock:
                    raise ReachyTalkError
                pipeline = live_voice.pipeline
                provider_cancellation = live_voice.provider_cancellation
            input_port = (
                TerminalPttInput()
                if deployment.ptt_input_mode is PttInputMode.CORE_TERMINAL_TOGGLE
                else None
            )
            supervisor = CorePttSessionSupervisor(
                input_mode=deployment.ptt_input_mode,
                input_port=input_port,
                bridge=bridge,
                pipeline=pipeline,
                provider_cancellation=provider_cancellation,
                clock=clock,
                execution=live_voice.execution if live_voice is not None else None,
            )
            outcome = await supervisor.run(turn_id)
        except asyncio.CancelledError as error:
            failure = error
        except ReachyTalkError as error:
            failure = error
        except (
            OSError,
            PermissionError,
            ReachyA05RepositoryError,
            RuntimeError,
            SshBridgeError,
            SshPttBridgeError,
            TypeError,
            ValueError,
        ):
            failure = ReachyTalkError()
        except BaseException as error:
            failure = error
        finally:
            outcome, failure = await _close_live_voice_execution(live_voice, outcome, failure)
            cleanup_error, cleanup_cancellation = await _run_turn_cleanup_uninterrupted(
                live_voice=live_voice,
                outcome=outcome if failure is None else None,
                bridge=bridge,
                safety_binding=safety_binding,
                safety_binding_entered=safety_binding_entered,
            )
            if failure is not None:
                _attach_turn_cleanup_failure(failure, cleanup_error)
                if cleanup_cancellation is not None:
                    _add_cleanup_note(failure, "additional Reachy turn cleanup cancellation")
            elif cleanup_cancellation is not None:
                _attach_turn_cleanup_failure(cleanup_cancellation, cleanup_error)
                failure = cleanup_cancellation
            elif cleanup_error is not None:
                failure = cleanup_error
        if failure is not None:
            raise failure from None
        if type(outcome) is not PttSessionOutcome:
            raise ReachyTalkError
        return outcome


def _add_cleanup_note(error: BaseException, note: str) -> None:
    """Diagnostics must never replace a failure or interrupt remaining cleanup."""
    with suppress(BaseException):
        BaseException.add_note(error, note)


async def _close_live_voice_execution(
    live_voice: ReachyLiveVoiceTurn | None,
    outcome: PttSessionOutcome | None,
    failure: BaseException | None,
) -> tuple[PttSessionOutcome | None, BaseException | None]:
    if live_voice is None or live_voice.execution is None:
        return outcome, failure
    close_failure: BaseException | None
    try:
        report = await live_voice.execution.close_execution()
    except BaseException as error:
        close_failure = error
    else:
        if report.seal_requested and outcome is PttSessionOutcome.COMPLETED:
            outcome = PttSessionOutcome.CANCELLED
        close_failure = report.cancellation if report.cancellation is not None else report.error
    if close_failure is not None:
        if failure is None:
            failure = close_failure
        else:
            _add_cleanup_note(failure, "additional PTT execution close failure")
    return outcome, failure


async def _run_turn_cleanup_uninterrupted(
    *,
    live_voice: ReachyLiveVoiceTurn | None,
    outcome: PttSessionOutcome | None,
    bridge: SshPttBridge | None,
    safety_binding: AbstractAsyncContextManager[None] | None,
    safety_binding_entered: bool,
) -> tuple[BaseException | None, asyncio.CancelledError | None]:
    coroutine = _cleanup_turn(
        live_voice=live_voice,
        outcome=outcome,
        bridge=bridge,
        safety_binding=safety_binding,
        safety_binding_entered=safety_binding_entered,
    )
    creation_error: BaseException | None = None
    try:
        cleanup = asyncio.create_task(coroutine, name="reachy-ptt-turn-cleanup")
    except BaseException as error:
        coroutine.close()
        if isinstance(error, Exception):
            creation_error = ReachyTalkError()
            _add_cleanup_note(creation_error, "Reachy turn cleanup task creation failure")
        else:
            creation_error = error
        fallback = _cleanup_turn(
            live_voice=live_voice,
            outcome=outcome,
            bridge=bridge,
            safety_binding=safety_binding,
            safety_binding_entered=safety_binding_entered,
        )
        try:
            cleanup = asyncio.Task(
                fallback,
                loop=asyncio.get_running_loop(),
                name="reachy-ptt-turn-cleanup",
            )
        except BaseException as fallback_error:
            fallback.close()
            if isinstance(creation_error, Exception) and not isinstance(
                fallback_error,
                Exception,
            ):
                return fallback_error, None
            if isinstance(creation_error, Exception):
                _add_cleanup_note(creation_error, "additional Reachy cleanup owner failure")
            return creation_error, None

    cancellation: asyncio.CancelledError | None = None
    while not cleanup.done():
        try:
            await asyncio.shield(cleanup)
        except asyncio.CancelledError as error:
            if cancellation is None:
                cancellation = error
        except BaseException:
            pass
    try:
        cleanup_error = cleanup.result()
    except BaseException as error:
        cleanup_error = error
    if creation_error is not None:
        _attach_turn_cleanup_failure(creation_error, cleanup_error)
        cleanup_error = creation_error
    return cleanup_error, cancellation


async def _cleanup_turn(
    *,
    live_voice: ReachyLiveVoiceTurn | None,
    outcome: PttSessionOutcome | None,
    bridge: SshPttBridge | None,
    safety_binding: AbstractAsyncContextManager[None] | None,
    safety_binding_entered: bool,
) -> BaseException | None:
    primary: BaseException | None = None
    if live_voice is not None:
        try:
            await live_voice.finalize(outcome)
        except asyncio.CancelledError as error:
            if primary is None:
                primary = error
            else:
                _add_cleanup_note(primary, "additional live provider cleanup cancellation")
        except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
            if primary is None:
                primary = ReachyTalkError()
            else:
                _add_cleanup_note(primary, "additional live provider cleanup failure")
        except BaseException as error:
            if primary is None:
                primary = error
            else:
                _add_cleanup_note(primary, "additional live provider cleanup failure")
    if bridge is not None:
        try:
            await bridge.close()
        except asyncio.CancelledError as error:
            if primary is None:
                primary = error
            else:
                _add_cleanup_note(primary, "additional Reachy SSH cleanup cancellation")
        except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
            if primary is None:
                primary = ReachyTalkError()
            else:
                _add_cleanup_note(primary, "additional Reachy SSH cleanup failure")
        except BaseException as error:
            if primary is None:
                primary = error
            else:
                _add_cleanup_note(primary, "additional Reachy SSH cleanup failure")
    if safety_binding_entered and safety_binding is not None:
        try:
            await safety_binding.__aexit__(None, None, None)
        except asyncio.CancelledError as error:
            if primary is None:
                primary = error
            else:
                _add_cleanup_note(primary, "additional live PTT safety release cancellation")
        except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
            if primary is None:
                primary = ReachyTalkError()
            else:
                _add_cleanup_note(primary, "additional live PTT safety release failure")
        except BaseException as error:
            if primary is None:
                primary = error
            else:
                _add_cleanup_note(primary, "additional live PTT safety release failure")
    return primary


def _attach_turn_cleanup_failure(
    primary: BaseException,
    cleanup_error: BaseException | None,
) -> None:
    if cleanup_error is None:
        return
    _add_cleanup_note(primary, "additional Reachy turn cleanup failure")


def _run_operation_id(
    commissioning_id: UUID,
    state_generation: int,
    turn_id: UUID,
) -> UUID:
    return uuid5(
        _RUN_OPERATION_NAMESPACE,
        (f"tuntun.reachy-a05.run-ptt.v1:{commissioning_id}:{state_generation}:{turn_id}"),
    )


def _safety_receipt_from_ptt(
    *,
    turn_id: UUID,
    bridge: ReachyLivePttSafetyBridge,
) -> SafetyReceipt:
    outcome = bridge.final_outcome
    receipt = bridge.final_safety_receipt
    if (
        type(outcome) is not PttSessionOutcome
        or outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
        or type(receipt) is not PttSafetyReceipt
        or receipt.turn_id != turn_id
        or not receipt.is_complete()
    ):
        raise ReachyLivePttSafetyError
    return SafetyReceipt(
        turn_id=turn_id,
        playback_stopped=receipt.playback_stopped,
        motion_stopped=receipt.motion_stopped,
        buffers_cleared=receipt.owned_buffers_cleared,
    )


def _observe_live_ptt_close_task(task: asyncio.Task[None]) -> None:
    try:
        task.result()
    except asyncio.CancelledError:
        pass
    except BaseException:
        pass


__all__ = [
    "ReachyA05TalkRuntime",
    "ReachyLivePttSafetyAuthority",
    "ReachyLivePttSafetyBindingFactory",
    "ReachyLivePttSafetyBridge",
    "ReachyLivePttSafetyError",
    "ReachyLiveVoiceTurn",
    "ReachyLiveVoiceTurnFactory",
    "ReachyTalkError",
    "ReachyTalkReadiness",
]
