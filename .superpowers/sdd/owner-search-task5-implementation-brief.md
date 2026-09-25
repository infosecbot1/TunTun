# Owner Search Task5 implementation requirements — RELEASED

Checkout: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition

Root accepted corrected staged patch b8070c3e/report6fb5972d after full independent
review2e19dec4 (root-read306ead), Spec/Quality PASS C0/I0/M0. Five exact frontend
before-copy comparisons034577 and hashes39a672 remain valid. Task5 is now RELEASED
only to /root/owner_search_task5_execute, including actual five-path source edits
and its installed-Node-only runtime. Root owns this brief. Task3 retains exclusive
Python/SQL ownership. These disjoint lanes may proceed concurrently; root and
reviewers stay source-only. No Python/SQL command/import/collection or backend
edit is permitted here. This expressly supersedes earlier general source-only
language for this one agent, not any live/browser/listener/install boundary.

## Exact task handoff

Task2 is source accepted. Task5 consumes only existing unchanged DTOs and closed
frontend routes and does not depend on Task3 implementation. Its five modified
files have exact Search before-copies under owner-search-before/, manifest
owner-search-before.sha256. Recheck all five before promotion. Actual Node resolves
to /opt/homebrew/bin/node; use the installed tree and direct commands below, not
pnpm/npm/npx install or package synchronization. No browser/listener launch.

The staged patch/report are owner-search-task5-staged-unit-tests.patch and
owner-search-task5-staged-unit-tests-report.md. Read the final source-review report
owner-search-task5-corrected-draft-independent-review.md before applying.
This payload contains only the two unit
test files; the E2E fixture is a separate required source update. Preserve genuine
Vitest RED output and all existing assertions before implementing. If an oracle
has a fixture/type problem, fix that specific problem with explanation; do not
weaken locale, exact-label, identity or click assertions to get a green result.

Use exact result_id keys in production; a duplicate-key diagnostic is only one
runtime witness, not proof against every conceivable wrong-key implementation.
Root and independent review must inspect the actual key expression. Console spies
must call through and be restored even if assertions throw. Route-result clicks
must assert a real transition or exact closed-target hash, including home.

Own exactly the five task paths below plus owner-search-task5-implementation-report.md,
any task-owned red evidence, final hash manifest and before-relative review packet
under .superpowers/sdd/. All edits/copies use apply_patch. Do not modify shared DTOs,
OpenAPI, CSS, dependencies, config, snapshots or unrelated tests. No Git/commit,
network/install/live/provider/device/VPN/credential/realDB actions. Do not launch
Playwright or Vite dev/preview; only the non-listening Vite build below is permitted.
Preserve and explicitly label the browser/a11y gate as held, not passed.

Run focused RED and complete authorized GREEN/static/build commands below. Record
all exact commands, terminal handles, warning output, five final SHA256 values and
fresh absolute Vite output directory. Do not suppress warnings or erase evidence.
Root/other agents will not run Node until your explicit terminal lane release.
Return DONE or DONE_WITH_CONCERNS for authorized source/runtime work, with browser
acceptance still pending; no full Task5/Search/Phase1/home-readiness acceptance claim.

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
