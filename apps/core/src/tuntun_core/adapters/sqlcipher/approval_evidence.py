"""Request evidence in the caller's transaction; no transaction or authority owner."""

from __future__ import annotations

import base64
import hmac
from typing import cast
from uuid import UUID

from tuntun_contracts.base import Sensitivity
from tuntun_contracts.policy import AssuranceLevel
from tuntun_core.services.actions.approval_evidence import (
    ApprovalClosureEvidence,
    ApprovalDecisionEvidence,
    ApprovalEvidenceCommitments,
    ApprovalRequestEvidence,
    ApprovalRequestKey,
    CommitmentValue,
    SealedApprovalEvidence,
)
from tuntun_core.services.actions.approval_evidence_port import ExistingApprovalDecision
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol, UnitOfWorkProtocol

type _SealedData = tuple[bytes, str, str]
type _Snapshot = tuple[dict[str, object], _SealedData | None]
type _EventSnapshot = tuple[_Snapshot, tuple[tuple[object, ...], ...]]
type _Event = ApprovalDecisionEvidence | ApprovalClosureEvidence

_ACTION_COLUMNS = (
    "id AS request_id,household_id,subject_id,subject_authority_generation,session_id,"
    "turn_id,idempotency_key,origin,created_at,expires_at,action_name,resource_type,"
    "resource_id,resource_scope,required_assurance,parameter_commitment_key_id,"
    "parameter_commitment_hmac,policy_version,status,approval_evidence_format"
)
_MEMORY_COLUMNS = (
    "proposal_id AS request_id,proposal_version,household_id,subject_id,actor_subject_id,"
    "session_id,turn_id,idempotency_key,target_memory_id,created_at,expires_at,operation,"
    "sensitivity,expected_memory_version,status,approval_evidence_format"
)


def _require(condition: bool) -> None:
    if not condition:
        raise ValueError("invalid approval request storage")


def _uuid(value: object, *, optional: bool = False) -> None:
    if value is None and optional:
        return
    _require(type(value) is str)
    _require(str(UUID(cast(str, value))) == value)


def _text(value: object, maximum: int) -> None:
    _require(type(value) is str and 0 < len(value) <= maximum)


class ApprovalEvidenceRepository:
    def __init__(self, *, commitments: ApprovalEvidenceCommitments) -> None:
        if type(commitments) is not ApprovalEvidenceCommitments:
            raise TypeError("exact approval commitments required")
        self._commitments = commitments

    def require_existing_decision_in_tx(
        self, tx: UnitOfWorkProtocol, *, key: ApprovalRequestKey, household_id: UUID
    ) -> ExistingApprovalDecision | None:
        return self._existing_decision(self._event_snapshot(tx, key), key, household_id)

    async def require_existing_decision_in_uow(
        self, uow: AsyncUnitOfWorkProtocol, *, key: ApprovalRequestKey, household_id: UUID
    ) -> ExistingApprovalDecision | None:
        data = await uow.run_sync(lambda tx: self._event_snapshot(tx, key))
        return self._existing_decision(data, key, household_id)

    async def require_initial_request_in_uow(
        self, uow: AsyncUnitOfWorkProtocol, *, key: ApprovalRequestKey, household_id: UUID
    ) -> ApprovalRequestEvidence | None:
        data = await uow.run_sync(lambda tx: self._event_snapshot(tx, key))
        request, decision, closure = self._checked_events(data, key, household_id)
        _require(decision is None and closure is None)
        return request

    def _existing_decision(
        self, data: _EventSnapshot, key: ApprovalRequestKey, household_id: UUID
    ) -> ExistingApprovalDecision | None:
        request, decision, _ = self._checked_events(data, key, household_id)
        if request is None:
            return None
        _require(decision is not None)
        assert decision is not None
        return request, decision

    def load_request_data_in_tx(
        self, tx: UnitOfWorkProtocol, key: ApprovalRequestKey
    ) -> _SealedData | None:
        _require(type(key) is ApprovalRequestKey)
        key.__post_init__()
        rows = tx.exec_driver_sql(
            "SELECT request_version,payload,key_id,mac "
            f"FROM {key.namespace}_approval_request_evidence "
            "WHERE request_id=?",
            (str(key.request_id),),
        ).fetchall()
        _require(len(rows) <= 1)
        if not rows:
            return None
        version, payload, key_id, mac = tuple(rows[0])
        _require(type(version) is int and version == key.version)
        _require(type(payload) is bytes and type(key_id) is str and type(mac) is str)
        return payload, key_id, mac

    async def load_request_data_in_uow(
        self, uow: AsyncUnitOfWorkProtocol, key: ApprovalRequestKey
    ) -> _SealedData | None:
        return await uow.run_sync(lambda tx: self.load_request_data_in_tx(tx, key))

    def _snapshot(self, tx: UnitOfWorkProtocol, key: ApprovalRequestKey) -> _Snapshot:
        _require(type(key) is ApprovalRequestKey)
        key.__post_init__()
        action = key.namespace == "action"
        columns = _ACTION_COLUMNS if action else _MEMORY_COLUMNS
        identity = "id" if action else "proposal_id"
        rows = (
            tx.exec_driver_sql(
                f"SELECT {columns} FROM {key.namespace}_proposals WHERE {identity}=?",
                (str(key.request_id),),
            )
            .mappings()
            .all()
        )
        _require(len(rows) == 1)
        return dict(rows[0]), self.load_request_data_in_tx(tx, key)

    def _check_parent(
        self, parent: dict[str, object], key: ApprovalRequestKey, household_id: UUID
    ) -> None:
        _require(type(household_id) is UUID)
        for column in ("request_id", "household_id", "session_id", "turn_id", "idempotency_key"):
            _uuid(parent[column])
        _require(
            parent["request_id"] == str(key.request_id)
            and parent["household_id"] == str(household_id)
        )
        marker = parent["approval_evidence_format"]
        _require(type(marker) is int and marker in (0, 1))
        for column in ("created_at", "expires_at"):
            _require(type(parent[column]) is str)
            parsed = parse_utc_storage(cast(str, parent[column]))
            _require(utc_storage(parsed) == parent[column])
        _require(cast(str, parent["created_at"]) < cast(str, parent["expires_at"]))
        if key.namespace == "action":
            _uuid(parent["subject_id"], optional=True)
            _uuid(parent["resource_id"], optional=True)
            generation = parent["subject_authority_generation"]
            _require(
                (parent["subject_id"] is None and generation is None)
                or (
                    parent["subject_id"] is not None and type(generation) is int and generation >= 1
                )
            )
            _require(parent["origin"] in ("admin", "local", "provider"))
            _require(parent["status"] in ("pending", "executed", "expired"))
            for column, limit in (
                ("action_name", 128),
                ("resource_type", 64),
                ("resource_scope", 256),
                ("policy_version", 128),
            ):
                _text(parent[column], limit)
            _text(parent["required_assurance"], 32)
            AssuranceLevel(cast(str, parent["required_assurance"]))
            _text(parent["parameter_commitment_key_id"], 128)
            mac = parent["parameter_commitment_hmac"]
            _require(type(mac) is bytes and len(mac) == 32)
            CommitmentValue(
                "HMAC-SHA-256",
                cast(str, parent["parameter_commitment_key_id"]),
                base64.b64encode(cast(bytes, mac)).decode("ascii"),
            )
        else:
            _require(
                type(parent["proposal_version"]) is int
                and parent["proposal_version"] == key.version
            )
            _uuid(parent["subject_id"])
            _uuid(parent["actor_subject_id"])
            _uuid(parent["target_memory_id"], optional=True)
            _require(parent["actor_subject_id"] == parent["subject_id"])
            _require(parent["operation"] in ("create", "replace", "delete"))
            _require((parent["target_memory_id"] is None) == (parent["operation"] == "create"))
            target_version = parent["expected_memory_version"]
            if parent["operation"] == "create":
                _require(target_version is None)
            else:
                _require(type(target_version) is int and target_version >= 1)
            _require(parent["status"] in ("pending", "approved", "rejected", "expired"))
            _text(parent["sensitivity"], 32)
            Sensitivity(cast(str, parent["sensitivity"]))

    def _match(self, parent: dict[str, object], value: ApprovalRequestEvidence) -> None:
        expected: dict[str, object] = dict(
            request_id=str(value.key.request_id),
            household_id=str(value.household_id),
            session_id=str(value.session_id),
            turn_id=str(value.turn_id),
            idempotency_key=str(value.idempotency_key),
            created_at=utc_storage(value.created_at),
            expires_at=utc_storage(value.expires_at),
        )
        if value.key.namespace == "action":
            assert value.parameter_commitment is not None and value.required_assurance is not None
            expected.update(
                subject_id=None if value.actor_subject_id is None else str(value.actor_subject_id),
                subject_authority_generation=value.actor_authority_generation,
                origin=value.origin,
                action_name=value.action,
                resource_type=value.resource_type,
                resource_id=None if value.resource_id is None else str(value.resource_id),
                resource_scope=value.resource_scope,
                required_assurance=value.required_assurance.value,
                parameter_commitment_key_id=value.parameter_commitment.key_id,
                parameter_commitment_hmac=base64.b64decode(value.parameter_commitment.value_b64),
                policy_version=value.policy_version,
            )
        else:
            expected.update(
                proposal_version=value.key.version,
                subject_id=str(value.target_subject_id),
                actor_subject_id=str(value.actor_subject_id),
                operation=value.action.removeprefix("memory."),
                target_memory_id=None if value.resource_id is None else str(value.resource_id),
                expected_memory_version=value.memory_target_version,
                sensitivity=value.memory_source_sensitivity,
            )
            sensitivity = {
                "public": "low",
                "household": "moderate",
                "personal": "moderate",
                "sensitive": "high",
                "restricted": "restricted",
            }[cast(str, parent["sensitivity"])]
            _require(value.sensitivity == sensitivity)
        _require(
            all(parent[column] == expected_value for column, expected_value in expected.items())
        )

    def _checked(
        self, data: _Snapshot, key: ApprovalRequestKey, household_id: UUID
    ) -> ApprovalRequestEvidence | None:
        parent, sealed = data
        self._check_parent(parent, key, household_id)
        if parent["approval_evidence_format"] == 0:
            _require(sealed is None)
            return None
        _require(sealed is not None)
        assert sealed is not None
        payload, key_id, mac = sealed
        value = self._commitments.open_request(
            SealedApprovalEvidence(payload, CommitmentValue("HMAC-SHA-256", key_id, mac))
        )
        _require(value.key == key and value.household_id == household_id)
        self._match(parent, value)
        return value

    def require_existing_request_in_tx(
        self, tx: UnitOfWorkProtocol, *, key: ApprovalRequestKey, household_id: UUID
    ) -> ApprovalRequestEvidence | None:
        return self._checked(self._snapshot(tx, key), key, household_id)

    async def require_existing_request_in_uow(
        self, uow: AsyncUnitOfWorkProtocol, *, key: ApprovalRequestKey, household_id: UUID
    ) -> ApprovalRequestEvidence | None:
        data = await uow.run_sync(lambda tx: self._snapshot(tx, key))
        return self._checked(data, key, household_id)

    def put_request_in_tx(self, tx: UnitOfWorkProtocol, value: ApprovalRequestEvidence) -> None:
        if type(value) is not ApprovalRequestEvidence:
            raise TypeError("exact approval request required")
        value.__post_init__()
        data = self._snapshot(tx, value.key)
        existing = self._checked(data, value.key, value.household_id)
        if existing is not None:
            _require(existing == value)
            return
        self._match(data[0], value)
        _require(data[0]["status"] == "pending")
        sealed = self._commitments.seal_request(value)
        tx.exec_driver_sql(
            f"INSERT INTO {value.key.namespace}_approval_request_evidence "
            "(request_id,request_version,payload,key_id,mac) VALUES (?,?,?,?,?)",
            (
                str(value.key.request_id),
                value.key.version,
                sealed.payload,
                sealed.commitment.key_id,
                sealed.commitment.value_b64,
            ),
        )
        identity = "id" if value.key.namespace == "action" else "proposal_id"
        result = tx.exec_driver_sql(
            f"UPDATE {value.key.namespace}_proposals SET approval_evidence_format=1 "
            f"WHERE {identity}=? AND approval_evidence_format=0",
            (str(value.key.request_id),),
        )
        _require(result.rowcount == 1)

    async def put_request_in_uow(
        self, uow: AsyncUnitOfWorkProtocol, value: ApprovalRequestEvidence
    ) -> None:
        await uow.run_sync(lambda tx: self.put_request_in_tx(tx, value))

    def put_decision_in_tx(self, tx: UnitOfWorkProtocol, value: ApprovalDecisionEvidence) -> None:
        if type(value) is not ApprovalDecisionEvidence:
            raise TypeError("exact approval decision required")
        decision, closure = self._event_slots(tx, value)
        if decision is not None:
            _require(decision == value)
            return
        _require(closure is None)
        self._insert_event(tx, value, "decision", self._commitments.seal_decision(value))

    def put_closure_in_tx(self, tx: UnitOfWorkProtocol, value: ApprovalClosureEvidence) -> None:
        if type(value) is not ApprovalClosureEvidence:
            raise TypeError("exact approval closure required")
        decision, closure = self._event_slots(tx, value)
        if decision is not None:
            _require(value.closed_at >= decision.reviewed_at)
        if closure is not None:
            _require(value.closed_at >= closure.closed_at)
            return
        self._insert_event(tx, value, "closure", self._commitments.seal_closure(value))

    async def put_decision_in_uow(
        self, uow: AsyncUnitOfWorkProtocol, value: ApprovalDecisionEvidence
    ) -> None:
        await uow.run_sync(lambda tx: self.put_decision_in_tx(tx, value))

    async def put_closure_in_uow(
        self, uow: AsyncUnitOfWorkProtocol, value: ApprovalClosureEvidence
    ) -> None:
        await uow.run_sync(lambda tx: self.put_closure_in_tx(tx, value))

    @staticmethod
    def _check_event_request(
        value: _Event, request: ApprovalRequestEvidence, commitment: CommitmentValue
    ) -> None:
        value.__post_init__()
        _require(value.key == request.key and value.household_id == request.household_id)
        supplied = value.request_commitment
        _require(
            supplied.algorithm == commitment.algorithm
            and supplied.key_id == commitment.key_id
            and hmac.compare_digest(supplied.value_b64, commitment.value_b64)
        )
        if type(value) is ApprovalClosureEvidence:
            _require(value.closed_at >= request.created_at)
            return
        decision = cast(ApprovalDecisionEvidence, value)
        _require(request.created_at <= decision.reviewed_at < request.expires_at)
        if request.action == "identity.enroll":
            _require(
                decision.cause == "accepted_action"
                and decision.enrollment_id is not None
                and decision.receipt_id is not None
                and decision.claim_id is None
            )
        else:
            _require(decision.enrollment_id is None)
        if decision.cause == "direct_memory_decision":
            _require(decision.actor_subject_id == request.target_subject_id)

    def _event_slots(
        self, tx: UnitOfWorkProtocol, incoming: _Event
    ) -> tuple[ApprovalDecisionEvidence | None, ApprovalClosureEvidence | None]:
        # Revalidate before using even the frozen event's key to select source data.
        incoming.__post_init__()
        data = self._event_snapshot(tx, incoming.key)
        request, decision, closure = self._checked_events(data, incoming.key, incoming.household_id)
        _require(request is not None and data[0][1] is not None)
        assert request is not None and data[0][1] is not None
        _, key_id, mac = data[0][1]
        commitment = CommitmentValue("HMAC-SHA-256", key_id, mac)
        self._check_event_request(incoming, request, commitment)
        return decision, closure

    def _event_snapshot(self, tx: UnitOfWorkProtocol, key: ApprovalRequestKey) -> _EventSnapshot:
        data = self._snapshot(tx, key)
        rows = tx.exec_driver_sql(
            "SELECT request_version,record_kind,payload,key_id,mac "
            f"FROM {key.namespace}_approval_event_evidence WHERE request_id=?",
            (str(key.request_id),),
        ).fetchall()
        return data, tuple(tuple(row) for row in rows)

    def _checked_events(
        self, data: _EventSnapshot, key: ApprovalRequestKey, household_id: UUID
    ) -> tuple[
        ApprovalRequestEvidence | None,
        ApprovalDecisionEvidence | None,
        ApprovalClosureEvidence | None,
    ]:
        source, rows = data
        request = self._checked(source, key, household_id)
        if request is None:
            _require(not rows)
            return None, None, None
        assert source[1] is not None
        _, key_id, mac = source[1]
        commitment = CommitmentValue("HMAC-SHA-256", key_id, mac)
        _require(len(rows) <= 2)
        decision: ApprovalDecisionEvidence | None = None
        closure: ApprovalClosureEvidence | None = None
        for version, kind, payload, event_key_id, event_mac in rows:
            _require(type(version) is int and version == key.version)
            _require(type(kind) is str and kind in ("decision", "closure"))
            sealed = SealedApprovalEvidence(
                cast(bytes, payload),
                CommitmentValue("HMAC-SHA-256", cast(str, event_key_id), cast(str, event_mac)),
            )
            if kind == "decision":
                _require(decision is None)
                decision = self._commitments.open_decision(sealed)
                self._check_event_request(decision, request, commitment)
            else:
                _require(closure is None)
                closure = self._commitments.open_closure(sealed)
                self._check_event_request(closure, request, commitment)
        if decision is not None and closure is not None:
            _require(closure.closed_at >= decision.reviewed_at)
        return request, decision, closure

    @staticmethod
    def _insert_event(
        tx: UnitOfWorkProtocol, value: _Event, kind: str, sealed: SealedApprovalEvidence
    ) -> None:
        tx.exec_driver_sql(
            f"INSERT INTO {value.key.namespace}_approval_event_evidence "
            "(request_id,request_version,record_kind,payload,key_id,mac) VALUES (?,?,?,?,?,?)",
            (
                str(value.key.request_id),
                value.key.version,
                kind,
                sealed.payload,
                sealed.commitment.key_id,
                sealed.commitment.value_b64,
            ),
        )
