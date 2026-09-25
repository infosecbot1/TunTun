"""Same-writer qualification of a replacement login by actual ordinary DPoP."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import uuid4

from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.services.auth.dpop import (
    LoopbackDpopRejected,
    LoopbackDpopVerification,
    require_dpop_iat_freshness,
)
from tuntun_core.services.auth.owner_lockout_ports import (
    ClosedEnrollmentAuthority,
    ClosedEnrollmentLease,
    OwnerLockoutUnitOfWork,
    OwnerLockoutUnitOfWorkFactory,
)
from tuntun_core.services.auth.owner_lockout_qualification_audit import qualification_audit_draft
from tuntun_core.services.auth.owner_lockout_records import (
    OwnerLockoutQualificationV1,
    PrivateCommitmentsPort,
)
from tuntun_core.services.storage_time import utc_storage


class AuditPort(Protocol):
    async def append(self, uow: OwnerLockoutUnitOfWork, draft: AuditDraft) -> object: ...


class OwnerLockoutQualificationService:
    """Borrow the real verified-proof writer; never allocate or commit another."""

    def __init__(
        self,
        factory: OwnerLockoutUnitOfWorkFactory,
        authority: ClosedEnrollmentAuthority,
        audit: AuditPort,
        audit_commitments: PrivateCommitmentsPort,
    ) -> None:
        if not callable(factory):
            raise TypeError("owner_lockout_factory_required")
        if not callable(getattr(audit, "append", None)):
            raise TypeError("owner_lockout_audit_required")
        if not callable(getattr(audit_commitments, "commit_private", None)):
            raise TypeError("owner_lockout_audit_commitments_required")
        authority.require_uow_factory(factory)
        self._factory, self._authority = factory, authority
        self._audit, self._audit_commitments = audit, audit_commitments

    def require_uow_factory(self, factory: object) -> None:
        if factory is not self._factory:
            raise TypeError("owner_lockout_factory_mismatch")

    def acquire(self) -> ClosedEnrollmentLease:
        return self._authority.acquire()

    def require_time(
        self,
        principal: AdminSessionPrincipal,
        verification: LoopbackDpopVerification,
        *,
        now: datetime,
        not_before: datetime,
    ) -> None:
        if utc_storage(now) < max(utc_storage(not_before), utc_storage(principal.authenticated_at)):
            raise PermissionError("owner_lockout_qualification_clock_regressed")
        if not now < principal.idle_expires_at or not now < principal.absolute_expires_at:
            raise PermissionError("owner_lockout_qualification_session_expired")
        try:
            require_dpop_iat_freshness(verification.iat, now=now)
        except LoopbackDpopRejected as error:
            raise PermissionError("loopback_dpop_rejected") from error

    async def qualify_in_uow(
        self,
        tx: OwnerLockoutUnitOfWork,
        lease: ClosedEnrollmentLease,
        *,
        principal: AdminSessionPrincipal,
        verification: LoopbackDpopVerification,
        proof_public_key_p256_jwk_json: bytes,
        next_nonce_sha256: bytes,
        verified_at: datetime,
        now: datetime,
    ) -> OwnerLockoutQualificationV1 | None:
        run = await tx.owner_lockout.find_session_run_in_uow(principal.admin_session_id)
        if run is None:
            return None
        await lease.require_scope_in_uow(tx, run.scope)
        self.require_time(principal, verification, now=now, not_before=verified_at)
        login = await tx.owner_lockout.require_verified_session_in_uow(
            run,
            principal=principal,
            verification=verification,
            proof_public_key_p256_jwk_json=proof_public_key_p256_jwk_json,
            next_nonce_sha256=next_nonce_sha256,
            verified_at=verified_at,
            now=now,
        )
        if run.state == "replacement_login_verified":
            return await tx.owner_lockout.require_qualification_in_uow(run)
        if login is None:
            raise PermissionError("owner_lockout_login_evidence_required")
        draft = qualification_audit_draft(
            run,
            login,
            login_proof_jti_sha256=verification.jti_sha256,
            verified_at=verified_at,
            event_id=uuid4(),
            commit_payload=self._audit_commitments.commit_private,
        )
        await self._audit.append(tx, draft)
        return await tx.owner_lockout.record_qualification_in_uow(
            run,
            principal=principal,
            verification=verification,
            proof_public_key_p256_jwk_json=proof_public_key_p256_jwk_json,
            next_nonce_sha256=next_nonce_sha256,
            verified_at=verified_at,
            audit_event_id=draft.event_id,
            now=now,
        )
