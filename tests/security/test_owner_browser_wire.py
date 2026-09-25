from __future__ import annotations

import base64
import hashlib
import json
import shutil
import subprocess
import sys
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from tuntun_core.api.auth_dtos import (
    BoundPasskeyAssertionRequest,
    PasskeyAssertionApi,
    PasskeyAssertionRequest,
)
from tuntun_core.api.owner_auth import LoopbackProofRequest
from tuntun_core.services.auth.dpop import (
    LoopbackDpopRejected,
    LoopbackDpopVerifier,
    canonicalize_p256_jwk_json,
)

ROOT = Path(__file__).resolve().parents[2]
NOW = datetime(2026, 9, 23, 12, 0, tzinfo=UTC)
ORIGIN = "http://127.0.0.1:8787"
TOKEN = "tkn_" + "t" * 39
NONCES = tuple("nonce_" + marker * 43 for marker in "abcde")
CHALLENGE = b"\xfb\xff" + bytes(range(30))
CREDENTIAL_ID = b"\xff\xfb" + bytes(range(30))
USER_HANDLE = b"\xfb\xff\xfe\xfc"
PREPARED_ID = "00000000-0000-4000-8000-000000000001"
IDEMPOTENCY_KEY = "00000000-0000-4000-8000-000000000002"


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _json_bytes(value: object) -> bytes:
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode("utf-8")


def _assertion_fixture() -> dict[str, str]:
    return {
        "authenticator_data_b64": _b64(b"\xfb\xff" + bytes(range(35))),
        "client_data_json_b64": _b64(
            _json_bytes(
                {
                    "challenge": _b64url(CHALLENGE),
                    "crossOrigin": False,
                    "origin": ORIGIN,
                    "type": "webauthn.get",
                }
            )
        ),
        "credential_id_b64": _b64(CREDENTIAL_ID),
        "signature_b64": _b64(b"\xfb\xff\xfe\x00\x01"),
        "user_handle_b64": _b64(USER_HANDLE),
    }


@pytest.fixture(scope="module")
def browser_wire() -> dict[str, Any]:
    node = shutil.which("node")
    assert node is not None, "Node native TypeScript runtime required; no install is attempted"
    options = {
        "allowCredentials": [{"id": _b64url(CREDENTIAL_ID), "type": "public-key"}],
        "challenge": _b64url(CHALLENGE),
        "rpId": "127.0.0.1",
        "timeout": 120_000,
        "userVerification": "required",
    }
    fixture = {
        "assertion": _assertion_fixture(),
        "grant": {
            "expires_at": "2026-09-23T12:02:00Z",
            "step_up_grant_id": "00000000-0000-4000-8000-000000000003",
        },
        "next_nonces": list(NONCES[1:]),
        "now_ms": int(NOW.timestamp()) * 1000,
        "options": {
            "expires_at": "2026-09-23T12:02:00Z",
            "public_key_options_json_b64": _b64(_json_bytes(options)),
        },
        "origin": ORIGIN,
        "overview": {
            "active_profile_count": 1,
            "consent_health": "ok",
            "generated_at": "2026-09-23T12:00:00Z",
            "pending_operation_count": 0,
            "profile_count": 1,
        },
        "required": {
            "code": "step_up_required",
            "display_text": "Verify the fixture operation.",
            "idempotency_key": IDEMPOTENCY_KEY,
            "prepared_mutation_id": PREPARED_ID,
            "required_assurance": "passkey_verified",
        },
        "session": {
            "absolute_expires_at": "2026-09-23T13:00:00Z",
            "access_mode": "loopback",
            "csrf_token": None,
            "idle_expires_at": "2026-09-23T12:30:00Z",
            "loopback_token": TOKEN,
            "proof_nonce": NONCES[0],
        },
    }
    completed = subprocess.run(
        [
            node,
            "--experimental-transform-types",
            str(ROOT / "tests/support/owner_browser_wire_harness.mjs"),
        ],
        cwd=ROOT,
        input=json.dumps(fixture),
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    if completed.stderr:
        print(completed.stderr, file=sys.stderr, end="")
    assert completed.returncode == 0, (
        "Native TS client harness failed; compatible existing Node is required, "
        "and no dependency installation or skip is permitted.\n"
        + completed.stdout
        + completed.stderr
    )
    assert len(completed.stdout.encode("utf-8")) <= 65_536
    result = json.loads(completed.stdout)
    assert type(result) is dict
    return result


def test_browser_assertion_binaries_match_strict_server_dtos(
    browser_wire: dict[str, Any],
) -> None:
    expected = _assertion_fixture()
    login_assertion = PasskeyAssertionApi.model_validate(browser_wire["login_request"]["assertion"])
    assert login_assertion.model_dump(mode="json") == expected
    # The HTTP route validates JSON, where strict UUID fields are wire strings.
    step_up_body = base64.b64decode(
        browser_wire["protected_requests"][2]["body_b64"], validate=True
    )
    step_up = BoundPasskeyAssertionRequest.model_validate_json(step_up_body, strict=True)
    assert step_up.assertion.model_dump(mode="json") == {**expected, "user_handle_b64": None}
    assert str(step_up.prepared_mutation_id) == PREPARED_ID
    assert str(step_up.idempotency_key) == IDEMPOTENCY_KEY
    assert "+" in expected["signature_b64"] and "/" in expected["signature_b64"]
    assert expected["credential_id_b64"].endswith("=")
    assert (
        browser_wire["native_options"]
        == [
            {
                "allowed_ids_b64": [_b64(CREDENTIAL_ID)],
                "challenge_b64": _b64(CHALLENGE),
                "rp_id": "127.0.0.1",
                "user_verification": "required",
            }
        ]
        * 2
    )


def test_browser_proof_jwk_has_only_public_server_fields(
    browser_wire: dict[str, Any],
) -> None:
    encoded = browser_wire["login_request"]["proof_public_key_p256_jwk_b64"]
    raw = base64.b64decode(encoded, validate=True)
    assert _b64(raw) == encoded
    jwk = json.loads(raw)
    assert set(jwk) == {"crv", "kty", "x", "y"}
    assert canonicalize_p256_jwk_json(raw) == _json_bytes(jwk)
    request = PasskeyAssertionRequest.model_validate(browser_wire["login_request"])
    assert request.proof_public_key_p256_jwk_b64 == encoded


def _proof_requests(browser_wire: dict[str, Any]) -> list[LoopbackProofRequest]:
    return [
        LoopbackProofRequest(
            token=item["token"],
            proof=item["proof"],
            method=item["method"],
            canonical_url=item["url"],
            body=base64.b64decode(item["body_b64"], validate=True),
        )
        for item in browser_wire["protected_requests"]
    ]


def _proof_verifier(browser_wire: dict[str, Any]) -> LoopbackDpopVerifier:
    encoded = browser_wire["login_request"]["proof_public_key_p256_jwk_b64"]
    raw = base64.b64decode(encoded, validate=True)
    assert _b64(raw) == encoded
    return LoopbackDpopVerifier(proof_public_key_p256_jwk_json=raw)


def test_default_browser_proofs_match_server_and_rotate_nonce(
    browser_wire: dict[str, Any],
) -> None:
    requests = _proof_requests(browser_wire)
    assert len(requests) == 4
    assert [request.method for request in requests] == ["GET", "POST", "POST", "GET"]
    assert [request.canonical_url for request in requests] == [
        ORIGIN + "/api/v1/overview",
        ORIGIN + "/api/v1/auth/step-up/passkey/options",
        ORIGIN + "/api/v1/auth/step-up/passkey/verify",
        ORIGIN + "/api/v1/overview",
    ]
    assert requests[0].body == requests[3].body == b""
    for request in requests[1:3]:
        assert request.body and _json_bytes(json.loads(request.body)) == request.body
    assert all(request.proof.startswith("tuntun-dpop-v1.") for request in requests)
    verifier = _proof_verifier(browser_wire)
    jti_hashes = set()
    for index, request in enumerate(requests):
        verified = verifier.verify(request, expected_nonce=NONCES[index], now=NOW)
        assert verified.token_sha256 == hashlib.sha256(TOKEN.encode("ascii")).digest()
        assert verified.iat == int(NOW.timestamp())
        jti_hashes.add(verified.jti_sha256)
        prefix, payload_b64url, signature_b64url = request.proof.split(".")
        assert prefix == "tuntun-dpop-v1"
        payload = base64.urlsafe_b64decode(payload_b64url + "=" * (-len(payload_b64url) % 4))
        signature = base64.urlsafe_b64decode(signature_b64url + "=" * (-len(signature_b64url) % 4))
        assert len(signature) == 64
        assert list(json.loads(payload)) == [
            "ath",
            "body_sha256",
            "htm",
            "htu",
            "iat",
            "jti",
            "nonce",
            "v",
        ]
        assert _json_bytes(json.loads(payload)) == payload
    assert len(jti_hashes) == 4


def test_real_browser_post_proof_rejects_request_and_nonce_tampering(
    browser_wire: dict[str, Any],
) -> None:
    request = _proof_requests(browser_wire)[2]
    verifier = _proof_verifier(browser_wire)
    verifier.verify(request, expected_nonce=NONCES[2], now=NOW)
    for altered, error in (
        (replace(request, method="PUT"), "method"),
        (replace(request, canonical_url=request.canonical_url + "?other=1"), "url"),
        (replace(request, token="tkn_" + "x" * 39), "token"),
        (replace(request, body=request.body + b" "), "body"),
    ):
        with pytest.raises(LoopbackDpopRejected, match=error):
            verifier.verify(altered, expected_nonce=NONCES[2], now=NOW)
    with pytest.raises(LoopbackDpopRejected, match="nonce"):
        verifier.verify(request, expected_nonce=NONCES[1], now=NOW)
