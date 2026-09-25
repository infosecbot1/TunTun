## Global Constraints

- Offline synthetic data only; no installs, network, listeners, hardware, real keys/databases, external application processes, git writes or deployment.
- Preserve all 164 baseline dirty paths; only the authorized SQL adapter and migration-test overlaps may change from their captured snapshots.
- Strict worker result validation is unchanged. Complete ManagedBackup fields remain non-nullable. No fabricated archive metadata.
- No owner API/DTO/browser changes, retention policy changes, restore timestamp changes, automatic old-row repairs or archive deletion.
- Preserve failed-creation rejection, exact restore-run ownership and the conservative privacy-deletion gate for unknown content.
- Use apply_patch for edits. User-authorized independent file owners may execute in parallel. Do not commit.

## Task 2: Failed-attempt domain and service errors

**Files:** Modify `apps/core/src/tuntun_core/services/data_lifecycle/backup.py`; create `tests/unit/data_lifecycle/test_failed_backup_creation.py`.

**Interfaces:** Add exported frozen/slotted dataclass `FailedBackupCreation` with `backup_id: UUID`, `path: Path`, `created_at: datetime`, `completed_at: datetime`; defaults `state: Literal['failed']='failed'`, `integrity_state: Literal['failed']='failed'`; explicit None-only defaults for `confirmation_label`, `manifest`, `manifest_sha256`, `verified_at`, `restore_run_id`, `restored_at`. Change catalog/service list return type to `tuple[ManagedBackup | FailedBackupCreation, ...]`. Keep begin_create, complete_create, require_backup and verification/restore return types unchanged.

- [ ] Test begin → failure yields one truthful failed entry with initial/terminal times; require/replay/late completion reject it, and successful/complete-failed entries retain old behavior. Use an in-memory pending-command/time mapping separate from complete records, plus failed-attempt mapping; no fabricated complete archive.
- [ ] Test create and restore keep the exact original Exception object when failure persistence raises another ordinary Exception. Existing real service test helpers may provide synthetic auth, keys and archive boundaries.
- [ ] Run `.venv/bin/python -m pytest -q tests/unit/data_lifecycle/test_failed_backup_creation.py` and capture RED before changes.
- [ ] Implement the record and catalog parity. At both current except BaseException sites, preserve ordinary persistence failure via this local pattern, without new detached tasks:

```python
try:
    await self._catalog.mark_failed(command.backup_id, type(error).__name__)
except Exception:
    error.add_note('backup failure state persistence failed')
raise
```

The restore call keeps its existing `restore_id=command.idempotency_key`. A fresh BaseException from recording still propagates. Do not include exception strings, paths or secrets in notes.

- [ ] Run new tests and existing `tests/integration/data_lifecycle/test_backup_restore.py`, `test_delete_backup_no_resurrection.py`, and `tests/unit/data_lifecycle/test_backup_key_roots.py` if that exact file exists; report exact selected files and outcomes.
- [ ] Record RED/GREEN and self-review in `.superpowers/sdd/backup-failure-task2-report.md`.
