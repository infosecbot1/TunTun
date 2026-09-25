from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from threading import get_ident
from typing import Any

from sqlalchemy import Engine
from sqlalchemy.engine import Connection

from .connection import (
    DatabasePathGuard,
    QualifiedSQLCipherConnection,
    SQLCipherCleanupError,
    _native_capture,
    open_sqlcipher,
)


def preserve(primary: BaseException | None, error: BaseException) -> BaseException:
    if primary is None:
        return error
    if primary is not error:
        try:  # noqa: SIM105 - do not allocate a context manager on the retention path.
            BaseException.add_note(primary, "additional original native cleanup failure")
        except BaseException:
            # Diagnostics must not interrupt terminal retention or replace the primary.
            pass
    return primary


def _guard_released(native: QualifiedSQLCipherConnection, guard: DatabasePathGuard | None) -> bool:
    return (
        guard is not None
        and native._path_guard is None
        and guard.reservation.released
        and guard._registry_released
        and guard._closed
    )


class NativeTerminal:
    def __init__(self) -> None:
        self.native: QualifiedSQLCipherConnection | None = None
        self.guard: DatabasePathGuard | None = None
        self.wrapper: Connection | None = None
        self.primary: BaseException | None = None
        self.thread: int | None = None
        self.failed = False
        self._wrapper_complete = False
        self._rejected_native: QualifiedSQLCipherConnection | None = None
        self._rejected_guard: DatabasePathGuard | None = None
        self._pending_initialization: SQLCipherCleanupError | None = None

    def _capture(self, native: QualifiedSQLCipherConnection) -> None:
        if type(native) is not QualifiedSQLCipherConnection or self.native is not None:
            raise RuntimeError("exact_single_native_original_required")
        # Assign original resources before any subsequent validation can fail.
        self.native = native
        self.guard = native._path_guard
        self.thread = get_ident()
        if self.guard is None:
            raise RuntimeError("original_native_guard_required")

    @contextmanager
    def capture(self) -> Iterator[None]:
        token = _native_capture.set(self._capture)
        try:
            yield
        finally:
            _native_capture.reset(token)

    def attach(self, wrapper: Connection) -> None:
        self.wrapper = wrapper

    def retain_rejected(self, native: QualifiedSQLCipherConnection) -> None:
        self._rejected_native = native
        self._rejected_guard = native._path_guard

    @property
    def complete(self) -> bool:
        if self._pending_initialization is not None:
            # Its native was never capture-qualified. Even later physical guard
            # cleanup cannot manufacture terminal authority for this original.
            return False
        if self._rejected_native is not None and not _guard_released(
            self._rejected_native, self._rejected_guard
        ):
            return False
        if self.native is None:
            return self.wrapper is None or self._wrapper_complete
        return _guard_released(self.native, self.guard) and (
            self.wrapper is None or self._wrapper_complete
        )

    def close_once(self) -> None:
        if self.thread is not None and self.thread != get_ident():
            raise RuntimeError("native_original_worker_required")
        error: BaseException | None = None
        if self._rejected_native is not None:
            if self.wrapper is not None and self.wrapper.closed:
                self._wrapper_complete = True
        elif self.wrapper is not None and not self._wrapper_complete:
            try:
                self.wrapper.close()
            except BaseException as failure:
                error = failure
                # A wrapper that still owns its transaction must retry first.
                # closed here proves only wrapper release, never native release.
                if self.wrapper.closed:
                    self._wrapper_complete = True
            else:
                self._wrapper_complete = True
        native = self.native
        wrapper_released = self.wrapper is None or self._wrapper_complete
        if wrapper_released and native is not None and native._path_guard is not None:
            try:
                native.close()
            except BaseException as failure:
                error = preserve(error, failure)
        if error is None and not self.complete:
            error = RuntimeError("original_native_terminal_incomplete")
        if error is not None:
            self.failed = True
            if self.primary is None:
                self.primary = error
            raise error


_publisher: ContextVar[PublisherInvocation | None] = ContextVar(
    "sqlcipher_publisher_original",
    default=None,
)
_unscoped_originals: list[NativeTerminal] = []


class PublisherInvocation:
    def __init__(self, factory: object, owner: object, lease: Any) -> None:
        self.factory = factory
        self.owner = owner
        self.lease = lease
        self.original: NativeTerminal | None = None
        self.pending: NativeTerminal | None = None
        self.worker: int | None = None
        self.finished = False

    @contextmanager
    def worker_scope(self) -> Iterator[None]:
        if self.worker is not None or self.finished:
            raise RuntimeError("publisher_invocation_already_started")
        self.worker = get_ident()
        token = _publisher.set(self)
        try:
            yield
        finally:
            self.finished = True
            _publisher.reset(token)

    def issue(self) -> NativeTerminal:
        if self.worker != get_ident() or self.finished or self.pending is not None:
            raise RuntimeError("active_publisher_worker_required")
        if self.original is not None and not self.original.complete:
            raise RuntimeError("publisher_original_still_active")
        self.original = NativeTerminal()
        return self.original

    def retain_unreleased(self, original: NativeTerminal) -> None:
        if (
            type(original) is not NativeTerminal
            or self.original is not original
            or self.pending is not original
            or self.worker != get_ident()
            or self.finished
            or original.complete
            or not original.failed
            or (
                original.native is None
                and original._rejected_native is None
                and original._pending_initialization is None
            )
        ):
            raise RuntimeError("failed_original_publisher_required")
        self.lease.retain_unreleased(original)


def publisher_cleanup_pending() -> bool:
    invocation = _publisher.get()
    return invocation is not None and invocation.pending is not None


@contextmanager
def owned_connection(
    engine: Engine | None = None,
    *,
    path: Path | None = None,
    key: bytes | None = None,
    retain_unreleased: Callable[[NativeTerminal], None] | None = None,
) -> Iterator[Any]:
    invocation = _publisher.get()
    original = NativeTerminal() if invocation is None else invocation.issue()
    if invocation is None:
        _unscoped_originals.append(original)
    primary: BaseException | None = None
    try:
        with original.capture():
            if engine is not None:
                connection = engine.connect()
                original.attach(connection)
            else:
                if path is None or key is None:
                    raise TypeError("native path and key required")
                connection = open_sqlcipher(path, key)
        returned_native = (
            connection.connection.driver_connection if engine is not None else connection
        )
        if type(returned_native) is not QualifiedSQLCipherConnection or (
            original.native is not returned_native
        ):
            if isinstance(returned_native, QualifiedSQLCipherConnection):
                original.retain_rejected(returned_native)
            raise RuntimeError("original_qualified_capture_required")
        yield connection
    except BaseException as error:
        if isinstance(error, SQLCipherCleanupError) and error.connection is not original.native:
            original._pending_initialization = error
        primary = error
        original.primary = error
    finally:
        for _ in range(3):
            try:
                original.close_once()
            except BaseException as error:
                primary = preserve(primary, error)
            if original.complete:
                break
        if not original.complete:
            # Exact issued original and deny state precede validators/observers.
            # Registration before open already retains invocation and lease.
            if invocation is not None:
                invocation.pending = original
                invocation.lease.original = original
                invocation.lease.reconciliation.terminal_quarantined = True
            primary = preserve(primary, RuntimeError("original_native_terminal_incomplete"))
            original.primary = primary
            try:
                if invocation is not None:
                    invocation.retain_unreleased(original)
                elif retain_unreleased is not None:
                    retain_unreleased(original)
            except BaseException as error:
                primary = preserve(primary, error)
        elif invocation is None:
            _unscoped_originals.remove(original)
    if primary is not None:
        raise primary.with_traceback(primary.__traceback__)
