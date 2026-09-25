"""Bounded, passive coverage of operation bodies and their actual descendants."""

from __future__ import annotations

import asyncio
import math
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TypeVar, cast
from uuid import UUID

from tuntun_core.services.privacy.authority_store import (
    PrivacyAuthorityObservation,
    PrivacyAuthorityStore,
)
from tuntun_core.services.providers.privacy_admission import RoutePrivacyPermit

_HANDLE_KEY = object()
_T = TypeVar("_T")


class CoverageFaultCode(StrEnum):
    OWNER_EXIT_WITH_OPEN_BODY = "owner_exit_with_open_body"
    CALLBACK_REGISTRATION = "callback_registration"
    SOURCE_CLOSE_UNPROVEN = "source_close_unproven"
    RETAINED_CAPACITY = "retained_capacity"
    ATTACHMENT_FAILED = "attachment_failed"
    COMPLETION_PROCESSING_FAILED = "completion_processing_failed"
    CLEANUP_REQUEST_FAILED = "cleanup_request_failed"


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
    __slots__ = ("_tracker", "_binding", "_finished", "_attachments")

    def __init__(self, key: object, tracker: PrivacyOperationTracker, binding: TurnBinding):
        if key is not _HANDLE_KEY:
            raise TypeError("operation_private_handle")
        self._tracker = tracker
        self._binding = binding
        self._finished = False
        self._attachments = OperationAttachments(_HANDLE_KEY, self)

    @property
    def attachments(self) -> OperationAttachments:
        return self._attachments

    def _body_entry(self) -> _Entry:
        entry = self._tracker._entry(self)
        if not entry.body_open:
            raise RuntimeError("operation_body_finished")
        return entry

    def require_active(self) -> None:
        self._body_entry()
        self._tracker._active(self._binding)

    def suspend_body(self) -> None:
        entry = self._body_entry()
        if entry.task is not asyncio.current_task():
            raise RuntimeError("operation_execution_owner")
        self._tracker._unbind(entry)

    def resume_body(self) -> None:
        entry = self._body_entry()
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
        entry.body_open = False
        self._finished = True
        for record in tuple(entry.retained.values()):
            self._tracker._release_record(entry, record)
        self._tracker._release_entry(entry)
        self._tracker._notify()


class OperationAttachments:
    """Opaque attachment capability; possession alone does not authorize retain."""

    __slots__ = ("_lease", "_scope_active")

    def __init__(self, key: object, lease: OperationLease, *, scoped: bool = False) -> None:
        if key is not _HANDLE_KEY:
            raise TypeError("operation_private_handle")
        self._lease = lease
        self._scope_active: bool | None = True if scoped else None

    def retain(
        self, future: asyncio.Future[_T], *, completion: bool = False
    ) -> CompletionTicket | None:
        return self._lease._tracker._retain(
            self, cast(asyncio.Future[object], future), completion=completion
        )

    def coverage_failed(self, *, code: CoverageFaultCode) -> None:
        tracker = self._lease._tracker
        tracker._affinity()
        if self._scope_active is False:
            raise RuntimeError("operation_attachment_owner")
        tracker.coverage_failed(code=code)


class CompletionTicket:
    """One synchronous terminal processor reserved against one actual Future."""

    __slots__ = ("_lease", "_record", "_started")

    def __init__(self, key: object, lease: OperationLease, record: _RetainedRecord) -> None:
        if key is not _HANDLE_KEY:
            raise TypeError("operation_private_handle")
        self._lease = lease
        self._record = record
        self._started = False

    def finish(self, process: Callable[[OperationAttachments], None]) -> None:
        self._lease._tracker._finish_ticket(self, process)


async def _wait_for_tracker_event(
    tracker: PrivacyOperationTracker,
    *,
    deadline: float,
    recheck: Callable[[], None],
) -> None:
    if len(tracker._waiters) >= tracker._max_waiters:
        raise RuntimeError("operation_waiter_capacity")
    waiter = asyncio.get_running_loop().create_future()
    tracker._waiters[id(waiter)] = waiter
    try:
        async with asyncio.timeout_at(deadline):
            await waiter
    except BaseException:
        recheck()
        raise
    finally:
        tracker._waiters.pop(id(waiter), None)
        if not waiter.done():
            waiter.cancel()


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
            await _wait_for_tracker_event(self._tracker, deadline=deadline, recheck=self._sealed)


def _require_exact_closed_observation(
    authority: PrivacyAuthorityStore,
    observed: PrivacyAuthorityObservation,
) -> None:
    if (
        type(observed) is not PrivacyAuthorityObservation
        or type(observed.process_epoch) is not UUID
        or type(observed.closed) is not bool
        or observed.closed is not True
        or type(observed.generation) is not int
        or type(observed.raw_word) is not int
    ):
        raise TypeError("operation_exact_closed_observation_required")
    current = authority.state_snapshot()
    if (
        current.process_epoch != observed.process_epoch
        or current.closed is not observed.closed
        or current.generation != observed.generation
        or current.raw_word != observed.raw_word
    ):
        raise PermissionError("operation_closed_observation_stale")


class ClosedOperationDrain:
    __slots__ = ("_tracker", "_authority", "_observation")

    def __init__(
        self,
        key: object,
        tracker: PrivacyOperationTracker,
        authority: PrivacyAuthorityStore,
        observation: PrivacyAuthorityObservation,
    ) -> None:
        if key is not _HANDLE_KEY:
            raise TypeError("operation_private_handle")
        self._tracker = tracker
        self._authority = authority
        self._observation = observation

    def require_current(self) -> None:
        self._tracker._require_closed_observation(self._authority, self._observation)

    def require_not_joining(self, requester: asyncio.Task[object] | None) -> None:
        self.require_current()
        self._tracker._require_not_joining_any(requester)

    async def wait(self, *, deadline: float) -> ClosedOperationProof:
        if type(deadline) not in (int, float) or not math.isfinite(deadline):
            raise ValueError("operation_finite_deadline_required")
        while True:
            self.require_current()
            self.require_not_joining(asyncio.current_task())
            if not self._tracker._entries:
                proof = ClosedOperationProof(
                    _HANDLE_KEY, self._tracker, self._authority, self._observation
                )
                proof.require_current(tracker=self._tracker)
                return proof
            await _wait_for_tracker_event(
                self._tracker, deadline=deadline, recheck=self.require_current
            )


class ClosedOperationProof:
    __slots__ = ("_tracker", "_authority", "_observation")

    def __init__(
        self,
        key: object,
        tracker: PrivacyOperationTracker,
        authority: PrivacyAuthorityStore,
        observation: PrivacyAuthorityObservation,
    ) -> None:
        if key is not _HANDLE_KEY:
            raise TypeError("operation_private_handle")
        self._tracker = tracker
        self._authority = authority
        self._observation = observation

    def require_current(self, *, tracker: PrivacyOperationTracker) -> None:
        if type(tracker) is not PrivacyOperationTracker or tracker is not self._tracker:
            raise RuntimeError("operation_invalid_closed_proof")
        tracker._require_closed_observation(self._authority, self._observation)
        if tracker._entries:
            raise RuntimeError("operation_pending")
        tracker._require_closed_observation(self._authority, self._observation)


@dataclass(slots=True)
class _TurnState:
    binding: TurnBinding
    drain: TurnDrain | None = None


@dataclass(slots=True)
class _Entry:
    lease: OperationLease
    body_open: bool = True
    retained: dict[int, _RetainedRecord] = field(default_factory=dict)
    task: asyncio.Task[object] | None = None
    token: object | None = None
    callback: Callable[[asyncio.Future[object]], None] | None = None


@dataclass(slots=True)
class _RetainedRecord:
    future: asyncio.Future[object]
    tickets: dict[int, CompletionTicket] = field(default_factory=dict)
    callback: Callable[[asyncio.Future[object]], None] | None = None


class PrivacyOperationTracker:
    def __init__(
        self,
        authority: PrivacyAuthorityStore | None,
        *,
        max_turns: int = 1,
        max_operations: int = 16,
        max_waiters: int = 4,
        max_retained_records: int = 128,
        max_pending_completion_tickets: int = 8,
    ) -> None:
        if authority is not None and type(authority) is not PrivacyAuthorityStore:
            raise TypeError("operation_exact_authority_required")
        if any(
            type(limit) is not int or not 1 <= limit <= upper
            for limit, upper in (
                (max_turns, 16),
                (max_operations, 256),
                (max_waiters, 16),
                (max_retained_records, 128),
                (max_pending_completion_tickets, 8),
            )
        ):
            raise ValueError("operation_positive_capacity_required")
        self._authority = authority
        self._max_turns = max_turns
        self._max_operations = max_operations
        self._max_waiters = max_waiters
        self._max_retained_records = max_retained_records
        self._max_pending_completion_tickets = max_pending_completion_tickets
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
            entry.lease._binding is binding
            and (
                entry.task is requester
                or any(
                    record.future is requester and not asyncio.Future.done(record.future)
                    for record in entry.retained.values()
                )
            )
            for entry in self._entries.values()
        ):
            raise RuntimeError("operation_self_join")

    def _require_not_joining_any(self, requester: asyncio.Task[object] | None) -> None:
        self._affinity()
        if requester is not None and any(
            entry.task is requester
            or any(
                record.future is requester and not asyncio.Future.done(record.future)
                for record in entry.retained.values()
            )
            for entry in self._entries.values()
        ):
            raise RuntimeError("operation_self_join")

    def _require_closed_observation(
        self,
        authority: PrivacyAuthorityStore,
        observed: PrivacyAuthorityObservation,
    ) -> None:
        self._affinity()
        self._healthy()
        if self._authority is not authority:
            raise RuntimeError("operation_invalid_closed_issuer")
        _require_exact_closed_observation(authority, observed)

    def observe_closed(self, observed: PrivacyAuthorityObservation) -> ClosedOperationDrain:
        authority = self._authority
        if authority is None:
            self._affinity()
            self._healthy()
            raise RuntimeError("operation_bound_authority_required")
        self._require_closed_observation(authority, observed)
        copied = PrivacyAuthorityObservation(
            process_epoch=observed.process_epoch,
            closed=observed.closed,
            generation=observed.generation,
            raw_word=observed.raw_word,
        )
        return ClosedOperationDrain(_HANDLE_KEY, self, authority, copied)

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

    def _attachment_entry(self, attachments: OperationAttachments) -> _Entry:
        self._affinity()
        lease = attachments._lease
        entry = self._entries.get(id(lease))
        task = asyncio.current_task()
        if (
            entry is not None
            and entry.lease is lease
            and (
                attachments._scope_active is True
                or (
                    attachments is lease._attachments
                    and task is not None
                    and (
                        (entry.body_open and entry.task is task)
                        or any(
                            record.future is task and not asyncio.Future.done(record.future)
                            for record in entry.retained.values()
                        )
                    )
                )
            )
        ):
            return entry
        self.coverage_failed(code=CoverageFaultCode.ATTACHMENT_FAILED)
        raise RuntimeError("operation_attachment_owner")

    def _retain(
        self,
        attachments: OperationAttachments,
        future: asyncio.Future[object],
        *,
        completion: bool,
    ) -> CompletionTicket | None:
        entry = self._attachment_entry(attachments)
        try:
            valid = (
                isinstance(future, asyncio.Future)
                and asyncio.Future.get_loop(future) is self._loop
                and type(completion) is bool
            )
        except BaseException:
            valid = False
        if not valid:
            self.coverage_failed(code=CoverageFaultCode.ATTACHMENT_FAILED)
            raise TypeError("operation_bound_future_required")
        # Completion may be observable before its queued callback is dispatched.
        # Capacity counts live obligations, not that callback scheduling delay.
        for previous in tuple(entry.retained.values()):
            self._release_record(entry, previous)
        record = entry.retained.get(id(future))
        fresh = record is None
        if record is None:
            if len(entry.retained) >= self._max_retained_records:
                self.coverage_failed(code=CoverageFaultCode.RETAINED_CAPACITY)
                raise RuntimeError("operation_retained_capacity")
            record = _RetainedRecord(future)
            entry.retained[id(future)] = record
        elif record.future is not future:
            self.coverage_failed(code=CoverageFaultCode.ATTACHMENT_FAILED)
            raise RuntimeError("operation_attachment_identity")
        ticket = None
        if completion:
            if len(record.tickets) >= self._max_pending_completion_tickets:
                self.coverage_failed(code=CoverageFaultCode.RETAINED_CAPACITY)
                raise RuntimeError("operation_completion_ticket_capacity")
            ticket = CompletionTicket(_HANDLE_KEY, entry.lease, record)
            record.tickets[id(ticket)] = ticket
        if fresh:
            self._register_retained(entry, record)
        self._release_record(entry, record)
        if fresh or ticket is not None:
            self._notify()
        return ticket

    def _register_retained(self, entry: _Entry, record: _RetainedRecord) -> None:
        def retained_done(owner: asyncio.Future[object]) -> None:
            self._affinity()
            if (
                self._entries.get(id(entry.lease)) is not entry
                or entry.retained.get(id(record.future)) is not record
            ):
                return
            if owner is not record.future or not asyncio.Future.done(record.future):
                self.coverage_failed(code=CoverageFaultCode.ATTACHMENT_FAILED)
                return
            self._release_record(entry, record)

        record.callback = retained_done
        try:
            self._install_retained_callback(record.future, retained_done)
        except BaseException:
            self.coverage_failed(code=CoverageFaultCode.CALLBACK_REGISTRATION)
            raise RuntimeError("operation_callback_registration") from None

    @staticmethod
    def _install_retained_callback(
        future: asyncio.Future[object], callback: Callable[[asyncio.Future[object]], None]
    ) -> None:
        asyncio.Future.add_done_callback(future, callback)

    def _finish_ticket(
        self, ticket: CompletionTicket, process: Callable[[OperationAttachments], None]
    ) -> None:
        self._affinity()
        entry = self._entries.get(id(ticket._lease))
        record = ticket._record
        if (
            entry is None
            or entry.lease is not ticket._lease
            or entry.retained.get(id(record.future)) is not record
            or record.tickets.get(id(ticket)) is not ticket
            or ticket._started
            or not asyncio.Future.done(record.future)
        ):
            self.coverage_failed(code=CoverageFaultCode.COMPLETION_PROCESSING_FAILED)
            raise RuntimeError("operation_completion_ticket")
        ticket._started = True
        scoped = OperationAttachments(_HANDLE_KEY, entry.lease, scoped=True)
        try:
            # Validate runtime callback contracts even when an untyped caller lies.
            result = cast(Callable[[OperationAttachments], object], process)(scoped)
            if result is not None:
                raise RuntimeError("operation_completion_processor_must_return_none")
        except BaseException:
            self.coverage_failed(code=CoverageFaultCode.COMPLETION_PROCESSING_FAILED)
            raise
        finally:
            scoped._scope_active = False
        del record.tickets[id(ticket)]
        self._release_record(entry, record)
        self._notify()

    def _release_record(self, entry: _Entry, record: _RetainedRecord) -> None:
        if (
            entry.retained.get(id(record.future)) is record
            and asyncio.Future.done(record.future)
            and not record.tickets
        ):
            if record.callback is not None:
                asyncio.Future.remove_done_callback(record.future, record.callback)
                record.callback = None
            del entry.retained[id(record.future)]
            self._release_entry(entry)
            self._notify()

    def _release_entry(self, entry: _Entry) -> None:
        if (
            not entry.body_open
            and not entry.retained
            and self._entries.get(id(entry.lease)) is entry
        ):
            del self._entries[id(entry.lease)]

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
