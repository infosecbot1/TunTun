from __future__ import annotations

import base64
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID

import httpx
import pytest
from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.api.auth_dtos import (
    LoopbackOrLanSessionView,
    PasskeyAssertionRequest,
    PasskeyOptionsRequest,
    PasskeyOptionsView,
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
from tuntun_core.api.owner_admin_dtos import BudgetView, ProviderListView
from tuntun_core.api.owner_app import OwnerApiApplication, OwnerAppDependencies, create_owner_app
from tuntun_core.api.owner_auth import (
    LoopbackProofRequest,
    LoopbackProofVerification,
    OwnerAuthPorts,
    OwnerRequestContext,
)
from tuntun_core.api.owner_reads import (
    AccessConfigReader,
    BudgetReader,
    OfflineCapabilityReader,
    OverviewReader,
    OwnerReadPorts,
    PrivacyReader,
    ProviderListReader,
    ReachyReader,
)
from tuntun_core.api.profile_consent_dtos import OverviewView

type _ReadOverride = (
    OverviewReader
    | ProviderListReader
    | BudgetReader
    | ReachyReader
    | OfflineCapabilityReader
    | PrivacyReader
    | AccessConfigReader
)

_NOW = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
_TOKEN = "tkn_" + ("a" * 39)
_NONCE = "nonce_" + ("b" * 43)
_NEXT_NONCE = "next_" + ("c" * 43)
_PROOF = "proof." + ("d" * 64)
_READ_ROUTE_CASES = (
    ("overview", "/api/v1/overview"),
    ("providers", "/api/v1/providers"),
    ("budget", "/api/v1/budget"),
    ("reachy", "/api/v1/reachy"),
    ("offline", "/api/v1/offline"),
    ("privacy", "/api/v1/privacy"),
    ("access", "/api/v1/access"),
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

    async def providers(self, context: OwnerRequestContext) -> ProviderListView:
        self._record("providers", context)
        return ProviderListView()

    async def budget(self, context: OwnerRequestContext) -> BudgetView:
        self._record("budget", context)
        return BudgetView(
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
        )

    async def reachy(self, context: OwnerRequestContext) -> ReachyView:
        self._record("reachy", context)
        return ReachyView(
            state="ready",
            ready=True,
            privacy_blocked=False,
            gesture_tests=REACHY_GESTURE_TEST_REGISTRY,
            updated_at=_NOW,
        )

    async def offline(self, context: OwnerRequestContext) -> OfflineCapabilityView:
        self._record("offline", context)
        return OfflineCapabilityView(
            state="ready",
            offline_asr_available=True,
            prompt_catalog_version="guest-1",
            prompt_tests=OFFLINE_PROMPT_TEST_REGISTRY,
            updated_at=_NOW,
        )

    async def privacy(self, context: OwnerRequestContext) -> PrivacyView:
        self._record("privacy", context)
        return PrivacyView(
            state="inactive",
            local_authority_closed=False,
            edge_acknowledged=False,
            missing_acknowledgements=(),
            updated_at=_NOW,
        )

    async def access(self, context: OwnerRequestContext) -> AccessConfigView:
        self._record("access", context)
        return AccessConfigView(access_mode="loopback", lan_https=None, updated_at=_NOW)


def _read_ports(reads: _Reads) -> OwnerReadPorts:
    return OwnerReadPorts(
        overview_reader=reads.overview,
        provider_list_reader=reads.providers,
        budget_reader=reads.budget,
        reachy_reader=reads.reachy,
        offline_capability_reader=reads.offline,
        privacy_reader=reads.privacy,
        access_config_reader=reads.access,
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
    )


def _dependencies(
    *,
    login: _Login,
    sessions: _Sessions,
    reads: OwnerReadPorts,
) -> OwnerAppDependencies:
    return OwnerAppDependencies(
        boundary=OwnerApiBoundaryConfig(
            access_mode="loopback",
            allowed_host="127.0.0.1:8787",
            allowed_origin="http://127.0.0.1:8787",
        ),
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

    async def wrong_providers(context: OwnerRequestContext) -> ProviderListView:
        return cast(ProviderListView, await wrong_result(context))

    async def wrong_budget(context: OwnerRequestContext) -> BudgetView:
        return cast(BudgetView, await wrong_result(context))

    async def wrong_reachy(context: OwnerRequestContext) -> ReachyView:
        return cast(ReachyView, await wrong_result(context))

    async def wrong_offline(context: OwnerRequestContext) -> OfflineCapabilityView:
        return cast(OfflineCapabilityView, await wrong_result(context))

    async def wrong_privacy(context: OwnerRequestContext) -> PrivacyView:
        return cast(PrivacyView, await wrong_result(context))

    async def wrong_access(context: OwnerRequestContext) -> AccessConfigView:
        return cast(AccessConfigView, await wrong_result(context))

    overrides: dict[str, _ReadOverride] = {
        "overview": wrong_overview,
        "providers": wrong_providers,
        "budget": wrong_budget,
        "reachy": wrong_reachy,
        "offline": wrong_offline,
        "privacy": wrong_privacy,
        "access": wrong_access,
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


def test_owner_app_schema_identity_and_initial_route_inventory_are_exact() -> None:
    app, _login, _sessions, _reads = _app()

    schema = app.openapi()

    assert schema["info"] == {"title": "Tuntun Owner API", "version": "1.0.0"}
    assert set(schema["paths"]) == {
        "/api/v1/access",
        "/api/v1/auth/login/passkey/options",
        "/api/v1/auth/login/passkey/verify",
        "/api/v1/auth/logout",
        "/api/v1/budget",
        "/api/v1/offline",
        "/api/v1/overview",
        "/api/v1/privacy",
        "/api/v1/providers",
        "/api/v1/reachy",
    }
