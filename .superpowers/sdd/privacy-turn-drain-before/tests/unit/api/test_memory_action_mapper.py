from __future__ import annotations

from uuid import uuid4

import pytest
from pydantic import ValidationError
from tuntun_core.api.memory_action_mapper import (
    MemoryApproveIntent,
    MemoryEditApproveIntent,
    _require_intent,
)


@pytest.mark.parametrize("value", (False, 1, "true", None))
def test_constructed_intent_requires_exact_true_confirmation(value):
    intent = MemoryApproveIntent.model_construct(approval_id="appr_" + "A" * 43, confirmed=value)
    with pytest.raises(PermissionError):
        _require_intent(intent)


def test_intent_rejects_subclass_extra_authority_and_raw_uuid():
    class Subclass(MemoryApproveIntent):
        pass

    with pytest.raises(PermissionError):
        _require_intent(Subclass(approval_id="appr_" + "A" * 43, confirmed=True))
    with pytest.raises(ValidationError):
        MemoryApproveIntent(approval_id=str(uuid4()), confirmed=True)
    valid = MemoryApproveIntent(approval_id="appr_" + "A" * 43, confirmed=True)
    with pytest.raises(PermissionError):
        _require_intent(valid.model_copy(update={"child_profile_id": uuid4()}))


def test_preference_edit_keeps_existing_512_character_bound():
    values = {"approval_id": "appr_" + "A" * 43, "confirmed": True}
    assert (
        len(MemoryEditApproveIntent(**values, replacement_value="x" * 512).replacement_value) == 512
    )
    with pytest.raises(ValidationError):
        MemoryEditApproveIntent(**values, replacement_value="x" * 513)


def test_public_memory_intent_cannot_supply_original_kind():
    with pytest.raises(ValidationError):
        MemoryApproveIntent(
            approval_id="appr_" + "A" * 43, confirmed=True, original_kind="preference"
        )
