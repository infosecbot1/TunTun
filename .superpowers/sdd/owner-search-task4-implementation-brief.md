# Owner Search Task4 implementation requirements — RELEASED

Checkout: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition

Task3 is accepted/frozen after source reviewfd14c2e2 (root-read8944c5) and root
204-test regression2c3f04 plus scoped statics. Its four final source hashes are
unchanged25bc5d. Task4 is now RELEASED only to /root/owner_search_task4_execute,
which owns the seven listed paths and sole Python/SQL runtime. All other agents
and root remain source-only; no Node runtime is active. Root owns this brief.
Fresh seven-path before-copy comparisons25ed12 match; the added Task1 HTTP module
is preserved at owner-search-task4-before/test_owner_search_http.py (7d49b84b).

## Handoff facts and source-specific integration requirements

Prepared Step1 patch owner-search-task4-staged-composition-tests.patch (082accdb)
and report owner-search-task4-staged-composition-report.md (cdaecf33) were fully
root-readcd1066 and independently source-reviewed a64575dd, C0/I0/M0, root-read
d83fee. They are NOT promoted and all runtime remains NOT RUN. On actual release,
recheck five baseline hashes from that report and use this reviewed patch for the
composition RED. The future imports are monkeypatched raising=False to avoid a
missing-attribute false RED; the malformed fieldless document in the added negative
test is intentional, not a sixth fixture-migration target. Task3's final accepted
constructor/rollback evidence is recorded in owner-search-task3-root-verification.md
and its final four-file manifest. The staged Task4 patch itself remains unexecuted.

Task2 production is accepted at owner-search-task2-final.sha256 (1e63baea) and
remains frozen. Its pure unit test gained four M2 overflow cases in a root-only
follow-up (now84c091e8), all verified in204-test root gate; do not revert them.
Task1 connected HTTP test is accepted as real 503 RED,
not GREEN. Preserve its exact initial node and before-copy SHA7d49b84b. Task3's
accepted snapshot is owner-search-task3-final.sha256; do not modify those inputs.

The six preexisting Task4 paths have fresh Search before-copies under
owner-search-before/ and hashes in owner-search-before.sha256. The seventh path,
Task1's added HTTP module, has its own new Task4 before-copy recorded above.
Do not use a whole-branch diff to hide unrelated changes. No Git writes.

Shared ContractModel normalizes mapping strings to NFC. Task2 deliberately
preserves validated display-label bytes; Task3 must do the same. Extend the actual
HTTP four-class node with a decomposed profile label and compare JSON string
codepoints/UTF-8 bytes to the original plaintext, not an expected DTO helper that
normalizes it. This proves fidelity across all layers without changing DTOs.

The existing runtime fixture already reseals the owner and adult profile labels
with actual keys; its imported child-profile helper also creates a valid envelope.
Do not invent fixture repair absent a reproducible failure. In runtime tests,
creating/failed backup rows with valid null labels remain part of the fully checked
corpus but must not become candidates. Keep malformed FACE-consent and Overview
unavailable oracles intact. Remove only Search from the existing unavailable tuple.

All current Task3 tests and source are read-only after its acceptance; if a
new HTTP test exposes a reader defect, report it for a bounded fix rather than
silently expanding ownership. Installed .venv/private synthetic fixtures only;
no network/listener/browser, provider/device/credential, real DB or live tests.
In-process httpx.ASGITransport is the accepted connected HTTP harness and does not
open a listener. Future browser/listener acceptance remains held.

After release, own exactly the seven paths listed in the task below, plus
owner-search-task4-implementation-report.md and before/scaffold evidence artifacts.
Use apply_patch for edits and copies. TDD and exact gate commands below apply.
Use a fresh task-owned mypy cache when needed; preserve warnings rather than
silencing them. Report literal commands, handles, terminal results and final file
hashes; return sole-runtime ownership only after all exact handles are terminal.
No full Search, installed readiness or Phase1 completion claim.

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
