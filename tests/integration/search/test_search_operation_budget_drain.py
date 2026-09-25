from __future__ import annotations

import asyncio
import threading
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from tuntun_contracts.base import canonical_bytes
from tuntun_contracts.budget import BudgetReconciliationRequest
from tuntun_contracts.ports import TurnInput
from tuntun_contracts.search import SearchRouteAuthorization
from tuntun_core.adapters.reachy.completed_audio import (
    BoundedCompletedTurnAudio,
    CompletedAudioStream,
    PersistentTurnAudioClaims,
)
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.bootstrap.container import _SqlSearchRoutePersistence, build_workflow
from tuntun_core.services.budget.guard import BudgetGuard, BudgetTurnBindingV1
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker, TurnDrain
from tuntun_core.services.search import workflow as search_workflow
from tuntun_core.services.search.consent_budget import SearchBudgetService
from tuntun_core.services.search.mode_policy import WebModePolicy
from tuntun_core.services.search.route_authorization import (
    SearchRouteRevocationEffects,
    SearchRouteRevocationOutbox,
    SearchRouteTurnLifecycle,
    SqlSearchRouteAuthorizations,
)
from tuntun_core.services.search.source_gate import SourceGate
from tuntun_core.services.sessions.manager import SessionManager
from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, TurnCoordinator

from tests.contract.reachy.test_completed_turn_audio import _Chunks, _CompletedAudioSource
from tests.integration.budget.test_turn_cancellation_drain import (
    _durable_state,
    _event,
    _SyntheticReachy,
)
from tests.integration.search import test_controlled_search_workflow_composition as composition
from tests.integration.search import test_search_workflow_branching as branching
from tests.integration.search.test_search_revocation import CommitSignalProbe
from tests.integration.search.test_search_status_budget_writes import database as search_database
from tests.integration.search.test_two_pass_search import Resolver
from tests.security.search.test_redirect_gate import HeadTransport
from tests.unit.search.test_mode_policy import (
    ConsentRepo,
    PolicyVersions,
    ProviderReviews,
    compliance_store,
)

pytest_plugins = ("tests.fixtures.provider_routes", "tests.fixtures.budget")
__all__ = ["search_database"]


@pytest_asyncio.fixture
async def route_uow_factory(search_database):
    # Shared database fixture owns shutdown/lease; no independent factory here.
    yield search_database.factory


class _ObservedBudget:
    def __init__(self, guard):
        self.guard = guard
        self.reservations = []
        self.entered = asyncio.Event()
        self.allow_reserve = asyncio.Event()
        self.reserve_terminal = asyncio.Event()
        self.worker_terminal = threading.Event()
        self.scans_after_terminal = []
        self.scan_results = []
        self.scan_completed = asyncio.Event()

    def _prepare_reservation(self, request, *, reservation_id):
        return self.guard._prepare_reservation(request, reservation_id=reservation_id)

    def _prepared_reservation_input(self, prepared):
        return self.guard._prepared_reservation_input(prepared)

    def _prepared_reservation_from_input(self, payload):
        return self.guard._prepared_reservation_from_input(payload)

    async def _read_committed_search_reservation(self, prepared, **kwargs):
        return await self.guard._read_committed_search_reservation(prepared, **kwargs)

    async def _reserve_search(self, prepared, **kwargs):
        request, _, _ = self.guard._prepared_finance(prepared)
        self.reservations.append(request)
        self.entered.set()
        try:
            await self.allow_reserve.wait()
            return await self.guard._reserve_search(prepared, **kwargs)
        finally:
            self.reserve_terminal.set()

    async def reserve(self, request):
        self.reservations.append(request)
        self.entered.set()
        try:
            await self.allow_reserve.wait()
            return await self.guard.reserve(request)
        finally:
            # Guard.reserve's real async-with/UoW exit precedes this observation.
            self.reserve_terminal.set()

    async def release_unsent(self, *args):
        return await self.guard.release_unsent(*args)

    async def reconcile_turn(self, request):
        self.scans_after_terminal.append(
            (self.worker_terminal.is_set(), self.reserve_terminal.is_set())
        )
        result = await self.guard.reconcile_turn(request)
        self.scan_results.append(result)
        self.scan_completed.set()
        return result


class _ForbiddenProvider:
    def __init__(self):
        self.invocations = []

    async def authorize(self, *args, **kwargs):
        self.invocations.append("authorize")
        raise AssertionError("cancelled reservation reached adapter authority")

    def build_for(self, **kwargs):
        self.invocations.append("orchestrator")
        raise AssertionError("cancelled reservation reached provider orchestration")


class _Context:
    async def prepare(self, turn_id, transcript):
        assert turn_id == composition.TURN_ID
        return composition._provider_context()


@pytest_asyncio.fixture
async def search_harness(
    route_uow_factory, route_clock, catalog, provider_reviews, budget_evidence, search_database
):
    signal = CommitSignalProbe()
    route_uow_factory.register_commit_signal("search_route_revocation", signal)
    guard = BudgetGuard(
        route_uow_factory,
        route_clock,
        catalog,
        provider_reviews,
        budget_evidence,
        hard_limit=150_000_000,
        soft_limit=100_000_000,
    )
    budget = _ObservedBudget(guard)
    tracker = PrivacyOperationTracker(None)
    coordinator = TurnCoordinator(budget, _SyntheticReachy(), route_clock, operations=tracker)
    sessions = SessionManager(coordinator)

    def resolve_admission(turn_id):
        admission = sessions.active
        if admission is None or admission.turn_id != turn_id:
            raise PermissionError("search_admission_unavailable")
        return admission

    assert route_uow_factory is search_database.factory
    graph = composition._status_graph(search_database, route_clock, budget_evidence)
    async with route_uow_factory() as original:
        await original.run_sync(graph["status_repository"].install_legacy_index_in_uow)
        await original.commit()
    policy = WebModePolicy(
        clock=route_clock.now,
        consents=ConsentRepo(expected_now=route_clock.now()),
        budget=SearchBudgetService(
            budget,
            status=graph["status"]._worker_facet(),
            status_repository=graph["status_repository"],
        ),
        routes=_SqlSearchRoutePersistence(
            uow_factory=route_uow_factory,
            routes=SqlSearchRouteAuthorizations(),
            status=graph["status"]._worker_facet(),
            status_repository=graph["status_repository"],
        ),
        citation_compliance=compliance_store(now=route_clock.now()),
        provider_reviews=ProviderReviews(),
        policy_versions=PolicyVersions(),
    )
    lifecycle = SearchRouteTurnLifecycle(
        uow_factory=route_uow_factory,
        revocation_effects=SearchRouteRevocationEffects(SearchRouteRevocationOutbox()),
        clock=route_clock.now,
    )
    forbidden = _ForbiddenProvider()
    events = []
    facade = search_workflow.ControlledSearchWorkflow(
        **graph,
        operations=tracker,
        resolve_admission=resolve_admission,
        authority_provider=composition._AuthorityProvider(events, search_workflow),
        intent_builder=composition._IntentBuilder(events, search_workflow),
        mode_policy=policy,
        adapter_authorizer=forbidden,
        orchestrator_factory=forbidden,
        citation_registries=search_workflow.InMemoryCitationRegistryManager(
            source_gate=SourceGate(Resolver()),
            head_transport=HeadTransport(),
            clock=route_clock,
        ),
        route_lifecycle=lifecycle,
        first_pass_wire_body_builder=composition._first_pass_wire_body,
        commitment_root=composition.ROOT,
        request_commitment_key_id=composition.KEY_ID,
    )
    return SimpleNamespace(
        guard=guard,
        budget=budget,
        tracker=tracker,
        coordinator=coordinator,
        sessions=sessions,
        facade=facade,
        forbidden=forbidden,
        events=events,
    )


def _gate_commit(monkeypatch, budget):
    entered = asyncio.Event()
    allow_commit = threading.Event()
    loop = asyncio.get_running_loop()
    original = UnitOfWork.commit
    held = False

    def commit(uow):
        nonlocal held
        request = budget.reservations[-1] if budget.reservations else None
        row = (
            None
            if request is None
            else uow.exec_driver_sql(
                "SELECT id FROM budget_reservations "
                "WHERE request_id=? AND attempt_id=? AND category='web_search'",
                (str(request.request_id), str(request.attempt_id)),
            ).fetchone()
        )
        if held or row is None:
            return original(uow)
        held = True
        loop.call_soon_threadsafe(entered.set)
        try:
            if not allow_commit.wait(5.0):
                raise TimeoutError("test commit gate was not released")
            original(uow)
        finally:
            budget.worker_terminal.set()

    monkeypatch.setattr(UnitOfWork, "commit", commit)
    return entered, allow_commit


async def _assert_settled(harness, factory):
    (request,) = harness.budget.reservations
    async with factory() as uow:
        reservation_id, routes = await uow.run_sync(
            lambda db: (
                UUID(
                    db.exec_driver_sql(
                        "SELECT id FROM budget_reservations WHERE request_id=? AND attempt_id=?",
                        (str(request.request_id), str(request.attempt_id)),
                    ).scalar_one()
                ),
                db.exec_driver_sql(
                    "SELECT value_json FROM runtime_settings "
                    "WHERE key LIKE 'search.route.authorization.%'"
                )
                .scalars()
                .all(),
            )
        )
        await uow.rollback()
    state = await _durable_state(factory, reservation_id)
    expected = canonical_bytes(
        BudgetTurnBindingV1(
            household_id=composition.HOUSEHOLD_ID,
            turn_id=composition.TURN_ID,
            request_id=request.request_id,
            attempt_id=request.attempt_id,
        )
    ).decode("utf-8")
    assert state[0][:2] == ("released", "finished")
    assert state[1:] == (expected, 0, 0)
    assert all(
        SearchRouteAuthorization.model_validate_json(value).turn_id != composition.TURN_ID
        for value in routes
    )
    assert not routes  # Cancellation committed the reservation before a route could exist.
    assert harness.budget.scans_after_terminal == [(True, True)]
    assert len(harness.budget.scan_results) == 1
    assert not harness.forbidden.invocations
    assert harness.sessions.active is None
    assert harness.coordinator.state is CoordinatorState.IDLE
    assert harness.coordinator.tracked_attempts(composition.TURN_ID) == frozenset()
    assert (
        await harness.guard.reconcile_turn(
            BudgetReconciliationRequest(turn_id=composition.TURN_ID, proofs=())
        )
        == ()
    )
    assert await _durable_state(factory, reservation_id) == state


async def _cleanup(harness, tasks, allow_commit):
    # Release independent gates before joining any application/database owner.
    harness.budget.allow_reserve.set()
    allow_commit.set()
    for task in tasks:
        if task is not None and not task.done():
            task.cancel()
    async with asyncio.timeout(10.0):
        await asyncio.gather(*(task for task in tasks if task is not None), return_exceptions=True)
        await harness.facade.close_turn(composition.TURN_ID, "cancel")
        if harness.sessions.active is not None:
            await harness.sessions.cancel(composition.TURN_ID, "privacy")


@pytest.mark.asyncio
async def test_actual_wrapper_joins_search_reserve_worker_before_reconciliation(
    search_harness,
    route_uow_factory,
    route_clock,
    monkeypatch,
):
    """Existing tracked engine ownership is a control, not isolated lease proof."""
    h = search_harness
    entered, allow_commit = _gate_commit(monkeypatch, h.budget)
    join_entered = asyncio.Event()
    original_join = TurnCoordinator._join_tracked

    async def join(coordinator, turn_id, tasks):
        join_entered.set()
        return await original_join(coordinator, turn_id, tasks)

    monkeypatch.setattr(TurnCoordinator, "_join_tracked", join)
    turn = TurnInput(
        turn_id=composition.TURN_ID, household_id=composition.HOUSEHOLD_ID, device_id=uuid4()
    )
    source = _CompletedAudioSource(
        CompletedAudioStream(
            turn_id=turn.turn_id,
            household_id=turn.household_id,
            device_id=turn.device_id,
            duration_ms=40,
            chunks=_Chunks((b"private-audio",)),
        )
    )
    public = build_workflow(
        branching._Ports(h.events, "unreachable"),
        BoundedCompletedTurnAudio(
            source, PersistentTurnAudioClaims(route_uow_factory, route_clock)
        ),
        h.coordinator,
        context_provider=_Context(),
        provider_egress=branching._provider_egress(h.events),
        controlled_search=h.facade,
        session_manager=h.sessions,
        workflow_name="linear",
    )
    public_run = cancellation = None
    try:
        await h.sessions.open(
            turn.household_id, turn.turn_id, context_session_id=composition.SESSION_ID
        )
        h.budget.allow_reserve.set()
        public_run = asyncio.create_task(public.run(turn))
        await _event(entered)
        cancellation = asyncio.create_task(h.sessions.cancel(turn.turn_id, "privacy"))
        await _event(join_entered)
        assert not h.budget.worker_terminal.is_set() and not h.budget.reserve_terminal.is_set()
        assert not h.budget.scans_after_terminal and not cancellation.done()
        assert not h.forbidden.invocations and not public_run.done()
        allow_commit.set()
        async with asyncio.timeout(5.0):
            await cancellation
            output = await public_run
        assert output.outcome == "cancelled"
        assert source.open_streams == 0
        assert not any(event.startswith("baseline.") for event in h.events)
        await _assert_settled(h, route_uow_factory)
    finally:
        await _cleanup(h, (public_run, cancellation), allow_commit)


@pytest.mark.asyncio
async def test_unregistered_search_drain_covers_late_reserve_commit(
    search_harness,
    route_uow_factory,
    monkeypatch,
):
    """No tracked execute Task can hide absent pre-reservation search coverage."""
    h = search_harness
    entered, allow_commit = _gate_commit(monkeypatch, h.budget)
    drain_entered = asyncio.Event()
    original_wait = TurnDrain.wait

    async def wait(drain, *, deadline):
        drain_entered.set()
        return await original_wait(drain, deadline=deadline)

    monkeypatch.setattr(TurnDrain, "wait", wait)
    work = cancellation = None
    try:
        await h.sessions.open(
            composition.HOUSEHOLD_ID, composition.TURN_ID, context_session_id=composition.SESSION_ID
        )
        work = asyncio.create_task(
            h.facade.decide(composition.TURN_ID, composition._provider_context())
        )
        await _event(h.budget.entered)
        assert h.tracker._entries
        # A real owned write must claim before close; closing revokes an
        # unclaimed reservation. Hold its genuine commit before sealing.
        h.budget.allow_reserve.set()
        await _event(entered)
        cancellation = asyncio.create_task(h.sessions.cancel(composition.TURN_ID, "privacy"))
        await _event(drain_entered)
        assert h.coordinator.tracked_attempts(composition.TURN_ID) == frozenset()
        assert not h.budget.scans_after_terminal and not cancellation.done()
        # The direct caller owns cancellation, as in the unregistered AttemptRunner witness.
        work.cancel()
        assert not h.budget.worker_terminal.is_set() and not h.budget.reserve_terminal.is_set()
        assert not h.budget.scans_after_terminal and not cancellation.done()
        allow_commit.set()
        async with asyncio.timeout(5.0):
            with pytest.raises(asyncio.CancelledError):
                await work
            await cancellation
        await _assert_settled(h, route_uow_factory)
    finally:
        await _cleanup(h, (work, cancellation), allow_commit)


@pytest.mark.asyncio
async def test_unregistered_search_drain_covers_queued_reserve_before_claim(
    search_harness,
    route_uow_factory,
    monkeypatch,
):
    """Sealed drain must wait for a queued body whose first claim is revoked."""
    h = search_harness
    drain_entered = asyncio.Event()
    drain_terminal = asyncio.Event()
    drains = []
    drain_owners = []
    reserve_errors = []
    reservation_originals = []
    original_wait = TurnDrain.wait
    original_reserve = h.guard._reserve_search
    original_factory = h.guard._uow_factory
    work = cancellation = None
    primary = None

    async def wait(drain, *, deadline):
        drains.append(drain)
        drain_owners.append(asyncio.current_task())
        drain_entered.set()
        try:
            return await original_wait(drain, deadline=deadline)
        finally:
            drain_terminal.set()

    async def reserve(prepared, **kwargs):
        try:
            return await original_reserve(prepared, **kwargs)
        except BaseException as error:
            reserve_errors.append(error)
            raise

    def factory():
        original = original_factory()
        if asyncio.current_task() is work:
            reservation_originals.append(original)
        return original

    async def observe(event, *owners):
        observation = asyncio.create_task(event.wait())
        try:
            async with asyncio.timeout(5.0):
                done, _ = await asyncio.wait(
                    {observation, *owners}, return_when=asyncio.FIRST_COMPLETED
                )
                for owner in owners:
                    if owner in done:
                        owner.result()  # Surface the actual premature owner failure.
                        raise AssertionError("owner completed before the held boundary")
                await observation
        finally:
            observation.cancel()
            await asyncio.gather(observation, return_exceptions=True)

    async def assert_no_production():
        (request,) = h.budget.reservations
        async with route_uow_factory() as original:
            counts = await original.run_sync(
                lambda db: (
                    db.exec_driver_sql(
                        "SELECT count(*) FROM budget_reservations "
                        "WHERE request_id=? AND attempt_id=?",
                        (str(request.request_id), str(request.attempt_id)),
                    ).scalar_one(),
                    db.exec_driver_sql(
                        "SELECT count(*) FROM runtime_settings "
                        "WHERE key LIKE 'search.route.authorization.%'"
                    ).scalar_one(),
                    db.exec_driver_sql("SELECT count(*) FROM provider_calls").scalar_one(),
                    db.exec_driver_sql("SELECT count(*) FROM cost_ledger").scalar_one(),
                )
            )
            await original.rollback()
        assert counts == (0, 0, 0, 0)
        assert not h.forbidden.invocations

    monkeypatch.setattr(TurnDrain, "wait", wait)
    monkeypatch.setattr(h.guard, "_reserve_search", reserve)
    monkeypatch.setattr(h.guard, "_uow_factory", factory)
    try:
        await h.sessions.open(
            composition.HOUSEHOLD_ID, composition.TURN_ID, context_session_id=composition.SESSION_ID
        )
        work = asyncio.create_task(
            h.facade.decide(composition.TURN_ID, composition._provider_context())
        )
        await observe(h.budget.entered, work)
        assert not h.budget.allow_reserve.is_set()
        cancellation = asyncio.create_task(h.sessions.cancel(composition.TURN_ID, "privacy"))
        await observe(drain_entered, work, cancellation)
        (drain,) = drains
        (drain_owner,) = drain_owners
        assert drain_owner is not None
        assert drain is h.coordinator._operation_drain
        assert not h.coordinator._tasks.get(composition.TURN_ID)
        assert h.coordinator.tracked_attempts(composition.TURN_ID) == frozenset()
        with pytest.raises(RuntimeError, match="^operation_pending$"):
            drain.require_drained()
        # Wait on the actual coordinator barrier, not an additional tracked wrapper.
        done, _ = await asyncio.wait({drain_owner, work, cancellation}, timeout=0.05)
        for owner in done:
            owner.result()
        assert not done and not drain_terminal.is_set()
        assert h.tracker._waiters
        assert not h.budget.reserve_terminal.is_set()
        assert not h.budget.scans_after_terminal
        assert not reservation_originals and not reserve_errors
        await assert_no_production()
        assert not cancellation.done() and not drain_owner.done()
        assert not h.budget.scans_after_terminal

        h.budget.allow_reserve.set()
        async with asyncio.timeout(5.0):
            with pytest.raises(RuntimeError) as rejected:
                await work
        assert type(rejected.value) is RuntimeError
        assert rejected.value.args == ("operation_turn_sealed",)
        assert reserve_errors == [rejected.value]
        assert h.budget.reserve_terminal.is_set()
        # Guard ownership rejection precedes original creation/entry; no rollback is claimed.
        assert not reservation_originals
        await assert_no_production()

        # Keep the genuine complete cleanup contract, even while D still blocks it.
        async with asyncio.timeout(5.0):
            await cancellation
        assert drain_terminal.is_set() and drain_owner.done()
        drain_owner.result()
        assert not h.tracker._entries
        assert h.budget.scans_after_terminal == [(False, True)]
        assert h.budget.scan_results == [()]
        assert h.sessions.active is None
        assert h.coordinator.state is CoordinatorState.IDLE
        assert h.coordinator.tracked_attempts(composition.TURN_ID) == frozenset()
        assert (
            await h.guard.reconcile_turn(
                BudgetReconciliationRequest(turn_id=composition.TURN_ID, proofs=())
            )
            == ()
        )
        await assert_no_production()
    except BaseException as error:
        primary = error
        raise
    finally:
        h.budget.allow_reserve.set()
        try:
            async with asyncio.timeout(10.0):
                await asyncio.gather(
                    *(task for task in (work, cancellation, *drain_owners) if task is not None),
                    return_exceptions=True,
                )
                await h.facade.close_turn(composition.TURN_ID, "cancel")
                if h.sessions.active is not None:
                    await h.sessions.cancel(composition.TURN_ID, "privacy")
        except BaseException:
            if primary is None:
                raise
            BaseException.add_note(primary, "queued reservation cleanup also failed")
