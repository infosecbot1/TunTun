from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from tuntun_contracts.budget import BudgetReconciliationRequest, BudgetSettlement
from tuntun_contracts.privacy import PrivacyActivation
from tuntun_core.services.budget.privacy_reconciliation import (
    PrivacyBudgetReconciliationAdapter,
)
from tuntun_core.services.privacy.post_response_jobs import (
    PrivacyPostResponseEffectReceipt,
    PrivacyPostResponseJobClaim,
    PrivacyPostResponseJobRow,
    privacy_effect_idempotency_key,
)

NOW = datetime(2026, 8, 29, 1, 2, 3, 4, tzinfo=UTC)
TURN_ID = UUID(int=82_000)


class _BudgetGuard:
    def __init__(self, result: object) -> None:
        self.result = result
        self.requests: list[BudgetReconciliationRequest] = []

    async def reconcile_turn(self, request: BudgetReconciliationRequest) -> object:
        self.requests.append(request)
        return self.result


def _settlement() -> BudgetSettlement:
    return BudgetSettlement(
        reservation_id=UUID(int=81_000),
        charged_micros_sgd=123,
        conservative_estimate_used=False,
        estimate_overrun=False,
        cloud_egress_frozen=False,
    )


def _job(*, turn_id: UUID | None = TURN_ID) -> PrivacyPostResponseJobRow:
    return PrivacyPostResponseJobRow(
        job_id=UUID(int=83_000),
        activation_receipt_id=UUID(int=84_000),
        authority_generation=4,
        activation=PrivacyActivation(source="watchdog", turn_id=turn_id),
        receipt_state="degraded_local_blocked",
        local_authority_closed=True,
        edge_acknowledged=False,
        missing_ack_codes=("reachy",),
        state="processing",
        lease_owner=UUID(int=85_000),
        lease_fence=2,
        lease_heartbeat_at=NOW,
        leased_until=NOW + timedelta(seconds=30),
        attempt_count=1,
        transport_reconciled=True,
        transport_receipt_id=UUID(int=86_000),
        budget_reconciled=False,
        budget_receipt_id=None,
        audit_appended=False,
        audit_receipt_id=None,
        recovery_state="queued_job",
        created_at=NOW,
        completed_at=None,
        last_error=None,
    )


def _claim(*, turn_id: UUID | None = TURN_ID) -> PrivacyPostResponseJobClaim:
    return PrivacyPostResponseJobClaim(
        job=_job(turn_id=turn_id),
        owner=UUID(int=85_000),
        fence=2,
        leased_until=NOW + timedelta(seconds=30),
    )


@pytest.mark.asyncio
async def test_budget_privacy_adapter_reconciles_turn_once_and_returns_effect_receipt() -> None:
    budget = _BudgetGuard((_settlement(),))
    adapter = PrivacyBudgetReconciliationAdapter(budget)
    claim = _claim()

    receipt = await adapter.reconcile_privacy_budget(claim)

    turn_id = claim.job.activation.turn_id
    assert turn_id is not None
    assert budget.requests == [BudgetReconciliationRequest(turn_id=turn_id, proofs=())]
    assert receipt == PrivacyPostResponseEffectReceipt.for_job(
        claim.job.job_id,
        "budget",
        authority_generation=claim.job.authority_generation,
        downstream_receipt_id=receipt.downstream_receipt_id,
    )
    assert type(receipt.downstream_receipt_id) is UUID
    assert await adapter.reconcile_privacy_budget(claim) == receipt


@pytest.mark.asyncio
async def test_budget_privacy_adapter_skips_missing_turn_and_stays_idempotent() -> None:
    budget = _BudgetGuard(())
    adapter = PrivacyBudgetReconciliationAdapter(budget)
    claim = _claim(turn_id=None)

    first = await adapter.reconcile_privacy_budget(claim)
    second = await adapter.reconcile_privacy_budget(claim)

    assert budget.requests == []
    assert first == second
    assert first.effect_name == "budget"


@pytest.mark.asyncio
async def test_budget_privacy_adapter_rejects_non_exact_settlement_result() -> None:
    adapter = PrivacyBudgetReconciliationAdapter(_BudgetGuard([_settlement()]))

    with pytest.raises(RuntimeError, match="privacy_budget_reconciliation_receipt_contract"):
        await adapter.reconcile_privacy_budget(_claim())


@pytest.mark.asyncio
async def test_scoped_entrypoint_requires_concrete_global_configuration() -> None:
    adapter = PrivacyBudgetReconciliationAdapter(_BudgetGuard(()))
    job = _job()

    with pytest.raises(
        RuntimeError,
        match="privacy_budget_global_reconciliation_not_configured",
    ):
        await adapter.reconcile_open_once(
            job,
            idempotency_key=privacy_effect_idempotency_key(job.job_id, "budget"),
            scope=object(),
        )


def test_global_configuration_requires_both_exact_concrete_dependencies() -> None:
    budget = _BudgetGuard(())

    with pytest.raises(ValueError, match="privacy_budget_global_configuration_incomplete"):
        PrivacyBudgetReconciliationAdapter(budget, reconciler=object())
    with pytest.raises(ValueError, match="privacy_budget_global_configuration_incomplete"):
        PrivacyBudgetReconciliationAdapter(budget, reconciliation_boundary=object())
    with pytest.raises(TypeError, match="privacy_budget_global_configuration_invalid"):
        PrivacyBudgetReconciliationAdapter(
            budget,
            reconciliation_boundary=object(),
            reconciler=object(),
        )
