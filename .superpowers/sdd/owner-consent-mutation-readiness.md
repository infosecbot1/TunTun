# Phase 1 owner/subject consent mutation readiness

Date: 2026-09-21  
Scope: source-only next-work audit; no tests run and no acceptance decision.

## Finding

The accepted owner-console increment is deliberately read-only and must remain so: its design says it adds no consent, mutation, or guardian authority and leaves existing mutation paths unchanged (`docs/superpowers/specs/2026-09-21-owner-consent-reader-design.md:5-9,18-22`). The Phase 1 grant/revoke decision is **not** an owner-console mutation for another person. The owner console may initiate an exact invitation, but the adult or current guardian decides in the separate local `subject-privacy` surface using that person's own passkey (`docs/superpowers/specs/2026-08-27-tuntun-six-phase-ui-ux-design.md:136-146`; `docs/superpowers/plans/2026-08-27-tuntun-six-phase-ui-execution.md:1029,1087`).

The domain mutation is authentic and well constrained, but the production subject-facing route, session/auth boundary, invitation/provenance projection, generated contract, and app do not exist. Therefore this is not a UI-only gap and wiring the declared owner POST/DELETE endpoints into `App` would cross the normative authority boundary.

## Authority boundary already decided

- Adult profiles, including an owner consenting for the owner's own profile, are self-only: `actor_id == subject.id`; another adult and the owner acting as owner cannot decide (`apps/core/src/tuntun_core/services/identity/consent.py:788-813`; `docs/superpowers/specs/2026-08-27-tuntun-six-phase-ui-ux-design.md:138-139`).
- A child decision is limited to the current primary guardian and exact guardian generation (`apps/core/src/tuntun_core/services/identity/consent.py:814-819`; UI requirement at `docs/superpowers/specs/2026-08-27-tuntun-six-phase-ui-ux-design.md:140-143`). Owner status is not universal guardian authority.
- Adult grant/refuse uses one prepared `subject_consent` ceremony. Adult self-revoke and current-guardian child revoke require no owner invitation (`docs/superpowers/plans/2026-08-27-tuntun-six-phase-ui-execution.md:1029,1087`; `docs/superpowers/specs/2026-08-27-tuntun-six-phase-ui-ux-design.md:146`).
- Trial management is outside this slice. Phase 1 permits separate adult cloud-purpose choices and exact guardian choices for child STT/reasoning/TTS, while expressly not enabling child search/research (`docs/superpowers/specs/2026-08-27-tuntun-phase1-anchor-design.md:253-254`).

There is no unresolved permission policy that warrants substituting owner consent. The remaining authority-sensitive work is implementing the already-specified subject/guardian boundary faithfully.

## Current implementation evidence

### Authentic mutation core exists

- `GrantConsent`/`RevokeConsent` bind subject, actor, purpose, expected latest receipt, policy/disclosure versions, guardian generation, and `ActionBinding` (`apps/core/src/tuntun_core/domain/profile.py:73-92`).
- `ConsentService` checks the exact action/parameters, a fresh subject-bound passkey, and authenticated actor (`apps/core/src/tuntun_core/services/identity/consent.py:304-332`). Grant and revoke lock/recheck current state and append signed audited receipts atomically (`apps/core/src/tuntun_core/services/identity/consent.py:346-409,423-490`). Revocation preserves the receipt's exact policy/disclosure versions (`apps/core/src/tuntun_core/services/identity/consent.py:454-477`) and drives the revocation cascade (`apps/core/src/tuntun_core/services/identity/consent.py:846-876`).
- Parameter commitment is reusable (`apps/core/src/tuntun_core/services/actions/parameter_binding.py:146-156`), and the identity mutation coordinator already consumes the one-use grant with the mutation (`apps/core/src/tuntun_core/services/identity/consent.py:1132-1180`).

### Owner facade and App do not expose a consent write

- The route catalogue declares owner `POST/DELETE /profiles/.../consents` (`apps/core/src/tuntun_core/api/route_contract.py:123-135`) and DTOs/receipt shapes exist (`apps/core/src/tuntun_core/api/profile_consent_dtos.py:81-115,290-304`). These declarations are ahead of running composition, not evidence of a usable path.
- `OwnerApiApplication` registers auth, reads, profile lifecycle, search, status, and downloads only (`apps/core/src/tuntun_core/api/owner_app.py:23-33,68-82`); its capability response advertises no mutation paths (`apps/core/src/tuntun_core/api/routes/owner_reads.py:143-156`). The production composition test likewise freezes the empty set and read-only consent route (`tests/integration/api/test_owner_app_composition.py:873-897,2020-2053`).
- The owner action mapper registers profile lifecycle and memory decisions, not consent (`apps/core/src/tuntun_core/bootstrap/owner_mutations.py:120-146`). The action-provider registry installs memory plus timer/lifecycle/backup providers, not consent (`apps/core/src/tuntun_core/bootstrap/action_memory.py:641-687`; `apps/core/src/tuntun_core/bootstrap/container.py:2475-2501`).

### Existing frontend infrastructure is owner-scoped, not subject-scoped

- The generic admin client has prepared-mutation retry and confirmation/PIN/passkey step-up (`apps/admin/src/api/owner-console-client.ts:557-627`), and `App` fences prepare/step-up/retry state (`apps/admin/src/app.tsx:651-745`). These are reusable interaction/test patterns, not reusable authority.
- Its mutation union and dispatcher contain no consent route and fail closed on an unregistered path (`apps/admin/src/api/owner-console-client.ts:124-246,862-1013`). `App` gates controls from server capabilities and treats consent as a read (`apps/admin/src/app.tsx:338-355`).
- Owner step-up is bound to the current owner session subject and an `owner_admin` credential (`apps/core/src/tuntun_core/services/auth/owner_passkeys.py:1122-1148`); it cannot prove partner-self or a distinct guardian.
- The current People view shows profile class/label/status and the read-only consent panel, not a verified decision actor or guardian relation (`apps/admin/src/app.tsx:1666-1764`). The accepted reader intentionally omits actor/guardian IDs and disclosure bodies (`docs/superpowers/specs/2026-09-21-owner-consent-reader-design.md:90-96`), so its DTO cannot truthfully authorize or explain a decision.

### Missing production boundary

- `apps/subject-privacy/`, `packages/contracts/openapi/subject-privacy-v1.yaml`, and `apps/core/src/tuntun_core/api/routes/subject_privacy.py` are absent. The normative plan still lists them as files to create (`docs/superpowers/plans/2026-08-27-tuntun-six-phase-ui-execution.md:1011-1027`).
- Consequently there is no subject session, no owner-bearer exclusion at an actual route, no subject/guardian passkey ceremony facade, no one-use invitation store, no consent projector/result mapper, and no browser implementation. The required session is local-only, five-minute idle/ten-minute absolute, `no-store`, no persisted browser state, and terminates on authority/disclosure/privacy changes (`docs/superpowers/plans/2026-08-27-tuntun-six-phase-ui-execution.md:1029`).
- The owner grant request contains only `purpose` plus a boolean acknowledgement (`apps/core/src/tuntun_core/api/profile_consent_dtos.py:81-83`), while the subject ceremony must show an immutable server summary bound to current policy/disclosure generations (`docs/superpowers/plans/2026-08-27-tuntun-six-phase-ui-execution.md:1087`). No implemented consent-specific disclosure projector/catalog was found; approved purpose-specific disclosure copy/version provenance is required before grant/refuse can be truthful.

## Smallest complete next slice

Implement **adult self-revocation of one exact current consent** as the first consent-only vertical slice in the local `subject-privacy` zone. This is the smallest complete slice because it needs no owner invitation and creates no new authority, while exercising the boundary every later grant/guardian ceremony needs (`docs/superpowers/specs/2026-08-27-tuntun-six-phase-ui-ux-design.md:146`; closed operation `consent_revoke` at `docs/superpowers/plans/2026-08-27-tuntun-six-phase-ui-execution.md:70`). It must be end-to-end, not an admin-App button:

1. Add the generated subject-privacy contract and local route/session boundary for self-service consent status, exact revoke prepare, subject-owned passkey options/verify, and single-use decide/result. Route code reconstructs `RevokeConsent` and `ActionBinding`; the browser supplies no actor, policy/disclosure version, receipt ID, or guardian facts.
2. Resolve the authenticated subject and current receipt server-side; bind subject/purpose/latest receipt/current policy+disclosure generations/expiry; end the session on decide, cancel, expiry, profile/authority/privacy change; never accept an owner bearer.
3. Call the existing identity mutation coordinator/`ConsentService`, return a bounded receipt/result projection, then refresh the unchanged canonical six-state reader where owner visibility is needed.
4. Add the isolated minimal UI showing authenticated subject/profile, one exact purpose/current state, immutable prepared summary, passkey step-up, final result, and safe denial/expiry states. Do not add owner-console grant/revoke controls.

This slice is blocked on an exact generated subject-privacy consent route/DTO/session contract. Defining that contract is ordinary architecture work within U10, but it must precede UI implementation. Grant/refuse is the next slice only after the approved disclosure summary/version source and one-use invitation provenance are defined. Guardian revoke follows after the same contract includes truthful current-guardian relation/generation projection. None requires a new permission rule.

## Exact test additions and reusable surfaces

Backend/contract tests:

- Add subject-privacy OpenAPI/generated-type parity and route-inventory tests; assert owner bearer, query/duplicate/control-field injection, client-supplied actor/version/receipt, and unknown purpose fail before mapping.
- Add adult self-revoke success plus owner/other-adult denial, fresh correct subject passkey, stale latest receipt, purpose/target/policy/disclosure substitution, replay/expiry/cancel, Privacy Shield/profile revocation, session idle/absolute expiry, `no-store`, and zero browser persistence.
- Add a real SQLCipher + real P-256 passkey integration proving prepare -> verify -> atomic receipt/cascade/audit -> six-state read refresh, plus crash/retry/idempotency. Reuse prepared boundary assertions from `tests/integration/api/test_owner_profile_routes.py:172-257`, real passkey/storage shape from `tests/integration/storage/test_owner_profile_mutations.py:76-228`, and consent authority/cascade cases from `tests/unit/identity/test_consent.py:29-95,534-593,737-768`.
- For later guardian revoke/grant, add current versus stale/reassigned guardian generation, guardian credential ownership, exact child/purpose binding, and prepare-to-decide recheck. For later adult grant/refuse, add exact disclosure/policy generation, one-use invitation, refusal creates no grant, and other-adult/owner denial. The planned denial/isolation examples already live at `docs/superpowers/plans/2026-08-27-tuntun-six-phase-ui-execution.md:1031-1077`.

Frontend tests:

- Add isolated subject session happy/denied/expired/cancelled/replayed states; correct actor/profile/purpose/disclosure facts; duplicate-click, unmount/route-exit, stale-authority, passkey rejection, focus return, keyboard, English/Hindi, and zero owner-console imports/navigation/storage.
- Reuse admin race and step-up test patterns, not its principal: `apps/admin/src/app.test.tsx:1041-1098,1311-1412`, `apps/admin/src/api/owner-console-client.test.ts:1633-1717`, and `apps/admin/src/profile-lifecycle.test.tsx:345-430,711-760`.
- Keep owner tests asserting consent status remains read-only and no consent mutation capability/control appears until a separately specified invitation-staging feature exists.

## Ordinary choices versus blockers

Ordinary implementation choices: endpoint naming within the generated subject contract, component layout, bounded receipt projection, capability plumbing, localized copy placement, and adapting existing prepare/retry/race patterns.

Concrete blockers: absent subject-privacy API/app/session/passkey principal; absent consent-specific prepared-invitation/provenance/result contract; absent approved disclosure summary/version source for grant/refuse; absent truthful current-guardian projection for guardian UI. The only major external/product input is who approves and versions disclosure text. Permission policy itself is already closed: self or current guardian, never universal owner consent.
