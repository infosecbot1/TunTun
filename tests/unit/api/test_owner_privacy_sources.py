from copy import copy
from dataclasses import replace
from uuid import UUID

import pytest
import pytest_asyncio
from tuntun_contracts.privacy import PrivacyActivation
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.api.middleware import OwnerApiBoundaryConfig
from tuntun_core.api.owner_privacy_projection import project_owner_privacy
from tuntun_core.bootstrap.owner_privacy_sources import OwnerPrivacyReadSources
from tuntun_privacy_atomic import NativeAuthorityWord

pytest_plugins = (
    "tests.fixtures.provider_routes",
    "tests.fixtures.budget",
    "tests.fixtures.provider_egress",
)


def boundary():
    return OwnerApiBoundaryConfig(
        access_mode="loopback",
        allowed_host="127.0.0.1:8787",
        allowed_origin="http://127.0.0.1:8787",
    )


@pytest_asyncio.fixture
async def installed(tmp_path, async_uow_factory, route_clock, catalog, budget_evidence, request):
    from tests.integration.privacy.test_runtime_observation_composition import _build_container

    production, _ = _build_container(
        tmp_path,
        async_uow_factory,
        route_clock,
        catalog,
        budget_evidence,
        enabled=getattr(request, "param", True),
    )
    try:
        yield production
    finally:
        try:
            if production.privacy_post_response is not None:
                await production.privacy_post_response.lifecycle.stop()
        finally:
            production.core_process_lease.release_after_shutdown()


def require(source, production, config):
    source.require_binding(
        factory=production.core.sqlcipher_uow_factory, clock=production.core.clock, boundary=config
    )


@pytest.mark.asyncio
async def test_actual_production_graph_sealed_and_exact_snapshot(installed):
    config = boundary()
    source = OwnerPrivacyReadSources.from_production(installed, config)
    require(source, installed, config)
    assert source.boundary is config
    assert source.privacy_authority is installed.privacy_post_response.authority
    snapshot = source.snapshot()
    assert snapshot is source.privacy_authority.observations.snapshot()
    source.revalidate(snapshot)
    assert project_owner_privacy(snapshot).state == "degraded_local_blocked"
    with pytest.raises((AttributeError, TypeError)):
        source.boundary = boundary()
    with pytest.raises(TypeError):
        OwnerPrivacyReadSources()


@pytest.mark.asyncio
@pytest.mark.parametrize("installed", [False], indirect=True)
async def test_disabled_is_core_bound_but_unavailable(installed):
    config = boundary()
    source = OwnerPrivacyReadSources.from_production(installed, config)
    require(source, installed, config)
    assert source.privacy_authority is None
    with pytest.raises(RuntimeError):
        source.snapshot()


@pytest.mark.asyncio
async def test_equal_factory_boundary_and_clock_are_not_interchangeable(installed):
    config = boundary()
    source = OwnerPrivacyReadSources.from_production(installed, config)
    other_factory = AsyncUnitOfWorkFactory(installed.core.sqlcipher_uow_factory._engine)
    try:
        values = dict(
            factory=installed.core.sqlcipher_uow_factory,
            clock=installed.core.clock,
            boundary=config,
        )
        for key, value in (
            ("factory", other_factory),
            ("clock", copy(installed.core.clock)),
            ("boundary", replace(config)),
        ):
            with pytest.raises((RuntimeError, ValueError, TypeError)):
                source.require_binding(**{**values, key: value})
    finally:
        await other_factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "target,field",
    [
        ("production", "core"),
        ("production", "privacy_post_response"),
        ("core", "clock"),
        ("core", "sqlcipher_uow_factory"),
        ("authority", "_word"),
        ("authority", "_observations"),
        ("worker", "_authority"),
        ("worker", "_observation_store"),
        ("worker", "_reconciliation_boundary"),
        ("worker", "_components"),
        ("supervisor", "_components"),
        ("supervisor", "_post_response"),
        ("supervisor", "_authority"),
        ("supervisor", "_observation_store"),
        ("component_reconciler", "_observations"),
        ("reconciliation", "_authority"),
        ("reconciliation", "_core"),
        ("runtime", "worker"),
        ("runtime", "supervisor"),
        ("runtime", "component_reconciler"),
    ],
)
async def test_graph_replacement_invalidates_source(installed, target, field):
    config = boundary()
    source = OwnerPrivacyReadSources.from_production(installed, config)
    runtime = installed.privacy_post_response
    targets = dict(
        production=installed,
        runtime=runtime,
        core=installed.core,
        authority=runtime.authority,
        worker=runtime.worker,
        supervisor=runtime.supervisor,
        component_reconciler=runtime.component_reconciler,
        reconciliation=runtime.worker._reconciliation_boundary,
    )
    obj = targets[target]
    original = getattr(obj, field)
    replacement = NativeAuthorityWord(initial_generation=1) if field == "_word" else copy(original)
    object.__setattr__(obj, field, replacement)
    try:
        with pytest.raises((RuntimeError, ValueError, TypeError)):
            require(source, installed, config)
        with pytest.raises((RuntimeError, ValueError, TypeError)):
            source.snapshot()
    finally:
        object.__setattr__(obj, field, original)


@pytest.mark.asyncio
async def test_invalid_issuer_and_copied_self_fail_even_properties(installed):
    source = OwnerPrivacyReadSources.from_production(installed, boundary())
    for invalid in (copy(source), object.__new__(OwnerPrivacyReadSources)):
        with pytest.raises((RuntimeError, AttributeError)):
            _ = invalid.boundary
        with pytest.raises((RuntimeError, AttributeError)):
            _ = invalid.privacy_authority
    object.__setattr__(source, "_issuer", object())
    with pytest.raises(RuntimeError):
        source.snapshot()


@pytest.mark.asyncio
async def test_source_revision_native_transitions_and_epoch_invalidate(installed):
    source = OwnerPrivacyReadSources.from_production(installed, boundary())
    authority = source.privacy_authority
    before = source.snapshot()
    authority.observations.record_authority("initial_closed", authority.state_snapshot())
    assert source.snapshot().authority == before.authority
    with pytest.raises(RuntimeError):
        source.revalidate(before)
    before = source.snapshot()
    authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
    with pytest.raises(RuntimeError):
        source.revalidate(before)
    before = source.snapshot()
    authority.close_and_capture()
    with pytest.raises(RuntimeError):
        source.revalidate(before)
    before = source.snapshot()
    original = authority._process_epoch
    authority._process_epoch = UUID(int=404)
    try:
        with pytest.raises(RuntimeError):
            source.revalidate(before)
    finally:
        authority._process_epoch = original


@pytest.mark.asyncio
async def test_consistently_absent_optional_observer_composes_without_replacement(installed):
    runtime = installed.privacy_post_response
    slots = (
        (runtime.authority, "_observations"),
        (runtime.worker, "_observation_store"),
        (runtime.supervisor, "_observation_store"),
        (runtime.component_reconciler, "_observations"),
    )
    original = runtime.authority.observations
    try:
        for obj, field in slots:
            setattr(obj, field, None)
        config = boundary()
        source = OwnerPrivacyReadSources.from_production(installed, config)
        require(source, installed, config)
        assert source.privacy_authority is runtime.authority
        with pytest.raises(RuntimeError):
            source.snapshot()
        assert runtime.authority.observations is None
        runtime.worker._observation_store = original
        with pytest.raises((RuntimeError, ValueError, TypeError)):
            OwnerPrivacyReadSources.from_production(installed, config)
    finally:
        for obj, field in slots:
            setattr(obj, field, original)


@pytest.mark.asyncio
async def test_actual_edge_keyword_activation_has_actor_neutral_projection(installed):
    runtime = installed.privacy_post_response
    source = OwnerPrivacyReadSources.from_production(installed, boundary())
    receipt = await runtime.supervisor.activate(
        PrivacyActivation(source="edge_keyword", turn_id=UUID(int=404))
    )
    await runtime.finish_registry.wait_finished(receipt.receipt_id)
    view = project_owner_privacy(source.snapshot())
    assert view.state == "active"
    assert view.privacy_effects[0].reason_code == "privacy_activation_close_acknowledged"
    assert "owner" not in view.privacy_effects[0].safe_message_id
    assert runtime.finish_registry.unobserved_barrier_errors == ()
