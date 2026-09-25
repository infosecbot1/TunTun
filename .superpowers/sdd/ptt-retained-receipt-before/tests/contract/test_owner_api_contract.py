from __future__ import annotations

import base64
import importlib
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from types import ModuleType
from typing import Any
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
    ("GET", "/api/v1/capabilities", "Empty", "OwnerConsoleCapabilitiesView"),
    ("GET", "/api/v1/search", "OwnerSearchFilter", "OwnerSearchView"),
    ("GET", "/api/v1/search/status", "Empty", "SearchStatusV1"),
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
    (
        "POST",
        "/api/v1/memories/exports",
        "MemoryExportRequest",
        "OneTimeDownloadView",
    ),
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
    ("GET", "/api/v1/reachy", "Empty", "OwnerReachyStatusView"),
    (
        "POST",
        "/api/v1/reachy/gestures/{gesture}/test",
        "GestureTestRequest",
        "AcceptedOperationView",
    ),
    ("GET", "/api/v1/offline", "Empty", "OwnerOfflineStatusView"),
    (
        "POST",
        "/api/v1/offline/prompts/test",
        "OfflinePromptTestRequest",
        "AcceptedOperationView",
    ),
    ("GET", "/api/v1/privacy", "Empty", "PrivacyView"),
    ("POST", "/api/v1/privacy/activate", "PrivacyActivateRequest", "PrivacyView"),
    ("POST", "/api/v1/privacy/deactivate", "PrivacyDeactivateRequest", "PrivacyView"),
    ("GET", "/api/v1/access", "Empty", "OwnerAccessStatusView"),
    ("PATCH", "/api/v1/access", "AccessConfigPatchRequest", "AccessConfigView"),
    ("GET", "/api/v1/audit", "AuditFilter", "AuditListView"),
    ("POST", "/api/v1/audit/verify", "AuditVerifyRequest", "AuditVerificationView"),
    ("POST", "/api/v1/audit/exports", "AuditExportRequest", "OneTimeDownloadView"),
    ("GET", "/api/v1/backups", "BackupFilter", "BackupListView"),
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


def _auth_dtos_module() -> ModuleType:
    return _import_contract_module("tuntun_core.api.auth_dtos")


def _resolve_owner_api_model(name: str) -> type[ContractModel]:
    matches: list[type[ContractModel]] = []
    for module in (_dtos_module(), _auth_dtos_module()):
        candidate = getattr(module, name, None)
        if isinstance(candidate, type) and issubclass(candidate, ContractModel):
            matches.append(candidate)
    assert len(matches) == 1, f"{name} must resolve to exactly one concrete public DTO"
    return matches[0]


def _route_rows() -> tuple[tuple[str, str, str, str], ...]:
    route_contract = _route_contract_module()
    routes = route_contract.OWNER_API_V1_ROUTES
    assert type(routes) is tuple
    return tuple((route.method, route.path, route.request, route.response) for route in routes)


def test_owner_api_v1_route_contract_matches_task26_table_exactly() -> None:
    actual = _route_rows()
    assert len(EXPECTED_OWNER_API_V1_ROUTES) == 62
    assert actual == EXPECTED_OWNER_API_V1_ROUTES
    assert len(actual) == len(set(actual)) == 62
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
        dtos.ExactLabelMutationRequest,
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
        "exact_label",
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
    decomposed_display = "Delete Cafe\u0301 exactly."
    parsed_step_up = dtos.StepUpRequiredView.model_validate_json(
        "{"
        '"code":"step_up_required",'
        f'"prepared_mutation_id":"{prepared_mutation_id}",'
        f'"idempotency_key":"{idempotency_key}",'
        '"required_assurance":"confirmed",'
        '"display_text":"Delete Cafe\\u0301 exactly."'
        "}"
    )
    assert parsed_step_up.display_text == decomposed_display
    assert parsed_step_up.model_dump(mode="json")["display_text"] == decomposed_display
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

    for remaining_seconds in (1, 59, 60):
        download = dtos.OneTimeDownloadView(
            one_time_token="x" * 32,
            expires_in_seconds=remaining_seconds,
        )
        assert download.expires_in_seconds == remaining_seconds
    for unsafe_token in ("x" * 31 + "/", "x" * 31 + "%", "x" * 31 + "é"):
        with pytest.raises(ValidationError, match="one_time_token"):
            dtos.OneTimeDownloadView(
                one_time_token=unsafe_token,
                expires_in_seconds=60,
            )
    for unsafe_expiry_seconds in (0, 61, 600, 3_600, True):
        with pytest.raises(ValidationError, match="expires_in_seconds"):
            dtos.OneTimeDownloadView(
                one_time_token="x" * 32,
                expires_in_seconds=unsafe_expiry_seconds,
            )


def test_auth_and_credential_route_dtos_resolve_to_concrete_public_models() -> None:
    route_contract = _route_contract_module()
    dtos = _dtos_module()
    auth_dtos = _auth_dtos_module()
    routes = route_contract.OWNER_API_V1_ROUTES[:13]
    assert routes[-1].path == "/api/v1/credentials/recovery-codes"

    names = tuple(
        dict.fromkeys(
            name
            for route in routes
            for name in (route.request, route.response)
            if name not in {"Empty", "204"}
        )
    )
    assert names == (
        "PasskeyOptionsRequest",
        "PasskeyOptionsView",
        "PasskeyAssertionRequest",
        "LoopbackOrLanSessionView",
        "PreparedMutationConfirmationRequest",
        "StepUpGrantView",
        "PinChallengeRequest",
        "BoundActionRequest",
        "BoundPasskeyAssertionRequest",
        "PasskeyListView",
        "PasskeyRegistrationOptionsRequest",
        "PasskeyRegistrationRequest",
        "PasskeyView",
        "BoundMutationRequest",
        "PinSetRequest",
        "CredentialStatusView",
        "OneTimeRecoveryCodesView",
    )

    expected_fields = {
        "PasskeyOptionsRequest": (),
        "PasskeyOptionsView": ("public_key_options_json_b64", "expires_at"),
        "PasskeyAssertionRequest": ("assertion", "proof_public_key_p256_jwk_b64"),
        "LoopbackOrLanSessionView": (
            "access_mode",
            "loopback_token",
            "proof_nonce",
            "csrf_token",
            "idle_expires_at",
            "absolute_expires_at",
        ),
        "PreparedMutationConfirmationRequest": (
            "prepared_mutation_id",
            "idempotency_key",
            "response",
        ),
        "StepUpGrantView": ("step_up_grant_id", "expires_at"),
        "PinChallengeRequest": ("prepared_mutation_id", "idempotency_key", "pin"),
        "BoundActionRequest": ("prepared_mutation_id", "idempotency_key"),
        "BoundPasskeyAssertionRequest": ("prepared_mutation_id", "idempotency_key", "assertion"),
        "PasskeyListView": ("passkeys",),
        "PasskeyRegistrationOptionsRequest": (
            "idempotency_key",
            "step_up_grant_id",
            "capability",
            "ceremony_id",
        ),
        "PasskeyRegistrationRequest": ("idempotency_key", "step_up_grant_id", "attestation"),
        "PasskeyView": ("credential_id", "capability", "factor", "created_at", "last_used_at"),
        "BoundMutationRequest": ("idempotency_key", "step_up_grant_id"),
        "PinSetRequest": ("idempotency_key", "step_up_grant_id", "pin"),
        "CredentialStatusView": (
            "pin_configured",
            "passkey_count",
            "recovery_codes_remaining",
        ),
        "OneTimeRecoveryCodesView": ("recovery_codes",),
    }

    assert auth_dtos.AuthCredentialRouteModel not in auth_dtos.AUTH_CREDENTIAL_ROUTE_MODELS
    assert auth_dtos.PasskeyAssertionApi not in auth_dtos.AUTH_CREDENTIAL_ROUTE_MODELS
    assert auth_dtos.PasskeyRegistrationApi not in auth_dtos.AUTH_CREDENTIAL_ROUTE_MODELS
    assert set(auth_dtos.AUTH_CREDENTIAL_ROUTE_MODELS) == {
        _resolve_owner_api_model(name)
        for name in names
        if name not in {"BoundMutationRequest", "StepUpGrantView"}
    }

    for name in names:
        model = _resolve_owner_api_model(name)
        assert model is not dtos.OwnerApiModel
        assert model is not auth_dtos.AuthCredentialRouteModel
        assert issubclass(model, dtos.OwnerApiModel)
        assert model.model_config.get("strict") is True
        assert model.model_config.get("extra") == "forbid"
        assert model.model_config.get("frozen") is True
        assert tuple(model.model_fields) == expected_fields[name]
        assert FORBIDDEN_CLIENT_AUTHORITY_FIELDS.isdisjoint(model.model_fields)


def test_auth_credential_domain_mutation_dtos_require_nullable_step_up_grants() -> None:
    auth_dtos = _auth_dtos_module()
    dtos = _dtos_module()
    idempotency_key = UUID(int=20)
    step_up_grant_id = UUID(int=21)

    assert auth_dtos.AuthCredentialDomainMutationRequest not in (
        auth_dtos.AUTH_CREDENTIAL_DOMAIN_MUTATION_REQUEST_MODELS
    )
    assert tuple(auth_dtos.AUTH_CREDENTIAL_DOMAIN_MUTATION_REQUEST_MODELS) == (
        auth_dtos.PasskeyRegistrationOptionsRequest,
        auth_dtos.PasskeyRegistrationRequest,
        auth_dtos.PinSetRequest,
    )

    for model in auth_dtos.AUTH_CREDENTIAL_DOMAIN_MUTATION_REQUEST_MODELS:
        assert issubclass(model, dtos.BoundMutationRequest)
        assert {"idempotency_key", "step_up_grant_id"} <= set(model.model_fields)
        assert model.model_fields["idempotency_key"].is_required()
        assert model.model_fields["step_up_grant_id"].is_required()
        assert FORBIDDEN_CLIENT_AUTHORITY_FIELDS.isdisjoint(model.model_fields)

    for grant in (None, step_up_grant_id):
        auth_dtos.PasskeyRegistrationOptionsRequest(
            idempotency_key=idempotency_key,
            step_up_grant_id=grant,
            capability="owner_admin",
            ceremony_id=UUID(int=22),
        )
        auth_dtos.PasskeyRegistrationRequest(
            idempotency_key=idempotency_key,
            step_up_grant_id=grant,
            attestation=_valid_registration_api(),
        )
        auth_dtos.PinSetRequest(
            idempotency_key=idempotency_key,
            step_up_grant_id=grant,
            pin="12345678",
        )

    with pytest.raises(ValidationError, match="step_up_grant_id"):
        auth_dtos.PinSetRequest.model_validate(
            {"idempotency_key": idempotency_key, "pin": "12345678"}
        )


def _valid_assertion_api() -> dict[str, object]:
    return {
        "credential_id_b64": _b64(b"credential"),
        "client_data_json_b64": _b64(b"clientdata"),
        "authenticator_data_b64": _b64(b"authdata"),
        "signature_b64": _b64(b"signature"),
        "user_handle_b64": None,
    }


def _valid_registration_api() -> dict[str, object]:
    return {
        "credential_id_b64": _b64(b"credential"),
        "client_data_json_b64": _b64(b"clientdata"),
        "attestation_object_b64": _b64(b"attestation"),
        "transports": ("internal", "hybrid"),
    }


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def _auth_credential_valid_payloads() -> dict[str, dict[str, object]]:
    now = datetime(2026, 8, 27, 12, 0, tzinfo=UTC)
    return {
        "PasskeyOptionsRequest": {},
        "PasskeyOptionsView": {
            "public_key_options_json_b64": _b64(b'{"challenge":"abc"}'),
            "expires_at": now + timedelta(seconds=60),
        },
        "PasskeyAssertionRequest": {
            "assertion": _valid_assertion_api(),
            "proof_public_key_p256_jwk_b64": _b64(b"p" * 32),
        },
        "LoopbackOrLanSessionView": {
            "access_mode": "loopback",
            "loopback_token": "t" * 43,
            "proof_nonce": "n" * 43,
            "csrf_token": None,
            "idle_expires_at": now + timedelta(minutes=15),
            "absolute_expires_at": now + timedelta(hours=8),
        },
        "PreparedMutationConfirmationRequest": {
            "prepared_mutation_id": UUID(int=30),
            "idempotency_key": UUID(int=31),
            "response": "confirm",
        },
        "PinChallengeRequest": {
            "prepared_mutation_id": UUID(int=32),
            "idempotency_key": UUID(int=33),
            "pin": "12345678",
        },
        "BoundActionRequest": {
            "prepared_mutation_id": UUID(int=34),
            "idempotency_key": UUID(int=35),
        },
        "BoundPasskeyAssertionRequest": {
            "prepared_mutation_id": UUID(int=36),
            "idempotency_key": UUID(int=37),
            "assertion": _valid_assertion_api(),
        },
        "PasskeyListView": {
            "passkeys": (
                {
                    "credential_id": UUID(int=38),
                    "capability": "owner_admin",
                    "factor": "passkey",
                    "created_at": now,
                    "last_used_at": None,
                },
            )
        },
        "PasskeyRegistrationOptionsRequest": {
            "idempotency_key": UUID(int=39),
            "step_up_grant_id": None,
            "capability": "owner_admin",
            "ceremony_id": UUID(int=40),
        },
        "PasskeyRegistrationRequest": {
            "idempotency_key": UUID(int=40),
            "step_up_grant_id": UUID(int=41),
            "attestation": _valid_registration_api(),
        },
        "PasskeyView": {
            "credential_id": UUID(int=42),
            "capability": "adult_self_consent",
            "factor": "passkey",
            "created_at": now,
            "last_used_at": now + timedelta(minutes=1),
        },
        "BoundMutationRequest": {
            "idempotency_key": UUID(int=44),
            "step_up_grant_id": None,
        },
        "PinSetRequest": {
            "idempotency_key": UUID(int=43),
            "step_up_grant_id": None,
            "pin": "12345678",
        },
        "CredentialStatusView": {
            "pin_configured": True,
            "passkey_count": 1,
            "recovery_codes_remaining": 10,
        },
        "OneTimeRecoveryCodesView": {
            "recovery_codes": ("code-alpha-1234", "code-bravo-5678"),
        },
    }


def _auth_credential_invalid_payloads(
    valid_payloads: Mapping[str, Mapping[str, object]],
) -> dict[str, tuple[dict[str, object], ...]]:
    passkeys_value = valid_payloads["PasskeyListView"]["passkeys"]
    assert isinstance(passkeys_value, tuple)
    assert passkeys_value
    too_many_passkeys = tuple(passkeys_value[0] for _ in range(33))

    return {
        "PasskeyOptionsRequest": ({"unexpected": "field"},),
        "PasskeyOptionsView": (
            {**valid_payloads["PasskeyOptionsView"], "public_key_options_json_b64": ""},
            {
                **valid_payloads["PasskeyOptionsView"],
                "public_key_options_json_b64": "x" * 16_385,
            },
        ),
        "PasskeyAssertionRequest": (
            {**valid_payloads["PasskeyAssertionRequest"], "proof_public_key_p256_jwk_b64": ""},
            {
                **valid_payloads["PasskeyAssertionRequest"],
                "assertion": {**_valid_assertion_api(), "signature_b64": "s" * 4097},
            },
        ),
        "LoopbackOrLanSessionView": (
            {**valid_payloads["LoopbackOrLanSessionView"], "csrf_token": "c" * 43},
            {**valid_payloads["LoopbackOrLanSessionView"], "access_mode": "remote"},
            {
                **valid_payloads["LoopbackOrLanSessionView"],
                "idle_expires_at": datetime(2026, 8, 27, 21, 0, tzinfo=UTC),
            },
        ),
        "PreparedMutationConfirmationRequest": (
            {**valid_payloads["PreparedMutationConfirmationRequest"], "response": "approve"},
            {
                **valid_payloads["PreparedMutationConfirmationRequest"],
                "prepared_mutation_id": str(UUID(int=30)),
            },
        ),
        "PinChallengeRequest": (
            {**valid_payloads["PinChallengeRequest"], "pin": ""},
            {**valid_payloads["PinChallengeRequest"], "pin": "1" * 129},
        ),
        "BoundActionRequest": (
            {**valid_payloads["BoundActionRequest"], "idempotency_key": str(UUID(int=35))},
        ),
        "BoundPasskeyAssertionRequest": (
            {
                **valid_payloads["BoundPasskeyAssertionRequest"],
                "assertion": {**_valid_assertion_api(), "user_handle_b64": "u" * 2049},
            },
        ),
        "PasskeyListView": ({"passkeys": too_many_passkeys},),
        "PasskeyRegistrationOptionsRequest": (
            {**valid_payloads["PasskeyRegistrationOptionsRequest"], "capability": "root"},
            {
                **valid_payloads["PasskeyRegistrationOptionsRequest"],
                "idempotency_key": str(UUID(int=39)),
            },
        ),
        "PasskeyRegistrationRequest": (
            {
                **valid_payloads["PasskeyRegistrationRequest"],
                "attestation": {
                    **_valid_registration_api(),
                    "transports": ("internal", "hybrid", "usb", "nfc", "ble", "cable"),
                },
            },
        ),
        "PasskeyView": (
            {**valid_payloads["PasskeyView"], "factor": "pin"},
            {**valid_payloads["PasskeyView"], "credential_id": str(UUID(int=42))},
        ),
        "BoundMutationRequest": (
            {**valid_payloads["BoundMutationRequest"], "idempotency_key": str(UUID(int=44))},
            {**valid_payloads["BoundMutationRequest"], "step_up_grant_id": str(UUID(int=45))},
        ),
        "PinSetRequest": (
            {**valid_payloads["PinSetRequest"], "pin": "123"},
            {**valid_payloads["PinSetRequest"], "pin": "1" * 129},
        ),
        "CredentialStatusView": (
            {**valid_payloads["CredentialStatusView"], "pin_configured": 1},
            {**valid_payloads["CredentialStatusView"], "passkey_count": -1},
        ),
        "OneTimeRecoveryCodesView": (
            {"recovery_codes": ()},
            {"recovery_codes": ("x" * 129,)},
            {"recovery_codes": tuple("recovery-code-1234" for _ in range(33))},
        ),
    }


def test_auth_webauthn_and_opaque_b64_fields_require_canonical_base64() -> None:
    auth_dtos = _auth_dtos_module()
    now = datetime(2026, 8, 27, 12, 0, tzinfo=UTC)
    noncanonical_values = (
        "!" * 32,
        ("QUJD" * 8) + "\n",
        "TWE" * 11,
        ("A" * 28) + "====",
        "_" * 32,
    )

    b64_cases = (
        (
            auth_dtos.PasskeyOptionsView,
            {"public_key_options_json_b64": _b64(b"{}"), "expires_at": now},
            "public_key_options_json_b64",
        ),
        (
            auth_dtos.PasskeyAssertionRequest,
            {
                "assertion": _valid_assertion_api(),
                "proof_public_key_p256_jwk_b64": _b64(b"p" * 32),
            },
            "proof_public_key_p256_jwk_b64",
        ),
        (auth_dtos.PasskeyAssertionApi, _valid_assertion_api(), "credential_id_b64"),
        (auth_dtos.PasskeyAssertionApi, _valid_assertion_api(), "client_data_json_b64"),
        (auth_dtos.PasskeyAssertionApi, _valid_assertion_api(), "authenticator_data_b64"),
        (auth_dtos.PasskeyAssertionApi, _valid_assertion_api(), "signature_b64"),
        (
            auth_dtos.PasskeyAssertionApi,
            _valid_assertion_api() | {"user_handle_b64": _b64(b"user")},
            "user_handle_b64",
        ),
        (auth_dtos.PasskeyRegistrationApi, _valid_registration_api(), "credential_id_b64"),
        (auth_dtos.PasskeyRegistrationApi, _valid_registration_api(), "client_data_json_b64"),
        (
            auth_dtos.PasskeyRegistrationApi,
            _valid_registration_api(),
            "attestation_object_b64",
        ),
    )

    for model, valid_payload, field_name in b64_cases:
        model.model_validate(valid_payload)
        for noncanonical_value in noncanonical_values:
            with pytest.raises(ValidationError, match="canonical base64"):
                model.model_validate(valid_payload | {field_name: noncanonical_value})


def test_auth_pin_dtos_match_domain_secret_text_byte_floor() -> None:
    auth_dtos = _auth_dtos_module()
    bound = {"prepared_mutation_id": UUID(int=70), "idempotency_key": UUID(int=71)}
    mutation = {
        "idempotency_key": UUID(int=72),
        "step_up_grant_id": None,
    }

    for model, base_payload in (
        (auth_dtos.PinChallengeRequest, bound),
        (auth_dtos.PinSetRequest, mutation),
    ):
        model.model_validate(base_payload | {"pin": "12345678"})
        model.model_validate(base_payload | {"pin": "éééé"})

        for rejected_pin in ("1234567", "ééé", " 12345678", "12345678 "):
            with pytest.raises(ValidationError, match="bounded canonical text"):
                model.model_validate(base_payload | {"pin": rejected_pin})


def test_auth_credential_dtos_reject_extra_coerced_malformed_and_unbounded_input() -> None:
    valid_payloads = _auth_credential_valid_payloads()
    invalid_payloads = _auth_credential_invalid_payloads(valid_payloads)
    assert set(valid_payloads) == set(invalid_payloads)

    for name, payload in valid_payloads.items():
        model = _resolve_owner_api_model(name)
        instance = model.model_validate(payload)
        with pytest.raises(ValidationError):
            instance.__class__.model_validate({**payload, "unexpected": "field"})
        with pytest.raises(ValidationError):
            instance.__class__.model_validate(invalid_payloads[name][0])
        for invalid_payload in invalid_payloads[name][1:]:
            with pytest.raises(ValidationError):
                instance.__class__.model_validate(invalid_payload)


def test_auth_credential_dtos_reject_forbidden_authority_fields_recursively() -> None:
    auth_dtos = _auth_dtos_module()
    valid_payloads = _auth_credential_valid_payloads()
    forbidden_value: Any = UUID(int=60)
    route_models = (
        *auth_dtos.AUTH_CREDENTIAL_ROUTE_MODELS,
        auth_dtos.PasskeyAssertionApi,
        auth_dtos.PasskeyRegistrationApi,
    )

    for model in route_models:
        assert FORBIDDEN_CLIENT_AUTHORITY_FIELDS.isdisjoint(model.model_fields)

    for name, payload in valid_payloads.items():
        model = _resolve_owner_api_model(name)
        for forbidden_field in FORBIDDEN_CLIENT_AUTHORITY_FIELDS:
            with pytest.raises(ValidationError):
                model.model_validate({**payload, forbidden_field: forbidden_value})

    for nested_model, payload in (
        (auth_dtos.PasskeyAssertionApi, _valid_assertion_api()),
        (auth_dtos.PasskeyRegistrationApi, _valid_registration_api()),
    ):
        for forbidden_field in FORBIDDEN_CLIENT_AUTHORITY_FIELDS:
            with pytest.raises(ValidationError):
                nested_model.model_validate({**payload, forbidden_field: forbidden_value})
