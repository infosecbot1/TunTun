# Profile-search subject binding and restart linkage design

Sequencing override2026-09-24: ROOT explicitly reserved search0025 over actual
0024, then lockout0026 oversearch0025. See search-migration-sequencing-decision.md.
The older conditional0026search/0025lockout paragraph below is historical, not the
current reservation. Neither migration exists or has runtime authorization.

2026-09-24. SOURCE ONLY. User-approved direction: verified-profile binding before
profile-owned search state, target-only quiesce before deletion, and pending/
blocked on uncertainty. This supplies the missing technical binding design; it
does not authorize production/test edits or runtime, or declare the cleanup
proposal executable. ROOT owns the separate cleanup/cascade design and runtime.

Read in full: docs/superpowers/plans/2026-09-24-profile-search-cleanup-cascade.md
and .superpowers/sdd/profile-search-approved-direction-root-audit.md. Source
inspection used only rg/sed/wc. Only this artifact was written.

## Decision

Use one shared, private turn-subject issuer before personalization. It derives
a binding from the existing trusted IdentityContextPort and actual active
session, freezes the subject choice, and associates it with the exact context
object it helped produce. Controlled search consumes that issued object binding
before the existing handoff may issue a start permit. The start writer rechecks
the frozen verified subject and deletion fence; it never selects another subject.

Persist a small authenticated operation-subject sidecar in the same start
transaction as current projection and watermark. The sidecar supplies the
otherwise missing pre-route/restart linkage and survives while either the current
projection or retained route index needs it. Existing accepted deletion-job rows
are a durable deny fence for new start, not permission to quiesce or delete.

Do not put optional caller-supplied subject fields in SessionAdmission. It is
session-lifetime authority, not a new identity credential. No public UUID,
AuthContext, equality-comparable dataclass or absent SQL row creates binding
authority.

## Current-source evidence

Paths below are under apps/core/src/tuntun_core unless otherwise stated.

- services/personalized_turn_context.py:56–74 defines ProviderTurnContext with
  messages, reply mode and hashes only. Its prepare at 164–188 obtains an identity
  decision, selects persona, then constructs that object.
- workflows/nodes.py:145–158 runs that prepare at resolve_identity;
  :186–202 later invokes search.decide. The linear path is
  workflows/conversation.py:441–447. Both must carry the same issued binding.
- bootstrap/container.py:2101–2280 contains the actual production search authority
  adapter. prepare rereads IdentityContextPort at 2147; _subject_authority reads
  a persona and then exact-household SQL subject class/active/revocation/generation.
  Its current integer coercions must not become the new strict binding parser.
- services/search/workflow.py:936–952 calls handoff.begin and commits starting/
  deciding before _decide at 1236 asks that authority provider. Moving only this
  second identity read earlier still permits personalized context A with search
  binding B.
- services/sessions/manager.py:30–45 SessionAdmission has no identity field.
  services/search/operation_handoff.py:502–531 resolves real admission, enters
  the existing privacy operation and owns the bridge slot. Reuse this owner.
- services/search/status_writes.py:72–87 start permits already carry an opaque
  process epoch and owner nonce; :1018–1066 constructs the single-slot bridge.
  Neither their mutable caller inputs nor a second bridge are identity issuers.
- adapters/sqlcipher/search_status_repository.py:360–472 claims the actual start
  permit and writes starting/current plus household sequence in one writer.
  Current/index schema in migration 0023 has no subject/process binding.
- bootstrap/lifecycle.py:34–99 acquires an exclusive lifetime flock.
  require_held currently checks _held and fstat; the public constructor itself
  accepts a descriptor. A newly constructed equal-looking object is therefore
  not adequate evidence of actual acquisition.
- bootstrap/container.py:2633 acquires that lease before bridge construction at
  2675–2677. The bridge epoch comes from the privacy authority. Composition later
  attaches the actual workflow; there must be one shared issuer/bridge throughout.
- services/data_lifecycle/deletion.py:223–242 creates/resumes an open job before
  clearing session identity. adapters/sqlcipher/data_lifecycle.py:3103–3153
  writes operation='profile.delete', scope='profile:<canonical UUID>' in
  idempotency_receipts. This writer validates structure, not an independent
  accepted-action capability.
- The only concrete non-test require_current_for_turn implementation found is
  bootstrap/installed_live_cloud_production.py:_GuestOnlyIdentity (:506–510),
  composed for personalization at :873–881. It returns None deliberately.
  Existing production search accepts a trusted injected IdentityContextPort;
  this design does not invent or claim an installed verified recognition source.

## Authentic issuer and proposed interfaces

### Superseding first-slice implementation refinement, 2026-09-24

For the independently implementable current-process slice, the complete-code
plan `docs/superpowers/plans/2026-09-24-search-subject-binding-first.md` supersedes
the wrapper signatures below. Preserve existing `prepare()` and
`decide(ProviderTurnContext)` signatures. One actual bridge-owned private slot
binds the exact original context object, then transfers the immutable snapshot
to the genuine start permit. No public wrapper, capture registry, commitment
service, public bypass, migration or restart prerequisite is introduced.

The installed `_GuestOnlyIdentity` belongs to the separate live-voice composition,
not a current controlled-search caller. Leave its ordinary None→guest behavior
unchanged without adding a controlled-search exception for None. Controlled
search's trusted injected producer must issue a well-formed current
IdentityDecision; deliberately non-verified/no-subject decisions freeze guest.
Malformed/absent/expired decisions deny controlled-search capture. This replaces
the old proposed explicit installed-None issuer exception below.

The full follow-on persistence and quiescence sections remain separate design,
not conditions for implementing this first slice. In particular, a migration
cannot query live producer state: deployment must separately hold an offline
migration lease, and schema downgrade only checks durable evidence.

### Independently implementable first slice

ROOT can turn this binding portion into an implementation task now, without
waiting for the complete deletion/cascade design or its migration. Its finite
scope is the shared private capture and exact-original-context flow,
production authority adapter consuming the capture instead of rereading identity,
handoff start-permit binding, and exact subject/generation plus existing deletion
job denial in the original start writer. No persisted subject table or deletion
success path belongs to this first slice. Its acceptance is the seven unit tests
below plus real SQL tests for changed generation, pending deletion and unchanged
watermark on denied start. Existing guest and non-search context tests remain.

This is a real safety improvement with an independent test boundary: no search
status can be admitted for a persona/subject different from its actual producer,
or from an expired/forged capture. It does not yet authorize profile-search
cleanup or prove restart attribution. Persistence and target quiesce sections
below specify the follow-on contract without making them prerequisites for this
binding-only task. Runtime dispatch remains ROOT-owned under the session rules.

New neutral internal file:
services/search/subject_binding.py. It contains an opaque capture and immutable snapshot
types and immutable scalar observations, with no bootstrap/SQL imports.
Bootstrap owns the adapter using existing sessions, identity, profiles, exact
UoW factory, clock and configured commitment service. It shares the lifecycle
fence/lock with the existing bridge. This is one owner, not a parallel search
status registry.

Historical proposed wrapper signatures (superseded for the first slice by the
complete-code plan above; not current APIs or an additional implementation task):

~~~python
class SearchSubjectCapture:
    # Private mint, init=False, eq=False; copied/equal fields are not authority.
    ...

class BoundProviderTurnContext:
    # Private mint; holds exact ProviderTurnContext and exact capture references.
    ...

class TurnSubjectContextProducerPort(Protocol):
    async def capture(self, turn_id: UUID) -> SearchSubjectCapture: ...
    async def persona(self, capture: SearchSubjectCapture) -> PersonaProjection: ...
    def bind_context(
        self, capture: SearchSubjectCapture, context: ProviderTurnContext
    ) -> BoundProviderTurnContext: ...

class TurnSubjectContextConsumerPort(Protocol):
    def require_context(
        self, prepared: BoundProviderTurnContext, turn_id: UUID
    ) -> SearchSubjectCapture: ...

@dataclass(frozen=True, slots=True)
class SearchSubjectStartProjection:
    household_id: UUID
    turn_id: UUID
    context_session_id: UUID
    kind: Literal["verified", "guest"]
    subject_id: UUID | None
    subject_authority_generation: int | None
    profile_class: ProfileClass
    decision_expires_at: datetime | None

# New path on PersonalizedTurnContextProvider, with a required binding issuer
# only in the installed controlled-search composition:
async def prepare_bound(
    self, turn_id: UUID, transcript: TranscribedTurn
) -> BoundProviderTurnContext: ...

# ControlledSearchWorkflow and its port consume the exact issued wrapper:
async def decide(
    self, turn_id: UUID, prepared: BoundProviderTurnContext
) -> SearchBranchDecision: ...

# Existing production adapter consumes, rather than rereads, frozen identity:
async def prepare(
    self, *, turn_id: UUID, prepared: BoundProviderTurnContext
) -> SearchTurnAuthorityContext: ...

# Internal synchronous admission, on the existing handoff:
def begin(self, turn_id: UUID, capture: SearchSubjectCapture) -> _Record: ...

# Proposed worker facet, usable only after a real bound start permit claim:
def require_subject_start(
    self, ownership: SearchStatusStartPermit, transaction: UnitOfWorkProtocol
) -> SearchSubjectStartProjection: ...
~~~

The projection is data returned only after opaque ownership validation, not a
caller-authored permission. The repository performs SQL validation; the bridge
worker facet performs issuer/permit/original-transaction identity validation and
contains no SQL. The two producer/consumer facets above are distinct objects.
The context wrapper exposes a read-only .context returning the exact original
ProviderTurnContext; it does not expose a constructor or a rebinding setter.

Guest generation is NULL in capture/storage. For compatibility only, the existing
SearchTurnAuthorityContext/route input guest sentinel remains generation=1 under
kind=guest; it is never represented as a verified subject's generation.

The ellipses above denote design-level interface declarations, not an executable
implementation appendix. Concrete bodies, all typing imports and full tests
belong to the later reviewed implementation plan.

Capture facts: issuer/nonce/object identity, active turn ID, household ID, exact
context-session ID, identity disposition, verified subject UUID and authority
generation/class when present, observed time and decision expiry, actual process
authority, and one-shot admission state. These remain private in-memory facts.
The context bind records the actual ProviderTurnContext object reference and its
message/prompt hashes for consistency. Identity comparison is mandatory; matching
hashes are not a substitute. Construction/copy/dataclasses.replace/new wrapper
with the same fields fails unless it is the exact issued object in that issuer's
live entry.

The capture/context-building facet is private to the actual composed
PersonalizedTurnContextProvider. The workflow gets only the context-verification
facet, never a public bind_context capability. One capture binds one produced
context once; reject a second bind even for equal fields. This prevents a caller
from attaching an arbitrary context to a legitimately captured identity. The
producer compares PersonaProjection.role with the frozen SQL profile class before
minting the wrapper. Unit composition uses a separate isolated issuer and keys.

At capture the adapter:

1. Holds SessionManager.active_context_lease(turn_id), calls the existing trusted
   identity.require_current_for_turn(turn_id), and observes current time.
2. For VERIFIED: requires exact IdentityDecision, nonnil exact UUID, unexpired
   decision; rereads exact household subject with active=1, revoked_at NULL,
   exact positive integer generation and admitted non-guest class. No str/int
   coercion. Checks the target's pending-deletion deny fence.
3. Registers the immutable capture with the same lifecycle owner before awaiting
   profile projection/personalization. Registration checks the target fence under
   the bridge's owner lock; a deletion that already fenced the target wins.
4. Loads only that frozen subject's persona under the existing profile projection
   contract; never rereads identity to choose a different subject. Constructs
   ProviderTurnContext, then binds that exact object to the capture.

A capture being prepared is visible to the same target quiesce owner even before
a status slot exists. Unknown identity reads in progress cannot publish: their
later registration checks the fence. Quiesce need not attribute an unknown task
to a target or pause unrelated work. Once a target is known, preparation/body/
entry-in-progress handles stay owned through quiescence or failure.

Both graph paths retain the private BoundProviderTurnContext in existing
ephemeral turn state, pass it to controlled search, and pass only its .context
to ordinary provider APIs. Clear the wrapper with existing turn/session cleanup.
Identity metadata never enters prompt messages, request bodies, logs or public
SearchStatus. Ordinary non-search PersonalizedTurnContextProvider.prepare and
ProviderTurnContext keep their current contract. A controlled-search composition
requires prepare_bound and the exact shared issuer; no optional missing capture
fallback is allowed there.

## Guest, verified and unresolved semantics

| Classification | Admission behavior | Durable sidecar |
| --- | --- | --- |
| verified | Freeze current exact subject/generation; recheck on start and later subject-owned effects | kind='verified', nonnull subject/generation |
| deliberate guest | Freeze existing guest-mode decision before any persona selection; use guest projection only | kind='guest', subject/generation NULL |
| legacy/unresolved | No newly issued capture; never infer guest from missing linkage | no positive backfill; reader returns unresolved or authenticated legacy-route evidence |

For a trusted IdentityContextPort returning a well-formed nonverified decision,
existing guest behavior may be represented as deliberate guest, with no subject.
An expired/malformed VERIFIED decision is not a new verified capture. If expiry
happens after a verified capture has been issued, reject admission; never downgrade
it to guest. A thrown identity read, malformed object, or arbitrary None is
unresolved and does not authorize search ownership.

The actual _GuestOnlyIdentity None result remains accepted by ordinary live-voice
personalization, which is not currently a composed controlled-search caller.
Do not register a new controlled-search exception for that producer and do not
add a public allow_none/verified boolean. The controlled-search generic port
cannot obtain guest authority by returning None. Ordinary non-search fallback
behavior is unchanged; no installed recognition source is added.

Once admitted, guest remains guest even if a later turn observation identifies a
speaker. Verified A never becomes verified B or guest mid-operation. Route,
reasoning material, subject-authority generation and frozen context must match
the original binding. A new identity requires a new properly admitted turn; no
rebind method is added.

## Ordering and race fence

The exact order is capture → frozen-persona context → validate issued wrapper →
derive search policy/consent material from that capture → handoff.begin(capture)
→ original start writer → deciding/route/provider work.

Authority preparation can fail before any search status exists. That result may
use the existing no-egress branch semantics; it must not create a status terminal
event or synthetic decision audit merely to preserve the old call order.
Privacy/consent/provider preflights remain required and may be rechecked without
changing the identity. _decide consumes the prepared authority rather than
calling identity again.

In start_in_uow, after the genuine permit claim and before sequence allocation,
the bound worker obtains the capture from the permit's issuer. In this original
serialized writer it requires:

- Exact household/turn/context session equality with actual SessionAdmission.
- Live in-memory target fence and exact issued process authority.
- For verified captures: still-unexpired captured decision at post-writer time,
  exact active subject household/class/generation, and no profile-delete deny row.
- Any row for operation='profile.delete' and canonical target scope denies new
  verified start, regardless of expires_at. Missing/malformed state is not an
  expiry loophole; complete also denies, while canonical inactive subject checks
  independently remain mandatory. That row provides denial only, never a
  quiesce/delete capability.
- In the durable-linkage follow-on, persist subject binding, current projection
  and watermark in the same commit. The first slice writes no sidecar and claims
  no restart attribution; its denial leaves current and watermark unchanged.

Preserve the existing accepted external-action path: its consumed/revalidated
grant and sent claim precede the real LifecycleExternalActionProvider dispatch.
ROOT's cleanup design owns the opaque accepted deletion capability. A copied
AuthContext or open job must never issue the in-memory target fence. The valid
call first obtains/resumes the durable open job, then installs the target fence
before clearing session identity, and drains outside the SQL writer.

Two serialized race outcomes:

1. Start writer commits first: job insertion waits, then commits; target quiesce
   finds and retains that exact issued/claimed/entry-in-progress operation and
   drains it before destructive capture.
2. Deletion job commits first: the start writer sees the deny row and rolls back
   binding/current/watermark together. Its late callback cannot bypass the
   in-memory fence or claim a revoked permit.

If capture is issued before the job but start has not entered, the same two
checks deny later start. If destroy rolls back, keep the target fence and open
job; no old permit resumes. On restart, the open job still denies start even
without rebuilding a live slot. No wait occurs while holding the deletion writer.
Job TTL does not reopen search. No generic expiry/pruning source for these open
jobs was found; any future pruning must preserve this deny-fence contract.

## Minimal durable linkage

One new table, search_operation_subject_bindings, avoids rebuilding current/index
or adding duplicate subject fields to two projections. Exact proposed columns:

| Column | Shape |
| --- | --- |
| operation_id | nonnil BLOB(16) primary key |
| household_id | nonnil BLOB(16), FK search_status_household.household_id RESTRICT |
| admission_sequence | exact positive signed-64-bit INTEGER |
| turn_id | nonnil BLOB(16) |
| binding_kind | exact TEXT enum verified/guest |
| subject_id | NULL or canonical nonnil UUID TEXT, FK subjects.id RESTRICT |
| subject_authority_generation | NULL or positive signed-64-bit INTEGER |
| profile_class | exact owner/adult/k2/n1/guest TEXT |
| process_epoch | nonnil BLOB(16), actual held-process issuer epoch |
| admitted_at | exact UTC TEXT length/byte-length 27, strict parser |
| integrity_key_id | bounded configured key ID TEXT |
| integrity_hmac | exact BLOB(32) |

UNIQUE(household_id, admission_sequence). Index
(household_id, subject_id, operation_id). SQL null groups require verified with
subject and generation nonnull and non-guest class, or guest with both NULL and
class guest. Explicit IS NOT NULL guards prevent SQLite UNKNOWN acceptance.
Canonical UUID TEXT bridges the existing subjects schema; do not FK a BLOB
subject to its TEXT UUID. INTEGER affinity claims remain stored-type only.

HMAC covers every field except its own digest, with a new private purpose
search.operation-subject-binding.v1 and configured existing commitment keys.
Unknown key, extra/missing fields, invalid timestamps, wrong SQL projection,
duplicate key, changed identity/generation/epoch/MAC deny. A simple digest is not
authentication. No producer decision payload, biometric evidence, AuthContext,
raw proof, persona, transcript or session ID is persisted. In particular do not
undo the existing terminal context_session_id erasure by retaining it here.

The binding is assigned once; prohibit UPDATE. DELETE is available only through
exact private lifecycle/current/index removal paths, never a public repository
method or automatic cascading FK. It must remain while a current projection or
admission-sequence retained index references the operation. Remove it when the
last such owning projection is validly removed, in the same transaction; no new
permanent subject-link history is introduced. Ordinary unowned-route removal
also needs this consistency adjustment without weakening its coverage preflight.

The start writer records the same process epoch as its opaque permit, after
validating its issued process authority. verify_started_in_uow and every current/
admission-index read join and authenticate the binding against operation key,
household, turn, sequence and source subject/generation. A guest binding cannot
attach a subject-owned route. Do not use live subject/expiry checks for historical
proof where existing completed-history semantics apply; original binding and
actual source equality remain required.

Upgrade creates the empty sidecar only. It neither marks coverage complete nor
fills old rows with guest/current epoch. Missing linkage on an old pre-route
projection is unresolved. A legacy_issue_time index with authenticated route
subject may supply bounded legacy-route selection evidence for deletion, but
that is not a backfilled admission record. It cannot establish an original
process epoch or persona snapshot. An admission-sequence current/index without
its authenticated sidecar cannot use this exception.

Unknown legacy pre-route ownership cannot be asserted unrelated to the deleting
profile. Preserve it and leave that deletion pending; do not delete a household
projection, assign it to target, synthesize a terminal phase, or pause every
profile. Authentic unrelated/guest current projections and retained indexes stay
byte-for-byte unchanged. A missing binding is never accepted as guest or as
positive evidence of either legacy or newly written operation ownership.

Choose no baseline table and no missing-binding current/admission-index legacy
fallback: missing binding always yields unresolved for those projections.
Legacy_issue_time route indexes have no operation key by their established schema
and can still use authenticated route selection. The migration remains exactly
one new table; it never distinguishes missing new linkage from legacy linkage by
guessing. A later legacy admission-projection importer is a separate proposal.

## Genuine process lease and restart

New bootstrap-side _SearchProcessAuthority holds the exact acquired
CoreProcessLease, exact UoW factory/qualified database target, and bridge epoch.
Only the successful CoreProcessLease.acquire path registers acquired identity;
direct construction, copy, stale descriptor or an object with equal fields must
not register. Add an issuance check to the existing class/adapter; do not treat
type(CoreProcessLease) plus require_held alone as acquisition proof.

Validate held descriptor and original owner-only lockfile identity, and its
relationship to the configured SQLCipher state root. Keep this real lease held
through startup, traffic, original mutation terminalization, lifecycle cleanup
and shutdown. The neutral search service consumes an opaque process facet; no
fcntl/bootstrap/native connection import belongs in its records module.

Before production readiness, bind the actual existing bridge to that acquired
authority once. Bootstrap must not replace its bridge while permitting old
operations to remain live, nor use a new UUID to bypass a retained original.
The same private authority is passed to startup deletion reconciliation.

A restart removal permit requires all of:

1. The exact newly acquired/registered CoreProcessLease remains held for this
   target/factory. The previous process therefore cannot still hold that same
   exclusive lock. Known unresolved in-process originals remain retained; acquiring
   a second logical bridge is not a restart.
2. The persisted sidecar authenticates the exact target operation/key/subject and
   its recorded epoch differs from the current issued bridge epoch.
3. Original startup/readiness barriers remain closed until the exact capture is
   reconciled. No live slot or entry-in-progress owner in this process references
   that key. Absence is a necessary check, never the authority itself.
4. Current/index/source graph is re-captured in the real removal writer, with
   exact key/revision and preserved watermark. Pending provider accounting still
   needs its existing authentic finalizer; process death does not prove unsent or
   invent settled outcomes.
5. Completion is acknowledged only after known commit and complete original
   native exit; unresolved keeps target/job pending.

Equal epochs with no live owner do not prove staleness: fail closed. The
configurable privacy_process_epoch test seam must not allow production recovery
to claim freshness merely by replacing UUIDs. A successfully acquired lease,
different authenticated persisted epoch, exact factory/target and no conflicting
current owner are required together. There is no whole-database rollback detector
claim; installed continuity/restore fencing remains independently necessary.

## Files and migration coordination

- New services/search/subject_binding.py: neutral opaque identity/context values
  and ports, no SQL/bootstrap imports.
- services/personalized_turn_context.py and workflows/{nodes,conversation}.py:
  shared capture before persona and exact wrapper flow; non-search prepare intact.
- bootstrap/container.py: factor _ProductionSearchTurnAuthorityProvider identity
  resolution into shared issuer; compose one bridge/lifecycle owner and adapter.
- services/search/{workflow,operation_handoff,status_writes}.py: consume opaque
  binding before start, retain it across body/route/reasoning and target fences.
- adapters/sqlcipher/search_status_repository.py: atomic authenticated sidecar
  insert/read/delete plus subject/deletion recheck in original start writer.
- bootstrap/lifecycle.py: genuine acquired process-lease identity facet and exact
  lifetime enforcement; no new acquire/release performed during this design.
- Profile deletion/route cleanup integration belongs to ROOT's companion design;
  it must include binding absence in postconditions and backup replay.
- Reserve 0026_search_operation_subject_binding with down_revision
  0025_owner_lockout_transaction if ROOT lands the already-planned owner migration
  first. Neither exists yet; the migration owner freezes one linear sequence and
  updates package/Makefile/head assertions before dispatch. Do not produce another
  0025 or edit historical 0023. A different merge order requires explicit revision
  renumbering by that owner, not a branch-head merge workaround.
- Downgrade refuses any subject-binding row. Separately, the deployment contract
  requires an offline migration lease with all producers stopped; a schema
  migration cannot query or prove absence of a live in-memory producer. An empty
  safe schema downgrade cannot erase authenticated linkage or reopen work.
  Preserve old status/route/accounting/audit/household bytes and coverage state.

## Focused proposed acceptance names

New tests may live in tests/unit/search/test_subject_binding.py:

- test_capture_uses_exact_active_turn_session_and_trusted_identity
- test_context_persona_a_cannot_be_admitted_as_subject_b
- test_copied_or_replaced_provider_context_cannot_reuse_issued_binding
- test_expired_verified_capture_denies_without_guest_downgrade
- test_deliberate_guest_capture_never_rebinds_to_later_verified_subject
- test_missing_or_malformed_identity_is_not_implicit_guest_authority
- test_guest_only_composition_is_explicit_and_non_search_prepare_unchanged

First-slice SQL acceptance in
tests/integration/search/test_search_status_bridge_transactions.py:

- test_start_rechecks_captured_subject_generation_without_rebinding
- test_pending_profile_delete_wins_start_writer_and_leaves_no_projection
- test_denied_subject_start_preserves_current_and_household_watermark

Follow-on durable-linkage/quiesce acceptance in that same module:

- test_start_atomically_commits_subject_binding_current_and_watermark
- test_start_wins_delete_job_then_exact_target_quiesce_drains_original
- test_target_fence_covers_capture_and_start_entry_before_transaction_binding
- test_route_and_reasoning_reject_subject_or_generation_drift_from_capture
- test_start_rollback_removes_binding_without_advancing_household_sequence

In tests/integration/data_lifecycle/test_profile_search_transaction.py:

- test_restart_target_removal_requires_acquired_held_lease_and_authenticated_binding
- test_equal_epoch_or_forged_process_lease_cannot_issue_restart_removal
- test_legacy_preroute_missing_binding_leaves_deletion_pending
- test_unrelated_and_deliberate_guest_bindings_survive_target_deletion
- test_profile_cleanup_removes_binding_with_current_or_last_retained_index
- test_unresolved_original_never_replaced_by_new_process_uuid

Migration coverage must prove empty-only bootstrap, subject TEXT/BLOB type
alignment, null groups, tampered/missing binding denial, immutable binding,
unsafe downgrade refusal, and single packaged head. Full test bodies and exact
bounded commands are required in the later implementation plan; none is run here.

## Authority limits and remaining work

These are minor implementation choices inside the newly approved direction:
shared capture location, opaque wrapper, strict projections, sidecar schema,
same-writer deny fence, target registration ordering, and exact held-process
adapter. They do not need the user to repeat the same approval.

Remaining engineering dependencies: ROOT's accepted deletion capability and
quiesce/cleanup/cascade interfaces; complete implementation code/tests; independent
review; and exact runtime authorization. The verified IdentityContextPort remains
a trusted composition dependency, not a verified installed producer discovered
here. The existing guest-only installed composition stays guest-only.

Genuine scope expansions would be automatic attribution/removal of unresolved
legacy pre-route rows, household-wide interruption, bypassing provider/accounting
uncertainty, inventing terminal audit outcomes, or implementing a new installed
face/voice identity producer. None is selected. Missing legacy attribution leaves
the specific deletion pending under the existing approval.
