# Task 1 report: narrow failed-creation schema migration

## Scope and files

- Created `apps/core/migrations/versions/0017_failed_backup_creation.py`.
- Created `tests/integration/storage/test_failed_backup_creation_migration.py`.
- Updated only actual-head expectations in `tests/integration/storage/test_migrations.py`.
- Compared `tests/integration/storage/test_migrations.py` with
  `.superpowers/sdd/backup-failure-migrations-tests-before.py`; the delta is limited to the
  `0017_failed_backup_creation` head/lineage expectations. Historical `0016` lineage coverage
  remains present.

## TDD evidence

### RED

Command:

```text
.venv/bin/python -m pytest -q tests/integration/storage/test_failed_backup_creation_migration.py
```

Result before creating the migration:

```text
16 failed, 1 warning in 2.59s
```

All failures were the expected missing-feature failure: Alembic could not locate revision
`0017_failed_backup_creation`. Before reaching that missing revision, the preservation test
successfully demonstrated that the `0016` CHECK raises `sqlcipher3.IntegrityError` when a
synthetic creating backup is changed to the intended metadata-free failed state.

### GREEN

Fresh focused command after implementation:

```text
.venv/bin/python -m pytest -q tests/integration/storage/test_failed_backup_creation_migration.py
```

Result:

```text
16 passed, 1 warning in 4.31s
```

Fresh existing migration-suite command:

```text
.venv/bin/python -m pytest -q tests/integration/storage/test_migrations.py
```

Result:

```text
98 passed, 1 warning in 15.09s
```

No external-process cases were identified in this migration test file, so no test exclusion was
needed.

Static verification:

```text
.venv/bin/python -m ruff check apps/core/migrations/versions/0017_failed_backup_creation.py tests/integration/storage/test_failed_backup_creation_migration.py tests/integration/storage/test_migrations.py
.venv/bin/python -m py_compile apps/core/migrations/versions/0017_failed_backup_creation.py tests/integration/storage/test_failed_backup_creation_migration.py
```

Result: `All checks passed!`; both files compiled successfully.

## Coverage and self-review

- Uses real encrypted SQLCipher databases with synthetic 32-byte keys and the existing qualified
  `open_sqlcipher`/Alembic configuration path.
- Confirms the old CHECK rejects creating-to-failed before upgrade.
- Adds exactly the requested failed-creation alternative while preserving both existing
  creating/complete alternatives.
- Preserves completed parent rows, child profile-index rows, and managed-backup index definitions.
- Rejects partial archive metadata, missing completion, non-failed integrity state, confirmation,
  verification, content-index, and restore claims.
- Downgrade succeeds without new-state rows and restores the old CHECK.
- Downgrade rejects `state='failed' AND manifest_json IS NULL` before mutation and leaves schema,
  revision, indexes, and data unchanged.
- Validates expected schema shape and rewrite rowcount/readback; always disables
  `writable_schema`; checks SQLite integrity and foreign keys.
- Synthetic integrity-check and real orphaned-FK failures prove schema/revision rollback.
- `git diff --check` passed for the owned files.

## Concerns

- Both pytest selections emit one pre-existing `LangChainPendingDeprecationWarning` from
  `langgraph.checkpoint`; it is unrelated to this migration.
- Packaged migration inventory and other frozen head fixtures are outside Task 1 ownership and
  are being handled by the root integration task.
- No implementation concern remains in the Task 1 file scope.
