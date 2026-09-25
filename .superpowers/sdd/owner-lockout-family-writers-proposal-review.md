# Required family writer proposal review

2026-09-25. Independent source-only review of the complete current 547-line
`owner-lockout-family-writers-delta.md` (including its activation checklist),
against actual profile/enrollment/consent services, domain models, the implemented
real guard, and the in-memory fixture/test contracts. No Python/imports,
native/runtime execution, Git, network, or production/test edits.

**Concrete blockers: none found.**

**Spec verdict:** the proposed writer members satisfy the bounded required-guard
and existing-policy freshness requirements. **Quality verdict:** suitable for
ROOT's RED/application step as part of the coordinated builder/fixture activation;
no replacement code or expanded test matrix requested. This is not approval to
claim the outstanding builder callers or legacy family-positive suites green.

- Both constructors require a keyword-only `lockout_family` with no default,
  require both port methods, and invoke its exact-factory check. The actual
  guard's factory identity matches the current builders' raw-factory casts.
  The five known direct constructor consumers are accounted for by production
  builder changes, the two in-memory constructions, and the privacy replacement.
- Profile creation retains its existing class/parameter/household/current-owner/
  guardian checks. It passes the authenticated owner actor, not the new subject,
  and calls the real guard on the exact active original before label sealing or
  insertion. After the await, it rejects clock regression and repeats the same
  passkey rule, preserving the allowed exact 120-second boundary. The resampled
  time also supplies the profile's creation/update timestamps. No additional
  authorization await follows that final check.
- Enrollment keeps current owner/profile/consent and existing direct-versus-
  staged entry checks. Its new guard call sits in the shared actual request
  writer, so direct and caller-owned/action entry reach it. Cancellation and
  capture paths do not gain a family guard call.
- After the guard, enrollment rereads consent through the real
  `ConsentService.require_current_in_uow`: current subject, latest receipt,
  receipt HMAC/scope/guardian authority, and time checks are all preserved.
  Comparing the two immutable `ConsentReceipt` values detects any changed
  selected receipt. Sampling time again after this awaited read and checking
  `created_at <= now < expires_at` closes its time-passage gap. The final
  passkey check uses that same timestamp, then privacy is checked synchronously
  immediately before the repository create call. Session creation and its
  existing TTL use the final timestamp. No new lifetime or consent policy is
  introduced.
- The original passkey helper remains for existing callers and delegates to the
  timestamp-specific helper. Assurance, binding, subject, negative-age, and
  maximum-age conditions remain identical. Existing consent exceptions still
  map to enrollment denial; real guard failures propagate to caller-owned
  transaction cleanup without successful fallback.
- `UnqualifiedIdentityFamilyGuard` checks exact fixture factory/original,
  records the call, and always raises. It returns no qualification. The fixture
  has all required imports and object attributes; its initialization seeds
  profiles/consents through existing fixture helpers and need not call an allowed
  family writer. The privacy replacement receives the same explicit collaborator.
- The four proposed tests have valid fixture paths. Signature checks establish
  the required keyword-only dependency and construction rejects missing methods
  or another factory without allocation. The profile command has owner-bound
  parameters; the bound enrollment request fixture likewise uses the owner actor
  and its existing matching child consent. Both reach the deny-only guard on the
  active fake original, then inspect unchanged profile/enrollment/audit state
  before rollback. This is protocol wiring/denial evidence only, as documented.

The proposal explicitly retains required real authority, full lockout facade,
shared identity/action scope, genuine grants and dual-writer acceptance as
activation obligations. The 107 legacy builder calls and old family-positive
unit expectations remain tracked migration work, not a hidden optional dependency
or an asserted passing suite. No runtime result is established by this review.
