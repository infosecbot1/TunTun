"""Immutable process-local observation of one search operation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from threading import Lock
from typing import Literal
from uuid import UUID

SearchOperationPhase = Literal[
    "starting",
    "deciding",
    "reserved",
    "first_pass",
    "validating",
    "answered",
    "rejected",
    "no_web",
    "closing",
    "interrupted",
    "failed",
]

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


_PHASES = frozenset(
    {
        "starting",
        "deciding",
        "reserved",
        "first_pass",
        "validating",
        "answered",
        "rejected",
        "no_web",
        "closing",
        "interrupted",
        "failed",
    }
)
_KEYLESS_PHASES = frozenset({"starting", "closing", "interrupted", "failed"})
_REJECTION_CODE = "search_status_publication_rejected"


def _require_uuid(value: object, field: str) -> UUID:
    if type(value) is not UUID:
        raise TypeError(f"{field}_type")
    if value.int == 0:
        raise ValueError(f"{field}_nil")
    return value


def _reject() -> None:
    raise PermissionError(_REJECTION_CODE)


@dataclass(frozen=True, slots=True)
class SearchOperationKey:
    household_id: UUID
    operation_id: UUID
    admission_sequence: int

    def __post_init__(self) -> None:
        _require_uuid(self.household_id, "household_id")
        _require_uuid(self.operation_id, "operation_id")
        if type(self.admission_sequence) is not int:
            raise TypeError("admission_sequence_type")
        if self.admission_sequence < 1:
            raise ValueError("admission_sequence_range")


@dataclass(frozen=True, slots=True)
class SearchOperationObservation:
    process_epoch: UUID
    revision: int
    key: SearchOperationKey | None
    phase: SearchOperationPhase | None

    def __post_init__(self) -> None:
        _require_uuid(self.process_epoch, "process_epoch")
        if type(self.revision) is not int:
            raise TypeError("revision_type")
        if self.revision < 0:
            raise ValueError("revision_range")
        if self.key is not None and type(self.key) is not SearchOperationKey:
            raise TypeError("key_type")
        if self.phase is not None:
            if type(self.phase) is not str:
                raise TypeError("phase_type")
            if self.phase not in _PHASES:
                raise ValueError("phase_value")
        if self.key is None:
            if self.phase is not None and self.phase not in _KEYLESS_PHASES:
                raise ValueError("keyless_phase")
        elif self.phase is None:
            raise ValueError("keyed_phase_required")


@dataclass(frozen=True, slots=True, init=False, eq=False, repr=False)
class _SearchOperationPublication:
    """Opaque writer identity issued only by ``SearchStatusLifecycle.begin``."""

    _issuer: SearchStatusLifecycle
    _process_epoch: UUID
    _household_id: UUID
    _operation_id: UUID
    _identity: _SearchOperationPublication

    def __init__(self) -> None:
        raise TypeError("search_status_publication_opaque")


def citation_from_evidence(
    *,
    receipt_outcome: Literal["answered_with_citations", "no_accepted_public_sources"] | None,
    validation_entered: bool | None,
) -> Literal["not_started", "partial", "validated", "rejected", "unavailable"]:
    """Reduce verified receipt or legacy validation evidence to citation state."""

    if receipt_outcome is not None:
        if type(receipt_outcome) is not str:
            raise TypeError("receipt_outcome_type")
        if receipt_outcome not in {
            "answered_with_citations",
            "no_accepted_public_sources",
        }:
            raise ValueError("receipt_outcome_value")
    if validation_entered is not None and type(validation_entered) is not bool:
        raise TypeError("validation_entered_type")

    if receipt_outcome == "answered_with_citations":
        return "validated"
    if receipt_outcome == "no_accepted_public_sources":
        return "rejected"
    if validation_entered is None:
        return "unavailable"
    return "partial" if validation_entered else "not_started"


def legacy_display_key(
    issued_at: datetime,
    route_id: UUID,
) -> tuple[datetime, bytes]:
    """Normalize a legacy route's display ordering key."""

    if type(issued_at) is not datetime:
        raise TypeError("issued_at_type")
    _require_uuid(route_id, "route_id")
    if issued_at.tzinfo is None or issued_at.utcoffset() is None:
        raise ValueError("issued_at_naive")
    return issued_at.astimezone(UTC), route_id.bytes


class SearchStatusLifecycle:
    def __init__(self, process_epoch: UUID) -> None:
        self._process_epoch = _require_uuid(process_epoch, "process_epoch")
        self._lock = Lock()
        self._current = SearchOperationObservation(process_epoch, 0, None, None)
        self._active: _SearchOperationPublication | None = None

    def observe(self) -> SearchOperationObservation:
        with self._lock:
            return self._current

    def begin(
        self,
        expected: SearchOperationObservation,
        *,
        household_id: UUID,
        operation_id: UUID,
    ) -> tuple[_SearchOperationPublication, SearchOperationObservation]:
        with self._lock:
            self._require_expected(expected)
            bound_household_id = _require_uuid(household_id, "household_id")
            bound_operation_id = _require_uuid(operation_id, "operation_id")
            if self._active is not None or expected.key is not None or expected.phase is not None:
                _reject()

            publication = object.__new__(_SearchOperationPublication)
            object.__setattr__(publication, "_issuer", self)
            object.__setattr__(publication, "_process_epoch", self._process_epoch)
            object.__setattr__(publication, "_household_id", bound_household_id)
            object.__setattr__(publication, "_operation_id", bound_operation_id)
            object.__setattr__(publication, "_identity", publication)
            current = SearchOperationObservation(
                self._process_epoch,
                self._current.revision + 1,
                None,
                "starting",
            )
            self._active = publication
            self._current = current
            return publication, current

    def attach_committed_key(
        self,
        publication: _SearchOperationPublication,
        expected: SearchOperationObservation,
        key: SearchOperationKey,
    ) -> SearchOperationObservation:
        with self._lock:
            self._require_expected(expected)
            self._require_publication(publication)
            if type(key) is not SearchOperationKey:
                raise TypeError("key_type")
            if expected.key is not None or expected.phase != "starting":
                _reject()
            if (
                key.household_id != publication._household_id
                or key.operation_id != publication._operation_id
            ):
                _reject()

            current = SearchOperationObservation(
                self._process_epoch,
                self._current.revision + 1,
                key,
                "starting",
            )
            self._current = current
            return current

    def publish_phase(
        self,
        publication: _SearchOperationPublication,
        expected: SearchOperationObservation,
        *,
        key: SearchOperationKey | None,
        phase: SearchOperationPhase,
    ) -> SearchOperationObservation:
        with self._lock:
            self._require_expected(expected)
            self._require_publication(publication)
            if key is not None and type(key) is not SearchOperationKey:
                raise TypeError("key_type")
            if phase is None:
                raise TypeError("phase_type")
            current = SearchOperationObservation(
                self._process_epoch,
                self._current.revision + 1,
                key,
                phase,
            )
            if key != expected.key:
                _reject()
            self._current = current
            return current

    def reset(
        self,
        publication: _SearchOperationPublication,
        expected: SearchOperationObservation,
        *,
        key: SearchOperationKey | None,
    ) -> SearchOperationObservation:
        with self._lock:
            self._require_expected(expected)
            self._require_publication(publication)
            if key is not None and type(key) is not SearchOperationKey:
                raise TypeError("key_type")
            if key != expected.key:
                _reject()
            current = SearchOperationObservation(
                self._process_epoch,
                self._current.revision + 1,
                None,
                None,
            )
            self._current = current
            self._active = None
            return current

    def _require_expected(self, expected: SearchOperationObservation) -> None:
        if type(expected) is not SearchOperationObservation:
            raise TypeError("expected_type")
        if expected.process_epoch != self._process_epoch or expected != self._current:
            _reject()

    def _require_publication(self, publication: _SearchOperationPublication) -> None:
        if type(publication) is not _SearchOperationPublication:
            raise TypeError("publication_type")
        if (
            publication._issuer is not self
            or publication._process_epoch != self._process_epoch
            or publication._identity is not publication
            or publication is not self._active
        ):
            _reject()
