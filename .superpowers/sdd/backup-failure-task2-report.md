# Task 2 report: failed backup creation domain and service errors

## Scope

- Modified `apps/core/src/tuntun_core/services/data_lifecycle/backup.py`.
- Added `tests/unit/data_lifecycle/test_failed_backup_creation.py`.
- Did not edit the SQL catalog, migrations, owner API/DTO/browser, retention, restore timestamp, archive deletion, or unrelated files.

## RED

Command:

```text
.venv/bin/python -m pytest -q tests/unit/data_lifecycle/test_failed_backup_creation.py
```

Result: exit 2 during collection, as expected before implementation. The test could not import the missing `FailedBackupCreation` interface:

```text
ImportError: cannot import name 'FailedBackupCreation' from 'tuntun_core.services.data_lifecycle.backup'
1 warning, 1 error in 0.48s
```

This failure was caused by the absent requested domain interface, not by a fixture or syntax error.

## Implementation

- Added exported frozen/slotted `FailedBackupCreation` with required attempt identity/path/timestamps, fixed failed states, and explicit `None`-only archive/verification/restore fields.
- Changed `BackupCatalogPort.list_backups` and `BackupService.list` to return the managed/failed-creation union while leaving `begin_create`, `complete_create`, `require_backup`, verification, and restore return types unchanged.
- Added separate in-memory pending-command/time and failed-attempt mappings. Creation failure records the original destination and begin/failure times without fabricating a manifest, digest, confirmation label, or restore metadata.
- Failed attempts are listable but are rejected by `require_backup`, replay, and late completion. Completed records remain `ManagedBackup`; marking a completed record failed preserves its complete archive metadata.
- At both service `except BaseException` sites, an ordinary failure from `mark_failed` adds only the fixed note to and re-raises the exact original exception. Restore failure recording retains the exact `restore_id=command.idempotency_key`. A fresh persistence `BaseException` remains uncaught and propagates.
- Added a direct assertion through the current backup CLI `_json_ready` helper showing truthful JSON nulls for the failed-creation-only fields; no CLI process was launched.

## GREEN and adjacent verification

Focused GREEN command:

```text
.venv/bin/python -m pytest -q tests/unit/data_lifecycle/test_failed_backup_creation.py
```

Result:

```text
4 passed, 1 warning in 0.14s
```

After the export-list and CLI representation assertions, the same focused command was rerun with the linter:

```text
.venv/bin/python -m ruff check apps/core/src/tuntun_core/services/data_lifecycle/backup.py tests/unit/data_lifecycle/test_failed_backup_creation.py
.venv/bin/python -m pytest -q tests/unit/data_lifecycle/test_failed_backup_creation.py
```

Result:

```text
All checks passed!
4 passed, 1 warning in 0.31s
```

Individual adjacent selections:

```text
.venv/bin/python -m pytest -q tests/integration/data_lifecycle/test_backup_restore.py
```

Result: `18 passed, 1 warning in 1.93s`.

```text
.venv/bin/python -m pytest -q tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py -k 'not startup_reconciliation_finishes_delete_after_process_kill_boundaries'
```

Result: `4 passed, 4 deselected, 1 warning in 3.42s`. A later final selection also excluded the separately identified `after_begin_create_crash` synthetic-process case.

Final fresh combined verification:

```text
.venv/bin/python -m pytest -q tests/unit/data_lifecycle/test_failed_backup_creation.py tests/integration/data_lifecycle/test_backup_restore.py tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py -k 'not process_kill_boundaries and not after_begin_create_crash'
```

Result:

```text
25 passed, 5 deselected, 1 warning in 3.29s
```

The five deselections are the explicitly excluded synthetic external-process cases under the task's no-external-application-process restriction. `tests/unit/data_lifecycle/test_backup_key_roots.py` does not exist, so it was not selected. The sole warning in all pytest runs is the inherited LangChain `allowed_objects` pending-deprecation warning.

## Self-review

- Confirmed `FailedBackupCreation` is present in `backup.py`'s `__all__`.
- Confirmed failed creation rows never enter `_backups`, so `require_backup`, verification, and restore continue to accept only complete exact `ManagedBackup` records.
- Confirmed success still assigns both `ManagedBackup.created_at` and `completed_at` at completion, retaining prior in-memory semantics; only failed creation uses its separately captured initial time.
- Confirmed restore-run ownership checks for completed records are unchanged.
- Confirmed no detached task, exception string, path, reason, or secret is added to exception notes.
- Confirmed `git diff --check` and Ruff are clean for the owned source/test files.
- No concerns found within Task 2 scope.
