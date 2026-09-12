"""Production Reachy composition for one captured local-wake voice turn."""

from __future__ import annotations

import asyncio
from contextlib import AbstractAsyncContextManager
from typing import cast
from uuid import UUID, uuid4, uuid5

from tuntun_contracts.poc.framing import PttInputMode, PttSessionOutcome
from tuntun_core.adapters.poc.fake_voice import FakeVoiceScript, fake_voice_pipeline
from tuntun_core.services.poc.ports import (
    CapturedTurn,
    ProviderCancellationPort,
    VoiceTurnPort,
)
from tuntun_core.services.poc.wake_playback_supervisor import CoreWakePlaybackSupervisor

from .commissioning import (
    ReachyA05CommissioningRepository,
    ReachyA05RepositoryError,
    ReachyA05StateStatus,
    state_expectation,
)
from .production_ptt import (
    ReachyLivePttSafetyBindingFactory,
    ReachyLivePttSafetyBridge,
    ReachyLiveVoiceTurn,
    ReachyLiveVoiceTurnFactory,
    ReachyTalkReadiness,
)
from .ssh_forced import ProcessFactory, SshBridgeError
from .ssh_wake import SshWakeBridge, SshWakeBridgeError
from .ssh_wake_playback import SshWakePlaybackBridge, SshWakePlaybackBridgeError

_WAKE_CAPTURE_OPERATION_NAMESPACE = UUID("cb43e54e-4e5c-5cf3-8227-a342582f3af2")
_WAKE_PLAYBACK_OPERATION_NAMESPACE = UUID("62e68b81-0a95-5fb7-b663-a181a84b8c4a")


class ReachyWakeError(PermissionError):
    """Content-free production wake-turn rejection."""

    def __init__(self) -> None:
        super().__init__("reachy-wake-rejected")

    def __repr__(self) -> str:
        return "ReachyWakeError()"


class _SystemMonotonicClock:
    def __init__(self) -> None:
        self._loop = asyncio.get_running_loop()

    def now(self) -> float:
        return self._loop.time()

    async def sleep_until(self, deadline: float) -> None:
        await asyncio.sleep(max(0.0, deadline - self.now()))


class ReachyA05WakeRuntime:
    """Capture once on Reachy, then run provider output through playback-only SSH."""

    def __init__(
        self,
        repository: ReachyA05CommissioningRepository,
        *,
        process_factory: ProcessFactory | None = None,
    ) -> None:
        if type(repository) is not ReachyA05CommissioningRepository or (
            process_factory is not None and not callable(process_factory)
        ):
            raise TypeError("invalid Reachy A0.5 wake runtime")
        self._repository = repository
        self._process_factory = process_factory
        self._turn_active = False

    @classmethod
    def from_login_home(cls) -> ReachyA05WakeRuntime:
        return cls(ReachyA05CommissioningRepository.from_login_home())

    def readiness(self) -> ReachyTalkReadiness:
        try:
            state = self._repository.observe_current_bound_state()
        except ReachyA05RepositoryError:
            raise ReachyWakeError from None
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
            raise ReachyWakeError
        return await self._run_turn(live_factory=factory)

    async def _run_turn(
        self,
        *,
        live_factory: ReachyLiveVoiceTurnFactory | None,
    ) -> PttSessionOutcome:
        if self._turn_active:
            raise ReachyWakeError
        self._turn_active = True
        try:
            return await self._run_exclusive_turn(live_factory=live_factory)
        finally:
            self._turn_active = False

    async def _run_exclusive_turn(
        self,
        *,
        live_factory: ReachyLiveVoiceTurnFactory | None,
    ) -> PttSessionOutcome:
        captured: CapturedTurn | None = None
        playback_bridge: SshWakePlaybackBridge | None = None
        live_voice: ReachyLiveVoiceTurn | None = None
        safety_binding: AbstractAsyncContextManager[None] | None = None
        safety_binding_entered = False
        outcome: PttSessionOutcome | None = None
        failure: BaseException | None = None
        try:
            initial_state = self._repository.observe_current_bound_state()
            initial_deployment = initial_state.deployment
            if (
                initial_deployment.status is not ReachyA05StateStatus.ACTIVE
                or initial_deployment.active_bundle_sha256 is None
                or initial_deployment.ptt_input_mode is not PttInputMode.REACHY_LOCAL
            ):
                raise ReachyWakeError
            initial_expectation = state_expectation(initial_state)
            capture_attempt_id = uuid4()
            candidate = await SshWakeBridge.capture(
                self._repository,
                operation_id=_wake_capture_operation_id(
                    initial_deployment.commissioning_id,
                    initial_deployment.state_generation,
                    capture_attempt_id,
                ),
                expectation=initial_expectation,
                process_factory=self._process_factory,
            )
            if type(candidate) is not CapturedTurn:
                raise ReachyWakeError
            captured = candidate
            current_state = self._repository.observe_current_bound_state()
            current_deployment = current_state.deployment
            if (
                current_deployment.status is not ReachyA05StateStatus.ACTIVE
                or current_deployment.active_bundle_sha256 is None
                or current_deployment.ptt_input_mode is not PttInputMode.REACHY_LOCAL
                or state_expectation(current_state) != initial_expectation
                or type(captured.handoff_generation) is not int
                or captured.handoff_generation != current_deployment.state_generation
                or type(captured.turn_id) is not UUID
                or captured.turn_id.int == 0
            ):
                raise ReachyWakeError
            playback_bridge = await SshWakePlaybackBridge.connect(
                self._repository,
                turn_id=captured.turn_id,
                operation_id=_wake_playback_operation_id(
                    current_deployment.commissioning_id,
                    current_deployment.state_generation,
                    captured.turn_id,
                ),
                expected_state_generation=current_deployment.state_generation,
                expectation=initial_expectation,
                process_factory=self._process_factory,
            )
            ready_state = self._repository.observe_current_bound_state()
            ready_deployment = ready_state.deployment
            if (
                ready_deployment.status is not ReachyA05StateStatus.ACTIVE
                or ready_deployment.active_bundle_sha256 is None
                or ready_deployment.ptt_input_mode is not PttInputMode.REACHY_LOCAL
                or state_expectation(ready_state) != initial_expectation
                or ready_deployment.state_generation != captured.handoff_generation
            ):
                raise ReachyWakeError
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
                    raise ReachyWakeError
                safety_binding = live_factory.bind_live_ptt_bridge(
                    turn_id=captured.turn_id,
                    bridge=cast(ReachyLivePttSafetyBridge, playback_bridge),
                )
                await safety_binding.__aenter__()
                safety_binding_entered = True
                candidate_voice = await live_factory.open(
                    turn_id=captured.turn_id,
                    clock=clock,
                )
                if type(candidate_voice) is not ReachyLiveVoiceTurn:
                    raise ReachyWakeError
                live_voice = candidate_voice
                if live_voice.pipeline.clock is not clock:
                    raise ReachyWakeError
                pipeline = live_voice.pipeline
                provider_cancellation = live_voice.provider_cancellation
            supervisor = CoreWakePlaybackSupervisor(
                bridge=playback_bridge,
                pipeline=pipeline,
                provider_cancellation=provider_cancellation,
                clock=clock,
            )
            outcome = await supervisor.run(captured)
        except asyncio.CancelledError as error:
            failure = error
        except ReachyWakeError as error:
            failure = error
        except (
            OSError,
            PermissionError,
            ReachyA05RepositoryError,
            RuntimeError,
            SshBridgeError,
            SshWakeBridgeError,
            SshWakePlaybackBridgeError,
            TypeError,
            ValueError,
        ):
            failure = ReachyWakeError()
        except BaseException as error:
            failure = error
        finally:
            if captured is not None:
                captured.clear()
            if live_voice is not None:
                try:
                    await live_voice.finalize(outcome if failure is None else None)
                except asyncio.CancelledError as error:
                    failure = _merge_cleanup_failure(
                        failure,
                        error,
                        "additional live provider cleanup cancellation",
                    )
                except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
                    failure = _merge_cleanup_failure(
                        failure,
                        ReachyWakeError(),
                        "additional live provider cleanup failure",
                    )
                except BaseException as error:
                    failure = _merge_cleanup_failure(
                        failure,
                        error,
                        "additional live provider cleanup failure",
                    )
            if playback_bridge is not None:
                try:
                    await playback_bridge.close()
                except asyncio.CancelledError as error:
                    failure = _merge_cleanup_failure(
                        failure,
                        error,
                        "additional Reachy wake SSH cleanup cancellation",
                    )
                except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
                    failure = _merge_cleanup_failure(
                        failure,
                        ReachyWakeError(),
                        "additional Reachy wake SSH cleanup failure",
                    )
                except BaseException as error:
                    failure = _merge_cleanup_failure(
                        failure,
                        error,
                        "additional Reachy wake SSH cleanup failure",
                    )
            if safety_binding_entered and safety_binding is not None:
                try:
                    await safety_binding.__aexit__(None, None, None)
                except asyncio.CancelledError as error:
                    failure = _merge_cleanup_failure(
                        failure,
                        error,
                        "additional live wake safety release cancellation",
                    )
                except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
                    failure = _merge_cleanup_failure(
                        failure,
                        ReachyWakeError(),
                        "additional live wake safety release failure",
                    )
                except BaseException as error:
                    failure = _merge_cleanup_failure(
                        failure,
                        error,
                        "additional live wake safety release failure",
                    )
        if failure is not None:
            raise failure from None
        if type(outcome) is not PttSessionOutcome:
            raise ReachyWakeError
        return outcome


def _wake_capture_operation_id(
    commissioning_id: UUID,
    state_generation: int,
    capture_attempt_id: UUID,
) -> UUID:
    return uuid5(
        _WAKE_CAPTURE_OPERATION_NAMESPACE,
        (
            "tuntun.reachy-a05.run-wake-capture.v1:"
            f"{commissioning_id}:{state_generation}:{capture_attempt_id}"
        ),
    )


def _merge_cleanup_failure(
    primary: BaseException | None,
    cleanup: BaseException,
    note: str,
) -> BaseException:
    if primary is None:
        return cleanup
    if (
        _is_scalar_fatal(cleanup)
        and not isinstance(primary, asyncio.CancelledError)
        and not _is_scalar_fatal(primary)
    ):
        return cleanup
    primary.add_note(note)
    return primary


def _is_scalar_fatal(error: BaseException) -> bool:
    return not isinstance(error, (Exception, asyncio.CancelledError, BaseExceptionGroup))


def _wake_playback_operation_id(
    commissioning_id: UUID,
    state_generation: int,
    turn_id: UUID,
) -> UUID:
    return uuid5(
        _WAKE_PLAYBACK_OPERATION_NAMESPACE,
        f"tuntun.reachy-a05.run-wake-playback.v1:{commissioning_id}:{state_generation}:{turn_id}",
    )


__all__ = ["ReachyA05WakeRuntime", "ReachyWakeError"]
