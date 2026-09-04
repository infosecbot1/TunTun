from __future__ import annotations

from uuid import UUID

import pytest
from tuntun_core.services.privacy.component_ack_adapters import DiscardingPrivacyAckAdapter
from tuntun_core.services.privacy.component_reconciliation import (
    PrivacyComponentAckReceipt,
    PrivacyComponentAckRequest,
)
from tuntun_core.workflows.ephemeral_turn_context import EphemeralTurnContext
from tuntun_core.workflows.turn_lifecycle import TurnLifecycleRegistry


class _DiscardTarget:
    def __init__(self) -> None:
        self.turn_ids: list[UUID] = []

    def discard(self, turn_id: UUID) -> None:
        self.turn_ids.append(turn_id)


class _FailingDiscardTarget:
    def discard(self, turn_id: UUID) -> None:
        raise PermissionError(f"discard denied for {turn_id}")


def _request(component_code: str = "ephemeral") -> PrivacyComponentAckRequest:
    return PrivacyComponentAckRequest.for_job(
        UUID(int=71_000),
        component_code,
        authority_generation=3,
        turn_id=UUID(int=72_000),
    )


@pytest.mark.asyncio
async def test_discarding_ack_adapter_discards_turn_and_returns_exact_receipt() -> None:
    target = _DiscardTarget()
    adapter = DiscardingPrivacyAckAdapter("ephemeral", target)
    request = _request()

    receipt = await adapter.acknowledge_privacy_component(request)

    assert target.turn_ids == [request.turn_id]
    assert type(receipt) is PrivacyComponentAckReceipt
    assert receipt.job_id == request.job_id
    assert receipt.component_code == "ephemeral"
    assert receipt.authority_generation == request.authority_generation
    assert receipt.idempotency_key == request.idempotency_key
    assert await adapter.acknowledge_privacy_component(request) == receipt


@pytest.mark.asyncio
async def test_discarding_ack_adapter_repeated_ephemeral_discard_is_idempotent() -> None:
    target: EphemeralTurnContext[dict[str, object]] = EphemeralTurnContext()
    request = _request("ephemeral")
    turn_id = request.turn_id
    assert turn_id is not None
    target.put(turn_id, {"private": "removed"})
    adapter = DiscardingPrivacyAckAdapter("ephemeral", target)

    first = await adapter.acknowledge_privacy_component(request)
    second = await adapter.acknowledge_privacy_component(request)

    assert second == first
    assert not target.contains(turn_id)
    assert target.count() == 0


@pytest.mark.asyncio
async def test_discarding_ack_adapter_repeated_lifecycle_discard_is_idempotent() -> None:
    target = TurnLifecycleRegistry()
    request = _request("graph")
    turn_id = request.turn_id
    assert turn_id is not None
    target.begin(turn_id)
    target.mark_start_attempted(turn_id)
    adapter = DiscardingPrivacyAckAdapter("graph", target)

    first = await adapter.acknowledge_privacy_component(request)
    second = await adapter.acknowledge_privacy_component(request)

    assert second == first
    assert not target.contains(turn_id)
    assert target.count() == 0


@pytest.mark.asyncio
async def test_discarding_ack_adapter_rejects_wrong_component_scope() -> None:
    adapter = DiscardingPrivacyAckAdapter("ephemeral", _DiscardTarget())

    with pytest.raises(ValueError, match="privacy_ack_component_scope_mismatch"):
        await adapter.acknowledge_privacy_component(_request("tts"))


@pytest.mark.asyncio
async def test_discarding_ack_adapter_propagates_component_fail_closed() -> None:
    adapter = DiscardingPrivacyAckAdapter("ephemeral", _FailingDiscardTarget())

    with pytest.raises(PermissionError, match="discard denied"):
        await adapter.acknowledge_privacy_component(_request())
