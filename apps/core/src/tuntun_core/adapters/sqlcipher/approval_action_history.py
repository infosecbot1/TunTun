"""Close pending signed action approvals inside the caller's transaction."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import cast
from uuid import UUID

from tuntun_core.adapters.sqlcipher.approval_evidence import ApprovalEvidenceRepository
from tuntun_core.services.actions.approval_evidence import (
    ApprovalClosureEvidence,
    ApprovalEvidenceCommitments,
    ApprovalRequestEvidence,
    ApprovalRequestKey,
)
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol


class SqlActionApprovalClosureWriter:
    def __init__(
        self,
        *,
        evidence: ApprovalEvidenceRepository,
        commitments: ApprovalEvidenceCommitments,
    ) -> None:
        if type(evidence) is not ApprovalEvidenceRepository:
            raise TypeError("exact approval evidence repository required")
        if type(commitments) is not ApprovalEvidenceCommitments:
            raise TypeError("exact approval commitments required")
        self._evidence = evidence
        self._commitments = commitments

    def close_pending_actor_requests_in_tx(
        self,
        tx: UnitOfWorkProtocol,
        *,
        household_id: UUID,
        actor_subject_id: UUID,
        through_generation: int,
        closed_at: datetime,
    ) -> None:
        if type(household_id) is not UUID or type(actor_subject_id) is not UUID:
            raise TypeError("exact action approval closure identifiers required")
        if type(through_generation) is not int:
            raise TypeError("exact action approval closure generation required")
        if through_generation < 1:
            raise ValueError("positive action approval closure generation required")
        if type(closed_at) is not datetime:
            raise TypeError("exact action approval closure time required")
        if closed_at.tzinfo is None or closed_at.utcoffset() != timedelta(0):
            raise ValueError("UTC action approval closure time required")

        statement = (
            "SELECT id,household_id,subject_id,subject_authority_generation "
            "FROM action_proposals WHERE household_id=? AND subject_id=? "
            "AND status='pending' AND approval_evidence_format=1"
        )
        parameters: tuple[object, ...] = (str(household_id), str(actor_subject_id))
        if through_generation <= 2**63 - 1:
            statement += " AND subject_authority_generation<=?"
            parameters += (through_generation,)
        rows = tx.exec_driver_sql(statement, parameters).fetchall()
        for raw_row in rows:
            request_id_raw, household_raw, actor_raw, generation = tuple(raw_row)
            try:
                if not all(
                    type(value) is str for value in (request_id_raw, household_raw, actor_raw)
                ):
                    raise ValueError
                request_id = UUID(cast(str, request_id_raw))
                selected_household = UUID(cast(str, household_raw))
                selected_actor = UUID(cast(str, actor_raw))
            except (TypeError, ValueError, AttributeError):
                raise ValueError("invalid selected action approval identity") from None
            if (
                str(request_id) != request_id_raw
                or str(selected_household) != household_raw
                or str(selected_actor) != actor_raw
                or selected_household != household_id
                or selected_actor != actor_subject_id
                or type(generation) is not int
                or generation < 1
                or generation > through_generation
            ):
                raise ValueError("invalid selected action approval identity")

            key = ApprovalRequestKey("action", request_id, 1)
            request = self._evidence.require_existing_request_in_tx(
                tx, key=key, household_id=household_id
            )
            if type(request) is not ApprovalRequestEvidence:
                raise ValueError("selected action approval request required")
            request.__post_init__()
            if (
                request.key != key
                or request.household_id != selected_household
                or request.actor_subject_id != selected_actor
                or request.actor_authority_generation != generation
            ):
                raise PermissionError("selected action approval request mismatch")
            self._evidence.put_closure_in_tx(
                tx,
                ApprovalClosureEvidence(
                    key=key,
                    household_id=selected_household,
                    request_commitment=self._commitments.seal_request(request).commitment,
                    cause="subject_revoked",
                    actor_subject_id=None,
                    closed_at=closed_at,
                ),
            )
