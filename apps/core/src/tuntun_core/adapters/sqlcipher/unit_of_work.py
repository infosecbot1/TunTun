from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import replace
from threading import Lock
from time import sleep
from types import TracebackType
from typing import Any, Literal
from uuid import uuid4

from sqlalchemy import Engine
from sqlalchemy.engine import Connection, CursorResult
from sqlalchemy.exc import OperationalError
from sqlalchemy.sql import Executable
from tuntun_core.adapters.sqlcipher.connection import (
    QualifiedSQLCipherConnection,
    SQLCipherCleanupError,
)
from tuntun_core.adapters.sqlcipher.native_terminal import NativeTerminal
from tuntun_core.services.transactions.protocols import TransactionOutcome

_BUSY_RETRY_DELAYS = (0.025, 0.050, 0.100)
_CLEANUP_NOTE = "additional unit-of-work cleanup failure"
_SQLITE_PRIMARY_RESULT_MASK = 0xFF
_SQLITE_BUSY_OR_LOCKED = frozenset((5, 6))


def _record_cleanup_failure(
    primary: BaseException,
    action: str,
    cleanup_error: BaseException,
) -> None:
    BaseException.add_note(primary, f"{_CLEANUP_NOTE} ({action})")


def _is_busy_error(error: OperationalError) -> bool:
    sqlite_errorcode = getattr(error.orig, "sqlite_errorcode", None)
    if type(sqlite_errorcode) is int and sqlite_errorcode >= 0:
        primary_result = sqlite_errorcode & _SQLITE_PRIMARY_RESULT_MASK
        return primary_result in _SQLITE_BUSY_OR_LOCKED
    message = str(error.orig).strip().casefold()
    return any(
        message == prefix or message.startswith(f"{prefix}:")
        for prefix in (
            "database is locked",
            "database table is locked",
            "database schema is locked",
        )
    )


class UnitOfWork:
    def __init__(
        self,
        engine: Engine,
        sleeper: Callable[[float], None] = sleep,
    ) -> None:
        self.engine = engine
        self.sleeper = sleeper
        self.connection: Connection | None = None
        self._finished = False
        self._entered = False
        self._begun = False
        self._closed = False
        self._native_terminal = NativeTerminal()
        self._outcome_lock = Lock()
        self._outcome = TransactionOutcome(uuid4(), "not_started", False)

    @property
    def transaction_outcome(self) -> TransactionOutcome:
        with self._outcome_lock:
            return self._outcome

    def _begin_terminal_outcome(self) -> bool:
        with self._outcome_lock:
            was_active = self._outcome.state == "active"
            self._outcome = replace(self._outcome, state="unknown")
            return was_active

    def _record_closed_outcome(self) -> None:
        with self._outcome_lock:
            # Close alone is not affirmative rollback evidence.
            state = "unknown" if self._outcome.state == "active" else self._outcome.state
            self._outcome = replace(self._outcome, state=state, exit_complete=True)

    def __enter__(self) -> UnitOfWork:
        if self._closed:
            raise RuntimeError("unit of work is closed")
        if self._entered:
            raise RuntimeError("unit of work cannot be reused")
        self._entered = True
        try:
            with self._native_terminal.capture():
                self.connection = self.engine.connect()
                self._native_terminal.attach(self.connection)
            returned_native = self.connection.connection.driver_connection
            if isinstance(returned_native, QualifiedSQLCipherConnection) and (
                self._native_terminal.native is not returned_native
            ):
                self._native_terminal.retain_rejected(returned_native)
                raise RuntimeError("original_qualified_capture_required")
        except BaseException as error:
            if (
                isinstance(error, SQLCipherCleanupError)
                and error.connection is not self._native_terminal.native
            ):
                # The exact error strongly retains the uncaptured native and
                # separate guard before any termination, allocation or callback.
                # It grants neither captured-worker identity nor close authority.
                self._native_terminal._pending_initialization = error
            self._terminate(error)
            raise
        try:
            for attempt in range(len(_BUSY_RETRY_DELAYS) + 1):
                try:
                    self.connection.exec_driver_sql("BEGIN IMMEDIATE")
                    self._begun = True
                    with self._outcome_lock:
                        self._outcome = replace(self._outcome, state="active")
                    return self
                except OperationalError as error:
                    if not _is_busy_error(error) or attempt == len(_BUSY_RETRY_DELAYS):
                        raise
                    self.sleeper(_BUSY_RETRY_DELAYS[attempt])
            raise AssertionError("unreachable")
        except BaseException as error:
            self._terminate(error)
            raise

    def _active_connection(self) -> Connection:
        if (
            self.connection is None
            or not self._entered
            or not self._begun
            or self._finished
            or self._closed
        ):
            raise RuntimeError("unit of work is not active")
        return self.connection

    @property
    def active(self) -> bool:
        return (
            self.connection is not None
            and self._entered
            and self._begun
            and not self._finished
            and not self._closed
        )

    @property
    def closed(self) -> bool:
        return self._closed

    def execute(
        self,
        statement: Executable,
        parameters: Mapping[str, object] | None = None,
    ) -> CursorResult[Any]:
        return self._active_connection().execute(statement, parameters or {})

    def exec_driver_sql(
        self,
        statement: str,
        parameters: tuple[object, ...] | Mapping[str, object] = (),
    ) -> CursorResult[Any]:
        return self._active_connection().exec_driver_sql(statement, parameters)

    def commit(self) -> None:
        connection = self._active_connection()
        was_active = self._begin_terminal_outcome()
        connection.commit()
        if was_active:
            with self._outcome_lock:
                self._outcome = replace(self._outcome, state="committed")
        self._finished = True

    def rollback(self) -> None:
        connection = self._active_connection()
        was_active = self._begin_terminal_outcome()
        try:
            connection.rollback()
            if was_active:
                with self._outcome_lock:
                    self._outcome = replace(self._outcome, state="rolled_back")
        finally:
            self._finished = True

    def _terminate(self, primary: BaseException | None) -> BaseException | None:
        if primary is not None:
            self._native_terminal.primary = primary
        if self.connection is not None and self._begun and not self._finished:
            try:
                self.rollback()
            except BaseException as error:
                if primary is None:
                    primary = error
                else:
                    _record_cleanup_failure(primary, "rollback", error)
        if not self._closed:
            try:
                self._native_terminal.close_once()
            except BaseException as error:
                if primary is None:
                    primary = error
                else:
                    _record_cleanup_failure(primary, "close", error)
            if self._native_terminal.complete:
                self._closed = True
                self._record_closed_outcome()
        return primary

    def close(self) -> None:
        """Abort if needed and retry terminal close without dropping ownership."""

        if self._closed:
            return
        primary = self._terminate(None)
        if primary is not None:
            raise primary

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        del exc_type, traceback
        primary = self._terminate(exc)
        if primary is not None and primary is not exc:
            raise primary
        return False
