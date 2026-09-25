"""Concrete transport cleanup for native privacy reconciliation."""

from __future__ import annotations

import asyncio
import hmac
from uuid import UUID, uuid5

from tuntun_core.services.privacy.post_response_jobs import (
    PrivacyPostResponseEffectReceipt,
    PrivacyPostResponseJobRow,
    privacy_effect_idempotency_key,
    privacy_global_effect_idempotency_key,
    require_effect_receipt_matches_job,
    require_global_effect_receipt_matches,
)
from tuntun_core.services.privacy.reconciliation_boundary import (
    PrivacyEffectScope,
    PrivacyReconciliationBoundary,
)


class PrivacyTransportReconciliationAdapter:
    def __init__(self, boundary: PrivacyReconciliationBoundary) -> None:
        if type(boundary) is not PrivacyReconciliationBoundary:
            raise TypeError("privacy_transport_boundary_required")
        self._boundary = boundary

    async def reconcile_open_once(
        self,
        job: PrivacyPostResponseJobRow,
        *,
        idempotency_key: str,
        scope: PrivacyEffectScope,
    ) -> PrivacyPostResponseEffectReceipt:
        if (
            type(job) is not PrivacyPostResponseJobRow
            or type(scope) is not PrivacyEffectScope
            or scope.target is not job
            or type(job.authority_generation) is not int
            or job.authority_generation < 1
            or type(job.local_authority_closed) is not bool
            or job.local_authority_closed is not True
        ):
            raise RuntimeError("privacy_transport_scope_mismatch")
        expected_key = privacy_effect_idempotency_key(job.job_id, "transport")
        if type(idempotency_key) is not str or not hmac.compare_digest(
            idempotency_key, expected_key
        ):
            raise RuntimeError("privacy_transport_scope_mismatch")
        self._boundary.require_current(scope)

        await self._reconcile_transport(scope)

        receipt = PrivacyPostResponseEffectReceipt.for_job(
            job.job_id,
            "transport",
            authority_generation=job.authority_generation,
            downstream_receipt_id=uuid5(job.job_id, idempotency_key),
        )
        require_effect_receipt_matches_job(job, receipt, "transport")
        return receipt

    async def reconcile_all_open_once(
        self,
        *,
        authority_generation: int,
        idempotency_key: str,
        scope: PrivacyEffectScope,
    ) -> PrivacyPostResponseEffectReceipt:
        from tuntun_core.workers.privacy_post_response_worker import PrivacyRecoveryReceipt

        if type(scope) is not PrivacyEffectScope:
            raise RuntimeError("privacy_transport_scope_mismatch")
        target = scope.target
        if (
            type(target) is not PrivacyRecoveryReceipt
            or type(target.receipt_id) is not UUID
            or type(target.idempotency_key) is not str
            or target.idempotency_key != f"privacy-global:{target.receipt_id}"
            or type(target.authority_generation) is not int
            or target.authority_generation < 1
            or type(target.local_authority_closed) is not bool
            or target.local_authority_closed is not True
            or type(authority_generation) is not int
            or authority_generation < 1
            or authority_generation != target.authority_generation
            or scope.observation is None
            or scope.observation.generation != target.authority_generation
        ):
            raise RuntimeError("privacy_transport_scope_mismatch")
        expected_key = privacy_global_effect_idempotency_key(target.idempotency_key, "transport")
        if type(idempotency_key) is not str or not hmac.compare_digest(
            idempotency_key, expected_key
        ):
            raise RuntimeError("privacy_transport_scope_mismatch")
        self._boundary.require_current(scope)

        await self._reconcile_transport(scope)

        receipt = PrivacyPostResponseEffectReceipt(
            job_id=target.receipt_id,
            effect_name="transport",
            authority_generation=authority_generation,
            idempotency_key=idempotency_key,
            downstream_receipt_id=uuid5(target.receipt_id, idempotency_key),
        )
        require_global_effect_receipt_matches(
            receipt,
            effect_name="transport",
            authority_generation=authority_generation,
            idempotency_key=idempotency_key,
        )
        return receipt

    async def _reconcile_transport(self, scope: PrivacyEffectScope) -> None:
        self._boundary.require_current(scope)
        async with asyncio.timeout_at(scope.deadline):
            active = self._boundary._sessions.active
            if active is not None:
                await self._boundary._sessions.cancel(active.turn_id, "privacy")
                self._boundary.require_current(scope)
            await self._boundary.drain(scope)
        self._boundary.require_current(scope)
        observation = scope.observation
        if observation is None:
            raise RuntimeError("privacy_transport_scope_mismatch")
        self._boundary._sessions.require_closed_cleanup_idle(observation)
        self._boundary.require_current(scope)
