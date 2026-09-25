"""Caller-transaction Search Status installation and source-authenticated reads."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal, Protocol, cast, get_args
from uuid import UUID

from sqlalchemy.engine import Row, RowMapping
from sqlalchemy.exc import SQLAlchemyError
from tuntun_contracts.budget import MAX_CHARGE_MICROS_SGD
from tuntun_contracts.search import SearchRouteAuthorization
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.budget.guard import (
    _prepared_reservation_from_input,
    _require_prepared_reservation_source,
)
from tuntun_core.services.search.receipts import (
    SearchSourceVerificationError,
    VerifiedSearchAccounting,
    VerifiedSearchReceipt,
    parse_persisted_search_receipt,
    verify_persisted_search_receipt_in_uow,
    verify_search_accounting_in_uow,
)
from tuntun_core.services.search.route_authorization import (
    SqlSearchRouteAuthoritativePrerequisites,
    _require_route_input,
    parse_persisted_search_route_authorization,
)
from tuntun_core.services.search.status_lifecycle import SearchOperationKey, SearchOperationPhase
from tuntun_core.services.search.status_writes import (
    SearchStatusMutationPermit,
    SearchStatusStartPermit,
    _Candidate,
    _SourceIds,
    _WorkerFacet,
)
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

_MAX_INT = (1 << 63) - 1
_ROUTE_PREFIX = "search.route.authorization."
_RECEIPT_PREFIX = "search.receipt."
_TERMINAL = {"answered", "rejected", "no_web", "interrupted", "failed"}
SearchStatusTransitionEvent = Literal[
    "decision_entered",
    "first_pass_entered",
    "validation_entered",
    "active_phase_refresh",
    "close_requested",
    "no_web_decided",
    "failure_finalized",
    "interruption_finalized",
]


@dataclass(frozen=True, slots=True)
class LegacySearchRouteKey:
    household_id: UUID
    route_authorization_id: UUID


@dataclass(frozen=True, slots=True)
class SearchStatusEvidence:
    ordering_kind: Literal["legacy_issue_time", "admission_sequence"]
    operation_key: SearchOperationKey | None
    legacy_route_key: LegacySearchRouteKey | None
    admission_sequence: int | None
    revision: int
    phase: SearchOperationPhase | None
    validation_entered: bool | None
    turn_id: UUID
    route_authorization_id: UUID | None
    reservation_id: UUID | None
    provider_call_id: UUID | None
    cost_ledger_id: UUID | None
    search_receipt_id: UUID | None
    decision_audit_receipt_id: UUID | None
    receipt_outcome: Literal["answered_with_citations", "no_accepted_public_sources"] | None
    admitted_at: datetime | None
    route_issued_at: datetime | None
    reservation_created_at: datetime | None
    provider_call_finished_at: datetime | None
    settled_at: datetime | None
    receipt_occurred_at: datetime | None
    decision_audit_occurred_at: datetime | None
    transitioned_at: datetime | None


class SearchStatusSourceUnavailable(PermissionError):
    def __init__(self, reason: str) -> None:
        if type(reason) is not str or reason not in {
            "coverage_missing",
            "coverage_incomplete",
            "coverage_version",
            "coverage_mismatch",
            "source_missing",
            "source_corrupt",
            "source_binding",
            "accounting_unavailable",
            "unsupported_source_contract",
            "pending_recovery",
        }:
            raise ValueError("invalid search status failure reason")
        self.reason = reason
        super().__init__(reason)


class SearchStatusWriteConflict(PermissionError):
    """A producer's captured key/revision does not own the requested mutation."""


class _Clock(Protocol):
    def now(self) -> datetime: ...


def _require(condition: bool, reason: str = "source_corrupt") -> None:
    if not condition:
        raise SearchStatusSourceUnavailable(reason)


def _uuid(value: object) -> UUID:
    _require(type(value) is UUID and value.int != 0)
    return cast(UUID, value)


def _blob(value: object, *, optional: bool = False) -> UUID | None:
    if value is None and optional:
        return None
    _require(type(value) is bytes and len(value) == 16)
    return _uuid(UUID(bytes=cast(bytes, value)))


def _integer(value: object, minimum: int = 0, maximum: int = _MAX_INT) -> int:
    _require(type(value) is int and minimum <= value <= maximum)
    return cast(int, value)


def _time(value: object, now: datetime) -> datetime:
    _require(type(value) is datetime and value.tzinfo is UTC and value.fold == 0)
    result = cast(datetime, value)
    _require(result <= now)
    return result


def _stored_time(value: object, now: datetime) -> datetime:
    try:
        result = parse_utc_storage(cast(str, value))
    except (TypeError, ValueError):
        raise SearchStatusSourceUnavailable("source_corrupt") from None
    return _time(result, now)


def _read_one(
    uow: UnitOfWorkProtocol, sql: str, parameters: tuple[object, ...] = ()
) -> Row[Any] | None:
    # A live CursorResult can fail while fetching, after execute has succeeded.
    # Keep each complete read inside this boundary; installer writes stay direct.
    try:
        return uow.exec_driver_sql(sql, parameters).fetchone()
    except SQLAlchemyError:
        raise SearchStatusSourceUnavailable("accounting_unavailable") from None


def _read_many(
    uow: UnitOfWorkProtocol, sql: str, parameters: tuple[object, ...] = ()
) -> Sequence[Row[Any]]:
    try:
        return uow.exec_driver_sql(sql, parameters).fetchall()
    except SQLAlchemyError:
        raise SearchStatusSourceUnavailable("accounting_unavailable") from None


def _read_mapping(
    uow: UnitOfWorkProtocol, sql: str, parameters: tuple[object, ...] = ()
) -> RowMapping | None:
    try:
        return uow.exec_driver_sql(sql, parameters).mappings().first()
    except SQLAlchemyError:
        raise SearchStatusSourceUnavailable("accounting_unavailable") from None


def _read_mappings(
    uow: UnitOfWorkProtocol, sql: str, parameters: tuple[object, ...] = ()
) -> Sequence[RowMapping]:
    try:
        return uow.exec_driver_sql(sql, parameters).mappings().all()
    except SQLAlchemyError:
        raise SearchStatusSourceUnavailable("accounting_unavailable") from None


@dataclass(frozen=True, slots=True)
class _StatusRow:
    household_id: UUID
    turn_id: UUID
    route_id: UUID | None
    reservation_id: UUID | None
    receipt_id: UUID | None
    key: SearchOperationKey | None
    revision: int
    phase: SearchOperationPhase | None
    validation: bool | None
    issued_at: datetime | None
    admitted_at: datetime | None = None
    transitioned_at: datetime | None = None
    session_id: UUID | None = None


def _status_row(row: RowMapping, now: datetime, *, current: bool) -> _StatusRow:
    household = _blob(row["household_id"])
    turn = _blob(row["turn_id"])
    assert household is not None and turn is not None
    route = _blob(row["route_authorization_id"], optional=current)
    reservation = _blob(row["reservation_id"], optional=current)
    receipt = _blob(row["receipt_id"], optional=True)
    _require(receipt is None or route is not None)
    _require(route is None or reservation is not None)
    revision = _integer(row["revision"])
    ordering = "admission_sequence" if current else row["ordering_kind"]
    _require(type(ordering) is str and ordering in {"legacy_issue_time", "admission_sequence"})
    if ordering == "legacy_issue_time":
        _require(
            all(
                row[name] is None
                for name in ("operation_id", "admission_sequence", "phase", "validation_entered")
            )
        )
        _require(revision == 0)
        key = None
        phase = None
        validation = None
    else:
        operation = _blob(row["operation_id"])
        assert operation is not None
        key = SearchOperationKey(household, operation, _integer(row["admission_sequence"], 1))
        _require(type(row["phase"]) is str and row["phase"] in get_args(SearchOperationPhase))
        phase = cast(SearchOperationPhase, row["phase"])
        validation = bool(_integer(row["validation_entered"], 0, 1))
        _require(phase != "validating" or validation)
        _require(phase not in {"answered", "rejected"} or (receipt is not None and validation))
        _require(receipt is None or phase in {"answered", "rejected"})
    issued = None if current else _stored_time(row["issued_at"], now)
    admitted = transitioned = session = None
    if current:
        admitted = _stored_time(row["admitted_at"], now)
        transitioned = _stored_time(row["transitioned_at"], now)
        _require(admitted <= transitioned)
        session = _blob(row["context_session_id"], optional=True)
        cleanup = _integer(row["cleanup_complete"], 0, 1)
        _require(not cleanup or phase in _TERMINAL)
        _require((session is None) == (phase in _TERMINAL))
        _require(row["decision_audit_receipt_id"] is None)
    return _StatusRow(
        household,
        turn,
        route,
        reservation,
        receipt,
        key,
        revision,
        phase,
        validation,
        issued,
        admitted,
        transitioned,
        session,
    )


class SqlSearchStatusRepository:
    def __init__(
        self, *, budget_evidence: BudgetEvidenceService, clock: _Clock, status: _WorkerFacet
    ) -> None:
        self._budget_evidence = budget_evidence
        self._clock = clock
        self._status = status

    def start_in_uow(
        self,
        uow: UnitOfWorkProtocol,
        *,
        household_id: UUID,
        operation_id: UUID,
        turn_id: UUID,
        context_session_id: UUID,
        admitted_at: datetime,
        ownership: SearchStatusStartPermit,
    ) -> SearchOperationKey:
        """Allocate once under the real admission's original transaction."""
        self._status.claim(ownership, uow)
        now = self._now()
        household_id, operation_id, turn_id, context_session_id = (
            _uuid(value) for value in (household_id, operation_id, turn_id, context_session_id)
        )
        admitted_at = _time(admitted_at, now)
        if type(ownership) is not SearchStatusStartPermit or (
            household_id,
            operation_id,
            turn_id,
            context_session_id,
            admitted_at,
        ) != (
            ownership._household_id,
            ownership._operation_id,
            ownership._turn_id,
            ownership._context_session_id,
            ownership._admitted_at,
        ):
            raise SearchStatusWriteConflict("admission_mismatch")
        self._coverage(uow)
        watermark, current = self._household(uow, household_id, now)
        if current is not None:
            self._prove(uow, current, now)
            # Positive replacement needs the real terminal/completion writer
            # chain. No source-less phase or caller cleanup flag unlocks it.
            raise SearchStatusWriteConflict("current_operation_exists")
        for table in ("search_status_current", "search_status_route_index"):
            if (
                _read_one(
                    uow,
                    f"SELECT 1 FROM {table} WHERE operation_id=? LIMIT 1",
                    (operation_id.bytes,),
                )
                is not None
            ):
                raise SearchStatusWriteConflict("operation_exists")
        retained_raw = _read_mapping(
            uow,
            "SELECT * FROM search_status_route_index WHERE household_id=? "
            "AND ordering_kind='admission_sequence' ORDER BY admission_sequence DESC LIMIT 1",
            (household_id.bytes,),
        )
        if retained_raw is not None:
            retained = _status_row(retained_raw, now, current=False)
            _require(retained.household_id == household_id, "source_binding")
            # An empty current pointer cannot reset a missing/behind watermark
            # or legitimize active retained metadata that has lost its owner.
            self._validate_index_owner(uow, retained, now)
            self._prove(uow, retained, now)
        _require(
            _read_one(
                uow,
                "SELECT 1 FROM runtime_settings WHERE key=?",
                (f"{_RECEIPT_PREFIX}{turn_id}",),
            )
            is None,
            "source_binding",
        )
        previous = 0 if watermark is None else watermark
        if previous == _MAX_INT:
            raise SearchStatusWriteConflict("sequence_exhausted")
        key = SearchOperationKey(household_id, operation_id, previous + 1)
        if watermark is None:
            self._write_one(
                uow,
                "INSERT INTO search_status_household VALUES(?,0,NULL,NULL)",
                (household_id.bytes,),
            )
        self._write_one(
            uow,
            "INSERT INTO search_status_current "
            "(household_id,operation_id,admission_sequence,turn_id,context_session_id,"
            "revision,phase,validation_entered,cleanup_complete,admitted_at,transitioned_at,"
            "reservation_id,route_authorization_id,receipt_id,decision_audit_receipt_id) "
            "VALUES(?,?,?,?,?,0,'starting',0,0,?,?,NULL,NULL,NULL,NULL)",
            (
                household_id.bytes,
                operation_id.bytes,
                key.admission_sequence,
                turn_id.bytes,
                context_session_id.bytes,
                utc_storage(admitted_at),
                utc_storage(now),
            ),
        )
        self._write_one(
            uow,
            "UPDATE search_status_household SET last_sequence=?,current_operation_id=?,"
            "current_sequence=? WHERE household_id=? AND last_sequence=? "
            "AND current_operation_id IS NULL AND current_sequence IS NULL",
            (
                key.admission_sequence,
                operation_id.bytes,
                key.admission_sequence,
                household_id.bytes,
                previous,
            ),
        )
        self._record_active_candidate(uow, ownership, key, 0, "starting", _SourceIds())
        return key

    def verify_started_in_uow(
        self,
        uow: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        household_id: UUID,
        operation_id: UUID,
        turn_id: UUID,
        context_session_id: UUID,
        admitted_at: datetime,
    ) -> None:
        """Verify the exact retained admission without acquiring write authority."""
        if type(key) is not SearchOperationKey:
            raise SearchStatusWriteConflict("captured_cursor_mismatch")
        household_id, operation_id, turn_id, context_session_id = (
            _uuid(value) for value in (household_id, operation_id, turn_id, context_session_id)
        )
        now = self._now()
        admitted_at = _time(admitted_at, now)
        if (key.household_id, key.operation_id) != (household_id, operation_id):
            raise SearchStatusWriteConflict("admission_mismatch")
        self._coverage(uow)
        _, current = self._household(uow, household_id, now)
        if (
            current is None
            or current.key != key
            or current.turn_id != turn_id
            or current.admitted_at != admitted_at
        ):
            raise SearchStatusWriteConflict("admission_mismatch")
        self._prove(uow, current, now)
        session = current.session_id
        if session is None and current.route_id is not None:
            # A terminal summary minimizes session; the authentic canonical
            # source still must agree with the owner's ORIGINAL admission.
            session = self._route(uow, current.route_id, now).session_id
        if session != context_session_id:
            raise SearchStatusWriteConflict("admission_mismatch")

    def bind_reservation_in_uow(
        self,
        uow: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        expected_revision: int,
        ownership: SearchStatusMutationPermit,
        reservation_id: UUID,
        recorded_at: datetime,
    ) -> int:
        self._status.require_claim(ownership, uow)
        if (
            type(ownership) is not SearchStatusMutationPermit
            or type(key) is not SearchOperationKey
            or type(expected_revision) is not int
            or not 0 <= expected_revision < _MAX_INT
            or key != ownership._key
            or expected_revision != ownership._expected_revision
            or ownership._event != "bind_reservation"
            or ownership._owner_kind != "body"
            or ownership._sources != _SourceIds(reservation_id=reservation_id)
            or ownership._reservation_input is None
        ):
            raise SearchStatusWriteConflict("captured_reservation_mismatch")
        _uuid(reservation_id)
        now = self._now()
        _time(recorded_at, now)
        self._coverage(uow)
        _, current = self._household(uow, key.household_id, now)
        if current is None or current.key != key or current.revision != expected_revision:
            raise SearchStatusWriteConflict("current_cursor_mismatch")
        self._prove(uow, current, now)
        if (
            current.phase != "deciding"
            or current.validation
            or current.turn_id != ownership._turn_id
            or current.session_id != ownership._context_session_id
            or current.reservation_id is not None
            or current.route_id is not None
            or current.receipt_id is not None
        ):
            raise SearchStatusWriteConflict("reservation_precondition")
        accounting = self._accounting(
            uow, reservation_id, key.household_id, current.turn_id, None, now
        )
        prepared = _prepared_reservation_from_input(ownership._reservation_input)
        if prepared.reservation_id != reservation_id or prepared.created_at != recorded_at:
            raise SearchStatusWriteConflict("reservation_input_mismatch")
        _require_prepared_reservation_source(uow, prepared=prepared, evidence=self._budget_evidence)
        if (
            accounting.reservation_created_at != recorded_at
            or current.admitted_at is None
            or recorded_at < current.admitted_at
            or accounting.reservation_state not in {"reserved", "denied"}
            or accounting.provider_call_id is not None
            or accounting.cost_ledger_id is not None
        ):
            raise SearchStatusWriteConflict("reservation_source_mismatch")
        phase: SearchOperationPhase = (
            "reserved" if accounting.reservation_state == "reserved" else "deciding"
        )
        self._write_one(
            uow,
            "UPDATE search_status_current SET reservation_id=?,phase=?,revision=revision+1,"
            "transitioned_at=? WHERE household_id=? AND operation_id=? AND admission_sequence=? "
            "AND revision=? AND cleanup_complete=0",
            (
                reservation_id.bytes,
                phase,
                utc_storage(now),
                key.household_id.bytes,
                key.operation_id.bytes,
                key.admission_sequence,
                expected_revision,
            ),
        )
        revision = expected_revision + 1
        self._record_active_candidate(uow, ownership, key, revision, phase, ownership._sources)
        return revision

    def verify_bound_reservation_in_uow(
        self,
        uow: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        resulting_revision: int,
        reservation_id: UUID,
        recorded_at: datetime,
    ) -> None:
        if type(key) is not SearchOperationKey:
            raise SearchStatusWriteConflict("captured_cursor_mismatch")
        _integer(resulting_revision, 1)
        _uuid(reservation_id)
        now = self._now()
        _time(recorded_at, now)
        self._coverage(uow)
        _, current = self._household(uow, key.household_id, now)
        if (
            current is None
            or current.key != key
            or current.revision != resulting_revision
            or current.reservation_id != reservation_id
            or current.route_id is not None
            or current.receipt_id is not None
            or current.phase not in {"deciding", "reserved"}
            or current.validation
        ):
            raise SearchStatusWriteConflict("current_cursor_mismatch")
        proof = self._prove(uow, current, now)
        if (
            proof.reservation_created_at != recorded_at
            or proof.provider_call_id is not None
            or proof.cost_ledger_id is not None
        ):
            raise SearchStatusWriteConflict("reservation_source_mismatch")

    def bind_route_in_uow(
        self,
        uow: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        expected_revision: int,
        ownership: SearchStatusMutationPermit,
        route_authorization_id: UUID,
        budget_reservation_id: UUID,
        issued_at: datetime,
    ) -> int:
        self._status.require_claim(ownership, uow)
        if (
            type(key) is not SearchOperationKey
            or type(expected_revision) is not int
            or not 0 <= expected_revision < _MAX_INT
        ):
            raise SearchStatusWriteConflict("captured_route_mismatch")
        _uuid(route_authorization_id)
        _uuid(budget_reservation_id)
        now = self._now()
        _time(issued_at, now)
        self._coverage(uow)
        _, current = self._household(uow, key.household_id, now)
        if current is None or current.key != key or current.revision != expected_revision:
            raise SearchStatusWriteConflict("current_cursor_mismatch")
        self._prove(uow, current, now)
        route = self._route(uow, route_authorization_id, now)
        _require_route_input(
            route, key=key, expected_revision=expected_revision, ownership=ownership
        )
        if (
            current.phase != "reserved"
            or current.validation
            or current.route_id is not None
            or current.receipt_id is not None
            or current.reservation_id != budget_reservation_id
            or route.budget_reservation_id != budget_reservation_id
            or current.turn_id != route.turn_id
            or current.session_id != route.session_id
            or current.admitted_at is None
            or issued_at < current.admitted_at
            or route.issued_at != issued_at
            or route.expires_at <= now
            or self._index(uow, route_authorization_id, now) is not None
        ):
            raise SearchStatusWriteConflict("route_precondition")
        SqlSearchRouteAuthoritativePrerequisites._require_budget_reservation(uow, route, now)
        accounting = self._accounting(
            uow, budget_reservation_id, key.household_id, current.turn_id, route, now
        )
        if (
            accounting.reservation_state != "reserved"
            or accounting.provider_call_id is not None
            or accounting.cost_ledger_id is not None
        ):
            raise SearchStatusWriteConflict("route_source_mismatch")
        revision = expected_revision + 1
        self._write_one(
            uow,
            "INSERT INTO search_status_route_index "
            "(route_authorization_id,household_id,turn_id,reservation_id,issued_at,"
            "receipt_id,ordering_kind,operation_id,admission_sequence,revision,phase,"
            "validation_entered) VALUES(?,?,?,?,?,NULL,'admission_sequence',?,?,?,'reserved',0)",
            (
                route_authorization_id.bytes,
                key.household_id.bytes,
                current.turn_id.bytes,
                budget_reservation_id.bytes,
                utc_storage(issued_at),
                key.operation_id.bytes,
                key.admission_sequence,
                revision,
            ),
        )
        self._write_one(
            uow,
            "UPDATE search_status_current SET route_authorization_id=?,revision=revision+1,"
            "transitioned_at=? WHERE household_id=? AND operation_id=? AND admission_sequence=? "
            "AND revision=? AND cleanup_complete=0 AND route_authorization_id IS NULL",
            (
                route_authorization_id.bytes,
                utc_storage(now),
                key.household_id.bytes,
                key.operation_id.bytes,
                key.admission_sequence,
                expected_revision,
            ),
        )
        _, bound = self._household(uow, key.household_id, now)
        assert bound is not None
        self._prove(uow, bound, now)
        self._record_active_candidate(uow, ownership, key, revision, "reserved", ownership._sources)
        return revision

    def verify_bound_route_in_uow(
        self,
        uow: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        resulting_revision: int,
        route_authorization_id: UUID,
        budget_reservation_id: UUID,
        issued_at: datetime,
    ) -> None:
        if type(key) is not SearchOperationKey:
            raise SearchStatusWriteConflict("captured_cursor_mismatch")
        _integer(resulting_revision, 1)
        _uuid(route_authorization_id)
        _uuid(budget_reservation_id)
        now = self._now()
        _time(issued_at, now)
        self._coverage(uow)
        _, current = self._household(uow, key.household_id, now)
        if (
            current is None
            or current.key != key
            or current.revision != resulting_revision
            or current.route_id != route_authorization_id
            or current.reservation_id != budget_reservation_id
            or current.phase != "reserved"
            or current.validation
            or current.receipt_id is not None
        ):
            raise SearchStatusWriteConflict("current_cursor_mismatch")
        proof = self._prove(uow, current, now)
        if proof.route_issued_at != issued_at:
            raise SearchStatusWriteConflict("route_source_mismatch")

    def transition_in_uow(
        self,
        uow: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        expected_revision: int,
        phase: SearchOperationPhase,
        validation_entered: bool,
        event: SearchStatusTransitionEvent,
        ownership: SearchStatusMutationPermit,
    ) -> int:
        """Apply the closed active-body relation in the claimed original UoW."""
        self._status.claim(ownership, uow)
        if (
            type(ownership) is not SearchStatusMutationPermit
            or type(key) is not SearchOperationKey
            or type(expected_revision) is not int
            or not 0 <= expected_revision < _MAX_INT
            or key != ownership._key
            or expected_revision != ownership._expected_revision
        ):
            raise SearchStatusWriteConflict("captured_cursor_mismatch")
        _uuid(key.household_id)
        _uuid(key.operation_id)
        _integer(key.admission_sequence, 1)
        if (
            type(event) is not str
            or event != ownership._event
            or event
            not in {
                "decision_entered",
                "first_pass_entered",
                "validation_entered",
                "active_phase_refresh",
            }
            or type(phase) is not str
            or phase not in {"starting", "deciding", "reserved", "first_pass", "validating"}
            or type(validation_entered) is not bool
            or validation_entered != (phase == "validating")
            or ownership._owner_kind != "body"
        ):
            # Cleanup and terminal events require their separate actual writers.
            raise SearchStatusWriteConflict("unsupported_transition")
        now = self._now()
        self._coverage(uow)
        _, current = self._household(uow, key.household_id, now)
        if current is None or current.key != key or current.revision != expected_revision:
            raise SearchStatusWriteConflict("current_cursor_mismatch")
        self._prove(uow, current, now)
        if (
            current.turn_id != ownership._turn_id
            or current.session_id != ownership._context_session_id
            or current.phase not in {"starting", "deciding", "reserved", "first_pass", "validating"}
            or current.receipt_id is not None
            or (
                event == "decision_entered"
                and (
                    current.phase != "starting"
                    or phase != "deciding"
                    or current.reservation_id is not None
                )
            )
            or (
                event == "first_pass_entered"
                and (current.phase != "reserved" or phase != "first_pass")
            )
            or (
                event == "validation_entered"
                and (current.phase != "first_pass" or phase != "validating")
            )
            or (
                event == "active_phase_refresh"
                and (phase != current.phase or validation_entered != current.validation)
            )
        ):
            raise SearchStatusWriteConflict("transition_precondition")
        sources = _SourceIds(
            reservation_id=current.reservation_id,
            route_authorization_id=current.route_id,
        )
        if phase in {"first_pass", "validating"}:
            if current.route_id is None or current.reservation_id is None:
                raise SearchStatusWriteConflict("transition_source_mismatch")
            # Reopen actual canonical accounting, never accept caller source IDs
            # as proof. A consumed claim_begun call is valid first-pass evidence.
            route = self._route(uow, current.route_id, now)
            accounting = self._accounting(
                uow, current.reservation_id, key.household_id, current.turn_id, route, now
            )
            if accounting.reservation_outcome not in {"allow", "allow_soft_warning"}:
                raise SearchStatusWriteConflict("transition_source_mismatch")
            if phase == "validating":
                if (
                    accounting.reservation_state != "settled"
                    or accounting.transport_phase != "finished"
                    or accounting.provider_call_outcome != "succeeded"
                    or accounting.provider_call_id is None
                    or accounting.cost_ledger_id is None
                    or accounting.settled_at is None
                ):
                    raise SearchStatusWriteConflict("validation_source_mismatch")
                sources = _SourceIds(
                    reservation_id=current.reservation_id,
                    route_authorization_id=current.route_id,
                    provider_call_id=accounting.provider_call_id,
                    cost_ledger_id=accounting.cost_ledger_id,
                )
        if ownership._sources != sources:
            raise SearchStatusWriteConflict("transition_source_mismatch")
        # _household validates canonical admission/transition times <= now and
        # rejects cleanup_complete on every admitted active phase.
        self._write_one(
            uow,
            "UPDATE search_status_current SET phase=?,validation_entered=?,"
            "revision=revision+1,transitioned_at=? WHERE household_id=? "
            "AND operation_id=? AND admission_sequence=? AND revision=? "
            "AND cleanup_complete=0",
            (
                phase,
                int(validation_entered),
                utc_storage(now),
                key.household_id.bytes,
                key.operation_id.bytes,
                key.admission_sequence,
                expected_revision,
            ),
        )
        revision = expected_revision + 1
        if current.route_id is not None:
            self._write_one(
                uow,
                "UPDATE search_status_route_index SET phase=?,validation_entered=?,"
                "revision=revision+1 "
                "WHERE household_id=? AND operation_id=? AND admission_sequence=? AND revision=? "
                "AND route_authorization_id=? AND ordering_kind='admission_sequence' "
                "AND reservation_id=? AND turn_id=? AND phase=? AND validation_entered=? "
                "AND receipt_id IS NULL",
                (
                    phase,
                    int(validation_entered),
                    key.household_id.bytes,
                    key.operation_id.bytes,
                    key.admission_sequence,
                    expected_revision,
                    current.route_id.bytes,
                    current.reservation_id.bytes,
                    current.turn_id.bytes,
                    current.phase,
                    int(current.validation),
                ),
            )
            _, refreshed = self._household(uow, key.household_id, now)
            assert refreshed is not None
            self._prove(uow, refreshed, now)
        self._record_active_candidate(
            uow, ownership, key, revision, phase, sources, validation_entered=validation_entered
        )
        return revision

    def bind_receipt_in_uow(
        self,
        db: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        expected_revision: int,
        ownership: SearchStatusMutationPermit,
        route_authorization_id: UUID,
        receipt_id: UUID,
        decision_code: Literal["answered_with_citations", "no_accepted_public_sources"],
        occurred_at: datetime,
    ) -> int:
        self._status.require_claim(ownership, db)
        if (
            type(key) is not SearchOperationKey
            or type(expected_revision) is not int
            or not 0 <= expected_revision < _MAX_INT
            or ownership._key != key
            or ownership._expected_revision != expected_revision
            or ownership._event != "bind_receipt"
            or ownership._owner_kind != "body"
            or ownership._receipt_input is None
        ):
            raise SearchStatusWriteConflict("captured_receipt_mismatch")
        _uuid(route_authorization_id)
        _uuid(receipt_id)
        now = self._now()
        _time(occurred_at, now)
        self._coverage(db)
        _, current = self._household(db, key.household_id, now)
        if (
            current is None
            or current.key != key
            or current.revision != expected_revision
            or current.phase != "validating"
            or not current.validation
            or current.receipt_id is not None
            or current.route_id != route_authorization_id
            or current.turn_id != ownership._turn_id
            or current.session_id != ownership._context_session_id
        ):
            raise SearchStatusWriteConflict("receipt_precondition")
        route = self._route(db, route_authorization_id, now)
        self._match_route(current, route)
        assert current.reservation_id is not None
        accounting = self._accounting(
            db, current.reservation_id, key.household_id, current.turn_id, route, now
        )
        receipt = self._receipt(db, route, now)
        self._state(current, accounting, None)
        sources = _SourceIds(
            reservation_id=current.reservation_id,
            route_authorization_id=route_authorization_id,
            receipt_id=receipt_id,
            provider_call_id=accounting.provider_call_id,
            cost_ledger_id=accounting.cost_ledger_id,
        )
        if (
            receipt is None
            or receipt.receipt_id != receipt_id
            or receipt.outcome != decision_code
            or receipt.occurred_at != occurred_at
            or accounting.transport_phase != "finished"
            or accounting.provider_call_outcome != "succeeded"
            or accounting.settled_at != occurred_at
            or receipt.provider_call_id != accounting.provider_call_id
            or receipt.cost_ledger_id != accounting.cost_ledger_id
            or ownership._sources != sources
            or current.admitted_at is None
            or occurred_at < current.admitted_at
        ):
            raise SearchStatusWriteConflict("receipt_source_mismatch")
        phase: SearchOperationPhase = (
            "answered" if decision_code == "answered_with_citations" else "rejected"
        )
        self._write_one(
            db,
            "UPDATE search_status_current SET receipt_id=?,phase=?,context_session_id=NULL,"
            "revision=revision+1,transitioned_at=? WHERE household_id=? AND operation_id=? "
            "AND admission_sequence=? AND revision=? AND phase='validating' "
            "AND validation_entered=1 AND cleanup_complete=0 AND receipt_id IS NULL",
            (
                receipt_id.bytes,
                phase,
                utc_storage(now),
                key.household_id.bytes,
                key.operation_id.bytes,
                key.admission_sequence,
                expected_revision,
            ),
        )
        self._write_one(
            db,
            "UPDATE search_status_route_index SET receipt_id=?,phase=?,revision=revision+1 "
            "WHERE household_id=? AND operation_id=? AND admission_sequence=? AND revision=? "
            "AND route_authorization_id=? AND ordering_kind='admission_sequence' "
            "AND reservation_id=? AND turn_id=? AND phase='validating' "
            "AND validation_entered=1 AND receipt_id IS NULL",
            (
                receipt_id.bytes,
                phase,
                key.household_id.bytes,
                key.operation_id.bytes,
                key.admission_sequence,
                expected_revision,
                route_authorization_id.bytes,
                current.reservation_id.bytes,
                current.turn_id.bytes,
            ),
        )
        _, bound = self._household(db, key.household_id, now)
        assert bound is not None
        self._prove(db, bound, now)
        self._status._record_candidate(
            ownership,
            db,
            candidate=_Candidate(
                effect="cursor",
                key=key,
                revision=expected_revision + 1,
                phase=phase,
                validation_entered=True,
                cleanup_complete=False,
                sources=sources,
                terminal_source_kind="receipt",
                terminal_source_id=receipt_id,
                removed_source_fence=None,
                removed_operation_key=None,
                removed_operation_revision=None,
            ),
        )
        return expected_revision + 1

    def verify_bound_receipt_in_uow(
        self,
        db: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        resulting_revision: int,
        route_authorization_id: UUID,
        receipt_id: UUID,
        decision_code: Literal["answered_with_citations", "no_accepted_public_sources"],
        occurred_at: datetime,
    ) -> None:
        if type(key) is not SearchOperationKey:
            raise SearchStatusWriteConflict("captured_receipt_mismatch")
        _integer(resulting_revision, 1)
        _uuid(route_authorization_id)
        _uuid(receipt_id)
        now = self._now()
        _time(occurred_at, now)
        self._coverage(db)
        _, current = self._household(db, key.household_id, now)
        phase = {
            "answered_with_citations": "answered",
            "no_accepted_public_sources": "rejected",
        }.get(decision_code)
        if (
            current is None
            or current.key != key
            or current.revision != resulting_revision
            or current.route_id != route_authorization_id
            or current.receipt_id != receipt_id
            or current.phase != phase
            or not current.validation
            or current.session_id is not None
            or _read_one(
                db,
                "SELECT cleanup_complete FROM search_status_current WHERE household_id=?",
                (key.household_id.bytes,),
            )
            != (0,)
        ):
            raise SearchStatusWriteConflict("receipt_cursor_mismatch")
        proof = self._prove(db, current, now)
        if proof.receipt_occurred_at != occurred_at or proof.receipt_outcome != decision_code:
            raise SearchStatusWriteConflict("receipt_source_mismatch")

    @staticmethod
    def _write_one(uow: UnitOfWorkProtocol, sql: str, parameters: tuple[object, ...]) -> None:
        if uow.exec_driver_sql(sql, parameters).rowcount != 1:
            raise SearchStatusWriteConflict("write_predicate_mismatch")

    def _record_active_candidate(
        self,
        uow: UnitOfWorkProtocol,
        ownership: SearchStatusStartPermit | SearchStatusMutationPermit,
        key: SearchOperationKey,
        revision: int,
        phase: SearchOperationPhase,
        sources: _SourceIds,
        *,
        validation_entered: bool = False,
    ) -> None:
        self._status._record_candidate(
            ownership,
            uow,
            candidate=_Candidate(
                effect="cursor",
                key=key,
                revision=revision,
                phase=phase,
                validation_entered=validation_entered,
                cleanup_complete=False,
                sources=sources,
                terminal_source_kind=None,
                terminal_source_id=None,
                removed_source_fence=None,
                removed_operation_key=None,
                removed_operation_revision=None,
            ),
        )

    def install_legacy_index_in_uow(self, uow: UnitOfWorkProtocol) -> None:
        """Install or validate under the caller's quiesced, single transaction barrier."""
        now = self._now()
        fresh = self._coverage(uow, allow_incomplete=True) == "incomplete"
        if fresh:
            for table in (
                "search_status_route_index",
                "search_status_current",
                "search_status_household",
            ):
                _require(
                    _read_one(uow, f"SELECT 1 FROM {table} LIMIT 1") is None,
                    "coverage_mismatch",
                )
        route_count = receipt_count = 0
        for key, raw in self._settings_pages(uow, _ROUTE_PREFIX):
            route = self._parse_route(key, raw, now)
            self._accounting(
                uow, route.budget_reservation_id, route.household_id, route.turn_id, route, now
            )
            if fresh:
                # Writes deliberately bypass read-error translation. Caller rollback
                # owns SQL failures, including interruption after any page.
                uow.exec_driver_sql(
                    "INSERT INTO search_status_route_index "
                    "(route_authorization_id,household_id,turn_id,reservation_id,issued_at,"
                    "receipt_id,ordering_kind,operation_id,admission_sequence,revision,"
                    "phase,validation_entered) VALUES(?,?,?,?,?,NULL,'legacy_issue_time',"
                    "NULL,NULL,0,NULL,NULL)",
                    (
                        route.route_authorization_id.bytes,
                        route.household_id.bytes,
                        route.turn_id.bytes,
                        route.budget_reservation_id.bytes,
                        utc_storage(route.issued_at),
                    ),
                )
            else:
                indexed = self._index(uow, route.route_authorization_id, now)
                _require(indexed is not None, "coverage_mismatch")
                assert indexed is not None
                self._match_route(indexed, route)
            route_count += 1
        for key, raw in self._settings_pages(uow, _RECEIPT_PREFIX):
            try:
                receipt = parse_persisted_search_receipt(raw)
            except (PermissionError, TypeError, ValueError):
                raise SearchStatusSourceUnavailable("source_corrupt") from None
            _require(key == f"{_RECEIPT_PREFIX}{receipt.turn_id}", "source_binding")
            _require(
                receipt.mode == "controlled"
                and receipt.pass_count == 1
                and len(receipt.route_authorization_ids) == 1,
                "unsupported_source_contract",
            )
            indexed = self._index(uow, _uuid(receipt.route_authorization_ids[0]), now)
            _require(indexed is not None, "source_binding")
            assert indexed is not None and indexed.route_id is not None
            route = self._route(uow, indexed.route_id, now)
            self._match_route(indexed, route)
            verified = self._receipt(uow, route, now)
            _require(
                verified is not None and verified.receipt_id == receipt.receipt_id, "source_binding"
            )
            assert verified is not None
            if fresh:
                _require(indexed.receipt_id is None, "source_binding")
                result = uow.exec_driver_sql(
                    "UPDATE search_status_route_index SET receipt_id=? "
                    "WHERE route_authorization_id=? AND receipt_id IS NULL",
                    (verified.receipt_id.bytes, indexed.route_id.bytes),
                )
                _require(result.rowcount == 1, "coverage_mismatch")
            else:
                _require(indexed.receipt_id == verified.receipt_id, "source_binding")
            receipt_count += 1
        reverse_routes = reverse_receipts = 0
        cursor: bytes | None = None
        while True:
            predicate = "" if cursor is None else "WHERE route_authorization_id>? "
            rows = _read_mappings(
                uow,
                "SELECT * FROM search_status_route_index "
                f"{predicate}ORDER BY route_authorization_id LIMIT 256",
                () if cursor is None else (cursor,),
            )
            if not rows:
                break
            for raw_row in rows:
                indexed = _status_row(raw_row, now, current=False)
                if fresh:
                    _require(indexed.key is None, "coverage_mismatch")
                else:
                    self._validate_index_owner(uow, indexed, now)
                self._prove(uow, indexed, now)
                reverse_routes += 1
                reverse_receipts += indexed.receipt_id is not None
                assert indexed.route_id is not None
                cursor = indexed.route_id.bytes
        _require(
            (route_count, receipt_count) == (reverse_routes, reverse_receipts), "coverage_mismatch"
        )
        if fresh:
            result = uow.exec_driver_sql(
                "UPDATE search_status_coverage SET state='complete',installed_route_count=?,"
                "installed_receipt_count=? WHERE singleton=1 AND state='incomplete'",
                (route_count, receipt_count),
            )
            _require(result.rowcount == 1, "coverage_mismatch")
        else:
            # Historical installation counts are deliberately not lifetime totals.
            for table in ("search_status_household", "search_status_current"):
                cursor = None
                while True:
                    predicate = "" if cursor is None else "WHERE household_id>? "
                    household_rows = _read_many(
                        uow,
                        f"SELECT household_id FROM {table} {predicate}"
                        "ORDER BY household_id LIMIT 256",
                        () if cursor is None else (cursor,),
                    )
                    if not household_rows:
                        break
                    for (raw_id,) in household_rows:
                        household = _blob(raw_id)
                        assert household is not None
                        _, current = self._household(uow, household, now)
                        if current is not None:
                            self._prove(uow, current, now)
                        cursor = household.bytes

    def select_in_uow(
        self, uow: UnitOfWorkProtocol, *, household_id: UUID
    ) -> SearchStatusEvidence | None:
        household_id = _uuid(household_id)
        now = self._now()
        self._coverage(uow)
        watermark, current = self._household(uow, household_id, now)
        raw = _read_mapping(
            uow,
            "SELECT * FROM search_status_route_index WHERE household_id=? "
            "AND ordering_kind='admission_sequence' ORDER BY admission_sequence DESC LIMIT 1",
            (household_id.bytes,),
        )
        retained = None if raw is None else _status_row(raw, now, current=False)
        if retained is not None:
            assert retained.key is not None
            _require(
                watermark is not None and retained.key.admission_sequence <= watermark,
                "coverage_mismatch",
            )
            _require(retained.household_id == household_id, "source_binding")
            self._validate_index_owner(uow, retained, now)
            if current is not None and current.key == retained.key:
                self._same_copy(current, retained)
                retained = None
        selected = current
        if retained is not None:
            assert retained.key is not None
            if selected is None or (
                selected.key is not None
                and retained.key.admission_sequence > selected.key.admission_sequence
            ):
                selected = retained
        if selected is None:
            raw = _read_mapping(
                uow,
                "SELECT * FROM search_status_route_index WHERE household_id=? "
                "AND ordering_kind='legacy_issue_time' "
                "ORDER BY issued_at DESC,route_authorization_id DESC LIMIT 1",
                (household_id.bytes,),
            )
            if raw is not None:
                selected = _status_row(raw, now, current=False)
        if selected is None:
            _require(
                _read_one(
                    uow,
                    "SELECT 1 FROM search_status_route_index WHERE household_id=? LIMIT 1",
                    (household_id.bytes,),
                )
                is None,
                "coverage_mismatch",
            )
            return None
        _require(selected.household_id == household_id, "source_binding")
        return self._prove(uow, selected, now)

    def _now(self) -> datetime:
        try:
            value = self._clock.now()
            _require(
                type(value) is datetime
                and value.tzinfo is not None
                and value.utcoffset() is not None
            )
            return value.astimezone(UTC)
        except (TypeError, ValueError, OverflowError):
            raise SearchStatusSourceUnavailable("source_corrupt") from None

    @staticmethod
    def _coverage(uow: UnitOfWorkProtocol, *, allow_incomplete: bool = False) -> str:
        rows = _read_mappings(uow, "SELECT * FROM search_status_coverage LIMIT 2")
        _require(bool(rows), "coverage_missing")
        _require(len(rows) == 1, "coverage_mismatch")
        row = rows[0]
        for field, expected in (
            ("singleton", 1),
            ("projection_version", 1),
            ("writer_protocol_version", 1),
            ("admission_baseline", 0),
        ):
            _require(type(row[field]) is int and row[field] == expected, "coverage_version")
        state = row["state"]
        _require(type(state) is str and state in {"complete", "incomplete"}, "coverage_mismatch")
        if state == "incomplete":
            _require(
                row["installed_route_count"] is None and row["installed_receipt_count"] is None,
                "coverage_mismatch",
            )
            _require(allow_incomplete, "coverage_incomplete")
        else:
            for field in ("installed_route_count", "installed_receipt_count"):
                _integer(row[field])
        return cast(str, state)

    @staticmethod
    def _settings_pages(uow: UnitOfWorkProtocol, prefix: str) -> Iterator[tuple[str, object]]:
        cursor = ""
        while True:
            # Only the two fixed private prefixes reach this SQL; GLOB includes
            # malformed suffixes, which canonical full-key validation must see.
            rows = _read_many(
                uow,
                f"SELECT key,value_json FROM runtime_settings WHERE key GLOB '{prefix}*' "
                "AND key>? ORDER BY key COLLATE BINARY LIMIT 256",
                (cursor,),
            )
            if not rows:
                return
            for key, raw in rows:
                _require(type(key) is str and key > cursor)
                yield key, raw
                cursor = key

    @staticmethod
    def _parse_route(key: str, raw: object, now: datetime) -> SearchRouteAuthorization:
        try:
            route = parse_persisted_search_route_authorization(raw)
        except (PermissionError, TypeError, ValueError):
            raise SearchStatusSourceUnavailable("source_corrupt") from None
        for value in (
            route.route_authorization_id,
            route.household_id,
            route.turn_id,
            route.budget_reservation_id,
            route.session_id,
        ):
            _uuid(value)
        _require(key == f"{_ROUTE_PREFIX}{route.route_authorization_id}", "source_binding")
        # The canonical contract parser uses its own zero-offset tzinfo value.
        # Normalize that already canonical source to the evidence UTC primitive.
        _time(route.issued_at.astimezone(UTC), now)
        return route

    def _route(
        self, uow: UnitOfWorkProtocol, route_id: UUID, now: datetime
    ) -> SearchRouteAuthorization:
        key = f"{_ROUTE_PREFIX}{route_id}"
        row = _read_one(uow, "SELECT value_json FROM runtime_settings WHERE key=?", (key,))
        _require(row is not None, "source_missing")
        assert row is not None
        return self._parse_route(key, row[0], now)

    @staticmethod
    def _match_route(row: _StatusRow, route: SearchRouteAuthorization) -> None:
        _require(
            (row.household_id, row.turn_id, row.route_id, row.reservation_id)
            == (
                route.household_id,
                route.turn_id,
                route.route_authorization_id,
                route.budget_reservation_id,
            ),
            "source_binding",
        )
        if row.issued_at is not None:
            _require(row.issued_at == route.issued_at, "source_binding")
        if row.session_id is not None:
            _require(row.session_id == route.session_id, "source_binding")

    @staticmethod
    def _index(uow: UnitOfWorkProtocol, route_id: UUID, now: datetime) -> _StatusRow | None:
        raw = _read_mapping(
            uow,
            "SELECT * FROM search_status_route_index WHERE route_authorization_id=?",
            (route_id.bytes,),
        )
        return None if raw is None else _status_row(raw, now, current=False)

    @staticmethod
    def _same_copy(current: _StatusRow, index: _StatusRow) -> None:
        _require(
            (
                current.key,
                current.household_id,
                current.turn_id,
                current.revision,
                current.phase,
                current.validation,
                current.route_id,
                current.reservation_id,
                current.receipt_id,
            )
            == (
                index.key,
                index.household_id,
                index.turn_id,
                index.revision,
                index.phase,
                index.validation,
                index.route_id,
                index.reservation_id,
                index.receipt_id,
            ),
            "coverage_mismatch",
        )

    def _household(
        self, uow: UnitOfWorkProtocol, household_id: UUID, now: datetime
    ) -> tuple[int | None, _StatusRow | None]:
        pointer = _read_mapping(
            uow,
            "SELECT * FROM search_status_household WHERE household_id=?",
            (household_id.bytes,),
        )
        raw = _read_mapping(
            uow,
            "SELECT * FROM search_status_current WHERE household_id=?",
            (household_id.bytes,),
        )
        if pointer is None:
            _require(raw is None, "coverage_mismatch")
            return None, None
        _require(_blob(pointer["household_id"]) == household_id, "coverage_mismatch")
        watermark = _integer(pointer["last_sequence"])
        operation = _blob(pointer["current_operation_id"], optional=True)
        sequence = pointer["current_sequence"]
        if operation is None:
            _require(sequence is None and raw is None, "coverage_mismatch")
            return watermark, None
        sequence = _integer(sequence, 1)
        _require(sequence <= watermark and raw is not None, "coverage_mismatch")
        assert raw is not None
        current = _status_row(raw, now, current=True)
        _require(
            current.key == SearchOperationKey(household_id, operation, sequence),
            "coverage_mismatch",
        )
        if current.route_id is not None:
            indexed = self._index(uow, current.route_id, now)
            _require(indexed is not None, "coverage_mismatch")
            assert indexed is not None
            self._same_copy(current, indexed)
            self._match_route(indexed, self._route(uow, current.route_id, now))
        else:
            _require(
                _read_one(
                    uow,
                    "SELECT 1 FROM search_status_route_index WHERE operation_id=? LIMIT 1",
                    (operation.bytes,),
                )
                is None,
                "coverage_mismatch",
            )
        return watermark, current

    def _validate_index_owner(
        self, uow: UnitOfWorkProtocol, row: _StatusRow, now: datetime
    ) -> None:
        watermark, current = self._household(uow, row.household_id, now)
        if row.key is not None:
            _require(
                watermark is not None and row.key.admission_sequence <= watermark,
                "coverage_mismatch",
            )
            if current is not None:
                assert current.key is not None
                if current.key.admission_sequence == row.key.admission_sequence:
                    self._same_copy(current, row)
            if current is None or current.key != row.key:
                # A summary is replaceable only after source-backed terminal
                # completion. Active retained metadata cannot lose its owner.
                _require(row.phase in _TERMINAL, "coverage_mismatch")
            other = _read_one(
                uow,
                "SELECT household_id,admission_sequence FROM search_status_current "
                "WHERE operation_id=?",
                (row.key.operation_id.bytes,),
            )
            if other is not None:
                _require(
                    (_blob(other[0]), _integer(other[1], 1))
                    == (row.household_id, row.key.admission_sequence),
                    "coverage_mismatch",
                )

    def _accounting(
        self,
        uow: UnitOfWorkProtocol,
        reservation: UUID,
        household: UUID,
        turn: UUID,
        route: SearchRouteAuthorization | None,
        now: datetime,
    ) -> VerifiedSearchAccounting:
        try:
            value = verify_search_accounting_in_uow(
                uow,
                reservation_id=reservation,
                household_id=household,
                turn_id=turn,
                route=route,
                budget_evidence=self._budget_evidence,
                now=now,
            )
        except SearchSourceVerificationError as error:
            raise SearchStatusSourceUnavailable(error.args[0]) from None
        _require(type(value) is VerifiedSearchAccounting)
        _require(_uuid(value.reservation_id) == reservation, "source_binding")
        for identity in (value.provider_call_id, value.cost_ledger_id):
            if identity is not None:
                _uuid(identity)
        for date in (
            value.reservation_created_at,
            value.provider_call_finished_at,
            value.settled_at,
        ):
            if date is not None:
                _time(date, now)
        _time(value.reservation_created_at, now)
        _integer(value.reserved_micros_sgd, 0, MAX_CHARGE_MICROS_SGD)
        if value.charged_micros_sgd is not None:
            _integer(value.charged_micros_sgd, 0, MAX_CHARGE_MICROS_SGD)
        for literal, choices in (
            (value.reservation_state, {"denied", "reserved", "sent", "settled", "released"}),
            (
                value.reservation_outcome,
                {
                    "allow",
                    "allow_soft_warning",
                    "deny_hard_limit",
                    "deny_unknown_price",
                    "deny_cloud_egress_frozen",
                },
            ),
            (
                value.transport_phase,
                {
                    "not_claimed",
                    "claim_begun",
                    "marked_sent",
                    "network_invocation_starting",
                    "finished",
                },
            ),
        ):
            _require(type(literal) is str and literal in choices)
        if value.provider_call_outcome is not None:
            _require(
                type(value.provider_call_outcome) is str
                and value.provider_call_outcome
                in {"started", "succeeded", "failed", "cancelled", "ambiguous"}
            )
        return value

    def _receipt(
        self, uow: UnitOfWorkProtocol, route: SearchRouteAuthorization, now: datetime
    ) -> VerifiedSearchReceipt | None:
        try:
            value = verify_persisted_search_receipt_in_uow(
                uow,
                route=route,
                budget_evidence=self._budget_evidence,
                now=now,
            )
        except SearchSourceVerificationError as error:
            raise SearchStatusSourceUnavailable(error.args[0]) from None
        if value is not None:
            _require(type(value) is VerifiedSearchReceipt)
            for identity in (
                value.receipt_id,
                value.route_authorization_id,
                value.turn_id,
                value.reservation_id,
                value.provider_call_id,
                value.cost_ledger_id,
            ):
                _uuid(identity)
            _time(value.occurred_at, now)
            _require(
                type(value.outcome) is str
                and value.outcome in {"answered_with_citations", "no_accepted_public_sources"}
            )
            _require(
                (value.route_authorization_id, value.turn_id, value.reservation_id)
                == (route.route_authorization_id, route.turn_id, route.budget_reservation_id),
                "source_binding",
            )
        return value

    def _prove(
        self, uow: UnitOfWorkProtocol, row: _StatusRow, now: datetime
    ) -> SearchStatusEvidence:
        route = None if row.route_id is None else self._route(uow, row.route_id, now)
        if route is not None:
            self._match_route(row, route)
        accounting = (
            None
            if row.reservation_id is None
            else self._accounting(
                uow, row.reservation_id, row.household_id, row.turn_id, route, now
            )
        )
        raw_receipt = _read_one(
            uow,
            "SELECT value_json FROM runtime_settings WHERE key=?",
            (f"{_RECEIPT_PREFIX}{row.turn_id}",),
        )
        _require((raw_receipt is None) == (row.receipt_id is None), "source_binding")
        receipt = None
        if raw_receipt is not None:
            _require(route is not None, "source_binding")
            assert route is not None
            receipt = self._receipt(uow, route, now)
            _require(receipt is not None and receipt.receipt_id == row.receipt_id, "source_binding")
            assert receipt is not None and accounting is not None
            _require(
                (receipt.provider_call_id, receipt.cost_ledger_id, receipt.occurred_at)
                == (accounting.provider_call_id, accounting.cost_ledger_id, accounting.settled_at),
                "source_binding",
            )
        if row.key is not None:
            self._state(row, accounting, receipt)
        if row.admitted_at is not None:
            assert row.transitioned_at is not None
            for source_time in (
                None if route is None else route.issued_at,
                None if accounting is None else accounting.reservation_created_at,
                None if receipt is None else receipt.occurred_at,
                None if not row.validation or accounting is None else accounting.settled_at,
            ):
                if source_time is not None:
                    _require(
                        row.admitted_at <= source_time <= row.transitioned_at, "source_binding"
                    )
        return SearchStatusEvidence(
            ordering_kind="legacy_issue_time" if row.key is None else "admission_sequence",
            operation_key=row.key,
            legacy_route_key=(
                LegacySearchRouteKey(row.household_id, row.route_id)
                if row.key is None and row.route_id is not None
                else None
            ),
            admission_sequence=None if row.key is None else row.key.admission_sequence,
            revision=row.revision,
            phase=row.phase,
            validation_entered=row.validation,
            turn_id=row.turn_id,
            route_authorization_id=row.route_id,
            reservation_id=row.reservation_id,
            provider_call_id=None if accounting is None else accounting.provider_call_id,
            cost_ledger_id=None if accounting is None else accounting.cost_ledger_id,
            search_receipt_id=None if receipt is None else receipt.receipt_id,
            decision_audit_receipt_id=None,
            receipt_outcome=None if receipt is None else receipt.outcome,
            admitted_at=row.admitted_at,
            route_issued_at=None if route is None else route.issued_at.astimezone(UTC),
            reservation_created_at=None
            if accounting is None
            else accounting.reservation_created_at,
            provider_call_finished_at=None
            if accounting is None
            else accounting.provider_call_finished_at,
            settled_at=None if accounting is None else accounting.settled_at,
            receipt_occurred_at=None if receipt is None else receipt.occurred_at,
            decision_audit_occurred_at=None,
            transitioned_at=row.transitioned_at,
        )

    @staticmethod
    def _state(
        row: _StatusRow,
        accounting: VerifiedSearchAccounting | None,
        receipt: VerifiedSearchReceipt | None,
    ) -> None:
        phase = row.phase
        if row.validation:
            # The monotonic bit originates at successful terminal accounting,
            # and keeps that prerequisite when the owner enters closing.
            _require(
                accounting is not None
                and accounting.reservation_state == "settled"
                and accounting.provider_call_outcome == "succeeded",
                "accounting_unavailable",
            )
        if phase == "starting":
            _require(accounting is None and row.route_id is None and not row.validation)
        elif phase == "deciding":
            _require(
                row.route_id is None
                and not row.validation
                and (accounting is None or accounting.reservation_state == "denied")
            )
        elif phase in {"reserved", "first_pass", "validating"}:
            _require(
                accounting is not None
                and accounting.reservation_outcome in {"allow", "allow_soft_warning"}
            )
            if phase == "reserved":
                _require(not row.validation)
            else:
                _require(row.route_id is not None)
                _require(row.validation == (phase == "validating"))
            if phase == "validating":
                assert accounting is not None
                _require(
                    accounting.reservation_state == "settled"
                    and accounting.provider_call_outcome == "succeeded",
                    "accounting_unavailable",
                )
        elif phase in {"answered", "rejected"}:
            _require(receipt is not None and row.validation is True)
            assert receipt is not None
            _require(
                receipt.outcome
                == (
                    "answered_with_citations"
                    if phase == "answered"
                    else "no_accepted_public_sources"
                ),
                "source_binding",
            )
        elif phase in {"no_web", "interrupted", "failed"}:
            # Enforced-null audit slots cannot prove the approved terminal event.
            raise SearchStatusSourceUnavailable("pending_recovery")
        else:
            _require(phase == "closing")
        _require(phase in {"answered", "rejected"} or receipt is None)
