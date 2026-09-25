## Task 3: Indexed page storage support

**Files:** create apps/core/migrations/versions/0018_owner_backup_page_index.py and tests/integration/storage/test_owner_backup_page_index.py. Modify apps/core/pyproject.toml, Makefile, tests/unit/test_package_smoke.py, tests/integration/storage/test_migrations.py. Mechanical current-head alignment also owns tests/integration/deploy/test_core_macos_lifecycle.py (targeted graph test only), tests/security/test_identity_negative_reachability.py, tests/security/test_scenario_guard.py, tests/integration/storage/test_durable_face_liveness.py, test_owner_action_sessions.py and test_enrolled_face_templates.py. Historical tests for0017 may be pinned to0017 if necessary, but do not change0017 source.
**Interfaces:** revision0018_owner_backup_page_index, down_revision0017_failed_backup_creation; index managed_backups_household_created_id on household_id,created_at DESC,backup_id DESC.
- [ ] Write failing synthetic SQLCipher upgrade/index/EXPLAIN and downgrade/re-upgrade tests retaining existing rows/schema/FKs, including incompletefailed. Verify both first and cursor queries SEARCH compositeindex without tempB-tree; current head and wheel inventory includes0018.
```python
assert "managed_backups_household_created_id" in " ".join(row[3] for row in plan)
assert not any("TEMP B-TREE" in row[3] for row in plan)
```
- [ ] Run focused test; record RED. Implement narrow index migration only:
```python
def upgrade() -> None:
    op.execute("CREATE INDEX managed_backups_household_created_id ON managed_backups (household_id, created_at DESC, backup_id DESC)")
def downgrade() -> None:
    op.drop_index("managed_backups_household_created_id", table_name="managed_backups")
```
- [ ] Update explicit wheel force-include and Makefile inventory/head; preserve historical chain assertions and0017 checks. Update current-head fixtures mechanically, not historical tests. No actual wheel build/install.
- [ ] Run new test, package smoke and migrations excluding test names containing fork/process-crash after inspecting collection; do not run prohibited subprocess cases. Run Ruff/format. Record .superpowers/sdd/backup-view-task-3-report.md with full selection/RED/GREEN; no commit.

