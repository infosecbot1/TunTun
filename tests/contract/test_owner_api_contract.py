from __future__ import annotations

import importlib
from datetime import UTC, datetime, timedelta
from types import ModuleType
from uuid import UUID

import pytest
from pydantic import ValidationError
from tuntun_contracts.base import ContractModel

EXPECTED_OWNER_API_V1_ROUTES: tuple[tuple[str, str, str, str], ...] = (
    (
        "POST",
        "/api/v1/auth/login/passkey/options",
        "PasskeyOptionsRequest",
        "PasskeyOptionsView",
    ),
    (
        "POST",
        "/api/v1/auth/login/passkey/verify",
        "PasskeyAssertionRequest",
        "LoopbackOrLanSessionView",
    ),
    (
        "POST",
        "/api/v1/auth/step-up/confirmation",
        "PreparedMutationConfirmationRequest",
        "StepUpGrantView",
    ),
    ("POST", "/api/v1/auth/step-up/pin", "PinChallengeRequest", "StepUpGrantView"),
    (
        "POST",
        "/api/v1/auth/step-up/passkey/options",
        "BoundActionRequest",
        "PasskeyOptionsView",
    ),
    (
        "POST",
        "/api/v1/auth/step-up/passkey/verify",
        "BoundPasskeyAssertionRequest",
        "StepUpGrantView",
    ),
    ("POST", "/api/v1/auth/logout", "Empty", "204"),
    ("GET", "/api/v1/credentials/passkeys", "Empty", "PasskeyListView"),
    (
        "POST",
        "/api/v1/credentials/passkeys/registration/options",
        "PasskeyRegistrationOptionsRequest",
        "PasskeyOptionsView",
    ),
    (
        "POST",
        "/api/v1/credentials/passkeys/registration/verify",
        "PasskeyRegistrationRequest",
        "PasskeyView",
    ),
    (
        "DELETE",
        "/api/v1/credentials/passkeys/{credential_id}",
        "BoundMutationRequest",
        "204",
    ),
    ("PUT", "/api/v1/credentials/pin", "PinSetRequest", "CredentialStatusView"),
    (
        "POST",
        "/api/v1/credentials/recovery-codes",
        "BoundMutationRequest",
        "OneTimeRecoveryCodesView",
    ),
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
    ("GET", "/api/v1/providers", "Empty", "ProviderListView"),
    ("PATCH", "/api/v1/providers/{provider}", "ProviderPatchRequest", "ProviderView"),
    (
        "POST",
        "/api/v1/providers/{provider}/review",
        "ProviderReviewRequest",
        "ProviderReviewView",
    ),
    ("GET", "/api/v1/budget", "Empty", "BudgetView"),
    ("PATCH", "/api/v1/budget", "BudgetPatchRequest", "BudgetView"),
    ("GET", "/api/v1/reachy", "Empty", "ReachyView"),
    (
        "POST",
        "/api/v1/reachy/gestures/{gesture}/test",
        "GestureTestRequest",
        "AcceptedOperationView",
    ),
    ("GET", "/api/v1/offline", "Empty", "OfflineCapabilityView"),
    (
        "POST",
        "/api/v1/offline/prompts/test",
        "OfflinePromptTestRequest",
        "AcceptedOperationView",
    ),
    ("GET", "/api/v1/privacy", "Empty", "PrivacyView"),
    ("POST", "/api/v1/privacy/activate", "PrivacyActivateRequest", "PrivacyView"),
    ("POST", "/api/v1/privacy/deactivate", "PrivacyDeactivateRequest", "PrivacyView"),
    ("GET", "/api/v1/access", "Empty", "AccessConfigView"),
    ("PATCH", "/api/v1/access", "AccessConfigPatchRequest", "AccessConfigView"),
    ("GET", "/api/v1/audit", "AuditFilter", "AuditListView"),
    ("POST", "/api/v1/audit/verify", "AuditVerifyRequest", "AuditVerificationView"),
    ("POST", "/api/v1/audit/exports", "AuditExportRequest", "OneTimeDownloadView"),
    ("GET", "/api/v1/backups", "Empty", "BackupListView"),
    ("POST", "/api/v1/backups", "BackupCreateRequest", "BackupView"),
    (
        "POST",
        "/api/v1/backups/{backup_id}/verify",
        "BackupVerifyRequest",
        "BackupVerificationView",
    ),
    (
        "POST",
        "/api/v1/backups/{backup_id}/restore",
        "BackupRestoreRequest",
        "AcceptedOperationView",
    ),
    (
        "GET",
        "/api/v1/downloads/{one_time_token}",
        "Empty",
        "bounded no-store attachment stream",
    ),
)

FORBIDDEN_CLIENT_AUTHORITY_FIELDS = frozenset(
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


def _import_contract_module(module_name: str) -> ModuleType:
    try:
        return importlib.import_module(module_name)
    except ModuleNotFoundError as error:
        raise AssertionError(f"missing public owner API contract module {module_name}") from error


def _route_contract_module() -> ModuleType:
    return _import_contract_module("tuntun_core.api.route_contract")


def _dtos_module() -> ModuleType:
    return _import_contract_module("tuntun_core.api.dtos")


def _route_rows() -> tuple[tuple[str, str, str, str], ...]:
    route_contract = _route_contract_module()
    routes = route_contract.OWNER_API_V1_ROUTES
    assert type(routes) is tuple
    return tuple((route.method, route.path, route.request, route.response) for route in routes)


def test_owner_api_v1_route_contract_matches_task26_table_exactly() -> None:
    actual = _route_rows()
    assert len(EXPECTED_OWNER_API_V1_ROUTES) == 59
    assert actual == EXPECTED_OWNER_API_V1_ROUTES
    assert len(actual) == len(set(actual)) == 59
    assert all(method == method.upper() for method, _, _, _ in actual)
    assert all(path.startswith("/api/v1/") for _, path, _, _ in actual)


def test_owner_api_route_contract_forbids_passive_identity_candidate_surfaces() -> None:
    route_text = "\n".join(path.lower() for _, path, _, _ in _route_rows())
    for forbidden in ("identity/candidates", "identity-candidate", "reencounter", "re-encounter"):
        assert forbidden not in route_text


def test_owner_api_route_instances_are_strict_frozen_api_v1_contract_models() -> None:
    route_contract = _route_contract_module()
    assert issubclass(route_contract.OwnerApiRoute, ContractModel)
    assert route_contract.OwnerApiRoute.model_config.get("strict") is True
    assert route_contract.OwnerApiRoute.model_config.get("extra") == "forbid"
    assert route_contract.OwnerApiRoute.model_config.get("frozen") is True

    route = route_contract.OwnerApiRoute(
        method="GET",
        path="/api/v1/overview",
        request="Empty",
        response="OverviewView",
    )
    with pytest.raises(ValidationError):
        route_contract.OwnerApiRoute(
            method="get",
            path="/api/v1/overview",
            request="Empty",
            response="OverviewView",
        )
    with pytest.raises(ValidationError):
        route_contract.OwnerApiRoute(
            method="GET",
            path="/overview",
            request="Empty",
            response="OverviewView",
        )
    with pytest.raises(ValidationError):
        route.path = "/api/v1/privacy"


def test_mutation_dto_foundation_requires_idempotency_and_nullable_grant() -> None:
    dtos = _dtos_module()
    models = dtos.DOMAIN_MUTATION_REQUEST_MODELS
    assert type(models) is tuple
    assert set(models) == {
        dtos.BoundMutationRequest,
        dtos.BudgetPatchRequest,
        dtos.PrivacyActivateRequest,
        dtos.PrivacyDeactivateRequest,
        dtos.ProfileDeleteRequest,
    }
    assert dtos.PreemptivePrivacyMutationRequest not in models

    for model in models:
        assert issubclass(model, dtos.OwnerApiModel)
        assert model.model_config.get("strict") is True
        assert model.model_config.get("extra") == "forbid"
        assert model.model_config.get("frozen") is True
        assert {"idempotency_key", "step_up_grant_id"} <= set(model.model_fields)
        assert model.model_fields["idempotency_key"].is_required()
        assert model.model_fields["step_up_grant_id"].is_required()
        assert FORBIDDEN_CLIENT_AUTHORITY_FIELDS.isdisjoint(model.model_fields)

    assert tuple(dtos.BoundMutationRequest.model_fields) == (
        "idempotency_key",
        "step_up_grant_id",
    )
    assert tuple(dtos.BudgetPatchRequest.model_fields) == (
        "idempotency_key",
        "step_up_grant_id",
        "hard_limit_micros_sgd",
    )
    assert tuple(dtos.ProfileDeleteRequest.model_fields) == (
        "idempotency_key",
        "step_up_grant_id",
    )
    assert tuple(dtos.PrivacyDeactivateRequest.model_fields) == (
        "idempotency_key",
        "step_up_grant_id",
    )

    idempotency_key = UUID(int=1)
    grant_id = UUID(int=2)
    assert (
        dtos.BoundMutationRequest(
            idempotency_key=idempotency_key,
            step_up_grant_id=None,
        ).step_up_grant_id
        is None
    )
    assert (
        dtos.BoundMutationRequest(
            idempotency_key=idempotency_key,
            step_up_grant_id=grant_id,
        ).step_up_grant_id
        == grant_id
    )
    with pytest.raises(ValidationError, match="step_up_grant_id"):
        dtos.BoundMutationRequest.model_validate({"idempotency_key": idempotency_key})
    with pytest.raises(ValidationError):
        dtos.BoundMutationRequest.model_validate(
            {
                "idempotency_key": idempotency_key,
                "step_up_grant_id": None,
                "owner_generation": 3,
            }
        )


def test_preemptive_privacy_dto_requires_explicit_null_grant() -> None:
    dtos = _dtos_module()
    idempotency_key = UUID(int=3)
    request = dtos.PrivacyActivateRequest(
        idempotency_key=idempotency_key,
        step_up_grant_id=None,
        reason_code="owner_console",
    )
    assert request.step_up_grant_id is None
    assert request.reason_code == "owner_console"
    assert tuple(dtos.PreemptivePrivacyMutationRequest.model_fields) == (
        "idempotency_key",
        "step_up_grant_id",
    )
    assert tuple(dtos.PrivacyActivateRequest.model_fields) == (
        "idempotency_key",
        "step_up_grant_id",
        "reason_code",
    )
    assert set(
        dtos.PrivacyActivateRequest.model_json_schema()["properties"]["reason_code"]["enum"]
    ) == {"owner_console", "suspected_exposure"}

    with pytest.raises(ValidationError, match="step_up_grant_id"):
        dtos.PrivacyActivateRequest.model_validate(
            {"idempotency_key": idempotency_key, "reason_code": "owner_console"}
        )
    with pytest.raises(ValidationError, match="step_up_grant_id"):
        dtos.PrivacyActivateRequest.model_validate(
            {
                "idempotency_key": idempotency_key,
                "step_up_grant_id": UUID(int=4),
                "reason_code": "owner_console",
            }
        )


def test_step_up_and_shared_views_are_minimal_strict_public_dtos() -> None:
    dtos = _dtos_module()
    public_models = (
        dtos.AcceptedOperationView,
        dtos.OneTimeDownloadView,
        dtos.StepUpGrantView,
        dtos.StepUpRequiredView,
    )
    for model in public_models:
        assert issubclass(model, dtos.OwnerApiModel)
        assert model.model_config.get("strict") is True
        assert model.model_config.get("extra") == "forbid"
        assert model.model_config.get("frozen") is True
        assert FORBIDDEN_CLIENT_AUTHORITY_FIELDS.isdisjoint(model.model_fields)

    assert tuple(dtos.StepUpRequiredView.model_fields) == (
        "code",
        "prepared_mutation_id",
        "idempotency_key",
        "required_assurance",
        "display_text",
    )
    idempotency_key = UUID(int=5)
    prepared_mutation_id = UUID(int=6)
    step_up = dtos.StepUpRequiredView(
        code="step_up_required",
        prepared_mutation_id=prepared_mutation_id,
        idempotency_key=idempotency_key,
        required_assurance="confirmed",
        display_text="Confirm this exact owner-console action.",
    )
    assert step_up.prepared_mutation_id == prepared_mutation_id
    with pytest.raises(ValidationError, match="required_assurance"):
        dtos.StepUpRequiredView(
            code="step_up_required",
            prepared_mutation_id=prepared_mutation_id,
            idempotency_key=idempotency_key,
            required_assurance="identified",
            display_text="Confirm this exact owner-console action.",
        )

    issued_at = datetime(2026, 8, 27, 0, 0, tzinfo=UTC)
    grant = dtos.StepUpGrantView(
        step_up_grant_id=UUID(int=7),
        expires_at=issued_at + timedelta(seconds=60),
    )
    assert grant.expires_at > issued_at

    download = dtos.OneTimeDownloadView(
        one_time_token="x" * 32,
        expires_in_seconds=60,
    )
    assert download.expires_in_seconds == 60
    for unsafe_expiry_seconds in (1, 59, 61, 600, 3_600):
        with pytest.raises(ValidationError, match="expires_in_seconds"):
            dtos.OneTimeDownloadView(
                one_time_token="x" * 32,
                expires_in_seconds=unsafe_expiry_seconds,
            )
