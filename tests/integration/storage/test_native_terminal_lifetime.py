from __future__ import annotations

import pytest
from sqlalchemy.engine import Connection
from tuntun_core.adapters.sqlcipher.connection import (
    QualifiedSQLCipherConnection,
    SQLCipherCleanupError,
)
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork

KEY = bytes(range(32))


def test_uow_does_not_acknowledge_swallowed_native_close(tmp_path, monkeypatch):
    engine = create_sqlcipher_engine(tmp_path.resolve() / "app.db", KEY)
    uow = UnitOfWork(engine)
    uow.__enter__()
    native = uow.connection.connection.driver_connection
    guard = native._path_guard
    real_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    failure = RuntimeError("synthetic original native close failure")
    attempts = []

    def fail_only_original(connection):
        if connection is native:
            attempts.append(connection)
            raise failure
        return real_close(connection)

    monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", fail_only_original)
    try:
        with pytest.raises(RuntimeError) as caught:
            uow.close()
        assert caught.value is failure
        assert uow.connection.closed
        assert not uow.closed
        assert native._path_guard is guard
        assert not guard.reservation.released
        assert not guard._closed
        assert attempts and all(item is native for item in attempts)
    finally:
        monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", real_close)
        uow.close()
        # RED against old code may already have falsely set uow.closed. Finish
        # the captured exact original regardless, so RED never leaks a handle.
        if native._path_guard is not None:
            native.close()
        engine.dispose()
    assert uow.closed
    assert native._path_guard is None
    assert guard.reservation.released and guard._closed


@pytest.mark.parametrize("failed_begin", [False, True])
def test_wrapper_failure_preserves_native_for_original_wrapper_retry(
    tmp_path, monkeypatch, failed_begin
):
    engine = create_sqlcipher_engine(tmp_path.resolve() / "app.db", KEY)
    uow = UnitOfWork(engine)
    real_wrapper_close = Connection.close
    real_execute = Connection.exec_driver_sql
    real_native_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    wrapper_error = RuntimeError("synthetic wrapper close before release")
    begin_error = RuntimeError("synthetic failure after real BEGIN")
    begin_cause = ValueError("synthetic original BEGIN cause")
    wrapper_attempts = []
    originals = []
    native_attempts = []

    def fail_first_wrapper_close(wrapper):
        if wrapper is uow.connection:
            wrapper_attempts.append(wrapper)
            if len(wrapper_attempts) == 1:
                originals.append(wrapper.connection.driver_connection)
                raise wrapper_error
        return real_wrapper_close(wrapper)

    def execute(wrapper, statement, *args, **kwargs):
        result = real_execute(wrapper, statement, *args, **kwargs)
        if failed_begin and wrapper is uow.connection and statement == "BEGIN IMMEDIATE":
            # SQLAlchemy now owns a real active transaction, while UnitOfWork
            # has not yet set _begun. The original wrapper must unwind this.
            raise begin_error from begin_cause
        return result

    def record_native_close(native):
        if originals and native is originals[0]:
            native_attempts.append(native)
        return real_native_close(native)

    monkeypatch.setattr(Connection, "close", fail_first_wrapper_close)
    monkeypatch.setattr(Connection, "exec_driver_sql", execute)
    monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", record_native_close)
    try:
        with pytest.raises(RuntimeError) as caught:
            if failed_begin:
                uow.__enter__()
            else:
                uow.__enter__()
                uow.close()
        assert caught.value is (begin_error if failed_begin else wrapper_error)
        native = originals[0]
        guard = native._path_guard
        assert native_attempts == []
        assert not uow.connection.closed
        assert not uow.closed
        assert guard is not None and not guard.reservation.released
        assert native.execute("SELECT 1").fetchone() == (1,)
        if failed_begin:
            assert caught.value.__cause__ is begin_cause
            assert uow.connection.in_transaction()
            assert "additional unit-of-work cleanup failure (close)" in caught.value.__notes__
        monkeypatch.setattr(Connection, "exec_driver_sql", real_execute)
        uow.close()
        assert len(wrapper_attempts) == 2
        assert native_attempts == [native]
        assert uow.closed and uow.connection.closed
        assert native._path_guard is None
        assert guard.reservation.released and guard._closed
    finally:
        monkeypatch.setattr(Connection, "close", real_wrapper_close)
        monkeypatch.setattr(Connection, "exec_driver_sql", real_execute)
        monkeypatch.setattr(
            QualifiedSQLCipherConnection, "_close_sqlcipher_base", real_native_close
        )
        # Against the flawed first draft, native may already be closed and the
        # first wrapper retry may fail rollback. SQLAlchemy deactivates that
        # transaction in its own finally; bounded original retries finish cleanup.
        for _ in range(3):
            try:
                uow.close()
            except Exception:
                continue
            break
        if originals and originals[0]._path_guard is not None:
            originals[0].close()
        engine.dispose()
        assert uow.closed


def test_initialization_failure_retains_exact_unreturned_wrapper_original(tmp_path, monkeypatch):
    from tuntun_core.adapters.sqlcipher import connection as module

    engine = create_sqlcipher_engine(tmp_path.resolve() / "app.db", KEY)
    uow = UnitOfWork(engine)
    real_checkpoint = module._initialization_checkpoint
    real_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    captured = []
    init_error = RuntimeError("synthetic keyed read failure")
    close_error = RuntimeError("synthetic initialization close failure")

    def checkpoint(name):
        if name == "keyed_read":
            raise init_error
        real_checkpoint(name)

    def fail_close(native):
        if not captured:
            captured.append(native)
        assert captured[0] is native
        raise close_error

    monkeypatch.setattr(module, "_initialization_checkpoint", checkpoint)
    monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", fail_close)
    try:
        with pytest.raises(SQLCipherCleanupError) as caught:
            uow.__enter__()
        assert type(caught.value) is SQLCipherCleanupError
        assert caught.value.initialization_error is init_error
        assert caught.value.close_error is close_error
        assert caught.value.__cause__ is close_error
        assert caught.value.connection is captured[0]
        assert caught.value.guard is captured[0]._path_guard
        assert uow.connection is None
        assert not uow.closed
        assert uow._native_terminal.native is captured[0]
        assert uow._native_terminal.guard is captured[0]._path_guard
    finally:
        monkeypatch.setattr(module, "_initialization_checkpoint", real_checkpoint)
        monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", real_close)
        uow.close()
        if captured and captured[0]._path_guard is not None:
            captured[0].close()
        engine.dispose()
    assert uow.closed


def test_uncaptured_qualified_original_never_acknowledges_swallowed_close(tmp_path, monkeypatch):
    engine = create_sqlcipher_engine(tmp_path.resolve() / "app.db", KEY)
    wrapper = engine.connect()
    native = wrapper.connection.driver_connection
    guard = native._path_guard
    uow = UnitOfWork(engine)
    real_close = QualifiedSQLCipherConnection._close_sqlcipher_base
    failure = RuntimeError("synthetic rejected original native close failure")
    attempts = []

    def fail_only_original(connection):
        if connection is native:
            attempts.append(connection)
            raise failure
        return real_close(connection)

    monkeypatch.setattr(engine, "connect", lambda: wrapper)
    monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", fail_only_original)
    try:
        with pytest.raises(RuntimeError, match="original_qualified_capture_required") as caught:
            uow.__enter__()
        rejection = caught.value
        assert not uow.closed
        assert not uow.transaction_outcome.exit_complete
        assert uow._native_terminal.native is None
        assert uow._native_terminal._rejected_native is native
        assert uow._native_terminal._rejected_guard is guard
        assert attempts == []  # Unknown creator worker is never acted on.
        # This fixture is the actual original owner, still on its creator thread.
        # SQLAlchemy swallows the DBAPI close failure and reports wrapper.closed.
        wrapper.close()
        assert wrapper.closed
        assert attempts == [native]
        with pytest.raises(RuntimeError, match="original_native_terminal_incomplete"):
            uow.close()
        assert not uow.closed
        assert not uow.transaction_outcome.exit_complete
        assert not uow._native_terminal.complete
        assert uow._native_terminal.primary is rejection
        assert attempts == [native]
        assert native._path_guard is guard
        assert not guard.reservation.released
        assert not guard._closed
    finally:
        monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", real_close)
        wrapper.close()
        if native._path_guard is not None:
            native.close()
        uow.close()
        engine.dispose()
    assert uow.closed and uow.transaction_outcome.exit_complete
    assert native._path_guard is None
    assert guard.reservation.released and guard._registry_released and guard._closed
