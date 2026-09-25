from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID, uuid4

import httpx
import pytest
import tuntun_core.bootstrap.container as container_module
from fastapi.routing import APIRoute
from tuntun_contracts.budget import BudgetReconciliationRequest
from tuntun_contracts.identity import IdentityDecision, IdentityStatus, PersonaProjection
from tuntun_contracts.ports import TurnInput, TurnOutput
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_contracts.search import CitationInspection
from tuntun_core.adapters.sqlcipher.search_status_repository import SqlSearchStatusRepository
from tuntun_core.api.app import create_app
from tuntun_core.api.dependencies import SimulatedGuestAppDependencies
from tuntun_core.bootstrap.container import ControlledSearchProductionRuntime, ProductionContainer
from tuntun_core.config.paths import ApplicationPaths
from tuntun_core.offline.local_asr import LocalAsrRecognizer
from tuntun_core.services.budget.guard import BudgetGuard
from tuntun_core.services.personalized_turn_context import (
    ProviderTurnContext,
    TranscribedTurn,
    provider_messages_sha256,
)
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker
from tuntun_core.services.providers.attempts import TransientProviderError
from tuntun_core.services.providers.search_capability_probe import SearchAdapterRegistry
from tuntun_core.services.resilience import build_production_resilience_runtime
from tuntun_core.services.search.active_tasks import SearchFirstPassTaskCanceller
from tuntun_core.services.search.provider_execution import SearchProviderExecutionAuthority
from tuntun_core.services.search.route_authorization import (
    SearchActiveTaskRegistry,
    SearchRouteTurnLifecycle,
)
from tuntun_core.services.search.status_lifecycle import SearchStatusLifecycle
from tuntun_core.services.search.status_writes import _SearchStatusBridge
from tuntun_core.services.search.workflow import (
    AttemptBackedSearchOrchestratorFactory,
    ControlledSearchWorkflow,
    InMemoryCitationRegistryManager,
    ProviderContextSearchIntentBuilder,
)
from tuntun_core.services.sessions.manager import SessionAdmission, SessionRejected
from tuntun_core.services.sessions.manager import SessionManager as RealSessionManager
from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator
from tuntun_core.workflows.conversation import (
    SYNTHETIC_NO_PROVIDER_TRANSPORT,
    ProviderEgressAuthorizer,
)
from tuntun_testing.fake_clock import FakeClock
from tuntun_testing.openai_runtime_identity import install_test_openai_runtime_identity

from tests.integration.search.test_search_status_budget_writes import (  # noqa: F401
    database,
    route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
__all__ = ["database", "route_clock"]


class _Readiness:
    def __init__(self) -> None:
        self.calls = 0
        self.error: BaseException | None = None

    def require_ready(self) -> None:
        self.calls += 1
        if self.error is not None:
            raise self.error


class _Budget:
    def __init__(self) -> None:
        self.reconciliations: list[BudgetReconciliationRequest] = []

    async def reconcile_turn(
        self,
        request: BudgetReconciliationRequest,
    ) -> tuple[()]:
        self.reconciliations.append(request)
        return ()


class _Reachy:
    def __init__(self) -> None:
        self.stopped_turns: list[UUID | None] = []

    async def stop_all(self, turn_id: UUID | None) -> SafetyReceipt:
        self.stopped_turns.append(turn_id)
        return SafetyReceipt(
            turn_id=turn_id,
            playback_stopped=True,
            motion_stopped=True,
            buffers_cleared=True,
        )


class _SessionManager:
    def __init__(self) -> None:
        self.opens: list[tuple[UUID, UUID, UUID | None]] = []
        self.ended_context_sessions: list[UUID] = []
        self.rejection: SessionRejected | None = None

    async def open(
        self,
        household_id: UUID,
        turn_id: UUID,
        *,
        context_session_id: UUID | None = None,
    ) -> SessionAdmission:
        self.opens.append((household_id, turn_id, context_session_id))
        if self.rejection is not None:
            raise self.rejection
        return SessionAdmission(
            household_id=household_id,
            turn_id=turn_id,
            context_session_id=context_session_id,
        )

    async def end_context_session(self, context_session_id: UUID) -> bool:
        self.ended_context_sessions.append(context_session_id)
        return True


class _Workflow:
    def __init__(self) -> None:
        self.turns: list[TurnInput] = []
        self.outcome = "completed"
        self.error: BaseException | None = None

    async def run(self, turn: TurnInput) -> TurnOutput:
        self.turns.append(turn)
        if self.error is not None:
            raise self.error
        return TurnOutput(turn_id=turn.turn_id, outcome=self.outcome)


class _CompletedAudio:
    async def consume_once(self, turn: TurnInput) -> bytes:
        del turn
        return b"RIFFsynthetic"


class _Ports:
    def __init__(self) -> None:
        self.events: list[str] = []

    async def start(self, turn_id: UUID) -> None:
        del turn_id
        self.events.append("ports.start")

    async def transcribe(self, wav_bytes: bytes) -> TranscribedTurn:
        assert wav_bytes == b"RIFFsynthetic"
        self.events.append("ports.transcribe")
        return TranscribedTurn(text="namaste", stt_language="hi")

    async def guest_identity(self) -> str:
        raise AssertionError("production route must not use legacy guest identity")

    async def generate(self, context: ProviderTurnContext) -> str:
        assert "Reply in Romanized Hindi" in context.messages[0]["content"]
        assert context.messages[1]["content"] == "namaste"
        self.events.append("ports.generate")
        return "namaste ji"

    async def synthesize(self, answer: str) -> bytes:
        assert answer == "namaste ji"
        self.events.append("ports.synthesize")
        return b"pcm"

    async def play(self, turn_id: UUID, pcm: bytes) -> None:
        del turn_id
        assert pcm == b"pcm"
        self.events.append("ports.play")

    async def finish(self, turn_id: UUID) -> None:
        del turn_id
        self.events.append("ports.finish")


class _LanguagePorts:
    def __init__(self, transcripts: tuple[TranscribedTurn, ...]) -> None:
        self._transcripts = list(transcripts)
        self.reply_modes: list[str] = []

    async def start(self, turn_id: UUID) -> None:
        del turn_id

    async def transcribe(self, wav_bytes: bytes) -> TranscribedTurn:
        assert wav_bytes == b"RIFFsynthetic"
        return self._transcripts.pop(0)

    async def guest_identity(self) -> str:
        raise AssertionError("production route must not use legacy guest identity")

    async def generate(self, context: ProviderTurnContext) -> str:
        self.reply_modes.append(context.reply_mode)
        return "safe answer"

    async def synthesize(self, answer: str) -> bytes:
        assert answer == "safe answer"
        return b"pcm"

    async def play(self, turn_id: UUID, pcm: bytes) -> None:
        del turn_id
        assert pcm == b"pcm"

    async def finish(self, turn_id: UUID) -> None:
        del turn_id


class _Startup:
    def __init__(self, process_lease: object) -> None:
        self.process_lease = process_lease


class _Core:
    def __init__(self, clock: FakeClock) -> None:
        self.clock = clock


class _AsyncUow:
    async def __aenter__(self) -> _AsyncUow:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: object | None,
    ) -> bool:
        del exc_type, exc, traceback
        return False

    async def run_sync(self, fn):
        raise AssertionError("production composition test must not open SQLCipher")

    async def commit(self) -> None:
        raise AssertionError("production composition test must not commit SQLCipher")

    async def rollback(self) -> None:
        raise AssertionError("production composition test must not rollback SQLCipher")

    def signal_after_commit(self, name: str) -> None:
        del name
        raise AssertionError("production composition test must not signal SQLCipher")


class _AsyncUowFactory:
    def __call__(self) -> _AsyncUow:
        return _AsyncUow()


class _SearchBudgetGuard:
    async def reserve(self, request: object) -> object:
        del request
        raise AssertionError("production composition test must not reserve budget")

    async def release_unsent(self, *args: object, **kwargs: object) -> None:
        del args, kwargs
        raise AssertionError("production composition test must not release budget")

    async def settle(self, request: object) -> object:
        del request
        raise AssertionError("production composition test must not settle budget")


class _SearchBudgetEvidence:
    def require_pricing_snapshot(self, *args: object, **kwargs: object) -> object:
        del args, kwargs
        raise AssertionError("production composition test must not inspect pricing")


class _SearchRouteAuthorizer:
    async def authorize(self, request: object) -> object:
        del request
        raise AssertionError("production composition test must not authorize cloud route")


class _SearchProviderGateway:
    async def send(self, *args: object, **kwargs: object) -> object:
        del args, kwargs
        raise AssertionError("production composition test must not send provider call")

    async def send_preclaimed(self, *args: object, **kwargs: object) -> object:
        del args, kwargs
        raise AssertionError("production composition test must not send search call")


class _SearchRedactionReceiptRepository:
    async def record(self, receipt: object) -> None:
        del receipt
        raise AssertionError("production composition test must not record redaction")


class _SearchConsentEvidence:
    async def require(self, *args: object, **kwargs: object) -> object:
        del args, kwargs
        raise AssertionError("production composition test must not inspect consent")


class _SearchCore(_Core):
    def __init__(self, clock, factory, catalog, reviews, evidence) -> None:
        super().__init__(clock)
        self.privacy_authority = PrivacyAuthorityStore(uuid4(), observation_clock=clock)
        self.privacy_authority.reopen_after_verified_owner(self.privacy_authority.state_snapshot())
        self.operations = PrivacyOperationTracker(self.privacy_authority)
        self.resilience = build_production_resilience_runtime(
            clock=clock,
            transient_provider_errors=(TransientProviderError,),
        )
        self.sqlcipher_uow_factory = factory
        self.budget_guard = BudgetGuard(
            factory, clock, catalog, reviews, evidence, hard_limit=150_000_000
        )
        self.budget_evidence = evidence
        epoch = self.privacy_authority.state_snapshot().process_epoch
        bridge = _SearchStatusBridge(process_epoch=epoch, clock=clock)
        self.status_graph = dict(
            search_status_lifecycle=SearchStatusLifecycle(epoch),
            search_status_bridge=bridge,
            search_status_repository=SqlSearchStatusRepository(
                budget_evidence=evidence, clock=clock, status=bridge._worker_facet()
            ),
        )
        self.route_authorizer = _SearchRouteAuthorizer()
        self.provider_gateway = _SearchProviderGateway()
        self.redaction_receipt_repository = _SearchRedactionReceiptRepository()


class _SearchIdentityServices:
    def __init__(self) -> None:
        self.consents = object()
        self.consent_evidence = _SearchConsentEvidence()


class _SearchTask1Identity:
    def __init__(self, uow_factory: _AsyncUowFactory) -> None:
        self.uow_factory = uow_factory
        self.identity_services = _SearchIdentityServices()
        self.search_route_revocation_outbox = object()
        self.search_active_tasks = SearchActiveTaskRegistry()


class _IdentityLifecycle:
    def __init__(self, identity: _SearchTask1Identity) -> None:
        self.identity = identity

    def require_ready(self) -> None:
        return None


class _PrivacyAuthority:
    current_generation = 7

    def require_open(self) -> None:
        return None

    def receipt_id_for(self, generation: int) -> UUID:
        assert generation == self.current_generation
        return UUID(int=80_007)


class _PrivacyRuntime:
    def __init__(self, authority) -> None:
        self.authority = authority
        self.lifecycle = _Readiness()


class _ProviderSecrets:
    def __init__(self) -> None:
        self.reads: list[tuple[str, str]] = []

    def get(self, service: str, account: str) -> bytes:
        self.reads.append((service, account))
        assert (service, account) == ("tuntun.provider.openai", "api-v1")
        return b"sk-proj-task6-synthetic-key"

    def set(self, service: str, account: str, value: bytes) -> None:
        raise AssertionError((service, account, value))

    def delete(self, service: str, account: str) -> None:
        raise AssertionError((service, account))

    def exists(self, service: str, account: str) -> bool:
        raise AssertionError((service, account))


def _controlled_search_runtime_identity_for_test(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    name: str,
) -> object:
    monkeypatch.setattr(container_module, "MacOSKeychainSecretProvider", _ProviderSecrets)
    identity = install_test_openai_runtime_identity(
        ApplicationPaths.create(tmp_path / name),
    )
    return identity.reader


class _HeadTransport:
    async def head(self, **kwargs: object) -> object:
        del kwargs
        raise AssertionError("production composition test must not inspect citation link")


class _Identity:
    def __init__(self, subject_id: UUID) -> None:
        self.subject_id = subject_id

    async def require_current_for_turn(self, turn_id: UUID) -> IdentityDecision:
        del turn_id
        return IdentityDecision(
            status=IdentityStatus.VERIFIED,
            subject_id=self.subject_id,
            reason_code="test-verified",
            expires_at=datetime(2026, 8, 27, 0, 5, tzinfo=UTC),
        )


class _Profiles:
    async def get_persona_projection(
        self,
        household_id: UUID,
        subject_id: UUID | None,
        observed_at: datetime,
    ) -> PersonaProjection:
        assert type(household_id) is UUID
        assert type(subject_id) is UUID
        assert observed_at == datetime(2026, 8, 27, tzinfo=UTC)
        return PersonaProjection(
            role="guest",
            context="general",
            tone="neutral",
            depth="brief",
            learning_level="none",
        )


@dataclass(frozen=True, slots=True)
class _ConsentEvidence:
    receipt_id: UUID


@dataclass(frozen=True, slots=True)
class _ProviderRouteDraft:
    household_id: UUID
    subject_id: UUID | None
    session_id: UUID
    required_consent_purposes: tuple[str, ...]
    consent_receipt_ids: tuple[UUID, ...] = ()

    def with_consent_receipt_ids(self, receipt_ids: tuple[UUID, ...]) -> _ProviderRouteDraft:
        return replace(self, consent_receipt_ids=receipt_ids)

    def to_route_authorization_request(self) -> _ProviderRouteDraft:
        return self


class _ProviderRouteDraftSource:
    def __init__(self, draft: _ProviderRouteDraft) -> None:
        self._draft = draft
        self.contexts: list[ProviderTurnContext] = []

    async def provider_route_draft(self, context: ProviderTurnContext) -> _ProviderRouteDraft:
        self.contexts.append(context)
        return self._draft


class _ProviderConsentEvidence:
    def __init__(self, receipt_id: UUID) -> None:
        self.receipt_id = receipt_id
        self.calls: list[tuple[UUID, UUID | None, UUID, tuple[str, ...], datetime]] = []

    async def require(
        self,
        household_id: UUID,
        subject_id: UUID | None,
        session_id: UUID,
        purposes: tuple[str, ...],
        now: datetime,
    ) -> tuple[_ConsentEvidence, ...]:
        self.calls.append((household_id, subject_id, session_id, purposes, now))
        return (_ConsentEvidence(self.receipt_id),)


class _ProviderRouteAuthorizer:
    def __init__(self, expected_receipt_id: UUID) -> None:
        self.expected_receipt_id = expected_receipt_id
        self.requests: list[_ProviderRouteDraft] = []

    async def authorize(self, request: _ProviderRouteDraft) -> object:
        self.requests.append(request)
        if request.consent_receipt_ids != (self.expected_receipt_id,):
            raise PermissionError("consent_required:cloud_reasoning")
        return object()


class _ProviderRouteAuthorizationBinder:
    def __init__(self) -> None:
        self.authorizations: list[object] = []

    async def bind_route_authorization(
        self,
        context: ProviderTurnContext,
        authorization: object,
    ) -> ProviderTurnContext:
        self.authorizations.append(authorization)
        return context


def _provider_egress(
    *,
    receipt_id: UUID | None = None,
    expected_receipt_id: UUID | None = None,
) -> ProviderEgressAuthorizer:
    attached_receipt_id = receipt_id or uuid4()
    return ProviderEgressAuthorizer(
        route_drafts=_ProviderRouteDraftSource(
            _ProviderRouteDraft(
                household_id=uuid4(),
                subject_id=uuid4(),
                session_id=uuid4(),
                required_consent_purposes=("cloud_reasoning",),
            )
        ),
        consent_evidence=_ProviderConsentEvidence(attached_receipt_id),
        route_authorizer=_ProviderRouteAuthorizer(expected_receipt_id or attached_receipt_id),
        binder=_ProviderRouteAuthorizationBinder(),
        clock=FakeClock(datetime(2026, 8, 27, tzinfo=UTC)),
    )


class _Lifecycle:
    def __init__(self, reconciler: object, startup_recovery: _Startup) -> None:
        self.reconciler = reconciler
        self.startup_recovery = startup_recovery
        self.ready = True
        self.calls = 0

    def require_ready(self) -> None:
        self.calls += 1
        if not self.ready:
            raise RuntimeError("private lifecycle detail")


class _OwnedLifecycle(_Lifecycle):
    async def start(self) -> None:
        return None

    async def stop(self) -> None:
        return None


class _ControlledSearch:
    async def decide(self, turn_id: UUID, context: ProviderTurnContext) -> object:
        del turn_id, context
        raise AssertionError("not exercised in production citation-route wiring test")

    async def answer(self, turn_id: UUID, plan: object) -> object:
        del turn_id, plan
        raise AssertionError("not exercised in production citation-route wiring test")

    async def close_turn(self, turn_id: UUID, reason: str) -> None:
        del turn_id, reason
        raise AssertionError("not exercised in production citation-route wiring test")


class _CitationInspection:
    def __init__(self) -> None:
        self.calls: list[tuple[str, UUID, UUID]] = []

    async def inspect(
        self,
        citation_id: str,
        turn_id: UUID,
        session_id: UUID,
    ) -> CitationInspection:
        self.calls.append((citation_id, turn_id, session_id))
        return CitationInspection(
            schema_version="1.0",
            citation_id=citation_id,
            status="validated_copy_only",
            display_url="https://public.example.test/source",
            inspected_at=datetime(2026, 8, 27, tzinfo=UTC),
            expires_at=datetime(2026, 8, 27, 0, 1, tzinfo=UTC),
        )


def _dependencies() -> tuple[SimulatedGuestAppDependencies, _SessionManager, _Workflow, _Readiness]:
    readiness = _Readiness()
    session = _SessionManager()
    workflow = _Workflow()
    deps = SimulatedGuestAppDependencies(
        session_manager=session,
        workflow=workflow,
        household_id=uuid4(),
        device_id=uuid4(),
        loopback_host="127.0.0.1",
        readiness_dependencies=(readiness,),
    )
    return deps, session, workflow, readiness


def _owned_route_names(app) -> set[str]:
    return {route.name for route in app.router.routes if isinstance(route, APIRoute)}


_PRIVATE_INVALID_BODY = b'{"audio":"private"}'
_MAX_ASGI_BODY_BYTES = 4096


async def _asgi_exchange(
    app,
    *,
    client_host: str,
    headers: tuple[tuple[bytes, bytes], ...],
    messages: tuple[dict[str, object], ...],
    raw_headers: object | None = None,
) -> tuple[int, dict[bytes, bytes], bytes, int]:
    sent: list[dict[str, object]] = []
    receive_calls = 0
    pending = list(messages)

    async def receive() -> dict[str, object]:
        nonlocal receive_calls
        receive_calls += 1
        if pending:
            return pending.pop(0)
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict[str, object]) -> None:
        sent.append(message)

    await app(
        {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "path": "/session/simulated-turn",
            "raw_path": b"/session/simulated-turn",
            "query_string": b"",
            "headers": raw_headers if raw_headers is not None else list(headers),
            "client": (client_host, 42_000),
            "server": ("testserver", 80),
        },
        receive,
        send,
    )
    start = next(message for message in sent if message["type"] == "http.response.start")
    body = b"".join(
        message.get("body", b"") for message in sent if message["type"] == "http.response.body"
    )
    return int(start["status"]), dict(start["headers"]), body, receive_calls


@pytest.mark.asyncio
async def test_installed_guest_app_has_only_first_owned_routes() -> None:
    deps, _session, _workflow, _readiness = _dependencies()
    app = create_app(deps)

    assert _owned_route_names(app) == {
        "health.ready",
        "session.simulated_end",
        "session.simulated_turn",
    }
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 42_000))
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        openapi = await client.get("/openapi.json")
        docs = await client.get("/docs")
        slash_redirect = await client.get("/health/ready/")

    assert openapi.status_code == 404
    assert openapi.headers["Cache-Control"] == "no-store"
    assert docs.status_code == 404
    assert docs.headers["Cache-Control"] == "no-store"
    assert slash_redirect.status_code == 404
    assert slash_redirect.headers["Cache-Control"] == "no-store"


@pytest.mark.asyncio
async def test_ready_route_checks_dependencies_each_time_and_never_caches() -> None:
    deps, _session, _workflow, readiness = _dependencies()
    transport = httpx.ASGITransport(app=create_app(deps), client=("127.0.0.1", 42_000))
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        first = await client.get("/health/ready")
        readiness.error = RuntimeError("private unhealthy detail")
        second = await client.get("/health/ready")

    assert first.status_code == 200
    assert first.json() == {"status": "ready"}
    assert first.headers["Cache-Control"] == "no-store"
    assert second.status_code == 503
    assert second.json() == {"status": "unavailable"}
    assert "private unhealthy detail" not in second.text
    assert readiness.calls == 2


@pytest.mark.asyncio
async def test_simulated_turn_is_empty_loopback_only_and_uses_server_side_identity() -> None:
    deps, session, workflow, _readiness = _dependencies()
    transport = httpx.ASGITransport(app=create_app(deps), client=("127.0.0.1", 42_000))
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        rejected = await client.post(
            "/session/simulated-turn",
            json={"household_id": str(uuid4()), "audio": "synthetic-user-content"},
        )
        accepted = await client.post("/session/simulated-turn", json={})

    assert rejected.status_code == 422
    assert accepted.status_code == 200
    assert accepted.headers["Cache-Control"] == "no-store"
    body = accepted.json()
    assert body == {"turn_id": str(workflow.turns[0].turn_id), "outcome": "completed"}
    assert session.opens == [
        (
            deps.household_id,
            workflow.turns[0].turn_id,
            deps.context_session_id,
        )
    ]
    assert workflow.turns == [
        TurnInput(
            turn_id=workflow.turns[0].turn_id,
            household_id=deps.household_id,
            device_id=deps.device_id,
        )
    ]


@pytest.mark.asyncio
async def test_simulated_end_rotates_server_side_context_without_returning_ids() -> None:
    deps, session, workflow, _readiness = _dependencies()
    original_context_session_id = deps.context_session_id
    transport = httpx.ASGITransport(app=create_app(deps), client=("127.0.0.1", 42_000))

    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        ended = await client.post("/session/simulated-end", json={})
        next_turn = await client.post("/session/simulated-turn", json={})

    assert ended.status_code == 200
    assert ended.json() == {"status": "ended"}
    assert str(original_context_session_id) not in ended.text
    assert session.ended_context_sessions == [original_context_session_id]
    assert deps.context_session_id != original_context_session_id
    assert next_turn.status_code == 200
    assert session.opens == [
        (
            deps.household_id,
            workflow.turns[0].turn_id,
            deps.context_session_id,
        )
    ]


@pytest.mark.asyncio
async def test_validation_errors_are_bounded_no_store_and_never_echo_private_input() -> None:
    deps, session, workflow, _readiness = _dependencies()
    transport = httpx.ASGITransport(app=create_app(deps), client=("127.0.0.1", 42_000))
    private = "private-audio-transcript-prompt-sentinel"
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post(
            "/session/simulated-turn",
            json={"audio": private, "transcript": private, "prompt": private},
        )

    assert response.status_code == 422
    assert response.json() == {"status": "invalid"}
    assert response.headers["Cache-Control"] == "no-store"
    assert private not in response.text
    assert session.opens == []
    assert workflow.turns == []


@pytest.mark.asyncio
async def test_oversized_empty_request_is_rejected_before_fastapi_body_parsing() -> None:
    deps, session, workflow, _readiness = _dependencies()
    transport = httpx.ASGITransport(app=create_app(deps), client=("127.0.0.1", 42_000))
    private = "private-large-body-sentinel"
    body = ('{"audio":"' + private + ("x" * 5_000) + '"}').encode("utf-8")
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post(
            "/session/simulated-turn",
            content=body,
            headers={"Content-Type": "application/json"},
        )

    assert response.status_code == 413
    assert response.json() == {"status": "too_large"}
    assert response.headers["Cache-Control"] == "no-store"
    assert private not in response.text
    assert session.opens == []
    assert workflow.turns == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("headers", "messages", "expected_status", "expected_body", "expected_receive_calls"),
    (
        (
            (),
            ({"type": "http.request", "body": _PRIVATE_INVALID_BODY},),
            422,
            b'{"status":"invalid"}',
            1,
        ),
        (
            ((b"transfer-encoding", b"chunked"),),
            (
                {"type": "http.request", "body": b'{"audio":"pri', "more_body": True},
                {"type": "http.request", "body": b'vate"}', "more_body": False},
            ),
            422,
            b'{"status":"invalid"}',
            2,
        ),
        (
            ((b"content-length", str(_MAX_ASGI_BODY_BYTES).encode("ascii")),),
            ({"type": "http.request", "body": b"x" * _MAX_ASGI_BODY_BYTES},),
            422,
            b'{"status":"invalid"}',
            1,
        ),
        (
            (),
            (
                {"type": "http.request", "body": b"x" * _MAX_ASGI_BODY_BYTES, "more_body": True},
                {"type": "http.request", "body": b"y", "more_body": False},
            ),
            413,
            b'{"status":"too_large"}',
            2,
        ),
        (
            ((b"content-length", b"2"),),
            (
                {"type": "http.request", "body": b"x" * 2048, "more_body": True},
                {"type": "http.request", "body": b"y" * 2049, "more_body": False},
            ),
            413,
            b'{"status":"too_large"}',
            2,
        ),
        (
            (
                (b"CoNtEnT-LeNgTh", str(len(_PRIVATE_INVALID_BODY)).encode("ascii")),
                (
                    b"content-length",
                    str(len(_PRIVATE_INVALID_BODY)).zfill(3).encode("ascii"),
                ),
            ),
            ({"type": "http.request", "body": _PRIVATE_INVALID_BODY},),
            422,
            b'{"status":"invalid"}',
            1,
        ),
    ),
)
async def test_asgi_boundary_counts_actual_received_body_bytes_before_validation(
    headers: tuple[tuple[bytes, bytes], ...],
    messages: tuple[dict[str, object], ...],
    expected_status: int,
    expected_body: bytes,
    expected_receive_calls: int,
) -> None:
    deps, session, workflow, _readiness = _dependencies()

    status, response_headers, body, receive_calls = await _asgi_exchange(
        create_app(deps),
        client_host="127.0.0.1",
        headers=((b"content-type", b"application/json"), *headers),
        messages=messages,
    )

    assert status == expected_status
    assert response_headers[b"cache-control"] == b"no-store"
    assert body == expected_body
    assert b"private" not in body
    assert receive_calls == expected_receive_calls
    assert session.opens == []
    assert workflow.turns == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "content_length_headers",
    (
        ((b"content-length", b""),),
        ((b"content-length", b"not-an-integer"),),
        ((b"content-length", b"+2"),),
        ((b"content-length", b"-1"),),
        ((b"content-length", b"2 0"),),
        ((b"content-length", b"2,"),),
        ((b"content-length", b",2"),),
        ((b"content-length", b"2,,2"),),
        ((b"content-length", b"2,3"),),
        ((b"Content-Length", b"2"), (b"content-length", b"3")),
        ((b"content-length", str(_MAX_ASGI_BODY_BYTES + 1).encode("ascii")),),
        ((b"content-length", b"\t4097 "),),
        ((b"content-length", b"9" * 128),),
    ),
)
async def test_content_length_declaration_rejections_happen_before_body_read(
    content_length_headers: tuple[tuple[bytes, bytes], ...],
) -> None:
    deps, session, workflow, _readiness = _dependencies()

    status, response_headers, body, receive_calls = await _asgi_exchange(
        create_app(deps),
        client_host="127.0.0.1",
        headers=((b"content-type", b"application/json"), *content_length_headers),
        messages=({"type": "http.request", "body": _PRIVATE_INVALID_BODY},),
    )

    assert status == 413
    assert response_headers[b"cache-control"] == b"no-store"
    assert body == b'{"status":"too_large"}'
    assert b"private" not in body
    assert receive_calls == 0
    assert session.opens == []
    assert workflow.turns == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "raw_headers",
    (
        ((b"content-length", b"2"),),
        [(b"content-length",)],
        [(b"content-length", "2")],
    ),
)
async def test_malformed_asgi_headers_fail_closed_before_body_read(raw_headers: object) -> None:
    deps, session, workflow, _readiness = _dependencies()

    status, response_headers, body, receive_calls = await _asgi_exchange(
        create_app(deps),
        client_host="127.0.0.1",
        headers=(),
        raw_headers=raw_headers,
        messages=({"type": "http.request", "body": _PRIVATE_INVALID_BODY},),
    )

    assert status == 413
    assert response_headers[b"cache-control"] == b"no-store"
    assert body == b'{"status":"too_large"}'
    assert receive_calls == 0
    assert session.opens == []
    assert workflow.turns == []


@pytest.mark.asyncio
async def test_content_length_allows_equal_numeric_duplicates_and_sp_htab_ows() -> None:
    deps, session, workflow, _readiness = _dependencies()
    body_bytes = b"{}"

    status, response_headers, body, receive_calls = await _asgi_exchange(
        create_app(deps),
        client_host="127.0.0.1",
        headers=(
            (b"content-type", b"application/json"),
            (b"CoNtEnT-LeNgTh", b" 2,\t002 "),
            (b"content-length", b"2"),
        ),
        messages=({"type": "http.request", "body": body_bytes},),
    )

    assert status == 200
    assert response_headers[b"cache-control"] == b"no-store"
    expected_body = (
        b'{"turn_id":"'
        + str(workflow.turns[0].turn_id).encode("ascii")
        + b'","outcome":"completed"}'
    )
    assert body == expected_body
    assert receive_calls == 1
    assert session.opens == [
        (
            deps.household_id,
            workflow.turns[0].turn_id,
            deps.context_session_id,
        )
    ]


@pytest.mark.asyncio
async def test_non_loopback_asgi_boundary_rejects_before_any_body_read() -> None:
    deps, session, workflow, readiness = _dependencies()
    status, response_headers, body, receive_calls = await _asgi_exchange(
        create_app(deps),
        client_host="192.0.2.10",
        headers=((b"content-type", b"application/json"), (b"content-length", b"2,3")),
        messages=({"type": "http.request", "body": b'{"audio":"private"}'},),
    )

    assert status == 403
    assert response_headers[b"cache-control"] == b"no-store"
    assert body == b'{"status":"forbidden"}'
    assert receive_calls == 0
    assert readiness.calls == 0
    assert session.opens == []
    assert workflow.turns == []


@pytest.mark.asyncio
async def test_unexpected_workflow_failure_is_bounded_no_store_500() -> None:
    deps, _session, workflow, _readiness = _dependencies()
    workflow.error = RuntimeError("private workflow failure sentinel")
    transport = httpx.ASGITransport(
        app=create_app(deps),
        client=("127.0.0.1", 42_000),
        raise_app_exceptions=False,
    )
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post("/session/simulated-turn", json={})

    assert response.status_code == 500
    assert response.headers["Cache-Control"] == "no-store"
    assert "private workflow failure sentinel" not in response.text


@pytest.mark.asyncio
async def test_non_loopback_invalid_body_is_rejected_before_validation_or_readiness() -> None:
    deps, session, workflow, readiness = _dependencies()
    transport = httpx.ASGITransport(app=create_app(deps), client=("192.0.2.10", 42_000))
    private = "private-invalid-body-sentinel"
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post(
            "/session/simulated-turn",
            json={"audio": private},
            headers={"X-Forwarded-For": "127.0.0.1"},
        )

    assert response.status_code == 403
    assert response.json() == {"status": "forbidden"}
    assert response.headers["Cache-Control"] == "no-store"
    assert private not in response.text
    assert readiness.calls == 0
    assert session.opens == []
    assert workflow.turns == []


@pytest.mark.asyncio
async def test_non_loopback_health_is_rejected_before_readiness() -> None:
    deps, _session, _workflow, readiness = _dependencies()
    transport = httpx.ASGITransport(app=create_app(deps), client=("192.0.2.10", 42_000))
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/health/ready")

    assert response.status_code == 403
    assert response.json() == {"status": "forbidden"}
    assert response.headers["Cache-Control"] == "no-store"
    assert readiness.calls == 0


@pytest.mark.asyncio
async def test_simulated_turn_checks_readiness_before_session_admission() -> None:
    deps, session, workflow, readiness = _dependencies()
    readiness.error = RuntimeError("private readiness detail")
    transport = httpx.ASGITransport(app=create_app(deps), client=("127.0.0.1", 42_000))
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post("/session/simulated-turn", json={})

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}
    assert response.headers["Cache-Control"] == "no-store"
    assert "private readiness detail" not in response.text
    assert readiness.calls == 1
    assert session.opens == []
    assert workflow.turns == []


@pytest.mark.asyncio
async def test_simulated_turn_ignores_forwarded_headers_and_requires_exact_loopback_peer() -> None:
    deps, session, workflow, _readiness = _dependencies()
    transport = httpx.ASGITransport(app=create_app(deps), client=("192.0.2.10", 42_000))
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post(
            "/session/simulated-turn",
            json={},
            headers={"X-Forwarded-For": "127.0.0.1"},
        )

    assert response.status_code == 403
    assert response.json() == {"status": "forbidden"}
    assert response.headers["Cache-Control"] == "no-store"
    assert session.opens == []
    assert workflow.turns == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("reason", "status_code", "body"),
    (
        ("busy", 409, {"status": "busy"}),
        ("safety_blocked", 503, {"status": "unavailable"}),
    ),
)
async def test_simulated_turn_maps_admission_rejections_to_content_free_bodies(
    reason: str,
    status_code: int,
    body: dict[str, str],
) -> None:
    deps, session, workflow, _readiness = _dependencies()
    session.rejection = SessionRejected(reason=reason, retry_after_ms=None)  # type: ignore[arg-type]
    transport = httpx.ASGITransport(app=create_app(deps), client=("127.0.0.1", 42_000))
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post("/session/simulated-turn", json={})

    assert response.status_code == status_code
    assert response.json() == body
    assert response.headers["Cache-Control"] == "no-store"
    assert workflow.turns == []


@pytest.mark.asyncio
@pytest.mark.parametrize("workflow_name", ("linear", "langgraph"))
async def test_production_container_installs_single_guest_app_with_existing_roots(
    workflow_name: str,
) -> None:
    reachy = _Reachy()
    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
    coordinator = TurnCoordinator(
        budget=_Budget(),
        reachy=reachy,
        clock=clock,
    )
    session_manager = RealSessionManager(coordinator)
    process_lease = object()
    startup = _Startup(process_lease)
    reconciler = object()
    lifecycle = _Lifecycle(reconciler, startup)
    container = ProductionContainer(
        core=_Core(clock),  # type: ignore[arg-type]
        core_process_lease=process_lease,  # type: ignore[arg-type]
        budget_reconciler=reconciler,  # type: ignore[arg-type]
        startup_turn_recovery=startup,  # type: ignore[arg-type]
        budget_lifecycle=lifecycle,  # type: ignore[arg-type]
        turn_coordinator=coordinator,
        session_manager=session_manager,
    )
    ports = _Ports()
    installed = container.install_simulated_guest_app(
        ports=ports,
        completed_audio=_CompletedAudio(),
        household_id=uuid4(),
        device_id=uuid4(),
        loopback_host="127.0.0.1",
        identity=_Identity(uuid4()),
        profiles=_Profiles(),
        provider_egress=_provider_egress(),
        workflow_name=workflow_name,  # type: ignore[arg-type]
    )

    assert installed.composition.workflow is installed.composition.dependencies.workflow
    assert installed.composition.context_provider is not None
    selected_engine = (
        installed.composition.linear_engine
        if workflow_name == "linear"
        else installed.composition.langgraph_engine
    )
    assert selected_engine is not None
    assert selected_engine.context_provider is installed.composition.context_provider
    assert (installed.composition.linear_engine is None) is (workflow_name == "langgraph")
    assert (installed.composition.langgraph_engine is None) is (workflow_name == "linear")
    assert installed.coordinator is coordinator
    assert installed.session_manager is session_manager
    assert installed.readiness_dependencies == (lifecycle,)
    assert type(installed.route_ids) is set
    assert installed.route_ids == {
        "health.ready",
        "session.simulated_end",
        "session.simulated_turn",
    }
    assert type(installed.duplicate_route_ids) is tuple
    assert installed.duplicate_route_ids == ()
    assert installed.listener_bindings == frozenset({"loopback"})

    transport = httpx.ASGITransport(
        app=installed.composition.app,
        client=("127.0.0.1", 42_000),
    )
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post("/session/simulated-turn", json={})

    assert response.status_code == 200
    assert response.json()["outcome"] == "completed"
    assert reachy.stopped_turns
    assert ports.events == [
        "ports.start",
        "ports.transcribe",
        "ports.generate",
        "ports.synthesize",
        "ports.play",
        "ports.finish",
    ]
    with pytest.raises(RuntimeError, match="simulated_guest_app_already_installed"):
        container.install_simulated_guest_app(
            ports=ports,
            completed_audio=_CompletedAudio(),
            household_id=uuid4(),
            device_id=uuid4(),
            loopback_host="127.0.0.1",
            identity=_Identity(uuid4()),
            profiles=_Profiles(),
            provider_egress=_provider_egress(),
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("workflow_name", ("linear", "langgraph"))
@pytest.mark.parametrize("start_before_install", (False, True))
async def test_guest_install_binds_exact_selected_offline_recognizer_after_commit(
    monkeypatch: pytest.MonkeyPatch,
    workflow_name: str,
    start_before_install: bool,
) -> None:
    monkeypatch.setattr(LocalAsrRecognizer, "inspect_readiness", lambda self: False)
    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
    coordinator = TurnCoordinator(budget=_Budget(), reachy=_Reachy(), clock=clock)
    session_manager = RealSessionManager(coordinator)
    process_lease = object()
    startup = _Startup(process_lease)
    reconciler = object()
    budget_lifecycle = _OwnedLifecycle(reconciler, startup)
    container = ProductionContainer(
        core=_Core(clock),  # type: ignore[arg-type]
        core_process_lease=process_lease,  # type: ignore[arg-type]
        budget_reconciler=reconciler,  # type: ignore[arg-type]
        startup_turn_recovery=startup,  # type: ignore[arg-type]
        budget_lifecycle=budget_lifecycle,  # type: ignore[arg-type]
        turn_coordinator=coordinator,
        session_manager=session_manager,
    )
    recognizer = object.__new__(LocalAsrRecognizer)
    if start_before_install:
        await container.start()
    try:
        installed = container.install_simulated_guest_app(
            ports=_Ports(),
            completed_audio=_CompletedAudio(),
            household_id=uuid4(),
            device_id=uuid4(),
            loopback_host="127.0.0.1",
            identity=_Identity(uuid4()),
            profiles=_Profiles(),
            provider_egress=_provider_egress(),
            offline_recognizer=recognizer,
            offline_actions=cast(Any, object()),
            workflow_name=workflow_name,  # type: ignore[arg-type]
        )
        selected_engine = (
            installed.composition.linear_engine
            if workflow_name == "linear"
            else installed.composition.langgraph_engine
        )
        assert selected_engine is not None
        assert selected_engine._offline_recognizer is recognizer  # noqa: SLF001
        assert installed.composition.workflow._engine is selected_engine  # noqa: SLF001
        assert container.offline_asr_lifecycle._recognizer is recognizer  # noqa: SLF001
        assert container.offline_asr_lifecycle not in container.readiness_dependencies
    finally:
        if start_before_install:
            await container.stop()


@pytest.mark.asyncio
async def test_failed_guest_composition_does_not_publish_offline_binding(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
    coordinator = TurnCoordinator(budget=_Budget(), reachy=_Reachy(), clock=clock)
    session_manager = RealSessionManager(coordinator)
    process_lease = object()
    startup = _Startup(process_lease)
    reconciler = object()
    container = ProductionContainer(
        core=_Core(clock),  # type: ignore[arg-type]
        core_process_lease=process_lease,  # type: ignore[arg-type]
        budget_reconciler=reconciler,  # type: ignore[arg-type]
        startup_turn_recovery=startup,  # type: ignore[arg-type]
        budget_lifecycle=_OwnedLifecycle(reconciler, startup),  # type: ignore[arg-type]
        turn_coordinator=coordinator,
        session_manager=session_manager,
    )
    monkeypatch.setattr(
        container_module,
        "create_app",
        lambda dependencies: SimpleNamespace(router=SimpleNamespace(routes=[])),
    )
    recognizer = object.__new__(LocalAsrRecognizer)
    with pytest.raises(RuntimeError, match="simulated_guest_route_inventory_mismatch"):
        container.install_simulated_guest_app(
            ports=_Ports(),
            completed_audio=_CompletedAudio(),
            household_id=uuid4(),
            device_id=uuid4(),
            loopback_host="127.0.0.1",
            identity=_Identity(uuid4()),
            profiles=_Profiles(),
            provider_egress=_provider_egress(),
            offline_recognizer=recognizer,
            offline_actions=cast(Any, object()),
        )
    assert container.simulated_guest_app is None
    assert container.offline_asr_lifecycle._recognizer is None  # noqa: SLF001


@pytest.mark.asyncio
async def test_stopped_container_rejects_guest_binding_before_publication() -> None:
    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
    coordinator = TurnCoordinator(budget=_Budget(), reachy=_Reachy(), clock=clock)
    session_manager = RealSessionManager(coordinator)
    process_lease = object()
    startup = _Startup(process_lease)
    reconciler = object()
    container = ProductionContainer(
        core=_Core(clock),  # type: ignore[arg-type]
        core_process_lease=process_lease,  # type: ignore[arg-type]
        budget_reconciler=reconciler,  # type: ignore[arg-type]
        startup_turn_recovery=startup,  # type: ignore[arg-type]
        budget_lifecycle=_OwnedLifecycle(reconciler, startup),  # type: ignore[arg-type]
        turn_coordinator=coordinator,
        session_manager=session_manager,
    )
    await container.stop()
    with pytest.raises(RuntimeError, match="offline_asr_status_stopped"):
        container.install_simulated_guest_app(
            ports=_Ports(),
            completed_audio=_CompletedAudio(),
            household_id=uuid4(),
            device_id=uuid4(),
            loopback_host="127.0.0.1",
            identity=_Identity(uuid4()),
            profiles=_Profiles(),
            provider_egress=_provider_egress(),
            offline_recognizer=object.__new__(LocalAsrRecognizer),
            offline_actions=cast(Any, object()),
        )
    assert container.simulated_guest_app is None


@pytest.mark.asyncio
async def test_production_container_composes_controlled_search_runtime_and_installs_routes(
    database,
    catalog,
    provider_reviews,
    budget_evidence,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    reachy = _Reachy()
    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
    core = _SearchCore(clock, database.factory, catalog, provider_reviews, budget_evidence)
    coordinator = TurnCoordinator(
        budget=_Budget(),
        reachy=reachy,
        clock=clock,
        operations=core.operations,
        privacy_authority=core.privacy_authority,
    )
    session_manager = RealSessionManager(coordinator)
    process_lease = object()
    startup = _Startup(process_lease)
    reconciler = object()
    lifecycle = _Lifecycle(reconciler, startup)
    task1_identity = _SearchTask1Identity(core.sqlcipher_uow_factory)
    provider_secrets = _ProviderSecrets()
    container = ProductionContainer(
        core=core,  # type: ignore[arg-type]
        core_process_lease=process_lease,  # type: ignore[arg-type]
        budget_reconciler=reconciler,  # type: ignore[arg-type]
        startup_turn_recovery=startup,  # type: ignore[arg-type]
        budget_lifecycle=lifecycle,  # type: ignore[arg-type]
        turn_coordinator=coordinator,
        session_manager=session_manager,
        task1_identity=task1_identity,  # type: ignore[arg-type]
        identity_lifecycle=_IdentityLifecycle(task1_identity),  # type: ignore[arg-type]
        privacy_post_response=_PrivacyRuntime(core.privacy_authority),  # type: ignore[arg-type]
        **core.status_graph,
    )
    container._provider_secret_provider = provider_secrets  # type: ignore[attr-defined]
    container._runtime_provider_identities = _controlled_search_runtime_identity_for_test(  # type: ignore[attr-defined]
        monkeypatch,
        tmp_path,
        "controlled-search-runtime",
    )

    runtime = container.compose_controlled_search(
        identity=_Identity(uuid4()),
        profiles=_Profiles(),
        citation_head_transport=_HeadTransport(),
        commitment_root=b"s" * 32,
        commitment_key_id="search-wire-v1",
    )

    assert container.controlled_search is runtime
    assert provider_secrets.reads == []
    assert type(runtime.workflow) is ControlledSearchWorkflow
    assert type(runtime.citation_inspection) is InMemoryCitationRegistryManager
    assert (
        type(task1_identity.search_active_tasks._cancellers["controlled-openai-search"])  # noqa: SLF001
        is SearchFirstPassTaskCanceller
    )
    workflow = cast(ControlledSearchWorkflow, runtime.workflow)
    assert workflow._operations is core.operations
    factory = workflow._orchestrator_factory
    assert factory._uow_factory is workflow._uow_factory is core.sqlcipher_uow_factory
    assert factory._budget_evidence is core.budget_evidence
    assert factory._clock is core.clock
    assert factory._status_repository is workflow._status_repository
    assert factory._status_repository is core.status_graph["search_status_repository"]
    assert workflow._handoff.routes is workflow._route_lifecycle
    assert workflow._handoff.citations is workflow._citation_registries
    assert workflow._handoff._uow_factory is workflow._uow_factory
    assert workflow._handoff._status_repository is workflow._status_repository
    assert workflow._handoff.status is core.status_graph["search_status_bridge"]
    assert callable(workflow._route_lifecycle.close_owned_turn)
    receipts = factory._receipts
    assert receipts._uow_factory is factory._uow_factory
    assert receipts._clock is factory._clock
    assert receipts._budget_evidence is factory._budget_evidence
    assert receipts._status_repository is factory._status_repository
    assert receipts._status is core.status_graph["search_status_bridge"]._worker_facet()
    turn_id = uuid4()
    messages = (
        {"role": "system", "content": "synthetic system"},
        {"role": "user", "content": "synthetic admission check"},
    )
    context = ProviderTurnContext(
        messages=messages,
        reply_mode="en",
        prompt_bundle_sha256="a" * 64,
        provider_messages_sha256=provider_messages_sha256(messages),
    )
    # These calls must stop before the forbidden identity/SQL/provider leaves.
    with pytest.raises(PermissionError, match="search_admission_unavailable"):
        await workflow.decide(turn_id, context)
    admission = await session_manager.open(uuid4(), turn_id, context_session_id=uuid4())
    try:
        assert workflow._resolve_admission(turn_id) is admission
        with pytest.raises(PermissionError, match="search_admission_unavailable"):
            await workflow.decide(uuid4(), context)
    finally:
        await session_manager.finish(turn_id)
    assert provider_secrets.reads == []
    assert type(workflow._intent_builder) is ProviderContextSearchIntentBuilder  # noqa: SLF001
    assert type(workflow._orchestrator_factory) is AttemptBackedSearchOrchestratorFactory  # noqa: SLF001
    assert type(workflow._route_lifecycle) is SearchRouteTurnLifecycle  # noqa: SLF001

    installed = container.install_simulated_guest_app(
        ports=_Ports(),
        completed_audio=_CompletedAudio(),
        household_id=uuid4(),
        device_id=uuid4(),
        loopback_host="127.0.0.1",
        identity=_Identity(uuid4()),
        profiles=_Profiles(),
        provider_egress=_provider_egress(),
        turn_context_factory=object(),  # type: ignore[arg-type]
    )

    assert installed.composition.dependencies.citation_inspection is runtime.citation_inspection
    assert installed.route_ids == {
        "health.ready",
        "session.simulated_end",
        "session.simulated_turn",
        "citations.inspect_copy_only",
    }


@pytest.mark.asyncio
async def test_controlled_search_first_pass_receives_production_web_search_breaker(
    database,
    catalog,
    provider_reviews,
    budget_evidence,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    captured_breakers: list[object | None] = []
    original_init = SearchProviderExecutionAuthority.__init__

    def capture_init(self: SearchProviderExecutionAuthority, **kwargs: object) -> None:
        captured_breakers.append(kwargs.get("provider_circuit_breaker"))
        original_init(self, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(SearchProviderExecutionAuthority, "__init__", capture_init)
    reachy = _Reachy()
    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
    core = _SearchCore(clock, database.factory, catalog, provider_reviews, budget_evidence)
    coordinator = TurnCoordinator(
        operations=core.operations,
        privacy_authority=core.privacy_authority,
        budget=_Budget(),
        reachy=reachy,
        clock=clock,
    )
    session_manager = RealSessionManager(coordinator)
    process_lease = object()
    startup = _Startup(process_lease)
    reconciler = object()
    lifecycle = _Lifecycle(reconciler, startup)
    task1_identity = _SearchTask1Identity(core.sqlcipher_uow_factory)
    container = ProductionContainer(
        core=core,  # type: ignore[arg-type]
        core_process_lease=process_lease,  # type: ignore[arg-type]
        budget_reconciler=reconciler,  # type: ignore[arg-type]
        startup_turn_recovery=startup,  # type: ignore[arg-type]
        budget_lifecycle=lifecycle,  # type: ignore[arg-type]
        turn_coordinator=coordinator,
        session_manager=session_manager,
        task1_identity=task1_identity,  # type: ignore[arg-type]
        identity_lifecycle=_IdentityLifecycle(task1_identity),  # type: ignore[arg-type]
        privacy_post_response=_PrivacyRuntime(core.privacy_authority),  # type: ignore[arg-type]
        **core.status_graph,
    )
    container._provider_secret_provider = _ProviderSecrets()  # type: ignore[attr-defined]
    container._runtime_provider_identities = _controlled_search_runtime_identity_for_test(  # type: ignore[attr-defined]
        monkeypatch,
        tmp_path,
        "controlled-search-breaker-runtime",
    )

    runtime = container.compose_controlled_search(
        identity=_Identity(uuid4()),
        profiles=_Profiles(),
        citation_head_transport=_HeadTransport(),
        commitment_root=b"s" * 32,
        commitment_key_id="search-wire-v1",
    )

    assert type(runtime.workflow) is ControlledSearchWorkflow
    web_search_breakers = [
        breaker
        for key, breaker in container.resilience.provider_circuit_breakers.items()
        if key.provider == "openai" and key.purpose == "web_search"
    ]
    assert len(web_search_breakers) == 1
    assert captured_breakers == [web_search_breakers[0]]


@pytest.mark.asyncio
async def test_controlled_search_composition_rolls_back_active_canceller_on_adapter_failure(
    database,
    catalog,
    provider_reviews,
    budget_evidence,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    reachy = _Reachy()
    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
    core = _SearchCore(clock, database.factory, catalog, provider_reviews, budget_evidence)
    coordinator = TurnCoordinator(
        operations=core.operations,
        privacy_authority=core.privacy_authority,
        budget=_Budget(),
        reachy=reachy,
        clock=clock,
    )
    session_manager = RealSessionManager(coordinator)
    process_lease = object()
    startup = _Startup(process_lease)
    reconciler = object()
    lifecycle = _Lifecycle(reconciler, startup)
    task1_identity = _SearchTask1Identity(core.sqlcipher_uow_factory)
    container = ProductionContainer(
        core=core,  # type: ignore[arg-type]
        core_process_lease=process_lease,  # type: ignore[arg-type]
        budget_reconciler=reconciler,  # type: ignore[arg-type]
        startup_turn_recovery=startup,  # type: ignore[arg-type]
        budget_lifecycle=lifecycle,  # type: ignore[arg-type]
        turn_coordinator=coordinator,
        session_manager=session_manager,
        task1_identity=task1_identity,  # type: ignore[arg-type]
        identity_lifecycle=_IdentityLifecycle(task1_identity),  # type: ignore[arg-type]
        privacy_post_response=_PrivacyRuntime(core.privacy_authority),  # type: ignore[arg-type]
        **core.status_graph,
    )
    container._provider_secret_provider = _ProviderSecrets()  # type: ignore[attr-defined]
    container._runtime_provider_identities = _controlled_search_runtime_identity_for_test(  # type: ignore[attr-defined]
        monkeypatch,
        tmp_path,
        "controlled-search-rollback-runtime",
    )

    def reject_adapter_registration(
        self: SearchAdapterRegistry,
        probe: object,
        adapter: object,
    ) -> object:
        del self, probe, adapter
        raise RuntimeError("synthetic-search-adapter-registration-failed")

    with monkeypatch.context() as fault:
        fault.setattr(
            SearchAdapterRegistry,
            "register_openai",
            reject_adapter_registration,
        )
        with pytest.raises(RuntimeError, match="synthetic-search-adapter-registration-failed"):
            container.compose_controlled_search(
                identity=_Identity(uuid4()),
                profiles=_Profiles(),
                citation_head_transport=_HeadTransport(),
                search_capability_probe=object(),  # type: ignore[arg-type]
                commitment_root=b"s" * 32,
                commitment_key_id="search-wire-v1",
            )

    assert container.controlled_search is None
    assert (
        "controlled-openai-search" not in task1_identity.search_active_tasks._cancellers  # noqa: SLF001
    )

    runtime = container.compose_controlled_search(
        identity=_Identity(uuid4()),
        profiles=_Profiles(),
        citation_head_transport=_HeadTransport(),
        commitment_root=b"s" * 32,
        commitment_key_id="search-wire-v1",
    )

    assert container.controlled_search is runtime
    assert (
        type(task1_identity.search_active_tasks._cancellers["controlled-openai-search"])  # noqa: SLF001
        is SearchFirstPassTaskCanceller
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("workflow_name", ("linear", "langgraph"))
async def test_production_container_installs_owned_controlled_search_and_citation_routes(
    workflow_name: str,
) -> None:
    reachy = _Reachy()
    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
    coordinator = TurnCoordinator(
        budget=_Budget(),
        reachy=reachy,
        clock=clock,
    )
    session_manager = RealSessionManager(coordinator)
    process_lease = object()
    startup = _Startup(process_lease)
    reconciler = object()
    lifecycle = _Lifecycle(reconciler, startup)
    citation_inspection = _CitationInspection()
    controlled_search = _ControlledSearch()
    runtime = ControlledSearchProductionRuntime(
        workflow=controlled_search,
        citation_inspection=citation_inspection,
    )
    container = ProductionContainer(
        core=_Core(clock),  # type: ignore[arg-type]
        core_process_lease=process_lease,  # type: ignore[arg-type]
        budget_reconciler=reconciler,  # type: ignore[arg-type]
        startup_turn_recovery=startup,  # type: ignore[arg-type]
        budget_lifecycle=lifecycle,  # type: ignore[arg-type]
        turn_coordinator=coordinator,
        session_manager=session_manager,
        controlled_search=runtime,
    )

    installed = container.install_simulated_guest_app(
        ports=_Ports(),
        completed_audio=_CompletedAudio(),
        household_id=uuid4(),
        device_id=uuid4(),
        loopback_host="127.0.0.1",
        identity=_Identity(uuid4()),
        profiles=_Profiles(),
        provider_egress=_provider_egress(),
        workflow_name=workflow_name,  # type: ignore[arg-type]
    )

    selected_engine = (
        installed.composition.linear_engine
        if workflow_name == "linear"
        else installed.composition.langgraph_engine
    )
    assert selected_engine is not None
    assert selected_engine._controlled_search is controlled_search  # noqa: SLF001
    assert installed.composition.dependencies.citation_inspection is citation_inspection
    assert installed.route_ids == {
        "health.ready",
        "session.simulated_end",
        "session.simulated_turn",
        "citations.inspect_copy_only",
    }

    turn_id = uuid4()
    transport = httpx.ASGITransport(
        app=installed.composition.app,
        client=("127.0.0.1", 42_000),
    )
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get(
            f"/citations/cit_000000000000000000000001/inspect?turn_id={turn_id}"
        )

    assert response.status_code == 200
    assert citation_inspection.calls == [
        (
            "cit_000000000000000000000001",
            turn_id,
            installed.composition.dependencies.context_session_id,
        )
    ]


@pytest.mark.parametrize("provider_egress", (None, SYNTHETIC_NO_PROVIDER_TRANSPORT))
def test_production_container_install_requires_provider_egress_authorizer(
    provider_egress,
) -> None:
    reachy = _Reachy()
    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
    coordinator = TurnCoordinator(
        budget=_Budget(),
        reachy=reachy,
        clock=clock,
    )
    session_manager = RealSessionManager(coordinator)
    process_lease = object()
    startup = _Startup(process_lease)
    reconciler = object()
    lifecycle = _Lifecycle(reconciler, startup)
    container = ProductionContainer(
        core=_Core(clock),  # type: ignore[arg-type]
        core_process_lease=process_lease,  # type: ignore[arg-type]
        budget_reconciler=reconciler,  # type: ignore[arg-type]
        startup_turn_recovery=startup,  # type: ignore[arg-type]
        budget_lifecycle=lifecycle,  # type: ignore[arg-type]
        turn_coordinator=coordinator,
        session_manager=session_manager,
    )

    with pytest.raises(TypeError, match="production provider egress authorizer required"):
        container.install_simulated_guest_app(
            ports=_Ports(),
            completed_audio=_CompletedAudio(),
            household_id=uuid4(),
            device_id=uuid4(),
            loopback_host="127.0.0.1",
            identity=_Identity(uuid4()),
            profiles=_Profiles(),
            provider_egress=provider_egress,
        )


@pytest.mark.asyncio
async def test_production_provider_egress_wrong_consent_cannot_reach_generate() -> None:
    reachy = _Reachy()
    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
    coordinator = TurnCoordinator(
        budget=_Budget(),
        reachy=reachy,
        clock=clock,
    )
    session_manager = RealSessionManager(coordinator)
    process_lease = object()
    startup = _Startup(process_lease)
    reconciler = object()
    lifecycle = _Lifecycle(reconciler, startup)
    container = ProductionContainer(
        core=_Core(clock),  # type: ignore[arg-type]
        core_process_lease=process_lease,  # type: ignore[arg-type]
        budget_reconciler=reconciler,  # type: ignore[arg-type]
        startup_turn_recovery=startup,  # type: ignore[arg-type]
        budget_lifecycle=lifecycle,  # type: ignore[arg-type]
        turn_coordinator=coordinator,
        session_manager=session_manager,
    )
    ports = _Ports()
    installed = container.install_simulated_guest_app(
        ports=ports,
        completed_audio=_CompletedAudio(),
        household_id=uuid4(),
        device_id=uuid4(),
        loopback_host="127.0.0.1",
        identity=_Identity(uuid4()),
        profiles=_Profiles(),
        provider_egress=_provider_egress(
            receipt_id=uuid4(),
            expected_receipt_id=uuid4(),
        ),
    )
    transport = httpx.ASGITransport(
        app=installed.composition.app,
        client=("127.0.0.1", 42_000),
    )

    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.post("/session/simulated-turn", json={})

    assert response.status_code == 200
    assert response.json()["outcome"] == "denied"
    assert "ports.generate" not in ports.events
    assert reachy.stopped_turns


@pytest.mark.asyncio
async def test_production_api_language_prior_survives_turn_finish_until_explicit_context_end() -> (
    None
):
    reachy = _Reachy()
    clock = FakeClock(datetime(2026, 8, 27, tzinfo=UTC))
    coordinator = TurnCoordinator(
        budget=_Budget(),
        reachy=reachy,
        clock=clock,
    )
    session_manager = RealSessionManager(coordinator)
    process_lease = object()
    startup = _Startup(process_lease)
    reconciler = object()
    lifecycle = _Lifecycle(reconciler, startup)
    container = ProductionContainer(
        core=_Core(clock),  # type: ignore[arg-type]
        core_process_lease=process_lease,  # type: ignore[arg-type]
        budget_reconciler=reconciler,  # type: ignore[arg-type]
        startup_turn_recovery=startup,  # type: ignore[arg-type]
        budget_lifecycle=lifecycle,  # type: ignore[arg-type]
        turn_coordinator=coordinator,
        session_manager=session_manager,
    )
    ports = _LanguagePorts(
        (
            TranscribedTurn(text="बारिश", stt_language="hi"),
            TranscribedTurn(text="hmm", stt_language="unknown"),
            TranscribedTurn(text="okay", stt_language="unknown"),
            TranscribedTurn(text="hmm", stt_language="unknown"),
            TranscribedTurn(text="hmm", stt_language="unknown"),
        )
    )
    installed = container.install_simulated_guest_app(
        ports=ports,
        completed_audio=_CompletedAudio(),
        household_id=uuid4(),
        device_id=uuid4(),
        loopback_host="127.0.0.1",
        identity=_Identity(uuid4()),
        profiles=_Profiles(),
        provider_egress=_provider_egress(),
    )
    first_context_session_id = installed.composition.dependencies.context_session_id
    transport = httpx.ASGITransport(
        app=installed.composition.app,
        client=("127.0.0.1", 42_000),
    )

    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        for _ in range(4):
            response = await client.post("/session/simulated-turn", json={})
            assert response.status_code == 200

        assert ports.reply_modes == ["hi", "hi", "hi", "en"]

        ended = await client.post("/session/simulated-end", json={})
        assert ended.status_code == 200
        assert ended.json() == {"status": "ended"}
        assert str(first_context_session_id) not in ended.text
        assert installed.composition.dependencies.context_session_id != first_context_session_id

        response = await client.post("/session/simulated-turn", json={})
        assert response.status_code == 200

    assert ports.reply_modes == ["hi", "hi", "hi", "en", "en"]
