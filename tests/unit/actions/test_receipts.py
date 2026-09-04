from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from typing import Literal, TypedDict
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.actions import ActionReceipt
from tuntun_core.services.actions.receipts import ActionReceiptValidator

_NOW = datetime(2026, 9, 4, 20, 0, tzinfo=UTC)


class _ExpectedReceipt(TypedDict):
    proposal_id: UUID
    household_id: UUID
    action_name: str
    resource_scope: str
    resource_id: UUID | None
    idempotency_key: UUID


def _receipt(
    *,
    receipt_id: UUID | None = None,
    proposal_id: UUID | None = None,
    household_id: UUID | None = None,
    resource_id: UUID | None = None,
    idempotency_key: UUID | None = None,
    outcome: Literal["executed", "denied", "duplicate", "failed"] = "executed",
    reason_code: str = "ok",
    occurred_at: datetime = _NOW,
) -> ActionReceipt:
    return ActionReceipt(
        receipt_id=receipt_id or uuid4(),
        proposal_id=proposal_id or uuid4(),
        household_id=household_id or uuid4(),
        action_name="timer.create",
        resource_scope=f"timer:{resource_id or uuid4()}",
        resource_id=resource_id,
        idempotency_key=idempotency_key or uuid4(),
        outcome=outcome,
        reason_code=reason_code,
        occurred_at=occurred_at,
    )


def _expected(receipt: ActionReceipt) -> _ExpectedReceipt:
    return {
        "proposal_id": receipt.proposal_id,
        "household_id": receipt.household_id,
        "action_name": receipt.action_name,
        "resource_scope": receipt.resource_scope,
        "resource_id": receipt.resource_id,
        "idempotency_key": receipt.idempotency_key,
    }


@pytest.mark.parametrize("outcome", ("executed", "duplicate"))
def test_action_receipt_validator_accepts_only_exact_success(
    outcome: Literal["executed", "duplicate"],
) -> None:
    receipt = _receipt(outcome=outcome)

    assert ActionReceiptValidator().require_exact(receipt, **_expected(receipt)) == receipt


@pytest.mark.parametrize(
    ("field", "replacement"),
    (
        ("proposal_id", uuid4()),
        ("household_id", uuid4()),
        ("action_name", "timer.cancel"),
        ("resource_scope", f"timer:{uuid4()}"),
        ("resource_id", uuid4()),
        ("idempotency_key", uuid4()),
        ("outcome", "denied"),
        ("outcome", "failed"),
        ("reason_code", ""),
        ("reason_code", "x" * 129),
        ("occurred_at", _NOW.astimezone(timezone(timedelta(hours=8)))),
    ),
)
def test_action_receipt_validator_rejects_scope_body_or_timestamp_substitution(
    field: str,
    replacement: object,
) -> None:
    receipt = _receipt()
    substituted = receipt.model_copy(update={field: replacement})

    with pytest.raises(PermissionError, match="action_receipt_mismatch"):
        ActionReceiptValidator().require_exact(substituted, **_expected(receipt))


def test_action_receipt_validator_revalidates_model_copy_before_use() -> None:
    receipt = _receipt()
    invalid = receipt.model_copy(update={"receipt_id": str(uuid4())})

    with pytest.raises(PermissionError, match="action_receipt_mismatch"):
        ActionReceiptValidator().require_exact(invalid, **_expected(receipt))
