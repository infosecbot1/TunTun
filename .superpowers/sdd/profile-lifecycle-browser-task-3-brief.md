### Task 3: App ownership, source independence and complete browser-client integration

**Files (root-owned):**
- Modify: `apps/admin/src/app.tsx`
- Modify: `apps/admin/src/app.test.tsx`
- Modify: `apps/admin/src/admin-root.tsx`
- Modify: `apps/admin/src/admin-root.test.tsx`

**Interfaces:** Consume reviewed Task1/2 APIs. Use a stable real facade or null if
the required methods are absent; do not reconstruct a changing facade on every
render. Retain existing startup/capability/SSE policy and other management routes.

- [ ] Add RED proving Profile data is present with independently available profiles
  while privacy/access reads are unavailable, and absent/unavailable capabilities
  cannot dispatch a mutation. Add a real-client integration fixture with actual
  synthetic nonce/passkey-options/assertion/verify/profile200/download responses.
  Render App without mocking the lifecycle component or its client mutation path.

- [ ] Extend App's client Pick for new methods and place the panel alongside the
  existing PrivacyAccessView, not inside its combined ready gate. Supply current
  freshness and capabilities, locale, optional initial fixture page and callbacks.
  Keep profile paging controller-owned so App does not issue duplicate profile loads.

- [ ] Add a parent invalidation controller/ref. At privacy activation, logout and
  route exit, synchronously abort the old signal before awaiting remote work or
  publishing navigation. Invalidate on hash navigation too. Create a new signal
  generation only for future eligible work. Coordinate lifecycle busy state with
  generic mutation start; never block preemptive Privacy Shield or logout.

- [ ] Observe actual session revisions at the root, clear protected state on auth
  loss, and remount/clear on same-facade session replacement. Do not restore initial
  protected fixture/cache state in a new session. Guard async login/logout completions
  by the current client/attempt so an obsolete result cannot revive a session.
  Add real-client/session event tests, not only rerendered booleans.

- [ ] On executed deletion invalidate profiles, memories, backups, approvals and
  audit; refresh only currently visible authorized data and reset profile paging.
  On export issuance invalidate approvals/audit metadata. Track a read generation
  so old in-flight responses cannot refill invalidated or new-session views. Never
  optimistically remove a profile or cache decrypted export bytes.

- [ ] Complete actual App->real client->synthetic transport happy paths for export
  and delete, plus duplicate clicks, cancellation/late factor, malformed results,
  logout/privacy/route/session races, actual one-time redemption, missing methods,
  missing capability/SSE freshness and unchanged unrelated controls. Verify no
  network listener, real credentials or real browser is involved.

- [ ] Run App/root covering suites then full admin Vitest, TypeScript, ESLint and
  production build. Independent Task3 review includes app/cache/ownership delta
  plus recorded Task1/2 reviewed contracts; final integrated review covers all.

## Root final verification and handoff

- [ ] Capture `profile-lifecycle-browser` baseline with the existing artifact helper
  before code; preserve existing owner-memory final-v2 package. Root baseline174
  frontend cases already passed on unchanged pre-feature source, exec88586terminal.
- [ ] Resolve each task's Spec/Quality review and cross-task caveats before acceptance.
  Generate unique incremental diff/hash packages using the captured dirty baseline,
  not HEAD-to-HEAD. Any corrective source delta needs covering tests and re-review.
- [ ] Run complete admin verification from `apps/admin`:

  ```sh
  node node_modules/vitest/vitest.mjs run
  node node_modules/typescript/bin/tsc --noEmit
  ```

  From worktree root:

  ```sh
  node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src apps/admin/vite.config.ts tests/unit/admin tests/e2e tests/ui --max-warnings 0
  ```

  Create a private directory with `mktemp -d` and run the existing Vite entry from
  `apps/admin` with `build --outDir` set to that exact directory. No install or
  listener is needed. Record actual output/path; do not assume a build from typing.
- [ ] Run `.venv/bin/pytest tests/integration/api/test_owner_profile_routes.py tests/security/test_downloads.py tests/security/test_export_download_cleanup.py tests/contract/test_owner_api_openapi.py -q --tb=short` once as backend compatibility evidence. Do not sum overlapping runs.
- [ ] Inspect source for browser storage/logging/URL/private-label leaks, broad
  invalidation or unrelated auth changes. Prove retained prior dirty hashes,
  unchanged HEAD/empty index and completed source hashes. All material findings
  resolved before the final review/acceptance gate.
- [ ] Record completion as the initial offline browser workflow only, with actual
  visual/installed/capability/physical gates and broader Phase1 work still open.

## Plan self-review

Task1 supplies real client prerequisites; Task2 owns full ephemeral state/handoff;
Task3 consumes both through actual client transport and parent control/currentness.
Signal and client/result names agree across tasks. No task edits another's files.
The spec's publication, paging, cancellation, accessibility and invalidation
requirements each have concrete test coverage above. No unanswered recovery,
recipient or installed-policy decision is silently chosen.
