"""Borrowed-original recorder for real ordinary replacement-passkey logins."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.services.auth.owner_lockout_ports import (
    ClosedEnrollmentAuthority,
    ClosedEnrollmentLease,
    OwnerLockoutUnitOfWork,
    OwnerLockoutUnitOfWorkFactory,
)
from tuntun_core.services.auth.owner_lockout_records import (
    OwnerLockoutLoginEvidenceV1,
    OwnerLockoutRecordAuthenticator,
    OwnerLockoutRun,
)
from tuntun_core.services.auth.persistence import WebAuthnChallengeRecord, WebAuthnCredentialRecord
from tuntun_core.services.storage_time import utc_storage


class ClockPort(Protocol):
    def now(self) -> datetime: ...


class OwnerLockoutLoginRecorder:
    """No allocation, commit, close, qualification or proof-possession claim."""

    def __init__(
        self,
        factory: OwnerLockoutUnitOfWorkFactory,
        clock: ClockPort,
        authority: ClosedEnrollmentAuthority,
        authenticator: OwnerLockoutRecordAuthenticator,
    ) -> None:
        if not callable(factory) or not callable(getattr(clock, "now", None)):
            raise TypeError("owner_lockout_factory_and_clock_required")
        if type(authenticator) is not OwnerLockoutRecordAuthenticator:
            raise TypeError("owner_lockout_exact_authenticator_required")
        authority.require_uow_factory(factory)
        self._factory, self._authority = factory, authority
        self._authenticator = authenticator

    def require_uow_factory(self, factory: object) -> None:
        if factory is not self._factory:
            raise TypeError("owner_lockout_factory_mismatch")

    def acquire(self) -> ClosedEnrollmentLease:
        return self._authority.acquire()

    def require_time(self, run: OwnerLockoutRun, *, now: datetime, not_before: datetime) -> None:
        if utc_storage(now) < max(run.updated_at, utc_storage(not_before)):
            raise PermissionError("owner_lockout_login_clock_regressed")

    async def find_in_uow(
        self,
        tx: OwnerLockoutUnitOfWork,
        lease: ClosedEnrollmentLease,
        *,
        credential_id: UUID,
        now: datetime,
    ) -> OwnerLockoutRun | None:
        run = await tx.owner_lockout.find_replacement_credential_in_uow(credential_id)
        if run is None:
            return None
        if run.state not in {"replacement_committed", "replacement_login_verified"}:
            raise PermissionError("owner_lockout_replacement_not_committed")
        await lease.require_scope_in_uow(tx, run.scope)
        await tx.owner_lockout.require_committed_effects_in_uow(run)
        self.require_time(run, now=now, not_before=now)
        return run

    async def record_login_in_uow(
        self,
        tx: OwnerLockoutUnitOfWork,
        lease: ClosedEnrollmentLease,
        *,
        run: OwnerLockoutRun,
        credential: WebAuthnCredentialRecord,
        challenge: WebAuthnChallengeRecord,
        principal: AdminSessionPrincipal,
        token_sha256: bytes,
        proof_public_key_p256_jwk_json: bytes,
        now: datetime,
    ) -> OwnerLockoutLoginEvidenceV1 | None:
        await lease.require_scope_in_uow(tx, run.scope)
        if await tx.owner_lockout.load_in_uow(run.run_id) != run:
            raise PermissionError("owner_lockout_run_changed")
        await tx.owner_lockout.require_committed_effects_in_uow(run)
        self.require_time(run, now=now, not_before=principal.authenticated_at)
        if run.state == "replacement_login_verified":
            return None
        evidence = await tx.owner_lockout.record_login_in_uow(
            run,
            credential=credential,
            challenge=challenge,
            principal=principal,
            token_sha256=token_sha256,
            proof_public_key_p256_jwk_json=proof_public_key_p256_jwk_json,
            now=now,
        )
        replacement = run.replacement
        if replacement is None or evidence.run_replacement_evidence_commitment != (
            self._authenticator.commitment(
                "auth.owner-lockout.replacement.v1", replacement.canonical()
            )
        ):
            raise PermissionError("owner_lockout_login_evidence_link_mismatch")
        return evidence
