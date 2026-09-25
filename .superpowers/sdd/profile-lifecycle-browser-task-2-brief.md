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

- [ ] Add artifact-helper RED tests using actual Uint8Array/Blob and observed DOM
  URL APIs: reject wrong metadata, empty/oversized bytes; no Blob on invalid input;
  clear original bytes after successful Blob copy; revoke once on cancel/expiry;
  cleanup on URL/click exceptions; no preview/navigation; handed-off status is not
  saved-to-disk. Size boundary is1 and2,097,152 bytes; fixed name/media from design.

- [ ] Implement a small artifact resource used by the panel. One object URL,60s
  maximum ready-link lifetime, explicit user download click, post-click-task revoke,
  immediate invalidation revoke and idempotent cleanup. Suppress stale completions
  and wipe late-returned byte buffers before discarding them. Do not decrypt TTBK.

- [ ] Add panel RED for the initial real sequence: page/select exact profile, raw
  label confirmation, one `mutate`, require passkey prepared review, one verification,
  grant-release marker, exact token response, one download, explicit browser handoff.
  Separately prove delete only publishes completion for exact executed result.
  A direct200 without the operation's own challenge/grant release must fail.

- [ ] Implement the dedicated operation state machine from the design event table.
  Use a synchronous duplicate-submit lock and exact operation/generation references.
  Display the server review as text before Verify passkey; reject weaker assurance.
  Recheck current auth/revision/freshness/capability/privacy/signal before grant
  release and publication. No callback may resolve or clear a newer operation.
  On pre-grant cancel say cancelled-before-execution; after grant release only
  unconfirmed outcome, never rollback. No automatic retry/recovery/error-code policy.

- [ ] Add paging and invalidation tests: full First/Back/Next,32cursor history bound,
  cursor/filter fidelity, selection cleared on page changes, unavailable versus
  empty, stale page after session change, same facade new session, unmount, parent
  signal abort, privacy state change, future freshness loss during passkey/download,
  and pending/body/ready-link cleanup. Observe scoped download signal abortion.

- [ ] Render the section independently of privacy/access readiness. Keep encrypted
  export-copy warning visible; exact label equality includes combining characters,
  whitespace and Hindi. Hide unavailable mutation controls per capability; disable
  when auth/freshness/currentness is missing. Keep Privacy Shield outside the panel.
  Add matching English/Hindi messages and only scoped styles using existing tokens.

- [ ] Add keyboard/focus tests for open/Tab/Shift-Tab/Escape/close, focus restoration
  after deleted opener, status/alert semantics, no HTML execution from labels or
  review text, no private browser storage/history/logging, and no retained token in
  DOM after consumption. Read the real current backend/client shape for fixtures.

- [ ] Run from `apps/admin`:
  `node node_modules/vitest/vitest.mjs run src/profile-lifecycle.test.tsx src/profile-download.test.ts src/i18n.test.ts`.
  Run TypeScript/scoped ESLint. Report RED/GREEN/full covering commands/results,
  owned file hashes and limits. Freeze for task review; no real browser claim.

