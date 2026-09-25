from __future__ import annotations

import copy
import importlib
import json
from datetime import UTC, datetime, timedelta
from types import ModuleType
from typing import Any
from uuid import UUID

import pytest
from pydantic import ValidationError

SERVER_OWNED_AUTHORITY_FIELDS = frozenset(
    {
        "action_binding",
        "action_name",
        "actor_subject_id",
        "audience_authority",
        "consent_generation",
        "current_object_generation",
        "draft_commitment",
        "expected_access_version",
        "expected_budget_version",
        "expected_consent_receipt_id",
        "expected_feature_version",
        "expected_guardian_generation",
        "expected_lan_origin_generation",
        "expected_latest_receipt_id",
        "expected_object_generation",
        "expected_pricing_version",
        "expected_profile_version",
        "expected_provider_version",
        "expected_version",
        "expected_web_consent_receipt_id",
        "feature_generation",
        "guardian_generation",
        "household_id",
        "intent_commitment",
        "lan_origin_generation",
        "manifest_sha256",
        "owner_generation",
        "parameter_commitment",
        "parameters_commitment",
        "policy_version",
        "pricing_version",
        "privacy_generation",
        "profile_version",
        "proposal_id",
        "provider_generation",
        "provider_review_version",
        "registered_asset_id",
        "resource_id",
        "resource_scope",
        "session_id",
        "session_version",
        "subject_id",
        "target_profile_class",
        "turn_id",
    }
)

PRIVATE_CONTENT_AND_EXISTENCE_FIELDS = frozenset(
    {
        "audience",
        "body",
        "ciphertext_size",
        "commitment",
        "commitment_key_id",
        "current_consent_receipt_ids",
        "disclosure_version",
        "encrypted_display_label",
        "encrypted_persona_traits",
        "expected_latest_receipt_id",
        "memory_body",
        "policy_version",
        "private_provenance",
        "proposal_claim",
        "receipt_hmac",
        "source_text",
        "subject_id",
        "title",
    }
)

TARGET_PROFILE_CONSENT_ROWS = (
    ("GET", "/api/v1/overview", "Empty", "OverviewView"),
    ("GET", "/api/v1/status/events", "Empty", "text/event-stream StatusEventView"),
    ("GET", "/api/v1/profiles", "ProfileFilter", "ProfileListView"),
    ("POST", "/api/v1/profiles", "ProfileCreateRequest", "ProfileView"),
    ("GET", "/api/v1/profiles/{profile_id}", "Empty", "ProfileView"),
    ("PATCH", "/api/v1/profiles/{profile_id}", "ProfilePatchRequest", "ProfileView"),
    (
        "DELETE",
        "/api/v1/profiles/{profile_id}",
        "ProfileDeleteRequest",
        "AcceptedOperationView",
    ),
    ("GET", "/api/v1/profiles/{profile_id}/consents", "Empty", "ConsentListView"),
    (
        "POST",
        "/api/v1/profiles/{profile_id}/consents",
        "ConsentGrantRequest",
        "ConsentReceiptView",
    ),
    (
        "DELETE",
        "/api/v1/profiles/{profile_id}/consents/{purpose}",
        "ConsentRevokeRequest",
        "ConsentReceiptView",
    ),
    (
        "POST",
        "/api/v1/profiles/{profile_id}/exports",
        "ProfileExportRequest",
        "OneTimeDownloadView",
    ),
)
TARGET_OWNER_READ_ROWS_BETWEEN_STATUS_AND_PROFILES = (
    ("GET", "/api/v1/capabilities", "Empty", "OwnerConsoleCapabilitiesView"),
    ("GET", "/api/v1/search", "OwnerSearchFilter", "OwnerSearchView"),
    ("GET", "/api/v1/search/status", "Empty", "SearchStatusV1"),
)


def _module(name: str) -> ModuleType:
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as error:
        raise AssertionError(f"missing public owner API contract module {name}") from error


def _profile_dtos() -> ModuleType:
    return _module("tuntun_core.api.profile_consent_dtos")


def _route_rows() -> tuple[tuple[str, str, str, str], ...]:
    route_contract = _module("tuntun_core.api.route_contract")
    return tuple(
        (route.method, route.path, route.request, route.response)
        for route in route_contract.OWNER_API_V1_ROUTES
    )


def _uuid(value: int) -> UUID:
    return UUID(int=value)


def _json_schema_field(model: Any, field_name: str) -> dict[str, object]:
    schema = model.model_json_schema()
    assert isinstance(schema, dict)
    properties = schema["properties"]
    assert isinstance(properties, dict)
    field_schema = properties[field_name]
    assert isinstance(field_schema, dict)
    ref = field_schema.get("$ref")
    if not isinstance(ref, str):
        return field_schema
    assert ref.startswith("#/$defs/")
    definitions = schema["$defs"]
    assert isinstance(definitions, dict)
    resolved = definitions[ref.removeprefix("#/$defs/")]
    assert isinstance(resolved, dict)
    return resolved


def _json_schema_enum_values(field_schema: dict[str, object]) -> set[str]:
    raw_enum = field_schema.get("enum")
    assert isinstance(raw_enum, list)
    assert all(isinstance(item, str) for item in raw_enum)
    return set(raw_enum)


def _base_profile_summary(profile_dtos: ModuleType) -> object:
    return profile_dtos.ProfileSummaryView(
        profile_id=_uuid(20),
        profile_class=profile_dtos.ProfileClass.ADULT,
        display_label="Adult profile",
        active=True,
        consent_health="ok",
        updated_at=datetime(2026, 8, 27, 12, 0, tzinfo=UTC),
    )


def _base_consent(profile_dtos: ModuleType) -> object:
    decision_at = datetime(2026, 8, 27, 12, 1, tzinfo=UTC)
    return profile_dtos.ConsentView(
        purpose=profile_dtos.ConsentPurpose.CLOUD_STT,
        state="granted",
        display_text="Cloud speech-to-text allowed.",
        granted_at=decision_at,
        expires_at=None,
        updated_at=decision_at,
    )


def _valid_mutation_payloads(profile_dtos: ModuleType) -> dict[Any, dict[str, object]]:
    idempotency_key = _uuid(1)
    step_up_grant_id = _uuid(2)
    return {
        profile_dtos.ProfileCreateRequest: {
            "idempotency_key": idempotency_key,
            "step_up_grant_id": None,
            "desired_profile": {
                "profile_class": profile_dtos.ProfileClass.ADULT,
                "display_label": "New adult",
            },
        },
        profile_dtos.ProfilePatchRequest: {
            "idempotency_key": idempotency_key,
            "step_up_grant_id": step_up_grant_id,
            "desired_profile": {"display_label": "Renamed adult"},
        },
        profile_dtos.ConsentGrantRequest: {
            "idempotency_key": idempotency_key,
            "step_up_grant_id": None,
            "desired_consent": {
                "purpose": profile_dtos.ConsentPurpose.CLOUD_STT,
                "disclosure_acknowledged": True,
            },
        },
        profile_dtos.ConsentRevokeRequest: {
            "idempotency_key": idempotency_key,
            "step_up_grant_id": step_up_grant_id,
            "desired_consent": {"revoked": True},
        },
        profile_dtos.ProfileExportRequest: {
            "idempotency_key": idempotency_key,
            "step_up_grant_id": None,
            "exact_label": "Adult profile",
            "desired_export": {
                "format": "ttbk",
                "scope": "whole_profile",
            },
        },
        profile_dtos.ProfileDeleteRequest: {
            "idempotency_key": idempotency_key,
            "step_up_grant_id": step_up_grant_id,
            "exact_label": "Adult profile",
        },
    }


def test_profile_consent_slice_route_rows_are_exact_and_stop_before_identity() -> None:
    rows = _route_rows()
    assert len(rows) == 62
    start = rows.index(TARGET_PROFILE_CONSENT_ROWS[0])
    end = rows.index(
        (
            "POST",
            "/api/v1/identity/enrollments",
            "EnrollmentCreateRequest",
            "EnrollmentView",
        )
    )
    overview_status = TARGET_PROFILE_CONSENT_ROWS[:2]
    profile_consent = TARGET_PROFILE_CONSENT_ROWS[2:]
    profile_start = rows.index(profile_consent[0])
    assert rows[start : start + len(overview_status)] == overview_status
    assert rows[start + len(overview_status) : profile_start] == (
        TARGET_OWNER_READ_ROWS_BETWEEN_STATUS_AND_PROFILES
    )
    assert rows[profile_start:end] == profile_consent


def test_profile_consent_dtos_cover_exact_route_contract_names() -> None:
    profile_dtos = _profile_dtos()
    expected_names = (
        "AcceptedOperationView",
        "ConsentGrantRequest",
        "ConsentListView",
        "ConsentReceiptView",
        "ConsentRevokeRequest",
        "OneTimeDownloadView",
        "OverviewView",
        "ProfileCreateRequest",
        "ProfileDeleteRequest",
        "ProfileExportRequest",
        "ProfileFilter",
        "ProfileListView",
        "ProfilePatchRequest",
        "ProfileView",
        "StatusEventView",
    )
    route_names = {
        row[2].removeprefix("text/event-stream ")
        for row in TARGET_PROFILE_CONSENT_ROWS
        if row[2] != "Empty"
    } | {
        row[3].removeprefix("text/event-stream ")
        for row in TARGET_PROFILE_CONSENT_ROWS
        if row[3] not in {"204", "Empty"}
    }
    assert route_names == set(expected_names)
    assert set(expected_names) <= set(profile_dtos.__all__)
    for name in expected_names:
        assert hasattr(profile_dtos, name)

    routed_models = profile_dtos.PROFILE_CONSENT_ROUTE_DTO_MODELS
    assert type(routed_models) is tuple
    assert tuple(model.__name__ for model in routed_models) == (
        "OverviewView",
        "StatusEventView",
        "ProfileFilter",
        "ProfileListView",
        "ProfileCreateRequest",
        "ProfileView",
        "ProfilePatchRequest",
        "ProfileDeleteRequest",
        "AcceptedOperationView",
        "ConsentListView",
        "ConsentGrantRequest",
        "ConsentReceiptView",
        "ConsentRevokeRequest",
        "ProfileExportRequest",
        "OneTimeDownloadView",
    )
    assert len(routed_models) == len(set(routed_models)) == len(expected_names)
    assert {getattr(profile_dtos, name) for name in expected_names} == set(routed_models)
    for shared_route_dto in (
        profile_dtos.AcceptedOperationView,
        profile_dtos.OneTimeDownloadView,
        profile_dtos.ProfileDeleteRequest,
    ):
        assert routed_models.count(shared_route_dto) == 1


def test_profile_consent_public_dtos_are_strict_frozen_extra_forbid() -> None:
    profile_dtos = _profile_dtos()
    assert (
        profile_dtos.OwnerApiModel,
        profile_dtos.BoundMutationRequest,
        profile_dtos.ExactLabelMutationRequest,
    ) == profile_dtos.PROFILE_CONSENT_SHARED_BASE_MODELS
    assert (
        profile_dtos.ProfileCreateFields,
        profile_dtos.ProfilePatchFields,
        profile_dtos.ConsentGrantFields,
        profile_dtos.ConsentRevokeFields,
        profile_dtos.ProfileExportFields,
        profile_dtos.ConsentView,
        profile_dtos.ProfileSummaryView,
    ) == profile_dtos.PROFILE_CONSENT_SUPPORTING_DTO_MODELS
    models = profile_dtos.PROFILE_CONSENT_OWNER_DTO_MODELS
    assert type(models) is tuple
    assert models == (
        profile_dtos.PROFILE_CONSENT_ROUTE_DTO_MODELS
        + profile_dtos.PROFILE_CONSENT_SUPPORTING_DTO_MODELS
    )
    assert len(models) == len(set(models))
    assert set(models) == {
        profile_dtos.AcceptedOperationView,
        profile_dtos.ConsentGrantFields,
        profile_dtos.ConsentGrantRequest,
        profile_dtos.ConsentListView,
        profile_dtos.ConsentReceiptView,
        profile_dtos.ConsentRevokeFields,
        profile_dtos.ConsentRevokeRequest,
        profile_dtos.ConsentView,
        profile_dtos.OneTimeDownloadView,
        profile_dtos.OverviewView,
        profile_dtos.ProfileCreateFields,
        profile_dtos.ProfileCreateRequest,
        profile_dtos.ProfileDeleteRequest,
        profile_dtos.ProfileExportFields,
        profile_dtos.ProfileExportRequest,
        profile_dtos.ProfileFilter,
        profile_dtos.ProfileListView,
        profile_dtos.ProfilePatchFields,
        profile_dtos.ProfilePatchRequest,
        profile_dtos.ProfileSummaryView,
        profile_dtos.ProfileView,
        profile_dtos.StatusEventView,
    }

    for model in models:
        assert issubclass(model, profile_dtos.OwnerApiModel)
        assert model.model_config.get("strict") is True
        assert model.model_config.get("extra") == "forbid"
        assert model.model_config.get("frozen") is True

    overview = profile_dtos.OverviewView(
        generated_at=datetime(2026, 8, 27, 12, 0, tzinfo=UTC),
        profile_count=1,
        active_profile_count=1,
        consent_health="ok",
        pending_operation_count=0,
    )
    with pytest.raises(ValidationError):
        overview.profile_count = 2
    with pytest.raises(ValidationError, match="unexpected"):
        profile_dtos.OverviewView.model_validate(
            {
                "generated_at": datetime(2026, 8, 27, 12, 0, tzinfo=UTC),
                "profile_count": 1,
                "active_profile_count": 1,
                "consent_health": "ok",
                "pending_operation_count": 0,
                "unexpected": True,
            }
        )


def test_profile_consent_mutations_require_idempotency_and_nullable_step_up_grant() -> None:
    profile_dtos = _profile_dtos()
    models = profile_dtos.PROFILE_CONSENT_DOMAIN_MUTATION_REQUEST_MODELS
    assert type(models) is tuple
    assert set(models) == {
        profile_dtos.ConsentGrantRequest,
        profile_dtos.ConsentRevokeRequest,
        profile_dtos.ProfileCreateRequest,
        profile_dtos.ProfileDeleteRequest,
        profile_dtos.ProfileExportRequest,
        profile_dtos.ProfilePatchRequest,
    }

    valid_payloads = _valid_mutation_payloads(profile_dtos)
    for model in models:
        assert issubclass(model, profile_dtos.BoundMutationRequest)
        assert {"idempotency_key", "step_up_grant_id"} <= set(model.model_fields)
        assert model.model_fields["idempotency_key"].is_required()
        assert model.model_fields["step_up_grant_id"].is_required()
        assert SERVER_OWNED_AUTHORITY_FIELDS.isdisjoint(model.model_fields)
        payload = valid_payloads[model]
        assert model.model_validate(payload).idempotency_key == payload["idempotency_key"]

        missing_grant = dict(payload)
        missing_grant.pop("step_up_grant_id")
        with pytest.raises(ValidationError, match="step_up_grant_id"):
            model.model_validate(missing_grant)

    assert tuple(profile_dtos.ProfileCreateRequest.model_fields) == (
        "idempotency_key",
        "step_up_grant_id",
        "desired_profile",
    )
    assert tuple(profile_dtos.ProfilePatchRequest.model_fields) == (
        "idempotency_key",
        "step_up_grant_id",
        "desired_profile",
    )
    assert tuple(profile_dtos.ConsentGrantRequest.model_fields) == (
        "idempotency_key",
        "step_up_grant_id",
        "desired_consent",
    )
    assert tuple(profile_dtos.ConsentRevokeRequest.model_fields) == (
        "idempotency_key",
        "step_up_grant_id",
        "desired_consent",
    )
    assert tuple(profile_dtos.ProfileExportRequest.model_fields) == (
        "idempotency_key",
        "step_up_grant_id",
        "exact_label",
        "desired_export",
    )


def test_profile_delete_and_export_preserve_exact_unicode_labels_from_json() -> None:
    profile_dtos = _profile_dtos()
    idempotency_key = _uuid(71)
    grant_id = _uuid(72)
    decomposed = "Cafe\u0301"
    composed = "Caf\u00e9"
    assert decomposed != composed
    model_suffixes = (
        (profile_dtos.ProfileDeleteRequest, ""),
        (
            profile_dtos.ProfileExportRequest,
            ',"desired_export":{"format":"ttbk","scope":"whole_profile"}',
        ),
    )

    for model, suffix in model_suffixes:
        prefix = f'{{"idempotency_key":"{idempotency_key}","step_up_grant_id":"{grant_id}",'
        decomposed_request = model.model_validate_json(
            prefix + '"exact_label":"Cafe\\u0301"' + suffix + "}"
        )
        composed_request = model.model_validate_json(
            prefix + '"exact_label":"Caf\\u00e9"' + suffix + "}"
        )

        assert decomposed_request.exact_label == decomposed
        assert composed_request.exact_label == composed
        assert decomposed_request.exact_label.encode(
            "utf-8"
        ) != composed_request.exact_label.encode("utf-8")
        assert decomposed_request.model_dump(mode="json")["exact_label"] == decomposed
        assert composed_request.model_dump(mode="json")["exact_label"] == composed


@pytest.mark.parametrize("model_name", ["ProfileDeleteRequest", "ProfileExportRequest"])
def test_exact_label_mutations_require_all_envelope_fields(model_name: str) -> None:
    profile_dtos = _profile_dtos()
    model = getattr(profile_dtos, model_name)
    payload = _valid_mutation_payloads(profile_dtos)[model]

    for required in ("idempotency_key", "step_up_grant_id", "exact_label"):
        missing = copy.deepcopy(payload)
        missing.pop(required)
        with pytest.raises(ValidationError, match=required):
            model.model_validate(missing)


@pytest.mark.parametrize(
    "unsafe_label",
    ["", "x" * 129, "line\nfeed", "delete\x7f", "delete\x85", "bad\ud800"],
)
def test_exact_label_mutations_reject_invalid_unicode(unsafe_label: str) -> None:
    profile_dtos = _profile_dtos()
    for model in (profile_dtos.ProfileDeleteRequest, profile_dtos.ProfileExportRequest):
        payload = _valid_mutation_payloads(profile_dtos)[model]
        payload["exact_label"] = unsafe_label
        with pytest.raises(ValidationError, match="exact_label"):
            model.model_validate(payload)


@pytest.mark.parametrize(
    "escaped_label",
    [r"line\u000afeed", r"delete\u007f", r"delete\u0085", r"bad\ud800"],
)
def test_exact_label_mutations_reject_controls_and_surrogates_from_json(
    escaped_label: str,
) -> None:
    profile_dtos = _profile_dtos()
    idempotency_key = _uuid(74)
    model_suffixes = (
        (profile_dtos.ProfileDeleteRequest, ""),
        (
            profile_dtos.ProfileExportRequest,
            ',"desired_export":{"format":"ttbk","scope":"whole_profile"}',
        ),
    )

    for model, suffix in model_suffixes:
        document = (
            "{"
            f'"idempotency_key":"{idempotency_key}",'
            '"step_up_grant_id":null,'
            f'"exact_label":"{escaped_label}"'
            f"{suffix}"
            "}"
        )
        with pytest.raises(ValidationError, match="Invalid JSON|exact_label|unicode"):
            model.model_validate_json(document)


def test_profile_export_fields_are_closed_to_whole_profile_ttbk() -> None:
    profile_dtos = _profile_dtos()
    payload = _valid_mutation_payloads(profile_dtos)[profile_dtos.ProfileExportRequest]
    assert profile_dtos.ProfileExportRequest.model_validate(
        payload
    ).desired_export.model_dump() == {
        "format": "ttbk",
        "scope": "whole_profile",
    }

    for desired_export in (
        {"format": "json", "scope": "whole_profile"},
        {"format": "ttbk", "scope": "profile_metadata"},
        {"format": "ttbk", "scope": "whole_profile", "profile_id": str(_uuid(73))},
    ):
        invalid = copy.deepcopy(payload)
        invalid["desired_export"] = desired_export
        with pytest.raises(ValidationError, match="desired_export|format|scope|profile_id"):
            profile_dtos.ProfileExportRequest.model_validate(invalid)


def test_profile_consent_mutations_recursively_reject_server_authority_fields() -> None:
    profile_dtos = _profile_dtos()
    valid_payloads = _valid_mutation_payloads(profile_dtos)
    nested_payload_fields = {
        profile_dtos.ProfileCreateRequest: "desired_profile",
        profile_dtos.ProfilePatchRequest: "desired_profile",
        profile_dtos.ConsentGrantRequest: "desired_consent",
        profile_dtos.ConsentRevokeRequest: "desired_consent",
        profile_dtos.ProfileExportRequest: "desired_export",
    }

    for model, payload in valid_payloads.items():
        for forbidden_field in SERVER_OWNED_AUTHORITY_FIELDS:
            top_level_payload = dict(payload)
            top_level_payload[forbidden_field] = "server-controlled"
            with pytest.raises(ValidationError):
                model.model_validate(top_level_payload)

        nested_field = nested_payload_fields.get(model)
        if nested_field is None:
            continue
        for forbidden_field in SERVER_OWNED_AUTHORITY_FIELDS:
            nested_payload = copy.deepcopy(payload)
            desired_value = nested_payload[nested_field]
            assert isinstance(desired_value, dict)
            desired_value[forbidden_field] = "server-controlled"
            with pytest.raises(ValidationError):
                model.model_validate(nested_payload)


def test_profile_consent_strings_collections_and_enums_are_bounded() -> None:
    profile_dtos = _profile_dtos()
    idempotency_key = _uuid(1)

    with pytest.raises(ValidationError, match="display_label"):
        profile_dtos.ProfileCreateRequest(
            idempotency_key=idempotency_key,
            step_up_grant_id=None,
            desired_profile={
                "profile_class": profile_dtos.ProfileClass.ADULT,
                "display_label": "",
            },
        )
    with pytest.raises(ValidationError, match="display_label"):
        profile_dtos.ProfilePatchRequest(
            idempotency_key=idempotency_key,
            step_up_grant_id=None,
            desired_profile={"display_label": "x" * 129},
        )
    with pytest.raises(ValidationError, match="limit"):
        profile_dtos.ProfileFilter(limit=101)
    with pytest.raises(ValidationError, match="cursor"):
        profile_dtos.ProfileFilter(cursor="short")
    with pytest.raises(ValidationError):
        profile_dtos.ProfileFilter.model_validate_json('{"profile_class":"child"}')

    parsed = profile_dtos.ProfileFilter.model_validate_json(
        '{"profile_class":"k2","active":true,"limit":10}'
    )
    assert parsed.profile_class is profile_dtos.ProfileClass.K2

    profile_summary = _base_profile_summary(profile_dtos)
    with pytest.raises(ValidationError, match="profiles"):
        profile_dtos.ProfileListView(
            profiles=tuple(profile_summary for _ in range(101)),
            next_cursor=None,
        )

    consent = _base_consent(profile_dtos)
    with pytest.raises(ValidationError, match="consents"):
        profile_dtos.ConsentListView(
            profile_id=_uuid(20),
            consents=tuple(consent for _ in range(9)),
        )


@pytest.mark.parametrize(
    ("state", "granted_at", "expires_at", "updated_at"),
    [
        ("missing", None, None, None),
        ("revoked", None, None, datetime(2026, 8, 27, 12, 1, tzinfo=UTC)),
        (
            "granted",
            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
            None,
            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
        ),
        (
            "expired",
            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
            datetime(2026, 8, 27, 13, 1, tzinfo=UTC),
            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
        ),
        (
            "not_yet_valid",
            datetime(2026, 8, 28, 12, 1, tzinfo=UTC),
            None,
            datetime(2026, 8, 28, 12, 1, tzinfo=UTC),
        ),
        (
            "authority_changed",
            None,
            None,
            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
        ),
        (
            "authority_changed",
            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
            datetime(2026, 8, 27, 13, 1, tzinfo=UTC),
            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
        ),
    ],
)
def test_consent_view_accepts_exact_closed_state_date_matrix(
    state: str,
    granted_at: datetime | None,
    expires_at: datetime | None,
    updated_at: datetime | None,
) -> None:
    profile_dtos = _profile_dtos()

    view = profile_dtos.ConsentView(
        purpose=profile_dtos.ConsentPurpose.FACE,
        state=state,
        display_text="Face recognition: Consent status.",
        granted_at=granted_at,
        expires_at=expires_at,
        updated_at=updated_at,
    )

    assert view.state == state
    assert view.updated_at == updated_at


def test_consent_view_missing_requires_explicit_null_updated_at() -> None:
    profile_dtos = _profile_dtos()
    payload = {
        "purpose": "face",
        "state": "missing",
        "display_text": "Face recognition: No consent decision is recorded.",
        "granted_at": None,
        "expires_at": None,
        "updated_at": None,
    }

    view = profile_dtos.ConsentView.model_validate_json(json.dumps(payload))
    assert view.updated_at is None

    del payload["updated_at"]
    with pytest.raises(ValidationError, match="updated_at"):
        profile_dtos.ConsentView.model_validate_json(json.dumps(payload))


@pytest.mark.parametrize(
    ("state", "granted_at", "expires_at", "updated_at"),
    [
        ("missing", None, None, datetime(2026, 8, 27, 12, 1, tzinfo=UTC)),
        ("missing", datetime(2026, 8, 27, 12, 1, tzinfo=UTC), None, None),
        ("revoked", None, None, None),
        (
            "revoked",
            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
            None,
            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
        ),
        ("granted", None, None, datetime(2026, 8, 27, 12, 1, tzinfo=UTC)),
        ("granted", datetime(2026, 8, 27, 12, 1, tzinfo=UTC), None, None),
        (
            "granted",
            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
            None,
            datetime(2026, 8, 27, 12, 2, tzinfo=UTC),
        ),
        (
            "expired",
            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
            None,
            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
        ),
        (
            "not_yet_valid",
            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
            None,
            datetime(2026, 8, 27, 12, 2, tzinfo=UTC),
        ),
        ("authority_changed", None, None, None),
        (
            "authority_changed",
            None,
            datetime(2026, 8, 27, 13, 1, tzinfo=UTC),
            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
        ),
        (
            "authority_changed",
            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
            None,
            datetime(2026, 8, 27, 12, 2, tzinfo=UTC),
        ),
        (
            "granted",
            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
            datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
        ),
    ],
)
def test_consent_view_rejects_impossible_state_date_combinations(
    state: str,
    granted_at: datetime | None,
    expires_at: datetime | None,
    updated_at: datetime | None,
) -> None:
    profile_dtos = _profile_dtos()

    with pytest.raises(ValidationError):
        profile_dtos.ConsentView(
            purpose=profile_dtos.ConsentPurpose.FACE,
            state=state,
            display_text="Face recognition: Consent status.",
            granted_at=granted_at,
            expires_at=expires_at,
            updated_at=updated_at,
        )


def test_consent_list_rejects_duplicate_purposes() -> None:
    profile_dtos = _profile_dtos()
    consent = _base_consent(profile_dtos)

    with pytest.raises(ValidationError, match="duplicate consent purpose"):
        profile_dtos.ConsentListView(profile_id=_uuid(20), consents=(consent, consent))


def test_consent_projection_rejects_unsafe_fields_and_private_content() -> None:
    profile_dtos = _profile_dtos()
    decision_at = datetime(2026, 8, 27, 12, 1, tzinfo=UTC)
    valid = {
        "purpose": profile_dtos.ConsentPurpose.FACE,
        "state": "granted",
        "display_text": "Face recognition: Consent is current.",
        "granted_at": decision_at,
        "expires_at": None,
        "updated_at": decision_at,
    }

    for display_text in ("", "x" * 257, "line\nfeed", "delete\x7f", "bad\ud800"):
        with pytest.raises(ValidationError):
            profile_dtos.ConsentView(**{**valid, "display_text": display_text})
    for field_name in ("granted_at", "updated_at"):
        with pytest.raises(ValidationError):
            profile_dtos.ConsentView(**{**valid, field_name: datetime(2026, 8, 27, 12, 1)})
    for field_name, value in (("purpose", "unknown"), ("state", "unknown")):
        with pytest.raises(ValidationError):
            profile_dtos.ConsentView(**{**valid, field_name: value})
    with pytest.raises(ValidationError, match="receipt_hmac"):
        profile_dtos.ConsentView(**{**valid, "receipt_hmac": "private"})


@pytest.mark.parametrize("projection_only_state", ["not_yet_valid", "authority_changed"])
def test_mutation_receipt_rejects_projection_only_states(projection_only_state: str) -> None:
    profile_dtos = _profile_dtos()

    with pytest.raises(ValidationError, match="state"):
        profile_dtos.ConsentReceiptView(
            purpose=profile_dtos.ConsentPurpose.FACE,
            decision="granted",
            state=projection_only_state,
            display_text="Face recognition: Consent is current.",
            issued_at=datetime(2026, 8, 27, 12, 1, tzinfo=UTC),
            expires_at=None,
        )


def test_profile_create_uses_future_expansion_safe_creatable_class_literal() -> None:
    profile_dtos = _profile_dtos()
    creatable_schema = _json_schema_field(profile_dtos.ProfileCreateFields, "profile_class")
    creatable_values = _json_schema_enum_values(creatable_schema)
    domain_values = {profile_class.value for profile_class in profile_dtos.ProfileClass}
    assert creatable_values == {"adult", "k2", "n1"}
    assert creatable_values < domain_values
    assert {"owner", "guest", "child", "teen"}.isdisjoint(creatable_values)

    for allowed_profile_class in ("adult", "k2", "n1"):
        create = profile_dtos.ProfileCreateFields.model_validate_json(
            f'{{"profile_class":"{allowed_profile_class}","display_label":"Profile"}}'
        )
        assert create.profile_class.value == allowed_profile_class

    for rejected_profile_class in ("owner", "guest", "child", "teen"):
        with pytest.raises(ValidationError):
            profile_dtos.ProfileCreateFields.model_validate_json(
                f'{{"profile_class":"{rejected_profile_class}","display_label":"Profile"}}'
            )

    for stored_profile_class in (
        profile_dtos.ProfileClass.OWNER,
        profile_dtos.ProfileClass.ADULT,
        profile_dtos.ProfileClass.K2,
        profile_dtos.ProfileClass.N1,
    ):
        assert (
            profile_dtos.ProfileSummaryView(
                profile_id=_uuid(20),
                profile_class=stored_profile_class,
                display_label="Stored profile",
                active=True,
                consent_health="ok",
                updated_at=datetime(2026, 8, 27, 12, 0, tzinfo=UTC),
            ).profile_class
            is stored_profile_class
        )


def test_profile_consent_views_use_aware_times_and_omit_private_content() -> None:
    profile_dtos = _profile_dtos()
    issued_at = datetime(2026, 8, 27, 12, 0, tzinfo=UTC)
    view_models = (
        profile_dtos.ConsentListView,
        profile_dtos.ConsentReceiptView,
        profile_dtos.ConsentView,
        profile_dtos.OverviewView,
        profile_dtos.ProfileListView,
        profile_dtos.ProfileSummaryView,
        profile_dtos.ProfileView,
        profile_dtos.StatusEventView,
    )
    for model in view_models:
        assert PRIVATE_CONTENT_AND_EXISTENCE_FIELDS.isdisjoint(model.model_fields)

    profile_view = profile_dtos.ProfileView(
        profile_id=_uuid(20),
        profile_class=profile_dtos.ProfileClass.ADULT,
        display_label="Adult profile",
        active=True,
        consent_health="ok",
        created_at=issued_at,
        updated_at=issued_at + timedelta(seconds=1),
        revoked_at=None,
    )
    assert profile_view.profile_id == _uuid(20)

    with pytest.raises(ValidationError):
        profile_dtos.ProfileSummaryView(
            profile_id=_uuid(20),
            profile_class=profile_dtos.ProfileClass.ADULT,
            display_label="Adult profile",
            active=True,
            consent_health="ok",
            updated_at=datetime(2026, 8, 27, 12, 0),
        )
    with pytest.raises(ValidationError):
        profile_dtos.StatusEventView(
            event_id=_uuid(30),
            sequence=1,
            kind="profile_updated",
            occurred_at=datetime(2026, 8, 27, 12, 0),
            profile_id=_uuid(20),
            profile_class=profile_dtos.ProfileClass.ADULT,
            summary="Profile status changed.",
        )
