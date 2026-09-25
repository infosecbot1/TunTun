# Task3 obsolete same-facade login correction

Read profile-lifecycle-browser-task-3-review-v1.md and the normative browser design.
Root source check confirms its one Important finding: loginWithPasskey installs
and publishes before AdminRoot's promise guard can reject an obsolete completion.
This is a small internal ownership repair to the existing session contract, not
a new authentication/recovery protocol or server capability change.

## Exclusive scope

- apps/admin/src/api/owner-console-client.ts
- apps/admin/src/api/owner-console-client.test.ts
- apps/admin/src/admin-root.test.tsx
- apps/admin/src/admin-root.tsx only for the confirmed pending-state ownership
  correction below (root-authorized follow-up)
- append profile-lifecycle-browser-task-3-report.md

Do not modify App, unrelated AdminRoot production, panel, low-level transport, generated
contracts, backend or another report. Coordinate any additional source need first.
Task1's accepted facade bytes are deliberately reopened only for this correction;
all unrelated prior client paging/result/cancellation behavior is preserved.

## Required behavior and proof

1. Reproduce the real AdminRoot interleaving with one actual facade and synthetic
   transport: root starts login A and its verification is deferred; login B on
   that same facade completes, installs a session; logout B; late A response must
   not install/publish/reopen protected App. Do not mock the facade publication.
   Capture intended RED before production changes.
2. Use bounded login-attempt/current-session ownership at the installation boundary.
   A later login attempt, explicit clearSession (including while already signed
   out), logout invocation or loss/replacement of the captured session invalidates
   the older pending login. After every async boundary before another credential
   prompt/request and before installation, validate current ownership. Never let a
   stale completion clear or overwrite a newer live session or newer attempt.
3. Cover late A after B success (without logout), clear while signed-out A pending,
   logout invalidation of a pending login, and the normal current login succeeding.
   Preserve existing concrete-client logout-completion fencing: a new login started
   after logout began is not cleared by that old logout's completion.
4. No server/wire/schema change, no new auth factor, no ambient credentials, no
   browser storage, no automatic retry or remote-revocation claim. Only local
   stale-session installation/publication and later stale I/O are prevented.
5. Tests use controlled promises/transport milestones, not elapsed sleeps. Use
   real public facade and existing synthetic WebAuthn/crypto fixtures. No real
   browser/passkey/network/provider/hardware/DB/Keychain operations.
6. Extend that exact root interleaving to check that logout and later stale-login
   settlement leave the Sign in control usable. Source shows pending=true from A
   can survive B's publication/logout because A.finally is attempt-fenced. If RED
   confirms this, minimally reset/fence pending ownership in AdminRoot; no unrelated
   login UX or extra auth protocol. Cover a subsequent current login succeeding.

## Verification and report

Use apply_patch; no Git writes/install/download/listeners. Baseline remains captured
profile-lifecycle-browser; preserve all prior dirty bytes except owned correction.
Record RED/GREEN commands and actual output. Run covering from apps/admin:

`node node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts src/admin-root.test.tsx src/app.test.tsx src/api/profile-lifecycle-contract.test.ts`

Run whole TypeScript, scoped ESLint of touched files, diff check. Append to
Task3 report with exact changed paths/hashes, findings resolved and any concerns;
freeze for same Task3 reviewer's independent review. Do not stage/commit.
