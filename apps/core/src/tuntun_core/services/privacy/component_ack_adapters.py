from __future__ import annotations

from typing import Protocol
from uuid import UUID, uuid5

from .component_reconciliation import (
    PrivacyAckName,
    PrivacyComponentAckReceipt,
    PrivacyComponentAckRequest,
    require_ack_name,
)


class DiscardTarget(Protocol):
    """Terminal cleanup targets must tolerate repeated discard for the same turn."""

    def discard(self, turn_id: UUID) -> None: ...


class DiscardingPrivacyAckAdapter:
    def __init__(self, component_code: str, target: DiscardTarget) -> None:
        self._component_code: PrivacyAckName = require_ack_name(component_code)
        self._target = target

    async def acknowledge_privacy_component(
        self,
        request: PrivacyComponentAckRequest,
    ) -> PrivacyComponentAckReceipt:
        if type(request) is not PrivacyComponentAckRequest:
            raise TypeError("privacy component ack request must be exact")
        if request.component_code != self._component_code:
            raise ValueError("privacy_ack_component_scope_mismatch")
        if request.turn_id is not None:
            self._target.discard(request.turn_id)
        receipt_id = uuid5(
            request.job_id,
            (
                "privacy-component-ack:"
                f"{request.component_code}:{request.authority_generation}:{request.turn_id}"
            ),
        )
        return PrivacyComponentAckReceipt(
            job_id=request.job_id,
            component_code=request.component_code,
            authority_generation=request.authority_generation,
            idempotency_key=request.idempotency_key,
            downstream_receipt_id=receipt_id,
        )
