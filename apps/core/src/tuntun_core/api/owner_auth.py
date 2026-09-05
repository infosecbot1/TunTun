from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Literal, NoReturn, Protocol
from uuid import UUID

from fastapi import HTTPException, Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.api.auth_dtos import (
    BoundActionRequest,
    BoundPasskeyAssertionRequest,
    CredentialStatusView,
    LoopbackOrLanSessionView,
    OneTimeRecoveryCodesView,
    PasskeyAssertionRequest,
    PasskeyOptionsRequest,
    PasskeyOptionsView,
    PasskeyRegistrationOptionsRequest,
    PasskeyRegistrationRequest,
    PasskeyView,
    PinChallengeRequest,
    PinSetRequest,
)
from tuntun_core.api.dtos import BoundMutationRequest, StepUpGrantView

type OwnerAccessMode = Literal["loopback", "lan_https"]

_AUTHORIZATION_SCHEME: Final = "Tuntun"
_LOOPBACK_CLIENT_HOST: Final = "127.0.0.1"
_NEXT_PROOF_NONCE_STATE_KEY: Final = "_tuntun_owner_next_proof_nonce"
_MAX_BODY_BYTES: Final = 1_048_576
_MAX_CANONICAL_URL_BYTES: Final = 8_192
_MAX_DPOP_BYTES: Final = 16_384
_MIN_LOOPBACK_TOKEN_BYTES: Final = 43
_MAX_LOOPBACK_TOKEN_BYTES: Final = 512
_GENERIC_ERROR_BODY: Final = b'{"status":"error"}'


@dataclass(frozen=True, slots=True, kw_only=True)
class LoopbackProofRequest:
    token: str
    proof: str
    method: str
    canonical_url: str
    body: bytes

    def __post_init__(self) -> None:
        validate_loopback_token_text(self.token)
        _validate_visible_ascii(
            self.proof,
            label="loopback proof",
            min_bytes=1,
            max_bytes=_MAX_DPOP_BYTES,
        )
        _validate_visible_ascii(
            self.method,
            label="http method",
            min_bytes=1,
            max_bytes=16,
        )
        _validate_visible_ascii(
            self.canonical_url,
            label="canonical url",
            min_bytes=1,
            max_bytes=_MAX_CANONICAL_URL_BYTES,
        )
        if type(self.body) is not bytes:
            raise TypeError("loopback proof body must be exact bytes")
        if len(self.body) > _MAX_BODY_BYTES:
            raise ValueError("loopback proof body exceeds owner auth bound")


@dataclass(frozen=True, slots=True, kw_only=True)
class LoopbackProofVerification:
    principal: AdminSessionPrincipal
    next_nonce: str

    def __post_init__(self) -> None:
        if type(self.principal) is not AdminSessionPrincipal:
            raise TypeError("loopback proof verifier must return AdminSessionPrincipal")
        if self.principal.access_mode != "loopback":
            raise ValueError("loopback proof verifier returned non-loopback principal")
        validate_loopback_nonce_text(self.next_nonce)


class OwnerProofNonceMiddleware:
    """Publish the verifier-issued nonce on every post-verification response."""

    def __init__(self, app: ASGIApp) -> None:
        if not callable(app):
            raise TypeError("owner proof nonce middleware requires an ASGI app")
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope.get("type") != "http":
            await self._app(scope, receive, send)
            return

        response_started = False

        async def nonce_send(message: Message) -> None:
            nonlocal response_started
            if message.get("type") != "http.response.start":
                await send(message)
                return
            response_started = True
            nonce = _take_next_proof_nonce(scope)
            if nonce is None:
                await send(message)
                return
            raw_headers = message.get("headers", [])
            if type(raw_headers) is not list:
                raise RuntimeError("owner response headers must be an ASGI list")
            retained: list[tuple[bytes, bytes]] = []
            for item in raw_headers:
                if type(item) is not tuple or len(item) != 2:
                    raise RuntimeError("owner response header shape is invalid")
                name, value = item
                if type(name) is not bytes or type(value) is not bytes:
                    raise RuntimeError("owner response header values must be bytes")
                if name.lower() != b"dpop-nonce":
                    retained.append((name, value))
            retained.append((b"dpop-nonce", nonce.encode("ascii")))
            updated = dict(message)
            updated["headers"] = retained
            await send(updated)

        try:
            await self._app(scope, receive, nonce_send)
        except Exception:
            if response_started:
                raise
            nonce = _take_next_proof_nonce(scope)
            if nonce is None:
                raise
            await send(
                {
                    "type": "http.response.start",
                    "status": 500,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(_GENERIC_ERROR_BODY)).encode("ascii")),
                        (b"cache-control", b"no-store"),
                        (b"dpop-nonce", nonce.encode("ascii")),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": _GENERIC_ERROR_BODY})
            raise


def _take_next_proof_nonce(scope: Scope) -> str | None:
    state = scope.get("state")
    nonce = state.pop(_NEXT_PROOF_NONCE_STATE_KEY, None) if type(state) is dict else None
    if nonce is None:
        return None
    if type(nonce) is not str:
        raise RuntimeError("owner proof nonce state is invalid")
    validate_loopback_nonce_text(nonce)
    return nonce


@dataclass(frozen=True, slots=True, kw_only=True)
class OwnerRequestContext:
    principal: AdminSessionPrincipal
    lan_origin_generation: None = None

    def __post_init__(self) -> None:
        if type(self.principal) is not AdminSessionPrincipal:
            raise TypeError("owner request context requires exact AdminSessionPrincipal")
        if self.principal.access_mode != "loopback":
            raise ValueError("LAN owner request context is not configured")
        if self.lan_origin_generation is not None:
            raise ValueError("LAN origin generation is not configured")


class LoopbackProofVerifierPort(Protocol):
    async def verify_once(self, request: LoopbackProofRequest) -> LoopbackProofVerification:
        """Verify token-bound DPoP over the exact method, URL, and buffered body once."""


class OwnerSessionAuthorityPort(Protocol):
    async def require_current_loopback_principal(
        self,
        principal: AdminSessionPrincipal,
    ) -> AdminSessionPrincipal:
        """Revalidate current owner and loopback session authority in one UoW seam."""

    async def revoke_loopback_token(self, token: str) -> None:
        """Revoke exactly the authenticated loopback token."""


class OwnerLoginPort(Protocol):
    """Passkey login adapter; it owns challenge/session issuance outside this slice."""

    async def create_passkey_options(self, request: PasskeyOptionsRequest) -> PasskeyOptionsView:
        """Create passkey assertion options for loopback owner login."""

    async def verify_passkey_assertion(
        self,
        request: PasskeyAssertionRequest,
    ) -> LoopbackOrLanSessionView:
        """Verify passkey assertion and issue a loopback owner session."""


class OwnerStepUpPort(Protocol):
    async def confirm(
        self,
        request: BoundActionRequest,
        context: OwnerRequestContext,
    ) -> StepUpGrantView:
        """Issue a short action-bound confirmation grant."""

    async def verify_pin(
        self,
        request: PinChallengeRequest,
        context: OwnerRequestContext,
    ) -> StepUpGrantView:
        """Verify the owner PIN and issue a short action-bound grant."""

    async def create_passkey_options(
        self,
        request: BoundActionRequest,
        context: OwnerRequestContext,
    ) -> PasskeyOptionsView:
        """Create action-bound passkey assertion options for step-up."""

    async def verify_passkey_assertion(
        self,
        request: BoundPasskeyAssertionRequest,
        context: OwnerRequestContext,
    ) -> StepUpGrantView:
        """Verify an action-bound passkey assertion and issue a short grant."""


class OwnerCredentialPort(Protocol):
    async def create_passkey_registration_options(
        self,
        request: PasskeyRegistrationOptionsRequest,
        context: OwnerRequestContext,
    ) -> PasskeyOptionsView:
        """Create passkey registration options for the authenticated owner."""

    async def verify_passkey_registration(
        self,
        request: PasskeyRegistrationRequest,
        context: OwnerRequestContext,
    ) -> PasskeyView:
        """Verify and persist a new bound passkey."""

    async def revoke_passkey(
        self,
        credential_id: UUID,
        request: BoundMutationRequest,
        context: OwnerRequestContext,
    ) -> None:
        """Revoke a bound passkey after action-bound step-up."""

    async def set_pin(
        self,
        request: PinSetRequest,
        context: OwnerRequestContext,
    ) -> CredentialStatusView:
        """Set or rotate the local recovery PIN after passkey step-up."""

    async def rotate_recovery_codes(
        self,
        request: BoundMutationRequest,
        context: OwnerRequestContext,
    ) -> OneTimeRecoveryCodesView:
        """Rotate one-time recovery codes after passkey step-up."""


@dataclass(frozen=True, slots=True, kw_only=True)
class OwnerAuthPorts:
    login: OwnerLoginPort | None
    loopback_proofs: LoopbackProofVerifierPort | None
    sessions: OwnerSessionAuthorityPort | None
    step_up: OwnerStepUpPort | None = None
    credentials: OwnerCredentialPort | None = None


def validate_loopback_token_text(value: str) -> None:
    _validate_visible_ascii(
        value,
        label="loopback token",
        min_bytes=_MIN_LOOPBACK_TOKEN_BYTES,
        max_bytes=_MAX_LOOPBACK_TOKEN_BYTES,
    )


def validate_loopback_nonce_text(value: str) -> None:
    _validate_visible_ascii(
        value,
        label="loopback proof nonce",
        min_bytes=_MIN_LOOPBACK_TOKEN_BYTES,
        max_bytes=_MAX_LOOPBACK_TOKEN_BYTES,
    )


def owner_auth_ports_from_request(request: Request) -> OwnerAuthPorts:
    ports = getattr(request.app.state, "owner_auth_ports", None)
    if type(ports) is not OwnerAuthPorts:
        _fail_unavailable("owner_auth_ports_missing")
    return ports


def require_loopback_owner_access(request: Request) -> None:
    access_mode = getattr(request.app.state, "owner_access_mode", None)
    if type(access_mode) is not str or access_mode != "loopback":
        _fail_unavailable("lan_owner_auth_not_configured")
    client_host = request.client.host if request.client is not None else ""
    if client_host != _LOOPBACK_CLIENT_HOST:
        _fail_forbidden("loopback_owner_auth_required")


def reject_loopback_cookies(request: Request) -> None:
    if request.headers.get("cookie") is not None:
        _fail_unauthorized("owner_cookie_auth_rejected")


def loopback_token_from_request(request: Request) -> str:
    header = _single_header(request, "authorization")
    if header is None:
        _fail_unauthorized("owner_authorization_required")
    prefix = f"{_AUTHORIZATION_SCHEME} "
    if not header.startswith(prefix):
        _fail_unauthorized("owner_authorization_scheme_required")
    token = header.removeprefix(prefix)
    try:
        validate_loopback_token_text(token)
    except (TypeError, ValueError):
        _fail_unauthorized("owner_authorization_token_invalid")
    return token


async def owner_context(request: Request) -> OwnerRequestContext:
    require_loopback_owner_access(request)
    reject_loopback_cookies(request)
    ports = owner_auth_ports_from_request(request)
    if ports.loopback_proofs is None or ports.sessions is None:
        _fail_unavailable("owner_auth_ports_missing")
    token = loopback_token_from_request(request)
    proof = dpop_proof_from_request(request)
    body = await request.body()
    if len(body) > _MAX_BODY_BYTES:
        _fail_forbidden("owner_body_too_large_for_proof_binding")
    proof_request = LoopbackProofRequest(
        token=token,
        proof=proof,
        method=request.method,
        canonical_url=str(request.url),
        body=body,
    )
    try:
        verification = await ports.loopback_proofs.verify_once(proof_request)
    except PermissionError:
        _fail_unauthorized("owner_dpop_proof_rejected")
    if type(verification) is not LoopbackProofVerification:
        _fail_unauthorized("owner_dpop_proof_rejected")
    try:
        validate_loopback_nonce_text(verification.next_nonce)
    except (AttributeError, TypeError, ValueError):
        _fail_unauthorized("owner_dpop_proof_rejected")
    principal = verification.principal
    if type(principal) is not AdminSessionPrincipal or principal.access_mode != "loopback":
        _fail_unauthorized("owner_dpop_proof_rejected")
    context = OwnerRequestContext(principal=principal, lan_origin_generation=None)
    context = await revalidate_owner_request_context(request, context)
    request.state.owner_request_context = context
    setattr(request.state, _NEXT_PROOF_NONCE_STATE_KEY, verification.next_nonce)
    return context


async def revalidate_owner_request_context(
    request: Request,
    context: OwnerRequestContext,
) -> OwnerRequestContext:
    """Require the exact authenticated principal to remain currently authorized."""

    if type(context) is not OwnerRequestContext:
        _fail_unauthorized("owner_session_rejected")
    ports = owner_auth_ports_from_request(request)
    if ports.sessions is None:
        _fail_unavailable("owner_auth_ports_missing")
    try:
        current = await ports.sessions.require_current_loopback_principal(context.principal)
    except PermissionError:
        _fail_unauthorized("owner_session_rejected")
    if type(current) is not AdminSessionPrincipal or current.access_mode != "loopback":
        _fail_unauthorized("owner_session_rejected")
    if current != context.principal:
        _fail_unauthorized("owner_session_rejected")
    return context


def dpop_proof_from_request(request: Request) -> str:
    proof = _single_header(request, "dpop")
    if proof is None:
        _fail_unauthorized("owner_dpop_required")
    try:
        _validate_visible_ascii(
            proof,
            label="loopback proof",
            min_bytes=1,
            max_bytes=_MAX_DPOP_BYTES,
        )
    except (TypeError, ValueError):
        _fail_unauthorized("owner_dpop_invalid")
    return proof


def _single_header(request: Request, name: str) -> str | None:
    values = request.headers.getlist(name)
    if len(values) > 1:
        _fail_unauthorized(f"duplicate_{name}_rejected")
    if not values:
        return None
    return values[0]


def _validate_visible_ascii(
    value: str,
    *,
    label: str,
    min_bytes: int,
    max_bytes: int,
) -> None:
    if type(value) is not str:
        raise TypeError(f"{label} must be text")
    encoded = value.encode("utf-8")
    if not min_bytes <= len(encoded) <= max_bytes:
        raise ValueError(f"{label} must be bounded")
    if any(not 33 <= ord(character) <= 126 for character in value):
        raise ValueError(f"{label} must be visible ASCII without whitespace")


def _fail_unauthorized(code: str) -> NoReturn:
    raise HTTPException(
        status_code=401,
        detail={"code": code},
        headers={"Cache-Control": "no-store"},
    )


def _fail_forbidden(code: str) -> NoReturn:
    raise HTTPException(
        status_code=403,
        detail={"code": code},
        headers={"Cache-Control": "no-store"},
    )


def _fail_unavailable(code: str) -> NoReturn:
    raise HTTPException(
        status_code=503,
        detail={"code": code},
        headers={"Cache-Control": "no-store"},
    )


__all__ = (
    "LoopbackProofRequest",
    "LoopbackProofVerification",
    "LoopbackProofVerifierPort",
    "OwnerAccessMode",
    "OwnerAuthPorts",
    "OwnerCredentialPort",
    "OwnerLoginPort",
    "OwnerProofNonceMiddleware",
    "OwnerRequestContext",
    "OwnerSessionAuthorityPort",
    "OwnerStepUpPort",
    "dpop_proof_from_request",
    "loopback_token_from_request",
    "owner_auth_ports_from_request",
    "owner_context",
    "reject_loopback_cookies",
    "revalidate_owner_request_context",
    "require_loopback_owner_access",
    "validate_loopback_nonce_text",
    "validate_loopback_token_text",
)
