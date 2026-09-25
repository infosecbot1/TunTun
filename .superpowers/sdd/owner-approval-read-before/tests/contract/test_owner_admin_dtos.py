from __future__ import annotations

import copy
import hashlib
import importlib
import inspect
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

PRIVATE_APPROVAL_AND_MEMORY_FIELDS = frozenset(
    {
        "audience",
        "body",
        "ciphertext_size",
        "commitment",
        "commitment_key_id",
        "content_commitment",
        "current_consent_receipt_ids",
        "disclosure_version",
        "encrypted_display_label",
        "encrypted_persona_traits",
        "memory_body",
        "memory_id",
        "private_provenance",
        "proposal_claim",
        "proposal_id",
        "receipt_hmac",
        "source_text",
        "subject_id",
        "title",
    }
)

PROVIDER_RESPONSE_ONLY_FIELDS = frozenset(
    {
        "configured_model",
        "dashboard_sha256",
        "evidence_state",
        "fx_source_sha256",
        "fx_version",
        "hard_limit",
        "model",
        "price_source_sha256",
        "pricing",
        "pricing_state",
        "pricing_version",
        "project_identity_state",
        "review",
        "review_state",
        "source_sha256",
        "threshold_micros_usd",
    }
)

TARGET_OWNER_ADMIN_ROWS = (
    ("GET", "/api/v1/overview", "Empty", "OverviewView"),
    ("GET", "/api/v1/status/events", "Empty", "text/event-stream StatusEventView"),
    ("GET", "/api/v1/capabilities", "Empty", "OwnerConsoleCapabilitiesView"),
    ("GET", "/api/v1/search", "OwnerSearchFilter", "OwnerSearchView"),
    ("GET", "/api/v1/approvals", "ApprovalFilter", "ApprovalListView"),
    (
        "POST",
        "/api/v1/approvals/{approval_id}/approve",
        "ApprovalDecisionRequest",
        "ApprovalView",
    ),
    (
        "POST",
        "/api/v1/approvals/{approval_id}/edit-approve",
        "ApprovalEditDecisionRequest",
        "ApprovalView",
    ),
    (
        "POST",
        "/api/v1/approvals/{approval_id}/reject",
        "ApprovalDecisionRequest",
        "ApprovalView",
    ),
    ("GET", "/api/v1/providers", "Empty", "OwnerProviderListView"),
    ("PATCH", "/api/v1/providers/{provider}", "ProviderPatchRequest", "ProviderView"),
    (
        "POST",
        "/api/v1/providers/{provider}/review",
        "ProviderReviewRequest",
        "ProviderReviewView",
    ),
    ("GET", "/api/v1/budget", "Empty", "OwnerBudgetView"),
    ("PATCH", "/api/v1/budget", "BudgetPatchRequest", "BudgetView"),
)


def _module(name: str) -> ModuleType:
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as error:
        raise AssertionError(f"missing public owner API contract module {name}") from error


def test_legacy_provider_and_budget_mutation_response_schemas_are_frozen() -> None:
    admin_dtos = _admin_dtos()
    expected_hashes = {
        "ProviderView": "705640ac9aa2f3c11a512ff9c388ccf6f175a2d676318941de04f5caa433410a",
        "ProviderReviewView": "95c3a5549d7c93e546bc0c19d14809160d2bd01027b5a7d67949ee883f9aedc5",
        "BudgetView": "b7926b049ff7360a43b672d64d5e41313bcb4f2a9ddaa9e71b9b2c917426b6fa",
    }

    actual_hashes = {}
    for name in expected_hashes:
        schema = getattr(admin_dtos, name).model_json_schema()
        canonical = json.dumps(schema, sort_keys=True, separators=(",", ":")).encode()
        actual_hashes[name] = hashlib.sha256(canonical).hexdigest()

    assert actual_hashes == expected_hashes


def _admin_dtos() -> ModuleType:
    return _module("tuntun_core.api.owner_admin_dtos")


def _route_rows() -> tuple[tuple[str, str, str, str], ...]:
    route_contract = _module("tuntun_core.api.route_contract")
    return tuple(
        (route.method, route.path, route.request, route.response)
        for route in route_contract.OWNER_API_V1_ROUTES
    )


def _uuid(value: int) -> UUID:
    return UUID(int=value)


def _now() -> datetime:
    return datetime(2026, 8, 27, 12, 0, tzinfo=UTC)


def _digest(character: str) -> str:
    return character * 64


def _valid_mutation_payloads(admin_dtos: ModuleType) -> dict[type[Any], dict[str, object]]:
    return {
        admin_dtos.ApprovalDecisionRequest: {
            "idempotency_key": _uuid(1),
            "step_up_grant_id": None,
            "desired_decision": {"confirmed": True},
        },
        admin_dtos.ApprovalEditDecisionRequest: {
            "idempotency_key": _uuid(2),
            "step_up_grant_id": _uuid(3),
            "desired_edit": {
                "confirmed": True,
                "replacement_summary": "Use the owner-visible safe summary.",
            },
        },
        admin_dtos.ProviderPatchRequest: {
            "idempotency_key": _uuid(4),
            "step_up_grant_id": None,
            "desired_provider": {"enabled": False},
        },
        admin_dtos.ProviderReviewRequest: {
            "idempotency_key": _uuid(5),
            "step_up_grant_id": _uuid(6),
            "desired_review": {
                "accept_current_evidence": True,
                "acknowledge_non_zdr_processing": True,
                "acknowledge_provider_limit_is_defense_in_depth": True,
            },
        },
        admin_dtos.BudgetPatchRequest: {
            "idempotency_key": _uuid(7),
            "step_up_grant_id": None,
            "hard_limit_micros_sgd": 150_000_000,
        },
    }


def _valid_provider_view(admin_dtos: ModuleType) -> Any:
    now = _now()
    review = admin_dtos.ProviderReviewStatusView(
        state="current",
        accepted=True,
        reviewed_at=now,
        expires_at=now + timedelta(days=90),
        source_sha256=_digest("a"),
        dashboard_sha256=_digest("b"),
    )
    pricing = admin_dtos.ProviderPricingStatusView(
        state="current",
        pricing_version="openai-2026-08-27",
        fx_version="bootstrap-safety-factor-2026-08-27",
        effective_at=now,
        expires_at=now + timedelta(days=30),
        price_source_sha256=_digest("c"),
        fx_source_sha256=_digest("d"),
    )
    hard_limit = admin_dtos.ProviderHardLimitView(
        threshold_micros_usd=100_000_000,
        currency="USD",
        interval="provider_month",
        enforcement_status="enforcing",
        runtime_credential_kind="project_service_account",
        runtime_admin_key_present=False,
        project_identity_state="bound",
    )
    route = admin_dtos.ProviderRouteView(
        purpose="cloud_stt",
        category="stt",
        configured_model="gpt-transcribe",
        availability="enabled",
        review_state="current",
        pricing_state="current",
    )
    return admin_dtos.ProviderView(
        provider=admin_dtos.ProviderName.OPENAI,
        enabled=True,
        availability="enabled",
        review=review,
        pricing=pricing,
        hard_limit=hard_limit,
        routes=(route,),
        updated_at=now + timedelta(seconds=1),
    )


def test_owner_admin_slice_route_rows_are_exact_from_task26_table() -> None:
    rows = _route_rows()
    target_keys = {(method, path) for method, path, _, _ in TARGET_OWNER_ADMIN_ROWS}
    actual = tuple(row for row in rows if (row[0], row[1]) in target_keys)

    assert actual == TARGET_OWNER_ADMIN_ROWS
    assert len(actual) == len(set(actual)) == len(TARGET_OWNER_ADMIN_ROWS)


def test_owner_admin_dtos_cover_exact_route_contract_names_without_duplicates() -> None:
    admin_dtos = _admin_dtos()
    expected_names = (
        "OverviewView",
        "StatusEventView",
        "OwnerConsoleCapabilitiesView",
        "OwnerSearchFilter",
        "OwnerSearchView",
        "ApprovalFilter",
        "ApprovalListView",
        "ApprovalDecisionRequest",
        "ApprovalView",
        "ApprovalEditDecisionRequest",
        "ProviderListView",
        "ProviderPatchRequest",
        "ProviderView",
        "ProviderReviewRequest",
        "ProviderReviewView",
        "BudgetView",
        "BudgetPatchRequest",
    )
    route_names = {
        row[2].removeprefix("text/event-stream ")
        for row in TARGET_OWNER_ADMIN_ROWS
        if row[2] != "Empty"
    } | {
        row[3].removeprefix("text/event-stream ")
        for row in TARGET_OWNER_ADMIN_ROWS
        if row[3] not in {"204", "Empty"}
    }

    assert route_names == (set(expected_names) - {"ProviderListView"}) | {
        "OwnerProviderListView",
        "OwnerBudgetView",
    }
    assert set(expected_names) <= set(admin_dtos.__all__)
    for name in expected_names:
        assert hasattr(admin_dtos, name)

    routed_models = admin_dtos.OWNER_ADMIN_ROUTE_DTO_MODELS
    assert type(routed_models) is tuple
    assert tuple(model.__name__ for model in routed_models) == expected_names
    assert len(routed_models) == len(set(routed_models)) == len(expected_names)
    assert {getattr(admin_dtos, name) for name in expected_names} == set(routed_models)

    assert admin_dtos.OverviewView.__module__.endswith(".profile_consent_dtos")
    assert admin_dtos.StatusEventView.__module__.endswith(".profile_consent_dtos")
    assert admin_dtos.BudgetPatchRequest.__module__.endswith(".dtos")
    assert (
        admin_dtos.OverviewView,
        admin_dtos.StatusEventView,
        admin_dtos.BudgetPatchRequest,
    ) == admin_dtos.OWNER_ADMIN_SHARED_ROUTE_DTO_MODELS


def test_owner_admin_capabilities_and_search_contracts_are_bound_to_routes() -> None:
    admin_dtos = _admin_dtos()
    rows = _route_rows()
    assert (
        "GET",
        "/api/v1/capabilities",
        "Empty",
        "OwnerConsoleCapabilitiesView",
    ) in rows
    assert ("GET", "/api/v1/search", "OwnerSearchFilter", "OwnerSearchView") in rows

    capabilities = admin_dtos.OwnerConsoleCapabilitiesView(
        access_mode="loopback",
        read_paths=(
            "/api/v1/capabilities",
            "/api/v1/overview",
            "/api/v1/search",
        ),
        mutation_paths=(),
        event_stream_paths=(),
        lan_https_available=False,
        owner_search_available=True,
        feature_manifest_available=False,
        generated_at=_now(),
    )
    assert capabilities.mutation_paths == ()
    assert capabilities.event_stream_paths == ()
    assert capabilities.owner_search_available is True

    search = admin_dtos.OwnerSearchView(
        query="Adult",
        results=(
            {
                "result_id": "owner_record:profile:adult",
                "kind": "owner_record",
                "label": "Adult profile",
                "target_route": "people-identity",
                "description": "Profile record",
            },
            {
                "result_id": "device:camera:front",
                "kind": "device",
                "label": "Front camera",
                "target_route": "privacy-access",
                "description": "Recorder status",
            },
        ),
        truncated=False,
    )
    assert tuple(result.kind for result in search.results) == ("owner_record", "device")

    with pytest.raises(ValidationError):
        admin_dtos.OwnerSearchFilter(query="x" * 65, limit=8)


def test_owner_admin_public_dtos_are_strict_frozen_extra_forbid() -> None:
    admin_dtos = _admin_dtos()
    models = admin_dtos.OWNER_ADMIN_OWNER_DTO_MODELS

    assert type(models) is tuple
    assert models == (
        admin_dtos.OWNER_ADMIN_ROUTE_DTO_MODELS + admin_dtos.OWNER_ADMIN_SUPPORTING_DTO_MODELS
    )
    assert len(models) == len(set(models))

    for model in models:
        assert issubclass(model, admin_dtos.OwnerApiModel)
        assert model.model_config.get("strict") is True
        assert model.model_config.get("extra") == "forbid"
        assert model.model_config.get("frozen") is True

    provider = _valid_provider_view(admin_dtos)
    with pytest.raises(ValidationError):
        provider.enabled = False
    with pytest.raises(ValidationError, match="unexpected"):
        admin_dtos.ProviderPatchRequest.model_validate(
            {
                "idempotency_key": _uuid(8),
                "step_up_grant_id": None,
                "desired_provider": {"enabled": False},
                "unexpected": True,
            }
        )


def test_owner_admin_mutations_require_idempotency_nullable_grant_and_desired_values() -> None:
    admin_dtos = _admin_dtos()
    models = admin_dtos.OWNER_ADMIN_DOMAIN_MUTATION_REQUEST_MODELS

    assert type(models) is tuple
    assert models == (
        admin_dtos.ApprovalDecisionRequest,
        admin_dtos.ApprovalEditDecisionRequest,
        admin_dtos.ProviderPatchRequest,
        admin_dtos.ProviderReviewRequest,
        admin_dtos.BudgetPatchRequest,
    )

    for model, payload in _valid_mutation_payloads(admin_dtos).items():
        assert model in models
        assert issubclass(model, admin_dtos.BoundMutationRequest)
        assert {"idempotency_key", "step_up_grant_id"} <= set(model.model_fields)
        assert model.model_fields["idempotency_key"].is_required()
        assert model.model_fields["step_up_grant_id"].is_required()
        assert SERVER_OWNED_AUTHORITY_FIELDS.isdisjoint(model.model_fields)
        assert model.model_validate(payload).idempotency_key == payload["idempotency_key"]

        missing_grant = dict(payload)
        missing_grant.pop("step_up_grant_id")
        with pytest.raises(ValidationError, match="step_up_grant_id"):
            model.model_validate(missing_grant)

    assert tuple(admin_dtos.ApprovalDecisionRequest.model_fields) == (
        "idempotency_key",
        "step_up_grant_id",
        "desired_decision",
    )
    assert tuple(admin_dtos.ApprovalEditDecisionRequest.model_fields) == (
        "idempotency_key",
        "step_up_grant_id",
        "desired_edit",
    )
    assert tuple(admin_dtos.ProviderPatchRequest.model_fields) == (
        "idempotency_key",
        "step_up_grant_id",
        "desired_provider",
    )
    assert tuple(admin_dtos.ProviderReviewRequest.model_fields) == (
        "idempotency_key",
        "step_up_grant_id",
        "desired_review",
    )
    assert tuple(admin_dtos.BudgetPatchRequest.model_fields) == (
        "idempotency_key",
        "step_up_grant_id",
        "hard_limit_micros_sgd",
    )


def test_owner_admin_mutations_recursively_reject_authority_and_response_state() -> None:
    admin_dtos = _admin_dtos()
    valid_payloads = _valid_mutation_payloads(admin_dtos)
    nested_payload_fields = {
        admin_dtos.ApprovalDecisionRequest: "desired_decision",
        admin_dtos.ApprovalEditDecisionRequest: "desired_edit",
        admin_dtos.ProviderPatchRequest: "desired_provider",
        admin_dtos.ProviderReviewRequest: "desired_review",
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
        forbidden_nested = SERVER_OWNED_AUTHORITY_FIELDS | PROVIDER_RESPONSE_ONLY_FIELDS
        for forbidden_field in forbidden_nested:
            nested_payload = copy.deepcopy(payload)
            desired_value = nested_payload[nested_field]
            assert isinstance(desired_value, dict)
            desired_value[forbidden_field] = "server-controlled"
            with pytest.raises(ValidationError):
                model.model_validate(nested_payload)


def test_approval_views_are_opaque_bounded_and_non_oracular() -> None:
    admin_dtos = _admin_dtos()
    now = _now()
    approval = admin_dtos.ApprovalView(
        approval_id="appr_abcdefghijklmnop",
        kind="memory",
        state="pending",
        risk="high",
        sensitivity="moderate",
        summary="Memory proposal awaiting owner review.",
        created_at=now,
        reviewed_at=None,
        expires_at=now + timedelta(minutes=15),
        storage_impact="low",
        count_impact="single",
        consent_health="ok",
        requires_step_up=True,
        updated_at=now + timedelta(seconds=1),
    )
    listed = admin_dtos.ApprovalListView(items=(approval,), next_cursor="A" * 16)

    assert listed.items[0].approval_id == "appr_abcdefghijklmnop"
    assert not PRIVATE_APPROVAL_AND_MEMORY_FIELDS.intersection(admin_dtos.ApprovalView.model_fields)
    assert not PRIVATE_APPROVAL_AND_MEMORY_FIELDS.intersection(
        admin_dtos.ApprovalSummaryView.model_fields
    )
    assert "body" not in str(listed.model_dump())
    assert {"storage_impact_count", "storage_impact_bytes"}.isdisjoint(
        admin_dtos.ApprovalSummaryView.model_fields
    )

    with pytest.raises(ValidationError, match="approval_id"):
        admin_dtos.ApprovalView.model_validate(
            approval.model_dump() | {"approval_id": str(_uuid(99))}
        )
    with pytest.raises(ValidationError, match="summary"):
        admin_dtos.ApprovalView.model_validate(
            approval.model_dump() | {"summary": "unsafe\nsummary"}
        )
    with pytest.raises(ValidationError, match="pending"):
        admin_dtos.ApprovalView.model_validate(
            approval.model_dump() | {"reviewed_at": now + timedelta(seconds=1)}
        )
    with pytest.raises(ValidationError, match="reviewed_at"):
        admin_dtos.ApprovalView.model_validate(
            approval.model_dump() | {"state": "approved", "reviewed_at": None}
        )
    with pytest.raises(ValidationError, match="created_at"):
        admin_dtos.ApprovalView.model_validate(
            approval.model_dump()
            | {
                "state": "approved",
                "reviewed_at": now - timedelta(seconds=1),
            }
        )
    with pytest.raises(ValidationError, match="approval expiry"):
        admin_dtos.ApprovalView.model_validate(
            approval.model_dump()
            | {
                "state": "approved",
                "reviewed_at": now + timedelta(minutes=16),
            }
        )
    with pytest.raises(ValidationError, match="cursor"):
        admin_dtos.ApprovalFilter(cursor="unsafe\ncursor")


def test_provider_views_are_response_only_drift_safe_and_timestamp_consistent() -> None:
    admin_dtos = _admin_dtos()
    now = _now()
    provider = _valid_provider_view(admin_dtos)

    assert provider.provider is admin_dtos.ProviderName.OPENAI
    assert not PROVIDER_RESPONSE_ONLY_FIELDS.intersection(
        admin_dtos.ProviderPatchRequest.model_fields
    )
    assert not PROVIDER_RESPONSE_ONLY_FIELDS.intersection(
        admin_dtos.ProviderReviewRequest.model_fields
    )
    assert admin_dtos.ProviderListView(providers=(provider,)).providers == (provider,)

    future_review = admin_dtos.ProviderReviewStatusView(
        state="current",
        accepted=True,
        reviewed_at=datetime(2099, 1, 1, tzinfo=UTC),
        expires_at=datetime(2099, 3, 1, tzinfo=UTC),
        source_sha256=_digest("a"),
        dashboard_sha256=_digest("b"),
    )
    assert future_review.state == "current"

    with pytest.raises(ValidationError, match="90 days"):
        admin_dtos.ProviderReviewStatusView(
            state="current",
            accepted=True,
            reviewed_at=now,
            expires_at=now + timedelta(days=90, seconds=1),
            source_sha256=_digest("a"),
            dashboard_sha256=_digest("b"),
        )
    with pytest.raises(ValidationError, match="digest"):
        admin_dtos.ProviderReviewStatusView(
            state="current",
            accepted=True,
            reviewed_at=now,
            expires_at=now + timedelta(days=1),
            source_sha256="0" * 64,
            dashboard_sha256=_digest("b"),
        )
    with pytest.raises(ValidationError, match="digest"):
        admin_dtos.ProviderPricingStatusView(
            state="current",
            pricing_version="openai-2026-08-27",
            fx_version="bootstrap-safety-factor-2026-08-27",
            effective_at=now,
            expires_at=now + timedelta(days=1),
            price_source_sha256=_digest("c"),
            fx_source_sha256="0" * 64,
        )
    with pytest.raises(ValidationError, match="reviewed_at"):
        admin_dtos.ProviderReviewStatusView(
            state="current",
            accepted=True,
            reviewed_at=None,
            expires_at=now + timedelta(days=1),
            source_sha256=_digest("a"),
            dashboard_sha256=_digest("b"),
        )
    with pytest.raises(ValidationError, match="effective_at"):
        admin_dtos.ProviderPricingStatusView(
            state="current",
            pricing_version="openai-2026-08-27",
            fx_version="bootstrap-safety-factor-2026-08-27",
            effective_at=now + timedelta(days=1),
            expires_at=now,
            price_source_sha256=_digest("c"),
            fx_source_sha256=_digest("d"),
        )
    with pytest.raises(ValidationError, match="provider gate"):
        stale = provider.model_copy(
            update={
                "review": admin_dtos.ProviderReviewStatusView(
                    state="stale",
                    accepted=False,
                    reviewed_at=now,
                    expires_at=now + timedelta(days=1),
                    source_sha256=_digest("a"),
                    dashboard_sha256=_digest("b"),
                )
            }
        )
        admin_dtos.ProviderView.model_validate(stale.model_dump())
    with pytest.raises(ValidationError, match="purpose/category"):
        admin_dtos.ProviderRouteView(
            purpose="cloud_stt",
            category="llm",
            configured_model="gpt-transcribe",
            availability="enabled",
            review_state="current",
            pricing_state="current",
        )


def test_provider_review_and_pricing_reject_partial_evidence_groups() -> None:
    admin_dtos = _admin_dtos()
    now = _now()

    partial_review_groups = (
        {
            "state": "stale",
            "accepted": False,
            "source_sha256": _digest("a"),
        },
        {
            "state": "drifted",
            "accepted": False,
            "expires_at": now + timedelta(days=1),
        },
        {
            "state": "rejected",
            "accepted": False,
            "dashboard_sha256": _digest("b"),
        },
    )
    for payload in partial_review_groups:
        with pytest.raises(ValidationError, match="provider review evidence"):
            admin_dtos.ProviderReviewStatusView(**payload)

    partial_pricing_groups = (
        {
            "state": "stale",
            "fx_version": "bootstrap-safety-factor-2026-08-27",
        },
        {
            "state": "drifted",
            "price_source_sha256": _digest("c"),
        },
    )
    for pricing_payload in partial_pricing_groups:
        with pytest.raises(ValidationError, match="provider pricing evidence"):
            admin_dtos.ProviderPricingStatusView(**pricing_payload)


def test_provider_views_reject_ambiguous_or_parent_inconsistent_route_sets() -> None:
    admin_dtos = _admin_dtos()
    provider = _valid_provider_view(admin_dtos)
    route = provider.routes[0]

    with pytest.raises(ValidationError, match="duplicate provider route purpose"):
        admin_dtos.ProviderView.model_validate(
            provider.model_dump() | {"routes": (route.model_dump(), route.model_dump())}
        )

    with pytest.raises(ValidationError, match="disabled provider cannot expose enabled routes"):
        admin_dtos.ProviderView.model_validate(
            provider.model_dump()
            | {
                "enabled": False,
                "availability": "disabled",
            }
        )

    with pytest.raises(ValidationError, match="enabled provider requires an enabled route"):
        admin_dtos.ProviderView.model_validate(provider.model_dump() | {"routes": ()})

    with pytest.raises(ValidationError, match="duplicate provider"):
        admin_dtos.ProviderListView(providers=(provider, provider))

    disabled_route = route.model_copy(update={"availability": "disabled"})
    with pytest.raises(ValidationError, match="OpenAI hard limit evidence"):
        admin_dtos.ProviderView.model_validate(
            provider.model_dump()
            | {
                "enabled": False,
                "availability": "disabled",
                "hard_limit": None,
                "routes": (disabled_route.model_dump(),),
            }
        )

    wrong_disabled_openai_model = route.model_copy(
        update={"availability": "disabled", "configured_model": "qwen3.7-plus"}
    )
    with pytest.raises(ValidationError, match="frozen OpenAI route matrix"):
        admin_dtos.ProviderView.model_validate(
            provider.model_dump()
            | {
                "enabled": False,
                "availability": "disabled",
                "routes": (wrong_disabled_openai_model.model_dump(),),
            }
        )

    qwen_disabled_route = route.model_copy(update={"availability": "disabled"})
    with pytest.raises(ValidationError, match="Qwen route is not commissioned"):
        admin_dtos.ProviderView.model_validate(
            provider.model_dump()
            | {
                "provider": admin_dtos.ProviderName.QWEN,
                "enabled": False,
                "availability": "disabled",
                "hard_limit": None,
                "routes": (qwen_disabled_route.model_dump(),),
            }
        )

    with pytest.raises(ValidationError, match="non-OpenAI provider"):
        admin_dtos.ProviderView.model_validate(
            provider.model_dump()
            | {
                "provider": admin_dtos.ProviderName.QWEN,
                "hard_limit": provider.hard_limit.model_dump(),
            }
        )

    review_view = admin_dtos.ProviderReviewView(
        provider=admin_dtos.ProviderName.OPENAI,
        review=provider.review,
        hard_limit=provider.hard_limit,
        updated_at=provider.updated_at,
    )
    with pytest.raises(ValidationError, match="non-OpenAI provider"):
        admin_dtos.ProviderReviewView.model_validate(
            review_view.model_dump() | {"provider": admin_dtos.ProviderName.QWEN}
        )

    wrong_openai_model = route.model_copy(update={"configured_model": "gpt-5.6-sol"})
    with pytest.raises(ValidationError, match="frozen OpenAI route matrix"):
        admin_dtos.ProviderView.model_validate(
            provider.model_dump() | {"routes": (wrong_openai_model.model_dump(),)}
        )

    with pytest.raises(ValidationError, match="Qwen route is not commissioned"):
        admin_dtos.ProviderView.model_validate(
            provider.model_dump()
            | {
                "provider": admin_dtos.ProviderName.QWEN,
                "hard_limit": None,
            }
        )


def test_budget_uses_exact_integer_micro_sgd_policy_bounds_without_coercion() -> None:
    admin_dtos = _admin_dtos()
    now = _now()

    budget = admin_dtos.BudgetView(
        generated_at=now + timedelta(seconds=2),
        month_key="2026-08",
        timezone="Asia/Singapore",
        soft_limit_micros_sgd=100_000_000,
        hard_limit_micros_sgd=150_000_000,
        spent_micros_sgd=90_000_000,
        reserved_micros_sgd=10_000_000,
        projected_micros_sgd=150_000_000,
        state="soft_warning",
        provider_review_state="current",
        pricing_state="current",
        updated_at=now,
    )
    assert budget.projected_micros_sgd == 150_000_000

    at_soft_limit = admin_dtos.BudgetView.model_validate(
        budget.model_dump()
        | {
            "spent_micros_sgd": 90_000_000,
            "reserved_micros_sgd": 10_000_000,
            "projected_micros_sgd": 100_000_000,
            "state": "ok",
        }
    )
    assert at_soft_limit.state == "ok"

    rejected_review = admin_dtos.BudgetView.model_validate(
        budget.model_dump()
        | {
            "provider_review_state": "rejected",
            "state": "unavailable",
        }
    )
    assert rejected_review.provider_review_state == "rejected"

    for gate_update in (
        {"provider_review_state": "rejected"},
        {"pricing_state": "missing"},
    ):
        with pytest.raises(ValidationError, match="non-current provider gates"):
            admin_dtos.BudgetView.model_validate(budget.model_dump() | gate_update)

    for accepted_hard_limit in (100_000_000, 150_000_000):
        assert (
            admin_dtos.BudgetPatchRequest(
                idempotency_key=_uuid(10),
                step_up_grant_id=None,
                hard_limit_micros_sgd=accepted_hard_limit,
            ).hard_limit_micros_sgd
            == accepted_hard_limit
        )

    for rejected_hard_limit in (99_999_999, 150_000_001, "150000000", 150_000_000.0):
        with pytest.raises(ValidationError, match="hard_limit_micros_sgd"):
            admin_dtos.BudgetPatchRequest(
                idempotency_key=_uuid(11),
                step_up_grant_id=None,
                hard_limit_micros_sgd=rejected_hard_limit,
            )

    with pytest.raises(ValidationError, match="soft_limit_micros_sgd"):
        admin_dtos.BudgetView.model_validate(
            budget.model_dump() | {"soft_limit_micros_sgd": 99_999_999}
        )
    with pytest.raises(ValidationError, match="projected_micros_sgd"):
        admin_dtos.BudgetView.model_validate(
            budget.model_dump() | {"projected_micros_sgd": 99_999_999}
        )
    with pytest.raises(ValidationError, match="soft_warning"):
        admin_dtos.BudgetView.model_validate(
            budget.model_dump() | {"state": "ok", "projected_micros_sgd": 100_000_001}
        )
    with pytest.raises(ValidationError, match="soft_warning"):
        admin_dtos.BudgetView.model_validate(
            budget.model_dump()
            | {
                "spent_micros_sgd": 90_000_000,
                "reserved_micros_sgd": 10_000_000,
                "projected_micros_sgd": 100_000_000,
                "state": "soft_warning",
            }
        )
    with pytest.raises(ValidationError, match="hard_stopped"):
        admin_dtos.BudgetView.model_validate(
            budget.model_dump() | {"state": "hard_stopped", "projected_micros_sgd": 150_000_000}
        )
    with pytest.raises(ValidationError, match="updated_at"):
        admin_dtos.BudgetView.model_validate(
            budget.model_dump() | {"updated_at": now + timedelta(seconds=3)}
        )

    hard_limit_schema = admin_dtos.BudgetPatchRequest.model_json_schema()["properties"][
        "hard_limit_micros_sgd"
    ]
    assert hard_limit_schema["type"] == "integer"
    assert hard_limit_schema["minimum"] == 100_000_000
    assert hard_limit_schema["maximum"] == 150_000_000


def test_status_event_accepts_owner_admin_kinds_and_control_safe_summaries() -> None:
    admin_dtos = _admin_dtos()
    now = _now()

    event = admin_dtos.StatusEventView(
        event_id=_uuid(20),
        sequence=1,
        kind="provider_review_changed",
        occurred_at=now,
        profile_id=None,
        profile_class=None,
        summary="OpenAI review changed.",
    )
    assert event.kind == "provider_review_changed"

    with pytest.raises(ValidationError, match="summary"):
        admin_dtos.StatusEventView(
            event_id=_uuid(21),
            sequence=2,
            kind="budget_changed",
            occurred_at=now,
            profile_id=None,
            profile_class=None,
            summary="Budget\nchanged",
        )


def test_owner_admin_dtos_keep_dependency_direction_contract_only() -> None:
    source = inspect.getsource(_admin_dtos())
    assert "tuntun_core.services" not in source
    assert "tuntun_core.adapters" not in source
    assert "sqlcipher" not in source.lower()
