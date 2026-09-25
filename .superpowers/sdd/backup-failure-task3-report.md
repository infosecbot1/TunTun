# Task 3: SQL catalog and privacy-deletion integration

Implemented only the authorized SQL adapter and new integration test file. The existing SQL adapter snapshot `.superpowers/sdd/backup-failure-sql-before.py` was read and its final diff inspected; existing dirty work is preserved. No git writes, installs, network, listeners, real databases/keys, hardware or external application processes were used.

## Changes

- `mark_failed` now runs a synchronous callback that explicitly returns `None` after either SQL statement. WHERE predicates and pre-existing `COALESCE(completed_at, ?)` are preserved. Worker boundary validation is unchanged.
- List parsing recognizes only exact failed/no-manifest attempts, validating state, integrity, required timestamps and all absent archive/verification/restore/content-index fields. It returns `FailedBackupCreation`; complete records retain their existing parser and authority behavior.
- `require_backup` rejects failed incomplete attempts before complete-record parsing. Existing replay/late-completion and verify/restore rejections remain in force.
- Unknown-content privacy gating now includes failed incomplete attempts. Only actual creating rows retain the narrowly validated current-post-deletion recovery exception. Failed rows never inherit that exception. No unknown archive file is deleted, no metadata is invented, and indexed archive behavior is unchanged.
- The new test fixture migrates private synthetic SQLCipher to real Alembic head. Each test owns one shared async factory, awaits `aclose()` before engine disposal, and reads persisted rows through independent connections.

## RED evidence

1. Before production edits, `.venv/bin/python -m pytest -q tests/integration/data_lifecycle/test_backup_failure_persistence.py`: **3 failed**. Initial failure hit SQLCipher manifest CHECK; complete and matching restore failures hit `_RejectedDeferredResult: unit-of-work operations must return a synchronous data value`. These were actual adapter failures, not mocks or plaintext fixture behavior.
2. After the callback repair, `-k 'not initial'`: **2 passed, 1 deselected** against then-current schema.
3. After dependent domain/migration code became available, expanded suite: list and real-service list failed with `ValueError: managed backup row corrupt`. The privacy test initially had an unrelated synthetic timezone setup error; corrected to the schema's Asia/Singapore value before assessing RED.
4. Corrected privacy test `-k unknown_archive`: **1 failed, 18 deselected**, specifically DID NOT RAISE after failure transition, while the pre-failure creating row blocked deletion.
5. Root review identified the current-post-deletion recovery exception. Added a real synthetic matching pending deletion receipt and derived backup/proposal IDs: creating row correctly allowed recovery, but failed incomplete row incorrectly skipped gating. `-k unknown_archive`: **1 failed, 1 passed, 19 deselected**, specifically DID NOT RAISE for the failed post-deletion attempt. Added explicit creating-only exception guard.

## GREEN evidence

Command:

```text
.venv/bin/python -m pytest -q tests/integration/data_lifecycle/test_backup_failure_persistence.py tests/integration/data_lifecycle/test_backup_restore.py tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py -k 'not process_kill_boundaries and not after_begin_create_crash'
```

Result: **42 passed, 5 deselected, 1 warning** (final rerun: 6.77s). The five omitted tests explicitly fork crash-injection subprocesses; omitted at root's direction to maintain this task's process restrictions. The sole warning is the pre-existing LangChainPendingDeprecationWarning concerning future `allowed_objects` defaults.

New tests cover initial, complete and owned restore failure persistence; stale restore ID and unknown-ID no-ops; repeated terminal timestamp preservation; bounded error category; list alongside complete records; original snapshot exception identity through real BackupService; absent verify/restore authority; failed replay/late completion; thirteen malformed row variants; and conservative deletion for ordinary and matching post-deletion attempts. There are 21 new cases.

Both authorized Python files pass `ruff check` and `ruff format --check`.

## Self-review

The final adapter diff against the captured snapshot contains only the new imported type/parser, failure callback, list union/parser dispatch, require rejection, and unknown-content gate. SQL predicates and completion timestamp preservation are unchanged. Completed failed archives retain complete metadata and require behavior. Strict worker validation and all domain/migration ownership files are untouched. The test fixture exercises actual encrypted persistence and safely closes its factory. No owner HTTP/DTO/browser, retention or restore timestamp behavior changed. Domain/service exception-note policy and schema downgrade/integrity tests remain with their owning agents and root's integrated verification.
