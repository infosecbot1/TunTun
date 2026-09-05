from __future__ import annotations

import base64
from datetime import UTC, datetime, timedelta
from uuid import UUID

import httpx
import pytest
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.api.auth_dtos import (
    LoopbackOrLanSessionView,
    PasskeyAssertionRequest,
    PasskeyOptionsRequest,
    PasskeyOptionsView,
)
from tuntun_core.api.middleware import OwnerApiBoundaryConfig
from tuntun_core.api.owner_app import OwnerApiApplication, OwnerAppDependencies, create_owner_app
from tuntun_core.api.owner_auth import (
    LoopbackProofRequest,
    LoopbackProofVerification,
    OwnerAuthPorts,
)

_NOW = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
_TOKEN = "tkn_" + ("a" * 39)
_NONCE = "nonce_" + ("b" * 43)
_NEXT_NONCE = "next_" + ("c" * 43)
_PROOF = "proof." + ("d" * 64)


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


class _Login:
    def __init__(self) -> None:
        self.option_calls = 0

    async def create_passkey_options(
        self,
        request: PasskeyOptionsRequest,
    ) -> PasskeyOptionsView:
        assert request == PasskeyOptionsRequest()
        self.option_calls += 1
        return PasskeyOptionsView(
            public_key_options_json_b64=_b64(b'{"challenge":"test"}'),
            expires_at=_NOW + timedelta(minutes=2),
        )

    async def verify_passkey_assertion(
        self,
        request: PasskeyAssertionRequest,
    ) -> LoopbackOrLanSessionView:
        del request
        return LoopbackOrLanSessionView(
            access_mode="loopback",
            loopback_token=_TOKEN,
            proof_nonce=_NONCE,
            csrf_token=None,
            idle_expires_at=_NOW + timedelta(minutes=15),
            absolute_expires_at=_NOW + timedelta(hours=8),
        )


def _principal() -> AdminSessionPrincipal:
    return AdminSessionPrincipal(
        admin_session_id=UUID("00000000-0000-4000-8000-000000000001"),
        household_id=UUID("00000000-0000-4000-8000-000000000101"),
        subject_id=UUID("00000000-0000-4000-8000-000000000201"),
        owner_generation=1,
        profile_version=1,
        session_version=1,
        access_mode="loopback",
        authenticated_at=_NOW,
        idle_expires_at=_NOW + timedelta(minutes=15),
        absolute_expires_at=_NOW + timedelta(hours=8),
    )


class _Proofs:
    async def verify_once(self, request: LoopbackProofRequest) -> LoopbackProofVerification:
        if request.token != _TOKEN or request.proof != _PROOF:
            raise PermissionError("invalid proof")
        return LoopbackProofVerification(principal=_principal(), next_nonce=_NEXT_NONCE)


class _Sessions:
    def __init__(self) -> None:
        self.revoked: list[str] = []

    async def require_current_loopback_principal(
        self,
        principal: AdminSessionPrincipal,
    ) -> AdminSessionPrincipal:
        return principal

    async def revoke_loopback_token(self, token: str) -> None:
        self.revoked.append(token)


def _app() -> tuple[OwnerApiApplication, _Login, _Sessions]:
    login = _Login()
    sessions = _Sessions()
    dependencies = OwnerAppDependencies(
        boundary=OwnerApiBoundaryConfig(
            access_mode="loopback",
            allowed_host="127.0.0.1:8787",
            allowed_origin="http://127.0.0.1:8787",
        ),
        auth=OwnerAuthPorts(
            login=login,
            loopback_proofs=_Proofs(),
            sessions=sessions,
        ),
    )
    return create_owner_app(dependencies), login, sessions


async def _request(
    app: OwnerApiApplication,
    method: str,
    path: str,
    *,
    client_host: str = "127.0.0.1",
    headers: dict[str, str] | None = None,
    json: object | None = None,
) -> httpx.Response:
    transport = httpx.ASGITransport(app=app, client=(client_host, 47_000))
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://127.0.0.1:8787",
    ) as client:
        return await client.request(method, path, headers=headers, json=json)


@pytest.mark.asyncio
async def test_owner_app_composes_boundary_and_passkey_login() -> None:
    app, login, _sessions = _app()

    response = await _request(
        app,
        "POST",
        "/api/v1/auth/login/passkey/options",
        headers={"Origin": "http://127.0.0.1:8787"},
        json={},
    )

    assert response.status_code == 200
    assert login.option_calls == 1
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["content-security-policy"].startswith("default-src 'self'")
    assert "set-cookie" not in response.headers


@pytest.mark.asyncio
async def test_owner_app_rejects_missing_origin_and_wrong_peer_before_login_port() -> None:
    app, login, _sessions = _app()

    missing_origin = await _request(
        app,
        "POST",
        "/api/v1/auth/login/passkey/options",
        json={},
    )
    wrong_peer = await _request(
        app,
        "POST",
        "/api/v1/auth/login/passkey/options",
        client_host="127.0.0.2",
        headers={"Origin": "http://127.0.0.1:8787"},
        json={},
    )

    assert missing_origin.status_code == 403
    assert wrong_peer.status_code == 403
    assert login.option_calls == 0


@pytest.mark.asyncio
async def test_owner_app_validation_errors_are_generic_and_no_store() -> None:
    app, login, _sessions = _app()
    sentinel = "do-not-reflect-private-input"

    response = await _request(
        app,
        "POST",
        "/api/v1/auth/login/passkey/options",
        headers={"Origin": "http://127.0.0.1:8787"},
        json={"unexpected": sentinel},
    )

    assert response.status_code == 422
    assert response.json() == {"status": "invalid"}
    assert sentinel not in response.text
    assert response.headers["cache-control"] == "no-store"
    assert login.option_calls == 0


@pytest.mark.asyncio
async def test_owner_app_composes_authenticated_logout_and_rotated_nonce() -> None:
    app, _login, sessions = _app()

    response = await _request(
        app,
        "POST",
        "/api/v1/auth/logout",
        headers={
            "Origin": "http://127.0.0.1:8787",
            "Authorization": f"Tuntun {_TOKEN}",
            "DPoP": _PROOF,
        },
    )

    assert response.status_code == 204
    assert response.content == b""
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert response.headers["cache-control"] == "no-store"
    assert sessions.revoked == [_TOKEN]


@pytest.mark.asyncio
async def test_owner_app_has_no_http_docs_or_schema_routes() -> None:
    app, _login, _sessions = _app()

    docs = await _request(app, "GET", "/docs")
    schema = await _request(app, "GET", "/openapi.json")

    assert docs.status_code == 404
    assert schema.status_code == 404


def test_owner_app_rejects_lan_mode_until_lan_auth_is_composed() -> None:
    with pytest.raises(ValueError, match="loopback"):
        OwnerAppDependencies(
            boundary=OwnerApiBoundaryConfig(
                access_mode="lan_https",
                allowed_host="tuntun.home.arpa:8443",
                allowed_origin="https://tuntun.home.arpa:8443",
            ),
            auth=OwnerAuthPorts(login=None, loopback_proofs=None, sessions=None),
        )


def test_owner_app_schema_identity_and_initial_route_inventory_are_exact() -> None:
    app, _login, _sessions = _app()

    schema = app.openapi()

    assert schema["info"] == {"title": "Tuntun Owner API", "version": "1.0.0"}
    assert set(schema["paths"]) == {
        "/api/v1/auth/login/passkey/options",
        "/api/v1/auth/login/passkey/verify",
        "/api/v1/auth/logout",
    }
