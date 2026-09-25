from __future__ import annotations

from uuid import uuid4

import pytest
from tuntun_contracts.base import Sensitivity
from tuntun_contracts.memory import MemoryAudience, MemoryProposalDraft, PreferenceContent
from tuntun_core.services.actions.parameter_binding import child_memory_decision_parameters

from tests.unit.actions.test_action_validator import _context, _memory_decision_draft


@pytest.mark.parametrize("action_name", ("memory.approve", "memory.edit_approve", "memory.reject"))
@pytest.mark.parametrize("mismatch", (False, True))
def test_canonical_child_parameters_require_exact_original_kind(action_name, mismatch):
    draft = _memory_decision_draft(action_name, child_evidence=True)
    context = _context()
    content = PreferenceContent(category="voice", key="detail", value="brief", strength_micros=1)
    proposal = MemoryProposalDraft(
        proposal_id=draft.proposal_id_ref,
        schema_version="1.0",
        operation="create",
        household_id=context.household_id,
        subject_id=draft.subject_id,
        session_id=context.session_id,
        turn_id=context.turn_id,
        idempotency_key=uuid4(),
        content=content,
        audience=MemoryAudience.GUARDIAN_CHILD,
        target_memory_id=None,
        expected_version=None,
        sensitivity=Sensitivity.PERSONAL,
        confidence_micros=1,
        reason="child claim",
        claim_commitment=draft.parameters_commitment,
        source_receipt_ids=(uuid4(),),
        expires_at=draft.expires_at,
    )
    if mismatch:
        draft = draft.model_copy(
            update={
                "child_decision_evidence": draft.child_decision_evidence.model_copy(
                    update={"original_kind": "policy"}
                )
            }
        )
    final_content = None if action_name == "memory.reject" else draft.edited_content or content
    if mismatch:
        with pytest.raises(PermissionError, match="original kind"):
            child_memory_decision_parameters(
                draft=draft, memory_proposal=proposal, final_content=final_content
            )
    else:
        parameters = child_memory_decision_parameters(
            draft=draft, memory_proposal=proposal, final_content=final_content
        )
        assert parameters["child_decision_evidence"]["original_kind"] == "preference"
