# Owner lockout authority proposal review — 2026-09-23

Result: **READY_FOR_USER_DECISION**.

Scope: independent source-only review of the complete UNADOPTED proposal
`docs/superpowers/specs/2026-09-23-owner-lockout-authority-proposal.md`, approved
first-owner boundary 8, and `first-owner-lockout-recovery-resolution.md`.
No approval, implementation acceptance, test execution, native action, installed-state
access, network operation or Git operation is supplied by this review.

## Findings

No material contradiction or blocker to presenting the stated authority choice.

- The proposal :10–24 accurately distinguishes verification of recovery factors from
  recovered owner access. `services/auth/recovery.py:94–181` consumes factors and
  produces a distinct recovery grant; `services/auth/local.py:625–680` rejects it
  when creating ordinary admin sessions. The source regression
  `tests/integration/storage/test_owner_recovery_runtime.py:264–295` explicitly
  preserves that denial. Existing PIN/code/presence support does not already authorize
  the proposed replacement operation.
- Approved first-owner proposal :75–77 requires successful lockout recovery before
  family enrollment but supplies no credential-replacement exception. Its :71–74
  reserves restore/recovery authority and keeps setup permanently closed. The new
  proposal :34–44 adds a separate exception for the already-current owner, with
  mandatory current PIN, unused recovery code and fresh physical approved-Mac OS
  authentication. It does not borrow first-owner admission to change ownership.
- Proposal :26–29 and :68–72 accurately preserve the restricted Phase 6 path.
  `2026-08-27-tuntun-phase6-remote-access-product-hardening-design.md:51` and :459
  permit offline bootstrap only when live Keychain and identity DB are unavailable,
  quarantine first, then canonical identity reenrollment and prior-generation
  revocation. Intact-install replacement is a different eligibility/authority rule.
  The proposal does not manufacture eligibility by deleting a working installation.
- Proposal :40–51 states a concrete recovery result: one exact required-UV WebAuthn
  credential at the existing RP, bound to owner/household/install/generations/browser
  proof key and exact revocation set. ALL prior owner-admin passkeys, owner sessions
  and outstanding owner grants/proofs retire atomically with replacement. This is
  stronger and clearer than merely restoring access while leaving lost passkeys valid.
- The intact-install retirement scope is expressly owner-admin authentication authority;
  it does not silently import Phase 6's full controller/device/session/route recovery
  workflow. Adult/child identities remain identities, the current owner cannot change
  or revive, and setup/first-pair closure stays permanent (:43–58).
- Proposal :53–58 keeps ordinary admin-session and high-risk-action guards intact.
  The exception directly authorizes one credential replacement; its recovery grant
  is not relabelled as ordinary passkey assurance. The new passkey must subsequently
  pass normal login. Only replacement commit + old-authority rejection + that login
  can qualify the drill. A checkbox, spare-passkey login or factor grant alone cannot.
- Practical consequences are visible: other owner devices are signed out, old
  passkeys require re-enrollment (:46–48), factor consumption is not reversed by later
  failure (:50–51), and control of all recovery factors permits credential replacement
  (:60–64). Declining leaves total-lockout onboarding unfinished (:74–76).
- UNADOPTED status, source-only proposed approval, preserved runtime holds, and
  continued approval of initial setup are explicit (:3–6, :80–83). The choice is ready
  for a user decision, not evidence the new path exists or has passed acceptance.

## Nonblocking wording improvements before presentation

1. Make the mandatory onboarding drill's consequence concrete: it replaces the just-
   registered first passkey too, consumes one recovery code, and finishes by logging
   in with the replacement. That follows from ALL-prior retirement already proposed;
   stating it plainly prevents the user imagining a harmless simulated rehearsal.
2. State the remaining-factor limit plainly: loss of the PIN, all unused recovery
   codes or access to the approved Mac authentication cannot be solved by this path.
   Current text requires all three, so this is clarification rather than new scope.
3. Clarify that unused recovery codes and the current PIN remain under their existing
   rotation policy. Retiring owner-admin passkeys does not itself eradicate compromise
   of retained recovery factors; normal authenticated rotation after recovery remains
   necessary when compromise is suspected. Do not silently expand this decision into
   destructive automatic factor replacement or a new recovery-material display policy.

## Required downstream design checks, not blockers to this decision

- Enumerate the complete old-authority set and its race checks: loopback/LAN owner
  sessions, session proof keys, grants, challenges, pending registration/recovery runs
  and prepared mutations that could otherwise produce or reuse old authority. A
  concurrent credential addition must force exact-set revalidation or fail; it must
  not escape the stated ALL-prior guarantee. Do not invalidate adult/child identities
  merely because an owner acted as their guardian.
- Reuse canonical factor and WebAuthn storage, purpose-separate the new challenge and
  operation, retain existing expiry/rate limits, and require fresh OS authentication
  without unavailable-OS fallback. Derive the current owner server-side before factor
  verification and recheck it at final commit; user-selected IDs are not authority.
- Keep one immutable run across factor consumption, attestation, final transaction,
  unknown commit and normal login. A consumed factor may support only its recorded,
  still-valid exact run; it never becomes an unused factor or unrestricted reusable
  recovery capability after an error. Renewal/abort rules need the subsequent spec.
- A durable family-enrollment qualification must be server-authenticated and bound
  to the actual committed replacement and successful normal login. Source tests with
  synthetic factors are implementation evidence, not production onboarding receipts.
- Preserve the independent regression that ordinary recovery grants fail ordinary
  admin-session/passkey-add checks. The exception belongs to a dedicated called
  coordinator, not a weakening of the general assurance ordering or policy registry.

These checks implement the authority being offered. Exact schema, timeout, journal,
revocation mechanics and test plan remain downstream of the user's decision.
