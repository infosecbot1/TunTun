from __future__ import annotations

import base64
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID

import httpx
import pytest
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.api.auth_dtos import (
    LoopbackOrLanSessionView,
    PasskeyAssertionRequest,
    PasskeyListView,
    PasskeyOptionsRequest,
    PasskeyOptionsView,
)
from tuntun_core.api.identity_memory_dtos import (
    EnrollmentView,
    MemoryBodyView,
    MemoryConsentHealthView,
    MemoryCountImpactView,
    MemoryFilter,
    MemoryListView,
    MemoryStorageImpactView,
    OpaqueAdminMemoryView,
    SemanticMemoryContentView,
)
from tuntun_core.api.lifecycle_dtos import (
    AuditEventSummaryView,
    AuditFilter,
    AuditListView,
    BackupFilter,
    BackupListView,
)
from tuntun_core.api.middleware import OwnerApiBoundaryConfig
from tuntun_core.api.operational_dtos import (
    OFFLINE_PROMPT_TEST_REGISTRY,
    REACHY_GESTURE_TEST_REGISTRY,
    AccessConfigView,
    OfflineCapabilityView,
    PrivacyView,
    ReachyView,
)
from tuntun_core.api.operational_read_dtos import (
    OwnerAccessStatusView,
    OwnerOfflineStatusView,
    OwnerReachyStatusView,
)
from tuntun_core.api.owner_admin_dtos import (
    ApprovalFilter,
    ApprovalListView,
    ApprovalSummaryView,
    BudgetView,
    OwnerSearchFilter,
    OwnerSearchResultView,
    OwnerSearchView,
    ProviderListView,
)
from tuntun_core.api.owner_app import OwnerApiApplication, OwnerAppDependencies, create_owner_app
from tuntun_core.api.owner_auth import (
    LoopbackProofRequest,
    LoopbackProofVerification,
    OwnerAuthPorts,
    OwnerRequestContext,
)
from tuntun_core.api.owner_offline_read import OwnerOfflineReadResult
from tuntun_core.api.owner_privacy_read import OwnerPrivacyReadResult
from tuntun_core.api.owner_reads import (
    AccessConfigReader,
    BudgetReader,
    OfflineCapabilityReader,
    OverviewReader,
    OwnerReadPorts,
    OwnerSearchReader,
    PrivacyReader,
    ProviderListReader,
    ReachyReader,
    SearchStatusReader,
)
from tuntun_core.api.profile_consent_dtos import (
    ConsentListView,
    ConsentView,
    OverviewView,
    ProfileClass,
    ProfileFilter,
    ProfileListView,
    ProfileSummaryView,
    ProfileView,
)
from tuntun_core.api.provider_budget_read_dtos import OwnerBudgetView, OwnerProviderListView
from tuntun_core.api.search_dtos import SearchModeSummaryV1, SearchStatusV1
from tuntun_core.domain.profile import ConsentPurpose

type _ReadOverride = (
    OverviewReader
    | ProviderListReader
    | BudgetReader
    | ReachyReader
    | OfflineCapabilityReader
    | PrivacyReader
    | AccessConfigReader
    | OwnerSearchReader
    | SearchStatusReader
)

_NOW = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
_TOKEN = "tkn_" + ("a" * 39)
_NONCE = "nonce_" + ("b" * 43)
_NEXT_NONCE = "next_" + ("c" * 43)
_PROOF = "proof." + ("d" * 64)
_PROFILE_ID = UUID("aaaaaaaa-0000-4000-8000-000000000001")
_ENROLLMENT_ID = UUID("bbbbbbbb-0000-4000-8000-000000000001")
_MEMORY_HANDLE = "memh_v1_abcdefghijklmnop"
_READ_ROUTE_CASES = (
    ("overview", "/api/v1/overview"),
    ("providers", "/api/v1/providers"),
    ("budget", "/api/v1/budget"),
    ("reachy", "/api/v1/reachy"),
    ("offline", "/api/v1/offline"),
    ("privacy", "/api/v1/privacy"),
    ("access", "/api/v1/access"),
    ("search_status", "/api/v1/search/status"),
)
_ENTITY_READ_ROUTE_CASES = (
    ("passkeys", "/api/v1/credentials/passkeys", "/api/v1/credentials/passkeys"),
    (
        "profile",
        f"/api/v1/profiles/{_PROFILE_ID}",
        "/api/v1/profiles/{profile_id}",
    ),
    (
        "consents",
        f"/api/v1/profiles/{_PROFILE_ID}/consents",
        "/api/v1/profiles/{profile_id}/consents",
    ),
    (
        "enrollment",
        f"/api/v1/identity/enrollments/{_ENROLLMENT_ID}",
        "/api/v1/identity/enrollments/{enrollment_id}",
    ),
    (
        "memory",
        f"/api/v1/memories/{_MEMORY_HANDLE}",
        "/api/v1/memories/{memory_id}",
    ),
)
_FILTERED_READ_ROUTE_CASES = (
    ("profiles", "/api/v1/profiles"),
    ("memories", "/api/v1/memories"),
    ("approvals", "/api/v1/approvals"),
    ("audit", "/api/v1/audit"),
    ("backups", "/api/v1/backups"),
)


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


class _Login:
    def __init__(self) -> None:
        self.option_calls = 0

    async def create_passkey_options(
        self,
        request: PasskeyOptionsRequest,
    ) -> PasskeyOptionsView:
        assert request == PasskeyOptionsRequest()
        self.option_calls += 1
        return PasskeyOptionsView(
            public_key_options_json_b64=_b64(b'{"challenge":"test"}'),
            expires_at=_NOW + timedelta(minutes=2),
        )

    async def verify_passkey_assertion(
        self,
        request: PasskeyAssertionRequest,
    ) -> LoopbackOrLanSessionView:
        del request
        return LoopbackOrLanSessionView(
            access_mode="loopback",
            loopback_token=_TOKEN,
            proof_nonce=_NONCE,
            csrf_token=None,
            idle_expires_at=_NOW + timedelta(minutes=15),
            absolute_expires_at=_NOW + timedelta(hours=8),
        )


def _principal() -> AdminSessionPrincipal:
    return AdminSessionPrincipal(
        admin_session_id=UUID("00000000-0000-4000-8000-000000000001"),
        household_id=UUID("00000000-0000-4000-8000-000000000101"),
        subject_id=UUID("00000000-0000-4000-8000-000000000201"),
        owner_generation=1,
        profile_version=1,
        session_version=1,
        access_mode="loopback",
        authenticated_at=_NOW,
        idle_expires_at=_NOW + timedelta(minutes=15),
        absolute_expires_at=_NOW + timedelta(hours=8),
    )


class _Proofs:
    async def verify_once(self, request: LoopbackProofRequest) -> LoopbackProofVerification:
        if request.token != _TOKEN or request.proof != _PROOF:
            raise PermissionError("invalid proof")
        return LoopbackProofVerification(principal=_principal(), next_nonce=_NEXT_NONCE)


class _Sessions:
    def __init__(self) -> None:
        self.revoked: list[str] = []
        self.current_principal_calls = 0
        self.reject_current_principal_after: int | None = None

    async def require_current_loopback_principal(
        self,
        principal: AdminSessionPrincipal,
    ) -> AdminSessionPrincipal:
        self.current_principal_calls += 1
        if (
            self.reject_current_principal_after is not None
            and self.current_principal_calls >= self.reject_current_principal_after
        ):
            raise PermissionError("revoked while owner read was running")
        return principal

    async def revoke_loopback_token(self, token: str) -> None:
        self.revoked.append(token)


class _Reads:
    def __init__(self) -> None:
        self.contexts: dict[str, OwnerRequestContext] = {}
        self.arguments: dict[str, object] = {}

    def _record(self, name: str, context: OwnerRequestContext) -> None:
        self.contexts[name] = context

    async def overview(self, context: OwnerRequestContext) -> OverviewView:
        self._record("overview", context)
        return OverviewView(
            generated_at=_NOW,
            profile_count=2,
            active_profile_count=2,
            consent_health="ok",
            pending_operation_count=0,
        )

    async def providers(self, context: OwnerRequestContext) -> OwnerProviderListView:
        self._record("providers", context)
        return OwnerProviderListView.model_validate(
            {
                "generated_at": _NOW,
                "runtime_identity_observed_at": _NOW - timedelta(seconds=1),
                "fx": {
                    "state": "current",
                    "fx_version": "mas-2026-09-05",
                    "effective_at": _NOW - timedelta(days=1),
                    "expires_at": _NOW + timedelta(days=1),
                    "source_sha256": "f" * 64,
                    "micros_sgd_per_usd": 1_350_000,
                },
                "providers": (
                    {
                        "provider": "openai",
                        "configuration_enabled": None,
                        "toggle_supported": False,
                        "availability": "ready",
                        "review": {
                            "state": "current",
                            "reviewed_at": _NOW - timedelta(days=1),
                            "expires_at": _NOW + timedelta(days=30),
                            "source_sha256": "a" * 64,
                            "dashboard_sha256": "b" * 64,
                            "hard_limit_micros_usd": 100_000_000,
                        },
                        "routes": (
                            {
                                "purpose": "cloud_stt",
                                "category": "stt",
                                "model": "gpt-transcribe",
                                "availability": "ready",
                                "review_state": "current",
                                "pricing": {
                                    "state": "current",
                                    "pricing_version": "openai-2026-09-05",
                                    "effective_at": _NOW - timedelta(days=1),
                                    "expires_at": _NOW + timedelta(days=1),
                                    "source_sha256": "c" * 64,
                                },
                                "activation": {
                                    "state": "current",
                                    "issued_at": _NOW - timedelta(hours=1),
                                    "expires_at": _NOW + timedelta(hours=1),
                                },
                            },
                            {
                                "purpose": "cloud_reasoning",
                                "category": "llm",
                                "model": "gpt-5.6-sol",
                                "availability": "ready",
                                "review_state": "current",
                                "pricing": {
                                    "state": "current",
                                    "pricing_version": "openai-2026-09-05",
                                    "effective_at": _NOW - timedelta(days=1),
                                    "expires_at": _NOW + timedelta(days=1),
                                    "source_sha256": "d" * 64,
                                },
                                "activation": {
                                    "state": "not_required",
                                    "issued_at": None,
                                    "expires_at": None,
                                },
                            },
                            {
                                "purpose": "cloud_tts",
                                "category": "tts",
                                "model": "tts-1",
                                "availability": "ready",
                                "review_state": "current",
                                "pricing": {
                                    "state": "current",
                                    "pricing_version": "openai-2026-09-05",
                                    "effective_at": _NOW - timedelta(days=1),
                                    "expires_at": _NOW + timedelta(days=1),
                                    "source_sha256": "e" * 64,
                                },
                                "activation": {
                                    "state": "current",
                                    "issued_at": _NOW - timedelta(hours=1),
                                    "expires_at": _NOW + timedelta(hours=1),
                                },
                            },
                        ),
                        "updated_at": None,
                    },
                ),
            }
        )

    async def budget(self, context: OwnerRequestContext) -> OwnerBudgetView:
        self._record("budget", context)
        return OwnerBudgetView(
            generated_at=_NOW,
            month_key="2026-09",
            timezone="Asia/Singapore",
            soft_limit_micros_sgd=100_000_000,
            hard_limit_micros_sgd=150_000_000,
            spent_micros_sgd=1_000_000,
            reserved_micros_sgd=2_000_000,
            projected_micros_sgd=3_000_000,
            accounting_state="recorded",
            freeze={"state": "none", "reason_code": None, "recorded_at": None},
            state="ok",
            provider_review_state="current",
            pricing_state="current",
            updated_at=None,
        )

    async def reachy(self, context: OwnerRequestContext) -> OwnerReachyStatusView:
        self._record("reachy", context)
        return OwnerReachyStatusView(
            state="ready",
            transport_configured=True,
            transport_ready=True,
            authenticated_session_available=True,
            privacy_closed=False,
            gesture_tests=REACHY_GESTURE_TEST_REGISTRY,
            observed_at=_NOW,
        )

    async def offline(self, context: OwnerRequestContext) -> OwnerOfflineReadResult:
        self._record("offline", context)
        return OwnerOfflineReadResult(
            finalize=lambda: OwnerOfflineStatusView(
                state="ready",
                initialization_state="ready",
                offline_asr_available=True,
                privacy_closed=False,
                prompt_catalog_version="guest-1",
                prompt_tests=OFFLINE_PROMPT_TEST_REGISTRY,
                asr_observed_at=_NOW,
                observed_at=_NOW,
            )
        )

    async def privacy(self, context: OwnerRequestContext) -> OwnerPrivacyReadResult:
        self._record("privacy", context)

        async def revalidate() -> None:
            return None

        return OwnerPrivacyReadResult(
            revalidate=revalidate,
            finalize=lambda: PrivacyView(
                state="inactive",
                local_authority_closed=False,
                edge_acknowledged=False,
                missing_acknowledgements=(),
                updated_at=_NOW,
            ),
        )

    async def access(self, context: OwnerRequestContext) -> OwnerAccessStatusView:
        self._record("access", context)
        return OwnerAccessStatusView(
            access_mode="loopback",
            lan_https=None,
            observed_at=_NOW,
        )

    async def search_status(self, context: OwnerRequestContext) -> SearchStatusV1:
        self._record("search_status", context)
        return SearchStatusV1(
            schema_version="1.0",
            cloud_state="ONLINE_ALLOWED",
            mode=SearchModeSummaryV1(
                schema_version="1.0",
                web_mode="controlled",
                reason_code="search_authorized",
                controlled_available=True,
                experimental_available=False,
                source_cap=8,
                pass_cap=1,
                experimental_expires_at=None,
            ),
            health="healthy",
            provider_review_version="provider-review-v1",
            provider_review_age_seconds=60,
            pricing_version="pricing-v1",
            search_tool_version="web-search-v1",
            reserved_cost_micro_sgd=2_000,
            actual_cost_micro_sgd=1_000,
            citation_status="validated",
            latest_receipt_id=None,
            observed_at=_NOW,
            valid_until=_NOW + timedelta(seconds=30),
        )

    async def passkeys(self, context: OwnerRequestContext) -> PasskeyListView:
        self._record("passkeys", context)
        return PasskeyListView(passkeys=())

    async def profile(self, context: OwnerRequestContext, profile_id: UUID) -> ProfileView:
        self._record("profile", context)
        self.arguments["profile"] = profile_id
        return ProfileView(
            profile_id=profile_id,
            profile_class=ProfileClass.ADULT,
            display_label="Adult profile",
            active=True,
            consent_health="ok",
            updated_at=_NOW,
            created_at=_NOW - timedelta(days=1),
            revoked_at=None,
        )

    async def consents(self, context: OwnerRequestContext, profile_id: UUID) -> ConsentListView:
        self._record("consents", context)
        self.arguments["consents"] = profile_id
        return ConsentListView(profile_id=profile_id, consents=())

    async def enrollment(
        self,
        context: OwnerRequestContext,
        enrollment_id: UUID,
    ) -> EnrollmentView:
        self._record("enrollment", context)
        self.arguments["enrollment"] = enrollment_id
        return EnrollmentView(
            enrollment_id=enrollment_id,
            profile_id=_PROFILE_ID,
            modality="voice",
            state="requested",
            reenrollment_days=180,
            created_at=_NOW,
            expires_at=_NOW + timedelta(minutes=10),
            closed_at=None,
            next_reenrollment_reminder_at=None,
            biometric_hard_expires_at=None,
        )

    async def memory(
        self,
        context: OwnerRequestContext,
        memory_handle: str,
    ) -> OpaqueAdminMemoryView:
        self._record("memory", context)
        self.arguments["memory"] = memory_handle
        return OpaqueAdminMemoryView(
            projection_kind="opaque_admin",
            memory_handle=memory_handle,
            kind="semantic",
            state="active",
            sensitivity_band="personal",
            created_at=_NOW,
            review_at=None,
            expires_at=None,
            storage_impact=MemoryStorageImpactView(
                storage_band="low",
                pending_erasure=False,
            ),
            count_impact=MemoryCountImpactView(
                related_count_band="single",
                pending_lifecycle_actions=0,
            ),
            consent_health=MemoryConsentHealthView(
                state="current",
                next_review_at=_NOW + timedelta(days=30),
            ),
        )

    async def backups(
        self,
        context: OwnerRequestContext,
        filters: BackupFilter,
    ) -> BackupListView:
        self._record("backups", context)
        self.arguments["backups"] = filters
        return BackupListView(items=(), next_cursor=None)

    async def profiles(
        self,
        context: OwnerRequestContext,
        filters: ProfileFilter,
    ) -> ProfileListView:
        self._record("profiles", context)
        self.arguments["profiles"] = filters
        return ProfileListView(profiles=(), next_cursor=None)

    async def memories(
        self,
        context: OwnerRequestContext,
        filters: MemoryFilter,
    ) -> MemoryListView:
        self._record("memories", context)
        self.arguments["memories"] = filters
        return MemoryListView(items=(), next_cursor=None)

    async def approvals(
        self,
        context: OwnerRequestContext,
        filters: ApprovalFilter,
    ) -> ApprovalListView:
        self._record("approvals", context)
        self.arguments["approvals"] = filters
        return ApprovalListView(items=(), next_cursor=None)

    async def search(
        self,
        context: OwnerRequestContext,
        filters: OwnerSearchFilter,
    ) -> OwnerSearchView:
        self._record("search", context)
        self.arguments["search"] = filters
        return OwnerSearchView(
            query=filters.query,
            results=(
                OwnerSearchResultView(
                    result_id="owner_record:profile:adult",
                    kind="owner_record",
                    label="Adult profile",
                    target_route="people-identity",
                    description="Profile record",
                ),
            ),
            truncated=False,
        )

    async def audit(
        self,
        context: OwnerRequestContext,
        filters: AuditFilter,
    ) -> AuditListView:
        self._record("audit", context)
        self.arguments["audit"] = filters
        return AuditListView(items=(), next_cursor=None)


def _read_ports(reads: _Reads) -> OwnerReadPorts:
    return OwnerReadPorts(
        overview_reader=reads.overview,
        provider_list_reader=reads.providers,
        budget_reader=reads.budget,
        reachy_reader=reads.reachy,
        offline_capability_reader=reads.offline,
        privacy_reader=reads.privacy,
        access_config_reader=reads.access,
        passkey_list_reader=reads.passkeys,
        profile_reader=reads.profile,
        consent_list_reader=reads.consents,
        enrollment_reader=reads.enrollment,
        memory_reader=reads.memory,
        backup_list_reader=reads.backups,
        profile_list_reader=reads.profiles,
        memory_list_reader=reads.memories,
        approval_list_reader=reads.approvals,
        owner_search_reader=reads.search,
        search_status_reader=reads.search_status,
        audit_list_reader=reads.audit,
    )


def _read_ports_with_override(
    reads: _Reads,
    *,
    name: str,
    reader: _ReadOverride,
) -> OwnerReadPorts:
    return OwnerReadPorts(
        overview_reader=cast(OverviewReader, reader) if name == "overview" else reads.overview,
        provider_list_reader=cast(ProviderListReader, reader)
        if name == "providers"
        else reads.providers,
        budget_reader=cast(BudgetReader, reader) if name == "budget" else reads.budget,
        reachy_reader=cast(ReachyReader, reader) if name == "reachy" else reads.reachy,
        offline_capability_reader=cast(OfflineCapabilityReader, reader)
        if name == "offline"
        else reads.offline,
        privacy_reader=cast(PrivacyReader, reader) if name == "privacy" else reads.privacy,
        access_config_reader=cast(AccessConfigReader, reader) if name == "access" else reads.access,
        passkey_list_reader=reads.passkeys,
        profile_reader=reads.profile,
        consent_list_reader=reads.consents,
        enrollment_reader=reads.enrollment,
        memory_reader=reads.memory,
        backup_list_reader=reads.backups,
        profile_list_reader=reads.profiles,
        memory_list_reader=reads.memories,
        approval_list_reader=reads.approvals,
        owner_search_reader=cast(OwnerSearchReader, reader) if name == "search" else reads.search,
        search_status_reader=(
            cast(SearchStatusReader, reader) if name == "search_status" else reads.search_status
        ),
        audit_list_reader=reads.audit,
    )


def _dependencies(
    *,
    login: _Login,
    sessions: _Sessions,
    reads: OwnerReadPorts,
    boundary: OwnerApiBoundaryConfig | None = None,
) -> OwnerAppDependencies:
    selected_boundary = boundary or OwnerApiBoundaryConfig(
        access_mode="loopback",
        allowed_host="127.0.0.1:8787",
        allowed_origin="http://127.0.0.1:8787",
    )
    return OwnerAppDependencies(
        boundary=selected_boundary,
        auth=OwnerAuthPorts(
            login=login,
            loopback_proofs=_Proofs(),
            sessions=sessions,
        ),
        reads=reads,
    )


def _app() -> tuple[OwnerApiApplication, _Login, _Sessions, _Reads]:
    login = _Login()
    sessions = _Sessions()
    reads = _Reads()
    dependencies = _dependencies(
        login=login,
        sessions=sessions,
        reads=_read_ports(reads),
    )
    return create_owner_app(dependencies), login, sessions, reads


def _app_with_read_ports(read_ports: OwnerReadPorts) -> OwnerApiApplication:
    login = _Login()
    sessions = _Sessions()
    return create_owner_app(
        _dependencies(
            login=login,
            sessions=sessions,
            reads=read_ports,
        )
    )


async def _request(
    app: OwnerApiApplication,
    method: str,
    path: str,
    *,
    client_host: str = "127.0.0.1",
    headers: dict[str, str] | None = None,
    content: bytes | None = None,
    json: object | None = None,
) -> httpx.Response:
    transport = httpx.ASGITransport(app=app, client=(client_host, 47_000))
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://127.0.0.1:8787",
    ) as client:
        return await client.request(
            method,
            path,
            headers=headers,
            content=content,
            json=json,
        )


def _owner_headers(*, proof: str = _PROOF) -> dict[str, str]:
    return {
        "Authorization": f"Tuntun {_TOKEN}",
        "DPoP": proof,
    }


@pytest.mark.asyncio
async def test_owner_app_composes_boundary_and_passkey_login() -> None:
    app, login, _sessions, _reads = _app()

    response = await _request(
        app,
        "POST",
        "/api/v1/auth/login/passkey/options",
        headers={"Origin": "http://127.0.0.1:8787"},
        json={},
    )

    assert response.status_code == 200
    assert login.option_calls == 1
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["content-security-policy"].startswith("default-src 'self'")
    assert "set-cookie" not in response.headers


@pytest.mark.asyncio
async def test_owner_app_rejects_missing_origin_and_wrong_peer_before_login_port() -> None:
    app, login, _sessions, _reads = _app()

    missing_origin = await _request(
        app,
        "POST",
        "/api/v1/auth/login/passkey/options",
        json={},
    )
    wrong_peer = await _request(
        app,
        "POST",
        "/api/v1/auth/login/passkey/options",
        client_host="127.0.0.2",
        headers={"Origin": "http://127.0.0.1:8787"},
        json={},
    )

    assert missing_origin.status_code == 403
    assert wrong_peer.status_code == 403
    assert login.option_calls == 0


@pytest.mark.asyncio
async def test_owner_app_validation_errors_are_generic_and_no_store() -> None:
    app, login, _sessions, _reads = _app()
    sentinel = "do-not-reflect-private-input"

    response = await _request(
        app,
        "POST",
        "/api/v1/auth/login/passkey/options",
        headers={"Origin": "http://127.0.0.1:8787"},
        json={"unexpected": sentinel},
    )

    assert response.status_code == 422
    assert response.json() == {"status": "invalid"}
    assert sentinel not in response.text
    assert response.headers["cache-control"] == "no-store"
    assert login.option_calls == 0


@pytest.mark.asyncio
async def test_owner_app_composes_authenticated_logout_and_rotated_nonce() -> None:
    app, _login, sessions, _reads = _app()

    response = await _request(
        app,
        "POST",
        "/api/v1/auth/logout",
        headers={
            "Origin": "http://127.0.0.1:8787",
            "Authorization": f"Tuntun {_TOKEN}",
            "DPoP": _PROOF,
        },
    )

    assert response.status_code == 204
    assert response.content == b""
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert response.headers["cache-control"] == "no-store"
    assert sessions.revoked == [_TOKEN]


@pytest.mark.asyncio
async def test_owner_app_has_no_http_docs_or_schema_routes() -> None:
    app, _login, _sessions, _reads = _app()

    docs = await _request(app, "GET", "/docs")
    schema = await _request(app, "GET", "/openapi.json")

    assert docs.status_code == 404
    assert schema.status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize(("name", "path"), _READ_ROUTE_CASES)
async def test_owner_read_routes_delegate_exact_verified_context(
    name: str,
    path: str,
) -> None:
    app, login, _sessions, reads = _app()

    response = await _request(app, "GET", path, headers=_owner_headers())

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert login.option_calls == 0
    context = reads.contexts[name]
    assert type(context) is OwnerRequestContext
    assert context.principal == _principal()
    assert context.lan_origin_generation is None


@pytest.mark.asyncio
@pytest.mark.parametrize(("name", "path", "_schema_path"), _ENTITY_READ_ROUTE_CASES)
async def test_owner_entity_read_routes_delegate_exact_verified_context(
    name: str,
    path: str,
    _schema_path: str,
) -> None:
    app, login, _sessions, reads = _app()

    response = await _request(app, "GET", path, headers=_owner_headers())

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert login.option_calls == 0
    context = reads.contexts[name]
    assert type(context) is OwnerRequestContext
    assert context.principal == _principal()
    assert context.lan_origin_generation is None
    if name in {"profile", "consents"}:
        assert reads.arguments[name] == _PROFILE_ID
    elif name == "enrollment":
        assert reads.arguments[name] == _ENROLLMENT_ID
    elif name == "memory":
        assert reads.arguments[name] == _MEMORY_HANDLE


@pytest.mark.asyncio
@pytest.mark.parametrize(("name", "path"), _FILTERED_READ_ROUTE_CASES)
async def test_owner_filtered_read_routes_delegate_default_filter(
    name: str,
    path: str,
) -> None:
    app, _login, _sessions, reads = _app()

    response = await _request(app, "GET", path, headers=_owner_headers())

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert name in reads.contexts
    filters = reads.arguments[name]
    expected_types = {
        "profiles": ProfileFilter,
        "memories": MemoryFilter,
        "approvals": ApprovalFilter,
        "audit": AuditFilter,
        "backups": BackupFilter,
    }
    assert type(filters) is expected_types[name]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("name", "path", "expected"),
    (
        (
            "profiles",
            "/api/v1/profiles?profile_class=adult&active=true&limit=20&cursor=abcdefghijklmnop",
            ProfileFilter(
                profile_class=ProfileClass.ADULT,
                active=True,
                limit=20,
                cursor="abcdefghijklmnop",
            ),
        ),
        (
            "memories",
            f"/api/v1/memories?profile_id={_PROFILE_ID}"
            "&kinds=semantic&kinds=policy&states=active&states=expired"
            "&sensitivity_bands=personal&consent_health=current"
            "&created_after=2026-09-01T00:00:00Z"
            "&created_before=2026-09-02T00:00:00Z"
            "&review_before=2026-09-03T00:00:00Z"
            "&expires_before=2026-09-04T00:00:00Z&limit=25&cursor=cursor_1",
            MemoryFilter(
                profile_id=_PROFILE_ID,
                kinds=("semantic", "policy"),
                states=("active", "expired"),
                sensitivity_bands=("personal",),
                consent_health=("current",),
                created_after=datetime(2026, 9, 1, tzinfo=UTC),
                created_before=datetime(2026, 9, 2, tzinfo=UTC),
                review_before=datetime(2026, 9, 3, tzinfo=UTC),
                expires_before=datetime(2026, 9, 4, tzinfo=UTC),
                limit=25,
                cursor="cursor_1",
            ),
        ),
        (
            "approvals",
            "/api/v1/approvals?state=pending&kind=memory&risk=high"
            "&limit=30&cursor=abcdefghijklmnop",
            ApprovalFilter(
                state="pending",
                kind="memory",
                risk="high",
                limit=30,
                cursor="abcdefghijklmnop",
            ),
        ),
        (
            "audit",
            "/api/v1/audit?categories=auth&categories=memory"
            "&outcomes=allowed&outcomes=redacted"
            "&occurred_after=2026-09-01T00:00:00Z"
            "&occurred_before=2026-09-02T00:00:00Z"
            "&limit=40&cursor=curh_v1_abcdefghijkl",
            AuditFilter(
                categories=("auth", "memory"),
                outcomes=("allowed", "redacted"),
                occurred_after=datetime(2026, 9, 1, tzinfo=UTC),
                occurred_before=datetime(2026, 9, 2, tzinfo=UTC),
                limit=40,
                cursor="curh_v1_abcdefghijkl",
            ),
        ),
    ),
)
async def test_owner_filtered_reads_delegate_exact_canonical_filter(
    name: str,
    path: str,
    expected: object,
) -> None:
    app, _login, _sessions, reads = _app()

    response = await _request(app, "GET", path, headers=_owner_headers())

    assert response.status_code == 200
    assert type(reads.arguments[name]) is type(expected)
    assert reads.arguments[name] == expected


@pytest.mark.asyncio
async def test_owner_memory_filter_accepts_all_five_unique_consent_states() -> None:
    app, _login, _sessions, reads = _app()
    consent_states = ("blocked", "current", "review_due", "stale", "unavailable")
    query = "&".join(f"consent_health={state}" for state in consent_states)

    response = await _request(
        app,
        "GET",
        f"/api/v1/memories?{query}",
        headers=_owner_headers(),
    )

    assert response.status_code == 200
    filters = cast(MemoryFilter, reads.arguments["memories"])
    assert type(filters) is MemoryFilter
    assert filters.consent_health == consent_states


@pytest.mark.asyncio
async def test_owner_app_exposes_fail_closed_capabilities_and_delegates_server_search() -> None:
    app, _login, _sessions, reads = _app()

    capabilities_response = await _request(
        app,
        "GET",
        "/api/v1/capabilities",
        headers=_owner_headers(),
    )
    search_response = await _request(
        app,
        "GET",
        "/api/v1/search?query=Adult&limit=2",
        headers=_owner_headers(),
    )

    assert capabilities_response.status_code == 200
    capabilities = capabilities_response.json()
    assert capabilities["access_mode"] == "loopback"
    assert "/api/v1/search" in capabilities["read_paths"]
    assert capabilities["mutation_paths"] == []
    assert capabilities["event_stream_paths"] == []
    assert capabilities["lan_https_available"] is False
    assert capabilities["owner_search_available"] is True
    assert capabilities["feature_manifest_available"] is False
    assert search_response.status_code == 200
    assert search_response.json()["results"][0]["kind"] == "owner_record"
    assert reads.arguments["search"].query == "Adult"
    assert reads.arguments["search"].limit == 2


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("name", "path"),
    (
        ("profiles", "/api/v1/profiles?limit=050"),
        ("profiles", "/api/v1/profiles?active=1"),
        ("profiles", "/api/v1/profiles?limit=10&limit=20"),
        ("profiles", "/api/v1/profiles?unknown=private-query-sentinel"),
        (
            "memories",
            "/api/v1/memories?profile_id=AAAAAAAA-0000-4000-8000-000000000001",
        ),
        ("memories", "/api/v1/memories?kinds=semantic&kinds=semantic"),
        (
            "memories",
            "/api/v1/memories?consent_health=blocked&consent_health=current"
            "&consent_health=review_due&consent_health=stale"
            "&consent_health=unavailable&consent_health=current",
        ),
        ("memories", "/api/v1/memories?created_after=2026-09-01"),
        (
            "memories",
            "/api/v1/memories?created_after=2026-09-02T00:00:00Z"
            "&created_before=2026-09-01T00:00:00Z",
        ),
        ("approvals", "/api/v1/approvals?state=unknown"),
        ("audit", "/api/v1/audit?categories=auth&categories=auth"),
        (
            "audit",
            "/api/v1/audit?occurred_after=2026-09-02T00:00:00Z"
            "&occurred_before=2026-09-01T00:00:00Z",
        ),
    ),
)
async def test_owner_filtered_reads_reject_noncanonical_or_invalid_query_before_reader(
    name: str,
    path: str,
) -> None:
    app, _login, _sessions, reads = _app()

    response = await _request(app, "GET", path, headers=_owner_headers())

    assert response.status_code == 422
    assert response.json() in (
        {"status": "invalid"},
        {"detail": {"code": "owner_read_request_invalid"}},
    )
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert "private-query-sentinel" not in response.text
    assert name not in reads.contexts


@pytest.mark.asyncio
@pytest.mark.parametrize(("name", "path"), _FILTERED_READ_ROUTE_CASES)
async def test_owner_filtered_reads_reject_body_before_reader(name: str, path: str) -> None:
    app, _login, _sessions, reads = _app()

    response = await _request(
        app,
        "GET",
        path,
        headers=_owner_headers(),
        content=b'{"private":"filtered-body-sentinel"}',
    )

    assert response.status_code == 422
    assert response.json() == {"detail": {"code": "owner_read_request_invalid"}}
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert "filtered-body-sentinel" not in response.text
    assert name not in reads.contexts


@pytest.mark.asyncio
async def test_owner_filtered_read_revalidates_session_before_result_publication() -> None:
    app, _login, sessions, reads = _app()
    sessions.reject_current_principal_after = 2

    response = await _request(
        app,
        "GET",
        "/api/v1/profiles?active=true",
        headers=_owner_headers(),
    )

    assert "profiles" in reads.contexts
    assert sessions.current_principal_calls == 2
    assert response.status_code == 401
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["dpop-nonce"] == _NEXT_NONCE


@pytest.mark.asyncio
async def test_owner_filtered_read_subclass_result_fails_closed() -> None:
    reads = _Reads()

    class _ProfileListSubclass(ProfileListView):
        pass

    async def wrong_profiles(
        context: OwnerRequestContext,
        filters: ProfileFilter,
    ) -> ProfileListView:
        await reads.profiles(context, filters)
        return _ProfileListSubclass(profiles=(), next_cursor=None)

    app = _app_with_read_ports(replace(_read_ports(reads), profile_list_reader=wrong_profiles))

    response = await _request(
        app,
        "GET",
        "/api/v1/profiles",
        headers=_owner_headers(),
    )

    assert response.status_code == 503
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["dpop-nonce"] == _NEXT_NONCE


@pytest.mark.asyncio
async def test_owner_filtered_reads_accept_exact_nonempty_item_models() -> None:
    reads = _Reads()

    async def exact_profiles(
        context: OwnerRequestContext,
        filters: ProfileFilter,
    ) -> ProfileListView:
        await reads.profiles(context, filters)
        return ProfileListView(
            profiles=(
                ProfileSummaryView(
                    profile_id=_PROFILE_ID,
                    profile_class=ProfileClass.ADULT,
                    display_label="Adult profile",
                    active=True,
                    consent_health="ok",
                    updated_at=_NOW,
                ),
            ),
            next_cursor=None,
        )

    async def exact_memories(
        context: OwnerRequestContext,
        filters: MemoryFilter,
    ) -> MemoryListView:
        await reads.memories(context, filters)
        memory = await reads.memory(context, _MEMORY_HANDLE)
        return MemoryListView(items=(memory,), next_cursor=None)

    async def exact_approvals(
        context: OwnerRequestContext,
        filters: ApprovalFilter,
    ) -> ApprovalListView:
        await reads.approvals(context, filters)
        return ApprovalListView(
            items=(
                ApprovalSummaryView(
                    approval_id="appr_abcdefghijkl",
                    kind="memory",
                    state="pending",
                    risk="medium",
                    sensitivity="moderate",
                    summary="Review memory proposal",
                    created_at=_NOW,
                    reviewed_at=None,
                    expires_at=_NOW + timedelta(minutes=5),
                    storage_impact="low",
                    count_impact="single",
                    consent_health="ok",
                    requires_step_up=True,
                ),
            ),
            next_cursor=None,
        )

    async def exact_audit(
        context: OwnerRequestContext,
        filters: AuditFilter,
    ) -> AuditListView:
        await reads.audit(context, filters)
        return AuditListView(
            items=(
                AuditEventSummaryView(
                    audit_handle="audh_v1_abcdefghijkl",
                    occurred_at=_NOW,
                    category="auth",
                    outcome="allowed",
                    reason_code="owner_login",
                    integrity_state="verified",
                    public_hash_hex="1" * 64,
                ),
            ),
            next_cursor=None,
        )

    cases = (
        (
            "/api/v1/profiles",
            replace(_read_ports(reads), profile_list_reader=exact_profiles),
        ),
        (
            "/api/v1/memories",
            replace(_read_ports(reads), memory_list_reader=exact_memories),
        ),
        (
            "/api/v1/approvals",
            replace(_read_ports(reads), approval_list_reader=exact_approvals),
        ),
        (
            "/api/v1/audit",
            replace(_read_ports(reads), audit_list_reader=exact_audit),
        ),
    )

    for path, ports in cases:
        response = await _request(
            _app_with_read_ports(ports),
            "GET",
            path,
            headers=_owner_headers(),
        )

        assert response.status_code == 200


def _body_memory_projection(memory_handle: str, private_value: str) -> MemoryBodyView:
    return MemoryBodyView(
        projection_kind="authorized_body",
        memory_handle=memory_handle,
        kind="semantic",
        state="active",
        audience="subject_private",
        sensitivity="personal",
        created_at=_NOW,
        review_at=None,
        expires_at=None,
        storage_impact=MemoryStorageImpactView(storage_band="low", pending_erasure=False),
        count_impact=MemoryCountImpactView(
            related_count_band="single",
            pending_lifecycle_actions=0,
        ),
        consent_health=MemoryConsentHealthView(
            state="current",
            next_review_at=_NOW + timedelta(days=30),
        ),
        content=SemanticMemoryContentView(
            kind="semantic",
            subject="owner",
            predicate="remembers",
            object=private_value,
        ),
    )


@pytest.mark.asyncio
async def test_owner_memory_list_rejects_bypass_constructed_body_without_leakage() -> None:
    reads = _Reads()
    private_value = "memory-list-private-sentinel"

    async def body_memories(
        context: OwnerRequestContext,
        filters: MemoryFilter,
    ) -> MemoryListView:
        await reads.memories(context, filters)
        body = _body_memory_projection(_MEMORY_HANDLE, private_value)
        return MemoryListView.model_construct(items=(body,), next_cursor=None)

    app = _app_with_read_ports(replace(_read_ports(reads), memory_list_reader=body_memories))
    response = await _request(app, "GET", "/api/v1/memories", headers=_owner_headers())

    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert private_value not in response.text


@pytest.mark.asyncio
async def test_owner_memory_detail_still_returns_an_authorized_body_projection() -> None:
    reads = _Reads()
    private_value = "memory-detail-private-sentinel"

    async def body_memory(
        context: OwnerRequestContext,
        memory_handle: str,
    ) -> MemoryBodyView:
        reads._record("memory", context)
        reads.arguments["memory"] = memory_handle
        return _body_memory_projection(memory_handle, private_value)

    app = _app_with_read_ports(replace(_read_ports(reads), memory_reader=body_memory))
    response = await _request(
        app,
        "GET",
        f"/api/v1/memories/{_MEMORY_HANDLE}",
        headers=_owner_headers(),
    )

    assert response.status_code == 200
    assert response.json()["projection_kind"] == "authorized_body"
    assert response.json()["content"]["object"] == private_value


@pytest.mark.asyncio
async def test_owner_memory_detail_rejects_exact_body_with_mismatched_content_kind() -> None:
    reads = _Reads()
    private_value = "memory-kind-mismatch-private-sentinel"

    async def invalid_body_memory(
        context: OwnerRequestContext,
        memory_handle: str,
    ) -> MemoryBodyView:
        reads._record("memory", context)
        reads.arguments["memory"] = memory_handle
        body = _body_memory_projection(memory_handle, private_value)
        values = body.model_dump(mode="python")
        values["kind"] = "preference"
        values["content"] = body.content
        return MemoryBodyView.model_construct(**values)

    app = _app_with_read_ports(replace(_read_ports(reads), memory_reader=invalid_body_memory))
    response = await _request(
        app,
        "GET",
        f"/api/v1/memories/{_MEMORY_HANDLE}",
        headers=_owner_headers(),
    )

    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert private_value not in response.text


@pytest.mark.asyncio
async def test_owner_memory_list_rejects_exact_item_with_invalid_nested_impact() -> None:
    reads = _Reads()
    private_value = "memory-impact-private-sentinel"

    async def invalid_memories(
        context: OwnerRequestContext,
        filters: MemoryFilter,
    ) -> MemoryListView:
        await reads.memories(context, filters)
        item = await reads.memory(context, _MEMORY_HANDLE)
        values = item.model_dump(mode="python")
        values["storage_impact"] = MemoryStorageImpactView.model_construct(
            storage_band=private_value,
            pending_erasure=False,
        )
        invalid_item = OpaqueAdminMemoryView.model_construct(**values)
        return MemoryListView.model_construct(items=(invalid_item,), next_cursor=None)

    app = _app_with_read_ports(replace(_read_ports(reads), memory_list_reader=invalid_memories))
    response = await _request(app, "GET", "/api/v1/memories", headers=_owner_headers())

    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert private_value not in response.text


@pytest.mark.asyncio
async def test_owner_memory_list_rejects_exact_result_when_real_equality_raises() -> None:
    reads = _Reads()
    private_value = "memory-equality-private-sentinel"

    async def malformed_memories(
        context: OwnerRequestContext,
        filters: MemoryFilter,
    ) -> MemoryListView:
        await reads.memories(context, filters)
        result = MemoryListView(items=(), next_cursor=private_value)
        object.__delattr__(result, "__pydantic_extra__")
        return result

    app = _app_with_read_ports(replace(_read_ports(reads), memory_list_reader=malformed_memories))
    response = await _request(app, "GET", "/api/v1/memories", headers=_owner_headers())

    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert private_value not in response.text


@pytest.mark.asyncio
async def test_owner_memory_detail_rejects_exact_body_missing_required_field() -> None:
    reads = _Reads()
    private_value = "memory-missing-field-private-sentinel"

    async def incomplete_body_memory(
        context: OwnerRequestContext,
        memory_handle: str,
    ) -> MemoryBodyView:
        reads._record("memory", context)
        reads.arguments["memory"] = memory_handle
        body = _body_memory_projection(memory_handle, private_value)
        values = body.model_dump(mode="python")
        values["content"] = body.content
        del values["audience"]
        return MemoryBodyView.model_construct(**values)

    app = _app_with_read_ports(replace(_read_ports(reads), memory_reader=incomplete_body_memory))
    response = await _request(
        app,
        "GET",
        f"/api/v1/memories/{_MEMORY_HANDLE}",
        headers=_owner_headers(),
    )

    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert private_value not in response.text


@pytest.mark.asyncio
async def test_owner_memory_detail_rejects_exact_body_missing_handle() -> None:
    reads = _Reads()
    private_value = "memory-missing-handle-private-sentinel"

    async def missing_handle_memory(
        context: OwnerRequestContext,
        memory_handle: str,
    ) -> MemoryBodyView:
        reads._record("memory", context)
        reads.arguments["memory"] = memory_handle
        body = _body_memory_projection(memory_handle, private_value)
        values = body.model_dump(mode="python")
        values["content"] = body.content
        del values["memory_handle"]
        return MemoryBodyView.model_construct(**values)

    app = _app_with_read_ports(replace(_read_ports(reads), memory_reader=missing_handle_memory))
    response = await _request(
        app,
        "GET",
        f"/api/v1/memories/{_MEMORY_HANDLE}",
        headers=_owner_headers(),
    )

    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert private_value not in response.text


@pytest.mark.asyncio
async def test_owner_filtered_read_rejects_subclassed_list_item() -> None:
    reads = _Reads()

    class _ProfileSummarySubclass(ProfileSummaryView):
        private_detail: str

    async def wrong_profiles(
        context: OwnerRequestContext,
        filters: ProfileFilter,
    ) -> ProfileListView:
        await reads.profiles(context, filters)
        return ProfileListView(
            profiles=(
                _ProfileSummarySubclass(
                    profile_id=_PROFILE_ID,
                    profile_class=ProfileClass.ADULT,
                    display_label="Adult profile",
                    active=True,
                    consent_health="ok",
                    updated_at=_NOW,
                    private_detail="list-item-private-sentinel",
                ),
            ),
            next_cursor=None,
        )

    app = _app_with_read_ports(replace(_read_ports(reads), profile_list_reader=wrong_profiles))

    response = await _request(
        app,
        "GET",
        "/api/v1/profiles",
        headers=_owner_headers(),
    )

    assert response.status_code == 503
    assert "list-item-private-sentinel" not in response.text


def test_owner_filtered_read_openapi_has_exact_query_authority() -> None:
    app, _login, _sessions, _reads = _app()
    expected_names = {
        "/api/v1/profiles": {"profile_class", "active", "limit", "cursor"},
        "/api/v1/memories": {
            "profile_id",
            "kinds",
            "states",
            "sensitivity_bands",
            "consent_health",
            "created_after",
            "created_before",
            "review_before",
            "expires_before",
            "limit",
            "cursor",
        },
        "/api/v1/approvals": {"state", "kind", "risk", "limit", "cursor"},
        "/api/v1/audit": {
            "categories",
            "outcomes",
            "occurred_after",
            "occurred_before",
            "limit",
            "cursor",
        },
        "/api/v1/backups": {"cursor"},
    }

    schema = app.openapi()

    for path, names in expected_names.items():
        operation = schema["paths"][path]["get"]
        assert "requestBody" not in operation
        parameters = operation["parameters"]
        assert {parameter["name"] for parameter in parameters} == names
        assert {parameter["in"] for parameter in parameters} == {"query"}
        assert all(parameter["required"] is False for parameter in parameters)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("name", "path"),
    (
        ("profile", "/api/v1/profiles/AAAAAAAA-0000-4000-8000-000000000001"),
        ("consents", "/api/v1/profiles/not-a-uuid/consents"),
        ("enrollment", "/api/v1/identity/enrollments/not-a-uuid"),
        ("memory", "/api/v1/memories/memh_v1_short"),
    ),
)
async def test_owner_entity_reads_reject_noncanonical_identifiers_before_reader(
    name: str,
    path: str,
) -> None:
    app, _login, _sessions, reads = _app()

    response = await _request(app, "GET", path, headers=_owner_headers())

    assert response.status_code == 422
    assert response.json() == {"status": "invalid"}
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert name not in reads.contexts


@pytest.mark.asyncio
@pytest.mark.parametrize(("name", "path", "_schema_path"), _ENTITY_READ_ROUTE_CASES)
async def test_owner_entity_reads_reject_query_and_body_before_reader(
    name: str,
    path: str,
    _schema_path: str,
) -> None:
    app, _login, _sessions, reads = _app()

    query_response = await _request(
        app,
        "GET",
        f"{path}?debug=true",
        headers=_owner_headers(),
    )
    body_response = await _request(
        app,
        "GET",
        path,
        headers=_owner_headers(),
        content=b'{"private":"do-not-reflect"}',
    )

    assert query_response.status_code == 422
    assert body_response.status_code == 422
    for response in (query_response, body_response):
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["dpop-nonce"] == _NEXT_NONCE
        assert "debug" not in response.text
        assert "do-not-reflect" not in response.text
    assert name not in reads.contexts


@pytest.mark.asyncio
async def test_owner_entity_read_revalidates_session_before_result_publication() -> None:
    app, _login, sessions, reads = _app()
    sessions.reject_current_principal_after = 2

    response = await _request(
        app,
        "GET",
        f"/api/v1/profiles/{_PROFILE_ID}",
        headers=_owner_headers(),
    )

    assert "profile" in reads.contexts
    assert sessions.current_principal_calls == 2
    assert response.status_code == 401
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert "Adult profile" not in response.text


@pytest.mark.asyncio
async def test_owner_consent_read_revalidates_session_after_nested_validation() -> None:
    app, _login, sessions, reads = _app()
    sessions.reject_current_principal_after = 2

    response = await _request(
        app,
        "GET",
        f"/api/v1/profiles/{_PROFILE_ID}/consents",
        headers=_owner_headers(),
    )

    assert "consents" in reads.contexts
    assert sessions.current_principal_calls == 2
    assert response.status_code == 401
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert str(_PROFILE_ID) not in response.text


@pytest.mark.asyncio
async def test_owner_entity_read_wrong_result_fails_closed_without_leakage() -> None:
    reads = _Reads()
    sentinel = "entity-result-private-sentinel"

    async def wrong_profile(
        context: OwnerRequestContext,
        profile_id: UUID,
    ) -> ProfileView:
        reads._record("profile", context)
        reads.arguments["profile"] = profile_id
        return cast(ProfileView, {"private": sentinel})

    app = _app_with_read_ports(replace(_read_ports(reads), profile_reader=wrong_profile))

    response = await _request(
        app,
        "GET",
        f"/api/v1/profiles/{_PROFILE_ID}",
        headers=_owner_headers(),
    )

    assert response.status_code == 503
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert sentinel not in response.text


@pytest.mark.asyncio
async def test_owner_memory_read_rejects_subclassed_projection() -> None:
    reads = _Reads()

    class _MemorySubclass(OpaqueAdminMemoryView):
        pass

    async def subclassed_memory(
        context: OwnerRequestContext,
        memory_handle: str,
    ) -> OpaqueAdminMemoryView:
        exact = await reads.memory(context, memory_handle)
        return _MemorySubclass.model_validate(exact.model_dump(mode="python"))

    app = _app_with_read_ports(replace(_read_ports(reads), memory_reader=subclassed_memory))

    response = await _request(
        app,
        "GET",
        f"/api/v1/memories/{_MEMORY_HANDLE}",
        headers=_owner_headers(),
    )

    assert response.status_code == 503
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["dpop-nonce"] == _NEXT_NONCE


@pytest.mark.asyncio
async def test_owner_entity_reads_reject_cross_resource_result_substitution() -> None:
    reads = _Reads()
    other_uuid = UUID("cccccccc-0000-4000-8000-000000000001")
    other_memory = "memh_v1_qrstuvwxyzabcdef"

    async def wrong_profile(
        context: OwnerRequestContext,
        profile_id: UUID,
    ) -> ProfileView:
        del profile_id
        return await reads.profile(context, other_uuid)

    async def wrong_consents(
        context: OwnerRequestContext,
        profile_id: UUID,
    ) -> ConsentListView:
        del profile_id
        return await reads.consents(context, other_uuid)

    async def wrong_enrollment(
        context: OwnerRequestContext,
        enrollment_id: UUID,
    ) -> EnrollmentView:
        del enrollment_id
        return await reads.enrollment(context, other_uuid)

    async def wrong_memory(
        context: OwnerRequestContext,
        memory_handle: str,
    ) -> OpaqueAdminMemoryView:
        del memory_handle
        return await reads.memory(context, other_memory)

    cases = (
        (
            f"/api/v1/profiles/{_PROFILE_ID}",
            replace(_read_ports(reads), profile_reader=wrong_profile),
        ),
        (
            f"/api/v1/profiles/{_PROFILE_ID}/consents",
            replace(_read_ports(reads), consent_list_reader=wrong_consents),
        ),
        (
            f"/api/v1/identity/enrollments/{_ENROLLMENT_ID}",
            replace(_read_ports(reads), enrollment_reader=wrong_enrollment),
        ),
        (
            f"/api/v1/memories/{_MEMORY_HANDLE}",
            replace(_read_ports(reads), memory_reader=wrong_memory),
        ),
    )

    for path, ports in cases:
        response = await _request(
            _app_with_read_ports(ports),
            "GET",
            path,
            headers=_owner_headers(),
        )

        assert response.status_code == 503
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["dpop-nonce"] == _NEXT_NONCE
        assert str(other_uuid) not in response.text
        assert other_memory not in response.text


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "malformation",
    (
        "nested_dict",
        "nested_subclass",
        "list",
        "missing_time",
        "bad_state",
        "duplicate",
        "extra_field",
        "equality",
    ),
)
async def test_owner_consent_read_rejects_malformed_nested_projection(malformation: str) -> None:
    reads = _Reads()
    sentinel = "consent-private-result-sentinel"

    async def malformed_consents(context: OwnerRequestContext, profile_id: UUID) -> ConsentListView:
        reads._record("consents", context)
        row = ConsentView(
            purpose=ConsentPurpose.FACE,
            state="granted",
            display_text=sentinel,
            granted_at=_NOW,
            updated_at=_NOW,
        )
        items: object = (row,)
        if malformation == "nested_dict":
            items = (row.model_dump(mode="python"),)
        elif malformation == "nested_subclass":

            class Subclass(ConsentView):
                pass

            items = (Subclass.model_validate(row.model_dump(mode="python")),)
        elif malformation == "list":
            items = [row]
        elif malformation == "missing_time":
            object.__delattr__(row, "updated_at")
        elif malformation == "bad_state":
            items = (row.model_copy(update={"state": "secret-unrecognized-state"}),)
        elif malformation == "duplicate":
            items = (row, row)
        elif malformation == "extra_field":
            row.__dict__["private_result"] = sentinel
        result = ConsentListView.model_construct(profile_id=profile_id, consents=items)
        if malformation == "equality":
            object.__delattr__(result, "__pydantic_extra__")
        return result

    app = _app_with_read_ports(replace(_read_ports(reads), consent_list_reader=malformed_consents))
    response = await _request(
        app, "GET", f"/api/v1/profiles/{_PROFILE_ID}/consents", headers=_owner_headers()
    )
    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert sentinel not in response.text


def test_owner_entity_read_openapi_has_only_exact_path_authority() -> None:
    app, _login, _sessions, _reads = _app()

    schema = app.openapi()

    for _name, _path, schema_path in _ENTITY_READ_ROUTE_CASES:
        operation = schema["paths"][schema_path]["get"]
        assert "requestBody" not in operation
        parameters = operation.get("parameters", [])
        if "{" not in schema_path:
            assert parameters == []
            continue
        assert len(parameters) == 1
        assert parameters[0]["in"] == "path"
        assert parameters[0]["required"] is True
        assert parameters[0]["name"] in {"profile_id", "enrollment_id", "memory_id"}
        parameter_schema = parameters[0]["schema"]
        assert parameter_schema["type"] == "string"
        if parameters[0]["name"] == "memory_id":
            assert parameter_schema["minLength"] == 16
            assert parameter_schema["maxLength"] == 128
            assert parameter_schema["pattern"] == "^memh_v1_[A-Za-z0-9_]+$"
        else:
            assert parameter_schema["format"] == "uuid"


@pytest.mark.asyncio
async def test_owner_read_revalidates_session_after_read_before_publication() -> None:
    app, _login, sessions, reads = _app()
    sessions.reject_current_principal_after = 2

    response = await _request(
        app,
        "GET",
        "/api/v1/overview",
        headers=_owner_headers(),
    )

    assert "overview" in reads.contexts
    assert sessions.current_principal_calls == 2
    assert response.status_code == 401
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert "profile_count" not in response.text


@pytest.mark.asyncio
@pytest.mark.parametrize("revoked", (False, True))
async def test_offline_finalizes_only_after_terminal_owner_revalidation(revoked: bool) -> None:
    from tuntun_core.api.operational_read_dtos import OwnerOfflineStatusView
    from tuntun_core.api.owner_offline_read import OwnerOfflineReadResult

    sessions = _Sessions()
    if revoked:
        sessions.reject_current_principal_after = 2
    finalization_calls: list[int] = []

    def finalize() -> OwnerOfflineStatusView:
        finalization_calls.append(sessions.current_principal_calls)
        return OwnerOfflineStatusView(
            state="ready",
            initialization_state="ready",
            offline_asr_available=True,
            privacy_closed=False,
            asr_observed_at=_NOW,
            observed_at=_NOW,
            prompt_catalog_version="guest-1",
            prompt_tests=OFFLINE_PROMPT_TEST_REGISTRY,
        )

    async def offline(context: OwnerRequestContext) -> OwnerOfflineReadResult:
        assert sessions.current_principal_calls == 1
        return OwnerOfflineReadResult(finalize=finalize)

    app = create_owner_app(
        _dependencies(
            login=_Login(),
            sessions=sessions,
            reads=replace(_read_ports(_Reads()), offline_capability_reader=offline),
        )
    )
    response = await _request(app, "GET", "/api/v1/offline", headers=_owner_headers())
    assert response.status_code == (401 if revoked else 200)
    assert finalization_calls == ([] if revoked else [2])
    assert response.headers["cache-control"] == "no-store"
    if not revoked:
        assert response.json()["initialization_state"] == "ready"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "kind",
    (
        "exception",
        "dict",
        "legacy",
        "constructed",
        "extra",
        "envelope",
        "subclass",
        "nested_extra",
        "nested_value",
    ),
)
async def test_offline_finalizer_rejects_malformed_results_without_leakage(kind: str) -> None:
    from tuntun_core.api.operational_read_dtos import OwnerOfflineStatusView
    from tuntun_core.api.owner_offline_read import OwnerOfflineReadResult

    def finalize() -> OwnerOfflineStatusView:
        if kind == "exception":
            raise RuntimeError("private-offline-detail")
        if kind == "dict":
            return cast(OwnerOfflineStatusView, {"private": "private-offline-detail"})
        if kind == "legacy":
            return cast(
                OwnerOfflineStatusView,
                OfflineCapabilityView(
                    state="ready",
                    offline_asr_available=True,
                    prompt_catalog_version="guest-1",
                    prompt_tests=OFFLINE_PROMPT_TEST_REGISTRY,
                    updated_at=_NOW,
                ),
            )
        view = OwnerOfflineStatusView(
            state="ready",
            initialization_state="ready",
            offline_asr_available=True,
            privacy_closed=False,
            asr_observed_at=_NOW,
            observed_at=_NOW,
            prompt_catalog_version="guest-1",
            prompt_tests=OFFLINE_PROMPT_TEST_REGISTRY,
        )
        if kind == "constructed":
            return view.model_copy(update={"offline_asr_available": "true"})
        if kind == "subclass":

            class Subclass(OwnerOfflineStatusView):
                pass

            return Subclass(**view.model_dump())
        if kind in {"nested_extra", "nested_value"}:
            option = OFFLINE_PROMPT_TEST_REGISTRY[0].model_copy()
            if kind == "nested_extra":
                option.__dict__["private"] = "private-offline-detail"
            else:

                class NonString:
                    def __eq__(self, other: object) -> bool:
                        return True

                option.__dict__["catalog_version"] = NonString()
            return view.model_copy(
                update={"prompt_tests": (option, *OFFLINE_PROMPT_TEST_REGISTRY[1:])}
            )
        view.__dict__["private"] = "private-offline-detail"
        return view

    async def offline(context: OwnerRequestContext) -> OwnerOfflineReadResult:
        result = OwnerOfflineReadResult(finalize=finalize)
        if kind == "envelope":
            object.__setattr__(result, "finalize", "private-offline-detail")
        return result

    app = _app_with_read_ports(replace(_read_ports(_Reads()), offline_capability_reader=offline))
    response = await _request(app, "GET", "/api/v1/offline", headers=_owner_headers())
    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
    assert "private-offline-detail" not in response.text


@pytest.mark.asyncio
@pytest.mark.parametrize("stage", ("reader", "finalizer"))
async def test_offline_cancellation_is_not_an_unavailable_response(stage: str) -> None:
    import asyncio

    def finalize() -> OwnerOfflineStatusView:
        raise asyncio.CancelledError()

    async def offline(context: OwnerRequestContext) -> OwnerOfflineReadResult:
        if stage == "reader":
            raise asyncio.CancelledError()
        return OwnerOfflineReadResult(finalize=finalize)

    app = _app_with_read_ports(replace(_read_ports(_Reads()), offline_capability_reader=offline))
    with pytest.raises(asyncio.CancelledError):
        await _request(app, "GET", "/api/v1/offline", headers=_owner_headers())


@pytest.mark.asyncio
async def test_offline_rejects_async_finalizer_without_executing_it() -> None:
    calls: list[str] = []

    async def finalize() -> OwnerOfflineStatusView:
        calls.append("unexpected async work")
        raise AssertionError("must not execute")

    async def offline(context: OwnerRequestContext) -> OwnerOfflineReadResult:
        return OwnerOfflineReadResult(finalize=cast(object, finalize))  # type: ignore[arg-type]

    app = _app_with_read_ports(replace(_read_ports(_Reads()), offline_capability_reader=offline))
    response = await _request(app, "GET", "/api/v1/offline", headers=_owner_headers())
    assert response.status_code == 503
    assert calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize(("name", "path"), _READ_ROUTE_CASES)
async def test_owner_read_routes_reject_query_and_body_before_reader_invocation(
    name: str,
    path: str,
) -> None:
    app, _login, _sessions, reads = _app()

    query_response = await _request(
        app,
        "GET",
        f"{path}?debug=true",
        headers=_owner_headers(),
    )
    body_response = await _request(
        app,
        "GET",
        path,
        headers=_owner_headers(),
        content=b'{"debug":true}',
    )

    assert query_response.status_code == 422
    assert query_response.headers["cache-control"] == "no-store"
    assert query_response.headers["dpop-nonce"] == _NEXT_NONCE
    assert "debug" not in query_response.text
    assert body_response.status_code == 422
    assert body_response.headers["cache-control"] == "no-store"
    assert body_response.headers["dpop-nonce"] == _NEXT_NONCE
    assert "debug" not in body_response.text
    assert name not in reads.contexts


@pytest.mark.asyncio
async def test_owner_read_body_rejection_runs_after_body_bound_dpop_verification() -> None:
    app, _login, _sessions, reads = _app()

    response = await _request(
        app,
        "GET",
        "/api/v1/overview",
        headers=_owner_headers(proof="proof.invalid"),
        content=b'{"debug":true}',
    )

    assert response.status_code == 401
    assert response.headers["cache-control"] == "no-store"
    assert "dpop-nonce" not in response.headers
    assert "overview" not in reads.contexts


def test_owner_read_routes_expose_no_request_body_or_query_authority() -> None:
    app, _login, _sessions, _reads = _app()

    schema = app.openapi()

    for _name, path in _READ_ROUTE_CASES:
        path_schema = schema["paths"][path]
        assert set(path_schema) == {"get"}
        operation = path_schema["get"]
        assert "requestBody" not in operation
        assert operation.get("parameters", []) == []


def test_owner_app_requires_exact_read_port_bundle() -> None:
    with pytest.raises(TypeError, match="owner read ports"):
        _dependencies(
            login=_Login(),
            sessions=_Sessions(),
            reads=cast(OwnerReadPorts, object()),
        )


def test_owner_read_ports_accept_null_or_exact_boundary_metadata() -> None:
    reads = _Reads()
    ordinary = _read_ports(reads)
    boundary = OwnerApiBoundaryConfig(
        access_mode="loopback",
        allowed_host="127.0.0.1:8787",
        allowed_origin="http://127.0.0.1:8787",
    )
    bound = replace(ordinary, bound_boundary=boundary)

    assert ordinary.bound_boundary is None
    assert bound.bound_boundary is boundary


def test_owner_read_ports_reject_wrong_type_boundary_metadata() -> None:
    with pytest.raises(TypeError, match="boundary metadata"):
        replace(
            _read_ports(_Reads()),
            bound_boundary=cast(OwnerApiBoundaryConfig, object()),
        )


def test_owner_app_accepts_matching_read_boundary_identity_without_source_reads() -> None:
    reads = _Reads()
    boundary = OwnerApiBoundaryConfig(
        access_mode="loopback",
        allowed_host="127.0.0.1:8787",
        allowed_origin="http://127.0.0.1:8787",
    )
    dependencies = _dependencies(
        login=_Login(),
        sessions=_Sessions(),
        reads=replace(_read_ports(reads), bound_boundary=boundary),
        boundary=boundary,
    )

    create_owner_app(dependencies)

    assert reads.contexts == {}


def test_owner_app_rejects_equal_but_distinct_read_boundary() -> None:
    app_boundary = OwnerApiBoundaryConfig(
        access_mode="loopback",
        allowed_host="127.0.0.1:8787",
        allowed_origin="http://127.0.0.1:8787",
    )
    reads_boundary = OwnerApiBoundaryConfig(
        access_mode="loopback",
        allowed_host="127.0.0.1:8787",
        allowed_origin="http://127.0.0.1:8787",
    )
    assert reads_boundary == app_boundary
    assert reads_boundary is not app_boundary

    with pytest.raises(ValueError, match="boundary metadata"):
        _dependencies(
            login=_Login(),
            sessions=_Sessions(),
            reads=replace(
                _read_ports(_Reads()),
                bound_boundary=reads_boundary,
            ),
            boundary=app_boundary,
        )


@pytest.mark.asyncio
async def test_matching_read_boundary_metadata_does_not_bypass_owner_authentication() -> None:
    reads = _Reads()
    boundary = OwnerApiBoundaryConfig(
        access_mode="loopback",
        allowed_host="127.0.0.1:8787",
        allowed_origin="http://127.0.0.1:8787",
    )
    app = create_owner_app(
        _dependencies(
            login=_Login(),
            sessions=_Sessions(),
            reads=replace(_read_ports(reads), bound_boundary=boundary),
            boundary=boundary,
        )
    )

    response = await _request(app, "GET", "/api/v1/reachy")

    assert response.status_code == 401
    assert "reachy" not in reads.contexts


@pytest.mark.asyncio
@pytest.mark.parametrize(("name", "path"), _READ_ROUTE_CASES)
async def test_owner_read_route_wrong_port_bundle_fails_closed_without_detail_leakage(
    name: str,
    path: str,
) -> None:
    app, _login, _sessions, _reads = _app()
    sentinel = f"wrong-port-bundle-leak-{name}"

    class _WrongReadPorts:
        def __repr__(self) -> str:
            return sentinel

    app._inner.state.owner_read_ports = cast(OwnerReadPorts, _WrongReadPorts())

    response = await _request(
        app,
        "GET",
        path,
        headers=_owner_headers(),
    )

    assert response.status_code == 503
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert sentinel not in response.text


@pytest.mark.asyncio
@pytest.mark.parametrize(("name", "path"), _READ_ROUTE_CASES)
@pytest.mark.parametrize("failure_kind", ("dict", "exception"))
async def test_owner_read_route_wrong_result_fails_closed_without_detail_leakage(
    name: str,
    path: str,
    failure_kind: str,
) -> None:
    reads = _Reads()
    sentinel = f"wrong-result-leak-{name}"

    async def wrong_result(context: OwnerRequestContext) -> object:
        reads._record(name, context)
        if failure_kind == "dict":
            return {"private": sentinel}
        raise RuntimeError(sentinel)

    async def wrong_overview(context: OwnerRequestContext) -> OverviewView:
        return cast(OverviewView, await wrong_result(context))

    async def wrong_providers(context: OwnerRequestContext) -> OwnerProviderListView:
        return cast(OwnerProviderListView, await wrong_result(context))

    async def wrong_budget(context: OwnerRequestContext) -> OwnerBudgetView:
        return cast(OwnerBudgetView, await wrong_result(context))

    async def wrong_reachy(context: OwnerRequestContext) -> OwnerReachyStatusView:
        return cast(OwnerReachyStatusView, await wrong_result(context))

    async def wrong_offline(context: OwnerRequestContext) -> OwnerOfflineReadResult:
        return cast(OwnerOfflineReadResult, await wrong_result(context))

    async def wrong_privacy(context: OwnerRequestContext) -> OwnerPrivacyReadResult:
        return cast(OwnerPrivacyReadResult, await wrong_result(context))

    async def wrong_access(context: OwnerRequestContext) -> OwnerAccessStatusView:
        return cast(OwnerAccessStatusView, await wrong_result(context))

    async def wrong_search_status(context: OwnerRequestContext) -> SearchStatusV1:
        return cast(SearchStatusV1, await wrong_result(context))

    overrides: dict[str, _ReadOverride] = {
        "overview": wrong_overview,
        "providers": wrong_providers,
        "budget": wrong_budget,
        "reachy": wrong_reachy,
        "offline": wrong_offline,
        "privacy": wrong_privacy,
        "access": wrong_access,
        "search_status": wrong_search_status,
    }

    app = _app_with_read_ports(
        _read_ports_with_override(
            reads,
            name=name,
            reader=overrides[name],
        )
    )

    response = await _request(
        app,
        "GET",
        path,
        headers=_owner_headers(),
    )

    assert response.status_code == 503
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert sentinel not in response.text


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("name", "path"),
    (
        ("providers", "/api/v1/providers"),
        ("budget", "/api/v1/budget"),
    ),
)
async def test_owner_provider_budget_reads_reject_legacy_mutation_dtos(
    name: str,
    path: str,
) -> None:
    reads = _Reads()

    async def legacy_providers(context: OwnerRequestContext) -> OwnerProviderListView:
        reads._record("providers", context)
        return cast(OwnerProviderListView, ProviderListView())

    async def legacy_budget(context: OwnerRequestContext) -> OwnerBudgetView:
        reads._record("budget", context)
        return cast(
            OwnerBudgetView,
            BudgetView(
                generated_at=_NOW,
                month_key="2026-09",
                timezone="Asia/Singapore",
                soft_limit_micros_sgd=100_000_000,
                hard_limit_micros_sgd=150_000_000,
                spent_micros_sgd=1_000_000,
                reserved_micros_sgd=2_000_000,
                projected_micros_sgd=3_000_000,
                state="ok",
                provider_review_state="current",
                pricing_state="current",
                updated_at=_NOW,
            ),
        )

    readers: dict[str, _ReadOverride] = {
        "providers": legacy_providers,
        "budget": legacy_budget,
    }
    app = _app_with_read_ports(_read_ports_with_override(reads, name=name, reader=readers[name]))

    response = await _request(app, "GET", path, headers=_owner_headers())

    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert name in reads.contexts


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("name", "path"),
    (
        ("reachy", "/api/v1/reachy"),
        ("access", "/api/v1/access"),
    ),
)
async def test_owner_operational_reads_reject_legacy_mutation_dtos(
    name: str,
    path: str,
) -> None:
    reads = _Reads()

    async def legacy_reachy(context: OwnerRequestContext) -> OwnerReachyStatusView:
        reads._record("reachy", context)
        return cast(
            OwnerReachyStatusView,
            ReachyView(
                state="ready",
                ready=True,
                privacy_blocked=False,
                gesture_tests=REACHY_GESTURE_TEST_REGISTRY,
                updated_at=_NOW,
            ),
        )

    async def legacy_access(context: OwnerRequestContext) -> OwnerAccessStatusView:
        reads._record("access", context)
        return cast(
            OwnerAccessStatusView,
            AccessConfigView(
                access_mode="loopback",
                lan_https=None,
                updated_at=_NOW,
            ),
        )

    readers: dict[str, _ReadOverride] = {
        "reachy": legacy_reachy,
        "access": legacy_access,
    }
    app = _app_with_read_ports(_read_ports_with_override(reads, name=name, reader=readers[name]))

    response = await _request(app, "GET", path, headers=_owner_headers())

    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "owner_read_unavailable"}}
    assert name in reads.contexts


@pytest.mark.asyncio
async def test_owner_read_route_subclass_result_fails_closed_without_detail_leakage() -> None:
    reads = _Reads()
    sentinel = "subclass-result-leak"

    class _OverviewSubclass(OverviewView):
        pass

    async def wrong_overview(context: OwnerRequestContext) -> OverviewView:
        reads._record("overview", context)
        return _OverviewSubclass(
            generated_at=_NOW,
            profile_count=2,
            active_profile_count=2,
            consent_health="ok",
            pending_operation_count=0,
        )

    app = _app_with_read_ports(
        OwnerReadPorts(
            overview_reader=wrong_overview,
            provider_list_reader=reads.providers,
            budget_reader=reads.budget,
            reachy_reader=reads.reachy,
            offline_capability_reader=reads.offline,
            privacy_reader=reads.privacy,
            access_config_reader=reads.access,
            passkey_list_reader=reads.passkeys,
            profile_reader=reads.profile,
            consent_list_reader=reads.consents,
            enrollment_reader=reads.enrollment,
            memory_reader=reads.memory,
            backup_list_reader=reads.backups,
            profile_list_reader=reads.profiles,
            memory_list_reader=reads.memories,
            approval_list_reader=reads.approvals,
            audit_list_reader=reads.audit,
            owner_search_reader=reads.search,
            search_status_reader=reads.search_status,
        )
    )

    response = await _request(
        app,
        "GET",
        "/api/v1/overview",
        headers=_owner_headers(),
    )

    assert response.status_code == 503
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["dpop-nonce"] == _NEXT_NONCE
    assert sentinel not in response.text


def test_owner_app_rejects_lan_mode_until_lan_auth_is_composed() -> None:
    with pytest.raises(ValueError, match="loopback"):
        OwnerAppDependencies(
            boundary=OwnerApiBoundaryConfig(
                access_mode="lan_https",
                allowed_host="tuntun.home.arpa:8443",
                allowed_origin="https://tuntun.home.arpa:8443",
            ),
            auth=OwnerAuthPorts(login=None, loopback_proofs=None, sessions=None),
            reads=_read_ports(_Reads()),
        )


def test_owner_app_schema_identity_and_protected_read_inventory_are_exact() -> None:
    app, _login, _sessions, _reads = _app()

    schema = app.openapi()

    assert schema["info"] == {"title": "Tuntun Owner API", "version": "1.0.0"}
    assert set(schema["paths"]) == {
        "/api/v1/access",
        "/api/v1/auth/login/passkey/options",
        "/api/v1/auth/login/passkey/verify",
        "/api/v1/auth/logout",
        "/api/v1/auth/step-up/confirmation",
        "/api/v1/auth/step-up/passkey/options",
        "/api/v1/auth/step-up/passkey/verify",
        "/api/v1/auth/step-up/pin",
        "/api/v1/budget",
        "/api/v1/backups",
        "/api/v1/profiles",
        "/api/v1/memories",
        "/api/v1/approvals",
        "/api/v1/audit",
        "/api/v1/capabilities",
        "/api/v1/credentials/passkeys",
        "/api/v1/credentials/passkeys/{credential_id}",
        "/api/v1/credentials/passkeys/registration/options",
        "/api/v1/credentials/passkeys/registration/verify",
        "/api/v1/credentials/pin",
        "/api/v1/credentials/recovery-codes",
        "/api/v1/downloads/{one_time_token}",
        "/api/v1/identity/enrollments/{enrollment_id}",
        "/api/v1/memories/{memory_id}",
        "/api/v1/offline",
        "/api/v1/overview",
        "/api/v1/privacy",
        "/api/v1/profiles/{profile_id}",
        "/api/v1/profiles/{profile_id}/consents",
        "/api/v1/profiles/{profile_id}/exports",
        "/api/v1/providers",
        "/api/v1/reachy",
        "/api/v1/search",
        "/api/v1/search/status",
        "/api/v1/status/events",
    }
    status_response = schema["paths"]["/api/v1/status/events"]["get"]["responses"]["200"]
    assert set(status_response["content"]) == {"text/event-stream"}
    assert status_response["content"]["text/event-stream"]["schema"] == {"type": "string"}
    download_response = schema["paths"]["/api/v1/downloads/{one_time_token}"]["get"]["responses"][
        "200"
    ]
    assert set(download_response["content"]) == {
        "application/json",
        "application/octet-stream",
    }
    assert download_response["content"]["application/json"]["schema"] == {
        "additionalProperties": True,
        "type": "object",
    }
    assert download_response["content"]["application/octet-stream"]["schema"] == {
        "format": "binary",
        "type": "string",
    }
    token = next(
        item
        for item in schema["paths"]["/api/v1/downloads/{one_time_token}"]["get"]["parameters"]
        if item["name"] == "one_time_token"
    )
    assert token["schema"] == {
        "maxLength": 512,
        "minLength": 32,
        "pattern": "^[A-Za-z0-9_-]+$",
        "title": "One Time Token",
        "type": "string",
    }
