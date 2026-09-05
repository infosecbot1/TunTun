from __future__ import annotations

import base64
import hashlib
import json
from datetime import UTC, datetime

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from tuntun_core.api.owner_auth import LoopbackProofRequest
from tuntun_core.services.auth.dpop import (
    LoopbackDpopRejected,
    LoopbackDpopVerifier,
    canonicalize_p256_jwk_json,
)

_NOW = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
_TOKEN = "tkn_" + ("a" * 39)
_NONCE = "nonce_" + ("b" * 43)
_URL = "http://127.0.0.1:8787/api/v1/overview"
_BODY = b'{"idempotency_key":"00000000-0000-4000-8000-000000000001"}'


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _jwk(private_key: ec.EllipticCurvePrivateKey) -> bytes:
    numbers = private_key.public_key().public_numbers()
    return json.dumps(
        {
            "crv": "P-256",
            "kty": "EC",
            "x": _b64url(numbers.x.to_bytes(32, "big")),
            "y": _b64url(numbers.y.to_bytes(32, "big")),
        },
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")


def _proof(
    private_key: ec.EllipticCurvePrivateKey,
    *,
    method: str = "GET",
    url: str = _URL,
    body: bytes = _BODY,
    nonce: str = _NONCE,
    token: str = _TOKEN,
    jti: str = "00000000-0000-4000-8000-000000000123",
    raw_signature: bool = False,
) -> str:
    payload = json.dumps(
        {
            "ath": _b64url(hashlib.sha256(token.encode("ascii")).digest()),
            "body_sha256": _b64url(hashlib.sha256(body).digest()),
            "htm": method,
            "htu": url,
            "iat": int(_NOW.timestamp()),
            "jti": jti,
            "nonce": nonce,
            "v": 1,
        },
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    signature = private_key.sign(payload, ec.ECDSA(hashes.SHA256()))
    if raw_signature:
        r, s = decode_dss_signature(signature)
        signature = r.to_bytes(32, "big") + s.to_bytes(32, "big")
    return f"tuntun-dpop-v1.{_b64url(payload)}.{_b64url(signature)}"


def _request(private_key: ec.EllipticCurvePrivateKey, **overrides: object) -> LoopbackProofRequest:
    request_body = overrides.pop("request_body", _BODY)
    proof_body = overrides.pop("proof_body", request_body)
    proof_method = str(overrides.pop("proof_method", overrides.get("method", "GET")))
    proof_url = str(overrides.pop("proof_url", overrides.get("url", _URL)))
    proof_nonce = str(overrides.pop("nonce", _NONCE))
    proof_token = str(overrides.pop("token", _TOKEN))
    proof_jti = str(overrides.pop("jti", "00000000-0000-4000-8000-000000000123"))
    raw_signature = overrides.pop("raw_signature", False)
    if type(request_body) is not bytes or type(proof_body) is not bytes:
        raise TypeError("request_body override must be bytes")
    if type(raw_signature) is not bool:
        raise TypeError("raw_signature override must be bool")
    return LoopbackProofRequest(
        token=_TOKEN,
        proof=_proof(
            private_key,
            body=proof_body,
            method=proof_method,
            url=proof_url,
            nonce=proof_nonce,
            token=proof_token,
            jti=proof_jti,
            raw_signature=raw_signature,
        ),
        method=str(overrides.get("method", "GET")),
        canonical_url=str(overrides.get("url", _URL)),
        body=request_body,
    )


def test_loopback_dpop_verifies_session_bound_nonce_and_body() -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    verifier = LoopbackDpopVerifier(
        proof_public_key_p256_jwk_json=canonicalize_p256_jwk_json(_jwk(private_key))
    )

    verified = verifier.verify(
        _request(private_key),
        expected_nonce=_NONCE,
        now=_NOW,
    )

    assert verified.jti_sha256 == hashlib.sha256(
        b"00000000-0000-4000-8000-000000000123"
    ).digest()
    assert verified.token_sha256 == hashlib.sha256(_TOKEN.encode("ascii")).digest()


def test_loopback_dpop_accepts_raw_webcrypto_p256_signature() -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    verifier = LoopbackDpopVerifier(
        proof_public_key_p256_jwk_json=canonicalize_p256_jwk_json(_jwk(private_key))
    )
    request = LoopbackProofRequest(
        token=_TOKEN,
        proof=_proof(private_key, raw_signature=True),
        method="GET",
        canonical_url=_URL,
        body=_BODY,
    )

    verified = verifier.verify(
        request,
        expected_nonce=_NONCE,
        now=_NOW,
    )

    assert verified.jti_sha256 == hashlib.sha256(
        b"00000000-0000-4000-8000-000000000123"
    ).digest()


@pytest.mark.parametrize(
    ("override", "code"),
    (
        ({"proof_method": "POST"}, "method"),
        ({"proof_url": "http://127.0.0.1:8787/api/v1/other"}, "url"),
        ({"nonce": "nonce_" + ("c" * 43)}, "nonce"),
        ({"token": "tkn_" + ("d" * 39)}, "token"),
        ({"proof_body": b"proof-body", "request_body": b"request-body"}, "body"),
    ),
)
def test_loopback_dpop_rejects_bound_field_tampering(
    override: dict[str, object],
    code: str,
) -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    verifier = LoopbackDpopVerifier(
        proof_public_key_p256_jwk_json=canonicalize_p256_jwk_json(_jwk(private_key))
    )

    with pytest.raises(LoopbackDpopRejected, match=code):
        verifier.verify(
            _request(private_key, **override),
            expected_nonce=_NONCE,
            now=_NOW,
        )


def test_loopback_dpop_rejects_wrong_signing_key() -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    other_private_key = ec.generate_private_key(ec.SECP256R1())
    verifier = LoopbackDpopVerifier(
        proof_public_key_p256_jwk_json=canonicalize_p256_jwk_json(_jwk(other_private_key))
    )

    with pytest.raises(LoopbackDpopRejected, match="signature"):
        verifier.verify(
            _request(private_key),
            expected_nonce=_NONCE,
            now=_NOW,
        )
