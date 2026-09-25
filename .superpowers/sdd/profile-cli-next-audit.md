# Profile CLI next-slice audit — 2026-09-20

Read-only audit except for this note. No service/listener, installed database,
Keychain, provider, hardware, dependency install, subprocess test, or external write
was used.

## Verdict

`tuntunctl profile export|delete` is absent: `cli/main.py:7-20,77-90` registers the
current groups but no profile group. The accepted HTTP/browser work already fixes
the operation semantics; it does **not** define a safe terminal-to-browser authority
or byte-transfer protocol. A full CLI command is therefore not a safe small patch.

Do not copy `cli/commands/backup.py:25,141-152,155-230`: it reconstructs an installed
runtime and historically accepts caller/environment-shaped authority. Profile actions
must continue through the current owner WebAuthn session, prepared action, and exact
server authority. Do not register an “unavailable” command shell or a success stub.

## What is already contractually determined

- Routes are fixed at export POST and profile DELETE, with exact request parsing and
  the same `Idempotency-Key` in header/body (`api/routes/profiles.py:47-90,93-107`).
- First request has a null grant; HTTP 428 returns the preparation; the retry executes
  the same durable intent with the bound grant (`routes/profiles.py:124-172`). Exact
  tests preserve decomposed Unicode label bytes and one key across both attempts
  (`tests/integration/api/test_owner_profile_routes.py:172-207`).
- Both actions require `passkey_verified`; the browser implementation obtains the
  assertion through `navigator.credentials.get` and binds the preparation/key
  (`apps/admin/src/api/owner-console-client.ts:474-537`). Login also creates the
  browser-held proof key and owner session (`owner-console-client.ts:554-577`).
- Owner requests require a token plus a one-use, body/method/URL-bound DPoP proof and
  current exact principal (`api/owner_auth.py:178-204,338-395`). Copying a token alone
  is not authentication.
- Delete returns only `{operation_id,state="executed"}`; export returns a token valid
  for at most 60 seconds (`api/dtos.py:131-141`, `routes/profiles.py:163-172`). The
  download is authenticated, one-time, same-session, and streamed with no-store and
  a safe server filename (`api/profile_results.py:60-97`, `api/downloads.py:319-385`).
  Another session belonging to the same owner cannot consume it
  (`docs/privacy/data-lifecycle.md:77-84`).
- The export artifact is exactly `profile-export.ttbk`, octet-stream, local-slot-only,
  at most 2 MiB at the action-result layer (`services/data_lifecycle/export.py:235-244,
  838-865,1230-1249`; integration assertion at
  `tests/integration/data_lifecycle/test_export_delete.py:3396-3441`). External
  recipients remain separate work.

These facts settle CLI-visible success/failure behavior without new product policy:
preserve the exact label (never trim/normalize), generate one idempotency key per
invocation and reuse it, show the server confirmation, require fresh passkey step-up,
never auto-retry an ambiguous transport failure or consumed download, print only
content-free status, and warn that exported copies cannot be remotely revoked.

## Exact remaining gap

The browser can perform the complete authenticated action and download
(`owner-console-client.ts:546-577,750-827`), but no trusted mechanism delivers those
bytes or the delete result to the waiting terminal. Sharing the one-time token fails
because result consumption is bound to the browser's exact admin session. Sharing the
loopback bearer token or browser proof private key would create a second authentication
authority and violate the DPoP boundary. Putting a capability/session/token in argv,
an environment variable, a URL, persistent browser storage, or an ordinary file is
also outside the accepted boundary.

The installed owner application is not yet safely active: the current handoff records
the required persistent-loop, lifespan-aware, correctly framed/streaming transport and
separate owner/Edge exposure (`owner-installed-transport-design-check.md`, decision and
installed-composition sections). A CLI protocol must not bypass that prerequisite by
opening the SQLCipher/action graph itself or attaching owner routes to the legacy shared
listener.

This is not an unresolved profile/export policy question. It is a new local IPC and
authority-protocol design (launch/discovery, origin binding, single use, expiry,
cancellation, restart, and byte ownership). Existing accepted contracts constrain it
strongly but do not choose it. It is larger than the already-authorized small design
changes.

## Highest-impact safe implementation candidate

Implement the **private exclusive export sink** first, without registering a profile
command or pretending authentication exists. This is a complete reusable security
primitive and removes the only filesystem ambiguity before the one-time transfer is
designed:

1. Accept one explicit output path; do not derive it from the private label. Require
   an absolute leaf under an existing owner-owned, non-symlink, owner-private directory.
2. Reserve the final leaf **before** consuming a one-time result with descriptor-relative
   `O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC`, mode `0600`. Refuse an existing file,
   symlink, special file, wrong owner, link count other than one, or changed parent.
3. Stream exactly the declared bytes with the profile bound (1..2 MiB), retain the
   descriptor, `fsync` the file, revalidate final name/descriptor identity and mode,
   then `fsync` the parent. Never replace or chmod an existing path.
4. On ordinary rejection/cancellation/short/long/write/fsync failure, close and unlink
   only the inode created by this invocation via the retained parent descriptor. A hard
   crash may leave a private partial file; a retry must still refuse to overwrite it.
5. Return only the final path and bounded metadata after durable completion; never emit
   archive bytes, token, exact label, DPoP/session material, or exception text.

Suggested owned files: new `cli/private_output.py` plus
`tests/unit/cli/test_private_output.py` (the unit-cli directory may be created). Reuse
the descriptor principles in `deploy/lifecycle.py:1907-1961`, but do not expose its
private helper or weaken the stricter parent/cleanup requirements above.

Required synthetic tests: existing target/non-regular/symlink and symlink-parent
rejection; relative path; unsafe parent owner/mode; exact `0600`, uid and nlink; short,
exact and >2 MiB bodies; partial writes/EINTR; ordinary cancellation/write/fsync failure
cleanup; parent/name swap at pre-open, mid-write and pre-publication seams; no overwrite;
no label-derived filename; and content-free errors. Use in-process fakes/monkeypatches;
no subprocess/fork crash test. This slice needs no network or installed state.

## Follow-on needed for actual commands

Before adding `profile.py` and wiring `app.add_typer(..., name="profile")`, approve and
specify one authority-preserving handoff. The recommended direction is browser-owned
authentication/action/download with a bounded, one-use local byte relay to the CLI;
the relay must transfer result bytes/status only, never browser session or DPoP keys.
Its contract must define exact origin/peer binding, capability conveyance without URL/
argv/storage leakage, 60-second result timing, single connection/attempt, cancellation,
CLI restart behavior, and delete's result-only path. It should be implemented only on
the corrected installed owner transport and tested with synthetic passkeys and real
loopback requests. Until that protocol exists, the secure sink is the maximum useful
implementation that does not invent fake success or a new authentication authority.

No tests were run for this source audit.
