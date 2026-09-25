"""Closed primitive history reconstruction; not history authentication."""

from __future__ import annotations

import base64
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal, cast
from uuid import UUID

from tuntun_core.services.actions.approval_evidence import (
    CommitmentValue,
    SealedApprovalEvidence,
)
from tuntun_core.services.actions.claims import ActionExecutionClaim, ActionExecutionClaimState

type HistoryScalar = None | bool | int | str | bytes | UUID | datetime
type HistoryFields = tuple[tuple[str, HistoryScalar], ...]
type ApprovalHistoryData = tuple[UUID, datetime, tuple[tuple[str, HistoryFields], ...]]
type _Table = Literal[
    "action",
    "memory",
    "prepared",
    "claim",
    "receipt",
    "grant",
    "enrollment",
    "request_evidence",
    "event_evidence",
]


@dataclass(frozen=True, slots=True)
class ApprovalSourceRow:
    table: _Table
    fields: HistoryFields


@dataclass(frozen=True, slots=True)
class ApprovalHistorySnapshot:
    household_id: UUID
    observed_at: datetime
    rows: tuple[ApprovalSourceRow, ...]


def _require(valid: bool) -> None:
    if not valid:
        raise ValueError("invalid approval history snapshot")


def _uuid(value: object) -> None:
    _require(type(value) is UUID)


def _time(value: object) -> None:
    _require(type(value) is datetime)
    moment = cast(datetime, value)
    _require(moment.tzinfo is not None and moment.utcoffset() == timedelta(0))


def _positive(value: object) -> None:
    _require(type(value) is int and value >= 1)


def _version(value: object) -> None:
    _require(type(value) is int and value == 1)


def _marker(value: object) -> None:
    _require(type(value) is int and value in (0, 1))


type _Check = Callable[[object], None]


def _optional(check: _Check) -> _Check:
    def validate(value: object) -> None:
        if value is not None:
            check(value)

    return validate


def _enum(*values: str) -> _Check:
    def validate(value: object) -> None:
        _require(type(value) is str and value in values)

    return validate


def _text(maximum: int | None = None) -> _Check:
    def validate(value: object) -> None:
        _require(type(value) is str)
        if maximum is not None:
            _require(1 <= len(cast(str, value)) <= maximum)

    return validate


def _bytes(value: object) -> None:
    _require(type(value) is bytes)


_UUID_OR_NONE = _optional(_uuid)
_TIME_OR_NONE = _optional(_time)
_EVIDENCE_FIELDS: dict[str, _Check] = {
    "namespace": _enum("action", "memory"),
    "request_id": _uuid,
    "request_version": _version,
    "payload": _bytes,
    "key_id": _text(),
    "mac": _text(),
}
_SCHEMAS: dict[str, dict[str, _Check]] = {
    "action": {
        "request_id": _uuid,
        "version": _version,
        "household_id": _uuid,
        "actor_subject_id": _UUID_OR_NONE,
        "actor_authority_generation": _optional(_positive),
        "resource_type": _text(64),
        "resource_id": _UUID_OR_NONE,
        "resource_scope": _text(256),
        "session_id": _uuid,
        "turn_id": _uuid,
        "idempotency_key": _uuid,
        "origin": _enum("provider", "admin", "local"),
        "action": _text(128),
        "required_assurance": _enum(
            "guest",
            "identified",
            "confirmed",
            "pin_verified",
            "passkey_verified",
            "recovery_verified",
        ),
        "policy_version": _text(128),
        "parameter_commitment_key_id": _text(),
        "parameter_commitment_hmac": _bytes,
        "created_at": _time,
        "expires_at": _time,
        "status": _enum("pending", "executed", "expired"),
        "execution_receipt_id": _UUID_OR_NONE,
        "approval_evidence_format": _marker,
    },
    "memory": {
        "request_id": _uuid,
        "version": _version,
        "household_id": _uuid,
        "actor_subject_id": _uuid,
        "target_subject_id": _uuid,
        "session_id": _uuid,
        "turn_id": _uuid,
        "idempotency_key": _uuid,
        "operation": _enum("create", "replace", "delete"),
        "target_memory_id": _UUID_OR_NONE,
        "expected_memory_version": _optional(_positive),
        "sensitivity": _enum("public", "household", "personal", "sensitive", "restricted"),
        "created_at": _time,
        "expires_at": _time,
        "status": _enum("pending", "approved", "rejected", "expired"),
        "decided_at": _TIME_OR_NONE,
        "decided_by_subject_id": _UUID_OR_NONE,
        "decision_grant_id": _UUID_OR_NONE,
        "approval_evidence_format": _marker,
    },
    "prepared": {
        "id": _uuid,
        "proposal_id": _uuid,
        "grant_id": _UUID_OR_NONE,
        "claim_id": _UUID_OR_NONE,
        "receipt_id": _UUID_OR_NONE,
        "state": _enum("open", "external_pending", "executed", "expired"),
        "admin_session_id": _uuid,
        "created_at": _time,
        "expires_at": _time,
        "executed_at": _TIME_OR_NONE,
    },
    "claim": {
        "claim_id": _uuid,
        "proposal_id": _uuid,
        "grant_id": _uuid,
        "provider_name": _text(),
        "state": _text(),
        "receipt_id": _UUID_OR_NONE,
        "created_at": _time,
        "sent_at": _TIME_OR_NONE,
        "finished_at": _TIME_OR_NONE,
    },
    "receipt": {
        "id": _uuid,
        "proposal_id": _uuid,
        "household_id": _uuid,
        "action_name": _text(),
        "resource_scope": _text(256),
        "resource_id": _UUID_OR_NONE,
        "idempotency_key": _uuid,
        "outcome": _enum("executed", "denied", "duplicate", "failed"),
        "occurred_at": _time,
    },
    "grant": {
        "id": _uuid,
        "household_id": _uuid,
        "subject_id": _uuid,
        "consumed_at": _TIME_OR_NONE,
    },
    "enrollment": {
        "id": _uuid,
        "household_id": _uuid,
        "subject_id": _uuid,
        "auth_receipt_id": _uuid,
    },
    "request_evidence": _EVIDENCE_FIELDS,
    "event_evidence": {**_EVIDENCE_FIELDS, "record_kind": _enum("decision", "closure")},
}


def _source_shape(table: str, values: dict[str, HistoryScalar]) -> None:
    if table == "action":
        mac = values["parameter_commitment_hmac"]
        _require(type(mac) is bytes and len(mac) == 32)
        CommitmentValue(
            "HMAC-SHA-256",
            cast(str, values["parameter_commitment_key_id"]),
            base64.b64encode(cast(bytes, mac)).decode("ascii"),
        )
        _require(
            (values["actor_subject_id"] is None) == (values["actor_authority_generation"] is None)
        )
        _require(cast(datetime, values["expires_at"]) > cast(datetime, values["created_at"]))
        _require((values["status"] == "executed") == (values["execution_receipt_id"] is not None))
    elif table == "claim":
        # The existing type owns all six state/time/receipt relationships. Never
        # return this object across the primitive snapshot boundary.
        ActionExecutionClaim(
            claim_id=cast(UUID, values["claim_id"]),
            proposal_id=cast(UUID, values["proposal_id"]),
            grant_id=cast(UUID, values["grant_id"]),
            provider_name=cast(str, values["provider_name"]),
            state=cast(ActionExecutionClaimState, values["state"]),
            receipt_id=cast(UUID | None, values["receipt_id"]),
            created_at=cast(datetime, values["created_at"]),
            sent_at=cast(datetime | None, values["sent_at"]),
            finished_at=cast(datetime | None, values["finished_at"]),
        )
    elif table in ("request_evidence", "event_evidence"):
        # Envelope validation only: no MAC authentication or payload parsing.
        SealedApprovalEvidence(
            payload=cast(bytes, values["payload"]),
            commitment=CommitmentValue(
                algorithm="HMAC-SHA-256",
                key_id=cast(str, values["key_id"]),
                value_b64=cast(str, values["mac"]),
            ),
        )


def _identity(table: str, values: dict[str, HistoryScalar]) -> tuple[HistoryScalar, ...]:
    if table in ("action", "memory"):
        return table, values["request_id"], values["version"]
    if table in ("request_evidence", "event_evidence"):
        identity = (table, values["namespace"], values["request_id"], values["request_version"])
        return identity + (values["record_kind"],) if table == "event_evidence" else identity
    return table, values["claim_id" if table == "claim" else "id"]


def approval_history_snapshot_from_data(data: ApprovalHistoryData) -> ApprovalHistorySnapshot:
    """Reconstruct bounded closed metadata, without asserting historical truth."""
    _require(type(data) is tuple and len(data) == 3)
    household_id, observed_at, raw_rows = data
    _uuid(household_id)
    _time(observed_at)
    _require(type(raw_rows) is tuple and len(raw_rows) <= 8192)
    rows: list[ApprovalSourceRow] = []
    seen: set[tuple[HistoryScalar, ...]] = set()
    candidates = support = 0
    for raw_row in raw_rows:
        _require(type(raw_row) is tuple and len(raw_row) == 2)
        table, raw_fields = raw_row
        _require(type(table) is str and table in _SCHEMAS)
        if table in ("action", "memory"):
            candidates += 1
        else:
            support += 1
        _require(candidates <= 4096 and support <= 4096)
        schema = _SCHEMAS[table]
        _require(type(raw_fields) is tuple and len(raw_fields) == len(schema))
        values: dict[str, HistoryScalar] = {}
        fresh_fields: list[tuple[str, HistoryScalar]] = []
        for pair in raw_fields:
            _require(type(pair) is tuple and len(pair) == 2)
            name, value = pair
            _require(type(name) is str and name in schema and name not in values)
            schema[name](value)
            values[name] = value
            fresh_fields.append((name, value))
        _source_shape(table, values)
        identity = _identity(table, values)
        _require(identity not in seen)
        seen.add(identity)
        rows.append(ApprovalSourceRow(cast(_Table, table), tuple(fresh_fields)))
    return ApprovalHistorySnapshot(household_id, observed_at, tuple(rows))
