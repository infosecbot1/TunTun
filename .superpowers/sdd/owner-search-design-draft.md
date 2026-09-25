# Phase 1 Owner Search design draft

Date: 2026-09-22

Status: implementation-ready. The four-source Phase 1 corpus was adopted from
`.superpowers/sdd/owner-search-corpus-source-map.md`; this document closes only the
ordinary architecture, ordering, bounds, localization, and verification mechanics.

## Goal and controlling boundary

Implement `GET /api/v1/search` as a real, owner-authorized, fail-closed Phase 1 read
over exactly four sources:

1. the twelve currently rendered/registered route labels;
2. active, non-revoked household profile display labels;
3. the immutable configured provider names (`OpenAI`, plus `Qwen` when Qwen exists in
   the loaded provider defaults); and
4. non-null confirmation labels from valid household backup summaries.

Phase 1 returns no `device` rows because device-alias authority is installed in Phase
2. It does not search approval summaries, consent state sentences, Reachy prompt or
gesture copy, memory metadata or bodies, audit facts, passkey/enrollment identifiers,
provider model/evidence details, backup lifecycle/integrity details, secrets, hidden
feature metadata, or web-search status/results. Result descriptions are always null.

The public DTOs, route wrapper, and capability contract already exist
(`apps/core/src/tuntun_core/api/owner_admin_dtos.py:80-102,145-168` and
`apps/core/src/tuntun_core/api/routes/owner_reads.py:351-365`). This increment does not
change OpenAPI shape, add a search cursor, add deep links, or add schema/migrations.

## Approaches considered

### A. Compose the existing public profile, provider, and backup readers

Rejected. The public list readers own separate transactions and time samples, return
paged projections, and the backup/profile lists stop at their public page sizes. A
union could omit a match after the first page, mix authority snapshots, or return a
partial corpus when one later source fails. Those failures violate the adopted
same-UoW/full-corpus/no-partial requirements.

### B. Build a search-specific reader over lower-level snapshots — selected

One `SqlOwnerSearchReader` owns authorization, a single rollback-only UoW, full
bounded enumeration of active profiles and all household backup rows, projection,
terminal reauthorization, rollback, actual async exit, and final publication checks.
Routes and provider names are immutable catalog observations captured once during
composition. This follows existing owner-read architecture without weakening the
search-specific atomicity boundary.

### C. Add a materialized search index

Rejected for Phase 1. An index would introduce schema, synchronization, deletion,
backup/restore, encryption, stale-label, and authorization obligations merely to
search at most a few hundred safe labels. Direct bounded snapshots are simpler and
do not create a second data-retention surface.

## Components and exact paths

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

The canonical route-label triples are defined once as immutable data in the pure
`services/owner_search.py` module, so its catalog validator can enforce exact
labels without importing bootstrap. Bootstrap constructs its frozen route-record
tuple from that same definition. This internal placement adjustment leaves every
public interface, corpus, label, and ordering rule unchanged.

The route catalogue uses the current client order:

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

## Projection mechanics

### Normalization and matching

Only the validated request query and approved label strings are normalized. The
normalized comparison form is:

1. Unicode NFC;
2. trim leading/trailing whitespace;
3. collapse every internal Unicode whitespace run to one ASCII space; and
4. Unicode `casefold()`.

The exact validated request query is echoed unchanged in the response. Returned
profile and backup labels are byte-for-byte the strict decrypted/persisted values;
provider labels are exactly `OpenAI`/`Qwen`; server route labels are canonical English.
If this normalization reduces the query to the empty string (for example, a query
containing only non-control Unicode whitespace), return
`OwnerSearchView(query=filters.query, results=(), truncated=False)` immediately. This
is a successful empty search, not a validation change: the response echoes the exact
original validated query and the existing public DTO remains unchanged.

Route match terms are exactly the English label, Hindi label, route ID, and route ID
with hyphens replaced by spaces. There are no invented synonyms. Profile and backup
records match only their exact labels. Providers match only their exact names.

The best match tier per logical candidate is:

0. exact normalized equality;
1. normalized label starts with the query, or one whitespace-delimited token starts
   with the query;
2. normalized substring; or
3. no match.

Tier 3 is a classification aid only and is never an eligible result. Discard every
tier-3 candidate before logical deduplication, sorting, limiting, or computing
`truncated`.

### Order, deduplication, limit, and truncation

After removing tier 3, deduplicate eligible candidates before limiting by logical
identity: route ID, profile UUID, provider enum, or backup UUID. Duplicate display
labels remain separate results. Sort the eligible candidates by:

1. match tier;
2. source priority `route < profile < provider < backup`;
3. normalized returned label; and
4. stable logical identity (`route_id`, UUID text, provider enum, or backup UUID text).

The maximum authorized candidate corpus is 12 routes + 16 profiles + 2 providers +
256 backups = 286. Evaluate the complete authorized corpus, discard every nonmatch,
then deduplicate and sort the remaining eligible set. Take `filters.limit + 1` from
that set, return the first `filters.limit`, and set `truncated=True` iff an extra
eligible match exists. Nonmatching authorized rows never consume the limit or make a
page truncated. Never use SQL page boundaries, randomized token ciphertext,
timestamps, body data, lifecycle state, provider health, or evidence for ranking.

### Result identities and targets

| Source | Result ID | Target | Label |
|---|---|---|---|
| Route | `route:<route-id>` | same route ID | canonical English server label |
| Profile | `owner_record:profile:<canonical UUID>` | `people-identity` | exact decrypted display label |
| Provider | `owner_record:provider:<openai|qwen>` | `ai-budget` | `OpenAI` or `Qwen` |
| Backup | `owner_record:backup:<backh_v1 token>` | `backups` | exact persisted confirmation label |

The backup namespace is at most 101 characters: the 20-character result prefix plus
the existing 81-character handle. The handle remains randomized and bound to the
current household/session/principal generations by the accepted token codec. Tests
must open its suffix with the real current codec, reject tampering and a different
session/household, prove the raw backup UUID is absent, and compare decoded logical
identities rather than ciphertext across calls. Search result IDs are UI identity
only; the namespaced string is never accepted as a backup endpoint handle.

## Composition, registration, and health

Modify `apps/core/src/tuntun_core/bootstrap/owner_read_views.py` to construct the
immutable catalog from the already-supplied provider defaults, construct one
`SqlOwnerSearchReader`, and bind `owner_search_reader=search.search`. No new container
argument is needed and no source is sampled twice.

`owner_search_available` continues to mean `/api/v1/search` is registered in
`read_paths`, exactly as enforced by `OwnerConsoleCapabilitiesView`; it is not a live
source-health bit. A corrupt/overflowed snapshot, expired authority, or unavailable
store returns no-store 503 while the capability remains true. The separate
`/api/v1/search/status` (web-search status) remains unavailable and unrelated.

## UI and localization

Modify `apps/admin/src/app.tsx` so a result with `kind="route"` displays the current
locale's existing route catalogue label selected by `target_route`; it does not trust
or display the server's canonical English route label in either locale. Resolve the
label key from the existing `routes` catalogue itself—do not add a second route-ID to
message-key mapping. All non-route labels remain exactly server-supplied. Use
`result.result_id` as the React key and navigate only to `result.target_route`.

Change English/Hindi pending and empty copy in `apps/admin/src/i18n.ts` to corpus-
neutral language (“Searching the owner console…” / “No matches found.” and exact Hindi
translations). The Phase 1 shell must not claim it searched devices, while the same
copy remains truthful when Phase 2 later adds real device results. Existing loading,
unavailable, no-store, keyboard, narrow-width, and 200%-zoom behavior remains.

## Behavioral verification matrix

### Pure projection

- English and Hindi route equality/prefix/token-prefix/substring matches;
- NFC composed/decomposed, casefold, and collapsed-whitespace matching without label
  rewriting;
- an unknown term returns no results with `truncated=False`; a matched page with more
  than `limit` nonmatching corpus rows is not truncated; and a normalized-empty query
  returns 200 semantics with the exact original query, no results, and
  `truncated=False`;
- provider presence follows immutable defaults only;
- exact profile/backup label fidelity;
- deterministic tier/source/label/identity order, duplicate-label preservation,
  logical deduplication, limit 1/8/20, and exact truncation;
- exact IDs/targets, descriptions null, and no device/body/summary/provenance fields.

### Same-UoW storage and security

- a matching backup after public row 100 is found, proving full-corpus enumeration;
- sixteen active profiles and 256 backups are accepted; row 17/257 fails the whole
  read without partial results;
- inactive/revoked/cross-household profiles are absent and never decrypted;
- creating/incomplete-failed backups are validated but absent; complete labels match;
- corrupt selected profile envelopes, malformed backup rows (including a row that
  would have no result), scope/order faults, and label validation errors fail whole;
- aside from the mandatory owner-authentication/session/profile-authority SQL, the
  search **source-enumeration callback** executes only the profile and backup
  snapshot queries—no memory, approval, audit, consent, passkey, enrollment, or
  provider-evidence source query;
- real backup tokens decode to the exact row for the current context, are randomized,
  reveal no UUID, and reject tamper/cross-session/cross-household use;
- initial/terminal authority, backward clock, expiry at every sample, late
  context/filter replacement, rollback, cancellation, and async-exit failures all
  fail without publishing or leaving work alive.

### HTTP, registration, and UI

- a real passkey-authenticated production-composed request changes from current 503 to
  200 and returns all four eligible source classes with no-store behavior;
- malformed/duplicate/extra query fields, noncanonical limits, request body, wrong
  proof, stale/revoked/rotated authority, and cross-household state fail before data is
  returned;
- a validated query made only of non-control Unicode whitespace returns HTTP 200,
  echoes those exact original query bytes as text, and returns no results with
  `truncated=False`;
- capability remains registered when a deliberately failing source makes search 503;
- final route-layer owner-context revalidation still rejects a late rotation;
- all twelve route targets render from the existing route catalogue in both English
  and Hindi while ignoring arbitrary server route labels; exact Unicode
  profile/backup labels are not translated or normalized for display;
- generic pending/empty copy does not claim a Phase 1 device search; click, keyboard,
  320px width, forced colors, and 200% zoom remain usable.

## Non-goals

- No Phase 2 device aliases or `device` rows.
- No new public DTO, API path, cursor, deep link, feature-health field, schema,
  migration, search index, retention class, cache, analytics, or persistent browser
  state.
- No body/title/source/provenance/audit/document/biometric/camera search.
- No fallback to routes-only/profiles-only or partial results when any selected source
  is invalid.

## Existing composition-fixture fallout

Binding search changes the concrete runtime expectation in
`tests/integration/storage/test_owner_read_runtime.py`: remove only search from its
legacy unavailable tuple while web-search status and audit remain unavailable, and
the fixture's existing corrupt FACE/Overview `503` assertions must remain unchanged.

The immutable catalog strictly reconstructs the complete
`ProviderDefaultsDocumentV1`. Five accepted tests currently pass a deliberately
fieldless `model_construct()` document into real owner composition and must migrate
to one shared-equivalent, fully valid synthetic defaults value without changing the
behavior under test:

- `tests/unit/api/test_owner_read_composition.py`;
- `tests/integration/storage/test_owner_read_runtime.py`;
- `tests/integration/storage/test_owner_profile_results.py`;
- `tests/integration/storage/test_owner_profile_mutations.py`; and
- `tests/integration/storage/test_owner_memory_mutations.py`.

The last helper is also consumed by the accepted approval HTTP fixture; migrating the
helper preserves that caller without a separate production-interface change. These
are exact test-fixture fallout paths, not new product behavior.

## Requirement-to-component coverage

| Requirement/source | Owning component and witness |
|---|---|
| Twelve reviewed EN/HI route labels | `owner_search_catalog.py`, pure/catalog contract tests, and locale presenter tests |
| Active non-revoked profile labels | search profile snapshot enumerator plus `ProfileCrypto` in `owner_search_views.py`; storage tests prove scope, fidelity, and no decryption of excluded rows |
| Present OpenAI/optional-Qwen configuration names | immutable catalog built from the exact valid `ProviderDefaultsDocumentV1`; contract and composition tests prove disabled-but-present Qwen remains present and absent Qwen remains absent |
| Non-null valid backup confirmation labels | full bounded backup snapshot enumerator plus post-exit current-context `BackupTokenCipher`; storage tests prove rows past page 100, label fidelity, opacity, and scope |
| No Phase 1 device aliases or forbidden fields | pure interface has no device/body/provenance inputs; HTTP/UI tests assert no device result and truthful copy |
| Full corpus, no partial fallback | one same-UoW dual enumeration, 17/257 sentinels, malformed non-result-row and overflow whole-read failures |
| Authority/freshness/rollback/exit | exact two real sole-owner admissions, chained UTC/session samples, caller fingerprints, explicit rollback, actual exit, post-exit issue/final fences |
| Registered capability versus live health | bootstrap binds only owner search; HTTP proves registered capability remains true while corrupt/overflow search returns no-store `503` |

## Spec self-review

- **Placeholder scan:** no unresolved or deferred required behavior remains.
- **Consistency:** the four-source decision, same-UoW database snapshot, immutable
  catalog observations, post-exit token/publication sequence, result identities, UI
  localization, and test matrix agree.
- **Scope:** one read feature, one bootstrap binding, and its presenter changes; no
  independent subsystem or schema work is included.
- **Ambiguity:** bounds (16/256), route/provider membership, normalization, aliases,
  ranking, tie-breaks, truncation, descriptions, IDs, targets, time fences, and failure
  behavior are explicit.
- **Authority:** no larger privacy/authority decision was discovered. The design uses
  only the adopted already-visible labels and does not narrow the adopted corpus.
