"""Bounded, passive coverage of lexical provider bodies for one event loop."""

from __future__ import annotations

import asyncio
import math
import threading
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
from tuntun_core.services.providers.privacy_admission import RoutePrivacyPermit

_HANDLE_KEY = object()


class CoverageFaultCode(StrEnum):
    OWNER_EXIT_WITH_OPEN_BODY = "owner_exit_with_open_body"
    CALLBACK_REGISTRATION = "callback_registration"
    SOURCE_CLOSE_UNPROVEN = "source_close_unproven"


class TurnBinding:
    """Opaque process-local identity; only the admitting tracker can use it."""

    __slots__ = ("_tracker", "_household", "_turn", "_permit")

    def __init__(
        self,
        key: object,
        tracker: PrivacyOperationTracker,
        household: UUID,
        turn: UUID,
        permit: RoutePrivacyPermit | None,
    ) -> None:
        if key is not _HANDLE_KEY:
            raise TypeError("operation_private_handle")
        self._tracker = tracker
        self._household = household
        self._turn = turn
        self._permit = permit


class OperationLease:
    __slots__ = ("_tracker", "_binding", "_finished")

    def __init__(self, key: object, tracker: PrivacyOperationTracker, binding: TurnBinding):
        if key is not _HANDLE_KEY:
            raise TypeError("operation_private_handle")
        self._tracker = tracker
        self._binding = binding
        self._finished = False

    def require_active(self) -> None:
        self._tracker._entry(self)
        self._tracker._active(self._binding)

    def suspend_body(self) -> None:
        entry = self._tracker._entry(self)
        if entry.task is not asyncio.current_task():
            raise RuntimeError("operation_execution_owner")
        self._tracker._unbind(entry)

    def resume_body(self) -> None:
        entry = self._tracker._entry(self)
        if entry.task is not None:
            raise RuntimeError("operation_body_already_running")
        self._tracker._bind(entry)

    def finish_body(self) -> None:
        self._tracker._affinity()
        if self._finished:
            return
        entry = self._tracker._entry(self)
        if entry.task is None or (
            entry.task is not asyncio.current_task() and not asyncio.Future.done(entry.task)
        ):
            raise RuntimeError("operation_execution_owner")
        self._tracker._unbind(entry)
        del self._tracker._entries[id(self)]
        self._finished = True
        self._tracker._notify()


class TurnDrain:
    __slots__ = ("_tracker", "_binding")

    def __init__(self, key: object, tracker: PrivacyOperationTracker, binding: TurnBinding):
        if key is not _HANDLE_KEY:
            raise TypeError("operation_private_handle")
        self._tracker = tracker
        self._binding = binding

    def require_not_joining(self, requester: asyncio.Task[object] | None) -> None:
        self._sealed()
        self._tracker.require_not_joining(self._binding, requester)

    def _sealed(self) -> None:
        state = self._tracker._state(self._binding)
        if state.drain is not self:
            raise RuntimeError("operation_invalid_drain")
        self._tracker._healthy()

    def _empty(self) -> bool:
        return not any(
            entry.lease._binding is self._binding for entry in self._tracker._entries.values()
        )

    def require_drained(self) -> None:
        self._sealed()
        if not self._empty():
            raise RuntimeError("operation_pending")

    async def wait(self, *, deadline: float) -> None:
        if type(deadline) not in (int, float) or not math.isfinite(deadline):
            raise ValueError("operation_finite_deadline_required")
        while True:
            self._sealed()
            self.require_not_joining(asyncio.current_task())
            if self._empty():
                self.require_drained()
                return
            tracker = self._tracker
            if len(tracker._waiters) >= tracker._max_waiters:
                raise RuntimeError("operation_waiter_capacity")
            waiter = asyncio.get_running_loop().create_future()
            tracker._waiters[id(waiter)] = waiter
            try:
                async with asyncio.timeout_at(deadline):
                    await waiter
            except BaseException:
                self._sealed()
                raise
            finally:
                tracker._waiters.pop(id(waiter), None)
                if not waiter.done():
                    waiter.cancel()


@dataclass(slots=True)
class _TurnState:
    binding: TurnBinding
    drain: TurnDrain | None = None


@dataclass(slots=True)
class _Entry:
    lease: OperationLease
    task: asyncio.Task[object] | None = None
    token: object | None = None
    callback: Callable[[asyncio.Future[object]], None] | None = None


class PrivacyOperationTracker:
    def __init__(
        self,
        authority: PrivacyAuthorityStore | None,
        *,
        max_turns: int = 1,
        max_operations: int = 16,
        max_waiters: int = 4,
    ) -> None:
        if authority is not None and type(authority) is not PrivacyAuthorityStore:
            raise TypeError("operation_exact_authority_required")
        if any(
            type(limit) is not int or not 1 <= limit <= upper
            for limit, upper in ((max_turns, 16), (max_operations, 256), (max_waiters, 16))
        ):
            raise ValueError("operation_positive_capacity_required")
        self._authority = authority
        self._max_turns = max_turns
        self._max_operations = max_operations
        self._max_waiters = max_waiters
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: int | None = None
        self._turns: dict[UUID, _TurnState] = {}
        self._entries: dict[int, _Entry] = {}
        self._waiters: dict[int, asyncio.Future[None]] = {}
        self._fault: CoverageFaultCode | None = None
        self._fault_count = 0

    @property
    def authority(self) -> PrivacyAuthorityStore | None:
        return self._authority

    def _affinity(self) -> None:
        thread = threading.get_ident()
        if self._thread is not None and self._thread != thread:
            raise RuntimeError("operation_affinity")
        loop = asyncio.get_running_loop()
        if self._loop is None:
            self._loop, self._thread = loop, thread
        elif self._loop is not loop:
            raise RuntimeError("operation_affinity")

    def _healthy(self) -> None:
        if self._fault is not None:
            raise RuntimeError("operation_coverage_unproven")

    def _permit(self, permit: RoutePrivacyPermit | None) -> None:
        if self._authority is None and permit is None:
            return
        if type(permit) is not RoutePrivacyPermit or permit.authority is not self._authority:
            raise PermissionError("operation_authority_mismatch")
        permit.require_current()

    def _state(self, binding: TurnBinding) -> _TurnState:
        self._affinity()
        if type(binding) is not TurnBinding or binding._tracker is not self:
            raise RuntimeError("operation_invalid_binding")
        state = self._turns.get(binding._turn)
        if state is None or state.binding is not binding:
            raise RuntimeError("operation_invalid_binding")
        return state

    def _active(self, binding: TurnBinding) -> None:
        state = self._state(binding)
        self._healthy()
        if state.drain is not None:
            raise RuntimeError("operation_turn_sealed")
        self._permit(binding._permit)

    def admit_turn(
        self, *, household_id: UUID, turn_id: UUID, permit: RoutePrivacyPermit | None
    ) -> TurnBinding:
        self._affinity()
        self._healthy()
        if type(household_id) is not UUID or type(turn_id) is not UUID:
            raise TypeError("operation_exact_ids_required")
        self._permit(permit)
        if turn_id in self._turns:
            raise RuntimeError("operation_turn_already_admitted")
        if len(self._turns) >= self._max_turns:
            raise RuntimeError("operation_turn_capacity")
        binding = TurnBinding(_HANDLE_KEY, self, household_id, turn_id, permit)
        self._turns[turn_id] = _TurnState(binding)
        try:
            self._permit(permit)
        except BaseException:
            del self._turns[turn_id]
            raise
        return binding

    def require_active_turn(self, *, household_id: UUID, turn_id: UUID) -> TurnBinding:
        self._affinity()
        self._healthy()
        if type(household_id) is not UUID or type(turn_id) is not UUID:
            raise TypeError("operation_exact_ids_required")
        state = self._turns.get(turn_id)
        if state is None or state.binding._household != household_id:
            raise RuntimeError("operation_unknown_turn")
        self._active(state.binding)
        return state.binding

    def enter(self, binding: TurnBinding) -> OperationLease:
        self._active(binding)
        if len(self._entries) >= self._max_operations:
            raise RuntimeError("operation_capacity")
        lease = OperationLease(_HANDLE_KEY, self, binding)
        entry = _Entry(lease)
        self._entries[id(lease)] = entry
        try:
            self._permit(binding._permit)
            self._bind(entry)
        except BaseException:
            self._unbind(entry)
            del self._entries[id(lease)]
            raise
        return lease

    def require_not_joining(
        self, binding: TurnBinding, requester: asyncio.Task[object] | None
    ) -> None:
        self._state(binding)
        if requester is not None and any(
            entry.lease._binding is binding and entry.task is requester
            for entry in self._entries.values()
        ):
            raise RuntimeError("operation_self_join")

    def seal_turn(self, binding: TurnBinding) -> TurnDrain:
        state = self._state(binding)
        if state.drain is None:
            state.drain = TurnDrain(_HANDLE_KEY, self, binding)
        return state.drain

    def retire_turn(self, binding: TurnBinding) -> None:
        state = self._state(binding)
        self._healthy()
        if state.drain is None:
            raise RuntimeError("operation_turn_not_sealed")
        state.drain.require_drained()
        del self._turns[binding._turn]

    def coverage_failed(self, *, code: CoverageFaultCode) -> None:
        self._affinity()
        if type(code) is not CoverageFaultCode:
            raise TypeError("operation_closed_fault_code_required")
        if self._fault is None:
            self._fault = code
        self._fault_count = min(255, self._fault_count + 1)
        self._notify()

    def _entry(self, lease: OperationLease) -> _Entry:
        self._affinity()
        entry = self._entries.get(id(lease))
        if entry is None or entry.lease is not lease:
            raise RuntimeError("operation_invalid_lease")
        return entry

    def _bind(self, entry: _Entry) -> None:
        task = asyncio.current_task()
        if task is None:
            raise RuntimeError("operation_task_required")
        token = object()
        entry.task, entry.token = task, token

        def owner_done(owner: asyncio.Future[object]) -> None:
            if entry.token is token and entry.task is owner:
                self.coverage_failed(code=CoverageFaultCode.OWNER_EXIT_WITH_OPEN_BODY)

        entry.callback = owner_done
        try:
            self._install_exit_callback(task, owner_done)
        except BaseException:
            self.coverage_failed(code=CoverageFaultCode.CALLBACK_REGISTRATION)
            self._unbind(entry)
            raise RuntimeError("operation_callback_registration") from None

    @staticmethod
    def _install_exit_callback(
        task: asyncio.Task[object], callback: Callable[[asyncio.Future[object]], None]
    ) -> None:
        asyncio.Future.add_done_callback(task, callback)

    def _unbind(self, entry: _Entry) -> None:
        task, callback = entry.task, entry.callback
        if task is not None and asyncio.Future.done(task):
            self.coverage_failed(code=CoverageFaultCode.OWNER_EXIT_WITH_OPEN_BODY)
        entry.token = None
        entry.task = None
        entry.callback = None
        if task is not None and callback is not None:
            asyncio.Future.remove_done_callback(task, callback)

    def _notify(self) -> None:
        for waiter in self._waiters.values():
            if not waiter.done():
                waiter.set_result(None)
