# Backup Failure Persistence Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Use test-first implementation and independent task review.

**Goal:** Record failed backup attempts truthfully without weakening worker, restore or deletion boundaries.

**Architecture:** A narrow new schema revision permits incomplete failed rows. A distinct domain record keeps complete archive metadata non-nullable. SQL callbacks return data only and service failures retain their original cause.

**Tech Stack:** Python, Alembic, SQLCipher, existing pytest/Ruff/mypy environment.

## Global Constraints

- Offline synthetic data only; no installs, network, listeners, hardware, real keys/databases, external application processes, git writes or deployment.
- Preserve all 164 baseline dirty paths; only the named SQL adapter, migration-test and Task4 packaging/head-fixture overlaps may change from their captured snapshots.
- Strict worker result validation is unchanged. Complete ManagedBackup fields remain non-nullable. No fabricated archive metadata.
- No owner API/DTO/browser changes, retention policy changes, restore timestamp changes, automatic old-row repairs or archive deletion.
- Preserve failed-creation rejection, exact restore-run ownership and the conservative privacy-deletion gate for unknown content.
- Use apply_patch for edits. User-authorized independent file owners may execute in parallel. Do not commit.

## Task 1: Narrow failed-creation schema migration

**Files:** Create `apps/core/migrations/versions/0017_failed_backup_creation.py` and `tests/integration/storage/test_failed_backup_creation_migration.py`. Modify only head-expectation assertions in existing `tests/integration/storage/test_migrations.py` if required.

**Interfaces:** revision `0017_failed_backup_creation`, down_revision `0016_private_beta_child_trial_consent`. Preserve old complete/creating alternatives and add this exact additional alternative:

```sql
(state='failed' AND integrity_state='failed' AND manifest_json IS NULL
 AND manifest_sha256 IS NULL AND archive_id IS NULL AND completed_at IS NOT NULL
 AND confirmation_label IS NULL AND verified_at IS NULL AND content_indexed_at IS NULL
 AND restore_run_id IS NULL AND restore_started_at IS NULL AND restored_at IS NULL)
```

- [x] Add actual SQLCipher tests using existing qualified connection helpers and synthetic keys. Before implementation, demonstrate that updating a creating row to failed violates the CHECK. Assert existing completed parent/child rows and both indexes survive upgrade; illegal partial metadata, missing completion, verification or restore claims remain rejected. Exercise downgrade with/without new-state rows, rollback and integrity.
- [x] Run `.venv/bin/python -m pytest -q tests/integration/storage/test_failed_backup_creation_migration.py` and record expected RED.
- [x] Implement exact schema-fragment replacement patterned on 0016, checking shape/readback/rowcount, always restoring writable_schema and checking integrity and FKs. Downgrade first rejects `state='failed' AND manifest_json IS NULL` with no mutation.
- [x] Run new tests plus `.venv/bin/python -m pytest -q tests/integration/storage/test_migrations.py` excluding any explicitly identified external-process cases. Update only actual head assertions, never historical revision tests.
- [x] Record commands, RED/GREEN, files and concerns in `.superpowers/sdd/backup-failure-task1-report.md` for review.

## Task 2: Failed-attempt domain and service errors

**Files:** Modify `apps/core/src/tuntun_core/services/data_lifecycle/backup.py`; create `tests/unit/data_lifecycle/test_failed_backup_creation.py`.

**Interfaces:** Add exported frozen/slotted dataclass `FailedBackupCreation` with `backup_id: UUID`, `path: Path`, `created_at: datetime`, `completed_at: datetime`; defaults `state: Literal['failed']='failed'`, `integrity_state: Literal['failed']='failed'`; explicit None-only defaults for `confirmation_label`, `manifest`, `manifest_sha256`, `verified_at`, `restore_run_id`, `restored_at`. Change catalog/service list return type to `tuple[ManagedBackup | FailedBackupCreation, ...]`. Keep begin_create, complete_create, require_backup and verification/restore return types unchanged.

- [x] Test begin → failure yields one truthful failed entry with initial/terminal times; require/replay/late completion reject it, and successful/complete-failed entries retain old behavior. Use an in-memory pending-command/time mapping separate from complete records, plus failed-attempt mapping; no fabricated complete archive.
- [x] Test create and restore keep the exact original Exception object when failure persistence raises another ordinary Exception. Existing real service test helpers may provide synthetic auth, keys and archive boundaries.
- [x] Run `.venv/bin/python -m pytest -q tests/unit/data_lifecycle/test_failed_backup_creation.py` and capture RED before changes.
- [x] Implement the record and catalog parity. At both current except BaseException sites, preserve ordinary persistence failure via this local pattern, without new detached tasks:

```python
try:
    await self._catalog.mark_failed(command.backup_id, type(error).__name__)
except Exception:
    error.add_note('backup failure state persistence failed')
raise
```

The restore call keeps its existing `restore_id=command.idempotency_key`. A fresh BaseException from recording still propagates. Do not include exception strings, paths or secrets in notes.

- [x] Run new tests and existing `tests/integration/data_lifecycle/test_backup_restore.py`, `test_delete_backup_no_resurrection.py`, and `tests/unit/data_lifecycle/test_backup_key_roots.py` if that exact file exists; report exact selected files and outcomes.
- [x] Record RED/GREEN and self-review in `.superpowers/sdd/backup-failure-task2-report.md`.

## Task 3: SQL catalog and privacy-deletion integration

**Files:** Modify `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py`; create `tests/integration/data_lifecycle/test_backup_failure_persistence.py`.

**Interfaces:** Consume Task 1 revision and Task 2 `FailedBackupCreation`. Add a private row-list parser that returns this type only for exact failed/no-manifest metadata, validating all relevant NULL/state/time fields. Existing `_managed_backup_from_row` remains complete-only. List type is the union; require_backup rejects failed incomplete entries before parsing. Do not alter complete record authority behavior.

- [x] Create tests against actual SQLCipher Alembic head, not the misleading plaintext `migrated_sqlcipher_engine` helper. RED cases: initial failure, completed failure, matching restore failure. Include transaction persistence readback and real BackupService snapshot failure identity.
- [x] Observe RED. Fix `mark_failed` callback to explicitly return None after exec_driver_sql in both branches; preserve where clauses. Make failure updates idempotent enough to preserve completion time via COALESCE. Keep strict UOW validation intact.
- [x] Wire truthful list parsing/rejection. Extend privacy-deletion unknown-content gating to failed incomplete rows so a possible written-but-unindexed archive cannot be skipped. Do not change deletion of known indexed archives.
- [x] Cover stale restore ID no-mutation, unknown-ID no-op, failed replay/late completion rejection, unavailable verify/restore, list alongside completed rows, repeated failure timestamp, malformed row rejection and conservative deletion blocking.
- [x] Run `.venv/bin/python -m pytest -q tests/integration/data_lifecycle/test_backup_failure_persistence.py tests/integration/data_lifecycle/test_backup_restore.py tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py` and record full evidence in `.superpowers/sdd/backup-failure-task3-report.md`.

## Task 4: Packaged migration inventory and frozen-head fixtures

**Files:** `Makefile`, `apps/core/pyproject.toml`, `tests/unit/test_package_smoke.py`, `tests/security/test_scenario_guard.py`, `tests/security/test_identity_negative_reachability.py`, `tests/integration/storage/test_durable_face_liveness.py`, `tests/integration/storage/test_owner_action_sessions.py`, `tests/integration/storage/test_enrolled_face_templates.py`, `tests/integration/deploy/test_core_macos_lifecycle.py`, `tests/integration/storage/test_child_trial_consent.py`.

**Interfaces:** migration file `0017_failed_backup_creation.py`, head `0017_failed_backup_creation`. Exact prior copies for every file are under `.superpowers/sdd/backup-failure-before/` preserving relative paths. Do not change tests/identity_support.py: its partial identity-only migration fixture intentionally has no backup table.

- [x] Add new-file and0017 head expectations to the pure package smoke test; run `.venv/bin/python -m pytest -q tests/unit/test_package_smoke.py` to observe missing Makefile/file-inventory RED before editing build metadata.
- [x] Add the exact force-include pair below, preserve all prior migration assets, and add0017 file-existence/head assertions to Makefile smoke code without running any build/install recipe:

```toml
"migrations/versions/0017_failed_backup_creation.py" = "tuntun_core/_migration_assets/migrations/versions/0017_failed_backup_creation.py"
```

- [x] Update corresponding security smoke textual expectations. Run only read-only in-process coverage, not the security test that executes the Makefile recipe in subprocesses. Update true current-head assertions in the named runtime/deploy tests. Pin historical0016-specific upgrade/downgrade/schema-version tests in test_child_trial_consent.py to explicit0016; retain their precise schema-version increments and expected historical head.
- [x] Run pure package smoke, one storage-graph deploy node, head-migrated identity negative node and affected encrypted storage modules including child-trial tests. Report exact commands, RED/GREEN and no actual wheel-build/installation claim in `.superpowers/sdd/backup-failure-task4-report.md`.

## Integration and handoff

- [x] Root runs combined new and adjacent migration/backup/deletion/worker suites; every selected test must be offline and synthetic.
- [x] Run Ruff check/format, strict mypy `--follow-imports=silent` on changed production/migration modules, and diff whitespace checks. Preserve unrelated baseline bytes and unchanged HEAD/index.
- [x] Produce exact-baseline per-task diff files and fresh independent reviews; resolve findings with focused tests, then final integrated review.
- [x] Update checkpoint/progress/handoff with exact evidence and remaining owner-source, physical and full-project limitations. Do not declare full goal complete.
