# Owner-lockout candidate proof: bounded code proposal

2026-09-24. Markdown-only proposal for ROOT review before candidate implementation.
No Python was changed, imported, compiled or executed; no tests, Git, installation,
native authentication or network operations were performed. Reservation verification
remains ROOT's active work. This document grants no implementation/exposure authority.

## Scope and exact choices

Use a separate candidate verifier/module, reusing only the existing
`RecoveryRequestProof(payload: bytes, signature: bytes)` carrier. Do not add an action
switch to `OwnerLockoutFinishProofVerifier`, relabel a finish payload, or introduce a
generic proof framework.

The adopted fields are sufficient. The exact proposed wire values are:

- Signature prefix: `b"tuntun.owner-lockout.candidate-proof.v1\x00"`.
- Canonical payload schema: `tuntun.owner-lockout.candidate-proof.v1`.
- Action: `verify_candidate`.
- Exact remaining keys: `run_id`, `reservation_commitment`, `recovery_key_sha256`,
  `attestation_request_sha256`, `issued_at`.
- Attestation digest: SHA-256 of
  `b"tuntun.owner-lockout.attestation-request.v1\x00" + canonical_bytes(attestation)`.
- P-256 ECDSA/SHA-256, fixed 64-byte big-endian `r || s`, exactly as the finish carrier.
- Exact bounded integer seconds and inclusive +/-120-second skew, matching the
  existing finish verifier; this is not a reservation deadline extension.

Recommended reservation commitment: reuse the existing 32-byte opaque commitment
from `authenticator.commitment("auth.owner-lockout.reservation.v1", reservation.canonical())`.
It is the same meaning as `OwnerLockoutCandidateV1.reservation_commitment`, so the
payload field is **not** called `reservation_commitment_sha256`: it is HMAC-derived,
not a public SHA digest. An alternative public reservation SHA would add another
commitment meaning and future projection requirement; it is unnecessary here.
Later public composition may supply this opaque commitment to the signer, but must
not supply its private root or trust a returned client commitment. No such projection
or route is added by this proposal.

The verifier takes the actual exact `PasskeyRegistrationApi`, never a supplied
attestation digest or `VerifiedWebAuthnRegistration`. Canonical bytes include every
DTO field, including transports and the complete client-data/attestation base64.
Do not replace them with a decoded credential ID, verifier output, or reordered
transport set. The separate persisted `attestation_request_commitment` remains
`authenticator.commitment("auth.owner-lockout.attestation-request.v1", raw)` over
those same canonical request bytes; do not store the public digest in that field.

## Current interfaces and trusted assembly

Existing sources under this worktree:

- `apps/core/src/tuntun_core/services/auth/owner_lockout_proof.py`: exact carrier,
  finish scope/payload/verifier and existing time/signature conventions.
- `apps/core/src/tuntun_core/services/auth/owner_lockout_records.py`:
  `OwnerLockoutReservationV1.canonical()`, authenticator `commitment`, and candidate
  phase-link validation using `auth.owner-lockout.reservation.v1`.
- `apps/core/src/tuntun_core/api/auth_dtos.py`: `PasskeyRegistrationApi`.
- `apps/core/src/tuntun_core/services/auth/webauthn.py`:
  `WebAuthnCeremonyVerifier.verify_registration(*, attestation,
  expected_challenge: bytes, expected_user_handle: bytes) -> VerifiedWebAuthnRegistration`.
- `apps/core/src/tuntun_core/services/auth/owner_lockout_ports.py`: authenticated
  `load_in_uow`, `require_reservation_bundle_in_uow`, and exact lease custody.

The proposed scope helper does not authenticate a run by itself. Call it only using
the reservation from `load_in_uow` after closed-scope/current-epoch/bundle checks.
The proof payload is deterministic, but authenticated scope must come from SQL, not
from browser fields. The scope intentionally contains no attestation digest: the
verifier recomputes that directly from its actual attestation argument.

## Proposed production module

Create only when ROOT begins the candidate slice:
`apps/core/src/tuntun_core/services/auth/owner_lockout_candidate_proof.py`.
The following is complete module source; it is not installed by this document.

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

The new module may import records; records must not import it back. Construct scope
in the future coordinator rather than adding a method/import to the record model.
This preserves the actual `records -> finish proof` import direction and avoids
repeating the recently repaired runtime import cycle.

## Minimal real signing/verification test source

Proposed target: `tests/unit/auth/test_owner_lockout_candidate_proof.py`.
These tests use actual P-256 signatures/verification. The small DTO is intentionally
not a valid WebAuthn attestation: proof validity must never imply attestation validity.
Candidate integration must separately use the existing real synthetic-attestation
helper with the genuine `WebAuthnCeremonyVerifier` (not a verifier-return stub).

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

## Future coordinator call order and finite handoff

1. In one bound preflight original: authenticate run/snapshot/current scope/epoch and
   canonical open reserved challenge; construct trusted scope; verify proof using
   the actual DTO and a fresh observation. Fully release this original before actual
   WebAuthn verification, retaining the existing closed lease.
2. Retain `raw = candidate_attestation_bytes(attestation)`. Call the actual
   `verify_registration(attestation=attestation, expected_challenge=stored.challenge_bytes,
   expected_user_handle=base64.b64decode(reservation.user_handle_b64, validate=True))`
   outside SQL. A valid request proof never bypasses this call or its UV check.
3. New final original under the same lease: reauthenticate exact observed run and
   challenge, scope and epoch. Rebuild scope from that authenticated reservation,
   recheck proof against the same DTO with fresh time, and create candidate fields
   only from the actual verifier output. Its reservation commitment is exactly
   `scope.reservation_commitment.hex()`; private request commitment uses the raw
   bytes/purpose specified above.
4. Preserve reserved proposal/turn/session/idempotency IDs and original deadlines.
   Stage revision 2 by authenticated CAS. After all awaited writer/audit work, perform
   fresh proof/deadline/clock checks before commit, comparing against retained prior
   observations. No factor, canonical credential, session or qualification is issued.
5. Exact candidate replay compares the private request commitment and immutable
   scope; a freshly signed envelope for the same request may refresh proof freshness
   only, never candidate timestamps, original reservation expiry, or candidate bytes.
   Changed attestation bytes must deny. Transport token/nonce/replay composition and
   public receipt projection remain separate required work before exposure.

Suggested implementation gate, only when ROOT authorizes that next slice:

- [ ] Review this exact schema/domain naming and opaque reservation-commitment choice.
- [ ] Add the proposed unit source, record behavioral RED, then add the module.
- [ ] ROOT runs the candidate proof unit module and existing finish proof module,
  followed by focused static checks; no results are claimed here.
- [ ] Keep actual candidate writer/CAS, genuine attestation integration and public
  proof transport separately bounded; this proposal does not implement them.

Self-review: no new persistence schema, no new HMAC algorithm, no hidden SQL or
factory allocation, no mutation of finish proof behavior, and no plaintext/private
credential export. The source draft is unexecuted and still requires ROOT validation.
