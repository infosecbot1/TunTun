"""Fail-closed production composition helpers for supervised live voice."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any, cast
from uuid import UUID

from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.services.privacy.operation_lifetime import TurnBinding
from tuntun_core.services.sessions.manager import SessionAdmission, SessionManager
from tuntun_core.services.sessions.turn_coordinator import PttCleanupRegistration
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

_OPEN_FAILURE_REASON = "workflow_cancelled"
_TURN_FAILURE_REASON = "workflow_cancelled"
_MAX_CONTEXT_TURNS = 50


@dataclass(frozen=True, slots=True)
class GuestVoiceContextAdmission:
    """An owned durable guest context, without physical turn authority."""

    household_id: UUID
    device_id: UUID
    context_session_id: UUID

    def __post_init__(self) -> None:
        for value in (self.household_id, self.device_id, self.context_session_id):
            _require_uuid(value, "live_voice_context_admission_invalid")


class SqlGuestVoiceSessions:
    """Bind in-memory turn ownership to one durable, guest-only SQL session."""

    __slots__ = (
        "_active_turn_id",
        "_cancel_cleanup_pending",
        "_clock",
        "_context_session_id",
        "_device_id",
        "_durable_active",
        "_household_id",
        "_lock",
        "_manager",
        "_manager_context_opened",
        "_opened_once",
        "_pending_insert_timestamp",
        "_terminal",
        "_turn_ids",
        "_uow_factory",
    )

    def __init__(
        self,
        *,
        manager: SessionManager,
        uow_factory: AsyncUnitOfWorkFactory,
        clock: Any,
        household_id: UUID,
        device_id: UUID,
        context_session_id: UUID,
    ) -> None:
        if type(manager) is not SessionManager:
            raise TypeError("live_voice_session_manager_required")
        if type(uow_factory) is not AsyncUnitOfWorkFactory:
            raise TypeError("live_voice_uow_factory_required")
        if not callable(getattr(clock, "now", None)):
            raise TypeError("live_voice_clock_required")
        for value, message in (
            (household_id, "live_voice_household_invalid"),
            (device_id, "live_voice_device_invalid"),
            (context_session_id, "live_voice_context_invalid"),
        ):
            if type(value) is not UUID or value.int == 0:
                raise ValueError(message)
        self._manager = manager
        self._uow_factory = uow_factory
        self._clock = clock
        self._household_id = household_id
        self._device_id = device_id
        self._context_session_id = context_session_id
        self._lock = asyncio.Lock()
        self._active_turn_id: UUID | None = None
        self._cancel_cleanup_pending = False
        self._opened_once = False
        self._manager_context_opened = False
        self._pending_insert_timestamp: str | None = None
        self._durable_active = False
        self._terminal = False
        self._turn_ids: set[UUID] = set()

    async def open_context(
        self, household_id: UUID, *, context_session_id: UUID
    ) -> GuestVoiceContextAdmission:
        self._require_scope(household_id, context_session_id)
        async with self._lock:
            if self._terminal:
                raise PermissionError("live_voice_context_closed")
            if self._opened_once:
                raise PermissionError("live_voice_context_already_open")
            if self._manager.active is not None:
                raise RuntimeError("live_voice_turn_active")
            try:
                await self._open_or_touch_durable(allow_existing=False)
            except BaseException as error:
                await self._cleanup_failed_context_open(error)
                raise
            self._opened_once = True
            self._pending_insert_timestamp = None
            self._durable_active = True
            return GuestVoiceContextAdmission(
                self._household_id, self._device_id, self._context_session_id
            )

    async def open(
        self,
        household_id: UUID,
        turn_id: UUID,
        *,
        context_session_id: UUID,
    ) -> SessionAdmission:
        self._require_scope(household_id, context_session_id)
        _require_uuid(turn_id, "live_voice_turn_invalid")
        async with self._lock:
            if self._terminal:
                raise PermissionError("live_voice_context_closed")
            if turn_id in self._turn_ids:
                raise PermissionError("live_voice_turn_replayed")
            if len(self._turn_ids) >= _MAX_CONTEXT_TURNS:
                raise PermissionError("live_voice_context_turn_limit")
            try:
                admission = await self._manager.open(
                    household_id,
                    turn_id,
                    context_session_id=context_session_id,
                )
            except BaseException as error:
                if self._durable_active and not self._has_active_context_turn():
                    await self._cleanup_failed_context_open(error)
                raise
            self._manager_context_opened = True
            if (
                type(admission) is not SessionAdmission
                or admission.household_id != self._household_id
                or admission.turn_id != turn_id
                or admission.context_session_id != self._context_session_id
                or admission.one_turn_context
            ):
                await self._cleanup_failed_open(turn_id, owns_durable=self._durable_active)
                raise PermissionError("live_voice_session_admission_invalid")
            self._turn_ids.add(turn_id)
            self._active_turn_id = turn_id
            try:
                await self._open_or_touch_durable(allow_existing=self._opened_once)
            except asyncio.CancelledError as error:
                await self._cleanup_failed_open(turn_id, owns_durable=self._durable_active)
                raise error
            except Exception:
                await self._cleanup_failed_open(turn_id, owns_durable=self._durable_active)
                raise PermissionError("live_voice_session_persistence_required") from None
            self._opened_once = True
            self._pending_insert_timestamp = None
            self._durable_active = True
            return admission

    def register_ptt_cleanup(
        self, binding: TurnBinding, request: Callable[[float], None]
    ) -> PttCleanupRegistration:
        active = self._manager.active
        if (
            self._terminal
            or not self._opened_once
            or not self._durable_active
            or self._lock.locked()
            or active is None
            or active.turn_id != self._active_turn_id
            or active.household_id != self._household_id
            or active.context_session_id != self._context_session_id
        ):
            raise PermissionError("live_voice_ptt_cleanup_scope")
        return self._manager.register_ptt_cleanup(binding, request)

    async def finish(self, turn_id: UUID) -> bool:
        _require_uuid(turn_id, "live_voice_turn_invalid")
        async with self._lock:
            if self._terminal or not self._durable_active:
                return False
            if not self._owns_active_turn(turn_id):
                return False
            try:
                result = await _observe_to_completion(self._manager.finish(turn_id))
            except BaseException as error:
                await self._fail_closed_after_turn(turn_id, error)
                raise
            if type(result) is not bool:
                await self._fail_closed_after_turn(
                    turn_id, RuntimeError("live_voice_session_finish_invalid")
                )
                raise RuntimeError("live_voice_session_finish_invalid")
            if not result:
                await self._terminalize_after_manager(None, state="cancelled")
                return False
            try:
                await self._touch_durable()
            except asyncio.CancelledError as error:
                await self._fail_closed_after_turn(turn_id, error)
                raise
            except Exception as error:
                await self._fail_closed_after_turn(turn_id, error)
                raise PermissionError("live_voice_session_persistence_required") from None
            self._active_turn_id = None
            return True

    async def cancel(self, turn_id: UUID, reason: str) -> None:
        _require_uuid(turn_id, "live_voice_turn_invalid")
        del reason
        async with self._lock:
            if self._terminal:
                return
            if not self._owns_active_turn(turn_id):
                return
            owns_durable = self._opened_once and self._durable_active
            primary: BaseException | None = None
            try:
                await _observe_to_completion(self._manager.cancel(turn_id, _TURN_FAILURE_REASON))
            except BaseException as error:
                primary = error
            await self._terminalize_after_manager(primary, state="cancelled")
            if primary is not None:
                raise primary
            # A terminal flag also covers failed cleanup. Acknowledge only an
            # owned cancellation whose durable and manager cleanup succeeded.
            self._cancel_cleanup_pending = owns_durable and not self._has_active_context_turn()

    async def close_context(self) -> bool:
        async with self._lock:
            if self._terminal:
                acknowledged = self._cancel_cleanup_pending
                self._cancel_cleanup_pending = False
                return acknowledged
            if not self._opened_once:
                return False
            if self._has_active_context_turn():
                raise RuntimeError("live_voice_turn_active")
            await _observe_to_completion(self._terminalize_after_manager(None, state="closed"))
            return True

    async def abort_context(self) -> None:
        async with self._lock:
            if self._terminal:
                return
            if self._has_active_context_turn():
                raise RuntimeError("live_voice_turn_active")
            await _observe_to_completion(self._terminalize_after_manager(None, state="cancelled"))

    async def _cleanup_failed_context_open(self, primary: BaseException) -> None:
        # Insertion can commit before open publishes _opened_once. Ownership of
        # that possible row lives in _durable_active, not the returned admission.
        try:
            await _observe_to_completion(self._terminalize_after_manager(None, state="cancelled"))
        except BaseException:
            primary.add_note("additional live voice context cleanup failure")

    def _require_scope(self, household_id: UUID, context_session_id: UUID) -> None:
        _require_uuid(household_id, "live_voice_household_invalid")
        _require_uuid(context_session_id, "live_voice_context_invalid")
        if household_id != self._household_id or context_session_id != self._context_session_id:
            raise PermissionError("live_voice_session_scope_mismatch")

    def _owns_active_turn(self, turn_id: UUID) -> bool:
        if self._active_turn_id != turn_id:
            return False
        active = self._manager.active
        return active is not None and active.turn_id == turn_id

    def _has_active_context_turn(self) -> bool:
        active = self._manager.active
        return active is not None and (
            active.turn_id == self._active_turn_id
            or active.context_session_id == self._context_session_id
        )

    async def _open_or_touch_durable(self, *, allow_existing: bool) -> None:
        now = _trusted_now(self._clock)
        timestamp = utc_storage(now)

        def persist(transaction: UnitOfWorkProtocol) -> None:
            device = transaction.exec_driver_sql(
                "SELECT 1 FROM devices WHERE id=? AND household_id=? "
                "AND revoked_at IS NULL AND kind='reachy'",
                (str(self._device_id), str(self._household_id)),
            ).fetchone()
            if device is None:
                raise PermissionError("live_voice_device_unavailable")
            row = transaction.exec_driver_sql(
                "SELECT household_id,device_id,state,speaker_subject_id,closed_at "
                "FROM sessions WHERE id=?",
                (str(self._context_session_id),),
            ).fetchone()
            if row is None:
                if allow_existing:
                    raise PermissionError("live_voice_session_missing")
                changed = transaction.exec_driver_sql(
                    "INSERT INTO sessions("
                    "id,household_id,device_id,state,speaker_subject_id,"
                    "opened_at,last_activity_at,closed_at) VALUES(?,?,?,?,?,?,?,NULL)",
                    (
                        str(self._context_session_id),
                        str(self._household_id),
                        str(self._device_id),
                        "active",
                        None,
                        timestamp,
                        timestamp,
                    ),
                ).rowcount
            else:
                if not allow_existing or tuple(row) != (
                    str(self._household_id),
                    str(self._device_id),
                    "active",
                    None,
                    None,
                ):
                    raise PermissionError("live_voice_session_binding_mismatch")
                changed = transaction.exec_driver_sql(
                    "UPDATE sessions SET last_activity_at=? WHERE id=? "
                    "AND household_id=? AND device_id=? AND state='active' "
                    "AND speaker_subject_id IS NULL AND closed_at IS NULL",
                    (
                        timestamp,
                        str(self._context_session_id),
                        str(self._household_id),
                        str(self._device_id),
                    ),
                ).rowcount
            if changed != 1:
                raise PermissionError("live_voice_session_write_lost")

        async with self._uow_factory() as uow:
            await uow.run_sync(persist)
            if not allow_existing:
                # From this point a cancellation can race with a successful commit.
                # Treat the row as owned so cleanup always attempts a terminal write.
                self._durable_active = True
                self._pending_insert_timestamp = timestamp
            await uow.commit()

    async def _touch_durable(self) -> None:
        if not self._durable_active:
            raise PermissionError("live_voice_session_not_active")
        await self._open_or_touch_durable(allow_existing=True)

    async def _close_durable(self, state: str) -> None:
        if state not in {"closed", "cancelled"}:
            raise ValueError("live_voice_terminal_state_invalid")
        if not self._durable_active:
            return
        timestamp = utc_storage(_trusted_now(self._clock))
        pending_insert_timestamp = self._pending_insert_timestamp

        def close(transaction: UnitOfWorkProtocol) -> None:
            # Before admission is published, a failed commit may have rolled back
            # our insert. Never terminalize a differently stamped replacement.
            witness_clause = (
                " AND opened_at=? AND last_activity_at=?"
                if pending_insert_timestamp is not None
                else ""
            )
            witness_parameters = (
                (pending_insert_timestamp, pending_insert_timestamp)
                if pending_insert_timestamp is not None
                else ()
            )
            changed = transaction.exec_driver_sql(
                "UPDATE sessions SET state=?,last_activity_at=?,closed_at=? "
                "WHERE id=? AND household_id=? AND device_id=? "
                "AND state='active' AND speaker_subject_id IS NULL AND closed_at IS NULL"
                + witness_clause,
                (
                    state,
                    timestamp,
                    timestamp,
                    str(self._context_session_id),
                    str(self._household_id),
                    str(self._device_id),
                )
                + witness_parameters,
            ).rowcount
            if changed != 1:
                raise PermissionError("live_voice_session_close_lost")

        async with self._uow_factory() as uow:
            await uow.run_sync(close)
            await uow.commit()

    async def _cleanup_failed_open(self, turn_id: UUID, *, owns_durable: bool) -> None:
        primary: BaseException | None = None
        try:
            await _observe_to_completion(self._manager.cancel(turn_id, _OPEN_FAILURE_REASON))
        except BaseException as error:
            primary = error
        if owns_durable:
            try:
                await self._close_durable("cancelled")
            except BaseException as error:
                if primary is None:
                    primary = error
                else:
                    primary.add_note("additional durable session cleanup failure")
        self._terminal = True
        self._active_turn_id = None
        self._durable_active = False
        if self._manager_context_opened and not self._has_active_context_turn():
            try:
                await _observe_to_completion(
                    self._manager.end_context_session(self._context_session_id)
                )
            except BaseException as error:
                if primary is None:
                    primary = error
                else:
                    primary.add_note("additional live voice context cleanup failure")
        if primary is not None:
            primary.add_note("live voice open cleanup did not fully complete")

    async def _fail_closed_after_turn(
        self,
        turn_id: UUID,
        primary: BaseException,
    ) -> None:
        active = self._manager.active
        if active is not None and active.turn_id == turn_id:
            try:
                await _observe_to_completion(self._manager.cancel(turn_id, _TURN_FAILURE_REASON))
            except BaseException as error:
                primary.add_note(
                    f"additional live voice safety cancellation failure: {type(error).__name__}"
                )
        await self._terminalize_after_manager(primary, state="cancelled")

    async def _terminalize_after_manager(
        self,
        primary: BaseException | None,
        *,
        state: str,
    ) -> None:
        try:
            await self._close_durable(state)
        except BaseException as error:
            if primary is None:
                primary = error
            else:
                primary.add_note("additional durable session cleanup failure")
        self._terminal = True
        self._active_turn_id = None
        self._durable_active = False
        if self._manager_context_opened and not self._has_active_context_turn():
            try:
                ended = await _observe_to_completion(
                    self._manager.end_context_session(self._context_session_id)
                )
                if type(ended) is not bool or not ended:
                    raise RuntimeError("live_voice_context_end_invalid")
            except BaseException as error:
                if primary is None:
                    primary = error
                else:
                    primary.add_note("additional live voice context cleanup failure")
        if primary is not None:
            if not isinstance(primary, Exception):
                raise primary
            raise PermissionError("live_voice_session_persistence_required") from None

    def __repr__(self) -> str:
        return "SqlGuestVoiceSessions()"


async def _observe_to_completion[ResultT](awaitable: Awaitable[ResultT]) -> ResultT:
    async def capture_outcome() -> tuple[ResultT | None, BaseException | None]:
        try:
            return await awaitable, None
        except BaseException as error:
            # Process control must reach the observing caller, not escape an
            # owned task and stop the event loop before cleanup is observed.
            return None, error

    task = asyncio.create_task(capture_outcome())
    cancellation: asyncio.CancelledError | None = None
    while not task.done():
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError as error:
            if cancellation is None:
                cancellation = error
        except BaseException:
            pass
    result, owned_error = task.result()
    if cancellation is not None:
        if owned_error is not None:
            cancellation.add_note(f"live voice owned cleanup failed: {type(owned_error).__name__}")
        raise cancellation
    if owned_error is not None:
        raise owned_error
    return cast(ResultT, result)


def _trusted_now(clock: Any) -> datetime:
    now = clock.now()
    if type(now) is not datetime or now.tzinfo is None or now.utcoffset() is None:
        raise PermissionError("live_voice_clock_invalid")
    return now


def _require_uuid(value: object, message: str) -> None:
    if type(value) is not UUID or value.int == 0:
        raise ValueError(message)


__all__ = ["SqlGuestVoiceSessions"]
