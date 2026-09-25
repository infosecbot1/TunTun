# Subject-consent authority reconciliation proposal

Status: proposed, not approved or implemented. Date: 2026-09-21.

## Purpose and unchanged delivery scope

Finish the Phase 1 adult/guardian consent workflow without substituting owner
administration for the participating person's authorization. The accepted owner
consent status reader stays read-only. This proposal is one prerequisite of the
full subject-privacy workflow, not a replacement for it or completion of Phase 1.

The user has preapproved small design changes, but requires approval for major
ones. Adding a credential capability changes the closed authorization model and
therefore requires that approval before implementation.

## Verified conflict

The six-phase UI specification, section 4.4, requires an adult's own passkey for
self-consent and a current primary guardian's own passkey for exact child consent.
Self-revocation cannot depend on an owner invitation. The subject surface has no
owner bearer and cannot become an owner-console session.

The identity/memory execution plan, Task 7 interfaces and passkey examples
(around lines 4464–4721), instead closes credential capabilities to:

- `owner_admin`: exact current household owner;
- `adult_self_consent`: that adult's own consent grant/revoke only;
- `profile_persona`: exact own-adult or current-guardian child persona changes,
  expressly excluding consent.

Consequently no existing capability authorizes a non-owner guardian's child
consent. Reusing `adult_self_consent` would change its own-only meaning. Accepting
an owner bearer would violate the subject-surface boundary. The current profile
creation implementation restricts child guardians to the current owner; that
implementation restriction does not settle the broader specified guardian flow.

Actual production gaps also prevent treating this as UI-only integration:

- `owner_passkeys._require_passkey_add_binding` rejects all capabilities except
  `owner_admin`; there is no production adult credential invitation/registration
  service.
- `WebAuthnCredentialRecord` and migration `0010_production_webauthn` require an
  owner generation for every credential. Existing challenge/session storage is
  owner-session-shaped, including owner-only login and step-up constraints.
- The general WebAuthn verifier can verify registration and assertions, but it
  does not establish profile ownership or a guardian relationship.
- `LocalConsoleObservation` proves local OS-user presence, not which new adult
  profile that person is. Signing a caller-selected subject ID does not close
  this enrollment identity gap.
- The subject application, route/session boundary and generated subject API do
  not exist. ConsentService and its atomic identity mutation coordinator do exist.

These findings are source evidence, not a new test result or installed-device
qualification. Detailed source maps are maintained under `.superpowers/sdd/`.

## Alternatives

1. **Add a distinct `guardian_consent` capability (recommended).** Keep adult
   self-consent unchanged and require separate, exact current-guardian authority
   for child consent. This adds an explicit capability and registration path,
   with corresponding contract, schema, migration, verifier and denial tests.
2. **Replace self-consent with a broader subject-consent capability.** One
   capability could cover self and current-guardian decisions, but this changes
   an existing capability's meaning and requires migration and consumer-wide
   reconciliation. It is a larger authority change.
3. **Implement only adult self-service and current-owner guardian consent.** This
   avoids a new capability initially, but leaves the specified non-owner guardian
   workflow unfinished. It can be an interim work package, not final acceptance.

## Proposed authority contract, subject to approval

Add `guardian_consent` as the fourth closed credential capability. It authorizes
only `consent.grant` and `consent.revoke` for one K2/N1 profile whose current
canonical primary guardian is the authenticated credential subject. It grants no
own-adult consent, persona, memory approval, profile administration, enrollment,
device, policy, provider or other owner capability.

At preparation, assertion verification and atomic consumption, recheck the
credential subject's active state, credential version/revocation, exact target,
target class, current guardian identity and generation, latest consent receipt,
policy/disclosure versions, action commitment, session and expiry. An owner who
is not the child's current guardian must be denied. A replaced guardian must be
denied. No child authenticates their own guardian-controlled consent.

The consent surface uses a separate subject principal and local-only session:
five-minute idle expiry, ten-minute absolute expiry, no-store responses, no
browser persistence and no owner bearer acceptance. An exact decision, cancel,
expiry or authority/privacy/disclosure change ends the ceremony. A new subject
session never creates or upgrades an owner session.

The domain remains authoritative: server code reconstructs GrantConsent or
RevokeConsent and exact ActionBinding, and the existing atomic coordinator
consumes the one-use action grant with the receipt/cascade/audit mutation.
The browser cannot supply actor, guardian generation, policy/disclosure versions
or an arbitrary receipt binding. Public status/result projections are minimized
and do not expose unrelated household data.

## Separate enrollment decision that must not be assumed

Approval of the new guardian capability alone does not approve an invented adult
identity-proof mechanism. The required production enrollment design must bind an
exact invitation to the intended adult and distinguish that adult's registration
from an owner completing it on the adult's behalf. The current Mac console
presence receipt is insufficient for that distinction.

The next design step must resolve that trust anchor against the existing
subject-presence requirement. It must not silently equate a new authenticator's
user-verification bit, a browser-selected subject ID, or the Mac owner's Touch ID
with proof of a different household adult. If a changed enrollment trust model
is needed, present that concrete change separately for approval. Until then,
no production adult/guardian enrollment is enabled; synthetic credentials remain
test fixtures only. This is a known design dependency, not a fallback.

## Implementation and acceptance consequences

After authority approval, reconcile the normative documents, closed capability
types, storage invariants, generated contracts and all affected consumers in one
reviewed design. Non-owner credentials must not receive a fabricated owner
generation. Use additive, evidence-tested migrations rather than rewriting
historical migrations. Preserve current owner authentication semantics.

The full execution plan must retain registration, subject login/session,
server-prepared consent, real assertion verification, atomic mutation/result,
separate English/Hindi UI, runtime composition and end-to-end acceptance. Adult
self-revocation may be the first vertical package; it does not close grant/refuse,
guardian consent, persona, memory self-service or wider U10 delivery.

Required offline proofs include real synthetic P-256 registration/assertion and
private SQLCipher transactions, no-owner-bearer isolation, capability substitution
denial, non-owner/current/stale guardian cases, exact binding and one-use races,
revocation before next protected use, expiry/clock boundaries, rollback/crash
behavior, generated-contract parity, UI session fencing, and forbidden imports,
routes and browser persistence. No fake pre-authenticated production principal
or successful empty reader may stand in for the missing path.

Existing offline tools may be used. This proposal authorizes no installation,
new dependency, listener, live browser/device/provider operation, real database,
Keychain access, VPN change, recording, Git write, release or publication.

## Design-work checklist

- [x] Inspect current worktree and controlling consent/subject specifications.
- [x] Separate existing domain enforcement from absent public/authentication flow.
- [x] Compare alternative authority models and document a recommendation.
- [x] Keep the full Phase 1/U10 outcome and remaining dependencies explicit.
- [x] Self-review for implicit owner substitution, invented adult presence,
  scope narrowing and unsupported completion claims.
- [ ] Obtain approval for the new guardian capability.
- [ ] Resolve the production adult enrollment trust anchor.
- [ ] Write and execute the reconciled implementation plan after the relevant
  design approvals; do not implement the new authority while approval is pending.

No visual-design question arises here, so no browser companion is needed.
The standing no-Git-write instruction overrides the skill's commit step.
