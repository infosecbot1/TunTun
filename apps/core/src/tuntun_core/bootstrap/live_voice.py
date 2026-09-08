"""Fail-closed production composition helpers for supervised live voice."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable
from datetime import datetime
from typing import Any
from uuid import UUID

from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.services.sessions.manager import SessionAdmission, SessionManager
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

_OPEN_FAILURE_REASON = "workflow_cancelled"
_TURN_FAILURE_REASON = "workflow_cancelled"
_MAX_CONTEXT_TURNS = 50


class SqlGuestVoiceSessions:
    """Bind in-memory turn ownership to one durable, guest-only SQL session."""

    __slots__ = (
        "_active_turn_id",
        "_clock",
        "_context_session_id",
        "_device_id",
        "_durable_active",
        "_household_id",
        "_lock",
        "_manager",
        "_opened_once",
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
        self._opened_once = False
        self._durable_active = False
        self._terminal = False
        self._turn_ids: set[UUID] = set()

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
            admission = await self._manager.open(
                household_id,
                turn_id,
                context_session_id=context_session_id,
            )
            if (
                type(admission) is not SessionAdmission
                or admission.household_id != self._household_id
                or admission.turn_id != turn_id
                or admission.context_session_id != self._context_session_id
                or admission.one_turn_context
            ):
                await self._cleanup_failed_open(turn_id, owns_durable=False)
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
            self._durable_active = True
            return admission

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
            primary: BaseException | None = None
            try:
                await _observe_to_completion(self._manager.cancel(turn_id, _TURN_FAILURE_REASON))
            except BaseException as error:
                primary = error
            await self._terminalize_after_manager(primary, state="cancelled")
            if primary is not None:
                raise primary

    async def close_context(self) -> bool:
        async with self._lock:
            if self._terminal or not self._opened_once:
                return False
            if self._manager.active is not None:
                raise RuntimeError("live_voice_turn_active")
            primary: BaseException | None = None
            try:
                await self._close_durable("closed")
            except BaseException as error:
                primary = error
            self._terminal = True
            self._active_turn_id = None
            self._durable_active = False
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
                if isinstance(primary, asyncio.CancelledError):
                    raise primary
                raise PermissionError("live_voice_session_persistence_required") from None
            return True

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

        def close(transaction: UnitOfWorkProtocol) -> None:
            changed = transaction.exec_driver_sql(
                "UPDATE sessions SET state=?,last_activity_at=?,closed_at=? "
                "WHERE id=? AND household_id=? AND device_id=? "
                "AND state='active' AND speaker_subject_id IS NULL AND closed_at IS NULL",
                (
                    state,
                    timestamp,
                    timestamp,
                    str(self._context_session_id),
                    str(self._household_id),
                    str(self._device_id),
                ),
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
        if self._manager.active is None:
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
        if self._opened_once and self._manager.active is None:
            try:
                await _observe_to_completion(
                    self._manager.end_context_session(self._context_session_id)
                )
            except BaseException as error:
                if primary is None:
                    primary = error
                else:
                    primary.add_note("additional live voice context cleanup failure")
        if primary is not None and not isinstance(primary, asyncio.CancelledError):
            raise PermissionError("live_voice_session_persistence_required") from None

    def __repr__(self) -> str:
        return "SqlGuestVoiceSessions()"


async def _observe_to_completion[ResultT](awaitable: Awaitable[ResultT]) -> ResultT:
    task = asyncio.ensure_future(awaitable)
    cancellation: asyncio.CancelledError | None = None
    while not task.done():
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError as error:
            if cancellation is None:
                cancellation = error
        except BaseException:
            pass
    try:
        result = task.result()
    except BaseException as error:
        if cancellation is not None:
            cancellation.add_note(f"live voice owned cleanup failed: {type(error).__name__}")
            raise cancellation from None
        raise
    if cancellation is not None:
        raise cancellation
    return result


def _trusted_now(clock: Any) -> datetime:
    now = clock.now()
    if type(now) is not datetime or now.tzinfo is None or now.utcoffset() is None:
        raise PermissionError("live_voice_clock_invalid")
    return now


def _require_uuid(value: object, message: str) -> None:
    if type(value) is not UUID or value.int == 0:
        raise ValueError(message)


__all__ = ["SqlGuestVoiceSessions"]
