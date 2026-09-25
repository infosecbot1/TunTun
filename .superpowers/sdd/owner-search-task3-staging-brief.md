# Owner Search Task3 initial fixture and RED draft preparation

Checkout: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition

This is source-only parallel preparation, not Task3 implementation release.
Root's Task1 agent owns sole Python/SQL runtime; source/app/test/import graph stays
unchanged. Task2 pure modules are not yet implemented. Own ONLY the new artifacts
.superpowers/sdd/owner-search-task3-staged-initial-test.py and
.superpowers/sdd/owner-search-task3-staged-initial-report.md. apply_patch only.
No Python/import/collection/compilation/pytest/SQL/Node/lint/runtime execution,
Git/installs/network/browser/listeners/live/devices/providers/VPN/credentials or
real databases. Shell source reads/hashes are allowed. No production code anywhere.

Read owner-search-task3-source-preflight.md for exact existing fixture facts.
Draft ONLY a complete future tests/integration/storage/test_owner_search_views.py
foundation with real migrated synthetic SQLCipher, actual production sole-owner
authority and context, corrected encrypted owner label, exact same factory/clock,
current profile crypto and backup token codec, cleanup preserving failures. Then
write these TWO initial tests:
- test_four_source_projection_preserves_unicode_and_decodes_real_backup_handle
- test_match_after_public_backup_page_one_is_found_in_full_corpus

The first must assert all four source classes for one carefully chosen query using
real owner/profile labels, Qwen-present canonical catalog and one complete backup.
Include profile Unicode fidelity (a second query if needed), no raw backup UUID,
and decode the backup result-ID suffix with real BackupTokenCipher. Use exact
expected DTO/order/labels rather than only count/kinds. Do not import private APIs
that do not exist; the sole future import is specified SqlOwnerSearchReader and
its consumed Task2 pure/catalog modules. The second must seed at least101 valid
backups, make only row101+ under real created_at DESC,backup_id DESC order match,
and assert that match's decoded logical identity and exact result. No archive opens.

Use faithful existing helpers for admin/passkey sessions, profiles/backups. Read
actual source and preserve helper contracts. Imported test helpers are readonly.
No mocking authorization or manufactured projection results. The draft is
UNEXECUTED; later promotion requires Task2 acceptance and callable real-auth
Task3 scaffold. A missing import/helper or fixture error cannot count as RED.
Do not pre-author the remainder of the Task3 matrix or any implementation.

Report coverage, concrete assumptions, source fixtures used, exact draft hash,
promotion/remaining-matrix notes and all execution NOT RUN. Return concise status,
report path and concerns. Escalate actual spec contradiction rather than inventing
public interfaces. Canonical constant placement was adjusted to pure module (see
owner-search-catalog-placement-decision.md), with no changed record/build API.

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


### Pure projection

Create `apps/core/src/tuntun_core/services/owner_search.py` with frozen scalar-only
records and one public pure projector:

```python
@dataclass(frozen=True, slots=True)
class OwnerSearchRouteLabel:
    route_id: OwnerConsoleRouteId
    english_label: str
    hindi_label: str

@dataclass(frozen=True, slots=True)
class OwnerSearchProviderLabel:
    provider: Literal["openai", "qwen"]
    label: str

@dataclass(frozen=True, slots=True)
class OwnerSearchCatalog:
    routes: tuple[OwnerSearchRouteLabel, ...]
    providers: tuple[OwnerSearchProviderLabel, ...]

@dataclass(frozen=True, slots=True)
class OwnerSearchProfileLabel:
    profile_id: UUID
    label: str

@dataclass(frozen=True, slots=True)
class OwnerSearchBackupLabel:
    backup_id: UUID
    backup_handle: str
    label: str

def project_owner_search(
    filters: OwnerSearchFilter,
    catalog: OwnerSearchCatalog,
    profiles: tuple[OwnerSearchProfileLabel, ...],
    backups: tuple[OwnerSearchBackupLabel, ...],
) -> OwnerSearchView
```

Every record validates exact scalar/container types, bounded text, unique logical
identities, the exact twelve-route set/order, provider set `("openai",)` or
`("openai", "qwen")`, and the existing public DTO constraints. The pure projector has
no SQL, crypto, clock, authority, environment, or global-state access.

### Immutable catalog observation

Create `apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py` with
`build_owner_search_catalog(provider_defaults: ProviderDefaultsDocumentV1) ->
OwnerSearchCatalog`.

The route catalogue is a frozen tuple in the current client order:

| Route | English | Hindi |
|---|---|---|
| `home` | Home | होम |
| `family` | Family + memory | परिवार और स्मृति |
| `approvals` | Approvals | अनुमोदन |
| `people-identity` | People & identity | लोग और पहचान |
| `memory` | Memory | स्मृति |
| `ai-budget` | AI & budget | एआई और बजट |
| `reachy-offline` | Reachy & offline | रीची और ऑफलाइन |
| `privacy` | Privacy | गोपनीयता |
| `privacy-access` | Privacy & access | गोपनीयता और पहुंच |
| `backups` | Backups | बैकअप |
| `audit` | Audit | ऑडिट |
| `system` | System | सिस्टम |

These values must remain byte-for-byte equal to `apps/admin/src/app.tsx:168-181` and
`apps/admin/src/i18n.ts:452-463,1006-1017`; a cross-source contract test enforces the
parity. Provider observation is derived once from the already-loaded exact
`ProviderDefaultsDocumentV1`: OpenAI is always present and Qwen is present iff
`provider_defaults.providers.qwen is not None`. Qwen remains searchable when its
configuration is disabled because the accepted provider list still visibly returns
that configured row. Provider readiness, runtime identity, review, price, activation,
and network health never affect membership.

The catalog is passed by exact identity into the reader at bootstrap. Search never
calls the public provider reader or samples mutable provider evidence.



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
