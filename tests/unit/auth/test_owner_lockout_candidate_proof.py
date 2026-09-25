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
        client_data_json_b64=base64.b64encode(b"{}").decode("ascii"),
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
        scope = replace(
            scope, recovery_public_jwk=_public(ec.derive_private_key(74, ec.SECP256R1()))
        )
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


@pytest.mark.parametrize(
    "payload", [b"not-json", b"[]", b'{"issued_at":true}', b'{"issued_at":-1}']
)
def test_malformed_candidate_payload_denies(payload):
    module, key, scope, attestation, _ = _case()
    with pytest.raises(PermissionError):
        module.OwnerLockoutCandidateProofVerifier().require_candidate(
            scope, attestation, _signed(key, payload), now=_NOW
        )
