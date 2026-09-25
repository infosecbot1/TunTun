# Revocation preflight refinement — source-only proposal

2026-09-23. Bounded follow-up to the preparation report, which was read completely.
This is an interface proposal for root adjudication, not implementation, policy
approval, a broad security review, or evidence that I2 is fixed. Only this report
was written. No Python, imports, SQL execution, tests, statics, Git operations,
external access, process discovery or child agents were used. Locations below
are relative to this worktree; the active A writer can move line numbers.

## 1. Recommended seam and its limit

Specialize `IdentityMutationCoordinator.revoke_consent` before `_scope.open`.
Extract the non-writing checks of `LocalAuthenticationService.consume_in_uow`
and the pre-write checks of `ConsentService._revoke_in_active_uow`. Run them in
one read-only original. After affirmative rollback and full original exit, its
same actual outer task can obtain an invocation-local preparation, synchronously
fence the authorized subject/purpose, and drain bound originals. The mutation
original then repeats those checks, claims the lifecycle batch, consumes the
grant, replaces consent, removes eligible routes/projections, enqueues effects
and appends audits. There is exactly one mutation original and no preliminary
auth consumption or commit.

Two distinct proofs are necessary: the read authorizes the outer cancellation
scope; exact route contracts/revisions captured after drain in the mutation
original authorize individual removals. Neither IDs nor returned snapshots
are capabilities. A current consumed `AuthContext` proves a different state
and cannot replace fresh unconsumed grant validation.

There is an unavoidable policy boundary: authority can change after read exit
and before cancellation. Revalidation can roll back database writes, but cannot
undo a body already closed. The full early-close variant would grant
cancellation on the successful preflight observation, with clock/owner checks
after read exit and immediately before fencing. That is an unapproved policy
choice, not permission to adopt a weaker rule. Root must adjudicate it.
If cancellation instead requires authority still current at the exact instant
of fence installation, this seam alone is insufficient: authorization-changing
writers need a shared authority-generation fence or equivalent serialization.
Do not describe mutation revalidation as closing that earlier race. Holding the
read original while draining does not satisfy the requested boundary.

The concrete source/contract conflict is between preparation report sections
3A/4 (close matching production and drain before mutation entry) and the actual
coordinator's authority point (consume current grant inside the mutation original,
then validate consent there, with search effects scheduled after commit). Current
standalone `ConsentService.revoke` checks DTO binding/source/age but does not
reload the grant; this permissive DTO boundary is not evidence of intended
stale-authority cancellation policy. Current `require_consumed_context_in_uow`
also lacks an expiry check, but that is a different state validator. Neither
source establishes observation-time early cancellation as authorized behavior.

Bounded alternatives for root, **none adopted here**:

| Alternative | Feasibility / policy consequence |
| --- | --- |
| Fresh read, early irreversible close, mutation revalidation | Smallest full interface change; meets close-before-entry contract but needs explicit decision that snapshot authorization permits cancellation despite subsequent authority drift. |
| Reversible issuance barrier, drain already-bound attempts, revalidate in mutation, then synchronous close before first write | Concrete preserve-current-authority option: one coordinator reserves the same-bridge batch, parks new writer issuance, drains existing originals, then opens mutation original and repeats checks before closing; never waits for cleanup inside mutation. It conflicts with the approved requirement that irreversible close itself precede mutation entry. Root must revise that contract if chosen. Barrier must be reversible and must not call `_request`, set closing/cause generations, or cancel body before revalidation; liveness/parking design needs a gate. |
| Serialize all relevant authority-changing writers through preflight/close | Can preserve pre-entry close with current authorization but is not a narrow grant-method extraction. Requires complete subject/grant/guardian/consent/recovery writer coverage, cross-process authority assumptions and release ordering; no existing shared barrier was found in this bounded inspection. |
| Initially handle only targets with no live cancellation needed | Technically feasible fresh coordinator path with exact historical source removal and no early body close; rejects live cases before mutation. This reduces supported targets and is **not** silently selected or full I2 completion. |

The interface below isolates this unresolved choice; its early-close ordering
is conditional on root's decision, not a claim that all requirements are already
simultaneously satisfied. No broad runtime lock or reduced target support is
authorized by this report.

## 2. Source checks that must remain exact

### Authentication

`services/auth/local.py:684–718` is the authoritative fresh grant path.
Its private loader (`:1540`) reads the actual grant and verifies binding HMAC
key and constant-time HMAC, with separate recovery binding material. Parsing
(`:1788`) checks the 32-byte HMAC, binding shape, assurance, UUIDs, generation,
UTC timestamps, issued < expires, and consumed timestamp bounds. Reuse these
functions, not a DTO-only approximation.

For both fresh preflight and mutation revalidation require:

1. A real row for the exact grant ID; the supplied binding must be an exact
   `ActionBinding` under `_require_action_binding`.
2. Current active, not-revoked subject in the grant household, whose
   authority_generation equals the grant generation (`:2131–2159`). This is
   the current consumption predicate, not an invented credential check.
3. For recovery assurance, all recovery generation/version fields present,
   recovery subject generation equal to grant subject generation, valid recovery
   HMAC, and exact current-owner row joined to an active non-revoked owner
   profile with matching owner generation, profile version and subject authority
   generation (`:1565`, `:2161`). Recovery integrity is checked even though
   consent's passkey rule subsequently rejects recovery as consent authority.
4. `consumed_at is None`, trusted now >= issued, trusted now < expires.
5. `ActionBindingVerifier.require_exact` (`actions/parameter_binding.py:233`):
   household, proposal, turn, idempotency, action, resource type/id, policy
   version, session, subject, commitment algorithm/key and constant-time
   commitment value comparison.

The mutation repeats these against a fresh load, compares the retained grant
snapshot, and runs `_consume_current_grant` (`local.py:2226`) only after lifecycle
claim. Its subject-generation recheck and exactly-one-row unconsumed UPDATE
remain authoritative. No additional check for fresh credential presence or
current session is silently introduced: neither is in this consumption path.

`require_consumed_context_in_uow` (`:720`) checks current subject/recovery,
binding and already-consumed state; it does **not** check current expiry or the
120-second passkey age. It is not the fresh preflight function. The special
self-delete validator (`:750`) accepts a narrowly defined already-revoked
generation for profile deletion; it must not be used for consent or ordinary
profile revocation.

### Consent command, subject and receipt

`identity/consent.py:304–332,434–465,788–821` supplies these checks. Extract a
read-only validation kernel used by both preflight and actual revoke:

- `_parameters.require` verifies `consent.revoke`, resource type `consent`,
  resource_id=command.subject_id, binding.subject_id=command.actor_id and the
  actual keyed commitment over disclosure_version, expected_latest_receipt_id,
  guardian_generation, policy_version, purpose and subject_id. See
  `actions/parameter_binding.py:146,196`. Exact binding comparison still applies.
- Require grant assurance_source `passkey` and grant subject=command.actor_id.
  Do not manufacture an `AuthContext` or fictional consumed_at for preflight.
  Fresh unconsumed grants need the existing grant time validity; there is no
  existing 120-second *issued-at* rule. After real consumption retain the exact
  existing `_require_passkey`: source passkey, exact binding, actor match and
  age in [0,120] seconds from actual consumed_at.
- Load actual target profile; require active/not revoked, household equal to
  binding household. WEB_SEARCH requires owner/adult and self actor. Adult
  purposes require self actor and no guardian_generation. Child purposes keep
  current guardian_id and guardian_generation equality. CHILD_DURABLE_MEMORY
  and PRIVATE_BETA_CHILD_TRIAL retain their child-only predicates. Do not
  import profile-revoke's owner-on-behalf policy into consent.
- Load actual latest receipt for target/purpose. Read preflight can use
  `latest`; SQL `latest_for_update` currently just delegates to `latest`
  (`adapters/sqlcipher/identity_repositories.py:943–960`). Retain granted,
  created_at, expiry, exact receipt id, policy/disclosure versions, actor and
  guardian. Require current/granted/unexpired under the same effective `now`,
  command.expected_latest_receipt_id and both versions exact, and actor either
  current receipt actor or guardian. Repeat in mutation before any write.
- Preserve `_receipt_timestamp_after` (`consent.py:1212`): effective time is
  trusted now if later, otherwise latest.created_at + one microsecond. The
  existing future-created check uses that effective timestamp; changing it to
  raw wall time would change behavior and is outside this proposal. Do not
  retain an old timestamp as the eventual mutation timestamp.

The current revoke path does not call `verify_receipt`/`require_current_hmac_valid`
on the predecessor. Source-backed preflight must not claim it does. Retain and
compare the full predecessor primitive fields (including HMAC/key) to detect
drift, while retaining existing parsing and authorization predicates. Adding a
new predecessor HMAC acceptance policy requires separate root adjudication.
Likewise current consent child authorization compares the loaded target's
guardian fields; it does not call profile-revoke's owner-generation repository
check. This proposal does not add that policy implicitly.

## 3. Exact proposed private interfaces

Names here are proposed, not names of existing callable APIs. Keep concrete
definitions next to their owning service and inject the same runtime bridge,
factory, clock and owner facet from composition. Do not expose a public
`prepare(ids)` or a capability factory.

```text
LocalAuthenticationService._read_unconsumed_grant_in_uow(
    uow: IdentityUnitOfWork, grant_id: UUID, binding: ActionBinding
) -> _GrantRead

LocalAuthenticationService._consume_prepared_grant_in_uow(
    uow: IdentityUnitOfWork, grant_id: UUID, binding: ActionBinding,
    *, expected: _GrantRead, claim: _ClaimedRevocationBatch
) -> AuthContext

ConsentService._read_revoke_in_uow(
    uow: IdentityUnitOfWork, command: RevokeConsent, *, grant: _GrantRead
) -> _ConsentRevokeRead

IdentityMutationCoordinator._prepare_consent_revoke(
    command: RevokeConsent, grant_id: UUID
) -> _PreparedConsentRevocation

IdentityMutationCoordinator.revoke_consent(
    command: RevokeConsent, grant_id: UUID
) -> ConsentReceipt                         # unchanged external arguments

ConsentService.revoke(
    command: RevokeConsent, auth: AuthContext,
    *, preparation: _PreparedConsentRevocation | None = None
) -> ConsentReceipt

ConsentService.revoke_in_uow(
    uow: IdentityUnitOfWork, command: RevokeConsent, auth: AuthContext,
    *, preparation: _PreparedConsentRevocation
) -> ConsentReceipt

ConsentRevocationCascade.apply_in_uow(...,
    *, replaced_receipt_id: UUID, preparation: _PreparedConsentRevocation
) -> None
SearchRouteConsentRevocationHandler.apply_in_uow(...,
    *, replaced_receipt_id: UUID, preparation: _PreparedConsentRevocation
) -> None

_RevocationOwner._fence_and_drain(
    preparation: _PreparedConsentRevocation | _PreparedSubjectRevocation
) -> None
_RevocationOwner._bind_original(preparation, original_uow) -> None
_RevocationOwner._claim_batch_in_transaction(
    transaction: UnitOfWorkProtocol, *, bound: _BoundRevocationBatch,
    targets: tuple[_RouteRemovalRead, ...]
) -> _ClaimedRevocationBatch
SqlSearchRouteAuthorizations.invalidate_subject_purpose_in_uow(...,
    *, preparation: _PreparedConsentRevocation | _PreparedSubjectRevocation
) -> tuple[UUID, ...]
```

The optional argument on existing `revoke` is only signature compatibility;
an affected search revocation rejects a missing preparation before mutation.
It is never a status-optional execution branch. Unrelated non-search consent
purposes retain their existing policy and handlers. A new standalone
`ConsentService.revoke_with_grant(command, grant_id)` can delegate to the same
outer coordinator facet if a public standalone API is needed; it must not
enter a scope or consume before that delegation. Avoid mutual coordinator/
service construction by extracting their shared private outer owner once.

Result/type contents are explicit:

- `_GrantRead` is an immutable **value**: exact grant/household/subject UUIDs,
  subject_authority_generation, canonical full binding bytes, binding HMAC key
  and bytes, assurance/source strings, recovery owner/profile/subject generation
  integers or null, issued/expires UTC storage strings, consumed_at=null.
  No DB/UoW/auth service handle or `AuthContext` escapes the read callback.
- `_ConsentRevokeRead` is an immutable **value**: canonical command bytes;
  target id/household/class/active/revoked_at/version/authority_generation/
  guardian_id/guardian_generation; all predecessor receipt fields (id,
  household, subject, actor, guardian, guardian generation, purpose, granted,
  policy/disclosure, created/expiry, commitment key and HMAC). UUIDs,
  exact ints/bools, bounded strings/bytes and null only. Full DTO construction
  in a worker is not permission issuance. Profile version retention is an
  invocation drift fence, not a new category of actor authorization.
- `_PreparedConsentRevocation` is an identity-bearing private owner record,
  not a frozen dataclass accepted by equality: issuer instance, exact runtime
  bridge/factory, task/loop identity, original command instance plus canonical
  bytes, the two read values, authorized household/subject/purpose, read-original
  exit evidence, lifecycle state, fence identity and one bound mutation-original
  identity. Validate `is` against the issuer's live invocation slot; copying
  fields, reconstructing it or inheriting a ContextVar in another task fails.
  No serialization/public constructor. It cannot be reused for another action.
- `_RouteRemovalRead` carries primitive exact canonical route contract plus
  current-new or legacy discriminator, route/household/turn/reservation/session,
  operation/admission/current revision where present, index revision and receipt
  absence. Construct source-fence capabilities only on the owner side. Live
  cursors/cancellation owners never cross to the worker as authority DTOs.
- `_BoundRevocationBatch` is the existing bridge's bounded claim state bound
  once to the native mutation original; only its worker facet is used in the
  callback. `_ClaimedRevocationBatch` is a private identity proof of that one
  claim, scoped to that original/transaction and exact complete target set,
  not a transferable return value available to arbitrary callers. Original
  handles remain only in owner/bridge transaction-binding plumbing, never in
  read snapshots.

State progression: reading -> read-exited -> fenced/drained -> original-bound
-> claimed -> original-exited -> acknowledged (or rejected/unknown). Same-task,
same-service/factory/bridge and invocation-active checks run after every await
that can deliver read/drain/entry results. Before fencing also check trusted
clock against grant issue/expiry and effective consent expiry. Any read rollback,
exit, result-delivery, owner or time failure prevents capability publication.
After drain repeat owner/fence checks; the mutation repeats all database checks.
The owner holds fencing through full mutation exit/ack. No new task may acquire
the capability by copying context; cancellation fallback must use only the
existing explicitly recognized cleanup owner machinery, not a newly minted task.

## 4. Exact ordering and original atomicity

1. Reject an already-active scope for the fresh outer path. Validate command
   shape and keyed binding; open one native read original, read real grant,
   target and predecessor under that original and perform all listed checks.
   Do not consume, append, claim routes or register after-commit effects.
2. Explicitly roll back the read original, complete its native exit, confirm
   the actual exit outcome and delivery, then issue owner preparation. A callback
   result or ordinary `async with` result alone is not known completed exit.
   Repeat same-owner/clock checks and reserve the invocation's same-bridge batch
   synchronously **before** installing the authorized subject/purpose fence or
   calling `_request`. `_request` immediately schedules cleanup, so park that
   cleanup's new route-mutation issuance behind the batch; do not wait for its
   whole task. Block new matching production, close matching unclaimed
   production, then await only bound originals through exit/ack outside any
   mutation writer transaction. Unknown originals remain pending.
3. Open `_scope.open()` once under the retained fence. Bind exact native
   original before any mutation. Re-read and compare grant, command, subject,
   authority and consent predecessor; repeat current clock checks. Capture
   complete exact removal targets after drain. If target issuance crosses an
   await, retain contract plus revisions and re-open/compare inside the writing
   callback of this same original. Empty selection still requires genuine
   preparation; it does not excuse an unresolved prior original/dangling index.
4. Claim the entire batch **before the first database write**, including the
   authentication consumed_at UPDATE. The claim is in-memory bridge ownership,
   not an early database commit. Only after claim execute the unchanged
   `_consume_current_grant` exactly-once check; then `_require_passkey` with the
   real returned auth. Compare the still-current predecessor, sign/build the
   replacement and perform `append_replacing_current` with exact old id.
5. Use the existing release kernel and proposed lifecycle removal core in that
   original: pre-proof intact relations; exact genuine finance/call release;
   exact consume-marker/source/index deletion; current-new single CAS r->r+1,
   closing and cleared route; legacy deletion has no current CAS or successor.
   Keep reservation/validation/admission/watermark and ordinary sent/settled
   retention. Route absence or malformed accounting is not blanket success.
6. Consent cascade retains search revocation outbox scheduling and both existing
   cascade/service audits in this original. Any claim, consume, receipt CAS,
   finance, route, projection, outbox or audit failure rolls back everything.
   Claim need not combine all SQL in one callback, but it precedes all callbacks
   that write and remains original-bound. No arbitrary intervening worker can
   borrow the batch.
7. The same outer owner commits, fully exits and acknowledges all targets as
   one batch. Transfer a cursor only after known commit + full exit; legacy ack
   resolves exact removal only. Unknown is pending, affirmative rollback leaves
   database/cursor state unchanged. Signal failure after known commit does not
   rewrite that outcome. Preserve the native lexical entry/exit recovery and
   primary-error handling already required by the preparation report.

## 5. Actual caller inventory and different owners

| Actual path | Present authority / required disposition |
| --- | --- |
| `consent.py:1166 -> _run:1169 -> consume:1177 -> consents.revoke` | Genuine fresh-grant outer path; specialize before `_run` enters. Container constructs this coordinator around the same authentication and consent services (`bootstrap/container.py`, `_build_task1_identity_services`). No higher production `.revoke_consent(...)` caller was found in the bounded source search; this exposed service remains the concrete outer owner. |
| `ConsentService.revoke:423` standalone | Accepts an AuthContext, opens its own mutation scope; no real grant reload today. For affected search revocation, delegate a new grant-taking entry to the genuine outer owner, or require an owner-issued preparation already enclosing this call. A copied auth cannot fence. |
| `ConsentService.revoke:427` active branch / `revoke_in_uow:505` | Require exact active UoW plus preparation bound to that same original before *any* associated write by its outer caller. Coordinator's own call is valid after preparation/claim/consume. An arbitrary caller that already consumed/wrote inside its UoW without preparation must abort/roll back; never drain there. |
| `local.py:619 consume()` | Authentic producer of an already-committed consumed AuthContext. It is not a consent-specific continuation owner and currently issues no lifecycle preparation. There is no source-backed right to reconstruct one from its DTO. Fresh same-original atomicity cannot be retrofitted after this committed consumption; affected search revocation must fail before its mutation and be retried through fresh-grant outer API. |
| Consent cascade / search handler (`consent.py:857`, `route_authorization.py:1900`) | Forward and verify exact preparation/receipt/subject/purpose/original. Currently search handler discards auth and replaced id; do not let a handler become the issuer or wait owner. |
| `IdentityMutationCoordinator.revoke_profile:1148 -> ProfileService.revoke:412 -> SubjectAuthorityRevocationCascade.apply_in_uow:502` | Separate `profile.revoke` command/grant owner, not `consent.revoke`. Prepare at coordinator before consumption; retain target version/generation and profile authority checks; claim before grant UPDATE and subject generation mutation. |
| `SqlProfileDataDestroyer.destroy_profile_data:2827 -> _destroy_with_subject_revocation_cascade:2877 -> cascade:2959` | Distinct profile-deletion owner with existing deletion job/backup/action authority. Entered cascade is too late; profile deletion's real outer service is `ProfileDeletionService.delete_or_resume` in `services/data_lifecycle/deletion.py:222`, which begins/resumes a job, revokes sessions and invokes data destruction. Requires separate stronger preparation, including resume path, before its first associated write. Ordinary consent/profile-revoke permits cannot authorize it. |
| `PrivacyRouteReceiptRepository.revoke_turn:420` | UUID-only repository owns its transaction, deletes privacy receipt keys first and calls shared search cleanup second. No production invocation found by `revoke_turn` search, only unit fixtures. No grant/consent-based owner exists in this API. Require a real authorized turn-lifecycle owner preparation or reject before opening/writing; choosing its product caller is still open. |

`ProfileService.revoke` checks real fresh passkey, action `profile.revoke`, keyed
parameters {subject_id, expected_version}, household and active target, rejects
OWNER replacement, then `_require_revoke_authority` (`profiles.py:490`): adult
self or current owner/guardian authority; child exact guardian plus current
owner guardian generation equal to target guardian_generation. Its expected
version/generation UPDATE is authoritative. Proposed `_PreparedSubjectRevocation`
retains that command/grant/profile/owner-generation read, is issued by the
profile-revoke outer task, and is forwarded through the cascade and provider
route handler (`subject_revocation.py:358`) before the same search invalidation.
It has **no consent predecessor requirement**. The cascade revokes sessions and
consents before reaching provider routes; claim must precede those too, not
just the provider handler. `through_generation` and household must be retained
even though the existing provider handler discards them. Existing full family
order and outbox event remain intact.

Proposed privacy signature is
`revoke_turn(turn_id: UUID, *, preparation: _PreparedTurnPrivacyRevocation)`.
This distinct private preparation must come from a real turn owner retaining
admitted-turn/cancellation identity and same runtime/factory/task; it cannot
be built by querying receipts from a UUID. Bind/claim before deleting the first
privacy receipt key and keep receipt/search/current/index effects together.
No production issuer has been established, so this report does not invent one,
reuse a consent grant, or authorize receipt destruction via ordinary close.

Authenticity of existing examples matters. Unit consent coordinator calls
(`tests/unit/identity/test_consent.py:345–355,431–440,757–766`) exercise the real
coordinator shape using identity fixtures. The standalone integration call at
`tests/integration/identity/test_subject_revocation_handlers.py:1483` constructs
an `AuthContext(grant_id=uuid4(), ...)` immediately above it. Child-memory
`test_child_memory_consent_revocation.py:797–805` does likewise and labels the
credential boundary a fixture. Owner-memory tests call `_runtime_auth`
(`test_owner_approval_views.py:1051`, locator compatibility `:292`, memory read
races `:373`). These are not demonstrated authentic preconsumed grant owners.
Unit privacy calls (`tests/unit/privacy/test_route_receipts.py:276,346,385,419`)
are direct UUID repository tests, not production cancellation authorization.
No authentic standalone preconsumed production consent call was found. This
is a bounded caller-search result, not proof no dynamic/reflected call exists.

## 6. Required rejection/race cases (not executed)

1. Missing/corrupt grant, wrong HMAC key/value, future/expired/already-consumed
   grant, stale/revoked subject generation; each recovery owner/version/generation
   mismatch; every binding and keyed command mismatch. All reject before fence
   installation and leave grant/consent/finance/routes/outbox/audit untouched.
   A valid recovery grant still cannot pass consent's source-passkey rule.
2. Wrong actor/household/profile class, adult-on-behalf WEB_SEARCH, stale guardian,
   no/granted-false/expired consent, predecessor id or policy/disclosure drift,
   wrong original receipt actor/guardian. Match existing policy and effective
   timestamp boundary; do not accidentally impose fresh-issued-at <=120 seconds.
3. Read rollback/exit cancellation, lost read result, task switch/copied context,
   foreign service/factory/bridge, copied capability, altered command, capability
   reuse and clock expiry after read exit: no cancellation or mutation authority.
4. After preflight but before claim, change grant consumption/generation,
   recovery owner/version, target guardian/profile version, consent predecessor
   or receipt fields; mutation rejects before writing. Explicitly assert the
   already-issued in-memory fence may have closed work under the unapproved
   observation-time rule; database rollback is not cancellation rollback.
5. Block an already-claimed producer until its native exit/ack: mutation original
   must not enter early. An unknown outcome stays pending. New matching work is
   fenced, unrelated subject/purpose/turn work remains independent. New route
   issuance cannot escape the scope fence between capture and write.
6. Genuine fresh grant coordinator success; standalone grant-taking delegation;
   owner-prepared entered call success; consumed/copied DTO standalone and
   unprepared entered call rejection before their associated mutation. Existing
   `consume()` precommitted grants cannot be accepted as unconsumed preflight.
7. Faults at grant consume, consent replacement, genuine release, marker/source/
   index delete, current CAS, each audit/outbox write and commit/exit/ack. One
   rollback restores *all* writes, including consumed_at and receipt replacement;
   lost committed delivery acknowledges only the actual native outcome.
8. Multi-route and legacy-only batches: exact coverage, all targets claimed
   before any write, no partial ack, current-new r+1 once, legacy no unrelated
   current/watermark changes. Consumed-unsent marker and sent/settled retention
   retain genuine accounting proof from the preparation report.
9. Real profile.revoke owner/adult-self/child-guardian paths plus target-owner
   rejection; proof/claim before subject generation and earlier cascade writes.
   Profile deletion/resume and restart need distinct integration gates. Privacy
   cannot gain authority by directly calling its repository with a turn UUID.

## 7. Decisions and proof limits

Root must adjudicate the narrow private interfaces and the exact source/contract
conflict in section 1 before implementation. Neither observation-time authority,
the reversible-barrier alternative, nor reduced target support is adopted here.
Compatibility for previously
precommitted consumed contexts is a real decision: accepting them would need
an explicit authentic continuation policy and cannot meet the fresh-grant
same-original consumption invariant retroactively. The minimal recommendation
is the fresh-grant entry and fail-before-mutation for unsupported affected
callers, not silently treating consumed validation as fresh validation.

Selecting a genuine privacy cancellation owner, and giving that owner receipt
revocation authority, is still a product/authority decision. Profile deletion
and restart remain distinct required work; this report does not certify their
preflight, backup/audit semantics or route evidence destruction. Changing
consent HMAC/currentness/guardian rules or allowing recovery authentication for
consent is not authorized by this interface refinement.

All claims here are from text inspection. No runtime behavior, concurrency
guarantee, successful transaction, test pass, complete dynamic caller inventory,
I2 resolution, Gate B acceptance or production readiness is asserted.
