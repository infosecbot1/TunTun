# Higher-level profile lifecycle client report

## Outcome

- Added generated-derived `AdminMutationRequest` variants and `runC15Mutation`
  dispatch for profile export and profile delete.
- Preserved profile IDs and decomposed Unicode `exact_label` values through the
  initial request and the bound 428 retry. The export test also exercises the
  existing passkey step-up ceremony on the same client session and verifies nonce
  rotation across prepare, passkey options, passkey verification and retry.
- Changed `downloadOneTime` to return and re-export `OwnerDownloadArtifact`,
  delegating directly to `TuntunClient.downloadArtifact` on the fixed generated
  one-time-download route.
- Delegated high-level authentication status to `TuntunClient.isAuthenticated()` so
  low-level session clearing is immediately visible to callers.
- Added runtime and compile-time coverage without adding UI, storage, navigation
  tokens, persistent handles or retry behavior.

## TDD evidence

### RED: missing lifecycle routes

Command from `apps/admin`:

```text
node_modules/.bin/vitest run src/api/owner-console-client.test.ts
```

Observed before route implementation:

```text
Test Files  1 failed (1)
Tests       3 failed | 16 passed (19)
```

Both export and delete rejected with `owner UI mutation route is not registered`;
the wrong-method test reached the same missing-route failure instead of the expected
method guard.

### RED: metadata-preserving download

Command from `apps/admin`:

```text
node_modules/.bin/vitest run src/api/owner-console-client.test.ts
```

Observed after route wiring but before artifact delegation:

```text
Test Files  1 failed (1)
Tests       1 failed | 19 passed (20)
```

The download assertion received a raw `Uint8Array` instead of the expected artifact
with `bytes`, `filename` and `mediaType`. Typecheck also reported that
`OwnerDownloadArtifact` was not yet exported while the independently owned low-level
interface was still in RED.

### RED: cleared-session authentication status

Focused command from `apps/admin`:

```text
node_modules/.bin/vitest run src/api/owner-console-client.test.ts -t 'reports unauthenticated'
```

Observed before wrapper delegation:

```text
Test Files  1 failed (1)
Tests       1 failed | 20 skipped (21)
AssertionError: expected true to be false
```

The low-level transport rejection cleared its session, but the high-level wrapper
still treated the retained client object as authenticated.

## GREEN verification

Focused runtime suite from `apps/admin`:

```text
node_modules/.bin/vitest run src/api/owner-console-client.test.ts
✓ src/api/owner-console-client.test.ts (21 tests) 142ms
Test Files  1 passed (1)
Tests       21 passed (21)
```

Typecheck from repository root:

```text
apps/admin/node_modules/.bin/tsc --noEmit -p apps/admin/tsconfig.json
exit 0
```

Scoped lint from repository root:

```text
apps/admin/node_modules/.bin/eslint --config apps/admin/eslint.config.js \
  apps/admin/src/api/owner-console-client.ts \
  apps/admin/src/api/owner-console-client.test.ts \
  tests/unit/admin/owner-console-client-types.ts --max-warnings 0
exit 0
```

Whitespace/error check:

```text
git diff --check -- apps/admin/src/api/owner-console-client.ts \
  apps/admin/src/api/owner-console-client.test.ts \
  tests/unit/admin/owner-console-client-types.ts
exit 0
```

## Files

- `apps/admin/src/api/owner-console-client.ts`
- `apps/admin/src/api/owner-console-client.test.ts`
- `tests/unit/admin/owner-console-client-types.ts` (new)
- `.superpowers/sdd/browser-profile-client-report.md` (new)

## Self-review and limitations

- Production request payload and path types remain derived from generated `paths`;
  no broad cast or caller-authored authority/envelope fields were added.
- Runtime tests verify fixed methods and paths, identical generated idempotency on
  both mutation attempts, exact decomposed-label bytes, rejection before fetch for
  wrong methods and invalid inputs, absence of caller-authority fields, one
  authenticated download fetch, preserved metadata/bytes and no browser storage.
- Compile-time tests cover valid export/delete variants and rejected wrong-method,
  invalid-export-intent and caller-envelope examples.
- The full shared admin suite was intentionally left to the parent after the
  independently owned low-level download deadline/cleanup work finishes. This task's
  focused suite, typecheck and scoped lint are green against the current shared tree.
