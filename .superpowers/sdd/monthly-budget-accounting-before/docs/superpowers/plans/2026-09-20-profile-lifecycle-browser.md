# Profile lifecycle browser implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver the actual initial browser profile export/delete workflow, including exact prepared/passkey execution, validated results, one-time encrypted artifact handoff, cancellation and affected-view invalidation.

**Architecture:** Keep existing server authorization and the single same-key 428 retry. Add exact client result/paging/cancellation support, a dedicated ephemeral lifecycle panel, then integrate it into Privacy & access without coupling it to unavailable privacy/access readers. Root owns integration and durable acceptance evidence.

**Tech Stack:** Existing React19/TypeScript5/Vitest3/Testing Library/DOM, existing generated owner API client and native AbortController/Blob. No dependencies added.

**Design:** `docs/superpowers/specs/2026-09-20-profile-lifecycle-browser-design.md` is normative; read it completely before implementation.

## Global Constraints

- No Git writes, installs/downloads, listeners/browser sessions, SSH/VPN, robot, provider, recordings, real DB/Keychain/credentials or release operations. Offline synthetic DOM/transport/SQL tests are allowed.
- Preserve all dirty work and accepted owner-memory/child/async sources. Capture a new baseline before code; never overwrite an existing baseline.
- Use `apply_patch` for edits; meaningful RED before production changes, focused GREEN, then covering tests. No successful placeholder readers, fake accepted outcomes, or skipped tests.
- No same-session Resume/cross-login recovery, new recipient authority, server capability/SSE enablement, wire/schema change, or weaker auth/nonce/deadline/retention behavior.
- Profile artifact is exactly 1..2,097,152 bytes, `profile-export.ttbk`, `application/octet-stream`. A browser handoff is not proof of saving to disk.
- Exact labels are never trimmed, case-folded or normalized. Require the operation's own passkey challenge/grant-release boundary before treating a result as usable.
- Cancellation after a grant is released does not prove rollback. Downloads are consumed once and never retried automatically.
- User explicitly requests parallel work. Tasks1/2 may proceed concurrently on their disjoint paths; root does Task3 test preparation in parallel. Task3 integration waits for exact public interfaces. This overrides routine sequential-only skill guidance, not task/final review gates.
- No commits/merge/cleanup. Freeze and report owned files; root creates baseline-aware diff/hash packages for independent reviews.

## File ownership and shared interfaces

Task1 exclusively owns low/high-level API client files, a new exact-result contract module, and their tests. Task2 exclusively owns the new lifecycle panel/artifact helper, their tests, i18n additions and narrowly scoped CSS. Root Task3 exclusively owns App/AdminRoot and their tests. Any ownership expansion must be coordinated first.

Task1 exposes these additions without changing existing required caller arguments:

```ts
// owner-console-client.ts
profilePage(cursor?: string | null): Promise<AdminReadViews["profiles"]>;
downloadOneTime(token: string, options?: {signal?: AbortSignal}): Promise<OwnerDownloadArtifact>;
// client.ts, separate third argument, not generated wire options
downloadArtifact(path, generatedRequestOptions, options?: {signal?: AbortSignal});
// profile-lifecycle-contract.ts: generated-derived exact types/validators
export function requireProfileExportResult(value: unknown): ProfileExportResult;
export function requireProfileDeleteResult(value: unknown): ProfileDeleteResult;
```

Task2 exposes this concrete React boundary to Task3:

```ts
export type ProfileLifecycleClient = Pick<AdminApiClient,
  "profilePage" | "mutate" | "completeStepUp" | "downloadOneTime" |
  "isAuthenticated" | "sessionRevision" | "subscribeSessionChanges">;
export type ProfileLifecyclePanelProps = {
  client: ProfileLifecycleClient | null;
  actionAuthorityFresh: () => boolean;
  exportAvailable: boolean;
  deleteAvailable: boolean;
  privacyBlocked: boolean;
  invalidationSignal: AbortSignal;
  initialProfiles?: AdminReadViews["profiles"];
  locale: Locale;
  onBusyChange: (busy: boolean) => void;
  onMutationComplete: (operation: "export" | "delete") => void;
  preemptiveControls?: React.ReactNode;
};
export function ProfileLifecyclePanel(props: ProfileLifecyclePanelProps): React.ReactElement;
```

The callback's current freshness value is tested after awaits, not captured as an
old boolean. The parent aborts its supplied signal synchronously on privacy/logout
or route invalidation; the panel also cleans up on unmount and session revision.
An invalidated signal never admits more work. Parent may create a new local signal
generation for future explicitly initiated work, subject to unchanged authority.

### Task 1: Exact client results, profile paging and scoped download cancellation

**Files:**
- Modify: `apps/admin/src/api/client.ts`
- Modify: `apps/admin/src/api/owner-console-client.ts`
- Create: `apps/admin/src/api/profile-lifecycle-contract.ts`
- Modify: `tests/unit/admin/client.test.ts`
- Modify: `apps/admin/src/api/owner-console-client.test.ts`
- Create: `apps/admin/src/api/profile-lifecycle-contract.test.ts`

**Interfaces:** Produce the Task1 interfaces above for Task2. Keep all generated
wire options closed, generic client APIs backward compatible, and unrelated
mutation branches unchanged. Send root a brief interface-ready message as soon
as these signatures exist, without claiming completion before tests/review.

- [x] Add exact-result RED tests before guards. Literal rejection fixtures include:

  ```ts
  expect(() => requireProfileExportResult({state: "accepted"})).toThrow();
  expect(() => requireProfileExportResult({one_time_token: "t".repeat(32), expires_in_seconds: true})).toThrow();
  expect(() => requireProfileDeleteResult({operation_id: "018f6d41-7b0d-7bb7-8c2a-64e7cbf2588b", state: "pending"})).toThrow();
  ```

  Cover every missing/extra field, invalid token/UUID, noninteger/out-of-range expiry,
  array/null/incorrect primitive. Successful values are exact generated-derived
  types with token32..512 Base64URL/expiry1..60 and deletion state only executed.
  Run from `apps/admin`: `node node_modules/vitest/vitest.mjs run src/api/profile-lifecycle-contract.test.ts`.
  Record the intended missing validation, not an unrelated setup error.

- [x] Implement the two exact guards, and await/use them in only the corresponding
  `runC15Mutation` branches. Correct the existing profile fixtures to actual token/
  executed responses and passkey challenge. Keep exact-label and idempotency/nonce
  assertions. Test the real high-level client rejects invalid response payloads,
  not merely the standalone validators.

- [x] Add `profilePage` RED using real facade with synthetic fetch/nonce sequence:
  cursor-only request, opaque Base64URL cursor, page validation, same-facade session
  replacement while awaiting response, and `read("profiles")` first-page delegation.
  Implement from the existing exact concrete-client capture/recheck pattern in
  `readBackupPage`; preserve default limit/omitted filters and no fallback data.

- [x] Add scoped-cancellation RED cases to the existing real low-level client tests.
  Use controlled promises/streams rather than sleeps: already aborted; queued
  download; queued header behind another control; proof signing before dispatch;
  dispatched pending header with rejecting transport; dispatched pending header
  with a late resolving response; synchronous raw acceptance/handoff; pending
  metadata; body read; completion/abort boundary. Assert actual I/O, stream cancel,
  exact auth/nonce outcome, prompt caller rejection and retained internal queue order.

- [x] Add out-of-band signal support. Propagate only to this download's owned
  controller, track actual transport dispatch separately from synchronous accepted
  response/fresh nonce, and remove listeners on every exit. Before dispatch, abort
  sends no GET and preserves auth. After dispatch with no accepted fresh nonce,
  clear uncertain loopback authority. After accepted headers, abort only this stream.
  Keep original response cleanup ownership, body/header deadlines, serialized lane,
  bounded buffers and logout behavior. Do not replace the internal queue tail with
  an early-abort Promise.race result. No signal in generated runtime options.

- [x] Exercise scoped signal through real `downloadOneTime`, including no duplicate
  redemption, preserved byte/media/name metadata, generic512MiB bound unchanged,
  and activation/logout concurrency after known nonce. Cover rejected/wrong signal
  shapes only to the extent required by the public TypeScript/runtime boundary;
  no logging signal reasons or private sentinels.

- [x] Run covering command from `apps/admin`:
  `node node_modules/vitest/vitest.mjs run ../../tests/unit/admin/client.test.ts src/api/owner-console-client.test.ts src/api/profile-lifecycle-contract.test.ts`.
  Run TypeScript and scoped ESLint. Report full commands/RED/GREEN/covering output,
  changed paths/hashes and any shared in-progress typing caveat; never fix another
  owner's files. Freeze for independent task review.

### Task 2: Dedicated initial-flow panel and ephemeral encrypted download handoff

**Files:**
- Create: `apps/admin/src/profile-lifecycle.tsx`
- Create: `apps/admin/src/profile-lifecycle.test.tsx`
- Create: `apps/admin/src/profile-download.ts`
- Create: `apps/admin/src/profile-download.test.ts`
- Modify: `apps/admin/src/i18n.ts`
- Modify: `apps/admin/src/i18n.test.ts`
- Modify: `apps/admin/src/styles/global.css` (new component rules only)

**Interfaces:** Consume Task1 methods/guards and expose exactly
`ProfileLifecyclePanelProps` above. The new profile download helper owns Blob URL
and byte cleanup; it must be used by the panel, not a test-only abstraction.
Do not edit App or either API client. Task2 may initially test the artifact helper
independently while Task1 publishes its small exact-result module.

- [x] Add artifact-helper RED tests using actual Uint8Array/Blob and observed DOM
  URL APIs: reject wrong metadata, empty/oversized bytes; no Blob on invalid input;
  clear original bytes after successful Blob copy; revoke once on cancel/expiry;
  cleanup on URL/click exceptions; no preview/navigation; handed-off status is not
  saved-to-disk. Size boundary is1 and2,097,152 bytes; fixed name/media from design.

- [x] Implement a small artifact resource used by the panel. One object URL,60s
  maximum ready-link lifetime, explicit user download click, post-click-task revoke,
  immediate invalidation revoke and idempotent cleanup. Suppress stale completions
  and wipe late-returned byte buffers before discarding them. Do not decrypt TTBK.

- [x] Add panel RED for the initial real sequence: page/select exact profile, raw
  label confirmation, one `mutate`, require passkey prepared review, one verification,
  grant-release marker, exact token response, one download, explicit browser handoff.
  Separately prove delete only publishes completion for exact executed result.
  A direct200 without the operation's own challenge/grant release must fail.

- [x] Implement the dedicated operation state machine from the design event table.
  Use a synchronous duplicate-submit lock and exact operation/generation references.
  Display the server review as text before Verify passkey; reject weaker assurance.
  Recheck current auth/revision/freshness/capability/privacy/signal before grant
  release and publication. No callback may resolve or clear a newer operation.
  On pre-grant cancel say cancelled-before-execution; after grant release only
  unconfirmed outcome, never rollback. No automatic retry/recovery/error-code policy.

- [x] Add paging and invalidation tests: full First/Back/Next,32cursor history bound,
  cursor/filter fidelity, selection cleared on page changes, unavailable versus
  empty, stale page after session change, same facade new session, unmount, parent
  signal abort, privacy state change, future freshness loss during passkey/download,
  and pending/body/ready-link cleanup. Observe scoped download signal abortion.

- [x] Render the section independently of privacy/access readiness. Keep encrypted
  export-copy warning visible; exact label equality includes combining characters,
  whitespace and Hindi. Hide unavailable mutation controls per capability; disable
  when auth/freshness/currentness is missing. Keep Privacy Shield outside the panel.
  Add matching English/Hindi messages and only scoped styles using existing tokens.

- [x] Add keyboard/focus tests for open/Tab/Shift-Tab/Escape/close, focus restoration
  after deleted opener, status/alert semantics, no HTML execution from labels or
  review text, no private browser storage/history/logging, and no retained token in
  DOM after consumption. Read the real current backend/client shape for fixtures.

- [x] Run from `apps/admin`:
  `node node_modules/vitest/vitest.mjs run src/profile-lifecycle.test.tsx src/profile-download.test.ts src/i18n.test.ts`.
  Run TypeScript/scoped ESLint. Report RED/GREEN/full covering commands/results,
  owned file hashes and limits. Freeze for task review; no real browser claim.

### Task 3: App ownership, source independence and complete browser-client integration

**Files (root-owned):**
- Modify: `apps/admin/src/app.tsx`
- Modify: `apps/admin/src/app.test.tsx`
- Modify: `apps/admin/src/admin-root.tsx`
- Modify: `apps/admin/src/admin-root.test.tsx`

**Interfaces:** Consume reviewed Task1/2 APIs. Use a stable real facade or null if
the required methods are absent; do not reconstruct a changing facade on every
render. Retain existing startup/capability/SSE policy and other management routes.

- [x] Add RED proving Profile data is present with independently available profiles
  while privacy/access reads are unavailable, and absent/unavailable capabilities
  cannot dispatch a mutation. Add a real-client integration fixture with actual
  synthetic nonce/passkey-options/assertion/verify/profile200/download responses.
  Render App without mocking the lifecycle component or its client mutation path.

- [x] Extend App's client Pick for new methods and place the panel alongside the
  existing PrivacyAccessView, not inside its combined ready gate. Supply current
  freshness and capabilities, locale, optional initial fixture page and callbacks.
  Keep profile paging controller-owned so App does not issue duplicate profile loads.

- [x] Add a parent invalidation controller/ref. At privacy activation, logout and
  route exit, synchronously abort the old signal before awaiting remote work or
  publishing navigation. Invalidate on hash navigation too. Create a new signal
  generation only for future eligible work. Coordinate lifecycle busy state with
  generic mutation start; never block preemptive Privacy Shield or logout.

- [x] Observe actual session revisions at the root, clear protected state on auth
  loss, and remount/clear on same-facade session replacement. Do not restore initial
  protected fixture/cache state in a new session. Guard async login/logout completions
  by the current client/attempt so an obsolete result cannot revive a session.
  Add real-client/session event tests, not only rerendered booleans.

- [x] On executed deletion invalidate profiles, memories, backups, approvals and
  audit; refresh only currently visible authorized data and reset profile paging.
  On export issuance invalidate approvals/audit metadata. Track a read generation
  so old in-flight responses cannot refill invalidated or new-session views. Never
  optimistically remove a profile or cache decrypted export bytes.

- [x] Complete actual App->real client->synthetic transport happy paths for export
  and delete, plus duplicate clicks, cancellation/late factor, malformed results,
  logout/privacy/route/session races, actual one-time redemption, missing methods,
  missing capability/SSE freshness and unchanged unrelated controls. Verify no
  network listener, real credentials or real browser is involved.

- [x] Run App/root covering suites then full admin Vitest, TypeScript, ESLint and
  production build. Independent Task3 review includes app/cache/ownership delta
  plus recorded Task1/2 reviewed contracts; final integrated review covers all.

## Root final verification and handoff

Final-review correction: all three Important findings from final-review-v1 are
handled in one wave per .superpowers/sdd/profile-lifecycle-browser-final-fix-brief.md:
clear controller-owned page/history after executed delete, post-commit focus
restoration with real deferred refresh tests, and parent-owned equivalent controls
inside the modal while retaining the global controls. Final-v2 independent review
approves the integrated correction with no Critical/Important findings. Root's
334-test full admin run, TypeScript, full ESLint and production build passed;
backend compatibility remains 120 passed with three retained warnings. Final
source hashes and original dirty-work preservation were checked before closeout.

- [x] Capture `profile-lifecycle-browser` baseline with the existing artifact helper
  before code; preserve existing owner-memory final-v2 package. Root baseline174
  frontend cases already passed on unchanged pre-feature source, exec88586terminal.
- [x] Resolve each task's Spec/Quality review and cross-task caveats before acceptance.
  Generate unique incremental diff/hash packages using the captured dirty baseline,
  not HEAD-to-HEAD. Any corrective source delta needs covering tests and re-review.
- [x] Run complete admin verification from `apps/admin`:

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
- [x] Run `.venv/bin/pytest tests/integration/api/test_owner_profile_routes.py tests/security/test_downloads.py tests/security/test_export_download_cleanup.py tests/contract/test_owner_api_openapi.py -q --tb=short` once as backend compatibility evidence. Do not sum overlapping runs.
- [x] Inspect source for browser storage/logging/URL/private-label leaks, broad
  invalidation or unrelated auth changes. Prove retained prior dirty hashes,
  unchanged HEAD/empty index and completed source hashes. All material findings
  resolved before the final review/acceptance gate.
- [x] Record completion as the initial offline browser workflow only, with actual
  visual/installed/capability/physical gates and broader Phase1 work still open.

## Plan self-review

Task1 supplies real client prerequisites; Task2 owns full ephemeral state/handoff;
Task3 consumes both through actual client transport and parent control/currentness.
Signal and client/result names agree across tasks. No task edits another's files.
The spec's publication, paging, cancellation, accessibility and invalidation
requirements each have concrete test coverage above. No unanswered recovery,
recipient or installed-policy decision is silently chosen.
