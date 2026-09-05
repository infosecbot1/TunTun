from __future__ import annotations

from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from tuntun_core.api.auth_dtos import (
    LoopbackOrLanSessionView,
    PasskeyAssertionRequest,
    PasskeyOptionsRequest,
    PasskeyOptionsView,
)
from tuntun_core.api.owner_auth import (
    OwnerProofNonceMiddleware,
    OwnerRequestContext,
    loopback_token_from_request,
    owner_auth_ports_from_request,
    owner_context,
    reject_loopback_cookies,
    require_loopback_owner_access,
    validate_loopback_nonce_text,
    validate_loopback_token_text,
)

_OWNER_CONTEXT_DEPENDENCY = Depends(owner_context)


def register_owner_auth_routes(app: FastAPI) -> None:
    app.add_middleware(OwnerProofNonceMiddleware)

    async def login_passkey_options(
        payload: PasskeyOptionsRequest,
        request: Request,
    ) -> PasskeyOptionsView:
        require_loopback_owner_access(request)
        reject_loopback_cookies(request)
        ports = owner_auth_ports_from_request(request)
        if ports.login is None:
            raise _owner_auth_unavailable()
        result = await ports.login.create_passkey_options(payload)
        if type(result) is not PasskeyOptionsView:
            raise _owner_auth_unavailable()
        return result

    async def login_passkey_verify(
        payload: PasskeyAssertionRequest,
        request: Request,
    ) -> LoopbackOrLanSessionView:
        require_loopback_owner_access(request)
        reject_loopback_cookies(request)
        ports = owner_auth_ports_from_request(request)
        if ports.login is None:
            raise _owner_auth_unavailable()
        try:
            result = await ports.login.verify_passkey_assertion(payload)
        except PermissionError as error:
            raise _owner_auth_rejected() from error
        if type(result) is not LoopbackOrLanSessionView:
            raise _owner_auth_unavailable()
        if (
            result.access_mode != "loopback"
            or result.loopback_token is None
            or result.proof_nonce is None
            or result.csrf_token is not None
        ):
            raise _owner_auth_unavailable()
        try:
            validate_loopback_token_text(result.loopback_token)
            validate_loopback_nonce_text(result.proof_nonce)
        except (TypeError, ValueError) as error:
            raise _owner_auth_unavailable() from error
        return result

    async def logout(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> Response:
        del context
        ports = owner_auth_ports_from_request(request)
        if ports.sessions is None:
            raise _owner_auth_unavailable()
        token = loopback_token_from_request(request)
        try:
            await ports.sessions.revoke_loopback_token(token)
        except PermissionError as error:
            raise _owner_auth_rejected() from error
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    app.add_api_route(
        "/api/v1/auth/login/passkey/options",
        login_passkey_options,
        methods=["POST"],
        response_model=PasskeyOptionsView,
        name="owner_auth.login_passkey_options",
    )
    app.add_api_route(
        "/api/v1/auth/login/passkey/verify",
        login_passkey_verify,
        methods=["POST"],
        response_model=LoopbackOrLanSessionView,
        name="owner_auth.login_passkey_verify",
    )
    app.add_api_route(
        "/api/v1/auth/logout",
        logout,
        methods=["POST"],
        status_code=status.HTTP_204_NO_CONTENT,
        name="owner_auth.logout",
    )


def _owner_auth_unavailable() -> HTTPException:
    return HTTPException(
        status_code=503,
        detail={"code": "owner_auth_ports_missing"},
        headers={"Cache-Control": "no-store"},
    )


def _owner_auth_rejected() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail={"code": "owner_auth_rejected"},
        headers={"Cache-Control": "no-store"},
    )


__all__ = ("register_owner_auth_routes",)
