# Spec compliance: ❌ Issues found

- Task3 misses the obsolete-login requirement for same-facade session replacement: `apps/admin/src/admin-root.tsx:75` accepts every session publication, independently of the login attempt checks at `apps/admin/src/admin-root.tsx:113`. See Important finding 1.
- App ownership/cache integration is compliant within the reviewed scope: `apps/admin/src/app.tsx:369` supplies a stable complete client or null; `apps/admin/src/app.tsx:915` renders Profile data independently of PrivacyAccessView; `apps/admin/src/app.tsx:405`, `:586`, `:598`, `:746`, and `:773` synchronously invalidate before navigation/privacy/logout side effects.
- ⚠️ Cross-task obligation: `apps/admin/src/app.tsx:915` relies on Task2 to subscribe synchronously to parent abort/session changes, recheck current authority before factor release/publication, own paging reset after deletion, and suppress/erase late artifacts. Task2 source was intentionally not reviewed while its independent fix/review was in progress. This verdict does not accept those moving internals.
- ⚠️ Cross-task obligation: `apps/admin/src/app.test.tsx:521` exercises the real Task1 facade and synthetic transport, but Task1 contract correctness rests on its separately approved review. Full admin Vitest, full lint, production build, final integrated review, and the recorded backend compatibility gate remain controller-owned acceptance work. No actual browser, installed capability, or physical acceptance is established here.

# Strengths

- `apps/admin/src/app.tsx:263` discards initial protected fixtures on session scope changes. `apps/admin/src/app.tsx:389` clears exactly the affected cached resource sets, invalidates fixture reuse, and advances the read generation; `apps/admin/src/app.tsx:470` and `:554` prevent obsolete reads/searches from repopulating that state.
- `apps/admin/src/app.test.tsx:521` traverses App, the real client, preparation, passkey options/assertion/verification, same-key execution, actual one-time redemption, and explicit DOM handoff. It checks exact combining-character labels, duplicate factor clicks, storage/URL absence, and executed deletion refresh.
- `apps/admin/src/app.test.tsx:360` and `:432` cover ready-URL revocation and live-body cancellation before route/privacy/logout side effects. `apps/admin/src/app.test.tsx:490` checks shared mutation exclusion in both directions while keeping privacy/logout enabled.
- `apps/admin/src/admin-root.tsx:84`, `:113`, and `:141` fence obsolete UI promise callbacks and provided-client replacement; `apps/admin/src/admin-root.test.tsx:298` and `:329` use real client instances for those replacement cases.

# Issues

## Critical

- None identified in the assigned diff.

## Important

1. **Fence obsolete login installation/publication on the same facade.** `apps/admin/src/admin-root.tsx:75` unconditionally applies the facade's published authentication, while `apps/admin/src/admin-root.tsx:113` checks only the later promise callback. The focused unchanged-client check at `apps/admin/src/api/owner-console-client.ts:577` shows that `loginWithPasskey()` installs its verified session and publishes the revision before resolving, without a login/session generation guard. Consequently, an initial root login A can remain pending while a second login replaces the session on that same facade; after the replacement session is logged out, A's late verification installs a session again and the subscription reopens the protected App. Incrementing `attemptRef` at `apps/admin/src/admin-root.tsx:141` does not stop this subscription path. This violates the explicit requirement that an obsolete login cannot revive a session. Coordinate a bounded session/login generation fence at the installation boundary (a root `.then` check alone is insufficient), and add a real-client deferred-verification regression covering same-facade replacement and logout. Existing tests at `apps/admin/src/admin-root.test.tsx:298` and `:329` replace the facade object, so they do not cover this case. This is a code-derived finding; no additional test was executed.

## Minor

- None raised.

# Assessment

- **Spec compliance:** Needs fixes for Important finding 1; the App portion passes its bounded review, subject to the stated Task1/Task2 integration obligations.
- **Task quality:** Needs fixes. The App delta has clear ownership, correctly scoped cache invalidation, and meaningful real-client synthetic coverage. AdminRoot's promise guard does not cover the earlier session-publication side effect on a reused facade.
- **AdminRoot subreview:** Needs fixes for finding 1. Concrete-client logout completion fencing is sound in the focused unchanged-client check at `apps/admin/src/api/owner-console-client.ts:608`; the unresolved path is obsolete login installation/publication.

# Checks and evidence limits

- Read the Task3 brief, normative design in full, plan Global Constraints verbatim, Task3 report, and bounded AdminRoot report. Read the four-file incremental diff once in nonoverlapping segments; subsequently generated line references from its hunk metadata. Did not reread changed source files.
- Verified all four current SHA-256 values match `profile-lifecycle-browser-task-3-v1-hashes.json` and the frozen report: App `9ed5e9f6b3c82532307d68772230a5b4b1ef0cca316a95fa79331541e8abbfd0`; App tests `f4d194fbafbc79a19557e2531f7e3cee9002027adcf55e5cb7271427ccc16d01`; AdminRoot `df3492c896b0962c59b22c9d0e04239b56c3a0259d5e62f6d171118d12087bdf`; AdminRoot tests `0591554eb128c4cc5e75ab91b6fafc72a310f3a84cdb497a16746d403639dd05`.
- One focused outside-diff check: named risk was same-facade session replacement during in-flight login/logout. Located and inspected only the real facade's session publication, clearSession, login, logout, and subscription implementations. This confirmed concrete-client logout fencing and the unguarded login installation boundary.
- Accepted the supplied frozen verification record as reported evidence: 74 covering tests passed across App/AdminRoot with no warnings, TypeScript exit 0, scoped ESLint exit 0. Did not rerun suites, start listeners, use a browser, install dependencies, contact live systems, or run Git commands.
- Sole write: this review report. Base and HEAD are recorded in the supplied package as `f779ee813929fdcf142d4adc681d2704c83f3a09`; no commit or source/index mutation was performed by this review.
