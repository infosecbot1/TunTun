from __future__ import annotations

from collections.abc import Sequence
from copy import deepcopy
from pathlib import Path
from typing import TYPE_CHECKING, Final

import yaml
from tuntun_contracts.base import registered_contract_models
from tuntun_core.api import (
    auth_dtos,
    identity_memory_dtos,
    lifecycle_dtos,
    owner_admin_dtos,
    profile_consent_dtos,
)
from tuntun_core.api.dtos import PREEMPTIVE_PRIVACY_REQUEST_MODELS, StepUpRequiredView
from tuntun_core.api.owner_dto_registry import (
    OWNER_API_CONCRETE_DTO_MODELS,
    OWNER_API_DOMAIN_MUTATION_REQUEST_MODELS,
    OWNER_API_ROUTE_BINDINGS,
    OwnerApiRouteDtoBinding,
    OwnerApiRouteDtoTarget,
    OwnerApiRouteSentinel,
    OwnerApiRouteTarget,
    OwnerApiRouteUnionTarget,
)
from tuntun_core.api.route_contract import owner_download_response_content

if TYPE_CHECKING:
    from scripts.contract_generator_common import build_model_schemas, run_generator
elif __package__:
    from .contract_generator_common import build_model_schemas, run_generator
else:
    from contract_generator_common import build_model_schemas, run_generator

OUTPUT_PATH: Final = Path("packages/contracts/openapi/admin-v1.yaml")
_UNAUTHENTICATED_ROUTES: Final = frozenset(
    {
        ("POST", "/api/v1/auth/login/passkey/options"),
        ("POST", "/api/v1/auth/login/passkey/verify"),
    }
)
_SECURITY_REQUIREMENT: Final[dict[str, list[str]]] = {
    "TuntunAuthorization": [],
    "TuntunDPoP": [],
}


def _model_key(model: type[object]) -> str:
    return f"{model.__module__}.{model.__qualname__}"


def _component_ref(model: type[object]) -> dict[str, str]:
    return {"$ref": f"#/components/schemas/{_model_key(model)}"}


def _union_component_key(target: OwnerApiRouteUnionTarget) -> str:
    modules = {variant.__module__ for variant in target.variants}
    if len(modules) != 1:
        raise RuntimeError("owner route union variants must share one public module")
    return f"{next(iter(modules))}.{target.name}"


def _union_schema(target: OwnerApiRouteUnionTarget) -> dict[str, object]:
    return {
        "oneOf": [_component_ref(variant) for variant in target.variants],
        "discriminator": {
            "propertyName": target.discriminator,
            "mapping": {
                _discriminator_value(variant, target.discriminator): (
                    f"#/components/schemas/{_model_key(variant)}"
                )
                for variant in target.variants
            },
        },
    }


def _discriminator_value(model: type[object], discriminator: str) -> str:
    field = getattr(model, "model_fields", {}).get(discriminator)
    annotation = getattr(field, "annotation", None)
    values: tuple[object, ...] = getattr(annotation, "__args__", ())
    if len(values) != 1:
        raise RuntimeError("owner route union discriminator must be one string literal")
    value = values[0]
    if type(value) is not str:
        raise RuntimeError("owner route union discriminator must be one string literal")
    return value


def _schema_property(
    schemas: dict[str, object],
    model: type[object],
    field_name: str,
) -> dict[str, object]:
    schema = schemas.get(_model_key(model))
    if not isinstance(schema, dict):
        raise RuntimeError("owner path model schema is missing")
    properties = schema.get("properties")
    if not isinstance(properties, dict):
        raise RuntimeError("owner path model properties are missing")
    field_schema = properties.get(field_name)
    if not isinstance(field_schema, dict):
        raise RuntimeError("owner path field schema is missing")
    return deepcopy(field_schema)


def _path_parameter_schemas(schemas: dict[str, object]) -> dict[str, dict[str, object]]:
    return {
        "credential_id": _schema_property(schemas, auth_dtos.PasskeyView, "credential_id"),
        "profile_id": _schema_property(schemas, profile_consent_dtos.ProfileView, "profile_id"),
        "purpose": _schema_property(schemas, profile_consent_dtos.ConsentReceiptView, "purpose"),
        "enrollment_id": _schema_property(
            schemas,
            identity_memory_dtos.EnrollmentView,
            "enrollment_id",
        ),
        "memory_id": _schema_property(
            schemas,
            identity_memory_dtos.OpaqueAdminMemoryView,
            "memory_handle",
        ),
        "approval_id": _schema_property(
            schemas,
            owner_admin_dtos.ApprovalView,
            "approval_id",
        ),
        "provider": _schema_property(schemas, owner_admin_dtos.ProviderView, "provider"),
        "gesture": {"type": "string", "enum": ["nod"]},
        "backup_id": _schema_property(schemas, lifecycle_dtos.BackupView, "backup_handle"),
        "one_time_token": _schema_property(
            schemas,
            lifecycle_dtos.OneTimeDownloadView,
            "one_time_token",
        ),
    }


def _operation_id(method: str, path: str) -> str:
    suffix = path.removeprefix("/api/v1/").replace("{", "by_").replace("}", "")
    return f"owner_{method.lower()}_{suffix.replace('/', '_').replace('-', '_')}"


def _path_parameter_names(path: str) -> tuple[str, ...]:
    return tuple(
        segment[1:-1]
        for segment in path.split("/")
        if segment.startswith("{") and segment.endswith("}")
    )


def _query_parameters(
    target: OwnerApiRouteDtoTarget,
    schemas: dict[str, object],
) -> list[dict[str, object]]:
    schema = schemas.get(_model_key(target.model))
    if not isinstance(schema, dict):
        raise RuntimeError("owner query model schema is missing")
    properties = schema.get("properties")
    required = schema.get("required", [])
    if not isinstance(properties, dict) or not isinstance(required, list):
        raise RuntimeError("owner query model schema is invalid")
    required_names = set(required)
    parameters: list[dict[str, object]] = []
    for name, field_schema in properties.items():
        if not isinstance(name, str) or not isinstance(field_schema, dict):
            continue
        parameter = {
            "name": name,
            "in": "query",
            "required": name in required_names,
            "schema": deepcopy(field_schema),
        }
        if field_schema.get("type") == "array":
            parameter["style"] = "form"
            parameter["explode"] = False
        parameters.append(parameter)
    return parameters


def _response_content(target: OwnerApiRouteTarget) -> dict[str, object]:
    if isinstance(target, OwnerApiRouteDtoTarget):
        schema: dict[str, object] = dict(_component_ref(target.model))
        return {"application/json": {"schema": schema}}
    if isinstance(target, OwnerApiRouteUnionTarget):
        return {
            "application/json": {
                "schema": {"$ref": f"#/components/schemas/{_union_component_key(target)}"}
            }
        }
    if target.kind == "event_stream":
        if target.payload_model is None:
            raise RuntimeError("owner event payload model is missing")
        return {
            "text/event-stream": {
                "schema": {"type": "string"},
                "x-tuntun-event-payload": _component_ref(target.payload_model),
            }
        }
    if target.kind == "attachment_stream":
        return owner_download_response_content()
    raise RuntimeError("owner response sentinel cannot carry content")


def _operation(
    binding: OwnerApiRouteDtoBinding,
    schemas: dict[str, object],
    path_schemas: dict[str, dict[str, object]],
) -> dict[str, object]:
    method = binding.method
    path = binding.path
    request = binding.request
    response = binding.response
    operation: dict[str, object] = {
        "operationId": _operation_id(method, path),
        "x-tuntun-request-dto": request.name,
        "x-tuntun-response-dto": response.name,
        "security": []
        if (method, path) in _UNAUTHENTICATED_ROUTES
        else [deepcopy(_SECURITY_REQUIREMENT)],
    }
    parameters: list[dict[str, object]] = []
    for name in _path_parameter_names(path):
        schema = path_schemas.get(name)
        if schema is None:
            raise RuntimeError(f"missing owner path parameter schema: {name}")
        parameters.append(
            {"name": name, "in": "path", "required": True, "schema": deepcopy(schema)}
        )

    if method == "GET" and isinstance(request, OwnerApiRouteDtoTarget):
        parameters.extend(_query_parameters(request, schemas))
    elif not isinstance(request, OwnerApiRouteSentinel):
        if not isinstance(request, OwnerApiRouteDtoTarget):
            raise RuntimeError("owner request union is not supported")
        operation["requestBody"] = {
            "required": True,
            "content": {"application/json": {"schema": _component_ref(request.model)}},
        }

    mutation_models = set(OWNER_API_DOMAIN_MUTATION_REQUEST_MODELS)
    if isinstance(request, OwnerApiRouteDtoTarget) and request.model in mutation_models:
        parameters.append(
            {
                "name": "Idempotency-Key",
                "in": "header",
                "required": True,
                "schema": {"type": "string", "format": "uuid"},
            }
        )
    if parameters:
        operation["parameters"] = parameters

    if isinstance(response, OwnerApiRouteSentinel) and response.kind == "no_content":
        responses: dict[str, object] = {"204": {"description": "No content"}}
    else:
        responses = {
            "200": {
                "description": response.name,
                "content": _response_content(response),
            }
        }
    ordinary_mutations = mutation_models - set(PREEMPTIVE_PRIVACY_REQUEST_MODELS)
    if isinstance(request, OwnerApiRouteDtoTarget) and request.model in ordinary_mutations:
        responses["428"] = {
            "description": "Exact action-bound step-up is required",
            "content": {"application/json": {"schema": _component_ref(StepUpRequiredView)}},
        }
    operation["responses"] = responses
    return operation


def _paths(schemas: dict[str, object]) -> dict[str, dict[str, object]]:
    path_schemas = _path_parameter_schemas(schemas)
    paths: dict[str, dict[str, object]] = {}
    for binding in OWNER_API_ROUTE_BINDINGS:
        path_item = paths.setdefault(binding.path, {})
        method = binding.method.lower()
        if method in path_item:
            raise RuntimeError("duplicate owner OpenAPI operation")
        path_item[method] = _operation(binding, schemas, path_schemas)
    return paths


def render() -> bytes:
    models = (*registered_contract_models(), *OWNER_API_CONCRETE_DTO_MODELS)
    schemas = build_model_schemas(
        models,
        container_pointer="/components/schemas",
    )
    union_targets = tuple(
        dict.fromkeys(
            binding.response
            for binding in OWNER_API_ROUTE_BINDINGS
            if isinstance(binding.response, OwnerApiRouteUnionTarget)
        )
    )
    for target in union_targets:
        schemas[_union_component_key(target)] = _union_schema(target)
    schemas = dict(sorted(schemas.items()))
    document: dict[str, object] = {
        "openapi": "3.1.0",
        "info": {
            "title": "Tuntun Owner API",
            "version": "1.0.0",
            "description": "Local, authenticated Phase 1 owner-console API.",
        },
        "paths": _paths(schemas),
        "components": {
            "schemas": schemas,
            "securitySchemes": {
                "TuntunAuthorization": {
                    "type": "apiKey",
                    "in": "header",
                    "name": "Authorization",
                    "description": (
                        "Opaque memory-only loopback session token using the Tuntun scheme."
                    ),
                },
                "TuntunDPoP": {
                    "type": "apiKey",
                    "in": "header",
                    "name": "DPoP",
                    "description": "Single-use token-bound P-256 request proof.",
                },
            },
        },
    }
    rendered = yaml.safe_dump(
        document,
        allow_unicode=True,
        default_flow_style=False,
        sort_keys=False,
        width=100,
    )
    return rendered.encode("utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    return run_generator(
        output_path=OUTPUT_PATH,
        renderer=render,
        argv=argv,
    )


if __name__ == "__main__":
    raise SystemExit(main())
