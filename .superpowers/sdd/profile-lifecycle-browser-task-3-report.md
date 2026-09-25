# Task3 App integration — frozen for independent review

## Frozen Task3 v1

All four Task3 source/test files frozen. Actual exported-client synthetic transport
is exercised (not a mocked ProfileLifecyclePanel or profile mutation): exact raw
label/same idempotency key, passkey options/assertion/verify, direct-result/malformed
rejection, one download and explicit handoff, executed-delete invalidation. Added
paired shared-mutation exclusion tests prove generic/profile ownership both ways
while privacy/logout remain enabled. Existing provider payload assertions retained
with semantic enabled-state waiting. All additions are offline; no actual browser,
passkey, installed-capability or home readiness claim.

Final Task3 covering from apps/admin:
`DEBUG_PRINT_LIMIT=500 node node_modules/vitest/vitest.mjs run src/app.test.tsx src/admin-root.test.tsx`
root34768 TERMINAL exit0:74passed/2files (App67,AdminRoot7),28.46s, no warnings.
`node node_modules/typescript/bin/tsc --noEmit`:root6486 exit0, no output.
`node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src/app.tsx apps/admin/src/app.test.tsx apps/admin/src/admin-root.tsx apps/admin/src/admin-root.test.tsx --max-warnings 0`:root89236 exit0, no output.
Scoped diff-check exit0. Earlier72case run is superseded by these two added lock
cases, not summed. Final review/full admin build remain open.

Frozen SHA256:
- app.tsx:9ed5e9f6b3c82532307d68772230a5b4b1ef0cca316a95fa79331541e8abbfd0
- app.test.tsx:f4d194fbafbc79a19557e2531f7e3cee9002027adcf55e5cb7271427ccc16d01
- admin-root.tsx:df3492c896b0962c59b22c9d0e04239b56c3a0259d5e62f6d171118d12087bdf
- admin-root.test.tsx:0591554eb128c4cc5e75ab91b6fafc72a310f3a84cdb497a16746d403639dd05

AdminRoot evidence details in profile-lifecycle-browser-root-session-report.md.
Task2-v1 review fixes are independently in progress; Task3 review must not certify
those moving panel internals. Root callback invalidates cache/read generation only,
not operation ownership, so its delete-completion publication cannot synchronously
replace the panel owner. Final integrated review still covers all callback seams.

Source scan found no storage/logging/HTML-rendering/private-value navigation in
the new flow. App history writes only known route IDs; profile cursor history is
in-memory, not browser history. Actual leak controls are additionally observed by
happy-flow transport tests. No changes to backend advertised capabilities or SSE.

## Current integration evidence (2026-09-21)

Real-client fixture originally attempted JSON.parse(String(ArrayBuffer)); corrected
test-only decoding to await new Response(init.body).text(), preserving real wire
bytes. Root72769 then passed real export/delete+independent section, with genuine
post-delete cache RED (expected fresh approval read, got zero). Added affected
view invalidation/read-generation fencing; root7144 GREEN4pass43skip.

Root15088 App/AdminRoot covering:53pass1fail. Existing provider test clicked both
mutations immediately despite the new shared lock. Wait for second control to be
enabled before its click; both real requested payload assertions remain unchanged.

Root10013: seven new integration paths GREEN, StrictMode parent cleanup RED
(aborted lifetime signal survived replay, profile unavailable), two malformed-case
tests selected another section's existing alert. Corrected those test queries.
App layout-effect setup now replaces only an already-aborted local controller;
cleanup still synchronously aborts ownership. Root98603 GREEN10pass46skip.

Root95772 GREEN6pass56skip: real transport body-reading abort before route/privacy/
logout, fresh nonce/auth preserved, no Blob/redeem retry; missing method/capability/
SSE boundaries cannot dispatch. Root17034 GREEN2pass63skip: export invalidates only
approval/audit cache, unaffected initial profiles/memories/backups preserved; old
approval read cannot repopulate after export/navigation to a fresh read.

Root6957 genuine RED: late generic prepared callback reopened a dialog after route
exit. Callback now checks exact operation owner/abort before publishing preparation.
Covering root34814 (App+AdminRoot) GREEN72tests/2files,14.10s. Root59864 whole-admin
tsc exit0; root81379 four-file scopedESLint exit0; scoped diff-check0. Full admin
Vitest/build and Task3 independent review still required. Task2 four-finding fix
wave is running separately; these tests do not accept its unresolved source.

Task1-v2 six hashes verified, source review Approved; backend fixture review
Approved after120pass3warnings. Backend6435 is terminal112pass8fail, superseded
by the explicit historical-fixture correction, not live. No production backend
change. Root baseline audit280prior,272unchanged/8assignedoverlaps/10newlydirty,
current290; HEAD unchanged/indexempty. Baseline additions include clean-HEAD
AdminRoot/CSS/securitytest plus six new modules/tests, not all untracked files.

Root owns app.tsx/app.test.tsx. AdminRoot two-file session subtask is delegated to
profile_lifecycle_root_session; its report joins this task's review.

## Initial TDD evidence

From apps/admin:
`node node_modules/vitest/vitest.mjs run src/app.test.tsx -t 'clears protected initial|renders Profile data independently|locks a generic'`

RED exec15955 terminal exit1:3 failed,40 skipped. Real facade clearSession left
the initial protected profile heading in DOM; independent Profile data heading
was absent; two immediate approval clicks dispatched two mutate calls. Failures
are missing session ownership/panel/duplicate admission, not setup errors.

Root starts the session-scoped App reset and synchronous generic mutation lock.
Panel integration waits for Task2's actual API. No acceptance claim yet.

GREEN initial session/duplicate tests:exec71538 terminal2pass41skipped.
Further RED late generic factor after route exit:exec78723 terminal1fail43skipped,
old callback incorrectly released grant. Root added synchronous local invalidation
and exact pending-operation checks. Focused combined GREEN exec77030:3pass41skipped.

Real-client App export/delete RED:exec33856 terminal2fail44skipped, missing actual
profile operation controls. Fixture exercises real status stream/nonce/profile/
prepared428/passkey-options/assertion/verify/execution/download, no mocked facade.
Test success wording aligned with actual newly authored i18n key before integration.

Backend compatibility command started once, root-owned exec6435 LIVE:
`.venv/bin/pytest tests/integration/api/test_owner_profile_routes.py tests/security/test_downloads.py tests/security/test_export_download_cleanup.py tests/contract/test_owner_api_openapi.py -q --tb=short`.
Poll same handle, never restart solely on timeout. Backend sources are untouched.

## Task3 obsolete same-facade login correction — frozen for review (2026-09-21)

Resolved Important finding 1 from
`profile-lifecycle-browser-task-3-review-v1.md`. The real facade now gives every
login attempt bounded local ownership. A newer attempt, explicit `clearSession`
(including while signed out), logout invocation, or unexpected loss of the current
concrete session invalidates an older login. Ownership is checked after proof-key
creation, passkey-options I/O, credential acquisition, proof-key export and login
verification, before any subsequent prompt/request and again before installation.
An obsolete success or failure becomes inert: it cannot install, publish, clear or
overwrite a newer attempt/session.

The existing logout fence is preserved in both completion orders. A login begun
after logout invocation survives whether it installs before the old logout settles
or its verification remains pending until after the old concrete client is cleared.
Intentional concrete-client clearing for that older logout therefore publishes the
old session loss without invalidating the newer login owner. No wire/schema, server,
factor, credential-storage, retry or revocation behavior changed.

The required real AdminRoot interleaving uses one actual facade with synthetic
transport/WebAuthn fixtures: root login A pauses at verification; direct same-facade
login B installs and publishes; B logs out; late A is released and remains signed
out; a fresh login C is enabled and completes. It does not mock facade publication.
That regression exposed a second local ownership bug after the facade fix: logout
invalidated A's callback but left `pending=true`, permanently disabling the returned
login shell. Controller authorization reopened `admin-root.tsx` only for the proven
one-line `setPending(false)` correction; no other AdminRoot production behavior was
changed.

### TDD evidence

From `apps/admin`:

`node node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts src/admin-root.test.tsx -t 'keeps a newer same-facade|stops a signed-out|does not install a pending|lets a login started|keeps late same-facade'`

Initial genuine RED, chunks `9024db`/`c05dbd`, exit 1: 4 failed, 1 passed,
52 skipped. Late A published revision 2 instead of 1; signed-out clear proceeded to
verification I/O; logout allowed pending A to install; the real root reopened App
after B logout. The pre-existing later-login/older-logout completion direction was
already green.

After the facade ownership fix:

`node node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts -t 'keeps a newer same-facade|stops a signed-out|does not install a pending|lets a login started|logs in with fixed'`

GREEN chunk `a897fc`, exit 0: 5 passed, 44 skipped. This includes the normal current
login succeeding. Re-running the real root alone then produced the distinct expected
RED, chunk `3d893b`, exit 1: App stayed closed and the facade stayed signed out, but
the only button remained disabled as `Checking passkey`. After the bounded root fix,
the same command was GREEN, chunk `72e8b7`, exit 0: 1 passed, 7 skipped.

Both logout/login completion orders were then selected explicitly:

`node node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts -t 'lets a login started after logout'`

GREEN chunk `db9162`, exit 0: 2 passed, 48 skipped.

### Final verification

Required covering command from `apps/admin`:

`node node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts src/admin-root.test.tsx src/app.test.tsx src/api/profile-lifecycle-contract.test.ts`

Chunk `9a0deb`, exit 0: 172 passed in 4 files (owner client 50, AdminRoot 8,
App 67, profile contract 47), zero failures and no warnings.

Whole TypeScript:
`node node_modules/typescript/bin/tsc --noEmit`
chunk `c53fe4`, exit 0, no output.

Scoped ESLint, expanded from the brief's original three files only because the
confirmed pending-state RED authorized the fourth source:
`node node_modules/eslint/bin/eslint.js --config eslint.config.js src/api/owner-console-client.ts src/api/owner-console-client.test.ts src/admin-root.tsx src/admin-root.test.tsx --max-warnings 0`
chunk `3c2db6`, exit 0, no output.

Scoped `git diff --check` and path/status audit: chunk `95fd87`, exit 0, no diff
errors. No Git writes, install/download, listener, real browser/passkey/network,
provider/hardware/database/Keychain operation was performed.

### Frozen changed paths and SHA-256

- `apps/admin/src/api/owner-console-client.ts` — `b775c9ec35ae4200262337321297f1b7a6ec047a1954cff7b4a3a7a87a296ba1`
- `apps/admin/src/api/owner-console-client.test.ts` — `60b62ef2f68ae2328bca61ec2db676071305ddc1b2aee896f4e5658743423608`
- `apps/admin/src/admin-root.tsx` — `7a71431e8c7f94b6746e014feb0b5dcbd191b532e6d56ba393793ecaae3b6d59`
- `apps/admin/src/admin-root.test.tsx` — `a496e5e859a6d3fdd2b8822b01e2b08d135c0061b0becf20e109d5b96de3e4a9`
- `.superpowers/sdd/profile-lifecycle-browser-task-3-report.md` — appended evidence
  record; self-hash intentionally omitted because the hash would change the file.

Pre-correction source/test hashes were client `03e590110a9a5fd64d7ae4543db2de7d7770b62a8f9b8feef81934397862f8ed`,
client test `d10e3fdf5e467e0b566e3e7fc6146ba16e0d57d657d7fb44618841e8d3367708`,
AdminRoot `df3492c896b0962c59b22c9d0e04239b56c3a0259d5e62f6d171118d12087bdf`,
and AdminRoot test `0591554eb128c4cc5e75ab91b6fafc72a310f3a84cdb497a16746d403639dd05`.

These four source/test files are frozen for the same Task3 reviewer's independent
review. Task2 panel internals remain independently moving and unreviewed here. Full
admin Vitest/build, integrated review and actual browser/installed/physical
acceptance remain controller-owned; this correction claims only offline local
session/login ownership behavior.

## Final-review Important 1–3 correction wave (2026-09-21)

Resolved all three Important findings from
`profile-lifecycle-browser-final-review-v1.md` within the authorized panel/App/
profile-dialog style scope.

1. Executed deletion now uses a deletion-only page replacement mode after the
   exact result, parent callback and current-authority checks. It consumes the
   initial seed, advances the page generation, clears page/cursor/history before
   requesting `profilePage(null)` once, and leaves an unavailable empty controller
   on rejection. Ordinary navigation still retains its prior page on failure. The
   regression deletes from a continuation page while an older first-page request
   is unresolved; neither the old request nor refresh rejection can restore the
   deleted row/actions/cursor history.
2. Focus restoration is a commit-phase layout effect instead of a queued
   microtask. Deletion explicitly targets the stable Profile data heading while
   refresh is pending and after either outcome. Ordinary closure uses only a
   connected, enabled opener after commit, and an epoch plus active-focus guard
   prevents a stale restoration from taking focus from a newer dialog or a
   user-selected external control. Cancellation while the opener is disabled by
   preparation is covered.
3. `ProfileLifecyclePanel` accepts the approved optional parent-owned
   `preemptiveControls` slot and renders it inside the modal, outside the profile
   action group, in every stage. App supplies the existing `PrivacyShieldControl`
   and optional logout button with unchanged availability/pending rules. Both
   logout locations share one handler that invalidates local operations and clears
   freshness before `onLogout`; both Privacy Shield locations reuse
   `handlePrivacyActivation`. Dialog tests use the inner controls directly, not
   covered rail nodes. No new i18n key or authority/network behavior was added.

### Genuine RED evidence

From `apps/admin` before production edits:

`node node_modules/vitest/vitest.mjs run src/profile-lifecycle.test.tsx -t 'clears a continuation page|restores focus after commit'`

Exit 1: 2 failed, 1 passed, 27 skipped. Both deletion outcomes retained
`Continuation target` and its controls during the deferred refresh. The separate
disabled-opener cancellation regression was already green at baseline.

The same deletion regression was then ordered to expose the independent focus
failure first:

`node node_modules/vitest/vitest.mjs run src/profile-lifecycle.test.tsx -t 'clears a continuation page'`

Exit 1: 2 failed, 28 skipped. `document.activeElement` was `BODY`, not the Profile
data heading, for both deferred empty success and rejection.

`node node_modules/vitest/vitest.mjs run src/app.test.tsx -t 'places equivalent privacy and logout controls'`

Exit 1: 1 failed, 67 skipped. Testing Library found no accessible Activate Privacy
Shield button inside the dialog; only profile prepare/cancel controls were present.

These were behavior failures, not setup/type errors. No production source had been
edited when they were recorded.

### GREEN and covering evidence

Focused final regression selection from `apps/admin`:

`node node_modules/vitest/vitest.mjs run src/profile-lifecycle.test.tsx src/app.test.tsx -t 'clears a continuation page|restores focus after commit|does not let a stale restoration|places equivalent privacy|keeps dialog preemption|preempts a pending real profile factor|keeps missing privacy capability|revokes a real export ready link synchronously on privacy|revokes a real export ready link synchronously on logout|aborts real export body reading before privacy|aborts real export body reading before logout'`

Exit 0: 13 passed, 90 skipped in 2 files. This covers empty/rejected post-delete
refresh, late old-page suppression, committed focus, disabled opener and stale-focus
guards; modal Tab/Shift-Tab reachability through preparing/review/verifying/
executing/ready; unavailable privacy capability with logout retained; and direct
prepared-factor, download-body and ready-resource preemption using the real facade
with synthetic transport.

Required five-file covering command from `apps/admin`:

`node node_modules/vitest/vitest.mjs run src/profile-lifecycle.test.tsx src/profile-download.test.ts src/app.test.tsx src/admin-root.test.tsx src/i18n.test.ts`

Exit 0: 128 passed in 5 files (ProfileLifecycle 31, ProfileDownload 12, App 72,
AdminRoot 8, i18n 5), zero failures/skips/warnings.

Whole TypeScript from `apps/admin`:

`node node_modules/typescript/bin/tsc --noEmit`

Exit 0, no output.

Scoped ESLint from the repository root, including every changed TypeScript file:

`node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src/profile-lifecycle.tsx apps/admin/src/profile-lifecycle.test.tsx apps/admin/src/app.tsx apps/admin/src/app.test.tsx --max-warnings 0`

Exit 0, no output. An earlier apps/admin-cwd invocation applied the flat-config
file matching differently and reported the inherited exported
`classifyRouteOrigin`; the established repository-root scoped command above is the
authoritative clean result and required no unrelated suppression/source change.

Scoped `git diff --check` for tracked owned files plus an explicit trailing-
whitespace scan for the untracked-at-HEAD panel pair exited 0. The final-v1 manifest
audit differs only on these five owned paths plus root's independently confirmed
post-review normative design/plan clarifications. Root separately verified the 11
unowned source/test hashes. No Git write, install/download, listener, real browser,
network, physical passkey/hardware/provider, installed database/Keychain or
deployment action occurred. No live test process remains.

### Frozen changed paths and SHA-256

- `apps/admin/src/profile-lifecycle.tsx` — `bdce8cf1b06fb0c1c7625589e31f1be5a2a522223e84648d5e925e12cbe9321b`
- `apps/admin/src/profile-lifecycle.test.tsx` — `1e01b077138a1cd45800c6aa12abdf6070e5a6ae114de4efdd793cb923f22a32`
- `apps/admin/src/app.tsx` — `31ea78456a395359c9810a839161d473761bb9ec54fdf42bbfdc0a3908af749c`
- `apps/admin/src/app.test.tsx` — `d9cea810885c17a7c4cf4fc1c9da89bab38e6ecd39b4af9edb8b639986b97ec1`
- `apps/admin/src/styles/global.css` — `2574daa8ae3cf0fd2ec81a5c0eda9e34d9d5844e4061169e5f479ccfa55a0198`
- `.superpowers/sdd/profile-lifecycle-browser-task-3-report.md` — appended evidence;
  self-hash intentionally omitted.

Retained limits: JSDOM establishes DOM/keyboard/ordering behavior but not real
pointer hit-testing, rendered 320px layout, browser download UI, installed
capability/SSE state or physical passkey behavior. Root owns whole-admin/full-lint/
production-build verification and the same final-reviewer gate.
