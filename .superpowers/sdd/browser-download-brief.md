# Browser download contract repair

Accepted scope: C14 bounded one-time downloads and C15 memory-only owner client in
docs/superpowers/plans/2026-08-27-tuntun-phase1-control-console-execution.md.
This is transport repair supporting the existing profile-export route, not completion
of the browser UI, pending-operation protocol, installed owner service, CLI, or Phase1.

## Binding constraints

- Preserve all pre-existing dirty work; no staging/commits, dependency installs,
  network/service/real DB/Keychain/hardware actions. Use apply_patch for edits.
- C14 produces authenticated, single-use downloads bounded at 512 MiB/600 seconds,
  with 60 seconds before use. Profile action results currently allow 2 MiB.
- C15 keeps credentials in memory and never accepts caller-authored ActionBinding.
- Preserve serialized signing/headers and proof nonce rotation, canonical path validation,
  no-store/redirect:error/no-referrer transport and closed media types. Never retry
  a consumed download automatically, place tokens in navigation or persist them.
- Do not implement pending-operation retry or profile UI in this task.

## Files and interface

Own apps/admin/src/api/client.ts, tests/unit/admin/client.test.ts and
tests/unit/admin/client-types.ts only. Parent owns higher-level client work separately.

Keep download(path, options): Promise<Uint8Array> as a compatibility wrapper.
Add downloadArtifact(path, options): Promise<OwnerDownloadArtifact> using the same
validated, serialized request path, not a second HTTP request.
Export OwnerDownloadArtifact = Readonly<{bytes: Uint8Array; filename: string;
mediaType: "application/json" | "application/octet-stream"}>.
Expose isAuthenticated(): boolean as a read-only check of current in-memory auth
presence, so the higher-level wrapper can report fail-closed clearing accurately.
Both methods validate the server's exact safe Content-Disposition grammar:
attachment; filename="NAME", where NAME matches [A-Za-z0-9][A-Za-z0-9._-]{0,126}.
Reject absent, duplicate/extra parameters, escapes, traversal/separators, percent,
non-ASCII and overlong names before reading bytes; do not derive a filename from token.
Preserve existing generated status and media validation.

## Required behavior

1. Raise binary bound to the existing C14 512*1024*1024-byte contract, without changing
   JSON response/proof bounds. Accept a real 2 MiB streamed profile archive. Reject
   oversized declared and observed bodies and mismatched content lengths.
2. Preserve current requestTimeoutMs (100..30000, default10000) for signing/headers.
   Once successful download headers arrive, body consumption gets one fixed 600000ms
   deadline that never extends when chunks arrive. Expose optional
   downloadTimeoutMs (100..600000, default600000) for bounded configuration/testing.
   Keep one transport AbortSignal connected throughout; timeouts abort transport and
   reader, clear auth as existing policy requires, and unblock the serialized queue.
3. Session clear during download must promptly abort active download work and reject;
   no bytes/metadata may be published after session generation changes. Queueing and
   late transport/body completion must not restore session or publish data.
4. On every success/error/timeout/session-clear path, remove timers/listeners and
   release reader lock. Cancel rejected or incomplete response bodies (including
   rejected metadata/size/status/nonce) without allowing a never-settling cancel
   promise to block returning or the serialized queue. Do not mask primary errors.
5. Preserve safe metadata as declared, no content sniffing. Return no token or URL.
6. The longer download must not delay logout behind a 600-second body read. Logout
   promptly cancels active/queued downloads and prevents publication. When response
   headers supplied a known fresh nonce, still send authenticated remote logout with
   that nonce; do not clear usable auth before attempting revocation. If headers or
   request outcome are ambiguous, preserve existing fail-closed session clearing.
   Queued downloads must not begin between cancellation and the logout request.
7. Privacy Shield and other authenticated controls must not wait behind a download
   body either. Keep signing/response-header/nonce processing serialized on the
   existing request lane. After successful headers and safe metadata validation,
   consume the body outside that lane, with the same AbortSignal. Preserve the
   existing single-download admission bound on a separate serialized download lane,
   so this change does not enable concurrent 512 MiB in-memory transfers. Clear or
   logout invalidates queued downloads before they can send, as well as active ones.

## Test-driven implementation checklist

- [ ] Run baseline focused suite (parent already running it); write and run tests
  showing existing >1 MiB rejection and body deadline bug before implementation.
- [ ] Add exact metadata validation tests and public type coverage; update existing
  successful download fixtures to include actual contract metadata.
- [ ] Test independent header and body deadlines, body >10 sec succeeds, hanging body
  expires, trickle cannot renew, timeout validation, session-clear rejection, queue
  release, reader cancellation/lock release and metadata rejection cancellation.
- [ ] Cover logout during active/queued download, immediate cancellation, no artifact
  publication and known-nonce authenticated logout without waiting for body timeout.
- [ ] Verify isAuthenticated() becomes false after clear and request/download timeout.
- [ ] Verify an authenticated request/Privacy Shield can use the fresh proof nonce
  while a download body is pending, and a second download cannot start concurrently.
- [ ] Make minimal implementation; run focused tests during iteration, then full
  admin vitest and typecheck once. Dependencies are already linked offline by parent.
  Root command: apps/admin/node_modules/.bin/tsc --noEmit -p apps/admin/tsconfig.json.
  Admin cwd: node_modules/.bin/vitest run.
- [ ] Self-review and report .superpowers/sdd/browser-download-report.md, including
  RED and GREEN commands/output, files, limitations. No commits.

The parent will review a delta against snapshots in
/private/tmp/tuntun-browser-download-before.gPZp3z, not overwrite existing changes.
