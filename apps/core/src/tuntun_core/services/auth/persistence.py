from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import AdminSessionPrincipal

PreparedMutationState = Literal["open", "external_pending", "executed", "expired"]
OwnerAccessMode = Literal["loopback", "lan_https"]


@dataclass(frozen=True, slots=True)
class EncryptedPreparedMutationDisplay:
    ciphertext: bytes
    nonce: bytes
    wrapped_dek: bytes
    root_key_id: str


@dataclass(frozen=True, slots=True)
class PreparedMutationRecord:
    id: UUID
    admin_session_id: UUID
    proposal_id: UUID
    idempotency_key: UUID
    owner_generation: int
    profile_version: int
    session_version: int
    access_mode: OwnerAccessMode
    lan_origin_generation: int | None
    intent_commitment: Commitment
    encrypted_display: EncryptedPreparedMutationDisplay
    state: PreparedMutationState
    grant_id: UUID | None
    claim_id: UUID | None
    provider_name: str | None
    receipt_id: UUID | None
    created_at: datetime
    expires_at: datetime
    executed_at: datetime | None


@dataclass(frozen=True, slots=True)
class LanAdminSessionRecord:
    admin_session_id: UUID
    origin_generation: int
    created_at: datetime
    revoked_at: datetime | None
    revocation_reason: str | None


class PreparedMutationRepositoryPort(Protocol):
    async def insert_once_in_uow(
        self,
        record: PreparedMutationRecord,
        *,
        now: datetime,
    ) -> PreparedMutationRecord: ...

    async def lock_by_scope(
        self,
        admin_session_id: UUID,
        idempotency_key: UUID,
        *,
        now: datetime,
    ) -> PreparedMutationRecord: ...

    async def lock_for_execution_by_scope(
        self,
        admin_session_id: UUID,
        idempotency_key: UUID,
        *,
        now: datetime,
    ) -> PreparedMutationRecord: ...

    async def lock_by_proposal(
        self,
        proposal_id: UUID,
        *,
        now: datetime,
    ) -> PreparedMutationRecord: ...

    async def require_for_session(
        self,
        prepared_mutation_id: UUID,
        admin_session_id: UUID,
        idempotency_key: UUID,
        *,
        now: datetime,
    ) -> PreparedMutationRecord: ...

    async def mark_external_pending_in_uow(
        self,
        prepared_mutation_id: UUID,
        grant_id: UUID,
        claim_id: UUID,
        provider_name: str,
        *,
        now: datetime,
    ) -> PreparedMutationRecord: ...

    async def mark_executed_in_uow(
        self,
        prepared_mutation_id: UUID,
        grant_id: UUID,
        receipt_id: UUID,
        executed_at: datetime,
        *,
        now: datetime,
    ) -> PreparedMutationRecord: ...


class AdminSessionRepositoryPort(Protocol):
    async def require_principal_in_uow(
        self,
        principal: AdminSessionPrincipal,
        now: datetime,
    ) -> AdminSessionPrincipal: ...

    async def insert_in_uow(
        self,
        principal: AdminSessionPrincipal,
        auth_grant_id: UUID | None,
    ) -> None: ...

    async def revoke_in_uow(
        self,
        admin_session_id: UUID,
        revoked_at: datetime,
    ) -> None: ...


class LanAdminSessionRepositoryPort(Protocol):
    async def create_in_uow(
        self,
        admin_session_id: UUID,
        *,
        origin_generation: int,
        created_at: datetime,
    ) -> LanAdminSessionRecord: ...

    async def require_current_in_uow(
        self,
        admin_session_id: UUID,
        *,
        origin_generation: int,
        now: datetime,
    ) -> LanAdminSessionRecord: ...

    async def revoke_generation_in_uow(
        self,
        origin_generation: int,
        *,
        revoked_at: datetime,
        reason: str,
    ) -> int: ...
