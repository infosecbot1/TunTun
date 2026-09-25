from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest
import pytest_asyncio
from tuntun_contracts.base import Commitment, Sensitivity
from tuntun_contracts.budget import LlmUsageUnits
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.search import (
    SanitizedSearchRequest,
    SearchRouteAuthorization,
    SearchRouteConsumptionClaim,
    WebModeDecision,
)
from tuntun_core.adapters.openai.search import (
    OpenAISearchWireIntent,
    build_openai_search_wire_body_for_intent,
)
from tuntun_core.adapters.sqlcipher.search_status_repository import SqlSearchStatusRepository
from tuntun_core.bootstrap.search_process_binding import _SearchProcessBinding
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.personalized_turn_context import (
    ProviderTurnContext,
    provider_messages_sha256,
)
from tuntun_core.services.privacy.operation_lifetime import (
    CoverageFaultCode,
    PrivacyOperationTracker,
)
from tuntun_core.services.search.mode_policy import CloudPreflight
from tuntun_core.services.search.operation_handoff import _Cleanup, _OperationHandoff, _Record
from tuntun_core.services.search.status_writes import _SearchStatusBridge
from tuntun_core.services.search.two_pass import TwoPassSearchOutcome
from tuntun_core.services.sessions.manager import SessionAdmission
from tuntun_core.workflows.conversation import (
    BaselineNoWebBranch,
    ControlledSearchAnswerBranch,
    ControlledSearchPlannedBranch,
    OfflineOnlyBranch,
    SearchCloseReason,
)
from tuntun_testing.fake_clock import FakeClock

from tests.integration.search.test_search_status_budget_writes import (  # noqa: F401
    database,
    route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
__all__ = ["database", "route_clock"]


def _status_graph(database, clock, evidence):
    """Exact passed fixture roots; caller owns original transaction lifetime."""
    bridge = _SearchStatusBridge(process_epoch=database.process_epoch, clock=clock)
    bridge._configure_process_binding(
        _SearchProcessBinding(
            lease=database.process_lease,
            factory=database.factory,
            database=database.path,
            epoch=database.process_epoch,
        )
    )
    repository = SqlSearchStatusRepository(
        budget_evidence=evidence, clock=clock, status=bridge._worker_facet()
    )
    return {"uow_factory": database.factory, "status": bridge, "status_repository": repository}


@pytest_asyncio.fixture
async def status_graph(database, budget_evidence):
    graph = _status_graph(database, FakeClock(NOW), budget_evidence)
    async with database.factory() as original:
        await original.run_sync(graph["status_repository"].install_legacy_index_in_uow)
        await original.commit()
    yield graph


NOW = datetime(2026, 9, 6, 9, 30, tzinfo=UTC)
ROOT = b"w" * 32
KEY_ID = "search-wire-v1"
TURN_ID = UUID(int=10_001)
HOUSEHOLD_ID = UUID(int=10_002)
SUBJECT_ID = UUID(int=10_003)
SESSION_ID = UUID(int=10_004)
CONSENT_RECEIPT_ID = UUID(int=10_005)
PRIVACY_RECEIPT_ID = UUID(int=10_006)
REDACTION_RECEIPT_ID = UUID(int=10_007)


def _commitment(key_id: str = KEY_ID) -> Commitment:
    return Commitment(algorithm="HMAC-SHA-256", key_id=key_id, value_b64="A" * 43 + "=")


def _provider_context() -> ProviderTurnContext:
    messages = (
        {"role": "system", "content": "private-system-instruction"},
        {"role": "user", "content": "private-current-question"},
    )
    return ProviderTurnContext(
        messages=messages,
        reply_mode="en",
        prompt_bundle_sha256="b" * 64,
        provider_messages_sha256=provider_messages_sha256(messages),
    )


def _route(request_commitment: Commitment) -> SearchRouteAuthorization:
    return SearchRouteAuthorization(
        schema_version="1.0",
        route_authorization_id=UUID(int=10_100),
        request_id=UUID(int=10_101),
        attempt_id=UUID(int=10_102),
        household_id=HOUSEHOLD_ID,
        subject_id=SUBJECT_ID,
        subject_authority_generation=3,
        session_id=SESSION_ID,
        turn_id=TURN_ID,
        experimental_parent_capability_id=None,
        pass_number=1,
        consent_receipt_id=CONSENT_RECEIPT_ID,
        consent_generation=4,
        privacy_generation=5,
        purpose="web_search",
        provider="openai",
        model="gpt-5.6-sol",
        provider_review_version="provider-review-v1",
        policy_version="policy-v1",
        pricing_version="pricing-v1",
        citation_review_version="citation-review-v1",
        source_cap=8,
        pass_cap=1,
        budget_reservation_id=UUID(int=10_103),
        idempotency_key=UUID(int=10_104),
        request_commitment=request_commitment,
        issued_at=NOW,
        expires_at=NOW + timedelta(seconds=30),
    )


def _decision(route: SearchRouteAuthorization) -> WebModeDecision:
    return WebModeDecision(
        schema_version="1.0",
        cloud_state="ONLINE_ALLOWED",
        web_mode="controlled",
        reason_code="controlled_search_authorized",
        reasoning_route_allowed=True,
        search_authorization=route,
    )


def _expected_first_pass_commitment() -> Commitment:
    body = build_openai_search_wire_body_for_intent(
        OpenAISearchWireIntent(
            query_fragment="What is current in Singapore?",
            locale="en",
            freshness_need="current",
            result_cap=4,
        )
    )
    return commit_private(ROOT, KEY_ID, "provider.request.web_search", body)


def _first_pass_wire_body(intent: Any) -> bytes:
    return build_openai_search_wire_body_for_intent(
        OpenAISearchWireIntent(
            query_fragment=intent.query_fragment,
            locale=intent.locale,
            freshness_need=intent.freshness_need,
            result_cap=intent.result_cap,
        )
    )


class _AuthorityProvider:
    def __init__(self, events: list[str], workflow_module: Any) -> None:
        self._events = events
        self._workflow_module = workflow_module

    async def prepare(self, *, turn_id: UUID, provider_context: ProviderTurnContext) -> object:
        assert turn_id == TURN_ID
        assert provider_context == _provider_context()
        self._events.append("authority.prepare")
        return self._workflow_module.SearchTurnAuthorityContext(
            profile_class=ProfileClass.ADULT,
            identity_state="identified",
            household_id=HOUSEHOLD_ID,
            subject_id=SUBJECT_ID,
            session_id=SESSION_ID,
            turn_id=TURN_ID,
            subject_authority_generation=3,
            privacy_generation=5,
            provider="openai",
            model="gpt-5.6-sol",
            no_web_requested=False,
            cloud_preflight=CloudPreflight(
                cloud_state="ONLINE_ALLOWED",
                reason_code="online_allowed",
                reasoning_route_allowed=True,
            ),
            first_pass_input_token_ceiling=2_048,
            first_pass_output_token_ceiling=2_048,
            reasoning=self._workflow_module.SearchReasoningAuthorityMaterial(
                household_id=HOUSEHOLD_ID,
                subject_id=SUBJECT_ID,
                session_id=SESSION_ID,
                turn_id=TURN_ID,
                max_input_bytes=65_536,
                max_input_units=8_000,
                privacy_receipt_id=PRIVACY_RECEIPT_ID,
                consent_receipt_ids=(CONSENT_RECEIPT_ID,),
                redaction_receipt_id=REDACTION_RECEIPT_ID,
                maximum_sensitivity=Sensitivity.HOUSEHOLD,
                month_key="2026-09",
                usage_ceiling=LlmUsageUnits(
                    category="llm",
                    input_tokens=8_000,
                    output_tokens=4_096,
                ),
            ),
        )


class _ClosedAuthorityProvider:
    def __init__(self, events: list[str]) -> None:
        self._events = events

    async def prepare(self, *, turn_id: UUID, provider_context: ProviderTurnContext) -> object:
        assert turn_id == TURN_ID
        assert provider_context == _provider_context()
        self._events.append("authority.prepare")
        raise PermissionError("privacy_closed")


class _IntentBuilder:
    def __init__(self, events: list[str], workflow_module: Any) -> None:
        self._events = events
        self._workflow_module = workflow_module
        self.intent: object | None = None

    def build(self, *, provider_context: ProviderTurnContext, authority: object) -> object:
        assert provider_context == _provider_context()
        assert authority.turn_id == TURN_ID
        self._events.append("intent.build")
        self.intent = self._workflow_module.SearchRequestIntent(
            turn_id=TURN_ID,
            query_fragment="What is current in Singapore?",
            locale="en",
            freshness_need="current",
            result_cap=4,
        )
        return self.intent


class _ModePolicy:
    def __init__(self, events: list[str]) -> None:
        self._events = events
        self.contexts: list[object] = []

    async def decide(
        self, preflight: CloudPreflight, context: object, *, handoff: Any, record: Any
    ) -> WebModeDecision:
        self._events.append("mode.decide")
        assert preflight.cloud_state == "ONLINE_ALLOWED"
        self.contexts.append(context)
        return _decision(_route(context.request_commitment))


class _AdapterAuthorizer:
    def __init__(self, events: list[str]) -> None:
        self._events = events
        self.calls: list[dict[str, object]] = []

    async def authorize(self, **kwargs: object) -> SanitizedSearchRequest:
        self._events.append("adapter.authorize")
        self.calls.append(dict(kwargs))
        route_authorization_id = kwargs["route_authorization_id"]
        assert type(route_authorization_id) is UUID
        return SanitizedSearchRequest(
            schema_version="1.0",
            turn_id=TURN_ID,
            query_fragment=kwargs["query_fragment"],
            locale=kwargs["locale"],
            freshness_need=kwargs["freshness_need"],
            result_cap=kwargs["result_cap"],
            mode="controlled",
            experimental_parent_capability_id=None,
            pass_number=1,
            route_authorization_id=route_authorization_id,
            route_consumption=SearchRouteConsumptionClaim(
                schema_version="1.0",
                route_authorization_id=route_authorization_id,
                consumption_receipt_id=UUID(int=10_105),
                provider_call_id=UUID(int=10_106),
                request_id=UUID(int=10_101),
                attempt_id=UUID(int=10_102),
                budget_reservation_id=UUID(int=10_103),
                mode="controlled",
                experimental_parent_capability_id=None,
                pass_number=1,
                consumed_at=NOW,
                expires_at=NOW + timedelta(seconds=20),
            ),
        )


@dataclass(slots=True)
class _OrchestratorRun:
    request: SanitizedSearchRequest
    route: SearchRouteAuthorization
    session_id: UUID
    handoff: object
    record: object
    first_pass_key: object
    first_pass_revision: int


class _Orchestrator:
    def __init__(self, events: list[str]) -> None:
        self._events = events
        self.runs: list[_OrchestratorRun] = []

    async def run(
        self,
        *,
        request: SanitizedSearchRequest,
        route: SearchRouteAuthorization,
        session_id: UUID,
        handoff: Any,
        record: Any,
        first_pass_key: Any,
        first_pass_revision: int,
    ) -> TwoPassSearchOutcome:
        self._events.append("orchestrator.run")
        self.runs.append(
            _OrchestratorRun(
                request, route, session_id, handoff, record, first_pass_key, first_pass_revision
            )
        )
        # Isolated decision/forwarding fixtures supply no finance or receipt
        # producer and must never impersonate a successful owned answer.
        handoff.check(record)
        raise RuntimeError("isolated_orchestrator_forwarding_boundary")


class _OrchestratorFactory:
    def __init__(self, events: list[str]) -> None:
        self._events = events
        self.orchestrator = _Orchestrator(events)
        self.calls: list[tuple[ControlledSearchPlannedBranch, object]] = []

    def build_for(
        self,
        *,
        planned: ControlledSearchPlannedBranch,
        citations: object,
    ) -> _Orchestrator:
        self._events.append("orchestrator.build")
        self.calls.append((planned, citations))
        return self.orchestrator


class _CitationRegistries:
    def __init__(self, events: list[str]) -> None:
        self._events = events
        self.registry = SimpleNamespace(name="turn-private-citation-registry")
        self.registry_calls: list[dict[str, object]] = []
        self.close_calls: list[tuple[UUID, str]] = []

    def registry_for(self, **kwargs: object) -> object:
        self._events.append("citations.registry")
        self.registry_calls.append(dict(kwargs))
        return self.registry

    async def close_turn(self, *, turn_id: UUID, reason: str) -> None:
        self._events.append(f"citations.close.{reason}")
        self.close_calls.append((turn_id, reason))


class _RouteLifecycle:
    """Call-order observer; successful return supplies no durable cleanup proof."""

    def __init__(self, events: list[str]) -> None:
        self._events = events
        self.close_calls: list[tuple[UUID, str]] = []
        self.owned_calls: list[tuple[_OperationHandoff, _Record, _Cleanup]] = []

    def _record_close(self, turn_id: UUID, reason: str) -> None:
        self._events.append(f"routes.close.{reason}")
        self.close_calls.append((turn_id, reason))

    async def close_turn(self, *, turn_id: UUID, reason: str) -> None:
        self._record_close(turn_id, reason)

    async def close_owned_turn(
        self,
        *,
        handoff: _OperationHandoff,
        record: _Record,
        cleanup: _Cleanup,
        reason: SearchCloseReason,
    ) -> None:
        handoff._cleanup_owner(record, cleanup)
        assert handoff.routes is self
        self.owned_calls.append((handoff, record, cleanup))
        self._record_close(record.admission.turn_id, reason)


def _tracking_dependencies(status_graph) -> dict[str, Any]:
    tracker = PrivacyOperationTracker(None)
    tracker.admit_turn(household_id=HOUSEHOLD_ID, turn_id=TURN_ID, permit=None)
    admission = SessionAdmission(HOUSEHOLD_ID, TURN_ID, context_session_id=SESSION_ID)

    def resolve_admission(turn_id: UUID) -> SessionAdmission:
        if turn_id != admission.turn_id:
            raise PermissionError("search_admission_unavailable")
        return admission

    return {"operations": tracker, "resolve_admission": resolve_admission, **status_graph}


def _workflow_fixture(
    workflow_module: Any,
    status_graph,
    *,
    first_pass_wire_body_builder: Any = _first_pass_wire_body,
) -> tuple[
    object,
    _IntentBuilder,
    _ModePolicy,
    _AdapterAuthorizer,
    _OrchestratorFactory,
    _CitationRegistries,
    _RouteLifecycle,
    list[str],
]:
    events: list[str] = []
    intent_builder = _IntentBuilder(events, workflow_module)
    mode_policy = _ModePolicy(events)
    adapter_authorizer = _AdapterAuthorizer(events)
    orchestrator_factory = _OrchestratorFactory(events)
    citations = _CitationRegistries(events)
    route_lifecycle = _RouteLifecycle(events)
    workflow = workflow_module.ControlledSearchWorkflow(
        **_tracking_dependencies(status_graph),
        authority_provider=_AuthorityProvider(events, workflow_module),
        intent_builder=intent_builder,
        mode_policy=mode_policy,
        adapter_authorizer=adapter_authorizer,
        orchestrator_factory=orchestrator_factory,
        citation_registries=citations,
        route_lifecycle=route_lifecycle,
        first_pass_wire_body_builder=first_pass_wire_body_builder,
        commitment_root=ROOT,
        request_commitment_key_id=KEY_ID,
    )
    return (
        workflow,
        intent_builder,
        mode_policy,
        adapter_authorizer,
        orchestrator_factory,
        citations,
        route_lifecycle,
        events,
    )


@pytest.mark.asyncio
async def test_first_pass_commitment_is_exact_before_web_mode_policy_decides(status_graph) -> None:
    from tuntun_core.services.search import workflow as search_workflow

    workflow, intent_builder, mode_policy, _, _, _, route_lifecycle, events = _workflow_fixture(
        search_workflow, status_graph
    )

    branch = await workflow.decide(TURN_ID, _provider_context())

    assert type(branch) is ControlledSearchPlannedBranch
    assert branch.request_intent is intent_builder.intent
    assert branch.route.request_commitment == _expected_first_pass_commitment()
    assert mode_policy.contexts[0].request_commitment == _expected_first_pass_commitment()
    assert not hasattr(mode_policy.contexts[0], "messages")
    assert not hasattr(mode_policy.contexts[0], "reasoning")
    assert events == ["authority.prepare", "intent.build", "mode.decide"]
    with pytest.raises(PermissionError, match="^search_status_pending_recovery$") as caught:
        await workflow.close_turn(TURN_ID, "cancel")
    assert len(route_lifecycle.owned_calls) == 1
    handoff, record, cleanup = route_lifecycle.owned_calls[0]
    assert handoff is workflow._handoff and record is handoff.current
    assert cleanup.owner is not None and cleanup.owner.done()
    assert cleanup.settlement.done()
    assert cleanup.owner.result().error is caught.value
    assert cleanup.settlement.result().error is caught.value
    assert record.lease is None and record.cleanup is None
    assert record.status.cursor.phase == "deciding"
    assert record.status.retired is False
    assert handoff.operations._fault is CoverageFaultCode.CLEANUP_REQUEST_FAILED


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "invalid_body", (b"", "not-bytes", b"x" * 8_388_609), ids=("empty", "text", "oversized")
)
async def test_first_pass_wire_builder_failure_denies_web_before_policy(
    status_graph,
    invalid_body: object,
) -> None:
    from tuntun_core.services.search import workflow as search_workflow

    def invalid_builder(_intent: object) -> Any:
        return invalid_body

    workflow, _intent, mode_policy, *_rest, events = _workflow_fixture(
        search_workflow,
        status_graph,
        first_pass_wire_body_builder=invalid_builder,
    )

    branch = await workflow.decide(TURN_ID, _provider_context())

    assert type(branch) is BaselineNoWebBranch
    assert branch.decision.reason_code == "search_wire_body_unavailable"
    assert mode_policy.contexts == []
    assert events == ["authority.prepare", "intent.build"]


@pytest.mark.asyncio
async def test_first_pass_wire_builder_exception_denies_web_before_policy(status_graph) -> None:
    from tuntun_core.services.search import workflow as search_workflow

    def failing_builder(_intent: object) -> bytes:
        raise RuntimeError("wire builder emitted private diagnostic")

    workflow, _intent, mode_policy, *_rest, events = _workflow_fixture(
        search_workflow,
        status_graph,
        first_pass_wire_body_builder=failing_builder,
    )

    branch = await workflow.decide(TURN_ID, _provider_context())

    assert type(branch) is BaselineNoWebBranch
    assert branch.decision.reason_code == "search_wire_body_unavailable"
    assert mode_policy.contexts == []
    assert events == ["authority.prepare", "intent.build"]


@pytest.mark.asyncio
async def test_answer_consumes_only_minimized_request_and_turn_private_citations(
    database,
    route_clock,
    catalog,
    budget_evidence,
) -> None:
    from tests.fixtures.search_answer_path import answer_fixture
    from tests.integration.search.test_openai_search_adapter import provider_response
    from tests.integration.search.test_search_status_answer_path import _ReceiptFactory

    events, authorizations, builds, runs = [], [], [], []

    async def invoke(payload):
        events.append("provider.invoke")
        return provider_response()

    class ObservedFactory(_ReceiptFactory):
        def build_for(self, *, planned, citations):
            events.append("orchestrator.build")
            builds.append((planned, citations))
            orchestrator = super().build_for(planned=planned, citations=citations)
            original = orchestrator.run

            async def run(**kwargs):
                events.append("orchestrator.run")
                runs.append(kwargs)
                kwargs["handoff"].check(kwargs["record"])
                cursor = kwargs["record"].status.cursor
                assert (cursor.key, cursor.revision, cursor.phase) == (
                    kwargs["first_pass_key"],
                    kwargs["first_pass_revision"],
                    "first_pass",
                )
                return await original(**kwargs)

            orchestrator.run = run
            return orchestrator

    async with answer_fixture(
        database,
        route_clock,
        catalog,
        budget_evidence,
        invoke=invoke,
        orchestrators=lambda f: ObservedFactory(f, "answer"),
    ) as f:
        authorize = f.workflow._adapter_authorizer.authorize

        async def observed_authorize(**kwargs):
            result = await authorize(**kwargs)
            authorizations.append(kwargs)
            events.append("adapter.authorize")
            return result

        f.workflow._adapter_authorizer.authorize = observed_authorize
        branch = await f.workflow.decide(f.admission.turn_id, _provider_context())
        answer = await f.workflow.answer(f.admission.turn_id, branch)
        assert type(answer) is ControlledSearchAnswerBranch
        assert answer.answer_text == "Verified synthetic fact."
        assert answer.citation_ids and answer.decision_code == "answered_with_citations"
        intent, route = branch.request_intent, branch.route
        assert authorizations == [
            {
                "route_authorization_id": route.route_authorization_id,
                "turn_id": route.turn_id,
                "query_fragment": intent.query_fragment,
                "locale": intent.locale,
                "freshness_need": intent.freshness_need,
                "result_cap": intent.result_cap,
                "pass_number": 1,
            }
        ]
        assert len(builds) == len(runs) == 1 and builds[0][0] is branch
        run = runs[0]
        assert run["route"] is route and run["session_id"] == route.session_id
        assert run["handoff"] is f.workflow._handoff
        request = run["request"]
        assert request.query_fragment == intent.query_fragment
        assert set(request.model_dump()) == {
            "schema_version",
            "turn_id",
            "query_fragment",
            "locale",
            "freshness_need",
            "result_cap",
            "mode",
            "experimental_parent_capability_id",
            "pass_number",
            "route_authorization_id",
            "route_consumption",
        }
        assert not any(
            hasattr(request, field)
            for field in (
                "household_id",
                "subject_id",
                "privacy_generation",
                "consent_receipt_id",
                "provider_review_version",
            )
        )
        registry = builds[0][1]
        citation = registry.resolve_for_inspection(
            citation_id=answer.citation_ids[0], turn_id=route.turn_id, session_id=route.session_id
        )
        assert citation.excerpt.normalized_text == ""
        assert citation.source.candidate.cited_text is None
        assert events == [
            "adapter.authorize",
            "orchestrator.build",
            "orchestrator.run",
            "provider.invoke",
        ]
        assert await f.receipts.load_for_turn(route.turn_id) is not None


@pytest.mark.asyncio
async def test_privacy_closed_authority_fails_decision_closed_offline_before_any_egress(
    status_graph,
) -> None:
    from tuntun_core.services.search import workflow as search_workflow

    events: list[str] = []
    workflow = search_workflow.ControlledSearchWorkflow(
        **_tracking_dependencies(status_graph),
        authority_provider=_ClosedAuthorityProvider(events),
        intent_builder=_IntentBuilder(events, search_workflow),
        mode_policy=_ModePolicy(events),
        adapter_authorizer=_AdapterAuthorizer(events),
        orchestrator_factory=_OrchestratorFactory(events),
        citation_registries=_CitationRegistries(events),
        route_lifecycle=_RouteLifecycle(events),
        first_pass_wire_body_builder=_first_pass_wire_body,
        commitment_root=ROOT,
        request_commitment_key_id=KEY_ID,
    )

    branch = await workflow.decide(TURN_ID, _provider_context())

    assert type(branch) is OfflineOnlyBranch
    assert branch.decision.cloud_state == "OFFLINE_ONLY"
    assert branch.decision.web_mode == "no_web"
    assert branch.decision.reason_code == "search_authority_unavailable"
    assert branch.decision.reasoning_route_allowed is False
    assert branch.decision.search_authorization is None
    assert branch.local_outcome is None
    assert events == ["authority.prepare"]


@pytest.mark.asyncio
async def test_controlled_workflow_close_owns_citation_turn_lifecycle(status_graph) -> None:
    from tuntun_core.services.search import workflow as search_workflow

    workflow, *_unused, citations, route_lifecycle, events = _workflow_fixture(
        search_workflow, status_graph
    )

    await workflow.close_turn(TURN_ID, "cancel")

    assert route_lifecycle.close_calls == [(TURN_ID, "cancel")]
    assert citations.close_calls == [(TURN_ID, "cancel")]
    assert events == ["routes.close.cancel", "citations.close.cancel"]
    assert route_lifecycle.owned_calls == []
