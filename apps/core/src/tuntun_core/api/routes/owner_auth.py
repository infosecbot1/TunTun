from __future__ import annotations

from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from pydantic import ValidationError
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
    PreparedMutationConfirmationRequest,
)
from tuntun_core.api.dtos import BoundMutationRequest, OwnerApiModel, StepUpGrantView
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

    async def step_up_confirmation(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> StepUpGrantView:
        payload = await _parse_json_body(request, PreparedMutationConfirmationRequest)
        ports = owner_auth_ports_from_request(request)
        if ports.step_up is None:
            raise _owner_auth_unavailable()
        try:
            result = await ports.step_up.confirm(payload, context)
        except PermissionError as error:
            raise _owner_auth_rejected() from error
        if type(result) is not StepUpGrantView:
            raise _owner_auth_unavailable()
        return result

    async def step_up_pin(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> StepUpGrantView:
        payload = await _parse_json_body(request, PinChallengeRequest)
        ports = owner_auth_ports_from_request(request)
        if ports.step_up is None:
            raise _owner_auth_unavailable()
        try:
            result = await ports.step_up.verify_pin(payload, context)
        except PermissionError as error:
            raise _owner_auth_rejected() from error
        if type(result) is not StepUpGrantView:
            raise _owner_auth_unavailable()
        return result

    async def step_up_passkey_options(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> PasskeyOptionsView:
        payload = await _parse_json_body(request, BoundActionRequest)
        ports = owner_auth_ports_from_request(request)
        if ports.step_up is None:
            raise _owner_auth_unavailable()
        try:
            result = await ports.step_up.create_passkey_options(payload, context)
        except PermissionError as error:
            raise _owner_auth_rejected() from error
        if type(result) is not PasskeyOptionsView:
            raise _owner_auth_unavailable()
        return result

    async def step_up_passkey_verify(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> StepUpGrantView:
        payload = await _parse_json_body(request, BoundPasskeyAssertionRequest)
        ports = owner_auth_ports_from_request(request)
        if ports.step_up is None:
            raise _owner_auth_unavailable()
        try:
            result = await ports.step_up.verify_passkey_assertion(payload, context)
        except PermissionError as error:
            raise _owner_auth_rejected() from error
        if type(result) is not StepUpGrantView:
            raise _owner_auth_unavailable()
        return result

    async def passkey_registration_options(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> PasskeyOptionsView:
        payload = await _parse_json_body(request, PasskeyRegistrationOptionsRequest)
        ports = owner_auth_ports_from_request(request)
        if ports.credentials is None:
            raise _owner_auth_unavailable()
        try:
            result = await ports.credentials.create_passkey_registration_options(payload, context)
        except PermissionError as error:
            raise _owner_auth_rejected() from error
        if type(result) is not PasskeyOptionsView:
            raise _owner_auth_unavailable()
        return result

    async def passkey_registration_verify(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> PasskeyView:
        payload = await _parse_json_body(request, PasskeyRegistrationRequest)
        ports = owner_auth_ports_from_request(request)
        if ports.credentials is None:
            raise _owner_auth_unavailable()
        try:
            result = await ports.credentials.verify_passkey_registration(payload, context)
        except PermissionError as error:
            raise _owner_auth_rejected() from error
        if type(result) is not PasskeyView:
            raise _owner_auth_unavailable()
        return result

    async def passkey_revoke(
        credential_id: UUID,
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> Response:
        payload = await _parse_json_body(request, BoundMutationRequest)
        ports = owner_auth_ports_from_request(request)
        if ports.credentials is None:
            raise _owner_auth_unavailable()
        try:
            await ports.credentials.revoke_passkey(credential_id, payload, context)
        except PermissionError as error:
            raise _owner_auth_rejected() from error
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    async def pin_set(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> CredentialStatusView:
        payload = await _parse_json_body(request, PinSetRequest)
        ports = owner_auth_ports_from_request(request)
        if ports.credentials is None:
            raise _owner_auth_unavailable()
        try:
            result = await ports.credentials.set_pin(payload, context)
        except PermissionError as error:
            raise _owner_auth_rejected() from error
        if type(result) is not CredentialStatusView:
            raise _owner_auth_unavailable()
        return result

    async def recovery_codes_rotate(
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT_DEPENDENCY,
    ) -> OneTimeRecoveryCodesView:
        payload = await _parse_json_body(request, BoundMutationRequest)
        ports = owner_auth_ports_from_request(request)
        if ports.credentials is None:
            raise _owner_auth_unavailable()
        try:
            result = await ports.credentials.rotate_recovery_codes(payload, context)
        except PermissionError as error:
            raise _owner_auth_rejected() from error
        if type(result) is not OneTimeRecoveryCodesView:
            raise _owner_auth_unavailable()
        return result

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
    app.add_api_route(
        "/api/v1/auth/step-up/confirmation",
        step_up_confirmation,
        methods=["POST"],
        response_model=StepUpGrantView,
        name="owner_auth.step_up_confirmation",
    )
    app.add_api_route(
        "/api/v1/auth/step-up/pin",
        step_up_pin,
        methods=["POST"],
        response_model=StepUpGrantView,
        name="owner_auth.step_up_pin",
    )
    app.add_api_route(
        "/api/v1/auth/step-up/passkey/options",
        step_up_passkey_options,
        methods=["POST"],
        response_model=PasskeyOptionsView,
        name="owner_auth.step_up_passkey_options",
    )
    app.add_api_route(
        "/api/v1/auth/step-up/passkey/verify",
        step_up_passkey_verify,
        methods=["POST"],
        response_model=StepUpGrantView,
        name="owner_auth.step_up_passkey_verify",
    )
    app.add_api_route(
        "/api/v1/credentials/passkeys/registration/options",
        passkey_registration_options,
        methods=["POST"],
        response_model=PasskeyOptionsView,
        name="owner_auth.passkey_registration_options",
    )
    app.add_api_route(
        "/api/v1/credentials/passkeys/registration/verify",
        passkey_registration_verify,
        methods=["POST"],
        response_model=PasskeyView,
        name="owner_auth.passkey_registration_verify",
    )
    app.add_api_route(
        "/api/v1/credentials/passkeys/{credential_id}",
        passkey_revoke,
        methods=["DELETE"],
        status_code=status.HTTP_204_NO_CONTENT,
        name="owner_auth.passkey_revoke",
    )
    app.add_api_route(
        "/api/v1/credentials/pin",
        pin_set,
        methods=["PUT"],
        response_model=CredentialStatusView,
        name="owner_auth.pin_set",
    )
    app.add_api_route(
        "/api/v1/credentials/recovery-codes",
        recovery_codes_rotate,
        methods=["POST"],
        response_model=OneTimeRecoveryCodesView,
        name="owner_auth.recovery_codes_rotate",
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


async def _parse_json_body[T: OwnerApiModel](request: Request, model: type[T]) -> T:
    try:
        payload = model.model_validate_json(await request.body(), strict=True)
    except ValidationError as error:
        raise HTTPException(
            status_code=422,
            detail={"code": "owner_auth_body_invalid"},
            headers={"Cache-Control": "no-store"},
        ) from error
    if type(payload) is not model:
        raise _owner_auth_unavailable()
    return payload


__all__ = ("register_owner_auth_routes",)
