from __future__ import annotations

import hmac
from typing import TYPE_CHECKING, Protocol
from uuid import UUID, uuid5

from tuntun_contracts.budget import BudgetReconciliationRequest, BudgetSettlement
from tuntun_core.services.budget.reconciler import BudgetAllOpenCompletion
from tuntun_core.services.privacy.post_response_jobs import (
    PrivacyPostResponseEffectReceipt,
    PrivacyPostResponseJobClaim,
    PrivacyPostResponseJobRow,
    privacy_effect_idempotency_key,
    privacy_global_effect_idempotency_key,
)

if TYPE_CHECKING:
    from tuntun_core.services.budget.reconciler import ExpiredBudgetReconciler
    from tuntun_core.services.privacy.reconciliation_boundary import (
        PrivacyEffectScope,
        PrivacyReconciliationBoundary,
    )


class BudgetTurnReconciler(Protocol):
    async def reconcile_turn(self, request: BudgetReconciliationRequest) -> object: ...


class PrivacyBudgetReconciliationAdapter:
    def __init__(
        self,
        budget: BudgetTurnReconciler,
        *,
        reconciliation_boundary: PrivacyReconciliationBoundary | None = None,
        reconciler: ExpiredBudgetReconciler | None = None,
    ) -> None:
        self._budget = budget
        if (reconciliation_boundary is None) is not (reconciler is None):
            raise ValueError("privacy_budget_global_configuration_incomplete")
        if reconciliation_boundary is not None and reconciler is not None:
            from tuntun_core.services.budget.reconciler import ExpiredBudgetReconciler
            from tuntun_core.services.privacy.reconciliation_boundary import (
                PrivacyReconciliationBoundary,
            )

            if (
                type(reconciliation_boundary) is not PrivacyReconciliationBoundary
                or type(reconciler) is not ExpiredBudgetReconciler
            ):
                raise TypeError("privacy_budget_global_configuration_invalid")
            reconciliation_boundary._require_graph()
            if (
                reconciliation_boundary._reconciler is not reconciler
                or reconciliation_boundary._guard is not reconciler._guard
                or reconciliation_boundary._uow_factory is not reconciler._uow_factory
                or budget is not reconciler._guard
            ):
                raise RuntimeError("privacy_budget_global_configuration_invalid")
        self._reconciliation_boundary = reconciliation_boundary
        self._reconciler = reconciler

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

    def _global_configuration(
        self,
    ) -> tuple[PrivacyReconciliationBoundary, ExpiredBudgetReconciler]:
        boundary = self._reconciliation_boundary
        reconciler = self._reconciler
        if boundary is None or reconciler is None:
            raise RuntimeError("privacy_budget_global_reconciliation_not_configured")
        return boundary, reconciler

    async def _reconcile_scope(
        self,
        scope: PrivacyEffectScope,
    ) -> BudgetAllOpenCompletion:
        boundary, reconciler = self._global_configuration()
        boundary.require_current(scope)
        proof = await boundary.budget_proof(scope)
        boundary.require_current(scope)
        completion = await reconciler.reconcile_all_open(
            quiescence=proof,
            deadline=scope.deadline,
        )
        boundary.require_current(scope)
        if (
            type(completion) is not BudgetAllOpenCompletion
            or completion.quiescence is not proof
            or completion.remaining_open != 0
        ):
            raise RuntimeError("privacy_budget_reconciliation_receipt_contract")
        return completion

    async def reconcile_open_once(
        self,
        job: PrivacyPostResponseJobRow,
        *,
        idempotency_key: str,
        scope: PrivacyEffectScope,
    ) -> PrivacyPostResponseEffectReceipt:
        boundary, _ = self._global_configuration()
        from tuntun_core.services.privacy.reconciliation_boundary import PrivacyEffectScope

        if type(job) is not PrivacyPostResponseJobRow:
            raise TypeError("privacy post-response job row must be exact")
        if (
            type(job.job_id) is not UUID
            or type(job.authority_generation) is not int
            or job.authority_generation < 1
            or job.local_authority_closed is not True
            or type(scope) is not PrivacyEffectScope
            or scope.target is not job
        ):
            raise RuntimeError("privacy_budget_reconciliation_scope_mismatch")
        expected_key = privacy_effect_idempotency_key(job.job_id, "budget")
        if type(idempotency_key) is not str or not hmac.compare_digest(
            idempotency_key,
            expected_key,
        ):
            raise RuntimeError("privacy_budget_reconciliation_scope_mismatch")
        boundary.require_current(scope)
        await self._reconcile_scope(scope)
        boundary.require_current(scope)
        return PrivacyPostResponseEffectReceipt.for_job(
            job.job_id,
            "budget",
            authority_generation=job.authority_generation,
            downstream_receipt_id=uuid5(job.job_id, idempotency_key),
        )

    async def reconcile_all_open_once(
        self,
        *,
        authority_generation: int,
        idempotency_key: str,
        scope: PrivacyEffectScope,
    ) -> PrivacyPostResponseEffectReceipt:
        boundary, _ = self._global_configuration()
        from tuntun_core.services.privacy.reconciliation_boundary import PrivacyEffectScope
        from tuntun_core.workers.privacy_post_response_worker import PrivacyRecoveryReceipt

        target = scope.target if type(scope) is PrivacyEffectScope else None
        if type(target) is not PrivacyRecoveryReceipt:
            raise RuntimeError("privacy_budget_reconciliation_scope_mismatch")
        if (
            type(target.receipt_id) is not UUID
            or type(authority_generation) is not int
            or type(target.authority_generation) is not int
            or target.authority_generation < 1
            or authority_generation != target.authority_generation
            or target.local_authority_closed is not True
        ):
            raise RuntimeError("privacy_budget_reconciliation_scope_mismatch")
        expected_key = privacy_global_effect_idempotency_key(
            target.idempotency_key,
            "budget",
        )
        if type(idempotency_key) is not str or not hmac.compare_digest(
            idempotency_key,
            expected_key,
        ):
            raise RuntimeError("privacy_budget_reconciliation_scope_mismatch")
        boundary.require_current(scope)
        await self._reconcile_scope(scope)
        boundary.require_current(scope)
        return PrivacyPostResponseEffectReceipt(
            job_id=target.receipt_id,
            effect_name="budget",
            authority_generation=authority_generation,
            idempotency_key=idempotency_key,
            downstream_receipt_id=uuid5(target.receipt_id, idempotency_key),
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
