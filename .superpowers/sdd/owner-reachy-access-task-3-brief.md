### Task 3: Independent EN/HI operational views and final integration

**Files:**
- Modify `apps/admin/src/app.tsx`, `app.test.tsx`, `i18n.ts`, `i18n.test.ts`.
- Create `apps/admin/src/operational-status-cards.tsx` and `.test.tsx` for the
  two focused read-only cards.
- Modify synthetic fixtures in `tests/e2e/admin-api-fixtures.ts` and the normalized
  DOM snapshot `tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt`.

**Interfaces:** consume generated `ManagementViews["reachy"]` and `["access"]`.
Existing mutation callbacks and capability checks stay in `app.tsx`. No client or
backend changes belong to this task.

- [ ] Write actual DOM RED tests: Reachy facts remain visible while offline503;
  access facts remain visible while privacy503; degraded+closed shows both;
  null session/privacy says unknown; observation time has its correct label;
  EN/HI key completeness and existing mutation freshness/capability denial hold.
- [ ] Run focused Vitest RED. Render independent resource sections using existing
  ResourceMessage/style conventions. Branch each resource on its own status.
  Use localized state labels rather than raw codes, `common.unknown`-equivalent
  text for null, and observation disclaimer. Retain registry/capability/freshness
  gates for gesture/prompt/access/privacy buttons, never treating read success
  as mutation permission. Preserve privacy effect list when privacy is loaded.
- [ ] Migrate GET fixtures and intentional normalized DOM snapshots. Run focused
  GREEN, full `node node_modules/vitest/vitest.mjs run --config apps/admin/vite.config.ts`,
  TypeScript `node node_modules/typescript/bin/tsc --noEmit -p apps/admin/tsconfig.json`,
  full configured ESLint and private Vite build in a fresh mktemp directory.
- [ ] Obtain independent Task 3 review. Root runs one combined backend regression
  gate covering Tasks1/2 and integration, final generator checks/statics and
  preservation audit; freeze exact complete increment for final review.
- [ ] Final approval requires all component findings resolved, terminal tests,
  current hashes and no unexplained baseline change. Update spec/plan/ledger
  checkboxes only for proven work. Keep full Phase1/home goal active.

## Plan self-review and execution

Task1 owns contract/client/API files, Task2 owns runtime/reader/storage fixtures,
Task3 owns UI/i18n/DOM fixtures. Task2 source-bundle tests can overlap Task1; its
reader integration waits for accepted contract. Task3 waits for generated types.
There is no Git commit, new worktree, install or live-system step. The existing
linked worktree is verified; accepted prior suites are not restarted as baseline.
Continue subagent-driven execution under the user's speed/parallelism preference.
