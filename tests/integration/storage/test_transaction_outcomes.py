"""Original-UoW outcome, cancellation and owned cleanup regression coverage."""

from __future__ import annotations

import asyncio
from contextlib import suppress
from dataclasses import FrozenInstanceError, dataclass, fields
from threading import Event
from typing import Literal, get_type_hints
from uuid import UUID

import pytest
from sqlalchemy.engine import Connection
from sqlalchemy.exc import OperationalError
from tuntun_core.adapters.sqlcipher import async_unit_of_work as async_uow_module
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.services.transactions import protocols

from tests.integration.storage import test_transactions as support
from tests.integration.storage.conftest import MigratedDatabase

_IDENTIFIER = "00000000-0000-0000-0000-000000009901"
_STATES = ("not_started", "active", "committed", "rolled_back", "unknown")
_WAIT_SECONDS = 10


@dataclass(frozen=True, slots=True)
class _WorkerRecord:
    marker: str


def _outcome(source: protocols.TransactionOutcomeSource) -> protocols.TransactionOutcome:
    # Missing API fails inside the test, without preventing module collection.
    value = source.transaction_outcome
    assert type(value) is protocols.TransactionOutcome
    assert tuple(field.name for field in fields(value)) == (
        "transaction_id",
        "state",
        "exit_complete",
    )
    assert type(value.transaction_id) is UUID
    assert value.transaction_id.int != 0
    assert type(value.state) is str and value.state in _STATES
    assert type(value.exit_complete) is bool
    assert not hasattr(value, "__dict__")
    return value


def _assert_outcome(
    source: protocols.TransactionOutcomeSource,
    state: str,
    exit_complete: bool,
    transaction_id: UUID | None = None,
) -> protocols.TransactionOutcome:
    value = _outcome(source)
    assert value.state == state
    assert value.exit_complete is exit_complete
    if transaction_id is not None:
        assert value.transaction_id == transaction_id
    return value


def _assert_release_complete(source: AsyncUnitOfWork, expected: bool) -> None:
    value = getattr(source, "terminal_release_complete", None)
    assert type(value) is bool
    assert value is expected


def _insert(transaction: protocols.UnitOfWorkProtocol) -> None:
    transaction.execute(support.HOUSEHOLD_INSERT, support._household(_IDENTIFIER))


async def _drain_cancelled_task(task: asyncio.Task[None]) -> None:
    """Release gates before calling; consume a terminal task without losing ownership."""
    done, _ = await asyncio.wait((task,), timeout=_WAIT_SECONDS)
    assert task in done, "original transaction task did not finish after its gate was released"
    with suppress(asyncio.CancelledError):
        task.result()


def test_sync_construct_begin_commit_and_exit_keep_identity_and_old_snapshots(
    migrated_database: MigratedDatabase,
) -> None:
    uow = UnitOfWork(migrated_database.engine)
    constructed = _assert_outcome(uow, "not_started", False)
    identity = constructed.transaction_id
    try:
        with uow:
            active = _assert_outcome(uow, "active", False, identity)
            _insert(uow)
            uow.commit()
            committed = _assert_outcome(uow, "committed", False, identity)
            assert constructed.state == "not_started"
            assert active.state == "active"
        _assert_outcome(uow, "committed", True, identity)
        assert committed.exit_complete is False
        assert support._household_count(migrated_database.engine) == 1
    finally:
        uow.close()


@pytest.mark.parametrize("termination", ("explicit", "implicit", "exception"))
def test_sync_rollback_modes_retain_identity_and_remove_actual_row(
    migrated_database: MigratedDatabase,
    termination: str,
) -> None:
    uow = UnitOfWork(migrated_database.engine)
    identity = _outcome(uow).transaction_id
    body_failure = RuntimeError("synthetic body failure")
    try:
        try:
            with uow:
                _insert(uow)
                if termination == "explicit":
                    uow.rollback()
                    _assert_outcome(uow, "rolled_back", False, identity)
                elif termination == "exception":
                    raise body_failure
        except RuntimeError as error:
            assert termination == "exception" and error is body_failure
        _assert_outcome(uow, "rolled_back", True, identity)
        assert support._household_count(migrated_database.engine) == 0
    finally:
        uow.close()


def test_sync_close_without_entry_is_not_a_rollback_and_ids_are_distinct(
    migrated_database: MigratedDatabase,
) -> None:
    first = UnitOfWork(migrated_database.engine)
    second = UnitOfWork(migrated_database.engine)
    try:
        identity = _outcome(first).transaction_id
        assert _outcome(second).transaction_id != identity
        first.close()
        first.close()
        _assert_outcome(first, "not_started", True, identity)
        with pytest.raises(RuntimeError, match="closed"):
            first.__enter__()
        _assert_outcome(first, "not_started", True, identity)
    finally:
        first.close()
        second.close()


@pytest.mark.parametrize("later_terminal", ("commit", "rollback"))
def test_failed_driver_commit_remains_unknown_after_later_success(later_terminal: str) -> None:
    failure = RuntimeError("synthetic ambiguous driver commit")
    connection = support._ScriptedConnection([None], commit_error=failure)
    uow, _ = support._scripted_uow(connection)
    try:
        with uow:
            identity = _outcome(uow).transaction_id
            with pytest.raises(RuntimeError) as raised:
                uow.commit()
            assert raised.value is failure
            ambiguous = _assert_outcome(uow, "unknown", False, identity)
            connection._commit_error = None
            getattr(uow, later_terminal)()
            _assert_outcome(uow, "unknown", False, identity)
        _assert_outcome(uow, "unknown", True, identity)
        assert ambiguous.exit_complete is False
        assert connection.commit_count == (2 if later_terminal == "commit" else 1)
        assert connection.rollback_count == (1 if later_terminal == "rollback" else 0)
        assert connection.close_count == 1
    finally:
        uow.close()


def test_failed_driver_rollback_remains_unknown_after_successful_close() -> None:
    failure = RuntimeError("synthetic ambiguous driver rollback")
    connection = support._ScriptedConnection([None], rollback_outcomes=[failure])
    uow, _ = support._scripted_uow(connection)
    try:
        with uow:
            identity = _outcome(uow).transaction_id
            with pytest.raises(RuntimeError) as raised:
                uow.rollback()
            assert raised.value is failure
            _assert_outcome(uow, "unknown", False, identity)
        _assert_outcome(uow, "unknown", True, identity)
        assert connection.rollback_count == 1
        assert connection.close_count == 1
    finally:
        uow.close()


@pytest.mark.parametrize("terminal", ("commit", "rollback"))
def test_sync_driver_close_failure_requires_owned_retry(
    migrated_database: MigratedDatabase,
    monkeypatch: pytest.MonkeyPatch,
    terminal: str,
) -> None:
    uow = UnitOfWork(migrated_database.engine)
    original_close = Connection.close
    failure = RuntimeError("synthetic connection close failure")
    attempts = 0

    def fail_once(connection: Connection) -> None:
        nonlocal attempts
        if connection is uow.connection:
            attempts += 1
            if attempts == 1:
                raise failure
        original_close(connection)

    monkeypatch.setattr(Connection, "close", fail_once)
    try:
        with pytest.raises(RuntimeError) as raised, uow:
            identity = _outcome(uow).transaction_id
            _insert(uow)
            getattr(uow, terminal)()
        assert raised.value is failure
        state = "committed" if terminal == "commit" else "rolled_back"
        failed_close = _assert_outcome(uow, state, False, identity)
        assert not uow.closed
        uow.close()
        uow.close()
        _assert_outcome(uow, state, True, identity)
        assert failed_close.exit_complete is False
        assert attempts == 2
        assert support._household_count(migrated_database.engine) == int(terminal == "commit")
    finally:
        monkeypatch.setattr(Connection, "close", original_close)
        uow.close()


def test_failed_begin_never_claims_rollback_or_commit_and_retains_id_on_close_retry() -> None:
    begin_failure = support._operational_error("synthetic disk I/O error")
    close_failure = RuntimeError("synthetic connection close failure")
    connection = support._ScriptedConnection([begin_failure], close_outcomes=[close_failure, None])
    uow, _ = support._scripted_uow(connection)
    identity = _outcome(uow).transaction_id
    try:
        with pytest.raises(OperationalError) as raised:
            uow.__enter__()
        assert raised.value is begin_failure
        _assert_outcome(uow, "not_started", False, identity)
        uow.close()
        _assert_outcome(uow, "not_started", True, identity)
        assert connection.commit_count == connection.rollback_count == 0
        assert connection.close_count == 2
    finally:
        uow.close()


def test_outcome_value_has_exact_frozen_slotted_content_free_fields() -> None:
    outcome_type = protocols.TransactionOutcome
    identity = UUID(_IDENTIFIER)
    assert get_type_hints(outcome_type) == {
        "transaction_id": UUID,
        "state": Literal["not_started", "active", "committed", "rolled_back", "unknown"],
        "exit_complete": bool,
    }
    assert set(outcome_type.__slots__) == {"transaction_id", "state", "exit_complete"}
    for state in _STATES:
        for complete in (False, True):
            if state == "active" and complete:
                continue
            value = outcome_type(identity, state, complete)
            assert tuple(field.name for field in fields(value)) == (
                "transaction_id",
                "state",
                "exit_complete",
            )
            assert not hasattr(value, "__dict__")
            assert type(value.transaction_id) is UUID
            assert type(value.state) is str
            assert type(value.exit_complete) is bool
            for name in ("transaction_id", "state", "exit_complete"):
                with pytest.raises(FrozenInstanceError):
                    setattr(value, name, getattr(value, name))


@pytest.mark.parametrize(
    ("field", "invalid"),
    (
        ("transaction_id", UUID(int=0)),
        ("transaction_id", _IDENTIFIER),
        ("transaction_id", None),
        ("transaction_id", 1),
        ("state", "pending"),
        ("state", "COMMITTED"),
        ("state", None),
        ("state", 1),
        ("exit_complete", 0),
        ("exit_complete", 1),
        ("exit_complete", None),
        ("exit_complete", "false"),
    ),
)
def test_outcome_value_rejects_invalid_field_types_and_values(field: str, invalid: object) -> None:
    arguments = {"transaction_id": UUID(_IDENTIFIER), "state": "unknown", "exit_complete": False}
    arguments[field] = invalid
    with pytest.raises((TypeError, ValueError)):
        protocols.TransactionOutcome(**arguments)


def test_outcome_value_rejects_uuid_and_string_subclasses_and_active_complete() -> None:
    class UUIDSubclass(UUID):
        pass

    class StringSubclass(str):
        pass

    outcome_type = protocols.TransactionOutcome
    with pytest.raises((TypeError, ValueError)):
        outcome_type(UUIDSubclass(_IDENTIFIER), "unknown", False)
    with pytest.raises((TypeError, ValueError)):
        outcome_type(UUID(_IDENTIFIER), StringSubclass("unknown"), False)
    with pytest.raises((TypeError, ValueError)):
        outcome_type(UUID(_IDENTIFIER), "active", True)


@pytest.mark.asyncio
async def test_outcome_source_is_separate_from_existing_protocols(
    migrated_database: MigratedDatabase,
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_database.engine)
    sync = UnitOfWork(migrated_database.engine)
    pending = factory()
    try:
        assert "transaction_outcome" not in vars(protocols.UnitOfWorkProtocol)
        assert "transaction_outcome" not in vars(protocols.AsyncUnitOfWorkProtocol)
        assert isinstance(sync, protocols.UnitOfWorkProtocol)
        assert isinstance(pending, protocols.AsyncUnitOfWorkProtocol)
        assert isinstance(sync, protocols.TransactionOutcomeSource)
        assert isinstance(pending, protocols.TransactionOutcomeSource)
        assert not isinstance(object(), protocols.TransactionOutcomeSource)
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, False)
        assert "terminal_release_complete" not in vars(protocols.UnitOfWorkProtocol)
        assert "terminal_release_complete" not in vars(protocols.AsyncUnitOfWorkProtocol)
        assert "terminal_release_complete" not in vars(protocols.TransactionOutcomeSource)
        assert isinstance(pending, protocols.AsyncUnitOfWorkReleaseSource)
        assert not isinstance(sync, protocols.AsyncUnitOfWorkReleaseSource)
        assert not isinstance(object(), protocols.AsyncUnitOfWorkReleaseSource)

        descriptor = vars(AsyncUnitOfWork)["terminal_release_complete"]
        assert isinstance(descriptor, property)
        assert descriptor.fset is None
        with pytest.raises(AttributeError):
            setattr(pending, "terminal_release_complete", True)  # noqa: B010
        _assert_release_complete(pending, False)

        # A real sync constructor already owns an identity; the async original
        # has never allocated a sync UoW and must not acquire one by observing it.
        sync_constructed = _assert_outcome(sync, "not_started", False)
        await pending.aclose()
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, True)
        await pending.aclose()
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, True)
        with pytest.raises(RuntimeError, match="closed"):
            await pending.__aenter__()
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, True)
        sync.close()
        _assert_outcome(sync, "not_started", True, sync_constructed.transaction_id)
    finally:
        sync.close()
        await pending.aclose()
        async with asyncio.timeout(_WAIT_SECONDS):
            await factory.aclose()


@pytest.mark.asyncio
async def test_cancelled_lock_wait_reports_release_without_releasing_holder(
    migrated_database: MigratedDatabase,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_database.engine)
    holder = factory()
    pending = factory()
    waiting = asyncio.Event()
    original_guard = pending._entry_guard
    original_claim = pending._claim_owner
    constructors = 0
    claims = 0
    cleanup_tasks: list[asyncio.Task[object] | None] = []
    entering: asyncio.Task[None] | None = None

    def counted_constructor(engine: object) -> UnitOfWork:
        nonlocal constructors
        constructors += 1
        assert engine is migrated_database.engine
        return UnitOfWork(migrated_database.engine)

    def counted_claim() -> None:
        nonlocal claims
        claims += 1
        original_claim()

    def signal_before_wait() -> None:
        original_guard()
        waiting.set()

    async def enter_and_close() -> None:
        try:
            await pending.__aenter__()
            raise AssertionError("pending entered while holder still owned writer lock")
        except asyncio.CancelledError:
            # This catch runs after native __aenter__ has settled its lock-wait
            # cancellation, and before this same task performs explicit close.
            assert pending.transaction_outcome is None
            _assert_release_complete(pending, False)
            assert pending._task_owner is None
            assert pending._terminal_closed
            raise
        finally:
            cleanup_tasks.append(asyncio.current_task())
            await pending.aclose()

    try:
        _assert_release_complete(pending, False)
        await holder.__aenter__()
        holder_identity = _assert_outcome(holder, "active", False).transaction_id
        owner = asyncio.current_task()
        assert factory._active_owner is owner
        assert factory._transaction_lock.locked()

        # Install constructor observation after the real holder has entered.
        monkeypatch.setattr(async_uow_module, "UnitOfWork", counted_constructor)
        pending._claim_owner = counted_claim
        pending._entry_guard = signal_before_wait
        entering = asyncio.create_task(enter_and_close())
        async with asyncio.timeout(_WAIT_SECONDS):
            await waiting.wait()

        # The guard has no await. Before this test task resumes, the entry task
        # reaches the real locked asyncio.Lock.acquire() and suspends there.
        assert not entering.done()
        assert pending._task_owner is entering
        assert pending._sync is None
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, False)
        assert constructors == claims == 0
        with pytest.raises(RuntimeError, match="owning task"):
            await pending.aclose()

        entering.cancel()
        async with asyncio.timeout(_WAIT_SECONDS):
            with pytest.raises(asyncio.CancelledError):
                await entering
        assert cleanup_tasks == [entering]
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, True)
        assert pending._task_owner is None and pending._sync is None
        assert not pending._owns_lock and not pending._owner_claimed
        assert constructors == claims == 0

        # Completion means release of pending's own resources. It must not
        # mean that the shared lock or another original's authority is free.
        assert factory._transaction_lock.locked()
        assert factory._active_owner is owner
        assert holder._owns_lock and holder._owner_claimed
        _assert_outcome(holder, "active", False, holder_identity)
        _assert_release_complete(holder, False)
        await holder.rollback()
        await holder.aclose()
        _assert_outcome(holder, "rolled_back", True, holder_identity)
        _assert_release_complete(holder, True)
    finally:
        try:
            if entering is not None:
                if not entering.done():
                    entering.cancel()
                await _drain_cancelled_task(entering)
            else:
                # No entry task ever existed, so this original is unowned.
                await pending.aclose()
        finally:
            await holder.aclose()
            async with asyncio.timeout(_WAIT_SECONDS):
                await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("failure_stage", ("claim", "constructor"))
async def test_preallocation_failure_releases_only_authority_it_claimed(
    migrated_database: MigratedDatabase,
    monkeypatch: pytest.MonkeyPatch,
    failure_stage: str,
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_database.engine)
    pending = factory()
    failure = RuntimeError(f"synthetic preallocation {failure_stage} failure")
    original_claim = pending._claim_owner
    original_release = pending._release_owner
    claims = 0
    releases = 0
    constructors = 0

    def claim() -> None:
        nonlocal claims
        claims += 1
        assert factory._transaction_lock.locked()
        assert pending._owns_lock
        if failure_stage == "claim":
            raise failure
        original_claim()

    def release() -> None:
        nonlocal releases
        releases += 1
        assert factory._active_owner is asyncio.current_task()
        assert pending._owner_claimed
        assert factory._transaction_lock.locked()
        original_release()

    def fail_constructor(engine: object) -> UnitOfWork:
        nonlocal constructors
        constructors += 1
        assert engine is migrated_database.engine
        assert failure_stage == "constructor"
        assert factory._active_owner is asyncio.current_task()
        assert pending._owner_claimed
        assert pending._sync is None
        raise failure

    try:
        _assert_release_complete(pending, False)
        pending._claim_owner = claim
        pending._release_owner = release
        monkeypatch.setattr(async_uow_module, "UnitOfWork", fail_constructor)
        with pytest.raises(RuntimeError) as raised:
            await pending.__aenter__()
        assert raised.value is failure
        assert claims == 1
        assert constructors == int(failure_stage == "constructor")
        assert releases == int(failure_stage == "constructor")
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, True)
        assert pending._sync is None and pending._task_owner is None
        assert not pending._owns_lock and not pending._owner_claimed
        assert not factory._transaction_lock.locked()
        assert factory._active_owner is None
        await pending.aclose()
        await pending.aclose()
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, True)
        assert releases == int(failure_stage == "constructor")
        assert support._household_count(migrated_database.engine) == 0
    finally:
        pending._claim_owner = original_claim
        pending._release_owner = original_release
        await pending.aclose()
        async with asyncio.timeout(_WAIT_SECONDS):
            await factory.aclose()


@pytest.mark.asyncio
async def test_preallocation_source_release_failure_requires_original_task_retry(
    migrated_database: MigratedDatabase,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_database.engine)
    pending = factory()
    entry_failure = RuntimeError("synthetic original constructor failure")
    release_failure = RuntimeError("synthetic original source-release failure")
    original_release = pending._release_owner
    original_sources = pending._release_result_sources_after_unlock
    release_calls = 0
    source_calls = 0

    def fail_constructor(engine: object) -> UnitOfWork:
        assert engine is migrated_database.engine
        assert factory._active_owner is asyncio.current_task()
        assert pending._owner_claimed
        raise entry_failure

    def release_owner() -> None:
        nonlocal release_calls
        release_calls += 1
        original_release()

    def fail_sources_once() -> None:
        nonlocal source_calls
        source_calls += 1
        assert pending.transaction_outcome is None
        assert pending._sync is None
        assert not pending._owns_lock and not pending._owner_claimed
        assert not factory._transaction_lock.locked()
        assert factory._active_owner is None
        assert pending._task_owner is asyncio.current_task()
        _assert_release_complete(pending, False)
        if source_calls == 1:
            raise release_failure
        original_sources()

    try:
        _assert_release_complete(pending, False)
        monkeypatch.setattr(async_uow_module, "UnitOfWork", fail_constructor)
        pending._release_owner = release_owner
        pending._release_result_sources_after_unlock = fail_sources_once
        with pytest.raises(RuntimeError) as raised:
            await pending.__aenter__()
        assert raised.value is entry_failure
        assert (
            "additional async unit-of-work cleanup failure (ownership release)"
            in raised.value.__notes__
        )
        assert "synthetic original source-release failure" not in " ".join(raised.value.__notes__)
        assert release_calls == source_calls == 1
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, False)
        assert pending._terminal_closed
        assert pending._sync is None
        assert pending._task_owner is asyncio.current_task()
        assert not factory._transaction_lock.locked()
        assert factory._active_owner is None

        async def foreign_retry() -> None:
            with pytest.raises(RuntimeError, match="owning task"):
                await pending.aclose()

        async with asyncio.timeout(_WAIT_SECONDS):
            await asyncio.create_task(foreign_retry())
        assert release_calls == source_calls == 1
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, False)
        assert pending._task_owner is asyncio.current_task()

        await pending.aclose()
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, True)
        assert source_calls == 2 and release_calls == 1
        assert pending._task_owner is None
        assert not pending._result_sources_until_unlock
        assert not pending._captured_sources_until_unlock
        await pending.aclose()
        assert source_calls == 2 and release_calls == 1
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, True)
    finally:
        pending._release_owner = original_release
        pending._release_result_sources_after_unlock = original_sources
        await pending.aclose()
        async with asyncio.timeout(_WAIT_SECONDS):
            await factory.aclose()


@pytest.mark.asyncio
async def test_failed_real_begin_has_not_started_identity_and_complete_release(
    migrated_database: MigratedDatabase,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_database.engine)
    pending = factory()
    holder = UnitOfWork(migrated_database.engine)
    contender_uow = UnitOfWork(migrated_database.engine)
    allocated: list[UnitOfWork] = []
    constructed: list[protocols.TransactionOutcome] = []
    contender: Connection | None = None
    connect_calls = 0

    def prepare_preopened_contender() -> None:
        nonlocal contender
        with contender_uow._native_terminal.capture():
            contender = migrated_database.engine.connect()
            contender_uow.connection = contender
            contender_uow._native_terminal.attach(contender)
        returned_native = contender.connection.driver_connection
        assert contender_uow._native_terminal.native is returned_native
        contender.exec_driver_sql("PRAGMA busy_timeout = 0")

    def record_constructor(engine: object) -> UnitOfWork:
        assert engine is migrated_database.engine
        allocated.append(contender_uow)
        constructed.append(_assert_outcome(contender_uow, "not_started", False))
        return contender_uow

    def provide_preopened_contender() -> Connection:
        nonlocal connect_calls
        connect_calls += 1
        assert contender is not None
        return contender

    try:
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, False)
        await asyncio.get_running_loop().run_in_executor(
            factory._executor, prepare_preopened_contender
        )
        assert contender is not None
        holder.__enter__()
        _assert_outcome(holder, "active", False)
        monkeypatch.setattr(async_uow_module, "UnitOfWork", record_constructor)
        # SQLCipher configures WAL while opening each connection, which itself
        # needs a writer lock. Preopen this real contender before the holder,
        # then let native UnitOfWork execute the failing BEGIN IMMEDIATE on it.
        monkeypatch.setattr(migrated_database.engine, "connect", provide_preopened_contender)
        async with asyncio.timeout(_WAIT_SECONDS):
            with pytest.raises(OperationalError) as raised:
                await pending.__aenter__()
        assert raised.value.statement == "BEGIN IMMEDIATE"
        assert "database is locked" in str(raised.value.orig).lower()
        assert len(allocated) == len(constructed) == connect_calls == 1
        original = allocated[0]
        identity = constructed[0].transaction_id
        assert original.connection is contender
        assert not original._begun
        assert original.closed and contender.closed
        _assert_outcome(original, "not_started", True, identity)
        failed_begin = _assert_outcome(pending, "not_started", True, identity)
        assert failed_begin is not None
        assert constructed[0].state == "not_started"
        assert constructed[0].exit_complete is False
        _assert_release_complete(pending, True)
        assert pending._sync is None and pending._task_owner is None
        assert not pending._owns_lock and not pending._owner_claimed
        assert not factory._transaction_lock.locked()
        assert factory._active_owner is None
        assert holder.active
        await pending.aclose()
        _assert_outcome(pending, "not_started", True, identity)
        _assert_release_complete(pending, True)
    finally:
        try:
            await pending.aclose()
        finally:
            holder.close()
            await asyncio.get_running_loop().run_in_executor(factory._executor, contender_uow.close)
            async with asyncio.timeout(_WAIT_SECONDS):
                await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("terminal", ("commit", "rollback"))
async def test_async_worker_identity_and_terminal_snapshot_survive_sync_clearance(
    migrated_database: MigratedDatabase,
    terminal: str,
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_database.engine)
    pending = factory()
    try:
        assert pending.transaction_outcome is None
        _assert_release_complete(pending, False)
        async with pending:
            active = _assert_outcome(pending, "active", False)
            _assert_release_complete(pending, False)
            worker_identity = await pending.run_sync(lambda tx: _outcome(tx).transaction_id)
            assert worker_identity == active.transaction_id
            await pending.run_sync(_insert)
            await getattr(pending, terminal)()
            state = "committed" if terminal == "commit" else "rolled_back"
            terminal_value = _assert_outcome(pending, state, False, worker_identity)
            _assert_release_complete(pending, False)
        assert pending._sync is None
        assert pending._task_owner is None
        _assert_outcome(pending, state, True, worker_identity)
        _assert_release_complete(pending, True)
        assert active.state == "active" and active.exit_complete is False
        assert terminal_value.exit_complete is False
        assert not factory._transaction_lock.locked()
        assert factory._active_owner is None
        assert support._household_count(migrated_database.engine) == int(terminal == "commit")
        await pending.aclose()
        _assert_outcome(pending, state, True, worker_identity)
        _assert_release_complete(pending, True)
    finally:
        await pending.aclose()
        async with asyncio.timeout(_WAIT_SECONDS):
            await factory.aclose()


@pytest.mark.asyncio
async def test_cancelled_original_commit_still_reports_committed_after_actual_exit(
    migrated_database: MigratedDatabase,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_database.engine)
    pending = factory()
    original_commit = UnitOfWork.commit
    committed = Event()
    release = Event()

    def commit_then_wait(unit: UnitOfWork) -> None:
        original_commit(unit)
        committed.set()
        assert release.wait(_WAIT_SECONDS), "commit test gate was not released"

    monkeypatch.setattr(UnitOfWork, "commit", commit_then_wait)

    async def mutation() -> None:
        try:
            async with pending:
                await pending.run_sync(_insert)
                await pending.commit()
        finally:
            await pending.aclose()

    task = asyncio.create_task(mutation())
    try:
        assert await asyncio.to_thread(committed.wait, _WAIT_SECONDS)
        value = _assert_outcome(pending, "committed", False)
        task.cancel()
        release.set()
        async with asyncio.timeout(_WAIT_SECONDS):
            with pytest.raises(asyncio.CancelledError):
                await task
        assert task.cancelled()
        _assert_outcome(pending, "committed", True, value.transaction_id)
        assert value.exit_complete is False
        assert pending._sync is None and pending._task_owner is None
        assert not factory._transaction_lock.locked()
        assert support._household_count(migrated_database.engine) == 1
    finally:
        release.set()
        try:
            await _drain_cancelled_task(task)
        finally:
            async with asyncio.timeout(_WAIT_SECONDS):
                await factory.aclose()


@pytest.mark.asyncio
async def test_cancelled_original_insert_rolls_back_then_retains_outcome(
    migrated_database: MigratedDatabase,
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_database.engine)
    pending = factory()
    inserted = Event()
    release = Event()

    def insert_then_wait(transaction: protocols.UnitOfWorkProtocol) -> None:
        _insert(transaction)
        inserted.set()
        assert release.wait(_WAIT_SECONDS), "insert test gate was not released"

    async def mutation() -> None:
        try:
            async with pending:
                await pending.run_sync(insert_then_wait)
        finally:
            await pending.aclose()

    task = asyncio.create_task(mutation())
    try:
        assert await asyncio.to_thread(inserted.wait, _WAIT_SECONDS)
        active = _assert_outcome(pending, "active", False)
        task.cancel()
        release.set()
        async with asyncio.timeout(_WAIT_SECONDS):
            with pytest.raises(asyncio.CancelledError):
                await task
        assert task.cancelled()
        _assert_outcome(pending, "rolled_back", True, active.transaction_id)
        assert active.state == "active" and active.exit_complete is False
        assert pending._sync is None and pending._task_owner is None
        assert not factory._transaction_lock.locked()
        assert support._household_count(migrated_database.engine) == 0
    finally:
        release.set()
        try:
            await _drain_cancelled_task(task)
        finally:
            async with asyncio.timeout(_WAIT_SECONDS):
                await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("terminal", ("commit", "rollback"))
async def test_async_connection_close_failure_retains_outcome_and_writer_ownership(
    migrated_database: MigratedDatabase,
    monkeypatch: pytest.MonkeyPatch,
    terminal: str,
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_database.engine)
    pending = factory()
    original_close = Connection.close
    close_failure = RuntimeError("synthetic original connection close failure")
    attempts = 0
    owned_connection: Connection | None = None

    def fail_once(connection: Connection) -> None:
        nonlocal attempts
        if connection is owned_connection:
            attempts += 1
            if attempts == 1:
                raise close_failure
        original_close(connection)

    monkeypatch.setattr(Connection, "close", fail_once)
    try:
        _assert_release_complete(pending, False)
        with pytest.raises(RuntimeError) as raised:
            async with pending:
                assert pending._sync is not None
                owned_connection = pending._sync.connection
                identity = _outcome(pending).transaction_id
                await pending.run_sync(_insert)
                await getattr(pending, terminal)()
        assert raised.value is close_failure
        state = "committed" if terminal == "commit" else "rolled_back"
        failed_close = _assert_outcome(pending, state, False, identity)
        _assert_release_complete(pending, False)
        assert pending._sync is not None and not pending._sync.closed
        assert factory._transaction_lock.locked()
        assert factory._active_owner is asyncio.current_task()
        assert pending._task_owner is asyncio.current_task()
        await pending.aclose()
        await pending.aclose()
        _assert_outcome(pending, state, True, identity)
        _assert_release_complete(pending, True)
        assert failed_close.exit_complete is False
        assert attempts == 2
        assert pending._sync is None and pending._task_owner is None
        assert not factory._transaction_lock.locked()
        assert support._household_count(migrated_database.engine) == int(terminal == "commit")
    finally:
        monkeypatch.setattr(Connection, "close", original_close)
        await pending.aclose()
        async with asyncio.timeout(_WAIT_SECONDS):
            await factory.aclose()


@pytest.mark.asyncio
async def test_cancelled_original_driver_commit_failure_remains_unknown_through_exit(
    migrated_database: MigratedDatabase,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_database.engine)
    pending = factory()
    entered_driver = Event()
    release = Event()
    failure = RuntimeError("synthetic original ambiguous driver commit")
    original_commit = Connection.commit
    owned_connection: Connection | None = None

    def fail_original_commit(connection: Connection) -> None:
        if connection is owned_connection:
            entered_driver.set()
            assert release.wait(_WAIT_SECONDS), "driver test gate was not released"
            raise failure
        original_commit(connection)

    monkeypatch.setattr(Connection, "commit", fail_original_commit)

    async def mutation() -> None:
        nonlocal owned_connection
        try:
            async with pending:
                _assert_release_complete(pending, False)
                assert pending._sync is not None
                owned_connection = pending._sync.connection
                await pending.run_sync(_insert)
                await pending.commit()
        finally:
            await pending.aclose()

    task: asyncio.Task[None] | None = None
    try:
        # Keep the missing-observer RED on this test task, before the worker
        # can exit at its own assertion and leave this task waiting on a gate.
        _assert_release_complete(pending, False)
        task = asyncio.create_task(mutation())
        assert await asyncio.to_thread(entered_driver.wait, _WAIT_SECONDS)
        in_flight = _assert_outcome(pending, "unknown", False)
        _assert_release_complete(pending, False)
        task.cancel()
        release.set()
        async with asyncio.timeout(_WAIT_SECONDS):
            with pytest.raises(asyncio.CancelledError) as raised:
                await task
        assert task.cancelled()
        assert any(
            note == "additional async unit-of-work cleanup failure (worker operation)"
            for note in getattr(raised.value, "__notes__", ())
        )
        assert "synthetic original ambiguous driver commit" not in " ".join(raised.value.__notes__)
        _assert_outcome(pending, "unknown", True, in_flight.transaction_id)
        _assert_release_complete(pending, True)
        released = _assert_outcome(pending, "unknown", True, in_flight.transaction_id)
        assert released.state == "unknown"
        assert in_flight.state == "unknown" and in_flight.exit_complete is False
        assert pending._sync is None and pending._task_owner is None
        assert not factory._transaction_lock.locked()
        # Row absence does not upgrade the original ambiguous commit to rollback proof.
        assert support._household_count(migrated_database.engine) == 0
    finally:
        release.set()
        try:
            if task is None:
                await pending.aclose()
            else:
                await _drain_cancelled_task(task)
        finally:
            async with asyncio.timeout(_WAIT_SECONDS):
                await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("terminal", ("commit", "rollback"))
@pytest.mark.parametrize("release_stage", ("owner", "result_sources"))
async def test_async_release_failure_masks_sql_exit_until_owned_retry(
    migrated_database: MigratedDatabase,
    terminal: str,
    release_stage: str,
) -> None:
    factory = AsyncUnitOfWorkFactory(migrated_database.engine)
    pending = factory()
    method_name = (
        "_release_owner" if release_stage == "owner" else ("_release_result_sources_after_unlock")
    )
    original_release = getattr(pending, method_name)
    failure = RuntimeError(f"synthetic {release_stage} release failure")
    observations: list[tuple[str, bool, bool, bool]] = []
    attempts = 0
    original_sync: UnitOfWork | None = None

    def fail_once() -> None:
        nonlocal attempts
        attempts += 1
        _assert_release_complete(pending, False)
        assert original_sync is not None and original_sync.closed
        sql_value = _outcome(original_sync)
        facade_value = _outcome(pending)
        observations.append(
            (
                facade_value.state,
                sql_value.exit_complete,
                facade_value.exit_complete,
                factory._transaction_lock.locked(),
            )
        )
        if attempts == 1:
            raise failure
        original_release()

    setattr(pending, method_name, fail_once)
    try:
        _assert_release_complete(pending, False)
        with pytest.raises(RuntimeError) as raised:
            async with pending:
                original_sync = pending._sync
                identity = _outcome(pending).transaction_id
                await pending.run_sync(_insert)
                await pending.run_sync(lambda _tx: _WorkerRecord("synthetic source"))
                assert pending._result_sources_until_unlock
                await getattr(pending, terminal)()
        assert raised.value is failure
        state = "committed" if terminal == "commit" else "rolled_back"
        failed_release = _assert_outcome(pending, state, False, identity)
        _assert_release_complete(pending, False)
        assert original_sync is not None and original_sync.closed
        _assert_outcome(original_sync, state, True, identity)
        assert observations == [(state, True, False, release_stage == "owner")]
        assert pending._task_owner is asyncio.current_task()
        assert pending._result_sources_until_unlock
        if release_stage == "owner":
            assert factory._active_owner is asyncio.current_task()
            assert pending._owns_lock
        else:
            assert not pending._owns_lock and not pending._owner_claimed
            assert not factory._transaction_lock.locked()
            assert factory._active_owner is None

        async def foreign_retry() -> None:
            with pytest.raises(RuntimeError, match="owning task"):
                await pending.aclose()

        async with asyncio.timeout(_WAIT_SECONDS):
            await asyncio.create_task(foreign_retry())
        assert attempts == 1
        _assert_outcome(pending, state, False, identity)
        _assert_release_complete(pending, False)
        await pending.aclose()
        _assert_outcome(pending, state, True, identity)
        _assert_release_complete(pending, True)
        await pending.aclose()
        _assert_outcome(pending, state, True, identity)
        _assert_release_complete(pending, True)
        assert failed_release.exit_complete is False
        assert attempts == 2
        assert pending._sync is None and pending._task_owner is None
        assert not pending._result_sources_until_unlock
        assert not factory._transaction_lock.locked()
        assert factory._active_owner is None
        assert support._household_count(migrated_database.engine) == int(terminal == "commit")
    finally:
        setattr(pending, method_name, original_release)
        await pending.aclose()
        async with asyncio.timeout(_WAIT_SECONDS):
            await factory.aclose()
