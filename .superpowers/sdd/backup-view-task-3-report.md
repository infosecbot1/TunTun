# Task 3 report: indexed owner backup pages

## Scope completed

- Added revision `0018_owner_backup_page_index`, directly after
  `0017_failed_backup_creation`.
- The migration only creates/drops
  `managed_backups_household_created_id` on
  `(household_id, created_at DESC, backup_id DESC)`; revision `0017` was not
  changed.
- Added private synthetic SQLCipher coverage for upgrade, downgrade, re-upgrade,
  existing rows, the incomplete-failed row shape, table schemas, child foreign
  keys, integrity checks, and both first/cursor page query plans. The cursor
  query uses the exact row-value predicate
  `(created_at, backup_id) < (?, ?)` with household scoping and matching DESC
  order.
- Added the revision to the explicit wheel force-include inventory and the
  Makefile installed-wheel inventory/head check. No wheel was built or
  installed.
- Mechanically advanced current-head assertions to `0018` in the owned
  migration/package tests and the specifically assigned overlaps:
  `test_core_macos_lifecycle.py`, `test_identity_negative_reachability.py`,
  `test_durable_face_liveness.py`, `test_owner_action_sessions.py`,
  `test_enrolled_face_templates.py`, and the scenario-guard migration
  inventory. Existing unrelated dirty content in those files was preserved.
- Kept `test_failed_backup_creation_migration.py` explicitly pinned to `0017`;
  it already targeted `NEW_REVISION` rather than `head`, so no edit was needed.

## TDD evidence

### RED: migration behavior

Command:

```text
.venv/bin/pytest -q tests/integration/storage/test_owner_backup_page_index.py
```

Observed before adding revision `0018`:

```text
FF                                                                       [100%]
FAILED ...test_upgrade_adds_composite_index_without_changing_rows_schema_or_foreign_keys
FAILED ...test_downgrade_and_reupgrade_only_remove_and_restore_page_index
alembic.util.exc.CommandError: Can't locate revision identified by '0018_owner_backup_page_index'
2 failed, 1 warning in 1.02s
```

### RED: packaging inventory

Command:

```text
.venv/bin/pytest -q tests/unit/test_package_smoke.py::test_core_wheel_smoke_assertions_track_packaged_migration_head
```

Observed after the test required `0018`, before updating packaging:

```text
F                                                                        [100%]
KeyError: 'migrations/versions/0018_owner_backup_page_index.py'
1 failed, 1 warning in 0.22s
```

### GREEN: focused migration

Command:

```text
.venv/bin/pytest -q tests/integration/storage/test_owner_backup_page_index.py
```

Output:

```text
..                                                                       [100%]
2 passed, 1 warning in 0.53s
```

### GREEN: migration selection inspection and suite

Collection command:

```text
.venv/bin/pytest --collect-only -q tests/integration/storage/test_migrations.py > /tmp/backup-view-task3-migrations-collection.txt
rg -ni "fork|process.crash|process_crash|crash.process" /tmp/backup-view-task3-migrations-collection.txt
```

Output: `98 tests collected`; the prohibited-name search returned no matches.
The unrelated data-lifecycle deletion/crash suite was not selected.

Test command:

```text
.venv/bin/pytest -q tests/integration/storage/test_migrations.py
```

Output:

```text
98 passed, 1 warning in 12.99s
```

### GREEN: package/current-head overlaps

Command:

```text
.venv/bin/pytest -q \
  tests/unit/test_package_smoke.py \
  tests/security/test_scenario_guard.py::test_core_wheel_smoke_uses_private_cache_and_highest_current_ranges \
  tests/integration/deploy/test_core_macos_lifecycle.py::test_storage_migration_graph_accepts_packaged_current_authoritative_head \
  tests/security/test_identity_negative_reachability.py::test_head_migrated_sqlcipher_schema_excludes_unknown_candidates \
  tests/integration/storage/test_durable_face_liveness.py::test_storage_and_public_audit_retain_no_observations_or_raw_binding \
  tests/integration/storage/test_owner_action_sessions.py::test_downgrade_refuses_admin_backed_proposals \
  tests/integration/storage/test_enrolled_face_templates.py::test_reader_scope_filters_and_operations_do_not_write
```

Output:

```text
13 passed, 1 warning in 3.26s
```

The scenario-guard case uses its existing fake `uv` executable; it does not
perform a real build, install, or download. The full deploy module was not run.

### GREEN: historical `0017` and new `0018` contracts

Command:

```text
.venv/bin/pytest -q tests/integration/storage/test_owner_backup_page_index.py tests/integration/storage/test_failed_backup_creation_migration.py
```

Output:

```text
18 passed, 1 warning in 3.03s
```

### Static checks

Commands:

```text
.venv/bin/ruff check <all Task 3 Python files and assigned overlap files>
.venv/bin/ruff format --check <all Task 3 Python files and assigned overlap files>
git diff --check -- <all Task 3 files and assigned overlap files>
```

Observed: Ruff check passed. Ruff format initially identified only the new index
test, which was formatted; the subsequent focused Ruff check/format check passed
(`All checks passed!`, `2 files already formatted`).

The single warning in pytest runs is the inherited
`LangChainPendingDeprecationWarning` from `langgraph.checkpoint.base`.

### Final combined verification

The final combined selection contained the new `0018` tests, historical `0017`
tests, all 98 inspected migration tests, package smoke, and each assigned
current-head overlap listed above, followed by the scoped Ruff check, Ruff
format check, and `git diff --check`.

```text
129 passed, 1 warning in 21.28s
All checks passed!
10 files already formatted
```

`git diff --check` exited successfully with no output.

## Self-review

- The migration is intentionally narrow: no table rewrite, data mutation, new
  constraint, or change to revision `0017`.
- The exact index SQL and both query plans are asserted; each plan names the
  composite index and contains no `TEMP B-TREE`.
- Round-trip coverage proves the index alone disappears/reappears while rows,
  table SQL, child foreign keys, and the incomplete-failed row survive.
- Wheel inventory, Makefile inventory, migration graph, installed head, and all
  specifically assigned current-head fixtures agree on `0018`.
- No commit or staging was performed. No live listener/app subprocess, real
  system access, real wheel build/install, download, or synthetic fork-crash
  test was run.

## Concerns

None specific to this slice. The pytest warning is inherited and unchanged.

## Independent review follow-up

The query-plan helper now requires `SEARCH managed_backups USING INDEX` and the
exact `managed_backups_household_created_id` name in the same plan row. This
prevents `SCAN ... USING INDEX` from satisfying the assertion. Both first-page
and cursor-page calls use the strengthened helper.

Actual private synthetic SQLCipher plans:

```text
first: [(5, 0, 62, 'SEARCH managed_backups USING INDEX managed_backups_household_created_id (household_id=?)')]
cursor: [(5, 0, 50, 'SEARCH managed_backups USING INDEX managed_backups_household_created_id (household_id=? AND (created_at,backup_id)<(?,?))')]
```

Focused verification command:

```text
.venv/bin/pytest -q tests/integration/storage/test_owner_backup_page_index.py
.venv/bin/ruff check tests/integration/storage/test_owner_backup_page_index.py
.venv/bin/ruff format --check tests/integration/storage/test_owner_backup_page_index.py
```

Output:

```text
2 passed, 1 warning in 0.56s
All checks passed!
1 file already formatted
```
