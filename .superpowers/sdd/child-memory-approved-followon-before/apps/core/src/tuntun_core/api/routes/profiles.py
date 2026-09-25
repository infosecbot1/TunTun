from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from tuntun_contracts.actions import ActionReceipt, ProfileActionDraft
from tuntun_core.api.dtos import (
    AcceptedOperationView,
    ExactLabelMutationRequest,
    OneTimeDownloadView,
    ProfileDeleteRequest,
    StepUpRequiredView,
)
from tuntun_core.api.mutations import PreparedMutation
from tuntun_core.api.owner_auth import (
    OwnerRequestContext,
    owner_context,
    revalidate_owner_request_context,
)
from tuntun_core.api.owner_reads import CanonicalUuidPath
from tuntun_core.api.profile_action_mapper import (
    ProfileDeleteIntent,
    ProfileExportIntent,
    ProfileLifecycleIntent,
)
from tuntun_core.api.profile_consent_dtos import ProfileExportRequest
from tuntun_core.api.profile_mutations import OwnerProfileMutationPorts
from tuntun_core.services.actions.receipts import ActionReceiptValidator
from tuntun_core.services.data_lifecycle.deletion import ManagedBackupReconciliationPending

_OWNER_CONTEXT = Depends(owner_context)
_NO_STORE = {"Cache-Control": "no-store"}
_CONFLICTS = frozenset(
    {
        "prepared_mutation_intent_mismatch",
        "prepared_mutation_replay_mismatch",
        "prepared_mutation_expired",
        "prepared_mutation_not_open",
    }
)


def register_owner_profile_routes(app: FastAPI) -> None:
    async def export_profile(
        profile_id: CanonicalUuidPath,
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT,
    ) -> JSONResponse:
        payload = await _parse_body(request, ProfileExportRequest)
        intent = ProfileExportIntent(
            profile_id=profile_id,
            exact_label=payload.exact_label,
            format=payload.desired_export.format,
            scope=payload.desired_export.scope,
        )
        response = await _execute_or_prepare(request, context, intent, payload)
        await revalidate_owner_request_context(request, context)
        return response

    async def delete_profile(
        profile_id: CanonicalUuidPath,
        request: Request,
        context: OwnerRequestContext = _OWNER_CONTEXT,
    ) -> JSONResponse:
        payload = await _parse_body(request, ProfileDeleteRequest)
        intent = ProfileDeleteIntent(profile_id=profile_id, exact_label=payload.exact_label)
        response = await _execute_or_prepare(request, context, intent, payload)
        await revalidate_owner_request_context(request, context)
        return response

    app.add_api_route(
        "/api/v1/profiles/{profile_id}/exports",
        export_profile,
        methods=["POST"],
        response_model=OneTimeDownloadView,
        responses={428: {"model": StepUpRequiredView}},
        openapi_extra=_request_schema(ProfileExportRequest),
    )
    app.add_api_route(
        "/api/v1/profiles/{profile_id}",
        delete_profile,
        methods=["DELETE"],
        response_model=AcceptedOperationView,
        responses={428: {"model": StepUpRequiredView}},
        openapi_extra=_request_schema(ProfileDeleteRequest),
    )


async def _parse_body[T: ExactLabelMutationRequest](request: Request, model: type[T]) -> T:
    try:
        if request.scope.get("query_string"):
            raise ValueError("query not allowed")
        raw = await request.body()
        # Pydantic accepts the last duplicate field; a signed mutation must have
        # exactly one unambiguous representation of each submitted field.
        json.loads(raw, object_pairs_hook=_unique_object, parse_constant=_invalid_constant)
        payload = model.model_validate_json(raw, strict=True)
        values = request.headers.getlist("idempotency-key")
        if len(values) != 1 or values[0] != str(payload.idempotency_key):
            raise ValueError("idempotency header mismatch")
        return payload
    except (ValueError, TypeError, UnicodeError, RecursionError, ValidationError) as error:
        raise _error(422, "profile_mutation_invalid") from error


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate field")
        result[key] = value
    return result


def _invalid_constant(value: str) -> None:
    del value
    raise ValueError("invalid JSON constant")


async def _execute_or_prepare(
    request: Request,
    context: OwnerRequestContext,
    intent: ProfileLifecycleIntent,
    payload: ExactLabelMutationRequest,
) -> JSONResponse:
    ports = getattr(request.app.state, "owner_profile_mutation_ports", None)
    if (
        type(ports) is not OwnerProfileMutationPorts
        or ports.mutations is None
        or (type(intent) is ProfileExportIntent and ports.export_view is None)
    ):
        raise _error(503, "profile_mutation_unavailable")
    try:
        if payload.step_up_grant_id is None:
            prepared = await ports.mutations.prepare(context, intent, payload.idempotency_key)
            _require_prepared(prepared, context, intent, payload.idempotency_key)
            view = StepUpRequiredView(
                code="step_up_required",
                prepared_mutation_id=prepared.id,
                idempotency_key=payload.idempotency_key,
                required_assurance="passkey_verified",
                display_text=prepared.display_text,
            )
            return JSONResponse(view.model_dump(mode="json"), status_code=428, headers=_NO_STORE)
        receipt = await ports.mutations.execute(
            context, intent, payload.idempotency_key, payload.step_up_grant_id
        )
        if type(receipt) is not ActionReceipt:
            raise TypeError("profile receipt is invalid")
        ActionReceiptValidator().require_exact(
            receipt,
            proposal_id=receipt.proposal_id,
            household_id=context.principal.household_id,
            action_name=intent.action_name,
            resource_scope=f"profile:{intent.profile_id}",
            resource_id=intent.profile_id,
            idempotency_key=payload.idempotency_key,
        )
        if type(intent) is ProfileExportIntent:
            assert ports.export_view is not None
            result = await ports.export_view(context, receipt)
            if type(result) is not OneTimeDownloadView:
                raise TypeError("profile result is invalid")
            # Revalidate callbacks even when an instance was constructed without validation.
            result = OneTimeDownloadView.model_validate(result.model_dump(mode="python"))
            return JSONResponse(result.model_dump(mode="json"), headers=_NO_STORE)
        accepted = AcceptedOperationView(operation_id=receipt.receipt_id, state="executed")
        return JSONResponse(accepted.model_dump(mode="json"), headers=_NO_STORE)
    except ManagedBackupReconciliationPending as error:
        raise _error(503, "profile_mutation_external_pending") from error
    except PermissionError as error:
        # The action coordinator records the durable ambiguous claim and wraps
        # provider failures with this fixed code; retry reconciles the same claim.
        if str(error) == "execution_ambiguous_requires_reconciliation":
            raise _error(503, "profile_mutation_external_pending") from error
        if str(error) in _CONFLICTS:
            raise _error(409, "profile_mutation_conflict") from error
        raise _error(403, "profile_mutation_rejected") from error
    except KeyError as error:
        raise _error(409, "profile_mutation_conflict") from error
    except Exception as error:
        raise _error(503, "profile_mutation_unavailable") from error


def _require_prepared(
    prepared: PreparedMutation,
    context: OwnerRequestContext,
    intent: ProfileLifecycleIntent,
    key: UUID,
) -> None:
    if type(prepared) is not PreparedMutation:
        raise TypeError("profile preparation is invalid")
    binding = prepared.binding
    draft = prepared.proposal.draft
    if (
        type(draft) is not ProfileActionDraft
        or prepared.proposal.required_assurance != "passkey_verified"
        or prepared.proposal.resource_scope != f"profile:{intent.profile_id}"
        or binding.household_id != context.principal.household_id
        or binding.session_id != context.principal.admin_session_id
        or binding.subject_id != context.principal.subject_id
        or binding.action_name != intent.action_name
        or binding.resource_type != "profile"
        or binding.resource_id != intent.profile_id
        or binding.idempotency_key != key
        or draft.proposal_id != binding.proposal_id
        or draft.action_name != intent.action_name
        or draft.resource_id != intent.profile_id
        or draft.subject_id != intent.profile_id
        or draft.idempotency_key != key
    ):
        raise TypeError("profile preparation scope is invalid")


def _request_schema(model: type[ExactLabelMutationRequest]) -> dict[str, Any]:
    schema = model.model_json_schema()
    definitions = schema.pop("$defs", {})

    def inline(value: Any) -> Any:
        if isinstance(value, list):
            return [inline(item) for item in value]
        if isinstance(value, dict):
            if "$ref" in value:
                return inline(definitions[value["$ref"].removeprefix("#/$defs/")])
            return {key: inline(item) for key, item in value.items()}
        return value

    return {
        "parameters": [
            {
                "name": "Idempotency-Key",
                "in": "header",
                "required": True,
                "schema": {"type": "string", "format": "uuid"},
            }
        ],
        "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": inline(schema)}},
        },
    }


def _error(status: int, code: str) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code}, headers=_NO_STORE)
