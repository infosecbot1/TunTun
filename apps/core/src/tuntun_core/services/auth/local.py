from __future__ import annotations

import hmac
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Literal, Protocol, cast
from uuid import UUID, uuid4

import rfc8785
from rfc8785._impl import _Value as Rfc8785Value
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import canonical_bytes, parse_contract_json
from tuntun_contracts.policy import (
    AdminSessionPrincipal,
    AssuranceLevel,
    AuthContext,
    AuthenticationChallenge,
    AuthenticationRequest,
    AuthenticationResponse,
    AuthGrant,
)
from tuntun_core.services.actions.parameter_binding import ActionBindingVerifier
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.identity_uow import (
    IdentityUnitOfWork,
    IdentityUnitOfWorkFactory,
)
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

LocalCredentialFactor = Literal["pin", "passkey", "recovery"]
LocalCredentialCapability = Literal["owner_admin", "adult_self_consent", "profile_persona"]
_ChallengeFactor = Literal["confirmation", "pin", "passkey"]
_AssuranceSource = Literal["explicit_confirmation", "pin", "passkey", "recovery"]
_CHALLENGE_SECONDS = 120
_GRANT_SECONDS = 120
_ADMIN_IDLE_SECONDS = 15 * 60
_ADMIN_ABSOLUTE_SECONDS = 8 * 60 * 60
_MAX_SECRET_BYTES = 1024


class ClockPort(Protocol):
    def now(self) -> datetime: ...


@dataclass(frozen=True, slots=True)
class _ChallengeState:
    challenge_id: UUID
    household_id: UUID
    subject_id: UUID
    credential_id: UUID | None
    binding: ActionBinding
    binding_hmac_key_id: str
    binding_hmac: bytes
    requested_assurance: AssuranceLevel
    factor: _ChallengeFactor
    state: str
    issued_at: datetime
    expires_at: datetime
    verified_at: datetime | None


@dataclass(frozen=True, slots=True)
class _CredentialState:
    credential_id: UUID
    household_id: UUID
    subject_id: UUID
    factor: LocalCredentialFactor
    capability: LocalCredentialCapability
    verifier_key_id: str
    verifier_hmac: bytes
    active: bool
    authority_generation: int


@dataclass(frozen=True, slots=True)
class _GrantState:
    grant_id: UUID
    subject_id: UUID
    binding: ActionBinding
    assurance: AssuranceLevel
    assurance_source: _AssuranceSource
    expires_at: datetime
    consumed_at: datetime | None


@dataclass(frozen=True, slots=True)
class _OwnerSessionAuthority:
    owner_generation: int
    profile_version: int


class ActionAuthoritySubjectRevocationHandler:
    family = "action_authorities"

    async def revoke_in_uow(
        self,
        uow: IdentityUnitOfWork,
        *,
        household_id: UUID,
        subject_id: UUID,
        through_generation: int,
        reason: str,
        now: datetime,
    ) -> None:
        del through_generation, reason
        await uow.run_sync(
            lambda tx: _revoke_local_auth_authorities(
                tx,
                household_id=household_id,
                subject_id=subject_id,
                now=now,
            )
        )


class LocalAuthenticationService:
    """Local-only auth for exact prepared actions.

    This is intentionally not WebAuthn, LAN auth, or account auth. It provides
    a durable, local SQLCipher-backed substrate: bounded local secret material
    is compared only through keyed HMAC, challenges bind exact canonical
    `ActionBinding` bytes, and grants are consumed at most once inside the
    caller's mutation transaction.
    """

    def __init__(
        self,
        uow_factory: IdentityUnitOfWorkFactory,
        clock: ClockPort,
        binding_verifier: ActionBindingVerifier,
        *,
        secret_root: bytes,
        secret_key_id: str,
        binding_root: bytes,
        binding_key_id: str,
    ) -> None:
        self._uow_factory = uow_factory
        self._clock = clock
        self._bindings = binding_verifier
        self._secret_root = _require_hmac_root(secret_root, "auth secret")
        self._secret_key_id = _require_key_id(secret_key_id, "auth secret")
        self._binding_root = _require_hmac_root(binding_root, "auth binding")
        self._binding_key_id = _require_key_id(binding_key_id, "auth binding")

    async def provision_credential(
        self,
        *,
        household_id: UUID,
        subject_id: UUID,
        factor: LocalCredentialFactor,
        capability: LocalCredentialCapability,
        secret: str,
    ) -> UUID:
        _require_local_secret(secret)
        credential_id = uuid4()
        now = self._clock.now()
        verifier_hmac = self._credential_hmac(
            credential_id=credential_id,
            household_id=household_id,
            subject_id=subject_id,
            factor=factor,
            capability=capability,
            secret=secret,
        )

        async with self._uow_factory() as uow:
            await uow.run_sync(
                lambda tx: self._insert_credential(
                    tx,
                    credential_id=credential_id,
                    household_id=household_id,
                    subject_id=subject_id,
                    factor=factor,
                    capability=capability,
                    verifier_hmac=verifier_hmac,
                    now=now,
                )
            )
            await uow.commit()
        return credential_id

    async def start(self, request: AuthenticationRequest) -> AuthenticationChallenge:
        if request.requested_assurance not in {
            AssuranceLevel.CONFIRMED,
            AssuranceLevel.PASSKEY_VERIFIED,
        }:
            raise PermissionError("local_auth_assurance_not_supported")
        binding = request.binding
        if binding.subject_id != request.subject_id:
            raise PermissionError("authentication_subject_binding_mismatch")
        factor: _ChallengeFactor = (
            "confirmation" if request.requested_assurance is AssuranceLevel.CONFIRMED else "passkey"
        )
        now = self._clock.now()
        expires_at = now + timedelta(seconds=_CHALLENGE_SECONDS)
        binding_json = canonical_bytes(binding)
        binding_hmac = self._binding_hmac(binding)
        challenge_id = uuid4()

        async with self._uow_factory() as uow:
            credential_id: UUID | None = None
            if factor == "confirmation":
                await uow.run_sync(
                    lambda tx: _require_active_auth_subject(
                        tx,
                        household_id=binding.household_id,
                        subject_id=request.subject_id,
                    )
                )
            else:
                credential = await uow.run_sync(
                    lambda tx: self._require_credential(
                        tx,
                        household_id=binding.household_id,
                        subject_id=request.subject_id,
                        factor=factor,
                        required_capability=_required_capability(binding.action_name),
                    )
                )
                credential_id = credential.credential_id
            await uow.run_sync(
                lambda tx: self._insert_challenge(
                    tx,
                    challenge_id=challenge_id,
                    household_id=binding.household_id,
                    subject_id=request.subject_id,
                    credential_id=credential_id,
                    binding_json=binding_json,
                    binding_hmac=binding_hmac,
                    requested_assurance=request.requested_assurance,
                    factor=factor,
                    now=now,
                    expires_at=expires_at,
                )
            )
            await uow.commit()
        return AuthenticationChallenge(
            challenge_id=challenge_id,
            subject_id=request.subject_id,
            binding=binding,
            factor=factor,
            expires_at=expires_at,
        )

    async def verify(self, response: AuthenticationResponse) -> AuthGrant:
        now = self._clock.now()
        async with self._uow_factory() as uow:
            grant = await self._verify_in_uow(uow, response, now)
            await uow.commit()
        return grant

    async def consume(self, grant_id: UUID, binding: ActionBinding) -> AuthContext:
        async with self._uow_factory() as uow:
            context = await self.consume_in_uow(uow, grant_id, binding)
            await uow.commit()
        return context

    async def open_local_admin_session(
        self,
        grant_id: UUID,
        binding: ActionBinding,
        *,
        access_mode: str,
    ) -> AdminSessionPrincipal:
        if access_mode != "loopback":
            raise PermissionError("local_admin_access_mode_required")
        now = self._clock.now()
        async with self._uow_factory() as uow:
            context = await self.consume_in_uow(uow, grant_id, binding)
            if context.assurance_source != "passkey":
                raise PermissionError("local_admin_passkey_required")
            subject_id = context.subject_id
            if subject_id is None:
                raise PermissionError("local_admin_owner_required")
            authority = await uow.run_sync(
                lambda tx: _require_owner_session_authority(
                    tx,
                    household_id=binding.household_id,
                    subject_id=subject_id,
                )
            )
            principal = AdminSessionPrincipal(
                admin_session_id=uuid4(),
                household_id=binding.household_id,
                subject_id=subject_id,
                owner_generation=authority.owner_generation,
                profile_version=authority.profile_version,
                session_version=1,
                access_mode="loopback",
                authenticated_at=now,
                idle_expires_at=now + timedelta(seconds=_ADMIN_IDLE_SECONDS),
                absolute_expires_at=now + timedelta(seconds=_ADMIN_ABSOLUTE_SECONDS),
            )
            await uow.run_sync(lambda tx: _insert_admin_session(tx, principal, grant_id))
            await uow.commit()
        return principal

    async def consume_in_uow(
        self,
        uow: IdentityUnitOfWork,
        grant_id: UUID,
        binding: object,
    ) -> AuthContext:
        supplied = _require_action_binding(binding)
        now = self._clock.now()
        grant = await uow.run_sync(lambda tx: _load_grant(tx, grant_id))
        if grant is None:
            raise PermissionError("auth_grant_required")
        if grant.consumed_at is not None:
            raise PermissionError("auth_grant_already_consumed")
        if grant.expires_at <= now:
            raise PermissionError("auth_grant_expired")
        try:
            self._bindings.require_exact(grant.binding, supplied)
        except PermissionError as exc:
            raise PermissionError("auth_grant_binding_mismatch") from exc
        changed = await uow.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    "UPDATE authentication_grants SET consumed_at=? "
                    "WHERE id=? AND consumed_at IS NULL",
                    (utc_storage(now), str(grant_id)),
                ).rowcount
            )
        )
        if changed != 1:
            raise PermissionError("auth_grant_already_consumed")
        return AuthContext(
            grant_id=grant_id,
            subject_id=grant.subject_id,
            binding=grant.binding,
            assurance=grant.assurance,
            assurance_source=grant.assurance_source,
            consumed_at=now,
        )

    async def _verify_in_uow(
        self,
        uow: IdentityUnitOfWork,
        response: AuthenticationResponse,
        now: datetime,
    ) -> AuthGrant:
        challenge = await uow.run_sync(
            lambda tx: self._require_open_challenge(tx, response.challenge_id, now)
        )
        credential_id = challenge.credential_id
        if credential_id is None:
            if challenge.factor != "confirmation" or response.response != "CONFIRM":
                await _deny_challenge(uow, challenge.challenge_id, now)
                raise PermissionError("authentication_response_invalid")
            assurance_source: _AssuranceSource = "explicit_confirmation"
        else:
            credential = await uow.run_sync(
                lambda tx: self._load_active_credential(tx, credential_id)
            )
            expected = self._credential_hmac(
                credential_id=credential.credential_id,
                household_id=credential.household_id,
                subject_id=credential.subject_id,
                factor=credential.factor,
                capability=credential.capability,
                secret=response.response,
            )
            if hmac.compare_digest(expected, credential.verifier_hmac):
                assurance_source = "passkey"
            else:
                await _deny_challenge(uow, challenge.challenge_id, now)
                raise PermissionError("authentication_response_invalid")
        if (
            challenge.requested_assurance is AssuranceLevel.PASSKEY_VERIFIED
            and assurance_source != "passkey"
        ):
            await uow.run_sync(
                lambda tx: tx.exec_driver_sql(
                    "UPDATE authentication_challenges SET state='denied',verified_at=? WHERE id=?",
                    (utc_storage(now), str(challenge.challenge_id)),
                )
            )
            raise PermissionError("authentication_response_invalid")
        grant_id = uuid4()
        grant = AuthGrant(
            grant_id=grant_id,
            subject_id=challenge.subject_id,
            binding=challenge.binding,
            assurance=challenge.requested_assurance,
            assurance_source=assurance_source,
            issued_at=now,
            expires_at=now + timedelta(seconds=_GRANT_SECONDS),
        )
        await uow.run_sync(
            lambda tx: self._insert_grant(tx, challenge=challenge, grant=grant, now=now)
        )
        return grant

    def _insert_credential(
        self,
        tx: UnitOfWorkProtocol,
        *,
        credential_id: UUID,
        household_id: UUID,
        subject_id: UUID,
        factor: LocalCredentialFactor,
        capability: LocalCredentialCapability,
        verifier_hmac: bytes,
        now: datetime,
    ) -> None:
        profile = (
            tx.exec_driver_sql(
                "SELECT profile_class,active,revoked_at,authority_generation "
                "FROM subjects WHERE id=? AND household_id=?",
                (str(subject_id), str(household_id)),
            )
            .mappings()
            .one_or_none()
        )
        if profile is None or int(str(profile["active"])) != 1 or profile["revoked_at"] is not None:
            raise PermissionError("active_local_auth_subject_required")
        if str(profile["profile_class"]) not in {"owner", "adult"}:
            raise PermissionError("adult_local_auth_subject_required")
        tx.exec_driver_sql(
            "INSERT INTO auth_credentials "
            "(id,household_id,subject_id,factor,capability,verifier_key_id,verifier_hmac,"
            "active,authority_generation,version,created_at,revoked_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,NULL)",
            (
                str(credential_id),
                str(household_id),
                str(subject_id),
                factor,
                capability,
                self._secret_key_id,
                verifier_hmac,
                1,
                int(str(profile["authority_generation"])),
                1,
                utc_storage(now),
            ),
        )

    def _require_credential(
        self,
        tx: UnitOfWorkProtocol,
        *,
        household_id: UUID,
        subject_id: UUID,
        factor: str,
        required_capability: LocalCredentialCapability,
    ) -> _CredentialState:
        row = (
            tx.exec_driver_sql(
                "SELECT c.id,c.household_id,c.subject_id,c.factor,c.capability,c.verifier_key_id,"
                "c.verifier_hmac,c.active,c.authority_generation "
                "FROM auth_credentials c "
                "JOIN subjects s ON s.id=c.subject_id AND s.household_id=c.household_id "
                "WHERE c.household_id=? AND c.subject_id=? AND c.factor=? AND c.active=1 "
                "AND s.active=1 AND s.revoked_at IS NULL "
                "ORDER BY c.version DESC LIMIT 1",
                (str(household_id), str(subject_id), factor),
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            raise PermissionError("local_credential_required")
        credential = _credential_from_row(cast(Mapping[str, Any], row))
        if credential.capability not in {required_capability, "owner_admin"}:
            raise PermissionError("local_credential_capability_mismatch")
        return credential

    def _insert_challenge(
        self,
        tx: UnitOfWorkProtocol,
        *,
        challenge_id: UUID,
        household_id: UUID,
        subject_id: UUID,
        credential_id: UUID | None,
        binding_json: bytes,
        binding_hmac: bytes,
        requested_assurance: AssuranceLevel,
        factor: _ChallengeFactor,
        now: datetime,
        expires_at: datetime,
    ) -> None:
        tx.exec_driver_sql(
            "INSERT INTO authentication_challenges "
            "(id,household_id,subject_id,credential_id,binding_json,binding_hmac_key_id,"
            "binding_hmac,requested_assurance,factor,state,issued_at,expires_at,verified_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,'open',?,?,NULL)",
            (
                str(challenge_id),
                str(household_id),
                str(subject_id),
                None if credential_id is None else str(credential_id),
                binding_json,
                self._binding_key_id,
                binding_hmac,
                requested_assurance.value,
                factor,
                utc_storage(now),
                utc_storage(expires_at),
            ),
        )

    def _require_open_challenge(
        self,
        tx: UnitOfWorkProtocol,
        challenge_id: UUID,
        now: datetime,
    ) -> _ChallengeState:
        row = (
            tx.exec_driver_sql(
                "SELECT id,household_id,subject_id,credential_id,binding_json,binding_hmac_key_id,"
                "binding_hmac,requested_assurance,factor,state,issued_at,expires_at,verified_at "
                "FROM authentication_challenges WHERE id=?",
                (str(challenge_id),),
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            raise PermissionError("authentication_challenge_required")
        challenge = _challenge_from_row(cast(Mapping[str, Any], row))
        if challenge.state == "verified":
            existing = (
                tx.exec_driver_sql(
                    "SELECT id,challenge_id,household_id,subject_id,binding_json,"
                    "binding_hmac_key_id,"
                    "binding_hmac,assurance,assurance_source,issued_at,expires_at,consumed_at "
                    "FROM authentication_grants WHERE challenge_id=?",
                    (str(challenge_id),),
                )
                .mappings()
                .one_or_none()
            )
            if existing is not None and existing["consumed_at"] is None:
                expires_at = parse_utc_storage(str(existing["expires_at"]))
                if expires_at > now:
                    raise PermissionError("authentication_challenge_already_verified")
        if challenge.state != "open":
            raise PermissionError("authentication_challenge_not_open")
        if challenge.expires_at <= now:
            tx.exec_driver_sql(
                "UPDATE authentication_challenges SET state='expired',verified_at=? WHERE id=?",
                (utc_storage(now), str(challenge_id)),
            )
            raise PermissionError("authentication_challenge_expired")
        return challenge

    def _load_active_credential(
        self,
        tx: UnitOfWorkProtocol,
        credential_id: UUID,
    ) -> _CredentialState:
        row = (
            tx.exec_driver_sql(
                "SELECT id,household_id,subject_id,factor,capability,verifier_key_id,"
                "verifier_hmac,active,authority_generation "
                "FROM auth_credentials WHERE id=? AND active=1",
                (str(credential_id),),
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            raise PermissionError("local_credential_required")
        return _credential_from_row(cast(Mapping[str, Any], row))

    def _insert_grant(
        self,
        tx: UnitOfWorkProtocol,
        *,
        challenge: _ChallengeState,
        grant: AuthGrant,
        now: datetime,
    ) -> None:
        tx.exec_driver_sql(
            "UPDATE authentication_challenges SET state='verified',verified_at=? "
            "WHERE id=? AND state='open'",
            (utc_storage(now), str(challenge.challenge_id)),
        )
        tx.exec_driver_sql(
            "INSERT INTO authentication_grants "
            "(id,challenge_id,household_id,subject_id,binding_json,binding_hmac_key_id,"
            "binding_hmac,assurance,assurance_source,issued_at,expires_at,consumed_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,NULL)",
            (
                str(grant.grant_id),
                str(challenge.challenge_id),
                str(challenge.household_id),
                str(challenge.subject_id),
                canonical_bytes(challenge.binding),
                challenge.binding_hmac_key_id,
                challenge.binding_hmac,
                grant.assurance.value,
                grant.assurance_source,
                utc_storage(grant.issued_at),
                utc_storage(grant.expires_at),
            ),
        )

    def _credential_hmac(
        self,
        *,
        credential_id: UUID,
        household_id: UUID,
        subject_id: UUID,
        factor: LocalCredentialFactor,
        capability: LocalCredentialCapability,
        secret: str,
    ) -> bytes:
        body = rfc8785.dumps(
            cast(
                Rfc8785Value,
                {
                    "capability": capability,
                    "credential_id": str(credential_id),
                    "factor": factor,
                    "household_id": str(household_id),
                    "secret": secret,
                    "subject_id": str(subject_id),
                },
            )
        )
        return hmac.new(self._secret_root, b"auth.credential\0" + body, "sha256").digest()

    def _binding_hmac(self, binding: ActionBinding) -> bytes:
        return hmac.new(
            self._binding_root,
            b"auth.binding\0" + canonical_bytes(binding),
            "sha256",
        ).digest()


def _require_hmac_root(value: object, label: str) -> bytes:
    if type(value) is not bytes or len(value) != 32:
        raise ValueError(f"{label} root must be 32 bytes")
    return value


def _require_key_id(value: object, label: str) -> str:
    if type(value) is not str or not 1 <= len(value) <= 128:
        raise ValueError(f"{label} key id required")
    return value


def _require_local_secret(value: object) -> str:
    if type(value) is not str:
        raise ValueError("local auth secret must be text")
    encoded = value.encode("utf-8")
    if not 8 <= len(encoded) <= _MAX_SECRET_BYTES or value != value.strip():
        raise ValueError("local auth secret must be bounded canonical text")
    return value


def _uuid(value: object, reason: str) -> UUID:
    if type(value) is not str or len(value) != 36:
        raise ValueError(reason)
    try:
        return UUID(value)
    except ValueError:
        raise ValueError(reason) from None


def _binding_from_blob(value: object) -> ActionBinding:
    if isinstance(value, memoryview):
        raw = value.tobytes()
    elif isinstance(value, bytes):
        raw = value
    else:
        raise ValueError("auth binding corrupt")
    return parse_contract_json(ActionBinding, raw, max_bytes=8192, require_canonical=True)


def _require_action_binding(value: object) -> ActionBinding:
    if type(value) is not ActionBinding:
        raise TypeError("action binding required")
    return value


def _credential_from_row(row: Mapping[str, Any]) -> _CredentialState:
    hmac_value = row["verifier_hmac"]
    if isinstance(hmac_value, memoryview):
        verifier_hmac = hmac_value.tobytes()
    elif isinstance(hmac_value, bytes):
        verifier_hmac = hmac_value
    else:
        raise ValueError("auth credential verifier corrupt")
    if len(verifier_hmac) != 32:
        raise ValueError("auth credential verifier corrupt")
    return _CredentialState(
        credential_id=_uuid(row["id"], "auth credential id corrupt"),
        household_id=_uuid(row["household_id"], "auth credential household corrupt"),
        subject_id=_uuid(row["subject_id"], "auth credential subject corrupt"),
        factor=cast(LocalCredentialFactor, str(row["factor"])),
        capability=cast(LocalCredentialCapability, str(row["capability"])),
        verifier_key_id=str(row["verifier_key_id"]),
        verifier_hmac=verifier_hmac,
        active=int(str(row["active"])) == 1,
        authority_generation=int(str(row["authority_generation"])),
    )


def _challenge_from_row(row: Mapping[str, Any]) -> _ChallengeState:
    hmac_value = row["binding_hmac"]
    if isinstance(hmac_value, memoryview):
        binding_hmac = hmac_value.tobytes()
    elif isinstance(hmac_value, bytes):
        binding_hmac = hmac_value
    else:
        raise ValueError("auth challenge hmac corrupt")
    if len(binding_hmac) != 32:
        raise ValueError("auth challenge hmac corrupt")
    return _ChallengeState(
        challenge_id=_uuid(row["id"], "auth challenge id corrupt"),
        household_id=_uuid(row["household_id"], "auth challenge household corrupt"),
        subject_id=_uuid(row["subject_id"], "auth challenge subject corrupt"),
        credential_id=(
            None
            if row["credential_id"] is None
            else _uuid(row["credential_id"], "auth challenge credential corrupt")
        ),
        binding=_binding_from_blob(row["binding_json"]),
        binding_hmac_key_id=str(row["binding_hmac_key_id"]),
        binding_hmac=binding_hmac,
        requested_assurance=AssuranceLevel(str(row["requested_assurance"])),
        factor=cast(_ChallengeFactor, str(row["factor"])),
        state=str(row["state"]),
        issued_at=parse_utc_storage(str(row["issued_at"])),
        expires_at=parse_utc_storage(str(row["expires_at"])),
        verified_at=(
            None if row["verified_at"] is None else parse_utc_storage(str(row["verified_at"]))
        ),
    )


def _load_grant(tx: UnitOfWorkProtocol, grant_id: UUID) -> _GrantState | None:
    row = (
        tx.exec_driver_sql(
            "SELECT id,subject_id,binding_json,assurance,assurance_source,expires_at,consumed_at "
            "FROM authentication_grants WHERE id=?",
            (str(grant_id),),
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        return None
    return _GrantState(
        grant_id=_uuid(row["id"], "auth grant id corrupt"),
        subject_id=_uuid(row["subject_id"], "auth grant subject corrupt"),
        binding=_binding_from_blob(row["binding_json"]),
        assurance=AssuranceLevel(str(row["assurance"])),
        assurance_source=cast(_AssuranceSource, str(row["assurance_source"])),
        expires_at=parse_utc_storage(str(row["expires_at"])),
        consumed_at=(
            None if row["consumed_at"] is None else parse_utc_storage(str(row["consumed_at"]))
        ),
    )


def _require_owner_session_authority(
    tx: UnitOfWorkProtocol,
    *,
    household_id: UUID,
    subject_id: UUID,
) -> _OwnerSessionAuthority:
    row = (
        tx.exec_driver_sql(
            "SELECT s.version,o.owner_generation "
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
    if row is None:
        raise PermissionError("local_admin_owner_required")
    return _OwnerSessionAuthority(
        owner_generation=int(str(row["owner_generation"])),
        profile_version=int(str(row["version"])),
    )


def _require_active_auth_subject(
    tx: UnitOfWorkProtocol,
    *,
    household_id: UUID,
    subject_id: UUID,
) -> None:
    row = (
        tx.exec_driver_sql(
            "SELECT profile_class,active,revoked_at FROM subjects WHERE household_id=? AND id=?",
            (str(household_id), str(subject_id)),
        )
        .mappings()
        .one_or_none()
    )
    if row is None or int(str(row["active"])) != 1 or row["revoked_at"] is not None:
        raise PermissionError("active_local_auth_subject_required")
    if str(row["profile_class"]) not in {"owner", "adult"}:
        raise PermissionError("adult_local_auth_subject_required")


async def _deny_challenge(
    uow: IdentityUnitOfWork,
    challenge_id: UUID,
    now: datetime,
) -> None:
    await uow.run_sync(
        lambda tx: tx.exec_driver_sql(
            "UPDATE authentication_challenges SET state='denied',verified_at=? "
            "WHERE id=? AND state='open'",
            (utc_storage(now), str(challenge_id)),
        )
    )


def _revoke_local_auth_authorities(
    tx: UnitOfWorkProtocol,
    *,
    household_id: UUID,
    subject_id: UUID,
    now: datetime,
) -> None:
    stored_now = utc_storage(now)
    tx.exec_driver_sql(
        "UPDATE auth_credentials SET active=0,revoked_at=? "
        "WHERE household_id=? AND subject_id=? AND revoked_at IS NULL",
        (stored_now, str(household_id), str(subject_id)),
    )
    tx.exec_driver_sql(
        "UPDATE authentication_challenges SET state='expired',verified_at=? "
        "WHERE household_id=? AND subject_id=? AND state='open'",
        (stored_now, str(household_id), str(subject_id)),
    )
    tx.exec_driver_sql(
        "UPDATE authentication_grants SET consumed_at=? "
        "WHERE household_id=? AND subject_id=? AND consumed_at IS NULL",
        (stored_now, str(household_id), str(subject_id)),
    )
    tx.exec_driver_sql(
        "UPDATE admin_sessions SET revoked_at=? "
        "WHERE household_id=? AND subject_id=? AND revoked_at IS NULL",
        (stored_now, str(household_id), str(subject_id)),
    )


def _insert_admin_session(
    tx: UnitOfWorkProtocol,
    principal: AdminSessionPrincipal,
    grant_id: UUID,
) -> None:
    tx.exec_driver_sql(
        "INSERT INTO admin_sessions "
        "(id,household_id,subject_id,auth_grant_id,owner_generation,profile_version,"
        "session_version,access_mode,authenticated_at,idle_expires_at,absolute_expires_at,"
        "revoked_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,NULL)",
        (
            str(principal.admin_session_id),
            str(principal.household_id),
            str(principal.subject_id),
            str(grant_id),
            principal.owner_generation,
            principal.profile_version,
            principal.session_version,
            principal.access_mode,
            utc_storage(principal.authenticated_at),
            utc_storage(principal.idle_expires_at),
            utc_storage(principal.absolute_expires_at),
        ),
    )


def _required_capability(action_name: str) -> LocalCredentialCapability:
    if action_name in {"consent.grant", "consent.revoke"}:
        return "adult_self_consent"
    if action_name == "profile.edit":
        return "profile_persona"
    return "owner_admin"
