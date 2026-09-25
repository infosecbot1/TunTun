## Global Constraints

- Offline synthetic data only; no installs, network, listeners, hardware, real keys/databases, external application processes, git writes or deployment.
- Preserve all 164 baseline dirty paths; only the authorized SQL adapter and migration-test overlaps may change from their captured snapshots.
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

- [ ] Add actual SQLCipher tests using existing qualified connection helpers and synthetic keys. Before implementation, demonstrate that updating a creating row to failed violates the CHECK. Assert existing completed parent/child rows and both indexes survive upgrade; illegal partial metadata, missing completion, verification or restore claims remain rejected. Exercise downgrade with/without new-state rows, rollback and integrity.
- [ ] Run `.venv/bin/python -m pytest -q tests/integration/storage/test_failed_backup_creation_migration.py` and record expected RED.
- [ ] Implement exact schema-fragment replacement patterned on 0016, checking shape/readback/rowcount, always restoring writable_schema and checking integrity and FKs. Downgrade first rejects `state='failed' AND manifest_json IS NULL` with no mutation.
- [ ] Run new tests plus `.venv/bin/python -m pytest -q tests/integration/storage/test_migrations.py` excluding any explicitly identified external-process cases. Update only actual head assertions, never historical revision tests.
- [ ] Record commands, RED/GREEN, files and concerns in `.superpowers/sdd/backup-failure-task1-report.md` for review.
