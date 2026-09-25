"""Action-backed child-memory decision evidence inside the caller's transaction."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal, Protocol
from uuid import UUID

from tuntun_core.services.actions.approval_evidence import (
    ApprovalDecisionEvidence,
    ApprovalEvidenceCommitments,
    ApprovalRequestEvidence,
    ApprovalRequestKey,
)
from tuntun_core.services.actions.approval_evidence_port import ApprovalEventEvidencePort
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol


class ActionBackedMemoryApprovalHistoryPort(Protocol):
    def record_action_backed_memory_decision_in_tx(
        self,
        tx: UnitOfWorkProtocol,
        *,
        key: ApprovalRequestKey,
        household_id: UUID,
        decision: Literal["approved", "rejected"],
        actor_subject_id: UUID,
        reviewed_at: datetime,
        grant_consumed_at: datetime,
        grant_id: UUID,
        decision_action_id: UUID,
    ) -> None: ...


class ActionBackedMemoryApprovalHistory:
    def __init__(
        self,
        *,
        evidence: ApprovalEventEvidencePort,
        commitments: ApprovalEvidenceCommitments,
    ) -> None:
        if type(commitments) is not ApprovalEvidenceCommitments:
            raise TypeError("exact approval commitments required")
        self._evidence = evidence
        self._commitments = commitments

    def record_action_backed_memory_decision_in_tx(
        self,
        tx: UnitOfWorkProtocol,
        *,
        key: ApprovalRequestKey,
        household_id: UUID,
        decision: Literal["approved", "rejected"],
        actor_subject_id: UUID,
        reviewed_at: datetime,
        grant_consumed_at: datetime,
        grant_id: UUID,
        decision_action_id: UUID,
    ) -> None:
        if type(key) is not ApprovalRequestKey:
            raise TypeError("exact memory request key required")
        key.__post_init__()
        if key.namespace != "memory":
            raise ValueError("memory request namespace required")
        if any(
            type(value) is not UUID
            for value in (household_id, actor_subject_id, grant_id, decision_action_id)
        ):
            raise TypeError("exact decision UUIDs required")
        if decision_action_id == key.request_id:
            raise ValueError("distinct deciding action required")
        if type(decision) is not str or decision not in ("approved", "rejected"):
            raise ValueError("human memory decision required")
        for value in (reviewed_at, grant_consumed_at):
            if (
                type(value) is not datetime
                or value.tzinfo is None
                or value.utcoffset() != timedelta(0)
            ):
                raise ValueError("UTC decision time required")
        if grant_consumed_at > reviewed_at:
            raise ValueError("decision precedes grant consumption")

        request = self._evidence.require_existing_request_in_tx(
            tx,
            key=key,
            household_id=household_id,
        )
        if request is None:
            return
        if type(request) is not ApprovalRequestEvidence:
            raise TypeError("exact approval request required")
        request.__post_init__()
        if request.key != key or request.household_id != household_id:
            raise PermissionError("memory approval request mismatch")
        if not request.created_at <= reviewed_at < request.expires_at:
            raise PermissionError("memory approval review interval invalid")

        value = ApprovalDecisionEvidence(
            key=key,
            household_id=household_id,
            request_commitment=self._commitments.seal_request(request).commitment,
            decision=decision,
            cause="memory_decision",
            actor_subject_id=actor_subject_id,
            reviewed_at=reviewed_at,
            grant_consumed_at=grant_consumed_at,
            grant_id=grant_id,
            decision_action_id=decision_action_id,
            claim_id=None,
            receipt_id=None,
            enrollment_id=None,
        )
        self._evidence.put_decision_in_tx(tx, value)
