from __future__ import annotations

from typing import Protocol
from uuid import UUID

from tuntun_core.services.actions.approval_evidence import (
    ApprovalRequestEvidence,
    ApprovalRequestKey,
)
from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol, UnitOfWorkProtocol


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
