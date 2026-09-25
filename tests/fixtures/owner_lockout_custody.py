from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from sqlalchemy.engine import Connection, Engine
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.connection import (
    QualifiedSQLCipherConnection,
    _native_capture,
    _registry_snapshot,
)
from tuntun_core.bootstrap.lifecycle import CoreProcessLease
from tuntun_core.bootstrap.search_process_binding import _SearchProcessBinding

OWNER_LOCKOUT_CUSTODY = []
_OWNER_SQL_CONSTRUCTION = ContextVar("owner_fixture_sql_construction", default=None)


def owner_cleanup_note(primary, message):
    try:  # noqa: SIM105 - do not allocate a context manager on the retention path.
        BaseException.add_note(primary, message)
    except BaseException:
        pass


def new_owner_custody(path):
    if not isinstance(path, Path) or not path.is_absolute():
        raise TypeError("owner_fixture_absolute_path_required")
    custody = dict(
        paths=(path, Path(f"{path}-wal"), Path(f"{path}-shm")),
        engine=None,
        pool=None,
        factory=None,
        factory_initialized=False,
        originals=[],
        native_connections=[],
        engines=[],
        connections=[],
        shutdowns=[],
        errors=[],
        diagnostics=[],
        factory_closed=False,
        engine_closed=False,
        patch=None,
        primary=None,
        pending_original=None,
        pending_native=None,
        pending_engine=None,
        pending_connection=None,
        install=None,
        dispatch=None,
    )
    OWNER_LOCKOUT_CUSTODY.append(custody)
    _observe_owner_allocations(custody)  # Before dispatch, migration or raw opens.
    return custody


def _root_owner_engine(custody, engine):
    if not any(item["engine"] is engine for item in custody["engines"]):
        custody["pending_engine"] = engine
        custody["engines"].append(dict(engine=engine, pool=engine.pool, disposed=False))
        custody["pending_engine"] = None


def _observe_owner_allocations(custody):
    patch = pytest.MonkeyPatch()
    custody["patch"] = patch
    initialize = AsyncUnitOfWorkFactory.__init__
    make = AsyncUnitOfWorkFactory.__call__
    bind = QualifiedSQLCipherConnection._bind_path_guard
    sql_initialize = Connection.__init__
    dispose = Engine.dispose

    def observe_initialize(factory, *args, **kwargs):
        owned_engine = args[0] if args else kwargs["engine"]
        owned = owned_engine is custody["engine"]
        if owned:
            if custody["factory"] is not None:
                raise RuntimeError("owner_fixture_second_factory_requires_explicit_custody")
            custody["factory"] = factory  # Before real executor/lock allocation.
        initialize(factory, *args, **kwargs)
        if owned:
            custody["factory_initialized"] = True

    def observe_make(factory):
        original = make(factory)
        if factory is custody["factory"]:
            custody["pending_original"] = original
            custody["originals"].append((original, asyncio.current_task()))
            custody["pending_original"] = None
        return original

    def observe_sql_initialize(sql_connection, engine, *args, **kwargs):
        # This lexical record exists before engine.raw_connection() can open a
        # native handle. The native capture associates it with the exact path.
        # Keep the receiver distinct from SQLAlchemy's connection= keyword.
        record = dict(connection=sql_connection, engine=engine, initialized=False)
        token = _OWNER_SQL_CONSTRUCTION.set(record)
        try:
            sql_initialize(sql_connection, engine, *args, **kwargs)
            record["initialized"] = True
        finally:
            _OWNER_SQL_CONSTRUCTION.reset(token)

    def observe_bind(connection, guard):
        previous = _native_capture.get()

        def capture(native):
            if guard.path == custody["paths"][0]:
                # Root first, before existing NativeTerminal validation or any
                # later initialization checkpoint can raise. Never replace its
                # callback: it still captures its exact native on its thread.
                custody["pending_native"] = native
                custody["native_connections"].append((native, native._path_guard))
                custody["pending_native"] = None
                construction = _OWNER_SQL_CONSTRUCTION.get()
                if construction is not None:
                    custody["pending_connection"] = construction
                    _root_owner_engine(custody, construction["engine"])
                    if not any(item is construction for item in custody["connections"]):
                        custody["connections"].append(construction)
                    custody["pending_connection"] = None
            if previous is not None:
                previous(native)

        token = _native_capture.set(capture)
        try:
            return bind(connection, guard)
        finally:
            _native_capture.reset(token)

    def observe_dispose(engine, *args, **kwargs):
        result = dispose(engine, *args, **kwargs)
        for item in custody["engines"]:
            if item["engine"] is engine:
                item["disposed"] = True
        return result

    patch.setattr(AsyncUnitOfWorkFactory, "__init__", observe_initialize)
    patch.setattr(AsyncUnitOfWorkFactory, "__call__", observe_make)
    patch.setattr(Connection, "__init__", observe_sql_initialize)
    patch.setattr(QualifiedSQLCipherConnection, "_bind_path_guard", observe_bind)
    patch.setattr(Engine, "dispose", observe_dispose)


def observe_owner_engine(custody, engine):
    if custody["engine"] is not None and custody["engine"] is not engine:
        raise RuntimeError("owner_fixture_main_engine_already_registered")
    custody["engine"], custody["pool"] = engine, engine.pool
    _root_owner_engine(custody, engine)


def owner_custody_for(factory):
    matches = [item for item in OWNER_LOCKOUT_CUSTODY if item["factory"] is factory]
    if len(matches) != 1:
        raise RuntimeError("owner_fixture_custody_required")
    return matches[0]


def require_owner_originals_released(custody, *, worker=None):
    if custody["pending_original"] is not None:
        raise RuntimeError("owner_fixture_original_registration_incomplete")
    for original, owner in custody["originals"]:
        if worker is None or owner is worker:
            if not original.terminal_release_complete:
                raise RuntimeError("owner_fixture_original_release_incomplete")
            outcome = original.transaction_outcome
            if outcome is not None and not outcome.exit_complete:
                raise RuntimeError("owner_fixture_original_exit_incomplete")


def require_owner_observation(custody):
    require_owner_originals_released(custody)
    if any(
        custody[name] is not None
        for name in (
            "pending_native",
            "pending_engine",
            "pending_connection",
        )
    ):
        raise RuntimeError("owner_fixture_native_registration_incomplete")
    for native, guard in custody["native_connections"]:
        # Actual postconditions shared by normal close and successful internal
        # initialization-failure close; no test-owned close flag is authority.
        if (
            guard is None
            or native._path_guard is not None
            or not guard.reservation.released
            or not guard._registry_released
            or not guard._closed
        ):
            raise RuntimeError("owner_fixture_native_release_incomplete")
    for item in custody["connections"]:
        connection = item["connection"]
        if item["initialized"]:
            if not connection.closed:
                raise RuntimeError("owner_fixture_sqlalchemy_connection_still_open")
        elif getattr(connection, "_dbapi_connection", None) is not None:
            raise RuntimeError("owner_fixture_partial_sqlalchemy_connection_retained")
    if _registry_snapshot(custody["paths"][0]) is not None:
        raise RuntimeError("owner_fixture_native_registry_not_released")
    if custody["errors"]:
        raise custody["errors"][0]


@dataclass(frozen=True, slots=True)
class _OwnerSearchProcessInputs:
    """Process-only inputs, deliberately incompatible with capture helpers."""

    uow_factory: AsyncUnitOfWorkFactory
    database: Path
    lease: CoreProcessLease
    epoch: UUID
    binding: _SearchProcessBinding

    @property
    def factory(self):
        # Each supported capture entry reads this before creating a session,
        # registering capture custody, opening an original, or awaiting.
        raise RuntimeError("owner_fixture_search_capture_unsupported")


def acquire_owner_search_inputs(custody):
    if custody.get("search") is not None:
        raise RuntimeError("owner_fixture_search_already_registered")
    if custody["engine"] is not None or custody["factory"] is not None:
        raise RuntimeError("owner_fixture_search_acquire_before_main_engine_required")
    dispatch = custody["dispatch"]
    if dispatch is None or dispatch.exit_code != 0:
        raise RuntimeError("owner_fixture_search_successful_dispatch_required")
    require_owner_observation(custody)
    database = custody["paths"][0]
    search = dict(
        database=database,
        lock_path=database.parent / "core-process.lock",
        epoch=uuid4(),
        lease=None,
        stage="acquiring",
        acquisition_error=None,
        binding=None,
        view=None,
        unsupported_roots=[],
    )
    custody["search"] = search  # Before actual descriptor acquisition.
    try:
        lease = CoreProcessLease.acquire(search["lock_path"])
        search["lease"] = lease  # Root the returned original before validation.
        if type(lease) is not CoreProcessLease:
            raise TypeError("owner_fixture_search_original_lease_required")
        lease.require_held()
        search["stage"] = "held"
    except BaseException as error:
        search["acquisition_error"] = error
        search["stage"] = "acquire_failed"
        custody["errors"].append(error)
        raise


def _require_owner_search_held(custody):
    search = custody.get("search")
    if search is None:
        return None
    lease = search["lease"]
    if (
        search["stage"] != "held"
        or search["acquisition_error"] is not None
        or type(lease) is not CoreProcessLease
        or search["database"] != custody["paths"][0]
        or search["lock_path"] != custody["paths"][0].parent / "core-process.lock"
        or lease.path != search["lock_path"]
        or type(search["epoch"]) is not UUID
        or search["epoch"].int == 0
    ):
        raise RuntimeError("owner_fixture_search_held_original_required")
    lease.require_held()
    return lease


def bind_owner_search_inputs(custody, factory):
    lease = _require_owner_search_held(custody)
    if lease is None:
        raise RuntimeError("owner_fixture_search_acquisition_required")
    if (
        type(factory) is not AsyncUnitOfWorkFactory
        or factory is not custody["factory"]
        or not custody["factory_initialized"]
    ):
        raise RuntimeError("owner_fixture_search_same_factory_required")
    search = custody["search"]
    if search["binding"] is not None or search["view"] is not None:
        raise RuntimeError("owner_fixture_search_inputs_already_bound")
    binding = _SearchProcessBinding(
        lease=lease,
        factory=factory,
        database=search["database"],
        epoch=search["epoch"],
    )
    search["binding"] = binding
    view = _OwnerSearchProcessInputs(
        uow_factory=factory,
        database=search["database"],
        lease=lease,
        epoch=search["epoch"],
        binding=binding,
    )
    search["view"] = view
    return view


def _require_owner_search_process_only(custody):
    search = custody.get("search")
    if search is None:
        return
    if custody["errors"]:
        raise custody["errors"][0]
    lease = _require_owner_search_held(custody)
    if search["unsupported_roots"]:
        # Even a completed capture/task is outside this first capability.
        raise RuntimeError("owner_fixture_search_unsupported_use_retained")
    binding = search["binding"]
    view = search["view"]
    # A setup failure can precede binding/view creation. These pure objects
    # own no extra resource; ordinary original/native gates still decide.
    if binding is None:
        if view is not None:
            raise RuntimeError("owner_fixture_search_inputs_changed")
        return
    if (
        type(binding) is not _SearchProcessBinding
        or binding._lease is not lease
        or binding._factory is not custody["factory"]
        or binding._database != search["database"]
        or binding._epoch is not search["epoch"]
    ):
        raise RuntimeError("owner_fixture_search_binding_changed")
    if view is not None and (
        type(view) is not _OwnerSearchProcessInputs
        or view.uow_factory is not custody["factory"]
        or view.database != search["database"]
        or view.lease is not lease
        or view.epoch is not search["epoch"]
        or view.binding is not binding
    ):
        raise RuntimeError("owner_fixture_search_inputs_changed")


def _release_owner_search_inputs(custody):
    lease = _require_owner_search_held(custody)
    if lease is None:
        return
    search = custody["search"]
    search["stage"] = "releasing"
    try:
        lease.release_after_shutdown()
        registration = lease._registered_original()
        if (
            registration.stage != "released"
            or registration.failure is not None
            or lease._held is not False
        ):
            raise RuntimeError("owner_fixture_search_release_unproved")
    except BaseException:
        search["stage"] = "release_failed"
        raise
    search["stage"] = "released"


@contextmanager
def owner_sync_connection(custody, *, commit=False):
    require_owner_observation(custody)
    connection, primary = None, None
    try:
        connection = custody["engine"].connect()
        if commit:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
        yield connection
        if commit:
            connection.commit()
        else:
            connection.rollback()
    except BaseException as error:
        primary = error
    finally:
        if connection is not None:
            try:
                connection.close()
            except BaseException as cleanup:
                custody["diagnostics"].append(cleanup)
                if primary is None:
                    primary = cleanup
                elif cleanup is not primary:
                    owner_cleanup_note(
                        primary, f"owner_sync_close_secondary:{type(cleanup).__name__}"
                    )
        try:
            require_owner_observation(custody)
        except BaseException as cleanup:
            custody["errors"].append(cleanup)
            if primary is None:
                primary = cleanup
            elif cleanup is not primary:
                owner_cleanup_note(primary, f"owner_sync_release_retained:{type(cleanup).__name__}")
    if primary is not None:
        raise primary.with_traceback(primary.__traceback__)


async def close_owner_original(factory, original, primary):
    custody = owner_custody_for(factory)
    try:
        owners = [owner for value, owner in custody["originals"] if value is original]
        if len(owners) != 1 or owners[0] is not asyncio.current_task():
            raise RuntimeError("owner_fixture_original_close_wrong_task")
        if not original.terminal_release_complete:
            # This is the genuine original, on its actual allocating task.
            # timeout() does not create a replacement task or native owner.
            async with asyncio.timeout(10):
                await original.aclose()
        if not original.terminal_release_complete:
            raise RuntimeError("owner_fixture_original_close_incomplete")
        outcome = original.transaction_outcome
        if outcome is not None and not outcome.exit_complete:
            raise RuntimeError("owner_fixture_original_close_exit_incomplete")
    except BaseException as cleanup:
        custody["diagnostics"].append(cleanup)
        if not original.terminal_release_complete:
            custody["errors"].append(cleanup)
        if primary is None:
            raise
        owner_cleanup_note(primary, f"owner_original_close_secondary:{type(cleanup).__name__}")


@asynccontextmanager
async def owner_original(factory):
    custody = owner_custody_for(factory)
    require_owner_observation(custody)
    original = factory()
    primary = None
    entered = False
    try:
        await original.__aenter__()
        entered = True
        yield original
    except BaseException as error:
        primary = error
    finally:
        if entered:
            try:
                await original.__aexit__(
                    type(primary) if primary is not None else None,
                    primary,
                    primary.__traceback__ if primary is not None else None,
                )
            except BaseException as cleanup:
                custody["diagnostics"].append(cleanup)
                if primary is None:
                    primary = cleanup
                elif cleanup is not primary:
                    owner_cleanup_note(
                        primary, f"owner_sql_exit_secondary:{type(cleanup).__name__}"
                    )
        # Entry/exit may have failed after allocation or partial release. One
        # actual same-owner close attempt precedes the unchanged proof gate.
        try:
            await close_owner_original(factory, original, primary)
        except BaseException as cleanup:
            if primary is None:
                primary = cleanup
            elif cleanup is not primary:
                owner_cleanup_note(primary, f"owner_sql_close_secondary:{type(cleanup).__name__}")
        try:
            require_owner_originals_released(custody, worker=asyncio.current_task())
        except BaseException as cleanup:
            custody["errors"].append(cleanup)
            if primary is None:
                primary = cleanup
            else:
                owner_cleanup_note(primary, f"owner_sql_release_retained:{type(cleanup).__name__}")
    if primary is not None:
        raise primary.with_traceback(primary.__traceback__)


async def close_owner_custody(custody, primary):
    custody["primary"] = primary
    try:
        _require_owner_search_process_only(custody)
        if custody.get("search_capture") is not None:
            from tests.fixtures.owner_search_capture import require_owner_search_capture_drained

            require_owner_search_capture_drained(custody)
        require_owner_observation(custody)
        factory = custody["factory"]
        if factory is not None:
            if not custody["factory_initialized"]:
                raise RuntimeError("owner_fixture_partial_factory_requires_reconciliation")
            coroutine = factory.aclose()
            try:
                shutdown = asyncio.create_task(coroutine)
            except BaseException:
                coroutine.close()
                raise
            custody["shutdowns"].append(shutdown)
            done, _ = await asyncio.wait({shutdown}, timeout=10)
            if shutdown not in done:
                raise RuntimeError("owner_fixture_factory_shutdown_pending")
            shutdown.result()
            if (
                not factory._closed
                or factory.terminal_cleanup_quarantined
                or factory._publisher_quarantine is not None
                or factory._active_owner is not None
                or factory._transaction_lock.locked()
            ):
                raise RuntimeError("owner_fixture_factory_shutdown_unproved")
            custody["factory_closed"] = True
        require_owner_observation(custody)
        for item in custody["engines"]:
            if not item["disposed"]:
                item["engine"].dispose()
            if not item["disposed"]:
                raise RuntimeError("owner_fixture_engine_disposal_unproved")
        custody["engine_closed"] = all(item["disposed"] for item in custody["engines"])
        require_owner_observation(custody)
        custody["patch"].undo()
        for exact in custody["paths"]:
            _require_owner_search_held(custody)
            exact.unlink(missing_ok=True)
        _release_owner_search_inputs(custody)
    except BaseException as cleanup:
        custody["errors"].append(cleanup)
        if primary is None:
            raise
        owner_cleanup_note(primary, f"owner_fixture_cleanup_retained:{type(cleanup).__name__}")
        return
    OWNER_LOCKOUT_CUSTODY.remove(custody)
