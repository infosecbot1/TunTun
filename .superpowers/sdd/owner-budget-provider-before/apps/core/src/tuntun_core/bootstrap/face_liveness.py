from __future__ import annotations

from typing import cast

from tuntun_contracts.ports import ClockPort as AuditClockPort
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.face_liveness import (
    FaceLivenessAuditDrafts,
    face_liveness_repository_facades,
)
from tuntun_core.adapters.sqlcipher.face_liveness_crypto import FaceLivenessCrypto
from tuntun_core.services.audit.ledger import AsyncAuditLedger, AuditLedger
from tuntun_core.services.identity.face_liveness import (
    ClockPort,
    FaceLivenessService,
    FaceLivenessUnitOfWorkFactoryPort,
    LandmarkClassifierPort,
)
from tuntun_core.services.identity.runtime import Task1IdentityKeyBundle


def build_face_liveness_service(
    *,
    async_uow_factory: AsyncUnitOfWorkFactory,
    clock: ClockPort,
    keys: Task1IdentityKeyBundle,
    landmark_model: LandmarkClassifierPort,
) -> FaceLivenessService:
    if type(async_uow_factory) is not AsyncUnitOfWorkFactory:
        raise TypeError("face liveness requires application async unit-of-work factory")
    if type(keys) is not Task1IdentityKeyBundle:
        raise TypeError("face liveness identity keys must be exact")
    if not callable(getattr(clock, "now", None)):
        raise TypeError("face_clock_required")
    if not callable(getattr(landmark_model, "classify_ordered_steps", None)):
        raise TypeError("face landmark classifier required")

    crypto = FaceLivenessCrypto(
        keys.receipt.root_key,
        key_id=keys.receipt.key_id,
    )
    audit = AsyncAuditLedger(
        AuditLedger(
            keys.audit_chain.key_id,
            keys.audit_chain.root_key,
            cast(AuditClockPort, clock),
        )
    )
    drafts = FaceLivenessAuditDrafts(
        keys.audit_payload.root_key,
        key_id=keys.audit_payload.key_id,
    )
    async_uow_factory.register_repository_facades(
        face_liveness_repository_facades(crypto, audit, drafts)
    )
    return FaceLivenessService(
        cast(FaceLivenessUnitOfWorkFactoryPort, async_uow_factory),
        landmark_model,
        clock,
    )
