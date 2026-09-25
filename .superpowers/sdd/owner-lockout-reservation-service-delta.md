# Owner-lockout reservation service concrete delta

Source proposal for ROOT implementation; no runtime claim. The bundle builder follows the adopted reservation proposal, leaving authentication/readback to the repository. No automatic readback after commit uncertainty; exact retry uses its original request. Only reserved replay returns options; progressed/terminal history never restarts registration. Final observations cannot predate entry or the actual prior read/insert time.

Target: apps/core/src/tuntun_core/services/auth/owner_lockout_reservation.py

```python
"""Atomic reservation of an internal owner-lockout WebAuthn ceremony."""

from __future__ import annotations

import base64
import hashlib
import secrets
from dataclasses import dataclass
from typing import Literal, Protocol
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import canonical_bytes
from tuntun_core.services.auth.dpop import _public_key_from_canonical_jwk, canonicalize_p256_jwk_json
from tuntun_core.services.auth.owner_lockout_ports import (
    ClosedEnrollmentAuthority, OwnerLockoutUnitOfWorkFactory,
)
from tuntun_core.services.auth.owner_lockout_records import (
    MAX_GENERATION,
    OwnerLockoutRecordAuthenticator,
    OwnerLockoutReservationV1,
    OwnerLockoutRun,
    OwnerLockoutScope,
    RetirementCounts,
    RetirementIntent,
    RetirementSnapshot,
)
from tuntun_core.services.auth.owner_passkeys import (
    _binding_hmac,
    _seal_webauthn_challenge,
)
from tuntun_core.services.auth.persistence import WebAuthnChallengeRecord
from tuntun_core.services.auth.webauthn import (
    WebAuthnCeremonyVerifier,
    WebAuthnRelyingParty,
)
from tuntun_core.services.storage_time import utc_storage


def _build_reserved_bundle(
    *,
    scope: OwnerLockoutScope,
    snapshot: RetirementSnapshot,
    authenticator: OwnerLockoutRecordAuthenticator,
    relying_party: WebAuthnRelyingParty,
    recovery_public_jwk: bytes,
    run_id: UUID,
    idempotency_key: UUID,
    reserved_credential_id: UUID,
    challenge_id: UUID,
    proposal_id: UUID,
    turn_id: UUID,
    binding_session_id: UUID,
    challenge_bytes: bytes,
    now: datetime,
    binding_root: bytes,
    binding_key_id: str,
) -> tuple[OwnerLockoutRun, WebAuthnChallengeRecord]:
    identifiers = (
        run_id, idempotency_key, reserved_credential_id, challenge_id,
        proposal_id, turn_id, binding_session_id,
    )
    if any(type(value) is not UUID or value.int == 0 for value in identifiers):
        raise TypeError("owner_lockout_exact_identifiers_required")
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("owner_lockout_reserved_identifiers_collide")
    if type(scope) is not OwnerLockoutScope or type(snapshot) is not RetirementSnapshot:
        raise TypeError("owner_lockout_exact_reservation_scope_required")
    if snapshot.run_id != str(run_id) or snapshot.scope != scope:
        raise PermissionError("owner_lockout_snapshot_link_mismatch")
    generation = snapshot.recovery_generation
    if not 1 <= generation < MAX_GENERATION:
        raise PermissionError("owner_lockout_recovery_generation_overflow")
    if type(challenge_bytes) is not bytes or len(challenge_bytes) != 32:
        raise TypeError("owner_lockout_exact_challenge_required")
    if type(recovery_public_jwk) is not bytes:
        raise TypeError("owner_lockout_exact_recovery_key_required")
    if type(binding_root) is not bytes or len(binding_root) != 32:
        raise ValueError("owner_lockout_challenge_root_required")
    if type(binding_key_id) is not str or not 1 <= len(binding_key_id) <= 128:
        raise ValueError("owner_lockout_challenge_key_id_required")
    if type(relying_party) is not WebAuthnRelyingParty or relying_party.origin not in {
        "http://localhost:8787", "http://127.0.0.1:8787",
    }:
        raise PermissionError("owner_lockout_loopback_relying_party_required")
    user_handle = hashlib.sha256(
        (
            f"{scope.household_id}:{scope.owner_subject_id}:"
            f"{scope.owner_generation}:{scope.profile_version}"
        ).encode("ascii")
    ).digest()
    expires = now + timedelta(seconds=120)
    reservation = OwnerLockoutReservationV1(
        **scope.model_dump(mode="python"),
        schema_version="tuntun.owner-lockout.reservation.v1",
        run_id=str(run_id),
        idempotency_key=str(idempotency_key),
        recovery_generation_before=generation,
        recovery_generation_after=generation + 1,
        browser_proof_public_key_p256_jwk_json=recovery_public_jwk.decode("utf-8"),
        browser_proof_key_sha256=hashlib.sha256(recovery_public_jwk).hexdigest(),
        reserved_credential_id=str(reserved_credential_id),
        registration_challenge_id=str(challenge_id),
        rp_id=relying_party.rp_id,
        origin=relying_party.origin,
        capability="owner_admin",
        user_handle_b64=base64.b64encode(user_handle).decode("ascii"),
        retirement_intent=RetirementIntent(
            snapshot_run_id=str(run_id),
            snapshot_commitment=authenticator.commitment(
                "auth.owner-lockout.retirement-snapshot.v1", snapshot.canonical()
            ),
            counts=RetirementCounts.from_members(snapshot.members),
        ),
        created_at=utc_storage(now),
        expires_at=utc_storage(expires),
    )
    prepare = ActionBinding(
        household_id=UUID(scope.household_id),
        subject_id=UUID(scope.owner_subject_id),
        proposal_id=proposal_id,
        turn_id=turn_id,
        session_id=binding_session_id,
        idempotency_key=idempotency_key,
        action_name="credential.owner_lockout.prepare",
        resource_type="credential",
        resource_id=reserved_credential_id,
        parameter_commitment=authenticator.parameter_commitment(reservation.canonical()),
        policy_version="phase1-v1",
    )
    options = WebAuthnCeremonyVerifier(relying_party).registration_options(
        challenge=challenge_bytes,
        user_handle=user_handle,
        user_name=scope.owner_subject_id,
        user_display_name="Tuntun Owner",
    )
    # Empty excludes are valid WebAuthn options. Collision checks at candidate
    # staging and finish remain mandatory for ID bytes/hash, UUID and public key.
    challenge = _seal_webauthn_challenge(
        binding_root,
        WebAuthnChallengeRecord(
            id=challenge_id,
            purpose="owner_recovery",
            challenge_bytes=challenge_bytes,
            challenge_sha256=hashlib.sha256(challenge_bytes).digest(),
            public_key_options_json=options.public_key_options_json.encode("utf-8"),
            binding_json=canonical_bytes(prepare),
            binding_hmac_key_id=binding_key_id,
            binding_hmac=_binding_hmac(binding_root, prepare),
            snapshot_hmac_key_id=binding_key_id,
            snapshot_hmac=bytes(32),
            household_id=UUID(scope.household_id),
            subject_id=UUID(scope.owner_subject_id),
            credential_id=reserved_credential_id,
            prepared_mutation_id=None,
            auth_grant_id=None,
            admin_session_id=None,
            idempotency_key=idempotency_key,
            access_mode="loopback",
            rp_id=relying_party.rp_id,
            origin=relying_party.origin,
            capability="owner_admin",
            owner_generation=scope.owner_generation,
            profile_version=scope.profile_version,
            session_version=None,
            issued_at=now,
            expires_at=expires,
            consumed_at=None,
        ),
    )
    run = OwnerLockoutRun(
        reservation=reservation,
        candidate=None,
        binding=None,
        factors=None,
        replacement=None,
        state="reserved",
        revision=1,
        updated_at=reservation.created_at,
        closed_at=None,
        close_reason=None,
    )
    return run, challenge



class ClockPort(Protocol):
    def now(self) -> datetime: ...


@dataclass(frozen=True, slots=True)
class OwnerLockoutReservedOptions:
    """Internal result; no owner session or factor authority is issued."""

    run: OwnerLockoutRun
    challenge: WebAuthnChallengeRecord | None


def _require_reservation_time(
    run: OwnerLockoutRun, now: datetime, *, not_before: str,
) -> None:
    observed = utc_storage(now)
    if observed < max(run.updated_at, not_before):
        raise PermissionError("owner_lockout_reservation_clock_regressed")
    if not run.reservation.created_at <= observed < run.reservation.expires_at:
        raise PermissionError("owner_lockout_reservation_expired")


class OwnerLockoutReservationService:
    """Internal closed-enrollment producer; not a browser/HTTP entry point."""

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
            "http://localhost:8787", "http://127.0.0.1:8787",
        }:
            raise PermissionError("owner_lockout_loopback_relying_party_required")
        if type(binding_root) is not bytes or len(binding_root) != 32:
            raise ValueError("owner_lockout_challenge_root_required")
        if type(binding_key_id) is not str or not 1 <= len(binding_key_id) <= 128:
            raise ValueError("owner_lockout_challenge_key_id_required")
        authority.require_uow_factory(factory)
        self._factory, self._clock, self._authority = factory, clock, authority
        self._authenticator, self._rp = authenticator, relying_party
        self._binding_root, self._binding_key_id = binding_root, binding_key_id

    def require_uow_factory(self, factory: object) -> None:
        if factory is not self._factory:
            raise TypeError("owner_lockout_factory_mismatch")

    async def reserve(
        self,
        *,
        expected_scope: OwnerLockoutScope,
        idempotency_key: UUID,
        recovery_public_jwk: bytes,
    ) -> OwnerLockoutReservedOptions:
        if (
            type(expected_scope) is not OwnerLockoutScope
            or type(idempotency_key) is not UUID
            or idempotency_key.int == 0
        ):
            raise TypeError("owner_lockout_exact_reservation_input_required")
        if canonicalize_p256_jwk_json(recovery_public_jwk) != recovery_public_jwk:
            raise ValueError("owner_lockout_key_noncanonical")
        _public_key_from_canonical_jwk(recovery_public_jwk)
        with self._authority.acquire() as lease:
            original = self._factory()
            lease.bind_original(original)
            primary: BaseException | None = None
            result: OwnerLockoutReservedOptions | None = None
            expected_outcome: Literal["committed", "rolled_back"] = "rolled_back"
            try:
                await original.__aenter__()
                started = utc_storage(self._clock.now())
                await lease.require_scope_in_uow(original, expected_scope)
                repository = original.owner_lockout
                prior = await repository.find_reservation_request_in_uow(
                    installation_epoch_id=UUID(expected_scope.installation_epoch_id),
                    idempotency_key=idempotency_key,
                )
                if prior is not None:
                    reservation = prior.reservation
                    if (
                        prior.scope != expected_scope
                        or reservation.idempotency_key != str(idempotency_key)
                        or reservation.browser_proof_public_key_p256_jwk_json.encode("utf-8")
                        != recovery_public_jwk
                        or reservation.rp_id != self._rp.rp_id
                        or reservation.origin != self._rp.origin
                    ):
                        raise PermissionError("owner_lockout_reservation_request_mismatch")
                    challenge = None
                    if prior.state in {"reserved", "candidate_verified", "factors_consumed"}:
                        observed_at = self._clock.now()
                        _require_reservation_time(prior, observed_at, not_before=started)
                        stored = await repository.require_reservation_bundle_in_uow(
                            prior, now=observed_at,
                        )
                        _require_reservation_time(
                            prior, self._clock.now(),
                            not_before=max(started, utc_storage(observed_at)),
                        )
                        if prior.state == "reserved":
                            challenge = stored
                    elif prior.replacement is not None:
                        await repository.require_current_scope_in_uow(prior, committed=True)
                        await repository.require_committed_effects_in_uow(prior)
                    # Terminal records are authenticated historical state, never options
                    # or an assertion that their old recovery epoch is still current.
                    result = OwnerLockoutReservedOptions(prior, challenge)
                    await original.rollback()
                else:
                    generation = await repository.require_reservation_scope_in_uow(expected_scope)
                    run_id = uuid4()
                    snapshot = await repository.snapshot_prior_owner_authority_in_uow(
                        expected_scope, run_id=run_id, recovery_generation=generation,
                    )
                    now = self._clock.now()
                    if utc_storage(now) < started:
                        raise PermissionError("owner_lockout_reservation_clock_regressed")
                    run, challenge = _build_reserved_bundle(
                        scope=expected_scope,
                        snapshot=snapshot,
                        authenticator=self._authenticator,
                        relying_party=self._rp,
                        recovery_public_jwk=recovery_public_jwk,
                        run_id=run_id,
                        idempotency_key=idempotency_key,
                        reserved_credential_id=uuid4(),
                        challenge_id=uuid4(),
                        proposal_id=uuid4(),
                        turn_id=uuid4(),
                        binding_session_id=uuid4(),
                        challenge_bytes=secrets.token_bytes(32),
                        now=now,
                        binding_root=self._binding_root,
                        binding_key_id=self._binding_key_id,
                    )
                    inserted_at = self._clock.now()
                    _require_reservation_time(run, inserted_at, not_before=started)
                    recorded = await repository.insert_reserved_in_uow(
                        run, snapshot, challenge, now=inserted_at,
                    )
                    if recorded != run:
                        raise PermissionError("owner_lockout_reservation_readback_mismatch")
                    _require_reservation_time(
                        recorded, self._clock.now(),
                        not_before=max(started, utc_storage(inserted_at)),
                    )
                    await original.commit()
                    expected_outcome = "committed"
                    result = OwnerLockoutReservedOptions(recorded, challenge)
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
            elif primary is None and outcome.state != expected_outcome:
                primary = RuntimeError("owner_lockout_terminal_outcome_unresolved")
            if primary is not None:
                raise primary.with_traceback(primary.__traceback__)
            if result is None:
                raise RuntimeError("owner_lockout_reservation_result_missing")
            return result

```
