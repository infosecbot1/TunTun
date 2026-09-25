# Owner consent-list reader: bounded readiness audit

Date: 2026-09-20  
Scope: read-only source audit; no implementation or test execution

## Verdict

**Do not bind `consent_list_reader` yet.** The existing production composition can support the required security boundary—one exact owner authority instance, one rollback-only UoW, household/profile scoping, and receipt-HMAC verification—but the public list projection is not specified tightly enough to implement truthfully without making new product/policy choices.

This is **not** a persistence-capacity blocker. Although `ConsentPurpose` has nine members and `ConsentListView.consents` plus `Profile.current_consent_receipt_ids` are capped at eight, current applicability makes at most seven purposes legitimate for an adult and eight for a child. The accepted child-trial migration and focused storage tests already exercise all eight eligible child purposes and reject a ninth pointer before insertion. No capacity or schema widening is warranted.

## What is already mechanically supported

- `bootstrap/owner_read_views.py:17-48` accepts the exact `AsyncUnitOfWorkFactory`, clock, identity keys, and owner-auth ports, and rejects split auth instances. `SqlOwnerMetadataReader` therefore receives the same `ProductionOwnerPasskeyAuthService` used by login, loopback, sessions, step-up, and credentials.
- `adapters/sqlcipher/owner_metadata_views.py:86-127` provides the accepted pattern: validate the request context, enter one UoW, call `require_current_in_uow`, require exact context equality, enforce half-open session expiry, query only inside that UoW, then roll back. Its existing profile/list/enrollment readers demonstrate this pattern (`:147-233`).
- `api/owner_reads.py:301-322` already enforces exact reader result type, exact returned `profile_id`, and post-await owner-context stability; `api/routes/owner_reads.py:237-251,455-460` exposes a queryless/bodyless `GET /api/v1/profiles/{profile_id}/consents` route.
- Consent rows contain the subject, actor/guardian authority, purpose, grant bit, policy/disclosure versions, receipt-key identifier, HMAC, creation time, and optional expiry (`domain/profile.py:95-109`; migration `0002_households_profiles_consent_and_identity.py:77-128`). The installed task-one key bundle contains the receipt-verification key (`services/identity/runtime.py:65-70,284-320`).
- Migration `0016_private_beta_child_trial_consent.py:11-25` accepts `private_beta_child_trial` and constrains it to child receipts signed by a guardian with a generation. This removes the former SQL enum/shape drift; it does not define owner-list presentation policy.

The existing UUID path is the only public profile identifier: `CanonicalUuidPath` requires canonical lowercase UUID text (`api/owner_reads.py:60-72`), and the admin client classifies `profile_id` as a UUID (`apps/admin/src/api/client.ts:156-164`). It is an opaque, non-semantic identifier when household-scoped. If “opaque profile handle” means a distinct unlinkable/prefixed handle, no codec or route contract exists and that would be a separate contract change.

## Capacity concern ruled out

`services/identity/consent.py:37-44,372-453,518-551` defines and enforces the current applicability split:

| Profile class | Eligible stored purposes | Maximum |
|---|---|---:|
| Adult/owner | six shared purposes plus `web_search` | 7 |
| K2/N1 child | six shared purposes plus `child_durable_memory_v1` and `private_beta_child_trial` | 8 |

Children are forbidden `web_search`; adults are forbidden both child-only purposes. Guests use the separate ephemeral-session consent model. `tests/integration/storage/test_child_trial_consent.py:568-618` proves an active child can hold all eight eligible current receipts, while `:622-716` proves a ninth pointer is rejected before insertion. The DTO contract also deliberately rejects nine list items (`tests/contract/test_owner_profile_consent_dtos.py:636-641`). Therefore changing either max-eight bound would be an unjustified policy/schema change.

## Exact public contract, and what it does not decide

`api/profile_consent_dtos.py:222-233` and the generated OpenAPI contract define only:

- `ConsentListView(profile_id: UUID, consents: tuple[ConsentView, ...] <= 8)`;
- each item has `purpose`, `state` (`granted | revoked | expired | missing`), required `display_text`, optional `granted_at`, optional `expires_at`, and required `updated_at`;
- no cursor, limit, query parameter, or detail route. Pagination is therefore **not part of this endpoint** and should not be introduced by the adapter.

Those contracts do **not** define:

1. the ordered/applicable purpose set to emit, including whether child trial is owner-console-visible;
2. a canonical source for required `display_text` (receipts store versions, not display copy);
3. state/timestamp projection rules—especially `granted_at` after revocation, whether a revocation receipt's `expires_at == revoked_at` is displayed, and whether an expired item's `updated_at` is grant time or expiry time;
4. how to represent a cryptographically valid grant whose child guardian ID/generation is no longer current, or a policy/disclosure version that is no longer acceptable. The four-state enum has no `stale`/`invalid_authority` state;
5. uniqueness and canonical ordering. Returning only stored rows would silently omit never-granted applicable purposes and make `missing` unreachable; enumerating all purposes requires the missing applicability/visibility rule.

Storage mechanics alone cannot settle these questions. Current grant semantics are half-open—`expires_at <= now` is non-current—and revoke appends a `granted=False` receipt with `expires_at=now` (`services/identity/consent.py:290-347,372-453`). `require_current_in_uow` is consequently suitable for authorizing current grants, but it cannot by itself construct revoked, expired, or missing projections.

## Minimal decisions still required

Before implementation, approve one small projection contract covering:

1. **Purpose visibility and order:** whether `private_beta_child_trial` appears in the owner console, and the exact ordered adult and child purpose sets. The accepted child-trial storage checkpoint explicitly leaves owner-console visibility unresolved (`.superpowers/sdd/child-trial-storage-checkpoint.md:41-43`).
2. **Display copy:** the canonical, versioned source of `display_text` for every visible purpose.
3. **State/timestamps:** exact mapping for absent, granted, time-expired, revoked, stale-guardian/generation, invalid-HMAC/key, and obsolete policy/disclosure records, including all three timestamp fields.

Invalid HMAC/key and malformed stored data should remain fail-closed (`unavailable`), not be translated into an ordinary consent state. The remaining stale-authority/policy cases need an explicit product decision because silently calling them `missing`, `revoked`, or `expired` changes their meaning.

## Lifecycle boundaries that must remain unchanged

- Child-trial consent may be non-expiring under the accepted service policy, but trial release verification separately reopens the exact receipt and checks receipt ID, subject, current guardian, purpose, policy version, creation time, and expiry. A list item must not imply ceremony/release eligibility.
- `child_durable_memory_v1` receives a one-year consent expiry and still requires current guardian authority; it is distinct from any separate guardian approval for a memory proposal.
- Profile revocation expires granted consent rows, while the currently accepted owner metadata policy does not expose inactive/revoked profiles. The consent reader must not reopen that policy decision.
- The child enrollment day-365 reminder versus hard-expiry conflict belongs to `EnrollmentView`, remains deliberately fail-closed in `owner_metadata_views.py:236-274`, and must not be “fixed” by changing consent expiry or child policy.
- The current admin owner-console aggregate neither fetches nor renders this list (`apps/admin/src/api/owner-console-client.ts:87-102`; `apps/admin/src/app.tsx:83-97,1531-1558`). Backend binding alone would not create a visible UI surface.

## Implementation boundary once those decisions are accepted

The safe implementation is narrow:

1. Add an immutable SQL snapshot/query for the household-scoped profile and latest receipt per approved applicable purpose; do not decode unrelated payloads.
2. Add `SqlOwnerMetadataReader.consents(context, profile_id)` using the existing `_context`/`_authorize` flow and the same UoW. Validate IDs, enums, booleans, aware times, bounds, current-pointer coherence, guardian authority, and receipt HMAC before projection; return no partial list; roll back.
3. Bind `consent_list_reader=metadata.consents` in `build_owner_read_ports`.
4. Keep the existing route and DTO unchanged unless the approved projection contract explicitly changes them. Treat UI fetching/rendering and mutation manageability as separate work.

Do not create a second auth service, a second UoW, a new profile-handle format, pagination, an extra consent-detail endpoint, or implicit applicability/display rules.

## Safe synthetic verification set for that later implementation

- Production auth service + deterministic task keys + synthetic SQLCipher/UoW; no mocked positive authority or crypto.
- Adult seven-purpose and child eight-purpose boundaries; ninth remains rejected; adult/child-inapplicable rows fail closed rather than being silently dropped.
- Exact absent/granted/revoked/expired transitions, including expiry equality and one microsecond before, re-grant latest-wins behavior, and the approved stale-guardian/policy mapping.
- Cross-household, missing, inactive/revoked profile, expired/stale owner session, post-await authority change, corrupt HMAC/key ID, malformed storage, duplicate purpose, ordering violation, and pointer mismatch all return unavailable with no partial disclosure.
- Canonical lowercase UUID path, exact returned `profile_id`, rejected query/body, rollback-only execution, and no audit/session/profile/receipt writes.
- Regression that enrollment day-365 remains unavailable under the unresolved schedule conflict.

No tests were run and no production/source files were changed as part of this audit.
