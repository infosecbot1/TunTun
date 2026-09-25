"""Actual increment-A shared production graph and required dependency tests.

Construction proves identity and boundaries, not coverage, readiness or completion.
Activation and observed runtime evidence are recorded in the implementation report.
"""

# mypy: disable-error-code="no-untyped-def"
from __future__ import annotations

import os
import stat
import sys
from contextlib import asynccontextmanager, contextmanager, suppress
from uuid import uuid4

import pytest
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.search_status_repository import SqlSearchStatusRepository
from tuntun_core.bootstrap.container import _SqlSearchRoutePersistence
from tuntun_core.offline.actions import OfflineTurnRequestContextFactory
from tuntun_core.services.providers.search_capability_probe import SearchAdapterRegistry
from tuntun_core.services.search.active_tasks import SearchFirstPassTaskCanceller
from tuntun_core.services.search.consent_budget import SearchBudgetService
from tuntun_core.services.search.operation_handoff import _OperationHandoff
from tuntun_core.services.search.status_lifecycle import SearchStatusLifecycle
from tuntun_core.services.search.status_writes import _SearchStatusBridge
from tuntun_core.services.search.workflow import ControlledSearchWorkflow
from tuntun_core.workflows.conversation import LinearConversationEngine

from tests.integration.api.test_guest_bootstrap import (
    _CompletedAudio,
    _HeadTransport,
    _Identity,
    _Ports,
    _Profiles,
    _provider_egress,
)
from tests.integration.identity.test_production_container_wiring import (
    _build_privacy_enabled_production_container,
    _build_production_container,
    migrated_sqlcipher_engine,  # noqa: F401 -- existing all-migrations scratch fixture
)

__all__ = ["migrated_sqlcipher_engine"]


class _UnusedResolver:
    async def resolve(self, hostname, port):
        raise AssertionError(("construction must not resolve a host", hostname, port))


@asynccontextmanager
async def _production(tmp_path, engine, clock, *, privacy=True):
    """Reuse the genuine scratch builder and its never-started lease teardown."""
    factory = AsyncUnitOfWorkFactory(engine)
    production = None
    try:
        builder = (
            _build_privacy_enabled_production_container if privacy else _build_production_container
        )
        production = builder(tmp_path=tmp_path, async_uow_factory=factory, clock=clock)
        yield production, factory
    finally:
        # Every case leaves all owners unstarted. Do not turn teardown into a
        # successful operation/cleanup oracle; preserve primary assertion errors.
        primary = sys.exception()
        errors = []
        if production is not None:
            try:
                production.core_process_lease.release_after_shutdown()
            except BaseException as error:
                errors.append(error)
        try:
            await factory.aclose()
        except BaseException as error:
            errors.append(error)
        if primary is not None:
            for _ in errors:
                with suppress(BaseException):
                    BaseException.add_note(primary, "graph fixture teardown failed")
        elif errors:
            raise BaseExceptionGroup("graph fixture teardown failed", errors)
        # The imported migrated_sqlcipher_engine fixture disposes the real engine.
        # A failing ProductionContainer.build releases its own lease internally.


@contextmanager
def _forbid_composition_dispatch(monkeypatch, production):
    """Tripwires after synthetic build; never replace a positive authority."""

    def forbidden(*args, **kwargs):
        raise AssertionError("graph construction dispatched or read provider credentials")

    with monkeypatch.context() as patch:
        patch.setattr(type(production._provider_secret_provider), "get", forbidden)
        patch.setattr(type(production._runtime_provider_identities), "require_current", forbidden)
        patch.setattr(_Identity, "require_current_for_turn", forbidden)
        patch.setattr(_Profiles, "get_persona_projection", forbidden)
        yield


def _compose(production):
    return production.compose_controlled_search(
        identity=_Identity(uuid4()),
        profiles=_Profiles(),
        citation_head_transport=_HeadTransport(),
        source_resolver=_UnusedResolver(),
        commitment_root=b"s" * 32,
        commitment_key_id="search-graph-v1",
    )


def _graph(production):
    # Adopted increment-A names; no getattr fallback/default graph is allowed.
    return (
        production._search_status_lifecycle,
        production._search_status_bridge,
        production._search_status_repository,
    )


def _assert_same_graph(production, retained):
    for actual, expected in zip(_graph(production), retained, strict=True):
        assert actual is expected


def _assert_unadmitted(production):
    lifecycle, bridge, repository = _graph(production)
    assert type(lifecycle) is SearchStatusLifecycle
    assert type(bridge) is _SearchStatusBridge
    assert type(repository) is SqlSearchStatusRepository
    authority = production.privacy_post_response.authority
    snapshot = authority.state_snapshot()
    assert snapshot.closed and authority.is_closed
    assert bridge.process_epoch is snapshot.process_epoch
    observation = lifecycle.observe()
    assert observation.process_epoch is snapshot.process_epoch
    assert observation.revision == 0
    assert observation.key is None and observation.phase is None
    assert lifecycle._active is None
    assert bridge._slot is None
    assert production.session_manager.active is None
    assert production.turn_coordinator.active_turn_id() is None
    assert production.core.operations.authority is authority
    assert production.core.operations._turns == {}
    assert production.core.operations._entries == {}
    with pytest.raises(PermissionError, match="^privacy_authority_closed$"):
        authority.require_open()


def _assert_composed_graph(production, factory, clock, runtime, retained):
    _assert_same_graph(production, retained)
    lifecycle, bridge, repository = retained
    assert bridge.clock is clock
    assert repository._clock is clock
    assert repository._budget_evidence is production.core.budget_evidence
    facet = bridge._worker_facet()
    assert bridge._worker_facet() is facet
    assert repository._status is facet
    assert production.core.sqlcipher_uow_factory is factory
    guard = production.core.budget_guard
    assert guard._uow_factory is factory
    assert guard._clock is clock
    assert guard._evidence is production.core.budget_evidence
    workflow = runtime.workflow
    assert type(workflow) is ControlledSearchWorkflow
    assert workflow._operations is production.core.operations
    assert workflow._handoff.operations is production.core.operations
    assert workflow._handoff.status is bridge
    assert workflow._handoff._uow_factory is factory
    assert workflow._handoff._status_repository is repository
    assert workflow._handoff.current is None
    # Root adopted these workflow storage names alongside the required
    # constructor keywords uow_factory/status/status_repository.
    assert workflow._uow_factory is factory
    assert workflow._status_repository is repository
    budget = workflow._mode_policy._budget
    route_writer = workflow._mode_policy._routes
    assert type(budget) is SearchBudgetService
    assert budget._budget is guard
    assert budget._status is facet and budget._repository is repository
    assert type(route_writer) is _SqlSearchRoutePersistence
    assert route_writer._uow_factory is factory
    assert route_writer._status is facet and route_writer._repository is repository
    assert workflow._orchestrator_factory._attempt_runner._budget is guard
    _assert_unadmitted(production)


def _status_row_counts(engine):
    # Read-only negative evidence on the fixture's private migrated database.
    # This neither seeds rows nor installs coverage nor proves source transitions.
    with engine.connect() as connection:
        return tuple(
            connection.exec_driver_sql(f"SELECT COUNT(*) FROM {table}").scalar_one()
            for table in (
                "search_status_current",
                "search_status_household",
                "search_status_route_index",
            )
        )


@pytest.mark.asyncio
async def test_build_retains_closed_authority_graph_without_admission(
    tmp_path, migrated_sqlcipher_engine, clock
):
    engine = migrated_sqlcipher_engine.engine
    assert _status_row_counts(engine) == (0, 0, 0)
    async with _production(tmp_path, engine, clock) as (production, factory):
        _assert_unadmitted(production)
        lifecycle, bridge, repository = _graph(production)
        authority = production.privacy_post_response.authority
        before = authority.state_snapshot()
        assert authority.state_snapshot() == before
        assert lifecycle.observe().process_epoch is before.process_epoch
        assert bridge.process_epoch is before.process_epoch
        assert bridge.clock is clock
        assert repository._clock is clock
        assert repository._budget_evidence is production.core.budget_evidence
        assert repository._status is bridge._worker_facet()
        assert production.core.sqlcipher_uow_factory is factory
        assert production.controlled_search is None
        assert _status_row_counts(engine) == (0, 0, 0)


@pytest.mark.asyncio
async def test_actual_compose_reuses_graph_and_generic_guard(
    tmp_path, migrated_sqlcipher_engine, clock, monkeypatch
):
    async with _production(tmp_path, migrated_sqlcipher_engine.engine, clock) as (
        production,
        factory,
    ):
        retained = _graph(production)
        guard = production.core.budget_guard
        before = production.privacy_post_response.authority.state_snapshot()
        with _forbid_composition_dispatch(monkeypatch, production):
            runtime = _compose(production)
        assert production.controlled_search is runtime
        assert production.core.budget_guard is guard
        assert production.privacy_post_response.authority.state_snapshot() == before
        _assert_composed_graph(production, factory, clock, runtime, retained)
        assert _status_row_counts(migrated_sqlcipher_engine.engine) == (0, 0, 0)


@pytest.mark.asyncio
async def test_second_successful_composition_rejects_without_replacing_objects(
    tmp_path, migrated_sqlcipher_engine, clock, monkeypatch
):
    async with _production(tmp_path, migrated_sqlcipher_engine.engine, clock) as (
        production,
        factory,
    ):
        retained = _graph(production)
        with _forbid_composition_dispatch(monkeypatch, production):
            runtime = _compose(production)
            workflow = runtime.workflow
            children = (
                workflow._handoff,
                workflow._mode_policy._budget,
                workflow._mode_policy._routes,
            )
            registry = production.task1_identity.search_active_tasks
            cancellers = dict(registry._cancellers)
            with pytest.raises(RuntimeError, match="^controlled_search_already_composed$"):
                _compose(production)
        assert production.controlled_search is runtime
        assert runtime.workflow is workflow
        assert workflow._handoff is children[0]
        assert workflow._mode_policy._budget is children[1]
        assert workflow._mode_policy._routes is children[2]
        assert registry._cancellers.keys() == cancellers.keys()
        assert all(registry._cancellers[name] is value for name, value in cancellers.items())
        _assert_composed_graph(production, factory, clock, runtime, retained)


@pytest.mark.asyncio
async def test_failed_real_constructor_unregisters_its_canceller_and_retry_reuses_graph(
    tmp_path, migrated_sqlcipher_engine, clock, monkeypatch
):
    async with _production(tmp_path, migrated_sqlcipher_engine.engine, clock) as (
        production,
        factory,
    ):
        retained = _graph(production)
        registry = production.task1_identity.search_active_tasks
        existing = SearchFirstPassTaskCanceller()
        registry.register("graph-existing-unused-canceller", existing)
        before = dict(registry._cancellers)
        failed_cancellers = []
        original_init = SearchAdapterRegistry.__init__

        def invalid_attestation(self, **kwargs):
            # Actual source registers first, then constructs SearchAdapterRegistry.
            failed_cancellers.append(registry._cancellers["controlled-openai-search"])
            kwargs["attestation_key_id"] = ""
            original_init(self, **kwargs)

        try:
            with _forbid_composition_dispatch(monkeypatch, production):
                with monkeypatch.context() as fault:
                    fault.setattr(SearchAdapterRegistry, "__init__", invalid_attestation)
                    with pytest.raises(
                        ValueError, match="^search capability attestation key id invalid$"
                    ):
                        _compose(production)
                assert SearchAdapterRegistry.__init__ is original_init
                assert len(failed_cancellers) == 1
                assert type(failed_cancellers[0]) is SearchFirstPassTaskCanceller
                assert production.controlled_search is None
                assert registry._cancellers.keys() == before.keys()
                assert all(registry._cancellers[name] is value for name, value in before.items())
                _assert_same_graph(production, retained)
                _assert_unadmitted(production)
                runtime = _compose(production)
            assert registry._cancellers["graph-existing-unused-canceller"] is existing
            assert registry._cancellers["controlled-openai-search"] is not failed_cancellers[0]
            _assert_composed_graph(production, factory, clock, runtime, retained)
        finally:
            registry.unregister("graph-existing-unused-canceller")


@pytest.mark.asyncio
async def test_privacy_disabled_builder_preserves_search_prerequisite_rejection(
    tmp_path, migrated_sqlcipher_engine, clock, monkeypatch
):
    async with _production(tmp_path, migrated_sqlcipher_engine.engine, clock, privacy=False) as (
        production,
        factory,
    ):
        assert production.privacy_post_response is None
        assert production.core.operations.authority is None
        assert production.core.sqlcipher_uow_factory is factory
        with (
            _forbid_composition_dispatch(monkeypatch, production),
            pytest.raises(RuntimeError, match="^controlled_search_privacy_runtime_required$"),
        ):
            _compose(production)
        assert production.controlled_search is None
        assert production.core.operations._turns == {}
        assert production.core.operations._entries == {}
        assert _status_row_counts(migrated_sqlcipher_engine.engine) == (0, 0, 0)


@pytest.mark.asyncio
async def test_fresh_real_containers_have_distinct_authority_epochs_and_private_leases(
    tmp_path, migrated_sqlcipher_engine, clock
):
    # Sequential construction closes the first factory and releases its exact
    # lease before the next build. Database is shared scratch and remains empty;
    # validated ApplicationPaths state roots, authority, and factory are fresh.
    async with _production(tmp_path, migrated_sqlcipher_engine.engine, clock) as (
        first,
        first_factory,
    ):
        first_graph = _graph(first)
        first_epoch = first.privacy_post_response.authority.state_snapshot().process_epoch
        first_lease = first.core_process_lease
        first_path = first_lease.path
        first_lease.require_held()
        _assert_unadmitted(first)
    with pytest.raises(RuntimeError, match="^core_process_lease_not_held$"):
        first_lease.require_held()
    async with _production(tmp_path, migrated_sqlcipher_engine.engine, clock) as (
        second,
        second_factory,
    ):
        second_lease = second.core_process_lease
        second_lease.require_held()
        assert second_factory is not first_factory
        assert second.privacy_post_response.authority is not first.privacy_post_response.authority
        assert second.privacy_post_response.authority.state_snapshot().process_epoch != first_epoch
        assert second_lease.path != first_path
        assert second_lease.path.parent != first_path.parent
        for path in (first_path, second_lease.path):
            assert path.is_absolute() and path.is_relative_to(tmp_path.resolve())
            metadata = path.parent.lstat()
            assert stat.S_ISDIR(metadata.st_mode)
            assert stat.S_IMODE(metadata.st_mode) == 0o700
            assert metadata.st_uid == os.geteuid()
        assert all(
            left is not right for left, right in zip(first_graph, _graph(second), strict=True)
        )
        _assert_unadmitted(second)
    with pytest.raises(RuntimeError, match="^core_process_lease_not_held$"):
        second_lease.require_held()


@pytest.mark.asyncio
async def test_install_and_fresh_linear_engine_reuse_actual_composed_workflow(
    tmp_path, migrated_sqlcipher_engine, clock, monkeypatch
):
    async with _production(tmp_path, migrated_sqlcipher_engine.engine, clock) as (
        production,
        factory,
    ):
        retained = _graph(production)
        identity = _Identity(uuid4())
        ports = _Ports()
        egress = _provider_egress()  # Actual authorizer with unused fixture ports.
        context_factory = OfflineTurnRequestContextFactory(
            sessions=production.session_manager,
            identity=identity,
            clock=clock,
            consent_challenges=production._default_consent_challenge_source(),
        )
        with _forbid_composition_dispatch(monkeypatch, production):
            runtime = _compose(production)
            installed = production.install_simulated_guest_app(
                ports=ports,
                completed_audio=_CompletedAudio(),
                household_id=uuid4(),
                device_id=uuid4(),
                loopback_host="127.0.0.1",
                identity=identity,
                profiles=_Profiles(),
                provider_egress=egress,
                turn_context_factory=context_factory,
            )
            first_engine = installed.composition.linear_engine
            assert type(first_engine) is LinearConversationEngine
            assert first_engine._controlled_search is runtime.workflow
            assert installed.composition.workflow._engine is first_engine
            assert installed.composition.workflow._turn_context_factory is context_factory
            assert (
                installed.composition.dependencies.citation_inspection
                is runtime.citation_inspection
            )
            rebuilt_engine = LinearConversationEngine(
                ports,
                context_provider=installed.composition.context_provider,
                provider_egress=egress,
                controlled_search=runtime.workflow,
                accepts_results=production.session_manager.accepts_results,
            )
            assert rebuilt_engine is not first_engine
            assert rebuilt_engine._controlled_search is runtime.workflow
        assert ports.events == []
        _assert_composed_graph(production, factory, clock, runtime, retained)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("constructor_name", "missing"),
    (
        ("workflow", "uow_factory"),
        ("workflow", "status"),
        ("workflow", "status_repository"),
        ("budget", "status"),
        ("budget", "status_repository"),
        ("route", "status"),
        ("route", "status_repository"),
        ("handoff", "uow_factory"),
        ("handoff", "status"),
        ("handoff", "status_repository"),
        ("repository", "status"),
    ),
)
async def test_required_graph_arguments_have_no_implicit_writer_fallback(
    tmp_path, migrated_sqlcipher_engine, clock, monkeypatch, constructor_name, missing
):
    async with _production(tmp_path, migrated_sqlcipher_engine.engine, clock) as (
        production,
        factory,
    ):
        retained = _graph(production)
        with _forbid_composition_dispatch(monkeypatch, production):
            runtime = _compose(production)
            workflow = runtime.workflow
            _, bridge, repository = retained
            facet = bridge._worker_facet()
            inputs = {
                "workflow": (
                    ControlledSearchWorkflow,
                    (),
                    {
                        "operations": production.core.operations,
                        "resolve_admission": workflow._resolve_admission,
                        "authority_provider": workflow._authority_provider,
                        "intent_builder": workflow._intent_builder,
                        "mode_policy": workflow._mode_policy,
                        "adapter_authorizer": workflow._adapter_authorizer,
                        "orchestrator_factory": workflow._orchestrator_factory,
                        "citation_registries": workflow._citation_registries,
                        "route_lifecycle": workflow._route_lifecycle,
                        "first_pass_wire_body_builder": workflow._first_pass_wire_body_builder,
                        "commitment_root": workflow._commitment_root,
                        "request_commitment_key_id": workflow._request_commitment_key_id,
                        "uow_factory": factory,
                        "status": bridge,
                        "status_repository": repository,
                    },
                ),
                "budget": (
                    SearchBudgetService,
                    (production.core.budget_guard,),
                    {
                        "status": facet,
                        "status_repository": repository,
                    },
                ),
                "route": (
                    _SqlSearchRoutePersistence,
                    (),
                    {
                        "uow_factory": factory,
                        "routes": workflow._mode_policy._routes._routes,
                        "status": facet,
                        "status_repository": repository,
                    },
                ),
                "handoff": (
                    _OperationHandoff,
                    (
                        production.core.operations,
                        workflow._resolve_admission,
                        workflow._route_lifecycle,
                        workflow._citation_registries,
                    ),
                    {
                        "uow_factory": factory,
                        "status": bridge,
                        "status_repository": repository,
                    },
                ),
                "repository": (
                    SqlSearchStatusRepository,
                    (),
                    {
                        "budget_evidence": production.core.budget_evidence,
                        "clock": clock,
                        "status": facet,
                    },
                ),
            }
            constructor, args, kwargs = inputs[constructor_name]
            del kwargs[missing]
            with pytest.raises(
                TypeError, match=rf"missing .*required keyword-only argument: '{missing}'"
            ):
                constructor(*args, **kwargs)
        _assert_composed_graph(production, factory, clock, runtime, retained)
