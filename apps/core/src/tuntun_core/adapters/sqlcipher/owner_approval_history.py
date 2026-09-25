"""Closed primitive history reconstruction; not history authentication."""

from __future__ import annotations

import base64
import hmac
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal, cast
from uuid import UUID

from tuntun_core.services.actions.approval_evidence import (
    ApprovalClosureEvidence,
    ApprovalDecisionEvidence,
    ApprovalEvidenceCommitments,
    ApprovalRequestEvidence,
    ApprovalRequestKey,
    CommitmentValue,
    SealedApprovalEvidence,
)
from tuntun_core.services.actions.claims import ActionExecutionClaim, ActionExecutionClaimState
from tuntun_core.services.identity.runtime import PrivateCommitmentService, Task1IdentityKeyMaterial

type HistoryScalar = None | bool | int | str | bytes | UUID | datetime
type HistoryFields = tuple[tuple[str, HistoryScalar], ...]
type ApprovalHistoryData = tuple[UUID, datetime, tuple[tuple[str, HistoryFields], ...]]
type ApprovalSupportSelectionData = tuple[
    UUID,
    datetime,
    int,
    tuple[UUID, ...],
    tuple[UUID, ...],
    tuple[UUID, ...],
    tuple[UUID, ...],
    tuple[UUID, ...],
    tuple[UUID, ...],
]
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


@dataclass(frozen=True, slots=True)
class ApprovalHistoryVerificationKeys:
    request_decision_material: Task1IdentityKeyMaterial


@dataclass(frozen=True, slots=True)
class VerifiedDecisionFacts:
    key: ApprovalRequestKey
    decision: Literal["approved", "rejected", "closed"]
    reviewed_at: datetime | None
    closed_at: datetime | None
    cause: Literal["human", "invalidated", "terminal_unknown"]


@dataclass(frozen=True, slots=True)
class VerifiedApprovalHistory:
    requests: tuple[ApprovalRequestEvidence, ...]
    decisions: tuple[VerifiedDecisionFacts, ...]


def _require(valid: bool) -> None:
    if not valid:
        raise ValueError("invalid approval history snapshot")


def _same_commitment(left: CommitmentValue, right: CommitmentValue) -> bool:
    return (
        left.algorithm == right.algorithm
        and left.key_id == right.key_id
        and hmac.compare_digest(left.value_b64, right.value_b64)
    )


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


def _provider(value: object) -> None:
    _require(
        type(value) is str and re.fullmatch(r"[a-z][a-z0-9_.-]{0,63}", value, re.ASCII) is not None
    )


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
        "provider_name": _optional(_provider),
        "receipt_id": _UUID_OR_NONE,
        "state": _enum("open", "external_pending", "executed", "expired"),
        "admin_session_id": _uuid,
        "idempotency_key": _uuid,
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


def verify_approval_history(
    snapshot: ApprovalHistorySnapshot, *, keys: ApprovalHistoryVerificationKeys
) -> VerifiedApprovalHistory:
    normalized, requests, decisions, closures, sources = _authenticate(snapshot, keys)
    _candidate_relationships(requests)
    _verify_support(normalized, requests, decisions, sources)
    facts: list[VerifiedDecisionFacts] = []
    for key, request in requests.items():
        decision = decisions.get(key)
        closure = closures.get(key)
        source = sources[key]
        values = dict(source.fields)
        if decision is not None:
            _decision_source(request, decision, values, requests, decisions)
            if closure is not None:
                _require(closure.closed_at >= decision.reviewed_at)
            facts.append(
                VerifiedDecisionFacts(key, decision.decision, decision.reviewed_at, None, "human")
            )
        elif closure is not None:
            _undecided_source(request, values, has_closure=True, observed_at=normalized.observed_at)
            facts.append(
                VerifiedDecisionFacts(key, "closed", None, closure.closed_at, "invalidated")
            )
        else:
            _undecided_source(
                request, values, has_closure=False, observed_at=normalized.observed_at
            )
    ordered = sorted(
        requests.values(),
        key=lambda item: (
            item.created_at,
            item.key.namespace,
            item.key.request_id.bytes,
            item.key.version,
        ),
    )
    by_key = {request.key: index for index, request in enumerate(ordered)}
    facts.sort(key=lambda item: by_key[item.key])
    return VerifiedApprovalHistory(tuple(ordered), tuple(facts))


def approval_history_support_selection(
    snapshot: ApprovalHistorySnapshot, *, keys: ApprovalHistoryVerificationKeys
) -> ApprovalSupportSelectionData:
    normalized, requests, decisions, closures, sources = _authenticate(snapshot, keys)
    _candidate_relationships(requests)
    _require(
        all(
            row.table in ("action", "memory", "request_evidence", "event_evidence")
            for row in normalized.rows
        )
    )
    for key, request in requests.items():
        values = dict(sources[key].fields)
        decision = decisions.get(key)
        closure = closures.get(key)
        if decision is not None:
            _decision_source(request, decision, values, requests, decisions)
            if closure is not None:
                _require(closure.closed_at >= decision.reviewed_at)
        else:
            _undecided_source(
                request,
                values,
                has_closure=closure is not None,
                observed_at=normalized.observed_at,
            )
    action_ids = {key.request_id for key in requests if key.namespace == "action"}
    grants = {event.grant_id for event in decisions.values()}
    claims = {event.claim_id for event in decisions.values() if event.claim_id is not None}
    receipts = {event.receipt_id for event in decisions.values() if event.receipt_id is not None}
    enrollments = {
        event.enrollment_id for event in decisions.values() if event.enrollment_id is not None
    }
    create_grants = {
        event.grant_id
        for key, event in decisions.items()
        if requests[key].action == "identity.enroll"
    }
    for key, source in sources.items():
        values = dict(source.fields)
        if key.namespace == "action" and values["execution_receipt_id"] is not None:
            receipts.add(cast(UUID, values["execution_receipt_id"]))
        if key.namespace == "memory" and values["decision_grant_id"] is not None:
            grants.add(cast(UUID, values["decision_grant_id"]))
        request = requests[key]
        if request.action == "identity.enrollment.cancel" and request.resource_id is not None:
            enrollments.add(request.resource_id)
    evidence_count = sum(
        row.table in ("request_evidence", "event_evidence") for row in normalized.rows
    )
    _require(evidence_count <= 4096)
    vectors = (action_ids, grants, claims, receipts, enrollments, create_grants)
    _require(all(len(vector) <= 8192 for vector in vectors))
    action_vector = tuple(sorted(action_ids, key=lambda value: value.bytes))
    grant_vector = tuple(sorted(grants, key=lambda value: value.bytes))
    claim_vector = tuple(sorted(claims, key=lambda value: value.bytes))
    receipt_vector = tuple(sorted(receipts, key=lambda value: value.bytes))
    enrollment_vector = tuple(sorted(enrollments, key=lambda value: value.bytes))
    create_grant_vector = tuple(sorted(create_grants, key=lambda value: value.bytes))
    return (
        normalized.household_id,
        normalized.observed_at,
        evidence_count,
        action_vector,
        grant_vector,
        claim_vector,
        receipt_vector,
        enrollment_vector,
        create_grant_vector,
    )


def _snapshot_data(snapshot: ApprovalHistorySnapshot) -> ApprovalHistoryData:
    _require(type(snapshot) is ApprovalHistorySnapshot)
    _require(type(snapshot.rows) is tuple)
    rows: list[tuple[str, HistoryFields]] = []
    for row in snapshot.rows:
        _require(type(row) is ApprovalSourceRow)
        rows.append((row.table, row.fields))
    return (
        snapshot.household_id,
        snapshot.observed_at,
        tuple(rows),
    )


def _verification_signer(keys: ApprovalHistoryVerificationKeys) -> ApprovalEvidenceCommitments:
    _require(type(keys) is ApprovalHistoryVerificationKeys)
    material = keys.request_decision_material
    _require(type(material) is Task1IdentityKeyMaterial)
    commitments = PrivateCommitmentService(material)
    return ApprovalEvidenceCommitments(commitments)


def _sealed(values: dict[str, HistoryScalar]) -> SealedApprovalEvidence:
    return SealedApprovalEvidence(
        cast(bytes, values["payload"]),
        CommitmentValue("HMAC-SHA-256", cast(str, values["key_id"]), cast(str, values["mac"])),
    )


def _key(values: dict[str, HistoryScalar]) -> ApprovalRequestKey:
    return ApprovalRequestKey(
        cast(Literal["action", "memory"], values["namespace"]),
        cast(UUID, values["request_id"]),
        cast(int, values["request_version"]),
    )


def _authenticate(
    snapshot: ApprovalHistorySnapshot, keys: ApprovalHistoryVerificationKeys
) -> tuple[
    ApprovalHistorySnapshot,
    dict[ApprovalRequestKey, ApprovalRequestEvidence],
    dict[ApprovalRequestKey, ApprovalDecisionEvidence],
    dict[ApprovalRequestKey, ApprovalClosureEvidence],
    dict[ApprovalRequestKey, ApprovalSourceRow],
]:
    normalized = approval_history_snapshot_from_data(_snapshot_data(snapshot))
    signer = _verification_signer(keys)
    sources: dict[ApprovalRequestKey, ApprovalSourceRow] = {}
    request_rows: dict[ApprovalRequestKey, ApprovalSourceRow] = {}
    event_rows: list[ApprovalSourceRow] = []
    for row in normalized.rows:
        values = dict(row.fields)
        if row.table in ("action", "memory"):
            key = ApprovalRequestKey(row.table, cast(UUID, values["request_id"]), 1)
            _require(key not in sources)
            _require(values["household_id"] == normalized.household_id)
            _require(cast(datetime, values["created_at"]) <= normalized.observed_at)
            _require(values["approval_evidence_format"] == 1)
            sources[key] = row
        elif row.table == "request_evidence":
            key = _key(values)
            _require(key not in request_rows)
            request_rows[key] = row
        elif row.table == "event_evidence":
            event_rows.append(row)
    _require(set(request_rows) == set(sources))
    requests: dict[ApprovalRequestKey, ApprovalRequestEvidence] = {}
    commitments: dict[ApprovalRequestKey, CommitmentValue] = {}
    for key, row in request_rows.items():
        values = dict(row.fields)
        request = signer.open_request(_sealed(values))
        _require(request.key == key and request.household_id == normalized.household_id)
        if request.memory_draft_commitment is not None:
            _require(
                request.memory_draft_commitment.key_id == keys.request_decision_material.key_id
            )
        _match_source(request, dict(sources[key].fields))
        requests[key] = request
        commitments[key] = _sealed(values).commitment
    decisions: dict[ApprovalRequestKey, ApprovalDecisionEvidence] = {}
    closures: dict[ApprovalRequestKey, ApprovalClosureEvidence] = {}
    for row in event_rows:
        values = dict(row.fields)
        key = _key(values)
        _require(key in requests)
        kind = values["record_kind"]
        if kind == "decision":
            _require(key not in decisions)
            decision = signer.open_decision(_sealed(values))
            _require(decision.key == key and decision.household_id == normalized.household_id)
            _require(_same_commitment(decision.request_commitment, commitments[key]))
            _require(requests[key].created_at <= decision.reviewed_at <= normalized.observed_at)
            _require(decision.reviewed_at < requests[key].expires_at)
            decisions[key] = decision
        else:
            _require(key not in closures)
            closure = signer.open_closure(_sealed(values))
            _require(closure.key == key and closure.household_id == normalized.household_id)
            _require(_same_commitment(closure.request_commitment, commitments[key]))
            _require(requests[key].created_at <= closure.closed_at <= normalized.observed_at)
            closures[key] = closure
    return normalized, requests, decisions, closures, sources


def _match_source(request: ApprovalRequestEvidence, values: dict[str, HistoryScalar]) -> None:
    common = {
        "request_id": request.key.request_id,
        "version": request.key.version,
        "household_id": request.household_id,
        "actor_subject_id": request.actor_subject_id,
        "session_id": request.session_id,
        "turn_id": request.turn_id,
        "idempotency_key": request.idempotency_key,
        "created_at": request.created_at,
        "expires_at": request.expires_at,
    }
    _require(all(values[name] == expected for name, expected in common.items()))
    if request.key.namespace == "action":
        assert request.parameter_commitment is not None
        assert request.required_assurance is not None
        expected = {
            "actor_authority_generation": request.actor_authority_generation,
            "resource_type": request.resource_type,
            "resource_id": request.resource_id,
            "resource_scope": request.resource_scope,
            "origin": request.origin,
            "action": request.action,
            "required_assurance": request.required_assurance.value,
            "policy_version": request.policy_version,
            "parameter_commitment_key_id": request.parameter_commitment.key_id,
            "parameter_commitment_hmac": base64.b64decode(request.parameter_commitment.value_b64),
        }
    else:
        expected = {
            "target_subject_id": request.target_subject_id,
            "operation": request.action.removeprefix("memory."),
            "target_memory_id": request.resource_id,
            "expected_memory_version": request.memory_target_version,
            "sensitivity": request.memory_source_sensitivity,
        }
    _require(all(values[name] == value for name, value in expected.items()))


def _decision_source(
    request: ApprovalRequestEvidence,
    event: ApprovalDecisionEvidence,
    values: dict[str, HistoryScalar],
    requests: dict[ApprovalRequestKey, ApprovalRequestEvidence],
    decisions: dict[ApprovalRequestKey, ApprovalDecisionEvidence],
) -> None:
    if request.key.namespace == "action":
        _require(event.cause == "accepted_action" and event.decision == "approved")
        _require(event.actor_subject_id == request.actor_subject_id)
        if event.receipt_id is not None:
            _require(
                values["status"] == "executed"
                and values["execution_receipt_id"] == event.receipt_id
            )
        else:
            _require(
                event.claim_id is not None
                and values["status"] in ("pending", "expired", "executed")
            )
        _require((request.action == "identity.enroll") == (event.enrollment_id is not None))
        if request.action == "identity.enroll":
            _require(event.receipt_id is not None and event.claim_id is None)
        return
    expected_status = "approved" if event.decision == "approved" else "rejected"
    _require(
        values["status"] == expected_status
        and values["decided_at"] == event.reviewed_at
        and values["decided_by_subject_id"] == event.actor_subject_id
        and values["decision_grant_id"] == event.grant_id
    )
    if event.cause == "direct_memory_decision":
        _require(event.actor_subject_id == request.target_subject_id)
        return
    _require(event.cause == "memory_decision" and event.decision_action_id is not None)
    assert event.decision_action_id is not None
    action_key = ApprovalRequestKey("action", event.decision_action_id, 1)
    if action_key in requests:
        action = requests[action_key]
        _require(
            action.memory_request == request.key
            and action.resource_id == request.key.request_id
            and action.target_subject_id == request.target_subject_id
            and action.action
            in (
                ("memory.reject",)
                if event.decision == "rejected"
                else ("memory.approve", "memory.edit_approve")
            )
        )
        accepted = decisions.get(action_key)
        _require(
            accepted is not None
            and accepted.actor_subject_id == event.actor_subject_id
            and accepted.grant_id == event.grant_id
            and accepted.grant_consumed_at == event.grant_consumed_at
        )


def _undecided_source(
    request: ApprovalRequestEvidence,
    values: dict[str, HistoryScalar],
    *,
    has_closure: bool,
    observed_at: datetime,
) -> None:
    status = values["status"]
    if request.key.namespace == "action":
        _require(status != "executed")
        _require(status == "pending" or has_closure or observed_at >= request.expires_at)
    else:
        _require(status not in ("approved", "rejected"))
        _require(status == "pending" or has_closure or observed_at >= request.expires_at)
        if status == "pending":
            _require(
                values["decided_at"] is None
                and values["decided_by_subject_id"] is None
                and values["decision_grant_id"] is None
            )
        else:
            decided_at = values["decided_at"]
            _require(
                type(decided_at) is datetime
                and type(values["decided_by_subject_id"]) is UUID
                and request.created_at <= decided_at <= observed_at
            )
            assert type(decided_at) is datetime
            if not has_closure:
                _require(decided_at >= request.expires_at)


def _candidate_relationships(
    requests: dict[ApprovalRequestKey, ApprovalRequestEvidence],
) -> None:
    references = {
        "memory.approve",
        "memory.edit_approve",
        "memory.reject",
        "memory.expire",
    }
    for request in requests.values():
        if request.action not in references | {"memory.propose"}:
            continue
        assert request.memory_request is not None
        underlying = requests.get(request.memory_request)
        if request.action in references:
            _require(underlying is not None)
        if underlying is not None:
            _require(
                underlying.key.namespace == "memory"
                and request.resource_id == underlying.key.request_id
                and request.target_subject_id == underlying.target_subject_id
            )
            if request.action == "memory.propose":
                assert request.memory_draft_commitment is not None
                assert underlying.memory_draft_commitment is not None
                _require(
                    _same_commitment(
                        request.memory_draft_commitment,
                        underlying.memory_draft_commitment,
                    )
                )


def _verify_support(
    snapshot: ApprovalHistorySnapshot,
    requests: dict[ApprovalRequestKey, ApprovalRequestEvidence],
    decisions: dict[ApprovalRequestKey, ApprovalDecisionEvidence],
    sources: dict[ApprovalRequestKey, ApprovalSourceRow],
) -> None:
    action_ids = {key.request_id for key in requests if key.namespace == "action"}
    source_grants: dict[UUID, tuple[UUID, UUID]] = {}
    for key, source in sources.items():
        if key.namespace != "memory":
            continue
        values = dict(source.fields)
        grant_id = values["decision_grant_id"]
        if grant_id is None:
            continue
        source_binding = (
            cast(UUID, values["household_id"]),
            cast(UUID, values["actor_subject_id"]),
        )
        previous = source_grants.setdefault(cast(UUID, grant_id), source_binding)
        _require(previous == source_binding)
    expected_claims = {event.claim_id for event in decisions.values() if event.claim_id is not None}
    expected_receipts = {
        event.receipt_id for event in decisions.values() if event.receipt_id is not None
    }
    expected_grants = {event.grant_id for event in decisions.values()} | set(source_grants)
    expected_enrollments = {
        event.enrollment_id for event in decisions.values() if event.enrollment_id is not None
    }
    create_grants = {
        event.grant_id
        for key, event in decisions.items()
        if requests[key].action == "identity.enroll"
    }
    cancel_targets = {
        request.resource_id
        for request in requests.values()
        if request.action == "identity.enrollment.cancel" and request.resource_id is not None
    }
    prepared_by_proposal: dict[UUID, dict[str, HistoryScalar]] = {}
    claims: dict[UUID, dict[str, HistoryScalar]] = {}
    receipts: dict[UUID, dict[str, HistoryScalar]] = {}
    grants: dict[UUID, dict[str, HistoryScalar]] = {}
    enrollments: dict[UUID, dict[str, HistoryScalar]] = {}
    for row in snapshot.rows:
        values = dict(row.fields)
        if row.table == "prepared":
            proposal = cast(UUID, values["proposal_id"])
            _require(proposal in action_ids and proposal not in prepared_by_proposal)
            prepared_by_proposal[proposal] = values
            for name, collection in (
                ("claim_id", expected_claims),
                ("receipt_id", expected_receipts),
                ("grant_id", expected_grants),
            ):
                if values[name] is not None:
                    collection.add(cast(UUID, values[name]))
        elif row.table == "claim":
            claim_id = cast(UUID, values["claim_id"])
            _require(cast(UUID, values["proposal_id"]) in action_ids)
            claims[claim_id] = values
            expected_grants.add(cast(UUID, values["grant_id"]))
            if values["receipt_id"] is not None:
                expected_receipts.add(cast(UUID, values["receipt_id"]))
        elif row.table == "receipt":
            _require(cast(UUID, values["proposal_id"]) in action_ids)
            receipts[cast(UUID, values["id"])] = values
        elif row.table == "grant":
            grants[cast(UUID, values["id"])] = values
        elif row.table == "enrollment":
            enrollments[cast(UUID, values["id"])] = values
    _require(set(claims) <= expected_claims)
    _require(
        set(receipts)
        <= expected_receipts
        | {
            cast(UUID, dict(source.fields)["execution_receipt_id"])
            for source in sources.values()
            if source.table == "action" and dict(source.fields)["execution_receipt_id"] is not None
        }
    )
    _require(set(grants) <= expected_grants)
    for grant_id, grant in grants.items():
        original = next((event for event in decisions.values() if event.grant_id == grant_id), None)
        if original is not None:
            _require(
                grant["household_id"] == snapshot.household_id
                and grant["subject_id"] == original.actor_subject_id
                and grant["consumed_at"] == original.grant_consumed_at
            )
            continue
        reached_binding = source_grants.get(grant_id)
        if reached_binding is not None:
            _require(
                grant["household_id"] == reached_binding[0]
                and grant["subject_id"] == reached_binding[1]
            )
            continue
        linked_claim = next(
            (claim for claim in claims.values() if claim["grant_id"] == grant_id), None
        )
        _require(linked_claim is not None)
        assert linked_claim is not None
        linked_key = ApprovalRequestKey("action", cast(UUID, linked_claim["proposal_id"]), 1)
        linked_event = decisions.get(linked_key)
        _require(
            linked_event is not None
            and grant["household_id"] == snapshot.household_id
            and grant["subject_id"] == linked_event.actor_subject_id
        )
    for key, event in decisions.items():
        request = requests[key]
        if event.grant_id in grants:
            grant = grants[event.grant_id]
            _require(
                grant["household_id"] == snapshot.household_id
                and grant["subject_id"] == event.actor_subject_id
                and grant["consumed_at"] == event.grant_consumed_at
            )
        if event.receipt_id in receipts:
            assert event.receipt_id is not None
            _match_receipt(receipts[event.receipt_id], request, event, snapshot.observed_at)
        if event.claim_id in claims:
            assert event.claim_id is not None
            claim = claims[event.claim_id]
            _require(
                claim["proposal_id"] == key.request_id
                and claim["grant_id"] == event.grant_id
                and cast(datetime, claim["created_at"]) >= event.reviewed_at
                and cast(datetime, claim["created_at"]) <= snapshot.observed_at
            )
            for stamp in (claim["sent_at"], claim["finished_at"]):
                _require(stamp is None or cast(datetime, stamp) <= snapshot.observed_at)
            source_values = dict(sources[key].fields)
            if source_values["status"] == "executed":
                _require(
                    claim["state"] == "succeeded"
                    and claim["receipt_id"] == source_values["execution_receipt_id"]
                )
            if claim["receipt_id"] is not None:
                source_receipt = source_values["execution_receipt_id"]
                _require(source_receipt == claim["receipt_id"])
        if request.action == "identity.enroll":
            assert event.enrollment_id is not None
            by_grant = [
                row for row in enrollments.values() if row["auth_receipt_id"] == event.grant_id
            ]
            if by_grant or event.enrollment_id in enrollments:
                _require(
                    len(by_grant) == 1
                    and by_grant[0]["id"] == event.enrollment_id
                    and by_grant[0]["household_id"] == snapshot.household_id
                    and by_grant[0]["subject_id"] == request.target_subject_id
                )
    for claim in claims.values():
        key = ApprovalRequestKey("action", cast(UUID, claim["proposal_id"]), 1)
        claim_event = decisions.get(key)
        _require(
            claim_event is not None
            and claim_event.claim_id == claim["claim_id"]
            and claim["grant_id"] == claim_event.grant_id
        )
    for receipt in receipts.values():
        key = ApprovalRequestKey("action", cast(UUID, receipt["proposal_id"]), 1)
        receipt_event = decisions.get(key)
        _require(receipt_event is not None)
        assert receipt_event is not None
        _match_receipt(receipt, requests[key], receipt_event, snapshot.observed_at)
    for proposal, prepared in prepared_by_proposal.items():
        request = requests[ApprovalRequestKey("action", proposal, 1)]
        prepared_event = decisions.get(ApprovalRequestKey("action", proposal, 1))
        _require(prepared["idempotency_key"] == request.idempotency_key)
        _require(
            cast(datetime, prepared["created_at"])
            < cast(datetime, prepared["expires_at"])
            <= request.expires_at
        )
        _require(cast(datetime, prepared["created_at"]) <= snapshot.observed_at)
        state = prepared["state"]
        if state in ("open", "expired"):
            _require(
                all(
                    prepared[name] is None
                    for name in (
                        "grant_id",
                        "claim_id",
                        "provider_name",
                        "receipt_id",
                        "executed_at",
                    )
                )
            )
        elif state == "external_pending":
            _require(prepared_event is not None)
            _require(
                prepared["grant_id"] is not None
                and prepared["claim_id"] is not None
                and prepared["provider_name"] is not None
                and prepared["receipt_id"] is None
                and prepared["executed_at"] is None
            )
        else:
            _require(prepared_event is not None)
            _require(
                prepared["grant_id"] is not None
                and prepared["receipt_id"] is not None
                and prepared["executed_at"] is not None
            )
            _require((prepared["claim_id"] is None) == (prepared["provider_name"] is None))
            _require(
                cast(datetime, prepared["created_at"])
                <= cast(datetime, prepared["executed_at"])
                < cast(datetime, prepared["expires_at"])
            )
            _require(cast(datetime, prepared["executed_at"]) <= snapshot.observed_at)
        if state in ("external_pending", "executed") and prepared_event is not None:
            _require(prepared["grant_id"] == prepared_event.grant_id)
            if state == "external_pending":
                _require(
                    prepared_event.claim_id is not None
                    and prepared["claim_id"] == prepared_event.claim_id
                )
            else:
                source_receipt = dict(sources[ApprovalRequestKey("action", proposal, 1)].fields)[
                    "execution_receipt_id"
                ]
                _require(source_receipt is not None and prepared["receipt_id"] == source_receipt)
                if prepared_event.receipt_id is not None:
                    _require(
                        prepared["receipt_id"] == prepared_event.receipt_id
                        and prepared["claim_id"] is None
                        and prepared["provider_name"] is None
                    )
                else:
                    _require(
                        prepared_event.claim_id is not None
                        and prepared["claim_id"] == prepared_event.claim_id
                        and prepared["provider_name"] is not None
                    )
        if prepared["claim_id"] is not None and prepared["claim_id"] in claims:
            claim = claims[cast(UUID, prepared["claim_id"])]
            _require(
                claim["provider_name"] == prepared["provider_name"]
                and claim["grant_id"] == prepared["grant_id"]
            )
    for enrollment in enrollments.values():
        _require(
            enrollment["id"] in expected_enrollments | cancel_targets
            or enrollment["auth_receipt_id"] in create_grants
        )
        if enrollment["id"] in cancel_targets:
            cancellations = (
                request
                for request in requests.values()
                if request.action == "identity.enrollment.cancel"
                and request.resource_id == enrollment["id"]
            )
            for cancel in cancellations:
                _require(
                    enrollment["household_id"] == snapshot.household_id
                    and enrollment["subject_id"] == cancel.target_subject_id
                )


def _match_receipt(
    receipt: dict[str, HistoryScalar],
    request: ApprovalRequestEvidence,
    event: ApprovalDecisionEvidence,
    observed_at: datetime,
) -> None:
    _require(
        receipt["proposal_id"] == request.key.request_id
        and receipt["household_id"] == request.household_id
        and receipt["action_name"] == request.action
        and receipt["resource_scope"] == request.resource_scope
        and receipt["resource_id"] == request.resource_id
        and receipt["idempotency_key"] == request.idempotency_key
        and cast(datetime, receipt["occurred_at"]) >= event.reviewed_at
        and cast(datetime, receipt["occurred_at"]) <= observed_at
    )
