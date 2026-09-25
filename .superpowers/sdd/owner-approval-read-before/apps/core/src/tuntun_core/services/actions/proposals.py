from __future__ import annotations

import hmac
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from tuntun_contracts.actions import ActionBinding, ValidatedActionProposal
from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import Commitment
from tuntun_contracts.memory import ProposalContext
from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol

from .parameter_binding import ActionBindingVerifier
from .provenance import ActionProposalProvenance, ActionProvenanceAttestation
from .validator import ActionValidator

ActionProposalStatus = Literal["pending", "executed", "expired"]
ActionIdempotencyScope = tuple[UUID, str, str, UUID]
_ASSURANCE_VALUES = frozenset(
    {
        "guest",
        "identified",
        "confirmed",
        "pin_verified",
        "passkey_verified",
        "recovery_verified",
    }
)


def _is_utc_datetime(value: object) -> bool:
    if type(value) is not datetime:
        return False
    offset = value.utcoffset()
    return value.tzinfo is not None and offset is not None and offset.total_seconds() == 0


class _ProfileProjection(Protocol):
    active: bool
    authority_generation: int
    revoked_at: datetime | None


class _ProfileRepository(Protocol):
    async def get_scoped(self, household_id: UUID, subject_id: UUID) -> _ProfileProjection: ...


@dataclass(frozen=True, slots=True)
class EncryptedActionProposal:
    ciphertext: bytes
    nonce: bytes
    wrapped_dek: bytes
    root_key_id: str
    draft_commitment: Commitment

    def __post_init__(self) -> None:
        if type(self.ciphertext) is not bytes or len(self.ciphertext) < 16:
            raise ValueError("action proposal ciphertext is invalid")
        if type(self.nonce) is not bytes or len(self.nonce) != 24:
            raise ValueError("action proposal nonce envelope is invalid")
        if type(self.wrapped_dek) is not bytes or len(self.wrapped_dek) != 48:
            raise ValueError("action proposal wrapped DEK is invalid")
        if type(self.root_key_id) is not str or not self.root_key_id:
            raise ValueError("action proposal root key id is invalid")
        if type(self.draft_commitment) is not Commitment:
            raise TypeError("action proposal draft commitment must be exact")


class ActionProposalCryptoPort(Protocol):
    def seal(self, proposal: ValidatedActionProposal) -> EncryptedActionProposal: ...

    def open(
        self,
        envelope: EncryptedActionProposal,
        *,
        household_id: UUID,
        proposal_id: UUID,
    ) -> ValidatedActionProposal: ...


class _ActionProposalRepository(Protocol):
    async def find_scope_locked(
        self,
        scope: ActionIdempotencyScope,
    ) -> PersistedActionProposal | None: ...

    async def insert(self, proposal: PersistedActionProposal) -> None: ...

    async def lock(self, proposal_id: UUID) -> PersistedActionProposal: ...


class ActionProposalUnitOfWork(AsyncUnitOfWorkProtocol, Protocol):
    profiles: _ProfileRepository
    action_proposals: _ActionProposalRepository

    async def commit(self) -> None: ...

    async def rollback(self) -> None: ...


class ActionSourceEvidencePort(Protocol):
    async def require_exact_source_in_uow(
        self,
        uow: ActionProposalUnitOfWork,
        attestation: ActionProvenanceAttestation,
        context: ProposalContext,
    ) -> None: ...


class ActionProposalAuditMapperPort(Protocol):
    def staged(self, proposal: StagedActionProposal) -> AuditDraft: ...


class ActionAuditPort(Protocol):
    async def append(self, uow: ActionProposalUnitOfWork, draft: AuditDraft) -> None: ...


@dataclass(frozen=True, slots=True)
class StagedActionProposal:
    validated: ValidatedActionProposal
    origin: Literal["provider", "admin", "local"]
    provenance_receipt_id: UUID
    subject_authority_generation: int | None
    status: ActionProposalStatus
    execution_receipt_id: UUID | None
    created_at: datetime
    expires_at: datetime

    @property
    def proposal_id(self) -> UUID:
        return self.validated.draft.proposal_id


@dataclass(frozen=True, slots=True)
class PersistedActionProposal:
    proposal_id: UUID
    household_id: UUID
    subject_id: UUID | None
    subject_authority_generation: int | None
    session_id: UUID
    turn_id: UUID
    origin: Literal["provider", "admin", "local"]
    schema_version: Literal["1.0"]
    action_name: str
    resource_type: str
    resource_id: UUID | None
    resource_scope: str
    encrypted_draft: EncryptedActionProposal
    parameter_commitment: Commitment
    provenance: ActionProvenanceAttestation
    uncertainty_micros: int
    idempotency_key: UUID
    policy_version: str
    required_assurance: Literal[
        "guest",
        "identified",
        "confirmed",
        "pin_verified",
        "passkey_verified",
        "recovery_verified",
    ]
    status: ActionProposalStatus
    execution_receipt_id: UUID | None
    created_at: datetime
    expires_at: datetime

    def __post_init__(self) -> None:
        identifiers = (self.proposal_id, self.household_id, self.session_id, self.turn_id)
        if any(type(value) is not UUID for value in identifiers):
            raise TypeError("persisted action proposal identifiers must be exact UUID values")
        if self.subject_id is not None and type(self.subject_id) is not UUID:
            raise TypeError("persisted action proposal subject must be an exact UUID")
        if self.resource_id is not None and type(self.resource_id) is not UUID:
            raise TypeError("persisted action proposal resource must be an exact UUID")
        if type(self.idempotency_key) is not UUID:
            raise TypeError("persisted action proposal idempotency key must be an exact UUID")
        if (self.subject_id is None) != (self.subject_authority_generation is None):
            raise ValueError("persisted action proposal subject authority is inconsistent")
        if self.subject_authority_generation is not None and (
            type(self.subject_authority_generation) is not int
            or self.subject_authority_generation < 1
        ):
            raise ValueError("persisted action proposal authority generation is invalid")
        if type(self.encrypted_draft) is not EncryptedActionProposal:
            raise TypeError("persisted action proposal envelope must be exact")
        if type(self.parameter_commitment) is not Commitment:
            raise TypeError("persisted action parameter commitment must be exact")
        if type(self.provenance) is not ActionProvenanceAttestation:
            raise TypeError("persisted action provenance must be exact")
        if self.origin not in {"provider", "admin", "local"}:
            raise ValueError("persisted action proposal origin is invalid")
        if self.origin != self.provenance.origin:
            raise ValueError("persisted action provenance origin is inconsistent")
        if self.schema_version != "1.0":
            raise ValueError("persisted action proposal schema is invalid")
        if (
            type(self.action_name) is not str
            or not 1 <= len(self.action_name) <= 128
            or type(self.resource_type) is not str
            or not 1 <= len(self.resource_type) <= 64
            or type(self.resource_scope) is not str
            or not 1 <= len(self.resource_scope) <= 256
            or type(self.policy_version) is not str
            or not 1 <= len(self.policy_version) <= 128
        ):
            raise ValueError("persisted action proposal text projection is invalid")
        if self.required_assurance not in _ASSURANCE_VALUES:
            raise ValueError("persisted action proposal assurance is invalid")
        if self.status not in {"pending", "executed", "expired"}:
            raise ValueError("persisted action proposal status is invalid")
        if (
            not _is_utc_datetime(self.created_at)
            or not _is_utc_datetime(self.expires_at)
            or self.expires_at <= self.created_at
        ):
            raise ValueError("persisted action proposal timestamps are invalid")
        if self.status == "executed":
            if type(self.execution_receipt_id) is not UUID:
                raise ValueError("executed action proposal requires a receipt")
        elif self.execution_receipt_id is not None:
            raise ValueError("open action proposal cannot have an execution receipt")
        if (
            type(self.uncertainty_micros) is not int
            or not 0 <= self.uncertainty_micros <= 1_000_000
        ):
            raise ValueError("persisted action proposal uncertainty is invalid")

    @property
    def idempotency_scope(self) -> ActionIdempotencyScope:
        return (
            self.household_id,
            self.action_name,
            self.resource_scope,
            self.idempotency_key,
        )

    def binding_projection(self) -> ActionBinding:
        return ActionBinding(
            household_id=self.household_id,
            proposal_id=self.proposal_id,
            turn_id=self.turn_id,
            idempotency_key=self.idempotency_key,
            action_name=self.action_name,
            resource_type=self.resource_type,
            resource_id=self.resource_id,
            parameter_commitment=self.parameter_commitment,
            policy_version=self.policy_version,
            session_id=self.session_id,
            subject_id=self.subject_id,
        )

    def context_projection(self) -> ProposalContext:
        return ProposalContext(
            household_id=self.household_id,
            subject_id=self.subject_id,
            actor_subject_id=self.subject_id,
            session_id=self.session_id,
            turn_id=self.turn_id,
        )


class _ClockPort(Protocol):
    def now(self) -> datetime: ...


ActionProposalUnitOfWorkFactory = Callable[
    [],
    AbstractAsyncContextManager[ActionProposalUnitOfWork],
]


class ActionProposalService:
    def __init__(
        self,
        *,
        validator: ActionValidator,
        provenance: ActionProposalProvenance,
        source_evidence: ActionSourceEvidencePort,
        crypto: ActionProposalCryptoPort,
        binding_verifier: ActionBindingVerifier,
        uow_factory: ActionProposalUnitOfWorkFactory,
        audit: ActionAuditPort,
        audit_mapper: ActionProposalAuditMapperPort,
        clock: _ClockPort,
    ) -> None:
        self._validator = validator
        self._provenance = provenance
        self._source_evidence = source_evidence
        self._crypto = crypto
        self._bindings = binding_verifier
        self._uow_factory = uow_factory
        self._audit = audit
        self._audit_mapper = audit_mapper
        self._clock = clock

    async def stage(
        self,
        draft: object,
        context: ProposalContext,
    ) -> StagedActionProposal:
        async with self._uow_factory() as uow:
            proposal = await self.stage_in_uow(uow, draft, context)
            await uow.commit()
            return proposal

    async def stage_in_uow(
        self,
        uow: ActionProposalUnitOfWork,
        draft: object,
        context: ProposalContext,
    ) -> StagedActionProposal:
        attestation = self._provenance.require_exact_draft(draft, context)
        validated = self._validator.validate(draft, context)
        self._require_attestation_scope(attestation, validated, context)
        await self._source_evidence.require_exact_source_in_uow(uow, attestation, context)
        generation = await self._require_current_subject(uow, validated.binding)
        now = self._clock.now()
        if validated.draft.expires_at <= now:
            raise PermissionError("expired_action_proposal")
        candidate = PersistedActionProposal(
            proposal_id=validated.draft.proposal_id,
            household_id=validated.binding.household_id,
            subject_id=validated.binding.subject_id,
            subject_authority_generation=generation,
            session_id=validated.binding.session_id,
            turn_id=validated.binding.turn_id,
            origin=attestation.origin,
            schema_version=validated.draft.schema_version,
            action_name=validated.draft.action_name,
            resource_type=validated.draft.resource_type,
            resource_id=validated.draft.resource_id,
            resource_scope=validated.resource_scope,
            encrypted_draft=self._crypto.seal(validated),
            parameter_commitment=validated.binding.parameter_commitment,
            provenance=attestation,
            uncertainty_micros=validated.draft.uncertainty_micros,
            idempotency_key=validated.draft.idempotency_key,
            policy_version=validated.binding.policy_version,
            required_assurance=validated.required_assurance,
            status="pending",
            execution_receipt_id=None,
            created_at=now,
            expires_at=validated.draft.expires_at,
        )
        existing = await uow.action_proposals.find_scope_locked(candidate.idempotency_scope)
        if existing is not None:
            loaded = self._open_persisted(existing)
            if not self._same_retry(existing, candidate, loaded.validated, validated):
                raise PermissionError("action_proposal_idempotency_conflict")
            return loaded
        await uow.action_proposals.insert(candidate)
        staged = self._to_staged(candidate, validated)
        await self._audit.append(uow, self._audit_mapper.staged(staged))
        return staged

    async def reload_validated_in_uow(
        self,
        uow: ActionProposalUnitOfWork,
        proposal_id: UUID,
    ) -> StagedActionProposal:
        if type(proposal_id) is not UUID:
            raise TypeError("action proposal id must be an exact UUID")
        return self._open_persisted(await uow.action_proposals.lock(proposal_id))

    async def require_pending_current_in_uow(
        self,
        uow: ActionProposalUnitOfWork,
        proposal_id: UUID,
        binding: ActionBinding,
    ) -> StagedActionProposal:
        if type(binding) is not ActionBinding:
            raise PermissionError("action_binding_mismatch")
        row = await uow.action_proposals.lock(proposal_id)
        proposal = self._open_persisted(row)
        self._bindings.require_exact(proposal.validated.binding, binding)
        if proposal.status != "pending":
            raise PermissionError("action_proposal_not_pending")
        if proposal.expires_at <= self._clock.now():
            raise PermissionError("expired_action_proposal")
        generation = await self._require_current_subject(uow, proposal.validated.binding)
        if generation != proposal.subject_authority_generation:
            raise PermissionError("current_subject_authority_required")
        return proposal

    async def _require_current_subject(
        self,
        uow: ActionProposalUnitOfWork,
        binding: ActionBinding,
    ) -> int | None:
        if binding.subject_id is None:
            return None
        try:
            profile = await uow.profiles.get_scoped(binding.household_id, binding.subject_id)
        except KeyError:
            raise PermissionError("current_subject_authority_required") from None
        if (
            type(profile.active) is not bool
            or not profile.active
            or profile.revoked_at is not None
            or type(profile.authority_generation) is not int
            or profile.authority_generation < 1
        ):
            raise PermissionError("current_subject_authority_required")
        return profile.authority_generation

    def _open_persisted(self, row: PersistedActionProposal) -> StagedActionProposal:
        if type(row) is not PersistedActionProposal:
            raise PermissionError("action_proposal_row_invalid")
        validated = self._crypto.open(
            row.encrypted_draft,
            household_id=row.household_id,
            proposal_id=row.proposal_id,
        )
        self._bindings.require_exact(row.binding_projection(), validated.binding)
        ordinary = (
            row.schema_version == validated.draft.schema_version
            and row.uncertainty_micros == validated.draft.uncertainty_micros
            and row.resource_scope == validated.resource_scope
            and row.required_assurance == validated.required_assurance
            and row.expires_at == validated.draft.expires_at
        )
        if not ordinary:
            raise PermissionError("action_proposal_projection_mismatch")
        context = row.context_projection()
        self._provenance.require_persisted_attestation(
            row.provenance,
            validated.draft,
            context,
        )
        self._require_attestation_scope(row.provenance, validated, context)
        return self._to_staged(row, validated)

    @staticmethod
    def _to_staged(
        row: PersistedActionProposal,
        validated: ValidatedActionProposal,
    ) -> StagedActionProposal:
        return StagedActionProposal(
            validated=validated,
            origin=row.origin,
            provenance_receipt_id=row.provenance.source_receipt_id,
            subject_authority_generation=row.subject_authority_generation,
            status=row.status,
            execution_receipt_id=row.execution_receipt_id,
            created_at=row.created_at,
            expires_at=row.expires_at,
        )

    @staticmethod
    def _same_retry(
        existing: PersistedActionProposal,
        candidate: PersistedActionProposal,
        existing_validated: ValidatedActionProposal,
        candidate_validated: ValidatedActionProposal,
    ) -> bool:
        ordinary = (
            existing_validated == candidate_validated
            and existing.subject_authority_generation == candidate.subject_authority_generation
            and existing.provenance.origin == candidate.provenance.origin
            and existing.provenance.source_receipt_id == candidate.provenance.source_receipt_id
            and existing.provenance.household_id == candidate.provenance.household_id
            and existing.provenance.subject_id == candidate.provenance.subject_id
            and existing.provenance.actor_subject_id == candidate.provenance.actor_subject_id
            and existing.provenance.session_id == candidate.provenance.session_id
            and existing.provenance.turn_id == candidate.provenance.turn_id
            and existing.provenance.commitment.algorithm
            == candidate.provenance.commitment.algorithm
            and existing.provenance.commitment.key_id == candidate.provenance.commitment.key_id
            and existing.encrypted_draft.draft_commitment.algorithm
            == candidate.encrypted_draft.draft_commitment.algorithm
            and existing.encrypted_draft.draft_commitment.key_id
            == candidate.encrypted_draft.draft_commitment.key_id
        )
        provenance_equal = hmac.compare_digest(
            existing.provenance.commitment.value_b64.encode("ascii"),
            candidate.provenance.commitment.value_b64.encode("ascii"),
        )
        draft_equal = hmac.compare_digest(
            existing.encrypted_draft.draft_commitment.value_b64.encode("ascii"),
            candidate.encrypted_draft.draft_commitment.value_b64.encode("ascii"),
        )
        return bool(ordinary and provenance_equal and draft_equal)

    @staticmethod
    def _require_attestation_scope(
        attestation: ActionProvenanceAttestation,
        proposal: ValidatedActionProposal,
        context: ProposalContext,
    ) -> None:
        binding = proposal.binding
        if context.subject_id != context.actor_subject_id:
            raise PermissionError("action_proposal_context_mismatch")
        if (
            attestation.household_id != binding.household_id
            or attestation.subject_id != binding.subject_id
            or attestation.actor_subject_id != binding.subject_id
            or attestation.session_id != binding.session_id
            or attestation.turn_id != binding.turn_id
        ):
            raise PermissionError("action_proposal_provenance_mismatch")
