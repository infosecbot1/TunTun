from __future__ import annotations

import base64
from datetime import UTC, datetime, timedelta
from uuid import UUID

import httpx
import pytest
from fastapi import FastAPI
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.api.auth_dtos import (
    LoopbackOrLanSessionView,
    PasskeyAssertionRequest,
    PasskeyOptionsRequest,
    PasskeyOptionsView,
)
from tuntun_core.api.owner_auth import (
    LoopbackProofRequest,
    LoopbackProofVerification,
    OwnerAuthPorts,
)
from tuntun_core.api.routes.owner_auth import register_owner_auth_routes

pytestmark = pytest.mark.asyncio

_NOW = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
_TOKEN = "tkn_" + ("a" * 39)
_OTHER_TOKEN = "tkn_" + ("b" * 39)
_DPOP = "proof." + ("c" * 64)
_NONCE = "nonce_" + ("d" * 43)
_NEXT_NONCE = "next_" + ("e" * 43)


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def _principal() -> AdminSessionPrincipal:
    return AdminSessionPrincipal(
        admin_session_id=UUID("00000000-0000-4000-8000-000000000001"),
        household_id=UUID("00000000-0000-4000-8000-000000000101"),
        subject_id=UUID("00000000-0000-4000-8000-000000000201"),
        owner_generation=7,
        profile_version=3,
        session_version=11,
        access_mode="loopback",
        authenticated_at=_NOW,
        idle_expires_at=_NOW + timedelta(minutes=15),
        absolute_expires_at=_NOW + timedelta(hours=8),
    )


def _auth_headers(token: str = _TOKEN, proof: str = _DPOP) -> dict[str, str]:
    return {"Authorization": f"Tuntun {token}", "DPoP": proof}


def _passkey_assertion_payload() -> dict[str, object]:
    return {
        "assertion": {
            "credential_id_b64": _b64(b"credential-id"),
            "client_data_json_b64": _b64(b'{"type":"webauthn.get"}'),
            "authenticator_data_b64": _b64(b"authenticator-data"),
            "signature_b64": _b64(b"signature"),
        },
        "proof_public_key_p256_jwk_b64": _b64(b'{"kty":"EC","crv":"P-256","x":"x","y":"y"}'),
    }


class RecordingLoginPort:
    def __init__(
        self,
        *,
        loopback_token: str = _TOKEN,
        proof_nonce: str = _NONCE,
    ) -> None:
        self.loopback_token = loopback_token
        self.proof_nonce = proof_nonce
        self.options_requests: list[PasskeyOptionsRequest] = []
        self.verify_requests: list[PasskeyAssertionRequest] = []

    async def create_passkey_options(
        self,
        request: PasskeyOptionsRequest,
    ) -> PasskeyOptionsView:
        self.options_requests.append(request)
        return PasskeyOptionsView(
            public_key_options_json_b64=_b64(b'{"challenge":"abc"}'),
            expires_at=_NOW + timedelta(minutes=2),
        )

    async def verify_passkey_assertion(
        self,
        request: PasskeyAssertionRequest,
    ) -> LoopbackOrLanSessionView:
        self.verify_requests.append(request)
        return LoopbackOrLanSessionView(
            access_mode="loopback",
            loopback_token=self.loopback_token,
            proof_nonce=self.proof_nonce,
            csrf_token=None,
            idle_expires_at=_NOW + timedelta(minutes=15),
            absolute_expires_at=_NOW + timedelta(hours=8),
        )


class TokenCheckingProofVerifier:
    def __init__(self, accepted_token: str = _TOKEN) -> None:
        self.accepted_token = accepted_token
        self.requests: list[LoopbackProofRequest] = []

    async def verify_once(self, request: LoopbackProofRequest) -> LoopbackProofVerification:
        self.requests.append(request)
        if request.token != self.accepted_token:
            raise PermissionError("unknown_loopback_token")
        return LoopbackProofVerification(
            principal=_principal(),
            next_nonce=_NEXT_NONCE,
        )


class RecordingSessionAuthority:
    def __init__(self) -> None:
        self.principals: list[AdminSessionPrincipal] = []
        self.revoked_tokens: list[str] = []

    async def require_current_loopback_principal(
        self,
        principal: AdminSessionPrincipal,
    ) -> AdminSessionPrincipal:
        self.principals.append(principal)
        return principal

    async def revoke_loopback_token(self, token: str) -> None:
        self.revoked_tokens.append(token)


def _auth_app(
    *,
    login: RecordingLoginPort | None = None,
    proof: TokenCheckingProofVerifier | None = None,
    sessions: RecordingSessionAuthority | None = None,
    access_mode: str = "loopback",
    install_ports: bool = True,
) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    if install_ports:
        app.state.owner_auth_ports = OwnerAuthPorts(
            login=login,
            loopback_proofs=proof,
            sessions=sessions,
        )
    app.state.owner_access_mode = access_mode
    register_owner_auth_routes(app)
    return app


async def _client_request(
    app: FastAPI,
    method: str,
    path: str,
    *,
    headers: dict[str, str] | None = None,
    json: dict[str, object] | None = None,
) -> httpx.Response:
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 47000))
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://127.0.0.1:8787",
    ) as client:
        return await client.request(method, path, headers=headers, json=json)


async def test_login_passkey_routes_delegate_to_typed_ports_without_cookies() -> None:
    login = RecordingLoginPort()
    app = _auth_app(login=login)

    options_response = await _client_request(
        app,
        "POST",
        "/api/v1/auth/login/passkey/options",
        json={},
    )
    verify_response = await _client_request(
        app,
        "POST",
        "/api/v1/auth/login/passkey/verify",
        json=_passkey_assertion_payload(),
    )

    assert options_response.status_code == 200
    assert "set-cookie" not in options_response.headers
    assert "dpop-nonce" not in options_response.headers
    assert login.options_requests == [PasskeyOptionsRequest()]
    assert options_response.json()["public_key_options_json_b64"] == _b64(b'{"challenge":"abc"}')
    assert verify_response.status_code == 200
    assert "set-cookie" not in verify_response.headers
    assert "dpop-nonce" not in verify_response.headers
    assert verify_response.json()["access_mode"] == "loopback"
    assert verify_response.json()["loopback_token"] == _TOKEN
    assert verify_response.json()["proof_nonce"] == _NONCE
    assert verify_response.json()["csrf_token"] is None
    assert len(login.verify_requests) == 1
    assert type(login.verify_requests[0]) is PasskeyAssertionRequest


async def test_login_passkey_routes_reject_cookie_before_typed_port() -> None:
    login = RecordingLoginPort()
    app = _auth_app(login=login)

    response = await _client_request(
        app,
        "POST",
        "/api/v1/auth/login/passkey/verify",
        headers={"Cookie": "sid=sneaky"},
        json=_passkey_assertion_payload(),
    )

    assert response.status_code == 401
    assert login.verify_requests == []


async def test_login_passkey_routes_fail_closed_when_ports_are_missing() -> None:
    response_without_state = await _client_request(
        _auth_app(install_ports=False),
        "POST",
        "/api/v1/auth/login/passkey/options",
        json={},
    )
    response_without_login_port = await _client_request(
        _auth_app(login=None),
        "POST",
        "/api/v1/auth/login/passkey/verify",
        json=_passkey_assertion_payload(),
    )

    assert response_without_state.status_code == 503
    assert response_without_login_port.status_code == 503


async def test_login_passkey_routes_reject_lan_when_not_configured() -> None:
    login = RecordingLoginPort()
    app = _auth_app(login=login, access_mode="lan_https")

    response = await _client_request(
        app,
        "POST",
        "/api/v1/auth/login/passkey/options",
        json={},
    )

    assert response.status_code == 503
    assert login.options_requests == []
    assert login.verify_requests == []


@pytest.mark.parametrize(
    ("loopback_token", "proof_nonce"),
    (
        (("x" * 42) + "\n", _NONCE),
        (_TOKEN, ("y" * 42) + "\n"),
    ),
)
async def test_login_passkey_verify_fails_closed_on_unsafe_token_or_nonce_text(
    loopback_token: str,
    proof_nonce: str,
) -> None:
    login = RecordingLoginPort(loopback_token=loopback_token, proof_nonce=proof_nonce)
    app = _auth_app(login=login)

    response = await _client_request(
        app,
        "POST",
        "/api/v1/auth/login/passkey/verify",
        json=_passkey_assertion_payload(),
    )

    assert response.status_code == 503
    assert len(login.verify_requests) == 1


async def test_logout_revokes_only_the_authenticated_loopback_token() -> None:
    proof = TokenCheckingProofVerifier()
    sessions = RecordingSessionAuthority()
    app = _auth_app(proof=proof, sessions=sessions)

    ok = await _client_request(
        app,
        "POST",
        "/api/v1/auth/logout",
        headers=_auth_headers(),
    )
    wrong_token = await _client_request(
        app,
        "POST",
        "/api/v1/auth/logout",
        headers=_auth_headers(token=_OTHER_TOKEN),
    )

    assert ok.status_code == 204
    assert "set-cookie" not in ok.headers
    assert ok.headers["dpop-nonce"] == _NEXT_NONCE
    assert wrong_token.status_code == 401
    assert sessions.revoked_tokens == [_TOKEN]
    assert len(proof.requests) == 2
    assert proof.requests[0].method == "POST"
    assert proof.requests[0].canonical_url == "http://127.0.0.1:8787/api/v1/auth/logout"
    assert proof.requests[0].body == b""
