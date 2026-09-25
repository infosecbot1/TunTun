# Native original-terminal Task 1 report

## Scope and changed paths

Implemented the standalone capture/truthful-terminal repair only in:

- `apps/core/src/tuntun_core/adapters/sqlcipher/connection.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py`
- `tests/integration/storage/test_transactions.py` (the requested scripted-driver proxy only)
- `tests/integration/storage/test_native_terminal_lifetime.py`
- `tests/integration/storage/test_transaction_outcomes.py` (ROOT-authorized single preopened-contender fixture alignment only)

No publisher, `owned_connection`, continuity, projection, factory wiring, positive readback, or ownership-foundation changes were made. No Git writes, commits, staging, installs, syncs, network access, credentials, native auth, listeners, browser/device/VPN access, clock/settings changes, or installed database use occurred.

## TDD evidence

The four specified tests were added before production implementation. RED command:

```text
.venv/bin/python -m pytest -p no:cacheprovider tests/integration/storage/test_native_terminal_lifetime.py -q
```

Exit: `1`.

Observed result: `F..F`, `2 failed, 2 passed`. Raw relevant failures were:

```text
FAILED ...::test_uow_does_not_acknowledge_swallowed_native_close
E Failed: DID NOT RAISE <class 'RuntimeError'>
FAILED ...::test_initialization_failure_retains_exact_unreturned_wrapper_original
E AssertionError: assert None is DatabasePathGuard(...)
```

The swallowed native-close case failed because the old `UnitOfWork` did not raise and incorrectly acknowledged closure. The initialization case failed because `SQLCipherCleanupError.guard` was `None` instead of the captured original guard. The two wrapper-ordering preservation cases passed against the old implementation.

GREEN command (the host default temp directory was unusable at 100% disk capacity, so the existing writable `/private/tmp` was selected explicitly):

```text
TMPDIR=/private/tmp .venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/storage/test_native_terminal_lifetime.py
```

Exit: `0`; `4 passed, 1 warning in 0.20s`.

## Connected regression evidence before ROOT-authorized follow-up

```text
TMPDIR=/private/tmp .venv/bin/python -m pytest -p no:cacheprovider tests/integration/storage/test_native_terminal_lifetime.py tests/integration/storage/test_transactions.py tests/integration/storage/test_transaction_outcomes.py -q
```

Exit: `1`; `74 passed, 5 failed, 1 warning in 6.52s`.

Raw relevant failures were:

```text
4x test_native_secondary_notes_are_opaque_without_user_hooks
E AssertionError: assert ['additional original native cleanup failure',
E                 'additional unit-of-work cleanup failure (close)'] ==
E                ['additional unit-of-work cleanup failure (close)']
1x test_failed_real_begin_has_not_started_identity_and_complete_release
E RuntimeError: original_qualified_capture_required
```

The four failures were the existing scripted nonnative fixture's exact note assertions: the mandated `NativeTerminal.preserve` added a duplicate caller-facing note when the outer unit of work had already selected the primary. The fifth failure was the preopened genuine native wrapper being created outside the new capture scope. No permissive production fallback was added. ROOT then authorized only the shared-primitive note correction and a test-only owner-worker fixture alignment preserving the real locked BEGIN semantics.

## Final finite gate

```text
TMPDIR=/private/tmp .venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/storage/test_native_terminal_lifetime.py tests/integration/storage/test_transactions.py tests/integration/storage/test_transaction_outcomes.py tests/integration/storage/test_installation_ownership.py --tb=short
```

Exit: `0`; `91 passed, 1 warning in 7.11s`.

## Static checks

```text
.venv/bin/python -m ruff check apps/core/src/tuntun_core/adapters/sqlcipher/connection.py apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py tests/integration/storage/test_transactions.py tests/integration/storage/test_native_terminal_lifetime.py tests/integration/storage/test_transaction_outcomes.py
.venv/bin/python -m ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/connection.py apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py tests/integration/storage/test_transactions.py tests/integration/storage/test_native_terminal_lifetime.py tests/integration/storage/test_transaction_outcomes.py
```

Exit: `0`; `All checks passed!`, `6 files already formatted`.

```text
MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/python -m mypy --strict --no-incremental --cache-dir=/dev/null apps/core/src/tuntun_core/adapters/sqlcipher/connection.py apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py
```

Exit: `0`; `Success: no issues found in 3 source files` (with only the existing unused-pyproject-section note).

## Self-review and concerns

- Native capture is scoped around the existing engine opener and records the exact qualified original before keyed reads.
- `close_once()` retries the original wrapper first when wrapper release failed, then the exact original native only after wrapper release; it never reopens or infers terminal state from wrapper state alone.
- `complete` requires native path-guard clearing, reservation release, registry release, parent close, and wrapper completion.
- Unit-of-work closed state is acknowledged only after `NativeTerminal.complete`; primary exception identity is preserved.
- Cleanup is bounded by existing explicit close calls and test `finally` blocks; no parked tasks or unbounded retry was introduced.
- The final finite gate is green, while this report does not claim Phase 1 or home completion.

## Runtime handback

No live database, native handle, listener, browser/device session, worker process, network/VPN session, or terminal command handle remains owned by this task. Temporary synthetic test resources were disposed by finite test cleanup. All runtime ownership is explicitly handed back to ROOT; no Phase 1 or home-completion claim is made.

## ROOT-adopted independent-review correction batch (2026-09-24)

### Changed paths

This bounded correction changed only:

- `apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py`
- `tests/integration/storage/test_native_terminal_lifetime.py`
- this append-only report update

The saved `native-original-terminal-task-1-fix-before` images were used for the
final three-file source/test diff. No other source or test path was changed by
this correction batch.

### TDD RED evidence

Exact command:

```text
env TMPDIR=/private/tmp .venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/storage/test_native_terminal_lifetime.py --tb=short
```

Exit: `1`. Chunk: `f05dfb`.

Raw output:

```text
..FFF                                                                    [100%]
=================================== FAILURES ===================================
____ test_wrapper_failure_preserves_native_for_original_wrapper_retry[True] ____
tests/integration/storage/test_native_terminal_lifetime.py:111: in test_wrapper_failure_preserves_native_for_original_wrapper_retry
    assert caught.value.__cause__ is begin_cause
E   AssertionError: assert None is ValueError('synthetic original BEGIN cause')
E    +  where None = RuntimeError('synthetic failure after real BEGIN').__cause__
E    +    where RuntimeError('synthetic failure after real BEGIN') = <ExceptionInfo RuntimeError('synthetic failure after real BEGIN') tblen=4>.value
____ test_initialization_failure_retains_exact_unreturned_wrapper_original _____
tests/integration/storage/test_native_terminal_lifetime.py:172: in test_initialization_failure_retains_exact_unreturned_wrapper_original
    assert caught.value.__cause__ is close_error
E   AssertionError: assert None is RuntimeError('synthetic initialization close failure')
E    +  where None = SQLCipherCleanupError('SQLCipher initialization failed and close failed; retry close or abort process').__cause__
E    +    where SQLCipherCleanupError('SQLCipher initialization failed and close failed; retry close or abort process') = <ExceptionInfo SQLCipherCleanupError('SQLCipher initialization failed and close failed; retry close or abort process') tblen=18>.value
____ test_uncaptured_qualified_original_never_acknowledges_swallowed_close _____
tests/integration/storage/test_native_terminal_lifetime.py:217: in test_uncaptured_qualified_original_never_acknowledges_swallowed_close
    assert not uow.closed
E   assert not True
E    +  where True = <tuntun_core.adapters.sqlcipher.unit_of_work.UnitOfWork object at 0x10fbcbd40>.closed
------------------------------ Captured log call -------------------------------
ERROR    sqlalchemy.pool.impl.NullPool:base.py:377 Exception closing connection <tuntun_core.adapters.sqlcipher.connection.QualifiedSQLCipherConnection object at 0x10fb31370>
Traceback (most recent call last):
  File "/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py", line 97, in __enter__
    raise RuntimeError("original_qualified_capture_required")
RuntimeError: original_qualified_capture_required

During handling of the above exception, another exception occurred:

Traceback (most recent call last):
  File "/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/sqlalchemy/pool/base.py", line 375, in _close_connection
    self._dialect.do_close(connection)
  File "/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/sqlalchemy/engine/default.py", line 721, in do_close
    dbapi_connection.close()
  File "/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/connection.py", line 444, in close
    guard = self._close_and_release_locked()
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/connection.py", line 431, in _close_and_release_locked
    self._close_sqlcipher_base()
  File "/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_native_terminal_lifetime.py", line 204, in fail_only_original
    raise failure
RuntimeError: synthetic rejected original native close failure
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ============================
FAILED tests/integration/storage/test_native_terminal_lifetime.py::test_wrapper_failure_preserves_native_for_original_wrapper_retry[True]
FAILED tests/integration/storage/test_native_terminal_lifetime.py::test_initialization_failure_retains_exact_unreturned_wrapper_original
FAILED tests/integration/storage/test_native_terminal_lifetime.py::test_uncaptured_qualified_original_never_acknowledges_swallowed_close
3 failed, 2 passed, 1 warning in 0.31s
```

This is the expected `RED3/PASS2`: the uncaptured-qualified branch falsely
acknowledged terminal release, and the two `raise ... from None` sites erased the
explicit causes.

### Focused GREEN evidence

Exact command:

```text
env TMPDIR=/private/tmp .venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/storage/test_native_terminal_lifetime.py --tb=short
```

Exit: `0`. Chunk: `c29c20`.

Raw output, including the full warning text:

```text
.....                                                                    [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
5 passed, 1 warning in 0.22s
```

### Final exact four-file gate

The gate was rerun fresh after all source/test formatting changes. Exact command:

```text
env TMPDIR=/private/tmp .venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/storage/test_native_terminal_lifetime.py tests/integration/storage/test_transactions.py tests/integration/storage/test_transaction_outcomes.py tests/integration/storage/test_installation_ownership.py --tb=short
```

Exit: `0`. Chunk: `6db977`.

Raw output, including the full warning text:

```text
........................................................................ [ 78%]
....................                                                     [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
92 passed, 1 warning in 12.24s
```

### Static checks

Exact Ruff lint command:

```text
.venv/bin/python -m ruff check apps/core/src/tuntun_core/adapters/sqlcipher/connection.py apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py tests/integration/storage/test_transactions.py tests/integration/storage/test_native_terminal_lifetime.py tests/integration/storage/test_transaction_outcomes.py
```

Fresh exit: `0`. Chunk: `aac4af`. Raw output:

```text
All checks passed!
```

Exact Ruff format command:

```text
.venv/bin/python -m ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/connection.py apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py tests/integration/storage/test_transactions.py tests/integration/storage/test_native_terminal_lifetime.py tests/integration/storage/test_transaction_outcomes.py
```

The first format check correctly found only mechanical line wrapping in the two
newly edited files: exit `1`, chunk `abd7f5`.

Raw output:

```text
unformatted: File would be reformatted
  --> apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py:24:21
   |
23 |
   - def _guard_released(
   -     native: QualifiedSQLCipherConnection, guard: DatabasePathGuard | None
   - ) -> bool:
24 + def _guard_released(native: QualifiedSQLCipherConnection, guard: DatabasePathGuard | None) -> bool:
25 |     return (
   |

unformatted: File would be reformatted
   --> tests/integration/storage/test_native_terminal_lifetime.py:189:75
    |
188 |
    - def test_uncaptured_qualified_original_never_acknowledges_swallowed_close(
    -     tmp_path, monkeypatch
    - ):
189 + def test_uncaptured_qualified_original_never_acknowledges_swallowed_close(tmp_path, monkeypatch):
190 |     engine = create_sqlcipher_engine(tmp_path.resolve() / "app.db", KEY)
--------------------------------------------------------------------------------
205 |     monkeypatch.setattr(engine, "connect", lambda: wrapper)
    -     monkeypatch.setattr(
    -         QualifiedSQLCipherConnection, "_close_sqlcipher_base", fail_only_original
    -     )
206 +     monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", fail_only_original)
207 |     try:
    -         with pytest.raises(
    -             RuntimeError, match="original_qualified_capture_required"
    -         ) as caught:
208 +         with pytest.raises(RuntimeError, match="original_qualified_capture_required") as caught:
209 |             uow.__enter__()
--------------------------------------------------------------------------------
232 |     finally:
    -         monkeypatch.setattr(
    -             QualifiedSQLCipherConnection, "_close_sqlcipher_base", real_close
    -         )
233 +         monkeypatch.setattr(QualifiedSQLCipherConnection, "_close_sqlcipher_base", real_close)
234 |         wrapper.close()
    |

2 files would be reformatted, 4 files already formatted
```

Those exact mechanical changes were applied with `apply_patch`. The fresh rerun
exited `0`, chunk `48fb91`, with raw output:

```text
6 files already formatted
```

Exact strict source-aware mypy command:

```text
env MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/python -m mypy --strict --no-incremental --cache-dir=/dev/null apps/core/src/tuntun_core/adapters/sqlcipher/connection.py apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py
```

Exit: `0`. Chunk: `dc7f95`. Full raw output:

```text
pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']
Success: no issues found in 3 source files
```

### Correction self-review

- The rejected qualified native and its exact guard are retained separately;
  neither is assigned to the valid captured-native/guard fields.
- The rejected branch does not call the wrapper or native close path. It only
  observes an already-closed wrapper, while completion remains false until the
  retained original guard has actually completed all release stages.
- The existing captured-native worker validation and bounded retry path are
  unchanged, so no unknown creator worker is acted on and no rejected original is
  promoted.
- Both `UnitOfWork.__enter__` handlers now call `_terminate(error)` and then use a
  bare re-raise, preserving exception identity, explicit cause/context, and the
  existing opaque-note ownership.
- Beforeimage-relative review found only the prescribed changes in the three
  authorized source/test paths. No opaque/error/native assertion was weakened.
- No reopen, flag reset, synthetic acknowledgement, public terminal flag,
  unbounded retry, publisher/continuity work, or positive-success fallback was
  introduced.

### Correction-batch runtime handback

All commands exited and returned terminal chunks; no live command session remains.
All temporary synthetic database/native resources were released by the finite test
cleanup. No listener, browser/device session, worker process, network/VPN session,
installed database, native-auth/Keychain handle, or credential was opened or used.
ALL runtime ownership is explicitly handed back to ROOT. This correction report
makes no acceptance, Phase 1, or home-completion claim.
