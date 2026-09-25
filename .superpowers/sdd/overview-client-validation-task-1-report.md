# Overview client validation Task 1 report

Date: 2026-09-21

## Outcome

The existing real `createAdminApiClient(...).read("overview")` path now enforces the
unchanged `OverviewView` wire bounds and invariants. The implementation changes only
the route-specific overview predicate after its existing exact-key check. It reuses
the existing bounded safe-integer and aware RFC3339 helpers and preserves the existing
error text, request/session fencing, canonical-JSON boundary, API signature, schema,
and generated client.

## TDD evidence

### Behavioral RED

After adding the real-client regression tables and before changing production code:

```text
Command (from apps/admin):
node ../../node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts

Terminal handle: session 15605, initial chunk dbef1c
Exit: 1
Result: 1 failed, 67 passed (68 total)
Expected failure:
rejects overview values outside the generated DTO bounds and invariants
AssertionError: promise resolved ... active_profile_count: -1 ... instead of rejecting
```

This is the intended behavioral RED: the old predicate accepted a negative count.
The newly added nonnumber/exact-key tests and canonical fractional/unsafe-number guard
tests already passed, confirming those retained boundaries were not represented as
new production failures.

### Minimal production change

The overview predicate now requires:

- active and total profile counts in `0..16`;
- active count no greater than total count;
- pending operation count in `0..128`;
- exact health `ok|needs_attention|unavailable`;
- an aware, calendar-valid RFC3339 generated timestamp.

There is no coercion, clamping, UTC-only restriction, shared-helper edit, or backend
availability change.

### GREEN

```text
Command (from apps/admin):
node ../../node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts

Terminal handle: session 59881, initial chunk 29b0b9
Exit: 0
Result: 1 test file passed; 68 tests passed; 0 failed
Duration: 3.27s
Warnings: none
```

The tests cover each count below/above its bound; active greater than total; each
count as fractional, unsafe, numeric string, boolean and null; unknown/empty/nonstring
health; empty, malformed, unaware and impossible timestamps; missing and extra keys;
and positive zero/maximum counts, all three health values, Z/+08:00/-05:30 offsets,
leap day and fractional seconds. Fractional and unsafe JSON numbers retain their
earlier `browser JSON number invalid` rejection; route-specific failures retain
`overview response is invalid`.

## Static verification

```text
Command (from repository root):
node node_modules/typescript/bin/tsc --noEmit -p apps/admin/tsconfig.json

Terminal handle: session 17228, initial chunk 8944ce, final chunk 836746
Exit: 0
Output/warnings: none
```

```text
Command (from repository root):
node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src/api/owner-console-client.ts apps/admin/src/api/owner-console-client.test.ts --max-warnings 0

Terminal handle: session 99069, initial chunk 37417c, final chunk beda98
Exit: 0
Output/warnings: none
```

Root owns the requested full-admin/build final gate; it was intentionally not
duplicated here.

## Changed files and final SHA-256

- `apps/admin/src/api/owner-console-client.ts`
  `d2ae2d30b8ebd5f0ff72a3d3bf76c9ff735042b9dc0a642b12bf579e30e3496e`
- `apps/admin/src/api/owner-console-client.test.ts`
  `30cbb7d3451f05f23f40efac689646fa746d93ae1b018a7e227fa74fa17778e3`
- `.superpowers/sdd/overview-client-validation-task-1-report.md` (this report)

No other source/test file was edited. No generated artifact, public schema, helper,
UI, backend overview reader, or capability state was changed.

## Self-review and concerns

The production edit matches the task's prescribed predicate and remains after the
existing `hasExactKeys` check. The relation comparison occurs only after both values
pass the strict number helper. Tests exercise the real authenticated client/transport
decoder rather than exporting or testing a private predicate.

No unresolved implementation concern. This task does not make the backend Overview
GET available and does not claim broader Phase 1 completion.

No Git write, install, network, browser, listener, real database, provider, robot,
credential, Keychain, or process-discovery operation was performed.

## Review-v1 Minor M1 closure

Independent review found that the active-profile maximum+1 fixture also set the
total count to 17, allowing rejection on the total bound alone. The single fixture
now uses `active_profile_count=17` with the other scalar at its valid maximum,
`profile_count=16`. This necessarily also violates `active<=total`; no payload can
isolate the active upper-bound predicate while preserving both the total maximum and
the relation, so this report makes no independent-predicate coverage claim.

Production remained frozen at
`d2ae2d30b8ebd5f0ff72a3d3bf76c9ff735042b9dc0a642b12bf579e30e3496e`.
Final test SHA-256 is
`30cbb7d3451f05f23f40efac689646fa746d93ae1b018a7e227fa74fa17778e3`.

```text
Command (from apps/admin):
node ../../node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts

Terminal handle: session 82965, initial chunk 70b562, final chunk ca344c
Exit: 0
Result: 1 test file passed; 68 tests passed; 0 failed
Duration: 4.38s
Warnings: none
```

```text
Command (from repository root):
node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src/api/owner-console-client.ts apps/admin/src/api/owner-console-client.test.ts --max-warnings 0

Terminal handle: session 83157, initial chunk 844c9b, final chunk efaa79
Exit: 0
Output/warnings: none
```

Minor M1 is closed with no production, schema, generated-client, helper, backend, or
availability change. No unresolved concern was introduced.
