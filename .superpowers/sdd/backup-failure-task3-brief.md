## Global Constraints

- Offline synthetic data only; no installs, network, listeners, hardware, real keys/databases, external application processes, git writes or deployment.
- Preserve all 164 baseline dirty paths; only the authorized SQL adapter and migration-test overlaps may change from their captured snapshots.
- Strict worker result validation is unchanged. Complete ManagedBackup fields remain non-nullable. No fabricated archive metadata.
- No owner API/DTO/browser changes, retention policy changes, restore timestamp changes, automatic old-row repairs or archive deletion.
- Preserve failed-creation rejection, exact restore-run ownership and the conservative privacy-deletion gate for unknown content.
- Use apply_patch for edits. User-authorized independent file owners may execute in parallel. Do not commit.

## Task 3: SQL catalog and privacy-deletion integration

**Files:** Modify `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py`; create `tests/integration/data_lifecycle/test_backup_failure_persistence.py`.

**Interfaces:** Consume Task 1 revision and Task 2 `FailedBackupCreation`. Add a private row-list parser that returns this type only for exact failed/no-manifest metadata, validating all relevant NULL/state/time fields. Existing `_managed_backup_from_row` remains complete-only. List type is the union; require_backup rejects failed incomplete entries before parsing. Do not alter complete record authority behavior.

- [ ] Create tests against actual SQLCipher Alembic head, not the misleading plaintext `migrated_sqlcipher_engine` helper. RED cases: initial failure, completed failure, matching restore failure. Include transaction persistence readback and real BackupService snapshot failure identity.
- [ ] Observe RED. Fix `mark_failed` callback to explicitly return None after exec_driver_sql in both branches; preserve where clauses. Make failure updates idempotent enough to preserve completion time via COALESCE. Keep strict UOW validation intact.
- [ ] Wire truthful list parsing/rejection. Extend privacy-deletion unknown-content gating to failed incomplete rows so a possible written-but-unindexed archive cannot be skipped. Do not change deletion of known indexed archives.
- [ ] Cover stale restore ID no-mutation, unknown-ID no-op, failed replay/late completion rejection, unavailable verify/restore, list alongside completed rows, repeated failure timestamp, malformed row rejection and conservative deletion blocking.
- [ ] Run `.venv/bin/python -m pytest -q tests/integration/data_lifecycle/test_backup_failure_persistence.py tests/integration/data_lifecycle/test_backup_restore.py tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py` and record full evidence in `.superpowers/sdd/backup-failure-task3-report.md`.
