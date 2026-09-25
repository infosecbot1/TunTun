## Global Constraints

- Offline synthetic data only; no installs, network, listeners, hardware, real keys/databases, external application processes, git writes or deployment.
- Preserve all 164 baseline dirty paths; only the named SQL adapter, migration-test and Task4 packaging/head-fixture overlaps may change from their captured snapshots.
- Strict worker result validation is unchanged. Complete ManagedBackup fields remain non-nullable. No fabricated archive metadata.
- No owner API/DTO/browser changes, retention policy changes, restore timestamp changes, automatic old-row repairs or archive deletion.
- Preserve failed-creation rejection, exact restore-run ownership and the conservative privacy-deletion gate for unknown content.
- Use apply_patch for edits. User-authorized independent file owners may execute in parallel. Do not commit.

## Task 4: Packaged migration inventory and frozen-head fixtures

**Files:** `Makefile`, `apps/core/pyproject.toml`, `tests/unit/test_package_smoke.py`, `tests/security/test_scenario_guard.py`, `tests/security/test_identity_negative_reachability.py`, `tests/integration/storage/test_durable_face_liveness.py`, `tests/integration/storage/test_owner_action_sessions.py`, `tests/integration/storage/test_enrolled_face_templates.py`, `tests/integration/deploy/test_core_macos_lifecycle.py`, `tests/integration/storage/test_child_trial_consent.py`.

**Interfaces:** migration file `0017_failed_backup_creation.py`, head `0017_failed_backup_creation`. Exact prior copies for every file are under `.superpowers/sdd/backup-failure-before/` preserving relative paths. Do not change tests/identity_support.py: its partial identity-only migration fixture intentionally has no backup table.

- [ ] Add new-file and0017 head expectations to the pure package smoke test; run `.venv/bin/python -m pytest -q tests/unit/test_package_smoke.py` to observe missing Makefile/file-inventory RED before editing build metadata.
- [ ] Add the exact force-include pair below, preserve all prior migration assets, and add0017 file-existence/head assertions to Makefile smoke code without running any build/install recipe:

```toml
"migrations/versions/0017_failed_backup_creation.py" = "tuntun_core/_migration_assets/migrations/versions/0017_failed_backup_creation.py"
```

- [ ] Update corresponding security smoke textual expectations. Run only read-only in-process coverage, not the security test that executes the Makefile recipe in subprocesses. Update true current-head assertions in the named runtime/deploy tests. Pin historical0016-specific upgrade/downgrade/schema-version tests in test_child_trial_consent.py to explicit0016; retain their precise schema-version increments and expected historical head.
- [ ] Run pure package smoke, one storage-graph deploy node, head-migrated identity negative node and affected encrypted storage modules including child-trial tests. Report exact commands, RED/GREEN and no actual wheel-build/installation claim in `.superpowers/sdd/backup-failure-task4-report.md`.
