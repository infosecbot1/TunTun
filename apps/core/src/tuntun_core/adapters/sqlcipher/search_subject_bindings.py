from __future__ import annotations

import base64
import hmac
import re
from dataclasses import dataclass
from datetime import datetime
from typing import cast
from uuid import UUID

from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.search import SearchRouteAuthorization
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.search.status_lifecycle import SearchOperationKey
from tuntun_core.services.search.subject_binding import SearchSubjectSnapshot
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

_PURPOSE = "search.operation-subject-binding.v1"
_FIELDS = (
    "operation_id",
    "household_id",
    "admission_sequence",
    "turn_id",
    "binding_kind",
    "subject_id",
    "subject_authority_generation",
    "profile_class",
    "process_epoch",
    "admitted_at",
    "integrity_key_id",
    "integrity_hmac",
)


def _require(ok: bool) -> None:
    if not ok:
        raise PermissionError("search_operation_subject_unavailable")


def _uuid(value: object) -> UUID:
    _require(type(value) is bytes and len(value) == 16)
    result = UUID(bytes=cast(bytes, value))
    _require(result.int != 0)
    return result


def _positive(value: object) -> int:
    _require(type(value) is int and 1 <= value <= (1 << 63) - 1)
    return cast(int, value)


@dataclass(frozen=True, slots=True)
class SearchOperationSubjectBinding:
    key: SearchOperationKey
    turn_id: UUID
    kind: str
    subject_id: UUID | None
    generation: int | None
    profile_class: ProfileClass
    process_epoch: UUID
    admitted_at: datetime


class SqlSearchSubjectBindings:
    def __init__(self, evidence: BudgetEvidenceService) -> None:
        if type(evidence) is not BudgetEvidenceService:
            raise TypeError("exact_budget_evidence_required")
        root, key_id = evidence._root, evidence._key_id
        if (
            type(root) is not bytes
            or len(root) != 32
            or type(key_id) is not str
            or re.fullmatch(r"[A-Za-z0-9_.:-]{8,128}", key_id) is None
        ):
            raise ValueError("search_operation_subject_key_invalid")
        self._root, self._key_id = root, key_id

    def _mac(self, values: tuple[object, ...]) -> bytes:
        # Decimal strings preserve the full signed64 range beyond JSON's safe
        # integer range. Every persisted field except the MAC is authenticated.
        body = {
            name: value.hex()
            if type(value) is bytes
            else str(value)
            if type(value) is int
            else value
            for name, value in zip(_FIELDS[:-1], values, strict=True)
        }
        commitment = commit_private(
            self._root, self._key_id, _PURPOSE, canonical_mapping_bytes(body)
        )
        return base64.b64decode(commitment.value_b64, validate=True)

    def insert(
        self,
        tx: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        subject: SearchSubjectSnapshot,
        epoch: UUID,
        admitted_at: datetime,
    ) -> None:
        _require(type(subject) is SearchSubjectSnapshot and type(epoch) is UUID and epoch.int != 0)
        _require(subject.household_id == key.household_id)
        values: tuple[object, ...] = (
            key.operation_id.bytes,
            key.household_id.bytes,
            key.admission_sequence,
            subject.turn_id.bytes,
            subject.kind,
            None if subject.subject_id is None else str(subject.subject_id),
            subject.subject_authority_generation,
            subject.profile_class.value,
            epoch.bytes,
            utc_storage(admitted_at),
            self._key_id,
        )
        tx.exec_driver_sql(
            "INSERT INTO search_operation_subject_bindings (" + ",".join(_FIELDS) + ") "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (*values, self._mac(values)),
        )
        self.require(tx, key=key, turn_id=subject.turn_id, admitted_at=admitted_at)

    def require(
        self,
        tx: UnitOfWorkProtocol,
        *,
        key: SearchOperationKey,
        turn_id: UUID,
        admitted_at: datetime | None,
        route: SearchRouteAuthorization | None = None,
    ) -> SearchOperationSubjectBinding:
        raw = tx.exec_driver_sql(
            "SELECT "
            + ",".join(_FIELDS)
            + " FROM search_operation_subject_bindings WHERE operation_id=?",
            (key.operation_id.bytes,),
        ).one_or_none()
        _require(raw is not None)
        assert raw is not None
        values = tuple(raw)
        try:
            operation, household = _uuid(values[0]), _uuid(values[1])
            sequence, turn = _positive(values[2]), _uuid(values[3])
            kind, subject_raw, generation = values[4:7]
            _require(type(kind) is str and kind in {"verified", "guest"})
            _require(type(values[7]) is str)
            profile_class = ProfileClass(values[7])
            epoch = _uuid(values[8])
            _require(type(values[9]) is str)
            admitted = parse_utc_storage(values[9])
            _require(utc_storage(admitted) == values[9])
            _require(type(values[10]) is str and values[10] == self._key_id)
            _require(type(values[11]) is bytes and len(values[11]) == 32)
            subject_id = None
            if kind == "guest":
                _require(
                    subject_raw is None
                    and generation is None
                    and profile_class is ProfileClass.GUEST
                )
            else:
                _require(type(subject_raw) is str)
                subject_id = UUID(subject_raw)
                _require(subject_id.int != 0 and str(subject_id) == subject_raw)
                generation = _positive(generation)
                _require(profile_class is not ProfileClass.GUEST)
            _require(hmac.compare_digest(values[11], self._mac(values[:-1])))
            observed_key = SearchOperationKey(household, operation, sequence)
            _require(observed_key == key and turn == turn_id)
            _require(admitted_at is None or admitted == admitted_at)
            if route is not None:
                _require(
                    kind == "verified"
                    and route.subject_id == subject_id
                    and route.subject_authority_generation == generation
                    and route.household_id == household
                    and route.turn_id == turn
                    and route.issued_at >= admitted
                )
        except (ValueError, TypeError, OverflowError) as error:
            raise PermissionError("search_operation_subject_unavailable") from error
        return SearchOperationSubjectBinding(
            observed_key,
            turn,
            kind,
            subject_id,
            cast(int | None, generation),
            profile_class,
            epoch,
            admitted,
        )
