from __future__ import annotations

from typing import Protocol
from uuid import UUID

from tuntun_core.services.actions.approval_evidence import (
    ApprovalClosureEvidence,
    ApprovalDecisionEvidence,
    ApprovalRequestEvidence,
    ApprovalRequestKey,
)
from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol, UnitOfWorkProtocol

type ExistingApprovalDecision = tuple[ApprovalRequestEvidence, ApprovalDecisionEvidence]


class ApprovalRequestEvidencePort(Protocol):
    def put_request_in_tx(self, tx: UnitOfWorkProtocol, value: ApprovalRequestEvidence) -> None: ...

    async def put_request_in_uow(
        self, uow: AsyncUnitOfWorkProtocol, value: ApprovalRequestEvidence
    ) -> None: ...

    def require_existing_request_in_tx(
        self, tx: UnitOfWorkProtocol, *, key: ApprovalRequestKey, household_id: UUID
    ) -> ApprovalRequestEvidence | None: ...

    async def require_existing_request_in_uow(
        self, uow: AsyncUnitOfWorkProtocol, *, key: ApprovalRequestKey, household_id: UUID
    ) -> ApprovalRequestEvidence | None: ...


class ApprovalEventEvidencePort(ApprovalRequestEvidencePort, Protocol):
    async def require_initial_request_in_uow(
        self, uow: AsyncUnitOfWorkProtocol, *, key: ApprovalRequestKey, household_id: UUID
    ) -> ApprovalRequestEvidence | None: ...

    def require_existing_decision_in_tx(
        self, tx: UnitOfWorkProtocol, *, key: ApprovalRequestKey, household_id: UUID
    ) -> ExistingApprovalDecision | None: ...

    async def require_existing_decision_in_uow(
        self, uow: AsyncUnitOfWorkProtocol, *, key: ApprovalRequestKey, household_id: UUID
    ) -> ExistingApprovalDecision | None: ...

    def put_decision_in_tx(
        self, tx: UnitOfWorkProtocol, value: ApprovalDecisionEvidence
    ) -> None: ...

    def put_closure_in_tx(self, tx: UnitOfWorkProtocol, value: ApprovalClosureEvidence) -> None: ...

    async def put_decision_in_uow(
        self, uow: AsyncUnitOfWorkProtocol, value: ApprovalDecisionEvidence
    ) -> None: ...

    async def put_closure_in_uow(
        self, uow: AsyncUnitOfWorkProtocol, value: ApprovalClosureEvidence
    ) -> None: ...
