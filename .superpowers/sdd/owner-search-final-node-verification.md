# Owner Search final offline Node verification

Date: 2026-09-22 (Asia/Singapore)

Scope: delegated Task 6 Step 2 Node runtime only. No source files were edited. No
browser, Playwright, listener, network, installation, Git, Python, SQL, live,
credential, or device action was run. The required browser gate remains held and
is not implied by this offline evidence.

## Frozen Task 5 frontend inputs

The following five paths matched
`.superpowers/sdd/owner-search-final-inputs.sha256` immediately before the Node
gate and matched the same values again after every Node command was terminal:

```text
fbdd9819e65c089e2b60148def75fb0160df32a1476fceac7ba12d5e722692ed  apps/admin/src/app.tsx
ad938ec17af9bb78593030949f0636f4a54311810abc247585ebcec90e8f8ab1  apps/admin/src/app.test.tsx
f1c601a89ca6d09ee6f2a5895bcdd9c921f17871da5357f7cbbe1d0c2593e76c  apps/admin/src/i18n.ts
c32657484da7780a6f3e345e93b0f3efd9e56cce96822dba1b85699711e03f59  apps/admin/src/i18n.test.ts
822f99e920fcaecc9e0cf65aa9ac7880c6d05559fb40108dc12e1c0f31e476f4  tests/e2e/admin-a11y-localization.spec.ts
```

Hash command, run from the worktree root before and after:

```bash
shasum -a 256 apps/admin/src/app.tsx apps/admin/src/app.test.tsx apps/admin/src/i18n.ts apps/admin/src/i18n.test.ts tests/e2e/admin-a11y-localization.spec.ts
```

## Terminal Node results

1. From `apps/admin`:

   ```bash
   node ../../node_modules/vitest/vitest.mjs run src/app.test.tsx src/i18n.test.ts src/api/owner-console-client.test.ts
   ```

   Terminal result: handle/chunk `13119a`, exit 0. Vitest 3.2.4 reported 3/3
   test files passed and 212/212 tests passed in 9.19s. Per-file totals were
   `i18n.test.ts` 10, `owner-console-client.test.ts` 70, and `app.test.tsx` 132.
   No warning was emitted.

2. From the worktree root:

   ```bash
   node node_modules/typescript/bin/tsc --noEmit -p apps/admin/tsconfig.json
   ```

   Terminal result: handle/chunk `9b7097`, exit 0, no output or warning.

3. From the worktree root:

   ```bash
   node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src apps/admin/vite.config.ts tests/unit/admin tests/e2e tests/ui --max-warnings 0
   ```

   Terminal result: handle/chunk `3a2dca`, exit 0, no output or warning.

4. From the worktree root, allocate the fresh external build directory:

   ```bash
   mktemp -d /private/tmp/tuntun-owner-search-final-build.XXXXXX
   ```

   Terminal result: handle/chunk `07c5ad`, exit 0. Actual fresh directory:
   `/private/tmp/tuntun-owner-search-final-build.2cAXkN`.

5. From `apps/admin`, build into that exact absolute directory:

   ```bash
   node ../../node_modules/vite/bin/vite.js build --config vite.config.ts --outDir /private/tmp/tuntun-owner-search-final-build.2cAXkN
   ```

   Terminal result: handle/chunk `ac67e4`, exit 0. Vite 7.1.3 transformed 46
   modules and built in 920ms. Output sizes were 0.35 kB for `index.html`,
   19.82 kB for the CSS asset, and 453.17 kB for the JavaScript asset.

   Expected external-output notice retained verbatim:

   ```text
   (!) outDir /private/tmp/tuntun-owner-search-final-build.2cAXkN is not inside project root and will not be emptied.
   Use --emptyOutDir to override.
   ```

All returned command handles were terminal in their initial result; no polling or
restart was required. This is only the final offline Node gate evidence. It makes
no full Search, home, Phase 1, or browser/a11y acceptance claim.
