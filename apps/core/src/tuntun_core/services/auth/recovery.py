from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Protocol, cast
from uuid import UUID, uuid4

from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.policy import AssuranceLevel, AuthGrant
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.auth.local_presence import LocalPresenceReceipt, LocalPresenceService
from tuntun_core.services.storage_time import utc_storage
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWorkFactory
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
    ) -> AuthGrant:
        if type(pin_grant_id) is not UUID:
            raise TypeError("PIN grant id must be an exact UUID")
        binding = _require_recovery_binding(binding)
        if type(recovery_code) is not str:
            raise ValueError("recovery code must be text")
        candidates = await self._preflight(pin_grant_id, binding)
        match = await self._verify_recovery_code(candidates, recovery_code)
        verified_presence = await self._presence.verify(presence_receipt, binding)

        async with self._uow_factory() as uow:
            context = await self._authentication.consume_in_uow(uow, pin_grant_id, binding)
            _require_pin_context(context)
            await self._presence.consume_verified_in_uow(uow, verified_presence)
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
            await self._audit.append(
                uow,
                _recovery_audit_draft(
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
                ),
            )
            await self._audit.append(
                uow,
                _recovery_audit_draft(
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
                ),
            )
            await uow.commit()
            return issued.grant
        raise RuntimeError("recovery_transaction_incomplete")

    async def _preflight(
        self,
        pin_grant_id: UUID,
        binding: ActionBinding,
    ) -> tuple[_RecoveryCandidate, ...]:
        async with self._uow_factory() as uow:
            try:
                context = await self._authentication.consume_in_uow(uow, pin_grant_id, binding)
                _require_pin_context(context)
                candidates = await uow.run_sync(
                    lambda tx: _active_recovery_candidates(
                        self._authentication,
                        tx,
                        binding=binding,
                        now=self._clock.now(),
                    )
                )
            finally:
                await uow.rollback()
        if not candidates:
            raise PermissionError("recovery_code_consumed_or_invalid")
        return candidates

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
