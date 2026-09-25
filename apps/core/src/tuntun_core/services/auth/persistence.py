from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.api.auth_dtos import OwnerCredentialCapability
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage


def retirement_time_from_row(row: Mapping[str, object], key: str) -> datetime | None:
    if key not in row:
        raise PermissionError("owner_authority_retirement_schema_required")
    value = row[key]
    if value is None:
        return None
    if type(value) is not str or len(value) != 27 or len(value.encode("utf-8")) != 27:
        raise PermissionError("owner_authority_retirement_invalid")
    try:
        result = parse_utc_storage(value)
    except (TypeError, ValueError) as error:
        raise PermissionError("owner_authority_retirement_invalid") from error
    if utc_storage(result) != value:
        raise PermissionError("owner_authority_retirement_invalid")
    return result


PreparedMutationState = Literal["open", "external_pending", "executed", "expired"]
OwnerAccessMode = Literal["loopback", "lan_https"]
WebAuthnChallengePurpose = Literal["login", "registration", "step_up", "restore", "owner_recovery"]
PasskeyTransport = Literal["ble", "hybrid", "internal", "nfc", "usb"]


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
    authority_retired_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class LanAdminSessionRecord:
    admin_session_id: UUID
    origin_generation: int
    created_at: datetime
    revoked_at: datetime | None
    revocation_reason: str | None


@dataclass(frozen=True, slots=True)
class WebAuthnChallengeRecord:
    id: UUID
    purpose: WebAuthnChallengePurpose
    challenge_bytes: bytes
    challenge_sha256: bytes
    public_key_options_json: bytes
    binding_json: bytes | None
    binding_hmac_key_id: str | None
    binding_hmac: bytes | None
    snapshot_hmac_key_id: str
    snapshot_hmac: bytes
    household_id: UUID
    subject_id: UUID | None
    credential_id: UUID | None
    prepared_mutation_id: UUID | None
    auth_grant_id: UUID | None
    admin_session_id: UUID | None
    idempotency_key: UUID | None
    access_mode: OwnerAccessMode
    rp_id: str
    origin: str
    capability: OwnerCredentialCapability | None
    owner_generation: int
    profile_version: int
    session_version: int | None
    issued_at: datetime
    expires_at: datetime
    consumed_at: datetime | None


@dataclass(frozen=True, slots=True)
class WebAuthnCredentialRecord:
    id: UUID
    household_id: UUID
    subject_id: UUID
    capability: OwnerCredentialCapability
    credential_id_bytes: bytes
    credential_id_sha256: bytes
    public_key_cose: bytes
    user_handle: bytes
    sign_count: int
    transports: tuple[PasskeyTransport, ...]
    rp_id: str
    origin: str
    owner_generation: int
    profile_version: int
    credential_version: int
    aaguid: str
    attestation_format: str
    device_type: str
    backed_up: bool
    created_at: datetime
    last_used_at: datetime | None
    revoked_at: datetime | None


class PreparedMutationRepositoryPort(Protocol):
    async def expire_stale_in_uow(self, *, now: datetime, limit: int) -> int: ...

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


class WebAuthnChallengeRepositoryPort(Protocol):
    async def find_open_by_id_in_uow(
        self,
        purpose: WebAuthnChallengePurpose,
        challenge_id: UUID,
        *,
        now: datetime,
    ) -> WebAuthnChallengeRecord: ...
    async def insert_in_uow(self, record: WebAuthnChallengeRecord) -> WebAuthnChallengeRecord: ...

    async def find_open_by_challenge_hash_in_uow(
        self,
        purpose: WebAuthnChallengePurpose,
        challenge_sha256: bytes,
        *,
        now: datetime,
    ) -> WebAuthnChallengeRecord: ...

    async def consume_by_challenge_hash_in_uow(
        self,
        purpose: WebAuthnChallengePurpose,
        challenge_sha256: bytes,
        *,
        now: datetime,
    ) -> WebAuthnChallengeRecord: ...


class WebAuthnCredentialRepositoryPort(Protocol):
    async def insert_in_uow(self, record: WebAuthnCredentialRecord) -> WebAuthnCredentialRecord: ...

    async def find_active_by_credential_id_hash_in_uow(
        self,
        credential_id_sha256: bytes,
        *,
        now: datetime,
    ) -> WebAuthnCredentialRecord: ...

    async def list_active_for_subject_in_uow(
        self,
        household_id: UUID,
        subject_id: UUID,
        *,
        now: datetime,
    ) -> tuple[WebAuthnCredentialRecord, ...]: ...

    async def active_count_for_subject_in_uow(
        self,
        household_id: UUID,
        subject_id: UUID,
        *,
        now: datetime,
    ) -> int: ...

    async def update_sign_count_in_uow(
        self,
        credential_id: UUID,
        *,
        current_sign_count: int,
        new_sign_count: int,
        now: datetime,
    ) -> WebAuthnCredentialRecord: ...

    async def revoke_in_uow(
        self,
        credential_id: UUID,
        household_id: UUID,
        *,
        revoked_at: datetime,
    ) -> None: ...
