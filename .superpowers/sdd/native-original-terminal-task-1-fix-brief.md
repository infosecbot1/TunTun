# Native terminal review fixes — one bounded batch

Workdir: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition

ROOT adopts review's Important rejected-original gap and Minor cause loss as small
correctness corrections under delegated authority. No major product design change.
Original review: native-original-terminal-task-1-review.md. Original six-path brief,
global constraints and standing holds still bind. This fix owns only:

- apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py
- apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py
- tests/integration/storage/test_native_terminal_lifetime.py
- append report .superpowers/sdd/native-original-terminal-task-1-report.md

Beforeimages saved in native-original-terminal-task-1-fix-before. No other source
edits. No Git writes/install/uv/network/installed data/credentials/auth/browser/
clock/settings/device/VPN. Existing .venv only, temp synthetic files. ALL runtime
transfers only by ROOT's explicit dispatch; hand back every terminal handle.

## Correction A: reject without manufacturing native terminal evidence

A returned qualified native outside capture remains invalid acquisition. Retain
that exact returned native and its exact guard separately before rejecting it.
Never set the valid captured native/thread fields from that rejected handle. Its
opening worker is unproven: this terminal must not close its wrapper/native for it.
The existing original owner may finish its own cleanup; only then may the terminal
acknowledge actual guard stages plus wrapper release. No promotion, reopen, flag
reset, synthetic acknowledgement, or positive success on unsupported acquisition.

Add a pure private shared guard check in native_terminal.py:

```python
def _guard_released(
    native: QualifiedSQLCipherConnection, guard: DatabasePathGuard | None,
) -> bool:
    return (
        guard is not None
        and native._path_guard is None
        and guard.reservation.released
        and guard._registry_released
        and guard._closed
    )
```

In NativeTerminal.__init__ add:

```python
        self._rejected_native: QualifiedSQLCipherConnection | None = None
        self._rejected_guard: DatabasePathGuard | None = None
```

Add this private retention method (only called at the one acquisition rejection):

```python
    def retain_rejected(self, native: QualifiedSQLCipherConnection) -> None:
        self._rejected_native = native
        self._rejected_guard = native._path_guard
```

Replace complete with:

```python
    @property
    def complete(self) -> bool:
        if self._rejected_native is not None and not _guard_released(
            self._rejected_native, self._rejected_guard
        ):
            return False
        if self.native is None:
            return self.wrapper is None or self._wrapper_complete
        return _guard_released(self.native, self.guard) and (
            self.wrapper is None or self._wrapper_complete
        )
```

Inside close_once, retain existing captured-worker validation. Before the existing
wrapper-close try block, distinguish a rejected native. A rejected wrapper may
only be observed as already closed by its original owner, not closed here:

```python
        if self._rejected_native is not None:
            if self.wrapper is not None and self.wrapper.closed:
                self._wrapper_complete = True
        elif self.wrapper is not None and not self._wrapper_complete:
            # Existing wrapper-close try/except/else body unchanged.
```

Leave subsequent valid-captured-native retry, primary retention and incomplete
error handling unchanged. Uncaptured originals are never assigned self.native, so
that retry cannot touch them. If an unexpected wrapper differs from a captured
original, both are retained and completion requires both original guard checks.

In UnitOfWork's existing mismatch if block, call
self._native_terminal.retain_rejected(returned_native) immediately before the
unchanged raise RuntimeError("original_qualified_capture_required").

## Correction B: preserve explicit cause

Both __enter__ except blocks currently compute _terminate(error), assert, and
raise primary from None. Since _terminate(error) preserves the supplied primary,
replace each entire except body with:

```python
        except BaseException as error:
            self._terminate(error)
            raise
```

No alteration of _terminate or opaque-note assertions. Bare reraising preserves the
original cause/context as well as object identity.

## TDD: failing evidence before either production correction

In initialization lifetime test, add
assert caught.value.__cause__ is close_error beside the existing stored-error
assertions. In parameterized real-BEGIN wrapper-order test, define
begin_cause = ValueError("synthetic original BEGIN cause"), change its explicit
raise to raise begin_error from begin_cause, and in failed_begin branch assert
caught.value.__cause__ is begin_cause. Other assertions unchanged.

Append this complete rejected-original regression:

```python
def test_uncaptured_qualified_original_never_acknowledges_swallowed_close(
    tmp_path, monkeypatch
):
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
    monkeypatch.setattr(
        QualifiedSQLCipherConnection, "_close_sqlcipher_base", fail_only_original
    )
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
        monkeypatch.setattr(
            QualifiedSQLCipherConnection, "_close_sqlcipher_base", real_close
        )
        wrapper.close()
        if native._path_guard is not None:
            native.close()
        uow.close()
        engine.dispose()
    assert uow.closed and uow.transaction_outcome.exit_complete
    assert native._path_guard is None
    assert guard.reservation.released and guard._registry_released and guard._closed
```

RED/GREEN command:
`env TMPDIR=/private/tmp .venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/storage/test_native_terminal_lifetime.py --tb=short`.
Expected RED3/PASS2: rejection false-terminal plus two explicit-cause cases. GREEN5.
Investigate any different failures; do not weaken assertions.

Final gate: same four-file gate in original brief, expected92 cases if unchanged.
Ruff check/format all six task paths and strict source-aware mypy same3 production
paths with existing MYPYPATH. No whole-repo suite or package installation.
Append exact RED/GREEN/final commands, raw output/exits/chunks, full warning text,
changedpaths and self-review to original report. Explicit ALLruntime handback.
