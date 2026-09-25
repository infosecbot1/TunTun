"""Authenticated approval closure semantics inside the caller's transaction."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

from tuntun_core.services.actions.approval_evidence import (
    ApprovalClosureEvidence,
    ApprovalEvidenceCommitments,
    ApprovalRequestEvidence,
    ApprovalRequestKey,
)
from tuntun_core.services.actions.approval_evidence_port import ApprovalEventEvidencePort
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol


class ApprovalClosureHistory:
    def __init__(
        self,
        *,
        evidence: ApprovalEventEvidencePort,
        commitments: ApprovalEvidenceCommitments,
    ) -> None:
        if type(commitments) is not ApprovalEvidenceCommitments:
            raise TypeError("exact approval evidence commitments required")
        self._evidence = evidence
        self._commitments = commitments

    def preserve_first_closure_in_tx(
        self,
        tx: UnitOfWorkProtocol,
        *,
        namespace: Literal["action", "memory"],
        request_id: UUID,
        request_version: int,
        household_id: UUID,
        cause: Literal["subject_revoked", "consent_revoked", "profile_deleted"],
        actor_subject_id: UUID | None,
        closed_at: datetime,
    ) -> None:
        if type(namespace) is not str or namespace not in ("action", "memory"):
            raise ValueError("invalid approval closure namespace")
        if type(request_id) is not UUID:
            raise ValueError("invalid approval closure request id")
        if type(request_version) is not int or request_version != 1:
            raise ValueError("invalid approval closure request version")
        if type(household_id) is not UUID:
            raise ValueError("invalid approval closure household id")
        if type(cause) is not str or cause not in (
            "subject_revoked",
            "consent_revoked",
            "profile_deleted",
        ):
            raise ValueError("invalid approval closure cause")
        if (cause == "subject_revoked" and actor_subject_id is not None) or (
            cause != "subject_revoked" and type(actor_subject_id) is not UUID
        ):
            raise ValueError("invalid approval closure actor")
        if (
            type(closed_at) is not datetime
            or closed_at.tzinfo is None
            or closed_at.utcoffset() != timedelta(0)
            or len(utc_storage(closed_at)) != 27
        ):
            raise ValueError("invalid approval closure timestamp")

        key = ApprovalRequestKey(namespace, request_id, request_version)
        request = self._evidence.require_existing_request_in_tx(
            tx, key=key, household_id=household_id
        )
        if request is None:
            return
        if type(request) is not ApprovalRequestEvidence:
            raise TypeError("exact approval request required")
        request.__post_init__()
        if request.key != key or request.household_id != household_id:
            raise PermissionError("approval closure request mismatch")
        self._evidence.put_closure_in_tx(
            tx,
            ApprovalClosureEvidence(
                key=key,
                household_id=household_id,
                request_commitment=self._commitments.seal_request(request).commitment,
                cause=cause,
                actor_subject_id=actor_subject_id,
                closed_at=closed_at,
            ),
        )
