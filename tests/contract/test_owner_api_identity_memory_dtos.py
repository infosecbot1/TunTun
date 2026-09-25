from __future__ import annotations

import importlib
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from types import ModuleType
from uuid import UUID

import pytest
from pydantic import TypeAdapter, ValidationError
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
    (
        "POST",
        "/api/v1/memories/exports",
        "MemoryExportRequest",
        "OneTimeDownloadView",
    ),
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
    "WorkingMemoryContentView",
    "EpisodicMemoryContentView",
    "SemanticMemoryContentView",
    "PreferenceMemoryContentView",
    "ProceduralMemoryContentView",
    "RelationalMemoryContentView",
    "PolicyMemoryContentView",
    "OpaqueAdminMemoryView",
    "MemoryBodyView",
    "MemoryListView",
)

EXPECTED_ROUTE_RESPONSE_MODEL_NAMES: tuple[str, ...] = (
    "EnrollmentView",
    "OpaqueAdminMemoryView",
    "MemoryBodyView",
    "MemoryListView",
    "OneTimeDownloadView",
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
    "memory_handle",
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

BODY_MEMORY_FIELDS: tuple[str, ...] = (
    "projection_kind",
    "memory_handle",
    "kind",
    "state",
    "audience",
    "sensitivity",
    "created_at",
    "review_at",
    "expires_at",
    "storage_impact",
    "count_impact",
    "consent_health",
    "content",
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


def _opaque_memory_view_payload() -> dict[str, object]:
    return {
        "projection_kind": "opaque_admin",
        "memory_handle": "memh_v1_0123456789abcdef",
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


def _semantic_content() -> dict[str, object]:
    return {
        "kind": "semantic",
        "subject": "speaker",
        "predicate": "likes",
        "object": "mangoes",
    }


def _body_memory_view_payload() -> dict[str, object]:
    return {
        "projection_kind": "authorized_body",
        "memory_handle": "memh_v1_0123456789abcdef",
        "kind": "semantic",
        "state": "active",
        "audience": "subject_private",
        "sensitivity": "personal",
        "created_at": _aware(),
        "review_at": _aware(86_400),
        "expires_at": None,
        "storage_impact": _storage_impact(),
        "count_impact": _count_impact(),
        "consent_health": _consent_health(),
        "content": _semantic_content(),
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
            "memory_handle": "memh_v1_0123456789abcdef",
            "format": "json",
        },
        "MemoryStorageImpactView": _storage_impact(),
        "MemoryCountImpactView": _count_impact(),
        "MemoryConsentHealthView": _consent_health(),
        "WorkingMemoryContentView": {
            "kind": "working",
            "state_summary": "current safe summary",
            "unresolved_intents": ("ask_guardian",),
        },
        "EpisodicMemoryContentView": {
            "kind": "episodic",
            "event_summary": "visited the park",
            "occurred_at": _aware(-86_400),
            "participant_handles": (
                "parth_v1_0123456789abcdef",
                "parth_v1_abcdef0123456789",
            ),
        },
        "SemanticMemoryContentView": _semantic_content(),
        "PreferenceMemoryContentView": {
            "kind": "preference",
            "category": "food",
            "key": "fruit",
            "value": "mango",
            "strength_micros": 750_000,
        },
        "ProceduralMemoryContentView": {
            "kind": "procedural",
            "name": "packing checklist",
            "steps": ("check water", "check snacks"),
            "tool_label": None,
        },
        "RelationalMemoryContentView": {
            "kind": "relational",
            "subject_profile_handle": "profh_v1_0123456789abcdef",
            "relation": "sibling",
            "object_profile_handle": "profh_v1_abcdef0123456789",
            "note": None,
        },
        "PolicyMemoryContentView": {
            "kind": "policy",
            "key": "web_mode",
            "value": "no_web",
        },
        "OpaqueAdminMemoryView": _opaque_memory_view_payload(),
        "MemoryBodyView": _body_memory_view_payload(),
        "MemoryListView": {
            "items": (_opaque_memory_view_payload(),),
            "next_cursor": None,
        },
    }


def _assert_rejects_payload(model: type[ContractModel], payload: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        model.model_validate(payload)


def test_identity_memory_route_slice_is_exact_without_changing_inventory() -> None:
    rows = _route_rows()
    assert len(rows) == 62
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
    assert (
        tuple(model.__name__ for model in dtos.IDENTITY_MEMORY_ROUTE_RESPONSE_MODELS)
        == EXPECTED_ROUTE_RESPONSE_MODEL_NAMES
    )

    route_request_names = {row[2] for row in IDENTITY_MEMORY_ROUTE_ROWS} - {"Empty"}
    route_response_names = {row[3] for row in IDENTITY_MEMORY_ROUTE_ROWS} - {"204"}
    assert route_request_names == {
        model.__name__ for model in dtos.IDENTITY_MEMORY_ROUTE_REQUEST_MODELS
    }
    concrete_route_responses = {
        model.__name__ for model in dtos.IDENTITY_MEMORY_ROUTE_RESPONSE_MODELS
    }
    assert concrete_route_responses == {
        "EnrollmentView",
        "OpaqueAdminMemoryView",
        "MemoryBodyView",
        "MemoryListView",
        "OneTimeDownloadView",
    }
    assert route_response_names == {
        "EnrollmentView",
        "MemoryView",
        "MemoryListView",
        "OneTimeDownloadView",
    }
    assert TypeAdapter(dtos.MemoryView)
    assert dtos.OneTimeDownloadView.__module__ == "tuntun_core.api.dtos"
    assert dtos.IDENTITY_MEMORY_ROUTE_RESPONSE_MODELS.count(dtos.OneTimeDownloadView) == 1
    assert dtos.OneTimeDownloadView not in dtos.IDENTITY_MEMORY_PUBLIC_DTO_MODELS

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

    memory_view = _opaque_memory_view_payload()
    nested_storage_authority = {
        **memory_view,
        "storage_impact": {**_storage_impact(), "owner_generation": 7},
    }
    _assert_rejects_payload(dtos.OpaqueAdminMemoryView, nested_storage_authority)

    nested_count_authority = {
        **memory_view,
        "count_impact": {**_count_impact(), "subject_id": UUID(int=99)},
    }
    _assert_rejects_payload(dtos.OpaqueAdminMemoryView, nested_count_authority)

    nested_consent_authority = {
        **memory_view,
        "consent_health": {**_consent_health(), "expected_consent_receipt_id": UUID(int=98)},
    }
    _assert_rejects_payload(dtos.OpaqueAdminMemoryView, nested_consent_authority)

    list_payload: dict[str, object] = {
        "items": ({**memory_view, "audience": "subject_private"},),
        "next_cursor": None,
    }
    _assert_rejects_payload(dtos.MemoryListView, list_payload)


def test_memory_projection_dto_has_only_the_opaque_owner_administration_fields() -> None:
    dtos = _identity_memory_dtos()
    assert tuple(dtos.OpaqueAdminMemoryView.model_fields) == OPAQUE_MEMORY_FIELDS
    assert PRIVATE_MEMORY_SIGNAL_FIELDS.isdisjoint(dtos.OpaqueAdminMemoryView.model_fields)
    assert tuple(dtos.MemoryListView.model_fields) == ("items", "next_cursor")
    assert {"total_count", "hidden_count", "empty_reason", "requested_memory_id"}.isdisjoint(
        dtos.MemoryListView.model_fields
    )

    view = dtos.OpaqueAdminMemoryView.model_validate(_opaque_memory_view_payload())
    assert view.projection_kind == "opaque_admin"
    assert set(view.model_dump()) == set(OPAQUE_MEMORY_FIELDS)

    for private_signal in PRIVATE_MEMORY_SIGNAL_FIELDS:
        payload = {**_opaque_memory_view_payload(), private_signal: "leak"}
        _assert_rejects_payload(dtos.OpaqueAdminMemoryView, payload)


def test_memory_view_is_a_closed_discriminated_safe_projection_union() -> None:
    dtos = _identity_memory_dtos()
    adapter = TypeAdapter(dtos.MemoryView)

    opaque = adapter.validate_python(_opaque_memory_view_payload())
    assert isinstance(opaque, dtos.OpaqueAdminMemoryView)
    assert opaque.projection_kind == "opaque_admin"

    body = adapter.validate_python(_body_memory_view_payload())
    assert isinstance(body, dtos.MemoryBodyView)
    assert body.projection_kind == "authorized_body"
    assert tuple(dtos.MemoryBodyView.model_fields) == BODY_MEMORY_FIELDS
    assert body.content.kind == body.kind

    with pytest.raises(ValidationError):
        adapter.validate_python({**_opaque_memory_view_payload(), "projection_kind": "redacted"})
    with pytest.raises(ValidationError):
        adapter.validate_python({**_opaque_memory_view_payload(), "content": _semantic_content()})
    with pytest.raises(ValidationError):
        adapter.validate_python(
            {
                **_body_memory_view_payload(),
                "kind": "preference",
            }
        )

    list_view = dtos.MemoryListView.model_validate(
        {"items": (_opaque_memory_view_payload(),), "next_cursor": "cursor_0123456789abcdef"}
    )
    assert isinstance(list_view.items[0], dtos.OpaqueAdminMemoryView)
    with pytest.raises(ValidationError):
        dtos.MemoryListView.model_validate(
            {"items": (_body_memory_view_payload(),), "next_cursor": None}
        )


@pytest.mark.parametrize("projection", ("opaque", "body"))
@pytest.mark.parametrize(
    ("consent_state", "next_review_at", "accepted"),
    (
        ("current", None, True),
        ("current", _aware(86_400), True),
        ("current", _aware(-1), False),
        ("review_due", None, False),
        ("review_due", _aware(86_400), True),
        ("review_due", _aware(-1), False),
        ("stale", None, False),
        ("stale", _aware(86_400), True),
        ("stale", _aware(-1), False),
        ("blocked", None, True),
        ("blocked", _aware(86_400), False),
        ("unavailable", None, True),
        ("unavailable", _aware(86_400), False),
    ),
)
def test_memory_projection_consent_schedule_matches_truthful_state(
    projection: str,
    consent_state: str,
    next_review_at: datetime | None,
    accepted: bool,
) -> None:
    dtos = _identity_memory_dtos()
    model = dtos.OpaqueAdminMemoryView if projection == "opaque" else dtos.MemoryBodyView
    payload = (
        _opaque_memory_view_payload() if projection == "opaque" else _body_memory_view_payload()
    )
    payload["consent_health"] = {
        "state": consent_state,
        "next_review_at": next_review_at,
    }

    if accepted:
        assert model.model_validate(payload).consent_health.next_review_at == next_review_at
    else:
        with pytest.raises(ValidationError):
            model.model_validate(payload)


def test_memory_list_is_opaque_only_and_memory_unavailable_metadata_is_honest() -> None:
    dtos = _identity_memory_dtos()
    payload = _opaque_memory_view_payload()
    payload["consent_health"] = {"state": "current", "next_review_at": None}
    assert dtos.OpaqueAdminMemoryView.model_validate(payload).consent_health.next_review_at is None

    payload["consent_health"] = {"state": "unavailable", "next_review_at": None}
    payload["storage_impact"] = {"storage_band": "unavailable", "pending_erasure": False}
    payload["count_impact"] = {
        "related_count_band": "unavailable",
        "pending_lifecycle_actions": 0,
    }
    unavailable = dtos.OpaqueAdminMemoryView.model_validate(payload)
    assert unavailable.consent_health.state == "unavailable"
    assert unavailable.storage_impact.storage_band == "unavailable"
    assert unavailable.count_impact.related_count_band == "unavailable"

    for size in (0, 100):
        assert (
            len(
                dtos.MemoryListView.model_validate(
                    {
                        "items": tuple(_opaque_memory_view_payload() for _ in range(size)),
                        "next_cursor": None,
                    }
                ).items
            )
            == size
        )
    with pytest.raises(ValidationError):
        dtos.MemoryListView.model_validate(
            {"items": tuple(_opaque_memory_view_payload() for _ in range(101)), "next_cursor": None}
        )


def test_identity_memory_read_views_reject_inconsistent_lifecycle_state() -> None:
    dtos = _identity_memory_dtos()
    payloads = _valid_payloads()

    assert dtos.EnrollmentView.model_validate(payloads["EnrollmentView"])
    assert dtos.EnrollmentView.model_validate(
        {
            **payloads["EnrollmentView"],
            "state": "approved",
            "closed_at": _aware(600),
            "next_reenrollment_reminder_at": _aware(86_400),
            "biometric_hard_expires_at": _aware(31_536_000),
        }
    )
    assert dtos.EnrollmentView.model_validate(
        {
            **payloads["EnrollmentView"],
            "state": "approved",
            "closed_at": _aware(600),
            "next_reenrollment_reminder_at": None,
            "biometric_hard_expires_at": None,
        }
    )
    assert dtos.EnrollmentView.model_validate(
        {
            **payloads["EnrollmentView"],
            "state": "cancelled",
            "closed_at": _aware(600),
        }
    )
    assert dtos.EnrollmentView.model_validate(
        {
            **payloads["EnrollmentView"],
            "state": "expired",
            "closed_at": _aware(1_800),
        }
    )
    _assert_rejects_payload(
        dtos.EnrollmentView,
        {**payloads["EnrollmentView"], "state": "requested", "closed_at": _aware(600)},
    )
    _assert_rejects_payload(
        dtos.EnrollmentView,
        {**payloads["EnrollmentView"], "state": "approved", "closed_at": None},
    )
    _assert_rejects_payload(
        dtos.EnrollmentView,
        {
            **payloads["EnrollmentView"],
            "state": "approved",
            "closed_at": _aware(600),
            "next_reenrollment_reminder_at": _aware(86_400),
            "biometric_hard_expires_at": None,
        },
    )
    _assert_rejects_payload(
        dtos.EnrollmentView,
        {
            **payloads["EnrollmentView"],
            "state": "approved",
            "closed_at": _aware(600),
            "next_reenrollment_reminder_at": None,
            "biometric_hard_expires_at": _aware(31_536_000),
        },
    )
    _assert_rejects_payload(
        dtos.EnrollmentView,
        {**payloads["EnrollmentView"], "next_reenrollment_reminder_at": _aware(-1)},
    )
    _assert_rejects_payload(
        dtos.EnrollmentView,
        {
            **payloads["EnrollmentView"],
            "state": "approved",
            "closed_at": _aware(600),
            "next_reenrollment_reminder_at": _aware(90_000),
            "biometric_hard_expires_at": _aware(86_400),
        },
    )
    _assert_rejects_payload(
        dtos.EnrollmentView,
        {
            **payloads["EnrollmentView"],
            "state": "approved",
            "closed_at": _aware(1_801),
            "biometric_hard_expires_at": _aware(31_536_000),
        },
    )
    _assert_rejects_payload(
        dtos.EnrollmentView,
        {
            **payloads["EnrollmentView"],
            "state": "cancelled",
            "closed_at": _aware(1_801),
        },
    )
    _assert_rejects_payload(
        dtos.EnrollmentView,
        {
            **payloads["EnrollmentView"],
            "state": "expired",
            "closed_at": _aware(1_799),
        },
    )
    _assert_rejects_payload(
        dtos.EnrollmentView,
        {
            **payloads["EnrollmentView"],
            "state": "approved",
            "closed_at": _aware(600),
            "next_reenrollment_reminder_at": _aware(600),
            "biometric_hard_expires_at": _aware(31_536_000),
        },
    )
    _assert_rejects_payload(
        dtos.EnrollmentView,
        {
            **payloads["EnrollmentView"],
            "state": "approved",
            "closed_at": _aware(600),
            "biometric_hard_expires_at": _aware(600),
        },
    )

    assert dtos.OpaqueAdminMemoryView.model_validate(_opaque_memory_view_payload())
    assert TypeAdapter(dtos.MemoryView).validate_python(
        {
            **_body_memory_view_payload(),
            "state": "expired",
            "review_at": _aware(600),
            "expires_at": _aware(1_200),
        }
    )
    for inconsistent in (
        {
            **_opaque_memory_view_payload(),
            "review_at": _aware(1_200),
            "expires_at": _aware(600),
        },
        {**_opaque_memory_view_payload(), "state": "expired", "expires_at": None},
        {
            **_opaque_memory_view_payload(),
            "state": "active",
            "storage_impact": {**_storage_impact(), "pending_erasure": True},
        },
        {
            **_opaque_memory_view_payload(),
            "state": "pending_delete",
            "storage_impact": {**_storage_impact(), "pending_erasure": False},
            "count_impact": {**_count_impact(), "pending_lifecycle_actions": 0},
        },
        {
            **_opaque_memory_view_payload(),
            "consent_health": {"state": "current", "next_review_at": _aware(-1)},
        },
    ):
        _assert_rejects_payload(dtos.OpaqueAdminMemoryView, inconsistent)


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

    all_consent_states = ("blocked", "current", "review_due", "stale", "unavailable")
    assert (
        dtos.MemoryFilter.model_validate(
            {**payloads["MemoryFilter"], "consent_health": all_consent_states}
        ).consent_health
        == all_consent_states
    )
    for invalid_consent_health in (
        ("current", "current"),
        ("unknown",),
        (*all_consent_states, "current"),
    ):
        _assert_rejects_payload(
            dtos.MemoryFilter,
            {**payloads["MemoryFilter"], "consent_health": invalid_consent_health},
        )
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

    _assert_rejects_payload(
        dtos.OpaqueAdminMemoryView,
        {**_opaque_memory_view_payload(), "memory_handle": "short"},
    )
    for invalid_memory_handle in (
        "00000000-0000-0000-0000-00000000000a",
        "profh_v1_0123456789abcdef",
        "memh_0123456789abcdef",
        "memh_v2_0123456789abcdef",
        "memh_v1_00000000-0000-0000-0000-00000000000a",
        "memh_v1_abcdef012345-6789",
        "memh_v1_abcdef012345\n6789",
    ):
        _assert_rejects_payload(
            dtos.OpaqueAdminMemoryView,
            {**_opaque_memory_view_payload(), "memory_handle": invalid_memory_handle},
        )
    for invalid_profile_handle in (
        "00000000-0000-0000-0000-00000000000a",
        "memh_v1_0123456789abcdef",
        "profh_0123456789abcdef",
        "profh_v2_0123456789abcdef",
        "profh_v1_00000000-0000-0000-0000-00000000000a",
        "profh_v1_abcdef012345-6789",
        "profh_v1_abcdef012345\n6789",
    ):
        _assert_rejects_payload(
            dtos.RelationalMemoryContentView,
            {
                **payloads["RelationalMemoryContentView"],
                "subject_profile_handle": invalid_profile_handle,
            },
        )
    _assert_rejects_payload(
        dtos.OpaqueAdminMemoryView,
        {**_opaque_memory_view_payload(), "sensitivity_band": "sensitive"},
    )
    _assert_rejects_payload(
        dtos.OpaqueAdminMemoryView,
        {**_opaque_memory_view_payload(), "storage_impact": {"storage_band": "exact_bytes"}},
    )
    _assert_rejects_payload(
        dtos.OpaqueAdminMemoryView,
        {
            **_opaque_memory_view_payload(),
            "count_impact": {
                "related_count_band": "single",
                "pending_lifecycle_actions": 65,
            },
        },
    )
    _assert_rejects_payload(
        dtos.SemanticMemoryContentView,
        {**_semantic_content(), "object": "bad\ncontrol"},
    )
    for model_name, field_name in (
        ("WorkingMemoryContentView", "state_summary"),
        ("EpisodicMemoryContentView", "event_summary"),
        ("SemanticMemoryContentView", "subject"),
        ("SemanticMemoryContentView", "predicate"),
        ("SemanticMemoryContentView", "object"),
        ("PreferenceMemoryContentView", "category"),
        ("PreferenceMemoryContentView", "key"),
        ("PreferenceMemoryContentView", "value"),
        ("ProceduralMemoryContentView", "name"),
        ("ProceduralMemoryContentView", "tool_label"),
        ("RelationalMemoryContentView", "relation"),
        ("RelationalMemoryContentView", "note"),
        ("PolicyMemoryContentView", "key"),
        ("PolicyMemoryContentView", "value"),
    ):
        _assert_rejects_payload(
            _model(dtos, model_name),
            {**payloads[model_name], field_name: ""},
        )
    _assert_rejects_payload(
        dtos.EpisodicMemoryContentView,
        {
            **payloads["EpisodicMemoryContentView"],
            "participant_handles": (UUID(int=10),),
        },
    )
    _assert_rejects_payload(
        dtos.EpisodicMemoryContentView,
        {
            **payloads["EpisodicMemoryContentView"],
            "participant_ids": (UUID(int=10), UUID(int=11)),
        },
    )
    _assert_rejects_payload(
        dtos.EpisodicMemoryContentView,
        {
            **payloads["EpisodicMemoryContentView"],
            "participant_handles": ("00000000-0000-0000-0000-00000000000a",),
        },
    )
    _assert_rejects_payload(
        dtos.EpisodicMemoryContentView,
        {
            **payloads["EpisodicMemoryContentView"],
            "participant_handles": ("parth_0123456789abcdef",),
        },
    )
    _assert_rejects_payload(
        dtos.EpisodicMemoryContentView,
        {
            **payloads["EpisodicMemoryContentView"],
            "participant_handles": ("parth_v2_0123456789abcdef",),
        },
    )
    _assert_rejects_payload(
        dtos.EpisodicMemoryContentView,
        {
            **payloads["EpisodicMemoryContentView"],
            "participant_handles": ("parth_v1_00000000-0000-0000-0000-00000000000a",),
        },
    )
    _assert_rejects_payload(
        dtos.EpisodicMemoryContentView,
        {
            **payloads["EpisodicMemoryContentView"],
            "participant_handles": ("parth_v1_abcdef012345-6789",),
        },
    )
    _assert_rejects_payload(
        dtos.EpisodicMemoryContentView,
        {
            **payloads["EpisodicMemoryContentView"],
            "participant_handles": ("parth_v1_abcdef012345\n6789",),
        },
    )
    _assert_rejects_payload(
        dtos.EpisodicMemoryContentView,
        {
            **payloads["EpisodicMemoryContentView"],
            "participant_handles": (
                "parth_v1_0123456789abcdef",
                "parth_v1_0123456789abcdef",
            ),
        },
    )
    _assert_rejects_payload(
        dtos.EpisodicMemoryContentView,
        {
            **payloads["EpisodicMemoryContentView"],
            "participant_handles": tuple(f"parth_v1_{index:016x}" for index in range(17)),
        },
    )
    _assert_rejects_payload(
        dtos.WorkingMemoryContentView,
        {
            "kind": "working",
            "state_summary": "ok",
            "unresolved_intents": tuple(f"intent-{index}" for index in range(9)),
        },
    )
    _assert_rejects_payload(
        dtos.MemoryListView,
        {"items": tuple(_opaque_memory_view_payload() for _ in range(101)), "next_cursor": None},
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
        "memory_handle",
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
            "memory_handle": "memh_v1_0123456789abcdef",
            "format": "json",
        }
    )
    assert export.memory_handle == "memh_v1_0123456789abcdef"
    assert export.format == "json"
    missing_export_handle = _valid_payloads()["MemoryExportRequest"]
    missing_export_handle.pop("memory_handle")
    _assert_rejects_payload(dtos.MemoryExportRequest, missing_export_handle)
    for invalid_export_handle in (
        "00000000-0000-0000-0000-00000000000a",
        "profh_v1_0123456789abcdef",
        "memh_0123456789abcdef",
        "memh_v2_0123456789abcdef",
    ):
        _assert_rejects_payload(
            dtos.MemoryExportRequest,
            {
                **_mutation_base(),
                "memory_handle": invalid_export_handle,
                "format": "json",
            },
        )
    for unsafe_export_field in (
        "expected_version",
        "resource_id",
        "audience",
        "profile_id",
        "memory_id",
        "opaque_id",
    ):
        _assert_rejects_payload(
            dtos.MemoryExportRequest,
            {
                **_mutation_base(),
                "memory_handle": "memh_v1_0123456789abcdef",
                "format": "json",
                unsafe_export_field: UUID(int=13),
            },
        )
