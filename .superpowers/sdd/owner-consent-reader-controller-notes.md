# Next owner consent reader — controller investigation, not implementation

2026-09-21. The profile-browser final correction remains the current source task.
This preserves independent prerequisite work so it is not repeated after recovery.
No consent reader/design is accepted, no code has been changed for this follow-on,
and no narrowed substitute for complete Phase1 is proposed.

## Independently verified integration facts

- bootstrap/owner_read_views.py composes the canonical owner auth service, same
  async UoW, key bundle, memory/action services; consent_list_reader is unavailable.
- api/owner_reads.py has the concrete OwnerReadPorts.consents(context, profile_id)
  interface. The route rejects body/query authority, requires the exact outer
  ConsentListView and exact returned profile UUID, and revalidates owner context
  after the reader await. It does not strictly reconstruct nested ConsentView
  instances; the accepted memory route has a scoped reconstruction precedent.
- SqlOwnerMetadataReader demonstrates exact principal/household validation, current
  owner auth inside a rollback-only transaction, active-target visibility and
  canonical UTC handling. Its profile-label/enrollment projection is not a consent
  status source; consent reads should not decrypt label or memory/biometric bodies.
- Existing production runtime tests use real P256 loopback proof/ASGI/SQLCipher.
  Their enrollment seed includes a synthetic unverified consent HMAC and cannot
  serve as a positive authenticated-consent fixture. Reuse actual signed receipt
  builders from the canonical identity/family-consent tests instead.
- Root read ConsentCurrentAssessment, assess_current_in_uow and its shared receipt
  authority verifier in full. The existing assessment intentionally returns only
  current receipt/denial/next boundary, so adapting it directly cannot distinguish
  every truthful UI state. Its HMAC verification precedes guardian/time disclosure.
- Root read profile_consent_dtos.py and canonical assessment/DTO tests. The max8
  bound is correct: owner/adult7, child8. Do not expand to9 or silently truncate.

## Source map retained

owner-consent-reader-source-map.md maps all durable fields, canonical purpose
eligibility, HMAC/current-guardian/no-old-grant fallback, timestamps and existing
tests. Its proposed continued unavailable binding is an investigation limit, not
acceptance of an unavailable final product. The required complete reader still
needs cohesive presentation semantics and actual runtime/route wiring.

## Design alternatives to resolve before coding

1. Project only current grants or stored rows into the existing DTO. This omits
   never-recorded purposes and valid revoked/expired/history states. It is not the
   complete management reader and is rejected as a shortcut.
2. Preserve existing four states and fail the whole list for a legitimate stale
   guardian/future receipt, while inventing a missing-purpose update time. The
   guessed timestamp is unacceptable; uniform unavailable also fails to deliver
   a useful explanation for legitimate renewal cases. Do not call this complete.
3. Preferred candidate: define a closed truthful read projection, with an explicit
   absent last-decision time for missing consent and explicit non-authorizing
   states for a future-valid receipt or changed guardian authority. Use the exact
   canonical class-specific purpose set, including child-trial consent already in
   the domain contract, and static safe localized/presentation copy. Extend the
   canonical consent service with an authenticated latest-decision assessment;
   preserve the existing current-admission API and all its denial semantics.

The preferred candidate needs a normative design/plan and exact generated-contract
impact check before source edits. Its wire-state/timestamp contract must be explicit
and tested in DTO/OpenAPI/client/UI together, not silently widened by an adapter.
New display states confer no grant/guardian/mutation authority. Corrupt HMAC,
wrong scope, invalid receipt type or malformed ordering must still deny the whole
read uniformly, with no older-grant fallback or partial fabricated success.

Resolve state precedence (authority change versus time), last-decision timestamp
semantics for revoked/expired, missing nullability, safe display copy and order,
unchanged current-consent assessment compatibility, same-transaction consistency,
exact route reconstruction and real-runtime dependency injection in that design.
No new user question is needed for mere code organization; ask only if an actual
major product/authority choice remains after the normative requirements are checked.
