# Owner Search Task3 implementation requirements — RELEASED

Checkout: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition

Root accepted Task2 on 2026-09-22 after reading independent review c20d3399 and
rechecking all four exact hashes7eb8ba. The two existing snapshot modules still
compare equal to their fresh Search before-copies7eb8ba. Task3 is released only to
the named implementer /root/owner_search_task3_execute. That implementer owns the
four source/test paths below and the sole Python/SQL runtime; root and all other
agents remain source-only until an explicit terminal lane handoff. Root owns this
brief. Existing Task2 files and Task1 HTTP test remain frozen.

## Handoff facts

Approval source is accepted/frozen (owner-approval-source-acceptance.md); Search
has a fresh 13-file before-copy manifest owner-search-before.sha256,
SHA cef9fe9e. Both existing snapshot modules compare to those exact before-copies.
Task1 has root-corroborated genuine 503 RED and clean independent review6aeb5a9a;
its HTTP test remains frozen7d49b84b until Task4. Task2 pure modules are accepted
at manifest1e63baea. All public signatures below remain fixed.

The initial two-test draft is owner-search-task3-staged-initial-test.py and report
owner-search-task3-staged-initial-report.md. Initial hashes56396840/032dd8ad;
independent source review is owner-search-task3-staged-initial-independent-review.md.
Read the latest source review and any author correction report before promotion;
do not assume an initial hash is accepted if later corrections exist. Root read
all 295 lines and checked backup-helper/token/authority signatures bb26f7/318704.
Draft execution is NOT RUN; missing imports or setup failures cannot count as RED.

Task2 runtime exposed an important integration fact: ContractModel's inherited
before-validator NFC-normalizes strings in mappings. Task2 strict-validates each
result, then restores its independently validated exact display label. A naive
final model_dump/model_validate round trip in Task3 would undo that byte fidelity.
Preserve every validated original label through the final strict reconstruction
without changing the shared DTO. Include a decomposed profile label in the real
storage matrix (for example Shalini e\u0301 🌻); assert the returned codepoints or
UTF-8 bytes, not merely a DTO oracle that normalizes the same input. Keep test
expected-value helpers from NFC-normalizing that oracle. This clarifies the existing
exact-label requirement; it is not permission to bypass scalar or output validation.

Read owner-search-task3-source-preflight.md for concrete scalar/query/fixture facts.
Its original approval-hold status is historical; the fixture facts still apply.
In particular, the owner counts toward 16 and needs a valid encrypted label.
Backup page ordering is created_at DESC, backup_id DESC. Use real auth, admin and
WebAuthn session authority. Return only tuples/scalars from the worker. Corrected
owning-task UoW exit gates must delegate real exit even when cancelled; no toy
authorization or mocked exit can prove this requirement.

## Owned changes and verification contract after release

Four Task3 paths only, plus owner-search-task3-implementation-report.md and
.superpowers/sdd/owner-search-task3-scaffold-before/ evidence snapshots. apply_patch
for edits. Installed .venv only; sole Python/SQL runtime until all owned handles
are terminal and the lane is explicitly released. Other agents remain source-only.
No HTTP binding, other fixtures, DTO/OpenAPI/schema/migrations, Git,
commit/install/dependency sync/network/browser/listener/live/provider/device/VPN/
credential or real-database actions. Escalate needed scope expansion rather than
silently modifying read-only inputs.

Promote the initial two-test draft (remove its obsolete UNEXECUTED docstring), add
only the specified real-auth callable scaffold, then run the exact two-node RED.
Preserve its source and terminal failure evidence. Complete the named test matrix
below before implementing its corresponding behavior. Initial positive RED proves
missing corpus but not all negative boundaries: a negative test that fails merely
because of scaffolding must become discriminating as implementation proceeds.
Do not manufacture runtime faults solely inside a trusted verifier hook
when ordinary persisted state can witness the boundary.

Do not publish a partial corpus even for an unknown or empty query; full auth and
storage checks still run before pure projection. Catch only the designed expected
exceptions, never CancelledError/BaseException. Preserve primary cancellation and
secondary cleanup failures. The 256-backup corpus is mandatory; do not lower bounds.

Run the required full module, regressions and statics after final edits. Use a fresh
task-owned mypy cache if necessary (mktemp -d). Record literal commands, handles,
terminal results, warnings and exact hashes. Tie SQL ordering, crypto AAD and
runtime ownership claims to actual evidence. Report DONE/DONE_WITH_CONCERNS/
NEEDS_CONTEXT and explicit lane release; no feature/Phase1/home acceptance claim.
No commits.

## Global Constraints

- Execute only after the current owner-approval increment, including Task 6/Task 7
  shared owner-read binding, is independently accepted and frozen. Record a fresh
  Owner Search before-copy/hash baseline after that acceptance; do not append this
  independent increment to the unfinished approval Task 7 gate.
- The corpus is exactly registered/rendered routes, active non-revoked household
  profile labels, configured OpenAI/optional-Qwen names, and non-null valid backup
  confirmation labels. Phase 1 has no device result.
- Authorization and filtering happen before label return. Never read/search memory,
  approval, consent, audit, passkey, enrollment, biometric, camera, document,
  provider-evidence, secret, body, title, source, provenance, or hidden-feature data.
- Profiles and backups are fully enumerated in one UoW snapshot. Do not call or union
  the public profile/provider/backup readers and do not return a partial corpus.
- Hard bounds are sixteen active profiles and 256 household backup rows. Query one
  sentinel row and fail the whole search on overflow; never silently truncate a
  source before ranking.
- Route/provider observations are exact immutable composition data. Provider health
  does not affect catalog membership. `/api/v1/search` registration remains distinct
  from live source health; `/api/v1/search/status` remains unrelated.
- Return exact profile/backup labels, canonical English provider/route server labels,
  `description=None`, the fixed target mapping, and the existing result-ID schemes.
- Backup result IDs use the real current-context `backh_v1` token and never expose a
  raw backup UUID or invent a stable key/identifier lifecycle.
- Every clock sample is aware UTC, nondecreasing from the preceding sample, and inside
  the exact owner session interval. Sample the first time only after acquiring the
  UoW, call the real `require_sole_current_owner_in_uow` before and after the SQL
  snapshot in that same UoW, explicitly roll back, await actual UoW exit, then perform
  post-exit issue and final context/filter/time fences.
- Cancellation is never converted to availability failure. It waits for owned SQL,
  rollback, and exit cleanup; primary and secondary failures remain observable and no
  task detaches.
- No DTO/OpenAPI/schema/migration/public route changes. No cache, index, telemetry,
  browser persistence, or new network source.
- TDD requires a connected behavioral 503-to-200 red before source implementation;
  a missing module/helper/import is fixture failure and does not count.
- Use `apply_patch` for implementation edits. Preserve unrelated changes. Python
  commands use the installed `.venv/bin/python`, `.venv/bin/ruff`, and
  `.venv/bin/mypy --strict`; never invoke `uv run` or another dependency-sync path.
  Do not run Git, installation, network, live, credential, VPN, robot, or hardware
  actions. Browser/listener E2E remains a required held gate until separately
  authorized.


### Task 3: Implement the full same-UoW SQLCipher reader

**Files:**

- Modify: `apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py`
- Modify: `apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py`
- Create: `apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py`
- Create: `tests/integration/storage/test_owner_search_views.py`

**Interfaces:**

- Consumes: Task 2 pure records/projector, `AsyncUnitOfWorkFactory`, `ClockPort`,
  `Task1IdentityKeyBundle`, `ProductionOwnerPasskeyAuthService`, existing
  `ProfileCrypto`, `BackupTokenCipher`, `_profile_snapshot`, and backup `_snapshot`.
- Produces:
  `select_owner_search_profiles(tx, household_id) -> tuple[ProfileSnapshotData, ...]`,
  `list_owner_search_backups(tx, household_id) -> tuple[BackupSnapshot, ...]`, and
  `SqlOwnerSearchReader.search(context, filters) -> OwnerSearchView`.

- [ ] **Step 1: Write real storage/auth/crypto tests against callable scaffolds**

  Use the migrated-database fixture and actual production passkey authority. Cover
  these named nodes:

  - `test_four_source_projection_preserves_unicode_and_decodes_real_backup_handle`
  - `test_match_after_public_backup_page_one_is_found_in_full_corpus`
  - `test_active_profile_and_backup_overflow_fail_whole_read`
  - `test_inactive_revoked_and_cross_household_profiles_are_not_decrypted`
  - `test_null_label_backups_are_validated_but_not_returned`
  - `test_corrupt_profile_or_any_backup_row_fails_without_partial_results`
  - `test_source_enumeration_uses_one_uow_and_never_queries_forbidden_tables`
  - `test_token_is_randomized_current_context_bound_and_uuid_opaque`
  - `test_wrong_returned_authority_identity_fails_after_snapshot`
  - `test_backward_or_expired_clock_at_each_fence_never_publishes`
  - `test_cancellation_during_sql_terminal_auth_rollback_and_exit_is_owned`
  - `test_cleanup_failure_preserves_primary_and_secondary_errors`

  The first test must seed one exact route match, the real owner/profile encrypted
  labels, Qwen-present catalog, one complete backup label, and assert route/profile/
  provider/backup results. Decode only the backup result-ID suffix with the real
  `BackupTokenCipher`; assert raw UUID text is absent. The page test seeds at least 101
  valid backups and makes only the row after public page 100 match. Overflow tests seed
  exact sentinel counts 17 and 257 and assert no `OwnerSearchView` escapes.

- [ ] **Step 2: Run focused reader red**

  Run:

  ```bash
  .venv/bin/python -m pytest tests/integration/storage/test_owner_search_views.py::test_four_source_projection_preserves_unicode_and_decodes_real_backup_handle tests/integration/storage/test_owner_search_views.py::test_match_after_public_backup_page_one_is_found_in_full_corpus -q --tb=short
  ```

  First add a minimal callable `SqlOwnerSearchReader` with the exact constructor. Its
  `search` method must enter the supplied UoW, sample the real clock, call
  `require_sole_current_owner_in_uow`, require exact returned context equality,
  explicitly roll back, await real exit, and then return the Task 2 empty projection.
  Expected: real auth/fixture setup and cleanup succeed, and assertions fail because
  storage candidates are empty. Missing helpers/imports and bypassed auth do not
  count.

- [ ] **Step 3: Add bounded search enumerators through existing parsers**

  In metadata snapshots, query active household rows ordered by ID with `LIMIT 17`,
  parse every row with `_profile_snapshot`, require active true/revoked null/order, and
  fail if count exceeds sixteen. In backup snapshots, query `household_id` plus the
  existing `_COLUMNS`, ordered by `created_at DESC,backup_id DESC`, with `LIMIT 257`;
  require every returned household scalar to equal the requested canonical household,
  parse every row with `_snapshot`, require exact order, and fail if count exceeds
  256. Return only immutable scalar tuples; close every cursor in `finally` when a
  cursor is retained.

- [ ] **Step 4: Implement constructor/context/filter/time validation**

  `SqlOwnerSearchReader.__init__` requires exact production types, calls
  `authority.require_uow_factory(async_uow_factory)`, creates profile crypto and backup
  tokens from `keys.profile`, and stores the exact immutable catalog. Implement one
  `_context` strict reconstruction, one scalar `_fingerprints` helper for context and
  filter, `_now_after(previous)` for aware UTC/session/nondecreasing time, and
  `_authorize(uow, original, now)` that calls the real
  `require_sole_current_owner_in_uow` and rejects a non-exact type or any unequal
  principal/LAN-origin scalar. Do not require Python object identity; the production
  method may reconstruct an equal context.

- [ ] **Step 5: Implement the one-UoW read sequence**

  Inside one `async with self._factory() as uow`, sample `observed_at`, perform the
  first exact sole-owner authorization, then execute exactly one callback returning
  both enumerations:

  ```python
  snapshot_data = await uow.run_sync(
      lambda tx: (
          select_owner_search_profiles(tx, self._household_id),
          list_owner_search_backups(tx, self._household_id),
      )
  )
  ```

  Sample `observed_at` only after entering the UoW, then authorize. Reconstruct all
  rows, decrypt/strict-validate all selected profile labels, and retain only exact
  logical backup IDs/non-null labels. Recheck caller fingerprints, sample
  `reauthenticated_at`, authorize again, and explicitly rollback. After `async with`
  completes real exit, sample `issue_at`, recheck session/caller fingerprints, seal
  backup handles, and project the complete corpus synchronously. Sample `final_now`,
  repeat the time/session/fingerprint fence, and return a fresh strict DTO without
  another await. Translate only specified `SQLAlchemyError`, crypto, Pydantic/type,
  value, and overflow failures to `owner_search_unavailable`; let `CancelledError`
  and all other `BaseException` identities retain cleanup ownership.

  SQL tracing must classify the mandatory owner-auth/session/profile-authority SQL
  separately. The forbidden-table assertion applies only to the one search
  source-enumeration callback; it must observe exactly the profile and backup queries.

- [ ] **Step 6: Run the entire reader matrix green**

  Run:

  ```bash
  .venv/bin/python -m pytest tests/integration/storage/test_owner_search_views.py -q --tb=short
  ```

  Expected: all nodes pass with no partial-corpus, task-leak, transaction, or cleanup
  warnings.

- [ ] **Step 7: Run affected storage regressions and scoped statics**

  Run:

  ```bash
  .venv/bin/python -m pytest tests/integration/storage/test_owner_metadata_views.py tests/integration/storage/test_owner_backup_views.py tests/integration/storage/test_owner_search_views.py -q --tb=short
  .venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py tests/integration/storage/test_owner_search_views.py
  .venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py tests/integration/storage/test_owner_search_views.py
  .venv/bin/mypy --strict apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py
  ```

  Expected: all commands pass.

- [ ] **Step 8: Review and checkpoint**

  Review the four Task 3 paths for transaction ownership, worker-return safety,
  crypto AAD, token scope, bounds, exception breadth, cancellation, and forbidden SQL.
  When Git is later authorized, checkpoint with message
  `feat: read complete owner search corpus atomically`.

---



## Binding design storage and reader details

### Bounded same-UoW storage snapshot

Modify `apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py` to
add:

```python
def select_owner_search_profiles(
    tx: UnitOfWorkProtocol,
    household_id: UUID,
) -> tuple[ProfileSnapshotData, ...]
```

It selects `household_id=? AND active=1`, orders by canonical UUID, and uses `LIMIT
17`. Every row is parsed by the existing profile snapshot validator. More than sixteen
active rows, an active row with `revoked_at`, a malformed envelope/identity/class/time,
or an order/scope mismatch fails the whole snapshot. Sixteen matches the already
public `OverviewView.profile_count`/`active_profile_count` ceiling. Inactive and
revoked rows are outside the searchable corpus and are neither returned nor
decrypted.

Modify `apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py` to add:

```python
def list_owner_search_backups(
    tx: UnitOfWorkProtocol,
    household_id: UUID,
) -> tuple[BackupSnapshot, ...]
```

It selects `household_id` plus the same complete column set and ordering used by the
accepted backup list, but enumerates the entire household corpus with `LIMIT 257`.
The extra scope scalar must equal the requested household before the row is parsed
through the existing `_snapshot` lifecycle/manifest/label checks. More than 256 rows
or any malformed, cross-scope, or out-of-order row fails the whole search; no
first-page truncation is allowed. The 256-row hard bound is deliberately far above
normal eleven-generation rotation while keeping the SQL result and label-decryption
work bounded. A valid creating or incomplete-failed row is validated but yields no
candidate because its confirmation label is null.

`SqlOwnerSearchReader` invokes both functions inside one `uow.run_sync` callback, so
the two SQL queries share one transaction snapshot. The returned worker value is
scalar/UUID/bytes/tuple data only. It never retains SQL rows, sessions, cursors,
repositories, callbacks, awaitables, or finalizers across the worker boundary.

### Owner-authorized reader

Create `apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py` with:

```python
class SqlOwnerSearchReader:
    def __init__(
        self,
        *,
        household_id: UUID,
        async_uow_factory: AsyncUnitOfWorkFactory,
        clock: ClockPort,
        keys: Task1IdentityKeyBundle,
        authority: ProductionOwnerPasskeyAuthService,
        catalog: OwnerSearchCatalog,
    ) -> None

    async def search(
        self,
        context: OwnerRequestContext,
        filters: OwnerSearchFilter,
    ) -> OwnerSearchView
```

The constructor requires exact production dependencies, proves the authority is bound
to the same UoW factory, constructs `ProfileCrypto` and `BackupTokenCipher` from the
same Task 1 key bundle as the existing metadata/backup readers, and retains only the
validated immutable catalog.

The call sequence is fixed:

1. Strictly validate and reconstruct the exact `OwnerRequestContext`, principal,
   household, generations, UTC session bounds, `OwnerSearchFilter`, and immutable
   catalog before the first await. Capture context/filter scalar fingerprints.
2. Enter one `AsyncUnitOfWork`, sample `observed_at` after lock acquisition, reject
   non-UTC/out-of-session time, and call the real
   `ProductionOwnerPasskeyAuthService.require_sole_current_owner_in_uow`. Require an
   exact `OwnerRequestContext` whose principal and LAN-origin fields equal the copied
   request context. Equality is scalar authority equality, not Python object identity.
3. Run both full bounded storage enumerations in one `run_sync` callback.
4. Reconstruct every snapshot row. Require active/non-revoked profile scope, decrypt
   every selected profile label with its exact household/profile/version AAD, and
   strict-validate it through `ProfileSummaryView`/`DisplayLabel` semantics. Validate
   every backup row, but retain only internal logical IDs and non-null exact labels.
5. Recheck the original context/filter fingerprints, sample nondecreasing
   `reauthenticated_at`, and call the same real sole-owner admission again in the same
   UoW. Require the same exact scalar context equality, then roll back explicitly.
6. Let the real `AsyncUnitOfWork.__aexit__` complete and release transaction/worker
   ownership. No public DTO or opaque handle may escape before this point.
7. Immediately sample nondecreasing `issue_at`, recheck session and caller
   fingerprints, seal current-context backup handles, and project the complete
   route/provider/profile/backup corpus synchronously into a strict view.
8. Sample nondecreasing `final_now`, repeat the exact session/context/filter checks,
   and return a freshly strict-reconstructed `OwnerSearchView` with no intervening
   await.

If cancellation arrives during SQL, terminal authority, rollback, or async exit, the
owned operation/cleanup completes before cancellation escapes. No detached task is
left running. Cleanup errors are preserved using the existing `AsyncUnitOfWork`
primary/secondary-note behavior. The reader never catches `BaseException` or converts
`CancelledError`. Expected SQL, crypto, type, value, overflow, malformed-source,
identity, and authority failures become one `PermissionError("owner_search_unavailable")`;
the HTTP wrapper maps any reader failure to the existing no-store 503.
