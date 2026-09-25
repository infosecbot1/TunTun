# Genuine owner-lockout candidate Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. ROOT alone edits Python and runs checks; agents provide parallel source review.

**Goal:** Connect real reservation to genuine WebAuthn candidate verification/staging, retaining the full project goal.
**Architecture:** Distinct actual-request proof, positively closed preflight, real verification outside SQL, same-lease final exact writer and authenticated CAS.
**Tech Stack:** Existing Python, WebAuthn, cryptography, SQLCipher and pytest venv.

## Global Constraints

- Already isolated on feat/live-cloud-production-composition; no new checkout or Git writes.
- Preserve all unrelated dirty changes. No install/network/installed DB/credentials/nativeauth/listeners/VPN/robot/manualcleanup.
- ROOT-only Python/runtime,180s process-group bound,512MiB prelaunch guard,max2runtime groups,unique /private/tmp scratch,no bytecode/cache.
- Small internal changes preapproved; no repeated approval pause. Installed owner/Edge decision remains separate.
- Actual login/DPoP/family/public/installed completion is not established by this component.

## Task 1: Exact signed actual-request intent

Execution checkpoint2026-09-24: bounded component implemented; authoritative
report `.superpowers/sdd/candidate-root-verification.md` and10-file pins
`.superpowers/sdd/candidate-final-pins.json` (a857eb).
15new native +9inherited native +225affected unit/security/contract checks passed
across separate groups;225includes22new proof cases. Connected actual producer
test489607 passes. Collection9e2ca2 confirms37new cases (22unit+15native).
Final mypy254c7a,Ruff437ebe,formatc75a9f pass; all ROOT handles terminal.
Missing-surface RED64e9ee/778271 preserved. Test-only fixture mistake2943cd
corrected to read actual credential bytes; collision893bcc passes.
Ruff9c4787 SQL literal wraps are nonbehavioral final successors.
Additional complete ROOT-read native sources:
`owner-lockout-candidate-boundaries-delta.md`,
`owner-lockout-candidate-writer-tests-delta.md`, and
`owner-lockout-candidate-connected-delta.md` under `.superpowers/sdd`.
Applied/pinned Python supersedes their source proposals. Independent applied-source
and evidence reviews found no blocker. Normal login/firstDPoP/family/public/
installed/homeplay and full goal remain incomplete.

Files: create apps/core/src/tuntun_core/services/auth/owner_lockout_candidate_proof.py and tests/unit/auth/test_owner_lockout_candidate_proof.py.
Interfaces: candidate_attestation_bytes, candidate_proof_scope, candidate_proof_payload and OwnerLockoutCandidateProofVerifier.require_candidate use the exact sources below.

- [x] Apply only the test module below.
- [x] Under boundedBase run existing venv pytest -q --tb=short -p no:cacheprovider --basetemp=<fresh scratch>/proof-red tests/unit/auth/test_owner_lockout_candidate_proof.py -k repeatable. Expected test-body missing-module absent-surface RED.
- [x] Apply reviewed proof module; no finish verifier mutation.
- [x] Run complete new proof module and tests/unit/auth/test_owner_lockout_proof.py with same bounded command/fresh basetemp. Expected real-signature assertions pass; preserve warnings/failures honestly.

### Proof module

```python
"""Candidate request intent only; never attestation or owner-session authority."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from tuntun_contracts.base import (
    ContractParseError,
    canonical_bytes,
    canonical_mapping_bytes,
    parse_bounded_json_value,
)
from tuntun_core.api.auth_dtos import PasskeyRegistrationApi
from tuntun_core.services.auth.dpop import (
    _public_key_from_canonical_jwk,
    canonicalize_p256_jwk_json,
)
from tuntun_core.services.auth.owner_lockout_proof import RecoveryRequestProof
from tuntun_core.services.auth.owner_lockout_records import (
    OwnerLockoutRecordAuthenticator,
    OwnerLockoutReservationV1,
)

_DOMAIN = b"tuntun.owner-lockout.candidate-proof.v1\x00"
_ATTESTATION_DOMAIN = b"tuntun.owner-lockout.attestation-request.v1\x00"
_MAX_PROOF_SKEW_SECONDS = 120
_MAX_ISSUED_AT = 253402300799


@dataclass(frozen=True, slots=True)
class OwnerLockoutCandidateProofScope:
    """Only authenticated reservation data may construct this internal scope."""

    run_id: UUID
    reservation_commitment: bytes
    recovery_public_jwk: bytes

    def __post_init__(self) -> None:
        if type(self.run_id) is not UUID or self.run_id.int == 0:
            raise ValueError("owner_lockout_run_id_invalid")
        if type(self.reservation_commitment) is not bytes or len(self.reservation_commitment) != 32:
            raise ValueError("owner_lockout_reservation_commitment_invalid")
        if canonicalize_p256_jwk_json(self.recovery_public_jwk) != self.recovery_public_jwk:
            raise ValueError("owner_lockout_proof_key_noncanonical")
        _public_key_from_canonical_jwk(self.recovery_public_jwk)


def candidate_proof_scope(
    reservation: OwnerLockoutReservationV1,
    authenticator: OwnerLockoutRecordAuthenticator,
) -> OwnerLockoutCandidateProofScope:
    if (
        type(reservation) is not OwnerLockoutReservationV1
        or type(authenticator) is not OwnerLockoutRecordAuthenticator
    ):
        raise TypeError("owner_lockout_exact_reservation_proof_scope_required")
    return OwnerLockoutCandidateProofScope(
        UUID(reservation.run_id),
        bytes.fromhex(
            authenticator.commitment(
                "auth.owner-lockout.reservation.v1", reservation.canonical()
            )
        ),
        reservation.browser_proof_public_key_p256_jwk_json.encode("utf-8"),
    )


def candidate_attestation_bytes(attestation: PasskeyRegistrationApi) -> bytes:
    if type(attestation) is not PasskeyRegistrationApi:
        raise TypeError("owner_lockout_exact_attestation_required")
    raw = canonical_bytes(attestation)
    if not 1 <= len(raw) <= 32768:
        raise ValueError("owner_lockout_attestation_request_size_invalid")
    # Exact class alone is not a model_copy/model_construct validation bypass.
    validated = PasskeyRegistrationApi.model_validate_json(raw, strict=True)
    if canonical_bytes(validated) != raw:
        raise ValueError("owner_lockout_attestation_request_noncanonical")
    return raw


def candidate_proof_payload(
    scope: OwnerLockoutCandidateProofScope,
    attestation: PasskeyRegistrationApi,
    issued_at: int,
) -> bytes:
    if type(scope) is not OwnerLockoutCandidateProofScope or type(issued_at) is not int:
        raise TypeError("owner_lockout_exact_candidate_proof_scope_required")
    if not 0 <= issued_at <= _MAX_ISSUED_AT:
        raise ValueError("owner_lockout_proof_time_invalid")
    raw = candidate_attestation_bytes(attestation)
    return canonical_mapping_bytes(
        {
            "schema_version": "tuntun.owner-lockout.candidate-proof.v1",
            "action": "verify_candidate",
            "run_id": str(scope.run_id),
            "reservation_commitment": scope.reservation_commitment.hex(),
            "recovery_key_sha256": hashlib.sha256(scope.recovery_public_jwk).hexdigest(),
            "attestation_request_sha256": hashlib.sha256(_ATTESTATION_DOMAIN + raw).hexdigest(),
            "issued_at": issued_at,
        }
    )


class OwnerLockoutCandidateProofVerifier:
    """Signed request intent; coordinator must still verify WebAuthn and authorize."""

    def require_candidate(
        self,
        scope: OwnerLockoutCandidateProofScope,
        attestation: PasskeyRegistrationApi,
        proof: RecoveryRequestProof,
        *,
        now: datetime,
    ) -> None:
        if (
            type(scope) is not OwnerLockoutCandidateProofScope
            or type(proof) is not RecoveryRequestProof
            or type(attestation) is not PasskeyRegistrationApi
        ):
            raise TypeError("owner_lockout_exact_candidate_proof_required")
        if type(now) is not datetime or now.tzinfo is None or now.utcoffset() != UTC.utcoffset(now):
            raise ValueError("owner_lockout_utc_time_required")
        try:
            body = parse_bounded_json_value(
                proof.payload,
                max_bytes=2048,
                max_depth=2,
                max_containers=2,
                max_structure_tokens=64,
            )
        except ContractParseError as error:
            raise PermissionError("owner_lockout_candidate_proof_invalid") from error
        if type(body) is not dict:
            raise PermissionError("owner_lockout_candidate_proof_invalid")
        issued_at = body.get("issued_at")
        if type(issued_at) is not int or not 0 <= issued_at <= _MAX_ISSUED_AT:
            raise PermissionError("owner_lockout_candidate_proof_invalid")
        if abs(int(now.timestamp()) - issued_at) > _MAX_PROOF_SKEW_SECONDS:
            raise PermissionError("owner_lockout_candidate_proof_expired")
        if proof.payload != candidate_proof_payload(scope, attestation, issued_at):
            raise PermissionError("owner_lockout_candidate_proof_scope_mismatch")
        key = _public_key_from_canonical_jwk(scope.recovery_public_jwk)
        r = int.from_bytes(proof.signature[:32], "big")
        s = int.from_bytes(proof.signature[32:], "big")
        try:
            key.verify(
                encode_dss_signature(r, s),
                _DOMAIN + proof.payload,
                ec.ECDSA(hashes.SHA256()),
            )
        except InvalidSignature as error:
            raise PermissionError("owner_lockout_candidate_proof_signature_invalid") from error
```

### Unit test module

```python
from __future__ import annotations

import base64
import importlib
import json
from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_core.api.auth_dtos import PasskeyRegistrationApi
from tuntun_core.services.auth.owner_lockout_proof import (
    OwnerLockoutFinishProofVerifier,
    OwnerLockoutProofScope,
    RecoveryRequestProof,
    finish_proof_payload,
)

_DOMAIN = b"tuntun.owner-lockout.candidate-proof.v1\x00"
_FINISH_DOMAIN = b"tuntun.owner-lockout.finish-proof.v1\x00"
_NOW = datetime(2026, 9, 24, tzinfo=UTC)


def _public(key):
    numbers = key.public_key().public_numbers()

    def encoded(value):
        return base64.urlsafe_b64encode(value.to_bytes(32, "big")).rstrip(b"=").decode("ascii")

    return canonical_mapping_bytes(
        {"crv": "P-256", "kty": "EC", "x": encoded(numbers.x), "y": encoded(numbers.y)}
    )


def _signed(key, payload, domain=_DOMAIN):
    r, s = decode_dss_signature(key.sign(domain + payload, ec.ECDSA(hashes.SHA256())))
    return RecoveryRequestProof(payload, r.to_bytes(32, "big") + s.to_bytes(32, "big"))


def _case():
    module = importlib.import_module("tuntun_core.services.auth.owner_lockout_candidate_proof")
    key = ec.derive_private_key(73, ec.SECP256R1())
    scope = module.OwnerLockoutCandidateProofScope(UUID(int=37), bytes(range(32)), _public(key))
    attestation = PasskeyRegistrationApi(
        credential_id_b64=base64.b64encode(b"synthetic credential").decode("ascii"),
        client_data_json_b64=base64.b64encode(b'{}').decode("ascii"),
        attestation_object_b64=base64.b64encode(b"\xa0").decode("ascii"),
        transports=("internal",),
    )
    proof = _signed(key, module.candidate_proof_payload(scope, attestation, int(_NOW.timestamp())))
    return module, key, scope, attestation, proof


def test_candidate_proof_is_repeatable_exact_request_intent_only():
    module, _, scope, attestation, proof = _case()
    before = canonical_bytes(attestation)
    verifier = module.OwnerLockoutCandidateProofVerifier()
    assert verifier.require_candidate(scope, attestation, proof, now=_NOW) is None
    assert verifier.require_candidate(scope, attestation, proof, now=_NOW) is None
    assert module.candidate_attestation_bytes(attestation) == before


@pytest.mark.parametrize("changed", ["run", "reservation", "key", "request", "signature"])
def test_candidate_proof_cannot_cross_authenticated_scope_or_request(changed):
    module, _, scope, attestation, proof = _case()
    if changed == "run":
        scope = replace(scope, run_id=UUID(int=38))
    elif changed == "reservation":
        scope = replace(scope, reservation_commitment=bytes(reversed(range(32))))
    elif changed == "key":
        scope = replace(scope, recovery_public_jwk=_public(ec.derive_private_key(74, ec.SECP256R1())))
    elif changed == "request":
        attestation = PasskeyRegistrationApi.model_validate_json(
            canonical_bytes(attestation.model_copy(update={"transports": ("usb",)})), strict=True
        )
    else:
        proof = replace(proof, signature=bytes(64))
    with pytest.raises(PermissionError):
        module.OwnerLockoutCandidateProofVerifier().require_candidate(
            scope, attestation, proof, now=_NOW
        )


@pytest.mark.parametrize("skew", [-121, -120, 120, 121])
def test_candidate_proof_skew_matches_existing_finish_window(skew):
    module, key, scope, attestation, _ = _case()
    proof = _signed(
        key, module.candidate_proof_payload(scope, attestation, int(_NOW.timestamp()) + skew)
    )
    verifier = module.OwnerLockoutCandidateProofVerifier()
    if abs(skew) > 120:
        with pytest.raises(PermissionError, match="candidate_proof_expired"):
            verifier.require_candidate(scope, attestation, proof, now=_NOW)
    else:
        assert verifier.require_candidate(scope, attestation, proof, now=_NOW) is None


@pytest.mark.parametrize("domain", [b"", _FINISH_DOMAIN])
def test_candidate_signature_has_one_domain(domain):
    module, key, scope, attestation, proof = _case()
    with pytest.raises(PermissionError, match="candidate_proof_signature_invalid"):
        module.OwnerLockoutCandidateProofVerifier().require_candidate(
            scope, attestation, _signed(key, proof.payload, domain), now=_NOW
        )


def test_candidate_and_finish_payloads_are_not_interchangeable():
    module, key, scope, attestation, proof = _case()
    finish_scope = OwnerLockoutProofScope(scope.run_id, scope.reservation_commitment, _public(key))
    finish = _signed(key, finish_proof_payload(finish_scope, int(_NOW.timestamp())), _FINISH_DOMAIN)
    with pytest.raises(PermissionError, match="candidate_proof_scope_mismatch"):
        module.OwnerLockoutCandidateProofVerifier().require_candidate(
            scope, attestation, finish, now=_NOW
        )
    with pytest.raises(PermissionError, match="proof_scope_mismatch"):
        OwnerLockoutFinishProofVerifier().require_finish(finish_scope, proof, now=_NOW)


@pytest.mark.parametrize("changed", ["action", "extra", "space", "duplicate", "order"])
def test_valid_signature_does_not_authorize_nonexact_payload(changed):
    module, key, scope, attestation, proof = _case()
    body = json.loads(proof.payload)
    if changed == "action":
        body["action"] = "finish"
    elif changed == "extra":
        body["verified"] = True
    payload = canonical_mapping_bytes(body)
    if changed == "space":
        payload += b" "
    elif changed == "duplicate":
        payload = b'{"action":"verify_candidate",' + payload[1:]
    elif changed == "order":
        payload = json.dumps(dict(reversed(list(body.items()))), separators=(",", ":")).encode()
    with pytest.raises(PermissionError):
        module.OwnerLockoutCandidateProofVerifier().require_candidate(
            scope, attestation, _signed(key, payload), now=_NOW
        )


@pytest.mark.parametrize("payload", [b"not-json", b"[]", b'{"issued_at":true}', b'{"issued_at":-1}'])
def test_malformed_candidate_payload_denies(payload):
    module, key, scope, attestation, _ = _case()
    with pytest.raises(PermissionError):
        module.OwnerLockoutCandidateProofVerifier().require_candidate(
            scope, attestation, _signed(key, payload), now=_NOW
        )
```

## Task 2: Real attestation and exact staging

- [x] Append complete ROOT-read repository/port, coordinator and real-fixture test source before production edits.
- [x] Write initial real-reservation/native tests; run absent-surface RED with accepted custody.
- [x] Apply actual repository and coordinator; run same initial production assertions.
- [x] Run finite exact replay/invalid attestation and actual SQL boundary controls, no verifier-output stubs.
- [x] Verify affected units,existing reservation/factor/finish controls,strict mypy,Ruff,format,diff and final pins.
- [x] Record independent source/evidence review,update current boundary/handoff and preserve incomplete full goal.

The second task is gated until its complete-code appendices are available and ROOT-read;
do not execute it from this checklist alone.

## Task 2 complete-code appendices — ROOT-read before implementation

### Coordinator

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

# Candidate staging: narrow repository delta

2026-09-24. Markdown-only source proposal against the implemented reservation and
factor recorder. No Python edit/import/execution, tests, Git, installation, native,
network or cleanup operation was performed. `C/` means
`apps/core/src/tuntun_core/`.

The actual persisted model is `OwnerLockoutRun`, not `OwnerLockoutRunRecord`; use
the existing name and return the authenticated model loaded from SQL. No new alias,
schema, policy, public endpoint or candidate registry is needed.

## Contract

`stage_candidate_in_uow(observed_run, staged_run, *, now)` is a strict one-time
`reserved/revision=1 -> candidate_verified/revision=2` writer. The coordinator has
already verified the actual attestation outside SQL and reauthenticated the same
closed-enrollment scope and exact observed canonical challenge under this final
original writer. The repository independently authenticates the old and new run,
current scope/epoch, prepare/final binding linkage, canonical candidate collisions,
frozen prior authority and preserved state before the CAS.

The candidate and updated run use the final writer observation for `verified_at`
and `updated_at`; `expires_at` stays exactly the reservation expiry. The candidate
has no live credential authority. Only candidate JSON, binding JSON, phase/revision,
update time and the new full-row integrity seal are written. The challenge is not
consumed, and the snapshot, factors, credentials and epoch are not mutated.

This method does not handle replay by updating an existing candidate. The
coordinator's authenticated identical-request replay returns frozen evidence
without calling the staging method. A stale reserved observation fails closed.

## Port and imports

Add to `OwnerLockoutRepositoryPort` in
`C/services/auth/owner_lockout_ports.py`:

```python
    async def stage_candidate_in_uow(
        self,
        observed_run: OwnerLockoutRun,
        staged_run: OwnerLockoutRun,
        *,
        now: datetime,
    ) -> OwnerLockoutRun: ...
```

No new imports are required in that file or in
`C/adapters/sqlcipher/owner_lockout_repositories.py` for the following code. Existing
imports already include `datetime`, `OwnerLockoutRun`, `RetirementSnapshot`,
`_member_from_row`, `_select_prior_in_tx`, `run_columns`, `parse_run_columns` and
`utc_storage`. The first two helper functions are in the same repository module,
not imports to add. Do not import candidate proof or the coordinator into records
or this repository.

## Complete repository source

Add these two methods to `SqlOwnerLockoutRepository`. The private helper is limited
to pre-factor phases. It reuses the established complete selectors, member
commitments and preserved-state normalization; it does not define new retirement
policy or relax a factor/finish guard.

```python
    async def _require_candidate_prior_authority_in_uow(
        self, run: OwnerLockoutRun
    ) -> RetirementSnapshot:
        if (
            type(run) is not OwnerLockoutRun
            or run.state not in {"reserved", "candidate_verified"}
            or run.factors is not None
            or run.replacement is not None
        ):
            raise PermissionError("owner_lockout_candidate_phase_required")
        snapshot = await self._snapshot(run)
        owned = ("webauthn_challenges", run.reservation.registration_challenge_id)
        frozen = {(member.kind, member.locator): member for member in snapshot.members}
        if owned in frozen:
            raise PermissionError("owner_lockout_run_artifact_collision")
        packed = await self._uow.run_sync(lambda tx: _select_prior_in_tx(tx, run.scope))
        live = {}
        for kind, items in packed:
            member = _member_from_row(kind, dict(items), self._authenticator)
            live[(member.kind, member.locator)] = member
        if owned not in live:
            raise PermissionError("owner_lockout_run_artifact_missing")
        if {key: member for key, member in live.items() if key != owned} != frozen:
            raise PermissionError("owner_lockout_prior_authority_changed")
        if await self._preserved(run.scope) != snapshot.preserved_owner_state_commitment:
            raise PermissionError("owner_lockout_preserved_authority_changed")
        return snapshot

    async def stage_candidate_in_uow(
        self,
        observed_run: OwnerLockoutRun,
        staged_run: OwnerLockoutRun,
        *,
        now: datetime,
    ) -> OwnerLockoutRun:
        if type(observed_run) is not OwnerLockoutRun or type(staged_run) is not OwnerLockoutRun:
            raise TypeError("owner_lockout_exact_candidate_transition_required")
        timestamp = utc_storage(now)
        old = await self._row("owner_lockout_runs", "id", str(observed_run.run_id))
        current = parse_run_columns(old, self._authenticator)
        if current != observed_run:
            raise PermissionError("owner_lockout_run_changed")
        if (
            current.state != "reserved"
            or current.revision != 1
            or current.updated_at != current.reservation.created_at
            or any(
                value is not None
                for value in (
                    current.candidate,
                    current.binding,
                    current.factors,
                    current.replacement,
                    current.closed_at,
                    current.close_reason,
                )
            )
        ):
            raise PermissionError("owner_lockout_reserved_run_required")
        if not current.updated_at <= timestamp < current.reservation.expires_at:
            raise PermissionError("owner_lockout_original_deadline_elapsed")

        # This reloads the actual complete reserved bundle, authenticates its
        # snapshot and canonical by-ID challenge, and requires the before-epoch.
        challenge = await self.require_reservation_bundle_in_uow(current, now=now)

        # Reparse canonical serialized fields rather than trusting an exact-class
        # model_construct/model_copy value or a caller's claim of validation.
        values = run_columns(staged_run)
        values["integrity_key_id"], values["integrity_hmac"] = self._authenticator.seal(
            "auth.owner-lockout.run.v1", values
        )
        staged = parse_run_columns(values, self._authenticator)
        if staged != staged_run:
            raise PermissionError("owner_lockout_candidate_projection_mismatch")
        candidate = staged.candidate
        if (
            staged.reservation != current.reservation
            or staged.state != "candidate_verified"
            or staged.revision != 2
            or candidate is None
            or staged.binding is None
            or staged.factors is not None
            or staged.replacement is not None
            or staged.closed_at is not None
            or staged.close_reason is not None
            or staged.updated_at != timestamp
            or candidate.verified_at != timestamp
            or candidate.expires_at != current.reservation.expires_at
        ):
            raise PermissionError("owner_lockout_candidate_transition_invalid")

        # Existing candidate checker retains the exact prepare/final binding
        # equality and canonical UUID/hash/credential-bytes/COSE collision check.
        # It only reads; it neither requires persistence of staged nor consumes.
        candidate_challenge = await self._require_candidate_and_challenge_in_uow(
            staged, now=now
        )
        if candidate_challenge != challenge:
            raise PermissionError("owner_lockout_challenge_readback_mismatch")
        snapshot = await self._require_candidate_prior_authority_in_uow(current)

        # Only these seven columns may differ. The HMAC covers all run columns,
        # including the unchanged reservation/scope/deadline/empty factor fields.
        names = (
            "candidate_json",
            "binding_json",
            "state",
            "revision",
            "updated_at",
            "integrity_key_id",
            "integrity_hmac",
        )
        for name in values:
            if name not in names and (
                type(values[name]) is not type(old[name]) or values[name] != old[name]
            ):
                raise PermissionError("owner_lockout_candidate_immutable_column_changed")
        changed = await self._uow.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    "UPDATE owner_lockout_runs SET candidate_json=?,binding_json=?,state=?,"
                    "revision=?,updated_at=?,integrity_key_id=?,integrity_hmac=? "
                    "WHERE id=? AND state='reserved' AND revision=1 "
                    "AND integrity_key_id=? AND integrity_hmac=?",
                    tuple(values[name] for name in names)
                    + (
                        str(current.run_id),
                        old["integrity_key_id"],
                        old["integrity_hmac"],
                    ),
                ).rowcount
            )
        )
        if changed != 1:
            raise PermissionError("owner_lockout_run_concurrent_transition")

        # SQL readback, not a transition object returned through run_sync. Scalar
        # packed rows are copied across the worker; parsing occurs here.
        loaded = await self.load_in_uow(current.run_id)
        readback = await self._row("owner_lockout_runs", "id", str(current.run_id))
        if loaded != staged or readback != values:
            raise PermissionError("owner_lockout_candidate_readback_mismatch")
        canonical = await self.require_reservation_bundle_in_uow(loaded, now=now)
        if canonical != challenge:
            raise PermissionError("owner_lockout_challenge_readback_mismatch")
        if await self._require_candidate_prior_authority_in_uow(loaded) != snapshot:
            raise PermissionError("owner_lockout_snapshot_link_mismatch")
        return loaded
```

The CAS guard uses the exact authenticated source seal, old phase and old revision.
The new seal authenticates the complete strict record and phase links. SQL writes
only the seven named columns, so neither reservation nor factor/replacement fields
can be changed accidentally by a future addition to `run_columns`.

The two prior-authority checks are before CAS and after actual readback. Only the
one existing, authenticated run challenge is excluded. There is no capacity
recalculation that counts it as new prior authority and no premature normalization
of future factor consumption. Ordinary allowed volatile changes retain the existing
`_member_from_row` / `_preserved` semantics; “unchanged” means the adopted protected
authority commitment, not arbitrary byte equality of mutable counters.

`_require_candidate_and_challenge_in_uow` checks **all canonical credential rows**,
including revoked/foreign rows, for UUID, credential hash, credential bytes and COSE
public-key equality. Keep that existing policy. Other staged candidates are not a
second credential registry; same-owner concurrent unfinished runs are already
excluded by reservation uniqueness, and final insertion retains its canonical
collision check. This delta does not invent a broader staged-key registry.

## Concrete coordinator hazards

1. **The method cannot prove which verifier produced `staged_run`.** It is an internal
   hook, not a DTO endpoint. The coordinator must call actual
   `WebAuthnCeremonyVerifier.verify_registration` after the preflight original has
   rolled back/exited and its terminal release is proven. Do not run that call in
   `run_sync`, accept a browser-created `VerifiedWebAuthnRegistration`, or treat a
   valid recovery-key request signature as valid attestation.
2. **Retain and compare the whole observed challenge.** The final writer must reload
   the exact observed reserved run and canonical challenge and compare both with
   its pre-cryptography observation. The method receives no `observed_challenge`
   argument; candidate challenge hash alone cannot prove unchanged options or other
   challenge fields across that window. The method independently authenticates the
   current challenge twice, but the coordinator owns cross-transaction equality.
3. **Use actual output fields, and stored scope fields where output has none.** Copy
   credential bytes/public COSE/sign count/AAGUID/format/device type/backup state/
   transports from the real verifier result. Require its actual `user_verified`.
   `VerifiedWebAuthnRegistration` has no user-handle field: use the authenticated
   reservation's user handle, which the existing options producer bound. RP/origin,
   challenge ID/hash and reserved credential UUID also come from authenticated
   records, never browser metadata.
4. **Keep proof/request meanings exact.** Use `candidate_attestation_bytes` from the
   proof proposal/module. The persisted request commitment is private HMAC over
   those canonical bytes under `auth.owner-lockout.attestation-request.v1`; the
   signed public SHA-256 additionally has its specified domain prefix. Do not put
   that public digest into the private commitment field. Build proof scope from
   authenticated reservation, and recheck the same proof/DTO in the final writer.
5. **Preserve all action IDs.** Derive the replacement binding from the authenticated
   prepare binding, changing only action name and parameter commitment. Validate
   the new `ActionBinding`; do not mint new proposal, turn, session or idempotency
   IDs. Existing `require_pending` performs the exact reverse comparison.
6. **No await may bypass the final freshness fence.** This method receives a sampled
   time and performs awaited checks after CAS. The coordinator must reread clock
   after the return, reject regression below every retained observation including
   `staged.updated_at`, recheck original reservation/candidate deadline and proof
   freshness, then commit. It cannot take a new 120-second deadline or refresh an
   already frozen candidate during replay.
7. **Retain original custody on every failure.** Both preflight and final writer are
   bound to the same acquired closed-enrollment lease and exact factory. Close the
   preflight original fully before allocating/binding the final original. The
   repository never allocates, commits, retries or re-signs stored history. Preserve
   actual cancellation/commit-error outcome and do not auto-run a second stage after
   a lost commit reply. Authenticate replay only after original terminal release.

No runtime result or coordinator completeness is claimed by this source proposal.


# Candidate attestation: initial executable test delta

Source-only proposal, 2026-09-24. Target module:
`tests/integration/storage/test_owner_lockout_candidate.py`. This is the bounded
three-case integration slice, not the full candidate/security matrix. No Python was
edited, imported or executed while preparing it.

## Minimal fixture addition

In the existing `record_probe == "reservation_inputs"` early-yield namespace in
`tests/owner_lockout_support.py`, expose the already constructed synthetic signing
key alongside its existing public JWK:

```python
                recovery_private_key=recovery_key,
                recovery_public_jwk=_public_jwk(recovery_key),
```

That is the only fixture change. `recovery_key` is already derived from test scalar
73 and its public key is the actual reservation input. Do not expose a fake run,
candidate, verified registration, proof verdict or alternate custody object. Keep
the yield before all old fixture reservation/candidate seeding. The candidate
credential's independent test key is derived from scalar 79 inside the module.

## Complete proposed test module

All top-level imports below already exist. The missing candidate-service import is
delayed until `_candidate_service` is called in a test body, preserving genuine
fixture setup/teardown for the initial behavioral RED. The signer independently
spells the adopted candidate proof wire contract from
`owner-lockout-candidate-proof-delta.md`; it does not import a future proof helper or
manufacture a verification result. The request contains only `run_id`, the actual
attestation DTO and the signed proof; trusted scope must be recovered from SQL.

```python
from __future__ import annotations

import base64
import hashlib
from uuid import UUID, uuid4

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_core.deploy.owner_lockout_scope import _ClosedEnrollmentLease
from tuntun_core.services.auth.owner_lockout_challenge import OwnerLockoutChallengeVerifier
from tuntun_core.services.auth.owner_lockout_proof import RecoveryRequestProof
from tuntun_core.services.auth.owner_lockout_records import replacement_parameters
from tuntun_core.services.auth.webauthn import (
    WebAuthnCeremonyRejected,
    WebAuthnCeremonyVerifier,
)
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.owner_lockout_custody import owner_custody_for, owner_original
from tests.integration.storage.test_owner_lockout_reservation import (
    _read_reserved_bundle,
    _reserve,
)
from tests.integration.storage.test_production_owner_passkeys import (
    _cose_p256_public_key,
    _registration_attestation,
)
from tests.owner_lockout_support import _canonical_await, _public_jwk

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["reservation_inputs"], indirect=True),
]

_CREDENTIAL_BYTES = b"genuine-owner-lockout-candidate-attestation"
_PROOF_DOMAIN = b"tuntun.owner-lockout.candidate-proof.v1\x00"
_ATTESTATION_DOMAIN = b"tuntun.owner-lockout.attestation-request.v1\x00"


def _candidate_service(case):
    from tuntun_core.services.auth.owner_lockout_candidate import OwnerLockoutCandidateService

    return OwnerLockoutCandidateService(
        case.factory,
        case.clock,
        case.scope_authority,
        case.authenticator,
        case.relying_party,
        binding_root=case.binding_root,
        binding_key_id=case.binding_key_id,
    )


async def _verify_candidate(case, run_id, attestation, proof):
    return await _canonical_await(
        case.factory,
        _candidate_service(case).verify_candidate(
            run_id, attestation=attestation, proof=proof
        ),
    )


def _attestation(reserved, *, challenge=None):
    assert reserved.challenge is not None
    private = ec.derive_private_key(79, ec.SECP256R1())
    return _registration_attestation(
        private_key=private,
        challenge=reserved.challenge.challenge_bytes if challenge is None else challenge,
        credential_id=_CREDENTIAL_BYTES,
    )


def _candidate_proof(case, run, attestation):
    key = case.recovery_private_key
    public_jwk = _public_jwk(key)
    assert public_jwk == case.recovery_public_jwk
    assert public_jwk == run.reservation.browser_proof_public_key_p256_jwk_json.encode("utf-8")
    raw = canonical_bytes(attestation)
    payload = canonical_mapping_bytes(
        {
            "schema_version": "tuntun.owner-lockout.candidate-proof.v1",
            "action": "verify_candidate",
            "run_id": str(run.run_id),
            "reservation_commitment": case.authenticator.commitment(
                "auth.owner-lockout.reservation.v1", run.reservation.canonical()
            ),
            "recovery_key_sha256": hashlib.sha256(public_jwk).hexdigest(),
            "attestation_request_sha256": hashlib.sha256(_ATTESTATION_DOMAIN + raw).hexdigest(),
            "issued_at": int(case.clock.now().timestamp()),
        }
    )
    der = key.sign(_PROOF_DOMAIN + payload, ec.ECDSA(hashes.SHA256()))
    r, s = decode_dss_signature(der)
    return RecoveryRequestProof(payload, r.to_bytes(32, "big") + s.to_bytes(32, "big"))


def _closed_allocations(custody, start, states):
    allocated = [original for original, _ in custody["originals"][start:]]
    assert len(allocated) == len(states)
    for original, state in zip(allocated, states, strict=True):
        assert original.transaction_outcome is not None
        assert original.transaction_outcome.state == state
        assert original.transaction_outcome.exit_complete
        assert original.terminal_release_complete
    return allocated


async def _read_candidate(case, produced):
    async def read():
        async with owner_original(case.factory) as original:
            run = await original.owner_lockout.load_in_uow(produced.run_id)
            assert run.binding is not None
            target = await original.owner_lockout.require_factor_target_in_uow(
                run.run_id, run.binding, now=case.clock.now()
            )
            assert target == run
            challenge = await original.owner_lockout.require_reservation_bundle_in_uow(
                run, now=case.clock.now()
            )
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete
        return run, challenge

    return await _canonical_await(case.factory, read())


async def test_real_attestation_stages_only_exact_candidate_and_replacement_binding(
    lockout_case, monkeypatch
):
    case = lockout_case
    reserved = await _reserve(case, uuid4())
    prior, original_challenge, frozen_snapshot = await _read_reserved_bundle(case, reserved)
    assert prior.state == "reserved" and prior.revision == 1
    assert prior.candidate is prior.binding is prior.factors is prior.replacement is None
    assert frozen_snapshot.members
    before = dict(await case.snapshot())
    attestation = _attestation(reserved)
    case.clock.advance(1)
    verified_at = utc_storage(case.clock.now())
    proof = _candidate_proof(case, prior, attestation)
    custody = owner_custody_for(case.factory)
    real_bind = _ClosedEnrollmentLease.bind_original
    real_verify = WebAuthnCeremonyVerifier.verify_registration
    bound, genuine = [], []

    def bind(lease, original):
        real_bind(lease, original)
        bound.append((lease, original))

    def verify(verifier, *, attestation, expected_challenge, expected_user_handle):
        # The actual preflight original is positively closed before cryptographic work.
        assert len(bound) == 1
        preflight = bound[0][1]
        assert preflight.transaction_outcome.state == "rolled_back"
        assert preflight.transaction_outcome.exit_complete and preflight.terminal_release_complete
        assert expected_challenge == original_challenge.challenge_bytes
        assert expected_user_handle == base64.b64decode(prior.reservation.user_handle_b64)
        result = real_verify(
            verifier,
            attestation=attestation,
            expected_challenge=expected_challenge,
            expected_user_handle=expected_user_handle,
        )
        assert result.user_verified and result.credential_id == _CREDENTIAL_BYTES
        genuine.append(result)
        return result

    with monkeypatch.context() as patch:
        patch.setattr(_ClosedEnrollmentLease, "bind_original", bind)
        patch.setattr(WebAuthnCeremonyVerifier, "verify_registration", verify)
        allocation_start = len(custody["originals"])
        result = await _verify_candidate(case, prior.run_id, attestation, proof)
    originals = _closed_allocations(custody, allocation_start, ("rolled_back", "committed"))
    assert [original for _, original in bound] == originals
    assert bound[0][0] is bound[1][0]
    assert len(genuine) == 1

    # Independent authenticated SQL readback also exercises the existing factor target.
    run, challenge = await _read_candidate(case, result)
    assert run == result
    assert run.state == "candidate_verified" and run.revision == 2
    assert run.reservation == prior.reservation
    assert run.scope == prior.scope == case.scope
    assert run.factors is run.replacement is run.closed_at is run.close_reason is None
    assert run.updated_at == verified_at
    candidate, verified = run.candidate, genuine[0]
    assert candidate is not None and run.binding is not None
    assert candidate.run_id == str(run.run_id)
    assert candidate.reservation_commitment == case.authenticator.commitment(
        "auth.owner-lockout.reservation.v1", prior.reservation.canonical()
    )
    assert base64.b64decode(candidate.credential_id_bytes_b64) == verified.credential_id
    assert candidate.credential_id_sha256 == hashlib.sha256(verified.credential_id).hexdigest()
    assert base64.b64decode(candidate.public_key_cose_b64) == verified.public_key_cose
    assert verified.public_key_cose == _cose_p256_public_key(
        ec.derive_private_key(79, ec.SECP256R1())
    )
    assert candidate.public_key_sha256 == hashlib.sha256(verified.public_key_cose).hexdigest()
    assert candidate.initial_sign_count == verified.sign_count == 0
    assert candidate.transports == verified.transports == attestation.transports
    assert candidate.aaguid == verified.aaguid
    assert candidate.attestation_format == verified.attestation_format == "none"
    assert candidate.device_type == verified.device_type
    assert candidate.backed_up == verified.backed_up
    assert candidate.user_handle_b64 == prior.reservation.user_handle_b64
    assert candidate.rp_id == prior.reservation.rp_id
    assert candidate.origin == prior.reservation.origin
    assert candidate.capability == "owner_admin" and candidate.credential_version == 1
    assert candidate.registration_challenge_id == str(original_challenge.id)
    assert candidate.registration_challenge_sha256 == original_challenge.challenge_sha256.hex()
    assert candidate.attestation_request_commitment == case.authenticator.commitment(
        "auth.owner-lockout.attestation-request.v1", canonical_bytes(attestation)
    )
    assert candidate.verified_at == verified_at
    assert candidate.expires_at == prior.reservation.expires_at
    assert challenge == original_challenge and challenge.consumed_at is None

    prepare = OwnerLockoutChallengeVerifier(
        binding_root=case.binding_root, binding_key_id=case.binding_key_id
    ).require_binding(
        original_challenge.binding_json,
        original_challenge.binding_hmac_key_id,
        original_challenge.binding_hmac,
    )
    assert run.binding == prepare.model_copy(
        update={
            "action_name": "credential.owner_lockout.replace",
            "parameter_commitment": case.authenticator.parameter_commitment(
                replacement_parameters(prior.reservation, candidate)
            ),
        }
    )
    assert run.binding.resource_id == UUID(prior.reservation.reserved_credential_id)
    after = dict(await case.snapshot())
    assert after.keys() == before.keys()
    assert len(before["owner_lockout_runs"]) == len(after["owner_lockout_runs"]) == 1
    assert after["owner_lockout_runs"] != before["owner_lockout_runs"]
    for table in before:
        if table != "owner_lockout_runs":
            assert after[table] == before[table]


async def test_exact_candidate_replay_preserves_first_stage_without_writes(
    lockout_case, monkeypatch
):
    case = lockout_case
    reserved = await _reserve(case, uuid4())
    attestation = _attestation(reserved)
    first_proof = _candidate_proof(case, reserved.run, attestation)
    first = await _verify_candidate(case, reserved.run.run_id, attestation, first_proof)
    assert first.candidate is not None and first.binding is not None
    before = await case.snapshot()
    case.clock.advance(1)
    replay_proof = _candidate_proof(case, first, attestation)
    assert replay_proof.payload != first_proof.payload
    custody = owner_custody_for(case.factory)

    def must_not_verify_again(*args, **kwargs):
        raise AssertionError("exact candidate replay must use its authenticated stored commitment")

    with monkeypatch.context() as patch:
        patch.setattr(WebAuthnCeremonyVerifier, "verify_registration", must_not_verify_again)
        allocation_start = len(custody["originals"])
        replay = await _verify_candidate(case, first.run_id, attestation, replay_proof)
    _closed_allocations(custody, allocation_start, ("rolled_back",))
    assert replay == first
    assert replay.candidate.canonical() == first.candidate.canonical()
    assert canonical_bytes(replay.binding) == canonical_bytes(first.binding)
    assert replay.updated_at == first.updated_at
    assert replay.reservation.expires_at == first.reservation.expires_at
    assert replay.factors is replay.replacement is None
    stored, challenge = await _read_candidate(case, replay)
    assert stored == first and challenge == reserved.challenge
    assert await case.snapshot() == before


async def test_correctly_signed_wrong_challenge_attestation_is_rejected_without_writes(
    lockout_case, monkeypatch
):
    case = lockout_case
    reserved = await _reserve(case, uuid4())
    assert reserved.challenge is not None
    expected = reserved.challenge.challenge_bytes
    other_challenge = bytes([expected[0] ^ 1]) + expected[1:]
    attestation = _attestation(reserved, challenge=other_challenge)
    user_handle = base64.b64decode(reserved.run.reservation.user_handle_b64)
    # This is a real well-formed UV registration for a different challenge.
    actual = WebAuthnCeremonyVerifier(case.relying_party).verify_registration(
        attestation=attestation,
        expected_challenge=other_challenge,
        expected_user_handle=user_handle,
    )
    assert actual.user_verified and actual.credential_id == _CREDENTIAL_BYTES
    proof = _candidate_proof(case, reserved.run, attestation)
    before = await case.snapshot()
    custody = owner_custody_for(case.factory)
    real_verify = WebAuthnCeremonyVerifier.verify_registration
    reached, rejected = [], []

    def verify(verifier, *, attestation, expected_challenge, expected_user_handle):
        allocated = _closed_allocations(custody, allocation_start, ("rolled_back",))
        assert expected_challenge == expected
        assert expected_user_handle == user_handle
        reached.append(allocated[0])
        try:
            return real_verify(
                verifier,
                attestation=attestation,
                expected_challenge=expected_challenge,
                expected_user_handle=expected_user_handle,
            )
        except WebAuthnCeremonyRejected as error:
            rejected.append(error)
            raise

    with monkeypatch.context() as patch:
        patch.setattr(WebAuthnCeremonyVerifier, "verify_registration", verify)
        allocation_start = len(custody["originals"])
        with pytest.raises(WebAuthnCeremonyRejected, match="^challenge$") as caught:
            await _verify_candidate(case, reserved.run.run_id, attestation, proof)
    allocated = _closed_allocations(custody, allocation_start, ("rolled_back",))
    assert reached == allocated
    assert rejected == [caught.value]
    assert await case.snapshot() == before
    stored, challenge, _ = await _read_reserved_bundle(case, reserved)
    assert stored == reserved.run and challenge == reserved.challenge
    assert stored.candidate is stored.binding is stored.factors is stored.replacement is None
```

## Oracle boundaries and handoff

The positive case delegates to the genuine `WebAuthnCeremonyVerifier` and compares
the persisted candidate against its actual output, not a synthetic
`VerifiedWebAuthnRegistration`. This is valid software-generated `none`
attestation, as requested by the real stored options; it is not evidence of a
native authenticator or installed/user-facing ceremony. The invalid DTO succeeds
under its own challenge before it is correctly signed, then the production call
must reject that same DTO under the SQL challenge.

The readback uses existing authenticated readers: `load_in_uow`, the factor target
consumer, and the live reservation/challenge consumer. The frozen snapshot table,
challenge rows, canonical credentials, local credentials, grants, presence,
audit/session/approval data and all other actual tables must remain exactly equal;
only the existing run row advances from reserved/1 to candidate_verified/2. No
factor verifier/producer or canonical credential insertion is invoked by a test.

The allocation checks occur before independent observations: success has exactly
one closed preflight and one committed final original bound to the same real
closed-enrollment lease; replay and invalid attestation have exactly one closed
read original. The preflight terminal check happens inside the genuine verifier
wrapper, before its delegation. Existing `_canonical_await`, `owner_original` and
fixture cleanup remain responsible for actual native custody; no ad hoc cleanup,
new factory, raw unmanaged SQL connection or seeded candidate is introduced.

The replay tripwire expresses the adopted fast replay path: authenticate the stored
candidate request commitment, check the fresh proof against the identical DTO, and
return that immutable stage without rerunning registration or opening a writer.
Proof changes refresh only `issued_at`, not candidate material or deadlines.

Initial RED is expected at the delayed missing service import, once ROOT applies
the one-field fixture addition and this module. ROOT owns implementation, running,
formatting and interpreting all evidence. No test result or whole-project
completion is claimed by this artifact.
