# Installed Guest/PTT Persistent Cleanup Containment Tests

Source-only addon, 2026-09-23. Root owns the frozen regression plan and all later production/test integration. This artifact changes no production or test source and executes no Python, statics, tests or external actions.

## Exact production contract

Coordinated with `timer_guard_release_policy`:

```python
class _InstalledTimerPreflight:
    __slots__ = ("original",)
    original: AsyncUnitOfWork | None

async def _require_no_pending_timer_announcements(
    *,
    access: _InstalledAccess,
    container: ProductionContainer,
    preflight: _InstalledTimerPreflight,
) -> None: ...
```

The exact private holder starts with `original=None`. The runtime owns one holder as `_timer_preflight`. The guard stores the actual `access.uow_factory()` result before entry, retains it on every exit, and permits only the already agreed one same-task `original.aclose()` retry. The holder is never cleared by the guard.

At the very beginning of runtime `stop`, an original whose `terminal_release_complete` is not true makes the runtime set `_phase="cleanup_incomplete"` and raise `RuntimeError("installed_guest_ptt_timer_cleanup_incomplete")`, with the same closed code as a note. It does not call container stop, access close, factory close or engine disposal. It retains the exact holder/original/container/access/lease. Repeated stop remains incomplete and does not retry or detach cleanup. After the original owning task completes actual `original.aclose()`, normal runtime stop may finish and clear `holder.original` at the existing final `_phase="stopped"` point.

These tests cover both native boundaries, with ordinary cleanup failure, read-primary failure and cancellation-primary failure. They do not manufacture successful cleanup, alter transaction infrastructure, or introduce a release/retry policy in test code.

## 1. Capture the actual runtime in the existing real SQL fixture

Target: `tests/integration/test_installed_guest_ptt_offline.py`.

Add `installed_runtimes=[]` to the existing `state = SimpleNamespace(...)`, alongside `built_containers` and `core_leases` from the base plan.

After that state is initialized, add this delegated constructor observer. Keep all current real fixture construction and offline boundaries unchanged.

```python
    original_runtime_init = installed._InstalledProviderFreeRuntime.__init__

    def runtime_init(runtime: Any, *args: Any, **kwargs: Any) -> None:
        original_runtime_init(runtime, *args, **kwargs)
        state.installed_runtimes.append(runtime)

    monkeypatch.setattr(installed._InstalledProviderFreeRuntime, "__init__", runtime_init)
```

The runtime is captured before its `start()` call; rejection before container startup still has an exact owner to inspect and recover.

## 2. Adapt the existing one-shot/success guard observer

Target: `tests/integration/test_installed_guest_ptt_timer_isolation.py`, `_observe_timer_guard` from the base plan.

Replace only its inner `guard` function with this complete version. The remainder of that helper stays unchanged. Persistent-failure tests below deliberately use a separate observer because this existing helper correctly requires completed release.

```python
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
```

## 3. Add the persistent native failure matrix

Target: append to `tests/integration/test_installed_guest_ptt_timer_isolation.py`.

This module already owns the base-plan imports `asyncio`, `threading`, `Any`, `pytest`, `installed`, `container_module`, `AsyncUnitOfWork`, `AsyncUnitOfWorkFactory`, `UnitOfWork`, `ReachyA05TalkRuntime`, `production_live_cloud_dependencies`, `run_live_cloud_reachy_managed`, `installed_offline_ptt`, `_PrivateTimerFault`, `_assert_guard_original_released`, `_assert_installed_lease_held`, `_assert_installed_resources_released`, `_seed_installed_timer` and `_installed_timer_snapshot`. Add only:

```python
from types import SimpleNamespace

from sqlalchemy.engine import Connection, Engine
```

Prerequisite correction from the frozen base plan: `_installed_timer_snapshot` must obtain audit rows by `SELECT * FROM audit_receipts ORDER BY ordinal`, then filter mappings with `json.loads(row["canonical_body_json"])["action_code"].startswith("timer.")`; there is no physical `action_code` column. Root already owns this correction.

Add the complete test below. The container/factory/access observers are fail-only tripwires: an unsafe downstream cleanup attempt is recorded and raises immediately. They never return successful fake cleanup. When the retained original is released, they delegate to actual cleanup. This prevents an incorrect factory shutdown from hanging on the still-owned lock while making that attempted shutdown a failing assertion.

```python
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
                # No create_task/wait_for around the operation: this task must
                # retain the original's actual recovery authority after failure.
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
            # Disable only the fault injection. Recovery below invokes the
            # actual original and actual runtime on this same owning task.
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
        assert observed.factory_close_calls >= 1 and observed.engine_dispose_calls == 1
        assert observed.access.uow_factory._closed
        shutdown = observed.access.uow_factory._shutdown_task
        assert shutdown is not None and shutdown.done() and shutdown.exception() is None
        calls = (
            observed.container_stop_calls, observed.access_close_calls,
            observed.factory_close_calls, observed.engine_dispose_calls,
        )
        await runtime.stop()
        assert calls == (
            observed.container_stop_calls, observed.access_close_calls,
            observed.factory_close_calls, observed.engine_dispose_calls,
        )
        assert not (asyncio.all_tasks() - preexisting)

    asyncio.run(exercise_and_recover_in_original_task())
```

The `asyncio.timeout` context preserves task identity; wrapping the managed operation in `asyncio.wait_for` or a separately created task would invalidate the recovery test. The only child task coordinates cancellation of that actual owner during its actual SQL read. It must finish before containment assertions; the finally block drains it on assertion failure.

The `native_close` injection targets `Connection.close` because `UnitOfWork.__exit__` calls `_terminate` directly. Patching only `UnitOfWork.close` would miss the first context exit and would not reproduce persistent native-close failure. The `source_release` injection occurs after SQL close and unlock, so a test that checks only the factory's lock or active owner would be insufficient.

## 4. Execution handoff after root releases implementation

No command in this document has been executed. After the base regression edits and production containment policy are integrated, use the existing venv and synthetic fixtures:

```sh
.venv/bin/python -m pytest -q tests/integration/test_installed_guest_ptt_timer_isolation.py::test_installed_timer_persistent_cleanup_is_contained_until_owner_recovery --tb=short -m 'not live_cloud and not reachy_hardware'
.venv/bin/python -m pytest -q tests/integration/test_installed_guest_ptt_timer_isolation.py tests/integration/test_installed_guest_ptt_offline.py --tb=short -m 'not live_cloud and not reachy_hardware'
.venv/bin/python -m ruff check tests/integration/test_installed_guest_ptt_timer_isolation.py tests/integration/test_installed_guest_ptt_offline.py
.venv/bin/python -m ruff format --check tests/integration/test_installed_guest_ptt_timer_isolation.py tests/integration/test_installed_guest_ptt_offline.py
```

Expected matrix: six passing cases. The before-unlock cases retain the original lock/task owner and the after-unlock cases retain the original task authority despite an unlocked factory. All retain actual installed runtime resources and the exact process lease. Repeated stop reports incomplete without scheduling factory shutdown. Actual same-owner recovery then permits real managed resource closure, with timer/audit snapshots unchanged and no surviving task before `asyncio.run` exits.

Do not weaken a no-call assertion to accommodate attempted downstream cleanup. An attempted container/access/factory shutdown before native release is the defect these tests must reject, even if the fail-only observer prevented a hang.
