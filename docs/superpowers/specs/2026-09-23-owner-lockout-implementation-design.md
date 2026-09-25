# Approved owner lockout: connected implementation design

Status: source design adopted under the approved three-factor authority and delegated
minor decisions. Production implementation and installed acceptance remain incomplete.
Authority: `2026-09-23-owner-lockout-authority-proposal.md`; this document cannot expand it.

## Required end-to-end outcome

On the exact approved intact installation, recover the already-current owner with no
old passkey: stage a real required-UV replacement attestation, authorize that exact
candidate with current PIN, one unused recovery code and fresh physically local Mac
authentication, atomically replace all prior owner-admin authority, then prove normal
replacement-passkey login and signed request. Preserve identity and setup closure.
Only this real completed flow can satisfy the recovery drill before family enrollment.

No synthetic receipt, seeded identity, issued factor grant, browser checkbox, migration,
empty table or bulk-update test alone constitutes that outcome.

## Adopted internal decisions

1. Browser stages a candidate; attended local CLI consumes factors. The immutable run
   binds approved installation scope, current owner/household and identity versions,
   configured RP/origin, browser public proof key, exact verified candidate and exact
   retirement set. PIN/code never travel through browser or command-line arguments.
2. Verify actual candidate before producing action-bound factors. Use dedicated
   `owner_recovery` challenge semantics, never a fabricated owner session or ordinary
   session-required registration challenge. Reuse the real WebAuthn verifier and
   canonical credential insertion repository.
3. Reuse LocalAuthenticationService, LocalPresenceService and RecoveryService. A narrow
   same-UoW recorder validates the exact run before factor consumption and records the
   actual consumed factors/issued grant before that same commit. Dedicated recovery
   fails closed if its trusted recorder is absent; ordinary recovery remains distinct
   from passkey assurance.
4. Preserve owner_generation, subject authority_generation and profile version.
   Introduce a narrow owner-admin recovery generation for concurrent-run CAS/fencing.
   Broad identity generation changes would invalidate retained PIN/codes and guardian
   authority and are not this recovery operation.
5. Final replacement uses one serialized existing writer transaction. Consume its
   exact recovery grant and challenge; retire ALL old owner-admin credentials across
   RPs, owner sessions/proofs/challenges/grants and pending action authority; insert
   the verified candidate; advance only the narrow recovery generation; record audit,
   replacement and exact retirement receipt. No new owner session is issued here.
6. New durable grant retirement is checked for both unused and already-consumed live
   authority. Prepared/action retirement denies new preparation, approval and effects,
   but must not falsify executed outcomes or prevent exact historical receipt lookup
   and metadata-only reconciliation. Preserve consumed timestamps and truthful causes.
7. Finalization refuses while an owner-bound external claim is `sent` or `ambiguous`.
   It cannot undo an external effect. Pending-to-sent consumers recheck retired grant
   and proposal under the same writer serialization. If the exact retirement set
   changes, do not widen it silently or extend factor/challenge deadlines.
8. Ordinary login generates its own fresh non-exportable browser key. Recovery's
   original browser binding remains immutable only for recovery operations. The real
   login writer records exact replacement-credential/session/challenge evidence; the
   first real ordinary DPoP verification transaction finalizes qualification atomically
   with nonce/replay checks. Tab loss after replacement therefore permits a new normal
   login without key rebinding, rerunning recovery or consuming another code.
9. Both real family writers independently require current-scope authenticated recovery
   qualification, in addition to their existing action-bound passkey, guardian,
   consent, privacy and current-owner requirements. Historical qualification does not
   require its original login session to remain live forever.
10. Authenticated run/receipt records survive restart. Cancellation only closes a
    precommit run; committed factor consumption stays consumed. Unknown commit waits
    for original terminal release, then reconciles that exact run against canonical
    effects. Missing/conflicting/unavailable readback is not permission for new effects.

## Source implementation boundaries

The design inputs are `.superpowers/sdd/owner-lockout-retirement-design.md`,
`owner-lockout-entrypoint-design.md` and `owner-lockout-persistence-design.md`.
The persistence addendum supersedes its earlier same-browser-key/login-only gate.
Retirement consumer reads must distinguish live effects from completed history, as
refined in `owner-lockout-retirement-task-seams.md`. Complete-code task plans still
must resolve each schema/API against current source before execution.

The trusted installation genesis/closure producer remains part of separately approved
first-owner work; recovery cannot invent eligibility from row counts or unsigned paths.
Native asynchronous authentication must preserve post-prompt console revalidation,
bounded lifetime, cancellation and no late receipt issuance. Existing accepted console
revalidation is retained, not reimplemented.

Before source integration, repair the observed called browser proof-wire incompatibility
under `2026-09-23-owner-browser-proof-wire.md` using real cross-language regressions.

## Verification and holds

Offline acceptance uses actual temporary canonical storage, factor services, real
fixture WebAuthn cryptography, replacement and retirement, old-authority denial, normal
login, real DPoP, then real family writers. Include rollback/unknown commit/restart,
every expiry and stale-identity boundary, late producers, all-RP retirement, unchanged
PIN/unused codes and unrelated profiles, post-sent external race, lost tab and replay.
New migrations must preserve old shapes, remain a single chain and be packaged.

ROOT retains exclusive runtime ownership unless explicitly handed to one implementer.
No Git writes, installs/downloads, listeners/network/browser/SSH/VPN/Reachy/providers,
native execution/clock/settings, installed DB/Keychain or real credentials. The owner
HTTP runtime/per-listener adoption hold and other major decisions remain unapproved.
Source/offline success must not be described as installed or home-play success.

Root review: the key-lifetime conflict is corrected; identity-factor retention and
external action ordering have explicit connected consumers. No new general recovery
assurance, remote ceremony, identity change, setup reopening or real-world action is
introduced. Every remaining source dependency is stated rather than claimed complete.
