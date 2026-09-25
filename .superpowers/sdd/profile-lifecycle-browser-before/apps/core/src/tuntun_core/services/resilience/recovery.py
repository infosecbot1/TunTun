from __future__ import annotations

import asyncio
import math
from collections.abc import Awaitable, Callable
from contextlib import suppress
from dataclasses import dataclass
from typing import Literal, Protocol

RecoveryOperation = Callable[[], Awaitable[None]]
RecoveryOperationName = Literal[
    "settle_ambiguous",
    "reconcile_idempotency",
    "discard_stale_media",
    "preserve_unapproved_proposals",
]
_DEFAULT_OPERATION_ORDER: tuple[RecoveryOperationName, ...] = (
    "settle_ambiguous",
    "reconcile_idempotency",
    "discard_stale_media",
    "preserve_unapproved_proposals",
)


def _spawn_recovery_operation(operation: RecoveryOperation) -> asyncio.Task[None]:
    async def invoke() -> None:
        await operation()

    coroutine = invoke()
    try:
        return asyncio.create_task(coroutine, name="restart-recovery-operation")
    except BaseException as error:
        with suppress(BaseException):
            coroutine.close()
        if not isinstance(error, Exception):
            raise
        fallback = invoke()
        try:
            return asyncio.Task(
                fallback,
                loop=asyncio.get_running_loop(),
                name="restart-recovery-operation",
            )
        except BaseException:
            with suppress(BaseException):
                fallback.close()
            raise


class ErrorSafePort(Protocol):
    async def enter_error_safe(self, reason: str) -> None: ...


@dataclass(frozen=True, slots=True)
class RestartRecoveryReport:
    completed_steps: tuple[str, ...]
    failed_steps: tuple[str, ...]
    error_safe_latched: bool


class RestartRecoveryError(RuntimeError):
    def __init__(self, failed_steps: tuple[str, ...]) -> None:
        super().__init__("restart_reconciliation_failed")
        self.failed_steps = failed_steps


class RestartRecovery:
    """Reconcile ambiguous durable effects and discard ephemeral work after restart."""

    _REASON = "restart_reconciliation_failed"

    def __init__(
        self,
        *,
        settle_ambiguous: RecoveryOperation,
        reconcile_idempotency: RecoveryOperation,
        discard_stale_media: RecoveryOperation,
        preserve_unapproved_proposals: RecoveryOperation,
        error_safe: ErrorSafePort,
        step_timeout_seconds: float = 5.0,
        operation_order: tuple[RecoveryOperationName, ...] = _DEFAULT_OPERATION_ORDER,
    ) -> None:
        operations_by_name: dict[RecoveryOperationName, RecoveryOperation] = {
            "settle_ambiguous": settle_ambiguous,
            "reconcile_idempotency": reconcile_idempotency,
            "discard_stale_media": discard_stale_media,
            "preserve_unapproved_proposals": preserve_unapproved_proposals,
        }
        if any(not callable(operation) for operation in operations_by_name.values()):
            raise TypeError("restart recovery operations must be callable")
        if (
            type(operation_order) is not tuple
            or len(operation_order) != len(_DEFAULT_OPERATION_ORDER)
            or set(operation_order) != set(_DEFAULT_OPERATION_ORDER)
        ):
            raise ValueError("restart recovery operation order invalid")
        if not callable(getattr(error_safe, "enter_error_safe", None)):
            raise TypeError("restart recovery requires an error-safe controller")
        if type(step_timeout_seconds) not in {int, float}:
            raise TypeError("restart recovery timeout must be a number")
        timeout = float(step_timeout_seconds)
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("restart recovery timeout must be finite and positive")
        self._operations = tuple((name, operations_by_name[name]) for name in operation_order)
        self._error_safe = error_safe
        self._step_timeout_seconds = timeout
        self._completed_report: RestartRecoveryReport | None = None
        self._attempt_token = 0
        self._last_failed_attempt_token: int | None = None
        self._last_failed_attempt_error: BaseException | None = None
        self._detached_observations: set[asyncio.Future[None]] = set()
        self._lock = asyncio.Lock()

    async def reconcile(self) -> RestartRecoveryReport:
        queued_attempt_token = self._attempt_token if self._lock.locked() else None
        async with self._lock:
            if self._completed_report is not None:
                return self._completed_report
            if (
                queued_attempt_token is not None
                and queued_attempt_token == self._last_failed_attempt_token
                and self._last_failed_attempt_error is not None
            ):
                raise self._last_failed_attempt_error
            self._attempt_token += 1
            attempt_token = self._attempt_token
            try:
                report = await self._run_once_locked()
            except BaseException as error:
                self._last_failed_attempt_token = attempt_token
                self._last_failed_attempt_error = error
                raise
            self._completed_report = report
            self._last_failed_attempt_token = None
            self._last_failed_attempt_error = None
            return report

    async def _run_once_locked(self) -> RestartRecoveryReport:
        completed: list[str] = []
        failed: list[str] = []
        cancellation: asyncio.CancelledError | None = None
        for name, operation in self._operations:
            try:
                await self._run_bounded(operation)
            except asyncio.CancelledError as error:
                failed.append(name)
                if cancellation is None:
                    cancellation = error
            except Exception:
                failed.append(name)
            else:
                completed.append(name)

        if failed:
            try:
                await self._run_bounded(lambda: self._error_safe.enter_error_safe(self._REASON))
            except asyncio.CancelledError as error:
                failed.append("enter_error_safe")
                if cancellation is None:
                    cancellation = error
            except Exception:
                failed.append("enter_error_safe")
            if cancellation is not None:
                raise cancellation
            raise RestartRecoveryError(tuple(failed))

        return RestartRecoveryReport(
            completed_steps=tuple(completed),
            failed_steps=(),
            error_safe_latched=False,
        )

    async def _run_bounded(self, operation: RecoveryOperation) -> None:
        task = _spawn_recovery_operation(operation)
        try:
            done, _ = await asyncio.wait({task}, timeout=self._step_timeout_seconds)
        except asyncio.CancelledError:
            if not task.done():
                task.cancel()
                self._observe_detached(task)
            raise
        if not done:
            task.cancel()
            self._observe_detached(task)
            raise TimeoutError
        await task

    def _observe_detached(self, task: asyncio.Future[None]) -> None:
        self._detached_observations.add(task)
        task.add_done_callback(self._finish_detached_observation)

    def _finish_detached_observation(self, task: asyncio.Future[None]) -> None:
        self._detached_observations.discard(task)
        try:
            task.exception()
        except asyncio.CancelledError:
            return
