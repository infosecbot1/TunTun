from __future__ import annotations

from tuntun_contracts.actions import ActionProposalDraft, MemoryActionDraft
from tuntun_contracts.policy import AssuranceLevel
from tuntun_core.services.policy.action_registry import ActionRule
from tuntun_core.services.policy.assurance import required_assurance_floor

_CHILD_MEMORY_DECISIONS = frozenset(
    {
        "memory.approve",
        "memory.edit_approve",
        "memory.reject",
    }
)


def proposal_assurance(
    rule: ActionRule,
    draft: ActionProposalDraft,
) -> AssuranceLevel:
    configured = rule.assurance
    if (
        type(draft) is MemoryActionDraft
        and draft.action_name in _CHILD_MEMORY_DECISIONS
        and draft.child_decision_evidence is not None
    ):
        return required_assurance_floor(
            configured,
            AssuranceLevel.PASSKEY_VERIFIED,
        )
    return configured
