from __future__ import annotations

from typing import Protocol
from uuid import UUID

from pydantic import ValidationError
from tuntun_contracts.actions import ActionReceipt
from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import AuthContext


class _IdFactoryPort(Protocol):
    def uuid4(self) -> UUID: ...


class _ActorPseudonymPort(Protocol):
    def for_subject(self, household_id: UUID, subject_id: UUID | None) -> str: ...


class _ReceiptCommitmentPort(Protocol):
    def action_receipt(self, receipt: ActionReceipt) -> Commitment: ...


class ActionReceiptAuditMapper:
    def __init__(
        self,
        ids: _IdFactoryPort,
        pseudonyms: _ActorPseudonymPort,
        commitments: _ReceiptCommitmentPort,
    ) -> None:
        self._ids = ids
        self._pseudonyms = pseudonyms
        self._commitments = commitments

    def to_audit_draft(self, receipt: object, auth: object) -> AuditDraft:
        exact_receipt, exact_auth = self._require_exact_binding(receipt, auth)
        event_id = self._ids.uuid4()
        if type(event_id) is not UUID:
            raise TypeError("action receipt audit event id must be an exact UUID")
        actor_pseudonym = self._pseudonyms.for_subject(
            exact_receipt.household_id,
            exact_auth.subject_id,
        )
        payload_commitment = self._commitments.action_receipt(exact_receipt)
        return AuditDraft(
            event_id=event_id,
            occurred_at=exact_receipt.occurred_at,
            actor_pseudonym=actor_pseudonym,
            action_code=exact_receipt.action_name,
            outcome=exact_receipt.outcome,
            reason_code=exact_receipt.reason_code,
            correlation_id=exact_receipt.proposal_id,
            payload_commitment=payload_commitment,
        )

    @staticmethod
    def _require_exact_binding(
        receipt: object,
        auth: object,
    ) -> tuple[ActionReceipt, AuthContext]:
        if type(receipt) is not ActionReceipt or type(auth) is not AuthContext:
            raise PermissionError("action_receipt_audit_binding_mismatch")
        try:
            exact_receipt = ActionReceipt.model_validate(
                {field: getattr(receipt, field) for field in ActionReceipt.model_fields}
            )
            exact_auth = AuthContext.model_validate(
                {field: getattr(auth, field) for field in AuthContext.model_fields}
            )
        except (AttributeError, TypeError, ValidationError) as exc:
            raise PermissionError("action_receipt_audit_binding_mismatch") from exc
        binding = exact_auth.binding
        matches = (
            exact_receipt == receipt
            and exact_auth == auth
            and exact_receipt.proposal_id == binding.proposal_id
            and exact_receipt.household_id == binding.household_id
            and exact_receipt.action_name == binding.action_name
            and exact_receipt.resource_id == binding.resource_id
            and exact_receipt.idempotency_key == binding.idempotency_key
        )
        if not matches:
            raise PermissionError("action_receipt_audit_binding_mismatch")
        return exact_receipt, exact_auth
