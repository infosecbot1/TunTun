# First-owner admission — decision proposal, 2026-09-23

Status: OPTION A APPROVED by the user on 2026-09-23 (reply: “approved” to the
recommended Mac-authenticated option). Source design and implementation may proceed.
Option B is not selected. Installation, listeners/network, real credentials,
robot access and other pending major decisions remain outside this approval.
This is a prerequisite to the complete first-run commissioning path, not a
replacement for the current-owner flow or full Phase1.

## Source-backed problem

The accepted program assurance specification requires local first-owner passkey
registration and recovery before family enrollment
(docs/superpowers/specs/2026-08-27-tuntun-program-assurance-delivery-i-s.md:445–449).
The master Phase1 plan requires real WebAuthn registration and the existing localhost
RP (:1374–1376), plus permanent closure of first-pair bootstrap after the first owner
passkey (:1095). None of these passages defines the capability that admits the
very first household owner without an existing owner credential.

Current services cannot perform that first ceremony:

- services/auth/owner_passkeys.py:722–756 requires an existing owner session and an
  exact credential.passkey.add grant to create a registration challenge.
- :839–915 also requires that session/grant to finish registration.
- services/identity/current_owner.py:79 exposes atomic current-owner installation
  but has no production caller; it requires an already existing owner subject.
- bootstrap/installed_live_cloud.py:683–714 requires exactly one installed current
  owner and an active Reachy device; it is a reader, not an initializer.
- Tests directly seed these authorities. services/auth/local.py:1584 explicitly
  calls its credential bootstrap service offline/test-only.

Bare paths above are under apps/core/src/tuntun_core.

The existing deployment CTAP2 authority verifies an already enrolled credential
bound to installation target trust (deploy/native_bootstrap.py:1357–1384). It does
not authorize household first ownership. Silently converting either that credential
or mere browser reachability into household ownership would add a trust rule.

## Option A — fresh local setup admission (recommended for review)

Authorize the authenticated owner of the approved installed Mac account to establish
the initial Tuntun owner through a one-time, physically attended setup ceremony.
This adds an explicit narrow first-owner admission rule, rather than pretending an
ordinary owner action was already approved.

Required boundaries:

1. Eligible only for an exact approved installation proven never-owned, with no
   historical owner credential/current-owner authority and no completed initial
   enrollment. Revoked/deleted credentials do not make a system fresh. Missing,
   legacy, restored, ambiguous or inconsistent history denies setup.
2. Use the actual approved installed account and Mac console. Reuse the concrete
   MacOSLocalConsoleInspector's OS login/remote/lock observations and fresh macOS
   authentication; do not accept environment booleans or a remote browser as presence.
   Unavailable OS authentication denies; there is no PIN-only or confirmation fallback.
3. Local CLI and loopback owner UI share one nonce-bound setup request, one intended
   household/owner identity and one non-exportable browser proof key. No bearer token
   in argv, URL, logs or durable browser storage. Use the already accepted localhost
   origin/RP and real WebAuthn user verification. No LAN setup endpoint.
4. The new passkey is the household owner_admin credential. macOS authentication
   admits this one ceremony; it never substitutes for that passkey afterward and
   does not authorize provider access, device commissioning or family enrollment.
5. Verify the WebAuthn attestation outside the SQL writer transaction, then in one
   transaction recheck eligibility and exact request/observation/challenge bindings,
   consume the one-time setup challenge, create the intended household/owner state,
   install current-owner authority, insert the credential and close initial setup.
   Use the existing canonical credential insertion seam, not a parallel credential table.
6. Permanently close first-pair bootstrap in the same transaction, cancelling every
   still-unactivated bootstrap request/attempt. Serialization and transition rechecks
   resolve pairing-vs-enrollment races; already activated exact pairing remains valid.
7. Credential/profile/device deletion, restart, upgrade or restoration cannot reopen
   setup. Ambiguous commit reconciles the original request; it does not retry with a
   second owner. Restore/recovery follows its own established authority and never
   invokes this fresh-install exception.
8. Recovery material is displayed once under its existing policy, and lockout recovery
   must pass before family enrollment. Finishing first-owner registration is not itself
   evidence that recovery, Reachy commissioning or Phase1 has completed.

Benefit: local onboarding without an extra pre-existing household credential.
Tradeoff: explicitly trusts fresh OS-authenticated control of the approved Mac
account to establish the first Tuntun owner. Anyone meeting that condition before
initial ownership is established could claim it; unattended/remote admission remains
excluded. Installed account/root compromise remains outside this ceremony's protection.

## Option B — installation-credential-to-household trust bridge

Require the separate installation's external hardware owner credential to approve
the exact first household/owner/new-WebAuthn-key binding, in addition to physical
Mac attendance. Define and verify a purpose-separated one-time bridge receipt;
do not treat the current installation signature as already covering household ownership.

Benefit: ties first household ownership to the existing installation owner authority.
Tradeoff: requires that separate hardware credential for first enrollment and adds
another authority/lifecycle/receipt integration. It changes the meaning of the
installation trust chain and therefore also needs explicit approval.

Neither option relaxes later fresh action-bound passkeys, Reachy-local physical
presence, certificate revocation, or the outstanding owner HTTP adoption/install hold.

## Decision and subsequent work

Decision: Option A approved—one-time first-owner setup authorized by physical Mac
presence plus fresh macOS authentication, registering a new Tuntun passkey and
permanently disabling initial setup. Option B remains an unselected alternative.

After this authority choice, complete the implementation specification and test-first
plan, including exact schema/expiry/receipt/recovery rules and the actual installed
CLI/UI/service wiring. Do not implement only a latch or an unused table and call
first-owner setup complete. This approval would be for source design/implementation;
it would not authorize installation, network/listeners, real credentials or device access.

## Root self-review

No option uses seeded test identities, changes the accepted WebAuthn RP, promotes
deployment credentials implicitly, or bypasses the first-pair physical ceremony.
Permanent closure includes normal deletion and restore, not merely current active
credential count. Option A's new initial-ownership trust premise is explicit.
Detailed source implementation remains downstream of this decision; no tested or
installed first-owner capability is claimed.
