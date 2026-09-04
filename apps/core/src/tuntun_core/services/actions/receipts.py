from __future__ import annotations

import hmac
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from pydantic import ValidationError
from tuntun_contracts.actions import ActionReceipt
from tuntun_contracts.base import Commitment, canonical_bytes
from tuntun_contracts.commitments import commit_private

_ACTION_RECEIPT_PURPOSE = "action.receipt.v1"


class ActionReceiptValidator:
    def require_exact(
        self,
        receipt: object,
        *,
        proposal_id: UUID,
        household_id: UUID,
        action_name: str,
        resource_scope: str,
        resource_id: UUID | None,
        idempotency_key: UUID,
    ) -> ActionReceipt:
        if type(receipt) is not ActionReceipt:
            raise PermissionError("action_receipt_mismatch")
        try:
            exact = ActionReceipt.model_validate(
                {
                    field: getattr(receipt, field)
                    for field in ActionReceipt.model_fields
                }
            )
        except (AttributeError, TypeError, ValidationError) as exc:
            raise PermissionError("action_receipt_mismatch") from exc
        expected_types_are_exact = (
            type(proposal_id) is UUID
            and type(household_id) is UUID
            and type(action_name) is str
            and type(resource_scope) is str
            and (resource_id is None or type(resource_id) is UUID)
            and type(idempotency_key) is UUID
        )
        fields_match = (
            exact == receipt
            and receipt.proposal_id == proposal_id
            and receipt.household_id == household_id
            and receipt.action_name == action_name
            and receipt.resource_scope == resource_scope
            and receipt.resource_id == resource_id
            and receipt.idempotency_key == idempotency_key
            and receipt.outcome in {"executed", "duplicate"}
            and type(receipt.reason_code) is str
            and 1 <= len(receipt.reason_code) <= 128
            and type(receipt.occurred_at) is datetime
            and receipt.occurred_at.tzinfo is not None
            and receipt.occurred_at.utcoffset() == timedelta(0)
        )
        if not expected_types_are_exact or not fields_match:
            raise PermissionError("action_receipt_mismatch")
        return exact


@dataclass(frozen=True, slots=True)
class PersistedActionReceipt:
    receipt: ActionReceipt
    commitment: Commitment

    def __post_init__(self) -> None:
        if type(self.receipt) is not ActionReceipt or type(self.commitment) is not Commitment:
            raise TypeError("persisted action receipt fields must be exact")


class ActionReceiptAuthenticator:
    def __init__(self, root: bytes, *, key_id: str) -> None:
        commit_private(root, key_id, _ACTION_RECEIPT_PURPOSE, b"validation")
        self._root = root
        self._key_id = key_id

    def seal(self, receipt: ActionReceipt) -> PersistedActionReceipt:
        exact = self._require_exact_contract(receipt)
        return PersistedActionReceipt(exact, self._commitment(exact))

    def require_valid(self, persisted: PersistedActionReceipt) -> ActionReceipt:
        if type(persisted) is not PersistedActionReceipt:
            raise PermissionError("action_receipt_authentication_failed")
        receipt = self._require_exact_contract(persisted.receipt)
        expected = self._commitment(receipt)
        actual = persisted.commitment
        ordinary = (
            type(actual) is Commitment
            and actual.algorithm == expected.algorithm
            and actual.key_id == expected.key_id
        )
        try:
            digest_matches = hmac.compare_digest(
                actual.value_b64.encode("ascii"),
                expected.value_b64.encode("ascii"),
            )
        except (AttributeError, UnicodeEncodeError):
            digest_matches = False
        if not ordinary or not digest_matches:
            raise PermissionError("action_receipt_authentication_failed")
        return receipt

    def _commitment(self, receipt: ActionReceipt) -> Commitment:
        return commit_private(
            self._root,
            self._key_id,
            _ACTION_RECEIPT_PURPOSE,
            canonical_bytes(receipt),
        )

    @staticmethod
    def _require_exact_contract(receipt: object) -> ActionReceipt:
        if type(receipt) is not ActionReceipt:
            raise PermissionError("action_receipt_authentication_failed")
        try:
            exact = ActionReceipt.model_validate(receipt.model_dump(mode="python"))
        except (AttributeError, TypeError, ValidationError) as exc:
            raise PermissionError("action_receipt_authentication_failed") from exc
        if exact != receipt:
            raise PermissionError("action_receipt_authentication_failed")
        return exact
