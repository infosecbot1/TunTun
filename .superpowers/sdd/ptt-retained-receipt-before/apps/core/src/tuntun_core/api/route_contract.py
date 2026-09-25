from __future__ import annotations

from typing import Annotated, Final, Literal

from pydantic import Field, model_validator
from tuntun_core.api.dtos import OwnerApiModel

OWNER_API_V1_PREFIX: Final = "/api/v1"
OWNER_DOWNLOAD_MEDIA_TYPES: Final[tuple[str, ...]] = (
    "application/json",
    "application/octet-stream",
)


def owner_download_response_content() -> dict[str, object]:
    return {
        "application/json": {
            "schema": {"additionalProperties": True, "type": "object"},
        },
        "application/octet-stream": {
            "schema": {"format": "binary", "type": "string"},
        },
    }


type OwnerApiMethod = Literal["DELETE", "GET", "PATCH", "POST", "PUT"]


class OwnerApiRoute(OwnerApiModel):
    method: OwnerApiMethod
    path: Annotated[str, Field(pattern=r"^/api/v1(?:/[^/].*)?$")]
    request: Annotated[str, Field(min_length=1, max_length=128)]
    response: Annotated[str, Field(min_length=1, max_length=128)]

    @model_validator(mode="after")
    def exact_owner_api_path(self) -> OwnerApiRoute:
        if "//" in self.path.removeprefix(f"{OWNER_API_V1_PREFIX}/"):
            raise ValueError("owner API paths must not contain empty path segments")
        return self


def _prefixed_path(path: str) -> str:
    if path == OWNER_API_V1_PREFIX or path.startswith(f"{OWNER_API_V1_PREFIX}/"):
        return path
    if path.startswith("/"):
        return f"{OWNER_API_V1_PREFIX}{path}"
    raise ValueError("owner API path must be absolute")


def _route(
    method: OwnerApiMethod,
    path: str,
    request: str,
    response: str,
) -> OwnerApiRoute:
    return OwnerApiRoute(
        method=method,
        path=_prefixed_path(path),
        request=request,
        response=response,
    )


OWNER_API_V1_ROUTES: Final[tuple[OwnerApiRoute, ...]] = (
    _route("POST", "/auth/login/passkey/options", "PasskeyOptionsRequest", "PasskeyOptionsView"),
    _route(
        "POST",
        "/auth/login/passkey/verify",
        "PasskeyAssertionRequest",
        "LoopbackOrLanSessionView",
    ),
    _route(
        "POST",
        "/auth/step-up/confirmation",
        "PreparedMutationConfirmationRequest",
        "StepUpGrantView",
    ),
    _route("POST", "/auth/step-up/pin", "PinChallengeRequest", "StepUpGrantView"),
    _route(
        "POST",
        "/auth/step-up/passkey/options",
        "BoundActionRequest",
        "PasskeyOptionsView",
    ),
    _route(
        "POST",
        "/auth/step-up/passkey/verify",
        "BoundPasskeyAssertionRequest",
        "StepUpGrantView",
    ),
    _route("POST", "/auth/logout", "Empty", "204"),
    _route("GET", "/credentials/passkeys", "Empty", "PasskeyListView"),
    _route(
        "POST",
        "/credentials/passkeys/registration/options",
        "PasskeyRegistrationOptionsRequest",
        "PasskeyOptionsView",
    ),
    _route(
        "POST",
        "/credentials/passkeys/registration/verify",
        "PasskeyRegistrationRequest",
        "PasskeyView",
    ),
    _route("DELETE", "/credentials/passkeys/{credential_id}", "BoundMutationRequest", "204"),
    _route("PUT", "/credentials/pin", "PinSetRequest", "CredentialStatusView"),
    _route(
        "POST",
        "/credentials/recovery-codes",
        "BoundMutationRequest",
        "OneTimeRecoveryCodesView",
    ),
    _route("GET", "/overview", "Empty", "OverviewView"),
    _route("GET", "/status/events", "Empty", "text/event-stream StatusEventView"),
    _route("GET", "/capabilities", "Empty", "OwnerConsoleCapabilitiesView"),
    _route("GET", "/search", "OwnerSearchFilter", "OwnerSearchView"),
    _route("GET", "/search/status", "Empty", "SearchStatusV1"),
    _route("GET", "/profiles", "ProfileFilter", "ProfileListView"),
    _route("POST", "/profiles", "ProfileCreateRequest", "ProfileView"),
    _route("GET", "/profiles/{profile_id}", "Empty", "ProfileView"),
    _route("PATCH", "/profiles/{profile_id}", "ProfilePatchRequest", "ProfileView"),
    _route("DELETE", "/profiles/{profile_id}", "ProfileDeleteRequest", "AcceptedOperationView"),
    _route("GET", "/profiles/{profile_id}/consents", "Empty", "ConsentListView"),
    _route(
        "POST",
        "/profiles/{profile_id}/consents",
        "ConsentGrantRequest",
        "ConsentReceiptView",
    ),
    _route(
        "DELETE",
        "/profiles/{profile_id}/consents/{purpose}",
        "ConsentRevokeRequest",
        "ConsentReceiptView",
    ),
    _route(
        "POST",
        "/profiles/{profile_id}/exports",
        "ProfileExportRequest",
        "OneTimeDownloadView",
    ),
    _route("POST", "/identity/enrollments", "EnrollmentCreateRequest", "EnrollmentView"),
    _route("GET", "/identity/enrollments/{enrollment_id}", "Empty", "EnrollmentView"),
    _route(
        "DELETE",
        "/identity/enrollments/{enrollment_id}",
        "EnrollmentCancelRequest",
        "204",
    ),
    _route("GET", "/memories", "MemoryFilter", "MemoryListView"),
    _route("GET", "/memories/{memory_id}", "Empty", "MemoryView"),
    _route("PATCH", "/memories/{memory_id}", "MemoryEditRequest", "MemoryView"),
    _route("POST", "/memories/{memory_id}/expire", "MemoryExpireRequest", "MemoryView"),
    _route("DELETE", "/memories/{memory_id}", "MemoryDeleteRequest", "204"),
    _route(
        "POST",
        "/memories/exports",
        "MemoryExportRequest",
        "OneTimeDownloadView",
    ),
    _route("GET", "/approvals", "ApprovalFilter", "ApprovalListView"),
    _route(
        "POST",
        "/approvals/{approval_id}/approve",
        "ApprovalDecisionRequest",
        "ApprovalView",
    ),
    _route(
        "POST",
        "/approvals/{approval_id}/edit-approve",
        "ApprovalEditDecisionRequest",
        "ApprovalView",
    ),
    _route(
        "POST",
        "/approvals/{approval_id}/reject",
        "ApprovalDecisionRequest",
        "ApprovalView",
    ),
    _route("GET", "/providers", "Empty", "OwnerProviderListView"),
    _route("PATCH", "/providers/{provider}", "ProviderPatchRequest", "ProviderView"),
    _route(
        "POST",
        "/providers/{provider}/review",
        "ProviderReviewRequest",
        "ProviderReviewView",
    ),
    _route("GET", "/budget", "Empty", "OwnerBudgetView"),
    _route("PATCH", "/budget", "BudgetPatchRequest", "BudgetView"),
    _route("GET", "/reachy", "Empty", "OwnerReachyStatusView"),
    _route(
        "POST",
        "/reachy/gestures/{gesture}/test",
        "GestureTestRequest",
        "AcceptedOperationView",
    ),
    _route("GET", "/offline", "Empty", "OwnerOfflineStatusView"),
    _route(
        "POST",
        "/offline/prompts/test",
        "OfflinePromptTestRequest",
        "AcceptedOperationView",
    ),
    _route("GET", "/privacy", "Empty", "PrivacyView"),
    _route("POST", "/privacy/activate", "PrivacyActivateRequest", "PrivacyView"),
    _route("POST", "/privacy/deactivate", "PrivacyDeactivateRequest", "PrivacyView"),
    _route("GET", "/access", "Empty", "OwnerAccessStatusView"),
    _route("PATCH", "/access", "AccessConfigPatchRequest", "AccessConfigView"),
    _route("GET", "/audit", "AuditFilter", "AuditListView"),
    _route("POST", "/audit/verify", "AuditVerifyRequest", "AuditVerificationView"),
    _route("POST", "/audit/exports", "AuditExportRequest", "OneTimeDownloadView"),
    _route("GET", "/backups", "BackupFilter", "BackupListView"),
    _route("POST", "/backups", "BackupCreateRequest", "BackupView"),
    _route(
        "POST",
        "/backups/{backup_id}/verify",
        "BackupVerifyRequest",
        "BackupVerificationView",
    ),
    _route(
        "POST",
        "/backups/{backup_id}/restore",
        "BackupRestoreRequest",
        "AcceptedOperationView",
    ),
    _route(
        "GET",
        "/downloads/{one_time_token}",
        "Empty",
        "bounded no-store attachment stream",
    ),
)

OWNER_API_V1_ROUTE_KEYS: Final[frozenset[tuple[OwnerApiMethod, str]]] = frozenset(
    (route.method, route.path) for route in OWNER_API_V1_ROUTES
)

__all__ = (
    "OWNER_DOWNLOAD_MEDIA_TYPES",
    "OWNER_API_V1_PREFIX",
    "OWNER_API_V1_ROUTES",
    "OWNER_API_V1_ROUTE_KEYS",
    "OwnerApiMethod",
    "OwnerApiRoute",
    "owner_download_response_content",
)
