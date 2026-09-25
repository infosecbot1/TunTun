from __future__ import annotations

import hmac
from datetime import datetime, timedelta
from typing import Annotated, Literal, Protocol, cast
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator
from tuntun_contracts.actions import (
    ChildMemoryDecisionEvidence,
    MemoryActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import Commitment, canonical_mapping_bytes
from tuntun_contracts.memory import (
    MemoryContent,
    MemoryProposalDraft,
    PreferenceContent,
    ProposalContext,
)
from tuntun_core.adapters.sqlcipher.memory_approval_locators import SqlMemoryApprovalLocatorService
from tuntun_core.api.memory_review import PreparedMemoryReview
from tuntun_core.api.mutations import MappedOwnerMutation
from tuntun_core.api.owner_admin_dtos import ApprovalHandle
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.api.profile_action_mapper import (
    ProfileDeleteIntent,
    ProfileExportIntent,
    ProfileLifecycleActionMapper,
    _require_context,
)
from tuntun_core.services.actions.parameter_binding import (
    ActionResourceScopeBuilder,
    child_memory_decision_parameters,
)
from tuntun_core.services.actions.provenance import ActionProposalProvenance
from tuntun_core.services.identity.runtime import PrivateCommitmentService
from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol


class _MemoryIntent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    approval_id: ApprovalHandle
    confirmed: Literal[True]

    @field_validator("confirmed", mode="before")
    @classmethod
    def exact_confirmation(cls, value: object) -> Literal[True]:
        if value is not True:
            raise ValueError("exact true confirmation required")
        return True


class MemoryApproveIntent(_MemoryIntent):
    action_name: Literal["memory.approve"] = "memory.approve"


class MemoryRejectIntent(_MemoryIntent):
    action_name: Literal["memory.reject"] = "memory.reject"


class MemoryEditApproveIntent(_MemoryIntent):
    action_name: Literal["memory.edit_approve"] = "memory.edit_approve"
    replacement_value: Annotated[str, Field(min_length=1, max_length=512)]


type MemoryDecisionIntent = MemoryApproveIntent | MemoryRejectIntent | MemoryEditApproveIntent
_INTENTS = {MemoryApproveIntent, MemoryRejectIntent, MemoryEditApproveIntent}


class _Sources(Protocol):
    async def issue_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        context: ProposalContext,
        *,
        origin: Literal["admin", "local"],
    ) -> UUID: ...


class _Clock(Protocol):
    def now(self) -> datetime: ...


class _Ids(Protocol):
    def uuid4(self) -> UUID: ...


class MemoryDecisionActionMapper:
    def __init__(
        self,
        *,
        locators: SqlMemoryApprovalLocatorService,
        commitments: PrivateCommitmentService,
        provenance: ActionProposalProvenance,
        sources: _Sources,
        clock: _Clock,
        ids: _Ids,
    ) -> None:
        self._locators = locators
        self._commitments = commitments
        self._provenance = provenance
        self._sources = sources
        self._clock = clock
        self._ids = ids

    def intent_commitment(
        self, context: OwnerRequestContext, idempotency_key: UUID, intent: object
    ) -> Commitment:
        closed = _require_intent(intent)
        _require_context(context, idempotency_key)
        return self._commitments.commit_private(
            "owner.memory-decision.intent.v1",
            canonical_mapping_bytes(
                {
                    "principal": context.principal.model_dump(mode="json"),
                    "lan_origin_generation": context.lan_origin_generation,
                    "idempotency_key": idempotency_key,
                    "intent": closed.model_dump(mode="json"),
                }
            ),
        )

    async def map_in_uow(
        self, uow: object, context: OwnerRequestContext, intent: object, idempotency_key: UUID
    ) -> MappedOwnerMutation:
        closed = _require_intent(intent)
        commitment = self.intent_commitment(context, idempotency_key, closed)
        transaction = cast(AsyncUnitOfWorkProtocol, uow)
        current = await self._locators.resolve_in_uow(transaction, context, closed.approval_id)
        proposal, captured = current.proposal, current.captured
        if proposal.content is None or proposal.content.kind == "working":
            raise PermissionError("memory_approval_proposal_invalid")
        final_content = _final_content(closed, proposal.content)
        evidence = ChildMemoryDecisionEvidence(
            original_kind=proposal.content.kind,
            subject_authority_generation=captured.subject_authority_generation,
            guardian_id=captured.guardian_id,
            guardian_generation=captured.guardian_generation,
            child_consent_receipt_id=captured.child_consent_receipt_id,
            proposal_authority_commitment=captured.commitment,
            result_memory_id=None
            if type(closed) is MemoryRejectIntent
            else (
                proposal.target_memory_id if proposal.operation == "replace" else self._ids.uuid4()
            ),
            target_valid_until=current.target_valid_until,
        )
        principal = context.principal
        draft = MemoryActionDraft(
            proposal_id=self._ids.uuid4(),
            schema_version="1.0",
            action_name=closed.action_name,
            resource_type="memory",
            resource_id=proposal.proposal_id,
            subject_id=proposal.subject_id,
            proposal_id_ref=proposal.proposal_id,
            expected_version=captured.proposal_version,
            decision="reject" if type(closed) is MemoryRejectIntent else "approve",
            edited_content=final_content if type(closed) is MemoryEditApproveIntent else None,
            child_decision_evidence=evidence,
            parameters_commitment=commitment,
            uncertainty_micros=0,
            expires_at=min(
                current.locator_expires_at,
                proposal.expires_at,
                self._clock.now() + timedelta(minutes=5),
                principal.idle_expires_at,
                principal.absolute_expires_at,
            ),
            idempotency_key=idempotency_key,
        )
        draft = MemoryActionDraft.model_validate(
            {
                **draft.model_dump(mode="python"),
                "parameters_commitment": self._parameters(draft, proposal, final_content),
            },
            strict=True,
        )
        proposal_context = ProposalContext(
            household_id=principal.household_id,
            subject_id=principal.subject_id,
            actor_subject_id=principal.subject_id,
            session_id=principal.admin_session_id,
            turn_id=self._ids.uuid4(),
        )
        source_id = await self._sources.issue_in_uow(transaction, proposal_context, origin="admin")
        self._provenance.attach_local(
            draft, proposal_context, source_receipt_id=source_id, origin="admin"
        )
        return MappedOwnerMutation(
            draft=draft,
            context=proposal_context,
            resource_scope=ActionResourceScopeBuilder().build(draft),
            intent_commitment=commitment,
            display_text="Review the exact child memory decision.",
        )

    def _parameters(
        self, draft: MemoryActionDraft, proposal: MemoryProposalDraft, content: MemoryContent | None
    ) -> Commitment:
        if type(proposal) is not MemoryProposalDraft:
            raise PermissionError("memory_approval_proposal_invalid")
        return self._commitments.commit_private(
            "action.parameters",
            canonical_mapping_bytes(
                child_memory_decision_parameters(
                    draft=draft, memory_proposal=proposal, final_content=content
                )
            ),
        )

    async def review_in_uow(
        self,
        uow: object,
        context: OwnerRequestContext,
        intent: object,
        action: ValidatedActionProposal,
    ) -> PreparedMemoryReview:
        closed = _require_intent(intent)
        current = await self._locators.resolve_in_uow(
            cast(AsyncUnitOfWorkProtocol, uow), context, closed.approval_id
        )
        draft = action.draft
        if type(draft) is not MemoryActionDraft or draft.child_decision_evidence is None:
            raise PermissionError("memory_approval_review_invalid")
        proposal, captured, evidence = (
            current.proposal,
            current.captured,
            draft.child_decision_evidence,
        )
        final_content = _final_content(closed, proposal.content)
        expected = self._parameters(draft, proposal, final_content)
        if (
            draft.action_name != closed.action_name
            or draft.proposal_id_ref != proposal.proposal_id
            or draft.expected_version != captured.proposal_version
            or draft.subject_id != proposal.subject_id
            or action.binding.subject_id != context.principal.subject_id
            or evidence.guardian_id != captured.guardian_id
            or evidence.guardian_generation != captured.guardian_generation
            or evidence.subject_authority_generation != captured.subject_authority_generation
            or evidence.child_consent_receipt_id != captured.child_consent_receipt_id
            or evidence.proposal_authority_commitment != captured.commitment
            or evidence.target_valid_until != current.target_valid_until
            or draft.edited_content
            != (final_content if type(closed) is MemoryEditApproveIntent else None)
            or expected.algorithm != draft.parameters_commitment.algorithm
            or expected.key_id != draft.parameters_commitment.key_id
            or not hmac.compare_digest(expected.value_b64, draft.parameters_commitment.value_b64)
            or action.binding.parameter_commitment != draft.parameters_commitment
            or draft.expires_at <= self._clock.now()
        ):
            raise PermissionError("memory_approval_review_changed")
        content = final_content if final_content is not None else proposal.content
        if content is None or proposal.audience is None or proposal.operation == "delete":
            raise PermissionError("memory_approval_review_invalid")
        return PreparedMemoryReview(
            approval_id=closed.approval_id,
            child_profile_id=proposal.subject_id,
            decision=cast(
                Literal["approve", "edit_approve", "reject"],
                closed.action_name.removeprefix("memory."),
            ),
            operation=proposal.operation,
            proposal_version=captured.proposal_version,
            target_version=proposal.expected_version,
            content=content,
            audience=proposal.audience,
            sensitivity=proposal.sensitivity,
            expires_at=draft.expires_at,
            target_valid_until=current.target_valid_until,
        )


class OwnerActionMapper:
    """Exact-type dispatch keeps every profile operation on its existing mapper."""

    def __init__(
        self, *, profiles: ProfileLifecycleActionMapper, memory: MemoryDecisionActionMapper
    ) -> None:
        self._profiles, self._memory = profiles, memory

    def _mapper(self, intent: object) -> ProfileLifecycleActionMapper | MemoryDecisionActionMapper:
        if type(intent) in {ProfileExportIntent, ProfileDeleteIntent}:
            return self._profiles
        if type(intent) in _INTENTS:
            return self._memory
        raise PermissionError("owner_mutation_intent_invalid")

    def intent_commitment(
        self, context: OwnerRequestContext, idempotency_key: UUID, intent: object
    ) -> Commitment:
        return self._mapper(intent).intent_commitment(context, idempotency_key, intent)

    async def map_in_uow(
        self, uow: object, context: OwnerRequestContext, intent: object, idempotency_key: UUID
    ) -> MappedOwnerMutation:
        return await self._mapper(intent).map_in_uow(uow, context, intent, idempotency_key)

    async def review_in_uow(
        self,
        uow: object,
        context: OwnerRequestContext,
        intent: object,
        action: ValidatedActionProposal,
    ) -> PreparedMemoryReview | None:
        mapper = self._mapper(intent)
        if mapper is self._profiles:
            return None
        return await self._memory.review_in_uow(uow, context, intent, action)


def _require_intent(intent: object) -> MemoryDecisionIntent:
    if type(intent) not in _INTENTS:
        raise PermissionError("memory_mutation_intent_invalid")
    typed = cast(MemoryDecisionIntent, intent)
    try:
        closed = type(typed).model_validate(typed.model_dump(mode="python", warnings=False))
    except (TypeError, ValueError):
        raise PermissionError("memory_mutation_intent_invalid") from None
    if closed != typed or set(vars(typed)) != set(type(typed).model_fields):
        raise PermissionError("memory_mutation_intent_invalid")
    return closed


def _final_content(
    intent: MemoryDecisionIntent, content: MemoryContent | None
) -> MemoryContent | None:
    if content is None or content.kind == "working":
        raise PermissionError("memory_approval_content_invalid")
    if type(intent) is MemoryRejectIntent:
        return None
    if type(intent) is MemoryEditApproveIntent:
        if type(content) is not PreferenceContent:
            raise PermissionError("memory_approval_edit_requires_preference")
        return PreferenceContent.model_validate(
            {**content.model_dump(mode="python"), "value": intent.replacement_value}, strict=True
        )
    return content
