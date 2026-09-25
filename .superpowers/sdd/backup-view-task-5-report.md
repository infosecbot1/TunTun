# Task 5 report: admin backup list client and route-local paging

## Outcome

- Added the only permitted low-level backup-list query parameter (`cursor`) and compile-time proof that `limit` is rejected.
- Added `backupPage(cursor?: string | null)` while keeping `read("backups")` as a first-page compatibility surface.
- Captured the concrete authenticated request client before the backup request and rejected a result if that client/session was replaced or cleared after the await.
- Added exact backup-page validation: exact keys, maximum 100 items, opaque cursor/handle grammar and bounds, exact current/post-deletion label grammar, explicit nullable summary fields, all-or-none nullable metadata coherence, creating/failed integrity constraints, full public DTO timestamp/completion/expiry coherence, legacy bands, and integrity/hash coherence.
- Removed backups from the generic route read loop and added a route-mounted controller with one displayed page, exact cursor replay, bounded 32-entry history plus First, pending/error state, exact retry, and generation invalidation.
- Client/authentication changes clear page/history/dialog state before replacement loading. Initial fixture data is mount-only and cannot revive after a client/authentication change. Route unmount ignores late results/errors.
- Kept existing styles and typography. Added only localized functional navigation, content-size, unavailable, loading-failure, and retry copy.
- Restore targets are non-null-label rows only. Restore submission repeats the exact confirmation comparison and sends no fallback label. Verify remains available for rows without a label.

## TDD evidence

### Client RED

Command (cwd `apps/admin`):

```text
node node_modules/vitest/vitest.mjs run --pool=threads --maxWorkers=1 src/api/owner-console-client.test.ts ../../tests/unit/admin/client.test.ts
```

Observed expected RED: exit 1; 2 failed test files; 6 failed and 93 passed. The low-level client rejected the generated backup cursor query because the route had no runtime allowlist, and the facade tests failed because `backupPage` did not exist.

### UI RED

Command (cwd `apps/admin`):

```text
node node_modules/vitest/vitest.mjs run --pool=threads --maxWorkers=1 src/app.test.tsx
```

Observed expected RED: exit 1; 1 failed test file; 7 failed and 26 passed. The generic backup loader did not call `backupPage` and had no paging, retry, history, nullable-metadata, or legacy-next controls.

### GREEN verification

Command (cwd `apps/admin`):

```text
node node_modules/typescript/bin/tsc --noEmit && node node_modules/vitest/vitest.mjs run --pool=threads --maxWorkers=1 src/api/owner-console-client.test.ts src/app.test.tsx src/i18n.test.ts ../../tests/unit/admin/client.test.ts
```

Observed: exit 0; TypeScript emitted no diagnostics; 4 test files passed; 139 tests passed.

Command (cwd repository root):

```text
node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src apps/admin/vite.config.ts tests/unit/admin --max-warnings 0
```

Observed: exit 0; no lint output.

## Files owned/touched

- `apps/admin/src/api/client.ts`
- `apps/admin/src/api/owner-console-client.ts`
- `apps/admin/src/api/owner-console-client.test.ts`
- `apps/admin/src/app.tsx`
- `apps/admin/src/app.test.tsx`
- `apps/admin/src/i18n.ts`
- `apps/admin/src/backup-paging.tsx` (new focused controller)
- `tests/unit/admin/client.test.ts`
- `tests/unit/admin/client-types.ts`
- `tests/unit/admin/owner-console-client-types.ts`
- `.superpowers/sdd/backup-view-task-5-report.md`

Generated OpenAPI/TypeScript files were consumed but not edited by this task. Existing unrelated dirty work was preserved; no files were staged or committed.

## Review and concerns

- Self-review confirmed backup public lifecycle enum compatibility remains broad; this task only tightens the list-page representation invariants required by the binding spec.
- Verification is jsdom/unit/type/lint only, as required. No live app, browser, listener, server, database, provider, hardware, credential, install, or package-manager action was used.
- No unresolved implementation concern found in the assigned slice.

## Final whole-slice review fix wave

### Root cause and changes

- Root-cause tracing showed that every transport/nonce invalidation converges on `TuntunClient.#clearAuthentication`, while the facade previously published session changes only from explicit facade actions and the backup-specific catch. A failed non-backup read, mutation, capability request, or status request therefore cleared the concrete client without notifying the mounted backup controller.
- Added an optional, in-memory concrete-client authentication-cleared observer at that convergence point. It fires once only when authentication actually transitions from present to absent; repeated `clear()` calls retain their existing generation/download cancellation behavior without another notification. Observer exceptions cannot replace the original protocol outcome.
- Each facade-created concrete client is bound to an identity-checked callback. Only the currently installed client may clear facade authentication and publish a revision, so a late failure from a replaced client cannot clear the replacement session.
- Explicit clear and logout retain fallback cleanup while relying on the central transition notification when present, preventing duplicate revisions. Logout cleanup now continues to address the exact client on which logout began.
- Added real-facade/jsdom regression coverage that displays page two, cursor history, and an open restore dialog, then fails a non-backup overview request and verifies immediate cleanup without rerendering `App`. Added concrete observer, old-client late failure, and exact-once clear/logout/backup-failure coverage.
- Strengthened the two authorized storage test files without production changes: rejected reads now assert rollback observation, and direct plus HTTP pagination assert the exact decoded UUID order across the page boundary instead of only set/dictionary membership.

### RED evidence

Command (cwd `apps/admin`):

```text
node node_modules/vitest/vitest.mjs run --pool=threads --maxWorkers=1 src/app.test.tsx ../../tests/unit/admin/client.test.ts -t 'real facade|concrete authentication transition'
```

Observed expected RED: exit 1; 2 failed test files; 2 failed and 110 skipped. The mounted real-facade backup page/dialog remained visible after the non-backup transport failure, and the low-level transition observer had 0 calls.

Command (cwd `apps/admin`):

```text
node node_modules/vitest/vitest.mjs run --pool=threads --maxWorkers=1 ../../tests/unit/admin/client.test.ts -t 'observer replace'
```

Observed expected RED during self-review: exit 1; the throwing observer replaced the required `request outcome is ambiguous; session is cleared` protocol error with `observer failed`.

### GREEN and verification evidence

Focused GREEN command (cwd `apps/admin`):

```text
node node_modules/vitest/vitest.mjs run --pool=threads --maxWorkers=1 src/app.test.tsx src/api/owner-console-client.test.ts ../../tests/unit/admin/client.test.ts -t 'real facade|concrete authentication transition|late authentication failure|one revision for logout'
```

Observed: exit 0; 3 test files passed; 4 tests passed and 138 skipped.

Observer-isolation GREEN command (cwd `apps/admin`):

```text
node node_modules/vitest/vitest.mjs run --pool=threads --maxWorkers=1 ../../tests/unit/admin/client.test.ts -t 'observer replace'
```

Observed: exit 0; 1 test passed and 74 skipped.

Final TypeScript command (cwd `apps/admin`):

```text
node node_modules/typescript/bin/tsc --noEmit
```

Observed: exit 0; no diagnostics.

Final JavaScript test command (cwd `apps/admin`):

```text
node node_modules/vitest/vitest.mjs run --pool=threads --maxWorkers=1 src/api/owner-console-client.test.ts src/app.test.tsx src/i18n.test.ts ../../tests/unit/admin/client.test.ts
```

Observed: exit 0; 4 test files passed; 147 tests passed.

Final ESLint command (cwd repository root):

```text
node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src apps/admin/vite.config.ts tests/unit/admin --max-warnings 0
```

Observed: exit 0; no lint output.

Final Python test command (cwd repository root):

```text
.venv/bin/python -m pytest -q tests/integration/storage/test_owner_backup_views.py tests/integration/storage/test_owner_read_runtime.py
```

Observed: exit 0; 45 tests passed; one pre-existing `LangChainPendingDeprecationWarning` from `langgraph.checkpoint.base`.

### Files touched in this fix wave

- `apps/admin/src/api/client.ts`
- `apps/admin/src/api/owner-console-client.ts`
- `apps/admin/src/api/owner-console-client.test.ts`
- `apps/admin/src/app.test.tsx`
- `tests/unit/admin/client.test.ts`
- `tests/integration/storage/test_owner_backup_views.py`
- `tests/integration/storage/test_owner_read_runtime.py`
- `.superpowers/sdd/backup-view-task-5-report.md`

### Concerns

- No unresolved implementation concern found. The only verification noise is the unrelated Python dependency deprecation warning recorded above.

## Independent review fix wave

### Changes

- Added a narrow in-memory `sessionRevision()` / `subscribeSessionChanges()` facade observable. Revisions advance only when the facade session is cleared, replaced, logged out, or an authenticated backup request discovers that its concrete client was invalidated.
- The route-local controller subscribes when the observable is available. A same-facade revision synchronously invalidates its generation, page, cursor history, retry state, and restore dialog; it then loads the replacement session's first page only when that same facade reports authenticated. Legacy clients without the optional observable keep the existing single-page compatibility behavior.
- Added jsdom coverage for a displayed page and open restore dialog across same-facade replacement, a late old-session error, a subsequent same-facade clear, and a late success after clear—all without rerendering `App` from the test.
- Restored the complete public `BackupSummaryView` band and expiry domain: `empty`/`none` are accepted, non-null expiry is accepted when it follows creation and completion, and `expired` requires expiry. Malformed, non-increasing, and completion-preceding expiry values are rejected.
- Enforced the generated 16-character minimum for `backup_handle` and added a rejection regression.

### Review RED

Command (cwd `apps/admin`):

```text
node node_modules/vitest/vitest.mjs run --pool=threads --maxWorkers=1 src/api/owner-console-client.test.ts src/app.test.tsx
```

Observed expected RED: exit 1; 2 failed test files; 4 failed and 61 passed. Failures proved the missing same-facade observer/controller invalidation, rejection of DTO-valid legacy bands/expiry, acceptance of an undersized backup handle, and absence of the facade revision API.

### Review GREEN

Command (cwd `apps/admin`):

```text
node node_modules/typescript/bin/tsc --noEmit && node node_modules/vitest/vitest.mjs run --pool=threads --maxWorkers=1 src/api/owner-console-client.test.ts src/app.test.tsx src/i18n.test.ts ../../tests/unit/admin/client.test.ts
```

Observed: exit 0; TypeScript emitted no diagnostics; 4 test files passed; 142 tests passed.

Command (cwd repository root):

```text
node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src apps/admin/vite.config.ts tests/unit/admin --max-warnings 0
```

Observed: exit 0; no lint output.
