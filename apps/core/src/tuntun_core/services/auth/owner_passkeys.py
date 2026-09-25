from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import secrets
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol, cast
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import (
    Commitment,
    canonical_bytes,
    canonical_mapping_bytes,
    parse_contract_json,
)
from tuntun_contracts.policy import (
    AdminSessionPrincipal,
    AssuranceLevel,
    AuthenticationRequest,
    AuthenticationResponse,
)
from tuntun_core.api.auth_dtos import (
    BoundActionRequest,
    BoundPasskeyAssertionRequest,
    CredentialStatusView,
    LoopbackOrLanSessionView,
    OneTimeRecoveryCodesView,
    PasskeyAssertionRequest,
    PasskeyListView,
    PasskeyOptionsRequest,
    PasskeyOptionsView,
    PasskeyRegistrationOptionsRequest,
    PasskeyRegistrationRequest,
    PasskeyView,
    PinChallengeRequest,
    PinSetRequest,
)
from tuntun_core.api.dtos import BoundMutationRequest, StepUpGrantView
from tuntun_core.api.owner_auth import (
    LoopbackProofRequest,
    LoopbackProofVerification,
    OwnerRequestContext,
)
from tuntun_core.services.actions.parameter_binding import ActionParameterBindingVerifier
from tuntun_core.services.auth.dpop import (
    LoopbackDpopRejected,
    LoopbackDpopVerification,
    LoopbackDpopVerifier,
)
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.auth.owner_lockout_login import OwnerLockoutLoginRecorder
from tuntun_core.services.auth.owner_lockout_qualification import OwnerLockoutQualificationService
from tuntun_core.services.auth.owner_recovery_epoch import read_current_owner_recovery_epoch_in_tx
from tuntun_core.services.auth.persistence import (
    WebAuthnChallengeRecord,
    WebAuthnCredentialRecord,
    retirement_time_from_row,
)
from tuntun_core.services.auth.webauthn import (
    StoredWebAuthnCredential,
    WebAuthnCeremonyRejected,
    WebAuthnCeremonyVerifier,
    WebAuthnRelyingParty,
)
from tuntun_core.services.policy.assurance import assurance_satisfies
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.protocols import UnitOfWorkProtocol

_CEREMONY_SECONDS = 120
_LOOPBACK_IDLE_SECONDS = 15 * 60
_LOOPBACK_ABSOLUTE_SECONDS = 8 * 60 * 60
_TOKEN_BYTES = 48
_NONCE_BYTES = 48
_USER_HANDLE_BYTES = 32
_MAX_PASSKEYS_PER_SUBJECT = 32
_AUTH_RATE_LIMIT = 10
_AUTH_RATE_WINDOW = timedelta(seconds=60)
_AUTH_RATE_ROW_RETENTION = timedelta(hours=24)
_RATE_CLEANUP_BATCH = 64
_MAX_OPEN_WEBAUTHN_CHALLENGES = 16
_CHALLENGE_CLEANUP_BATCH = 64
_RECOVERY_CODE_COUNT = 10
_RECOVERY_CODE_BYTES = 18
_LOOPBACK_RATE_SOURCE_BUCKET = hashlib.sha256(
    b"tuntun.webauthn.rate-source.v1\x00loopback\x00127.0.0.1"
).digest()


class _Clock(Protocol):
    def now(self) -> datetime: ...


class _UowFactory(Protocol):
    def __call__(self) -> Any: ...


@dataclass(frozen=True, slots=True)
class _CurrentOwner:
    household_id: UUID
    subject_id: UUID
    owner_generation: int
    profile_version: int


@dataclass(frozen=True, slots=True)
class _PreparedActionAuthority:
    binding: ActionBinding
    required_assurance: AssuranceLevel


@dataclass(frozen=True, slots=True)
class _CredentialStepUpGrant:
    grant_id: UUID
    household_id: UUID
    subject_id: UUID
    binding: ActionBinding
    binding_hmac_key_id: str
    binding_hmac: bytes
    assurance: str
    assurance_source: str
    subject_authority_generation: int
    expires_at: datetime
    consumed_at: datetime | None
    revoked_at: datetime | None


@dataclass(frozen=True, slots=True)
class _VerifiedLoopbackTransition:
    principal: AdminSessionPrincipal
    verification: LoopbackDpopVerification
    proof_public_key_p256_jwk_json: bytes
    next_nonce: str


class ProductionOwnerPasskeyAuthService:
    """Concrete owner auth ports backed by platform WebAuthn and SQLCipher state."""

    def __init__(
        self,
        *,
        uow_factory: _UowFactory,
        clock: _Clock,
        relying_party: WebAuthnRelyingParty,
        local_authentication: LocalAuthenticationService | None = None,
        binding_root: bytes,
        binding_key_id: str,
        owner_lockout_login: OwnerLockoutLoginRecorder | None = None,
        owner_lockout_qualification: OwnerLockoutQualificationService | None = None,
    ) -> None:
        if not callable(uow_factory):
            raise TypeError("uow_factory must be callable")
        if not callable(getattr(clock, "now", None)):
            raise TypeError("clock must provide now")
        if type(relying_party) is not WebAuthnRelyingParty:
            raise TypeError("relying_party must be WebAuthnRelyingParty")
        if type(binding_root) is not bytes or len(binding_root) != 32:
            raise ValueError("binding root must be 32 bytes")
        if type(binding_key_id) is not str or not 1 <= len(binding_key_id) <= 128:
            raise ValueError("binding key id must be bounded")
        self._uow_factory = uow_factory
        if owner_lockout_login is not None:
            if type(owner_lockout_login) is not OwnerLockoutLoginRecorder:
                raise TypeError("owner_lockout_exact_login_recorder_required")
            owner_lockout_login.require_uow_factory(uow_factory)
        self._owner_lockout_login = owner_lockout_login
        if owner_lockout_qualification is not None:
            if type(owner_lockout_qualification) is not OwnerLockoutQualificationService:
                raise TypeError("owner_lockout_exact_qualifier_required")
            owner_lockout_qualification.require_uow_factory(uow_factory)
        self._owner_lockout_qualification = owner_lockout_qualification
        self._clock = clock
        self._rp = relying_party
        self._verifier = WebAuthnCeremonyVerifier(relying_party)
        self._local_authentication = local_authentication
        self._binding_root = binding_root
        self._binding_key_id = binding_key_id
        self._parameters = ActionParameterBindingVerifier(binding_root, key_id=binding_key_id)

    async def _create_login_passkey_options(
        self,
        request: PasskeyOptionsRequest,
    ) -> PasskeyOptionsView:
        if type(request) is not PasskeyOptionsRequest:
            raise TypeError("passkey options request must be exact")
        now = _aware_now(self._clock)
        await self._admit_loopback_auth_request(now)
        owner, recovery_generation = await self._load_single_current_owner(now)
        challenge = secrets.token_bytes(32)
        options = self._verifier.authentication_options(challenge=challenge)
        record = WebAuthnChallengeRecord(
            id=uuid4(),
            purpose="login",
            challenge_bytes=challenge,
            challenge_sha256=hashlib.sha256(challenge).digest(),
            public_key_options_json=options.public_key_options_json.encode("utf-8"),
            binding_json=None,
            binding_hmac_key_id=None,
            binding_hmac=None,
            snapshot_hmac_key_id=self._binding_key_id,
            snapshot_hmac=b"\0" * 32,
            household_id=owner.household_id,
            subject_id=None,
            credential_id=None,
            prepared_mutation_id=None,
            auth_grant_id=None,
            admin_session_id=None,
            idempotency_key=None,
            access_mode="loopback",
            rp_id=self._rp.rp_id,
            origin=self._rp.origin,
            capability="owner_admin",
            owner_generation=owner.owner_generation,
            profile_version=owner.profile_version,
            session_version=None,
            issued_at=now,
            expires_at=now + timedelta(seconds=_CEREMONY_SECONDS),
            consumed_at=None,
        )
        record = _seal_webauthn_challenge(self._binding_root, record)
        async with self._uow_factory() as uow:
            writer_now = _aware_now(self._clock)
            await uow.run_sync(
                lambda tx: _require_login_options_authority(
                    tx,
                    owner=owner,
                    recovery_generation=recovery_generation,
                    now=writer_now,
                )
            )
            await uow.run_sync(
                lambda tx: _reserve_webauthn_challenge_slot(
                    tx,
                    household_id=record.household_id,
                    now=writer_now,
                )
            )
            await uow.webauthn_challenges.insert_in_uow(record)
            await uow.commit()
        return PasskeyOptionsView(
            public_key_options_json_b64=_b64(record.public_key_options_json),
            expires_at=record.expires_at,
        )

    async def _verify_login_passkey_assertion(
        self,
        request: PasskeyAssertionRequest,
    ) -> LoopbackOrLanSessionView:
        if type(request) is not PasskeyAssertionRequest:
            raise TypeError("passkey assertion request must be exact")
        now = _aware_now(self._clock)
        await self._admit_loopback_auth_request(now)
        proof_key = _decode_proof_key(request.proof_public_key_p256_jwk_b64)
        challenge = _challenge_from_client_data_b64(request.assertion.client_data_json_b64)
        challenge_hash = hashlib.sha256(challenge).digest()
        credential_hash = _credential_hash(request.assertion.credential_id_b64)
        async with self._uow_factory() as uow:
            challenge_record = await uow.webauthn_challenges.find_open_by_challenge_hash_in_uow(
                "login",
                challenge_hash,
                now=now,
            )
            credential = await uow.webauthn_credentials.find_active_by_credential_id_hash_in_uow(
                credential_hash,
                now=now,
            )
            await uow.rollback()
        if self._require_challenge_integrity(challenge_record) is not None:
            raise PermissionError("webauthn_challenge_snapshot_invalid")
        self._require_login_binding(challenge_record, credential)
        verified = self._verify_assertion(
            request.assertion,
            challenge_record.challenge_bytes,
            credential,
        )
        now = _aware_now(self._clock)
        principal, token, nonce = await self._commit_normal_login(
            credential, challenge_record, verified.new_sign_count, proof_key, now
        )
        return LoopbackOrLanSessionView(
            access_mode="loopback",
            loopback_token=token,
            proof_nonce=nonce,
            csrf_token=None,
            idle_expires_at=principal.idle_expires_at,
            absolute_expires_at=principal.absolute_expires_at,
        )

    async def _commit_normal_login(
        self,
        credential: WebAuthnCredentialRecord,
        challenge: WebAuthnChallengeRecord,
        new_sign_count: int,
        proof_key: bytes,
        now: datetime,
    ) -> tuple[AdminSessionPrincipal, str, str]:
        recorder = self._owner_lockout_login
        if recorder is None:
            async with self._uow_factory() as uow:
                await uow.run_sync(
                    lambda tx: _require_no_unrecorded_lockout_login(tx, credential.id)
                )
                result = await self._produce_login_in_uow(
                    uow, credential, challenge, new_sign_count, proof_key, now
                )
                await uow.commit()
            return result
        with recorder.acquire() as lease:
            original = self._uow_factory()
            lease.bind_original(original)
            primary: BaseException | None = None
            produced: tuple[AdminSessionPrincipal, str, str] | None = None
            try:
                await original.__aenter__()
                run = await recorder.find_in_uow(
                    original, lease, credential_id=credential.id, now=now
                )
                observed = _aware_now(self._clock)
                if run is not None:
                    recorder.require_time(run, now=observed, not_before=now)
                produced = await self._produce_login_in_uow(
                    original, credential, challenge, new_sign_count, proof_key, now
                )
                if run is not None:
                    principal, token, _ = produced
                    evidence_now = _aware_now(self._clock)
                    recorder.require_time(run, now=evidence_now, not_before=observed)
                    await recorder.record_login_in_uow(
                        original,
                        lease,
                        run=run,
                        credential=credential,
                        challenge=challenge,
                        principal=principal,
                        token_sha256=hashlib.sha256(token.encode("ascii")).digest(),
                        proof_public_key_p256_jwk_json=proof_key,
                        now=evidence_now,
                    )
                    final = _aware_now(self._clock)
                    recorder.require_time(run, now=final, not_before=evidence_now)
                    await original.admin_sessions.require_principal_in_uow(principal, final)
                    await original.run_sync(
                        lambda tx: _require_webauthn_session_authority(
                            tx, principal=principal, relying_party=self._rp, now=final
                        )
                    )
                    terminal = _aware_now(self._clock)
                    recorder.require_time(run, now=terminal, not_before=final)
                    if not (
                        principal.authenticated_at <= terminal < principal.idle_expires_at
                        and terminal < principal.absolute_expires_at
                        and challenge.issued_at <= terminal < challenge.expires_at
                    ):
                        raise PermissionError("owner_lockout_login_authority_expired")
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
            if produced is None:
                raise RuntimeError("owner_lockout_login_result_missing")
            return produced

    async def _produce_login_in_uow(
        self,
        uow: Any,
        credential: WebAuthnCredentialRecord,
        challenge: WebAuthnChallengeRecord,
        new_sign_count: int,
        proof_key: bytes,
        now: datetime,
    ) -> tuple[AdminSessionPrincipal, str, str]:
        await uow.run_sync(lambda tx: _require_current_owner_credential(tx, credential, now))
        consumed = await uow.webauthn_challenges.consume_by_challenge_hash_in_uow(
            "login", challenge.challenge_sha256, now=now
        )
        self._require_same_challenge(consumed, challenge)
        await uow.webauthn_credentials.update_sign_count_in_uow(
            credential.id,
            current_sign_count=credential.sign_count,
            new_sign_count=new_sign_count,
            now=now,
        )
        principal = AdminSessionPrincipal(
            admin_session_id=uuid4(),
            household_id=credential.household_id,
            subject_id=credential.subject_id,
            owner_generation=credential.owner_generation,
            profile_version=credential.profile_version,
            session_version=1,
            access_mode="loopback",
            authenticated_at=now,
            idle_expires_at=now + timedelta(seconds=_LOOPBACK_IDLE_SECONDS),
            absolute_expires_at=now + timedelta(seconds=_LOOPBACK_ABSOLUTE_SECONDS),
        )
        await uow.admin_sessions.insert_in_uow(principal, None)
        await uow.run_sync(
            lambda tx: _insert_webauthn_session_authority(
                tx, principal=principal, credential=credential, now=now
            )
        )
        token = "tkn_" + secrets.token_urlsafe(_TOKEN_BYTES)
        nonce = "nonce_" + secrets.token_urlsafe(_NONCE_BYTES)
        await uow.run_sync(
            lambda tx: _insert_loopback_proof(
                tx, principal.admin_session_id, token, nonce, proof_key, now
            )
        )
        return principal, token, nonce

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
        return LoopbackProofVerification(principal=result.principal, next_nonce=result.next_nonce)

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
        principal = await uow.admin_sessions.require_principal_in_uow(session["principal"], now)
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

    async def require_current_loopback_principal(
        self,
        principal: AdminSessionPrincipal,
    ) -> AdminSessionPrincipal:
        now = _aware_now(self._clock).astimezone(UTC)
        async with self._uow_factory() as uow:
            context = OwnerRequestContext(principal=principal)
            current = await self.require_current_in_uow(
                uow,
                context,
                now,
            )
            await uow.commit()
            return current.principal

    def require_uow_factory(self, factory: object) -> None:
        if factory is not self._uow_factory:
            raise TypeError("owner_privacy_factory_mismatch")

    async def require_sole_current_owner_in_uow(
        self, uow: object, context: OwnerRequestContext, now: datetime
    ) -> OwnerRequestContext:
        current = await self.require_current_in_uow(uow, context, now)
        if type(current) is not OwnerRequestContext or current != context:
            raise PermissionError("owner_privacy_authority_mismatch")
        owner = await cast(Any, uow).run_sync(lambda tx: _single_current_owner(tx, now))
        principal = current.principal
        if (
            owner.household_id,
            owner.subject_id,
            owner.owner_generation,
            owner.profile_version,
        ) != (
            principal.household_id,
            principal.subject_id,
            principal.owner_generation,
            principal.profile_version,
        ):
            raise PermissionError("owner_privacy_authority_mismatch")
        return current

    async def require_current_in_uow(
        self,
        uow: object,
        context: OwnerRequestContext,
        now: datetime,
    ) -> OwnerRequestContext:
        _require_context(context)
        now = _require_utc_time(now)
        current = await cast(Any, uow).admin_sessions.require_principal_in_uow(
            context.principal,
            now,
        )
        if type(current) is not AdminSessionPrincipal or current != context.principal:
            raise PermissionError("owner_mutation_authority_mismatch")
        await cast(Any, uow).run_sync(
            lambda tx: _require_webauthn_session_authority(
                tx,
                principal=current,
                relying_party=self._rp,
                now=now,
            )
        )
        return context

    async def revoke_loopback_token(self, token: str) -> None:
        now = _aware_now(self._clock)
        token_hash = hashlib.sha256(token.encode("ascii")).digest()
        async with self._uow_factory() as uow:
            admin_session_id = await uow.run_sync(
                lambda tx: _revoke_loopback_proof(tx, token_hash, now)
            )
            await uow.admin_sessions.revoke_in_uow(admin_session_id, now)
            await uow.commit()

    async def create_passkey_options(
        self,
        request: PasskeyOptionsRequest | BoundActionRequest,
        context: OwnerRequestContext | None = None,
    ) -> PasskeyOptionsView:
        if type(request) is PasskeyOptionsRequest and context is None:
            return await self._create_login_passkey_options(request)
        if type(request) is not BoundActionRequest:
            raise TypeError("bound action request must be exact")
        if context is None:
            raise TypeError("owner request context is required")
        _require_context(context)
        now = _aware_now(self._clock)
        await self._admit_loopback_auth_request(now)
        async with self._uow_factory() as uow:
            await uow.admin_sessions.require_principal_in_uow(context.principal, now)
            try:
                prepared = await uow.prepared_mutations.require_for_session(
                    request.prepared_mutation_id,
                    context.principal.admin_session_id,
                    request.idempotency_key,
                    now=now,
                )
            except (KeyError, PermissionError) as error:
                raise PermissionError("webauthn_step_up_binding_mismatch") from error
            authority = await uow.run_sync(
                lambda tx: _authority_for_prepared(
                    tx,
                    prepared.id,
                    context,
                    request.idempotency_key,
                )
            )
            _require_prepared_assurance(authority, AssuranceLevel.PASSKEY_VERIFIED)
            binding = authority.binding
            credentials = await uow.webauthn_credentials.list_active_for_subject_in_uow(
                context.principal.household_id,
                context.principal.subject_id,
                now=now,
            )
            await uow.rollback()
        if not credentials:
            raise PermissionError("webauthn_credential_not_active")
        credential_ids = tuple(credential.credential_id_bytes for credential in credentials)
        challenge = secrets.token_bytes(32)
        options = self._verifier.authentication_options(
            challenge=challenge,
            allow_credential_ids=credential_ids,
        )
        record = WebAuthnChallengeRecord(
            id=uuid4(),
            purpose="step_up",
            challenge_bytes=challenge,
            challenge_sha256=hashlib.sha256(challenge).digest(),
            public_key_options_json=options.public_key_options_json.encode("utf-8"),
            binding_json=canonical_bytes(binding),
            binding_hmac_key_id=self._binding_key_id,
            binding_hmac=_binding_hmac(self._binding_root, binding),
            snapshot_hmac_key_id=self._binding_key_id,
            snapshot_hmac=b"\0" * 32,
            household_id=context.principal.household_id,
            subject_id=context.principal.subject_id,
            credential_id=None,
            prepared_mutation_id=prepared.id,
            auth_grant_id=None,
            admin_session_id=context.principal.admin_session_id,
            idempotency_key=prepared.idempotency_key,
            access_mode=context.principal.access_mode,
            rp_id=self._rp.rp_id,
            origin=self._rp.origin,
            capability="owner_admin",
            owner_generation=context.principal.owner_generation,
            profile_version=context.principal.profile_version,
            session_version=context.principal.session_version,
            issued_at=now,
            expires_at=now + timedelta(seconds=_CEREMONY_SECONDS),
            consumed_at=None,
        )
        record = _seal_webauthn_challenge(self._binding_root, record)
        async with self._uow_factory() as uow:
            await uow.run_sync(
                lambda tx: _reserve_webauthn_challenge_slot(
                    tx,
                    household_id=record.household_id,
                    now=now,
                )
            )
            await uow.webauthn_challenges.insert_in_uow(record)
            await uow.commit()
        return PasskeyOptionsView(
            public_key_options_json_b64=_b64(record.public_key_options_json),
            expires_at=record.expires_at,
        )

    async def verify_passkey_assertion(
        self,
        request: PasskeyAssertionRequest | BoundPasskeyAssertionRequest,
        context: OwnerRequestContext | None = None,
    ) -> LoopbackOrLanSessionView | StepUpGrantView:
        if type(request) is PasskeyAssertionRequest and context is None:
            return await self._verify_login_passkey_assertion(request)
        if type(request) is not BoundPasskeyAssertionRequest:
            raise TypeError("bound passkey assertion request must be exact")
        if context is None:
            raise TypeError("owner request context is required")
        _require_context(context)
        now = _aware_now(self._clock)
        await self._admit_loopback_auth_request(now)
        challenge = _challenge_from_client_data_b64(request.assertion.client_data_json_b64)
        challenge_hash = hashlib.sha256(challenge).digest()
        credential_hash = _credential_hash(request.assertion.credential_id_b64)
        async with self._uow_factory() as uow:
            challenge_record = await uow.webauthn_challenges.find_open_by_challenge_hash_in_uow(
                "step_up",
                challenge_hash,
                now=now,
            )
            credential = await uow.webauthn_credentials.find_active_by_credential_id_hash_in_uow(
                credential_hash,
                now=now,
            )
            binding = self._require_challenge_integrity(challenge_record)
            if binding is None:
                raise PermissionError("webauthn_challenge_snapshot_invalid")
            try:
                prepared = await uow.prepared_mutations.require_for_session(
                    request.prepared_mutation_id,
                    context.principal.admin_session_id,
                    request.idempotency_key,
                    now=now,
                )
            except (KeyError, PermissionError) as error:
                raise PermissionError("webauthn_step_up_binding_mismatch") from error
            if (
                prepared.id != challenge_record.prepared_mutation_id
                or prepared.proposal_id != binding.proposal_id
            ):
                raise PermissionError("webauthn_step_up_binding_mismatch")
            await uow.rollback()
        self._require_step_up_binding(challenge_record, credential, context, request)
        verified = self._verify_assertion(
            request.assertion,
            challenge_record.challenge_bytes,
            credential,
        )
        now = _aware_now(self._clock)
        grant_id = uuid4()
        auth_challenge_id = uuid4()
        async with self._uow_factory() as uow:
            await uow.admin_sessions.require_principal_in_uow(context.principal, now)
            await uow.run_sync(lambda tx: _require_current_owner_credential(tx, credential, now))
            try:
                current_prepared = await uow.prepared_mutations.require_for_session(
                    request.prepared_mutation_id,
                    context.principal.admin_session_id,
                    request.idempotency_key,
                    now=now,
                )
            except (KeyError, PermissionError) as error:
                raise PermissionError("webauthn_step_up_binding_mismatch") from error
            if (
                current_prepared.id != challenge_record.prepared_mutation_id
                or current_prepared.proposal_id != binding.proposal_id
            ):
                raise PermissionError("webauthn_step_up_binding_mismatch")
            consumed = await uow.webauthn_challenges.consume_by_challenge_hash_in_uow(
                "step_up",
                challenge_hash,
                now=now,
            )
            self._require_same_challenge(consumed, challenge_record)
            await uow.webauthn_credentials.update_sign_count_in_uow(
                credential.id,
                current_sign_count=credential.sign_count,
                new_sign_count=verified.new_sign_count,
                now=now,
            )
            await uow.run_sync(
                lambda tx: _insert_passkey_grant(
                    tx,
                    challenge_id=auth_challenge_id,
                    grant_id=grant_id,
                    household_id=context.principal.household_id,
                    subject_id=context.principal.subject_id,
                    binding=binding,
                    binding_key_id=self._binding_key_id,
                    binding_hmac=_binding_hmac(self._binding_root, binding),
                    now=now,
                )
            )
            await uow.commit()
        return StepUpGrantView(
            step_up_grant_id=grant_id,
            expires_at=now + timedelta(seconds=_CEREMONY_SECONDS),
        )

    async def confirm(
        self,
        request: BoundActionRequest,
        context: OwnerRequestContext,
    ) -> StepUpGrantView:
        if self._local_authentication is None:
            raise PermissionError("confirmation_unavailable")
        _require_context(context)
        async with self._uow_factory() as uow:
            now = _aware_now(self._clock)
            await uow.admin_sessions.require_principal_in_uow(context.principal, now)
            try:
                prepared = await uow.prepared_mutations.require_for_session(
                    request.prepared_mutation_id,
                    context.principal.admin_session_id,
                    request.idempotency_key,
                    now=now,
                )
            except KeyError as error:
                raise PermissionError("prepared_mutation_required") from error
            if prepared.state != "open":
                raise PermissionError("prepared_mutation_required")
            authority = await uow.run_sync(
                lambda tx: _authority_for_prepared(
                    tx,
                    request.prepared_mutation_id,
                    context,
                    request.idempotency_key,
                )
            )
            _require_prepared_assurance(authority, AssuranceLevel.CONFIRMED)
            binding = authority.binding
            await uow.rollback()
        challenge = await self._local_authentication.start(
            AuthenticationRequest(
                subject_id=context.principal.subject_id,
                binding=binding,
                requested_assurance=AssuranceLevel.CONFIRMED,
            )
        )
        grant = await self._local_authentication.verify_owner_prepared_action(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response="CONFIRM",
                occurred_at=now,
            ),
            context.principal,
            request.prepared_mutation_id,
            request.idempotency_key,
        )
        return StepUpGrantView(step_up_grant_id=grant.grant_id, expires_at=grant.expires_at)

    async def verify_pin(
        self,
        request: PinChallengeRequest,
        context: OwnerRequestContext,
    ) -> StepUpGrantView:
        if type(request) is not PinChallengeRequest:
            raise TypeError("pin challenge request must be exact")
        _require_context(context)
        if self._local_authentication is None:
            raise PermissionError("pin_step_up_unavailable")
        async with self._uow_factory() as uow:
            now = _aware_now(self._clock)
            await uow.admin_sessions.require_principal_in_uow(context.principal, now)
            try:
                prepared = await uow.prepared_mutations.require_for_session(
                    request.prepared_mutation_id,
                    context.principal.admin_session_id,
                    request.idempotency_key,
                    now=now,
                )
            except KeyError as error:
                raise PermissionError("prepared_mutation_required") from error
            if prepared.state != "open":
                raise PermissionError("prepared_mutation_required")
            authority = await uow.run_sync(
                lambda tx: _authority_for_prepared(
                    tx,
                    request.prepared_mutation_id,
                    context,
                    request.idempotency_key,
                )
            )
            _require_prepared_assurance(authority, AssuranceLevel.PIN_VERIFIED)
            binding = authority.binding
            await uow.rollback()
        challenge = await self._local_authentication.start(
            AuthenticationRequest(
                subject_id=context.principal.subject_id,
                binding=binding,
                requested_assurance=AssuranceLevel.PIN_VERIFIED,
            )
        )
        grant = await self._local_authentication.verify_owner_prepared_action(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response=request.pin,
                occurred_at=now,
            ),
            context.principal,
            request.prepared_mutation_id,
            request.idempotency_key,
        )
        return StepUpGrantView(step_up_grant_id=grant.grant_id, expires_at=grant.expires_at)

    async def create_passkey_registration_options(
        self,
        request: PasskeyRegistrationOptionsRequest,
        context: OwnerRequestContext,
    ) -> PasskeyOptionsView:
        if type(request) is not PasskeyRegistrationOptionsRequest:
            raise TypeError("passkey registration options request must be exact")
        _require_context(context)
        if request.step_up_grant_id is None:
            raise PermissionError("passkey_registration_step_up_required")
        now = _aware_now(self._clock)
        await self._admit_loopback_auth_request(now)
        async with self._uow_factory() as uow:
            await uow.admin_sessions.require_principal_in_uow(context.principal, now)
            existing = await uow.webauthn_credentials.list_active_for_subject_in_uow(
                context.principal.household_id,
                context.principal.subject_id,
                now=now,
            )
            if len(existing) >= _MAX_PASSKEYS_PER_SUBJECT:
                raise PermissionError("passkey_limit_reached")
            await uow.rollback()
        binding = await self._preflight_credential_grant(
            grant_id=request.step_up_grant_id,
            context=context,
            idempotency_key=request.idempotency_key,
            action_name="credential.passkey.add",
            now=now,
        )
        reserved_credential_id = self._require_passkey_add_binding(
            binding,
            context=context,
            capability=request.capability,
            ceremony_id=request.ceremony_id,
        )
        user_handle = _user_handle(context.principal)
        challenge = secrets.token_bytes(32)
        options = self._verifier.registration_options(
            challenge=challenge,
            user_handle=user_handle,
            user_name=str(context.principal.subject_id),
            user_display_name="Tuntun Owner",
            exclude_credential_ids=tuple(credential.credential_id_bytes for credential in existing),
        )
        record = WebAuthnChallengeRecord(
            id=request.ceremony_id,
            purpose="registration",
            challenge_bytes=challenge,
            challenge_sha256=hashlib.sha256(challenge).digest(),
            public_key_options_json=options.public_key_options_json.encode("utf-8"),
            binding_json=canonical_bytes(binding),
            binding_hmac_key_id=self._binding_key_id,
            binding_hmac=_binding_hmac(self._binding_root, binding),
            snapshot_hmac_key_id=self._binding_key_id,
            snapshot_hmac=b"\0" * 32,
            household_id=context.principal.household_id,
            subject_id=context.principal.subject_id,
            credential_id=reserved_credential_id,
            prepared_mutation_id=None,
            auth_grant_id=request.step_up_grant_id,
            admin_session_id=context.principal.admin_session_id,
            idempotency_key=request.idempotency_key,
            access_mode=context.principal.access_mode,
            rp_id=self._rp.rp_id,
            origin=self._rp.origin,
            capability=request.capability,
            owner_generation=context.principal.owner_generation,
            profile_version=context.principal.profile_version,
            session_version=context.principal.session_version,
            issued_at=now,
            expires_at=now + timedelta(seconds=_CEREMONY_SECONDS),
            consumed_at=None,
        )
        record = _seal_webauthn_challenge(self._binding_root, record)
        async with self._uow_factory() as uow:
            await uow.admin_sessions.require_principal_in_uow(context.principal, now)
            await uow.run_sync(
                lambda tx: _reserve_webauthn_challenge_slot(
                    tx,
                    household_id=record.household_id,
                    now=now,
                )
            )
            await uow.run_sync(
                lambda tx: _require_passkey_registration_reservation_available(
                    tx,
                    ceremony_id=request.ceremony_id,
                    credential_id=reserved_credential_id,
                )
            )
            current_count = await uow.webauthn_credentials.active_count_for_subject_in_uow(
                context.principal.household_id,
                context.principal.subject_id,
                now=now,
            )
            if current_count >= _MAX_PASSKEYS_PER_SUBJECT:
                raise PermissionError("passkey_limit_reached")
            await uow.run_sync(
                lambda tx: _consume_credential_step_up_grant(
                    tx,
                    grant_id=request.step_up_grant_id,
                    context=context,
                    idempotency_key=request.idempotency_key,
                    action_name="credential.passkey.add",
                    resource_id=reserved_credential_id,
                    binding_root=self._binding_root,
                    binding_key_id=self._binding_key_id,
                    now=now,
                )
            )
            await uow.webauthn_challenges.insert_in_uow(record)
            await uow.commit()
        return PasskeyOptionsView(
            public_key_options_json_b64=_b64(record.public_key_options_json),
            expires_at=record.expires_at,
        )

    async def verify_passkey_registration(
        self,
        request: PasskeyRegistrationRequest,
        context: OwnerRequestContext,
    ) -> PasskeyView:
        if type(request) is not PasskeyRegistrationRequest:
            raise TypeError("passkey registration request must be exact")
        _require_context(context)
        if request.step_up_grant_id is None:
            raise PermissionError("passkey_registration_step_up_required")
        now = _aware_now(self._clock)
        await self._admit_loopback_auth_request(now)
        challenge = _challenge_from_client_data_b64(request.attestation.client_data_json_b64)
        challenge_hash = hashlib.sha256(challenge).digest()
        async with self._uow_factory() as uow:
            challenge_record = await uow.webauthn_challenges.find_open_by_challenge_hash_in_uow(
                "registration",
                challenge_hash,
                now=now,
            )
            await uow.rollback()
        binding = self._require_challenge_integrity(challenge_record)
        if binding is None:
            raise PermissionError("webauthn_challenge_snapshot_invalid")
        reserved_credential_id = self._require_registration_binding(
            challenge_record,
            binding,
            context,
            request,
        )
        verified = self._verifier.verify_registration(
            attestation=request.attestation,
            expected_challenge=challenge_record.challenge_bytes,
            expected_user_handle=_user_handle(context.principal),
        )
        now = _aware_now(self._clock)
        credential = WebAuthnCredentialRecord(
            id=reserved_credential_id,
            household_id=context.principal.household_id,
            subject_id=context.principal.subject_id,
            capability=cast(Any, challenge_record.capability),
            credential_id_bytes=verified.credential_id,
            credential_id_sha256=hashlib.sha256(verified.credential_id).digest(),
            public_key_cose=verified.public_key_cose,
            user_handle=_user_handle(context.principal),
            sign_count=verified.sign_count,
            transports=verified.transports,
            rp_id=self._rp.rp_id,
            origin=self._rp.origin,
            owner_generation=context.principal.owner_generation,
            profile_version=context.principal.profile_version,
            credential_version=1,
            aaguid=verified.aaguid,
            attestation_format=verified.attestation_format,
            device_type=verified.device_type,
            backed_up=verified.backed_up,
            created_at=now,
            last_used_at=None,
            revoked_at=None,
        )
        async with self._uow_factory() as uow:
            await uow.admin_sessions.require_principal_in_uow(context.principal, now)
            consumed = await uow.webauthn_challenges.consume_by_challenge_hash_in_uow(
                "registration",
                challenge_hash,
                now=now,
            )
            self._require_same_challenge(consumed, challenge_record)
            current_count = await uow.webauthn_credentials.active_count_for_subject_in_uow(
                context.principal.household_id,
                context.principal.subject_id,
                now=now,
            )
            if current_count >= _MAX_PASSKEYS_PER_SUBJECT:
                raise PermissionError("passkey_limit_reached")
            await uow.webauthn_credentials.insert_in_uow(credential)
            await uow.commit()
        return PasskeyView(
            credential_id=credential.id,
            capability=credential.capability,
            factor="passkey",
            created_at=credential.created_at,
            last_used_at=None,
        )

    async def revoke_passkey(
        self,
        credential_id: UUID,
        request: BoundMutationRequest,
        context: OwnerRequestContext,
    ) -> None:
        _require_context(context)
        if type(request) is not BoundMutationRequest or request.step_up_grant_id is None:
            raise PermissionError("passkey_revoke_step_up_required")
        now = _aware_now(self._clock)
        async with self._uow_factory() as uow:
            await uow.admin_sessions.require_principal_in_uow(context.principal, now)
            await uow.run_sync(
                lambda tx: _consume_credential_step_up_grant(
                    tx,
                    grant_id=request.step_up_grant_id,
                    context=context,
                    idempotency_key=request.idempotency_key,
                    action_name="credential.passkey.revoke",
                    resource_id=credential_id,
                    binding_root=self._binding_root,
                    binding_key_id=self._binding_key_id,
                    now=now,
                )
            )
            await uow.run_sync(
                lambda tx: _require_recoverable_passkey_revocation(
                    tx,
                    credential_id=credential_id,
                    context=context,
                    relying_party=self._rp,
                )
            )
            await uow.webauthn_credentials.revoke_in_uow(
                credential_id,
                context.principal.household_id,
                revoked_at=now,
            )
            await uow.run_sync(
                lambda tx: _revoke_webauthn_credential_sessions(
                    tx,
                    credential_id=credential_id,
                    household_id=context.principal.household_id,
                    now=now,
                )
            )
            await uow.commit()

    async def set_pin(
        self,
        request: PinSetRequest,
        context: OwnerRequestContext,
    ) -> CredentialStatusView:
        if type(request) is not PinSetRequest:
            raise TypeError("pin set request must be exact")
        _require_context(context)
        if self._local_authentication is None:
            raise PermissionError("pin_setup_unavailable")
        if request.step_up_grant_id is None:
            raise PermissionError("pin_setup_step_up_required")
        now = _aware_now(self._clock)
        binding = await self._preflight_credential_grant(
            grant_id=request.step_up_grant_id,
            context=context,
            idempotency_key=request.idempotency_key,
            action_name="credential.pin.change",
            now=now,
        )
        previous_status = await self._credential_status(context)
        await self._local_authentication.replace_owner_credentials(
            context.principal,
            request.step_up_grant_id,
            binding,
            factor="pin",
            secrets_=(request.pin,),
        )
        return CredentialStatusView(
            pin_configured=True,
            passkey_count=previous_status.passkey_count,
            recovery_codes_remaining=previous_status.recovery_codes_remaining,
        )

    async def rotate_recovery_codes(
        self,
        request: BoundMutationRequest,
        context: OwnerRequestContext,
    ) -> OneTimeRecoveryCodesView:
        if type(request) is not BoundMutationRequest:
            raise TypeError("recovery rotation request must be exact")
        _require_context(context)
        if self._local_authentication is None:
            raise PermissionError("recovery_codes_unavailable")
        if request.step_up_grant_id is None:
            raise PermissionError("recovery_rotation_step_up_required")
        now = _aware_now(self._clock)
        binding = await self._preflight_credential_grant(
            grant_id=request.step_up_grant_id,
            context=context,
            idempotency_key=request.idempotency_key,
            action_name="credential.recovery.rotate",
            now=now,
        )
        recovery_codes = _new_recovery_codes()
        await self._local_authentication.replace_owner_credentials(
            context.principal,
            request.step_up_grant_id,
            binding,
            factor="recovery",
            secrets_=recovery_codes,
        )
        return OneTimeRecoveryCodesView(recovery_codes=recovery_codes)

    async def passkeys(self, context: OwnerRequestContext) -> PasskeyListView:
        _require_context(context)
        now = _aware_now(self._clock)
        async with self._uow_factory() as uow:
            await self.require_current_in_uow(uow, context, now)
            records = await uow.webauthn_credentials.list_active_for_subject_in_uow(
                context.principal.household_id,
                context.principal.subject_id,
                now=now,
            )
            await uow.commit()
        return PasskeyListView(
            passkeys=tuple(
                PasskeyView(
                    credential_id=record.id,
                    capability=record.capability,
                    factor="passkey",
                    created_at=record.created_at,
                    last_used_at=record.last_used_at,
                )
                for record in records
            )
        )

    def _verify_assertion(
        self,
        assertion: Any,
        challenge: bytes,
        credential: WebAuthnCredentialRecord,
    ) -> Any:
        try:
            return self._verifier.verify_assertion(
                assertion=assertion,
                expected_challenge=challenge,
                credential=StoredWebAuthnCredential(
                    credential_id=credential.credential_id_bytes,
                    public_key_cose=credential.public_key_cose,
                    current_sign_count=credential.sign_count,
                    user_handle=credential.user_handle,
                ),
            )
        except WebAuthnCeremonyRejected as error:
            raise PermissionError("webauthn_assertion_rejected") from error

    def _require_challenge_integrity(
        self,
        challenge: WebAuthnChallengeRecord,
    ) -> ActionBinding | None:
        try:
            options = json.loads(challenge.public_key_options_json.decode("utf-8"))
            option_challenge = (
                None
                if type(options) is not dict or type(options.get("challenge")) is not str
                else _decode_b64url(str(options["challenge"]))
            )
            binding_fields = (
                challenge.binding_json,
                challenge.binding_hmac_key_id,
                challenge.binding_hmac,
            )
            binding_absent = all(value is None for value in binding_fields)
            binding_complete = all(value is not None for value in binding_fields)
            if (
                option_challenge != challenge.challenge_bytes
                or not hmac.compare_digest(
                    challenge.challenge_sha256,
                    hashlib.sha256(challenge.challenge_bytes).digest(),
                )
                or challenge.snapshot_hmac_key_id != self._binding_key_id
                or not hmac.compare_digest(
                    challenge.snapshot_hmac,
                    _challenge_snapshot_hmac(self._binding_root, challenge),
                )
                or (challenge.purpose == "login" and not binding_absent)
                or (challenge.purpose != "login" and not binding_complete)
            ):
                raise PermissionError("webauthn_challenge_snapshot_invalid")
            if binding_absent:
                return None
            binding = _binding_from_blob(challenge.binding_json)
            if (
                challenge.binding_hmac_key_id != self._binding_key_id
                or challenge.binding_hmac is None
                or not hmac.compare_digest(
                    challenge.binding_hmac,
                    _binding_hmac(self._binding_root, binding),
                )
            ):
                raise PermissionError("webauthn_challenge_snapshot_invalid")
            return binding
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as error:
            raise PermissionError("webauthn_challenge_snapshot_invalid") from error

    def _require_login_binding(
        self,
        challenge: WebAuthnChallengeRecord,
        credential: WebAuthnCredentialRecord,
    ) -> None:
        if (
            challenge.household_id != credential.household_id
            or challenge.capability != "owner_admin"
            or credential.capability != "owner_admin"
            or challenge.access_mode != "loopback"
            or challenge.rp_id != self._rp.rp_id
            or challenge.origin != self._rp.origin
            or credential.rp_id != self._rp.rp_id
            or credential.origin != self._rp.origin
            or challenge.owner_generation != credential.owner_generation
            or challenge.profile_version != credential.profile_version
        ):
            raise PermissionError("webauthn_login_binding_mismatch")

    def _require_step_up_binding(
        self,
        challenge: WebAuthnChallengeRecord,
        credential: WebAuthnCredentialRecord,
        context: OwnerRequestContext,
        request: BoundPasskeyAssertionRequest,
    ) -> None:
        if (
            challenge.prepared_mutation_id != request.prepared_mutation_id
            or challenge.idempotency_key != request.idempotency_key
            or challenge.household_id != context.principal.household_id
            or challenge.subject_id != context.principal.subject_id
            or credential.household_id != context.principal.household_id
            or credential.subject_id != context.principal.subject_id
            or credential.capability != "owner_admin"
            or challenge.capability != "owner_admin"
            or challenge.access_mode != context.principal.access_mode
            or challenge.rp_id != self._rp.rp_id
            or challenge.origin != self._rp.origin
            or credential.rp_id != self._rp.rp_id
            or credential.origin != self._rp.origin
            or challenge.owner_generation != context.principal.owner_generation
            or challenge.profile_version != context.principal.profile_version
            or challenge.session_version != context.principal.session_version
            or challenge.admin_session_id != context.principal.admin_session_id
        ):
            raise PermissionError("webauthn_step_up_binding_mismatch")

    def _require_registration_binding(
        self,
        challenge: WebAuthnChallengeRecord,
        binding: ActionBinding,
        context: OwnerRequestContext,
        request: PasskeyRegistrationRequest,
    ) -> UUID:
        if (
            challenge.household_id != context.principal.household_id
            or challenge.subject_id != context.principal.subject_id
            or challenge.owner_generation != context.principal.owner_generation
            or challenge.profile_version != context.principal.profile_version
            or challenge.session_version != context.principal.session_version
            or challenge.admin_session_id != context.principal.admin_session_id
            or challenge.auth_grant_id != request.step_up_grant_id
            or challenge.credential_id is None
            or request.idempotency_key != challenge.idempotency_key
            or challenge.access_mode != context.principal.access_mode
            or challenge.rp_id != self._rp.rp_id
            or challenge.origin != self._rp.origin
        ):
            raise PermissionError("webauthn_registration_binding_mismatch")
        credential_id = self._require_passkey_add_binding(
            binding,
            context=context,
            capability=challenge.capability,
            ceremony_id=challenge.id,
        )
        if challenge.credential_id != credential_id:
            raise PermissionError("webauthn_registration_binding_mismatch")
        return credential_id

    def _require_passkey_add_binding(
        self,
        binding: ActionBinding,
        *,
        context: OwnerRequestContext,
        capability: object,
        ceremony_id: UUID,
    ) -> UUID:
        credential_id = binding.resource_id
        if capability != "owner_admin" or credential_id is None:
            raise PermissionError("passkey_registration_action_binding_mismatch")
        try:
            self._parameters.require(
                binding,
                action_name="credential.passkey.add",
                resource_type="credential",
                resource_id=credential_id,
                actor_id=context.principal.subject_id,
                parameters={
                    "capability": capability,
                    "ceremony_id": str(ceremony_id),
                    "credential_id": str(credential_id),
                },
            )
        except PermissionError as error:
            raise PermissionError("passkey_registration_action_binding_mismatch") from error
        return credential_id

    def _require_same_challenge(
        self,
        current: WebAuthnChallengeRecord,
        snapshot: WebAuthnChallengeRecord,
    ) -> None:
        self._require_challenge_integrity(current)
        if (
            current.id != snapshot.id
            or not hmac.compare_digest(current.challenge_bytes, snapshot.challenge_bytes)
            or not hmac.compare_digest(current.challenge_sha256, snapshot.challenge_sha256)
            or not hmac.compare_digest(current.snapshot_hmac, snapshot.snapshot_hmac)
        ):
            raise PermissionError("webauthn_challenge_replay")

    async def _load_single_current_owner(self, now: datetime) -> tuple[_CurrentOwner, int]:
        def read(tx: UnitOfWorkProtocol) -> tuple[_CurrentOwner, int]:
            owner = _single_current_owner(tx, now)
            generation = read_current_owner_recovery_epoch_in_tx(
                tx, household_id=owner.household_id, subject_id=owner.subject_id
            )
            return owner, generation

        async with self._uow_factory() as uow:
            captured = cast(tuple[_CurrentOwner, int], await uow.run_sync(read))
            await uow.commit()
            return captured

    async def _admit_loopback_auth_request(self, now: datetime) -> None:
        async with self._uow_factory() as uow:
            await uow.run_sync(
                lambda tx: _admit_webauthn_request(
                    tx,
                    source_bucket_sha256=_LOOPBACK_RATE_SOURCE_BUCKET,
                    now=now,
                )
            )
            await uow.commit()

    async def _preflight_credential_grant(
        self,
        *,
        grant_id: UUID,
        context: OwnerRequestContext,
        idempotency_key: UUID,
        action_name: str,
        now: datetime,
    ) -> ActionBinding:
        async with self._uow_factory() as uow:
            await uow.admin_sessions.require_principal_in_uow(context.principal, now)
            grant = cast(
                _CredentialStepUpGrant,
                await uow.run_sync(
                    lambda tx: _require_credential_step_up_grant(
                        tx,
                        grant_id=grant_id,
                        context=context,
                        idempotency_key=idempotency_key,
                        action_name=action_name,
                        resource_id=None,
                        binding_root=self._binding_root,
                        binding_key_id=self._binding_key_id,
                        now=now,
                        require_non_null_resource=action_name == "credential.passkey.add",
                    )
                ),
            )
            await uow.rollback()
        return grant.binding

    async def _credential_status(self, context: OwnerRequestContext) -> CredentialStatusView:
        now = _aware_now(self._clock)
        async with self._uow_factory() as uow:
            await uow.admin_sessions.require_principal_in_uow(context.principal, now)
            pin_count, passkey_count, recovery_count = await uow.run_sync(
                lambda tx: _current_credential_counts(
                    tx,
                    context=context,
                    relying_party=self._rp,
                    now=now,
                )
            )
            await uow.rollback()
        return CredentialStatusView(
            pin_configured=pin_count == 1,
            passkey_count=passkey_count,
            recovery_codes_remaining=recovery_count,
        )


def build_production_owner_auth_ports(
    *,
    uow_factory: _UowFactory,
    clock: _Clock,
    relying_party: WebAuthnRelyingParty,
    local_authentication: LocalAuthenticationService | None,
    binding_root: bytes,
    binding_key_id: str,
) -> Any:
    service = ProductionOwnerPasskeyAuthService(
        uow_factory=uow_factory,
        clock=clock,
        relying_party=relying_party,
        local_authentication=local_authentication,
        binding_root=binding_root,
        binding_key_id=binding_key_id,
    )
    from tuntun_core.api.owner_auth import (
        LoopbackProofVerifierPort,
        OwnerAuthPorts,
        OwnerCredentialPort,
        OwnerLoginPort,
        OwnerSessionAuthorityPort,
        OwnerStepUpPort,
    )

    return OwnerAuthPorts(
        login=cast(OwnerLoginPort, service),
        loopback_proofs=cast(LoopbackProofVerifierPort, service),
        sessions=cast(OwnerSessionAuthorityPort, service),
        step_up=cast(OwnerStepUpPort, service),
        credentials=cast(OwnerCredentialPort, service),
    )


def _admit_webauthn_request(
    tx: UnitOfWorkProtocol,
    *,
    source_bucket_sha256: bytes,
    now: datetime,
) -> None:
    if type(source_bucket_sha256) is not bytes or len(source_bucket_sha256) != 32:
        raise ValueError("webauthn rate source bucket must be a SHA-256 digest")
    now_text = utc_storage(now)
    retention_cutoff = utc_storage(now - _AUTH_RATE_ROW_RETENTION)
    tx.exec_driver_sql(
        "DELETE FROM webauthn_rate_limits WHERE source_bucket_sha256 IN "
        "(SELECT source_bucket_sha256 FROM webauthn_rate_limits "
        "WHERE last_request_at<? ORDER BY last_request_at LIMIT ?)",
        (retention_cutoff, _RATE_CLEANUP_BATCH),
    )
    row = (
        tx.exec_driver_sql(
            "SELECT window_started_at,last_request_at,request_count "
            "FROM webauthn_rate_limits WHERE source_bucket_sha256=?",
            (source_bucket_sha256,),
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        tx.exec_driver_sql(
            "INSERT INTO webauthn_rate_limits "
            "(source_bucket_sha256,window_started_at,last_request_at,request_count) "
            "VALUES (?,?,?,1)",
            (source_bucket_sha256, now_text, now_text),
        )
        return
    try:
        window_started_at = parse_utc_storage(str(row["window_started_at"]))
        last_request_at = parse_utc_storage(str(row["last_request_at"]))
    except (TypeError, ValueError) as error:
        raise PermissionError("webauthn_rate_limit_state_invalid") from error
    request_count = row["request_count"]
    if (
        type(request_count) is not int
        or not 1 <= request_count <= _AUTH_RATE_LIMIT
        or last_request_at < window_started_at
    ):
        raise PermissionError("webauthn_rate_limit_state_invalid")
    if now < last_request_at:
        raise PermissionError("webauthn_rate_limit_clock_rollback")
    if now >= window_started_at + _AUTH_RATE_WINDOW:
        next_window = now_text
        next_count = 1
    else:
        if request_count >= _AUTH_RATE_LIMIT:
            raise PermissionError("webauthn_rate_limited")
        next_window = utc_storage(window_started_at)
        next_count = request_count + 1
    changed = tx.exec_driver_sql(
        "UPDATE webauthn_rate_limits SET window_started_at=?,last_request_at=?,request_count=? "
        "WHERE source_bucket_sha256=? AND window_started_at=? AND last_request_at=? "
        "AND request_count=?",
        (
            next_window,
            now_text,
            next_count,
            source_bucket_sha256,
            utc_storage(window_started_at),
            utc_storage(last_request_at),
            request_count,
        ),
    ).rowcount
    if changed != 1:
        raise PermissionError("webauthn_rate_limit_race")


def _require_webauthn_challenge_slot(
    tx: UnitOfWorkProtocol,
    *,
    household_id: UUID,
    now: datetime,
) -> None:
    now_text = utc_storage(now)
    rows = (
        tx.exec_driver_sql(
            "SELECT expires_at FROM webauthn_challenges "
            "WHERE household_id=? AND consumed_at IS NULL AND expires_at>? "
            "ORDER BY expires_at LIMIT ?",
            (str(household_id), now_text, _MAX_OPEN_WEBAUTHN_CHALLENGES + 1),
        )
        .mappings()
        .all()
    )
    try:
        expiries = tuple(parse_utc_storage(str(row["expires_at"])) for row in rows)
    except (TypeError, ValueError) as error:
        raise PermissionError("webauthn_challenge_quota_state_invalid") from error
    if any(expires_at <= now for expires_at in expiries):
        raise PermissionError("webauthn_challenge_quota_state_invalid")
    if len(expiries) >= _MAX_OPEN_WEBAUTHN_CHALLENGES:
        raise PermissionError("webauthn_challenge_quota_exceeded")


def _reserve_webauthn_challenge_slot(
    tx: UnitOfWorkProtocol,
    *,
    household_id: UUID,
    now: datetime,
) -> None:
    now_text = utc_storage(now)
    tx.exec_driver_sql(
        "DELETE FROM webauthn_challenges WHERE id IN "
        "(SELECT challenge.id FROM webauthn_challenges AS challenge "
        "WHERE challenge.expires_at<=? "
        "AND NOT EXISTS (SELECT 1 FROM owner_lockout_runs AS run "
        "WHERE run.registration_challenge_id=challenge.id) "
        "AND NOT EXISTS (SELECT 1 FROM owner_lockout_login_evidence AS evidence "
        "WHERE evidence.login_challenge_id=challenge.id) "
        "AND NOT EXISTS (SELECT 1 FROM owner_lockout_qualifications AS qualification "
        "WHERE qualification.login_challenge_id=challenge.id) "
        "AND NOT EXISTS (SELECT 1 FROM owner_lockout_retirement_snapshots AS snapshot, "
        "json_each(CAST(snapshot.members_json AS TEXT), '$.members') AS member "
        "WHERE json_extract(member.value, '$.kind')='webauthn_challenges' "
        "AND json_extract(member.value, '$.locator')=challenge.id) "
        "ORDER BY challenge.expires_at LIMIT ?)",
        (now_text, _CHALLENGE_CLEANUP_BATCH),
    )
    _require_webauthn_challenge_slot(tx, household_id=household_id, now=now)


def _require_passkey_registration_reservation_available(
    tx: UnitOfWorkProtocol,
    *,
    ceremony_id: UUID,
    credential_id: UUID,
) -> None:
    reserved = (
        tx.exec_driver_sql(
            "SELECT id,credential_id FROM webauthn_challenges "
            "WHERE id=? OR credential_id=? LIMIT 1",
            (str(ceremony_id), str(credential_id)),
        )
        .mappings()
        .one_or_none()
    )
    if reserved is not None and str(reserved["id"]) == str(ceremony_id):
        raise PermissionError("webauthn_registration_ceremony_replayed")
    if reserved is not None:
        raise PermissionError("webauthn_registration_credential_reserved")
    if (
        tx.exec_driver_sql(
            "SELECT 1 FROM webauthn_credentials WHERE id=?",
            (str(credential_id),),
        ).scalar_one_or_none()
        is not None
    ):
        raise PermissionError("webauthn_registration_credential_reserved")


def _current_credential_counts(
    tx: UnitOfWorkProtocol,
    *,
    context: OwnerRequestContext,
    relying_party: WebAuthnRelyingParty,
    now: datetime,
) -> tuple[int, int, int]:
    principal = context.principal
    passkey_count = tx.exec_driver_sql(
        "SELECT count(*) FROM webauthn_credentials "
        "WHERE household_id=? AND subject_id=? AND capability='owner_admin' "
        "AND owner_generation=? AND profile_version=? AND rp_id=? AND origin=? "
        "AND revoked_at IS NULL AND created_at<=?",
        (
            str(principal.household_id),
            str(principal.subject_id),
            principal.owner_generation,
            principal.profile_version,
            relying_party.rp_id,
            relying_party.origin,
            utc_storage(now),
        ),
    ).scalar_one()
    rows = (
        tx.exec_driver_sql(
            "SELECT credential.factor,count(*) AS credential_count "
            "FROM auth_credentials AS credential "
            "JOIN subjects AS subject ON subject.id=credential.subject_id "
            "AND subject.household_id=credential.household_id "
            "WHERE credential.household_id=? AND credential.subject_id=? "
            "AND credential.capability='owner_admin' AND credential.active=1 "
            "AND credential.revoked_at IS NULL "
            "AND credential.authority_generation=subject.authority_generation "
            "AND subject.active=1 AND subject.revoked_at IS NULL "
            "AND credential.created_at<=? AND credential.factor IN ('pin','recovery') "
            "GROUP BY credential.factor",
            (str(principal.household_id), str(principal.subject_id), utc_storage(now)),
        )
        .mappings()
        .all()
    )
    local_counts = {str(row["factor"]): row["credential_count"] for row in rows}
    pin_count = local_counts.get("pin", 0)
    recovery_count = local_counts.get("recovery", 0)
    if (
        type(passkey_count) is not int
        or not 0 <= passkey_count <= _MAX_PASSKEYS_PER_SUBJECT
        or type(pin_count) is not int
        or pin_count not in {0, 1}
        or type(recovery_count) is not int
        or not 0 <= recovery_count <= 32
    ):
        raise PermissionError("credential_status_state_invalid")
    return pin_count, passkey_count, recovery_count


def _new_recovery_codes() -> tuple[str, ...]:
    codes: set[str] = set()
    while len(codes) < _RECOVERY_CODE_COUNT:
        codes.add(secrets.token_urlsafe(_RECOVERY_CODE_BYTES))
    return tuple(sorted(codes))


def _insert_loopback_proof(
    tx: UnitOfWorkProtocol,
    admin_session_id: UUID,
    token: str,
    nonce: str,
    proof_key_json: bytes,
    now: datetime,
) -> None:
    tx.exec_driver_sql(
        "INSERT INTO loopback_session_proofs "
        "(token_sha256,admin_session_id,proof_public_key_p256_jwk_json,current_nonce_sha256,"
        "issued_at,nonce_issued_at,revoked_at) VALUES (?,?,?,?,?,?,NULL)",
        (
            hashlib.sha256(token.encode("ascii")).digest(),
            str(admin_session_id),
            proof_key_json,
            hashlib.sha256(nonce.encode("ascii")).digest(),
            utc_storage(now),
            utc_storage(now),
        ),
    )


def _insert_webauthn_session_authority(
    tx: UnitOfWorkProtocol,
    *,
    principal: AdminSessionPrincipal,
    credential: WebAuthnCredentialRecord,
    now: datetime,
) -> None:
    if (
        credential.household_id != principal.household_id
        or credential.subject_id != principal.subject_id
        or credential.owner_generation != principal.owner_generation
        or credential.profile_version != principal.profile_version
        or credential.capability != "owner_admin"
        or credential.revoked_at is not None
    ):
        raise PermissionError("webauthn_session_credential_not_current")
    changed = tx.exec_driver_sql(
        "INSERT INTO webauthn_session_authorities "
        "(admin_session_id,credential_id,credential_version,created_at) VALUES (?,?,?,?)",
        (
            str(principal.admin_session_id),
            str(credential.id),
            credential.credential_version,
            utc_storage(now),
        ),
    ).rowcount
    if changed != 1:
        raise RuntimeError("webauthn_session_authority_insert_lost_ownership")


def _require_no_unqualified_lockout_proof(tx: UnitOfWorkProtocol, admin_session_id: UUID) -> None:
    if (
        tx.exec_driver_sql(
            "SELECT 1 FROM webauthn_session_authorities AS authority "
            "JOIN owner_lockout_runs AS run ON run.reserved_credential_id=authority.credential_id "
            "WHERE authority.admin_session_id=? LIMIT 1",
            (str(admin_session_id),),
        ).fetchone()
        is not None
    ):
        raise PermissionError("owner_lockout_qualifier_required")
    if (
        tx.exec_driver_sql(
            "SELECT 1 FROM owner_lockout_login_evidence WHERE admin_session_id=? LIMIT 1",
            (str(admin_session_id),),
        ).fetchone()
        is not None
    ):
        raise PermissionError("owner_lockout_qualifier_required")


def _load_loopback_proof(
    tx: UnitOfWorkProtocol,
    token_sha256: bytes,
    now: datetime,
) -> dict[str, Any]:
    row = (
        tx.exec_driver_sql(
            "SELECT p.proof_public_key_p256_jwk_json,p.current_nonce_sha256,"
            "s.id,s.household_id,s.subject_id,s.owner_generation,s.profile_version,"
            "s.session_version,s.access_mode,s.authenticated_at,s.idle_expires_at,"
            "s.absolute_expires_at "
            "FROM loopback_session_proofs AS p "
            "JOIN admin_sessions AS s ON s.id=p.admin_session_id "
            "WHERE p.token_sha256=? AND p.revoked_at IS NULL AND s.revoked_at IS NULL",
            (token_sha256,),
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise PermissionError("loopback_token_required")
    data = dict(row)
    principal = AdminSessionPrincipal(
        admin_session_id=UUID(str(data["id"])),
        household_id=UUID(str(data["household_id"])),
        subject_id=UUID(str(data["subject_id"])),
        owner_generation=int(data["owner_generation"]),
        profile_version=int(data["profile_version"]),
        session_version=int(data["session_version"]),
        access_mode=cast(Any, data["access_mode"]),
        authenticated_at=parse_utc_storage(str(data["authenticated_at"])),
        idle_expires_at=parse_utc_storage(str(data["idle_expires_at"])),
        absolute_expires_at=parse_utc_storage(str(data["absolute_expires_at"])),
    )
    if principal.idle_expires_at <= now or principal.absolute_expires_at <= now:
        raise PermissionError("loopback_session_expired")
    proof_key = data["proof_public_key_p256_jwk_json"]
    nonce_hash = data["current_nonce_sha256"]
    if not isinstance(proof_key, bytes) or not isinstance(nonce_hash, bytes):
        raise PermissionError("loopback_proof_state_invalid")
    return {
        "principal": principal,
        "proof_public_key_p256_jwk_json": proof_key,
        "current_nonce_sha256": nonce_hash,
        "absolute_expires_at": principal.absolute_expires_at,
    }


def _rotate_loopback_nonce(
    tx: UnitOfWorkProtocol,
    *,
    token_hash: bytes,
    current_nonce_sha256: bytes,
    next_nonce: str,
    jti_sha256: bytes,
    now: datetime,
    expires_at: datetime,
) -> None:
    try:
        tx.exec_driver_sql(
            "INSERT INTO loopback_dpop_replays "
            "(jti_sha256,token_sha256,seen_at,expires_at) VALUES (?,?,?,?)",
            (jti_sha256, token_hash, utc_storage(now), utc_storage(expires_at)),
        )
    except IntegrityError as error:
        raise PermissionError("loopback_dpop_replay") from error
    changed = tx.exec_driver_sql(
        "UPDATE loopback_session_proofs SET current_nonce_sha256=?,nonce_issued_at=? "
        "WHERE token_sha256=? AND current_nonce_sha256=? AND revoked_at IS NULL",
        (
            hashlib.sha256(next_nonce.encode("ascii")).digest(),
            utc_storage(now),
            token_hash,
            current_nonce_sha256,
        ),
    ).rowcount
    if changed != 1:
        raise PermissionError("loopback_nonce_replay")


def _revoke_loopback_proof(
    tx: UnitOfWorkProtocol,
    token_hash: bytes,
    now: datetime,
) -> UUID:
    row = (
        tx.exec_driver_sql(
            "UPDATE loopback_session_proofs SET revoked_at=? "
            "WHERE token_sha256=? AND revoked_at IS NULL RETURNING admin_session_id",
            (utc_storage(now), token_hash),
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise PermissionError("loopback_token_required")
    return UUID(str(row["admin_session_id"]))


def _require_webauthn_session_authority(
    tx: UnitOfWorkProtocol,
    *,
    principal: AdminSessionPrincipal,
    relying_party: WebAuthnRelyingParty,
    now: datetime,
) -> None:
    current = tx.exec_driver_sql(
        "SELECT 1 FROM webauthn_session_authorities AS authority "
        "JOIN webauthn_credentials AS credential ON credential.id=authority.credential_id "
        "WHERE authority.admin_session_id=? "
        "AND authority.credential_version=credential.credential_version "
        "AND authority.created_at<=? AND credential.revoked_at IS NULL "
        "AND credential.capability='owner_admin' "
        "AND credential.household_id=? AND credential.subject_id=? "
        "AND credential.owner_generation=? AND credential.profile_version=? "
        "AND credential.rp_id=? AND credential.origin=?",
        (
            str(principal.admin_session_id),
            utc_storage(now),
            str(principal.household_id),
            str(principal.subject_id),
            principal.owner_generation,
            principal.profile_version,
            relying_party.rp_id,
            relying_party.origin,
        ),
    ).scalar_one_or_none()
    if current != 1:
        raise PermissionError("webauthn_session_credential_not_current")


def _revoke_webauthn_credential_sessions(
    tx: UnitOfWorkProtocol,
    *,
    credential_id: UUID,
    household_id: UUID,
    now: datetime,
) -> None:
    now_text = utc_storage(now)
    session_selector = (
        "SELECT authority.admin_session_id FROM webauthn_session_authorities AS authority "
        "JOIN admin_sessions AS session ON session.id=authority.admin_session_id "
        "WHERE authority.credential_id=? AND session.household_id=?"
    )
    tx.exec_driver_sql(
        "UPDATE loopback_session_proofs SET revoked_at=? "
        f"WHERE revoked_at IS NULL AND admin_session_id IN ({session_selector})",
        (now_text, str(credential_id), str(household_id)),
    )
    tx.exec_driver_sql(
        "UPDATE admin_sessions SET revoked_at=?,session_version=session_version+1 "
        f"WHERE revoked_at IS NULL AND id IN ({session_selector})",
        (now_text, str(credential_id), str(household_id)),
    )


def _require_recoverable_passkey_revocation(
    tx: UnitOfWorkProtocol,
    *,
    credential_id: UUID,
    context: OwnerRequestContext,
    relying_party: WebAuthnRelyingParty,
) -> None:
    target = (
        tx.exec_driver_sql(
            "SELECT subject_id,capability,owner_generation,profile_version,rp_id,origin "
            "FROM webauthn_credentials "
            "WHERE id=? AND household_id=? AND revoked_at IS NULL",
            (str(credential_id), str(context.principal.household_id)),
        )
        .mappings()
        .one_or_none()
    )
    if target is None:
        raise PermissionError("webauthn_credential_not_active")
    is_current_owner_passkey = (
        target["capability"] == "owner_admin"
        and target["subject_id"] == str(context.principal.subject_id)
        and target["owner_generation"] == context.principal.owner_generation
        and target["profile_version"] == context.principal.profile_version
        and target["rp_id"] == relying_party.rp_id
        and target["origin"] == relying_party.origin
    )
    if not is_current_owner_passkey:
        return
    remaining = tx.exec_driver_sql(
        "SELECT count(*) FROM webauthn_credentials "
        "WHERE household_id=? AND subject_id=? AND capability='owner_admin' "
        "AND owner_generation=? AND profile_version=? AND rp_id=? AND origin=? "
        "AND revoked_at IS NULL",
        (
            str(context.principal.household_id),
            str(context.principal.subject_id),
            context.principal.owner_generation,
            context.principal.profile_version,
            relying_party.rp_id,
            relying_party.origin,
        ),
    ).scalar_one()
    if type(remaining) is not int or remaining <= 1:
        raise PermissionError("last_owner_passkey_required")


def _require_login_options_authority(
    tx: UnitOfWorkProtocol,
    *,
    owner: _CurrentOwner,
    recovery_generation: int,
    now: datetime,
) -> None:
    current_owner = _single_current_owner(tx, now)
    # Worker results use sealed data-record types; compare authority fields,
    # not class-sensitive dataclass equality across the async boundary.
    if (
        current_owner.household_id != owner.household_id
        or current_owner.subject_id != owner.subject_id
        or current_owner.owner_generation != owner.owner_generation
        or current_owner.profile_version != owner.profile_version
    ):
        raise PermissionError("current_owner_authority_required")
    current = read_current_owner_recovery_epoch_in_tx(
        tx, household_id=owner.household_id, subject_id=owner.subject_id
    )
    if current != recovery_generation:
        raise PermissionError("owner_lockout_recovery_generation_changed")


def _single_current_owner(tx: UnitOfWorkProtocol, now: datetime) -> _CurrentOwner:
    rows = (
        tx.exec_driver_sql(
            "SELECT owner.household_id,owner.subject_id,owner.owner_generation,subject.version "
            "FROM current_owner_authority AS owner "
            "JOIN subjects AS subject ON subject.household_id=owner.household_id "
            "AND subject.id=owner.subject_id AND subject.profile_class='owner' "
            "AND subject.active=1 AND subject.revoked_at IS NULL "
            "WHERE owner.changed_at<=?",
            (utc_storage(now),),
        )
        .mappings()
        .fetchall()
    )
    if len(rows) != 1:
        raise PermissionError("current_owner_authority_required")
    row = rows[0]
    return _CurrentOwner(
        household_id=UUID(str(row["household_id"])),
        subject_id=UUID(str(row["subject_id"])),
        owner_generation=int(row["owner_generation"]),
        profile_version=int(row["version"]),
    )


def _require_no_unrecorded_lockout_login(tx: UnitOfWorkProtocol, credential_id: UUID) -> None:
    if (
        tx.exec_driver_sql(
            "SELECT 1 FROM owner_lockout_runs WHERE reserved_credential_id=? LIMIT 1",
            (str(credential_id),),
        ).fetchone()
        is not None
    ):
        raise PermissionError("owner_lockout_login_recorder_required")


def _require_current_owner_credential(
    tx: UnitOfWorkProtocol,
    credential: WebAuthnCredentialRecord,
    now: datetime,
) -> None:
    row = tx.exec_driver_sql(
        "SELECT 1 FROM current_owner_authority AS owner "
        "JOIN subjects AS subject ON subject.household_id=owner.household_id "
        "AND subject.id=owner.subject_id "
        "WHERE owner.household_id=? AND owner.subject_id=? "
        "AND owner.owner_generation=? AND owner.changed_at<=? "
        "AND subject.profile_class='owner' AND subject.active=1 "
        "AND subject.revoked_at IS NULL AND subject.version=?",
        (
            str(credential.household_id),
            str(credential.subject_id),
            credential.owner_generation,
            utc_storage(now),
            credential.profile_version,
        ),
    ).scalar_one_or_none()
    if row != 1:
        raise PermissionError("current_owner_authority_required")


def _consume_credential_step_up_grant(
    tx: UnitOfWorkProtocol,
    *,
    grant_id: UUID,
    context: OwnerRequestContext,
    idempotency_key: UUID,
    action_name: str,
    resource_id: UUID | None,
    binding_root: bytes,
    binding_key_id: str,
    now: datetime,
) -> None:
    grant = _require_credential_step_up_grant(
        tx,
        grant_id=grant_id,
        context=context,
        idempotency_key=idempotency_key,
        action_name=action_name,
        resource_id=resource_id,
        binding_root=binding_root,
        binding_key_id=binding_key_id,
        now=now,
    )
    changed = tx.exec_driver_sql(
        "UPDATE authentication_grants SET consumed_at=? "
        "WHERE id=? AND consumed_at IS NULL AND subject_authority_generation=? "
        "AND revoked_at IS NULL",
        (utc_storage(now), str(grant.grant_id), grant.subject_authority_generation),
    ).rowcount
    if changed != 1:
        raise PermissionError("auth_grant_already_consumed")


def _require_credential_step_up_grant(
    tx: UnitOfWorkProtocol,
    *,
    grant_id: UUID,
    context: OwnerRequestContext,
    idempotency_key: UUID,
    action_name: str,
    resource_id: UUID | None,
    binding_root: bytes,
    binding_key_id: str,
    now: datetime,
    require_non_null_resource: bool = False,
) -> _CredentialStepUpGrant:
    if type(grant_id) is not UUID:
        raise TypeError("auth grant id must be an exact UUID")
    row = (
        tx.exec_driver_sql(
            "SELECT id,household_id,subject_id,binding_json,binding_hmac_key_id,binding_hmac,"
            "assurance,assurance_source,subject_authority_generation,"
            "expires_at,consumed_at,revoked_at "
            "FROM authentication_grants WHERE id=?",
            (str(grant_id),),
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise PermissionError("auth_grant_required")
    if str(row["assurance"]) != "passkey_verified" or str(row["assurance_source"]) != "passkey":
        raise PermissionError("auth_grant_binding_mismatch")
    grant = _credential_step_up_grant_from_row(cast(Mapping[str, object], row))
    _require_credential_grant_integrity(
        grant,
        binding_root=binding_root,
        binding_key_id=binding_key_id,
    )
    if grant.revoked_at is not None:
        raise PermissionError("auth_grant_revoked")
    if grant.consumed_at is not None:
        raise PermissionError("auth_grant_already_consumed")
    if grant.expires_at <= now:
        raise PermissionError("auth_grant_expired")
    _require_credential_grant_subject_current(tx, grant)
    _require_credential_grant_binding(
        grant,
        context=context,
        idempotency_key=idempotency_key,
        action_name=action_name,
        resource_id=resource_id,
        require_non_null_resource=require_non_null_resource,
    )
    return grant


def _credential_step_up_grant_from_row(row: Mapping[str, object]) -> _CredentialStepUpGrant:
    binding_hmac = _bytes_from_blob(row.get("binding_hmac"), "auth grant hmac corrupt")
    if len(binding_hmac) != 32:
        raise ValueError("auth grant hmac corrupt")
    return _CredentialStepUpGrant(
        grant_id=_uuid_from_row(row.get("id"), "auth grant id corrupt"),
        household_id=_uuid_from_row(row.get("household_id"), "auth grant household corrupt"),
        subject_id=_uuid_from_row(row.get("subject_id"), "auth grant subject corrupt"),
        binding=_binding_from_blob(row.get("binding_json")),
        binding_hmac_key_id=_row_text(row.get("binding_hmac_key_id"), "auth grant key corrupt"),
        binding_hmac=binding_hmac,
        assurance=_row_text(row.get("assurance"), "auth grant assurance corrupt"),
        assurance_source=_row_text(row.get("assurance_source"), "auth grant source corrupt"),
        subject_authority_generation=_positive_int(
            row.get("subject_authority_generation"),
            "current_subject_authority_required",
        ),
        expires_at=_time_from_row(row.get("expires_at"), "auth grant expiry corrupt"),
        consumed_at=(
            None
            if row.get("consumed_at") is None
            else _time_from_row(row.get("consumed_at"), "auth grant consumed corrupt")
        ),
        revoked_at=retirement_time_from_row(row, "revoked_at"),
    )


def _require_credential_grant_integrity(
    grant: _CredentialStepUpGrant,
    *,
    binding_root: bytes,
    binding_key_id: str,
) -> None:
    if grant.binding_hmac_key_id != binding_key_id:
        raise PermissionError("auth_binding_key_mismatch")
    if not hmac.compare_digest(_binding_hmac(binding_root, grant.binding), grant.binding_hmac):
        raise PermissionError("auth_binding_hmac_invalid")


def _require_credential_grant_subject_current(
    tx: UnitOfWorkProtocol,
    grant: _CredentialStepUpGrant,
) -> None:
    current_generation = tx.exec_driver_sql(
        "SELECT authority_generation FROM subjects "
        "WHERE id=? AND household_id=? AND active=1 AND revoked_at IS NULL",
        (str(grant.subject_id), str(grant.household_id)),
    ).scalar_one_or_none()
    if (
        type(current_generation) is not int
        or current_generation != grant.subject_authority_generation
    ):
        raise PermissionError("current_subject_authority_required")


def _require_credential_grant_binding(
    grant: _CredentialStepUpGrant,
    *,
    context: OwnerRequestContext,
    idempotency_key: UUID,
    action_name: str,
    resource_id: UUID | None,
    require_non_null_resource: bool = False,
) -> None:
    binding = grant.binding
    resource_matches = (
        binding.resource_id is not None
        if require_non_null_resource
        else binding.resource_id == resource_id
    )
    if (
        grant.assurance != "passkey_verified"
        or grant.assurance_source != "passkey"
        or grant.household_id != context.principal.household_id
        or grant.subject_id != context.principal.subject_id
        or binding.household_id != context.principal.household_id
        or binding.subject_id != context.principal.subject_id
        or binding.idempotency_key != idempotency_key
        or binding.action_name != action_name
        or binding.resource_type != "credential"
        or not resource_matches
    ):
        raise PermissionError("auth_grant_binding_mismatch")


def _require_prepared_assurance(
    authority: _PreparedActionAuthority,
    requested: AssuranceLevel,
) -> None:
    if not assurance_satisfies(requested, authority.required_assurance):
        raise PermissionError(f"{authority.required_assurance.value}_assurance_required")


def _authority_for_prepared(
    tx: UnitOfWorkProtocol,
    prepared_mutation_id: UUID | None,
    context: OwnerRequestContext,
    idempotency_key: UUID,
) -> _PreparedActionAuthority:
    if prepared_mutation_id is None:
        raise PermissionError("prepared_mutation_required")
    row = (
        tx.exec_driver_sql(
            "SELECT proposal.id AS proposal_id,proposal.household_id,proposal.subject_id,"
            "proposal.session_id,proposal.turn_id,proposal.action_name,proposal.resource_type,"
            "proposal.resource_id,proposal.parameter_commitment_key_id,"
            "proposal.parameter_commitment_hmac,proposal.policy_version,proposal.idempotency_key,"
            "proposal.required_assurance "
            "FROM prepared_mutations AS prepared "
            "JOIN action_proposals AS proposal ON proposal.id=prepared.proposal_id "
            "WHERE prepared.id=? AND prepared.admin_session_id=? AND prepared.idempotency_key=? "
            "AND prepared.state='open'",
            (
                str(prepared_mutation_id),
                str(context.principal.admin_session_id),
                str(idempotency_key),
            ),
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise PermissionError("prepared_mutation_required")
    try:
        required_assurance = AssuranceLevel(row["required_assurance"])
    except (TypeError, ValueError) as error:
        raise PermissionError("prepared_action_assurance_invalid") from error
    binding = ActionBinding(
        household_id=UUID(str(row["household_id"])),
        proposal_id=UUID(str(row["proposal_id"])),
        turn_id=UUID(str(row["turn_id"])),
        idempotency_key=UUID(str(row["idempotency_key"])),
        action_name=str(row["action_name"]),
        resource_type=str(row["resource_type"]),
        resource_id=None if row["resource_id"] is None else UUID(str(row["resource_id"])),
        parameter_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id=str(row["parameter_commitment_key_id"]),
            value_b64=base64.b64encode(cast(bytes, row["parameter_commitment_hmac"])).decode(
                "ascii"
            ),
        ),
        policy_version=str(row["policy_version"]),
        session_id=UUID(str(row["session_id"])),
        subject_id=None if row["subject_id"] is None else UUID(str(row["subject_id"])),
    )
    return _PreparedActionAuthority(binding=binding, required_assurance=required_assurance)


def _insert_passkey_grant(
    tx: UnitOfWorkProtocol,
    *,
    challenge_id: UUID,
    grant_id: UUID,
    household_id: UUID,
    subject_id: UUID,
    binding: ActionBinding,
    binding_key_id: str,
    binding_hmac: bytes,
    now: datetime,
) -> None:
    subject_generation = tx.exec_driver_sql(
        "SELECT authority_generation FROM subjects "
        "WHERE id=? AND household_id=? AND active=1 AND revoked_at IS NULL",
        (str(subject_id), str(household_id)),
    ).scalar_one_or_none()
    if type(subject_generation) is not int:
        raise PermissionError("current_subject_authority_required")
    expires_at = now + timedelta(seconds=_CEREMONY_SECONDS)
    tx.exec_driver_sql(
        "INSERT INTO authentication_challenges "
        "(id,household_id,subject_id,credential_id,binding_json,binding_hmac_key_id,"
        "binding_hmac,requested_assurance,factor,state,issued_at,expires_at,verified_at) "
        "VALUES (?,?,?,NULL,?,?,?,?,?,?,?,?,?)",
        (
            str(challenge_id),
            str(household_id),
            str(subject_id),
            canonical_bytes(binding),
            binding_key_id,
            binding_hmac,
            "passkey_verified",
            "passkey",
            "verified",
            utc_storage(now),
            utc_storage(expires_at),
            utc_storage(now),
        ),
    )
    tx.exec_driver_sql(
        "INSERT INTO authentication_grants "
        "(id,challenge_id,household_id,subject_id,binding_json,binding_hmac_key_id,"
        "binding_hmac,assurance,assurance_source,subject_authority_generation,"
        "issued_at,expires_at,consumed_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
        (
            str(grant_id),
            str(challenge_id),
            str(household_id),
            str(subject_id),
            canonical_bytes(binding),
            binding_key_id,
            binding_hmac,
            "passkey_verified",
            "passkey",
            subject_generation,
            utc_storage(now),
            utc_storage(expires_at),
        ),
    )


def _decode_proof_key(value: str) -> bytes:
    try:
        decoded = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error) as error:
        raise PermissionError("loopback_proof_key_invalid") from error
    from tuntun_core.services.auth.dpop import canonicalize_p256_jwk_json

    return canonicalize_p256_jwk_json(decoded)


def _credential_hash(credential_id_b64: str) -> bytes:
    try:
        credential_id = base64.b64decode(credential_id_b64, validate=True)
    except (ValueError, binascii.Error) as error:
        raise PermissionError("webauthn_credential_id_invalid") from error
    return hashlib.sha256(credential_id).digest()


def _challenge_from_client_data_b64(value: str) -> bytes:
    try:
        client_data = json.loads(base64.b64decode(value, validate=True).decode("utf-8"))
    except (ValueError, binascii.Error, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise PermissionError("webauthn_client_data_invalid") from error
    if type(client_data) is not dict or type(client_data.get("challenge")) is not str:
        raise PermissionError("webauthn_challenge_invalid")
    return _decode_b64url(str(client_data["challenge"]))


def _decode_b64url(value: str) -> bytes:
    try:
        return base64.urlsafe_b64decode(value + ("=" * ((4 - (len(value) % 4)) % 4)))
    except (ValueError, binascii.Error) as error:
        raise PermissionError("webauthn_challenge_invalid") from error


def _seal_webauthn_challenge(
    root: bytes,
    challenge: WebAuthnChallengeRecord,
) -> WebAuthnChallengeRecord:
    return replace(
        challenge,
        snapshot_hmac=_challenge_snapshot_hmac(root, challenge),
    )


def _challenge_snapshot_hmac(root: bytes, challenge: WebAuthnChallengeRecord) -> bytes:
    def optional_uuid(value: UUID | None) -> str | None:
        return None if value is None else str(value)

    def optional_b64(value: bytes | None) -> str | None:
        return None if value is None else base64.b64encode(value).decode("ascii")

    snapshot = canonical_mapping_bytes(
        {
            "access_mode": challenge.access_mode,
            "admin_session_id": optional_uuid(challenge.admin_session_id),
            "auth_grant_id": optional_uuid(challenge.auth_grant_id),
            "binding_hmac_b64": optional_b64(challenge.binding_hmac),
            "binding_hmac_key_id": challenge.binding_hmac_key_id,
            "binding_json_b64": optional_b64(challenge.binding_json),
            "capability": challenge.capability,
            "challenge_bytes_b64": base64.b64encode(challenge.challenge_bytes).decode("ascii"),
            "challenge_sha256_b64": base64.b64encode(challenge.challenge_sha256).decode("ascii"),
            "credential_id": optional_uuid(challenge.credential_id),
            "expires_at": utc_storage(challenge.expires_at),
            "household_id": str(challenge.household_id),
            "id": str(challenge.id),
            "idempotency_key": optional_uuid(challenge.idempotency_key),
            "issued_at": utc_storage(challenge.issued_at),
            "origin": challenge.origin,
            "owner_generation": challenge.owner_generation,
            "prepared_mutation_id": optional_uuid(challenge.prepared_mutation_id),
            "profile_version": challenge.profile_version,
            "public_key_options_json_b64": base64.b64encode(
                challenge.public_key_options_json
            ).decode("ascii"),
            "purpose": challenge.purpose,
            "rp_id": challenge.rp_id,
            "session_version": challenge.session_version,
            "snapshot_hmac_key_id": challenge.snapshot_hmac_key_id,
            "subject_id": optional_uuid(challenge.subject_id),
        }
    )
    return hmac.new(
        root,
        b"auth.webauthn.challenge-snapshot.v1\0" + snapshot,
        hashlib.sha256,
    ).digest()


def _binding_hmac(root: bytes, binding: ActionBinding) -> bytes:
    return hmac.new(root, b"auth.binding\0" + canonical_bytes(binding), hashlib.sha256).digest()


def _binding_from_blob(value: object) -> ActionBinding:
    raw = _bytes_from_blob(value, "auth binding corrupt")
    return parse_contract_json(ActionBinding, raw, max_bytes=8192, require_canonical=True)


def _bytes_from_blob(value: object, reason: str) -> bytes:
    if isinstance(value, memoryview):
        value = value.tobytes()
    if type(value) is not bytes:
        raise ValueError(reason)
    return value


def _uuid_from_row(value: object, reason: str) -> UUID:
    if type(value) is not str:
        raise ValueError(reason)
    try:
        return UUID(value)
    except ValueError:
        raise ValueError(reason) from None


def _row_text(value: object, reason: str) -> str:
    if type(value) is not str or not 1 <= len(value) <= 128:
        raise ValueError(reason)
    return value


def _positive_int(value: object, reason: str) -> int:
    if type(value) is not int or value < 1:
        raise PermissionError(reason)
    return value


def _time_from_row(value: object, reason: str) -> datetime:
    if type(value) is not str:
        raise ValueError(reason)
    try:
        return parse_utc_storage(value)
    except ValueError:
        raise ValueError(reason) from None


def _user_handle(principal: AdminSessionPrincipal) -> bytes:
    payload = (
        f"{principal.household_id}:{principal.subject_id}:"
        f"{principal.owner_generation}:{principal.profile_version}"
    ).encode("ascii")
    return hashlib.sha256(payload).digest()[:_USER_HANDLE_BYTES]


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def _aware_now(clock: _Clock) -> datetime:
    now = clock.now()
    if type(now) is not datetime or now.tzinfo is None:
        raise RuntimeError("auth clock must return an aware datetime")
    return now


def _require_context(context: OwnerRequestContext) -> None:
    if type(context) is not OwnerRequestContext:
        raise TypeError("owner request context must be exact")


def _require_utc_time(value: object) -> datetime:
    if type(value) is not datetime or value.tzinfo is None:
        raise TypeError("owner authority time must be an aware UTC datetime")
    offset = value.utcoffset()
    if offset is None or offset.total_seconds() != 0:
        raise TypeError("owner authority time must be an aware UTC datetime")
    return value


__all__ = (
    "ProductionOwnerPasskeyAuthService",
    "build_production_owner_auth_ports",
)
