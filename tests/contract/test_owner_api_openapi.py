from __future__ import annotations

from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any, cast

import yaml
from tuntun_core.api.dtos import PREEMPTIVE_PRIVACY_REQUEST_MODELS
from tuntun_core.api.owner_dto_registry import (
    OWNER_API_DOMAIN_MUTATION_REQUEST_MODELS,
    OWNER_API_ROUTE_BINDINGS,
    OwnerApiRouteDtoTarget,
)
from tuntun_core.api.route_contract import OWNER_API_V1_ROUTES

from scripts import generate_openapi

_ROOT = Path(__file__).resolve().parents[2]

_UNAUTHENTICATED_ROUTES = frozenset(
    {
        ("POST", "/api/v1/auth/login/passkey/options"),
        ("POST", "/api/v1/auth/login/passkey/verify"),
    }
)


def _document() -> dict[str, Any]:
    value = yaml.safe_load(generate_openapi.render())
    assert isinstance(value, dict)
    return cast(dict[str, Any], value)


def _walk_refs(value: object) -> Iterator[str]:
    if isinstance(value, dict):
        for key, child in value.items():
            if key == "$ref":
                assert isinstance(child, str)
                yield child
            else:
                yield from _walk_refs(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk_refs(child)


def _resolve(document: object, reference: str) -> object:
    assert reference.startswith("#/")
    current = document
    for encoded in reference[2:].split("/"):
        token = encoded.replace("~1", "/").replace("~0", "~")
        if isinstance(current, dict):
            current = current[token]
        elif isinstance(current, list):
            current = current[int(token)]
        else:
            raise AssertionError(f"reference traversed scalar: {reference}")
    return current


def test_owner_openapi_publishes_exact_frozen_route_set_and_identity() -> None:
    document = _document()

    assert document["info"] == {
        "title": "Tuntun Owner API",
        "version": "1.0.0",
        "description": "Local, authenticated Phase 1 owner-console API.",
    }
    actual = {
        (method.upper(), path)
        for path, path_item in document["paths"].items()
        for method in path_item
        if method in {"delete", "get", "patch", "post", "put"}
    }
    expected = {(route.method, route.path) for route in OWNER_API_V1_ROUTES}
    assert actual == expected
    assert len(actual) == 62
    joined_paths = "\n".join(document["paths"])
    assert "/identity/candidates" not in joined_paths
    assert "reencounter" not in joined_paths
    assert "re-encounter" not in joined_paths


def test_owner_openapi_binds_every_operation_to_registry_targets_and_unique_id() -> None:
    document = _document()
    operation_ids: list[str] = []

    for binding in OWNER_API_ROUTE_BINDINGS:
        operation = document["paths"][binding.path][binding.method.lower()]
        operation_ids.append(operation["operationId"])
        assert operation["x-tuntun-request-dto"] == binding.request.name
        assert operation["x-tuntun-response-dto"] == binding.response.name

    assert len(operation_ids) == len(set(operation_ids)) == 62


def test_owner_openapi_has_closed_auth_and_idempotency_contracts() -> None:
    document = _document()
    schemas = document["components"]["schemas"]
    domain_mutations = {model.__name__ for model in OWNER_API_DOMAIN_MUTATION_REQUEST_MODELS}
    preemptive_mutations = {model.__name__ for model in PREEMPTIVE_PRIVACY_REQUEST_MODELS}

    assert set(document["components"]["securitySchemes"]) == {
        "TuntunAuthorization",
        "TuntunDPoP",
    }
    for binding in OWNER_API_ROUTE_BINDINGS:
        operation = document["paths"][binding.path][binding.method.lower()]
        key = (binding.method, binding.path)
        if key in _UNAUTHENTICATED_ROUTES:
            assert operation["security"] == []
        else:
            assert operation["security"] == [{"TuntunAuthorization": [], "TuntunDPoP": []}]

        parameters = operation.get("parameters", [])
        idempotency = [item for item in parameters if item.get("name") == "Idempotency-Key"]
        if binding.request.name in domain_mutations:
            assert idempotency == [
                {
                    "name": "Idempotency-Key",
                    "in": "header",
                    "required": True,
                    "schema": {"type": "string", "format": "uuid"},
                }
            ]
            if binding.request.name in preemptive_mutations:
                assert "428" not in operation["responses"]
            else:
                assert operation["responses"]["428"]["content"]["application/json"]["schema"][
                    "$ref"
                ].endswith(".StepUpRequiredView")
        else:
            assert idempotency == []
            assert "428" not in operation["responses"]

    assert any(name.endswith(".StepUpRequiredView") for name in schemas)


def test_owner_openapi_models_request_body_query_path_and_response_kinds() -> None:
    document = _document()

    for binding in OWNER_API_ROUTE_BINDINGS:
        operation = document["paths"][binding.path][binding.method.lower()]
        parameters = operation.get("parameters", [])
        path_names = {
            segment[1:-1]
            for segment in binding.path.split("/")
            if segment.startswith("{") and segment.endswith("}")
        }
        assert {item["name"] for item in parameters if item["in"] == "path"} == path_names

        if binding.method == "GET":
            assert "requestBody" not in operation
            if binding.request.name != "Empty":
                assert isinstance(binding.request, OwnerApiRouteDtoTarget)
                query_names = {item["name"] for item in parameters if item["in"] == "query"}
                assert query_names == set(binding.request.model.model_fields)
        elif binding.request.name == "Empty":
            assert "requestBody" not in operation
        else:
            assert operation["requestBody"]["required"] is True
            assert "application/json" in operation["requestBody"]["content"]

        if binding.response.name == "204":
            assert set(operation["responses"]) >= {"204"}
            assert "content" not in operation["responses"]["204"]
        elif binding.response.name == "text/event-stream StatusEventView":
            response = operation["responses"]["200"]
            assert set(response["content"]) == {"text/event-stream"}
            assert response["content"]["text/event-stream"]["schema"]["type"] == "string"
        elif binding.response.name == "bounded no-store attachment stream":
            response = operation["responses"]["200"]
            assert set(response["content"]) == {
                "application/json",
                "application/octet-stream",
            }
            assert response["content"]["application/json"]["schema"] == {
                "additionalProperties": True,
                "type": "object",
            }
            assert response["content"]["application/octet-stream"]["schema"] == {
                "format": "binary",
                "type": "string",
            }
        else:
            assert "application/json" in operation["responses"]["200"]["content"]


def test_owner_openapi_pins_array_query_serialization() -> None:
    document = _document()
    expected_arrays = {
        "/api/v1/memories": {
            "consent_health",
            "kinds",
            "sensitivity_bands",
            "states",
        },
        "/api/v1/audit": {"categories", "outcomes"},
    }

    for path, names in expected_arrays.items():
        operation = document["paths"][path]["get"]
        parameters = {
            item["name"]: item for item in operation.get("parameters", []) if item["in"] == "query"
        }
        for name in names:
            parameter = parameters[name]
            assert parameter["schema"]["type"] == "array"
            assert parameter["style"] == "form"
            assert parameter["explode"] is True


def test_approval_display_literals_are_generated_consistently() -> None:
    schemas = _document()["components"]["schemas"]
    approval_filter = schemas["tuntun_core.api.owner_admin_dtos.ApprovalFilter"]["$defs"]
    approval_list = schemas["tuntun_core.api.owner_admin_dtos.ApprovalListView"]["$defs"]

    assert approval_filter["ApprovalRisk"]["enum"] == [
        "low",
        "medium",
        "high",
        "critical",
        "unavailable",
    ]
    assert approval_filter["ApprovalState"]["enum"] == [
        "pending",
        "approved",
        "rejected",
        "expired",
        "closed",
    ]
    assert approval_list["ApprovalSensitivityBand"]["enum"][-1] == "unavailable"
    assert approval_list["ApprovalStorageImpact"]["enum"][-1] == "unavailable"
    assert approval_list["ApprovalCountImpact"]["enum"][-1] == "unavailable"


def test_memory_list_schema_is_opaque_only_while_detail_keeps_both_projections() -> None:
    document = _document()
    schemas = document["components"]["schemas"]
    list_schema = schemas["tuntun_core.api.identity_memory_dtos.MemoryListView"]
    list_item = list_schema["properties"]["items"]["items"]

    assert list_item["$ref"].endswith("MemoryListView/$defs/OpaqueAdminMemoryView")
    assert list_schema["properties"]["items"]["maxItems"] == 100
    assert "MemoryBodyView" not in list_schema["$defs"]

    detail_schema = schemas["tuntun_core.api.identity_memory_dtos.MemoryView"]
    assert {item["$ref"].rsplit(".", maxsplit=1)[-1] for item in detail_schema["oneOf"]} == {
        "MemoryBodyView",
        "OpaqueAdminMemoryView",
    }

    opaque_schema = schemas["tuntun_core.api.identity_memory_dtos.OpaqueAdminMemoryView"]
    assert set(opaque_schema["$defs"]["MemoryConsentHealthState"]["enum"]) == {
        "blocked",
        "current",
        "review_due",
        "stale",
        "unavailable",
    }
    assert "unavailable" in opaque_schema["$defs"]["MemoryStorageBand"]["enum"]
    assert "unavailable" in opaque_schema["$defs"]["MemoryCountBand"]["enum"]


def test_owner_backup_list_openapi_exposes_only_optional_cursor_query() -> None:
    document = _document()
    operation = document["paths"]["/api/v1/backups"]["get"]

    assert "requestBody" not in operation
    parameters = operation["parameters"]
    assert len(parameters) == 1
    assert parameters[0]["name"] == "cursor"
    assert parameters[0]["in"] == "query"
    assert parameters[0]["required"] is False
    cursor_schema = parameters[0]["schema"]
    assert cursor_schema["default"] is None
    assert cursor_schema["anyOf"][1] == {"type": "null"}
    assert _resolve(document, cursor_schema["anyOf"][0]["$ref"]) == {
        "maxLength": 512,
        "minLength": 16,
        "pattern": "^curh_v1_[A-Za-z0-9_]+$",
        "type": "string",
    }

    list_schema = document["components"]["schemas"]["tuntun_core.api.lifecycle_dtos.BackupListView"]
    summary = list_schema["$defs"]["BackupSummaryView"]
    assert {"confirmation_label", "size_band", "chunk_count_band"}.issubset(summary["required"])
    for field_name in ("confirmation_label", "size_band", "chunk_count_band"):
        assert summary["properties"][field_name]["anyOf"][1] == {"type": "null"}

    detail = document["components"]["schemas"]["tuntun_core.api.lifecycle_dtos.BackupView"]
    for field_name in ("confirmation_label", "size_band", "chunk_count_band"):
        assert "anyOf" not in detail["properties"][field_name]

    generated = (_ROOT / "apps/admin/src/api/generated/admin-v1.ts").read_text(encoding="utf-8")
    assert "owner_get_backups: {\n        parameters: {\n            query?: {" in generated
    assert "confirmation_label:" in generated
    assert 'BackupConfirmationLabel"] | null;' in generated


def test_profile_mutation_openapi_keeps_exact_schemas_header_and_step_up() -> None:
    document = _document()
    expected_requests = {
        ("delete", "/api/v1/profiles/{profile_id}"): "ProfileDeleteRequest",
        ("post", "/api/v1/profiles/{profile_id}/exports"): "ProfileExportRequest",
    }

    for (method, path), request_name in expected_requests.items():
        operation = document["paths"][path][method]
        request_schema = operation["requestBody"]["content"]["application/json"]["schema"]
        assert request_schema["$ref"].endswith(f".{request_name}")
        assert [item for item in operation["parameters"] if item["name"] == "Idempotency-Key"] == [
            {
                "name": "Idempotency-Key",
                "in": "header",
                "required": True,
                "schema": {"type": "string", "format": "uuid"},
            }
        ]
        assert operation["responses"]["428"]["content"]["application/json"]["schema"][
            "$ref"
        ].endswith(".StepUpRequiredView")


def test_consent_projection_openapi_is_closed_without_widening_mutation_receipts() -> None:
    document = _document()
    schemas = document["components"]["schemas"]
    consent_list = schemas["tuntun_core.api.profile_consent_dtos.ConsentListView"]
    consent_view = schemas["tuntun_core.api.profile_consent_dtos.ConsentView"]
    receipt = schemas["tuntun_core.api.profile_consent_dtos.ConsentReceiptView"]
    expected_projection_states = {
        "authority_changed",
        "expired",
        "granted",
        "missing",
        "not_yet_valid",
        "revoked",
    }
    expected_receipt_states = {"expired", "granted", "missing", "revoked"}

    assert set(consent_list["$defs"]["ConsentListState"]["enum"]) == expected_projection_states
    assert set(consent_view["$defs"]["ConsentListState"]["enum"]) == expected_projection_states
    assert set(receipt["$defs"]["ConsentState"]["enum"]) == expected_receipt_states
    assert consent_list["$defs"]["ConsentView"]["required"] == [
        "purpose",
        "state",
        "display_text",
        "updated_at",
    ]
    assert consent_view["required"] == ["purpose", "state", "display_text", "updated_at"]
    assert consent_view["properties"]["updated_at"]["anyOf"][1] == {"type": "null"}
    assert "default" not in consent_view["properties"]["updated_at"]


def test_every_owner_openapi_reference_resolves() -> None:
    document = _document()
    references = tuple(_walk_refs(document))

    assert references
    for reference in references:
        assert _resolve(document, reference) is not None


def test_generated_admin_client_preserves_both_download_media_variants() -> None:
    generated = (_ROOT / "apps/admin/src/api/generated/admin-v1.ts").read_text(encoding="utf-8")
    marker = "    owner_get_downloads_by_one_time_token: {"
    operation = generated.split(marker, maxsplit=1)[1].split("\n    };", maxsplit=1)[0]

    assert '"application/json":' in operation
    assert '"application/octet-stream": string;' in operation


def test_generated_admin_client_includes_release_preflight_authorization_schema() -> None:
    generated = (_ROOT / "apps/admin/src/api/generated/admin-v1.ts").read_text(encoding="utf-8")

    assert '"tuntun_contracts.bootstrap_authorization.BootstrapAuthorizationRecord":' in generated


def test_generated_admin_client_includes_guest_disclosure_presented_event_schema() -> None:
    generated = (_ROOT / "apps/admin/src/api/generated/admin-v1.ts").read_text(encoding="utf-8")

    assert '"identity.guest_disclosure_presented"' in generated
    assert '"tuntun_contracts.events.GuestDisclosurePresentedPayload":' in generated
    assert (
        'components["schemas"]["tuntun_contracts.events.EventEnvelope"]["$defs"]'
        '["GuestDisclosurePresentedPayload"]'
    ) in generated


def test_download_token_path_schema_matches_runtime_canonical_alphabet() -> None:
    document = _document()
    operation = document["paths"]["/api/v1/downloads/{one_time_token}"]["get"]
    token = next(item for item in operation["parameters"] if item["name"] == "one_time_token")

    assert token["schema"] == {
        "maxLength": 512,
        "minLength": 32,
        "pattern": "^[A-Za-z0-9_-]+$",
        "title": "One Time Token",
        "type": "string",
    }


def test_owner_openapi_output_is_deterministic_and_mapping_only() -> None:
    first = generate_openapi.render()
    second = generate_openapi.render()
    document = _document()

    assert first == second
    assert isinstance(document["paths"], Mapping)


def test_owner_openapi_client_generator_is_closed_posix_shell() -> None:
    script = _ROOT / "scripts/generate_openapi_client.sh"

    assert script.read_text(encoding="utf-8") == (
        "#!/bin/sh\n"
        "set -eu\n"
        "\n"
        'if [ "$#" -ne 0 ]; then\n'
        "    exit 2\n"
        "fi\n"
        "\n"
        "pnpm --filter @tuntun/admin generate:openapi\n"
        "git diff --exit-code -- \\\n"
        "    packages/contracts/openapi/admin-v1.yaml \\\n"
        "    apps/admin/src/api/generated/admin-v1.ts\n"
    )
    assert script.stat().st_mode & 0o111
