from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import secrets
import threading
from collections.abc import Callable, Mapping
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import partial
from typing import TYPE_CHECKING, Any, Literal, Protocol, TypeVar, cast
from uuid import UUID, uuid4

import rfc8785
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
from rfc8785._impl import _Value as Rfc8785Value
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes, parse_contract_json
from tuntun_contracts.policy import (
    AdminSessionPrincipal,
    AssuranceLevel,
    AuthContext,
    AuthenticationChallenge,
    AuthenticationRequest,
    AuthenticationResponse,
    AuthGrant,
)
from tuntun_core.services.actions.parameter_binding import (
    ActionBindingVerifier,
    ActionParameterBindingVerifier,
    access_change_parameters,
)
from tuntun_core.services.auth.persistence import retirement_time_from_row
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.identity_uow import (
    IdentityUnitOfWork,
    IdentityUnitOfWorkFactory,
)
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

if TYPE_CHECKING:
    from tuntun_core.services.actions.approval_history import ActionApprovalClosurePort

LocalCredentialFactor = Literal["pin", "passkey", "recovery"]
LocalCredentialCapability = Literal["owner_admin", "adult_self_consent", "profile_persona"]
_ChallengeFactor = Literal["confirmation", "pin", "passkey"]
_AssuranceSource = Literal["explicit_confirmation", "pin", "passkey", "recovery"]
_CHALLENGE_SECONDS = 120
_GRANT_SECONDS = 120
_ADMIN_IDLE_SECONDS = 15 * 60
_ADMIN_ABSOLUTE_SECONDS = 8 * 60 * 60
_MAX_SECRET_BYTES = 1024
_PASSKEY_MIN_SECRET_BYTES = 32
_PASSKEY_MIN_DISTINCT_BYTES = 12
_HMAC_VERIFIER_SCHEME = "hmac-sha256"
_LEGACY_HUMAN_KDF_SCHEME = "scrypt-sha256-v1"
_ARGON2ID_SCHEME_PREFIX = "argon2id-v1$"
_ARGON2ID_MEMORY_COST = 64 * 1024
_ARGON2ID_MIN_MEMORY_COST = 32 * 1024
_ARGON2ID_MAX_MEMORY_COST = _ARGON2ID_MEMORY_COST
_ARGON2ID_ITERATIONS = 3
_ARGON2ID_MIN_ITERATIONS = 2
_ARGON2ID_MAX_ITERATIONS = _ARGON2ID_ITERATIONS
_ARGON2ID_LANES = 1
_ARGON2ID_ALLOWED_MEMORY_COSTS = frozenset({_ARGON2ID_MIN_MEMORY_COST, _ARGON2ID_MEMORY_COST})
_ARGON2ID_ALLOWED_ITERATIONS = frozenset({_ARGON2ID_MIN_ITERATIONS, _ARGON2ID_ITERATIONS})
_HUMAN_KDF_SCHEME = (
    f"{_ARGON2ID_SCHEME_PREFIX}m={_ARGON2ID_MEMORY_COST},"
    f"t={_ARGON2ID_ITERATIONS},p={_ARGON2ID_LANES}"
)
_ARGON2ID_MAX_SCHEME_CHARS = 64
_ARGON2ID_MAX_CONCURRENT_VERIFICATIONS = 2
_ARGON2ID_EXECUTOR = ThreadPoolExecutor(
    max_workers=_ARGON2ID_MAX_CONCURRENT_VERIFICATIONS,
    thread_name_prefix="tuntun-auth-kdf",
)
_ARGON2ID_CAPACITY_REASON = "local_credential_verifier_capacity"
_HUMAN_KDF_SALT_BYTES = 16
_HUMAN_KDF_N = 2**14
_HUMAN_KDF_R = 8
_HUMAN_KDF_P = 1
_HUMAN_KDF_DKLEN = 32
_HUMAN_KDF_MAXMEM = 64 * 1024 * 1024
_BACKOFF_AFTER_FAILURES = 3
_MAX_FAILED_ATTEMPTS = 20
_MAX_BACKOFF_SECONDS = 60
_LOCAL_ADMIN_ACCESS_VERSION = 1
_RECOVERY_CODE_COUNT = 10
_T = TypeVar("_T")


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
    verifier_scheme: str
    verifier_salt: bytes
    verifier_hmac: bytes
    active: bool
    authority_generation: int
    failed_attempts: int
    throttle_until: datetime | None


@dataclass(frozen=True, slots=True)
class _GrantState:
    grant_id: UUID
    household_id: UUID
    subject_id: UUID
    subject_authority_generation: int
    binding: ActionBinding
    binding_hmac_key_id: str
    binding_hmac: bytes
    assurance: AssuranceLevel
    assurance_source: _AssuranceSource
    recovery_owner_generation: int | None
    recovery_profile_version: int | None
    recovery_subject_authority_generation: int | None
    issued_at: datetime
    expires_at: datetime
    consumed_at: datetime | None
    revoked_at: datetime | None


@dataclass(frozen=True, slots=True)
class _CredentialVerifier:
    scheme: str
    salt: bytes
    digest: bytes


@dataclass(frozen=True, slots=True)
class _Argon2idParameters:
    memory_cost: int
    iterations: int
    lanes: int


@dataclass(frozen=True, slots=True)
class _CredentialVerification:
    verified: bool
    replacement: _CredentialVerifier | None


@dataclass(frozen=True, slots=True)
class _VerificationSnapshot:
    challenge: _ChallengeState
    credential: _CredentialState | None


_ARGON2ID_ADMISSION_LOCK = threading.Lock()
_ARGON2ID_ACTIVE_JOBS = 0


@dataclass(frozen=True, slots=True)
class _PreparedLocalCredential:
    credential_id: UUID
    household_id: UUID
    subject_id: UUID
    factor: LocalCredentialFactor
    capability: LocalCredentialCapability
    verifier: _CredentialVerifier


@dataclass(frozen=True, slots=True)
class _OwnerSessionAuthority:
    owner_generation: int
    profile_version: int


class ActionAuthoritySubjectRevocationHandler:
    family = "action_authorities"

    def __init__(self, *, closures: ActionApprovalClosurePort) -> None:
        self._closures = closures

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
        if type(household_id) is not UUID or type(subject_id) is not UUID:
            raise TypeError("exact action authority revocation identifiers required")
        if type(through_generation) is not int:
            raise TypeError("exact action authority revocation generation required")
        if through_generation < 1:
            raise ValueError("positive action authority revocation generation required")
        if type(now) is not datetime:
            raise TypeError("exact action authority revocation time required")
        if now.tzinfo is None or now.utcoffset() != timedelta(0):
            raise ValueError("UTC action authority revocation time required")
        del reason

        def revoke_and_close(tx: UnitOfWorkProtocol) -> None:
            _revoke_local_auth_authorities(
                tx,
                household_id=household_id,
                subject_id=subject_id,
                now=now,
            )
            self._closures.close_pending_actor_requests_in_tx(
                tx,
                household_id=household_id,
                actor_subject_id=subject_id,
                through_generation=through_generation,
                closed_at=now,
            )

        await uow.run_sync(revoke_and_close)


async def _acquire_argon2id_admission() -> None:
    global _ARGON2ID_ACTIVE_JOBS
    with _ARGON2ID_ADMISSION_LOCK:
        if _ARGON2ID_ACTIVE_JOBS < _ARGON2ID_MAX_CONCURRENT_VERIFICATIONS:
            _ARGON2ID_ACTIVE_JOBS += 1
            return
    raise PermissionError(_ARGON2ID_CAPACITY_REASON)


def _release_argon2id_admission() -> None:
    global _ARGON2ID_ACTIVE_JOBS
    with _ARGON2ID_ADMISSION_LOCK:
        if _ARGON2ID_ACTIVE_JOBS <= 0:
            raise RuntimeError("argon2id admission released without acquisition")
        _ARGON2ID_ACTIVE_JOBS -= 1


class LocalAuthenticationService:
    """Local-only auth for exact prepared actions.

    This is intentionally not WebAuthn, LAN auth, or account auth. It provides
    a durable, local SQLCipher-backed substrate: bounded local secret material
    is compared only through verifier digests, challenges bind exact canonical
    `ActionBinding` bytes with stored HMAC integrity, and grants are consumed
    at most once inside the caller's mutation transaction.
    """

    def __init__(
        self,
        uow_factory: IdentityUnitOfWorkFactory,
        clock: ClockPort,
        binding_verifier: ActionBindingVerifier,
        parameter_verifier: ActionParameterBindingVerifier,
        *,
        secret_root: bytes,
        secret_key_id: str,
        binding_root: bytes,
        binding_key_id: str,
    ) -> None:
        self._uow_factory = uow_factory
        self._clock = clock
        self._bindings = binding_verifier
        self._parameters = parameter_verifier
        self._secret_root = _require_hmac_root(secret_root, "auth secret")
        self._secret_key_id = _require_key_id(secret_key_id, "auth secret")
        self._binding_root = _require_hmac_root(binding_root, "auth binding")
        self._binding_key_id = _require_key_id(binding_key_id, "auth binding")

    def require_uow_factory(self, factory: object) -> None:
        if factory is not self._uow_factory:
            raise TypeError("owner_lockout_authentication_factory_mismatch")

    async def _provision_bootstrap_credential(
        self,
        *,
        household_id: UUID,
        subject_id: UUID,
        factor: LocalCredentialFactor,
        capability: LocalCredentialCapability,
        secret: str,
    ) -> UUID:
        credential_id = uuid4()
        now = self._clock.now()
        verifier_factory = partial(
            self._credential_verifier,
            credential_id=credential_id,
            household_id=household_id,
            subject_id=subject_id,
            factor=factor,
            capability=capability,
            secret=secret,
        )
        # Bootstrap is an offline/test-only seeding surface, but human-secret
        # KDFs still use the process-global admission gate so event loops are
        # not blocked by PIN/recovery Argon2id preparation.
        verifier = (
            await self._run_bounded_human_kdf(verifier_factory)
            if factor in {"pin", "recovery"}
            else verifier_factory()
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
                    verifier=verifier,
                    now=now,
                )
            )
            await uow.commit()
        return credential_id

    async def start(self, request: AuthenticationRequest) -> AuthenticationChallenge:
        if request.requested_assurance not in {
            AssuranceLevel.CONFIRMED,
            AssuranceLevel.PIN_VERIFIED,
            AssuranceLevel.PASSKEY_VERIFIED,
        }:
            if request.requested_assurance is AssuranceLevel.RECOVERY_VERIFIED:
                raise PermissionError("recovery_separate_ceremony_required")
            raise PermissionError("local_auth_assurance_not_supported")
        binding = request.binding
        if binding.subject_id != request.subject_id:
            raise PermissionError("authentication_subject_binding_mismatch")
        factor: _ChallengeFactor
        if request.requested_assurance is AssuranceLevel.CONFIRMED:
            factor = "confirmation"
        elif request.requested_assurance is AssuranceLevel.PIN_VERIFIED:
            factor = "pin"
        else:
            factor = "passkey"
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
                        now=now,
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
        snapshot_now = self._clock.now()
        snapshot = await self._verification_snapshot(response, snapshot_now)
        verification = await self._verification_outside_transaction(snapshot, response)
        async with self._uow_factory() as uow:
            final_now = self._clock.now()
            try:
                grant = await self._verify_snapshot_in_uow(
                    uow,
                    response,
                    final_now,
                    snapshot=snapshot,
                    verification=verification,
                )
            except PermissionError:
                await uow.commit()
                raise
            await uow.commit()
        return grant

    async def verify_owner_pin(
        self,
        response: AuthenticationResponse,
        principal: AdminSessionPrincipal,
    ) -> AuthGrant:
        if type(response) is not AuthenticationResponse:
            raise TypeError("authentication response must be exact")
        if type(principal) is not AdminSessionPrincipal:
            raise TypeError("owner principal must be exact")
        preflight_now = self._clock.now()
        async with self._uow_factory() as preflight:
            await preflight.admin_sessions.require_principal_in_uow(principal, preflight_now)
            await preflight.run_sync(lambda tx: _require_exact_owner_principal(tx, principal))
            await preflight.rollback()
        snapshot = await self._verification_snapshot(response, preflight_now)
        verification = await self._verification_outside_transaction(snapshot, response)
        async with self._uow_factory() as uow:
            final_now = self._clock.now()
            await uow.admin_sessions.require_principal_in_uow(principal, final_now)
            try:
                grant = await self._verify_snapshot_in_uow(
                    uow,
                    response,
                    final_now,
                    snapshot=snapshot,
                    verification=verification,
                )
            except PermissionError:
                await uow.commit()
                raise
            if (
                grant.assurance is not AssuranceLevel.PIN_VERIFIED
                or grant.assurance_source != "pin"
            ):
                raise PermissionError("owner_pin_assurance_required")
            await uow.run_sync(lambda tx: _require_exact_owner_principal(tx, principal))
            await uow.commit()
        return grant

    async def verify_owner_prepared_action(
        self,
        response: AuthenticationResponse,
        principal: AdminSessionPrincipal,
        prepared_mutation_id: UUID,
        idempotency_key: UUID,
    ) -> AuthGrant:
        if type(response) is not AuthenticationResponse:
            raise TypeError("authentication response must be exact")
        if type(principal) is not AdminSessionPrincipal:
            raise TypeError("owner principal must be exact")
        if type(prepared_mutation_id) is not UUID or type(idempotency_key) is not UUID:
            raise TypeError("prepared mutation scope must use exact UUIDs")
        snapshot = await self._verification_snapshot(response, self._clock.now())
        async with self._uow_factory() as preflight:
            await self._require_owner_prepared_action_in_uow(
                preflight,
                principal,
                prepared_mutation_id,
                idempotency_key,
                snapshot.challenge,
                self._clock.now(),
            )
            await preflight.rollback()
        verification = await self._verification_outside_transaction(snapshot, response)
        async with self._uow_factory() as uow:
            final_now = self._clock.now()
            await self._require_owner_prepared_action_in_uow(
                uow,
                principal,
                prepared_mutation_id,
                idempotency_key,
                snapshot.challenge,
                final_now,
            )
            try:
                grant = await self._verify_snapshot_in_uow(
                    uow,
                    response,
                    final_now,
                    snapshot=snapshot,
                    verification=verification,
                )
            except PermissionError:
                await uow.commit()
                raise
            await uow.commit()
        return grant

    async def _require_owner_prepared_action_in_uow(
        self,
        uow: IdentityUnitOfWork,
        principal: AdminSessionPrincipal,
        prepared_mutation_id: UUID,
        idempotency_key: UUID,
        challenge: _ChallengeState,
        now: datetime,
    ) -> None:
        await uow.admin_sessions.require_principal_in_uow(principal, now)
        await uow.run_sync(lambda tx: _require_exact_owner_principal(tx, principal))
        try:
            prepared = await uow.prepared_mutations.require_for_session(
                prepared_mutation_id,
                principal.admin_session_id,
                idempotency_key,
                now=now,
            )
        except KeyError as error:
            raise PermissionError("prepared_mutation_required") from error
        if prepared.state != "open":
            raise PermissionError("prepared_mutation_required")
        binding = challenge.binding
        if (
            prepared.proposal_id != binding.proposal_id
            or prepared.owner_generation != principal.owner_generation
            or prepared.profile_version != principal.profile_version
            or prepared.session_version != principal.session_version
            or prepared.access_mode != principal.access_mode
            or prepared.lan_origin_generation is not None
            or challenge.factor not in {"confirmation", "pin"}
            or challenge.subject_id != principal.subject_id
            or challenge.household_id != principal.household_id
            or binding.subject_id != principal.subject_id
            or binding.household_id != principal.household_id
            or binding.idempotency_key != idempotency_key
        ):
            raise PermissionError("prepared_mutation_scope_conflict")
        await uow.run_sync(lambda tx: _require_prepared_proposal_binding(tx, binding, principal))

    async def replace_owner_credentials(
        self,
        principal: AdminSessionPrincipal,
        grant_id: UUID,
        binding: ActionBinding,
        *,
        factor: Literal["pin", "recovery"],
        secrets_: tuple[str, ...],
    ) -> None:
        if type(principal) is not AdminSessionPrincipal:
            raise TypeError("owner principal must be exact")
        if type(grant_id) is not UUID:
            raise TypeError("auth grant id must be an exact UUID")
        binding = _require_action_binding(binding)
        if type(secrets_) is not tuple or any(type(secret) is not str for secret in secrets_):
            raise TypeError("local credential secrets must be an exact tuple of text")
        expected_count = 1 if factor == "pin" else _RECOVERY_CODE_COUNT
        if factor not in {"pin", "recovery"} or len(secrets_) != expected_count:
            raise ValueError("local credential rotation shape is invalid")
        if len(set(secrets_)) != len(secrets_):
            raise ValueError("local credential secrets must be unique")
        expected_action = (
            "credential.pin.change" if factor == "pin" else "credential.recovery.rotate"
        )
        _require_owner_credential_binding(binding, principal, expected_action)

        # Authenticate and authorize before paying the memory-hard KDF cost. This
        # transaction is deliberately rolled back; final consumption and rotation
        # are repeated atomically after verifier preparation.
        preflight_now = self._clock.now()
        async with self._uow_factory() as preflight:
            await preflight.admin_sessions.require_principal_in_uow(principal, preflight_now)
            context = await self.consume_in_uow(preflight, grant_id, binding)
            _require_owner_rotation_context(context, principal, expected_action)
            await preflight.run_sync(lambda tx: _require_exact_owner_principal(tx, principal))
            await preflight.rollback()

        prepared = await self._run_bounded_human_kdf(
            partial(
                self._prepare_local_credentials,
                principal.household_id,
                principal.subject_id,
                factor,
                secrets_,
            )
        )

        async with self._uow_factory() as uow:
            final_now = self._clock.now()
            await uow.admin_sessions.require_principal_in_uow(principal, final_now)
            context = await self.consume_in_uow(uow, grant_id, binding)
            _require_owner_rotation_context(context, principal, expected_action)
            await uow.run_sync(lambda tx: _require_exact_owner_principal(tx, principal))
            await uow.run_sync(
                lambda tx: self._replace_prepared_credentials(
                    tx,
                    prepared=prepared,
                    factor=factor,
                    now=final_now,
                )
            )
            await uow.commit()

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
        binding = _require_action_binding(binding)
        if (
            binding.action_name != "access.change"
            or binding.resource_type != "access"
            or binding.resource_id is not None
            or binding.subject_id is None
        ):
            raise PermissionError("local_admin_binding_required")
        try:
            self._parameters.require(
                binding,
                action_name="access.change",
                resource_type="access",
                resource_id=None,
                actor_id=binding.subject_id,
                parameters=access_change_parameters(access_mode, _LOCAL_ADMIN_ACCESS_VERSION),
            )
        except PermissionError as exc:
            raise PermissionError("local_admin_parameter_mismatch") from exc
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
        return await self._consume_in_uow_at(uow, grant_id, binding, now=self._clock.now())

    async def _consume_in_uow_at(
        self,
        uow: IdentityUnitOfWork,
        grant_id: UUID,
        binding: object,
        *,
        now: datetime,
    ) -> AuthContext:
        supplied = _require_action_binding(binding)
        grant = await uow.run_sync(lambda tx: self._load_grant(tx, grant_id))
        if grant is None:
            raise PermissionError("auth_grant_required")
        await uow.run_sync(lambda tx: _require_grant_subject_current(tx, grant))
        if grant.assurance is AssuranceLevel.RECOVERY_VERIFIED:
            await uow.run_sync(lambda tx: _require_recovery_grant_owner_current(tx, grant))
        if grant.consumed_at is not None:
            raise PermissionError("auth_grant_already_consumed")
        if now < grant.issued_at:
            raise PermissionError("auth_grant_not_yet_valid")
        if grant.expires_at <= now:
            raise PermissionError("auth_grant_expired")
        try:
            self._bindings.require_exact(grant.binding, supplied)
        except PermissionError as exc:
            raise PermissionError("auth_grant_binding_mismatch") from exc
        changed = await uow.run_sync(lambda tx: _consume_current_grant(tx, grant, now))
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

    async def require_consumed_context_in_uow(
        self,
        uow: IdentityUnitOfWork,
        grant_id: UUID,
        binding: object,
    ) -> AuthContext:
        if type(grant_id) is not UUID:
            raise TypeError("auth grant id must be an exact UUID")
        supplied = _require_action_binding(binding)
        grant = await uow.run_sync(lambda tx: self._load_grant(tx, grant_id))
        if grant is None:
            raise PermissionError("auth_grant_required")
        await uow.run_sync(lambda tx: _require_grant_subject_current(tx, grant))
        if grant.assurance is AssuranceLevel.RECOVERY_VERIFIED:
            await uow.run_sync(lambda tx: _require_recovery_grant_owner_current(tx, grant))
        if grant.consumed_at is None:
            raise PermissionError("auth_grant_not_consumed")
        try:
            self._bindings.require_exact(grant.binding, supplied)
        except PermissionError as exc:
            raise PermissionError("auth_grant_binding_mismatch") from exc
        return AuthContext(
            grant_id=grant.grant_id,
            subject_id=grant.subject_id,
            binding=grant.binding,
            assurance=grant.assurance,
            assurance_source=grant.assurance_source,
            consumed_at=grant.consumed_at,
        )

    async def require_consumed_self_delete_context_after_revocation_in_uow(
        self,
        uow: IdentityUnitOfWork,
        grant_id: UUID,
        binding: object,
    ) -> AuthContext:
        if type(grant_id) is not UUID:
            raise TypeError("auth grant id must be an exact UUID")
        supplied = _require_action_binding(binding)
        if not _is_self_profile_delete_binding(supplied):
            raise PermissionError("current_subject_authority_required")
        grant = await uow.run_sync(lambda tx: self._load_grant(tx, grant_id))
        if grant is None:
            raise PermissionError("auth_grant_required")
        if grant.assurance is AssuranceLevel.RECOVERY_VERIFIED:
            raise PermissionError("current_subject_authority_required")
        if grant.consumed_at is None:
            raise PermissionError("auth_grant_not_consumed")
        try:
            self._bindings.require_exact(grant.binding, supplied)
        except PermissionError as exc:
            raise PermissionError("auth_grant_binding_mismatch") from exc
        if grant.subject_id != supplied.subject_id or grant.household_id != supplied.household_id:
            raise PermissionError("current_subject_authority_required")
        await uow.run_sync(lambda tx: _require_revoked_self_delete_subject_generation(tx, grant))
        return AuthContext(
            grant_id=grant.grant_id,
            subject_id=grant.subject_id,
            binding=grant.binding,
            assurance=grant.assurance,
            assurance_source=grant.assurance_source,
            consumed_at=grant.consumed_at,
        )

    async def _verification_snapshot(
        self,
        response: AuthenticationResponse,
        now: datetime,
    ) -> _VerificationSnapshot:
        async with self._uow_factory() as uow:
            challenge = await uow.run_sync(
                lambda tx: self._require_open_challenge(tx, response.challenge_id, now)
            )
            expected_assurance = {
                "confirmation": AssuranceLevel.CONFIRMED,
                "pin": AssuranceLevel.PIN_VERIFIED,
                "passkey": AssuranceLevel.PASSKEY_VERIFIED,
            }[challenge.factor]
            if challenge.requested_assurance is not expected_assurance:
                raise PermissionError("authentication_factor_assurance_mismatch")
            credential: _CredentialState | None = None
            credential_id = challenge.credential_id
            if credential_id is not None:
                credential = await uow.run_sync(
                    lambda tx: self._load_active_credential(tx, credential_id)
                )
                _raise_if_throttled(credential, now)
            await uow.rollback()
        return _VerificationSnapshot(challenge=challenge, credential=credential)

    async def _verification_outside_transaction(
        self,
        snapshot: _VerificationSnapshot,
        response: AuthenticationResponse,
    ) -> _CredentialVerification | None:
        if snapshot.credential is None:
            return None
        if snapshot.credential.factor not in {"pin", "recovery"}:
            return self._verify_credential_response(snapshot.credential, response.response)
        return await self._run_bounded_human_kdf(
            partial(
                self._verify_credential_response,
                snapshot.credential,
                response.response,
            )
        )

    async def _run_bounded_human_kdf(
        self,
        operation: Callable[[], _T],
    ) -> _T:
        await _acquire_argon2id_admission()

        def release_slot(completed: Future[_T]) -> None:
            del completed
            _release_argon2id_admission()

        try:
            concurrent_future = _ARGON2ID_EXECUTOR.submit(operation)
        except BaseException:
            _release_argon2id_admission()
            raise
        concurrent_future.add_done_callback(release_slot)
        return await asyncio.shield(asyncio.wrap_future(concurrent_future))

    async def _verify_snapshot_in_uow(
        self,
        uow: IdentityUnitOfWork,
        response: AuthenticationResponse,
        now: datetime,
        *,
        snapshot: _VerificationSnapshot,
        verification: _CredentialVerification | None,
    ) -> AuthGrant:
        challenge = await uow.run_sync(
            lambda tx: self._require_open_challenge(tx, response.challenge_id, now)
        )
        if challenge != snapshot.challenge:
            raise PermissionError("authentication_challenge_changed")
        expected_assurance = {
            "confirmation": AssuranceLevel.CONFIRMED,
            "pin": AssuranceLevel.PIN_VERIFIED,
            "passkey": AssuranceLevel.PASSKEY_VERIFIED,
        }[challenge.factor]
        if challenge.requested_assurance is not expected_assurance:
            await _deny_challenge(uow, challenge.challenge_id, now)
            raise PermissionError("authentication_factor_assurance_mismatch")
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
            _raise_if_throttled(credential, now)
            if credential != snapshot.credential:
                raise PermissionError("local_credential_changed")
            if verification is None:
                raise PermissionError("authentication_response_invalid")
            if verification.verified:
                replacement = verification.replacement
                if replacement is not None:
                    await uow.run_sync(
                        lambda tx: _replace_credential_verifier(
                            tx,
                            credential_id=credential.credential_id,
                            verifier=replacement,
                        )
                    )
                await uow.run_sync(
                    lambda tx: _record_credential_success(
                        tx,
                        credential_id=credential.credential_id,
                    )
                )
                assurance_source = cast(_AssuranceSource, credential.factor)
            else:
                await _deny_challenge(uow, challenge.challenge_id, now)
                await uow.run_sync(
                    lambda tx: _record_credential_failure(
                        tx,
                        credential=credential,
                        now=now,
                    )
                )
                raise PermissionError("authentication_response_invalid")
        if assurance_source != challenge.factor and challenge.factor != "confirmation":
            await _deny_challenge(uow, challenge.challenge_id, now)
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
        verifier: _CredentialVerifier,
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
            "(id,household_id,subject_id,factor,capability,verifier_key_id,verifier_scheme,"
            "verifier_salt,verifier_hmac,active,authority_generation,version,created_at,"
            "revoked_at,failed_attempts,throttle_until,last_failed_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,NULL,0,NULL,NULL)",
            (
                str(credential_id),
                str(household_id),
                str(subject_id),
                factor,
                capability,
                self._secret_key_id,
                verifier.scheme,
                verifier.salt,
                verifier.digest,
                1,
                int(str(profile["authority_generation"])),
                1,
                utc_storage(now),
            ),
        )

    def _prepare_local_credentials(
        self,
        household_id: UUID,
        subject_id: UUID,
        factor: Literal["pin", "recovery"],
        secrets_: tuple[str, ...],
    ) -> tuple[_PreparedLocalCredential, ...]:
        prepared: list[_PreparedLocalCredential] = []
        for secret in secrets_:
            credential_id = uuid4()
            prepared.append(
                _PreparedLocalCredential(
                    credential_id=credential_id,
                    household_id=household_id,
                    subject_id=subject_id,
                    factor=factor,
                    capability="owner_admin",
                    verifier=self._credential_verifier(
                        credential_id=credential_id,
                        household_id=household_id,
                        subject_id=subject_id,
                        factor=factor,
                        capability="owner_admin",
                        secret=secret,
                    ),
                )
            )
        return tuple(prepared)

    def _replace_prepared_credentials(
        self,
        tx: UnitOfWorkProtocol,
        *,
        prepared: tuple[_PreparedLocalCredential, ...],
        factor: Literal["pin", "recovery"],
        now: datetime,
    ) -> None:
        if not prepared:
            raise ValueError("prepared local credentials required")
        first = prepared[0]
        if any(
            type(item) is not _PreparedLocalCredential
            or item.household_id != first.household_id
            or item.subject_id != first.subject_id
            or item.factor != factor
            or item.capability != "owner_admin"
            for item in prepared
        ):
            raise ValueError("prepared local credential scope mismatch")
        _require_active_auth_subject(
            tx,
            household_id=first.household_id,
            subject_id=first.subject_id,
        )
        current_version = tx.exec_driver_sql(
            "SELECT COALESCE(MAX(version),0) FROM auth_credentials "
            "WHERE household_id=? AND subject_id=? AND factor=?",
            (str(first.household_id), str(first.subject_id), factor),
        ).scalar_one()
        if type(current_version) is not int or current_version < 0:
            raise ValueError("local credential version state is invalid")
        tx.exec_driver_sql(
            "UPDATE auth_credentials SET active=0,revoked_at=? "
            "WHERE household_id=? AND subject_id=? AND factor=? "
            "AND active=1 AND revoked_at IS NULL",
            (utc_storage(now), str(first.household_id), str(first.subject_id), factor),
        )
        for offset, item in enumerate(prepared, start=1):
            inserted = tx.exec_driver_sql(
                "INSERT INTO auth_credentials "
                "(id,household_id,subject_id,factor,capability,verifier_key_id,verifier_scheme,"
                "verifier_salt,verifier_hmac,active,authority_generation,version,created_at,"
                "revoked_at,failed_attempts,throttle_until,last_failed_at) "
                "SELECT ?,?,?,?,?,?,?,?,?,1,authority_generation,?,?,NULL,0,NULL,NULL "
                "FROM subjects WHERE id=? AND household_id=? AND active=1 "
                "AND revoked_at IS NULL AND profile_class='owner'",
                (
                    str(item.credential_id),
                    str(item.household_id),
                    str(item.subject_id),
                    item.factor,
                    item.capability,
                    self._secret_key_id,
                    item.verifier.scheme,
                    item.verifier.salt,
                    item.verifier.digest,
                    current_version + offset,
                    utc_storage(now),
                    str(item.subject_id),
                    str(item.household_id),
                ),
            ).rowcount
            if inserted != 1:
                raise PermissionError("current_owner_authority_required")

    def _require_credential(
        self,
        tx: UnitOfWorkProtocol,
        *,
        household_id: UUID,
        subject_id: UUID,
        factor: str,
        required_capability: LocalCredentialCapability,
        now: datetime,
    ) -> _CredentialState:
        row = (
            tx.exec_driver_sql(
                "SELECT c.id,c.household_id,c.subject_id,c.factor,c.capability,c.verifier_key_id,"
                "c.verifier_scheme,c.verifier_salt,c.verifier_hmac,c.active,"
                "c.authority_generation,c.failed_attempts,c.throttle_until "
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
        _require_local_credential_current(tx, credential)
        if credential.capability not in {required_capability, "owner_admin"}:
            raise PermissionError("local_credential_capability_mismatch")
        _raise_if_throttled(credential, now)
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
        self._require_binding_integrity(
            challenge.binding,
            challenge.binding_hmac_key_id,
            challenge.binding_hmac,
        )
        if challenge.state == "verified":
            existing = (
                tx.exec_driver_sql(
                    "SELECT id,challenge_id,household_id,subject_id,binding_json,"
                    "binding_hmac_key_id,"
                    "binding_hmac,assurance,assurance_source,subject_authority_generation,"
                    "issued_at,expires_at,consumed_at,revoked_at "
                    "FROM authentication_grants WHERE challenge_id=?",
                    (str(challenge_id),),
                )
                .mappings()
                .one_or_none()
            )
            if existing is not None and existing["consumed_at"] is None:
                existing_grant = _grant_from_row(cast(Mapping[str, Any], existing))
                if existing_grant.assurance is AssuranceLevel.RECOVERY_VERIFIED:
                    self._require_recovery_grant_integrity(existing_grant)
                else:
                    self._require_binding_integrity(
                        existing_grant.binding,
                        existing_grant.binding_hmac_key_id,
                        existing_grant.binding_hmac,
                    )
                if existing_grant.expires_at > now:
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
                "verifier_scheme,verifier_salt,verifier_hmac,active,authority_generation,"
                "failed_attempts,throttle_until "
                "FROM auth_credentials WHERE id=? AND active=1",
                (str(credential_id),),
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            raise PermissionError("local_credential_required")
        credential = _credential_from_row(cast(Mapping[str, Any], row))
        _require_local_credential_current(tx, credential)
        return credential

    def _insert_grant(
        self,
        tx: UnitOfWorkProtocol,
        *,
        challenge: _ChallengeState,
        grant: AuthGrant,
        now: datetime,
    ) -> None:
        subject_authority_generation = _require_current_subject_authority_generation(
            tx,
            household_id=challenge.household_id,
            subject_id=challenge.subject_id,
        )
        changed = tx.exec_driver_sql(
            "UPDATE authentication_challenges SET state='verified',verified_at=? "
            "WHERE id=? AND state='open'",
            (utc_storage(now), str(challenge.challenge_id)),
        ).rowcount
        if changed != 1:
            raise PermissionError("authentication_challenge_not_open")
        tx.exec_driver_sql(
            "INSERT INTO authentication_grants "
            "(id,challenge_id,household_id,subject_id,binding_json,binding_hmac_key_id,"
            "binding_hmac,assurance,assurance_source,subject_authority_generation,"
            "issued_at,expires_at,consumed_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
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
                subject_authority_generation,
                utc_storage(grant.issued_at),
                utc_storage(grant.expires_at),
            ),
        )

    def _credential_verifier(
        self,
        *,
        credential_id: UUID,
        household_id: UUID,
        subject_id: UUID,
        factor: LocalCredentialFactor,
        capability: LocalCredentialCapability,
        secret: str,
    ) -> _CredentialVerifier:
        secret = _require_local_secret(secret, factor=factor)
        if factor in {"pin", "recovery"}:
            salt = secrets.token_bytes(_HUMAN_KDF_SALT_BYTES)
            parameters = _parse_argon2id_scheme(_HUMAN_KDF_SCHEME)
            return _CredentialVerifier(
                scheme=_HUMAN_KDF_SCHEME,
                salt=salt,
                digest=self._credential_argon2id(
                    credential_id=credential_id,
                    household_id=household_id,
                    subject_id=subject_id,
                    factor=factor,
                    capability=capability,
                    secret=secret,
                    salt=salt,
                    parameters=parameters,
                ),
            )
        return _CredentialVerifier(
            scheme=_HMAC_VERIFIER_SCHEME,
            salt=b"",
            digest=self._credential_hmac(
                credential_id=credential_id,
                household_id=household_id,
                subject_id=subject_id,
                factor=factor,
                capability=capability,
                secret=secret,
            ),
        )

    def _verify_credential_response(
        self,
        credential: _CredentialState,
        secret: str,
        *,
        prepare_replacement: bool = True,
    ) -> _CredentialVerification:
        if credential.verifier_key_id != self._secret_key_id:
            raise PermissionError("local_credential_key_mismatch")
        try:
            secret = _require_local_secret(secret, factor=credential.factor)
        except ValueError:
            return _CredentialVerification(False, None)
        if credential.verifier_scheme == _HMAC_VERIFIER_SCHEME:
            if credential.verifier_salt != b"":
                raise ValueError("auth credential verifier corrupt")
            expected = self._credential_hmac(
                credential_id=credential.credential_id,
                household_id=credential.household_id,
                subject_id=credential.subject_id,
                factor=credential.factor,
                capability=credential.capability,
                secret=secret,
            )
        elif credential.verifier_scheme == _LEGACY_HUMAN_KDF_SCHEME:
            if len(credential.verifier_salt) != _HUMAN_KDF_SALT_BYTES:
                raise ValueError("auth credential verifier corrupt")
            expected = self._credential_scrypt(
                credential_id=credential.credential_id,
                household_id=credential.household_id,
                subject_id=credential.subject_id,
                factor=credential.factor,
                capability=credential.capability,
                secret=secret,
                salt=credential.verifier_salt,
            )
        elif credential.verifier_scheme.startswith(_ARGON2ID_SCHEME_PREFIX):
            if len(credential.verifier_salt) != _HUMAN_KDF_SALT_BYTES:
                raise ValueError("auth credential verifier corrupt")
            expected = self._credential_argon2id(
                credential_id=credential.credential_id,
                household_id=credential.household_id,
                subject_id=credential.subject_id,
                factor=credential.factor,
                capability=credential.capability,
                secret=secret,
                salt=credential.verifier_salt,
                parameters=_parse_argon2id_scheme(credential.verifier_scheme),
            )
        else:
            raise ValueError("auth credential verifier corrupt")
        verified = hmac.compare_digest(expected, credential.verifier_hmac)
        replacement = None
        if (
            verified
            and prepare_replacement
            and credential.factor in {"pin", "recovery"}
            and credential.verifier_scheme != _HUMAN_KDF_SCHEME
        ):
            replacement = self._credential_verifier(
                credential_id=credential.credential_id,
                household_id=credential.household_id,
                subject_id=credential.subject_id,
                factor=credential.factor,
                capability=credential.capability,
                secret=secret,
            )
        return _CredentialVerification(verified, replacement)

    def recovery_credential_from_row(self, row: Mapping[str, Any]) -> object:
        return _credential_from_row(row)

    def one_time_recovery_code_matches(self, credential: object, secret: str) -> bool:
        if getattr(credential, "factor", None) != "recovery":
            raise PermissionError("recovery_credential_state_invalid")
        return self._verify_credential_response(
            cast(_CredentialState, credential),
            secret,
            prepare_replacement=False,
        ).verified

    def binding_hmac_material(self, binding: ActionBinding) -> tuple[str, bytes]:
        return self._binding_key_id, self._binding_hmac(binding)

    def recovery_grant_binding_material(
        self,
        binding: ActionBinding,
        *,
        owner_generation: int,
        profile_version: int,
        subject_authority_generation: int,
    ) -> tuple[str, bytes, bytes]:
        payload = _recovery_grant_binding_payload(
            binding,
            owner_generation=owner_generation,
            profile_version=profile_version,
            subject_authority_generation=subject_authority_generation,
        )
        digest = hmac.new(
            self._binding_root,
            b"auth.recovery-grant\0" + payload,
            "sha256",
        ).digest()
        return self._binding_key_id, payload, digest

    async def run_bounded_human_kdf(self, operation: Callable[[], _T]) -> _T:
        return await self._run_bounded_human_kdf(operation)

    def _credential_body(
        self,
        *,
        credential_id: UUID,
        household_id: UUID,
        subject_id: UUID,
        factor: LocalCredentialFactor,
        capability: LocalCredentialCapability,
        secret: str,
    ) -> bytes:
        return rfc8785.dumps(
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
        body = self._credential_body(
            credential_id=credential_id,
            household_id=household_id,
            subject_id=subject_id,
            factor=factor,
            capability=capability,
            secret=secret,
        )
        return hmac.new(self._secret_root, b"auth.credential\0" + body, "sha256").digest()

    def _credential_scrypt(
        self,
        *,
        credential_id: UUID,
        household_id: UUID,
        subject_id: UUID,
        factor: LocalCredentialFactor,
        capability: LocalCredentialCapability,
        secret: str,
        salt: bytes,
    ) -> bytes:
        body = self._credential_body(
            credential_id=credential_id,
            household_id=household_id,
            subject_id=subject_id,
            factor=factor,
            capability=capability,
            secret=secret,
        )
        peppered = hmac.new(
            self._secret_root,
            b"auth.credential.scrypt\0" + body,
            "sha256",
        ).digest()
        return hashlib.scrypt(
            peppered,
            salt=salt,
            n=_HUMAN_KDF_N,
            r=_HUMAN_KDF_R,
            p=_HUMAN_KDF_P,
            maxmem=_HUMAN_KDF_MAXMEM,
            dklen=_HUMAN_KDF_DKLEN,
        )

    def _credential_argon2id(
        self,
        *,
        credential_id: UUID,
        household_id: UUID,
        subject_id: UUID,
        factor: LocalCredentialFactor,
        capability: LocalCredentialCapability,
        secret: str,
        salt: bytes,
        parameters: _Argon2idParameters,
    ) -> bytes:
        body = self._credential_body(
            credential_id=credential_id,
            household_id=household_id,
            subject_id=subject_id,
            factor=factor,
            capability=capability,
            secret=secret,
        )
        peppered = hmac.new(
            self._secret_root,
            b"auth.credential.argon2id\0" + body,
            "sha256",
        ).digest()
        return Argon2id(
            salt=salt,
            length=_HUMAN_KDF_DKLEN,
            iterations=parameters.iterations,
            lanes=parameters.lanes,
            memory_cost=parameters.memory_cost,
        ).derive(peppered)

    def _binding_hmac(self, binding: ActionBinding) -> bytes:
        return hmac.new(
            self._binding_root,
            b"auth.binding\0" + canonical_bytes(binding),
            "sha256",
        ).digest()

    def _require_binding_integrity(
        self,
        binding: ActionBinding,
        binding_hmac_key_id: str,
        binding_hmac: bytes,
    ) -> None:
        if binding_hmac_key_id != self._binding_key_id:
            raise PermissionError("auth_binding_key_mismatch")
        if not hmac.compare_digest(self._binding_hmac(binding), binding_hmac):
            raise PermissionError("auth_binding_hmac_invalid")

    def _load_grant(self, tx: UnitOfWorkProtocol, grant_id: UUID) -> _GrantState | None:
        row = (
            tx.exec_driver_sql(
                "SELECT id,household_id,subject_id,binding_json,binding_hmac_key_id,"
                "binding_hmac,assurance,assurance_source,subject_authority_generation,"
                "issued_at,expires_at,consumed_at,revoked_at "
                "FROM authentication_grants WHERE id=?",
                (str(grant_id),),
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            return None
        grant = _grant_from_row(cast(Mapping[str, Any], row))
        if grant.assurance is AssuranceLevel.RECOVERY_VERIFIED:
            self._require_recovery_grant_integrity(grant)
        else:
            self._require_binding_integrity(
                grant.binding,
                grant.binding_hmac_key_id,
                grant.binding_hmac,
            )
        if grant.revoked_at is not None:
            raise PermissionError("auth_grant_revoked")
        return grant

    def _require_recovery_grant_integrity(self, grant: _GrantState) -> None:
        if (
            grant.recovery_owner_generation is None
            or grant.recovery_profile_version is None
            or grant.recovery_subject_authority_generation is None
        ):
            raise PermissionError("recovery_grant_authority_required")
        key_id, _payload, expected = self.recovery_grant_binding_material(
            grant.binding,
            owner_generation=grant.recovery_owner_generation,
            profile_version=grant.recovery_profile_version,
            subject_authority_generation=grant.recovery_subject_authority_generation,
        )
        if grant.binding_hmac_key_id != key_id:
            raise PermissionError("auth_binding_key_mismatch")
        if not hmac.compare_digest(expected, grant.binding_hmac):
            raise PermissionError("auth_binding_hmac_invalid")


class LocalCredentialBootstrapService:
    """Offline/test bootstrap seeder; deliberately not wired into production services."""

    def __init__(self, authentication: LocalAuthenticationService) -> None:
        self._authentication = authentication

    async def provision_credential(
        self,
        *,
        household_id: UUID,
        subject_id: UUID,
        factor: LocalCredentialFactor,
        capability: LocalCredentialCapability,
        secret: str,
    ) -> UUID:
        return await self._authentication._provision_bootstrap_credential(
            household_id=household_id,
            subject_id=subject_id,
            factor=factor,
            capability=capability,
            secret=secret,
        )


def _require_hmac_root(value: object, label: str) -> bytes:
    if type(value) is not bytes or len(value) != 32:
        raise ValueError(f"{label} root must be 32 bytes")
    return value


def _require_key_id(value: object, label: str) -> str:
    if type(value) is not str or not 1 <= len(value) <= 128:
        raise ValueError(f"{label} key id required")
    return value


def _require_local_secret(value: object, *, factor: LocalCredentialFactor) -> str:
    if type(value) is not str:
        raise ValueError("local auth secret must be text")
    encoded = value.encode("utf-8")
    if value != value.strip():
        raise ValueError("local auth secret must be bounded canonical text")
    minimum = _PASSKEY_MIN_SECRET_BYTES if factor == "passkey" else 8
    if not minimum <= len(encoded) <= _MAX_SECRET_BYTES:
        if factor == "passkey":
            raise ValueError("passkey secret must be high entropy material")
        raise ValueError("local auth secret must be bounded canonical text")
    if factor == "passkey" and len(set(encoded)) < _PASSKEY_MIN_DISTINCT_BYTES:
        raise ValueError("passkey secret must be high entropy material")
    return value


def _uuid(value: object, reason: str) -> UUID:
    if type(value) is not str or len(value) != 36:
        raise ValueError(reason)
    try:
        return UUID(value)
    except ValueError:
        raise ValueError(reason) from None


def _binding_from_blob(value: object) -> ActionBinding:
    raw = _bytes_from_blob(value, "auth binding corrupt")
    return parse_contract_json(ActionBinding, raw, max_bytes=8192, require_canonical=True)


def _recovery_grant_binding_payload(
    binding: ActionBinding,
    *,
    owner_generation: int,
    profile_version: int,
    subject_authority_generation: int,
) -> bytes:
    if (
        type(owner_generation) is not int
        or owner_generation < 1
        or type(profile_version) is not int
        or profile_version < 1
        or type(subject_authority_generation) is not int
        or subject_authority_generation < 1
    ):
        raise ValueError("recovery grant authority invalid")
    return canonical_mapping_bytes(
        {
            "action_binding": binding.model_dump(mode="python"),
            "owner_generation": owner_generation,
            "profile_version": profile_version,
            "schema_version": "tuntun.auth.recovery.grant.v1",
            "subject_authority_generation": subject_authority_generation,
        }
    )


def _recovery_grant_binding_from_blob(value: object) -> tuple[ActionBinding, int, int, int]:
    raw = _bytes_from_blob(value, "auth recovery grant binding corrupt")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError) as error:
        raise ValueError("auth recovery grant binding corrupt") from error
    if (
        type(payload) is not dict
        or payload.get("schema_version") != "tuntun.auth.recovery.grant.v1"
    ):
        raise ValueError("auth recovery grant binding corrupt")
    action_binding = payload.get("action_binding")
    if type(action_binding) is not dict:
        raise ValueError("auth recovery grant binding corrupt")
    try:
        binding = parse_contract_json(
            ActionBinding,
            rfc8785.dumps(cast(Rfc8785Value, action_binding)),
            max_bytes=8192,
            require_canonical=True,
        )
        owner_generation = _authority_generation(payload.get("owner_generation"))
        profile_version = _authority_generation(payload.get("profile_version"))
        subject_authority_generation = _authority_generation(
            payload.get("subject_authority_generation")
        )
    except (TypeError, ValueError) as error:
        raise ValueError("auth recovery grant binding corrupt") from error
    expected = _recovery_grant_binding_payload(
        binding,
        owner_generation=owner_generation,
        profile_version=profile_version,
        subject_authority_generation=subject_authority_generation,
    )
    if not hmac.compare_digest(raw, expected):
        raise ValueError("auth recovery grant binding corrupt")
    return binding, owner_generation, profile_version, subject_authority_generation


def _require_action_binding(value: object) -> ActionBinding:
    if type(value) is not ActionBinding:
        raise TypeError("action binding required")
    return value


def _credential_from_row(row: Mapping[str, Any]) -> _CredentialState:
    verifier_hmac = _bytes_from_blob(row["verifier_hmac"], "auth credential verifier corrupt")
    if len(verifier_hmac) != 32:
        raise ValueError("auth credential verifier corrupt")
    verifier_salt = _bytes_from_blob(row["verifier_salt"], "auth credential verifier corrupt")
    verifier_scheme = _strict_text(
        row["verifier_scheme"],
        "auth credential verifier corrupt",
        max_length=_ARGON2ID_MAX_SCHEME_CHARS,
    )
    factor = cast(
        LocalCredentialFactor,
        _strict_text(row["factor"], "auth credential factor corrupt", max_length=16),
    )
    _require_credential_scheme_shape(
        factor=factor,
        verifier_scheme=verifier_scheme,
        verifier_salt=verifier_salt,
    )
    throttle_until = (
        None if row["throttle_until"] is None else parse_utc_storage(str(row["throttle_until"]))
    )
    return _CredentialState(
        credential_id=_uuid(row["id"], "auth credential id corrupt"),
        household_id=_uuid(row["household_id"], "auth credential household corrupt"),
        subject_id=_uuid(row["subject_id"], "auth credential subject corrupt"),
        factor=factor,
        capability=cast(LocalCredentialCapability, str(row["capability"])),
        verifier_key_id=str(row["verifier_key_id"]),
        verifier_scheme=verifier_scheme,
        verifier_salt=verifier_salt,
        verifier_hmac=verifier_hmac,
        active=int(str(row["active"])) == 1,
        authority_generation=int(str(row["authority_generation"])),
        failed_attempts=int(str(row["failed_attempts"])),
        throttle_until=throttle_until,
    )


def _challenge_from_row(row: Mapping[str, Any]) -> _ChallengeState:
    binding_hmac = _bytes_from_blob(row["binding_hmac"], "auth challenge hmac corrupt")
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


def _grant_from_row(row: Mapping[str, Any]) -> _GrantState:
    binding_hmac = _bytes_from_blob(row["binding_hmac"], "auth grant hmac corrupt")
    if len(binding_hmac) != 32:
        raise ValueError("auth grant hmac corrupt")
    assurance = AssuranceLevel(str(row["assurance"]))
    assurance_source = cast(_AssuranceSource, str(row["assurance_source"]))
    recovery_owner_generation: int | None = None
    recovery_profile_version: int | None = None
    recovery_subject_authority_generation: int | None = None
    if assurance is AssuranceLevel.RECOVERY_VERIFIED and assurance_source == "recovery":
        (
            binding,
            recovery_owner_generation,
            recovery_profile_version,
            recovery_subject_authority_generation,
        ) = _recovery_grant_binding_from_blob(row["binding_json"])
    else:
        binding = _binding_from_blob(row["binding_json"])
    issued_at = parse_utc_storage(str(row["issued_at"]))
    expires_at = parse_utc_storage(str(row["expires_at"]))
    consumed_at = None if row["consumed_at"] is None else parse_utc_storage(str(row["consumed_at"]))
    if issued_at >= expires_at or (
        consumed_at is not None and not issued_at <= consumed_at < expires_at
    ):
        raise PermissionError("auth_grant_time_bounds_invalid")
    return _GrantState(
        grant_id=_uuid(row["id"], "auth grant id corrupt"),
        household_id=_uuid(row["household_id"], "auth grant household corrupt"),
        subject_id=_uuid(row["subject_id"], "auth grant subject corrupt"),
        subject_authority_generation=_authority_generation(row["subject_authority_generation"]),
        binding=binding,
        binding_hmac_key_id=str(row["binding_hmac_key_id"]),
        binding_hmac=binding_hmac,
        assurance=assurance,
        assurance_source=assurance_source,
        recovery_owner_generation=recovery_owner_generation,
        recovery_profile_version=recovery_profile_version,
        recovery_subject_authority_generation=recovery_subject_authority_generation,
        issued_at=issued_at,
        expires_at=expires_at,
        consumed_at=consumed_at,
        revoked_at=retirement_time_from_row(row, "revoked_at"),
    )


def _bytes_from_blob(value: object, reason: str) -> bytes:
    if isinstance(value, memoryview):
        return value.tobytes()
    if isinstance(value, bytes):
        return value
    raise ValueError(reason)


def _strict_text(value: object, reason: str, *, max_length: int) -> str:
    if type(value) is not str or not 1 <= len(value) <= max_length:
        raise ValueError(reason)
    return value


def _require_credential_scheme_shape(
    *,
    factor: LocalCredentialFactor,
    verifier_scheme: str,
    verifier_salt: bytes,
) -> None:
    if factor == "passkey":
        if verifier_scheme != _HMAC_VERIFIER_SCHEME or verifier_salt != b"":
            raise ValueError("auth credential verifier corrupt")
        return
    if factor not in {"pin", "recovery"}:
        raise ValueError("auth credential factor corrupt")
    if verifier_scheme == _LEGACY_HUMAN_KDF_SCHEME:
        if len(verifier_salt) != _HUMAN_KDF_SALT_BYTES:
            raise ValueError("auth credential verifier corrupt")
        return
    if verifier_scheme.startswith(_ARGON2ID_SCHEME_PREFIX):
        _parse_argon2id_scheme(verifier_scheme)
        if len(verifier_salt) != _HUMAN_KDF_SALT_BYTES:
            raise ValueError("auth credential verifier corrupt")
        return
    raise ValueError("auth credential verifier corrupt")


def _parse_argon2id_scheme(value: str) -> _Argon2idParameters:
    if (
        type(value) is not str
        or not value.startswith(_ARGON2ID_SCHEME_PREFIX)
        or len(value) > _ARGON2ID_MAX_SCHEME_CHARS
    ):
        raise ValueError("auth credential verifier corrupt")
    raw_parameters = value.removeprefix(_ARGON2ID_SCHEME_PREFIX).split(",")
    if len(raw_parameters) != 3:
        raise ValueError("auth credential verifier corrupt")
    parsed: dict[str, int] = {}
    for expected_key, raw_parameter in zip(("m", "t", "p"), raw_parameters, strict=True):
        key, separator, raw_value = raw_parameter.partition("=")
        if key != expected_key or separator != "=":
            raise ValueError("auth credential verifier corrupt")
        maximum = {
            "m": _ARGON2ID_MAX_MEMORY_COST,
            "t": _ARGON2ID_MAX_ITERATIONS,
            "p": _ARGON2ID_LANES,
        }[expected_key]
        parsed[expected_key] = _parse_bounded_decimal(raw_value, maximum=maximum)
    memory_cost = parsed["m"]
    iterations = parsed["t"]
    lanes = parsed["p"]
    if (
        memory_cost not in _ARGON2ID_ALLOWED_MEMORY_COSTS
        or iterations not in _ARGON2ID_ALLOWED_ITERATIONS
        or lanes != _ARGON2ID_LANES
    ):
        raise ValueError("auth credential verifier corrupt")
    return _Argon2idParameters(
        memory_cost=memory_cost,
        iterations=iterations,
        lanes=lanes,
    )


def _parse_bounded_decimal(value: str, *, maximum: int) -> int:
    if (
        type(value) is not str
        or not value.isascii()
        or not value.isdecimal()
        or len(value) > len(str(maximum))
        or (len(value) > 1 and value.startswith("0"))
    ):
        raise ValueError("auth credential verifier corrupt")
    return int(value)


def _raise_if_throttled(credential: _CredentialState, now: datetime) -> None:
    if credential.throttle_until is not None and credential.throttle_until > now:
        raise PermissionError("local_credential_throttled")


def _record_credential_failure(
    tx: UnitOfWorkProtocol,
    *,
    credential: _CredentialState,
    now: datetime,
) -> None:
    failed_attempts = min(credential.failed_attempts + 1, _MAX_FAILED_ATTEMPTS)
    throttle_until: datetime | None = None
    if failed_attempts >= _BACKOFF_AFTER_FAILURES:
        backoff_seconds = min(
            2 ** (failed_attempts - _BACKOFF_AFTER_FAILURES),
            _MAX_BACKOFF_SECONDS,
        )
        throttle_until = now + timedelta(seconds=backoff_seconds)
    tx.exec_driver_sql(
        "UPDATE auth_credentials SET failed_attempts=?,throttle_until=?,last_failed_at=? "
        "WHERE id=? AND active=1",
        (
            failed_attempts,
            None if throttle_until is None else utc_storage(throttle_until),
            utc_storage(now),
            str(credential.credential_id),
        ),
    )


def _replace_credential_verifier(
    tx: UnitOfWorkProtocol,
    *,
    credential_id: UUID,
    verifier: _CredentialVerifier,
) -> None:
    changed = tx.exec_driver_sql(
        "UPDATE auth_credentials "
        "SET verifier_scheme=?,verifier_salt=?,verifier_hmac=? "
        "WHERE id=? AND active=1",
        (
            verifier.scheme,
            verifier.salt,
            verifier.digest,
            str(credential_id),
        ),
    ).rowcount
    if changed != 1:
        raise PermissionError("local_credential_required")


def _record_credential_success(
    tx: UnitOfWorkProtocol,
    *,
    credential_id: UUID,
) -> None:
    tx.exec_driver_sql(
        "UPDATE auth_credentials SET failed_attempts=0,throttle_until=NULL,last_failed_at=NULL "
        "WHERE id=? AND active=1",
        (str(credential_id),),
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


def _require_exact_owner_principal(
    tx: UnitOfWorkProtocol,
    principal: AdminSessionPrincipal,
) -> None:
    authority = _require_owner_session_authority(
        tx,
        household_id=principal.household_id,
        subject_id=principal.subject_id,
    )
    if (
        authority.owner_generation != principal.owner_generation
        or authority.profile_version != principal.profile_version
        or principal.access_mode != "loopback"
    ):
        raise PermissionError("current_owner_authority_required")


def _require_prepared_proposal_binding(
    tx: UnitOfWorkProtocol,
    binding: ActionBinding,
    principal: AdminSessionPrincipal,
) -> None:
    row = (
        tx.exec_driver_sql(
            "SELECT household_id,subject_id,session_id,turn_id,idempotency_key,action_name,"
            "resource_type,resource_id,policy_version,parameter_commitment_key_id,"
            "parameter_commitment_hmac,admin_session_id FROM action_proposals WHERE id=?",
            (str(binding.proposal_id),),
        )
        .mappings()
        .one_or_none()
    )
    expected = {
        "household_id": str(binding.household_id),
        "subject_id": str(binding.subject_id),
        "session_id": str(binding.session_id),
        "turn_id": str(binding.turn_id),
        "idempotency_key": str(binding.idempotency_key),
        "action_name": binding.action_name,
        "resource_type": binding.resource_type,
        "resource_id": None if binding.resource_id is None else str(binding.resource_id),
        "policy_version": binding.policy_version,
        "parameter_commitment_key_id": binding.parameter_commitment.key_id,
        "parameter_commitment_hmac": base64.b64decode(binding.parameter_commitment.value_b64),
    }
    if (
        row is None
        or any(row[key] != value for key, value in expected.items())
        or row["admin_session_id"] not in {None, str(principal.admin_session_id)}
    ):
        raise PermissionError("prepared_mutation_scope_conflict")


def _require_owner_credential_binding(
    binding: ActionBinding,
    principal: AdminSessionPrincipal,
    expected_action: str,
) -> None:
    if (
        binding.household_id != principal.household_id
        or binding.subject_id != principal.subject_id
        or binding.action_name != expected_action
        or binding.resource_type != "credential"
        or binding.resource_id is not None
    ):
        raise PermissionError("auth_grant_binding_mismatch")


def _require_owner_rotation_context(
    context: AuthContext,
    principal: AdminSessionPrincipal,
    expected_action: str,
) -> None:
    if (
        context.assurance is not AssuranceLevel.PASSKEY_VERIFIED
        or context.assurance_source != "passkey"
        or context.subject_id != principal.subject_id
    ):
        raise PermissionError("owner_passkey_step_up_required")
    _require_owner_credential_binding(context.binding, principal, expected_action)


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


def _require_local_credential_current(
    tx: UnitOfWorkProtocol,
    credential: _CredentialState,
) -> None:
    current_generation = _require_current_subject_authority_generation(
        tx,
        household_id=credential.household_id,
        subject_id=credential.subject_id,
    )
    if current_generation != credential.authority_generation:
        raise PermissionError("current_subject_authority_required")
    if credential.capability == "owner_admin":
        _require_owner_session_authority(
            tx,
            household_id=credential.household_id,
            subject_id=credential.subject_id,
        )


def _require_current_subject_authority_generation(
    tx: UnitOfWorkProtocol,
    *,
    household_id: UUID,
    subject_id: UUID,
) -> int:
    row = (
        tx.exec_driver_sql(
            "SELECT active,revoked_at,authority_generation "
            "FROM subjects WHERE household_id=? AND id=?",
            (str(household_id), str(subject_id)),
        )
        .mappings()
        .one_or_none()
    )
    if row is None or row["active"] != 1 or row["revoked_at"] is not None:
        raise PermissionError("current_subject_authority_required")
    return _authority_generation(row["authority_generation"])


def _require_grant_subject_current(tx: UnitOfWorkProtocol, grant: _GrantState) -> None:
    current_generation = _require_current_subject_authority_generation(
        tx,
        household_id=grant.household_id,
        subject_id=grant.subject_id,
    )
    if grant.subject_authority_generation != current_generation:
        raise PermissionError("current_subject_authority_required")


def _require_recovery_grant_owner_current(tx: UnitOfWorkProtocol, grant: _GrantState) -> None:
    if (
        grant.recovery_owner_generation is None
        or grant.recovery_profile_version is None
        or grant.recovery_subject_authority_generation is None
        or grant.recovery_subject_authority_generation != grant.subject_authority_generation
    ):
        raise PermissionError("recovery_grant_authority_required")
    row = (
        tx.exec_driver_sql(
            "SELECT o.owner_generation,s.version,s.authority_generation,s.active,"
            "s.revoked_at,s.profile_class "
            "FROM current_owner_authority o "
            "JOIN subjects s ON s.household_id=o.household_id AND s.id=o.subject_id "
            "WHERE o.household_id=? AND o.subject_id=?",
            (str(grant.household_id), str(grant.subject_id)),
        )
        .mappings()
        .one_or_none()
    )
    if (
        row is None
        or int(str(row["active"])) != 1
        or row["revoked_at"] is not None
        or str(row["profile_class"]) != "owner"
        or _authority_generation(row["owner_generation"]) != grant.recovery_owner_generation
        or _authority_generation(row["version"]) != grant.recovery_profile_version
        or _authority_generation(row["authority_generation"])
        != grant.recovery_subject_authority_generation
    ):
        raise PermissionError("current_owner_authority_required")


def _is_self_profile_delete_binding(binding: ActionBinding) -> bool:
    return (
        binding.action_name == "profile.delete"
        and binding.resource_type == "profile"
        and type(binding.resource_id) is UUID
        and binding.subject_id == binding.resource_id
    )


def _require_revoked_self_delete_subject_generation(
    tx: UnitOfWorkProtocol,
    grant: _GrantState,
) -> None:
    row = (
        tx.exec_driver_sql(
            "SELECT active,revoked_at,authority_generation "
            "FROM subjects WHERE household_id=? AND id=?",
            (str(grant.household_id), str(grant.subject_id)),
        )
        .mappings()
        .one_or_none()
    )
    if (
        row is None
        or int(str(row["active"])) != 0
        or row["revoked_at"] is None
        or _authority_generation(row["authority_generation"])
        != grant.subject_authority_generation + 1
    ):
        raise PermissionError("current_subject_authority_required")


def _consume_current_grant(
    tx: UnitOfWorkProtocol,
    grant: _GrantState,
    now: datetime,
) -> int:
    _require_grant_subject_current(tx, grant)
    return int(
        tx.exec_driver_sql(
            "UPDATE authentication_grants SET consumed_at=? "
            "WHERE id=? AND consumed_at IS NULL AND subject_authority_generation=? "
            "AND revoked_at IS NULL",
            (
                utc_storage(now),
                str(grant.grant_id),
                grant.subject_authority_generation,
            ),
        ).rowcount
    )


def _authority_generation(value: object) -> int:
    if type(value) is not int or value < 1:
        raise PermissionError("current_subject_authority_required")
    return value


async def _deny_challenge(
    uow: IdentityUnitOfWork,
    challenge_id: UUID,
    now: datetime,
) -> None:
    def deny(tx: UnitOfWorkProtocol) -> None:
        tx.exec_driver_sql(
            "UPDATE authentication_challenges SET state='denied',verified_at=? "
            "WHERE id=? AND state='open'",
            (utc_storage(now), str(challenge_id)),
        )

    await uow.run_sync(deny)


def _revoke_local_auth_authorities(
    tx: UnitOfWorkProtocol,
    *,
    household_id: UUID,
    subject_id: UUID,
    now: datetime,
) -> None:
    stored_now = utc_storage(now)
    _revoke_webauthn_authorities_if_installed(
        tx,
        household_id=household_id,
        subject_id=subject_id,
        stored_now=stored_now,
    )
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
        "UPDATE admin_sessions SET revoked_at=?,session_version=session_version+1 "
        "WHERE household_id=? AND subject_id=? AND revoked_at IS NULL",
        (stored_now, str(household_id), str(subject_id)),
    )


def _revoke_webauthn_authorities_if_installed(
    tx: UnitOfWorkProtocol,
    *,
    household_id: UUID,
    subject_id: UUID,
    stored_now: str,
) -> None:
    required_tables = frozenset(
        {
            "loopback_session_proofs",
            "webauthn_challenges",
            "webauthn_credentials",
            "webauthn_session_authorities",
        }
    )
    installed_tables = {
        str(row[0])
        for row in tx.exec_driver_sql(
            "SELECT name FROM sqlite_master WHERE type='table' AND name IN (?,?,?,?)",
            tuple(sorted(required_tables)),
        ).fetchall()
    }
    if not installed_tables:
        return
    if installed_tables != required_tables:
        raise RuntimeError("webauthn revocation schema incomplete")

    session_selector = (
        "SELECT authority.admin_session_id "
        "FROM webauthn_session_authorities AS authority "
        "JOIN webauthn_credentials AS credential ON credential.id=authority.credential_id "
        "WHERE credential.household_id=? AND credential.subject_id=?"
    )
    tx.exec_driver_sql(
        "UPDATE loopback_session_proofs SET revoked_at=? "
        f"WHERE revoked_at IS NULL AND admin_session_id IN ({session_selector})",
        (stored_now, str(household_id), str(subject_id)),
    )
    tx.exec_driver_sql(
        "UPDATE webauthn_challenges SET consumed_at=? "
        "WHERE household_id=? AND consumed_at IS NULL "
        "AND (subject_id=? OR purpose='login')",
        (stored_now, str(household_id), str(subject_id)),
    )
    tx.exec_driver_sql(
        "UPDATE webauthn_credentials "
        "SET revoked_at=?,credential_version=credential_version+1 "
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
