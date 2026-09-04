from __future__ import annotations

import inspect
from typing import Literal, Protocol
from uuid import UUID

from tuntun_contracts.memory import ProposalContext
from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol

from .provenance import ActionProvenanceAttestation


class ProviderActionSourceVerifierPort(Protocol):
    async def require_persisted_scope_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        receipt_id: UUID,
        *,
        household_id: UUID,
        subject_id: UUID | None,
        session_id: UUID,
        turn_id: UUID,
    ) -> object: ...


class LocalActionSourceVerifierPort(Protocol):
    async def require_persisted_source_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        receipt_id: UUID,
        *,
        origin: Literal["admin", "local"],
        household_id: UUID,
        subject_id: UUID | None,
        session_id: UUID,
        turn_id: UUID,
    ) -> None: ...


class ActionSourceEvidenceService:
    def __init__(
        self,
        provider_verifier: ProviderActionSourceVerifierPort,
        local_verifier: LocalActionSourceVerifierPort,
    ) -> None:
        provider_method = getattr(
            provider_verifier,
            "require_persisted_scope_in_uow",
            None,
        )
        if not callable(provider_method) or not inspect.iscoroutinefunction(provider_method):
            raise TypeError("provider source verifier is invalid")
        local_method = getattr(
            local_verifier,
            "require_persisted_source_in_uow",
            None,
        )
        if not callable(local_method) or not inspect.iscoroutinefunction(local_method):
            raise TypeError("local source verifier is invalid")
        self._provider = provider_verifier
        self._local = local_verifier

    async def require_exact_source_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        attestation: ActionProvenanceAttestation,
        context: ProposalContext,
    ) -> None:
        if (
            type(attestation) is not ActionProvenanceAttestation
            or type(context) is not ProposalContext
        ):
            raise PermissionError("action_proposal_source_scope_mismatch")
        expected_scope = (
            context.household_id,
            context.subject_id,
            context.actor_subject_id,
            context.session_id,
            context.turn_id,
        )
        actual_scope = (
            attestation.household_id,
            attestation.subject_id,
            attestation.actor_subject_id,
            attestation.session_id,
            attestation.turn_id,
        )
        if actual_scope != expected_scope or context.subject_id != context.actor_subject_id:
            raise PermissionError("action_proposal_source_scope_mismatch")
        if attestation.origin == "provider":
            await self._provider.require_persisted_scope_in_uow(
                uow,
                attestation.source_receipt_id,
                household_id=context.household_id,
                subject_id=context.subject_id,
                session_id=context.session_id,
                turn_id=context.turn_id,
            )
            return
        await self._local.require_persisted_source_in_uow(
            uow,
            attestation.source_receipt_id,
            origin=attestation.origin,
            household_id=context.household_id,
            subject_id=context.subject_id,
            session_id=context.session_id,
            turn_id=context.turn_id,
        )
