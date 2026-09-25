from __future__ import annotations

import asyncio
from threading import get_ident

import pytest
from tuntun_core.adapters.sqlcipher import connection as connection_module
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.connection import (
    QualifiedSQLCipherConnection,
    SQLCipherCleanupError,
)
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork

KEY = bytes(range(32))
WAIT_SECONDS = 10


class _PrebindFault:
    """Test-only capture at creation; never a production ownership substitute."""

    def __init__(self, monkeypatch):
        self.monkeypatch = monkeypatch
        self.real_bind = QualifiedSQLCipherConnection._bind_path_guard
        self.real_close = QualifiedSQLCipherConnection._close_sqlcipher_base
        self.initialization = RuntimeError("private synthetic prebind failure")
        self.close_failure = RuntimeError("private synthetic prebind close failure")
        self.originals = []
        self.attempts = []

        def bind(native, guard):
            self.originals.append((native, guard, get_ident()))
            raise self.initialization

        def close(native):
            self.attempts.append(native)
            raise self.close_failure

        monkeypatch.setattr(QualifiedSQLCipherConnection, "_bind_path_guard", bind)
        monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", close)

    def restore_methods(self):
        self.monkeypatch.setattr(QualifiedSQLCipherConnection, "_bind_path_guard", self.real_bind)
        self.monkeypatch.setattr(
            QualifiedSQLCipherConnection, "_close_sqlcipher_base", self.real_close
        )

    def close_exact_originals_on_creator(self):
        for native, guard, creator in self.originals:
            assert get_ident() == creator
            # This fixture observed the exact constructor thread, unlike the
            # production terminal. Finish physical cleanup without resetting it.
            native.close()
            with connection_module._hold_open_lock():
                guard.rollback_connect_failure_locked()


def test_sync_prebind_error_retained_before_termination_without_outer_close(tmp_path, monkeypatch):
    path = tmp_path.resolve() / "prebind-sync.db"
    engine = create_sqlcipher_engine(path, KEY)
    original = UnitOfWork(engine)
    terminal = original._native_terminal
    fault = _PrebindFault(monkeypatch)
    before_terminate = []
    real_terminate = original._terminate

    def observe_terminate(primary):
        before_terminate.append((primary, getattr(terminal, "_pending_initialization", None)))
        return real_terminate(primary)

    monkeypatch.setattr(original, "_terminate", observe_terminate)
    try:
        with pytest.raises(SQLCipherCleanupError) as caught:
            original.__enter__()
        error = caught.value
        # Meaningful baseline RED: old source falsely sets original.closed.
        assert not original.closed
        assert not original.transaction_outcome.exit_complete
        assert len(fault.originals) == 1
        native, guard, _ = fault.originals[0]
        assert type(error) is SQLCipherCleanupError
        assert error.initialization_error is fault.initialization
        assert error.close_error is fault.close_failure
        assert error.__cause__ is fault.close_failure
        assert error.connection is native and error.guard is guard
        assert before_terminate[0] == (error, error)
        assert terminal._pending_initialization is error
        assert terminal.native is None and terminal.guard is None
        assert terminal.thread is None and terminal.wrapper is None
        assert terminal._rejected_native is None
        assert native._path_guard is None
        assert fault.attempts == [native]
        assert not guard.reservation.released
        assert not guard._registry_released and not guard._closed
        for _ in range(3):
            with pytest.raises(RuntimeError, match="original_native_terminal_incomplete"):
                original.close()
        assert fault.attempts == [native]
        assert terminal.failed and terminal.primary is error
        assert not terminal.complete and not original.closed
        assert "private synthetic" not in " ".join(getattr(error, "__notes__", ()))
        assert error.__cause__ is fault.close_failure
    finally:
        fault.restore_methods()
        fault.close_exact_originals_on_creator()
        engine.dispose()
    assert connection_module._registry_snapshot(path) is None
    # Physical test cleanup is not capture-qualified terminal acknowledgement.
    assert not terminal.complete and not original.closed
    assert not original.transaction_outcome.exit_complete


@pytest.mark.parametrize("fail_before_open", [False, True])
def test_no_native_resource_keeps_normal_terminal_completion(
    tmp_path, monkeypatch, fail_before_open
):
    engine = create_sqlcipher_engine(tmp_path.resolve() / "unused.db", KEY)
    original = UnitOfWork(engine)
    failure = RuntimeError("synthetic error before the native opener")

    def fail_connect():
        raise failure

    if fail_before_open:
        monkeypatch.setattr(engine, "connect", fail_connect)
    try:
        if fail_before_open:
            with pytest.raises(RuntimeError) as caught:
                original.__enter__()
            assert caught.value is failure
        else:
            original.close()
        assert original.closed and original._native_terminal.complete
        assert original.transaction_outcome.state == "not_started"
        assert original.transaction_outcome.exit_complete
        assert original._native_terminal.native is None
        assert original._native_terminal._pending_initialization is None
    finally:
        original.close()
        engine.dispose()


@pytest.mark.asyncio
async def test_async_prebind_error_retains_original_admission_without_receipt(
    tmp_path, monkeypatch
):
    path = tmp_path.resolve() / "prebind-async.db"
    engine = create_sqlcipher_engine(path, KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    original = factory()
    fault = _PrebindFault(monkeypatch)
    loop = asyncio.get_running_loop()
    waiter = None
    waiter_started = asyncio.Event()

    async def wait_for_admission():
        waiter_started.set()
        async with factory():
            raise AssertionError("pending original released factory admission")

    try:
        with pytest.raises(SQLCipherCleanupError) as caught:
            await original.__aenter__()
        error = caught.value
        # Meaningful baseline RED: old source falsely acknowledges release.
        assert not original.terminal_release_complete
        assert original._sync is not None
        sync = original._sync
        terminal = sync._native_terminal
        assert terminal._pending_initialization is error
        assert terminal.native is None and terminal.thread is None
        assert not sync.closed and not terminal.complete
        assert original.transaction_outcome is not None
        assert original.transaction_outcome.state == "not_started"
        assert not original.transaction_outcome.exit_complete
        assert original._task_owner is asyncio.current_task()
        assert factory._active_owner is asyncio.current_task()
        assert factory._transaction_lock.locked()
        assert len(fault.originals) == 1
        native, guard, creator = fault.originals[0]
        assert creator != get_ident()
        assert type(error) is SQLCipherCleanupError
        assert error.connection is native and error.guard is guard
        assert error.initialization_error is fault.initialization
        assert error.close_error is fault.close_failure
        assert error.__cause__ is fault.close_failure
        assert fault.attempts == [native]
        for _ in range(3):
            with pytest.raises(RuntimeError, match="original_native_terminal_incomplete"):
                await original.aclose()
        assert original._sync is sync and terminal.primary is error
        assert fault.attempts == [native]
        with pytest.raises(RuntimeError, match="not active"):
            await original.commit()
        # Existing same-owner shutdown rejection is finite; no other-task
        # shutdown is awaited and no new fail-fast quarantine is claimed.
        with pytest.raises(RuntimeError, match="active transaction"):
            await factory.aclose()
        waiter = asyncio.create_task(wait_for_admission())
        await asyncio.wait_for(waiter_started.wait(), WAIT_SECONDS)
        assert not waiter.done()
        waiter.cancel()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(waiter, WAIT_SECONDS)
        assert factory._active_owner is asyncio.current_task()
        assert factory._transaction_lock.locked()
        assert not guard.reservation.released and not guard._closed
        assert error.__cause__ is fault.close_failure
    finally:
        fault.restore_methods()
        if waiter is not None:
            if not waiter.done():
                waiter.cancel()
            # The waiter never acquired admission or submitted native work.
            await asyncio.wait_for(asyncio.gather(waiter, return_exceptions=True), WAIT_SECONDS)
        try:
            await loop.run_in_executor(factory._executor, fault.close_exact_originals_on_creator)
            await loop.run_in_executor(factory._executor, engine.dispose)
        finally:
            # There is now no worker call outstanding. Do not reset a production
            # terminal, release its lock, or call factory.aclose while retained.
            factory._executor.shutdown(wait=True, cancel_futures=False)
    assert connection_module._registry_snapshot(path) is None
    assert not original.terminal_release_complete
    assert original._sync is not None and not original._sync.closed
    assert not original._sync._native_terminal.complete
    assert original._task_owner is asyncio.current_task()
    assert factory._active_owner is asyncio.current_task()
    assert factory._transaction_lock.locked()
