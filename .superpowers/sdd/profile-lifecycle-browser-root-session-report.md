# Profile lifecycle browser: AdminRoot session ownership report

Date: 2026-09-21 (Asia/Singapore)

## Scope

Implemented only the root-level session-ownership paragraph in:

- `apps/admin/src/admin-root.tsx`
- `apps/admin/src/admin-root.test.tsx`

No API client, App, profile lifecycle, generated contract, backend, Git index, or
external system was modified. Tests use `createAdminApiClient` with an injected
synthetic `FetchLike`; they open no listener/browser and use no real credential,
network, Keychain, provider, robot, or database.

## Result

- AdminRoot subscribes to the concrete client's monotonic session revisions.
- Authentication loss immediately removes the protected App tree.
- A same-facade session replacement changes the protected App key, clearing its
  prior local state without changing or persisting the selected locale.
- A provided-client identity change remounts the session owner, so completions
  from an earlier client cannot publish authentication or error state into the
  replacement client's UI.
- Login completion is additionally fenced by a local attempt identity.
- Logout synchronously hides the protected tree, still calls the real
  `client.logout()` revocation, and does not publish completion state that could
  clear a newer client/session.
- Existing localStorage/sessionStorage non-use assertions remain in the focused
  suite.

## TDD evidence

Meaningful RED after normalizing the pre-existing fake fixture:

```text
cd apps/admin
node node_modules/vitest/vitest.mjs run src/admin-root.test.tsx \
  --reporter=json --outputFile=/private/tmp/profile-root-red.json

7 total, 4 passed, 3 failed
FAIL unmounts protected state when the real client publishes authentication loss
  Unable to find heading "Sign in"
FAIL does not let an obsolete real-client login completion revive a replacement client
  Unable to find heading "Sign in"
FAIL hides protected state before logout settles and ignores its obsolete completion
  Unable to find heading "Sign in"
```

The same-facade remount regression was already green at RED because the concurrent
App integration independently began observing the same live session contract. The
root regressions above still failed until AdminRoot itself owned authentication.

During GREEN, the first implementation run exposed a local `setLocale` rename
error; after correction, the logout test still used a native `.click()` that did
not flush React's synchronous update. Replacing it with Testing Library's
`fireEvent.click` preserved the assertion (login shell visible before resolving
the deferred logout) and removed the harness artifact.

Fresh GREEN:

```text
cd apps/admin
node node_modules/vitest/vitest.mjs run src/admin-root.test.tsx

✓ src/admin-root.test.tsx (7 tests) 629ms
Test Files  1 passed (1)
Tests       7 passed (7)
Duration    2.47s
```

## Verification

Scoped lint and whitespace verification:

```text
node apps/admin/node_modules/eslint/bin/eslint.js \
  --config apps/admin/eslint.config.js \
  apps/admin/src/admin-root.tsx apps/admin/src/admin-root.test.tsx \
  --max-warnings 0
git diff --check -- \
  apps/admin/src/admin-root.tsx apps/admin/src/admin-root.test.tsx

exit 0; no output
```

Full TypeScript was also attempted from `apps/admin`:

```text
node node_modules/typescript/bin/tsc --noEmit

src/profile-lifecycle.test.tsx(8,8): error TS2307: Cannot find module './profile-lifecycle'
src/profile-lifecycle.test.tsx(74,33): error TS7006: listener implicitly has an 'any' type
src/profile-lifecycle.test.tsx(220,34): error TS2322: 'confirmed' is not assignable to 'passkey_verified'
```

These are concurrent Task 2/shared typing failures outside this ownership scope.
No out-of-scope source was changed to mask them. Full admin verification remains a
root integration responsibility after the shared profile lifecycle files settle.

## Source hashes

| File | HEAD/before SHA-256 | Current SHA-256 |
|---|---|---|
| `apps/admin/src/admin-root.tsx` | `55cd07a9c071ce5ad140e3556f9b22e7369baa1f2d99136522152c4bcc70f75a` | `df3492c896b0962c59b22c9d0e04239b56c3a0259d5e62f6d171118d12087bdf` |
| `apps/admin/src/admin-root.test.tsx` | `a85aee4f9edd6c906c82a39bc96d21e398af3a90e20fb716f5610e9f1ce90075` | `0591554eb128c4cc5e75ab91b6fafc72a310f3a84cdb497a16746d403639dd05` |

The Git index was empty for this work. No commit was created.

## Integration concerns

- App's concurrent standalone-session wrapper also subscribes to session changes.
  This overlap is intentional: AdminRoot gates whether protected App exists at all;
  App resets its own supplied fixture/cache state when used independently.
- The real-client root tests rely only on current public client methods. The fake
  root fixture is cast because collaborators were still adding `profilePage` and
  scoped download signatures while this bounded slice was in progress.
