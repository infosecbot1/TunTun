# Owner Search Task1 implementation release

Checkout: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition

Read this first: these are your requirements with the exact values to use. This
is the first executed task of the accepted Owner Search plan, after approval source
acceptance in owner-approval-source-acceptance.md. Root created thirteen exact
before-copies and a fresh manifest owner-search-before.sha256 SHA256
cef9fe9e0de8351bb62e88978cba2b7d6b7c74ca324467ba872c72eed7559ad5;
all thirteen copies compare equal and seven planned new files are absent222a51/447c96.

## Ownership and release

Own ONLY tests/integration/test_owner_search_http.py and
.superpowers/sdd/owner-search-task1-implementation-report.md. Use apply_patch.
Promote the complete independently reviewed staged test
.superpowers/sdd/owner-search-task1-staged-test.py, SHA256
7d49b84ba6d3cf3cf29f65f6a856ce5c4c1d3689722b1bd431518e604d3e8cfa.
Source review is owner-search-task1-draft-review.md, C0/I0/M0, not runtime evidence.
Preserve its assertion/production fixture/login/nonce/cleanup semantics.
Repair a demonstrated fixture issue in your owned test only if needed; escalate
if any imported production/test/config module would need modification.

You now own SOLE Python/SQL runtime for this task. Root and draft agent are text
only. Run the exact single node below, await the actual terminal, and report its
handle and output. Also run installed Ruff check and format --check on your one
new test. No production implementation, other tests, installs, dependency sync,
Git actions, network/listeners/browser, live/robot/VPN/provider/credentials or real
DB access. Only existing installed venv/private synthetic migrated SQLCipher.
No commit (standing user scope overrides template). Do not poll old root handles.

Full report must include changed paths, exact commands, handles/terminal outputs,
warnings, fixture failures distinguished from genuine RED, final test SHA256,
self-review and explicit runtime lane release after all your handles terminal.
Task1 is expected to finish RED; GREEN belongs to Task4, not this task. Never
change expected200/results or weaken cleanup to make the placeholder pass.
Return DONE/DONE_WITH_CONCERNS/NEEDS_CONTEXT plus report path, short result.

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
