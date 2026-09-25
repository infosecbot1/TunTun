# Durable commissioning authority: root source review, 2026-09-23

Status: design input only; NOT adopted implementation spec or producer acceptance.
Root source-only while shared_commissioning_implementer owns all test/static runtime.

## Confirmed existing seams

- `services/actions/executor.py:904` actually supplies caller-owned
  `execute_in_uow`: exact existing external claims replay, changed grant IDs deny,
  new claims consume the exact grant and record accepted action/audit in the same
  UoW. The commissioning request reservation must join this transaction rather
  than spend a second independent grant. An external claim alone is not evidence
  that the commissioning row or physical transcript was inserted.
- `adapters/sqlcipher/owner_auth_repositories.py:1438` revalidates loopback owner
  sessions by current owner generation, active owner profile/version, session
  revocation and expiry. Presence is not an alternative current-owner check.
- `services/auth/local_presence.py:497` verifies signature/exact binding;
  `:541` consumes exact persisted receipt bytes with another expiry check inside
  caller-owned UoW. Reuse both operations; do not mint a free-standing bearer flag.
- `adapters/sqlcipher/unit_of_work.py:87` uses BEGIN IMMEDIATE and records explicit
  transaction outcome. Close or an exception is not proof of rollback. Wait for
  original terminal release, then reconcile immutable request/attempt identity.
- `adapters/reachy/pairing.py:103` requires a complete PairingKeyBinding, not
  independently composable certificate/signing/HMAC generations. Durable current
  and revoked tuples must feed the existing transport repository interfaces.

Bare paths above are under `apps/core/src/tuntun_core/`.

## Corrections required before adopting the next spec

1. The input's proposal to keep every Mac private artifact in Keychain conflicts
   with accepted policy. Master Phase1 plan
   `docs/superpowers/plans/2026-08-27-tuntun-phase1-anchor.md:1094` requires the CA
   signing key in Keychain but the Mac TLS leaf key as short-lived owner-only
   0600 PEM under FileVault, excluded from family-data backups. The design needs
   separate recoverable file-publication intents/readback for that artifact.
   This is correction to an unadopted draft, not a new user policy decision.
2. Rotation is not numerically unspecified: the same master plan at :1088 caps
   old/new key-ID overlap at 24 hours. Recommissioning retains immediate withdrawal
   of old authority; ordinary rotation must not accidentally introduce overlap
   for recommissioning. The policy-source agent is auditing exact certificate
   validity and time-health rules separately; do not invent those here.
3. `apps/core/src/tuntun_core/services/reachy/operator.py:1` explicitly trusts the
   current owner-only file. Its actual installed consumers at
   `cli/commands/reachy.py:116,135` construct that reader directly. A SQL outbox
   without moving those consumers to durable-authority-gated reads leaves stale
   file acceptance. A new unused reader does not satisfy the producer slice.
   The certificate-policy audit additionally identifies anchor design :359:
   external/file I/O cannot run under the SQL writer lock. Snapshot/revalidate
   the owner file outside that lock, then exact-compare digest/generation with
   current durable authority before admission; do not read the file inside UoW.
4. `apps/edge/src/tuntun_edge/transport/commissioning.py`'s
   `CoreCommissioningIssuerPort.activate_staged_generation` receives only
   generation and endpoint. A publication receipt therefore needs an explicitly
   bound transport/helper operation, authenticating the actual local-store read;
   it cannot be inferred from the caller merely sending the endpoint. Likewise
   `commissioning_assurance` must derive live evidence, never transport a bare
   caller-provided hardware flag into a privileged constructor.
5. The authoritative master plan also retains first-owner bootstrap preconditions
   at :1095. A current-owner-only producer slice must identify existing bootstrap
   coverage or explicitly retain it as remaining Phase1 scope. It must not silently
   erase the accepted first-owner path or revive bootstrap after owner enrollment.

## Preserved delivery boundary

The source still contains a deliberately fail-closed
`apps/edge/src/tuntun_edge/bootstrap/commissioning.py:75` production factory.
Accepted next end state must connect actual Mac command, exact owner authority,
live collectors, closed pinned public exchange, Edge-local physical ceremony,
durable issuer, and installed readers. This review does not authorize installed
execution, credentials, SSH, listeners, Reachy access, or VPN changes.

The shared public DTO extraction removes a real dependency obstacle for existing
Edge consumers, but cannot itself close this producer gap. No broad completion
claim or narrowing of the active Phase1 objective follows from that prerequisite.
