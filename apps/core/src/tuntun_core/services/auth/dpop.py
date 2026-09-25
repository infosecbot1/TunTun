from __future__ import annotations

import base64
import binascii
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.ec import EllipticCurvePublicKey
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from tuntun_core.api.owner_auth import LoopbackProofRequest

_PROOF_PREFIX: Final = "tuntun-dpop-v1"
_MAX_IAT_SKEW_SECONDS: Final = 120


class LoopbackDpopRejected(PermissionError):
    """A loopback DPoP proof failed signature, replay, or binding checks."""


@dataclass(frozen=True, slots=True)
class LoopbackDpopVerification:
    token_sha256: bytes
    jti_sha256: bytes
    iat: int


def require_dpop_iat_freshness(iat: int, *, now: datetime) -> None:
    """Recheck the ordinary proof's existing integer-second freshness rule."""
    if type(now) is not datetime or now.tzinfo is None:
        raise TypeError("DPoP verification time must be an aware datetime")
    if type(iat) is not int:
        raise LoopbackDpopRejected("iat")
    if abs(int(now.timestamp()) - iat) > _MAX_IAT_SKEW_SECONDS:
        raise LoopbackDpopRejected("iat")


class LoopbackDpopVerifier:
    def __init__(self, *, proof_public_key_p256_jwk_json: bytes) -> None:
        canonical = canonicalize_p256_jwk_json(proof_public_key_p256_jwk_json)
        self._public_key_jwk_json = canonical
        self._public_key = _public_key_from_canonical_jwk(canonical)

    @property
    def public_key_jwk_json(self) -> bytes:
        return self._public_key_jwk_json

    def verify(
        self,
        request: LoopbackProofRequest,
        *,
        expected_nonce: str | None = None,
        expected_nonce_sha256: bytes | None = None,
        now: datetime,
    ) -> LoopbackDpopVerification:
        if type(request) is not LoopbackProofRequest:
            raise TypeError("loopback proof request must be exact")
        if expected_nonce is None and expected_nonce_sha256 is None:
            raise ValueError("expected DPoP nonce is required")
        if expected_nonce is not None and (type(expected_nonce) is not str or not expected_nonce):
            raise ValueError("expected DPoP nonce is required")
        if expected_nonce_sha256 is not None and (
            type(expected_nonce_sha256) is not bytes or len(expected_nonce_sha256) != 32
        ):
            raise ValueError("expected DPoP nonce hash must be SHA-256")
        if type(now) is not datetime or now.tzinfo is None:
            raise TypeError("DPoP verification time must be an aware datetime")
        payload_bytes, signature = _split_proof(request.proof)
        payload = _payload(payload_bytes)
        token_sha256 = hashlib.sha256(request.token.encode("ascii")).digest()
        expected_body = _b64url(hashlib.sha256(request.body).digest())
        expected_token = _b64url(token_sha256)
        _expect(payload.get("v") == 1, "version")
        _expect(payload.get("htm") == request.method, "method")
        _expect(payload.get("htu") == request.canonical_url, "url")
        nonce = payload.get("nonce")
        if type(nonce) is not str or not nonce:
            raise LoopbackDpopRejected("nonce")
        if expected_nonce is not None:
            _expect(nonce == expected_nonce, "nonce")
        if expected_nonce_sha256 is not None:
            _expect(
                hashlib.sha256(nonce.encode("ascii")).digest() == expected_nonce_sha256,
                "nonce",
            )
        _expect(payload.get("ath") == expected_token, "token")
        _expect(payload.get("body_sha256") == expected_body, "body")
        iat = payload.get("iat")
        if type(iat) is not int:
            raise LoopbackDpopRejected("iat")
        require_dpop_iat_freshness(iat, now=now)
        jti = payload.get("jti")
        if type(jti) is not str or not 1 <= len(jti.encode("utf-8")) <= 128:
            raise LoopbackDpopRejected("jti")
        try:
            self._public_key.verify(
                _ecdsa_der_signature(signature),
                payload_bytes,
                ec.ECDSA(hashes.SHA256()),
            )
        except InvalidSignature as error:
            raise LoopbackDpopRejected("signature") from error
        return LoopbackDpopVerification(
            token_sha256=token_sha256,
            jti_sha256=hashlib.sha256(jti.encode("utf-8")).digest(),
            iat=iat,
        )


def canonicalize_p256_jwk_json(value: bytes) -> bytes:
    if type(value) is not bytes or not 1 <= len(value) <= 2048:
        raise ValueError("DPoP public JWK must be bounded bytes")
    try:
        payload = json.loads(value.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("DPoP public JWK must be JSON") from error
    if type(payload) is not dict:
        raise ValueError("DPoP public JWK must be an object")
    allowed = {"crv", "kty", "x", "y"}
    if set(payload) != allowed or payload.get("kty") != "EC" or payload.get("crv") != "P-256":
        raise ValueError("DPoP public JWK must be a public P-256 key")
    x = _decode_b64url_text(payload.get("x"), "x")
    y = _decode_b64url_text(payload.get("y"), "y")
    if len(x) != 32 or len(y) != 32:
        raise ValueError("DPoP P-256 coordinates must be 32 bytes")
    return json.dumps(
        {"crv": "P-256", "kty": "EC", "x": payload["x"], "y": payload["y"]},
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")


def _public_key_from_canonical_jwk(value: bytes) -> EllipticCurvePublicKey:
    payload = json.loads(value.decode("utf-8"))
    x = int.from_bytes(_decode_b64url_text(payload["x"], "x"), "big")
    y = int.from_bytes(_decode_b64url_text(payload["y"], "y"), "big")
    try:
        return ec.EllipticCurvePublicNumbers(x=x, y=y, curve=ec.SECP256R1()).public_key()
    except ValueError as error:
        raise ValueError("DPoP public JWK coordinates are not on P-256") from error


def _split_proof(proof: str) -> tuple[bytes, bytes]:
    parts = proof.split(".")
    if len(parts) != 3 or parts[0] != _PROOF_PREFIX:
        raise LoopbackDpopRejected("format")
    return (
        _decode_b64url_text(parts[1], "payload"),
        _decode_b64url_text(parts[2], "signature"),
    )


def _ecdsa_der_signature(signature: bytes) -> bytes:
    if len(signature) != 64:
        return signature
    r = int.from_bytes(signature[:32], "big")
    s = int.from_bytes(signature[32:], "big")
    return encode_dss_signature(r, s)


def _payload(payload_bytes: bytes) -> dict[str, Any]:
    try:
        payload = json.loads(payload_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise LoopbackDpopRejected("payload") from error
    if type(payload) is not dict:
        raise LoopbackDpopRejected("payload")
    canonical = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    if canonical != payload_bytes:
        raise LoopbackDpopRejected("payload")
    return payload


def _decode_b64url_text(value: object, label: str) -> bytes:
    if type(value) is not str or not value:
        raise LoopbackDpopRejected(label)
    if any(character in value for character in "+/="):
        raise LoopbackDpopRejected(label)
    padded = value + ("=" * ((4 - (len(value) % 4)) % 4))
    try:
        return base64.urlsafe_b64decode(padded.encode("ascii"))
    except (ValueError, binascii.Error) as error:
        raise LoopbackDpopRejected(label) from error


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _expect(condition: bool, code: str) -> None:
    if not condition:
        raise LoopbackDpopRejected(code)


__all__ = (
    "LoopbackDpopRejected",
    "LoopbackDpopVerification",
    "LoopbackDpopVerifier",
    "canonicalize_p256_jwk_json",
    "require_dpop_iat_freshness",
)
