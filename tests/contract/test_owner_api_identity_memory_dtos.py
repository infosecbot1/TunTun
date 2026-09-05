from __future__ import annotations

import importlib
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from types import ModuleType
from uuid import UUID

import pytest
from pydantic import ValidationError
from tuntun_contracts.base import ContractModel

from tests.contract.test_owner_api_contract import FORBIDDEN_CLIENT_AUTHORITY_FIELDS

IDENTITY_MEMORY_ROUTE_ROWS: tuple[tuple[str, str, str, str], ...] = (
    (
        "POST",
        "/api/v1/identity/enrollments",
        "EnrollmentCreateRequest",
        "EnrollmentView",
    ),
    (
        "GET",
        "/api/v1/identity/enrollments/{enrollment_id}",
        "Empty",
        "EnrollmentView",
    ),
    (
        "DELETE",
        "/api/v1/identity/enrollments/{enrollment_id}",
        "EnrollmentCancelRequest",
        "204",
    ),
    ("GET", "/api/v1/memories", "MemoryFilter", "MemoryListView"),
    ("GET", "/api/v1/memories/{memory_id}", "Empty", "MemoryView"),
    ("PATCH", "/api/v1/memories/{memory_id}", "MemoryEditRequest", "MemoryView"),
    ("POST", "/api/v1/memories/{memory_id}/expire", "MemoryExpireRequest", "MemoryView"),
    ("DELETE", "/api/v1/memories/{memory_id}", "MemoryDeleteRequest", "204"),
    ("POST", "/api/v1/memories/exports", "MemoryExportRequest", "OneTimeDownloadView"),
)

EXPECTED_PUBLIC_MODEL_NAMES: tuple[str, ...] = (
    "EnrollmentCreateRequest",
    "EnrollmentCancelRequest",
    "EnrollmentView",
    "MemoryFilter",
    "MemoryEditRequest",
    "MemoryExpireRequest",
    "MemoryDeleteRequest",
    "MemoryExportRequest",
    "MemoryStorageImpactView",
    "MemoryCountImpactView",
    "MemoryConsentHealthView",
    "MemoryView",
    "MemoryListView",
)

EXPECTED_DOMAIN_MUTATION_MODEL_NAMES: tuple[str, ...] = (
    "EnrollmentCreateRequest",
    "EnrollmentCancelRequest",
    "MemoryEditRequest",
    "MemoryExpireRequest",
    "MemoryDeleteRequest",
    "MemoryExportRequest",
)

OPAQUE_MEMORY_FIELDS: tuple[str, ...] = (
    "projection_kind",
    "opaque_id",
    "kind",
    "state",
    "sensitivity_band",
    "created_at",
    "review_at",
    "expires_at",
    "storage_impact",
    "count_impact",
    "consent_health",
)

PRIVATE_MEMORY_SIGNAL_FIELDS = frozenset(
    {
        "audience",
        "body",
        "claim",
        "claim_commitment",
        "content",
        "content_commitment",
        "content_hash",
        "content_length",
        "ciphertext_size",
        "embedding",
        "expected_version",
        "memory_id",
        "private_provenance",
        "proposal_id",
        "provenance",
        "reason",
        "source",
        "source_receipt_ids",
        "source_text",
        "subject_id",
        "title",
        "typed_content",
    }
)


def _module(module_name: str) -> ModuleType:
    return importlib.import_module(module_name)


def _identity_memory_dtos() -> ModuleType:
    try:
        return _module("tuntun_core.api.identity_memory_dtos")
    except ModuleNotFoundError as error:
        raise AssertionError(
            "missing public owner API contract module tuntun_core.api.identity_memory_dtos"
        ) from error


def _route_rows() -> tuple[tuple[str, str, str, str], ...]:
    route_contract = _module("tuntun_core.api.route_contract")
    routes = route_contract.OWNER_API_V1_ROUTES
    assert type(routes) is tuple
    return tuple((route.method, route.path, route.request, route.response) for route in routes)


def _model(module: ModuleType, name: str) -> type[ContractModel]:
    value = getattr(module, name)
    assert isinstance(value, type)
    assert issubclass(value, ContractModel)
    return value


def _aware(offset_seconds: int = 0) -> datetime:
    return datetime(2026, 8, 27, 9, 30, tzinfo=UTC) + timedelta(seconds=offset_seconds)


def _mutation_base() -> dict[str, object]:
    return {
        "idempotency_key": UUID(int=1),
        "step_up_grant_id": None,
    }


def _storage_impact() -> dict[str, object]:
    return {
        "storage_band": "low",
        "pending_erasure": False,
    }


def _count_impact() -> dict[str, object]:
    return {
        "related_count_band": "single",
        "pending_lifecycle_actions": 0,
    }


def _consent_health() -> dict[str, object]:
    return {
        "state": "current",
        "next_review_at": _aware(86_400),
    }


def _memory_view_payload() -> dict[str, object]:
    return {
        "projection_kind": "opaque_admin",
        "opaque_id": "memopq_0123456789abcdef",
        "kind": "working",
        "state": "active",
        "sensitivity_band": "personal",
        "created_at": _aware(),
        "review_at": _aware(86_400),
        "expires_at": None,
        "storage_impact": _storage_impact(),
        "count_impact": _count_impact(),
        "consent_health": _consent_health(),
    }


def _valid_payloads() -> Mapping[str, dict[str, object]]:
    return {
        "EnrollmentCreateRequest": {
            **_mutation_base(),
            "profile_id": UUID(int=10),
            "modality": "face",
            "reenrollment_days": 180,
        },
        "EnrollmentCancelRequest": _mutation_base(),
        "EnrollmentView": {
            "enrollment_id": UUID(int=11),
            "profile_id": UUID(int=10),
            "modality": "face",
            "state": "requested",
            "reenrollment_days": 180,
            "created_at": _aware(),
            "expires_at": _aware(1_800),
            "closed_at": None,
            "next_reenrollment_reminder_at": None,
            "biometric_hard_expires_at": None,
        },
        "MemoryFilter": {
            "profile_id": UUID(int=10),
            "kinds": ("working", "semantic"),
            "states": ("active",),
            "sensitivity_bands": ("personal",),
            "consent_health": ("current",),
            "created_after": _aware(-86_400),
            "created_before": _aware(),
            "review_before": _aware(86_400),
            "expires_before": None,
            "limit": 50,
            "cursor": "cursor_0123456789abcdef",
        },
        "MemoryEditRequest": {
            **_mutation_base(),
            "review_at": _aware(86_400),
            "expires_at": None,
        },
        "MemoryExpireRequest": _mutation_base(),
        "MemoryDeleteRequest": _mutation_base(),
        "MemoryExportRequest": {
            **_mutation_base(),
            "memory_id": UUID(int=12),
            "format": "json",
        },
        "MemoryStorageImpactView": _storage_impact(),
        "MemoryCountImpactView": _count_impact(),
        "MemoryConsentHealthView": _consent_health(),
        "MemoryView": _memory_view_payload(),
        "MemoryListView": {
            "items": (_memory_view_payload(),),
            "next_cursor": None,
        },
    }


def _assert_rejects_payload(model: type[ContractModel], payload: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        model.model_validate(payload)


def test_identity_memory_route_slice_is_exact_without_changing_inventory() -> None:
    rows = _route_rows()
    assert len(rows) == 59
    start = rows.index(IDENTITY_MEMORY_ROUTE_ROWS[0])
    stop = start + len(IDENTITY_MEMORY_ROUTE_ROWS)
    assert rows[start:stop] == IDENTITY_MEMORY_ROUTE_ROWS
    assert rows[stop] == (
        "GET",
        "/api/v1/approvals",
        "ApprovalFilter",
        "ApprovalListView",
    )


def test_identity_memory_public_dto_registry_is_exhaustive_and_separate() -> None:
    dtos = _identity_memory_dtos()
    assert tuple(model.__name__ for model in dtos.IDENTITY_MEMORY_PUBLIC_DTO_MODELS) == (
        EXPECTED_PUBLIC_MODEL_NAMES
    )
    assert tuple(
        model.__name__ for model in dtos.IDENTITY_MEMORY_DOMAIN_MUTATION_REQUEST_MODELS
    ) == (EXPECTED_DOMAIN_MUTATION_MODEL_NAMES)
    assert tuple(model.__name__ for model in dtos.IDENTITY_MEMORY_ROUTE_REQUEST_MODELS) == (
        "EnrollmentCreateRequest",
        "EnrollmentCancelRequest",
        "MemoryFilter",
        "MemoryEditRequest",
        "MemoryExpireRequest",
        "MemoryDeleteRequest",
        "MemoryExportRequest",
    )
    assert tuple(model.__name__ for model in dtos.IDENTITY_MEMORY_ROUTE_RESPONSE_MODELS) == (
        "EnrollmentView",
        "MemoryView",
        "MemoryListView",
    )

    route_request_names = {row[2] for row in IDENTITY_MEMORY_ROUTE_ROWS} - {"Empty"}
    route_response_names = {row[3] for row in IDENTITY_MEMORY_ROUTE_ROWS} - {
        "204",
        "OneTimeDownloadView",
    }
    assert route_request_names == {
        model.__name__ for model in dtos.IDENTITY_MEMORY_ROUTE_REQUEST_MODELS
    }
    assert route_response_names == {
        model.__name__ for model in dtos.IDENTITY_MEMORY_ROUTE_RESPONSE_MODELS
    }

    for model_name in EXPECTED_PUBLIC_MODEL_NAMES:
        model = _model(dtos, model_name)
        assert issubclass(model, dtos.IdentityMemoryOwnerApiModel)
        assert model.__module__ == "tuntun_core.api.identity_memory_dtos"
        assert model.model_config.get("strict") is True
        assert model.model_config.get("extra") == "forbid"
        assert model.model_config.get("frozen") is True
        assert FORBIDDEN_CLIENT_AUTHORITY_FIELDS.isdisjoint(model.model_fields)
        for field in model.model_fields.values():
            annotation_repr = repr(field.annotation)
            assert "tuntun_core.domain" not in annotation_repr
            assert "tuntun_contracts.memory" not in annotation_repr


def test_identity_memory_mutations_require_idempotency_and_nullable_step_up_grant() -> None:
    dtos = _identity_memory_dtos()
    payloads = _valid_payloads()
    grant_id = UUID(int=2)

    for model in dtos.IDENTITY_MEMORY_DOMAIN_MUTATION_REQUEST_MODELS:
        assert issubclass(model, dtos.BoundMutationRequest)
        assert tuple(model.model_fields)[:2] == ("idempotency_key", "step_up_grant_id")
        assert model.model_fields["idempotency_key"].is_required()
        assert model.model_fields["step_up_grant_id"].is_required()

        payload = payloads[model.__name__]
        assert model.model_validate(payload).step_up_grant_id is None
        with_grant = {**payload, "step_up_grant_id": grant_id}
        assert model.model_validate(with_grant).step_up_grant_id == grant_id

        without_idempotency = dict(payload)
        without_idempotency.pop("idempotency_key")
        _assert_rejects_payload(model, without_idempotency)
        without_grant = dict(payload)
        without_grant.pop("step_up_grant_id")
        _assert_rejects_payload(model, without_grant)


def test_identity_memory_dtos_reject_authority_fields_recursively() -> None:
    dtos = _identity_memory_dtos()
    payloads = _valid_payloads()

    for model_name in EXPECTED_PUBLIC_MODEL_NAMES:
        model = _model(dtos, model_name)
        assert model.model_validate(payloads[model_name])
        for forbidden_field in FORBIDDEN_CLIENT_AUTHORITY_FIELDS:
            payload = {**payloads[model_name], forbidden_field: UUID(int=99)}
            _assert_rejects_payload(model, payload)

    memory_view = _memory_view_payload()
    nested_storage_authority = {
        **memory_view,
        "storage_impact": {**_storage_impact(), "owner_generation": 7},
    }
    _assert_rejects_payload(dtos.MemoryView, nested_storage_authority)

    nested_count_authority = {
        **memory_view,
        "count_impact": {**_count_impact(), "subject_id": UUID(int=99)},
    }
    _assert_rejects_payload(dtos.MemoryView, nested_count_authority)

    nested_consent_authority = {
        **memory_view,
        "consent_health": {**_consent_health(), "expected_consent_receipt_id": UUID(int=98)},
    }
    _assert_rejects_payload(dtos.MemoryView, nested_consent_authority)

    list_payload: dict[str, object] = {
        "items": ({**memory_view, "audience": "subject_private"},),
        "next_cursor": None,
    }
    _assert_rejects_payload(dtos.MemoryListView, list_payload)


def test_memory_projection_dto_has_only_the_opaque_owner_administration_fields() -> None:
    dtos = _identity_memory_dtos()
    assert tuple(dtos.MemoryView.model_fields) == OPAQUE_MEMORY_FIELDS
    assert PRIVATE_MEMORY_SIGNAL_FIELDS.isdisjoint(dtos.MemoryView.model_fields)
    assert tuple(dtos.MemoryListView.model_fields) == ("items", "next_cursor")
    assert {"total_count", "hidden_count", "empty_reason", "requested_memory_id"}.isdisjoint(
        dtos.MemoryListView.model_fields
    )

    view = dtos.MemoryView.model_validate(_memory_view_payload())
    assert view.projection_kind == "opaque_admin"
    assert set(view.model_dump()) == set(OPAQUE_MEMORY_FIELDS)

    for private_signal in PRIVATE_MEMORY_SIGNAL_FIELDS:
        payload = {**_memory_view_payload(), private_signal: "leak"}
        _assert_rejects_payload(dtos.MemoryView, payload)


def test_identity_memory_dtos_bound_enums_strings_collections_and_aware_times() -> None:
    dtos = _identity_memory_dtos()
    payloads = _valid_payloads()

    for modality in ("face", "voice"):
        assert (
            dtos.EnrollmentCreateRequest.model_validate(
                {**payloads["EnrollmentCreateRequest"], "modality": modality}
            ).modality
            == modality
        )
    _assert_rejects_payload(
        dtos.EnrollmentCreateRequest,
        {**payloads["EnrollmentCreateRequest"], "modality": "palm"},
    )
    for reenrollment_days in (29, 366):
        _assert_rejects_payload(
            dtos.EnrollmentCreateRequest,
            {**payloads["EnrollmentCreateRequest"], "reenrollment_days": reenrollment_days},
        )

    for kind in (
        "working",
        "episodic",
        "semantic",
        "preference",
        "procedural",
        "relational",
        "policy",
    ):
        assert dtos.MemoryFilter.model_validate({**payloads["MemoryFilter"], "kinds": (kind,)})
    _assert_rejects_payload(dtos.MemoryFilter, {**payloads["MemoryFilter"], "kinds": ("face",)})
    _assert_rejects_payload(
        dtos.MemoryFilter,
        {**payloads["MemoryFilter"], "kinds": ("working", "working")},
    )

    for unsafe_filter in ("audience", "title", "source", "provenance", "content_hash", "body"):
        _assert_rejects_payload(
            dtos.MemoryFilter,
            {**payloads["MemoryFilter"], unsafe_filter: "private-oracle"},
        )

    _assert_rejects_payload(dtos.MemoryFilter, {**payloads["MemoryFilter"], "limit": 101})
    _assert_rejects_payload(dtos.MemoryFilter, {**payloads["MemoryFilter"], "cursor": ""})
    _assert_rejects_payload(
        dtos.MemoryFilter,
        {**payloads["MemoryFilter"], "sensitivity_bands": ("sensitive",)},
    )
    _assert_rejects_payload(
        dtos.MemoryFilter,
        {**payloads["MemoryFilter"], "cursor": "x" * 513},
    )
    _assert_rejects_payload(
        dtos.MemoryFilter,
        {**payloads["MemoryFilter"], "created_after": datetime(2026, 8, 27, 9, 30)},
    )

    _assert_rejects_payload(dtos.MemoryView, {**_memory_view_payload(), "opaque_id": "short"})
    _assert_rejects_payload(
        dtos.MemoryView,
        {**_memory_view_payload(), "sensitivity_band": "sensitive"},
    )
    _assert_rejects_payload(
        dtos.MemoryView,
        {**_memory_view_payload(), "storage_impact": {"storage_band": "exact_bytes"}},
    )
    _assert_rejects_payload(
        dtos.MemoryView,
        {
            **_memory_view_payload(),
            "count_impact": {
                "related_count_band": "single",
                "pending_lifecycle_actions": 65,
            },
        },
    )
    _assert_rejects_payload(
        dtos.MemoryListView,
        {"items": tuple(_memory_view_payload() for _ in range(101)), "next_cursor": None},
    )


def test_memory_mutation_requests_select_targets_and_safe_desired_values_only() -> None:
    dtos = _identity_memory_dtos()
    assert tuple(dtos.MemoryEditRequest.model_fields) == (
        "idempotency_key",
        "step_up_grant_id",
        "review_at",
        "expires_at",
    )
    assert tuple(dtos.MemoryExpireRequest.model_fields) == (
        "idempotency_key",
        "step_up_grant_id",
    )
    assert tuple(dtos.MemoryDeleteRequest.model_fields) == (
        "idempotency_key",
        "step_up_grant_id",
    )
    assert tuple(dtos.MemoryExportRequest.model_fields) == (
        "idempotency_key",
        "step_up_grant_id",
        "memory_id",
        "format",
    )

    _assert_rejects_payload(
        dtos.MemoryEditRequest,
        {**_mutation_base(), "review_at": None, "expires_at": None},
    )
    for unsafe_patch_field in PRIVATE_MEMORY_SIGNAL_FIELDS | {"sensitivity", "subject_id"}:
        _assert_rejects_payload(
            dtos.MemoryEditRequest,
            {**_valid_payloads()["MemoryEditRequest"], unsafe_patch_field: "leak"},
        )

    export = dtos.MemoryExportRequest.model_validate(
        {
            **_mutation_base(),
            "memory_id": UUID(int=12),
            "format": "json",
        }
    )
    assert export.format == "json"
    for unsafe_export_field in ("expected_version", "resource_id", "audience", "profile_id"):
        _assert_rejects_payload(
            dtos.MemoryExportRequest,
            {
                **_mutation_base(),
                "memory_id": UUID(int=12),
                "format": "json",
                unsafe_export_field: UUID(int=13),
            },
        )
