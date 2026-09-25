# Owner Search Task1 — isolated draft authoring only

2026-09-22. This is non-executed preparation, not implementation release or Task1 acceptance. The controlling plan's acceptance prerequisite remains intact. Root still owns current owner-approval runtime and all production/test files are frozen.

Allowed output ONLY:
- .superpowers/sdd/owner-search-task1-staged-test.py (draft text for future tests/integration/test_owner_search_http.py; not on current test/import path)
- .superpowers/sdd/owner-search-task1-staging-report.md

No imports, Python, tests, compilation, collection, SQL, Node, network/browser/listener/install/credentials/live/Git writes. Shell text reads/searches allowed. Use apply_patch. Do not create/edit actual tests/ or apps/ paths or plans. Mark every test result NOT RUN. This draft can be installed only after root accepts the existing approval increment and captures the next fresh baseline. Drafting does not replace TDD: actual real503 RED must still execute before any OwnerSearch product implementation.

Read .superpowers/sdd/owner-search-task1-fixture-preflight.md in full for precise existing fixture/source seams. Implement exact test content, not pseudocode or missing helpers. Use concrete actual production/passkey/DPoP paths, genuine generated synthetic P256 credentials, exact query-bearing htu and nonce update on everyresponse, exception-safe owned cleanup. Existing code must be read directly for signatures. Self-review fixture correctness against requirements, report source assumptions and no execution. No new publicdesign.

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
