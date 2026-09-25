# Profile browser final review — one coordinated correction wave

Read the complete final-review-v1 report and normative design first. Address its
three Important findings together, with genuine failing regressions before each
production correction. Root independently confirmed the page-retention branches,
microtask focus timing and full-viewport backdrop/dialog-only focus trap. The
reviewer's offline diagnostic reproduces deleted-row/action retention and BODY
focus under deferred success/failure. All three are required behavior, not new scope.

## Exclusive implementation scope

- apps/admin/src/profile-lifecycle.tsx and profile-lifecycle.test.tsx
- apps/admin/src/app.tsx and app.test.tsx
- apps/admin/src/styles/global.css, only profile-dialog rules if required
- apps/admin/src/i18n.ts and i18n.test.ts only if a genuinely new label is needed;
  prefer existing localized Privacy Shield/logout text.
- Append the fix evidence to .superpowers/sdd/profile-lifecycle-browser-task-3-report.md.

Do not edit clients/contracts/download helper/AdminRoot/backend or design/plan.
Root owns documentation updates and review packets. Frozen final-v1 hash manifest
is the pre-fix boundary; preserve all other sources and earlier dirty work. No Git
writes, installs/downloads, real browser/listener/network/passkey/hardware/provider,
installed DB/Keychain or deployment. Use existing offline test tools only.

## I1 — clear the actual post-delete page

Only after this operation's validated executed result and unchanged ownership,
invalidate the panel-owned displayed page, cursor, continuation history and seed
reuse; invalidate old page responses. Do not optimistically remove anything before
execution. Request a fresh first page exactly once. While that request is pending,
neither deleted row nor stale cursor/action may remain; on failure show unavailable
truthfully without restoring old rows. Keep ordinary non-delete page navigation
behavior separate and retain existing32history/session/parent-signal fencing.

RED/GREEN must use a controlled deferred first-page refresh after deletion, for
both empty successful result and rejection, including deletion from a continuation
page. Check old label/actions/cursor/history are absent during pending and after
failure, First reset/current request args, and late old-page response cannot refill.
Preserve existing exact prepared/passkey requirement, callback currentness and
post-delete App cache invalidation. No extra redemption or automatic mutation retry.

## I2 — focus after committed closure

Replace the false-positive manual DOM-removal test with the actual asynchronous
deletion/refresh sequence. Restore focus after React commits the closed dialog and
updated page, not by a microtask that tries an about-to-be-removed/disabled opener.
After deletion the Profile data heading is the stable fallback, immediately during
refresh and after both refresh outcomes. For normal cancellation, use a usable
extant opener after commit. A stale restoration must not steal focus from a newer
operation/session or an unrelated user-selected control. Keep focus containment,
stage focus, Escape and strict-mode behavior. Add coverage for cancellation while
the opener was disabled by a pending operation as well as deferred deletion.

## I3 — directly reachable parent-owned preemption

Root's small internal design refinement is an optional parent-owned
`preemptiveControls?: React.ReactNode` slot rendered INSIDE the existing dialog,
outside the profile mutation action group, throughout every operation stage. App
supplies equivalent Privacy Shield and (when supported) logout controls using the
existing current state, labels and handlers. Keep the original global/rail controls
outside the panel. This adds a reachable equivalent path, not a second authority
model or a change to network behavior. Reuse a shared logout handler so BOTH
locations synchronously call invalidateLocalOperations and clear freshness before
onLogout; reuse existing handlePrivacyActivation/canActivate/PrivacyShieldControl
logic and exact availability/pending rules. Profile busy must not disable them.

Alternatives rejected: raising the rail above the overlay still leaves the focus
trap/aria-modal mismatch; removing modality would weaken the accepted dialog
contract. Parent-owned equivalent controls within the modal preserve both rules.
The panel does not invent privacy capabilities or report remote activation success.
Null/omitted slot supports standalone panel tests; the real App integration must
always supply its available preemptive controls. No new factor/consent/auth route.

Add true DOM/keyboard regressions selecting controls WITHIN the dialog, reaching
them with Tab/Shift-Tab from the dialog cycle, and invoking them without a Cancel
or Escape first. Cover preparing/review/verifying/executing/ready availability and
exact synchronous cancellation/revocation ordering at representative prepared-
factor, download-body and ready-resource boundaries with the actual App/client
synthetic transport. Missing capability must stay unavailable and existing logout
availability must be preserved. Avoid direct fireEvent on the covered rail as
proof. Structural DOM and scoped CSS evidence is allowed; actual browser hit-test,
320px visual layout and physical-passkey behavior remain separately unverified.

## Covering, reporting and freeze

Use systematic-debugging and TDD. Do not fix retained Minor observations in
unrelated client/backend paths. Root accepts bounded slot/API refinement above
under the user's small-design authority; coordinate any further expansion first.

Record each genuine RED and GREEN command/output. From apps/admin run covering:
`node node_modules/vitest/vitest.mjs run src/profile-lifecycle.test.tsx src/profile-download.test.ts src/app.test.tsx src/admin-root.test.tsx src/i18n.test.ts`

Run whole TypeScript and scoped ESLint for all changed TypeScript files, plus diff
check. Append all3finding resolutions, test commands/results, changed-file SHA256,
any warnings/limits to Task3 report. Freeze and return short DONE/concerns summary.
Root owns the subsequent whole-admin/full-lint/build and same-final-reviewer gate;
do not launch broad backend or redundant full suites. No live processes at handoff.
