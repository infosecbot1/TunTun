# Owner Overview GET — current-source delta

Date: 2026-09-21

## Verdict

The existing `OverviewView` can now be implemented completely and truthfully under
the approved Phase 1 contracts and the user's delegation of small internal design
choices. No new public field, mutation authority, profile-detail visibility, or
provider/runtime inference is required.

The earlier blanket blocker is stale in two important respects:

1. The accepted consent increment now supplies both the closed, profile-class-specific
   applicable-purpose registry and an authenticated six-state latest-decision
   assessment. A conservative overview reduction is therefore a bounded presentation
   rule, not a new consent authority.
2. The durable prepared-mutation model already supplies the matching owner-operation
   lifecycle. Counting its nonterminal states does not require inventing an approval
   definition or counting conversational action proposals.

The remaining inactive/revoked question for **row-level profile disclosure** does not
block an aggregate count. The public DTO deliberately has both `profile_count` and
`active_profile_count` (`apps/core/src/tuntun_core/api/profile_consent_dtos.py:122-132`).
Making both active-only would erase that contract distinction. The smallest faithful
mapping is total household subject rows versus current active, non-revoked rows. This
reveals only a bounded aggregate to the authenticated sole owner and does not make an
inactive profile addressable or disclose its label/class/timestamps. Existing detail
and list behavior may continue to reject inactive/revoked rows.

## Current contract and composition facts

- `OverviewView` has exactly five fields: one observation time, total and active
  profile counts, consent health, and pending-operation count; the counts are bounded
  at 16/16/128 and active cannot exceed total
  (`apps/core/src/tuntun_core/api/profile_consent_dtos.py:122-133`).
- The read port is already an exact `OwnerRequestContext -> OverviewView` callable and
  is part of the closed `OwnerReadPorts` bundle
  (`apps/core/src/tuntun_core/api/owner_reads.py:86`, `:111-149`).
- The route already rejects request-supplied authority, requires the exact model, and
  retains post-read owner revalidation
  (`apps/core/src/tuntun_core/api/routes/owner_reads.py:125-132`); it is registered at
  the existing path/model without a contract change (`:385-390`).
- Production composition still assigns only this slot to `unavailable`
  (`apps/core/src/tuntun_core/bootstrap/owner_read_views.py:154-160`). The same builder
  already holds the exact household, UoW factory, clock, sole production owner-auth
  authority, and canonical `ConsentService` (`:33-46`, `:74-116`).
- Provider/budget, Reachy/access, offline, and Privacy are now independently connected
  to their accepted real readers (`apps/core/src/tuntun_core/bootstrap/owner_read_views.py:117-145`,
  `:160-165`). They are not fields of `OverviewView` and must not be compressed into
  its four summary facts. The browser likewise treats overview as the core-evidence
  availability read (`apps/admin/src/app.tsx:484-502`) and fetches the operational
  views independently by route (`apps/admin/src/app.tsx:204-217`). Thus those accepted
  readers remove broader console gaps without authorizing a fabricated composite
  status in this DTO.
- The generated type is already used for overview reads
  (`apps/admin/src/api/owner-console-client.ts:95-112`), but the handwritten validator
  currently checks only “safe integer” and arbitrary string, not the DTO bounds,
  enum, or active<=total invariant (`:1537-1551`). Tightening that validator is part
  of a complete increment and does not alter the wire contract.

## Complete field mapping

Implement a private `SqlOwnerOverviewReader` using one rollback-only authorized UoW.
It should validate the exact context/installed household, sample one UTC observation
time after entering the UoW, call the same
`ProductionOwnerPasskeyAuthService.require_current_in_uow`, take the snapshots below,
revalidate the same authority before return, reject backward time or a crossed consent
transition boundary, and roll back. The route's existing final revalidation remains.

### `generated_at`

Use that single in-transaction observation time. It means “facts evaluated at”, not a
configuration-change time. Do not substitute a profile update, authentication, or GET
completion time.

### `profile_count` and `active_profile_count`

From `subjects`, count:

- `profile_count`: every row with the installed `household_id`;
- `active_profile_count`: rows in that same household with `active=1 AND revoked_at IS NULL`.

The durable table carries household, active, and revocation facts and enforces active/
revoked coherence (`apps/core/migrations/versions/0002_profiles_consent_enrollment.py:14-36`,
`:52-63`). Select both counts in the authorized snapshot, validate exact integer values,
`1 <= active_profile_count <= profile_count <= 16`, and fail unavailable on overflow,
malformed rows, or the impossible zero-active/current-owner case. Do not clamp, omit
inactive rows, decrypt labels, or reuse the paginated profile reader. Row-level
visibility remains unchanged: that reader still rejects inactive/revoked records
before label projection (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_views.py:53-55`,
`:147-165`, `:167-213`).

### `consent_health`

Evaluate **active, non-revoked profiles only**, because revoked/inactive identities
cannot hold current operational consent. For each exact stored profile class, use
`applicable_consent_purposes`: owner/adult has the six common purposes plus web
search; K2/N1 has the six common purposes plus child durable memory and private-beta
child trial (`apps/core/src/tuntun_core/services/identity/consent.py:118-142`). For
every resulting subject/purpose pair, call the canonical
`ConsentService.assess_latest_in_uow` at the same observation time. That service
validates the active subject, purpose applicability, authenticated receipt and
guardian authority, and returns exactly `granted|revoked|expired|missing|not_yet_valid|authority_changed`
with the next time transition (`apps/core/src/tuntun_core/services/identity/consent.py:590-647`).

Reduce the complete bounded matrix as follows:

- `ok` only when every applicable assessment for every active profile is `granted`;
- `needs_attention` when at least one authentic assessment is any of the other five
  ordinary states;
- do not manufacture `ok` for an empty/missing matrix; zero active profiles is an
  inconsistent authenticated-owner snapshot and the read fails unavailable;
- malformed scope, corrupt/unverifiable evidence, unexpected service failure, or a
  time boundary crossed before publication fails the whole read unavailable rather
  than converting source failure to `needs_attention`.

This is the conservative reduction: it never turns absence/revocation/expiry/future
validity/guardian drift into health. The existing per-profile consent reader proves
the same source can be evaluated wholly in one UoW, with terminal authority and
earliest-boundary checks (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_consent_views.py:201-267`).
`ConsentHealth="unavailable"` remains a valid DTO value for a deliberately unsupported
source configuration, but the installed production graph now has the source; it
should not be returned as a permanent placeholder.

### `pending_operation_count`

Count durable owner-console prepared mutations joined to their action proposal:

- proposal household equals the installed household and `origin='admin'`;
- prepared/proposal session, proposal ID, and idempotency binding agree;
- `open` counts only while `expires_at > generated_at` and proposal status is pending;
- `external_pending` counts until it reaches a terminal reconciled state, including
  after its preparation expiry, because an already-dispatched external effect remains
  genuinely pending/ambiguous;
- `executed` and `expired` never count.

The prepared table's closed states and coherence constraints are authoritative
(`apps/core/migrations/versions/0008_prepared_mutations.py:17-31`, `:43-58`, `:81-115`).
The existing expiry reconciler confirms that `open`/`expired` and the joined admin
proposal must be validated together (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_auth_repositories.py:767-873`).
The owner step-up authority also joins the same tables and treats only `open` as an
actionable prepared authorization (`apps/core/src/tuntun_core/services/auth/owner_passkeys.py:2042-2071`).

Do not count raw `action_proposals` (they include non-console/conversational actions),
memory proposals, approval-list states, Privacy reconciliation jobs, or already
executed receipts. Fetch at most 129 matching rows/count evidence and fail unavailable
above the DTO maximum rather than clamp to 128. Corrupt state/binding evidence also
fails unavailable.

## Required implementation and evidence surfaces

This design needs no DTO/OpenAPI/generated-type change. A bounded increment can:

1. add the private overview SQL snapshot/projector beside the current SQL owner views;
2. instantiate it from the already-held household/factory/clock/auth/consent objects
   and replace only `overview_reader=unavailable`;
3. strengthen the existing TypeScript overview validator to require the exact consent
   enum, integer ranges, non-negative values, `active<=total`, and a valid generated
   timestamp;
4. leave operational readers and all mutation authority unchanged.

Tests should prove real migrated SQL and signed consent receipts for all six consent
states, adult/child applicability, total-versus-active aggregate counts without label
decryption, zero/cap/overflow behavior, current-session and older-session prepared
operations, expired-open versus late external-pending behavior, corrupt joined rows,
cross-household exclusion, same-UoW authority drift/time-boundary rejection, rollback
only, exact DTO/HTTP serialization, and strict browser rejection of invalid enum,
bounds, timestamp, and count relations. Empty tables must not be used to assert a
healthy overview; the authenticated owner fixture must remain a real active subject.

## Remaining unknowns

No major product or public-contract decision blocks this implementation. The choices
above are narrow, conservative presentation rules derived from existing field names,
closed lifecycle states, and accepted authority services. They neither settle nor
weaken inactive/revoked **row disclosure**, approval projection, or any unavailable
owner-read port. If aggregate existence of inactive/revoked profiles is later judged
itself forbidden, the current two-count public contract cannot be fulfilled honestly;
that would require a public semantic decision rather than substituting two identical
active-only counts.

## Audit boundaries

This was a read-only source audit. No tests, services, network, browser, listener,
provider, robot, real database, credential, Keychain, process-discovery, Git, or
installation operation was run. The only written file is this report.
