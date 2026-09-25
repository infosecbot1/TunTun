## Task 2: Summary and paginated API contract

**Files:** modify apps/core/src/tuntun_core/api/lifecycle_dtos.py, owner_reads.py, route_contract.py, routes/owner_reads.py; tests/contract/test_owner_api_contract.py, test_owner_api_openapi.py and test_owner_api_lifecycle_dtos.py; tests/integration/api/test_owner_app_composition.py. Create tests/contract/test_owner_backup_list_dtos.py and tests/integration/api/test_owner_backup_list_routes.py. Own generated packages/contracts/openapi/admin-v1.yaml and apps/admin/src/api/generated/admin-v1.ts only after generation. Do not edit client/UI or bootstrap/runtime tests (other tasks own these).
**Interfaces:**
```python
class BackupFilter(LifecycleOwnerApiModel):
    cursor: OpaqueLifecycleCursor | None = None
BackupListReader = Callable[[OwnerRequestContext, BackupFilter], Awaitable[BackupListView]]
async def backups(self, context: OwnerRequestContext, filters: BackupFilter) -> BackupListView: ...
```
- [ ] Write failing DTO/route tests: explicitNULL creating/failed, missing keys invalid, mixedNULL invalid, real running/not_verified allowed in summary, detail nonnull/original restrictions unchanged, post-deletion exact labels, no label normalization, unknown query/limit/duplicates invalid before reader, valid cursor reaches exact filter, result subclasses/invalid rows rejected, authority rechecked after await. Adapt existing fake backups reader signature only.
```python
summary = BackupSummaryView.model_validate_json(json.dumps(incomplete_failed))
assert summary.confirmation_label is None
with pytest.raises(ValidationError):
    BackupView.model_validate_json(json.dumps({**incomplete_failed, "verified_at": None, "restore_available": False}))
```
- [ ] Run new tests; record semantic RED. Implement required-nullable summary label/bands; all-or-none NULL allowed only creating/unavailable and failed/failed with NULL publichash. Keep complete-creating summary compatibility; SQL source enforces true creationNULL. Explicit nonnull overrides in BackupView; restore-running detail original verification predicate retained. Add exact post-deletion label alternative. Add BackupFilter to registries/exports and thread filter through callable/port/route with existing exact filtered result helpers and post-await authorization. GET contract Empty becomes BackupFilter; reject extra queries including limit.
```python
confirmation_label: BackupConfirmationLabel | None
size_band: LifecycleSizeBand | None
chunk_count_band: LifecycleCountBand | None
# BackupView overrides the three declarations without | None.
```
- [ ] Generate using .venv/bin/python scripts/generate_openapi.py --write then node apps/admin/node_modules/openapi-typescript/bin/cli.js packages/contracts/openapi/admin-v1.yaml -o apps/admin/src/api/generated/admin-v1.ts. Inspect generated diff and verify .venv/bin/python scripts/generate_openapi.py --check; do not hand-edit output or run package manager. Other JSON schemas change only if generator demonstrably includes these DTOs; report any extra output needed before editing. Preserve existing public lifecycle enums; only SQL source emission is restricted to actual storedstates.
- [ ] Run new tests and existing owner contract/openapi/app-composition tests; Ruff/format modules. Record .superpowers/sdd/backup-view-task-2-report.md including exact RED/GREEN and files, no commit. Notify parent when generated types available so client task can start.

