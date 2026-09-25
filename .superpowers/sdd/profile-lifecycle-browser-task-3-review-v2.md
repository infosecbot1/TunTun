# Spec compliance: ✅ Compliant within Task3 scope

- V1 Important finding 1 is resolved at the session installation boundary. `apps/admin/src/api/owner-console-client.ts:598` assigns a login owner; `:602`, `:604`, `:613`, `:615`, `:620`, and `:625` check that owner after each asynchronous boundary and before installation. Obsolete successes and failures cannot install, publish, clear, or overwrite the current session (`:633`).
- `apps/admin/src/api/owner-console-client.ts:500` invalidates pending login even when already signed out; `:638` invalidates it at logout invocation; `:325` invalidates it on unexpected loss of the current concrete session. Starting a newer login invalidates an older one at `:598`.
- `apps/admin/src/api/owner-console-client.ts:642` and `:651` distinguish the intentional clearing performed by an already-running logout, preserving ownership for a login begun after that logout. The existing concrete-client identity check still prevents an older logout from clearing a newer installed session.
- `apps/admin/src/admin-root.tsx:142` resets the abandoned pending UI state at logout, while the existing attempt fence at `:123` prevents an older completion from changing a newer attempt's pending state.
- The App files are byte-identical to the approved App portion of v1. Its independent Profile data rendering, parent cancellation, mutation exclusion, cache invalidation, and stale-read fencing retain that bounded approval (`apps/admin/src/app.tsx:369`, `:389`, `:405`, `:470`, `:915`).
- ⚠️ Cross-task obligation remains: the final integrated gate must join this approval with Task1's reviewed contract and Task2's final approved paging, callback, factor-release, session/abort, and artifact-cleanup behavior at `apps/admin/src/app.tsx:915`. This re-review does not audit Task2 internals or certify browser/installed/physical acceptance.

# Strengths

- `apps/admin/src/api/owner-console-client.test.ts:321` awaits the old login's completion and checks both revision publications and the authorization header of a subsequent real-client read. This establishes that the newer session, not merely a logged-in boolean, survives stale completion.
- `apps/admin/src/api/owner-console-client.test.ts:382` verifies signed-out clear prevents the subsequent credential prompt and verification I/O; `:416` verifies logout prevents pending login installation without publishing a new session revision.
- `apps/admin/src/api/owner-console-client.test.ts:451` explicitly exercises both logout/login completion orders using deferred transport milestones, including the case where the old session is cleared while the newer login is still awaiting verification.
- `apps/admin/src/admin-root.test.tsx:298` exercises the actual one-facade A → B → logout → late A sequence through real client publication, checks a usable sign-in control, and completes a fresh login C. It covers both the original stale-session problem and the independently observed pending-state regression without mocking facade publication.
- The production correction is bounded: one local login generation, explicit cleanup ownership, checks at the existing asynchronous boundaries, and the single root pending reset. Existing wire payloads, factor selection, remote logout, and client result/paging behavior remain in place (`apps/admin/src/api/owner-console-client.ts:598`, `:638`; `apps/admin/src/admin-root.tsx:142`).

# Issues

## Critical

- None identified.

## Important

- None outstanding. V1 finding 1 is resolved by the installation/publication fence and the corresponding real-client regressions.

## Minor

- None raised.

# Assessment

- **Task quality: Approved.** The fix acts before session publication, covers all asynchronous login boundaries, and preserves newer-login ownership through both old-logout completion orders. The root pending reset addresses the observed usability regression without expanding the authentication protocol.
- **AdminRoot subreview: Approved.** Existing provided-client/attempt fences plus the corrected facade installation boundary and `apps/admin/src/admin-root.tsx:142` satisfy the reviewed session ownership and pending-state requirements.
- **Remaining acceptance obligations:** final integrated review and aggregate verification evidence remain controller-owned. The controller reports 326/326 full-admin tests passing; this review does not independently rerun that suite or make browser, saved-to-disk, installed-capability, or physical readiness claims.

# Checks and evidence

- Read the bounded correction brief and latest Task3 report appendix; retained the full Task3 brief, normative design, and Global Constraints from v1. Reviewed the correction hunks and compared root changes with the v1 package. No changed source file was separately reread and no outside-diff code inspection was needed for this re-review.
- Verified all six current SHA-256 values match the v2 package: App `9ed5e9f6b3c82532307d68772230a5b4b1ef0cca316a95fa79331541e8abbfd0`; App tests `f4d194fbafbc79a19557e2531f7e3cee9002027adcf55e5cb7271427ccc16d01`; AdminRoot `7a71431e8c7f94b6746e014feb0b5dcbd191b532e6d56ba393793ecaae3b6d59`; AdminRoot tests `a496e5e859a6d3fdd2b8822b01e2b08d135c0061b0becf20e109d5b96de3e4a9`; owner client `b775c9ec35ae4200262337321297f1b7a6ec047a1954cff7b4a3a7a87a296ba1`; owner-client tests `60b62ef2f68ae2328bca61ec2db676071305ddc1b2aee896f4e5658743423608`.
- Mechanically compared the later, previously approved Task1 facade/source-test hunks with Task1-v2, ignoring line-number shifts: both are identical. The inspected earlier merged hunks preserve the accepted profile/download APIs while adding the explicit login ownership checks.
- Recorded evidence, not a reviewer rerun: `node node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts src/admin-root.test.tsx src/app.test.tsx src/api/profile-lifecycle-contract.test.ts` reported 172 passed in four files, exit 0, no warnings. The appendix also records the intended session and pending-state REDs, focused GREENs, whole TypeScript exit 0, and scoped ESLint exit 0 with no output.
- No covering suite was rerun because no concrete unanswered code doubt required one. No source/Git mutation, install, listener, browser, or live-system operation was performed. Sole write: this report.
