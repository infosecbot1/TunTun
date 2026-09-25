"""Private search write capabilities; issued by the actual operation handoff."""

from __future__ import annotations

import asyncio
import weakref
from dataclasses import dataclass, fields
from datetime import UTC, datetime
from threading import Lock
from typing import TYPE_CHECKING, Literal, NoReturn, Protocol
from uuid import UUID, uuid4

from tuntun_core.services.search.status_lifecycle import SearchOperationKey, SearchOperationPhase
from tuntun_core.services.transactions.protocols import (
    AsyncUnitOfWorkProtocol,
    TransactionOutcome,
    TransactionOutcomeSource,
    UnitOfWorkProtocol,
)

if TYPE_CHECKING:
    from tuntun_core.adapters.sqlcipher.search_status_repository import LegacySearchRouteKey
    from tuntun_core.workflows.conversation import SearchCloseReason

_WriteEvent = Literal[
    "decision_entered",
    "first_pass_entered",
    "validation_entered",
    "active_phase_refresh",
    "close_requested",
    "no_web_decided",
    "failure_finalized",
    "interruption_finalized",
    "bind_reservation",
    "bind_route",
    "bind_receipt",
    "remove_route_source",
    "mark_cleanup_complete",
    "remove_profile_projection",
]
_Ack = Literal["committed", "rolled_back", "unresolved", "unclaimed"]


class _Clock(Protocol):
    def now(self) -> datetime: ...


class _AsyncOutcomeUoW(AsyncUnitOfWorkProtocol, TransactionOutcomeSource, Protocol):
    pass


@dataclass(frozen=True, slots=True)
class _SourceIds:
    reservation_id: UUID | None = None
    route_authorization_id: UUID | None = None
    receipt_id: UUID | None = None
    provider_call_id: UUID | None = None
    cost_ledger_id: UUID | None = None
    decision_audit_receipt_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class SearchStatusSourceFence:
    legacy_key: LegacySearchRouteKey | None
    operation_key: SearchOperationKey | None
    route_authorization_id: UUID
    index_revision: int
    current_revision: int | None


@dataclass(frozen=True, slots=True, init=False, eq=False, repr=False)
class SearchStatusStartPermit:
    _issuer_id: UUID
    _process_epoch: UUID
    _owner_nonce: UUID
    _household_id: UUID
    _operation_id: UUID
    _turn_id: UUID
    _context_session_id: UUID
    _admitted_at: datetime

    def __init__(self) -> None:
        raise TypeError("search_status_permit_opaque")


@dataclass(frozen=True, slots=True, init=False, eq=False, repr=False)
class SearchStatusMutationPermit:
    _issuer_id: UUID
    _process_epoch: UUID
    _owner_nonce: UUID
    _owner_kind: Literal["body", "cleanup", "finish", "lifecycle", "restart"]
    _key: SearchOperationKey | None
    _expected_revision: int
    _event: _WriteEvent
    _sources: _SourceIds
    _source_fence: SearchStatusSourceFence | None
    _turn_id: UUID | None
    _context_session_id: UUID | None
    _cause_generation: int | None
    _causes: frozenset[SearchCloseReason] | None
    _reservation_input: bytes | None
    _route_input: bytes | None
    _receipt_input: bytes | None

    def __init__(self) -> None:
        raise TypeError("search_status_permit_opaque")


_Permit = SearchStatusStartPermit | SearchStatusMutationPermit


def _reject() -> NoReturn:
    raise PermissionError("search_status_write_rejected")


def _uuid(value: object) -> None:
    if type(value) is not UUID or value.int == 0:
        raise ValueError("search_status_uuid")


def _mint[T: _Permit](kind: type[T], **values: object) -> T:
    permit = object.__new__(kind)
    for name, value in values.items():
        object.__setattr__(permit, name, value)
    return permit


@dataclass(slots=True)
class _StatusSlot:
    start: SearchStatusStartPermit | None
    body_task: asyncio.Task[object] | None
    retired: bool = False
    closing: bool = False
    cursor: _Cursor | None = None
    attempt: _Attempt | None = None
    acknowledged: _Permit | None = None
    acknowledgment: _Ack = "unclaimed"
    causes: frozenset[SearchCloseReason] = frozenset()
    cause_generation: int = 0
    acknowledged_cause_generation: int = 0
    finish_permit: SearchStatusMutationPermit | None = None
    finish_owner_ref: weakref.ReferenceType[asyncio.Task[object]] | None = None
    finish_attempted: bool = False


@dataclass(frozen=True, slots=True)
class _Candidate:
    effect: Literal["cursor", "removed"]
    key: SearchOperationKey | None
    revision: int | None
    phase: SearchOperationPhase | None
    validation_entered: bool | None
    cleanup_complete: bool | None
    sources: _SourceIds
    terminal_source_kind: Literal["receipt", "approved_audit"] | None
    terminal_source_id: UUID | None
    removed_source_fence: SearchStatusSourceFence | None
    removed_operation_key: SearchOperationKey | None
    removed_operation_revision: int | None


@dataclass(frozen=True, slots=True)
class _Cursor:
    key: SearchOperationKey
    revision: int
    phase: SearchOperationPhase
    validation_entered: bool
    cleanup_complete: bool
    sources: _SourceIds
    terminal_source_kind: Literal["receipt", "approved_audit"] | None
    terminal_source_id: UUID | None


@dataclass(slots=True)
class _Attempt:
    permit: _Permit
    settlement: asyncio.Future[None]
    original: _AsyncOutcomeUoW | None = None
    transaction_id: UUID | None = None
    claimed: bool = False
    revoked: bool = False
    candidate: _Candidate | None = None


def _sources(value: _SourceIds) -> None:
    if type(value) is not _SourceIds:
        raise TypeError("search_status_sources")
    for item in fields(value):
        identity = getattr(value, item.name)
        if identity is not None:
            _uuid(identity)


def _outcome(source: object) -> TransactionOutcome | None:
    if not isinstance(source, TransactionOutcomeSource):
        _reject()
    result = source.transaction_outcome
    if result is not None and type(result) is not TransactionOutcome:
        _reject()
    return result


_TERMINAL = frozenset({"answered", "rejected", "no_web", "interrupted", "failed"})
_ACTIVE = frozenset({"starting", "deciding", "reserved", "first_pass", "validating"})
_CAUSES = frozenset({"cancel", "privacy_shield", "restart", "session_end", "stop", "error"})


def _cause(reason: SearchCloseReason) -> None:
    if type(reason) is not str or reason not in _CAUSES:
        raise ValueError("search_close_reason")


def _attempt(permit: _Permit) -> _Attempt:
    return _Attempt(permit, asyncio.get_running_loop().create_future())


def _cleanup_event(slot: _StatusSlot, event: _WriteEvent, sources: _SourceIds) -> None:
    if type(event) is not str:
        raise TypeError("search_status_event")
    _sources(sources)
    cursor = slot.cursor
    if cursor is None or cursor.cleanup_complete or not slot.closing:
        _reject()
    assert cursor is not None
    if event == "close_requested":
        valid = sources == cursor.sources
    elif event in {"failure_finalized", "interruption_finalized"}:
        selected = "interruption_finalized" if slot.causes - {"error"} else "failure_finalized"
        previous = cursor.sources
        valid = (
            event == selected
            and cursor.phase == "closing"
            and previous.receipt_id is None
            and sources.decision_audit_receipt_id is not None
            and sources
            == _SourceIds(
                previous.reservation_id,
                previous.route_authorization_id,
                None,
                previous.provider_call_id,
                previous.cost_ledger_id,
                sources.decision_audit_receipt_id,
            )
        )
    else:
        valid = False
    if not valid:
        _reject()


def _body_event(cursor: _Cursor, event: _WriteEvent, sources: _SourceIds) -> None:
    if type(event) is not str:
        raise TypeError("search_status_event")
    _sources(sources)
    if cursor.cleanup_complete or cursor.phase not in _ACTIVE:
        _reject()
    previous = cursor.sources
    if event == "decision_entered":
        valid = cursor.phase == "starting" and sources == _SourceIds()
    elif event == "bind_reservation":
        valid = (
            cursor.phase == "deciding"
            and previous.reservation_id is None
            and sources.reservation_id is not None
            and sources == _SourceIds(reservation_id=sources.reservation_id)
        )
    elif event == "bind_route":
        valid = (
            cursor.phase == "reserved"
            and previous.route_authorization_id is None
            and sources.route_authorization_id is not None
            and sources
            == _SourceIds(
                reservation_id=previous.reservation_id,
                route_authorization_id=sources.route_authorization_id,
            )
        )
    elif event == "first_pass_entered":
        valid = (
            cursor.phase == "reserved"
            and previous.route_authorization_id is not None
            and sources == previous
        )
    elif event == "validation_entered":
        valid = (
            cursor.phase == "first_pass"
            and sources.provider_call_id is not None
            and sources.cost_ledger_id is not None
            and sources
            == _SourceIds(
                reservation_id=previous.reservation_id,
                route_authorization_id=previous.route_authorization_id,
                provider_call_id=sources.provider_call_id,
                cost_ledger_id=sources.cost_ledger_id,
            )
        )
    elif event == "bind_receipt":
        valid = (
            cursor.phase == "validating"
            and sources.receipt_id is not None
            and sources
            == _SourceIds(
                reservation_id=previous.reservation_id,
                route_authorization_id=previous.route_authorization_id,
                receipt_id=sources.receipt_id,
                provider_call_id=previous.provider_call_id,
                cost_ledger_id=previous.cost_ledger_id,
            )
        )
    elif event == "active_phase_refresh":
        valid = sources == previous
    else:
        # Audit-dependent terminal events and lifecycle/restart owners are not composed yet.
        valid = False
    if not valid:
        _reject()


def _candidate_values(value: _Candidate) -> None:
    if type(value) is not _Candidate:
        raise TypeError("search_status_candidate")
    _sources(value.sources)
    if (
        type(value.effect) is not str
        or value.effect != "cursor"
        or type(value.key) is not SearchOperationKey
        or type(value.revision) is not int
        or value.revision < 0
        or type(value.phase) is not str
        or value.phase not in _ACTIVE | _TERMINAL | {"closing"}
        or type(value.validation_entered) is not bool
        or type(value.cleanup_complete) is not bool
        or value.removed_source_fence is not None
        or value.removed_operation_key is not None
        or value.removed_operation_revision is not None
    ):
        _reject()
    assert value.key is not None
    _uuid(value.key.household_id)
    _uuid(value.key.operation_id)
    if type(value.key.admission_sequence) is not int or value.key.admission_sequence < 1:
        _reject()
    if value.terminal_source_kind is not None and (
        type(value.terminal_source_kind) is not str
        or value.terminal_source_kind not in {"receipt", "approved_audit"}
    ):
        _reject()
    if value.terminal_source_id is not None:
        _uuid(value.terminal_source_id)
    if (value.terminal_source_kind is None) != (value.terminal_source_id is None):
        _reject()


def _candidate(slot: _StatusSlot, permit: _Permit, value: _Candidate) -> None:
    assert value.key is not None
    if type(permit) is SearchStatusStartPermit:
        if (
            value.key.household_id != permit._household_id
            or value.key.operation_id != permit._operation_id
            or value.revision != 0
            or value.phase != "starting"
            or value.validation_entered
            or value.cleanup_complete
            or value.sources != _SourceIds()
            or value.terminal_source_kind is not None
            or value.terminal_source_id is not None
        ):
            _reject()
        return
    assert isinstance(permit, SearchStatusMutationPermit)
    cursor = slot.cursor
    assert cursor is not None
    if (
        value.key != permit._key
        or value.revision != permit._expected_revision + 1
        or value.sources != permit._sources
    ):
        _reject()
    phases: dict[_WriteEvent, set[SearchOperationPhase]] = {
        "decision_entered": {"deciding"},
        "bind_reservation": {"deciding", "reserved"},
        "bind_route": {"reserved"},
        "first_pass_entered": {"first_pass"},
        "validation_entered": {"validating"},
        "bind_receipt": {"answered", "rejected"},
        "active_phase_refresh": {cursor.phase},
        "close_requested": {cursor.phase if cursor.phase in _TERMINAL else "closing"},
        "mark_cleanup_complete": {cursor.phase},
        "failure_finalized": {"failed"},
        "interruption_finalized": {"interrupted"},
    }
    if value.phase not in phases.get(permit._event, set()):
        _reject()
    expected_validation = (
        True
        if permit._event in {"validation_entered", "bind_receipt"}
        else cursor.validation_entered
    )
    if value.validation_entered != expected_validation or value.cleanup_complete != (
        permit._event == "mark_cleanup_complete"
    ):
        _reject()
    if permit._event == "bind_receipt":
        if (
            value.terminal_source_kind != "receipt"
            or value.terminal_source_id != value.sources.receipt_id
        ):
            _reject()
    elif permit._event in {"failure_finalized", "interruption_finalized"}:
        if (
            value.terminal_source_kind != "approved_audit"
            or value.terminal_source_id != value.sources.decision_audit_receipt_id
        ):
            _reject()
    elif (
        value.terminal_source_kind != cursor.terminal_source_kind
        or value.terminal_source_id != cursor.terminal_source_id
    ):
        _reject()


class _WorkerFacet:
    __slots__ = ("__bridge",)

    def __init__(self, bridge: _SearchStatusBridge) -> None:
        self.__bridge = bridge

    def claim(self, permit: _Permit, transaction: UnitOfWorkProtocol) -> None:
        self.__bridge._worker(permit, transaction, claiming=True)

    def require_claim(self, permit: _Permit, transaction: UnitOfWorkProtocol) -> None:
        self.__bridge._worker(permit, transaction, claiming=False)

    def _record_candidate(
        self, permit: _Permit, transaction: UnitOfWorkProtocol, *, candidate: _Candidate
    ) -> None:
        self.__bridge._worker(permit, transaction, claiming=False, candidate=candidate)


class _SearchStatusBridge:
    def __init__(self, *, process_epoch: UUID, clock: _Clock) -> None:
        _uuid(process_epoch)
        self.process_epoch = process_epoch
        self.clock = clock
        self._issuer = uuid4()
        self._lock = Lock()
        self._slot: _StatusSlot | None = None
        self._facet = _WorkerFacet(self)

    def _begin(
        self, household: UUID, turn: UUID, session: UUID | None, owner: asyncio.Task[object] | None
    ) -> _StatusSlot:
        for value in (household, turn, session):
            _uuid(value)
        if owner is None:
            _reject()
        now = self.clock.now()
        if type(now) is not datetime or now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("search_status_admitted_at")
        start = _mint(
            SearchStatusStartPermit,
            _issuer_id=self._issuer,
            _process_epoch=self.process_epoch,
            _owner_nonce=uuid4(),
            _household_id=household,
            _operation_id=uuid4(),
            _turn_id=turn,
            _context_session_id=session,
            _admitted_at=now.astimezone(UTC),
        )
        slot = _StatusSlot(start, owner)
        slot.attempt = _attempt(start)
        with self._lock:
            if self._slot is not None and not self._slot.retired:
                _reject()
            self._slot = slot
        return slot

    def _body(self, slot: _StatusSlot, owner: asyncio.Task[object] | None) -> None:
        with self._lock:
            if (
                self._slot is not slot
                or slot.retired
                or owner is None
                or slot.body_task is not owner
            ):
                _reject()

    def _worker_facet(self) -> _WorkerFacet:
        return self._facet

    def _committed_start(
        self, slot: _StatusSlot, permit: SearchStatusStartPermit
    ) -> tuple[UUID, UUID, UUID, UUID, datetime, SearchOperationKey]:
        with self._lock:
            self._current(slot)
            cursor = slot.cursor
            if (
                type(permit) is not SearchStatusStartPermit
                or slot.start is not permit
                or slot.closing
                or slot.attempt is not None
                or cursor is None
                or cursor.key.household_id != permit._household_id
                or cursor.key.operation_id != permit._operation_id
            ):
                _reject()
            assert cursor is not None
            # Only a committed original start installs the first cursor. Later
            # acknowledged mutations preserve its key, not its last-ack identity.
            return (
                permit._household_id,
                permit._operation_id,
                permit._turn_id,
                permit._context_session_id,
                permit._admitted_at,
                cursor.key,
            )

    def _current(self, slot: _StatusSlot) -> None:
        if self._slot is not slot or slot.retired:
            _reject()

    def _mutation(
        self, slot: _StatusSlot, *, event: _WriteEvent, sources: _SourceIds
    ) -> SearchStatusMutationPermit:
        if event in {"bind_reservation", "bind_route", "bind_receipt"}:
            _reject()
        return self._body_mutation(slot, event=event, sources=sources, reservation_input=None)

    def _reservation(
        self, slot: _StatusSlot, *, reservation_id: UUID, prepared_input: bytes
    ) -> SearchStatusMutationPermit:
        # Validate the primitive envelope outside the lock; finance owns its decoding.
        if type(prepared_input) is not bytes:
            raise TypeError("search_status_reservation_input")
        if not 1 <= len(prepared_input) <= 1_048_576:
            raise ValueError("search_status_reservation_input")
        _uuid(reservation_id)
        return self._body_mutation(
            slot,
            event="bind_reservation",
            sources=_SourceIds(reservation_id=reservation_id),
            reservation_input=prepared_input,
        )

    def _body_mutation(
        self,
        slot: _StatusSlot,
        *,
        event: _WriteEvent,
        sources: _SourceIds,
        reservation_input: bytes | None,
        route_input: bytes | None = None,
        receipt_input: bytes | None = None,
    ) -> SearchStatusMutationPermit:
        settlement = asyncio.get_running_loop().create_future()
        with self._lock:
            self._current(slot)
            if (
                slot.closing
                or slot.cursor is None
                or slot.attempt is not None
                or slot.acknowledgment == "rolled_back"
            ):
                _reject()
            _body_event(slot.cursor, event, sources)
            permit = self._mutation_value(
                slot, "body", event, sources, reservation_input, route_input, receipt_input
            )
            if type(
                slot.acknowledged
            ) is SearchStatusMutationPermit and slot.acknowledged._event in {
                "bind_route",
                "bind_receipt",
            }:
                slot.acknowledged = None
                slot.acknowledgment = "unclaimed"
            slot.attempt = _Attempt(permit, settlement)
            return permit

    def _route(
        self,
        slot: _StatusSlot,
        *,
        route_authorization_id: UUID,
        budget_reservation_id: UUID,
        route_input: bytes,
    ) -> SearchStatusMutationPermit:
        if type(route_input) is not bytes:
            raise TypeError("search_status_route_input")
        if not 1 <= len(route_input) <= 65_536:
            raise ValueError("search_status_route_input")
        _uuid(route_authorization_id)
        _uuid(budget_reservation_id)
        return self._body_mutation(
            slot,
            event="bind_route",
            sources=_SourceIds(
                reservation_id=budget_reservation_id, route_authorization_id=route_authorization_id
            ),
            reservation_input=None,
            route_input=route_input,
        )

    def _route_attempt(
        self, slot: _StatusSlot
    ) -> tuple[SearchStatusMutationPermit, Literal["rolled_back", "committed"]]:
        with self._lock:
            self._current(slot)
            permit, cursor, outcome = slot.acknowledged, slot.cursor, slot.acknowledgment
            if (
                slot.closing
                or slot.finish_attempted
                or slot.attempt is not None
                or type(permit) is not SearchStatusMutationPermit
                or permit._event != "bind_route"
                or permit._route_input is None
                or permit._owner_kind != "body"
                or cursor is None
                or cursor.cleanup_complete
                or cursor.validation_entered
                or cursor.key != permit._key
                or cursor.phase != "reserved"
                or outcome not in {"rolled_back", "committed"}
            ):
                _reject()
            assert type(permit) is SearchStatusMutationPermit and cursor is not None
            if outcome == "rolled_back":
                if cursor.revision != permit._expected_revision or cursor.sources != _SourceIds(
                    reservation_id=permit._sources.reservation_id
                ):
                    _reject()
                return permit, "rolled_back"
            if (
                cursor.revision != permit._expected_revision + 1
                or cursor.sources != permit._sources
            ):
                _reject()
            return permit, "committed"

    def _receipt(
        self, slot: _StatusSlot, *, sources: _SourceIds, receipt_input: bytes
    ) -> SearchStatusMutationPermit:
        if type(receipt_input) is not bytes:
            raise TypeError("search_status_receipt_input")
        if not 1 <= len(receipt_input) <= 1_048_576:
            raise ValueError("search_status_receipt_input")
        return self._body_mutation(
            slot,
            event="bind_receipt",
            sources=sources,
            reservation_input=None,
            receipt_input=receipt_input,
        )

    def _receipt_attempt(
        self, slot: _StatusSlot
    ) -> tuple[SearchStatusMutationPermit, Literal["rolled_back", "committed"]]:
        with self._lock:
            self._current(slot)
            permit, cursor, outcome = slot.acknowledged, slot.cursor, slot.acknowledgment
            if (
                slot.closing
                or slot.finish_attempted
                or slot.attempt is not None
                or type(permit) is not SearchStatusMutationPermit
                or permit._event != "bind_receipt"
                or permit._receipt_input is None
                or permit._owner_kind != "body"
                or cursor is None
                or cursor.cleanup_complete
                or not cursor.validation_entered
                or cursor.key != permit._key
                or outcome not in {"rolled_back", "committed"}
            ):
                _reject()
            assert type(permit) is SearchStatusMutationPermit and cursor is not None
            if outcome == "rolled_back":
                previous = _SourceIds(
                    reservation_id=permit._sources.reservation_id,
                    route_authorization_id=permit._sources.route_authorization_id,
                    provider_call_id=permit._sources.provider_call_id,
                    cost_ledger_id=permit._sources.cost_ledger_id,
                )
                if (
                    cursor.phase != "validating"
                    or cursor.revision != permit._expected_revision
                    or cursor.sources != previous
                    or cursor.terminal_source_kind is not None
                ):
                    _reject()
                return permit, "rolled_back"
            if (
                cursor.phase not in {"answered", "rejected"}
                or cursor.revision != permit._expected_revision + 1
                or cursor.sources != permit._sources
                or cursor.terminal_source_kind != "receipt"
                or cursor.terminal_source_id != permit._sources.receipt_id
            ):
                _reject()
            return permit, "committed"

    def _reservation_attempt(
        self, slot: _StatusSlot
    ) -> tuple[SearchStatusMutationPermit, Literal["rolled_back", "committed"]]:
        with self._lock:
            self._current(slot)
            permit, cursor, outcome = slot.acknowledged, slot.cursor, slot.acknowledgment
            if (
                slot.closing
                or slot.finish_attempted
                or slot.attempt is not None
                or type(permit) is not SearchStatusMutationPermit
                or permit._event != "bind_reservation"
                or permit._reservation_input is None
                or permit._owner_kind != "body"
                or cursor is None
                or cursor.cleanup_complete
                or cursor.validation_entered
                or cursor.key != permit._key
                or outcome not in {"rolled_back", "committed"}
            ):
                _reject()
            assert type(permit) is SearchStatusMutationPermit and cursor is not None
            if outcome == "rolled_back":
                if (
                    cursor.revision != permit._expected_revision
                    or cursor.phase != "deciding"
                    or cursor.sources != _SourceIds()
                ):
                    _reject()
                return permit, "rolled_back"
            if (
                cursor.revision != permit._expected_revision + 1
                or cursor.phase not in {"deciding", "reserved"}
                or cursor.sources != permit._sources
            ):
                _reject()
            return permit, "committed"

    def _cleanup_mutation(
        self, slot: _StatusSlot, *, event: _WriteEvent, sources: _SourceIds
    ) -> SearchStatusMutationPermit:
        settlement = asyncio.get_running_loop().create_future()
        with self._lock:
            self._current(slot)
            if slot.attempt is not None or slot.finish_attempted:
                _reject()
            _cleanup_event(slot, event, sources)
            permit = self._mutation_value(slot, "cleanup", event, sources)
            if type(
                slot.acknowledged
            ) is SearchStatusMutationPermit and slot.acknowledged._event in {
                "bind_route",
                "bind_receipt",
            }:
                slot.acknowledged = None
                slot.acknowledgment = "unclaimed"
            slot.attempt = _Attempt(permit, settlement)
            return permit

    def _mutation_value(
        self,
        slot: _StatusSlot,
        kind: Literal["body", "cleanup", "finish"],
        event: _WriteEvent,
        sources: _SourceIds,
        reservation_input: bytes | None = None,
        route_input: bytes | None = None,
        receipt_input: bytes | None = None,
    ) -> SearchStatusMutationPermit:
        assert slot.cursor is not None and slot.start is not None
        return _mint(
            SearchStatusMutationPermit,
            _issuer_id=self._issuer,
            _process_epoch=self.process_epoch,
            _owner_nonce=slot.start._owner_nonce,
            _owner_kind=kind,
            _key=slot.cursor.key,
            _expected_revision=slot.cursor.revision,
            _event=event,
            _sources=sources,
            _source_fence=None,
            _turn_id=slot.start._turn_id,
            _context_session_id=slot.start._context_session_id,
            _cause_generation=slot.cause_generation if kind == "cleanup" else None,
            _causes=slot.causes if kind == "cleanup" else None,
            _reservation_input=reservation_input,
            _route_input=route_input,
            _receipt_input=receipt_input,
        )

    def _bind(self, slot: _StatusSlot, permit: _Permit, original: _AsyncOutcomeUoW) -> None:
        if not isinstance(original, AsyncUnitOfWorkProtocol):
            _reject()
        outcome = _outcome(original)
        if outcome is None or outcome.state != "active" or outcome.exit_complete:
            _reject()
        with self._lock:
            self._current(slot)
            attempt = slot.attempt
            if (
                attempt is None
                or attempt.permit is not permit
                or attempt.revoked
                or attempt.original is not None
            ):
                _reject()
            attempt.original = original
            attempt.transaction_id = outcome.transaction_id

    def _worker(
        self,
        permit: _Permit,
        transaction: UnitOfWorkProtocol,
        *,
        claiming: bool,
        candidate: _Candidate | None = None,
    ) -> None:
        # No worker handle is retained. Accessors are always read outside the slot lock.
        if candidate is not None:
            _candidate_values(candidate)
        outcome = _outcome(transaction)
        if outcome is None or outcome.state != "active" or outcome.exit_complete:
            _reject()
        with self._lock:
            slot = self._slot
            if slot is None or slot.retired:
                _reject()
            assert slot is not None
            attempt = slot.attempt
            if (
                attempt is None
                or attempt.permit is not permit
                or attempt.original is None
                or attempt.transaction_id != outcome.transaction_id
                or attempt.revoked
            ):
                _reject()
            assert attempt is not None
            if claiming:
                if attempt.claimed:
                    _reject()
                if type(permit) is SearchStatusMutationPermit and permit._owner_kind == "cleanup":
                    if (
                        permit._cause_generation != slot.cause_generation
                        or permit._causes != slot.causes
                    ):
                        _reject()
                    _cleanup_event(slot, permit._event, permit._sources)
                attempt.claimed = True
            elif not attempt.claimed:
                _reject()
            if candidate is not None:
                if attempt.candidate is not None:
                    _reject()
                _candidate(slot, permit, candidate)
                attempt.candidate = candidate

    def _ack(self, slot: _StatusSlot, permit: _Permit) -> _Ack:
        with self._lock:
            self._current(slot)
            attempt = slot.attempt
            if attempt is None:
                if slot.acknowledged is permit:
                    return slot.acknowledgment
                _reject()
            assert attempt is not None
            if attempt.permit is not permit:
                _reject()
            original = attempt.original
            if original is None:
                return "unclaimed"
        outcome = _outcome(original)
        result: _Ack = "unresolved"
        with self._lock:
            self._current(slot)
            if slot.attempt is not attempt or attempt.original is not original:
                _reject()
            if (
                outcome is not None
                and outcome.transaction_id == attempt.transaction_id
                and outcome.exit_complete
            ):
                if outcome.state == "rolled_back":
                    result = "rolled_back"
                elif (
                    outcome.state == "committed"
                    and attempt.claimed
                    and attempt.candidate is not None
                ):
                    candidate = attempt.candidate
                    assert (
                        candidate.key is not None
                        and candidate.revision is not None
                        and candidate.phase is not None
                    )
                    assert (
                        candidate.validation_entered is not None
                        and candidate.cleanup_complete is not None
                    )
                    slot.cursor = _Cursor(
                        candidate.key,
                        candidate.revision,
                        candidate.phase,
                        candidate.validation_entered,
                        candidate.cleanup_complete,
                        candidate.sources,
                        candidate.terminal_source_kind,
                        candidate.terminal_source_id,
                    )
                    result = "committed"
                    if type(permit) is SearchStatusMutationPermit:
                        if permit._owner_kind == "cleanup":
                            assert permit._cause_generation is not None
                            slot.acknowledged_cause_generation = permit._cause_generation
                        elif permit is slot.finish_permit:
                            slot.finish_owner_ref = None
                            slot.retired = True
                if result != "unresolved":
                    slot.acknowledged = permit
                    slot.acknowledgment = result
                    slot.attempt = None
                    attempt.original = None
                    attempt.candidate = None
                    if slot.retired:
                        slot.start = None
                        slot.cursor = None
                        slot.finish_permit = None
                        slot.acknowledged = None
                        slot.causes = frozenset()
        # Only loop-side original ownership touches the settlement signal.
        if (
            result != "unresolved" or (outcome is not None and outcome.state != "active")
        ) and not attempt.settlement.done():
            attempt.settlement.set_result(None)
        return result

    def _retry(self, slot: _StatusSlot, permit: _Permit) -> None:
        settlement = asyncio.get_running_loop().create_future()
        with self._lock:
            self._current(slot)
            finishing = permit is slot.finish_permit and slot.finish_attempted
            if (
                (slot.closing and not finishing)
                or slot.attempt is not None
                or slot.acknowledged is not permit
                or slot.acknowledgment != "rolled_back"
            ):
                _reject()
            if type(permit) is SearchStatusMutationPermit:
                if (
                    slot.cursor is None
                    or slot.cursor.key != permit._key
                    or slot.cursor.revision != permit._expected_revision
                ):
                    _reject()
            elif slot.cursor is not None:
                _reject()
            slot.attempt = _Attempt(permit, settlement)

    def _close(self, slot: _StatusSlot, reason: SearchCloseReason, *, new_scope: bool) -> None:
        _cause(reason)
        with self._lock:
            self._current(slot)
            changed = reason not in slot.causes or new_scope
            slot.causes = slot.causes | {reason}
            if changed:
                slot.cause_generation += 1
            slot.closing = True
            attempt = slot.attempt
            if attempt is not None and not attempt.claimed:
                permit = attempt.permit
                if (
                    isinstance(permit, SearchStatusStartPermit)
                    or permit._owner_kind == "body"
                    or changed
                ):
                    attempt.revoked = True
                    if attempt.original is None:
                        slot.attempt = None

    def _before_suspend(self, slot: _StatusSlot) -> None:
        with self._lock:
            self._current(slot)
            if (
                slot.cursor is None
                or slot.acknowledgment == "rolled_back"
                or (slot.attempt is not None and slot.attempt.original is not None)
            ):
                _reject()

    def _suspend(self, slot: _StatusSlot) -> None:
        with self._lock:
            self._current(slot)
            if slot.attempt is not None and slot.attempt.original is None:
                slot.attempt.revoked = True
                slot.attempt = None
            slot.body_task = None

    def _resume(self, slot: _StatusSlot, owner: asyncio.Task[object] | None) -> None:
        with self._lock:
            self._current(slot)
            if owner is None or slot.body_task is not None or slot.closing:
                _reject()
            slot.body_task = owner

    def _pending(self, slot: _StatusSlot) -> asyncio.Future[None] | None:
        with self._lock:
            self._current(slot)
            attempt = slot.attempt
            return None if attempt is None or attempt.original is None else attempt.settlement

    def _finish_owner(
        self, slot: _StatusSlot, permit: _Permit, owner: asyncio.Task[object] | None
    ) -> None:
        with self._lock:
            self._current(slot)
            if (
                permit is not slot.finish_permit
                or owner is None
                or slot.finish_owner_ref is None
                or slot.finish_owner_ref() is not owner
            ):
                _reject()

    def _prepare_finish(self, slot: _StatusSlot) -> bool:
        with self._lock:
            self._current(slot)
            if slot.finish_attempted:
                return False
            slot.finish_attempted = True
            if slot.attempt is not None:
                if slot.attempt.original is not None:
                    return False
                slot.attempt.revoked = True
                slot.attempt = None
            if (
                type(slot.acknowledged) is SearchStatusMutationPermit
                and slot.acknowledged._event == "bind_receipt"
            ):
                slot.acknowledged = None
                slot.acknowledgment = "unclaimed"
            cursor = slot.cursor
            return (
                cursor is not None
                and cursor.phase in _TERMINAL
                and not cursor.cleanup_complete
                and cursor.terminal_source_kind in {"receipt", "approved_audit"}
                and cursor.terminal_source_id is not None
                and slot.cause_generation == slot.acknowledged_cause_generation
            )

    def _released(
        self, slot: _StatusSlot, owner: asyncio.Task[object] | None, *, successful: bool
    ) -> SearchStatusMutationPermit | None:
        settlement = asyncio.get_running_loop().create_future()
        with self._lock:
            self._current(slot)
            slot.body_task = None
            if not successful or owner is None:
                return None
            assert slot.cursor is not None
            permit = self._mutation_value(
                slot, "finish", "mark_cleanup_complete", slot.cursor.sources
            )
            slot.finish_permit = permit
            slot.finish_owner_ref = weakref.ref(owner)
            slot.attempt = _Attempt(permit, settlement)
            return permit
