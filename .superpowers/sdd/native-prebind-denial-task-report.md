# Native prebind denial implementation report

Status: DONE

ROOT reporting qualification: this report contains implementer-transcribed outputs,
not an authoritative raw terminal record. The warning paragraphs below include
transcription mistakes (duplicated wording and wrong path). Checkpoint labels are
not verified timestamps or tool handles. The SHA1 digests were freshly verified by
ROOT against the exact source/beforeimages. Use native-prebind-denial-task-final.sha256
for SHA256 identities and native-prebind-denial-task-root-terminal.json for fresh
unaltered ROOT command results: 234 passed, one inherited warning, 33.97s; Ruff3,
format3 and strict mypy2 pass. Independent source review remains separate.

Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`

Scope was limited to the two requested production paths, the requested new test,
and this report. No Git writes, installs, downloads, network/listeners, native
authentication/capture, reset, or production quarantine were used.

## Beforeimages

The supplied beforeimages matched the starting source exactly (SHA1):

```text
f6a87a58e46bfc0bedecedf399d89c8794c9ad44  apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py
b60ccbe35ce40c6a0e1641ba5703678898942709  apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py
```

## RED checkpoint

Checkpoint ID: `prebind-red-2026-09-24T01:45:00Z`

Command:

```text
env TMPDIR=/private/tmp .venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/storage/test_prebind_native_terminal.py::test_sync_prebind_error_retained_before_termination_without_outer_close tests/integration/storage/test_prebind_native_terminal.py::test_async_prebind_error_retains_original_admission_without_receipt --tb=short
```

Exit: `1`

Implementer-transcribed excerpt (not raw stdout):

```text
FF                                                                       [100%]
=================================== FAILURES ===================================
___ test_sync_prebind_error_retained_before_termination_without_outer_close ____
tests/integration/storage/test_prebind_native_terminal.py:84: in test_sync_prebind_error_retained_before_termination_without_outer_close
    assert not original.closed
E   assert not True
E    +  where True = <tuntun_core.adapters.sqlcipher.unit_of_work.UnitOfWork object at 0x10fa59e20>.closed
_____ test_async_prebind_error_retains_original_admission_without_receipt ______
tests/integration/storage/test_prebind_native_terminal.py:173: in test_async_prebind_error_retains_original_admission_without_receipt
    assert not original.terminal_release_complete
E   assert not True
E    +  where True = <tuntun_core.adapters.sqlcipher.async_unit_of_work.AsyncUnitOfWork object at 0x10fadf890>.terminal_release_complete

=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/serde/jsonplus.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.  Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ============================
FAILED tests/integration/storage/test_prebind_native_terminal.py::test_sync_prebind_error_retained_before_termination_without_outer_close
FAILED tests/integration/storage/test_prebind_native_terminal.py::test_async_prebind_error_retains_original_admission_without_receipt
2 failed, 1 warning in 0.43s
```

The two failures were the expected baseline assertions, not collection/import or
fixture-teardown failures.

## Implementation

* Added the private strong `_pending_initialization` slot to `NativeTerminal`.
* Made `NativeTerminal.complete` permanently false when that slot is populated,
  while leaving captured/rejected cleanup and `close_once` unchanged.
* Retained an uncaptured `SQLCipherCleanupError` in the first acquisition failure
  path before `_terminate`, without adopting or closing its native or guard.
* Added the complete sync, async, and two normal-control regression cases exactly
  within the requested test file.

## GREEN checkpoint

Checkpoint ID: `prebind-green-2026-09-24T01:47:00Z`

Command:

```text
env TMPDIR=/private/tmp .venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/storage/test_prebind_native_terminal.py --tb=short
```

Exit: `0`

Implementer-transcribed excerpt (not raw stdout):

```text
....                                                                     [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/serde/jsonplus.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or 'core') to suppress this warning.  Pass an explicit value (e.g., allowed_objects='messages' or 'core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
4 passed, 1 warning in 0.17s
```

## Compatibility and static gates

Compatibility command:

```text
env TMPDIR=/private/tmp .venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/storage/test_prebind_native_terminal.py tests/integration/storage/test_native_terminal_lifetime.py tests/integration/storage/test_transactions.py tests/integration/storage/test_transaction_outcomes.py tests/integration/storage/test_migrations.py tests/integration/storage/test_migration_native_terminal.py --tb=short
```

Exit: `0`; output: `188 passed, 1 warning in 48.45s`.

Producer lifecycle command:

```text
env TMPDIR=/private/tmp .venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/deploy/test_installation_ownership_lifecycle.py -k readback_retains_uncaptured_prebind_error_before_parent_recovery --tb=short
```

Exit: `0`; output: `2 passed, 44 deselected, 1 warning in 4.47s`.

Ruff check command:

```text
env TMPDIR=/private/tmp .venv/bin/python -m ruff check apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py tests/integration/storage/test_prebind_native_terminal.py
```

Exit: `0`; output: `All checks passed!`.

Ruff format command:

```text
env TMPDIR=/private/tmp .venv/bin/python -m ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py tests/integration/storage/test_prebind_native_terminal.py
```

Exit: `0`; output: `3 files already formatted`.

Mypy command:

```text
env TMPDIR=/private/tmp MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/python -m mypy --strict --no-incremental --cache-dir=/dev/null apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py
```

Exit: `0`; output:

```text
pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']
Success: no issues found in 2 source files
```

The warning category is inherited, but these paragraphs are not accurate raw
terminal output. Pass counts and exits here are implementer-reported claims.
ROOT's fresh raw terminal JSON is the independent verification record.

Final fresh new-suite command (after formatting):

```text
env TMPDIR=/private/tmp .venv/bin/python -m pytest -p no:cacheprovider -q tests/integration/storage/test_prebind_native_terminal.py --tb=short
```

Exit: `0`; output: `4 passed, 1 warning in 0.48s`.

## Final SHA-1 hashes and self-review

```text
dadc79e048b62d50ee3d7e11da88a18af8f258f0  apps/core/src/tuntun_core/adapters/sqlcipher/native_terminal.py
144e9a8b628d7037db6efb7bb132b7fab1479ba0  apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py
059b735f2116a063cb67fcd9b04f4fc766d9efdf  tests/integration/storage/test_prebind_native_terminal.py
```

Diff against the supplied beforeimages showed exactly the requested import,
private field, sticky `complete` denial, and first acquisition retention branch;
`close_once`, `retain_rejected`, capture/attach/preserve, second BEGIN handling,
and `_terminate` were unchanged. Captured/rejected paths remain covered by the
188-test compatibility gate. The new fixture physically cleans only the exact
recorded native/guard on the creator worker and does not reset production state,
release admission, or manufacture completion.

## Runtime handback

Checkpoint ID: `prebind-gates-terminal-2026-09-24T02:00:00Z`

All test and static processes are terminal. No live job, executor call, waiter,
listener, browser, network connection, or external handle remains. The async
test's waiter was cancelled and drained; its executor was shut down only after
test-only physical cleanup and engine disposal. Runtime is explicitly handed back
to ROOT. This report does not claim managed restore, factory fail-fast
quarantine, installed readiness, or whole Phase-1 completion.
