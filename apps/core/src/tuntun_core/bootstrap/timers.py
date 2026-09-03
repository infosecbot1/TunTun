from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from tuntun_contracts.ports import ClockPort
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.timer_repository import SqlTimerRepository
from tuntun_core.services.actions.parameter_binding import ActionParameterBindingVerifier
from tuntun_core.services.actions.providers.timer import (
    ActionReceiptFactoryPort,
    TimerActionCommandMapper,
    TimerLocalActionProvider,
)
from tuntun_core.services.audit.ledger import AsyncAuditLedger, AuditLedger
from tuntun_core.services.identity.runtime import (
    PrivateCommitmentService,
    Task1IdentityKeyBundle,
)
from tuntun_core.services.timers.service import (
    FixedPromptPlayerPort,
    TimerAnnouncementCoordinator,
    TimerService,
)

_DEFAULT_TIMER_PROMPT_ID = "timer_due"


class TimerActionProviderRegistrationUnavailable(RuntimeError):
    """Raised when Task 8's central ActionProviderRegistry is not available."""


@runtime_checkable
class TimerActionProviderRegistryPort(Protocol):
    def register_local(self, provider: TimerLocalActionProvider) -> None: ...


@dataclass(frozen=True, slots=True)
class TimerRuntime:
    service: TimerService
    repository: SqlTimerRepository
    prompt_id: str = _DEFAULT_TIMER_PROMPT_ID

    def announcement_coordinator(
        self,
        player: FixedPromptPlayerPort,
    ) -> TimerAnnouncementCoordinator:
        return TimerAnnouncementCoordinator(self.service, player, prompt_id=self.prompt_id)


class TimerRuntimeSupervisor:
    """Startup recovery/readiness boundary for durable timer announcements."""

    __slots__ = ("runtime", "_clock", "_ready", "_failure_code", "_started", "_recovered_count")

    def __init__(self, runtime: TimerRuntime, clock: ClockPort) -> None:
        if type(runtime) is not TimerRuntime:
            raise TypeError("timer runtime must be exact")
        self.runtime = runtime
        self._clock = clock
        self._ready = False
        self._failure_code: str | None = "not_started"
        self._started = False
        self._recovered_count = 0

    @property
    def recovered_count(self) -> int:
        return self._recovered_count

    async def start(self) -> None:
        if self._started:
            raise RuntimeError("timer_runtime_already_started")
        self._ready = False
        self._failure_code = "starting"
        try:
            recovered = await self.runtime.service.recover_interrupted(self._clock.now())
        except asyncio.CancelledError:
            self._failure_code = "startup:CancelledError"
            raise
        except BaseException as error:
            self._failure_code = f"startup:{type(error).__name__}"
            raise RuntimeError("timer_runtime_unhealthy") from error
        self._recovered_count = len(recovered)
        self._started = True
        self._failure_code = None
        self._ready = True

    def require_ready(self) -> None:
        if not self._started or not self._ready or self._failure_code is not None:
            raise RuntimeError("timer_runtime_unhealthy")

    async def stop(self) -> None:
        self._ready = False
        self._started = False
        self._failure_code = "not_started"


def build_sqlcipher_timer_runtime(
    async_uow_factory: AsyncUnitOfWorkFactory,
    clock: ClockPort,
    keys: Task1IdentityKeyBundle,
    *,
    prompt_id: str = _DEFAULT_TIMER_PROMPT_ID,
) -> TimerRuntime:
    repository = SqlTimerRepository()
    private_commitments = PrivateCommitmentService(keys.audit_payload)
    service = TimerService(
        async_uow_factory,
        clock,
        ActionParameterBindingVerifier(
            keys.action_parameters.root_key,
            key_id=keys.action_parameters.key_id,
        ),
        private_commitments,
        private_commitments,
        AsyncAuditLedger(AuditLedger(keys.audit_chain.key_id, keys.audit_chain.root_key, clock)),
        repository,
    )
    return TimerRuntime(service=service, repository=repository, prompt_id=prompt_id)


def install_timer_action_provider(
    registry: object,
    runtime: TimerRuntime,
    receipts: ActionReceiptFactoryPort,
) -> TimerLocalActionProvider:
    if type(runtime) is not TimerRuntime:
        raise TypeError("timer runtime must be exact")
    if not isinstance(registry, TimerActionProviderRegistryPort):
        raise TimerActionProviderRegistrationUnavailable(
            "timer_action_provider_registry_unavailable"
        )
    provider = TimerLocalActionProvider(
        runtime.service,
        TimerActionCommandMapper(),
        receipts,
    )
    registry.register_local(provider)
    return provider


__all__ = [
    "TimerActionProviderRegistrationUnavailable",
    "TimerActionProviderRegistryPort",
    "TimerRuntime",
    "TimerRuntimeSupervisor",
    "build_sqlcipher_timer_runtime",
    "install_timer_action_provider",
]
