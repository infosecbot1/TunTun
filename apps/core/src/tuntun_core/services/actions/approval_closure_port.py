"""Cycle-free scalar boundary for preserving approval closure history."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol


class ApprovalClosureHistoryPort(Protocol):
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
    ) -> None: ...
