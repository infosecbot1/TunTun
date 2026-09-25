from __future__ import annotations

import asyncio
import threading
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy.engine import Connection, Engine
from tuntun_core.adapters.reachy.production_ptt import ReachyA05TalkRuntime
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.bootstrap import container as container_module
from tuntun_core.bootstrap import installed_live_cloud_production as installed
from tuntun_core.bootstrap.live_cloud_poc import (
    production_live_cloud_dependencies,
    run_live_cloud_reachy_managed,
)

from tests.integration.test_installed_guest_ptt_offline import (
    _assert_installed_lease_held,
    _assert_installed_resources_released,
    _installed_timer_snapshot,
    _seed_installed_timer,
)
from tests.integration.test_installed_guest_ptt_offline import (
    installed_offline_ptt as installed_offline_ptt,
)


def _installed_attempt(state: Any) -> BaseException | None:
    dependencies = production_live_cloud_dependencies()

    async def attempt() -> BaseException | None:
        preexisting = asyncio.all_tasks()
        caught: BaseException | None = None
        try:
            await run_live_cloud_reachy_managed(
                dependencies,
                runtime=ReachyA05TalkRuntime(state.repository),
                turns=1,
            )
        except BaseException as error:
            caught = error
        _assert_installed_resources_released(state, preexisting)
        return caught

    return asyncio.run(attempt())


@pytest.mark.parametrize("timer_state", ("overdue", "future", "announcing"))
@pytest.mark.parametrize("scope", ("installed-owner", "other-subject", "other-household"))
def test_installed_pending_timer_rejected_before_start_without_mutation(
    installed_offline_ptt: Any,
    timer_state: str,
    scope: str,
) -> None:
    state = installed_offline_ptt
    _seed_installed_timer(
        state,
        timer_state,
        other_household=scope == "other-household",
        other_subject=scope == "other-subject",
    )
    before = _installed_timer_snapshot(state)
    assert before[0] and before[1]

    error = _installed_attempt(state)

    # Durable comparison first: an overdue claim or announcing recovery cannot
    # hide behind a later startup failure with an apparently suitable code.
    assert _installed_timer_snapshot(state) == before
    assert type(error) is PermissionError
    assert str(error) == "installed_guest_ptt_timer_conflict"
    assert error.__cause__ is None
    assert state.containers == []
    assert len(state.built_containers) == len(state.core_leases) == 1
    assert state.built_containers[0].core_process_lease is state.core_leases[0]
    assert state.background_tasks == []
    assert state.factories == state.clients == state.transports == state.requests == []
    assert state.presentations == state.decisions == []
    assert state.boundary.processes == state.boundary.inputs == state.boundary.edge_tasks == []


def _observe_timer_guard(state: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    observation = SimpleNamespace(active=False, originals=[], events=[], owner=None)
    original_guard = installed._require_no_pending_timer_announcements
    original_factory_call = AsyncUnitOfWorkFactory.__call__
    original_start = container_module.ProductionContainer.start

    def factory_call(factory: AsyncUnitOfWorkFactory) -> AsyncUnitOfWork:
        original = original_factory_call(factory)
        if observation.active and factory is state.accesses[-1].uow_factory:
            observation.originals.append(original)
        return original

    async def guard(*, access: Any, container: Any, preflight: Any) -> None:
        assert access is state.accesses[-1]
        assert access.uow_factory is container.task1_identity.uow_factory
        assert container is state.built_containers[-1]
        assert type(preflight) is installed._InstalledTimerPreflight
        assert preflight is state.installed_runtimes[-1]._timer_preflight
        assert preflight.original is None
        assert state.containers == []
        assert state.requests == state.factories == []
        _assert_installed_lease_held(state, container)
        observation.owner = asyncio.current_task()
        observation.events.append("guard_enter")
        observation.active = True
        try:
            await original_guard(access=access, container=container, preflight=preflight)
        finally:
            observation.active = False
            assert asyncio.current_task() is observation.owner
            assert len(observation.originals) == 1
            assert preflight.original is observation.originals[0]
            _assert_guard_original_released(observation.originals[0])
            _assert_installed_lease_held(state, container)
            observation.events.append("guard_released")

    async def start(container: Any) -> None:
        assert observation.events == ["guard_enter", "guard_released"]
        _assert_guard_original_released(observation.originals[0])
        _assert_installed_lease_held(state, container)
        observation.events.append("container_start")
        await original_start(container)

    monkeypatch.setattr(AsyncUnitOfWorkFactory, "__call__", factory_call)
    monkeypatch.setattr(installed, "_require_no_pending_timer_announcements", guard)
    monkeypatch.setattr(container_module.ProductionContainer, "start", start)
    return observation


def _assert_guard_original_released(original: AsyncUnitOfWork) -> None:
    outcome = original.transaction_outcome
    assert outcome is not None
    assert outcome.state == "rolled_back" and outcome.exit_complete
    assert original.terminal_release_complete
    assert original._sync is None
    assert original._task_owner is None
    assert not original._owns_lock and not original._owner_claimed
    assert not original._transaction_lock.locked()


def test_installed_timer_absence_checked_under_exact_lease_before_start(
    installed_offline_ptt: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    state = installed_offline_ptt
    before = _installed_timer_snapshot(state)
    observation = _observe_timer_guard(state, monkeypatch)
    assert _installed_attempt(state) is None
    assert observation.events == ["guard_enter", "guard_released", "container_start"]
    assert _installed_timer_snapshot(state) == before
    assert len(state.requests) == 3


def test_installed_pending_timer_releases_guard_original_before_managed_cleanup(
    installed_offline_ptt: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    state = installed_offline_ptt
    _seed_installed_timer(state, "announcing")
    before = _installed_timer_snapshot(state)
    observation = _observe_timer_guard(state, monkeypatch)

    error = _installed_attempt(state)

    assert type(error) is PermissionError
    assert str(error) == "installed_guest_ptt_timer_conflict"
    assert observation.events == ["guard_enter", "guard_released"]
    assert state.containers == state.background_tasks == []
    assert state.requests == state.factories == []
    assert _installed_timer_snapshot(state) == before


class _PrivateTimerFault(Exception):
    pass


@pytest.mark.parametrize(
    "fault", ("read", "rollback", "release", "cancel", "cancel_release", "read_release")
)
def test_installed_timer_guard_fault_denies_and_releases_original(
    installed_offline_ptt: Any,
    monkeypatch: pytest.MonkeyPatch,
    fault: str,
) -> None:
    state = installed_offline_ptt
    before = _installed_timer_snapshot(state)
    observation = _observe_timer_guard(state, monkeypatch)
    original_sql = UnitOfWork.exec_driver_sql
    original_rollback = AsyncUnitOfWork.rollback
    original_release = AsyncUnitOfWork._release_result_sources_after_unlock
    original_run_sync = AsyncUnitOfWork.run_sync
    read_entered = threading.Event()
    release_read = threading.Event()
    cancellations: list[asyncio.Task[Any]] = []
    counters = {"read": 0, "rollback": 0, "release_fault": 0, "cancel": 0}

    def target(original: AsyncUnitOfWork) -> bool:
        return observation.active and original in observation.originals

    def sql(db: UnitOfWork, statement: str, parameters: Any = ()) -> Any:
        result = original_sql(db, statement, parameters)
        normalized = " ".join(statement.lower().split())
        if observation.active and "from timers" in normalized:
            assert normalized.startswith("select exists(")
            assert tuple(parameters) == ("scheduled", "announcing")
            counters["read"] += 1
            if fault.startswith("read"):
                raise _PrivateTimerFault("private SQL fault detail")
            if fault.startswith("cancel"):
                read_entered.set()
                assert release_read.wait(2), "synthetic timer read was not released"
        return result

    async def cancel_when_read_started(owner: asyncio.Task[Any]) -> None:
        try:
            async with asyncio.timeout(2):
                while not read_entered.is_set():
                    await asyncio.sleep(0)
            counters["cancel"] += 1
            owner.cancel()
        finally:
            release_read.set()

    async def run_sync(original: AsyncUnitOfWork, operation: Any) -> Any:
        if target(original) and fault.startswith("cancel") and not cancellations:
            owner = asyncio.current_task()
            assert owner is observation.owner and owner is not None
            cancellations.append(asyncio.create_task(cancel_when_read_started(owner)))
        return await original_run_sync(original, operation)

    async def rollback(original: AsyncUnitOfWork) -> None:
        await original_rollback(original)
        if target(original):
            counters["rollback"] += 1
            if fault == "rollback" and counters["rollback"] == 1:
                raise _PrivateTimerFault("private rollback fault detail")

    def release(original: AsyncUnitOfWork) -> None:
        if target(original) and "release" in fault and counters["release_fault"] == 0:
            counters["release_fault"] += 1
            raise _PrivateTimerFault("private release fault detail")
        original_release(original)

    monkeypatch.setattr(UnitOfWork, "exec_driver_sql", sql)
    monkeypatch.setattr(AsyncUnitOfWork, "run_sync", run_sync)
    monkeypatch.setattr(AsyncUnitOfWork, "rollback", rollback)
    monkeypatch.setattr(AsyncUnitOfWork, "_release_result_sources_after_unlock", release)

    error = _installed_attempt(state)

    assert counters["read"] == 1
    if fault.startswith("cancel"):
        assert isinstance(error, asyncio.CancelledError)
        assert counters["cancel"] == 1
        assert all(task.done() and task.exception() is None for task in cancellations)
    else:
        assert type(error) is PermissionError
        assert str(error) == "installed_live_cloud_composition_unavailable"
        assert error.__cause__ is None
    assert error is not None
    if "release" in fault:
        assert counters["release_fault"] == 1
    if fault in {"cancel_release", "read_release"}:
        assert getattr(error, "__notes__", ())
    public_diagnostics = str(error) + repr(getattr(error, "__notes__", ()))
    assert "private" not in public_diagnostics
    assert str(state.database) not in public_diagnostics
    assert observation.events == ["guard_enter", "guard_released"]
    assert state.containers == state.background_tasks == []
    assert state.factories == state.requests == state.clients == state.transports == []
    assert state.boundary.processes == state.boundary.inputs == state.boundary.edge_tasks == []
    assert _installed_timer_snapshot(state) == before


@pytest.mark.parametrize("cancel", (False, True), ids=("exception", "cancellation"))
def test_installed_container_construction_failure_releases_exact_lease(
    installed_offline_ptt: Any,
    monkeypatch: pytest.MonkeyPatch,
    cancel: bool,
) -> None:
    state = installed_offline_ptt
    before = _installed_timer_snapshot(state)
    failure: BaseException = (
        asyncio.CancelledError() if cancel else _PrivateTimerFault("synthetic construction failure")
    )

    def fail_operational_views(*args: Any, **kwargs: Any) -> Any:
        assert len(state.built_containers) == len(state.core_leases) == 1
        _assert_installed_lease_held(state, state.built_containers[0])
        raise failure

    monkeypatch.setattr(
        container_module, "build_production_operational_views", fail_operational_views
    )
    error = _installed_attempt(state)

    assert error is failure
    assert len(state.core_leases) == len(state.built_containers) == 1
    assert state.containers == state.background_tasks == []
    assert state.factories == state.clients == state.transports == state.requests == []
    assert state.boundary.processes == state.boundary.inputs == state.boundary.edge_tasks == []
    assert _installed_timer_snapshot(state) == before


@pytest.mark.parametrize("failure_stage", ("native_close", "source_release"))
@pytest.mark.parametrize("primary_kind", ("cleanup_failure", "read_failure", "cancellation"))
def test_installed_timer_persistent_cleanup_is_contained_until_owner_recovery(
    installed_offline_ptt: Any,
    monkeypatch: pytest.MonkeyPatch,
    failure_stage: str,
    primary_kind: str,
) -> None:
    state = installed_offline_ptt
    _seed_installed_timer(state, "announcing")
    before = _installed_timer_snapshot(state)
    dependencies = production_live_cloud_dependencies()
    observed = SimpleNamespace(
        fault_active=True,
        in_guard=False,
        owner=None,
        runtime=None,
        access=None,
        container=None,
        preflight=None,
        original=None,
        factory_calls=0,
        read_calls=0,
        native_failure_calls=0,
        container_stop_calls=0,
        access_close_calls=0,
        factory_close_calls=0,
        engine_dispose_calls=0,
        original_close_owners=[],
        cancellation_errors=[],
        cancel_tasks=[],
    )
    read_entered = threading.Event()
    release_read = threading.Event()
    original_guard = installed._require_no_pending_timer_announcements
    original_factory_call = AsyncUnitOfWorkFactory.__call__
    original_run_sync = AsyncUnitOfWork.run_sync
    original_uow_close = AsyncUnitOfWork.aclose
    original_sql = UnitOfWork.exec_driver_sql
    original_connection_close = Connection.close
    original_source_release = AsyncUnitOfWork._release_result_sources_after_unlock
    original_container_stop = container_module.ProductionContainer.stop
    original_access_close = installed._InstalledAccess.close
    original_factory_close = AsyncUnitOfWorkFactory.aclose
    original_engine_dispose = Engine.dispose

    def retained_original() -> AsyncUnitOfWork | None:
        if observed.preflight is None:
            return None
        return observed.preflight.original

    def factory_call(factory: AsyncUnitOfWorkFactory) -> AsyncUnitOfWork:
        original = original_factory_call(factory)
        if observed.in_guard and factory is observed.access.uow_factory:
            observed.factory_calls += 1
            assert observed.original is None
            observed.original = original
        return original

    async def guard(*, access: Any, container: Any, preflight: Any) -> None:
        assert len(state.installed_runtimes) == 1
        runtime = state.installed_runtimes[0]
        assert type(preflight) is installed._InstalledTimerPreflight
        assert runtime._timer_preflight is preflight and preflight.original is None
        assert runtime._access is access and runtime._container is container
        assert access is state.accesses[-1]
        assert container is state.built_containers[-1]
        assert access.uow_factory is container.task1_identity.uow_factory
        _assert_installed_lease_held(state, container)
        observed.owner = asyncio.current_task()
        observed.runtime = runtime
        observed.access = access
        observed.container = container
        observed.preflight = preflight
        observed.in_guard = True
        try:
            await original_guard(access=access, container=container, preflight=preflight)
        finally:
            observed.in_guard = False

    def sql(db: UnitOfWork, statement: str, parameters: Any = ()) -> Any:
        result = original_sql(db, statement, parameters)
        normalized = " ".join(statement.lower().split())
        if observed.in_guard and "from timers" in normalized:
            assert normalized.startswith("select exists(")
            assert tuple(parameters) == ("scheduled", "announcing")
            observed.read_calls += 1
            if primary_kind == "read_failure":
                raise _PrivateTimerFault("private timer read sentinel")
            if primary_kind == "cancellation":
                read_entered.set()
                assert release_read.wait(2), "synthetic timer read was not released"
        return result

    async def cancel_during_read(owner: asyncio.Task[Any]) -> None:
        try:
            async with asyncio.timeout(2):
                while not read_entered.is_set():
                    await asyncio.sleep(0)
            owner.cancel()
        finally:
            release_read.set()

    async def run_sync(original: AsyncUnitOfWork, operation: Any) -> Any:
        watched = original is observed.original and observed.in_guard
        if watched and primary_kind == "cancellation" and not observed.cancel_tasks:
            owner = asyncio.current_task()
            assert owner is observed.owner and owner is not None
            observed.cancel_tasks.append(asyncio.create_task(cancel_during_read(owner)))
        try:
            return await original_run_sync(original, operation)
        except asyncio.CancelledError as error:
            if watched:
                observed.cancellation_errors.append(error)
            raise

    async def close_original(original: AsyncUnitOfWork) -> None:
        if original is observed.original:
            observed.original_close_owners.append(asyncio.current_task())
        await original_uow_close(original)

    def connection_close(connection: Connection) -> None:
        original = retained_original()
        sync = None if original is None else original._sync
        if (
            observed.fault_active
            and failure_stage == "native_close"
            and sync is not None
            and connection is sync.connection
        ):
            observed.native_failure_calls += 1
            raise _PrivateTimerFault("private native close sentinel")
        original_connection_close(connection)

    def source_release(original: AsyncUnitOfWork) -> None:
        if (
            observed.fault_active
            and failure_stage == "source_release"
            and original is retained_original()
        ):
            observed.native_failure_calls += 1
            raise _PrivateTimerFault("private result source release sentinel")
        original_source_release(original)

    def require_original_released_before_downstream_cleanup() -> None:
        original = retained_original()
        assert original is None or original.terminal_release_complete, (
            "downstream cleanup attempted before original native release"
        )

    async def container_stop(container: Any) -> None:
        if container is observed.container:
            observed.container_stop_calls += 1
            require_original_released_before_downstream_cleanup()
        await original_container_stop(container)

    async def access_close(access: Any) -> None:
        if access is observed.access:
            observed.access_close_calls += 1
            require_original_released_before_downstream_cleanup()
        await original_access_close(access)

    async def factory_close(factory: AsyncUnitOfWorkFactory) -> None:
        if observed.access is not None and factory is observed.access.uow_factory:
            observed.factory_close_calls += 1
            require_original_released_before_downstream_cleanup()
        await original_factory_close(factory)

    def engine_dispose(engine: Engine, *args: Any, **kwargs: Any) -> None:
        if observed.access is not None and engine is observed.access.engine:
            observed.engine_dispose_calls += 1
            require_original_released_before_downstream_cleanup()
        original_engine_dispose(engine, *args, **kwargs)

    monkeypatch.setattr(AsyncUnitOfWorkFactory, "__call__", factory_call)
    monkeypatch.setattr(installed, "_require_no_pending_timer_announcements", guard)
    monkeypatch.setattr(AsyncUnitOfWork, "run_sync", run_sync)
    monkeypatch.setattr(AsyncUnitOfWork, "aclose", close_original)
    monkeypatch.setattr(UnitOfWork, "exec_driver_sql", sql)
    monkeypatch.setattr(Connection, "close", connection_close)
    monkeypatch.setattr(AsyncUnitOfWork, "_release_result_sources_after_unlock", source_release)
    monkeypatch.setattr(container_module.ProductionContainer, "stop", container_stop)
    monkeypatch.setattr(installed._InstalledAccess, "close", access_close)
    monkeypatch.setattr(AsyncUnitOfWorkFactory, "aclose", factory_close)
    monkeypatch.setattr(Engine, "dispose", engine_dispose)

    async def exercise_and_recover_in_original_task() -> None:
        preexisting = asyncio.all_tasks()
        assertion_failure: BaseException | None = None
        try:
            caught: BaseException | None = None
            try:
                async with asyncio.timeout(3):
                    await run_live_cloud_reachy_managed(
                        dependencies,
                        runtime=ReachyA05TalkRuntime(state.repository),
                        turns=1,
                    )
            except BaseException as error:
                caught = error

            assert caught is not None
            if primary_kind == "cancellation":
                assert len(observed.cancellation_errors) == 1
                assert caught is observed.cancellation_errors[0]
                assert isinstance(caught, asyncio.CancelledError)
                assert all(task.done() for task in observed.cancel_tasks)
                assert all(task.exception() is None for task in observed.cancel_tasks)
            else:
                assert type(caught) is PermissionError
                assert str(caught) == "installed_live_cloud_composition_unavailable"
                assert caught.__cause__ is None
            notes = getattr(caught, "__notes__", ())
            assert "installed_guest_ptt_timer_cleanup_incomplete" in notes
            assert "private" not in str(caught) + repr(notes)
            assert str(state.database) not in str(caught) + repr(notes)

            runtime = observed.runtime
            access = observed.access
            container = observed.container
            original = observed.original
            assert runtime is state.installed_runtimes[0]
            assert runtime._timer_preflight is observed.preflight
            assert runtime._timer_preflight.original is original
            assert runtime._access is access and runtime._container is container
            assert asyncio.current_task() is observed.owner is original._task_owner
            assert observed.factory_calls == observed.read_calls == 1
            assert observed.native_failure_calls == 2
            assert observed.original_close_owners == [observed.owner]
            assert not original.terminal_release_complete
            outcome = original.transaction_outcome
            assert outcome is not None and outcome.state == "rolled_back"
            assert not outcome.exit_complete
            factory = access.uow_factory
            if failure_stage == "native_close":
                assert original._sync is not None and not original._sync.closed
                assert original._owns_lock and original._owner_claimed
                assert factory._active_owner is observed.owner
                assert factory._transaction_lock.locked()
            else:
                assert original._sync is None
                assert not original._owns_lock and not original._owner_claimed
                assert factory._active_owner is None
                assert not factory._transaction_lock.locked()

            def assert_contained() -> None:
                assert runtime._phase == "cleanup_incomplete"
                assert runtime._timer_preflight.original is original
                assert runtime._access is access and runtime._container is container
                assert observed.container_stop_calls == observed.access_close_calls == 0
                assert observed.factory_close_calls == observed.engine_dispose_calls == 0
                assert not factory._closing and not factory._closed
                assert factory._shutdown_task is None
                assert not original.terminal_release_complete
                _assert_installed_lease_held(state, container)
                assert state.containers == state.background_tasks == []
                assert state.factories == state.clients == state.transports == state.requests == []
                assert state.presentations == state.decisions == []
                assert state.boundary.processes == state.boundary.inputs == []
                assert state.boundary.edge_tasks == []
                assert not (asyncio.all_tasks() - preexisting)

            assert_contained()
            assert _installed_timer_snapshot(state) == before
            for _ in range(2):
                with pytest.raises(RuntimeError) as stopped:
                    await runtime.stop()
                assert str(stopped.value) == "installed_guest_ptt_timer_cleanup_incomplete"
                assert stopped.value.__notes__ == ["installed_guest_ptt_timer_cleanup_incomplete"]
                assert_contained()
                assert observed.native_failure_calls == 2
                assert observed.original_close_owners == [observed.owner]
        except BaseException as error:
            assertion_failure = error
            raise
        finally:
            observed.fault_active = False
            release_read.set()
            for task in observed.cancel_tasks:
                if not task.done():
                    task.cancel()
            if observed.cancel_tasks:
                await asyncio.gather(*observed.cancel_tasks, return_exceptions=True)
            try:
                original = observed.original
                if original is not None:
                    await original.aclose()
                    _assert_guard_original_released(original)
                for runtime in state.installed_runtimes:
                    await runtime.stop()
                _assert_installed_resources_released(state, preexisting)
                assert _installed_timer_snapshot(state) == before
            except BaseException as cleanup_error:
                if assertion_failure is None:
                    raise
                assertion_failure.add_note(
                    "containment-test recovery also failed: " + type(cleanup_error).__name__
                )

        runtime = observed.runtime
        assert runtime._phase == "stopped"
        assert runtime._timer_preflight.original is None
        assert observed.original_close_owners == [observed.owner, observed.owner]
        assert observed.container_stop_calls == observed.access_close_calls == 1
        assert observed.factory_close_calls >= 1
        assert observed.engine_dispose_calls == 1
        assert observed.access.uow_factory._closed
        shutdown = observed.access.uow_factory._shutdown_task
        assert shutdown is not None and shutdown.done() and shutdown.exception() is None
        calls = (
            observed.container_stop_calls,
            observed.access_close_calls,
            observed.factory_close_calls,
            observed.engine_dispose_calls,
        )
        await runtime.stop()
        assert calls == (
            observed.container_stop_calls,
            observed.access_close_calls,
            observed.factory_close_calls,
            observed.engine_dispose_calls,
        )
        assert not (asyncio.all_tasks() - preexisting)

    asyncio.run(exercise_and_recover_in_original_task())
