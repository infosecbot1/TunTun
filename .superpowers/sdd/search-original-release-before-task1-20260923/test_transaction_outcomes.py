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
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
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
        await pending.aclose()
        assert pending.transaction_outcome is None
    finally:
        sync.close()
        await pending.aclose()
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
        async with pending:
            active = _assert_outcome(pending, "active", False)
            worker_identity = await pending.run_sync(lambda tx: _outcome(tx).transaction_id)
            assert worker_identity == active.transaction_id
            await pending.run_sync(_insert)
            await getattr(pending, terminal)()
            state = "committed" if terminal == "commit" else "rolled_back"
            terminal_value = _assert_outcome(pending, state, False, worker_identity)
        assert pending._sync is None
        assert pending._task_owner is None
        _assert_outcome(pending, state, True, worker_identity)
        assert active.state == "active" and active.exit_complete is False
        assert terminal_value.exit_complete is False
        assert not factory._transaction_lock.locked()
        assert factory._active_owner is None
        assert support._household_count(migrated_database.engine) == int(terminal == "commit")
        await pending.aclose()
        _assert_outcome(pending, state, True, worker_identity)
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
        assert pending._sync is not None and not pending._sync.closed
        assert factory._transaction_lock.locked()
        assert factory._active_owner is asyncio.current_task()
        assert pending._task_owner is asyncio.current_task()
        await pending.aclose()
        await pending.aclose()
        _assert_outcome(pending, state, True, identity)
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
                assert pending._sync is not None
                owned_connection = pending._sync.connection
                await pending.run_sync(_insert)
                await pending.commit()
        finally:
            await pending.aclose()

    task = asyncio.create_task(mutation())
    try:
        assert await asyncio.to_thread(entered_driver.wait, _WAIT_SECONDS)
        in_flight = _assert_outcome(pending, "unknown", False)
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
        assert in_flight.exit_complete is False
        assert pending._sync is None and pending._task_owner is None
        assert not factory._transaction_lock.locked()
        # Row absence does not upgrade the original ambiguous commit to rollback proof.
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
        assert original_sync is not None and original_sync.closed
        _assert_outcome(original_sync, state, True, identity)
        assert observations == [(state, True, False, release_stage == "owner")]
        assert pending._task_owner is asyncio.current_task()
        assert pending._result_sources_until_unlock
        if release_stage == "owner":
            assert factory._active_owner is asyncio.current_task()
            assert pending._owns_lock

        async def foreign_retry() -> None:
            with pytest.raises(RuntimeError, match="owning task"):
                await pending.aclose()

        async with asyncio.timeout(_WAIT_SECONDS):
            await asyncio.create_task(foreign_retry())
        assert attempts == 1
        _assert_outcome(pending, state, False, identity)
        await pending.aclose()
        _assert_outcome(pending, state, True, identity)
        await pending.aclose()
        _assert_outcome(pending, state, True, identity)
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
