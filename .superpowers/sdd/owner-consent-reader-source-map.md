# Owner consent-list reader source map

Date: 2026-09-21  
Scope: persisted subject-consent records and canonical consent authority only. This
audit did not inspect or change the broader owner-read authority integration,
approval/identity inventories, other read ports, runtime state, or a real database.

## Verdict

`OwnerReadPorts.consent_list_reader` still must not be bound to a successful
production reader. The durable rows and canonical authority service are sufficient
to prove which receipt is latest and whether a grant is current, including current
guardian binding and HMAC validity. They are **not sufficient to populate every
existing wire field without new presentation semantics**:

- there is no canonical applicable-purpose/display registry or required
  `display_text` source;
- a never-recorded purpose has no purpose-specific timestamp for required
  `updated_at`;
- the contract does not say whether `private_beta_child_trial` is visible in the
  owner console or define list ordering;
- `ConsentCurrentAssessment` authenticates a negative latest receipt but returns
  only a denial category, not that receipt or a closed missing/revoked/expired
  outcome; and
- the four wire states cannot represent a valid historical child receipt whose
  guardian ID/generation is stale. Mapping it to `missing`, `revoked`, or `expired`
  would be false.

The endpoint should therefore remain `owner_read_source_unavailable` until a small
projection contract resolves these gaps. An empty successful list, truncation, an
inapplicable purpose, or a guessed timestamp/text is not a valid fallback.

## Exact DTO and port surface

- The callable is `ConsentListReader = Callable[[OwnerRequestContext, UUID],
  Awaitable[ConsentListView]]` and the port delegates unchanged
  (`apps/core/src/tuntun_core/api/owner_reads.py:44-50,86-88,103-116,159-160`).
- `ConsentListView` and its actual nested item type are imported from
  `tuntun_core.api.profile_consent_dtos` (`owner_reads.py:44-50`). There is **no
  `ConsentSummary` class or import in the repository**; the concrete nested DTO is
  `ConsentView` (`apps/core/src/tuntun_core/api/profile_consent_dtos.py:222-233`).
- `ConsentView` requires `purpose`, `state`, `display_text`, and `updated_at`, with
  nullable `granted_at` and `expires_at`. State is exactly
  `granted|revoked|expired|missing`; the list maximum is eight
  (`profile_consent_dtos.py:29-31,222-233`).
- The installed composition still binds this port to the uniform unavailable
  function (`apps/core/src/tuntun_core/bootstrap/owner_read_views.py:80-95`).

## Durable sources and lifecycle fields

### `subjects`

The scoped target and current subject authority are in `subjects`:

- `id`, `household_id`, `profile_class` establish the exact profile and applicable
  purpose family;
- `active`, `revoked_at`, and `authority_generation` establish subject lifecycle;
- `guardian_id` plus `guardian_generation` establish the current child guardian;
- `current_consent_receipt_ids` is the bounded current-grant pointer; and
- `created_at`, `updated_at`, and `version` describe the profile, not the update
  time of a never-created individual consent purpose.

The columns and class/guardian/lifecycle constraints are created at
`apps/core/migrations/versions/0002_profiles_consent_enrollment.py:14-64`.
`Profile` parses the same shape, caps the pointer at eight, rejects duplicate
pointers, and requires guardian fields exactly for K2/N1
(`apps/core/src/tuntun_core/domain/profile.py:188-223`). The SQL repository's
pointer parser rejects malformed JSON, non-UUIDs, or more than eight entries
(`apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py:173-191`).

There is no separate persisted `consent_generation`. The subject stores an
`authority_generation`, but a consent receipt neither stores nor HMAC-binds it and
the consent service does not compare it when evaluating a receipt; profile
revocation closes currentness through the active/revoked lifecycle check. For a
child, `guardian_generation` is the consent-specific live generation and the
receipt freezes it. Consent succession itself is the append-only `created_at`
order plus the current pointer. `expected_latest_receipt_id` is an optimistic
command precondition, not a stored predecessor link (`domain/profile.py:73-92`).

### `consent_receipts`

Each durable receipt stores `id`, household/subject/actor, guardian ID/generation,
purpose, the grant bit, policy/disclosure versions, signing key ID, HMAC,
`created_at`, and nullable `expires_at`
(`apps/core/migrations/versions/0002_profiles_consent_enrollment.py:76-128`;
`apps/core/src/tuntun_core/domain/profile.py:95-109`). The head schema additionally
accepts `private_beta_child_trial` and requires guardian actor/generation shape
(`apps/core/migrations/versions/0016_private_beta_child_trial_consent.py:11-25`).
The `(subject_id,purpose,created_at)` index supports latest-per-purpose reads
(`0002_profiles_consent_enrollment.py:354-358`).

`SqlConsentReceiptRepository.latest` returns the greatest `created_at` row for one
subject/purpose, parsed as a strict `ConsentReceipt`
(`apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py:232-254,
882-899`). It has no list-all/latest-per-applicable-purpose method and no owner DTO
projection.

## Canonical applicability and the max-eight question

The nine enum values are declared at
`apps/core/src/tuntun_core/domain/profile.py:20-29`, but no stored profile can
legitimately require nine list entries:

| Profile class | Applicable purposes under current consent service | Count |
|---|---|---:|
| owner/adult | `face`, `voice`, `personalization`, `cloud_stt`, `cloud_reasoning`, `cloud_tts`, `web_search` | 7 |
| K2/N1 | `face`, `voice`, `personalization`, `cloud_stt`, `cloud_reasoning`, `cloud_tts`, `child_durable_memory_v1`, `private_beta_child_trial` | 8 |
| Guest | not a stored profile; separate three-purpose ephemeral session receipts | n/a |

`ConsentService` rejects child web search, rejects both child-only purposes for
adults/owners, requires self-consent for adults, and exact current guardian ID and
generation for children (`apps/core/src/tuntun_core/services/identity/consent.py:
497-515,636-669`). The real SQL integration test grants all eight child-eligible
purposes and observes eight current pointers and eight distinct persisted purposes
(`tests/integration/storage/test_child_trial_consent.py:567-618`).

Therefore `ConsentListView.consents max_length=8` and
`Profile.current_consent_receipt_ids max_length=8` are compatible with current
applicability. No truncation or bound change is justified. What remains undefined
is whether the private-beta release purpose belongs on the owner surface and the
canonical order of the applicable items.

## Canonical currentness, revocation, and no resurrection

The reader must not equate membership in `current_consent_receipt_ids` with consent
authority. Canonical currentness is owned by `ConsentService`:

1. It requires an active, non-revoked, purpose-eligible profile
   (`services/identity/consent.py:497-515`).
2. It loads the **latest** receipt for the requested purpose, with no fallback to an
   older grant (`:435-453,455-495`).
3. It authenticates the receipt's scope, purpose, all signed fields, HMAC, adult
   self-authority, and exact current child guardian ID/generation (`:517-571`).
4. Currentness is half-open: `created_at <= now` and either no expiry or
   `now < expires_at` (`:445-451,485-495`).

`assess_current_in_uow` is the correct existing typed assessment boundary. A
current result contains the exact verified receipt and its expiry; a future latest
grant returns its creation time as `next_change_at`; missing, revoked, expired, and
fixed guardian mismatch return a denial with no receipt
(`services/identity/consent.py:455-495`). Corrupt scope/HMAC is raised, never
collapsed to an ordinary status (`:475-484,517-571`).

Grant/revoke persistence is append-only and atomically replaces only the same
purpose's pointer. Before insertion the repository confirms the expected latest
ID, checks pointer/grant coherence, rejects a ninth current pointer, inserts the
new row, then compare-and-swaps the subject pointer
(`adapters/sqlcipher/identity_repositories.py:488-545`). A revocation appends a
newer `granted=False` row with `expires_at == created_at`, removes that purpose from
the current pointer, and runs the revocation cascade in the same mutation flow
(`services/identity/consent.py:341-410`). Same-clock mutations are made strictly
later by one microsecond (`:1060-1066`).

These rules prevent resurrection: a future, revoked, expired, stale-guardian, or
corrupt latest receipt never causes fallback to an older grant. The focused test
proves the future-latest case (`tests/unit/identity/test_consent_current_assessment.py:
74-86`), and grant -> supersede -> revoke pointer replacement is covered at
`tests/unit/identity/test_consent.py:304-358`. A later regrant is a new, strictly
newer receipt and is deliberate new authority, not revival of an older row
(`test_consent.py:415-454`).

## Truthful source for each wire field

| DTO field | Existing truthful source | Remaining rule/gap |
|---|---|---|
| `ConsentListView.profile_id` | Exact household-scoped `subjects.id`, compared with the requested UUID. | No storage gap. Missing/cross-household must fail uniformly, not return an empty list. |
| `consents` membership | A closed class-specific applicable-purpose set, then latest history/current assessment per purpose. | No approved registry/order; child-trial owner visibility is unresolved. Returning stored rows only silently omits never-recorded purposes and makes `missing` unreachable. |
| `purpose` | `ConsentPurpose`, checked against target `profile_class`; an existing row must exact-match the requested purpose. | Do not emit an inapplicable row or choose eight globally. |
| `state=granted` | `ConsentCurrentAssessment.current_receipt` after exact HMAC/scope/guardian verification at the read time. | This is the only fully defined state today. |
| `state=revoked` | An authenticated latest receipt with `granted=False`. | The current assessment returns only `current_consent_required`, not the authenticated negative receipt/outcome. The adapter must not classify from an unauthenticated raw row. |
| `state=expired` | An authenticated latest granted receipt with `created_at <= now` and `expires_at <= now`. | Same negative-result gap; exact equality is expired. A stale guardian is not `expired`. |
| `state=missing` | Proven absence of any receipt for an applicable purpose in the same snapshot. | It is indistinguishable from revoked/expired through the current assessment result alone. The contract also lacks a required `updated_at` source for this case. |
| `display_text` | None in `subjects`, `consent_receipts`, the service, or an existing registry. Receipts persist only `purpose`, `policy_version`, and `disclosure_version`. | A canonical, versioned safe-copy mapping is required; a test-only example is not a production source. |
| `granted_at` | For an authenticated granted/expired latest grant, that receipt's `created_at`. Prior grant history exists for a revoked purpose. | Contract does not say whether revoked should carry the immediately preceding grant time or null; no predecessor ID is stored, so history-chain semantics would need definition. |
| `expires_at` | Authenticated latest receipt's `expires_at`; durable child-memory grants get `created_at + 365 days` (`consent.py:281-285`). Revocation rows store the revocation instant here (`:373-395`). | Contract does not say whether revoked items expose that terminal value or null. Never rewrite an expiry as observation time. |
| `updated_at` | For a purpose with history, latest authenticated receipt `created_at` is the durable latest-decision time. | Expiry changes state without appending a row, so product semantics must choose decision time versus transition time. A never-recorded purpose has no purpose-specific durable timestamp; profile `updated_at` and `clock.now()` are not substitutes. |

Policy/disclosure versions are signed receipt facts, but the existing service does
not impose an "obsolete version" policy in currentness. The reader must not invent
one. If a separate accepted-version authority is desired, it is a new explicit
dependency and its failure/state mapping must be specified.

## Visibility boundaries

The receipt's `actor_id`/guardian fields establish who made the decision; they do
not grant browser visibility by themselves.

- The existing route is the owner-console route and accepts only
  `OwnerRequestContext` (`apps/core/src/tuntun_core/api/routes/owner_reads.py:
  236-250,454-460`). That is the only reader in this scope.
- The approved UX requires a separate local subject-privacy surface where an adult
  can view only their own consent statuses and a current primary guardian can view
  and revoke one exact child's consent, with no owner session or unrelated
  household visibility
  (`docs/superpowers/specs/2026-08-27-tuntun-six-phase-ui-ux-design.md:139-146`).
  No such consent-list route/reader exists in current API source. The owner reader
  must not be reused as that surface or widen it to general subject/guardian access.
- Current guardian visibility/authority must be tested against the live
  `subjects.guardian_id` and `guardian_generation`, never merely against the
  guardian frozen into a historical receipt. Stale/reassigned guardian denial is
  proven by `tests/integration/storage/test_child_trial_consent.py:500-564`.

## Existing fixtures and tests to reuse

- DTO shape, privacy exclusions, aware timestamps, and nine-item rejection:
  `tests/contract/test_owner_profile_consent_dtos.py:184-192,636-641,684-709`.
- Canonical current assessment across missing/current/unbounded/future/expired/
  revoked/stale-guardian, corrupt receipt rejection, and no fallback:
  `tests/unit/identity/test_consent_current_assessment.py:37-125,168-185`.
- Pointer replacement, rollback atomicity, max-eight rejection, monotonic ordering,
  and explicit regrant:
  `tests/unit/identity/test_consent.py:284-454`.
- Real migrated SQL child-trial lifecycle, pointer removal on revoke, stale guardian,
  corrupt HMAC, exact eight eligible purposes, and ninth-before-insert rejection:
  `tests/integration/storage/test_child_trial_consent.py:450-716`.
- Real SQLCipher/runtime receipt verification and corrupted/expired/replaced/revoked
  failures: `tests/integration/storage/test_family_consent_release_runtime.py:
  120-209,330-380`.
- Current production-unavailable binding:
  `tests/unit/api/test_owner_read_composition.py:311-328` and
  `tests/integration/storage/test_owner_read_runtime.py:468-485`.
- Route result/profile-ID binding (useful after a reader exists):
  `tests/integration/api/test_owner_app_composition.py:1584-1613`.

These tests provide real authority and storage fixtures, but none defines the
missing presentation contract. New reader tests must additionally cover exact
adult/child ordering, every approved state/timestamp combination, child-trial
visibility, stale guardian fail-closed behavior, no partial list on one corrupt
purpose, and absence of writes.

## Smallest prerequisite before implementation

Approve one closed projection policy that specifies:

1. ordered adult and child purpose sets and child-trial owner visibility;
2. canonical versioned `display_text` for every emitted purpose/state;
3. exact `granted_at`, `expires_at`, and `updated_at` rules, especially revoked,
   expired, and never-recorded purposes; and
4. stale guardian/generation behavior (the current DTO cannot report it as an
   ordinary state, so uniform unavailable is the only non-lying behavior without a
   contract change).

Then expose a canonical same-UoW assessment result that proves the exact latest
receipt and returns a closed outcome such as current/revoked/expired/missing while
retaining current HMAC, scope, eligibility, and guardian checks. This should extend
or wrap the existing `ConsentService`/repository in one transaction; it must not
duplicate receipt verification in an owner adapter or trust the pointer blob.

Until those prerequisites are accepted, no faithful implementation can populate
the existing `ConsentListView` for all legitimate stored states.
