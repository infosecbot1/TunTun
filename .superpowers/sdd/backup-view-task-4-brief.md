## Task 4: Authorized private SQL backup reader

**Files:** create apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py, owner_backup_views.py; tests/integration/storage/test_owner_backup_views.py. No bootstrap edits.
**Read:** existing owner_metadata_snapshots.py/owner_metadata_views.py, managed_backups0012/0017 schema and writer methods, backup_format constants, Task1 key bundle.
**Consumes:** BackupTokenCipher and BackupPageBoundary (Task1), BackupFilter/BackupSummaryView/BackupListView (Task2), indexed schema (Task3).
**Produces:**
```python
type BackupSnapshot = tuple[UUID, str | None, str, str, datetime, datetime | None, int | None, int | None, str | None]
def list_backup_snapshots(uow: UnitOfWorkProtocol, *, household_id: UUID, boundary: BackupPageBoundary | None) -> tuple[BackupSnapshot, ...]: ...
class SqlOwnerBackupReader:
    def __init__(self, *, household_id: UUID, async_uow_factory: AsyncUnitOfWorkFactory, clock: ClockPort, keys: Task1IdentityKeyBundle, authority: OwnerMetadataAuthority) -> None: ...
    async def backups(self, context: OwnerRequestContext, filters: BackupFilter) -> BackupListView: ...
```
Use UnitOfWorkProtocol from services.transactions.protocols, as existing snapshots do. Reuse existing authority Protocol by import, not a new authority implementation. Archive ids are lowercase32-hex, not hyphenated UUIDs.
- [ ] Write RED tests using real private SQLCipher migrations/factory/actual backup writer transitions. All6 source states including failed incomplete, preserved running/not_verified, exact post-deletion label, malformed unrelated household ignored, >100 tied timestamp rows no duplicates and usable terminalNULLcursor. Test source bounds/duplicate JSON/extra keys/mismatched duplicateids/hash/non-intsize/chunks/NULLcoherence/corrupt labels/current-authority denial and stale sessions.
```python
first = await reader.backups(context, BackupFilter())
second = await reader.backups(context, BackupFilter(cursor=first.next_cursor))
assert len(first.items) == 100
assert second.next_cursor is None
first_ids = {tokens.open_handle(context, x.backup_handle) for x in first.items}
second_ids = {tokens.open_handle(context, x.backup_handle) for x in second.items}
assert first_ids.isdisjoint(second_ids)
```
Opaque randomized handles cannot be compared for identity across reads: the example opens handles through the real codec for duplicate coverage.
- [ ] Implement scoped9-column query, exactcanonicaltypes/order/boundary validation and manifest metadata validation from full spec. Prefer existing parse_bounded_json_value with max_bytes=65536,max_depth=1,max_containers=1,max_structure_tokens=10 for the five-field scalar object (the parser starts its counter at1); it rejects duplicate keys, oversized/nested inputs without recursive parsing. Fetch101, return boundedprimitive tuples through run_sync. No rawJSON transfer, file I/O, commits, dataclasscap changes or unscoped catalog reads. Use named format constants for archive bounds/chunk math.
```sql
SELECT backup_id,confirmation_label,state,integrity_state,created_at,completed_at,manifest_json,manifest_sha256,archive_id
FROM managed_backups WHERE household_id=?
AND (created_at,backup_id) < (?,?)
ORDER BY created_at DESC,backup_id DESC LIMIT 101
```
First page omits boundary. Canonical fixed UTC/UUID storage makes row-value comparison match ordering/index. Validate all source rows including sentinel before projection.
- [ ] Reader exact context/filter/key/factory guards follow metadata reader; current authority within same UoW BEFORE token open/select; data-only worker; output DTOs outside worker, rollback on every path. Map malformed metadata to content-free PermissionError. Missing manifest trueNULL; available/verified/running/restored require complete metadata. Verified hash only persistedverified. Bands from spec and expires_atNone. Seal handles for each row; nextcursor from finalreturned row when101st exists.
- [ ] Run new SQLreader tests plus metadata views, token/DTO tests; statics/strict mypy for two modules. Report .superpowers/sdd/backup-view-task-4-report.md; no commit.

