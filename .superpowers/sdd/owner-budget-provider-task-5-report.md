# Task 5 — independent English/Hindi budget and provider cards

## Status and scope

Implemented and independently approved at the component gate. Not installed/browser/home
acceptance. No Git writes, dependency/network/listener/browser/real-system actions.
Preserves existing card styles and server-prepared mutation facade; no backend,
generated schema, client validator or mutation authorization edits.

The read-only rendering lives in new provider-budget-cards.tsx, keeping request/
mutation orchestration in App. This small source organization choice and the
necessary legacy e2e fixture migration are reflected in the Task5 plan/brief.
Shared complete fixtures live under tests/unit/admin/provider-budget-fixtures.ts.

Budget/provider/search use independent readiness/error gates. A valid budget
remains visible and its existing authorized prepared-change path usable when the
provider GET fails. Provider evidence remains visible when budget GET fails.
Unknown totals never reach the currency formatter. Known recorded amounts with
unknown liability stay visible with an explicit warning. Freeze presence/invalid
state renders stopped even below cap. Recorded totals are not called an invoice.

Displays actual limits, settled/reserved/total amounts, accounting/freeze reason,
observation time separately from absent last-change time, provider configuration,
review evidence, exact route-specific price versions/digests, separate FX and
speech activation. Ready is explicitly stored administrative evidence, not live
provider health or authority to request. Qwen is the only supported toggle;
capability and fresh-owner gates still apply. Existing review and budget mutation
payloads/paths/flow remain unchanged. All new enum text has typed EN/HI mappings.

## TDD and regressions

Before production edits, root ran:

`node node_modules/vitest/vitest.mjs run src/app.test.tsx -t 'keeps a valid monthly budget visible|keeps provider evidence visible|renders unknown budget amounts|keeps recorded amounts distinct' --reporter=dot`

RED: 4 failed/75 skipped (session81289, previous implementation turn). Existing
combined-ready guard hid independent success; old provider-wide pricing field
access failed against the new exact GET shape. Supplemental RED selected malformed
freeze, toggle and Hindi cases: 3 failed/1 passed (26177). The initially passing
read-only case was strengthened to assert Qwen is actually visible, not hidden
with the whole page. Localization-key RED: missing evidence.current (63970).

The first GREEN attempt exposed test-only whitespace normalization (NBSP currency
matcher) and Hindi wording mismatch; assertions now match rendered normalized
currency and intended full translated sentence. Production amount behavior was
not changed to accommodate tests. Existing no-synthetic-data test used a singleton
error query, corrected to check every independent visible error after separation.

The e2e stale fixture now uses valid new contracts (80+5=85, stale gates mean
unavailable, actual OpenAI evidence plus disabled Qwen). An offline real-App/jsdom
test compares its full normalized900-character workspace reference and disabled
buttons to the existing text snapshot. It first failed against old text (63737);
only the stale entry's changed text/extra OpenAI review control was updated from
the observed DOM. This is a DOM text-reference check, not a real-browser run.
Existing e2e authentication/mutation assertions remain intact.

Coverage also checks English/Hindi unknown liability, malformed freeze, all three
actual price hashes/versions, FX, observation versus last change, no OpenAI toggle,
Qwen capability/freshness, unchanged review/enablement requests, and prepared
budget changes with failed provider status. i18n covers every new evidence,
availability, accounting, freeze state and all nine reason translations.

## Fresh final verification

From apps/admin:

- `node node_modules/vitest/vitest.mjs run --reporter=dot`
  ->406 passed/14 files,18.17s,exit0; session45084 TERMINAL. No warnings.
- Earlier covering App+i18n gate ->91 passed/2files (68591 TERMINAL), before
  the final budget-mutation test. Final full406 supersedes that narrower run.
- `node node_modules/vite/bin/vite.js build --outDir /private/tmp/tuntun-budget-ui-build.jsmOS9`
  ->44 modules,exit0 (33142 TERMINAL). Retained notice: outDir is outside root
  and will not be emptied. Directory newly allocated by mktemp; no server launched.

From worktree root:

- `node apps/admin/node_modules/typescript/bin/tsc --project apps/admin/tsconfig.json --noEmit`
  ->exit0 after all current UI/fixture/test edits.
- `node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src apps/admin/vite.config.ts tests/unit/admin tests/e2e tests/ui --max-warnings 0`
  ->exit0. Both final commands in42458 TERMINAL; earlier independent full runs
 74944/3806 also exit0 before final test-only additions.
- `git diff --check --` all nine Task5 paths ->exit0.

Current production sources were unchanged between build and final full test;
later changes were tests, shared synthetic fixtures and reference text only.
No claim that broader backend/Phase1 tests all pass: real-reader integration
and full increment acceptance remain open.

## Nine frozen review paths

- apps/admin/src/app.tsx
- apps/admin/src/app.test.tsx
- apps/admin/src/provider-budget-cards.tsx
- apps/admin/src/i18n.ts
- apps/admin/src/i18n.test.ts
- tests/unit/admin/provider-budget-fixtures.ts
- tests/e2e/providers-budget.spec.ts
- tests/e2e/admin-a11y-localization.spec.ts
- tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt

Root owns baseline-relative task-5-v1 packet/hash creation. The original306dirty
baseline is preserved; no rebase/commit/reset. Whole incremental preservation,
authenticated reader/route integration and final review remain required.

## Independent review and assertion follow-up

Reviewer `/root/owner_budget_ui_review` returned Spec compliant and Quality
Approved, with no Critical/Important findings, for the nine-path task-5-v1 packet.
All nine hashes matched during review. The one Minor observation was absent
direct assertions for the rendered FX source digest and rate; production already
rendered both. Root added those two visible-text assertions to the existing
provider-success/budget-failure test at app.test.tsx:1598. Focused verification
passed1/skipped84 (1151 TERMINAL exit0).

Root compared task-5-v1 and task-5-v2 packets: the sole source delta is those two
test assertions; all eight other hashes remain equal. The superseding frozen
packet is task-5-v2-diff.md/hash list. A fresh full admin run after that delta:

`node node_modules/vitest/vitest.mjs run --reporter=dot`

406 passed/14 files in13.02s, no warnings, session69902 TERMINAL exit0.
The final integrated reviewer will receive the Minor disposition and v2 packet.
