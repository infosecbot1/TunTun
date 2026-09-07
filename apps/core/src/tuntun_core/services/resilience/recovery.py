from __future__ import annotations

import asyncio
import math
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Protocol

RecoveryOperation = Callable[[], Awaitable[None]]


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
    ) -> None:
        operations = (
            ("settle_ambiguous", settle_ambiguous),
            ("reconcile_idempotency", reconcile_idempotency),
            ("discard_stale_media", discard_stale_media),
            ("preserve_unapproved_proposals", preserve_unapproved_proposals),
        )
        if any(not callable(operation) for _, operation in operations):
            raise TypeError("restart recovery operations must be callable")
        if not callable(getattr(error_safe, "enter_error_safe", None)):
            raise TypeError("restart recovery requires an error-safe controller")
        if type(step_timeout_seconds) not in {int, float}:
            raise TypeError("restart recovery timeout must be a number")
        timeout = float(step_timeout_seconds)
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("restart recovery timeout must be finite and positive")
        self._operations = operations
        self._error_safe = error_safe
        self._step_timeout_seconds = timeout
        self._completed_report: RestartRecoveryReport | None = None
        self._terminal_error: BaseException | None = None
        self._lock = asyncio.Lock()

    async def reconcile(self) -> RestartRecoveryReport:
        async with self._lock:
            if self._completed_report is not None:
                return self._completed_report
            if self._terminal_error is not None:
                raise self._terminal_error
            completed: list[str] = []
            failed: list[str] = []
            cancellation: asyncio.CancelledError | None = None
            for name, operation in self._operations:
                try:
                    await asyncio.wait_for(operation(), timeout=self._step_timeout_seconds)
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
                    await asyncio.wait_for(
                        self._error_safe.enter_error_safe(self._REASON),
                        timeout=self._step_timeout_seconds,
                    )
                except asyncio.CancelledError as error:
                    failed.append("enter_error_safe")
                    if cancellation is None:
                        cancellation = error
                except Exception:
                    failed.append("enter_error_safe")
                if cancellation is not None:
                    self._terminal_error = cancellation
                    raise cancellation
                terminal_error = RestartRecoveryError(tuple(failed))
                self._terminal_error = terminal_error
                raise terminal_error

            report = RestartRecoveryReport(
                completed_steps=tuple(completed),
                failed_steps=(),
                error_safe_latched=False,
            )
            self._completed_report = report
            return report
