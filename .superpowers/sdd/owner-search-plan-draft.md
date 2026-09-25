# Phase 1 Owner Search Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the registered Owner Search 503 placeholder with a real, bounded,
owner-authorized four-source search and a truthful English/Hindi presenter.

**Architecture:** A search-specific SQLCipher reader takes one rollback-only UoW
snapshot of the complete bounded active-profile and household-backup corpora; it does
not compose public paged readers. A frozen bootstrap catalog supplies the exact route
and configured-provider labels. A pure projector performs normalization, matching,
ordering, deduplication, limiting, and DTO construction; the admin presenter localizes
route hits from the closed target ID and preserves record labels exactly.

**Tech Stack:** Python 3.12, Pydantic v2 owner DTOs, SQLAlchemy/SQLCipher async UoW,
AES-GCM-backed existing profile/backup codecs, pytest/pytest-asyncio, React 19,
TypeScript 5.9, Vitest/Testing Library, Playwright, Ruff, mypy, ESLint.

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

---

## File map

**Create**

- `apps/core/src/tuntun_core/services/owner_search.py` — frozen catalog/candidate
  records plus pure matching/ranking/result projection.
- `apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py` — exact twelve-route
  bilingual catalog and immutable OpenAI/optional-Qwen observation.
- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py` — production
  owner-authorized same-UoW reader, crypto/token projection, and lifecycle fences.
- `tests/unit/api/test_owner_search_projection.py` — pure normalization, corpus,
  order, ID, target, and truncation matrix.
- `tests/contract/test_owner_search_catalog.py` — route/provider catalog validation and
  byte-for-byte English/Hindi UI parity.
- `tests/integration/storage/test_owner_search_views.py` — real SQL/auth/crypto/token,
  overflow, corruption, atomicity, time, and cancellation matrix.
- `tests/integration/test_owner_search_http.py` — real passkey-authenticated production
  composition, registration-versus-health, route validation, and final fences.

**Modify**

- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py` — add
  sixteen-plus-sentinel active-profile search enumeration through the existing parser.
- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py` — add
  256-plus-sentinel whole-household enumeration through the existing parser.
- `apps/core/src/tuntun_core/bootstrap/owner_read_views.py` — build the immutable
  catalog/reader and replace only `owner_search_reader=unavailable`.
- `tests/unit/api/test_owner_read_composition.py` — assert exact search dependency
  identity and preserve unavailable web-search-status/audit slots.
- `tests/integration/storage/test_owner_read_runtime.py` — remove only search from
  the unavailable inventory, prove real healthy empty binding, and preserve corrupt
  FACE/Overview behavior.
- `tests/integration/storage/test_owner_profile_results.py` — replace only its
  fieldless provider-defaults fixture with a fully valid synthetic document.
- `tests/integration/storage/test_owner_profile_mutations.py` — same mandatory
  provider-defaults fixture migration; this helper is reused by direct HTTP callers.
- `tests/integration/storage/test_owner_memory_mutations.py` — same mandatory
  provider-defaults fixture migration; its helper is reused by approval HTTP.
- `apps/admin/src/app.tsx` — localize route hits from `target_route`, preserve record
  labels, key by result ID, and keep closed-target navigation.
- `apps/admin/src/app.test.tsx` — route localization, exact record label, click, and
  unavailable/empty behavior.
- `apps/admin/src/i18n.ts` — corpus-neutral English/Hindi pending and empty copy.
- `apps/admin/src/i18n.test.ts` — exact new copy and route-catalog parity assertions.
- `tests/e2e/admin-a11y-localization.spec.ts` — use a Phase 1 route/profile result and
  verify Hindi/narrow/forced-colors/200%-zoom presentation.

The API DTOs, route module, generated OpenAPI YAML, generated TypeScript client, and
database migrations are read-only inputs. The following unchanged tests are read/run
compatibility gates because they call the modified read builder or its parent runtime:

- `tests/integration/api/test_owner_app_composition.py`;
- `tests/integration/test_owner_overview_http.py`;
- `tests/integration/test_owner_offline_http.py`;
- `tests/integration/test_owner_privacy_http.py`;
- `tests/integration/test_owner_reachy_access_http.py`;
- `tests/integration/test_owner_provider_budget_http.py`; and
- `tests/unit/api/test_owner_profile_composition.py`.

The fake app-composition port already covers route delegation and needs no production
fixture edit. If implementation discovers that any read-only input must change, stop
and request scope review instead of silently expanding this plan.

---

### Task 1: Capture the connected production-composition red

**Files:**

- Create: `tests/integration/test_owner_search_http.py`

**Interfaces:**

- Consumes: `build_owner_read_ports` and `create_owner_app` with their exact keyword
  dependency sets, plus the real
  passkey-login/DPoP helpers already used by
  `tests/integration/test_owner_overview_http.py`, and the existing public
  `GET /api/v1/search?query=<text>&limit=<1..20>` route.
- Produces: a fixture that creates one actual owner session and can issue a signed GET
  for an arbitrary exact path; later tasks extend the same file without replacing the
  authentication path.

- [ ] **Step 1: Write the connected failing test against current composition**

  Build the runtime with the real production owner auth and `build_owner_read_ports`,
  seed the owner's encrypted label as `Synthetic owner`, and send a correctly signed
  `GET /api/v1/search?query=Home&limit=8`. The assertion is:

  ```python
  async def test_authenticated_production_owner_search_is_available(search_runtime: Runtime) -> None:
      response = await search_runtime.signed_get("/api/v1/search?query=Home&limit=8")
      assert response.status_code == 200, response.text
      assert response.headers["cache-control"] == "no-store"
      assert response.json() == {
          "query": "Home",
          "results": [
              {
                  "result_id": "route:home",
                  "kind": "route",
                  "label": "Home",
                  "target_route": "home",
                  "description": None,
              }
          ],
          "truncated": False,
      }
  ```

  The fixture must finish passkey login before calling search, update its DPoP nonce
  from every response, and in `finally` release the production lease and close the UoW
  factory while preserving primary/secondary cleanup failures. It must not import a
  not-yet-created search module.

- [ ] **Step 2: Run the single node and record genuine red**

  Run:

  ```bash
  .venv/bin/python -m pytest tests/integration/test_owner_search_http.py::test_authenticated_production_owner_search_is_available -q --tb=short
  ```

  Expected: one assertion failure because the real composed route returns current
  `503 owner_read_unavailable`; fixture/login/import/setup succeeds. Any earlier error
  is repaired before this red is accepted.

- [ ] **Step 3: Freeze the red test bytes and record its hash/output handle**

  Do not weaken the expected 200/result to match the placeholder. Keep this test red
  until Task 4 binds the real reader.

---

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

### Task 4: Bind the reader and turn connected HTTP red green

**Files:**

- Modify: `apps/core/src/tuntun_core/bootstrap/owner_read_views.py`
- Modify: `tests/unit/api/test_owner_read_composition.py`
- Modify: `tests/integration/storage/test_owner_read_runtime.py`
- Modify: `tests/integration/storage/test_owner_profile_results.py`
- Modify: `tests/integration/storage/test_owner_profile_mutations.py`
- Modify: `tests/integration/storage/test_owner_memory_mutations.py`
- Modify: `tests/integration/test_owner_search_http.py`

**Interfaces:**

- Consumes: Task 2 `build_owner_search_catalog`, Task 3 `SqlOwnerSearchReader`, and the
  already-supplied `provider_budget_read_sources.provider_defaults`.
- Produces: `OwnerReadPorts.owner_search_reader` bound to the one real reader while
  `search_status_reader` and `audit_list_reader` remain their existing unavailable
  slots.

- [ ] **Step 1: Extend composition tests before binding**

  Add a monkeypatched `_Search` constructor recording exact dependency identities and
  a `.search` method. Assert it receives household, factory, clock, keys, the same
  production authority service, and the exact catalog built from the same provider
  defaults. Assert `reads.owner_search_reader.__self__` is the `_Search` instance;
  provider list and search readers remain different objects; search-status/audit still
  raise `owner_read_source_unavailable`. Assert the reader receives the identical
  installed `keys` object and exact validated catalog. Add rejection tests for split
  authority and malformed provider defaults before search construction; there is no
  second key argument against which to invent a copied-key mismatch.

  Replace only the five existing fieldless
  `ProviderDefaultsDocumentV1.model_construct()` fixture values named in the file map
  with a fully valid strict synthetic document (OpenAI required, Qwen absent). Keep
  runtime identity/price/activation stubs and every unrelated assertion unchanged.
  Define the value locally in each existing helper—do not introduce a transitive test
  import—using this exact payload:

  ```python
  ProviderDefaultsDocumentV1.model_validate(
      {
          "schema_version": "tuntun.provider-defaults.v1",
          "budget": {
              "timezone": "Asia/Singapore",
              "soft_limit_micros_sgd": 100_000_000,
              "hard_limit_micros_sgd": 150_000_000,
              "reservation_expiry_seconds": 300,
          },
          "providers": {
              "openai": {
                  "sdk_retries": 0,
                  "telemetry_enabled": False,
                  "dedicated_project_required": True,
                  "provider_hard_limit": {
                      "currency": "USD",
                      "interval": "provider_month",
                      "maximum_threshold_micros_usd": 100_000_000,
                      "enforcement_status": "enforcing",
                      "runtime_admin_key_forbidden": True,
                  },
              },
              "qwen": None,
          },
      },
      strict=True,
  )
  ```

  In `test_owner_read_runtime.py`, remove search from the unavailable tuple, assert
  the concrete production search binding and healthy empty search, and preserve the
  existing corrupt FACE consent and Overview `503` witnesses byte-for-byte in
  behavior.

- [ ] **Step 2: Run composition red**

  Run:

  ```bash
  .venv/bin/python -m pytest tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py -q --tb=short
  ```

  Expected: new exact search-binding/healthy-runtime assertions fail while the valid
  provider-default fixture migrations and prior non-search nodes pass.

- [ ] **Step 3: Bind the catalog and reader**

  Construct the catalog once after all existing composition identity/source checks,
  construct `SqlOwnerSearchReader` with exact shared dependencies, and replace only:

  ```python
  owner_search_reader=search_reader.search,
  ```

  Do not call `provider_budget_reader.providers`, add a container argument, alter the
  capability path tuple, or bind web-search status.

- [ ] **Step 4: Expand real HTTP behavior**

  Keep Task 1's exact connected node and add:

  - `test_authenticated_search_returns_all_eligible_source_classes`
  - `test_normalized_empty_query_returns_exact_empty_200`
  - `test_registered_capability_remains_true_when_search_health_returns_503`
  - `test_noncanonical_duplicate_unknown_or_body_query_never_calls_reader`
  - `test_corrupt_source_returns_no_store_503_without_partial_json`
  - `test_revoked_rotated_or_expired_owner_cannot_publish_search`
  - `test_route_layer_final_revalidation_rejects_late_context_change`
  - `test_web_search_status_remains_a_separate_unavailable_port`

  The four-class node seeds/matches route, profile, provider, and backup labels in one
  response; it asserts no `device` result and null descriptions. The registration test
  obtains capabilities and asserts `owner_search_available=True`, then injects a
  source failure and asserts search 503. The normalized-empty node sends a query whose
  decoded value is exactly `" \u3000 "` and asserts HTTP 200, that exact original
  query in JSON, empty results, and `truncated=False`. The invalid-query
  parameterization separately includes `limit=08`, `limit=0`, `limit=21`, duplicate
  query/limit, unknown fields, a zero-length query, a control-character query, and a
  GET body.

- [ ] **Step 5: Run connected and full HTTP green**

  Run:

  ```bash
  .venv/bin/python -m pytest tests/integration/test_owner_search_http.py::test_authenticated_production_owner_search_is_available -q --tb=short
  .venv/bin/python -m pytest tests/integration/test_owner_search_http.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/api/test_owner_app_composition.py -q --tb=short
  ```

  Expected: the original genuine 503 red is now 200; all commands pass.

- [ ] **Step 6: Run Python focused aggregate and statics**

  Run:

  ```bash
  .venv/bin/python -m pytest tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py tests/integration/storage/test_owner_search_views.py tests/integration/test_owner_search_http.py tests/unit/api/test_owner_read_composition.py tests/unit/api/test_owner_profile_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/test_owner_approval_http.py tests/integration/test_owner_overview_http.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_privacy_http.py tests/integration/test_owner_reachy_access_http.py tests/integration/test_owner_provider_budget_http.py tests/integration/api/test_owner_app_composition.py tests/contract/test_owner_admin_dtos.py -q --tb=short
  .venv/bin/ruff format --check apps/core/src/tuntun_core/services/owner_search.py apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py tests/integration/storage/test_owner_search_views.py tests/integration/test_owner_search_http.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_memory_mutations.py
  .venv/bin/ruff check apps/core/src/tuntun_core/services/owner_search.py apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py tests/integration/storage/test_owner_search_views.py tests/integration/test_owner_search_http.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_memory_mutations.py
  .venv/bin/mypy --strict apps/core/src/tuntun_core/services/owner_search.py apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py
  ```

  Expected: all commands pass.

- [ ] **Step 7: Review and checkpoint**

  Independently review registration/health separation, exact dependency identity,
  route final revalidation, and HTTP failure mapping. When Git is later authorized,
  checkpoint with message `feat: compose production owner search`.

---

### Task 5: Make the admin presenter locale-correct and Phase 1 truthful

**Files:**

- Modify: `apps/admin/src/app.tsx`
- Modify: `apps/admin/src/app.test.tsx`
- Modify: `apps/admin/src/i18n.ts`
- Modify: `apps/admin/src/i18n.test.ts`
- Modify: `tests/e2e/admin-a11y-localization.spec.ts`

**Interfaces:**

- Consumes: existing `OwnerSearchView`, closed `RouteId`, `routes` catalogue, and
  `Translate` function.
- Produces: localized route-result display, exact non-route label display, generic
  truthful pending/empty copy, and unchanged closed-target navigation.

- [ ] **Step 1: Write presenter red tests**

  Parameterize all twelve closed route IDs across both English and Hindi. For each
  result supply a deliberately incorrect/poisoned server `label`, then assert the
  visible button uses the exact locale label from the existing `routes` catalogue
  and never displays the supplied server label. The test parameter table contains
  the exact twelve English/Hindi label pairs from the design and is not derived from
  the implementation's `routes` array, so a swapped presenter mapping fails. This is
  a 12-by-2 presenter matrix, not merely translation-file parity. Add a decomposed
  Unicode profile label and assert it is rendered byte-for-byte. Assert route and
  record clicks use their returned closed targets, repeated labels with different
  `result_id` values render as distinct items, and pending/empty English and Hindi
  copy contains no claim that devices were searched.

- [ ] **Step 2: Run Vitest red**

  From `apps/admin`, using only the installed dependency tree, run:

  ```bash
  node ../../node_modules/vitest/vitest.mjs run src/app.test.tsx src/i18n.test.ts
  ```

  Expected: route localization and truthful-copy assertions fail; existing tests
  remain otherwise green.

- [ ] **Step 3: Implement presenter localization and stable identity**

  Derive the route label key from the existing `routes` catalogue by
  `target_route`—for example, a total helper that searches that array and fails on an
  impossible missing closed route. Do not add a parallel object, switch, or other
  duplicate route-ID-to-message-key mapping. In `SearchResults`, compute display text
  as `t(derivedRoute.labelKey)` only when `result.kind === "route"`; otherwise use
  `result.label` exactly. Render `result.description` only when non-null and use
  `result.result_id` as the list key. Keep `onSelect(result.target_route)` unchanged.

- [ ] **Step 4: Replace only pending/empty copy in both locales**

  Use exact corpus-neutral values:

  ```text
  en shell.searchPending = Searching the owner console…
  en shell.searchEmpty = No matches found.
  hi shell.searchPending = मालिक कंसोल में खोज की जा रही है…
  hi shell.searchEmpty = कोई मिलान नहीं मिला।
  ```

  Keep unavailable/result labels and every locale key unchanged.

- [ ] **Step 5: Update the narrow localization E2E fixture**

  Replace its synthetic device result with a route result whose server label is
  English and target is `privacy-access`; assert the Hindi catalogue label is visible,
  usable by keyboard, and remains within 320px/200%-zoom/forced-colors bounds. Add a
  second `kind="owner_record"` profile result with
  `result_id="owner_record:profile:00000000-0000-4000-8000-000000000001"`, target
  `people-identity`, exact label `शालिनी e\u0301 🌻`, and null description; assert the
  exact mixed-script label remains unchanged. Do not invent a Phase 1 device alias.

- [ ] **Step 6: Run authorized frontend green and static gates**

  From `apps/admin`, run:

  ```bash
  node ../../node_modules/vitest/vitest.mjs run src/app.test.tsx src/i18n.test.ts src/api/owner-console-client.test.ts
  ```

  From the worktree root, run:

  ```bash
  node node_modules/typescript/bin/tsc --noEmit -p apps/admin/tsconfig.json
  node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src apps/admin/vite.config.ts tests/unit/admin tests/e2e tests/ui --max-warnings 0
  ```

  In the same shell, return to the worktree root, allocate and record a fresh build
  directory, enter `apps/admin`, run Vite with that exact absolute directory, and
  return to the worktree root. Do not reuse `apps/admin/dist`:

  ```bash
  owner_search_build_dir=$(mktemp -d /private/tmp/tuntun-owner-search-build.XXXXXX)
  cd apps/admin
  node ../../node_modules/vite/bin/vite.js build --config vite.config.ts --outDir "$owner_search_build_dir"
  cd ../..
  ```

  Expected: all commands pass with no localization, lint, type, or build error and no
  tracked input mutation. The execution report records the exact temporary directory
  returned by `mktemp -d`.

- [ ] **Step 7: Hold and later run the required browser/listener gate**

  Browser/listener execution is not authorized by this planning task. After the owner
  separately releases that boundary, run from `apps/admin` with the installed local
  Playwright CLI and no dependency installation:

  ```bash
  node ../../node_modules/@playwright/test/cli.js test ../../tests/e2e/admin-a11y-localization.spec.ts
  ```

  Expected: the updated Phase 1 route/profile search case passes at 320px, Hindi,
  200% zoom, forced colors, reduced motion, keyboard selection, and with no horizontal
  overflow or accessibility finding. Until this command is authorized and terminal,
  the browser/a11y portion of Owner Search acceptance remains explicitly pending.

- [ ] **Step 8: Review and checkpoint**

  Review the five Task 5 paths for server-label trust, localization parity, exact
  record-label preservation, truthful feature claims, React identity, and navigation.
  When Git is later authorized, checkpoint with message
  `feat: localize owner search route results`.

---

### Task 6: Final verification and evidence freeze

**Files:**

- Verify: every source/test path in the file map.
- No generated-file modification is expected.

**Interfaces:**

- Consumes: Tasks 1-5 frozen bytes.
- Produces: final command outputs, exact path hashes, and an independent Owner Search
  acceptance packet; no additional feature behavior.

- [ ] **Step 1: Re-run the complete Python behavior set once on final bytes**

  Run:

  ```bash
  .venv/bin/python -m pytest tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py tests/integration/storage/test_owner_search_views.py tests/integration/test_owner_search_http.py tests/unit/api/test_owner_read_composition.py tests/unit/api/test_owner_profile_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/test_owner_approval_http.py tests/integration/test_owner_overview_http.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_privacy_http.py tests/integration/test_owner_reachy_access_http.py tests/integration/test_owner_provider_budget_http.py tests/integration/api/test_owner_app_composition.py tests/contract/test_owner_admin_dtos.py tests/integration/storage/test_owner_metadata_views.py tests/integration/storage/test_owner_backup_views.py -q --tb=short
  ```

  Expected: all tests pass with no warnings attributable to this increment.

- [ ] **Step 2: Re-run authorized frontend behavior once on final bytes**

  From `apps/admin`, run:

  ```bash
  node ../../node_modules/vitest/vitest.mjs run src/app.test.tsx src/i18n.test.ts src/api/owner-console-client.test.ts
  ```

  From the worktree root, run TypeScript and ESLint, then in the same shell allocate
  and record a fresh build directory, enter `apps/admin`, run Vite against that exact
  absolute directory, and return to the worktree root:

  ```bash
  node node_modules/typescript/bin/tsc --noEmit -p apps/admin/tsconfig.json
  node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src apps/admin/vite.config.ts tests/unit/admin tests/e2e tests/ui --max-warnings 0
  owner_search_build_dir=$(mktemp -d /private/tmp/tuntun-owner-search-final-build.XXXXXX)
  cd apps/admin
  node ../../node_modules/vite/bin/vite.js build --config vite.config.ts --outDir "$owner_search_build_dir"
  cd ../..
  ```

  Expected: all commands pass and the execution report records the exact fresh build
  directory. The Playwright command from Task 5 remains a separately authorized
  required acceptance gate, not an implied part of this offline step.

- [ ] **Step 3: Verify format, lint, strict typing, and unchanged generated contract**

  Run the scoped path lists from Tasks 4 and 5, then:

  ```bash
  .venv/bin/python scripts/generate_openapi.py --check
  .venv/bin/ruff format --check apps/core/src/tuntun_core/services/owner_search.py apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py tests/integration/storage/test_owner_search_views.py tests/integration/test_owner_search_http.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_memory_mutations.py
  .venv/bin/ruff check apps/core/src/tuntun_core/services/owner_search.py apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py tests/integration/storage/test_owner_search_views.py tests/integration/test_owner_search_http.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_memory_mutations.py
  .venv/bin/mypy --strict apps/core/src/tuntun_core/services/owner_search.py apps/core/src/tuntun_core/bootstrap/owner_search_catalog.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py apps/core/src/tuntun_core/bootstrap/owner_read_views.py
  ```

  Expected: generator reports current output and every static command passes. If the
  generator changes OpenAPI/client bytes, stop: that contradicts the no-contract-change
  design and requires investigation rather than accepting generated drift.

- [ ] **Step 4: Freeze and inspect exact hashes**

  Hash every file in the map, record the genuine connected red and final green command
  handles, and freeze all bytes before independent spec and quality review. Do not edit
  while any consuming final gate is running.

- [ ] **Step 5: Hand off an independent Owner Search acceptance packet**

  Keep the already accepted owner-approval/reader/closure Task 7 inventory immutable.
  Produce a separate Owner Search manifest containing every path in this plan, the
  connected RED, focused GREENs, final Python/frontend/statics/generator results, the
  held-or-terminal Playwright disposition, warnings, and exact hashes. Root may add
  this increment to a later global Phase 1 gate only after independent acceptance; it
  is not retroactively part of the unfinished approval increment.

## Plan self-review

- **Spec coverage:** Tasks 2-5 cover every design section: immutable catalog, complete
  same-UoW enumeration, pure projection, token security, authority/time/exit fences,
  composition/health semantics, UI localization, and negative corpus boundaries.
- **Behavioral TDD:** Task 1 supplies a genuine real-composition 503-to-200 red with no
  new-module import dependency. Each later task adds a narrower failing matrix before
  implementation and a named green command afterward.
- **Type/interface consistency:** The catalog/candidate/projector names produced in
  Task 2 are consumed unchanged in Tasks 3-4; the existing `OwnerSearchReader`
  callable shape and public DTOs remain unchanged.
- **Scope:** no migration, public DTO, generated client, new source class, device alias,
  index, cache, or unrelated refactor is included.
- **Completeness:** full-corpus tests explicitly cross the public 100-row backup page;
  overflow sentinel, malformed non-result row, partial-fallback prohibition,
  cancellation, exit, token, unknown/nonmatching/normalized-empty queries, the full
  twelve-route-by-two-locale presenter matrix, and registration-versus-health cases
  are all named.
- **Existing-caller coverage:** Task 4 migrates every real-composition fixture that
  supplied a fieldless provider-defaults document, updates the runtime's search-only
  unavailable expectation, and runs every unchanged direct read-builder/parent-runtime
  caller plus both consumers of reused fixture helpers while preserving fake
  app-composition compatibility.
- **Execution-boundary coverage:** Python uses installed `.venv` entrypoints; offline
  frontend gates use installed Node modules and a fresh external Vite output. The
  required Playwright browser/listener gate is explicit but cannot be reported as run
  without its separate authority.
- **Placeholders:** every task names exact paths, interfaces, node intent, commands,
  and expected outcomes; no unresolved implementation choice remains.
- **Authority:** no new major privacy or authority decision is required. Any need to
  expose another class/field or alter public/schema boundaries is an explicit stop
  condition, not an implementation convenience.
