"""Same-task PTT preparation and resource close, outside session finalization."""

from __future__ import annotations

import asyncio
import math
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum
from inspect import isawaitable
from typing import Protocol, cast
from uuid import UUID

from tuntun_core.services.privacy.operation_lifetime import (
    CoverageFaultCode,
    OperationAttachments,
    PrivacyOperationTracker,
    TurnBinding,
)
from tuntun_core.services.sessions.turn_coordinator import PttCleanupRegistration

from .deadlines import _capture_asyncio_future
from .operation_tasks import _create_attached_task


class _PhaseState(StrEnum):
    FACTORY = "factory"
    READY = "ready"
    RUNNING = "running"
    CLOSING = "closing"
    CLOSED = "closed"


class PttCleanupTarget(Protocol):
    def request_operation_cleanup(self, *, turn_id: UUID, triggered_at: float) -> None: ...


@dataclass(frozen=True, slots=True)
class ExecutionCloseReport:
    complete: bool
    error: BaseException | None
    cancellation: asyncio.CancelledError | None
    seal_requested: bool


class PttExecutionPhase:
    def __init__(
        self,
        *,
        tracker: PrivacyOperationTracker,
        binding: TurnBinding,
        register_cleanup: Callable[[Callable[[float], None]], PttCleanupRegistration],
    ) -> None:
        if type(tracker) is not PrivacyOperationTracker or not callable(register_cleanup):
            raise TypeError("ptt_execution_dependencies")
        self._loop = asyncio.get_running_loop()
        self._owner = asyncio.current_task()
        self._state = _PhaseState.FACTORY
        self._transport_close: Callable[[], Awaitable[None]] | None = None
        self._supervisor: PttCleanupTarget | None = None
        self._requested_at: float | None = None
        self._report: ExecutionCloseReport | None = None
        self._lease = tracker.enter(binding)
        registration: PttCleanupRegistration | None = None
        try:
            registration = register_cleanup(self._request_cleanup)
            if (
                type(registration) is not PttCleanupRegistration
                or registration.binding is not binding
            ):
                raise RuntimeError("ptt_execution_registration")
            self._registration = registration
            self._turn_id = registration.turn_id
            self._lease.require_active()
        except BaseException:
            tracker.coverage_failed(code=CoverageFaultCode.CLEANUP_REQUEST_FAILED)
            if type(registration) is PttCleanupRegistration and registration.binding is binding:
                registration.dispose()
            self._lease.finish_body()
            raise

    @property
    def attachments(self) -> OperationAttachments:
        return self._lease.attachments

    def _require_owner(self) -> None:
        if (
            asyncio.get_running_loop() is not self._loop
            or asyncio.current_task() is not self._owner
        ):
            raise RuntimeError("ptt_execution_owner")

    def install_transport(self, close: Callable[[], Awaitable[None]]) -> None:
        self._require_owner()
        if self._state is not _PhaseState.FACTORY or self._transport_close is not None:
            raise RuntimeError("ptt_execution_state")
        if not callable(close):
            raise TypeError("ptt_execution_transport")
        self._transport_close = close

    def ready(self) -> None:
        self._require_owner()
        if self._state is not _PhaseState.FACTORY or self._transport_close is None:
            raise RuntimeError("ptt_execution_state")
        self._state = _PhaseState.READY

    def begin_execution(self) -> None:
        self._require_owner()
        if self._state is not _PhaseState.READY:
            raise RuntimeError("ptt_execution_state")
        self._state = _PhaseState.RUNNING

    def bind_supervisor(self, *, turn_id: UUID, supervisor: PttCleanupTarget) -> None:
        self._require_owner()
        if (
            self._state is not _PhaseState.RUNNING
            or self._supervisor is not None
            or type(turn_id) is not UUID
            or turn_id != self._turn_id
            or not callable(getattr(supervisor, "request_operation_cleanup", None))
        ):
            raise RuntimeError("ptt_execution_supervisor")
        self._supervisor = supervisor
        if self._requested_at is not None:
            self._deliver_request()

    def _request_cleanup(self, triggered_at: float) -> None:
        if asyncio.get_running_loop() is not self._loop:
            raise RuntimeError("ptt_execution_affinity")
        if type(triggered_at) is not float or not math.isfinite(triggered_at):
            raise ValueError("ptt_execution_timestamp")
        if self._state is _PhaseState.CLOSED or self._requested_at is not None:
            return
        self._requested_at = triggered_at
        if self._supervisor is not None:
            self._deliver_request()

    def _deliver_request(self) -> None:
        assert self._supervisor is not None and self._requested_at is not None
        try:
            request = cast(Callable[..., object], self._supervisor.request_operation_cleanup)
            result = request(turn_id=self._turn_id, triggered_at=self._requested_at)
            if result is not None:
                raise RuntimeError("ptt_execution_request_invalid")
        except BaseException:
            self.attachments.coverage_failed(code=CoverageFaultCode.CLEANUP_REQUEST_FAILED)
            raise

    async def _close_transport(self) -> None:
        close = self._transport_close
        if close is None:
            return
        candidate = cast(Callable[[], object], close)()
        if not isawaitable(candidate):
            raise TypeError("ptt_execution_close_invalid")
        if isinstance(candidate, asyncio.Future):
            try:
                self.attachments.retain(candidate)
            except BaseException:
                self.attachments.coverage_failed(code=CoverageFaultCode.ATTACHMENT_FAILED)
            outcome = await _capture_asyncio_future(candidate)
            if outcome.error is not None:
                raise outcome.error
            result = outcome.value
        else:
            result = await candidate
        if result is not None:
            raise RuntimeError("ptt_execution_close_invalid")

    async def _close_transport_outcome(self) -> BaseException | None:
        # Scalar exceptions must be captured before reaching asyncio.Task's
        # special SystemExit/KeyboardInterrupt handling and stopping the loop.
        try:
            await self._close_transport()
        except BaseException as error:
            return error
        return None

    async def close_execution(self) -> ExecutionCloseReport:
        self._require_owner()
        if self._report is not None:
            return self._report
        if self._state is _PhaseState.CLOSING:
            raise RuntimeError("ptt_execution_state")
        self._state = _PhaseState.CLOSING
        complete = False
        error: BaseException | None = None
        cancellation: asyncio.CancelledError | None = None
        try:
            operation = self._close_transport_outcome()
            try:
                close_task = _create_attached_task(
                    operation,
                    operation_attachments=self.attachments,
                    name="ptt-execution-transport-close",
                )
            except BaseException as creation_error:
                operation.close()
                error = creation_error
                if isinstance(creation_error, asyncio.CancelledError):
                    cancellation = creation_error
                try:
                    await self._close_transport()
                    complete = True
                except BaseException as fallback_error:
                    if isinstance(fallback_error, asyncio.CancelledError) and cancellation is None:
                        cancellation = fallback_error
            else:
                while not asyncio.Future.done(close_task):
                    try:
                        await asyncio.shield(close_task)
                    except asyncio.CancelledError as caught:
                        if (
                            self._owner is not None
                            and self._owner.cancelling()
                            and cancellation is None
                        ):
                            cancellation = caught
                    except BaseException:
                        pass
                try:
                    error = asyncio.Future.result(close_task)
                    complete = error is None
                except BaseException as close_error:
                    error = close_error
        finally:
            if not complete:
                self.attachments.coverage_failed(code=CoverageFaultCode.SOURCE_CLOSE_UNPROVEN)
            sealed = self._registration.dispose()
            self._lease.finish_body()
            self._supervisor = None
            self._transport_close = None
            self._state = _PhaseState.CLOSED
            self._report = ExecutionCloseReport(complete, error, cancellation, sealed)
        return self._report

    def require_closed(self) -> ExecutionCloseReport:
        if asyncio.get_running_loop() is not self._loop or self._report is None:
            raise RuntimeError("ptt_execution_not_closed")
        return self._report
