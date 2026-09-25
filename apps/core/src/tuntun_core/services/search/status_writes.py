"""Private search write capabilities; issued by the actual operation handoff."""

from __future__ import annotations

import asyncio
import hashlib
import weakref
from dataclasses import dataclass, fields
from datetime import UTC, datetime
from threading import Lock
from typing import TYPE_CHECKING, Literal, NoReturn, Protocol, cast
from uuid import UUID, uuid4

from tuntun_core.services.personalized_turn_context import ProviderTurnContext
from tuntun_core.services.search.status_lifecycle import SearchOperationKey, SearchOperationPhase
from tuntun_core.services.search.subject_binding import (
    SearchProcessBindingPort,
    SearchSubjectCapture,
    SearchSubjectSnapshot,
)
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import (
    AsyncUnitOfWorkProtocol,
    AsyncUnitOfWorkReleaseSource,
    TransactionOutcome,
    TransactionOutcomeSource,
    UnitOfWorkProtocol,
)

if TYPE_CHECKING:
    from tuntun_core.services.search.status_lifecycle import LegacySearchRouteKey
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


_RECEIPT_WITNESS_DOMAIN = b"tuntun.search.receipt.live-equality.v1\x00"


def _receipt_fingerprint(canonical_receipt: bytes) -> bytes:
    if type(canonical_receipt) is not bytes or not 1 <= len(canonical_receipt) <= 32_768:
        raise ValueError("search_status_receipt_bytes")
    return hashlib.sha256(_RECEIPT_WITNESS_DOMAIN + canonical_receipt).digest()


@dataclass(frozen=True, slots=True)
class _ReceiptWitness:
    issuer_id: UUID
    process_epoch: UUID
    owner_nonce: UUID
    key: SearchOperationKey
    turn_id: UUID
    context_session_id: UUID
    binding_revision: int
    sources: _SourceIds
    phase: Literal["answered", "rejected"]
    fingerprint: bytes


@dataclass(frozen=True, slots=True)
class _CompletedReceiptWitness:
    receipt: _ReceiptWitness
    cursor: _Cursor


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
    _subject: SearchSubjectSnapshot | None
    _predecessor: _CompletedReceiptWitness | None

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


class _CleanupCloseSuperseded(PermissionError):
    """An authentic unclaimed close selection lost to a newer actual cause."""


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
class _SubjectPreparation:
    capture: SearchSubjectCapture
    household_id: UUID
    turn_id: UUID
    context_session_id: UUID
    subject: SearchSubjectSnapshot | None = None
    context: ProviderTurnContext | None = None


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
    route_removal: _RouteRemovalAttempt | None = None
    route_removal_ack: tuple[_RouteRemovalToken, _RouteRemovalAck] | None = None
    receipt_witness: _ReceiptWitness | None = None
    completed_predecessor: _CompletedReceiptWitness | None = None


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
    receipt_witness: _ReceiptWitness | None = None


_MAX_SQL_INT = (1 << 63) - 1
type _UuidBytes = bytes
type _StoredUtc = str
type _RouteRemovalSources = tuple[
    _UuidBytes | None,
    _UuidBytes | None,
    _UuidBytes | None,
    _UuidBytes | None,
    _UuidBytes | None,
    _UuidBytes | None,
]
type _RouteRemovalCursor = tuple[
    _UuidBytes,
    _UuidBytes,
    int,
    int,
    str,
    bool,
    bool,
    _RouteRemovalSources,
    str | None,
    _UuidBytes | None,
]
type _RouteRemovalScope = tuple[
    _UuidBytes,
    _UuidBytes,
    int | None,
    _UuidBytes,
    _UuidBytes,
    _StoredUtc,
    _RouteRemovalCursor | None,
]
type _RouteCanonical = tuple[str, bytes, int, _StoredUtc]
type _RouteIndex12 = tuple[
    bytes,
    bytes,
    bytes,
    bytes,
    str,
    bytes | None,
    str,
    bytes | None,
    int | None,
    int,
    str | None,
    int | None,
]
type _RouteHousehold4 = tuple[bytes, int, bytes | None, int | None]
type _RouteCurrent15 = tuple[
    bytes,
    bytes,
    int,
    bytes,
    bytes | None,
    int,
    str,
    int,
    int,
    str,
    str,
    bytes | None,
    bytes | None,
    bytes | None,
    bytes | None,
]
type _RouteBudget13 = tuple[
    str,
    str,
    str,
    str,
    str,
    str,
    str,
    str,
    int,
    str,
    int | None,
    str | None,
    str | None,
]
type _RouteMarker6 = tuple[str, str, str, str, str, str]
type _RouteCall19 = tuple[
    str,
    str,
    str,
    str,
    str,
    str,
    str,
    str,
    str | None,
    str,
    str,
    str,
    str,
    int,
    str,
    str | None,
    str | None,
    str | None,
    str | None,
]
type _RouteAccounting12 = tuple[
    bytes,
    bytes | None,
    bytes | None,
    str,
    str,
    str,
    str | None,
    str,
    str | None,
    str | None,
    int,
    int | None,
]
type _RouteReceipt8 = tuple[bytes, bytes, bytes, bytes, bytes, bytes, str, str]
type _RouteReceiptProof = tuple[str, bytes, int, str, _RouteReceipt8]
type _RouteCost20 = tuple[
    str,
    str,
    str,
    int,
    int,
    str,
    str | None,
    str | None,
    str | None,
    str | None,
    str,
    str,
    int,
    int,
    int,
    str,
    str,
    str,
    str,
    str,
]
type _RoutePreservedProof = tuple[_RouteReceiptProof | None, _RouteCost20 | None]
type _RouteTarget = tuple[
    _RouteCanonical,
    _RouteIndex12,
    _RouteHousehold4,
    _RouteCurrent15,
    _RouteBudget13,
    tuple[_RouteMarker6, ...],
    tuple[_RouteCall19, ...],
    _RouteAccounting12,
    _RoutePreservedProof,
    str,
    bytes,
    bytes | None,
    bool,
]
type _RouteRemovalCapture = tuple[
    Literal["empty", "unsent", "preserved"],
    _RouteRemovalScope,
    tuple[_RouteCanonical, ...],
    tuple[_RouteIndex12, ...],
    _RouteHousehold4 | None,
    _RouteCurrent15 | None,
    _RouteTarget | None,
]
type _RouteRemovalAck = Literal[
    "committed",
    "checked_empty",
    "rolled_back",
    "not_started",
    "no_transaction",
    "unresolved",
]


class _RouteOriginalUoW(_AsyncOutcomeUoW, AsyncUnitOfWorkReleaseSource, Protocol):
    async def aclose(self) -> None: ...


@dataclass(frozen=True, slots=True, init=False, eq=False, repr=False)
class _RouteRemovalToken:
    _issuer_id: UUID
    _process_epoch: UUID
    _owner_nonce: UUID
    _attempt_nonce: UUID
    _scope: _RouteRemovalScope

    def __init__(self) -> None:
        raise TypeError("search_status_preparation_opaque")


@dataclass(slots=True)
class _RouteRemovalAttempt:
    token: _RouteRemovalToken
    owner_ref: weakref.ReferenceType[asyncio.Task[object]]
    settlement: asyncio.Future[None]
    start: SearchStatusStartPermit
    cursor: _Cursor | None
    scope: _RouteRemovalScope
    original: _RouteOriginalUoW | None = None
    entry_settled: bool = False
    bound: bool = False
    transaction_id: UUID | None = None
    capture_started: bool = False
    capture_stored: bool = False
    capture: _RouteRemovalCapture | None = None
    sealed: bool = False
    ownership: SearchStatusMutationPermit | None = None
    source_fence: SearchStatusSourceFence | None = None
    expected_sources: _SourceIds | None = None
    claimed: bool = False
    candidate: _Candidate | Literal["preserved_sent"] | None = None

    @property
    def owner(self) -> asyncio.Task[object] | None:
        return self.owner_ref()


def _rr_tuple(value: object, size: int) -> tuple[object, ...]:
    if type(value) is not tuple or len(value) != size:
        _reject()
    return cast(tuple[object, ...], value)


def _rr_leaf(value: object, kind: str) -> None:
    if kind.isupper() and value is None:
        return
    kind = kind.lower()
    if kind == "u":
        valid = type(value) is bytes and len(value) == 16 and value != bytes(16)
    elif kind == "i":
        valid = type(value) is int and 0 <= value <= _MAX_SQL_INT
    elif kind == "b":
        valid = type(value) is bool
    elif kind == "s":
        valid = type(value) is str and len(value) <= 65_536
    elif kind == "x":
        valid = type(value) is bytes and 1 <= len(value) <= 65_536
    elif kind == "t":
        valid = type(value) is str and len(value) == 27
        if valid:
            try:
                valid = utc_storage(parse_utc_storage(cast(str, value))) == value
            except (TypeError, ValueError):
                valid = False
    else:
        raise AssertionError("closed route removal schema")
    if not valid:
        _reject()


def _rr_row(value: object, schema: str) -> tuple[object, ...]:
    row = _rr_tuple(value, len(schema))
    for item, kind in zip(row, schema, strict=True):
        _rr_leaf(item, kind)
    return row


def _rr_inventory(value: object, schema: str) -> None:
    if type(value) is not tuple or len(value) > 1:
        _reject()
    for row in value:
        _rr_row(row, schema)


def _rr_scope_values(value: object) -> None:
    scope = _rr_tuple(value, 7)
    for item, kind in zip(scope[:6], "uuIuut", strict=True):
        _rr_leaf(item, kind)
    cursor = scope[6]
    if cursor is None:
        if scope[2] is not None:
            _reject()
        return
    cursor = _rr_tuple(cursor, 10)
    for item, kind in zip(cursor[:7], "uuiisbb", strict=True):
        _rr_leaf(item, kind)
    _rr_row(cursor[7], "UUUUUU")
    _rr_leaf(cursor[8], "S")
    _rr_leaf(cursor[9], "U")
    if (
        cursor[:2] != scope[:2]
        or cursor[2] != scope[2]
        or cast(int, cursor[2]) < 1
        or cursor[4] not in _ACTIVE | _TERMINAL | {"closing"}
        or cursor[8] not in {None, "receipt", "approved_audit"}
        or (cursor[8] is None) != (cursor[9] is None)
    ):
        _reject()
    sources = cast(_RouteRemovalSources, cursor[7])
    if (
        (sources[1] is not None and sources[0] is None)
        or (sources[2] is not None and sources[1] is None)
        or (cursor[8] == "receipt" and cursor[9] != sources[2])
        or (cursor[8] == "approved_audit" and cursor[9] != sources[5])
    ):
        _reject()


def _route_capture_values(value: object) -> None:
    capture = _rr_tuple(value, 7)
    _rr_leaf(capture[0], "s")
    if capture[0] not in {"empty", "unsent", "preserved"}:
        _reject()
    _rr_scope_values(capture[1])
    _rr_inventory(capture[2], "sxit")
    _rr_inventory(capture[3], "uuuutUsUIiSI")
    if capture[4] is not None:
        _rr_row(capture[4], "uiUI")
    if capture[5] is not None:
        _rr_row(capture[5], "uuiuUisiittUUUU")
    target = capture[6]
    if capture[0] == "empty":
        if capture[2] != () or capture[3] != () or target is not None:
            _reject()
        return
    target = _rr_tuple(target, 13)
    canonical = _rr_row(target[0], "sxit")
    index = _rr_row(target[1], "uuuutUsUIiSI")
    _rr_row(target[2], "uiUI")
    current = _rr_row(target[3], "uuiuUisiittUUUU")
    _rr_row(target[4], "ssssssssi sISS".replace(" ", ""))
    _rr_inventory(target[5], "ssssst")
    _rr_inventory(target[6], "ssssssssSssssi sSSSS".replace(" ", ""))
    accounting = _rr_row(target[7], "uUUsssStTTiI")
    preserved = _rr_tuple(target[8], 2)
    if preserved[0] is not None:
        receipt = _rr_tuple(preserved[0], 5)
        _rr_row(receipt[:4], "sxit")
        _rr_row(receipt[4], "uuuuuust")
        if (
            len(cast(str, receipt[0])) > 128
            or len(cast(bytes, receipt[1])) > 32_768
            or receipt[2] != 1
        ):
            _reject()
    if preserved[1] is not None:
        _rr_row(preserved[1], "sssiisSSSSssiiisssst")
    _rr_leaf(target[9], "s")
    _rr_leaf(target[10], "u")
    _rr_leaf(target[11], "U")
    _rr_leaf(target[12], "b")
    if (
        len(cast(str, canonical[0])) > 128
        or canonical[2] != 1
        or capture[2] != (target[0],)
        or capture[3] != (target[1],)
        or capture[4] != target[2]
        or capture[5] != target[3]
        or index[6] != "admission_sequence"
        or index[8] is None
        or cast(int, index[8]) < 1
        or index[11] not in (0, 1)
        or cast(int, current[2]) < 1
        or current[7] not in (0, 1)
        or current[8] not in (0, 1)
        or index[10] not in _ACTIVE | _TERMINAL | {"closing"}
        or current[6] not in _ACTIVE | _TERMINAL | {"closing"}
        or target[9] not in {"unconsumed", "consumed", "preserved"}
        or (capture[0] == "preserved") != (target[9] == "preserved")
        or accounting[1] != target[11]
    ):
        _reject()


def _route_scope(start: SearchStatusStartPermit, cursor: _Cursor | None) -> _RouteRemovalScope:
    primitive: _RouteRemovalCursor | None = None
    if cursor is not None:
        sources = cursor.sources
        primitive = (
            cursor.key.household_id.bytes,
            cursor.key.operation_id.bytes,
            cursor.key.admission_sequence,
            cursor.revision,
            cursor.phase,
            cursor.validation_entered,
            cursor.cleanup_complete,
            (
                None if sources.reservation_id is None else sources.reservation_id.bytes,
                None
                if sources.route_authorization_id is None
                else sources.route_authorization_id.bytes,
                None if sources.receipt_id is None else sources.receipt_id.bytes,
                None if sources.provider_call_id is None else sources.provider_call_id.bytes,
                None if sources.cost_ledger_id is None else sources.cost_ledger_id.bytes,
                None
                if sources.decision_audit_receipt_id is None
                else sources.decision_audit_receipt_id.bytes,
            ),
            cursor.terminal_source_kind,
            None if cursor.terminal_source_id is None else cursor.terminal_source_id.bytes,
        )
    scope: _RouteRemovalScope = (
        start._household_id.bytes,
        start._operation_id.bytes,
        None if cursor is None else cursor.key.admission_sequence,
        start._turn_id.bytes,
        start._context_session_id.bytes,
        utc_storage(start._admitted_at),
        primitive,
    )
    _rr_scope_values(scope)
    return scope


def _route_release(original: _RouteOriginalUoW) -> bool:
    if not isinstance(original, AsyncUnitOfWorkProtocol) or not isinstance(
        original, AsyncUnitOfWorkReleaseSource
    ):
        _reject()
    release = original.terminal_release_complete
    if type(release) is not bool:
        _reject()
    return release


def _route_observation(original: _RouteOriginalUoW) -> tuple[TransactionOutcome | None, bool]:
    return _outcome(original), _route_release(original)


def _route_active(outcome: TransactionOutcome | None, release: bool = False) -> TransactionOutcome:
    if outcome is None or outcome.state != "active" or outcome.exit_complete or release:
        _reject()
    return outcome


def _route_sources(capture: _RouteRemovalCapture) -> _SourceIds:
    target = capture[6]
    assert target is not None
    accounting = target[7]
    return _SourceIds(
        reservation_id=UUID(bytes=accounting[0]),
        provider_call_id=None if target[11] is None else UUID(bytes=target[11]),
        cost_ledger_id=None if accounting[2] is None else UUID(bytes=accounting[2]),
    )


def _route_sources_match(value: _SourceIds | None, expected: _RouteRemovalSources) -> bool:
    if type(value) is not _SourceIds:
        return False
    actual = (
        value.reservation_id,
        value.route_authorization_id,
        value.receipt_id,
        value.provider_call_id,
        value.cost_ledger_id,
        value.decision_audit_receipt_id,
    )
    for identity, primitive in zip(actual, expected, strict=True):
        if primitive is None:
            if identity is not None:
                return False
        elif type(identity) is not UUID or identity.bytes != primitive:
            return False
    return True


def _route_cursor(candidate: _Candidate) -> _Cursor:
    assert candidate.key is not None and candidate.revision is not None
    assert candidate.phase is not None and candidate.validation_entered is not None
    assert candidate.cleanup_complete is not None
    return _Cursor(
        candidate.key,
        candidate.revision,
        candidate.phase,
        candidate.validation_entered,
        candidate.cleanup_complete,
        candidate.sources,
        candidate.terminal_source_kind,
        candidate.terminal_source_id,
    )


def _route_capture_relation(attempt: _RouteRemovalAttempt, capture: _RouteRemovalCapture) -> None:
    if capture[1] != attempt.scope:
        _reject()
    cursor = attempt.cursor
    primitive = attempt.scope[6]
    if cursor is None:
        if primitive is not None or capture[0] != "empty":
            _reject()
        return
    assert primitive is not None
    current = capture[5]
    if current is None:
        _reject()
    assert current is not None
    sources = primitive[7]
    if (
        current[0] != primitive[0]
        or current[1] != primitive[1]
        or current[2] != primitive[2]
        or current[3] != attempt.scope[3]
        or current[4] != (None if cursor.phase in _TERMINAL else attempt.scope[4])
        or current[5] != primitive[3]
        or current[6] != primitive[4]
        or current[7] != int(primitive[5])
        or current[8] != int(primitive[6])
        or current[9] != attempt.scope[5]
        or current[11:15] != (sources[0], sources[1], sources[2], sources[5])
    ):
        _reject()
    if capture[0] == "empty":
        if sources[1] is not None or sources[2] is not None:
            _reject()
        return
    target = capture[6]
    assert target is not None
    index = target[1]
    if (
        sources[1] is None
        or sources[0] is None
        or index[:4] != (sources[1], primitive[0], attempt.scope[3], sources[0])
        or index[5] != sources[2]
        or index[6] != "admission_sequence"
        or index[7:12]
        != (primitive[1], primitive[2], primitive[3], primitive[4], int(primitive[5]))
        or target[7][0] != sources[0]
    ):
        _reject()
    if capture[0] == "unsent" and (
        sources[2] is not None
        or sources[5] is not None
        or primitive[8] is not None
        or primitive[9] is not None
        or cursor.cleanup_complete
        or target[8] != (None, None)
    ):
        _reject()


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

    def require_start_process(
        self, permit: SearchStatusStartPermit, transaction: UnitOfWorkProtocol
    ) -> None:
        self.__bridge._require_start_process(permit, transaction)

    def subject_for_start(
        self, permit: SearchStatusStartPermit, transaction: UnitOfWorkProtocol
    ) -> SearchSubjectSnapshot | None:
        return self.__bridge._subject_for_start(permit, transaction)

    def claim(self, permit: _Permit, transaction: UnitOfWorkProtocol) -> None:
        self.__bridge._worker(permit, transaction, claiming=True)

    def require_claim(self, permit: _Permit, transaction: UnitOfWorkProtocol) -> None:
        self.__bridge._worker(permit, transaction, claiming=False)

    def _record_candidate(
        self, permit: _Permit, transaction: UnitOfWorkProtocol, *, candidate: _Candidate
    ) -> None:
        self.__bridge._worker(permit, transaction, claiming=False, candidate=candidate)

    def _record_inserted_receipt(
        self,
        permit: SearchStatusMutationPermit,
        transaction: UnitOfWorkProtocol,
        *,
        canonical_receipt: bytes,
    ) -> None:
        self.__bridge._record_inserted_receipt(
            permit, transaction, canonical_receipt=canonical_receipt
        )

    def receipt_witness(
        self, permit: SearchStatusMutationPermit, transaction: UnitOfWorkProtocol
    ) -> _ReceiptWitness:
        return self.__bridge._receipt_witness(permit, transaction)

    def start_predecessor(
        self, permit: SearchStatusStartPermit, transaction: UnitOfWorkProtocol
    ) -> _CompletedReceiptWitness | None:
        return self.__bridge._start_predecessor(permit, transaction)

    def require_route_original(
        self, token: _RouteRemovalToken, transaction: UnitOfWorkProtocol
    ) -> _RouteRemovalScope:
        return self.__bridge._route_worker_read(token, transaction)

    def _record_route_capture(
        self,
        token: _RouteRemovalToken,
        transaction: UnitOfWorkProtocol,
        *,
        capture: _RouteRemovalCapture,
    ) -> None:
        self.__bridge._route_worker_store(token, transaction, capture=capture)

    def route_removal_write_capture(
        self, ownership: SearchStatusMutationPermit, transaction: UnitOfWorkProtocol
    ) -> _RouteRemovalCapture:
        return self.__bridge._route_worker_capture(ownership, transaction)

    def claim_route_removal(
        self,
        ownership: SearchStatusMutationPermit,
        transaction: UnitOfWorkProtocol,
        *,
        observed_capture: _RouteRemovalCapture,
    ) -> None:
        self.__bridge._route_worker_claim(ownership, transaction, observed_capture=observed_capture)

    def require_route_removal_claim(
        self, ownership: SearchStatusMutationPermit, transaction: UnitOfWorkProtocol
    ) -> None:
        self.__bridge._route_worker_require(ownership, transaction)

    def _record_route_removal_candidate(
        self,
        ownership: SearchStatusMutationPermit,
        transaction: UnitOfWorkProtocol,
        *,
        candidate: _Candidate | Literal["preserved_sent"],
    ) -> None:
        self.__bridge._route_worker_candidate(ownership, transaction, candidate=candidate)


class _SearchStatusBridge:
    def __init__(self, *, process_epoch: UUID, clock: _Clock) -> None:
        _uuid(process_epoch)
        self.process_epoch = process_epoch
        self.clock = clock
        self._issuer = uuid4()
        self._lock = Lock()
        self._slot: _StatusSlot | None = None
        self._facet = _WorkerFacet(self)
        self._subject_source: object | None = None
        self._subject_preparation: _SubjectPreparation | None = None
        self._process_binding: SearchProcessBindingPort | None = None

    def _configure_process_binding(self, binding: SearchProcessBindingPort) -> None:
        with self._lock:
            if binding is None or self._process_binding is not None or self._slot is not None:
                _reject()
            self._process_binding = binding

    def _require_start_process(
        self, permit: SearchStatusStartPermit, transaction: UnitOfWorkProtocol
    ) -> None:
        self._worker(permit, transaction, claiming=False)
        with self._lock:
            slot = self._slot
            if (
                slot is None
                or slot.start is not permit
                or slot.attempt is None
                or slot.attempt.original is None
                or self._process_binding is None
                or permit._process_epoch != self.process_epoch
            ):
                _reject()
            original, binding = slot.attempt.original, self._process_binding
        binding.require_start(original, transaction, epoch=permit._process_epoch)
        self._worker(permit, transaction, claiming=False)

    def _configure_subject_source(self, source: object) -> None:
        if source is None:
            _reject()
        with self._lock:
            if self._subject_source is not None or self._slot is not None:
                _reject()
            self._subject_source = source

    def _require_subject_source(self, source: object) -> None:
        with self._lock:
            if self._subject_source is None or self._subject_source is not source:
                _reject()

    def _prepare_subject(
        self, source: object, household: UUID, turn: UUID, session: UUID
    ) -> SearchSubjectCapture:
        for value in (household, turn, session):
            _uuid(value)
        with self._lock:
            if (
                source is None
                or self._subject_source is not source
                or self._subject_preparation is not None
            ):
                _reject()
            slot = self._slot
            if slot is not None and (
                not slot.retired
                or slot.route_removal is not None
                or (slot.attempt is not None and slot.attempt.original is not None)
            ):
                _reject()
            capture = object.__new__(SearchSubjectCapture)
            self._subject_preparation = _SubjectPreparation(capture, household, turn, session)
            return capture

    def _set_subject(
        self, source: object, capture: SearchSubjectCapture, subject: SearchSubjectSnapshot
    ) -> None:
        if type(subject) is not SearchSubjectSnapshot:
            _reject()
        with self._lock:
            prepared = self._subject_preparation
            if (
                self._subject_source is not source
                or prepared is None
                or prepared.capture is not capture
                or prepared.subject is not None
                or (prepared.household_id, prepared.turn_id, prepared.context_session_id)
                != (subject.household_id, subject.turn_id, subject.context_session_id)
            ):
                _reject()
            prepared.subject = subject

    def _bind_subject_context(
        self, source: object, capture: SearchSubjectCapture, context: ProviderTurnContext
    ) -> None:
        if type(context) is not ProviderTurnContext:
            _reject()
        now = self.clock.now()
        with self._lock:
            prepared = self._subject_preparation
            if (
                self._subject_source is not source
                or prepared is None
                or prepared.capture is not capture
                or prepared.subject is None
                or prepared.context is not None
                or prepared.subject.expires_at <= now
            ):
                _reject()
            prepared.context = context

    def _release_subject_capture(self, source: object, capture: SearchSubjectCapture) -> None:
        with self._lock:
            if self._subject_source is not source:
                _reject()
            prepared = self._subject_preparation
            if prepared is not None and prepared.capture is capture:
                self._subject_preparation = None

    def _subject_for_context(
        self, turn: UUID, context: ProviderTurnContext
    ) -> SearchSubjectSnapshot | None:
        with self._lock:
            if self._subject_source is None:
                return None
            prepared = self._subject_preparation
            if (
                prepared is None
                or prepared.turn_id != turn
                or prepared.context is not context
                or prepared.subject is None
            ):
                _reject()
            return prepared.subject

    def _release_subject_preparation(
        self, source: object, *, turn: UUID | None = None, session: UUID | None = None
    ) -> None:
        with self._lock:
            if self._subject_source is not source:
                _reject()
            prepared = self._subject_preparation
            if prepared is not None and (
                (turn is not None and prepared.turn_id == turn)
                or (session is not None and prepared.context_session_id == session)
            ):
                self._subject_preparation = None

    def _release_subject_context(self, turn: UUID, context: ProviderTurnContext) -> None:
        with self._lock:
            prepared = self._subject_preparation
            if prepared is not None and prepared.turn_id == turn and prepared.context is context:
                self._subject_preparation = None

    def _subject_for_start(
        self, permit: SearchStatusStartPermit, transaction: UnitOfWorkProtocol
    ) -> SearchSubjectSnapshot | None:
        self._worker(permit, transaction, claiming=False)
        with self._lock:
            slot = self._slot
            if slot is None or slot.start is not permit:
                _reject()
            if self._subject_source is not None and permit._subject is None:
                _reject()
            return permit._subject

    def _begin(
        self,
        household: UUID,
        turn: UUID,
        session: UUID | None,
        owner: asyncio.Task[object] | None,
        *,
        provider_context: ProviderTurnContext | None = None,
    ) -> _StatusSlot:
        for value in (household, turn, session):
            _uuid(value)
        if owner is None:
            _reject()
        now = self.clock.now()
        if type(now) is not datetime or now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("search_status_admitted_at")
        with self._lock:
            if self._slot is not None and (
                not self._slot.retired
                or self._slot.route_removal is not None
                or (self._slot.attempt is not None and self._slot.attempt.original is not None)
            ):
                _reject()
            subject = None
            if self._subject_source is not None:
                prepared = self._subject_preparation
                if (
                    prepared is None
                    or prepared.context is None
                    or prepared.context is not provider_context
                    or prepared.subject is None
                    or (prepared.household_id, prepared.turn_id, prepared.context_session_id)
                    != (household, turn, session)
                    or prepared.subject.expires_at <= now
                ):
                    _reject()
                subject = prepared.subject
            previous = None if self._slot is None else self._slot.completed_predecessor
            predecessor = (
                previous
                if previous is not None and previous.cursor.key.household_id == household
                else None
            )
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
                _subject=subject,
                _predecessor=predecessor,
            )
            slot = _StatusSlot(start, owner)
            slot.attempt = _attempt(start)
            if self._slot is not None:
                self._slot.completed_predecessor = None
            self._slot = slot
            self._subject_preparation = None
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
                or slot.route_removal is not None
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
                or slot.route_removal is not None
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
                or slot.route_removal is not None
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
                or slot.route_removal is not None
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
                or slot.route_removal is not None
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
            if slot.attempt is not None or slot.route_removal is not None or slot.finish_attempted:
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
        if type(permit) is SearchStatusMutationPermit and permit._owner_kind == "lifecycle":
            _reject()
        if not isinstance(original, AsyncUnitOfWorkProtocol):
            _reject()
        outcome = _outcome(original)
        if outcome is None or outcome.state != "active" or outcome.exit_complete:
            _reject()
        with self._lock:
            self._current(slot)
            if slot.route_removal is not None:
                _reject()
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
        if type(permit) is SearchStatusMutationPermit and permit._owner_kind == "lifecycle":
            _reject()
        # No worker handle is retained. Accessors are outside the slot lock.
        if candidate is not None:
            _candidate_values(candidate)
        outcome = _outcome(transaction)
        if outcome is None or outcome.state != "active" or outcome.exit_complete:
            _reject()
        with self._lock:
            slot = self._slot
            if slot is None or slot.retired or slot.route_removal is not None:
                _reject()
            assert slot is not None
            attempt = slot.attempt
            if (
                attempt is None
                or attempt.permit is not permit
                or attempt.original is None
                or attempt.transaction_id != outcome.transaction_id
            ):
                _reject()
            assert attempt is not None
            if attempt.revoked:
                cursor = slot.cursor
                if (
                    claiming
                    and candidate is None
                    and not attempt.claimed
                    and attempt.candidate is None
                    and type(permit) is SearchStatusMutationPermit
                    and permit._owner_kind == "cleanup"
                    and permit._event == "close_requested"
                    and type(permit._cause_generation) is int
                    and permit._causes is not None
                    and slot.closing
                    and not slot.finish_attempted
                    and slot.cause_generation > permit._cause_generation
                    and permit._causes <= slot.causes
                    and cursor is not None
                    and cursor.key == permit._key
                    and cursor.revision == permit._expected_revision
                    and cursor.sources == permit._sources
                    and not cursor.cleanup_complete
                ):
                    raise _CleanupCloseSuperseded("search_cleanup_close_superseded")
                _reject()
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

    def _record_inserted_receipt(
        self,
        permit: SearchStatusMutationPermit,
        transaction: UnitOfWorkProtocol,
        *,
        canonical_receipt: bytes,
    ) -> None:
        self._worker(permit, transaction, claiming=False)
        fingerprint = _receipt_fingerprint(canonical_receipt)
        with self._lock:
            slot = self._slot
            if slot is None:
                _reject()
            self._current(slot)
            attempt, start = slot.attempt, slot.start
            if (
                type(permit) is not SearchStatusMutationPermit
                or permit._event != "bind_receipt"
                or permit._owner_kind != "body"
                or permit._receipt_input is None
                or attempt is None
                or attempt.permit is not permit
                or not attempt.claimed
                or attempt.candidate is None
                or attempt.receipt_witness is not None
                or slot.receipt_witness is not None
                or start is None
            ):
                _reject()
            candidate = attempt.candidate
            _candidate(slot, permit, candidate)
            if (
                candidate.key is None
                or candidate.revision is None
                or candidate.phase not in {"answered", "rejected"}
                or candidate.terminal_source_kind != "receipt"
                or candidate.terminal_source_id != permit._sources.receipt_id
            ):
                _reject()
            attempt.receipt_witness = _ReceiptWitness(
                self._issuer,
                self.process_epoch,
                start._owner_nonce,
                candidate.key,
                start._turn_id,
                start._context_session_id,
                candidate.revision,
                candidate.sources,
                cast(Literal["answered", "rejected"], candidate.phase),
                fingerprint,
            )

    def _receipt_witness_locked(
        self, slot: _StatusSlot, permit: SearchStatusMutationPermit
    ) -> _ReceiptWitness:
        witness, cursor, start = slot.receipt_witness, slot.cursor, slot.start
        if (
            witness is None
            or cursor is None
            or start is None
            or witness.issuer_id != self._issuer
            or witness.process_epoch != self.process_epoch
            or witness.owner_nonce != start._owner_nonce
            or witness.owner_nonce != permit._owner_nonce
            or witness.key != cursor.key
            or witness.key != permit._key
            or witness.turn_id != start._turn_id
            or witness.turn_id != permit._turn_id
            or witness.context_session_id != start._context_session_id
            or witness.context_session_id != permit._context_session_id
            or witness.sources != cursor.sources
            or witness.sources != permit._sources
            or witness.phase != cursor.phase
            or cursor.revision != permit._expected_revision
            or witness.binding_revision > cursor.revision
            or cursor.terminal_source_kind != "receipt"
            or cursor.terminal_source_id != witness.sources.receipt_id
            or not cursor.validation_entered
            or cursor.cleanup_complete
            or type(witness.fingerprint) is not bytes
            or len(witness.fingerprint) != 32
        ):
            _reject()
        return witness

    def _receipt_witness(
        self, permit: SearchStatusMutationPermit, transaction: UnitOfWorkProtocol
    ) -> _ReceiptWitness:
        self._worker(permit, transaction, claiming=False)
        with self._lock:
            slot = self._slot
            if slot is None or type(permit) is not SearchStatusMutationPermit:
                _reject()
            self._current(slot)
            if slot.attempt is None or slot.attempt.permit is not permit:
                _reject()
            return self._receipt_witness_locked(slot, permit)

    def _start_predecessor(
        self, permit: SearchStatusStartPermit, transaction: UnitOfWorkProtocol
    ) -> _CompletedReceiptWitness | None:
        self._worker(permit, transaction, claiming=False)
        with self._lock:
            slot = self._slot
            if (
                slot is None
                or type(permit) is not SearchStatusStartPermit
                or slot.start is not permit
                or slot.attempt is None
                or slot.attempt.permit is not permit
            ):
                _reject()
            self._current(slot)
            previous = permit._predecessor
            if previous is None:
                return None
            receipt, cursor = previous.receipt, previous.cursor
            if (
                receipt.issuer_id != self._issuer
                or receipt.process_epoch != self.process_epoch
                or receipt.key != cursor.key
                or receipt.key.household_id != permit._household_id
                or receipt.sources != cursor.sources
                or receipt.phase != cursor.phase
                or receipt.binding_revision >= cursor.revision
                or cursor.terminal_source_kind != "receipt"
                or cursor.terminal_source_id != receipt.sources.receipt_id
                or not cursor.validation_entered
                or not cursor.cleanup_complete
                or type(receipt.fingerprint) is not bytes
                or len(receipt.fingerprint) != 32
            ):
                _reject()
            return previous

    def _ack(self, slot: _StatusSlot, permit: _Permit) -> _Ack:
        if type(permit) is SearchStatusMutationPermit and permit._owner_kind == "lifecycle":
            _reject()
        with self._lock:
            self._current(slot)
            attempt = slot.attempt
            if attempt is None:
                if slot.acknowledged is permit:
                    return slot.acknowledgment
                _reject()
            assert attempt is not None
            if slot.route_removal is not None:
                _reject()
            if attempt.permit is not permit:
                _reject()
            original = attempt.original
            if original is None:
                return "unclaimed"
        outcome = _outcome(original)
        result: _Ack = "unresolved"
        with self._lock:
            self._current(slot)
            if (
                slot.attempt is not attempt
                or attempt.original is not original
                or slot.route_removal is not None
            ):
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
                    witness = slot.receipt_witness
                    if candidate.terminal_source_kind == "receipt":
                        if type(permit) is not SearchStatusMutationPermit:
                            _reject()
                        if permit._event == "bind_receipt":
                            witness = attempt.receipt_witness
                            if (
                                witness is None
                                or witness.key != candidate.key
                                or witness.binding_revision != candidate.revision
                                or witness.sources != candidate.sources
                                or witness.phase != candidate.phase
                            ):
                                _reject()
                        else:
                            witness = self._receipt_witness_locked(slot, permit)
                    elif witness is not None or attempt.receipt_witness is not None:
                        _reject()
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
                    slot.receipt_witness = witness
                    result = "committed"
                    if type(permit) is SearchStatusMutationPermit:
                        if permit._owner_kind == "cleanup":
                            assert permit._cause_generation is not None
                            slot.acknowledged_cause_generation = permit._cause_generation
                        elif permit is slot.finish_permit:
                            if witness is not None:
                                slot.completed_predecessor = _CompletedReceiptWitness(
                                    witness, slot.cursor
                                )
                            slot.finish_owner_ref = None
                            slot.retired = True
                if result != "unresolved":
                    slot.acknowledged = permit
                    slot.acknowledgment = result
                    slot.attempt = None
                    attempt.original = None
                    attempt.candidate = None
                    attempt.receipt_witness = None
                    if slot.retired:
                        slot.route_removal_ack = None
                        slot.start = None
                        slot.cursor = None
                        slot.receipt_witness = None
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
        if type(permit) is SearchStatusMutationPermit and permit._owner_kind == "lifecycle":
            _reject()
        settlement = asyncio.get_running_loop().create_future()
        with self._lock:
            self._current(slot)
            finishing = permit is slot.finish_permit and slot.finish_attempted
            if (
                (slot.closing and not finishing)
                or slot.attempt is not None
                or slot.route_removal is not None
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
                slot.route_removal is not None
                or slot.cursor is None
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
            if (
                owner is None
                or slot.body_task is not None
                or slot.closing
                or slot.route_removal is not None
            ):
                _reject()
            slot.body_task = owner

    def _pending(
        self,
        slot: _StatusSlot,
        *,
        waiting_owner: asyncio.Task[object] | None = None,
    ) -> asyncio.Future[None] | None:
        with self._lock:
            self._current(slot)
            ordinary, route = slot.attempt, slot.route_removal
            if ordinary is not None and route is not None:
                _reject()
            if route is not None:
                if waiting_owner is not None and route.owner is waiting_owner:
                    raise PermissionError("search_status_pending_recovery")
                return route.settlement
            return None if ordinary is None or ordinary.original is None else ordinary.settlement

    def _finish_owner(
        self, slot: _StatusSlot, permit: _Permit, owner: asyncio.Task[object] | None
    ) -> None:
        with self._lock:
            self._current(slot)
            if (
                slot.route_removal is not None
                or permit is not slot.finish_permit
                or owner is None
                or slot.finish_owner_ref is None
                or slot.finish_owner_ref() is not owner
            ):
                _reject()

    def _prepare_finish(self, slot: _StatusSlot) -> bool:
        with self._lock:
            self._current(slot)
            if slot.route_removal is not None or (
                slot.attempt is not None and slot.attempt.original is not None
            ):
                return False
            if slot.finish_attempted:
                return False
            slot.finish_attempted = True
            if slot.attempt is not None:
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
                and (cursor.terminal_source_kind != "receipt" or slot.receipt_witness is not None)
                and slot.cause_generation == slot.acknowledged_cause_generation
            )

    def _released(
        self,
        slot: _StatusSlot,
        owner: asyncio.Task[object] | None,
        *,
        successful: bool,
    ) -> SearchStatusMutationPermit | None:
        settlement = asyncio.get_running_loop().create_future()
        with self._lock:
            self._current(slot)
            if slot.route_removal is not None or (
                slot.attempt is not None and slot.attempt.original is not None
            ):
                return None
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

    def _route_locked(
        self,
        slot: _StatusSlot,
        token: _RouteRemovalToken,
        owner: asyncio.Task[object] | None = None,
        *,
        worker: bool = False,
    ) -> _RouteRemovalAttempt:
        self._current(slot)
        attempt = slot.route_removal
        if (
            type(token) is not _RouteRemovalToken
            or attempt is None
            or attempt.token is not token
            or slot.attempt is not None
            or not slot.closing
            or slot.finish_attempted
            or slot.start is not attempt.start
            or slot.cursor is not attempt.cursor
            or token._scope is not attempt.scope
            or attempt.owner is None
            or (not worker and (owner is None or attempt.owner is not owner))
        ):
            _reject()
        assert attempt is not None
        return attempt

    def _route_ownership_locked(
        self,
        slot: _StatusSlot,
        ownership: SearchStatusMutationPermit,
    ) -> _RouteRemovalAttempt:
        attempt = slot.route_removal
        if attempt is None:
            _reject()
        assert attempt is not None
        attempt = self._route_locked(slot, attempt.token, worker=True)
        cursor, capture, fence = attempt.cursor, attempt.capture, attempt.source_fence
        if (
            type(ownership) is not SearchStatusMutationPermit
            or attempt.ownership is not ownership
            or not attempt.sealed
            or not attempt.capture_stored
            or capture is None
            or capture[0] == "empty"
            or cursor is None
            or type(fence) is not SearchStatusSourceFence
            or ownership._source_fence is not fence
            or ownership._sources is not attempt.expected_sources
            or ownership._issuer_id is not self._issuer
            or ownership._process_epoch is not self.process_epoch
            or ownership._owner_nonce is not attempt.start._owner_nonce
            or type(ownership._owner_kind) is not str
            or ownership._owner_kind != "lifecycle"
            or type(ownership._event) is not str
            or ownership._event != "remove_route_source"
            or ownership._key is not cursor.key
            or type(ownership._expected_revision) is not int
            or ownership._expected_revision != cursor.revision
            or ownership._turn_id is not attempt.start._turn_id
            or ownership._context_session_id is not attempt.start._context_session_id
            or ownership._cause_generation is not None
            or ownership._causes is not None
            or ownership._reservation_input is not None
            or ownership._receipt_input is not None
        ):
            _reject()
        assert cursor is not None and capture is not None and fence is not None
        target = capture[6]
        assert target is not None
        assert attempt.scope[6] is not None
        expected = (
            (target[7][0], None, None, target[11], target[7][2], None)
            if capture[0] == "unsent"
            else attempt.scope[6][7]
        )
        if (
            ownership._route_input is not target[0][1]
            or fence.legacy_key is not None
            or fence.operation_key is not cursor.key
            or type(fence.route_authorization_id) is not UUID
            or fence.route_authorization_id.bytes != target[1][0]
            or type(fence.index_revision) is not int
            or fence.index_revision != cursor.revision
            or type(fence.current_revision) is not int
            or fence.current_revision != cursor.revision
            or not _route_sources_match(attempt.expected_sources, expected)
        ):
            _reject()
        return attempt

    def _route_worker_locked(
        self,
        outcome: TransactionOutcome,
        authority: _RouteRemovalToken | SearchStatusMutationPermit,
    ) -> _RouteRemovalAttempt:
        slot = self._slot
        if slot is None:
            _reject()
        assert slot is not None
        if type(authority) is _RouteRemovalToken:
            attempt = self._route_locked(slot, authority, worker=True)
        elif type(authority) is SearchStatusMutationPermit:
            attempt = self._route_ownership_locked(slot, authority)
        else:
            _reject()
        if (
            attempt.original is None
            or not attempt.entry_settled
            or not attempt.bound
            or attempt.transaction_id != outcome.transaction_id
        ):
            _reject()
        return attempt

    def _prepare_route_removal(
        self,
        slot: _StatusSlot,
        owner: asyncio.Task[object] | None,
    ) -> _RouteRemovalToken:
        if owner is None:
            _reject()
        settlement = asyncio.get_running_loop().create_future()
        owner_ref = weakref.ref(owner)
        with self._lock:
            self._current(slot)
            if (
                not slot.closing
                or slot.finish_attempted
                or slot.attempt is not None
                or slot.route_removal is not None
                or slot.start is None
                or (slot.cursor is not None and slot.cursor.cleanup_complete)
            ):
                _reject()
            start, cursor = slot.start, slot.cursor
        assert start is not None
        scope = _route_scope(start, cursor)
        token = object.__new__(_RouteRemovalToken)
        for name, value in (
            ("_issuer_id", self._issuer),
            ("_process_epoch", self.process_epoch),
            ("_owner_nonce", start._owner_nonce),
            ("_attempt_nonce", uuid4()),
            ("_scope", scope),
        ):
            object.__setattr__(token, name, value)
        attempt = _RouteRemovalAttempt(token, owner_ref, settlement, start, cursor, scope)
        with self._lock:
            self._current(slot)
            if (
                not slot.closing
                or slot.finish_attempted
                or slot.attempt is not None
                or slot.route_removal is not None
                or slot.start is not start
                or slot.cursor is not cursor
            ):
                _reject()
            previous_ack = slot.route_removal_ack
            slot.route_removal_ack = None
            slot.route_removal = attempt
        del previous_ack
        return token

    def _note_route_original(
        self,
        slot: _StatusSlot,
        token: _RouteRemovalToken,
        owner: asyncio.Task[object] | None,
        original: _RouteOriginalUoW,
    ) -> None:
        # The returned original is retained BEFORE protocol/property observation.
        with self._lock:
            attempt = self._route_locked(slot, token, owner)
            if (
                original is None
                or attempt.original is not None
                or attempt.entry_settled
                or attempt.capture_started
            ):
                _reject()
            attempt.original = original

    def _bind_route_original(
        self,
        slot: _StatusSlot,
        token: _RouteRemovalToken,
        owner: asyncio.Task[object] | None,
        original: _RouteOriginalUoW,
    ) -> None:
        with self._lock:
            attempt = self._route_locked(slot, token, owner)
            if attempt.original is not original or attempt.entry_settled or attempt.bound:
                _reject()
        outcome, release = _route_observation(original)
        active = _route_active(outcome, release)
        with self._lock:
            if (
                self._route_locked(slot, token, owner) is not attempt
                or attempt.original is not original
            ):
                _reject()
            if attempt.entry_settled or attempt.bound or attempt.transaction_id is not None:
                _reject()
            attempt.transaction_id = active.transaction_id
            attempt.entry_settled = True
            attempt.bound = True

    def _route_entry_failed(
        self,
        slot: _StatusSlot,
        token: _RouteRemovalToken,
        owner: asyncio.Task[object] | None,
        original: _RouteOriginalUoW,
    ) -> None:
        with self._lock:
            attempt = self._route_locked(slot, token, owner)
            if (
                attempt.original is not original
                or attempt.bound
                or attempt.claimed
                or attempt.candidate is not None
            ):
                _reject()
            attempt.entry_settled = True
        # A getter failure leaves entry settled and the exact original retained.
        outcome = _outcome(original)
        with self._lock:
            if (
                self._route_locked(slot, token, owner) is not attempt
                or attempt.original is not original
                or attempt.bound
            ):
                _reject()
            if outcome is not None:
                if (
                    attempt.transaction_id is not None
                    and attempt.transaction_id != outcome.transaction_id
                ):
                    _reject()
                attempt.transaction_id = outcome.transaction_id

    def _seal_route_removal(
        self,
        slot: _StatusSlot,
        token: _RouteRemovalToken,
        owner: asyncio.Task[object] | None,
    ) -> SearchStatusMutationPermit | None:
        with self._lock:
            attempt = self._route_locked(slot, token, owner)
            original, capture, cursor = attempt.original, attempt.capture, attempt.cursor
            if (
                original is None
                or not attempt.bound
                or not attempt.entry_settled
                or not attempt.capture_stored
                or capture is None
                or attempt.sealed
            ):
                _reject()
        assert original is not None and capture is not None
        outcome, release = _route_observation(original)
        active = _route_active(outcome, release)
        _route_capture_values(capture)
        _route_capture_relation(attempt, capture)
        ownership: SearchStatusMutationPermit | None = None
        fence: SearchStatusSourceFence | None = None
        expected_sources: _SourceIds | None = None
        if capture[0] != "empty":
            assert cursor is not None and capture[6] is not None
            target = capture[6]
            fence = SearchStatusSourceFence(
                None, cursor.key, UUID(bytes=target[1][0]), cursor.revision, cursor.revision
            )
            expected_sources = _route_sources(capture) if capture[0] == "unsent" else cursor.sources
            ownership = _mint(
                SearchStatusMutationPermit,
                _issuer_id=self._issuer,
                _process_epoch=self.process_epoch,
                _owner_nonce=attempt.start._owner_nonce,
                _owner_kind="lifecycle",
                _key=cursor.key,
                _expected_revision=cursor.revision,
                _event="remove_route_source",
                _sources=expected_sources,
                _source_fence=fence,
                _turn_id=attempt.start._turn_id,
                _context_session_id=attempt.start._context_session_id,
                _cause_generation=None,
                _causes=None,
                _reservation_input=None,
                _route_input=target[0][1],
                _receipt_input=None,
            )
        with self._lock:
            if (
                self._route_locked(slot, token, owner) is not attempt
                or attempt.original is not original
                or attempt.capture is not capture
                or attempt.sealed
                or not attempt.bound
                or not attempt.entry_settled
                or attempt.transaction_id != active.transaction_id
            ):
                _reject()
            attempt.ownership = ownership
            attempt.source_fence = fence
            attempt.expected_sources = expected_sources
            attempt.sealed = True
        return ownership

    def _route_worker_read(
        self, token: _RouteRemovalToken, transaction: UnitOfWorkProtocol
    ) -> _RouteRemovalScope:
        outcome = _route_active(_outcome(transaction))
        with self._lock:
            attempt = self._route_worker_locked(outcome, token)
            if attempt.capture_started or attempt.capture_stored or attempt.sealed:
                _reject()
            attempt.capture_started = True
            return attempt.scope

    def _route_worker_store(
        self,
        token: _RouteRemovalToken,
        transaction: UnitOfWorkProtocol,
        *,
        capture: _RouteRemovalCapture,
    ) -> None:
        _route_capture_values(capture)
        outcome = _route_active(_outcome(transaction))
        with self._lock:
            attempt = self._route_worker_locked(outcome, token)
            if (
                not attempt.capture_started
                or attempt.capture_stored
                or attempt.sealed
                or attempt.claimed
            ):
                _reject()
            _route_capture_relation(attempt, capture)
            attempt.capture = capture
            attempt.capture_stored = True

    def _route_worker_capture(
        self,
        ownership: SearchStatusMutationPermit,
        transaction: UnitOfWorkProtocol,
    ) -> _RouteRemovalCapture:
        outcome = _route_active(_outcome(transaction))
        with self._lock:
            attempt = self._route_worker_locked(outcome, ownership)
            if attempt.claimed or attempt.candidate is not None:
                _reject()
            assert attempt.capture is not None
            return attempt.capture

    def _route_worker_claim(
        self,
        ownership: SearchStatusMutationPermit,
        transaction: UnitOfWorkProtocol,
        *,
        observed_capture: _RouteRemovalCapture,
    ) -> None:
        _route_capture_values(observed_capture)
        outcome = _route_active(_outcome(transaction))
        with self._lock:
            attempt = self._route_worker_locked(outcome, ownership)
            if (
                attempt.claimed
                or attempt.candidate is not None
                or attempt.capture != observed_capture
            ):
                _reject()
            attempt.claimed = True

    def _route_worker_require(
        self, ownership: SearchStatusMutationPermit, transaction: UnitOfWorkProtocol
    ) -> None:
        outcome = _route_active(_outcome(transaction))
        with self._lock:
            attempt = self._route_worker_locked(outcome, ownership)
            if not attempt.claimed:
                _reject()

    def _route_worker_candidate(
        self,
        ownership: SearchStatusMutationPermit,
        transaction: UnitOfWorkProtocol,
        *,
        candidate: _Candidate | Literal["preserved_sent"],
    ) -> None:
        if type(candidate) is _Candidate:
            _candidate_values(candidate)
        elif type(candidate) is not str or candidate != "preserved_sent":
            _reject()
        outcome = _route_active(_outcome(transaction))
        with self._lock:
            attempt = self._route_worker_locked(outcome, ownership)
            capture, cursor = attempt.capture, attempt.cursor
            if (
                not attempt.claimed
                or attempt.candidate is not None
                or capture is None
                or cursor is None
            ):
                _reject()
            assert capture is not None and cursor is not None
            if capture[0] == "preserved":
                preserved_candidate: object = candidate
                if type(preserved_candidate) is not str or preserved_candidate != "preserved_sent":
                    _reject()
            else:
                if type(candidate) is not _Candidate:
                    _reject()
                assert isinstance(candidate, _Candidate)
                if (
                    capture[0] != "unsent"
                    or candidate.key != cursor.key
                    or cursor.revision >= _MAX_SQL_INT
                    or candidate.revision != cursor.revision + 1
                    or candidate.phase != "closing"
                    or candidate.validation_entered != cursor.validation_entered
                    or candidate.cleanup_complete
                    or candidate.sources != attempt.expected_sources
                    or candidate.terminal_source_kind is not None
                    or candidate.terminal_source_id is not None
                ):
                    _reject()
            attempt.candidate = candidate

    def _route_effect(
        self,
        slot: _StatusSlot,
        token: _RouteRemovalToken,
        owner: asyncio.Task[object] | None,
    ) -> tuple[Literal["unsent", "sent"], UUID, tuple[UUID, ...]]:
        with self._lock:
            attempt = self._route_locked(slot, token, owner)
            original = attempt.original
            if original is None or attempt.ownership is None:
                _reject()
        assert original is not None
        observed, release = _route_observation(original)
        active = _route_active(observed, release)
        with self._lock:
            if (
                self._route_locked(slot, token, owner) is not attempt
                or attempt.original is not original
            ):
                _reject()
            assert attempt.ownership is not None
            self._route_ownership_locked(slot, attempt.ownership)
            if (
                not attempt.bound
                or not attempt.entry_settled
                or attempt.transaction_id != active.transaction_id
                or not attempt.claimed
                or attempt.candidate is None
            ):
                _reject()
            capture = attempt.capture
        assert capture is not None and capture[6] is not None
        target = capture[6]
        subject = UUID(bytes=target[10])
        if capture[0] == "unsent":
            return "unsent", subject, (UUID(bytes=target[1][0]),)
        return "sent", subject, ()

    def _ack_route_original(
        self,
        slot: _StatusSlot,
        token: _RouteRemovalToken,
        owner: asyncio.Task[object] | None,
    ) -> _RouteRemovalAck:
        with self._lock:
            self._current(slot)
            if slot.route_removal is None:
                if slot.route_removal_ack is not None and slot.route_removal_ack[0] is token:
                    return slot.route_removal_ack[1]
                _reject()
            attempt = self._route_locked(slot, token, owner)
            original = attempt.original
            if original is None:
                return "unresolved"
        assert original is not None
        outcome = _outcome(original)
        # Pin a genuine failed-entry ID before a release observer can itself raise.
        with self._lock:
            if (
                self._route_locked(slot, token, owner) is not attempt
                or attempt.original is not original
            ):
                _reject()
            if (
                attempt.entry_settled
                and not attempt.bound
                and attempt.transaction_id is None
                and outcome is not None
            ):
                attempt.transaction_id = outcome.transaction_id
        release = _route_release(original)
        result: _RouteRemovalAck = "unresolved"
        installed: _Cursor | None = None
        # Construct the immutable replacement outside the lock; identity is rechecked below.
        if type(attempt.candidate) is _Candidate:
            installed = _route_cursor(attempt.candidate)
        with self._lock:
            if (
                self._route_locked(slot, token, owner) is not attempt
                or attempt.original is not original
            ):
                _reject()
            if (
                attempt.entry_settled
                and not attempt.bound
                and attempt.transaction_id is None
                and outcome is not None
            ):
                attempt.transaction_id = outcome.transaction_id
            if release and attempt.entry_settled:
                if outcome is None:
                    if not attempt.bound and attempt.transaction_id is None:
                        result = "no_transaction"
                elif outcome.transaction_id == attempt.transaction_id and outcome.exit_complete:
                    if outcome.state == "not_started" and not attempt.bound:
                        result = "not_started"
                    elif outcome.state == "rolled_back":
                        result = "rolled_back"
                        if (
                            attempt.bound
                            and attempt.sealed
                            and attempt.capture is not None
                            and attempt.capture[0] == "empty"
                        ):
                            result = "checked_empty"
                    elif (
                        outcome.state == "committed"
                        and attempt.bound
                        and attempt.sealed
                        and attempt.claimed
                        and attempt.ownership is not None
                        and attempt.capture is not None
                    ):
                        self._route_ownership_locked(slot, attempt.ownership)
                        if (
                            attempt.capture[0] == "unsent"
                            and type(attempt.candidate) is _Candidate
                            and installed is not None
                        ):
                            slot.cursor = installed
                            result = "committed"
                        elif (
                            attempt.capture[0] == "preserved"
                            and type(attempt.candidate) is str
                            and attempt.candidate == "preserved_sent"
                        ):
                            result = "committed"
            if result != "unresolved":
                slot.route_removal_ack = (token, result)
                slot.route_removal = None
        # Keep attempt reachable through the end of the lock; release native and proof refs here.
        if result != "unresolved":
            attempt.original = None
            attempt.capture = None
            attempt.candidate = None
            attempt.ownership = None
            attempt.source_fence = None
            attempt.expected_sources = None
        if (
            result != "unresolved" or (outcome is not None and outcome.state != "active")
        ) and not attempt.settlement.done():
            attempt.settlement.set_result(None)
        return result

    def _abandon_route_preparation(
        self,
        slot: _StatusSlot,
        token: _RouteRemovalToken,
        owner: asyncio.Task[object] | None,
    ) -> None:
        with self._lock:
            attempt = self._route_locked(slot, token, owner)
            if (
                attempt.original is not None
                or attempt.entry_settled
                or attempt.capture_started
                or attempt.claimed
            ):
                _reject()
            slot.route_removal_ack = (token, "no_transaction")
            slot.route_removal = None
        if not attempt.settlement.done():
            attempt.settlement.set_result(None)

    def _route_recovery_failed(
        self,
        slot: _StatusSlot,
        token: _RouteRemovalToken,
        owner: asyncio.Task[object] | None,
    ) -> None:
        with self._lock:
            attempt = self._route_locked(slot, token, owner)
        if not attempt.settlement.done():
            attempt.settlement.set_result(None)
