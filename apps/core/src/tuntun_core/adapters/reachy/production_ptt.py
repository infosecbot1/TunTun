"""Production Reachy SSH composition for the supervised fake-provider PTT diagnostic."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from uuid import UUID, uuid4, uuid5

from tuntun_contracts.poc.framing import PttInputMode, PttSessionOutcome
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
        bridge: SshPttBridge | None = None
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
            pipeline, provider_cancellation = fake_voice_pipeline(
                FakeVoiceScript(),
                clock=clock,
            )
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
            if bridge is not None:
                try:
                    await bridge.close()
                except asyncio.CancelledError as error:
                    if failure is None:
                        failure = error
                    else:
                        failure.add_note("additional Reachy SSH cleanup cancellation")
                except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
                    if failure is None:
                        failure = ReachyTalkError()
                    else:
                        failure.add_note("additional Reachy SSH cleanup failure")
                except BaseException as error:
                    if failure is None:
                        failure = error
                    else:
                        failure.add_note("additional Reachy SSH cleanup failure")
        if failure is not None:
            raise failure from None
        if type(outcome) is not PttSessionOutcome:
            raise ReachyTalkError
        return outcome


def _run_operation_id(
    commissioning_id: UUID,
    state_generation: int,
    turn_id: UUID,
) -> UUID:
    return uuid5(
        _RUN_OPERATION_NAMESPACE,
        (f"tuntun.reachy-a05.run-ptt.v1:{commissioning_id}:{state_generation}:{turn_id}"),
    )


__all__ = ["ReachyA05TalkRuntime", "ReachyTalkError", "ReachyTalkReadiness"]
