# First DPoP ROOT coordinator/writer source proposal

2026-09-24; source-only draft for review before implementation. Auth owner retains all clock samples; no hidden samples in coordinator. No installed/public configuration change, own SQL, nested writer, retry/readback or new proof dialect.

Constructor owner_passkeys adds keyword `owner_lockout_qualification: OwnerLockoutQualificationService | None = None`, exacttype+require_uow_factory check and self._owner_lockout_qualification. New imports service and LoopbackDpopVerification. Shared narrow transition dataclass and method preserve realverification/nonce/replay/session checks. Disabledfixedrawmatch denies beforeproof mutations, including a matching evidence row without current reverse join. Missing schema errors propagate. Enabled unmatched run skips qualification-specific finalguard but retains lease custody.

## Complete new service
```python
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
        if utc_storage(now) < max(
            utc_storage(not_before), utc_storage(principal.authenticated_at)
        ):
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
```

## Auth transition data
```python
@dataclass(frozen=True, slots=True)
class _VerifiedLoopbackTransition:
    principal: AdminSessionPrincipal
    verification: LoopbackDpopVerification
    proof_public_key_p256_jwk_json: bytes
    next_nonce: str


```

## Auth methods replacing only old verify_once
```python
    async def verify_once(self, request: LoopbackProofRequest) -> LoopbackProofVerification:
        qualifier = self._owner_lockout_qualification
        if qualifier is None:
            now = _aware_now(self._clock)
            async with self._uow_factory() as uow:
                result = await self._verify_loopback_in_uow(
                    uow, request, now, require_unmatched=True
                )
                await uow.commit()
        else:
            result = await self._verify_scoped_loopback(request, qualifier)
        return LoopbackProofVerification(
            principal=result.principal, next_nonce=result.next_nonce
        )

    async def _verify_scoped_loopback(
        self, request: LoopbackProofRequest, qualifier: OwnerLockoutQualificationService
    ) -> _VerifiedLoopbackTransition:
        with qualifier.acquire() as lease:
            original = self._uow_factory()
            lease.bind_original(original)
            primary: BaseException | None = None
            result: _VerifiedLoopbackTransition | None = None
            try:
                await original.__aenter__()
                verified_at = _aware_now(self._clock)
                result = await self._verify_loopback_in_uow(
                    original, request, verified_at, require_unmatched=False
                )
                observed = _aware_now(self._clock)
                receipt = await qualifier.qualify_in_uow(
                    original,
                    lease,
                    principal=result.principal,
                    verification=result.verification,
                    proof_public_key_p256_jwk_json=result.proof_public_key_p256_jwk_json,
                    next_nonce_sha256=hashlib.sha256(result.next_nonce.encode("ascii")).digest(),
                    verified_at=verified_at,
                    now=observed,
                )
                if receipt is not None:
                    final = _aware_now(self._clock)
                    qualifier.require_time(
                        result.principal, result.verification, now=final, not_before=observed
                    )
                    await original.admin_sessions.require_principal_in_uow(result.principal, final)
                    principal = result.principal
                    await original.run_sync(
                        lambda tx: _require_webauthn_session_authority(
                            tx, principal=principal, relying_party=self._rp, now=final
                        )
                    )
                    terminal = _aware_now(self._clock)
                    qualifier.require_time(
                        result.principal, result.verification, now=terminal, not_before=final
                    )
                await original.commit()
            except BaseException as error:
                primary = error
            primary = await lease.close_original(original, primary)
            outcome = original.transaction_outcome
            if (
                not original.terminal_release_complete
                or outcome is None
                or not outcome.exit_complete
            ):
                if primary is None:
                    primary = RuntimeError("owner_lockout_original_cleanup_incomplete")
            elif primary is None and outcome.state != "committed":
                primary = RuntimeError("owner_lockout_terminal_outcome_unresolved")
            if primary is not None:
                raise primary.with_traceback(primary.__traceback__)
            if result is None:
                raise RuntimeError("owner_lockout_proof_result_missing")
            return result

    async def _verify_loopback_in_uow(
        self,
        uow: Any,
        request: LoopbackProofRequest,
        now: datetime,
        *,
        require_unmatched: bool,
    ) -> _VerifiedLoopbackTransition:
        token_hash = hashlib.sha256(request.token.encode("ascii")).digest()
        session = await uow.run_sync(lambda tx: _load_loopback_proof(tx, token_hash, now))
        if require_unmatched:
            await uow.run_sync(
                lambda tx: _require_no_unqualified_lockout_proof(
                    tx, session["principal"].admin_session_id
                )
            )
        verifier = LoopbackDpopVerifier(
            proof_public_key_p256_jwk_json=session["proof_public_key_p256_jwk_json"]
        )
        try:
            verified = verifier.verify(
                request,
                expected_nonce_sha256=session["current_nonce_sha256"],
                now=now,
            )
        except LoopbackDpopRejected as error:
            raise PermissionError("loopback_dpop_rejected") from error
        next_nonce = "nonce_" + secrets.token_urlsafe(_NONCE_BYTES)
        await uow.run_sync(
            lambda tx: _rotate_loopback_nonce(
                tx,
                token_hash=verified.token_sha256,
                current_nonce_sha256=session["current_nonce_sha256"],
                next_nonce=next_nonce,
                jti_sha256=verified.jti_sha256,
                now=now,
                expires_at=session["absolute_expires_at"],
            )
        )
        principal = await uow.admin_sessions.require_principal_in_uow(
            session["principal"], now
        )
        await uow.run_sync(
            lambda tx: _require_webauthn_session_authority(
                tx, principal=principal, relying_party=self._rp, now=now
            )
        )
        return _VerifiedLoopbackTransition(
            principal=principal,
            verification=verified,
            proof_public_key_p256_jwk_json=verifier.public_key_jwk_json,
            next_nonce=next_nonce,
        )

```

## Exact disabled guard
```python
def _require_no_unqualified_lockout_proof(
    tx: UnitOfWorkProtocol, admin_session_id: UUID
) -> None:
    if tx.exec_driver_sql(
        "SELECT 1 FROM webauthn_session_authorities AS authority "
        "JOIN owner_lockout_runs AS run ON run.reserved_credential_id=authority.credential_id "
        "WHERE authority.admin_session_id=? LIMIT 1",
        (str(admin_session_id),),
    ).fetchone() is not None:
        raise PermissionError("owner_lockout_qualifier_required")
    if tx.exec_driver_sql(
        "SELECT 1 FROM owner_lockout_login_evidence WHERE admin_session_id=? LIMIT 1",
        (str(admin_session_id),),
    ).fetchone() is not None:
        raise PermissionError("owner_lockout_qualifier_required")


```
