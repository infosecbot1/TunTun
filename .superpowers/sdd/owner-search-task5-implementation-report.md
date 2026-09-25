# Owner Search Task 5 frontend implementation report

Date: 2026-09-22

Status: **DONE_WITH_CONCERNS** for the authorized source and installed-Node lane.
The only concern is the intentionally held browser/listener accessibility gate.
This report does not claim full Task 5, Search, Phase 1, browser/a11y, release, or
home-readiness acceptance.

## Scope and implementation

Exactly the five owned Task 5 paths were changed:

- `apps/admin/src/app.tsx`
- `apps/admin/src/app.test.tsx`
- `apps/admin/src/i18n.ts`
- `apps/admin/src/i18n.test.ts`
- `tests/e2e/admin-a11y-localization.spec.ts`

The two reviewed unit-test changes were promoted only after all five frozen
before-copies and the accepted patch/report hashes matched. RED was then observed
before production or E2E source changed.

The production presenter now derives route labels by finding `target_route` in
the existing `routes` catalogue, fails if a closed route is impossibly absent,
uses `t(derivedRoute.labelKey)` only for route results, and leaves non-route
`result.label` bytes untouched. Its actual React expression is
`key={result.result_id}`. The selection callback remains
`onSelect(result.target_route)`, and descriptions render only when non-null.

Self-review found one production route catalogue only: the existing `routes`
array. No switch, object, or second route-ID-to-message-key map was added.

The four pending/empty locale values exactly match the brief. The narrow E2E source
fixture contains an English-labelled route result targeting `privacy-access`
and the exact decomposed profile label `शालिनी e\u0301 🌻`; it asserts Hindi
route presentation, rejects the server English label, checks the profile text
without NFC substitution, retains keyboard selection, horizontal-overflow, 200%
zoom, 320px, forced-colors, reduced-motion, and axe assertions.

## RED evidence

Exact command from `apps/admin`:

```text
node ../../node_modules/vitest/vitest.mjs run src/app.test.tsx src/i18n.test.ts
```

Terminal session `4211`, chunks `c7dbad` and `6c3c11`, exited `1`.
Result: 2 files failed; 28 failed and 114 passed. Failures were the intended
route-label trust, repeated-label key diagnostic, and pending/empty copy behavior.
The raw outcome and representative output are preserved in
`.superpowers/sdd/owner-search-task5-red-evidence.md`
(SHA-256 `eccba27a1336434ef607e073a6423db3b49cd41286a8765efb0bb77409fd1ee3`).

## Authorized GREEN/static/build execution

Initial post-implementation execution:

- `node ../../node_modules/vitest/vitest.mjs run src/app.test.tsx src/i18n.test.ts src/api/owner-console-client.test.ts`
  from `apps/admin`: chunk `9d7269`, exit `0`, 3 files and 212 tests passed.
- `node node_modules/typescript/bin/tsc --noEmit -p apps/admin/tsconfig.json`
  from root: chunk `3417f0`, exit `0`, no output.
- `node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src apps/admin/vite.config.ts tests/unit/admin tests/e2e tests/ui --max-warnings 0`
  from root: chunk `ab2571`, exit `0`, no output.
- Fresh Vite build: chunk `e67c83`, exit `0`, output directory
  `/private/tmp/tuntun-owner-search-build.r1x4wF`.

Fresh final verification after the last E2E source assertion:

- `node ../../node_modules/vitest/vitest.mjs run src/app.test.tsx src/i18n.test.ts src/api/owner-console-client.test.ts`
  from `apps/admin`: chunk `0cb30c`, exit `0`, 3 files and 212 tests passed.
- `node node_modules/typescript/bin/tsc --noEmit -p apps/admin/tsconfig.json`
  from root: chunk `7fdee8`, exit `0`, no output.
- `node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src apps/admin/vite.config.ts tests/unit/admin tests/e2e tests/ui --max-warnings 0`
  from root: chunk `e5b8f1`, exit `0`, no output.
- Fresh Vite build shell, chunk `98b953`, exit `0`:

```text
owner_search_build_dir=$(mktemp -d /private/tmp/tuntun-owner-search-build.XXXXXX)
echo "OWNER_SEARCH_BUILD_DIR=$owner_search_build_dir"
cd apps/admin
node ../../node_modules/vite/bin/vite.js build --config vite.config.ts --outDir "$owner_search_build_dir"
cd ../..
```

Final absolute output directory:
`/private/tmp/tuntun-owner-search-build.YpxClH`.

Both builds transformed 46 modules and succeeded. Vite emitted the preserved,
expected external-output warning:

```text
(!) outDir /private/tmp/tuntun-owner-search-build.YpxClH is not inside project root and will not be emptied.
Use --emptyOutDir to override.
```

No localization, test, type, lint, or build error remained. No warning was
suppressed. The fresh build directories were not reused or deleted.

## Final five-file SHA-256 manifest

```text
fbdd9819e65c089e2b60148def75fb0160df32a1476fceac7ba12d5e722692ed  apps/admin/src/app.tsx
ad938ec17af9bb78593030949f0636f4a54311810abc247585ebcec90e8f8ab1  apps/admin/src/app.test.tsx
f1c601a89ca6d09ee6f2a5895bcdd9c921f17871da5357f7cbbe1d0c2593e76c  apps/admin/src/i18n.ts
c32657484da7780a6f3e345e93b0f3efd9e56cce96822dba1b85699711e03f59  apps/admin/src/i18n.test.ts
822f99e920fcaecc9e0cf65aa9ac7880c6d05559fb40108dc12e1c0f31e476f4  tests/e2e/admin-a11y-localization.spec.ts
```

The machine-readable copy is
`.superpowers/sdd/owner-search-task5-final.sha256`.

## Review packet and held gate

The direct five-file comparison with the frozen before-copies is
`.superpowers/sdd/owner-search-task5-before-relative-review.diff.md`
(SHA-256 `3f3570f5dd64bc1c8513ce64e1a609fe47300043111e089cb323aa4498980f12`).

The Playwright command was **NOT RUN**. Browser/listener execution remains held,
not passed:

```text
node ../../node_modules/@playwright/test/cli.js test ../../tests/e2e/admin-a11y-localization.spec.ts
```

There were no live, browser, listener, provider, device, VPN, credential, install,
network, Git, Python, SQL, or backend handles. Every owned Node terminal handle is
terminal. **The Task 5 installed-Node lane is explicitly released.**

