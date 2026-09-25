from __future__ import annotations

import asyncio
from datetime import timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
import tuntun_core.services.search.workflow as workflow_module
from tuntun_contracts.ports import TurnInput
from tuntun_contracts.search import SearchFirstPassResult, SearchSourceCandidate
from tuntun_core.adapters.reachy.completed_audio import (
    BoundedCompletedTurnAudio,
    PersistentTurnAudioClaims,
)
from tuntun_core.bootstrap.container import build_workflow
from tuntun_core.services.budget.guard import BudgetGuard
from tuntun_core.services.privacy.operation_lifetime import OperationLease, PrivacyOperationTracker
from tuntun_core.services.search.normalizer import SourceNormalizer
from tuntun_core.services.search.route_authorization import (
    SearchRouteRevocationEffects,
    SearchRouteRevocationOutbox,
    SearchRouteTurnLifecycle,
)
from tuntun_core.services.search.source_gate import SourceGate
from tuntun_core.services.search.two_pass import TwoPassSearchOrchestrator
from tuntun_core.services.search.workflow import (
    ControlledSearchWorkflow,
    InMemoryCitationRegistryManager,
)
from tuntun_core.services.sessions.manager import SessionManager
from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, TurnCoordinator
from tuntun_core.workflows.conversation import (
    SYNTHETIC_NO_PROVIDER_TRANSPORT,
    BaselineNoWebBranch,
    OfflineOnlyBranch,
)
from tuntun_core.workflows.nodes import _SEARCH_BRANCH_KEY, _SEARCH_DECISION_STARTED_KEY
from tuntun_testing.fake_clock import FakeClock

from tests.contract.reachy.test_completed_turn_audio import _Chunks, _CompletedAudioSource, _stream
from tests.integration.budget.test_turn_cancellation_drain import _SyntheticReachy
from tests.integration.search import test_controlled_search_workflow_composition as composition
from tests.integration.search import test_search_workflow_branching as branching
from tests.integration.search import test_two_pass_search as two_pass
from tests.security.search.test_redirect_gate import HeadTransport

pytest_plugins = ("tests.fixtures.provider_routes", "tests.fixtures.budget")

_SOURCE = "https://public.example.test/weather"


async def _wait(event: asyncio.Event) -> None:
    async with asyncio.timeout(5):
        await event.wait()


class _Gate:
    """Producer termination is independent of route/citation cleanup."""

    def __init__(self) -> None:
        self.entered = asyncio.Event()
        self.release = asyncio.Event()
        self.terminal = asyncio.Event()

    async def wait(self) -> None:
        self.entered.set()
        try:
            await self.release.wait()
        finally:
            self.terminal.set()


class _ContextProvider:
    async def prepare(self, turn_id, transcript):
        assert turn_id == composition.TURN_ID
        assert transcript == "private-transcript"
        return composition._provider_context()


class _Search:
    def __init__(self, clock) -> None:
        self.clock = clock
        self.requests = []

    async def search(self, request):
        self.requests.append(request)
        return SearchFirstPassResult(
            schema_version="1.0",
            turn_id=request.turn_id,
            route_authorization_id=request.route_authorization_id,
            sources=(
                SearchSourceCandidate(
                    schema_version="1.0",
                    source_url=_SOURCE,
                    observed_at=self.clock.now(),
                    title="Synthetic weather",
                    cited_text="Temperature is 25 C.",
                ),
            ),
            response_commitment=composition._commitment(),
            observed_at=self.clock.now(),
        )


class _Orchestrators:
    def __init__(self, search, gate, reasoner, receipts) -> None:
        self.search, self.gate = search, gate
        self.reasoner, self.receipts = reasoner, receipts

    def build_for(self, *, planned, citations):
        return TwoPassSearchOrchestrator(
            search=self.search,
            source_gate=self.gate,
            normalizer=SourceNormalizer(
                commitment_root=b"n" * 32, key_id="search-normalization-v1"
            ),
            citations=citations,
            reasoner=self.reasoner,
            receipts=self.receipts,
        )


class _AdapterAuthorizer(composition._AdapterAuthorizer):
    async def authorize(self, **kwargs):
        request = await super().authorize(**kwargs)
        # The composition fixture's fake orchestrator did not check expiry equality.
        # The actual orchestrator requires the claim and issued route to match.
        return request.model_copy(
            update={
                "route_consumption": request.route_consumption.model_copy(
                    update={"expires_at": composition.NOW + timedelta(seconds=30)}
                )
            }
        )


@pytest_asyncio.fixture
async def harness(route_uow_factory, catalog, provider_reviews, budget_evidence):
    clock = FakeClock(composition.NOW)
    tracker = PrivacyOperationTracker(None)
    graph = composition._status_graph(route_uow_factory, clock, budget_evidence)
    async with route_uow_factory() as original:
        await original.run_sync(graph["status_repository"].install_legacy_index_in_uow)
        await original.commit()
    budget = BudgetGuard(
        route_uow_factory,
        clock,
        catalog,
        provider_reviews,
        budget_evidence,
        hard_limit=150_000_000,
        soft_limit=100_000_000,
    )
    coordinator = TurnCoordinator(budget, _SyntheticReachy(), clock, operations=tracker)
    sessions = SessionManager(coordinator)
    events = []
    authority = composition._AuthorityProvider(events, workflow_module)
    source_gate = SourceGate(two_pass.Resolver())
    head = HeadTransport()
    head.route(_SOURCE, status=200)
    citations = InMemoryCitationRegistryManager(
        source_gate=source_gate, head_transport=head, clock=clock
    )
    search = _Search(clock)
    reasoner = two_pass.Reasoner()
    receipts = two_pass.ReceiptWriter()
    lifecycle = SearchRouteTurnLifecycle(
        uow_factory=route_uow_factory,
        revocation_effects=SearchRouteRevocationEffects(SearchRouteRevocationOutbox()),
        clock=clock.now,
    )

    def resolve_admission(turn_id: UUID):
        admission = sessions.active
        if admission is None or admission.turn_id != turn_id:
            raise PermissionError("search_admission_unavailable")
        return admission

    facade = ControlledSearchWorkflow(
        **graph,
        operations=tracker,
        resolve_admission=resolve_admission,
        authority_provider=authority,
        intent_builder=composition._IntentBuilder(events, workflow_module),
        mode_policy=composition._ModePolicy(events),
        adapter_authorizer=_AdapterAuthorizer(events),
        orchestrator_factory=_Orchestrators(search, source_gate, reasoner, receipts),
        citation_registries=citations,
        route_lifecycle=lifecycle,
        first_pass_wire_body_builder=composition._first_pass_wire_body,
        commitment_root=composition.ROOT,
        request_commitment_key_id=composition.KEY_ID,
    )
    turn = TurnInput(
        turn_id=composition.TURN_ID, household_id=composition.HOUSEHOLD_ID, device_id=uuid4()
    )
    stream = _stream(turn, _Chunks((b"private-audio",)))
    audio_source = _CompletedAudioSource(stream)
    audio = BoundedCompletedTurnAudio(
        audio_source, PersistentTurnAudioClaims(route_uow_factory, clock)
    )
    ports = branching._Ports(events, "The current synthetic weather is mild.")
    return SimpleNamespace(
        tracker=tracker,
        coordinator=coordinator,
        sessions=sessions,
        events=events,
        authority=authority,
        citations=citations,
        search=search,
        reasoner=reasoner,
        receipts=receipts,
        lifecycle=lifecycle,
        facade=facade,
        turn=turn,
        stream=stream,
        audio_source=audio_source,
        audio=audio,
        ports=ports,
        head=head,
    )


async def _start(h, kind, *, provider_egress=None):
    await h.sessions.open(
        h.turn.household_id, h.turn.turn_id, context_session_id=composition.SESSION_ID
    )
    public = build_workflow(
        h.ports,
        h.audio,
        h.coordinator,
        context_provider=_ContextProvider(),
        provider_egress=provider_egress or branching._provider_egress(h.events),
        controlled_search=h.facade,
        session_manager=h.sessions,
        workflow_name=kind,
    )
    return public, asyncio.create_task(public.run(h.turn))


def _assert_terminal(h, public):
    assert h.sessions.active is None
    assert h.coordinator.state is CoordinatorState.IDLE
    assert h.coordinator.tracked_attempts(h.turn.turn_id) == frozenset()
    assert public._cleanup_reason_codes == []
    assert h.audio_source.closed == [h.stream]
    assert h.audio_source.open_streams == 0
    assert not any(event.startswith("baseline.") for event in h.events)


async def _settle(h, tasks, gates=()):
    for gate in gates:
        gate.release.set()
    if h.sessions.active is not None:
        tasks = (*tasks, asyncio.create_task(h.sessions.cancel(h.turn.turn_id, "test_cleanup")))
    async with asyncio.timeout(5):
        await asyncio.gather(*tasks, return_exceptions=True)


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["linear", "langgraph"])
async def test_real_engines_finish_search_before_session_and_retain_citations(
    harness, monkeypatch, kind
):
    h = harness
    order = []
    original_finish_body = OperationLease.finish_body
    original_finish = SessionManager.finish

    def finish_body(lease):
        original_finish_body(lease)
        if lease._tracker is h.tracker:
            order.append("search.finished")

    async def finish(manager, turn_id):
        if manager is h.sessions:
            assert order == ["search.finished"]
            order.append("session.finish")
        return await original_finish(manager, turn_id)

    monkeypatch.setattr(OperationLease, "finish_body", finish_body)
    monkeypatch.setattr(SessionManager, "finish", finish)
    public, run = await _start(h, kind)
    try:
        async with asyncio.timeout(5):
            output = await asyncio.shield(run)
        assert output.outcome == "completed"
        assert order == ["search.finished", "session.finish"]
        _assert_terminal(h, public)
        assert len(h.search.requests) == len(h.reasoner.requests) == len(h.receipts.drafts) == 1
        assert output.citation_ids == (h.reasoner.requests[0].excerpts[0].citation_id,)
        assert output.citation_marker_paths == (
            f"/citations/{output.citation_ids[0]}/inspect?turn_id={h.turn.turn_id}",
        )
        assert len(h.citations._registries) == 1
        assert h.citations._registries[composition.SESSION_ID].count == 1
        inspection = await h.citations.inspect(
            output.citation_ids[0], h.turn.turn_id, composition.SESSION_ID
        )
        assert inspection.citation_id == output.citation_ids[0]
        assert len(h.citations._registries) == 1
        assert h.citations._registries[composition.SESSION_ID].count == 1
        assert h.head.requests == [("HEAD", _SOURCE)]
        await h.facade.close_turn(h.turn.turn_id, "cancel")
        assert order == ["search.finished", "session.finish"]
        with pytest.raises(PermissionError):
            await h.citations.inspect(
                output.citation_ids[0], h.turn.turn_id, composition.SESSION_ID
            )
    finally:
        await _settle(h, (run,))


@pytest.mark.asyncio
async def test_langgraph_explicit_cancel_joins_real_prepare_before_plan(harness, monkeypatch):
    h = harness
    gate = _Gate()
    close_entered = asyncio.Event()
    prepare = h.authority.prepare
    close_turn = ControlledSearchWorkflow.close_turn

    async def gated_prepare(**kwargs):
        await gate.wait()
        return await prepare(**kwargs)

    async def observed_close(facade, turn_id, reason):
        if facade is h.facade:
            close_entered.set()
        return await close_turn(facade, turn_id, reason)

    monkeypatch.setattr(h.authority, "prepare", gated_prepare)
    monkeypatch.setattr(ControlledSearchWorkflow, "close_turn", observed_close)
    public, run = await _start(h, "langgraph")
    cancel = None
    observed = None
    try:
        await _wait(gate.entered)
        cancel = asyncio.create_task(public._engine.cancel(h.turn.turn_id))
        observed = asyncio.create_task(close_entered.wait())
        async with asyncio.timeout(5):
            await asyncio.wait((cancel, observed), return_when=asyncio.FIRST_COMPLETED)
        assert close_entered.is_set(), "in-progress decision must request real facade close"
        assert not gate.release.is_set() and not gate.terminal.is_set()
        assert not cancel.done() and not run.done()
        gate.release.set()
        async with asyncio.timeout(5):
            await asyncio.shield(cancel)
            output = await asyncio.shield(run)
        assert gate.terminal.is_set()
        assert output.outcome == "failed"
        assert h.search.requests == []
        _assert_terminal(h, public)
    finally:
        if observed is not None and not observed.done():
            observed.cancel()
        await _settle(h, tuple(t for t in (run, cancel, observed) if t is not None), (gate,))


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["linear", "langgraph"])
@pytest.mark.parametrize("stage", ["prepare", "pending_plan", "search", "receipt"])
async def test_real_session_cancel_joins_search_at_each_handoff(harness, monkeypatch, kind, stage):
    h = harness
    gate = _Gate()
    target, method = {
        "prepare": (h.authority, "prepare"),
        "pending_plan": (ControlledSearchWorkflow, "answer"),
        "search": (h.search, "search"),
        "receipt": (h.receipts, "record"),
    }[stage]
    original = getattr(target, method)

    async def gated(*args, **kwargs):
        await gate.wait()
        return await original(*args, **kwargs)

    monkeypatch.setattr(target, method, gated)
    public, run = await _start(h, kind)
    cancel = None
    try:
        await _wait(gate.entered)
        if stage == "receipt":
            assert len(h.reasoner.requests) == 1
            citation_id = h.reasoner.requests[0].excerpts[0].citation_id
            await h.citations.inspect(citation_id, h.turn.turn_id, composition.SESSION_ID)
        cancel = asyncio.create_task(h.sessions.cancel(h.turn.turn_id, "privacy"))
        async with asyncio.timeout(5):
            await asyncio.shield(cancel)
            output = await asyncio.shield(run)
        assert gate.terminal.is_set()
        assert output.outcome == "cancelled"
        assert output.citation_ids == ()
        _assert_terminal(h, public)
        if stage in {"prepare", "pending_plan"}:
            assert h.search.requests == []
        if stage == "receipt":
            with pytest.raises(PermissionError):
                await h.citations.inspect(citation_id, h.turn.turn_id, composition.SESSION_ID)
    finally:
        await _settle(h, tuple(t for t in (run, cancel) if t is not None), (gate,))


@pytest.mark.asyncio
@pytest.mark.parametrize("offline", [False, True], ids=["no_web", "offline"])
async def test_langgraph_completed_non_search_decision_is_not_owned(harness, monkeypatch, offline):
    h = harness
    gate = _Gate()
    close_calls = []
    original_close = ControlledSearchWorkflow.close_turn

    async def decide(preflight, context, *, handoff, record):
        return branching._decision(offline=offline)

    async def generate(context):
        assert context == composition._provider_context()
        return "The current synthetic weather is mild."

    async def observe_close(facade, turn_id, reason):
        if facade is h.facade:
            close_calls.append((turn_id, reason))
        return await original_close(facade, turn_id, reason)

    monkeypatch.setattr(h.facade._mode_policy, "decide", decide)
    monkeypatch.setattr(h.ports, "generate", generate)
    monkeypatch.setattr(ControlledSearchWorkflow, "close_turn", observe_close)
    public, run = await _start(h, "langgraph", provider_egress=SYNTHETIC_NO_PROVIDER_TRANSPORT)
    graph = public._engine._graph
    invoke = graph.ainvoke

    async def after_graph(*args, **kwargs):
        result = await invoke(*args, **kwargs)
        await gate.wait()
        return result

    monkeypatch.setattr(graph, "ainvoke", after_graph)
    try:
        await _wait(gate.entered)
        context = public._engine.ephemeral.get(h.turn.turn_id)
        assert context[_SEARCH_DECISION_STARTED_KEY] is True
        assert type(context[_SEARCH_BRANCH_KEY]) is (
            OfflineOnlyBranch if offline else BaselineNoWebBranch
        )
        async with asyncio.timeout(5):
            await public._engine.cancel(h.turn.turn_id)
        assert close_calls == []
        assert not run.done()
        gate.release.set()
        async with asyncio.timeout(5):
            output = await asyncio.shield(run)
        assert output.outcome == ("denied" if offline else "completed")
        assert close_calls == []
        assert h.search.requests == []
        _assert_terminal(h, public)
    finally:
        await _settle(h, (run,), (gate,))


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["linear", "langgraph"])
async def test_repeated_wrapper_cancellation_joins_independent_real_cleanup(
    harness, monkeypatch, kind
):
    h = harness
    producer = _Gate()
    cleanup = _Gate()
    search = h.search.search
    close = h.lifecycle.close_turn
    route_terminal = asyncio.Event()

    async def gated_search(request):
        await producer.wait()
        return await search(request)

    async def gated_close(**kwargs):
        assert producer.terminal.is_set()
        await cleanup.wait()
        try:
            return await close(**kwargs)
        finally:
            route_terminal.set()

    monkeypatch.setattr(h.search, "search", gated_search)
    monkeypatch.setattr(h.lifecycle, "close_turn", gated_close)
    public, run = await _start(h, kind)
    cancel = None
    try:
        await _wait(producer.entered)
        cancel = asyncio.create_task(h.sessions.cancel(h.turn.turn_id, "privacy"))
        await _wait(cleanup.entered)
        assert producer.terminal.is_set()
        for _ in range(2):
            run.cancel()
            await asyncio.sleep(0)
            assert not run.done() and not cancel.done()
            assert not cleanup.release.is_set() and not route_terminal.is_set()
            assert h.sessions.active is not None
        cleanup.release.set()
        async with asyncio.timeout(5):
            await asyncio.shield(cancel)
            output = await asyncio.shield(run)
        assert output.outcome == "cancelled"
        assert route_terminal.is_set()
        _assert_terminal(h, public)
    finally:
        await _settle(h, tuple(t for t in (run, cancel) if t is not None), (producer, cleanup))
