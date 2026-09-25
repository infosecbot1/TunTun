from __future__ import annotations

import asyncio
import inspect
from contextlib import asynccontextmanager
from dataclasses import replace
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest
from tuntun_core.services.privacy.operation_lifetime import (
    CoverageFaultCode,
    PrivacyOperationTracker,
)
from tuntun_core.services.search import workflow as search_workflow
from tuntun_core.services.search.operation_handoff import _Cleanup, _OperationHandoff, _Record
from tuntun_core.services.sessions.manager import SessionAdmission
from tuntun_core.workflows.conversation import SearchCloseReason

from tests.integration.search import test_controlled_search_workflow_composition as fixtures
from tests.integration.search import test_two_pass_search as two_pass
from tests.integration.search.test_controlled_search_workflow_composition import (
    status_graph,  # noqa: F401
)
from tests.integration.search.test_search_status_budget_writes import (  # noqa: F401
    database,
    route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
__all__ = ["database", "route_clock", "status_graph"]


@asynccontextmanager
async def _actual_graph(database, clock, catalog, evidence):
    from tuntun_core.services.search.route_authorization import (
        SearchRouteRevocationEffects,
        SearchRouteTurnLifecycle,
    )

    from tests.fixtures.search_answer_path import answer_fixture
    from tests.integration.search.test_search_operation_engine_handoff import _Orchestrators

    async def invoke(payload):
        return two_pass._response_for(
            (two_pass._source("https://public.example.test/weather", "Temperature is 25 C."),)
        )

    async with answer_fixture(
        database, clock, catalog, evidence, invoke=invoke, orchestrators=_Orchestrators
    ) as f:
        lifecycle = SearchRouteTurnLifecycle(
            uow_factory=database.factory,
            revocation_effects=SearchRouteRevocationEffects(
                f.identity_container.search_route_revocation_outbox
            ),
            clock=clock.now,
        )
        f.workflow._route_lifecycle = f.workflow._handoff.routes = lifecycle
        f.workflow._resolve_admission = lambda turn: f.admission
        f.workflow._handoff.resolve_admission = f.workflow._resolve_admission
        yield f


def _dependencies(status_graph) -> dict[str, Any]:
    events: list[str] = []
    tracker = PrivacyOperationTracker(None)
    tracker.admit_turn(household_id=fixtures.HOUSEHOLD_ID, turn_id=fixtures.TURN_ID, permit=None)
    admission = SessionAdmission(
        fixtures.HOUSEHOLD_ID, fixtures.TURN_ID, context_session_id=fixtures.SESSION_ID
    )

    def resolve(turn_id: Any) -> SessionAdmission:
        if turn_id != admission.turn_id:
            raise PermissionError("search_admission_unavailable")
        return admission

    return dict(
        **status_graph,
        operations=tracker,
        resolve_admission=resolve,
        authority_provider=fixtures._AuthorityProvider(events, search_workflow),
        intent_builder=fixtures._IntentBuilder(events, search_workflow),
        mode_policy=fixtures._ModePolicy(events),
        adapter_authorizer=fixtures._AdapterAuthorizer(events),
        orchestrator_factory=fixtures._OrchestratorFactory(events),
        citation_registries=fixtures._CitationRegistries(events),
        route_lifecycle=fixtures._RouteLifecycle(events),
        first_pass_wire_body_builder=fixtures._first_pass_wire_body,
        commitment_root=fixtures.ROOT,
        request_commitment_key_id=fixtures.KEY_ID,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("dependency", ["operations", "resolve_admission"])
async def test_constructor_requires_tracking_dependencies(status_graph, dependency: str) -> None:
    dependencies = _dependencies(status_graph)
    dependencies.pop(dependency)
    with pytest.raises(TypeError, match=dependency):
        search_workflow.ControlledSearchWorkflow(**dependencies)


@pytest.mark.asyncio
@pytest.mark.parametrize("dependency", ["operations", "resolve_admission"])
async def test_constructor_rejects_wrong_tracking_dependencies(
    status_graph, dependency: str
) -> None:
    dependencies = _dependencies(status_graph)
    dependencies[dependency] = object()
    with pytest.raises(TypeError, match="search.*required"):
        search_workflow.ControlledSearchWorkflow(**dependencies)


@pytest.mark.asyncio
async def test_constructor_keeps_exact_tracking_dependencies(status_graph) -> None:
    dependencies = _dependencies(status_graph)
    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
    assert facade._operations is dependencies["operations"]
    assert facade._resolve_admission is dependencies["resolve_admission"]
    assert facade._route_lifecycle is dependencies["route_lifecycle"]
    assert facade._handoff.routes is dependencies["route_lifecycle"]
    assert facade._handoff.citations is dependencies["citation_registries"]
    assert facade._handoff.status is dependencies["status"]
    assert facade._uow_factory is dependencies["uow_factory"]
    assert facade._handoff._uow_factory is dependencies["uow_factory"]
    assert facade._status_repository is dependencies["status_repository"]
    assert facade._handoff._status_repository is dependencies["status_repository"]


@pytest.mark.asyncio
@pytest.mark.parametrize("stage", ["authority_provider", "mode_policy", "adapter_authorizer"])
async def test_actual_facade_body_blocks_drain_at_producing_stage(status_graph, stage: str) -> None:
    dependencies = _dependencies(status_graph)
    entered, release, terminal = asyncio.Event(), asyncio.Event(), asyncio.Event()
    method = {
        "authority_provider": "prepare",
        "mode_policy": "decide",
        "adapter_authorizer": "authorize",
    }[stage]
    original = getattr(dependencies[stage], method)

    async def held(*args: Any, **kwargs: Any) -> Any:
        entered.set()
        try:
            await release.wait()
            return await original(*args, **kwargs)
        finally:
            terminal.set()

    setattr(dependencies[stage], method, held)
    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
    tracker = dependencies["operations"]
    binding = tracker.require_active_turn(
        household_id=fixtures.HOUSEHOLD_ID, turn_id=fixtures.TURN_ID
    )
    if stage == "adapter_authorizer":
        plan = await facade.decide(fixtures.TURN_ID, fixtures._provider_context())
        work = asyncio.create_task(facade.answer(fixtures.TURN_ID, plan))
    else:
        work = asyncio.create_task(facade.decide(fixtures.TURN_ID, fixtures._provider_context()))
    try:
        await entered.wait()
        drain = tracker.seal_turn(binding)
        with pytest.raises(RuntimeError, match="operation_pending"):
            drain.require_drained()
        assert not work.done() and not terminal.is_set()
    finally:
        release.set()
        await asyncio.gather(work, return_exceptions=True)
        await facade.close_turn(fixtures.TURN_ID, "cancel")
        drain = tracker.seal_turn(binding)
        drain.require_drained()
        tracker.retire_turn(binding)


@pytest.mark.asyncio
@pytest.mark.parametrize("invalid", ["object", "turn", "household", "session"])
async def test_admission_rejection_precedes_authority(status_graph, invalid: str) -> None:
    dependencies = _dependencies(status_graph)
    admission = dependencies["resolve_admission"](fixtures.TURN_ID)
    if invalid == "object":
        admission = object()
    elif invalid == "turn":
        admission = replace(admission, turn_id=fixtures.SESSION_ID)
    elif invalid == "household":
        admission = replace(admission, household_id=fixtures.SESSION_ID)
    else:
        object.__setattr__(admission, "context_session_id", None)
    dependencies["resolve_admission"] = lambda _: admission
    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
    try:
        with pytest.raises((TypeError, PermissionError, RuntimeError)):
            await facade.decide(fixtures.TURN_ID, fixtures._provider_context())
        assert dependencies["authority_provider"]._events == []
    finally:
        await facade.close_turn(fixtures.TURN_ID, "cancel")


@pytest.mark.asyncio
async def test_pending_plan_identity_and_cross_task_answer(
    database,
    route_clock,
    catalog,
    budget_evidence,
) -> None:
    async with _actual_graph(database, route_clock, catalog, budget_evidence) as f:
        facade, turn_id = f.workflow, f.admission.turn_id
        plan = await facade.decide(turn_id, fixtures._provider_context())
        calls = []
        authorize = facade._adapter_authorizer.authorize

        async def observed(**kwargs):
            calls.append(kwargs)
            return await authorize(**kwargs)

        facade._adapter_authorizer.authorize = observed
        try:
            with pytest.raises(PermissionError, match="search_plan"):
                await facade.answer(turn_id, replace(plan))
            assert calls == []
            await asyncio.create_task(facade.answer(turn_id, plan))
            assert len(calls) == 1
            with pytest.raises(PermissionError, match="search_plan"):
                await facade.answer(turn_id, plan)
            with pytest.raises(PermissionError, match="search_operation"):
                await facade.decide(turn_id, fixtures._provider_context())
        finally:
            await facade.close_turn(turn_id, "cancel")


@pytest.mark.asyncio
async def test_close_fences_running_producer_and_joins_quiescence(status_graph) -> None:
    dependencies = _dependencies(status_graph)
    entered, release, closed = asyncio.Event(), asyncio.Event(), asyncio.Event()
    original = dependencies["mode_policy"].decide

    async def held(*args: Any, **kwargs: Any) -> Any:
        entered.set()
        await release.wait()
        return await original(*args, **kwargs)

    dependencies["mode_policy"].decide = held
    original_close = dependencies["route_lifecycle"].close_owned_turn

    async def close(
        *,
        handoff: _OperationHandoff,
        record: _Record,
        cleanup: _Cleanup,
        reason: SearchCloseReason,
    ) -> None:
        handoff._cleanup_owner(record, cleanup)
        assert handoff is facade._handoff
        await original_close(handoff=handoff, record=record, cleanup=cleanup, reason=reason)
        closed.set()

    dependencies["route_lifecycle"].close_owned_turn = close

    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
    work = asyncio.create_task(facade.decide(fixtures.TURN_ID, fixtures._provider_context()))
    closer = None
    try:
        await entered.wait()
        closer = asyncio.create_task(facade.close_turn(fixtures.TURN_ID, "cancel"))
        await closed.wait()
        await asyncio.sleep(0)
        assert not closer.done()
        release.set()
        with pytest.raises(RuntimeError, match="search_operation_closed"):
            await work
        await closer
        assert len(dependencies["route_lifecycle"].close_calls) == 2
        assert dependencies["citation_registries"].close_calls == [(fixtures.TURN_ID, "cancel")]
    finally:
        release.set()
        await asyncio.gather(work, *(() if closer is None else (closer,)), return_exceptions=True)
        await facade.close_turn(fixtures.TURN_ID, "cancel")


@pytest.mark.asyncio
@pytest.mark.parametrize("factory_kind", ["reject", "eager_reject", "prestart"])
async def test_setup_failure_fallback_waits_for_producer(status_graph, factory_kind: str) -> None:
    dependencies = _dependencies(status_graph)
    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
    entered, release = asyncio.Event(), asyncio.Event()
    original = dependencies["authority_provider"].prepare

    async def held(**kwargs: Any) -> Any:
        entered.set()
        await release.wait()
        return await original(**kwargs)

    dependencies["authority_provider"].prepare = held
    work = asyncio.create_task(facade.decide(fixtures.TURN_ID, fixtures._provider_context()))
    await entered.wait()
    loop = asyncio.get_running_loop()
    previous = loop.get_task_factory()
    rejected = RuntimeError("factory rejected")
    owners: list[asyncio.Task[Any]] = []
    wrappers: list[Any] = []
    invocations = 0

    def factory(loop: Any, coro: Any, **kwargs: Any) -> Any:
        nonlocal invocations
        invocations += 1
        wrappers.append(coro)
        if factory_kind == "eager_reject":
            owners.append(asyncio.Task(coro, loop=loop, eager_start=True, **kwargs))
        if factory_kind == "prestart":
            task = asyncio.Task(coro, loop=loop, **kwargs)
            owners.append(task)
            task.cancel("prestart")
            return task
        raise rejected

    # Existing caller task is created directly before configuring the factory.
    closer = asyncio.Task(facade.close_turn(fixtures.TURN_ID, "cancel"), loop=loop)
    loop.set_task_factory(factory)
    try:
        for _ in range(8):
            await asyncio.sleep(0)
        assert invocations == 1
        assert dependencies["route_lifecycle"].close_calls == []
        assert not closer.done()
        assert dependencies["operations"]._fault is CoverageFaultCode.CLEANUP_REQUEST_FAILED
    finally:
        loop.set_task_factory(previous)
        release.set()
        results = await asyncio.gather(work, closer, *owners, return_exceptions=True)
    assert isinstance(results[0], RuntimeError)
    if factory_kind != "prestart":
        assert results[1] is rejected
    else:
        assert isinstance(results[1], asyncio.CancelledError)
    assert all(inspect.getcoroutinestate(coro) == inspect.CORO_CLOSED for coro in wrappers)
    assert dependencies["operations"]._entries == {}
    assert len(dependencies["route_lifecycle"].close_calls) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("factory_kind", ["default", "custom", "eager"])
async def test_shared_owner_published_before_start_and_repeated_cancel(
    status_graph, factory_kind: str
) -> None:
    dependencies = _dependencies(status_graph)
    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
    await facade.decide(fixtures.TURN_ID, fixtures._provider_context())
    entered, release = asyncio.Event(), asyncio.Event()
    owners: list[asyncio.Task[Any]] = []
    original = dependencies["route_lifecycle"].close_owned_turn

    async def held(
        *,
        handoff: _OperationHandoff,
        record: _Record,
        cleanup: _Cleanup,
        reason: SearchCloseReason,
    ) -> None:
        handoff._cleanup_owner(record, cleanup)
        assert handoff is facade._handoff and handoff.current is record
        assert record.cleanup is cleanup
        owner = asyncio.current_task()
        assert owner is not None and cleanup.owner is owner
        owners.append(owner)
        entered.set()
        await release.wait()
        await original(handoff=handoff, record=record, cleanup=cleanup, reason=reason)

    dependencies["route_lifecycle"].close_owned_turn = held

    loop = asyncio.get_running_loop()
    previous = loop.get_task_factory()
    calls = 0

    class TrustedTask(asyncio.Task[Any]):
        def done(self) -> bool:
            raise AssertionError("untrusted done")

        def result(self) -> Any:
            raise AssertionError("untrusted result")

    def factory(loop: Any, coro: Any, **kwargs: Any) -> Any:
        nonlocal calls
        calls += 1
        return TrustedTask(coro, loop=loop, eager_start=factory_kind == "eager", **kwargs)

    closer = asyncio.Task(facade.close_turn(fixtures.TURN_ID, "cancel"), loop=loop)
    if factory_kind != "default":
        loop.set_task_factory(factory)
    try:
        await entered.wait()
        loop.set_task_factory(previous)
        closer.cancel("first")
        await asyncio.sleep(0)
        closer.cancel("second")
        await asyncio.sleep(0)
        assert not closer.done()
        assert not asyncio.Future.done(owners[0])
        release.set()
        with pytest.raises(asyncio.CancelledError) as caught:
            await closer
        assert caught.value.args == ("first",)
        assert calls == (0 if factory_kind == "default" else 1)
        assert dependencies["operations"]._fault is None
        assert dependencies["operations"]._entries == {}
    finally:
        loop.set_task_factory(previous)
        release.set()
        await asyncio.gather(closer, return_exceptions=True)
        TrustedTask.done = asyncio.Task.done
        TrustedTask.result = asyncio.Task.result


class _HostileError(BaseException):
    def add_note(self, note: str) -> None:
        raise AssertionError("overridable note must not be called")


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["scalar", "cancel", "self_join", "hostile_note"])
async def test_cleanup_failures_are_terminal_and_failed_proof(status_graph, kind: str) -> None:
    dependencies = _dependencies(status_graph)
    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
    await facade.decide(fixtures.TURN_ID, fixtures._provider_context())
    primary = _HostileError("primary") if kind == "hostile_note" else BaseException("scalar")
    observed: list[str] = []

    async def routes(
        *,
        handoff: _OperationHandoff,
        record: _Record,
        cleanup: _Cleanup,
        reason: SearchCloseReason,
    ) -> None:
        handoff._cleanup_owner(record, cleanup)
        assert handoff is facade._handoff
        assert handoff.routes is dependencies["route_lifecycle"]
        observed.append("route")
        if kind == "cancel":
            owner = asyncio.current_task()
            assert owner is not None
            owner.cancel("internal")
            await asyncio.sleep(0)
        elif kind == "self_join":
            await facade.close_turn(fixtures.TURN_ID, "cancel")
        else:
            raise primary

    async def citations(**kwargs: Any) -> None:
        observed.append("citation")
        if kind == "hostile_note":
            raise ValueError("secondary")

    dependencies["route_lifecycle"].close_owned_turn = routes
    dependencies["citation_registries"].close_turn = citations
    with pytest.raises(BaseException) as caught:
        await facade.close_turn(fixtures.TURN_ID, "cancel")
    if kind in {"scalar", "hostile_note"}:
        assert caught.value is primary
    elif kind == "self_join":
        assert str(caught.value) == "search_cleanup_self_join"
    else:
        assert isinstance(caught.value, asyncio.CancelledError)
    assert observed == ["route", "citation"]
    assert dependencies["operations"]._entries == {}
    assert dependencies["operations"]._fault is CoverageFaultCode.CLEANUP_REQUEST_FAILED


@pytest.mark.asyncio
async def test_fallback_self_join_settles_and_preserves_setup_error(status_graph) -> None:
    dependencies = _dependencies(status_graph)
    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
    await facade.decide(fixtures.TURN_ID, fixtures._provider_context())
    observed: list[str] = []

    async def routes(
        *,
        handoff: _OperationHandoff,
        record: _Record,
        cleanup: _Cleanup,
        reason: SearchCloseReason,
    ) -> None:
        handoff._cleanup_owner(record, cleanup)
        assert handoff is facade._handoff
        assert handoff.routes is dependencies["route_lifecycle"]
        observed.append("route")
        await facade.close_turn(fixtures.TURN_ID, "cancel")

    dependencies["route_lifecycle"].close_owned_turn = routes

    setup = _HostileError("setup")

    def reject(*args: Any, **kwargs: Any) -> Any:
        raise setup

    loop = asyncio.get_running_loop()
    previous = loop.get_task_factory()
    loop.set_task_factory(reject)
    try:
        with pytest.raises(_HostileError) as caught:
            await facade.close_turn(fixtures.TURN_ID, "cancel")
        assert caught.value is setup
    finally:
        loop.set_task_factory(previous)
    assert observed == ["route"]
    assert dependencies["citation_registries"].close_calls == [(fixtures.TURN_ID, "cancel")]
    assert dependencies["operations"]._entries == {}


@pytest.mark.asyncio
@pytest.mark.parametrize("outcome", ["no_web", "success", "failure", "closed"])
async def test_same_binding_terminal_duplicate_decision(
    database,
    route_clock,
    catalog,
    budget_evidence,
    outcome: str,
) -> None:
    async with _actual_graph(database, route_clock, catalog, budget_evidence) as f:
        facade, turn_id = f.workflow, f.admission.turn_id
        original = facade._authority_provider.prepare
        calls = []

        async def observed(**kwargs):
            calls.append(kwargs)
            return await original(**kwargs)

        facade._authority_provider.prepare = observed
        if outcome == "no_web":
            facade._first_pass_wire_body_builder = lambda _: b""
        if outcome == "closed":
            await facade.close_turn(turn_id, "cancel")
        else:
            plan = await facade.decide(turn_id, fixtures._provider_context())
            if outcome == "success":
                await facade.answer(turn_id, plan)
            elif outcome == "failure":

                async def failing(**kwargs):
                    raise ValueError("producer")

                facade._adapter_authorizer.authorize = failing
                with pytest.raises(ValueError, match="producer"):
                    await facade.answer(turn_id, plan)
        count = len(calls)
        with pytest.raises(PermissionError, match="search_operation_already_used"):
            await facade.decide(turn_id, fixtures._provider_context())
        assert len(calls) == count and f.tracker._entries == {}


@pytest.mark.asyncio
async def test_old_direct_close_cannot_mutate_admitted_replacement_and_storage_is_bounded(
    database,
    route_clock,
    catalog,
    budget_evidence,
) -> None:
    from tuntun_core.services.providers.privacy_admission import capture_privacy_permit

    async with _actual_graph(database, route_clock, catalog, budget_evidence) as f:
        facade, tracker = f.workflow, f.tracker
        original_turn = f.admission.turn_id
        old_plan = await facade.decide(original_turn, fixtures._provider_context())
        await facade.answer(original_turn, old_plan)
        old_record = facade._handoff.current
        entered, release = asyncio.Event(), asyncio.Event()
        original_close = facade._route_lifecycle.close_turn

        async def held_close(**kwargs):
            if kwargs["turn_id"] == original_turn:
                entered.set()
                await release.wait()
            await original_close(**kwargs)

        facade._route_lifecycle.close_turn = held_close
        closing = asyncio.create_task(facade.close_turn(original_turn, "cancel"))
        try:
            await asyncio.wait_for(entered.wait(), timeout=10)
            for _ in range(8):
                # Genuine durable retirement is required before any tracker
                # retirement/replacement. Currently blocked by unreleased D.
                assert facade._handoff.current.status.retired, (
                    "original status owner still pending finish"
                )
                binding = tracker.require_active_turn(
                    household_id=f.admission.household_id,
                    turn_id=f.admission.turn_id,
                )
                tracker.seal_turn(binding).require_drained()
                tracker.retire_turn(binding)
                f.admission = SessionAdmission(
                    f.adult.household_id, uuid4(), context_session_id=uuid4()
                )
                tracker.admit_turn(
                    household_id=f.admission.household_id,
                    turn_id=f.admission.turn_id,
                    permit=capture_privacy_permit(f.privacy),
                )
                plan = await facade.decide(f.admission.turn_id, fixtures._provider_context())
                current = facade._handoff.current
                assert current is not old_record and current.plan is plan
                assert len(tracker._entries) == 1
                with pytest.raises(PermissionError, match="search_plan"):
                    await facade.answer(f.admission.turn_id, old_plan)
                release.set()
                await closing
                assert facade._handoff.current is current and current.plan is plan
                await facade.close_turn(f.admission.turn_id, "cancel")
                assert current.lease is None and current.cleanup is None and current.plan is None
        finally:
            release.set()
            await closing
            await facade.close_turn(f.admission.turn_id, "cancel")


@pytest.mark.asyncio
@pytest.mark.parametrize("target", ["authority", "route"])
@pytest.mark.parametrize("field", ["household_id", "session_id", "turn_id"])
async def test_prepared_and_issued_authority_matches_admission(
    status_graph, target: str, field: str
) -> None:
    dependencies = _dependencies(status_graph)
    if target == "authority":
        original = dependencies["authority_provider"].prepare

        async def authority(**kwargs: Any) -> Any:
            result = await original(**kwargs)
            wrong = uuid4()
            return replace(
                result, **{field: wrong}, reasoning=replace(result.reasoning, **{field: wrong})
            )

        dependencies["authority_provider"].prepare = authority
    else:
        original = dependencies["mode_policy"].decide

        async def policy(*args: Any, **kwargs: Any) -> Any:
            result = await original(*args, **kwargs)
            return result.model_copy(
                update={
                    "search_authorization": result.search_authorization.model_copy(
                        update={field: uuid4()}
                    )
                }
            )

        dependencies["mode_policy"].decide = policy
    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
    with pytest.raises(PermissionError, match="search_(authority|route)"):
        await facade.decide(fixtures.TURN_ID, fixtures._provider_context())
    assert dependencies["adapter_authorizer"].calls == []
    assert dependencies["operations"]._entries == {}


@pytest.mark.asyncio
async def test_pending_body_and_rejected_admission_does_not_consume_plan(status_graph) -> None:
    dependencies = _dependencies(status_graph)
    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
    plan = await facade.decide(fixtures.TURN_ID, fixtures._provider_context())
    tracker = dependencies["operations"]
    binding = tracker.require_active_turn(
        household_id=fixtures.HOUSEHOLD_ID, turn_id=fixtures.TURN_ID
    )
    drain = tracker.seal_turn(binding)
    with pytest.raises(RuntimeError, match="operation_pending"):
        drain.require_drained()
    with pytest.raises(RuntimeError, match="operation_turn_sealed"):
        await facade.answer(fixtures.TURN_ID, plan)
    assert facade._handoff.current.plan is plan
    assert dependencies["adapter_authorizer"].calls == []
    await facade.close_turn(fixtures.TURN_ID, "cancel")
    drain.require_drained()
    tracker.retire_turn(binding)


@pytest.mark.asyncio
async def test_concurrent_answer_does_not_reconsume_plan(
    database,
    route_clock,
    catalog,
    budget_evidence,
) -> None:
    async with _actual_graph(database, route_clock, catalog, budget_evidence) as f:
        facade, turn_id = f.workflow, f.admission.turn_id
        plan = await facade.decide(turn_id, fixtures._provider_context())
        entered, release = asyncio.Event(), asyncio.Event()
        calls = []
        original = facade._adapter_authorizer.authorize

        async def held(**kwargs):
            calls.append(kwargs)
            entered.set()
            await release.wait()
            return await original(**kwargs)

        facade._adapter_authorizer.authorize = held
        work = asyncio.create_task(facade.answer(turn_id, plan))
        try:
            await asyncio.wait_for(entered.wait(), timeout=10)
            with pytest.raises(PermissionError, match="search_plan"):
                await facade.answer(turn_id, plan)
            release.set()
            await work
            assert len(calls) == 1
        finally:
            release.set()
            await asyncio.gather(work, return_exceptions=True)
            await facade.close_turn(turn_id, "cancel")


@pytest.mark.asyncio
async def test_failure_hands_off_before_method_exit_and_external_close_coalesces(
    status_graph,
) -> None:
    dependencies = _dependencies(status_graph)
    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
    plan = await facade.decide(fixtures.TURN_ID, fixtures._provider_context())
    failure = _HostileError("producer failure")
    cleanup_entered, cleanup_release, caller_release = (
        asyncio.Event(),
        asyncio.Event(),
        asyncio.Event(),
    )
    returned = asyncio.Event()
    observed: list[Any] = []

    async def failing(**kwargs: Any) -> Any:
        raise failure

    original = dependencies["route_lifecycle"].close_owned_turn

    async def held(
        *,
        handoff: _OperationHandoff,
        record: _Record,
        cleanup: _Cleanup,
        reason: SearchCloseReason,
    ) -> None:
        handoff._cleanup_owner(record, cleanup)
        assert handoff is facade._handoff
        assert record.producer_quiescent is not None
        assert record.producer_quiescent.done()
        cleanup_entered.set()
        await cleanup_release.wait()
        await original(handoff=handoff, record=record, cleanup=cleanup, reason=reason)

    dependencies["adapter_authorizer"].authorize = failing
    dependencies["route_lifecycle"].close_owned_turn = held

    async def caller() -> None:
        try:
            await facade.answer(fixtures.TURN_ID, plan)
        except BaseException as error:
            observed.append(error)
        returned.set()
        await caller_release.wait()

    work = asyncio.create_task(caller())
    closer = None
    try:
        await cleanup_entered.wait()
        record = facade._handoff.current
        owner = record.cleanup.owner
        assert record.producer_quiescent.done() and not returned.is_set()
        closer = asyncio.create_task(facade.close_turn(fixtures.TURN_ID, "error"))
        work.cancel("later")
        await asyncio.sleep(0)
        work.cancel("again")
        await asyncio.sleep(0)
        assert record.cleanup.owner is owner and not owner.done()
        cleanup_release.set()
        await closer
        await returned.wait()
        assert observed == [failure]
        assert not work.done()
        assert dependencies["operations"]._entries == {}
        assert len(dependencies["route_lifecycle"].close_calls) == 1
    finally:
        cleanup_release.set()
        caller_release.set()
        await asyncio.gather(work, *(() if closer is None else (closer,)), return_exceptions=True)


@pytest.mark.asyncio
async def test_concurrent_wide_close_added_during_citation_await_is_not_lost(status_graph) -> None:
    dependencies = _dependencies(status_graph)
    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
    await facade.decide(fixtures.TURN_ID, fixtures._provider_context())
    entered, release = asyncio.Event(), asyncio.Event()
    original = dependencies["citation_registries"].close_turn

    async def held(**kwargs: Any) -> None:
        if kwargs["reason"] == "cancel":
            entered.set()
            await release.wait()
        await original(**kwargs)

    dependencies["citation_registries"].close_turn = held
    narrow = asyncio.create_task(facade.close_turn(fixtures.TURN_ID, "cancel"))
    wide = None
    try:
        await entered.wait()
        owner = facade._handoff.current.cleanup.owner
        wide = asyncio.create_task(facade.close_turn(fixtures.TURN_ID, "stop"))
        await asyncio.sleep(0)
        assert facade._handoff.current.cleanup.owner is owner
        release.set()
        await asyncio.gather(narrow, wide)
        assert dependencies["citation_registries"].close_calls == [
            (fixtures.TURN_ID, "cancel"),
            (fixtures.TURN_ID, "stop"),
        ]
    finally:
        release.set()
        await asyncio.gather(narrow, *(() if wide is None else (wide,)), return_exceptions=True)


@pytest.mark.asyncio
@pytest.mark.parametrize("late_close", [False, True])
async def test_actual_two_pass_body_and_late_citation_cleanup(
    database, route_clock, catalog, budget_evidence, late_close: bool
) -> None:
    from tuntun_core.services.search.route_authorization import (
        SearchRouteRevocationEffects,
        SearchRouteTurnLifecycle,
    )

    from tests.fixtures.search_answer_path import answer_fixture
    from tests.integration.search.test_search_operation_engine_handoff import _Orchestrators

    async def invoke(payload):
        return two_pass._response_for(
            (two_pass._source("https://public.example.test/weather", "Temperature is 25 C."),)
        )

    async with answer_fixture(
        database, route_clock, catalog, budget_evidence, invoke=invoke, orchestrators=_Orchestrators
    ) as f:
        facade, tracker = f.workflow, f.tracker
        factory = facade._orchestrator_factory
        search, receipts = factory.search, factory.receipts
        entered, release, terminal = asyncio.Event(), asyncio.Event(), asyncio.Event()
        close_calls = []
        original_record = receipts.record

        async def held_receipt(*args, **kwargs):
            entered.set()
            try:
                await release.wait()
                return await original_record(*args, **kwargs)
            finally:
                terminal.set()

        receipts.record = held_receipt
        citations = facade._citation_registries
        original_close = citations.close_turn

        async def citation_close(**kwargs):
            assert terminal.is_set()
            close_calls.append(kwargs)
            await original_close(**kwargs)

        citations.close_turn = citation_close
        lifecycle = SearchRouteTurnLifecycle(
            uow_factory=database.factory,
            revocation_effects=SearchRouteRevocationEffects(
                f.identity_container.search_route_revocation_outbox
            ),
            clock=route_clock.now,
        )
        facade._route_lifecycle = facade._handoff.routes = lifecycle
        turn_id = f.admission.turn_id
        plan = await facade.decide(turn_id, fixtures._provider_context())
        work = asyncio.create_task(facade.answer(turn_id, plan))
        closer = None
        binding = tracker.require_active_turn(household_id=f.adult.household_id, turn_id=turn_id)
        try:
            async with asyncio.timeout(10):
                await entered.wait()
            registry = citations._registries[f.admission.context_session_id]
            if late_close:
                closer = asyncio.create_task(facade.close_turn(turn_id, "cancel"))
                await asyncio.sleep(0)
            drain = tracker.seal_turn(binding)
            with pytest.raises(RuntimeError, match="operation_pending"):
                drain.require_drained()
            assert not terminal.is_set() and not work.done()
            release.set()
            with pytest.raises((RuntimeError, PermissionError)):
                await work
            if closer is not None:
                await closer
            drain.require_drained()
            assert len(search.requests) == 1 and len(receipts.drafts) == 1
            assert registry.count == 0 and close_calls
            tracker.retire_turn(binding)
        finally:
            release.set()
            await asyncio.gather(
                work, *(() if closer is None else (closer,)), return_exceptions=True
            )
            await facade.close_turn(turn_id, "cancel")


@pytest.mark.asyncio
async def test_direct_terminal_close_attempts_both_and_uses_base_note(status_graph) -> None:
    dependencies = _dependencies(status_graph)
    facade = search_workflow.ControlledSearchWorkflow(**dependencies)
    primary = _HostileError("route")
    observed: list[str] = []

    async def routes(**kwargs: Any) -> None:
        observed.append("route")
        raise primary

    async def citations(**kwargs: Any) -> None:
        observed.append("citation")
        raise ValueError("citation")

    dependencies["route_lifecycle"].close_turn = routes
    dependencies["citation_registries"].close_turn = citations
    for _ in range(2):
        with pytest.raises(_HostileError) as caught:
            await facade.close_turn(fixtures.TURN_ID, "stop")
        assert caught.value is primary
    assert observed == ["route", "citation", "route", "citation"]
    assert facade._handoff.current.cleanup is None
    assert dependencies["operations"]._entries == {}


@pytest.mark.asyncio
@pytest.mark.parametrize("method", ["close_turn", "close_owned_turn"])
@pytest.mark.parametrize("invalid", ["missing", "noncallable"])
async def test_constructor_requires_both_route_lifecycle_methods(
    status_graph, method: str, invalid: str
) -> None:
    dependencies = _dependencies(status_graph)
    routes = dependencies["route_lifecycle"]
    methods = {
        "close_turn": routes.close_turn,
        "close_owned_turn": routes.close_owned_turn,
    }
    if invalid == "missing":
        methods.pop(method)
    else:
        methods[method] = None
    dependencies["route_lifecycle"] = SimpleNamespace(**methods)
    with pytest.raises(TypeError, match="search route turn lifecycle required"):
        search_workflow.ControlledSearchWorkflow(**dependencies)
