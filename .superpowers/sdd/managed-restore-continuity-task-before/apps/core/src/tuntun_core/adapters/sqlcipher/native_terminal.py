from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from threading import get_ident

from sqlalchemy.engine import Connection

from .connection import (
    DatabasePathGuard,
    QualifiedSQLCipherConnection,
    SQLCipherCleanupError,
    _native_capture,
)


def preserve(primary: BaseException | None, error: BaseException) -> BaseException:
    if primary is None:
        return error
    if primary is not error:
        BaseException.add_note(primary, "additional original native cleanup failure")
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
