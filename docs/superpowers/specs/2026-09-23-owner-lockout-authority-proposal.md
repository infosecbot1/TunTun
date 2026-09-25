# Owner lockout recovery — authority decision, 2026-09-23

Status: OPTION A APPROVED by the user on 2026-09-23 (reply: “approved” to the
dedicated three-factor local recovery proposal). Source design/implementation
may proceed. First-owner Option A remains separately approved. All Git,
installation, listeners/network, native/installed-data/credential and device/VPN
holds remain. No new recovery action has been implemented or executed.

## Why another authority decision is necessary

The approved first-owner boundary 8 requires genuine lockout recovery before
family enrollment. Existing recovery verifies the local PIN, an unused recovery
code and local presence, but ends by issuing a distinct recovery grant. It cannot
create an owner session or register a replacement passkey on an intact system.

Evidence under `apps/core/src/tuntun_core`:

- `services/auth/recovery.py:94–181`: factor verification and grant issuance.
- `services/auth/local.py:625–680`: ordinary admin sessions require a passkey.
- `services/auth/owner_passkeys.py:722–756,839–915`: ordinary registration requires
  an existing owner session and fresh passkey-add authority.
- `config/policies/default.yaml:34–40` (repository root): access changes and
  credential changes require passkey assurance.
- `tests/integration/storage/test_owner_recovery_runtime.py:264–295` (repository
  root): explicitly preserves the rejection of recovery as passkey authority.

Phase 6 separately authorizes replacement after offline restore with the live
Keychain and identity database unavailable, quarantine and prior-generation
revocation. That is not authority to replace an intact installation's passkey.
See the Phase 6 hardening design:51 and its execution plan:2235–2276,9194,9242–9247.
The full source resolution is `.superpowers/sdd/first-owner-lockout-recovery-resolution.md`.

## Option A — narrow local owner-passkey recovery (recommended)

Authorize only the already-current owner of the exact approved intact installation
to recover access using all three factors: current local PIN, one unused recovery
code, and fresh physically local approved-Mac authentication. No old passkey is
required for this one purpose. All three factors are mandatory; no remote/PIN-only
or browser-confirmation fallback is permitted.

The authority permits one exact replacement owner-admin WebAuthn passkey at the
existing RP, with required user verification. The request binds the current
household/owner, installation and owner/profile/credential generations, browser
proof key, new credential and exact prior-authority revocation set. It cannot
change the owner, revive a deleted/revoked owner or invoke first-owner admission.

Replacement and retirement of ALL prior owner-admin passkeys, owner sessions and
outstanding owner grants/proofs commit atomically. This intentionally signs out
the owner's other devices and requires their later passkey re-enrollment. Existing
adult/child identity is not converted into owner authority or deleted. Recovery
factor consumption remains one-time and truthfully recorded if a later step fails;
no retry fabricates a new unused factor. Unknown commits reconcile the original run.

The recovery result does not grant an admin session, passkey-equivalent action
assurance, provider access, device commissioning or family enrollment. The user must
log in normally with the newly registered passkey; ordinary high-risk operations
still require their own fresh action-bound passkey. Setup/first-pair closure stays
permanent. The completed drill is recorded only after the real replacement commits,
old authority is rejected and normal login with the new passkey succeeds.

The initial onboarding drill therefore replaces the just-registered first passkey
too and consumes one recovery code; it is not a simulated rehearsal. These are
future attended onboarding effects, not actions authorized during source work.
This path cannot recover loss of the PIN, all unused codes or approved Mac access.

Benefit: PIN/codes have a genuine narrowly scoped way to recover total passkey loss.
Tradeoff: anyone controlling all three recovery factors can replace the owner's
passkeys. That is a new credential-replacement authority, not a small code change.
Normal recovery-factor rotation/display policy remains independent; recovery codes
are never redisplayed from durable storage or copied into logs/browser persistence.
The current PIN and unused codes are not automatically rotated. Suspected recovery-
factor compromise still requires their ordinary authenticated rotation after login.

## Option B — keep intact-install recovery closed

Do not add this authority. A spare enrolled passkey can recover loss of the primary
authenticator through ordinary login, but cannot prove recovery when every passkey
is unavailable. Full offline-quarantine reenrollment would need its separately
specified unavailable-system prerequisites and complete implementation. Never
destroy a working installation merely to manufacture that eligibility.

This preserves current authority but leaves the intended total-lockout Phase 1
onboarding gate unfinished. A spare-key test or issued recovery grant must not be
presented as that completed gate.

## Decision and implementation boundary

Decision: Option A's dedicated three-factor local replacement and atomic retirement
rule is approved. Option B is not selected. Complete recovery specification, planning
and test-first source implementation may proceed; real credential changes and
installation are not authorized. The initial setup approval remains in force.

Root self-review: the two choices preserve ordinary passkey guards and explicit
first-owner scope; the new trust rule, lost-device impact and unimplemented state
are stated. No synthetic receipt, successful factor check or UI checkbox is treated
as recovered access. Independent review is READY_FOR_USER_DECISION, with no material
blockers; its three consequence clarifications are incorporated above. Review:
`.superpowers/sdd/owner-lockout-authority-proposal-review.md`.
