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

    __slots__ = (
        "runtime",
        "_clock",
        "_player",
        "_coordinator",
        "_tick_seconds",
        "_ready",
        "_failure_code",
        "_started",
        "_recovered_count",
        "_stop",
        "_task",
    )

    def __init__(
        self,
        runtime: TimerRuntime,
        clock: ClockPort,
        player: FixedPromptPlayerPort,
        *,
        tick_seconds: float = 1.0,
    ) -> None:
        if type(runtime) is not TimerRuntime:
            raise TypeError("timer runtime must be exact")
        require_prompt = getattr(player, "require_prompt", None)
        if not callable(require_prompt) or not callable(getattr(player, "play", None)):
            raise TypeError("timer_prompt_player_required")
        if type(tick_seconds) not in {int, float} or not 0 < float(tick_seconds) <= 60:
            raise ValueError("timer tick interval invalid")
        require_prompt(runtime.prompt_id)
        self.runtime = runtime
        self._clock = clock
        self._player = player
        self._coordinator = runtime.announcement_coordinator(player)
        self._tick_seconds = float(tick_seconds)
        self._ready = False
        self._failure_code: str | None = "not_started"
        self._started = False
        self._recovered_count = 0
        self._stop = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    @property
    def recovered_count(self) -> int:
        return self._recovered_count

    async def start(self) -> None:
        if self._started or self._task is not None:
            raise RuntimeError("timer_runtime_already_started")
        self._stop = asyncio.Event()
        self._coordinator = self.runtime.announcement_coordinator(self._player)
        self._ready = False
        self._failure_code = "starting"
        try:
            recovered = await self._coordinator.start(self._clock.now())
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
        self._task = asyncio.create_task(
            self._run_due_announcements(),
            name="timer-announcement-coordinator",
        )
        self._task.add_done_callback(self._observe_task_done)

    async def _run_due_announcements(self) -> None:
        while not self._stop.is_set():
            await self._coordinator.run_once(self._clock.now())
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=self._tick_seconds)
            except TimeoutError:
                continue

    def _observe_task_done(self, task: asyncio.Task[None]) -> None:
        self._ready = False
        try:
            error = task.exception()
        except asyncio.CancelledError:
            if not self._stop.is_set():
                self._failure_code = "background:CancelledError"
            return
        if self._stop.is_set():
            return
        if error is None:
            self._failure_code = "background:unexpected_exit"
            return
        self._failure_code = f"background:{type(error).__name__}"

    def require_ready(self) -> None:
        task = self._task
        if task is not None and task.done() and self._failure_code is None:
            self._observe_task_done(task)
        if not self._started or not self._ready or self._failure_code is not None:
            raise RuntimeError("timer_runtime_unhealthy")

    async def stop(self) -> None:
        self._ready = False
        self._stop.set()
        task = self._task
        self._task = None
        if task is not None and not task.done():
            task.cancel()
        if task is not None:
            await asyncio.gather(task, return_exceptions=True)
        self._coordinator = self.runtime.announcement_coordinator(self._player)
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
    "FixedPromptPlayerPort",
    "TimerRuntime",
    "TimerRuntimeSupervisor",
    "build_sqlcipher_timer_runtime",
    "install_timer_action_provider",
]
