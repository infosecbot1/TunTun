# Owner backup list implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkboxes for tracking. User requests maximum safe parallelism; independent file ownership permits parallel tasks. No commits.

**Goal:** Complete truthful owner backup list from private SQL metadata through usable bounded UI paging.

**Architecture:** Household/current-authority SQL snapshots plus domain-separated opaque tokens. Fixed100 keyset pages feed exact DTOs and a route-local single-page UI; existing mutations remain unchanged.

**Tech Stack:** Python3.12, SQLCipher, Pydantic/FastAPI, cryptography, React19/TypeScript5.9/Vitest3.2, existing local tools only.

## Global Constraints

- No commits, installs/downloads, live listeners, hardware/SSH, VPN, installed databases, credentials/Keychain, provider calls, recording, deployment, commissioning or release.
- Tests use existing tools and private synthetic storage. Do not run application subprocess tests or synthetic fork-crash tests.
- Preserve all existing dirty changes; edit only assigned files with apply_patch. No staging or git-state changes.
- Fixed100 page, fetch101, newest created_at DESC then backup_id DESC; cursor-only input, no limit, silent truncation or omitted lifecycle states.
- Same household/current production owner authority and rollback-only UoW; preserve route post-await revalidation. No archive files, key reads or provider access.
- Summary label/bands are required-nullable; detail and restore exact_label remain non-null. Preserve exact ordinary/post-deletion labels and actual restore_running/not_verified state.
- No new restore authority, verification, expiry, synthetic timestamps, persistent token authority or worker-limit relaxation.
- Full design: docs/superpowers/specs/2026-09-20-owner-backup-list-design.md. Its exact boundaries apply to every task.

## Task 1: Purpose-separated backup tokens

**Files:** create apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_tokens.py and tests/unit/api/test_owner_backup_tokens.py.
**Read:** existing owner_profile_cursor.py, OwnerRequestContext/AdminSessionPrincipal definitions and unit profile cursor fixtures.
**Interfaces:**
```python
@dataclass(frozen=True, slots=True)
class BackupPageBoundary:
    created_at: datetime
    backup_id: UUID

class BackupTokenCipher:
    def __init__(self, source_root: bytes, *, source_key_id: str, household_id: UUID) -> None: ...
    def seal_cursor(self, context: OwnerRequestContext, boundary: BackupPageBoundary) -> str: ...
    def open_cursor(self, context: OwnerRequestContext, cursor: str) -> BackupPageBoundary: ...
    def seal_handle(self, context: OwnerRequestContext, backup_id: UUID) -> str: ...
    def open_handle(self, context: OwnerRequestContext, handle: str) -> UUID: ...
```

- [x] Write tests first for roundtrip, random nonces, exact prefix/length/alphabet and no plaintext UUID; constructor exact types/root32bytes/keyid grammar; boundary canonical time/UUID; malformed/noncanonical/changed/cross-purpose/session/household/key/generation rejection and idle-expiry refresh stability.
```python
assert cipher.open_cursor(context, cipher.seal_cursor(context, boundary)) == boundary
handle = cipher.seal_handle(context, boundary.backup_id)
assert re.fullmatch(r"backh_v1_[A-Z2-7]{72}", handle)
assert cipher.open_handle(context, handle) == boundary.backup_id
with pytest.raises(PermissionError):
    cipher.open_cursor(context, handle)
```
- [x] Run .venv/bin/pytest -q tests/unit/api/test_owner_backup_tokens.py; record RED missing behavior.
- [x] Implement exact-type revalidation, canonical base32 and fixed payloads from spec. Use independent HKDF/AESGCM keys/purposes with current profile key authority; AAD matches profile cursor stable context fields plus purpose/order/fixed100, no mutable idle expiry. Content-free PermissionError on opens; handle/cursor never authorize a mutation.
```python
plaintext = b"\x01" + utc_storage(boundary.created_at).encode("ascii") + boundary.backup_id.bytes
token = "curh_v1_" + base64.b32encode(nonce + ciphertext).rstrip(b"=").decode("ascii")
```
- [x] Run token and existing profile cursor tests, Ruff/format and strict mypy for module; self-review and write .superpowers/sdd/backup-view-task-1-report.md with RED/GREEN commands/output. No commit. Parent independent review gates completion.

## Task 2: Summary and paginated API contract

**Files:** modify apps/core/src/tuntun_core/api/lifecycle_dtos.py, owner_reads.py, route_contract.py, routes/owner_reads.py; tests/contract/test_owner_api_contract.py, test_owner_api_openapi.py and test_owner_api_lifecycle_dtos.py; tests/integration/api/test_owner_app_composition.py. Create tests/contract/test_owner_backup_list_dtos.py and tests/integration/api/test_owner_backup_list_routes.py. Own generated packages/contracts/openapi/admin-v1.yaml and apps/admin/src/api/generated/admin-v1.ts only after generation. Do not edit client/UI or bootstrap/runtime tests (other tasks own these).
**Interfaces:**
```python
class BackupFilter(LifecycleOwnerApiModel):
    cursor: OpaqueLifecycleCursor | None = None
BackupListReader = Callable[[OwnerRequestContext, BackupFilter], Awaitable[BackupListView]]
async def backups(self, context: OwnerRequestContext, filters: BackupFilter) -> BackupListView: ...
```
- [x] Write failing DTO/route tests: explicitNULL creating/failed, missing keys invalid, mixedNULL invalid, real running/not_verified allowed in summary, detail nonnull/original restrictions unchanged, post-deletion exact labels, no label normalization, unknown query/limit/duplicates invalid before reader, valid cursor reaches exact filter, result subclasses/invalid rows rejected, authority rechecked after await. Adapt existing fake backups reader signature only.
```python
summary = BackupSummaryView.model_validate_json(json.dumps(incomplete_failed))
assert summary.confirmation_label is None
with pytest.raises(ValidationError):
    BackupView.model_validate_json(json.dumps({**incomplete_failed, "verified_at": None, "restore_available": False}))
```
- [x] Run new tests; record semantic RED. Implement required-nullable summary label/bands; all-or-none NULL allowed only creating/unavailable and failed/failed with NULL publichash. Keep complete-creating summary compatibility; SQL source enforces true creationNULL. Explicit nonnull overrides in BackupView; restore-running detail original verification predicate retained. Add exact post-deletion label alternative. Add BackupFilter to registries/exports and thread filter through callable/port/route with existing exact filtered result helpers and post-await authorization. GET contract Empty becomes BackupFilter; reject extra queries including limit.
```python
confirmation_label: BackupConfirmationLabel | None
size_band: LifecycleSizeBand | None
chunk_count_band: LifecycleCountBand | None
# BackupView overrides the three declarations without | None.
```
- [x] Generate using .venv/bin/python scripts/generate_openapi.py --write then node apps/admin/node_modules/openapi-typescript/bin/cli.js packages/contracts/openapi/admin-v1.yaml -o apps/admin/src/api/generated/admin-v1.ts. Inspect generated diff and verify .venv/bin/python scripts/generate_openapi.py --check; do not hand-edit output or run package manager. Other JSON schemas change only if generator demonstrably includes these DTOs; report any extra output needed before editing. Preserve existing public lifecycle enums; only SQL source emission is restricted to actual storedstates.
- [x] Run new tests and existing owner contract/openapi/app-composition tests; Ruff/format modules. Record .superpowers/sdd/backup-view-task-2-report.md including exact RED/GREEN and files, no commit. Notify parent when generated types available so client task can start.

## Task 3: Indexed page storage support

**Files:** create apps/core/migrations/versions/0018_owner_backup_page_index.py and tests/integration/storage/test_owner_backup_page_index.py. Modify apps/core/pyproject.toml, Makefile, tests/unit/test_package_smoke.py, tests/integration/storage/test_migrations.py. Mechanical current-head alignment also owns tests/integration/deploy/test_core_macos_lifecycle.py (targeted graph test only), tests/security/test_identity_negative_reachability.py, tests/security/test_scenario_guard.py, tests/integration/storage/test_durable_face_liveness.py, test_owner_action_sessions.py and test_enrolled_face_templates.py. Historical tests for0017 may be pinned to0017 if necessary, but do not change0017 source.
**Interfaces:** revision0018_owner_backup_page_index, down_revision0017_failed_backup_creation; index managed_backups_household_created_id on household_id,created_at DESC,backup_id DESC.
- [x] Write failing synthetic SQLCipher upgrade/index/EXPLAIN and downgrade/re-upgrade tests retaining existing rows/schema/FKs, including incompletefailed. Verify both first and cursor queries SEARCH compositeindex without tempB-tree; current head and wheel inventory includes0018.
```python
assert "managed_backups_household_created_id" in " ".join(row[3] for row in plan)
assert not any("TEMP B-TREE" in row[3] for row in plan)
```
- [x] Run focused test; record RED. Implement narrow index migration only:
```python
def upgrade() -> None:
    op.execute("CREATE INDEX managed_backups_household_created_id ON managed_backups (household_id, created_at DESC, backup_id DESC)")
def downgrade() -> None:
    op.drop_index("managed_backups_household_created_id", table_name="managed_backups")
```
- [x] Update explicit wheel force-include and Makefile inventory/head; preserve historical chain assertions and0017 checks. Update current-head fixtures mechanically, not historical tests. No actual wheel build/install.
- [x] Run new test, package smoke and migrations excluding test names containing fork/process-crash after inspecting collection; do not run prohibited subprocess cases. Run Ruff/format. Record .superpowers/sdd/backup-view-task-3-report.md with full selection/RED/GREEN; no commit.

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
- [x] Write RED tests using real private SQLCipher migrations/factory/actual backup writer transitions. All6 source states including failed incomplete, preserved running/not_verified, exact post-deletion label, malformed unrelated household ignored, >100 tied timestamp rows no duplicates and usable terminalNULLcursor. Test source bounds/duplicate JSON/extra keys/mismatched duplicateids/hash/non-intsize/chunks/NULLcoherence/corrupt labels/current-authority denial and stale sessions.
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
- [x] Implement scoped9-column query, exactcanonicaltypes/order/boundary validation and manifest metadata validation from full spec. Prefer existing parse_bounded_json_value with max_bytes=65536,max_depth=1,max_containers=1,max_structure_tokens=10 for the five-field scalar object (the parser starts its counter at1); it rejects duplicate keys, oversized/nested inputs without recursive parsing. Fetch101, return boundedprimitive tuples through run_sync. No rawJSON transfer, file I/O, commits, dataclasscap changes or unscoped catalog reads. Use named format constants for archive bounds/chunk math.
```sql
SELECT backup_id,confirmation_label,state,integrity_state,created_at,completed_at,manifest_json,manifest_sha256,archive_id
FROM managed_backups WHERE household_id=?
AND (created_at,backup_id) < (?,?)
ORDER BY created_at DESC,backup_id DESC LIMIT 101
```
First page omits boundary. Canonical fixed UTC/UUID storage makes row-value comparison match ordering/index. Validate all source rows including sentinel before projection.
- [x] Reader exact context/filter/key/factory guards follow metadata reader; current authority within same UoW BEFORE token open/select; data-only worker; output DTOs outside worker, rollback on every path. Map malformed metadata to content-free PermissionError. Missing manifest trueNULL; available/verified/running/restored require complete metadata. Verified hash only persistedverified. Bands from spec and expires_atNone. Seal handles for each row; nextcursor from finalreturned row when101st exists.
- [x] Run new SQLreader tests plus metadata views, token/DTO tests; statics/strict mypy for two modules. Report .superpowers/sdd/backup-view-task-4-report.md; no commit.

## Task 5: Client and route-local backup paging

**Files:** modify apps/admin/src/api/client.ts, owner-console-client.ts, owner-console-client.test.ts, apps/admin/src/app.tsx, app.test.tsx, i18n.ts; tests/unit/admin/client.test.ts, client-types.ts, owner-console-client-types.ts. May create apps/admin/src/backup-paging.tsx and backup-paging.test.tsx if a focused route controller avoids growing App; tell parent exact ownership. No generated edits (Task2 owns).
**Consumes:** Task2 generated nullable summary and cursor query. Retained local dependencies linked; node apps/admin/node_modules/vitest/vitest.mjs works with cwdapps/admin, no install.
**Produces:** backupPage(cursor?:string|null):Promise<AdminReadViews['backups']>; optional method in App AdminClient.
- [x] Add failing actual client request tests: cursor exact URL/proof, omitted/nullfirstpage, rejectlimit/unknown before signing, explicitNULLlabel/bands, missing/invalid/>100rejection, all-or-noneNULLcoherence andNULLonlycreating/failed withmatchingintegrity, exactpostdeletionlabel, late concrete session/client replacement rejection. Keep read('backups') compatible. Add compile-time cursoraccepted/limitrejected/nullable-not-restore cases.
```typescript
const first = await client.backupPage();
const next = await client.backupPage(first.next_cursor);
expect(signedUrl).toBe(expectedCursorUrl);
```
- [x] Run focused Vitest RED before implementation. Add only /api/v1/backups cursorallowlist; request captures actual requireClient() beforeawait, rejects if authentication/clientidentity changed afterawait. Reuse strict validation; exactrequiredkeys, allow explicitnull3fields only, no detailwidening.
- [x] Write component RED tests using deferred responses: replacepage/NextBackFirst exact cursors, terminalNextdisabled, pendingdisabled, failure retains/retry, bounded32history, routeexit/reentry/clientreplace/lateerrors ignored and restore-dialog cleanup. Knownlabel exact restore still works; null cannotopen/submit. Legacy client withoutbackupPage cannotpretendNext.
```typescript
type BackupPageState = {
  page: ManagementViews['backups'] | null;
  cursor: string | null;
  previousCursors: (string | null)[];
  pending: boolean;
  failed: boolean;
};
```
- [x] Implement route-mounted controller; removebackupsfromgenericreadloop, atomicpage/cursor/history update onlyonsuccess, generationinvalidateoncleanup/clientchange. Save max32priorcursors plus First; singlepage only. Existing styles/localized content-size/unavailable/loadingfailure/navigationcopy bothlocales. Restoretarget narrowednonnull; guardhandler andsubmit exactcomparison, neverfallbackpayload. Cleardialog/confirmationonpage/client/routechanges. No aestheticredesign.
- [x] Run node node_modules/typescript/bin/tsc --noEmit and node node_modules/vitest/vitest.mjs run --pool=threads --maxWorkers=1 src/api/owner-console-client.test.ts src/app.test.tsx src/i18n.test.ts ../../tests/unit/admin/client.test.ts plus newlycreatedtests, cwdapps/admin. Run existing ESLint locally via node (no install). Record .superpowers/sdd/backup-view-task-5-report.md exactRED/GREEN; no commit.

## Task 6: Production read composition and integrated acceptance

**Files:** modify apps/core/src/tuntun_core/bootstrap/owner_read_views.py, tests/unit/api/test_owner_read_composition.py, tests/integration/storage/test_owner_read_runtime.py. Create tests/integration/storage/test_owner_backup_read_runtime.py if needed for concrete installed-authority fixture. Documentation/checkpoints by parent.
**Consumes:** SqlOwnerBackupReader.backups(context,filters); exactsame productionauth/factory/keybundle/clock as metadata. Reuse the existing test_owner_mutation_runtime_exposes_real_reads_and_http_routes fixture in test_owner_read_runtime.py for actual ASGI/DPoP integration rather than copying its large setup; add stored creating/failed rows and cursor traversal through the real production reader. No network listener.
- [x] Write RED composition/runtime tests proving constructor receives same instances; backups boundtonotunavailable, currentauthoritycall withinrealSQLUoW, fullfailed/creatinglistvisible, stalecredentials/session denied, rollback/noarchivecalls. Change existing remaining-source assertions from15to14 only after binding works. FakeAPI/readsignatures must use BackupFilter.
```python
backups = SqlOwnerBackupReader(household_id=household_id, async_uow_factory=async_uow_factory, clock=clock, keys=keys, authority=service)
# OwnerReadPorts(..., backup_list_reader=backups.backups, ...)
```
- [x] RecordRED; implement only binding. Run composition/runtime/reader/token/route/DTO tests, existingmetadata/profile/passkeytests and installedofflinePTTregression. Verify migration/package inventory and contract generation are current, with targetedJSintegrationtoo. Parent runs final independent consolidated suites (no duplicatecounts) and hashguard.
- [x] Record .superpowers/sdd/backup-view-task-6-report.md; no commit. Independenttaskreview followedbyfinalwhole-slicereview; acceptedonlywithallfindingsresolved.

## Controller checklist

- [x] Explore context, choose small correction and source-only NULL enforcement; user approval pauses waived by explicit small-design authority.
- [x] Verify existing isolation and171-file baseline/copies; no new worktree.
- [x] Reuse matching retaineddependencieswithoutdownload/install; baselineTS+123JS+38Pythonpass.
- [x] Spec/plan self-review: all6taskscoverrequirements; exact interfaces match; codeexamplesnotpermissiontoexpand scope. Fullspec replacesolder audit suggestions.
- [x] Task1 independent review and ledger (v2 Approved; root compatibility in BatchA).
- [x] Task2 independent review and ledger (Approved; root163BatchB).
- [x] Task3 independent review and ledger (v2 SEARCH proof approved).
- [x] Task4 independent review and ledger; cross-task checks closed by final review.
- [x] Task5 independent review and ledger (v3 central session invalidation approved).
- [x] Task6 independent review and ledger (v4 decoded identity/order coverage and formatting).
- [x] Root final tests/statics/generateddrift; frozenhashes and171baseline audit.
- [x] Final integrationreview/checkpoint andhandoff; fullPhase1 remainsactive, realplayETAunverified.
