"""Bounded scalar approval snapshots in the caller-owned transaction."""

from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import cast
from uuid import UUID

from sqlalchemy.engine import RowMapping
from tuntun_core.adapters.sqlcipher.owner_approval_history import (
    ApprovalHistoryData,
    ApprovalSupportSelectionData,
    HistoryFields,
    HistoryScalar,
)
from tuntun_core.services.storage_time import parse_utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

_LIMIT = 4096
_BATCH = 128
_COLUMNS = {
    "action": (
        "id AS request_id,1 AS version,household_id,subject_id AS actor_subject_id,"
        "subject_authority_generation AS actor_authority_generation,resource_type,resource_id,"
        "resource_scope,session_id,turn_id,idempotency_key,origin,action_name AS action,"
        "required_assurance,policy_version,parameter_commitment_key_id,parameter_commitment_hmac,"
        "created_at,expires_at,status,execution_receipt_id,approval_evidence_format"
    ),
    "memory": (
        "proposal_id AS request_id,proposal_version AS version,household_id,actor_subject_id,"
        "subject_id AS target_subject_id,session_id,turn_id,idempotency_key,operation,"
        "target_memory_id,expected_memory_version,sensitivity,created_at,expires_at,status,"
        "decided_at,decided_by_subject_id,decision_grant_id,approval_evidence_format"
    ),
    "prepared": (
        "id,proposal_id,grant_id,claim_id,provider_name,receipt_id,state,admin_session_id,"
        "idempotency_key,created_at,expires_at,executed_at"
    ),
    "claim": (
        "id AS claim_id,proposal_id,grant_id,provider_name,state,receipt_id,created_at,"
        "sent_at,finished_at"
    ),
    "receipt": (
        "id,proposal_id,household_id,action_name,resource_scope,resource_id,idempotency_key,"
        "outcome,occurred_at"
    ),
    "grant": "id,household_id,subject_id,consumed_at",
    "enrollment": "e.id,s.household_id AS household_id,e.subject_id,e.auth_receipt_id",
    "request_evidence": "request_id,request_version,payload,key_id,mac",
    "event_evidence": "request_id,request_version,payload,key_id,mac,record_kind",
}
_TABLES = {
    "action": "action_proposals",
    "memory": "memory_proposals",
    "prepared": "prepared_mutations",
    "claim": "action_execution_claims",
    "receipt": "action_receipts",
    "grant": "authentication_grants",
    "enrollment": "enrollment_sessions e LEFT JOIN subjects s ON s.id=e.subject_id",
}
_NULLABLE = {
    "action": {
        "actor_subject_id",
        "actor_authority_generation",
        "resource_id",
        "execution_receipt_id",
    },
    "memory": {
        "target_memory_id",
        "expected_memory_version",
        "decided_at",
        "decided_by_subject_id",
        "decision_grant_id",
    },
    "prepared": {"grant_id", "claim_id", "provider_name", "receipt_id", "executed_at"},
    "claim": {"receipt_id", "sent_at", "finished_at"},
    "receipt": {"resource_id"},
    "grant": {"consumed_at"},
}
_UUID_FIELDS = frozenset(
    {
        "id",
        "request_id",
        "household_id",
        "actor_subject_id",
        "target_subject_id",
        "subject_id",
        "resource_id",
        "session_id",
        "turn_id",
        "idempotency_key",
        "execution_receipt_id",
        "target_memory_id",
        "decided_by_subject_id",
        "decision_grant_id",
        "proposal_id",
        "grant_id",
        "claim_id",
        "receipt_id",
        "admin_session_id",
        "auth_receipt_id",
    }
)
_ENUMS = {
    ("action", "origin"): ("provider", "admin", "local"),
    ("action", "required_assurance"): (
        "guest",
        "identified",
        "confirmed",
        "pin_verified",
        "passkey_verified",
        "recovery_verified",
    ),
    ("action", "status"): ("pending", "executed", "expired"),
    ("memory", "operation"): ("create", "replace", "delete"),
    ("memory", "sensitivity"): ("public", "household", "personal", "sensitive", "restricted"),
    ("memory", "status"): ("pending", "approved", "rejected", "expired"),
    ("prepared", "state"): ("open", "external_pending", "executed", "expired"),
    ("receipt", "outcome"): ("executed", "denied", "duplicate", "failed"),
    ("event_evidence", "record_kind"): ("decision", "closure"),
}


def _require(valid: bool) -> None:
    if not valid:
        raise ValueError("owner_approval_snapshot_invalid")


def _uuid(raw: object) -> UUID:
    _require(type(raw) is str)
    try:
        value = UUID(cast(str, raw))
    except ValueError:
        raise ValueError("owner_approval_snapshot_invalid") from None
    _require(str(value) == raw)
    return value


def _context(household: object, observed: object) -> None:
    _require(type(household) is UUID and type(observed) is datetime)
    moment = cast(datetime, observed)
    _require(moment.tzinfo is not None and moment.utcoffset() == timedelta(0))


def _scalar(table: str, name: str, raw: object) -> HistoryScalar:
    if raw is None:
        _require(name in _NULLABLE.get(table, set()))
        return None
    if name in _UUID_FIELDS:
        return _uuid(raw)
    if name.endswith("_at"):
        _require(type(raw) is str)
        try:
            return parse_utc_storage(cast(str, raw))
        except (ValueError, TypeError):
            raise ValueError("owner_approval_snapshot_invalid") from None
    if name in {
        "version",
        "request_version",
        "approval_evidence_format",
        "actor_authority_generation",
        "expected_memory_version",
    }:
        _require(type(raw) is int)
        integer = cast(int, raw)
        if name in {"version", "request_version"}:
            _require(integer == 1)
        elif name == "approval_evidence_format":
            _require(integer in (0, 1))
        else:
            _require(integer >= 1)
        return integer
    if name in {"payload", "parameter_commitment_hmac"}:
        _require(type(raw) is bytes)
        value = cast(bytes, raw)
        _require(1 <= len(value) <= 8192 if name == "payload" else len(value) == 32)
        return value
    _require(type(raw) is str)
    text = cast(str, raw)
    maximum = {"resource_type": 64, "resource_scope": 256}.get(name, 128)
    _require(1 <= len(text) <= maximum)
    allowed = _ENUMS.get((table, name))
    if allowed is not None:
        _require(text in allowed)
    if table == "prepared" and name == "provider_name":
        _require(re.fullmatch(r"[a-z][a-z0-9_.-]{0,63}", text, re.ASCII) is not None)
    return text


def _fields(table: str, row: RowMapping) -> HistoryFields:
    fields: list[tuple[str, HistoryScalar]] = []
    for name, raw in row.items():
        _require(type(name) is str)
        text = cast(str, name)
        fields.append((text, _scalar(table, text, raw)))
    return tuple(sorted(fields))


def _batches(ids: set[UUID]) -> Iterator[tuple[object, ...]]:
    ordered = sorted(ids, key=lambda value: value.bytes)
    for index in range(0, len(ordered), _BATCH):
        yield tuple(str(value) for value in ordered[index : index + _BATCH])


def load_approval_evidence_data(
    tx: UnitOfWorkProtocol, household_id: UUID, observed_at: datetime
) -> ApprovalHistoryData:
    _context(household_id, observed_at)
    output: list[tuple[str, HistoryFields]] = []
    candidate_count = 0
    evidence_count = 0
    for namespace, identifier in (("action", "id"), ("memory", "proposal_id")):
        sources = (
            tx.exec_driver_sql(
                f"SELECT {_COLUMNS[namespace]} FROM {_TABLES[namespace]} "
                f"WHERE household_id=? ORDER BY {identifier} LIMIT ?",
                (str(household_id), _LIMIT - candidate_count + 1),
            )
            .mappings()
            .all()
        )
        candidate_count += len(sources)
        _require(candidate_count <= _LIMIT)
        ids: set[UUID] = set()
        for row in sources:
            fields = _fields(namespace, row)
            values = dict(fields)
            _require(values["household_id"] == household_id)
            ids.add(cast(UUID, values["request_id"]))
            output.append((namespace, fields))
        for kind in ("request", "event"):
            table = f"{kind}_evidence"
            for batch in _batches(ids):
                placeholders = ",".join("?" for _ in batch)
                order = "request_id,request_version" + (",record_kind" if kind == "event" else "")
                rows = (
                    tx.exec_driver_sql(
                        f"SELECT {_COLUMNS[table]} FROM {namespace}_approval_{table} "
                        f"WHERE request_id IN ({placeholders}) ORDER BY {order} LIMIT ?",
                        batch + (_LIMIT - evidence_count + 1,),
                    )
                    .mappings()
                    .all()
                )
                evidence_count += len(rows)
                if evidence_count > _LIMIT:
                    raise ValueError("owner_approval_snapshot_support_overflow")
                for row in rows:
                    prefix: HistoryFields = (("namespace", namespace),)
                    output.append((table, prefix + _fields(table, row)))
    return household_id, observed_at, tuple(output)


class _Support:
    def __init__(self, tx: UnitOfWorkProtocol, evidence_count: int) -> None:
        self.tx = tx
        self.count = evidence_count
        self.rows: dict[str, dict[UUID, HistoryFields]] = {}

    def select(self, table: str, association: str, ids: set[UUID]) -> None:
        seen = self.rows.setdefault(table, {})
        sql_id = "e.id" if table == "enrollment" else "id"
        field_id = "claim_id" if table == "claim" else "id"
        for batch in _batches(ids):
            last: UUID | None = None
            while True:
                placeholders = ",".join("?" for _ in batch)
                after = "" if last is None else f" AND {sql_id}>?"
                parameters = batch if last is None else batch + (str(last),)
                page = (
                    self.tx.exec_driver_sql(
                        f"SELECT {_COLUMNS[table]} FROM {_TABLES[table]} "
                        f"WHERE {association} IN ({placeholders}){after} "
                        f"ORDER BY {sql_id} LIMIT 128",
                        parameters,
                    )
                    .mappings()
                    .all()
                )
                for raw in page:
                    fields = _fields(table, raw)
                    identifier = cast(UUID, dict(fields)[field_id])
                    previous = seen.get(identifier)
                    if previous is not None:
                        if previous != fields:
                            raise ValueError("owner_approval_snapshot_conflicting_row")
                    else:
                        if self.count == _LIMIT:
                            raise ValueError("owner_approval_snapshot_support_overflow")
                        seen[identifier] = fields
                        self.count += 1
                    last = identifier
                if len(page) < _BATCH:
                    break

    def references(self, table: str, field: str) -> set[UUID]:
        return {
            cast(UUID, value)
            for fields in self.rows.get(table, {}).values()
            if (value := dict(fields)[field]) is not None
        }

    def data(self) -> tuple[tuple[str, HistoryFields], ...]:
        return tuple(
            (table, rows[identifier])
            for table, rows in sorted(self.rows.items())
            for identifier in sorted(rows, key=lambda value: value.bytes)
        )


def load_approval_support_data(
    tx: UnitOfWorkProtocol, selection: ApprovalSupportSelectionData
) -> tuple[tuple[str, HistoryFields], ...]:
    _require(type(selection) is tuple and len(selection) == 9)
    _context(selection[0], selection[1])
    count = selection[2]
    _require(type(count) is int and 0 <= count <= _LIMIT)
    for vector in selection[3:]:
        _require(type(vector) is tuple and len(vector) <= 8192)
        _require(all(type(value) is UUID for value in vector))
        _require(tuple(sorted(set(vector), key=lambda value: value.bytes)) == vector)
    _, _, _, actions, grants, claims, receipts, enrollments, create_grants = selection
    support = _Support(tx, count)
    support.select("prepared", "proposal_id", set(actions))
    support.select("claim", "proposal_id", set(actions))
    support.select("claim", "id", set(claims) | support.references("prepared", "claim_id"))
    support.select("receipt", "proposal_id", set(actions))
    support.select(
        "receipt",
        "id",
        set(receipts)
        | support.references("prepared", "receipt_id")
        | support.references("claim", "receipt_id"),
    )
    support.select(
        "grant",
        "id",
        set(grants)
        | support.references("prepared", "grant_id")
        | support.references("claim", "grant_id"),
    )
    support.select("enrollment", "e.id", set(enrollments))
    support.select("enrollment", "e.auth_receipt_id", set(create_grants))
    return support.data()
