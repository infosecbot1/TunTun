from __future__ import annotations

from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Literal, Protocol, cast
from uuid import UUID, uuid4

from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AssuranceLevel, AuthGrant
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.auth.local_presence import LocalPresenceReceipt, LocalPresenceService
from tuntun_core.services.auth.owner_lockout_ports import (
    ClosedEnrollmentAuthority,
    ClosedEnrollmentLease,
    OwnerLockoutRepositoryPort,
    OwnerLockoutUnitOfWork,
)
from tuntun_core.services.auth.owner_lockout_records import (
    OwnerLockoutRun,
    require_pending_finish_time,
)
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.identity_uow import (
    IdentityUnitOfWork,
    IdentityUnitOfWorkFactory,
)
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

_RECOVERY_GRANT_SECONDS = 120
_MAX_RECOVERY_CANDIDATES = 32


class ClockPort(Protocol):
    def now(self) -> datetime: ...


class AuditPort(Protocol):
    async def append(self, uow: object, draft: AuditDraft) -> object: ...


class _RecoveryCredentialSnapshot(Protocol):
    credential_id: UUID
    household_id: UUID
    subject_id: UUID
    factor: str
    capability: str
    authority_generation: int


@dataclass(frozen=True, slots=True)
class _RecoveryCandidate:
    credential: _RecoveryCredentialSnapshot
    version: int
    owner_generation: int
    profile_version: int


@dataclass(frozen=True, slots=True)
class _RecoveryMatch:
    candidate: _RecoveryCandidate


@dataclass(frozen=True, slots=True)
class _IssuedRecoveryGrant:
    grant: AuthGrant
    challenge_id: UUID


class RecoveryService:
    """Dedicated PIN + recovery-code + local-presence recovery ceremony."""

    def __init__(
        self,
        uow_factory: IdentityUnitOfWorkFactory,
        clock: ClockPort,
        authentication: LocalAuthenticationService,
        presence: LocalPresenceService,
        audit: AuditPort,
        *,
        audit_root: bytes,
        audit_key_id: str,
        owner_lockout_authority: ClosedEnrollmentAuthority | None = None,
    ) -> None:
        if not callable(uow_factory):
            raise TypeError("recovery unit-of-work factory required")
        if not callable(getattr(clock, "now", None)):
            raise TypeError("recovery clock required")
        if type(authentication) is not LocalAuthenticationService:
            raise TypeError("local authentication service required")
        if type(presence) is not LocalPresenceService:
            raise TypeError("local presence service required")
        if not callable(getattr(audit, "append", None)):
            raise TypeError("recovery audit ledger required")
        if type(audit_root) is not bytes or len(audit_root) != 32:
            raise ValueError("recovery audit root must be 32 bytes")
        if type(audit_key_id) is not str or not 1 <= len(audit_key_id) <= 128:
            raise ValueError("recovery audit key id required")
        if owner_lockout_authority is not None:
            owner_lockout_authority.require_uow_factory(uow_factory)
            authentication.require_uow_factory(uow_factory)
            presence.require_uow_factory(uow_factory)
        self._owner_lockout_authority = owner_lockout_authority
        self._uow_factory = uow_factory
        self._clock = clock
        self._authentication = authentication
        self._presence = presence
        self._audit = audit
        self._audit_root = audit_root
        self._audit_key_id = audit_key_id

    async def consume(
        self,
        pin_grant_id: UUID,
        recovery_code: str,
        presence_receipt: LocalPresenceReceipt,
        binding: ActionBinding,
        *,
        owner_lockout_run_id: UUID | None = None,
    ) -> AuthGrant:
        if type(pin_grant_id) is not UUID:
            raise TypeError("PIN grant id must be an exact UUID")
        binding = _require_recovery_binding(binding)
        if type(recovery_code) is not str:
            raise ValueError("recovery code must be text")
        if binding.action_name == "credential.owner_lockout.replace":
            if type(owner_lockout_run_id) is not UUID or owner_lockout_run_id.int == 0:
                raise PermissionError("owner_lockout_factor_scope_required")
            authority = self._owner_lockout_authority
            if authority is None:
                raise PermissionError("owner_lockout_factor_scope_required")
            return await self._consume_lockout(
                authority,
                owner_lockout_run_id,
                pin_grant_id,
                recovery_code,
                presence_receipt,
                binding,
            )
        if owner_lockout_run_id is not None:
            raise PermissionError("owner_lockout_factor_binding_required")

        candidates = await self._preflight(pin_grant_id, binding)
        match = await self._verify_recovery_code(candidates, recovery_code)
        verified_presence = await self._presence.verify(presence_receipt, binding)
        async with self._uow_factory() as uow:
            grant = await self._produce_in_uow(
                uow,
                pin_grant_id,
                match,
                verified_presence,
                binding,
            )
            await uow.commit()
            return grant
        raise RuntimeError("recovery_transaction_incomplete")

    async def _preflight_in_uow(
        self,
        uow: IdentityUnitOfWork,
        pin_grant_id: UUID,
        binding: ActionBinding,
    ) -> tuple[_RecoveryCandidate, ...]:
        context = await self._authentication.consume_in_uow(uow, pin_grant_id, binding)
        _require_pin_context(context)
        return await uow.run_sync(
            lambda tx: _active_recovery_candidates(
                self._authentication,
                tx,
                binding=binding,
                now=self._clock.now(),
            )
        )

    async def _preflight(
        self,
        pin_grant_id: UUID,
        binding: ActionBinding,
    ) -> tuple[_RecoveryCandidate, ...]:
        async with self._uow_factory() as uow:
            try:
                candidates = await self._preflight_in_uow(uow, pin_grant_id, binding)
            finally:
                await uow.rollback()
        if not candidates:
            raise PermissionError("recovery_code_consumed_or_invalid")
        return candidates

    async def _require_lockout_target(
        self,
        original: OwnerLockoutUnitOfWork,
        lease: ClosedEnrollmentLease,
        run_id: UUID,
        binding: ActionBinding,
    ) -> OwnerLockoutRun:
        repository = getattr(original, "owner_lockout", None)
        if any(
            not callable(getattr(repository, name, None))
            for name in (
                "load_in_uow",
                "require_factor_target_in_uow",
                "record_factors_in_uow",
            )
        ):
            raise PermissionError("owner_lockout_recorder_required")
        repository = cast(OwnerLockoutRepositoryPort, repository)
        observed = await repository.load_in_uow(run_id)
        await lease.require_scope_in_uow(original, observed.scope)
        target = await repository.require_factor_target_in_uow(
            run_id,
            binding,
            now=self._clock.now(),
        )
        if target != observed:
            raise PermissionError("owner_lockout_run_changed")
        return target

    async def _close_lockout_original(
        self,
        lease: ClosedEnrollmentLease,
        original: OwnerLockoutUnitOfWork,
        primary: BaseException | None,
        *,
        expected: Literal["committed", "rolled_back"],
    ) -> None:
        # Only this recovery path's exact originals use this small terminal check.
        # The existing lease performs bounded close/retention/quarantine.
        primary = await lease.close_original(original, primary)
        outcome = original.transaction_outcome
        if not original.terminal_release_complete or outcome is None or not outcome.exit_complete:
            if primary is None:
                primary = RuntimeError("owner_lockout_original_cleanup_incomplete")
        elif primary is None and outcome.state != expected:
            primary = RuntimeError("owner_lockout_terminal_outcome_unresolved")
        if primary is not None:
            raise primary.with_traceback(primary.__traceback__)

    async def _lockout_preflight(
        self,
        lease: ClosedEnrollmentLease,
        run_id: UUID,
        pin_grant_id: UUID,
        binding: ActionBinding,
    ) -> tuple[_RecoveryCandidate, ...]:
        original = cast(OwnerLockoutUnitOfWork, self._uow_factory())
        lease.bind_original(original)  # Retain before the first native await.
        primary: BaseException | None = None
        candidates: tuple[_RecoveryCandidate, ...] | None = None
        try:
            await original.__aenter__()
            await self._require_lockout_target(original, lease, run_id, binding)
            candidates = await self._preflight_in_uow(original, pin_grant_id, binding)
            await original.rollback()
        except BaseException as error:
            primary = error
        await self._close_lockout_original(
            lease,
            original,
            primary,
            expected="rolled_back",
        )
        if candidates is None:
            raise RuntimeError("recovery_transaction_incomplete")
        if not candidates:
            raise PermissionError("recovery_code_consumed_or_invalid")
        return candidates

    async def _record_lockout_presence_denial(
        self,
        lease: ClosedEnrollmentLease,
        receipt: LocalPresenceReceipt,
        binding: ActionBinding,
        denial: PermissionError,
    ) -> None:
        # A denial audit is the existing required event, not a factor mutation.
        # Preserve the verification denial if allocation, append, commit or close fails.
        try:
            original = cast(OwnerLockoutUnitOfWork, self._uow_factory())
            lease.bind_original(original)
        except BaseException as audit_error:
            with suppress(BaseException):
                BaseException.add_note(
                    denial,
                    "local presence denial audit failed: " + type(audit_error).__name__,
                )
            raise denial.with_traceback(denial.__traceback__) from audit_error
        primary: BaseException | None = None
        try:
            await original.__aenter__()
            await self._presence._append_verification_denial_in_uow(
                original,
                receipt,
                binding,
                str(denial),
            )
            await original.commit()
        except BaseException as audit_error:
            primary = audit_error
        try:
            await self._close_lockout_original(
                lease,
                original,
                primary,
                expected="committed",
            )
        except BaseException as audit_error:
            with suppress(BaseException):
                BaseException.add_note(
                    denial,
                    "local presence denial audit failed: " + type(audit_error).__name__,
                )
            raise denial.with_traceback(denial.__traceback__) from audit_error

    async def _consume_lockout(
        self,
        authority: ClosedEnrollmentAuthority,
        run_id: UUID,
        pin_grant_id: UUID,
        recovery_code: str,
        presence_receipt: LocalPresenceReceipt,
        binding: ActionBinding,
    ) -> AuthGrant:
        with authority.acquire() as lease:
            candidates = await self._lockout_preflight(
                lease,
                run_id,
                pin_grant_id,
                binding,
            )
            # The preflight original is fully rolled back/released before KDF/signature work.
            match = await self._verify_recovery_code(candidates, recovery_code)
            try:
                verified_presence = self._presence._verify_receipt_without_denial_audit(
                    presence_receipt,
                    binding,
                )
            except PermissionError as denial:
                await self._record_lockout_presence_denial(
                    lease,
                    presence_receipt,
                    binding,
                    denial,
                )
                raise

            original = cast(OwnerLockoutUnitOfWork, self._uow_factory())
            lease.bind_original(original)
            primary: BaseException | None = None
            grant: AuthGrant | None = None
            try:
                await original.__aenter__()
                run = await self._require_lockout_target(original, lease, run_id, binding)
                grant = await self._produce_in_uow(
                    original,
                    pin_grant_id,
                    match,
                    verified_presence,
                    binding,
                    lockout_run=run,
                )
                await original.commit()
            except BaseException as error:
                primary = error
            await self._close_lockout_original(
                lease,
                original,
                primary,
                expected="committed",
            )
            if grant is None:
                raise RuntimeError("recovery_transaction_incomplete")
            return grant

    async def _produce_in_uow(
        self,
        uow: IdentityUnitOfWork,
        pin_grant_id: UUID,
        match: _RecoveryMatch,
        verified_presence: LocalPresenceReceipt,
        binding: ActionBinding,
        *,
        lockout_run: OwnerLockoutRun | None = None,
    ) -> AuthGrant:
        if lockout_run is not None:
            # Current signed scope and target were checked after this writer entered.
            now = self._clock.now()
            context = await self._authentication._consume_in_uow_at(
                uow,
                pin_grant_id,
                binding,
                now=now,
            )
            _require_pin_context(context)
            await self._presence._consume_verified_in_uow_at(uow, verified_presence, now=now)
        else:
            context = await self._authentication.consume_in_uow(uow, pin_grant_id, binding)
            _require_pin_context(context)
            await self._presence.consume_verified_in_uow(uow, verified_presence)
            # Preserve ordinary recovery's actual post-presence issuance time.
            now = self._clock.now()
        final = await uow.run_sync(
            lambda tx: _require_exact_active_recovery_candidate(
                self._authentication,
                tx,
                candidate=match.candidate,
                binding=binding,
                now=now,
            )
        )
        if final != match.candidate:
            raise PermissionError("recovery_code_consumed_or_invalid")
        challenge_binding_hmac_key_id, challenge_binding_hmac = (
            self._authentication.binding_hmac_material(binding)
        )
        issued = await uow.run_sync(
            lambda tx: _consume_code_and_issue_recovery_grant(
                tx,
                authentication=self._authentication,
                candidate=match.candidate,
                binding=binding,
                challenge_binding_hmac_key_id=challenge_binding_hmac_key_id,
                challenge_binding_hmac=challenge_binding_hmac,
                now=now,
            )
        )
        code_audit = _recovery_audit_draft(
            "auth.recovery.code_consumed",
            "recovery_code_consumed",
            binding,
            now,
            audit_root=self._audit_root,
            audit_key_id=self._audit_key_id,
            correlation_id=match.candidate.credential.credential_id,
            binding_hmac_key_id=challenge_binding_hmac_key_id,
            binding_hmac=challenge_binding_hmac,
            payload={
                "credential_id": str(match.candidate.credential.credential_id),
                "credential_version": match.candidate.version,
                "owner_generation": match.candidate.owner_generation,
                "profile_version": match.candidate.profile_version,
            },
        )
        await self._audit.append(uow, code_audit)
        grant_audit = _recovery_audit_draft(
            "auth.recovery.grant_issued",
            "recovery_grant_issued",
            binding,
            now,
            audit_root=self._audit_root,
            audit_key_id=self._audit_key_id,
            correlation_id=issued.grant.grant_id,
            binding_hmac_key_id=challenge_binding_hmac_key_id,
            binding_hmac=challenge_binding_hmac,
            payload={
                "challenge_id": str(issued.challenge_id),
                "expires_at": utc_storage(issued.grant.expires_at),
                "grant_id": str(issued.grant.grant_id),
            },
        )
        await self._audit.append(uow, grant_audit)
        pin_expires_at = await uow.run_sync(
            lambda tx: _consumed_pin_expiry_in_tx(tx, pin_grant_id, context.consumed_at)
        )
        # Preserve existing post-audit denial precedence before invoking the recorder.
        observed_at = self._clock.now()
        _require_recovery_factor_time(
            observed_at,
            consumed_at=now,
            pin_expires_at=pin_expires_at,
            presence_expires_at=verified_presence.expires_at,
            grant_expires_at=issued.grant.expires_at,
        )
        if lockout_run is not None:
            recorded = await cast(OwnerLockoutUnitOfWork, uow).owner_lockout.record_factors_in_uow(
                lockout_run,
                pin_grant_id=pin_grant_id,
                presence_receipt_id=verified_presence.receipt_id,
                recovery_grant_id=issued.grant.grant_id,
                code_consumed_audit_event_id=code_audit.event_id,
                grant_issued_audit_event_id=grant_audit.event_id,
                consumed_at=now,
                now=observed_at,
            )
            # Recorder awaits may cross any deadline. No redundant SQL expiry read.
            final_now = self._clock.now()
            _require_recovery_factor_time(
                final_now,
                consumed_at=now,
                pin_expires_at=pin_expires_at,
                presence_expires_at=verified_presence.expires_at,
                grant_expires_at=issued.grant.expires_at,
            )
            if utc_storage(final_now) < recorded.updated_at:
                raise PermissionError("recovery_transaction_clock_regressed")
            require_pending_finish_time(recorded, final_now, consumed_at=now)
        # No further awaited operation here; the caller's next await is its commit.
        return issued.grant

    async def _verify_recovery_code(
        self,
        candidates: tuple[_RecoveryCandidate, ...],
        recovery_code: str,
    ) -> _RecoveryMatch:
        def verify_all() -> tuple[_RecoveryMatch, ...]:
            matches: list[_RecoveryMatch] = []
            for candidate in candidates:
                if self._authentication.one_time_recovery_code_matches(
                    candidate.credential,
                    recovery_code,
                ):
                    matches.append(_RecoveryMatch(candidate))
            return tuple(matches)

        matches = await self._authentication.run_bounded_human_kdf(verify_all)
        if len(matches) != 1:
            raise PermissionError("recovery_code_consumed_or_invalid")
        return matches[0]


def _require_recovery_factor_time(
    now: datetime,
    *,
    consumed_at: datetime,
    pin_expires_at: datetime,
    presence_expires_at: datetime,
    grant_expires_at: datetime,
) -> None:
    if now < consumed_at:
        raise PermissionError("recovery_transaction_clock_regressed")
    if now >= pin_expires_at:
        raise PermissionError("auth_grant_expired")
    if now >= presence_expires_at:
        raise PermissionError("local_presence_receipt_expired")
    if now >= grant_expires_at:
        raise PermissionError("recovery_grant_expired")


def _consumed_pin_expiry_in_tx(
    tx: UnitOfWorkProtocol, pin_grant_id: UUID, consumed_at: datetime
) -> datetime:
    row = tx.exec_driver_sql(
        "SELECT expires_at FROM authentication_grants WHERE id=? "
        "AND assurance='pin_verified' AND assurance_source='pin' "
        "AND consumed_at=? AND revoked_at IS NULL",
        (str(pin_grant_id), utc_storage(consumed_at)),
    ).fetchone()
    if row is None or type(row[0]) is not str:
        raise PermissionError("pin_binding_required")
    return parse_utc_storage(row[0])


def _require_recovery_binding(binding: ActionBinding) -> ActionBinding:
    if type(binding) is not ActionBinding:
        raise TypeError("action binding required")
    if binding.subject_id is None:
        raise PermissionError("recovery_subject_required")
    return binding


def _require_pin_context(context: object) -> None:
    assurance = getattr(context, "assurance", None)
    if (
        assurance is not AssuranceLevel.PIN_VERIFIED
        or getattr(context, "assurance_source", None) != "pin"
    ):
        raise PermissionError("pin_binding_required")


def _active_recovery_candidates(
    authentication: LocalAuthenticationService,
    tx: UnitOfWorkProtocol,
    *,
    binding: ActionBinding,
    now: datetime,
) -> tuple[_RecoveryCandidate, ...]:
    del now
    rows = (
        tx.exec_driver_sql(
            "SELECT c.id,c.household_id,c.subject_id,c.factor,c.capability,c.verifier_key_id,"
            "c.verifier_scheme,c.verifier_salt,c.verifier_hmac,c.active,c.authority_generation,"
            "c.version,c.failed_attempts,c.throttle_until,o.owner_generation,"
            "s.version AS profile_version "
            "FROM auth_credentials c "
            "JOIN subjects s ON s.id=c.subject_id AND s.household_id=c.household_id "
            "JOIN current_owner_authority o ON o.household_id=c.household_id "
            "AND o.subject_id=c.subject_id "
            "WHERE c.household_id=? AND c.subject_id=? AND c.factor='recovery' "
            "AND c.capability='owner_admin' AND c.active=1 AND c.revoked_at IS NULL "
            "AND s.profile_class='owner' AND s.active=1 AND s.revoked_at IS NULL "
            "AND c.authority_generation=s.authority_generation "
            "ORDER BY c.version ASC LIMIT ?",
            (
                str(binding.household_id),
                str(cast(UUID, binding.subject_id)),
                _MAX_RECOVERY_CANDIDATES + 1,
            ),
        )
        .mappings()
        .all()
    )
    if len(rows) > _MAX_RECOVERY_CANDIDATES:
        raise PermissionError("recovery_credential_state_invalid")
    candidates = tuple(
        _candidate_from_row(authentication, cast(dict[str, Any], dict(row))) for row in rows
    )
    if any(candidate.credential.factor != "recovery" for candidate in candidates):
        raise PermissionError("recovery_credential_state_invalid")
    return candidates


def _require_exact_active_recovery_candidate(
    authentication: LocalAuthenticationService,
    tx: UnitOfWorkProtocol,
    *,
    candidate: _RecoveryCandidate,
    binding: ActionBinding,
    now: datetime,
) -> _RecoveryCandidate:
    del now
    row = (
        tx.exec_driver_sql(
            "SELECT c.id,c.household_id,c.subject_id,c.factor,c.capability,c.verifier_key_id,"
            "c.verifier_scheme,c.verifier_salt,c.verifier_hmac,c.active,c.authority_generation,"
            "c.version,c.failed_attempts,c.throttle_until,o.owner_generation,"
            "s.version AS profile_version "
            "FROM auth_credentials c "
            "JOIN subjects s ON s.id=c.subject_id AND s.household_id=c.household_id "
            "JOIN current_owner_authority o ON o.household_id=c.household_id "
            "AND o.subject_id=c.subject_id "
            "WHERE c.id=? AND c.household_id=? AND c.subject_id=? AND c.factor='recovery' "
            "AND c.capability='owner_admin' AND c.active=1 AND c.revoked_at IS NULL "
            "AND s.profile_class='owner' AND s.active=1 AND s.revoked_at IS NULL "
            "AND c.authority_generation=s.authority_generation",
            (
                str(candidate.credential.credential_id),
                str(binding.household_id),
                str(cast(UUID, binding.subject_id)),
            ),
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise PermissionError("recovery_code_consumed")
    return _candidate_from_row(authentication, cast(dict[str, Any], dict(row)))


def _candidate_from_row(
    authentication: LocalAuthenticationService,
    row: Mapping[str, Any],
) -> _RecoveryCandidate:
    version = row.get("version")
    if type(version) is not int or version < 1:
        raise PermissionError("recovery_credential_state_invalid")
    owner_generation = row.get("owner_generation")
    if type(owner_generation) is not int or owner_generation < 1:
        raise PermissionError("recovery_credential_state_invalid")
    profile_version = row.get("profile_version")
    if type(profile_version) is not int or profile_version < 1:
        raise PermissionError("recovery_credential_state_invalid")
    return _RecoveryCandidate(
        credential=cast(
            _RecoveryCredentialSnapshot,
            authentication.recovery_credential_from_row(row),
        ),
        version=version,
        owner_generation=owner_generation,
        profile_version=profile_version,
    )


def _consume_code_and_issue_recovery_grant(
    tx: UnitOfWorkProtocol,
    *,
    authentication: LocalAuthenticationService,
    candidate: _RecoveryCandidate,
    binding: ActionBinding,
    challenge_binding_hmac_key_id: str,
    challenge_binding_hmac: bytes,
    now: datetime,
) -> _IssuedRecoveryGrant:
    changed = tx.exec_driver_sql(
        "UPDATE auth_credentials SET active=0,revoked_at=? "
        "WHERE id=? AND active=1 AND revoked_at IS NULL AND factor='recovery' "
        "AND authority_generation=? AND version=?",
        (
            utc_storage(now),
            str(candidate.credential.credential_id),
            candidate.credential.authority_generation,
            candidate.version,
        ),
    ).rowcount
    if changed != 1:
        raise PermissionError("recovery_code_consumed")
    challenge_id = uuid4()
    grant_id = uuid4()
    expires_at = now + timedelta(seconds=_RECOVERY_GRANT_SECONDS)
    binding_json = canonical_bytes(binding)
    subject_generation = _current_subject_generation(
        tx,
        household_id=binding.household_id,
        subject_id=cast(UUID, binding.subject_id),
    )
    grant_binding_hmac_key_id, grant_binding_json, grant_binding_hmac = (
        authentication.recovery_grant_binding_material(
            binding,
            owner_generation=candidate.owner_generation,
            profile_version=candidate.profile_version,
            subject_authority_generation=subject_generation,
        )
    )
    tx.exec_driver_sql(
        "INSERT INTO authentication_challenges "
        "(id,household_id,subject_id,credential_id,binding_json,binding_hmac_key_id,"
        "binding_hmac,requested_assurance,factor,state,issued_at,expires_at,verified_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,'verified',?,?,?)",
        (
            str(challenge_id),
            str(binding.household_id),
            str(cast(UUID, binding.subject_id)),
            str(candidate.credential.credential_id),
            binding_json,
            challenge_binding_hmac_key_id,
            challenge_binding_hmac,
            AssuranceLevel.RECOVERY_VERIFIED.value,
            "recovery",
            utc_storage(now),
            utc_storage(expires_at),
            utc_storage(now),
        ),
    )
    tx.exec_driver_sql(
        "INSERT INTO authentication_grants "
        "(id,challenge_id,household_id,subject_id,binding_json,binding_hmac_key_id,"
        "binding_hmac,assurance,assurance_source,subject_authority_generation,"
        "issued_at,expires_at,consumed_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
        (
            str(grant_id),
            str(challenge_id),
            str(binding.household_id),
            str(cast(UUID, binding.subject_id)),
            grant_binding_json,
            grant_binding_hmac_key_id,
            grant_binding_hmac,
            AssuranceLevel.RECOVERY_VERIFIED.value,
            "recovery",
            subject_generation,
            utc_storage(now),
            utc_storage(expires_at),
        ),
    )
    return _IssuedRecoveryGrant(
        grant=AuthGrant(
            grant_id=grant_id,
            subject_id=cast(UUID, binding.subject_id),
            binding=binding,
            assurance=AssuranceLevel.RECOVERY_VERIFIED,
            assurance_source="recovery",
            issued_at=now,
            expires_at=expires_at,
        ),
        challenge_id=challenge_id,
    )


def _recovery_audit_draft(
    action_code: str,
    reason_code: str,
    binding: ActionBinding,
    now: datetime,
    *,
    audit_root: bytes,
    audit_key_id: str,
    correlation_id: UUID,
    binding_hmac_key_id: str,
    binding_hmac: bytes,
    payload: Mapping[str, object],
) -> AuditDraft:
    payload_body = canonical_mapping_bytes(
        {
            "action": action_code,
            "action_name": binding.action_name,
            "binding_hmac_hex": binding_hmac.hex(),
            "binding_hmac_key_id": binding_hmac_key_id,
            "household_id": str(binding.household_id),
            "payload": dict(payload),
            "policy_version": binding.policy_version,
            "proposal_id": str(binding.proposal_id),
            "resource_id": None if binding.resource_id is None else str(binding.resource_id),
            "resource_type": binding.resource_type,
            "schema_version": "tuntun.auth.recovery.audit.v1",
            "subject_id": None if binding.subject_id is None else str(binding.subject_id),
            "turn_id": str(binding.turn_id),
        }
    )
    return AuditDraft(
        event_id=uuid4(),
        occurred_at=now,
        actor_pseudonym=f"subject:{binding.subject_id}",
        action_code=action_code,
        outcome="allow",
        reason_code=reason_code,
        correlation_id=correlation_id,
        payload_commitment=commit_private(
            audit_root,
            audit_key_id,
            "auth.recovery.audit.payload",
            payload_body,
        ),
    )


def _current_subject_generation(
    tx: UnitOfWorkProtocol,
    *,
    household_id: UUID,
    subject_id: UUID,
) -> int:
    row = (
        tx.exec_driver_sql(
            "SELECT s.authority_generation "
            "FROM subjects s "
            "JOIN current_owner_authority o ON o.household_id=s.household_id "
            "AND o.subject_id=s.id "
            "WHERE s.household_id=? AND s.id=? AND s.profile_class='owner' "
            "AND s.active=1 AND s.revoked_at IS NULL",
            (str(household_id), str(subject_id)),
        )
        .mappings()
        .one_or_none()
    )
    if (
        row is None
        or type(row["authority_generation"]) is not int
        or row["authority_generation"] < 1
    ):
        raise PermissionError("current_owner_authority_required")
    return int(row["authority_generation"])


__all__ = ("RecoveryService",)
