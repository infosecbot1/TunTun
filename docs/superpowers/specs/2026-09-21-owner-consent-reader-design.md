# Owner consent status reader and browser disclosure

## Objective and authority

Deliver the currently unavailable owner consent-list read through the existing
authenticated route, real identity runtime and a read-only People & identity
disclosure. This is one remaining Phase 1 integration, not full Phase 1 acceptance.
The user preapproves small design changes and asks for parallel execution. These
presentation changes confer no consent, mutation, guardian or installed authority.

No Git writes, installs/downloads, listeners/browser sessions, SSH/VPN, robot,
provider, recording, installed DB/Keychain/credentials or commissioning operations.
Use existing offline dependencies and private synthetic SQLCipher/transport/DOM
fixtures. Preserve all prior dirty work and accepted increments.

## Alternatives and selected approach

Returning only current grants hides absent/revoked decisions. Reusing four old
states with invented dates or treating every legitimate guardian change as a source
failure cannot produce an accurate management view. Select an authenticated latest
decision assessment with six closed display states and a nullable never-recorded
decision timestamp. Existing admission APIs and grant/revoke paths remain unchanged.

The owner read route is implemented but its production reader has never been
enabled. Its pre-release server/client/schema must advance together on one candidate;
this does not assert backward compatibility for an independently deployed old
client. README Project status confirms no Phase 1 beta has been published, and
the actual production consent read remains unavailable. This is an explicit
pre-availability correction, not a waiver for any released current-major consumer.
Keep `/api/v1` and existing authority schemas; reject unknown states, fields
and incompatible payloads. Generate all affected OpenAPI/TypeScript/schema artifacts
and explicitly test old malformed fixtures/new state handling. No wire version
negotiation or new service is introduced. Mixed-candidate deployment is not qualified.

## Canonical latest-decision assessment

Add `ConsentLatestAssessment` and
`ConsentService.assess_latest_in_uow(uow, subject_id, purpose, now)` next to the
existing currentness assessment. Use the same repository and receipt-authority
verification, not copied HMAC logic. Do not change `require_current_in_uow`,
`assess_current_in_uow`, signing fields, receipts, storage or current-pointer rules.

The frozen result contains `state`, `latest_receipt`, `observed_at`, `next_change_at`.
Exact UUID/purpose/profile/receipt types, strict reconstruction, UTC timestamps,
safe guardian generations, active/non-revoked subject and applicable purpose are
required. Scope/HMAC and adult self-authority failures raise. Only the existing
authenticated `current_primary_guardian_consent_required` outcome becomes
`authority_changed`; never catch arbitrary invalid authority as an ordinary state.
Authenticate a latest receipt even when revoked, expired or future. Never query an
older grant as fallback or treat pointer membership as authority. Reject malformed
granted intervals (`expires_at <= created_at`) rather than manufacture a usable
period. Preserve all existing current-assessment behavior, including legacy denial
ordering, under regression tests.

After validation/authentication, state precedence is:

1. No receipt: `missing`.
2. Authenticated current-guardian mismatch: `authority_changed` (even if expired).
3. Latest `granted=False`: `revoked`.
4. Granted receipt with `expires_at <= now`: `expired`.
5. Granted receipt with `created_at > now`: `not_yet_valid`.
6. Otherwise: `granted`, with half-open validity `created_at <= now < expires_at`.

Only `granted` has expiry as `next_change_at`; `not_yet_valid` has creation as that
boundary. Other states have no automatic time-based transition. Result validation
enforces receipt/state/time coherence; it is not a substitute for service HMAC proof.

Expose `applicable_consent_purposes(profile_class: ProfileClass)` in this module.
Exact order for owner/adult: face, voice, personalization, cloud_stt,
cloud_reasoning, cloud_tts, web_search. Exact child order: the same first six,
child_durable_memory_v1, private_beta_child_trial. No Guest stored-profile entry,
truncation or ninth purpose. Child-trial status is visible as existing consent
metadata, not permission to start a trial or reveal private content.

## Wire and presentation contract

Add projection-only `ConsentListState` with the four existing display states plus
`not_yet_valid` and `authority_changed`; use it only in `ConsentView`. Keep the shared
`ConsentState` and mutation `ConsentReceiptView` wire schema unchanged.
`ConsentView.updated_at` remains required, but nullable; it always means latest
authenticated decision time, never observation/expiry/profile-update time.

| State | granted_at | expires_at | updated_at |
|---|---|---|---|
| missing | null | null | null |
| revoked | null | null | latest receipt.created_at |
| granted / expired / not_yet_valid | latest receipt.created_at | exact latest expiry or null | latest receipt.created_at |
| authority_changed | latest receipt.created_at if granted, else null | latest expiry if granted, else null | latest receipt.created_at |

DTO validators reject impossible combinations, duplicate purposes and invalid
intervals. `expired` requires a non-null expiry. Grant-bearing fields have identical
granted/updated instants and expiry strictly later than grant. `authority_changed`
may represent an authenticated grant or revocation, never a missing record.
The existing mutation receipt view still requires decision/state agreement.
The maximum list size stays eight; no private actor, guardian, receipt/key IDs,
signatures, policy/disclosure bodies, labels or biometric/memory bodies are added.

Server `display_text` is static bounded English copy composed from a closed purpose
label and closed state sentence, not persisted/provider text. Canonical labels:
Face recognition; Voice recognition; Personalization; Cloud speech recognition;
Cloud reasoning; Cloud speech output; Web search; Child durable memory; Private-beta
child trial. States: Consent is current; Consent was revoked; Consent has expired;
No consent decision is recorded; Consent is not yet valid; Guardian authority has
changed. Join with `: ` and a final period. This copy does not grant authority.
The browser renders localized purpose/status labels for both English and Hindi,
with truthful latest-decision/grant/expiry labels and “No decision recorded” for
missing. It may show server copy only as plain text, never HTML.

## Production reader, transaction and route

Create `SqlOwnerConsentReader` in `adapters/sqlcipher/owner_consent_views.py`.
Constructor takes household_id, async_uow_factory, clock, authority and consents.
`consents` is the existing exact `ConsentService`, not a new signer/runtime or a
permissive callback. Public method `consents(context, profile_id) -> ConsentListView`.

Validate exact owner context/UUID/epochs/current household. In one existing async
UoW: authorize current owner; load exact scoped active target using canonical
profile repository; sample UTC observation time; assess every applicable purpose
using that same UoW/time; project every entry; revalidate owner with fresh time;
reject backward time or a crossed earliest next-change boundary; explicitly roll
back. No writes, grants, sessions touched/refreshed, audit insert, label decryption,
memory/body/template access, separate transaction or nested worker/UoW shim.
One corrupt/unavailable purpose denies the whole list uniformly, not partial success.
Current subject/guardian state is protected by the same transaction lock. Existing
post-read route owner revalidation remains required.

`build_owner_read_ports` gains required `consents: ConsentService`, validates it,
and binds only consent_list_reader to the new reader. `owner_mutations` passes the
canonical instance already stored as `action_memory.child_memory_consents`; require
the actual concrete service, with no fallback. No unrelated unavailable port or
capability/SSE/transport is enabled.

Add a consent-specific route result boundary in `api/owner_reads.py`: exact outer
type, exact requested profile UUID, tuple/exact nested item types, strict reconstruction
and equality inside guarded conversion, then owner revalidation. Malformed trusted
instances/subclasses/extra fields/date/state/duplicates become existing no-store 503,
never raw serialization errors. Authentication failure retains its existing status.

## Browser ownership and UX

Add `AdminApiClient.profileConsents(profileId: string): Promise<ConsentListView>`
using generated-derived types and a focused contract validator. Validate canonical
UUID before I/O, exact returned UUID, closed fields/states/purposes/date relations,
unique purposes/max8. Capture actual client/session generation before await and
reject old-session publication. No tokens or private IDs in browser URLs/storage.

Create a small `ProfileConsentPanel` rendered inside each existing profile card
through PeopleIdentityView. It takes client, profileId, locale and readAvailable;
the client is a Pick of profileConsents/isAuthenticated/sessionRevision/
subscribeSessionChanges. Require all methods and the exact read capability;
unavailable capability displays unavailable, without sending a request. Read-only
view does not require mutation capability, step-up or event-stream freshness.

A button with aria-expanded/aria-controls opens one profile's status list. Closing
clears data, reopening explicitly reloads; no automatic polling or mutation.
Loading, unavailable, empty and valid entries are distinct. Refresh clears stale
data before requesting current state. Profile/client/session change, logout and
unmount invalidate pending results and clear protected data. Concurrent requests
use generation fencing; a late failure or success cannot replace a newer result.
No raw errors/private values logged. App existing protected remount boundaries
remain, with no profile lifecycle/navigation/auth refactor.

Use existing owner-console palette/type/management cards, compact divided purpose
rows and textual states, not color-only signals. Keep 44px controls, visible focus,
responsive wrapping at 320px and semantic headings/status. Existing Inter/system
font and owner ink/surface/teal/marigold/slate tokens stay; no assets, animation,
fonts or new design system. This deliberately limits frontend-design work to a
coherent disclosure within the established product. Real visual/VoiceOver evidence
remains a separate gate because this scope permits only offline DOM tests.

## Evidence and acceptance

Canonical unit tests prove every state, precedence, boundaries, no fallback,
corruption/scope/strict shapes and unchanged existing admission. DTO/generated/
client tests prove closed truthful fields and malformed instance rejection.
Real migrated private SQLCipher reader tests use genuinely signed receipts and
current owner authority, all seven/eight purposes, absence of writes/body access,
household/owner/profile/guardian failures and time crossing. Actual P256/ASGI runtime
tests prove route goes from unavailable to accurate data, without fake readers.
DOM tests cover English/Hindi, loading/error/empty, profile/session/unmount races,
capability absence, refresh and keyboard disclosure. App tests exercise real client
with synthetic transport, not a mocked consent panel. Finish affected backend tests,
full admin/static/build, generated drift, independent task/final reviews and exact
dirty-work preservation. Record only offline acceptance; keep full Phase 1 active.
