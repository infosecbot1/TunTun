from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from typing import Protocol, cast
from uuid import UUID

from tuntun_contracts.memory import ProposalContext
from tuntun_core.services.providers.output_pipeline import OutputContext, ValidatedAssistantOutput
from tuntun_core.services.providers.output_validator import ProposalMapper
from tuntun_core.services.providers.response_receipts import VerifiedProviderResponseReceipt
from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol


class _ClockPort(Protocol):
    def now(self) -> object: ...


class _ActionProposalProvenancePort(Protocol):
    def attach(
        self,
        draft: object,
        verified_receipt: VerifiedProviderResponseReceipt,
    ) -> object: ...


class _ProfilesPort(Protocol):
    async def get_scoped(self, household_id: UUID, subject_id: UUID) -> object: ...


class _ProfileUnitOfWork(AsyncUnitOfWorkProtocol, Protocol):
    profiles: _ProfilesPort


class AssistantProposalMapperFactoryPort(Protocol):
    async def create(
        self,
        uow: _ProfileUnitOfWork,
        verified_receipt: VerifiedProviderResponseReceipt,
        output: ValidatedAssistantOutput,
        context: OutputContext,
    ) -> ProposalMapper: ...


class ProviderResponseReceiptVerifierPort(Protocol):
    async def require_exact_turn_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        receipt_id: UUID,
        route: object,
        turn: object,
    ) -> VerifiedProviderResponseReceipt: ...


class ProposalStagingPort(Protocol):
    async def stage_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        draft: object,
        context: ProposalContext,
    ) -> object: ...


@dataclass(frozen=True, slots=True)
class AssistantProposalStageResult:
    response_receipt_id: UUID
    memory_proposal_ids: tuple[UUID, ...]
    action_proposal_ids: tuple[UUID, ...]


@dataclass(frozen=True, slots=True)
class _CurrentTurnReferenceResolver:
    household_id: UUID
    subject_id: UUID
    session_id: UUID
    turn_id: UUID
    profile_class_value: str

    def subject(self, ref: object, **binding: object) -> UUID:
        if ref != "subject:current" or not self._matches_turn(binding):
            raise PermissionError("unknown_turn_reference")
        return self.subject_id

    def profile_class(self, subject_id: object, **binding: object) -> str:
        if subject_id != self.subject_id or not self._matches_turn(binding):
            raise PermissionError("unknown_turn_reference")
        return self.profile_class_value

    def memory(self, ref: object, **binding: object) -> UUID:
        del ref, binding
        raise PermissionError("unknown_turn_reference")

    def memory_version(self, ref: object, **binding: object) -> int:
        del ref, binding
        raise PermissionError("unknown_turn_reference")

    def timer(self, ref: object, **binding: object) -> UUID:
        del ref, binding
        raise PermissionError("unknown_turn_reference")

    def _matches_turn(self, binding: dict[str, object]) -> bool:
        return (
            binding.get("household_id") == self.household_id
            and binding.get("session_id") == self.session_id
            and binding.get("turn_id") == self.turn_id
        )


class CurrentTurnProposalMapperFactory:
    """Bind current-subject and create-new intents; stored-resource refs fail closed."""

    def __init__(
        self,
        *,
        provenance: _ActionProposalProvenancePort,
        commitment_root: bytes,
        key_id: str,
        clock: _ClockPort,
    ) -> None:
        self._provenance = provenance
        self._root = commitment_root
        self._key_id = key_id
        self._clock = clock

    async def create(
        self,
        uow: _ProfileUnitOfWork,
        verified_receipt: VerifiedProviderResponseReceipt,
        output: ValidatedAssistantOutput,
        context: OutputContext,
    ) -> ProposalMapper:
        if (
            type(verified_receipt) is not VerifiedProviderResponseReceipt
            or type(output) is not ValidatedAssistantOutput
            or type(context) is not OutputContext
        ):
            raise TypeError("assistant proposal mapper requires exact contract values")
        verified_receipt.require_scope(
            context.household_id,
            context.subject_id,
            context.session_id,
            context.turn_id,
        )
        refs: _CurrentTurnReferenceResolver | _NoTurnReferenceResolver
        if output.turn.memory_proposals:
            if context.subject_id is None:
                raise PermissionError("memory_proposal_subject_required")
            try:
                profile = await uow.profiles.get_scoped(context.household_id, context.subject_id)
            except KeyError:
                raise PermissionError("current_subject_authority_required") from None
            if (
                getattr(profile, "active", None) is not True
                or getattr(profile, "revoked_at", None) is not None
            ):
                raise PermissionError("current_subject_authority_required")
            raw_profile_class = getattr(profile, "profile_class", None)
            profile_class = getattr(raw_profile_class, "value", raw_profile_class)
            if type(profile_class) is not str:
                raise PermissionError("current_subject_authority_required")
            refs = _CurrentTurnReferenceResolver(
                household_id=context.household_id,
                subject_id=context.subject_id,
                session_id=context.session_id,
                turn_id=context.turn_id,
                profile_class_value=profile_class,
            )
        else:
            refs = _NoTurnReferenceResolver()
        return ProposalMapper(
            refs,
            self._provenance,
            verified_receipt,
            self._root,
            self._key_id,
            self._clock,
        )


class _NoTurnReferenceResolver:
    def subject(self, ref: object, **binding: object) -> UUID:
        del ref, binding
        raise PermissionError("unknown_turn_reference")

    def profile_class(self, subject_id: object, **binding: object) -> str:
        del subject_id, binding
        raise PermissionError("unknown_turn_reference")

    def memory(self, ref: object, **binding: object) -> UUID:
        del ref, binding
        raise PermissionError("unknown_turn_reference")

    def memory_version(self, ref: object, **binding: object) -> int:
        del ref, binding
        raise PermissionError("unknown_turn_reference")

    def timer(self, ref: object, **binding: object) -> UUID:
        del ref, binding
        raise PermissionError("unknown_turn_reference")


class AssistantProposalStager:
    def __init__(
        self,
        *,
        uow_factory: Callable[
            [],
            AbstractAsyncContextManager[AsyncUnitOfWorkProtocol],
        ],
        provider_receipts: ProviderResponseReceiptVerifierPort,
        mapper_factory: AssistantProposalMapperFactoryPort,
        memory_proposals: ProposalStagingPort,
        action_proposals: ProposalStagingPort,
    ) -> None:
        self._uow_factory = uow_factory
        self._provider_receipts = provider_receipts
        self._mapper_factory = mapper_factory
        self._memory_proposals = memory_proposals
        self._action_proposals = action_proposals

    async def stage(
        self,
        output: ValidatedAssistantOutput,
        context: OutputContext,
    ) -> AssistantProposalStageResult:
        if type(output) is not ValidatedAssistantOutput or type(context) is not OutputContext:
            raise TypeError("assistant proposal stage requires exact contract values")
        output.response_receipt.require_scope(
            context.household_id,
            context.subject_id,
            context.session_id,
            context.turn_id,
        )
        proposal_context = ProposalContext(
            household_id=context.household_id,
            subject_id=context.subject_id,
            actor_subject_id=context.subject_id,
            session_id=context.session_id,
            turn_id=context.turn_id,
        )
        memory_ids: list[UUID] = []
        action_ids: list[UUID] = []
        async with self._uow_factory() as uow:
            verified = await self._provider_receipts.require_exact_turn_in_uow(
                uow,
                output.response_receipt.receipt_id,
                output.route,
                output.turn,
            )
            if (
                type(verified) is not VerifiedProviderResponseReceipt
                or verified.receipt_id != output.response_receipt.receipt_id
            ):
                raise PermissionError("provider_response_receipt_binding")
            verified.require_scope(
                context.household_id,
                context.subject_id,
                context.session_id,
                context.turn_id,
            )
            mapper = await self._mapper_factory.create(
                cast(_ProfileUnitOfWork, uow),
                verified,
                output,
                context,
            )
            for index, memory_intent in enumerate(output.turn.memory_proposals):
                memory_draft = mapper.map_memory(
                    memory_intent,
                    context.household_id,
                    context.subject_id,
                    context.session_id,
                    context.turn_id,
                    index=index,
                )
                proposal_id = _proposal_id(memory_draft)
                await self._memory_proposals.stage_in_uow(
                    uow,
                    memory_draft,
                    proposal_context,
                )
                memory_ids.append(proposal_id)
            for index, action_intent in enumerate(output.turn.action_proposals):
                action_draft = mapper.map_action(
                    action_intent,
                    context.household_id,
                    context.subject_id,
                    context.session_id,
                    context.turn_id,
                    index=index,
                )
                proposal_id = _proposal_id(action_draft)
                await self._action_proposals.stage_in_uow(
                    uow,
                    action_draft,
                    proposal_context,
                )
                action_ids.append(proposal_id)
            await uow.commit()
        return AssistantProposalStageResult(
            response_receipt_id=verified.receipt_id,
            memory_proposal_ids=tuple(memory_ids),
            action_proposal_ids=tuple(action_ids),
        )


def _proposal_id(draft: object) -> UUID:
    proposal_id = getattr(draft, "proposal_id", None)
    if type(proposal_id) is not UUID:
        raise TypeError("mapped assistant proposal requires an exact UUID")
    return proposal_id
