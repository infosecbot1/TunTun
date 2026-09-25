# Owner Search Task5 unit-test patch preparation only

Checkout: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition

Prepare only a reviewable patch for the future frontend unit-test RED while
Task2 owns sole runtime and Task3's source-only drafts proceed independently.
Own ONLY .superpowers/sdd/owner-search-task5-staged-unit-tests.patch and
.superpowers/sdd/owner-search-task5-staged-unit-tests-report.md. Write viaapply_patch.
Do NOT edit any actual apps/tests/config/package/dependency path. No production
UI implementation anywhere. No Python/Node/import/collection/lint/typecheck/test/
SQL/runtime/install/Git/network/browser/listener/live/device/credential actions.
Shell source reads and hashes allowed. This is authoring UNEXECUTED, not RED/GREEN.

The patch should be in apply_patch format, targeting ONLY
apps/admin/src/app.test.tsx and apps/admin/src/i18n.test.ts. Use small contextual
hunks against current source; no wholesale rewrite, no unrelated fixture edits.
Implement concrete tests for Task5 Step1 below: independent exact twelve-route x
bothlocale matrix using poisoned server label; exact Unicode profile label,
route/record closed-targetclicks, duplicate labels with distinct resultIDs, pending
and empty copy rendered inbothlocales, and direct i18n copy/parity assertions.
Where React-key identity needs a rerender/reordering witness, use actual DOM/state
behavior or a bounded console.error spy, not reading implementation source.
No deriving expected table from production routes. Do not export privatecomponent
or add methods toproduction for tests; use existing App/AdminClient fixtures.

The existing search unitfixture at app.test.tsx1736 uses synthetic device content.
Adapt that one fixture to existing Phase1 record/route behavior if needed in your
patch, not unrelatedtests. Do not editE2E; its later Step5 is context only. Fixtures
are fake HTTP port inputs for UI tests, not claims of backend or hardware behavior.
Use existing installed types andlocale keys, preserving strict semantics.

Report exact base SHA256 of the TWO actual sourcefiles, patchhash, testcoverage,
concrete assumptions and promotioninstructions. All runtime NOTRUN. Otheragents
will not modify these actual frontend files while you draft. Root must review and
later promote/run the patch against exact checked base bytes before implementation.
No Task5acceptance. Return short status/reportpath/hash. Ask root if a test requires
scope expansion; no major design decisions.

## Task5 context and exact requirements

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



## Exact independent route expectation table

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
