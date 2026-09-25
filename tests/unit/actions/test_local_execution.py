from __future__ import annotations

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.actions import ActionReceipt
from tuntun_core.services.actions.local_execution import LocalActionExecution


def _receipt() -> ActionReceipt:
    resource_id = uuid4()
    return ActionReceipt(
        receipt_id=uuid4(),
        proposal_id=uuid4(),
        household_id=uuid4(),
        action_name="timer.create",
        resource_scope=f"timer:{resource_id}",
        resource_id=resource_id,
        idempotency_key=uuid4(),
        outcome="executed",
        reason_code="timer.executed",
        occurred_at=datetime(2026, 9, 22, 8, 0, tzinfo=UTC),
    )


@pytest.mark.parametrize("enrollment_id", [None, uuid4()])
def test_local_action_execution_preserves_exact_references(
    enrollment_id: UUID | None,
) -> None:
    receipt = _receipt()

    execution = LocalActionExecution(receipt, enrollment_id)

    assert execution.receipt is receipt
    assert execution.enrollment_id is enrollment_id


def test_local_action_execution_rejects_non_receipt_and_receipt_subclass() -> None:
    receipt = _receipt()

    class ReceiptSubclass(ActionReceipt):
        pass

    subclass = ReceiptSubclass.model_validate(receipt.model_dump(mode="python"))

    with pytest.raises(TypeError, match="exact action receipt required"):
        LocalActionExecution(object(), None)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="exact action receipt required"):
        LocalActionExecution(subclass, None)


def test_local_action_execution_rejects_non_uuid_and_uuid_subclass() -> None:
    class UUIDSubclass(UUID):
        pass

    receipt = _receipt()

    with pytest.raises(TypeError, match="exact enrollment id required"):
        LocalActionExecution(receipt, str(uuid4()))  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="exact enrollment id required"):
        LocalActionExecution(receipt, UUIDSubclass(str(uuid4())))


def test_local_action_execution_is_frozen_and_slotted() -> None:
    execution = LocalActionExecution(_receipt(), None)

    assert not hasattr(execution, "__dict__")
    with pytest.raises(FrozenInstanceError):
        execution.enrollment_id = uuid4()  # type: ignore[misc]
