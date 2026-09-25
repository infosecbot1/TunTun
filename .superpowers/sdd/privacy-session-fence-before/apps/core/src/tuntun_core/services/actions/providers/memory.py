from __future__ import annotations

from typing import Protocol

from tuntun_contracts.actions import ActionReceipt, MemoryActionDraft, ValidatedActionProposal
from tuntun_contracts.memory import DecideMemoryProposal, MemoryProposal
from tuntun_contracts.policy import AuthContext
from tuntun_core.services.actions.providers.timer import ActionReceiptFactoryPort
from tuntun_core.services.actions.receipts import ActionReceiptValidator
from tuntun_core.services.transactions.protocols import AsyncUnitOfWorkProtocol


class MemoryDecisionPort(Protocol):
    async def decide_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        command: DecideMemoryProposal,
        auth: AuthContext,
        *,
        action: ValidatedActionProposal,
    ) -> MemoryProposal: ...


class MemoryLocalActionProvider:
    provider_name = "memory"
    action_names = frozenset({"memory.approve", "memory.edit_approve", "memory.reject"})

    def __init__(self, decisions: MemoryDecisionPort, receipts: ActionReceiptFactoryPort) -> None:
        self._decisions = decisions
        self._receipts = receipts

    async def execute_in_uow(
        self, uow: AsyncUnitOfWorkProtocol, proposal: ValidatedActionProposal, auth: AuthContext
    ) -> ActionReceipt:
        if type(proposal) is not ValidatedActionProposal:
            raise PermissionError("action_provider_operation_mismatch")
        closed = ValidatedActionProposal.model_validate(
            proposal.model_dump(mode="python"), strict=True
        )
        draft = closed.draft
        if (
            type(draft) is not MemoryActionDraft
            or draft.action_name not in self.action_names
            or draft.proposal_id_ref is None
            or draft.expected_version is None
            or draft.decision is None
            or closed.resource_scope != f"memory:{draft.proposal_id_ref}"
        ):
            raise PermissionError("action_provider_operation_mismatch")
        await self._decisions.decide_in_uow(
            uow,
            DecideMemoryProposal(
                proposal_id=draft.proposal_id_ref,
                decision=draft.decision,
                edited_content=draft.edited_content,
                expected_version=draft.expected_version,
                decision_parameter_commitment=closed.binding.parameter_commitment,
            ),
            auth,
            action=closed,
        )
        receipt = self._receipts.executed(closed, provider_name=self.provider_name)
        return ActionReceiptValidator().require_exact(
            receipt,
            proposal_id=closed.binding.proposal_id,
            household_id=closed.binding.household_id,
            action_name=closed.binding.action_name,
            resource_scope=closed.resource_scope,
            resource_id=closed.binding.resource_id,
            idempotency_key=closed.binding.idempotency_key,
        )
