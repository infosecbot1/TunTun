## Task 6: Production read composition and integrated acceptance

**Files:** modify apps/core/src/tuntun_core/bootstrap/owner_read_views.py, tests/unit/api/test_owner_read_composition.py, tests/integration/storage/test_owner_read_runtime.py. Create tests/integration/storage/test_owner_backup_read_runtime.py if needed for concrete installed-authority fixture. Documentation/checkpoints by parent.
**Consumes:** SqlOwnerBackupReader.backups(context,filters); exactsame productionauth/factory/keybundle/clock as metadata. Reuse the existing test_owner_mutation_runtime_exposes_real_reads_and_http_routes fixture in test_owner_read_runtime.py for actual ASGI/DPoP integration rather than copying its large setup; add stored creating/failed rows and cursor traversal through the real production reader. No network listener.
- [ ] Write RED composition/runtime tests proving constructor receives same instances; backups boundtonotunavailable, currentauthoritycall withinrealSQLUoW, fullfailed/creatinglistvisible, stalecredentials/session denied, rollback/noarchivecalls. Change existing remaining-source assertions from15to14 only after binding works. FakeAPI/readsignatures must use BackupFilter.
```python
backups = SqlOwnerBackupReader(household_id=household_id, async_uow_factory=async_uow_factory, clock=clock, keys=keys, authority=service)
# OwnerReadPorts(..., backup_list_reader=backups.backups, ...)
```
- [ ] RecordRED; implement only binding. Run composition/runtime/reader/token/route/DTO tests, existingmetadata/profile/passkeytests and installedofflinePTTregression. Verify migration/package inventory and contract generation are current, with targetedJSintegrationtoo. Parent runs final independent consolidated suites (no duplicatecounts) and hashguard.
- [ ] Record .superpowers/sdd/backup-view-task-6-report.md; no commit. Independenttaskreview followedbyfinalwhole-slicereview; acceptedonlywithallfindingsresolved.

## Controller checklist

- [x] Explore context, choose small correction and source-only NULL enforcement; user approval pauses waived by explicit small-design authority.
- [x] Verify existing isolation and171-file baseline/copies; no new worktree.
- [x] Reuse matching retaineddependencieswithoutdownload/install; baselineTS+123JS+38Pythonpass.
- [x] Spec/plan self-review: all6taskscoverrequirements; exact interfaces match; codeexamplesnotpermissiontoexpand scope. Fullspec replacesolder audit suggestions.
- [x] Task1 independent review and ledger (v2 Approved; root compatibility in BatchA).
- [ ] Task2 independent review and ledger.
- [ ] Task3 independent review and ledger.
- [ ] Task4 independent review and ledger.
- [ ] Task5 independent review and ledger.
- [ ] Task6 independent review and ledger.
- [ ] Root final tests/statics/generateddrift; frozenhashes and171baseline audit.
- [ ] Final integrationreview/checkpoint andhandoff; fullPhase1 remainsactive, realplayETAunverified.
