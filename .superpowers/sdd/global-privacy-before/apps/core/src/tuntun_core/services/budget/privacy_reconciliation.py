from __future__ import annotations

from typing import Protocol
from uuid import UUID, uuid5

from tuntun_contracts.budget import BudgetReconciliationRequest, BudgetSettlement
from tuntun_core.services.privacy.post_response_jobs import (
    PrivacyPostResponseEffectReceipt,
    PrivacyPostResponseJobClaim,
)


class BudgetTurnReconciler(Protocol):
    async def reconcile_turn(self, request: BudgetReconciliationRequest) -> object: ...


class PrivacyBudgetReconciliationAdapter:
    def __init__(self, budget: BudgetTurnReconciler) -> None:
        self._budget = budget

    async def reconcile_privacy_budget(
        self,
        claim: PrivacyPostResponseJobClaim,
    ) -> PrivacyPostResponseEffectReceipt:
        if type(claim) is not PrivacyPostResponseJobClaim:
            raise TypeError("privacy post-response job claim must be exact")
        turn_id = claim.job.activation.turn_id
        if turn_id is not None:
            settlements = await self._budget.reconcile_turn(
                BudgetReconciliationRequest(turn_id=turn_id, proofs=())
            )
            if type(settlements) is not tuple or any(
                type(settlement) is not BudgetSettlement for settlement in settlements
            ):
                raise RuntimeError("privacy_budget_reconciliation_receipt_contract")
        return PrivacyPostResponseEffectReceipt.for_job(
            claim.job.job_id,
            "budget",
            authority_generation=claim.job.authority_generation,
            downstream_receipt_id=_downstream_receipt_id(
                claim.job.job_id,
                claim.job.authority_generation,
                turn_id,
            ),
        )


def _downstream_receipt_id(
    job_id: UUID,
    authority_generation: int,
    turn_id: UUID | None,
) -> UUID:
    return uuid5(
        job_id,
        f"privacy-budget-reconciliation:{authority_generation}:{turn_id}",
    )
