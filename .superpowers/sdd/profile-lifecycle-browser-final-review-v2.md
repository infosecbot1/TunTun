# Final integrated profile lifecycle browser review — v2

## Strengths and finding resolution

- **V1 Important 1 resolved — controller-owned post-delete page invalidation.** `apps/admin/src/profile-lifecycle.tsx:504` invokes deletion-only replacement after the exact executed result, parent completion callback and current-operation/authority checks. At `:263`, replacement disables initial-seed reuse and advances page generation; `:266` clears page/cursor/history before the single fresh first-page request, and `:280` preserves the cleared unavailable state on rejection. Ordinary navigation retains its previous behavior. `apps/admin/src/profile-lifecycle.test.tsx:795` deletes from a continuation page while an older first-page request is unresolved, checks the exact cursor request sequence, and verifies no stale label/actions/navigation during the new request or after failure. Resolving the older request cannot refill the cleared view. This directly covers the missing controller/App cache seam from v1 without optimistic deletion.

- **V1 Important 2 resolved — focus follows committed closure.** `apps/admin/src/profile-lifecycle.tsx:170` records a restoration request; the layout effect at `:369` consumes it only after the operation is closed. It checks the epoch, connected/enabled opener, current external focus and fallback focus success. Deletion requests the stable section heading at `:501`, so subsequent refresh completion does not remove its focus target. Opening another operation invalidates pending restoration. The old manual DOM-removal test is replaced by the actual deferred refresh sequence at `apps/admin/src/profile-lifecycle.test.tsx:795`, which checks heading focus during pending and after empty/failure outcomes. Tests at `:869` and `:888` also cover cancellation from a disabled opener and preservation of newer-dialog/user-selected focus. The existing stage focus and keyboard containment remain intact.

- **V1 Important 3 resolved within the offline evidence boundary — directly reachable equivalent preemption controls.** `apps/admin/src/profile-lifecycle.tsx:844` renders the optional parent-owned slot inside the modal in every operation stage, outside the profile action group and inside the existing keyboard cycle. `apps/admin/src/app.tsx:929` supplies the same `PrivacyShieldControl` and optional logout action while retaining the original rail controls. Both logout locations use `handleLogout` at `:753`, which synchronously invalidates local operations and clears freshness before `onLogout`; both privacy controls reuse `handlePrivacyActivation` at `:595`. Availability, active/pending state and labels still come from App's existing logic. No new client method, capability, factor or remote authority is introduced.

- The I3 regressions now select controls **within the dialog**, rather than treating a direct click on the covered rail as reachability evidence. `apps/admin/src/app.test.tsx:533` checks both original and modal controls and Tab/Shift-Tab behavior; `:564` covers confirmation, preparing, review, verifying, executing, download and ready stages. `:636` preempts an unresolved real-client factor through the modal without Cancel/Escape and verifies no mutation retry/download. The existing real-client body and ready-resource tests now use those modal controls and retain their synchronous abort/revocation-before-side-effect assertions. `:670` preserves unavailable privacy capability while leaving supported logout available.

- Styling remains scoped to the new control group at `apps/admin/src/styles/global.css:916`, with its narrow-layout column rule at `:1010`. The correction uses existing localized labels and leaves i18n, download-resource, client, contract, AdminRoot and backend source/test paths unchanged.

## Design/plan alignment

The refinement at `docs/superpowers/specs/2026-09-20-profile-lifecycle-browser-design.md:169` and the optional slot at `docs/superpowers/plans/2026-09-20-profile-lifecycle-browser.md:59` satisfy the original requirements rather than waive them. The original global controls remain outside the panel; reachable equivalents reuse parent-owned behavior within the modal. This preserves both modal focus containment and preemption without creating another authority model. The post-delete page-clear and commit-phase focus clarification makes the original cache/focus obligations explicit. No recipient, recovery/Resume, wire/schema, installed capability/SSE or release decision is made.

The v1 whole-increment assessment of unchanged behavior remains applicable: exact-label/prepared-passkey ownership, exact generated-derived result guards, session and stale-response fencing, accepted-nonce versus ambiguous-dispatch cancellation, queue-tail ownership, one redemption, bounded ephemeral Blob/URL handling, source independence, shared mutation exclusion, parent cache invalidation, login/logout ownership and historical backend fixture scope remain accepted. The five-path correction closes the outstanding seams identified by that review.

## Issues

### Critical (Must Fix)

- None identified.

### Important (Should Fix)

- None outstanding. V1 Important 1–3 are resolved by the inspected correction and corresponding regression evidence.

### Minor (Nice to Have)

1. **Retained: fixed readiness drains.** `tests/unit/admin/client.test.ts:226` still drains 50 microtasks. Prefer explicit deferred milestones when maintaining these tests. This remains a non-blocking test-maintenance observation; the file is unchanged from v1.
2. **Retained: backend warnings.** `.superpowers/sdd/profile-lifecycle-browser-root-verification.md:171` records the inherited LangGraph `allowed_objects` pending deprecation; `:172` records two Python 3.12 multiprocessing-fork warnings from intentional crash-boundary tests. The backend selection remains 120 passed with three warnings. Track dependency/crash-harness compatibility separately, without suppressing warnings or construing historical fixtures as current child authorization.
3. **Retained: Vite outDir notice.** `.superpowers/sdd/profile-lifecycle-browser-root-verification.md:21` retains the outside-project/not-emptied notice for the new private build directory. It is non-blocking: the build passed, no destructive emptying override was used, and no deployment is claimed.

No new Minor finding is raised. The implementation appendix also records an earlier scoped ESLint invocation from the wrong working directory; the established repository-root scoped command and root full ESLint subsequently exited 0 without unrelated source changes or suppression. That corrected invocation issue is not an outstanding code finding.

## Recommendations

- Complete the root-owned final preservation/acceptance bookkeeping against the frozen v2 manifest. No further source correction or redundant broad rerun is requested by this review.
- Carry all three inherited Minor observations into later triage.
- Preserve the separately authorized rendered-browser gate: actual pointer hit-testing, 320px visual layout, browser download UI and assistive-technology behavior are not established by JSDOM. Installed capability/SSE, physical passkey/robot behavior, successful disk saving and the broader Phase 1 work remain separate acceptance obligations.

## Assessment

**Spec compliance: Approved for the initial offline browser increment.**

**Final integrated quality: Approved.** All three v1 Important findings are resolved; no Critical or Important finding remains. The parent-owned equivalent modal controls are a bounded implementation of the original preemption requirement, and the deletion correction addresses both the panel-owned cache and actual committed focus transition.

**Merge/deployment/home-readiness authorization: Not provided.** Offline increment acceptance does not establish real browser, installed, physical or full Phase 1 acceptance.

## Checks and evidence

- Retained the full normative design/plan, final-v1 review and requesting-code-review template from the initial whole-increment review. Read the complete combined-fix brief, newest Task3 appendix, final-v2 manifest, v1→v2 packet comparison and root's newly prefixed terminal verification block. Continued the packet comparison after initial tool-output truncation; all corrective hunks and documentation changes were read.
- Compared all 20 manifest entries with current files using read-only SHA-256: **20 checked, zero mismatches**. Comparing manifests found exactly five changed source/test paths (panel pair, App pair and scoped CSS), two changed documentation paths, and **13 unchanged source/test paths**. No unchanged source was reopened for a broad re-audit.
- Checked the actual corrected page replacement, focus effect, slot placement, shared logout handler and inherited privacy-control disabled logic to resolve the named integration risks. These match the packet and do not weaken the prior ownership or mutation gates.
- Implementation evidence at `.superpowers/sdd/profile-lifecycle-browser-task-3-report.md:236` records genuine pre-fix REDs for retained deleted rows, BODY focus and absent modal privacy controls. The disabled-opener cancellation regression was already green and is correctly not claimed as a new RED. At `:268`, the focused selection reports **13 passed/90 excluded by selection**; at `:279`, the covering run reports **128 passed in five files**, no failures/skips/warnings. Whole TypeScript and repository-root scoped ESLint exit 0 are recorded at `:284` and `:290`.
- Latest root evidence at `.superpowers/sdd/profile-lifecycle-browser-root-verification.md:13`: `node node_modules/vitest/vitest.mjs run` reports **334/334 tests in 12 files**, 36.00s, no failures/skips/warnings; whole TypeScript and full ESLint exit 0. Vite exits 0 with 41 modules into `/private/tmp/tuntun-profile-lifecycle-final-build.TrFZpI`, retaining the notice above. All commands are terminal. These are root/worker runs inspected as recorded evidence, not reviewer reruns; overlapping selections are not summed.
- Backend compatibility remains the previously reviewed **120 passed/3 warnings**, because the backend fixture and production backend sources did not change in this correction. The initial whole-increment review's backend scope limits remain in force.
- No additional diagnostic or test suite was needed or run in this rereview. No source/Git/installed/live-system changes, installs, listeners or browser sessions were performed. Sole write: this v2 report via `apply_patch`.
