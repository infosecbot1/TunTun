# Owner offline readiness Task 5 report

Status: DONE; five assigned paths frozen for independent spec/quality review. No commits. Task 1 remained frozen and was not revisited.

## Scope and implementation

Read the Task 5 brief first, the controlling design's global/public-contract/presentation constraints, and the contract-file-map UI table. Used the TDD and verification-before-completion workflow within the subagent implementer contract. No API client, generated contract, runtime, schema, or mutation-authority implementation was edited.

Changed only these assigned paths and this report:

- `apps/admin/src/operational-status-cards.tsx`
- `apps/admin/src/operational-status-cards.test.tsx`
- `apps/admin/src/app.tsx`
- `apps/admin/src/i18n.ts`
- `tests/e2e/phase1-management.spec.ts`

Added `OfflineStatusCard({view, locale, t})` using the generated-backed `ManagementViews["offline"]` type and existing card/field/timestamp conventions. Closed typed maps cover all three public states and all seven initialization states. English/Hindi copy exposes known/unknown privacy, initialization availability, separate ASR and response observation times, catalog version, and the explicit initialization-only limitation: no microphone/wake-word verification, future-turn guarantee, or prompt execution authority.

The card renders whenever the offline resource succeeds, independently of Reachy's resource result. Reachy's independent card remains unchanged. Existing paired-resource, capability, freshness, nonempty-registry, and prepared-action mutation controls are unchanged. Ready evidence adds no mutation authority. Both concrete typed offline fixtures now include all strict required fields and the nine canonical ordered prompt entries with exact display text; the legacy E2E fixture alias was renamed to `OwnerOfflineStatusView`.

## TDD evidence

Before any production UI edits, ran from `apps/admin`:

```text
node ../../node_modules/vitest/vitest.mjs run src/operational-status-cards.test.tsx --reporter=dot
Test Files  1 failed (1)
Tests       11 failed | 9 passed (20)
```

Exit 1. Intended failures reported no accessible article named `Offline speech initialization observation` (or its Hindi counterpart). Existing status/authority regressions and the Reachy-success independent case passed. New coverage includes all seven initialization states in both locales, unknown privacy, different ASR/response times, limitation copy, privacy-blocked status with successful initialization, and pending-then-error resource independence in both directions.

After implementing the card, the first focused run had 111 passes and one test-expectation failure: the shared English unknown label is `Unknown`, not lowercase `unknown`. Corrected only that expectation, retained the shared localization behavior, and added assertions for top-level localized status plus all nine prompt headings. One earlier focused command did not start because its cwd accidentally duplicated `Project_TunTun`; it was corrected without side effects.

## Final verification

Focused tests, cwd `apps/admin`:

```text
node ../../node_modules/vitest/vitest.mjs run src/operational-status-cards.test.tsx src/app.test.tsx src/i18n.test.ts --reporter=dot
Test Files  3 passed (3)
Tests       112 passed (112)
```

Full console run once, cwd `apps/admin`:

```text
node ../../node_modules/vitest/vitest.mjs run --reporter=dot
Test Files  15 passed (15)
Tests       430 passed (430)
```

Whole TypeScript and ESLint, cwd worktree root:

```text
node node_modules/typescript/bin/tsc --noEmit -p apps/admin/tsconfig.json
# exit 0, no output

node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src apps/admin/vite.config.ts tests/unit/admin tests/e2e tests/ui --max-warnings 0
# exit 0, no output
```

Created a private output directory with `mktemp -d /private/tmp/tuntun-offline-ui.XXXXXX`; then cwd `apps/admin`:

```text
node ../../node_modules/vite/bin/vite.js build --outDir /private/tmp/tuntun-offline-ui.ArLHME
vite v7.1.3 building for production...
45 modules transformed.
built in 698ms
```

Exit 0. Vite emitted only its expected warning that the private outDir is outside the project and will not be emptied. No override/deletion was used; build artifacts remain at the named private directory. Tests and TypeScript/ESLint emitted no warnings.

## Self-review and limits

Re-read the resulting card and entire Reachy/offline control block. The app edit only imports/renders the new card in the existing offline-success block; every mutation gate and prepared POST callback remains intact. Stale authority now explicitly disables both advertised gesture and prompt test buttons in the DOM regression. Pending/failed counterpart tests advertise both mutation paths and still assert neither button appears until the paired-resource condition is satisfied.

The UI consumes observations; it does not infer readiness from the prompt registry or start a probe. Unknown privacy remains visibly distinct from false/open. Both timestamps are rendered with the same locale-aware formatter but retain their distinct source values and labels. Canonical prompt presentation metadata is unchanged except for correcting the incomplete fixtures.

All execution was offline using existing tools and synthetic DOM fixtures. No Git commands/writes, installation/dependency change, browser/E2E execution, listener, network, real capture, provider, robot, database, credentials, or live runtime action occurred. The E2E fixture was typechecked/linted, not browser-executed. No screenshot or visual-browser claim is made. No known Task 5 correctness concern remains; independent review is required.

## Frozen SHA-256

```text
0bd07f9f19cf24a77aa743e2602b4c102a16deb3df1619188076d5cd869298a8  apps/admin/src/operational-status-cards.tsx
ef7b0ab2cc8ce12c7d688fc1170952192300ed7c6e395f10e559ac954d1f070a  apps/admin/src/operational-status-cards.test.tsx
af8558a9dd048c266570d64a1ae02e813b5391950cd86cc19847a81c53e8d729  apps/admin/src/app.tsx
335bf024aaa9fc3ecd31d0a454e42c7a0c5de49ff85204b7297493f3c55f7974  apps/admin/src/i18n.ts
aa2c6316f9f66921b170a754e521e1d808ebd4e512b64eada42e4b5c2bbfd2df  tests/e2e/phase1-management.spec.ts
```

## Root-review copy correction (supersedes two frozen hashes above)

Verified the review's two semantic observations against the lifecycle: a supported recognizer is also initially `unverified` at bind, and ASR observation timestamps accompany status transitions rather than only completed native checks. Updated assertions first, then corrected English/Hindi labels to neutral `Initialization not yet verified` / `आरंभीकरण अभी सत्यापित नहीं है` and `ASR status observed at` / `ASR स्थिति के अवलोकन का समय`.

Only `i18n.ts`, `operational-status-cards.test.tsx`, and this report changed for the correction. No card structure, authority control, Task 1 source, or Task 2 implementation was changed.

Witnessed RED before the copy fix, cwd `apps/admin`:

```text
DEBUG_PRINT_LIMIT=0 node ../../node_modules/vitest/vitest.mjs run src/operational-status-cards.test.tsx -t 'unverified|unknown privacy' --reporter=dot
Tests 3 failed | 17 skipped (20)
```

Failures explicitly showed the obsolete unsupported label and missing updated English/Hindi timestamp labels. After the translation-only fix:

```text
node ../../node_modules/vitest/vitest.mjs run src/operational-status-cards.test.tsx src/app.test.tsx src/i18n.test.ts --reporter=dot
Test Files 3 passed (3)
Tests 112 passed (112)
```

Repeated whole TypeScript and ESLint using the exact commands above: both exit 0, no output/warnings. The focused test session was polled to terminal completion (exit 0); no full-console or build rerun was required or performed for this copy-only correction.

Updated frozen SHA-256 for all five Task 5 paths:

```text
0bd07f9f19cf24a77aa743e2602b4c102a16deb3df1619188076d5cd869298a8  apps/admin/src/operational-status-cards.tsx
e4f2dc958d1537e1c8821bbba16a6418d54243dca1992501cd119024ea13a10d  apps/admin/src/operational-status-cards.test.tsx
af8558a9dd048c266570d64a1ae02e813b5391950cd86cc19847a81c53e8d729  apps/admin/src/app.tsx
a604182defec0d11446d1d2861fd4cb30dc54104e83889f2bece78d3024638af  apps/admin/src/i18n.ts
aa2c6316f9f66921b170a754e521e1d808ebd4e512b64eada42e4b5c2bbfd2df  tests/e2e/phase1-management.spec.ts
```

Correction DONE and frozen for review; no known remaining Task 5 correctness concerns.
