# Group 1 owner metadata contract check

2026-09-20. Bounded source review of profile detail/list and enrollment detail.
No production source edits, installs, network, user database, secrets, Keychain,
provider, hardware, or git writes. One explicitly requested synthetic regression
probe used the existing `.venv`, temporary migrated SQLCipher, and fixture keys.

## Result and prerequisite

The accepted DTOs support a private household-scoped adapter without changing
`api/owner_reads.py`. However, **normal profile mutations invalidate the display
label's version-bound encryption**. Repair that invariant before claiming the
profile reader works for ordinary existing profiles. This affects active profiles,
not just the inactive/revoked display question.

Verified probe: existing `tests/integration/storage/conftest.py::migrated_database`
(migration `head`, real SQLCipher `4.12.0 community`),
`build_task1_sqlcipher_uow_factory`, real `ProfileService`,
`SqlIdentityMutationScope`, parameter verification, `IdentityAuditLedger`, and
`ProfileCrypto`. A legitimate adult-self `update_persona_traits_in_uow(...,
traits=None)` with an exact fresh synthetic passkey `AuthContext` committed:

```text
active=True; version 1 -> 2; encrypted_display_label unchanged; traits cleared
open_display_label(..., persisted.version=2, ...) -> encrypted_display_label_invalid
open_display_label(..., original.version=1, ...) -> original synthetic label
```

The probe exited 0 and its owned temporary fixture was cleaned up. It exercised
the actual service/repository path, not the in-memory identity test adapter.
Consent and revocation dependencies were unused sentinels because authorized
persona clearing requires neither; no authentication issuance/consumption flow
was claimed by this bounded probe.

Exact cause and affected fields:

- `services/identity/profiles.py::update_persona_traits` seals replacement traits
  with `expected_version + 1`, or clears them, then calls
  `SqlProfileRepository.update_persona_expected_version` (`identity_repositories.py:732`).
  SQL advances `version` but does not reseal the existing label. Replacement traits
  remain decryptable; the label does not. Clearing removes traits and still breaks
  the label. There is no later service-layer label reseal.
- `SqlProfileRepository.revoke_and_advance_authority_generation_expected_version`
  (`identity_repositories.py:758`) advances version and retains both encrypted
  label and any existing encrypted traits. Both retain the old AAD version.
- `adapters/sqlcipher/data_lifecycle.py:2977` advances version during profile
  destruction/tombstoning and likewise leaves those encrypted fields unchanged.
- `ProfileCrypto._context` (`profile_crypto.py:183`) binds household, subject,
  purpose, and exact profile version. Its envelope does not persist a separate
  field-encryption version. Do not compensate in an owner reader by trying old
  versions, hard-coding version 1, or dropping the version binding.

A repair must keep unchanged encrypted fields consistent with each successful
version transition, with an explicit treatment for retained tombstone fields.
Historical rows already produced by the broken path require separate recovery
evidence; a reader must reject unreadable ciphertext, not silently skip the row.

## Exact read contract and bounded private interface

Existing public callables stay unchanged:

```python
async def profile(context: OwnerRequestContext, profile_id: UUID) -> ProfileView
async def profiles(context: OwnerRequestContext, filters: ProfileFilter) -> ProfileListView
async def enrollment(context: OwnerRequestContext, enrollment_id: UUID) -> EnrollmentView
```

Use `adapters/sqlcipher/owner_read_views.py` for private SQL snapshots and
`bootstrap/owner_read_views.py` for projection/composition. A small internal SQL
surface can expose `profile_in_uow(uow, household_id, profile_id) -> Profile`,
`profiles_in_uow(uow, household_id, filters, after) -> tuple[Profile, ...]`, and
`enrollment_in_uow(uow, household_id, enrollment_id) -> EnrollmentSession`.
`after` is a validated private `(created_at, subject_id)` value. Keep SQL row
objects inside `run_sync`; return immutable plain tuples or validated domain
values under the existing async UoW boundary. No public mutation-port additions
are needed just to support this adapter.

Each operation requires the current owner in the same UoW before row access;
validate exact context, principal, identifiers, clock, and returned authority as
`ProfileLifecycleActionMapper.map_in_uow` already does. The SQL predicate binds
the authenticated household. Validate all selected domain rows and scope before
opening display labels; decrypt only the returned page, never its lookahead row.
Keep decryption inside the authorized UoW and roll back the read transaction.
Retain the existing route's post-await owner revalidation.

Detail projection from `domain/profile.py::Profile`:

| DTO field | Source |
| --- | --- |
| `profile_id`, `profile_class`, `active` | `id`, `profile_class`, `active` |
| `display_label` | `ProfileCrypto.open_display_label(household_id, id, version, encrypted_display_label)` |
| `consent_health` | literal `"unavailable"` for this group |
| `created_at`, `updated_at`, `revoked_at` | persisted times, unchanged |

`ProfileSummaryView` uses precisely the first four rows except detail-only
`created_at`/`revoked_at`; `ProfileListView.profiles` is a tuple of exact summaries.
Never open persona traits or consent bodies for these views. Validate decrypted
labels against the accepted 1–128-character/no-ASCII-control `DisplayLabel` and
reject invalid text. Do not substitute observation time for persisted time.

`ProfileFilter` has `profile_class: ProfileClass | None`, `active: bool | None`,
`limit: int = 50` (1–100), `cursor: OpaquePageCursor | None`. A `guest` filter
legitimately produces an empty SQL result: guests are projection-only and the
subjects schema excludes them. Do not synthesize a stored guest.

Inactive/revoked evidence: the filter explicitly accepts `active=False`;
`ProfileView` explicitly carries `revoked_at` and rejects active+revoked; SQL keeps
inactive records and enforces the same invariant. These are strong existing
contract grounds to include inactive rows when no active filter is requested,
honor `active=False`, and allow household-scoped metadata detail. The action
mapper's active-only check protects mutations; identity/persona projection's
guest fallback protects recognition/personalization. Neither proves a prohibition
on owner metadata. This is a bounded contract interpretation, not a newly
discovered user-policy decision. The encryption defect still blocks affected rows.

## SQL order and cursor

Use parameterized `WHERE household_id=?` plus only the supplied class/active
predicates. Detail should also put `id=?` in SQL. Existing `get_scoped` first calls
the unscoped `get`; `get_optional_scoped` already demonstrates the correct SQL
predicate. A private query should follow the latter pattern.

Order by immutable `created_at ASC, id ASC`; canonical stored UTC text and canonical
UUID text provide a deterministic tie-breaker. Continue with
`created_at > ? OR (created_at = ? AND id > ?)` and `LIMIT limit + 1`; return the
first `limit`, and issue a cursor from the last returned row only when lookahead
exists. Do not order by mutable labels, active status, or updated time. This is
stable keyset traversal, not a cross-request snapshot: concurrent insertions or
filter-membership changes have normal keyset semantics. No snapshot claim is
needed by the public DTO. There is currently no general household/order index
(only the partial active-owner index); an index can be a measured optimization.

There is **no existing owner pagination codec or dedicated cursor key slot**.
`Task1IdentityKeyBundle.profile` is explicitly available at composition; the
existing `PreparedMutationDisplayCipher` demonstrates HKDF-separated AEAD use of
that root without another Keychain slot. Derive a different cursor-only key with
an owner-profile-cursor versioned salt/info. Use authenticated opaque ciphertext,
not signed clear JSON or base64 UUIDs. The record cipher's closed table/purpose
registry does not yet include cursors, so do not overload a profile record purpose.

A compact payload containing format version, last stored timestamp and UUID is
well below the DTO's 512-character cap after unpadded canonical base64url encoding
(`16..512`, `[A-Za-z0-9_-]+`). Bind AAD to route/purpose, source key identity,
household, current admin session/owner epochs, exact class/active/limit, and order
version. Use current-owner/session expiry validation on every use. Reject malformed,
noncanonical, tampered, changed-filter, other-household, or other-session cursors
before querying/decrypting profile rows. Stable composition keys allow restart;
an invalidated session or rotated key invalidates the cursor. This is an internal
encoding decision, not an API or credential expansion.

## Enrollment mapping and source caveat

`SqlEnrollmentRepository._select_enrollment` (`identity_repositories.py:1201`)
joins subject household/class and exactly binds template subject, modality,
consent receipt, enrollment-session ID and expected synthetic-template ID.
Replicate those bindings with `WHERE subject.household_id=? AND enrollment.id=?`.
Do not call the unscoped `require_for_update` reader from the owner API.

`EnrollmentView` maps `id -> enrollment_id`, `subject_id -> profile_id`,
`modality.value -> modality`; state, reenrollment days and times map by name.
The SQL path supplies required creation/expiry times although `EnrollmentSession`
permits `None`. Final DTO construction must enforce exact time/state consistency:
active states have no close time; terminal states have one; only approved records
may expose paired reminder/hard-expiry fields.

The existing selector is not automatically an exact DTO projector: it unconditionally
reads the **subject's current** reminder, but hard expiry comes from this enrollment's
unrevoked exact template. A later enrollment can overwrite the subject reminder;
a requested reenrollment can inherit an old non-null reminder; template revocation
can leave only one half of the pair. Therefore non-approved records must project
both schedule fields as `None` under the accepted DTO rule. For an approved child,
do not attribute a later enrollment's subject reminder to this one. Existing
`EnrollmentService.approve` defines this enrollment's reminder as
`closed_at + timedelta(days=reenrollment_days)` and writes its exact template's
expiry at approval. That is a possible bounded derivation with an exact linked
template, but current-versus-historical schedule exposure must be described
explicitly in the private mapper and covered by a reenrollment test. Never invent
the missing half of a corrupted/currently inconsistent pair or open template
ciphertext. Until a defensible mapping is selected, reject such cases as unavailable.

## Minimum RED evidence before wiring

Add focused cases to `tests/integration/storage/test_owner_read_views.py`, using
the existing migrated SQLCipher fixture and `build_task1_sqlcipher_uow_factory`.
Use real `ProfileCrypto` envelopes for **every** stored label: current owner
passkey/enrollment seed helpers use placeholder bytes and need label replacement.

1. Prerequisite regression: actual profile service persona replacement and clear
   preserve the label at persisted version; revocation handles every retained
   encrypted field consistently. The clear case above currently fails.
2. Authorized profile detail and all stored classes map exact DTOs, durable times,
   unavailable consent health, active/inactive state, and Unicode labels; unrelated
   persona ciphertext is never opened. Missing and other-household identifiers
   raise before label decode. Corrupt row/ciphertext aborts the page, not skip/empty.
3. SQL pagination with equal creation times, limit 1 and 100, class and all three
   active-filter states: complete ordered traversal, no duplicates, bounded
   lookahead, no lookahead decrypt, and `next_cursor=None` only at the end.
   Changing labels/updated times does not change ordering.
4. Cursor tamper/noncanonical encoding, changed filter/limit, household/session
   swap and key rotation fail before row/decryption access. Same sources after
   reader reconstruction accept a still-current cursor.
5. Enrollment requested/approved/cancelled/expired metadata (adult and child),
   cross-household denial, exact template-binding mismatch, invalid terminal times,
   and a second child enrollment that changes the subject reminder. Assert no
   template/persona payload decode and no authority/audit mutation by reads.
6. Reuse the real owner-session fixtures/authority service to revoke or advance
   authority before source access and between route read completion and return;
   assert zero label opens in the first case and the accepted no-store failure in
   both. Root is handling the precise auth/composition interface.

The accepted route wrappers map reader exceptions to `503 owner_read_unavailable`;
no new public not-found/cursor-error contract is required. Do not mark Group 1
complete based solely on happy-path v1 seed rows.
