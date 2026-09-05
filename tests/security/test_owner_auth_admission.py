from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, Literal, cast
from uuid import UUID

import httpx
import pytest
from fastapi import Depends, FastAPI, HTTPException
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.api.owner_auth import (
    LoopbackProofRequest,
    LoopbackProofVerification,
    LoopbackProofVerifierPort,
    OwnerAuthPorts,
    OwnerProofNonceMiddleware,
    OwnerRequestContext,
    owner_context,
)

pytestmark = pytest.mark.asyncio

_NOW = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
_DEFAULT_SESSION_ID = UUID("00000000-0000-4000-8000-000000000001")
_TOKEN = "tkn_" + ("a" * 39)
_DPOP = "proof." + ("c" * 64)
_NEXT_NONCE = "next_" + ("d" * 43)
_OWNER_CONTEXT_DEPENDENCY = Depends(owner_context)


def _principal(
    session_id: UUID = _DEFAULT_SESSION_ID,
    *,
    access_mode: Literal["loopback", "lan_https"] = "loopback",
) -> AdminSessionPrincipal:
    return AdminSessionPrincipal(
        admin_session_id=session_id,
        household_id=UUID("00000000-0000-4000-8000-000000000101"),
        subject_id=UUID("00000000-0000-4000-8000-000000000201"),
        owner_generation=7,
        profile_version=3,
        session_version=11,
        access_mode=access_mode,
        authenticated_at=_NOW,
        idle_expires_at=_NOW + timedelta(minutes=15),
        absolute_expires_at=_NOW + timedelta(hours=8),
    )


class RecordingProofVerifier:
    def __init__(
        self,
        principal: AdminSessionPrincipal | None = None,
        *,
        reject_reason: str | None = None,
    ) -> None:
        self.principal = principal or _principal()
        self.reject_reason = reject_reason
        self.requests: list[LoopbackProofRequest] = []

    async def verify_once(self, request: LoopbackProofRequest) -> LoopbackProofVerification:
        self.requests.append(request)
        if self.reject_reason is not None:
            raise PermissionError(self.reject_reason)
        return LoopbackProofVerification(
            principal=self.principal,
            next_nonce=_NEXT_NONCE,
        )


class ReplayRejectingProofVerifier:
    def __init__(self, principal: AdminSessionPrincipal | None = None) -> None:
        self.principal = principal or _principal()
        self.requests: list[LoopbackProofRequest] = []

    async def verify_once(self, request: LoopbackProofRequest) -> LoopbackProofVerification:
        self.requests.append(request)
        if len(self.requests) > 1:
            raise PermissionError("dpop_replay")
        return LoopbackProofVerification(
            principal=self.principal,
            next_nonce=_NEXT_NONCE,
        )


class WrongPrincipalProofVerifier:
    def __init__(self) -> None:
        self.requests: list[LoopbackProofRequest] = []

    async def verify_once(self, request: LoopbackProofRequest) -> Any:
        self.requests.append(request)
        return object()


class RecordingSessionAuthority:
    def __init__(
        self,
        *,
        current: AdminSessionPrincipal | None = None,
        reject_reason: str | None = None,
    ) -> None:
        self.current = current
        self.reject_reason = reject_reason
        self.principals: list[AdminSessionPrincipal] = []
        self.revoked_tokens: list[str] = []

    async def require_current_loopback_principal(
        self,
        principal: AdminSessionPrincipal,
    ) -> AdminSessionPrincipal:
        self.principals.append(principal)
        if self.reject_reason is not None:
            raise PermissionError(self.reject_reason)
        return self.current or principal

    async def revoke_loopback_token(self, token: str) -> None:
        self.revoked_tokens.append(token)


def _auth_headers(token: str = _TOKEN, proof: str = _DPOP) -> dict[str, str]:
    return {"Authorization": f"Tuntun {token}", "DPoP": proof}


def _protected_app(
    *,
    proof_verifier: LoopbackProofVerifierPort | None = None,
    session_authority: RecordingSessionAuthority | None = None,
    access_mode: str = "loopback",
    install_ports: bool = True,
    install_access_mode: bool = True,
) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(OwnerProofNonceMiddleware)
    if install_ports:
        app.state.owner_auth_ports = OwnerAuthPorts(
            login=None,
            loopback_proofs=proof_verifier or RecordingProofVerifier(),
            sessions=session_authority or RecordingSessionAuthority(),
        )
    if install_access_mode:
        app.state.owner_access_mode = access_mode
    app.state.endpoint_calls = 0

    @app.api_route("/api/v1/protected", methods=["GET", "POST"])
    async def protected(
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> dict[str, str | None]:
        app.state.endpoint_calls += 1
        assert type(context.principal) is AdminSessionPrincipal
        assert context.lan_origin_generation is None
        return {
            "session": str(context.principal.admin_session_id),
            "lan_origin_generation": context.lan_origin_generation,
        }

    @app.post("/api/v1/prepared")
    async def prepared(
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> None:
        del context
        raise HTTPException(status_code=428, detail={"code": "step_up_required"})

    @app.get("/api/v1/crash")
    async def crash(
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> None:
        del context
        raise RuntimeError("sensitive route failure")

    return app


async def _request(
    app: FastAPI,
    method: str = "GET",
    path: str = "/api/v1/protected",
    *,
    headers: dict[str, str] | None = None,
    content: bytes = b"",
    client_host: str = "127.0.0.1",
) -> httpx.Response:
    transport = httpx.ASGITransport(app=app, client=(client_host, 47000))
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://127.0.0.1:8787",
    ) as client:
        return await client.request(method, path, headers=headers, content=content)


@pytest.mark.parametrize(
    "headers",
    (
        {},
        {"Authorization": f"Bearer {_TOKEN}", "DPoP": _DPOP},
        {"Authorization": f"Tuntun {_TOKEN}"},
        {"DPoP": _DPOP},
    ),
)
async def test_loopback_owner_context_rejects_missing_or_wrong_headers(
    headers: dict[str, str],
) -> None:
    proof = RecordingProofVerifier()
    sessions = RecordingSessionAuthority()
    app = _protected_app(proof_verifier=proof, session_authority=sessions)

    response = await _request(app, headers=headers)

    assert response.status_code == 401
    assert proof.requests == []
    assert sessions.principals == []
    assert app.state.endpoint_calls == 0


async def test_loopback_owner_context_rejects_cookie_auth_before_proof_verification() -> None:
    proof = RecordingProofVerifier()
    sessions = RecordingSessionAuthority()
    app = _protected_app(proof_verifier=proof, session_authority=sessions)

    response = await _request(app, headers={**_auth_headers(), "Cookie": "sid=sneaky"})

    assert response.status_code == 401
    assert proof.requests == []
    assert sessions.principals == []
    assert app.state.endpoint_calls == 0


async def test_loopback_owner_context_binds_exact_method_url_and_raw_body_once() -> None:
    verified = _principal()
    current = verified
    proof = RecordingProofVerifier(verified)
    sessions = RecordingSessionAuthority(current=current)
    app = _protected_app(proof_verifier=proof, session_authority=sessions)
    body = b'{"raw":"bytes","n":1}'

    response = await _request(
        app,
        "POST",
        "/api/v1/protected?space=one%20two&x=1",
        headers=_auth_headers(),
        content=body,
    )

    assert response.status_code == 200
    assert response.json() == {
        "session": str(current.admin_session_id),
        "lan_origin_generation": None,
    }
    assert "set-cookie" not in response.headers
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert len(proof.requests) == 1
    captured = proof.requests[0]
    assert captured.token == _TOKEN
    assert captured.proof == _DPOP
    assert captured.method == "POST"
    assert captured.canonical_url == ("http://127.0.0.1:8787/api/v1/protected?space=one%20two&x=1")
    assert captured.body == body
    assert sessions.principals == [verified]
    assert app.state.endpoint_calls == 1


async def test_loopback_owner_context_rejects_session_principal_substitution() -> None:
    verified = _principal()
    substituted = _principal(UUID("00000000-0000-4000-8000-000000000002"))
    proof = RecordingProofVerifier(verified)
    sessions = RecordingSessionAuthority(current=substituted)
    app = _protected_app(proof_verifier=proof, session_authority=sessions)

    response = await _request(app, headers=_auth_headers())

    assert response.status_code == 401
    assert "dpop-nonce" not in response.headers
    assert app.state.endpoint_calls == 0


async def test_verified_proof_rotates_nonce_on_exception_response() -> None:
    app = _protected_app()

    response = await _request(
        app,
        method="POST",
        path="/api/v1/prepared",
        headers=_auth_headers(),
    )

    assert response.status_code == 428
    assert response.headers["dpop-nonce"] == _NEXT_NONCE


async def test_verified_proof_rotates_nonce_on_unhandled_route_failure() -> None:
    app = _protected_app()
    transport = httpx.ASGITransport(
        app=app,
        client=("127.0.0.1", 47000),
        raise_app_exceptions=False,
    )

    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://127.0.0.1:8787",
    ) as client:
        response = await client.get("/api/v1/crash", headers=_auth_headers())

    assert response.status_code == 500
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {"status": "error"}


async def test_unhandled_route_failure_remains_observable_after_safe_response() -> None:
    app = _protected_app()
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 47000))

    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://127.0.0.1:8787",
    ) as client:
        with pytest.raises(RuntimeError, match="sensitive route failure"):
            await client.get("/api/v1/crash", headers=_auth_headers())


async def test_loopback_owner_context_delegates_proof_mismatch_to_verifier() -> None:
    proof = RecordingProofVerifier(reject_reason="proof_mismatch")
    sessions = RecordingSessionAuthority()
    app = _protected_app(proof_verifier=proof, session_authority=sessions)

    response = await _request(app, headers=_auth_headers(proof="bad-proof"))

    assert response.status_code == 401
    assert len(proof.requests) == 1
    assert proof.requests[0].proof == "bad-proof"
    assert sessions.principals == []
    assert app.state.endpoint_calls == 0


async def test_loopback_owner_context_delegates_replay_detection_to_proof_verifier() -> None:
    proof = ReplayRejectingProofVerifier()
    sessions = RecordingSessionAuthority()
    app = _protected_app(proof_verifier=proof, session_authority=sessions)

    first = await _request(app, headers=_auth_headers())
    second = await _request(app, headers=_auth_headers())

    assert first.status_code == 200
    assert second.status_code == 401
    assert len(proof.requests) == 2
    assert sessions.principals == [proof.principal]
    assert app.state.endpoint_calls == 1


@pytest.mark.parametrize("reason", ("stale_owner", "revoked_session", "expired_session"))
async def test_loopback_owner_context_revalidates_current_authority_fail_closed(
    reason: str,
) -> None:
    verified = _principal()
    proof = RecordingProofVerifier(verified)
    sessions = RecordingSessionAuthority(reject_reason=reason)
    app = _protected_app(proof_verifier=proof, session_authority=sessions)

    response = await _request(app, headers=_auth_headers())

    assert response.status_code == 401
    assert len(proof.requests) == 1
    assert sessions.principals == [verified]
    assert sessions.revoked_tokens == []
    assert app.state.endpoint_calls == 0


async def test_loopback_owner_context_rejects_non_principal_verifier_result() -> None:
    wrong_proof = WrongPrincipalProofVerifier()
    sessions = RecordingSessionAuthority()
    app = _protected_app(
        proof_verifier=cast(LoopbackProofVerifierPort, wrong_proof),
        session_authority=sessions,
    )

    response = await _request(app, headers=_auth_headers())

    assert response.status_code == 401
    assert len(wrong_proof.requests) == 1
    assert sessions.principals == []
    assert app.state.endpoint_calls == 0


async def test_loopback_owner_context_rejects_lan_when_owner_lan_is_not_configured() -> None:
    proof = RecordingProofVerifier()
    sessions = RecordingSessionAuthority()
    app = _protected_app(
        proof_verifier=proof,
        session_authority=sessions,
        access_mode="lan_https",
    )

    response = await _request(app, headers=_auth_headers())

    assert response.status_code == 503
    assert proof.requests == []
    assert sessions.principals == []
    assert app.state.endpoint_calls == 0


async def test_loopback_owner_context_rejects_non_loopback_client_before_proof() -> None:
    proof = RecordingProofVerifier()
    sessions = RecordingSessionAuthority()
    app = _protected_app(proof_verifier=proof, session_authority=sessions)

    response = await _request(app, headers=_auth_headers(), client_host="192.0.2.10")

    assert response.status_code == 403
    assert proof.requests == []
    assert sessions.principals == []
    assert app.state.endpoint_calls == 0


@pytest.mark.parametrize("client_host", ("::1", "localhost"))
async def test_loopback_owner_context_requires_exact_ipv4_listener_peer(
    client_host: str,
) -> None:
    proof = RecordingProofVerifier()
    sessions = RecordingSessionAuthority()
    app = _protected_app(proof_verifier=proof, session_authority=sessions)

    response = await _request(app, headers=_auth_headers(), client_host=client_host)

    assert response.status_code == 403
    assert proof.requests == []
    assert sessions.principals == []
    assert app.state.endpoint_calls == 0


async def test_loopback_owner_context_fails_closed_without_access_mode() -> None:
    proof = RecordingProofVerifier()
    sessions = RecordingSessionAuthority()
    app = _protected_app(
        proof_verifier=proof,
        session_authority=sessions,
        install_access_mode=False,
    )

    response = await _request(app, headers=_auth_headers())

    assert response.status_code == 503
    assert proof.requests == []
    assert sessions.principals == []
    assert app.state.endpoint_calls == 0


async def test_loopback_owner_context_fails_closed_when_ports_are_missing() -> None:
    app = _protected_app(install_ports=False)

    response = await _request(app, headers=_auth_headers())

    assert response.status_code == 503
    assert app.state.endpoint_calls == 0
