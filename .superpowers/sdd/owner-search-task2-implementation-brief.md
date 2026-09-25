# Owner Search Task2 implementation requirements

RELEASED: Task1 accepted after root RED20c782 and independent review6aeb5a9a,
Spec/Quality PASS C0/I0/M0. The assigned Task2 implementer owns sole runtime upon
dispatch. All previous runtime handles are terminal. The conditional paragraph
below records preparation history; this explicit release supersedes it.

Checkout: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition

Read this first. Dispatch release is conditional on root's separate explicit
Task1 acceptance message; do not infer release from this preparation artifact.
Approval source is accepted/frozen; Search has its own13-file before-copy manifest
cef9fe9e. All four Task2 paths were absent at baseline. Other apps/tests/config/
packages/dependencies remain readonly for this task.

Own ONLY the four Task2 files below, plus
.superpowers/sdd/owner-search-task2-implementation-report.md and task-local
.superpowers/sdd/owner-search-task2-scaffold-before/ snapshots for exact RED evidence.
Use apply_patch. No Git/commit/install/dependency sync/network/browser/listener/
live/provider/device/VPN/credentials/realDB actions. No weakening API/DTOs/tests.
Existing installed venv only. No other source/config/fixture writes.

## Draft handoff and runtime

Promote reviewed corrected test drafts:
- owner-search-task2-staged-projection-test.py SHAa5fb634120f72144c84ab7a32226f582f4c3888fd7ae5ee648c111db26927d27
- owner-search-task2-staged-catalog-test.py SHAcfd7176182a1a63b823e652929f341ef0b4d8e889986b2e049170c35c670132c
The staging report46699d80 and superseding draft review824663ac explain oracle
corrections. Remove/replace ONLY obsolete UNEXECUTED staging docstrings on promotion;
formatting is allowed, preserve concrete test semantics. Test behavior first;
add only specified callable scaffolds, observe real assertion RED, then implement.
Record initial full RED output and exact scaffold bytes before implementation.
Missing imports/helpers or setup errors never count as RED. Add additional tests
if needed for the specified contract before fixing their new behavior.

When explicitly released you own sole Python/SQL runtime until reporting all
handles terminal and lane released. Root/parallel draft agent stay text-only.
Run the exact pure+contract suite and all scoped statics below after final edits;
add tests/contract/test_dependency_direction.py to the final test command as a
focused layer-regression check. No broad aggregate needed for this isolated task.
Use fresh task-owned temporary mypy cache if needed, created by mktemp -d.
Do not change the Task1 HTTP test or bind production reader; HTTP stays REDuntil4.

## Internal placement amendment

User authorized minor design decisions. Read owner-search-catalog-placement-decision.md.
Current design0f4cf92d and plan87b436cf replace only constant placement: define
canonical scalar route triples ONCE in services/owner_search.py; its exact catalog
validator uses them; bootstrap imports that immutable definition and constructs
its frozen route-record tuple. No reverse bootstrap import/duplicate canonical
label table/newfile/API allowed. The same route values and all behaviors below
remain unchanged. This supersedes placement wording in old staging briefs.

## Report contract

Full report: changed files; source/scaffold final hashes; exact command, handle,
terminal result and warning for RED/GREEN/statics; self-review and limitations;
any fixture correction separated from behavioral RED; ownership of live handles
if still running, or explicit runtime lane release once terminal. No commits.
Return under15lines DONE/DONE_WITH_CONCERNS/NEEDS_CONTEXT plus reportpath and
short test summary. Do not label whole Search or Phase1 complete.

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


### Task 2: Implement and verify the pure catalog/projection boundary

**Files:**

- Create: `apps/core/src/tuntun_core/services/owner_search.py`
- Create: `apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py`
- Create: `tests/unit/api/test_owner_search_projection.py`
- Create: `tests/contract/test_owner_search_catalog.py`

**Interfaces:**

- Consumes: `OwnerConsoleRouteId`, `OwnerSearchFilter`, `OwnerSearchResultView`,
  `OwnerSearchView`, and `ProviderDefaultsDocumentV1`.
- Produces: exact frozen record types and
  `project_owner_search(filters, catalog, profiles, backups) -> OwnerSearchView`; also
  `build_owner_search_catalog(provider_defaults) -> OwnerSearchCatalog`.

- [ ] **Step 1: Write the pure behavior matrix**

  Add these named tests:

  - `test_english_hindi_and_route_id_terms_map_to_one_route_result`
  - `test_nfc_casefold_and_unicode_whitespace_match_without_rewriting_label`
  - `test_exact_prefix_token_prefix_and_substring_match_tiers_are_ordered`
  - `test_unknown_term_and_normalized_empty_query_return_empty_without_truncation`
  - `test_nonmatching_candidates_do_not_contribute_to_limit_or_truncated`
  - `test_source_label_identity_order_and_duplicate_label_preservation_are_exact`
  - `test_limits_one_eight_twenty_and_truncated_use_complete_authorized_corpus`
  - `test_provider_membership_is_openai_plus_optional_qwen_only`
  - `test_result_ids_targets_and_null_descriptions_are_exact`
  - `test_duplicate_logical_identity_or_invalid_catalog_fails_closed`
  - `test_projection_interface_has_no_body_summary_provenance_or_device_input`

  Replace each function body with concrete catalog/profile/backup fixtures and exact
  tuple/DTO assertions. Use `Shalini e\u0301 🌻` versus `SHALINI É` for NFC/casefold,
  duplicate profile labels with different UUIDs, and a randomized-looking valid
  `backh_v1_` handle. Assert returned labels keep the original combining sequence.
  The unknown-term case uses a populated four-source corpus and expects exact empty
  results/false truncation. The nonmatching-corpus case uses one eligible match and
  more than `limit` authorized nonmatches and expects only that match with
  `truncated=False`. The normalized-empty case uses a nonempty string made only of
  non-control Unicode whitespace and expects the exact original query echoed with
  `results=()` and `truncated=False`.

- [ ] **Step 2: Write catalog parity tests before production source**

  Assert all twelve route IDs/order and exact English/Hindi pairs from the design.
  Read `apps/admin/src/i18n.ts` as UTF-8 text and require each exact quoted
  `route.<key>` entry once in both locale objects; read `apps/admin/src/app.tsx` and
  require each exact `{id, labelKey}` pair once. Assert catalog construction rejects a
  non-exact defaults object and yields only OpenAI when Qwen is null, otherwise exact
  OpenAI/Qwen order regardless of `qwen.enabled`.

- [ ] **Step 3: Run pure/contract red**

  Run:

  ```bash
  .venv/bin/python -m pytest tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py -q --tb=short
  ```

  Before this command, add only callable scaffolds with the exact Task 2 signatures:
  frozen records perform exact type validation, `project_owner_search` returns
  `OwnerSearchView(query=filters.query, results=(), truncated=False)`, and
  `build_owner_search_catalog` returns the closed twelve-route catalog with OpenAI
  only. Expected: collection succeeds and the concrete Qwen, matching, order, ID,
  label, and truncation assertions fail. Do not count a missing module or symbol.

- [ ] **Step 4: Implement exact frozen records and catalog construction**

  Use dataclasses with `frozen=True, slots=True`; validate exact UUID/string/tuple and
  unique identities in `__post_init__`. Define the twelve canonical route-label
  triples once as immutable data in `services/owner_search.py`; both its catalog
  validation and `owner_search_catalog.py` use that same definition. Bootstrap
  constructs its frozen `_PHASE1_ROUTES` record tuple from those triples. This keeps
  pure validation independent of bootstrap and avoids duplicate canonical labels.
  Build providers with this exact rule:

  ```python
  providers = [OwnerSearchProviderLabel("openai", "OpenAI")]
  if provider_defaults.providers.qwen is not None:
      providers.append(OwnerSearchProviderLabel("qwen", "Qwen"))
  return OwnerSearchCatalog(routes=_PHASE1_ROUTES, providers=tuple(providers))
  ```

  Reconstruct `ProviderDefaultsDocumentV1` strictly before reading it; do not retain a
  mutable source or use readiness/evidence.

- [ ] **Step 5: Implement normalization, matching, ordering, and projection**

  Implement `_normalized(value)` as NFC, Unicode whitespace split/join, then
  `casefold()`. For routes evaluate English, Hindi, route ID, and space-separated route
  ID and keep the best tier. For every other class evaluate only its display label.
  If the normalized query is empty, return a strict view that echoes
  `filters.query` with `results=()` and `truncated=False`. Otherwise discard no-match
  tier 3 before any logical deduplication, limiting, or truncation calculation. Build
  sort keys for tiers 0–2 exactly `(tier, source_priority,
  normalized_returned_label, logical_identity_text)`, deduplicate by `(source,
  logical identity)`, slice the eligible set at `filters.limit + 1`, and construct
  strict DTOs with null descriptions and the exact ID/target table. Reject invalid
  exact input types rather than coercing.

- [ ] **Step 6: Run pure/contract green and scoped statics**

  Run:

  ```bash
  .venv/bin/python -m pytest tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py -q --tb=short
  .venv/bin/ruff format --check apps/core/src/tuntun_core/services/owner_search.py apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py
  .venv/bin/ruff check apps/core/src/tuntun_core/services/owner_search.py apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py
  .venv/bin/mypy --strict apps/core/src/tuntun_core/services/owner_search.py apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py
  ```

  Expected: all commands pass.

- [ ] **Step 7: Review and checkpoint**

  Review only the four Task 2 paths for corpus leakage, labels, ordering, and type
  coercion. When Git is later authorized by the owner, checkpoint with message
  `feat: define bounded owner search projection`.

---



## Binding design records and catalog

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
