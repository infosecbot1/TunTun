### Spec Compliance

- ❌ Issues found: Task 2 implements the main export/delete sequence, but does not satisfy synchronous rejection of an unreleased prepared callback during passkey verification, current-authority checking at browser handoff, complete stale-operation cleanup, or keyboard containment across dialog stages. See Important findings below.
- ⚠️ Cannot verify from this diff: App-level independent source availability, shared generic/profile factor exclusion, synchronous privacy/logout/navigation invalidation, affected-cache generation fencing, and authentic App-to-real-client synthetic transport coverage belong to Task 3. The panel boundaries are at `apps/admin/src/profile-lifecycle.tsx:36`, `:145`, `:394`, and `:405`; this review does not audit moving App sources. The parent must also ensure completion callbacks cannot invalidate ownership and then allow the delete branch at `:394` to publish into a replacement operation; unlike export at `:406`, deletion does not recheck after its external callback.
- ⚠️ Rendered 320px/forced-color layouts, physical passkeys, installed availability, actual browser focus/download behavior, and disk saving remain unverified; offline acceptance must not claim those outcomes.

### Strengths

- `apps/admin/src/profile-lifecycle.tsx:327`, `:364`, and `:388`: exact raw-label comparison, synchronous duplicate locking, passkey-assurance validation, and the grant-release boundary precede usable mutation results. Exact result guards are actually consumed by both branches.
- `apps/admin/src/profile-lifecycle.tsx:208`, `:238`, and `:423`: paging captures client/revision/generation, subscribes to same-facade session changes, bounds cursor history, and wipes a late downloaded byte buffer before discarding it.
- `apps/admin/src/profile-download.ts:27`, `:43`, `:50`, and `:77`: metadata/size checks precede Blob allocation, successful Blob ownership wipes both mutable copies, cancellation/expiry share idempotent cleanup, and browser handoff uses a fixed download filename with deferred revocation.
- `apps/admin/src/profile-lifecycle.tsx:679` and `apps/admin/src/i18n.ts:231`: prepared review uses text rendering, and matching English/Hindi messages distinguish encrypted delivery and browser handoff from saving or rollback.

### Issues

#### Critical (Must Fix)

- None identified within the Task 2 diff.

#### Important (Should Fix)

- **I1 — Retain rejection ownership throughout passkey verification.** `apps/admin/src/profile-lifecycle.tsx:474` clears `preparedGateRef` before awaiting `completeStepUp`, while invalidation at `:156` can reject only the gate in that ref. Cancel, abort, session replacement, or unmount during an unresolved passkey attempt therefore leaves the mutation's prepared promise pending until that attempt eventually settles, potentially indefinitely. The UI meanwhile releases its busy gate, allowing another flow while the old factor work remains outstanding. Keep the active gate rejectable until it is settled, use a separate verification-started flag/stage to prevent duplicate verification, and clear it only by identity. Add a regression that cancels with `completeStepUp` deliberately unresolved and observes immediate prepared-promise rejection without resolving the credential promise.

- **I2 — Recheck operation ownership and current authority at explicit handoff.** `apps/admin/src/profile-lifecycle.tsx:498` invokes `resourceRef.current?.handoff()` without a generation/client/revision/freshness/capability/privacy/signal check. Freshness can expire through the supplied callback after the ready render without causing a rerender; capability removal also does not trigger the cleanup effect at `:292`. The still-visible Save button can therefore initiate a download after its authority has ceased to be current. Bind the ready resource to its operation identity and revalidate the full current boundary synchronously on every Save click; invalidate/revoke on failure. Add a test that changes callback freshness without rerendering before Save, plus capability removal while ready, and assert no anchor click and immediate URL cleanup.

- **I3 — Settle stale completion paths before discarding their results.** `apps/admin/src/profile-lifecycle.tsx:388` returns when `operationCurrent` fails, and `:423` wipes downloaded bytes then returns, but neither path clears the operation, duplicate lock, or busy state. When the freshness callback changes during execution/download without a React rerender, no effect has performed invalidation; these branches leave a permanently pending modal and the parent's mutation gate held. Capability loss during a pending operation has the same problem because the invalidation effect does not observe capability changes. Distinguish an obsolete generation (leave the newer owner alone) from the same generation whose authority failed (invalidate and clean up that owner, reporting the appropriate unconfirmed/delivery outcome). Test freshness loss without rerender during both pending mutation and pending download, including late-byte wiping, cleared busy state, and no success publication.

- **I4 — Preserve focus when dialog stage controls disappear.** `apps/admin/src/profile-lifecycle.tsx:311` moves focus only into the confirmation input. Submitting removes that input and the focused Prepare button; verifying similarly removes the focused Verify button at `:705`. Browser focus then falls outside the dialog, so its `onKeyDown` handler cannot contain the next Tab or receive Escape. Existing keyboard coverage exercises only the confirmation stage. Move focus to a persistent dialog container or appropriate enabled control on each stage transition, and cover confirmation → preparing/review → verifying/executing → ready using actual focus changes and Tab/Shift-Tab/Escape. Preserve the current opener restoration behavior.

#### Minor (Nice to Have)

- None beyond the blocking lifecycle/accessibility findings above.

### Assessment

- **Task quality: Needs fixes.** The bounded artifact helper and primary sequence are clear, but ephemeral ownership is incomplete at the retained factor promise, stale completion, and explicit handoff boundaries; keyboard focus also fails when the active controls are replaced.
- **Checks performed:** Read the brief, full normative design, binding Global Constraints, implementation report, hash manifest, and all diff hunks. Used diff metadata solely to resolve finding line numbers. SHA-256 checks on all seven owned files match the v1 manifest exactly. Base/HEAD are the supplied `f779ee813929fdcf142d4adc681d2704c83f3a09`; no Git commands or source mutations were performed.
- **Validation limits:** The report records 37 passing covering tests, clean TypeScript, and clean scoped ESLint; these runs were not repeated. Findings follow directly from the frozen control flow, so no additional tests or broader source inspection were needed. No App/client source crawl, browser/listener, install, or real-system access was performed.
