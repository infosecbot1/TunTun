# Candidate coordinator complete source — ROOT design

Reviewed existing lease/records/WebAuthn APIs. No runtime result claimed by this proposal.

```python
"""Genuine WebAuthn candidate staging; never owner-session or factor authority."""

from __future__ import annotations

import base64
import hashlib
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from tuntun_contracts.actions import ActionBinding
from tuntun_core.api.auth_dtos import PasskeyRegistrationApi
from tuntun_core.services.auth.owner_lockout_candidate_proof import (
    OwnerLockoutCandidateProofVerifier,
    candidate_attestation_bytes,
    candidate_proof_scope,
)
from tuntun_core.services.auth.owner_lockout_challenge import OwnerLockoutChallengeVerifier
from tuntun_core.services.auth.owner_lockout_ports import (
    ClosedEnrollmentAuthority,
    ClosedEnrollmentLease,
    OwnerLockoutUnitOfWork,
    OwnerLockoutUnitOfWorkFactory,
)
from tuntun_core.services.auth.owner_lockout_proof import RecoveryRequestProof
from tuntun_core.services.auth.owner_lockout_records import (
    OwnerLockoutCandidateV1,
    OwnerLockoutRecordAuthenticator,
    OwnerLockoutRun,
    replacement_parameters,
)
from tuntun_core.services.auth.persistence import WebAuthnChallengeRecord
from tuntun_core.services.auth.webauthn import (
    VerifiedWebAuthnRegistration,
    WebAuthnCeremonyVerifier,
    WebAuthnRelyingParty,
)
from tuntun_core.services.storage_time import utc_storage


class ClockPort(Protocol):
    def now(self) -> datetime: ...


class OwnerLockoutCandidateService:
    """Internal two-original coordinator; no public transport is implied."""

    def __init__(
        self,
        factory: OwnerLockoutUnitOfWorkFactory,
        clock: ClockPort,
        authority: ClosedEnrollmentAuthority,
        authenticator: OwnerLockoutRecordAuthenticator,
        relying_party: WebAuthnRelyingParty,
        *,
        binding_root: bytes,
        binding_key_id: str,
    ) -> None:
        if not callable(factory) or not callable(getattr(clock, "now", None)):
            raise TypeError("owner_lockout_factory_and_clock_required")
        if type(authenticator) is not OwnerLockoutRecordAuthenticator:
            raise TypeError("owner_lockout_exact_authenticator_required")
        if type(relying_party) is not WebAuthnRelyingParty or relying_party.origin not in {
            "http://localhost:8787",
            "http://127.0.0.1:8787",
        }:
            raise PermissionError("owner_lockout_loopback_relying_party_required")
        authority.require_uow_factory(factory)
        self._factory, self._clock, self._authority = factory, clock, authority
        self._authenticator, self._rp = authenticator, relying_party
        self._challenges = OwnerLockoutChallengeVerifier(
            binding_root=binding_root, binding_key_id=binding_key_id
        )
        self._proofs = OwnerLockoutCandidateProofVerifier()
        self._verifier = WebAuthnCeremonyVerifier(relying_party)

    def require_uow_factory(self, factory: object) -> None:
        if factory is not self._factory:
            raise TypeError("owner_lockout_factory_mismatch")

    def _require_request(
        self,
        run: OwnerLockoutRun,
        attestation: PasskeyRegistrationApi,
        proof: RecoveryRequestProof,
        *,
        now: datetime,
        not_before: str,
    ) -> None:
        if run.state not in {"reserved", "candidate_verified", "factors_consumed"}:
            raise PermissionError("owner_lockout_candidate_phase_required")
        timestamp = utc_storage(now)
        if timestamp < max(not_before, run.updated_at):
            raise PermissionError("owner_lockout_candidate_clock_regressed")
        reservation = run.reservation
        if not reservation.created_at <= timestamp < reservation.expires_at:
            raise PermissionError("owner_lockout_original_deadline_elapsed")
        if reservation.rp_id != self._rp.rp_id or reservation.origin != self._rp.origin:
            raise PermissionError("owner_lockout_candidate_relying_party_mismatch")
        self._proofs.require_candidate(
            candidate_proof_scope(reservation, self._authenticator),
            attestation,
            proof,
            now=now,
        )
        candidate = run.candidate
        if candidate is not None:
            if not candidate.verified_at <= timestamp < candidate.expires_at:
                raise PermissionError("owner_lockout_original_deadline_elapsed")
            expected = self._authenticator.commitment(
                "auth.owner-lockout.attestation-request.v1",
                candidate_attestation_bytes(attestation),
            )
            if candidate.attestation_request_commitment != expected:
                raise PermissionError("owner_lockout_candidate_request_mismatch")

    async def _close_original(
        self,
        lease: ClosedEnrollmentLease,
        original: OwnerLockoutUnitOfWork,
        primary: BaseException | None,
        *,
        expected: Literal["committed", "rolled_back"],
    ) -> None:
        primary = await lease.close_original(original, primary)
        outcome = original.transaction_outcome
        if (
            not original.terminal_release_complete
            or outcome is None
            or not outcome.exit_complete
        ):
            if primary is None:
                primary = RuntimeError("owner_lockout_original_cleanup_incomplete")
        elif primary is None and outcome.state != expected:
            primary = RuntimeError("owner_lockout_terminal_outcome_unresolved")
        if primary is not None:
            raise primary.with_traceback(primary.__traceback__)

    async def _preflight(
        self,
        lease: ClosedEnrollmentLease,
        run_id: UUID,
        attestation: PasskeyRegistrationApi,
        proof: RecoveryRequestProof,
    ) -> tuple[OwnerLockoutRun, WebAuthnChallengeRecord, str]:
        original = self._factory()
        lease.bind_original(original)
        primary: BaseException | None = None
        result: tuple[OwnerLockoutRun, WebAuthnChallengeRecord, str] | None = None
        try:
            await original.__aenter__()
            started = utc_storage(self._clock.now())
            run = await original.owner_lockout.load_in_uow(run_id)
            await lease.require_scope_in_uow(original, run.scope)
            observed = self._clock.now()
            self._require_request(run, attestation, proof, now=observed, not_before=started)
            challenge = await original.owner_lockout.require_reservation_bundle_in_uow(
                run, now=observed
            )
            final = self._clock.now()
            self._require_request(
                run, attestation, proof, now=final,
                not_before=max(started, utc_storage(observed)),
            )
            await original.rollback()
            result = run, challenge, utc_storage(final)
        except BaseException as error:
            primary = error
        await self._close_original(lease, original, primary, expected="rolled_back")
        if result is None:
            raise RuntimeError("owner_lockout_candidate_preflight_missing")
        return result

    def _staged_run(
        self,
        before: OwnerLockoutRun,
        challenge: WebAuthnChallengeRecord,
        verified: VerifiedWebAuthnRegistration,
        raw: bytes,
        *,
        now: datetime,
    ) -> OwnerLockoutRun:
        if type(verified) is not VerifiedWebAuthnRegistration or verified.user_verified is not True:
            raise PermissionError("owner_lockout_genuine_verified_registration_required")
        prepare = self._challenges.require_reserved(
            challenge, before, self._authenticator, now=now
        )
        reservation = before.reservation
        timestamp = utc_storage(now)
        candidate = OwnerLockoutCandidateV1.model_validate(
            {
                "schema_version": "tuntun.owner-lockout.candidate.v1",
                "run_id": str(before.run_id),
                "reservation_commitment": self._authenticator.commitment(
                    "auth.owner-lockout.reservation.v1", reservation.canonical()
                ),
                "credential_id_bytes_b64": base64.b64encode(verified.credential_id).decode("ascii"),
                "credential_id_sha256": hashlib.sha256(verified.credential_id).hexdigest(),
                "public_key_cose_b64": base64.b64encode(verified.public_key_cose).decode("ascii"),
                "public_key_sha256": hashlib.sha256(verified.public_key_cose).hexdigest(),
                "user_handle_b64": reservation.user_handle_b64,
                "initial_sign_count": verified.sign_count,
                "transports": verified.transports,
                "aaguid": verified.aaguid,
                "attestation_format": verified.attestation_format,
                "device_type": verified.device_type,
                "backed_up": verified.backed_up,
                "rp_id": reservation.rp_id,
                "origin": reservation.origin,
                "capability": "owner_admin",
                "credential_version": 1,
                "registration_challenge_id": str(challenge.id),
                "registration_challenge_sha256": challenge.challenge_sha256.hex(),
                "attestation_request_commitment": self._authenticator.commitment(
                    "auth.owner-lockout.attestation-request.v1", raw
                ),
                "verified_at": timestamp,
                "expires_at": reservation.expires_at,
            },
            strict=True,
        )
        binding = ActionBinding.model_validate(
            {
                **prepare.model_dump(mode="python"),
                "action_name": "credential.owner_lockout.replace",
                "parameter_commitment": self._authenticator.parameter_commitment(
                    replacement_parameters(reservation, candidate)
                ),
            },
            strict=True,
        )
        return OwnerLockoutRun.model_validate(
            {
                **before.model_dump(mode="python"),
                "candidate": candidate,
                "binding": binding,
                "state": "candidate_verified",
                "revision": 2,
                "updated_at": timestamp,
            },
            strict=True,
        )

    async def verify_candidate(
        self,
        run_id: UUID,
        *,
        attestation: PasskeyRegistrationApi,
        proof: RecoveryRequestProof,
    ) -> OwnerLockoutRun:
        if type(run_id) is not UUID or run_id.int == 0 or type(proof) is not RecoveryRequestProof:
            raise TypeError("owner_lockout_exact_candidate_input_required")
        raw = candidate_attestation_bytes(attestation)
        # Own a validated immutable request snapshot across all awaited boundaries.
        attestation = PasskeyRegistrationApi.model_validate_json(raw, strict=True)
        with self._authority.acquire() as lease:
            before, observed_challenge, last_observed = await self._preflight(
                lease, run_id, attestation, proof
            )
            after_close = self._clock.now()
            self._require_request(
                before, attestation, proof, now=after_close, not_before=last_observed
            )
            last_observed = utc_storage(after_close)
            if before.candidate is not None:
                return before
            # Preflight has positively released its native original. This genuine
            # verifier is not called inside SQL, run_sync, or an injected verdict.
            verified = self._verifier.verify_registration(
                attestation=attestation,
                expected_challenge=observed_challenge.challenge_bytes,
                expected_user_handle=base64.b64decode(
                    before.reservation.user_handle_b64, validate=True
                ),
            )
            verified_at = self._clock.now()
            self._require_request(
                before, attestation, proof, now=verified_at, not_before=last_observed
            )
            last_observed = utc_storage(verified_at)
            original = self._factory()
            lease.bind_original(original)
            primary: BaseException | None = None
            result: OwnerLockoutRun | None = None
            expected_outcome: Literal["committed", "rolled_back"] = "rolled_back"
            try:
                await original.__aenter__()
                started = self._clock.now()
                self._require_request(
                    before, attestation, proof, now=started, not_before=last_observed
                )
                current = await original.owner_lockout.load_in_uow(run_id)
                if current != before:
                    raise PermissionError("owner_lockout_run_changed")
                await lease.require_scope_in_uow(original, current.scope)
                observed = self._clock.now()
                self._require_request(
                    current, attestation, proof, now=observed,
                    not_before=max(last_observed, utc_storage(started)),
                )
                challenge = await original.owner_lockout.require_reservation_bundle_in_uow(
                    current, now=observed
                )
                if challenge != observed_challenge:
                    raise PermissionError("owner_lockout_candidate_challenge_changed")
                now = self._clock.now()
                self._require_request(
                    current, attestation, proof, now=now,
                    not_before=max(last_observed, utc_storage(started), utc_storage(observed)),
                )
                staged = self._staged_run(current, challenge, verified, raw, now=now)
                recorded = await original.owner_lockout.stage_candidate_in_uow(
                    current, staged, now=now
                )
                if recorded != staged:
                    raise PermissionError("owner_lockout_candidate_readback_mismatch")
                self._require_request(
                    recorded, attestation, proof, now=self._clock.now(),
                    not_before=utc_storage(now),
                )
                await original.commit()
                expected_outcome = "committed"
                result = recorded
            except BaseException as error:
                primary = error
            await self._close_original(lease, original, primary, expected=expected_outcome)
            if result is None:
                raise RuntimeError("owner_lockout_candidate_result_missing")
            return result
```
