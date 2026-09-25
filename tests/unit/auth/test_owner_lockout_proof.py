from __future__ import annotations

import base64
import importlib
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from uuid import UUID

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from tuntun_contracts.base import canonical_mapping_bytes

_DOMAIN = b"tuntun.owner-lockout.finish-proof.v1\x00"
_NOW = datetime(2026, 9, 24, tzinfo=UTC)


def _implementation():
    # Keep missing-module RED as a test failure, not a collection/setup error.
    return importlib.import_module("tuntun_core.services.auth.owner_lockout_proof")


def _public(key):
    numbers = key.public_key().public_numbers()

    def encoded(value):
        return base64.urlsafe_b64encode(value.to_bytes(32, "big")).rstrip(b"=").decode("ascii")

    return canonical_mapping_bytes(
        {"crv": "P-256", "kty": "EC", "x": encoded(numbers.x), "y": encoded(numbers.y)}
    )


def _signed(module, key, payload, domain=_DOMAIN):
    r, s = decode_dss_signature(key.sign(domain + payload, ec.ECDSA(hashes.SHA256())))
    return module.RecoveryRequestProof(payload, r.to_bytes(32, "big") + s.to_bytes(32, "big"))


def _case():
    module = _implementation()
    key = ec.derive_private_key(73, ec.SECP256R1())
    scope = module.OwnerLockoutProofScope(UUID(int=37), bytes(range(32)), _public(key))
    payload = module.finish_proof_payload(scope, int(_NOW.timestamp()))
    return module, key, scope, _signed(module, key, payload)


def test_exact_internal_finish_proof_is_idempotent_signed_intent():
    module, _, scope, proof = _case()
    before = (scope, proof)
    verifier = module.OwnerLockoutFinishProofVerifier()
    assert verifier.require_finish(scope, proof, now=_NOW) is None
    assert verifier.require_finish(scope, proof, now=_NOW) is None
    assert (scope, proof) == before


@pytest.mark.parametrize("changed", ["run", "commitment", "key", "signature"])
def test_finish_proof_cannot_cross_authenticated_scope(changed):
    module, _, scope, proof = _case()
    if changed == "run":
        scope = replace(scope, run_id=UUID(int=38))
    elif changed == "commitment":
        scope = replace(scope, immutable_finish_commitment=bytes(reversed(range(32))))
    elif changed == "key":
        scope = replace(
            scope, recovery_public_jwk=_public(ec.derive_private_key(74, ec.SECP256R1()))
        )
    else:
        proof = replace(proof, signature=bytes(64))
    with pytest.raises(PermissionError):
        module.OwnerLockoutFinishProofVerifier().require_finish(scope, proof, now=_NOW)


@pytest.mark.parametrize("skew", [-121, -120, 120, 121])
def test_finish_proof_freshness_matches_existing_signed_intent_window(skew):
    module, key, scope, _ = _case()
    proof = _signed(module, key, module.finish_proof_payload(scope, int(_NOW.timestamp()) + skew))
    verifier = module.OwnerLockoutFinishProofVerifier()
    if abs(skew) > 120:
        with pytest.raises(PermissionError, match="proof_expired"):
            verifier.require_finish(scope, proof, now=_NOW)
    else:
        assert verifier.require_finish(scope, proof, now=_NOW) is None


@pytest.mark.parametrize(
    "changed",
    ["action", "version", "run", "commitment", "key", "extra", "space", "duplicate", "order"],
)
def test_even_validly_signed_payload_must_be_exact_canonical_finish_intent(changed):
    module, key, scope, proof = _case()
    body = json.loads(proof.payload)
    if changed == "action":
        body["action"] = "cancel"
    elif changed == "version":
        body["schema_version"] = "tuntun.owner-lockout.finish-proof.v2"
    elif changed == "run":
        body["run_id"] = str(UUID(int=38))
    elif changed == "commitment":
        body["finish_commitment_sha256"] = "f" * 64
    elif changed == "key":
        body["recovery_key_sha256"] = "f" * 64
    elif changed == "extra":
        body["approved"] = True
    payload = canonical_mapping_bytes(body)
    if changed == "space":
        payload += b" "
    elif changed == "duplicate":
        payload = b'{"action":"finish",' + payload[1:]
    elif changed == "order":
        payload = json.dumps(dict(reversed(list(body.items()))), separators=(",", ":")).encode()
    with pytest.raises(PermissionError):
        module.OwnerLockoutFinishProofVerifier().require_finish(
            scope, _signed(module, key, payload), now=_NOW
        )


@pytest.mark.parametrize("domain", [b"", b"tuntun.owner-lockout.cancel-proof.v1\x00"])
def test_signature_must_use_finish_domain(domain):
    module, key, scope, proof = _case()
    with pytest.raises(PermissionError, match="proof_signature_invalid"):
        module.OwnerLockoutFinishProofVerifier().require_finish(
            scope, _signed(module, key, proof.payload, domain), now=_NOW
        )


@pytest.mark.parametrize(
    "payload",
    [
        b"not-json",
        b"\xff",
        b"[]",
        b'{"issued_at":true}',
        b'{"issued_at":1.5}',
        b'{"issued_at":-1}',
        b'{"issued_at":253402300800}',
        b'{"issued_at":NaN}',
        b'{"nested":[[[]]]}',
    ],
)
def test_hostile_payloads_deny(payload):
    module, key, scope, _ = _case()
    with pytest.raises(PermissionError):
        module.OwnerLockoutFinishProofVerifier().require_finish(
            scope, _signed(module, key, payload), now=_NOW
        )


@pytest.mark.parametrize("value", [True, 1.0, "1", -1, 253402300800])
def test_payload_builder_requires_exact_bounded_integer_time(value):
    module, _, scope, _ = _case()
    with pytest.raises((TypeError, ValueError)):
        module.finish_proof_payload(scope, value)


@pytest.mark.parametrize("value", [0, 253402300799])
def test_payload_builder_accepts_time_range_endpoints(value):
    module, _, scope, _ = _case()
    assert json.loads(module.finish_proof_payload(scope, value))["issued_at"] == value


@pytest.mark.parametrize(
    "value", [_NOW.replace(tzinfo=None), _NOW.astimezone(timezone(timedelta(hours=1)))]
)
def test_verifier_requires_utc_time(value):
    module, _, scope, proof = _case()
    with pytest.raises(ValueError, match="utc_time_required"):
        module.OwnerLockoutFinishProofVerifier().require_finish(scope, proof, now=value)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("run_id", UUID(int=0)),
        ("run_id", str(UUID(int=37))),
        ("immutable_finish_commitment", bytes(31)),
        ("immutable_finish_commitment", bytearray(32)),
        ("recovery_public_jwk", b"{}"),
    ],
)
def test_scope_rejects_invalid_internal_inputs(field, value):
    _, _, scope, _ = _case()
    with pytest.raises(ValueError):
        replace(scope, **{field: value})


@pytest.mark.parametrize("changed", ["space", "private", "off_curve"])
def test_scope_requires_canonical_public_on_curve_key(changed):
    _, _, scope, _ = _case()
    body = json.loads(scope.recovery_public_jwk)
    if changed == "private":
        body["d"] = "A" * 43
    elif changed == "off_curve":
        body["x"] = "A" * 43
        body["y"] = "A" * 43
    value = canonical_mapping_bytes(body)
    if changed == "space":
        value += b" "
    with pytest.raises(ValueError):
        replace(scope, recovery_public_jwk=value)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("payload", b""),
        ("payload", bytes(2049)),
        ("payload", bytearray(b"{}")),
        ("signature", bytes(63)),
        ("signature", bytearray(64)),
    ],
    ids=[
        "payload-empty",
        "payload-too-large",
        "payload-mutable",
        "signature-short",
        "signature-mutable",
    ],
)
def test_proof_envelope_requires_exact_bounded_bytes(field, value):
    _, _, _, proof = _case()
    with pytest.raises(ValueError):
        replace(proof, **{field: value})


@pytest.mark.parametrize("changed", ["scope", "proof"])
def test_verifier_does_not_accept_duck_typed_authority(changed):
    module, _, scope, proof = _case()
    with pytest.raises(TypeError, match="exact_proof_required"):
        module.OwnerLockoutFinishProofVerifier().require_finish(
            object() if changed == "scope" else scope,
            object() if changed == "proof" else proof,
            now=_NOW,
        )
