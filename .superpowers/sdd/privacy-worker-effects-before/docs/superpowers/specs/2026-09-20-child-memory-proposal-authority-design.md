# Child memory proposal authority capture

2026-09-20. Bounded implementation increment within the accepted Phase 1
child-memory design. The user permits small implementation/design choices without
another approval. This does not change consent, audience, retention, or passkey policy.

## Outcome and alternatives

Capture the exact child consent and guardian authority in the existing production
proposal-staging transaction. Authenticate the frozen full draft, context, and
snapshot with purpose-separated HMAC. Retrying an old proposal must never attach
today's guardian or consent to yesterday's claim.

A column-only retrofit would overwrite historical meaning and does not preserve
proposal/version identity. Implementing the whole approval/browser/export stack
in one task would couple several independent verification boundaries. The chosen
increment is a proposal-authority side table plus its actual production consumer;
record-authority storage is added with the subsequent action-backed record writer,
not as unused scaffolding here.

This increment is complete only as **pending proposal capture**. It does not
deliver child approval, recall/export enforcement, owner approval discovery,
reapproval, or the whole memory feature. These remain required follow-on work.
The first guest PTT home playtest is independent of this increment.

## Existing authorities

The Phase 1 anchor design sections 3 and 10.2 require exact current
`child_durable_memory_v1` consent, current primary guardian, exact derived-claim
approval, and no silent transfer after guardian reassignment or consent replacement.
The identity-memory execution plan also requires pending authority to bind the
subject's current authority generation. No new policy is introduced.

The real caller is `AssistantProposalStager.stage`, which verifies the actual
provider receipt/turn, creates a current-profile mapper, and calls
`LocalMemoryProposalService.stage_in_uow` in one SQLCipher UoW. Keep that path.
The existing source receipt references are not themselves a new attestation that
an arbitrary caller-supplied draft was derived from a provider response. The HMAC
in this increment authenticates captured persistence, not approval or provenance.

## Scope and data

Add forward revision `0019_child_memory_proposal_auth` after
`0018_owner_backup_page_index`. Add only
`memory_proposal_child_authorities`, with immutable proposal/version identity:

- proposal ID and proposal version, composite primary key;
- household, child subject, child profile class, child authority generation;
- current guardian ID and guardian relation generation;
- exact child durable-memory consent receipt ID;
- operation, audience, optional target memory ID/version;
- capture time and a complete bounded `Commitment`.

The captured child class is authenticated historical data. Current revalidation
requires K2/N1 membership and the same child authority generation, not a new
K2-to-N1 reapproval policy.

All fields needed by the HMAC are server-loaded or from the exact frozen draft.
The full draft and `ProposalContext` are authenticated without duplicating the
memory body in the authority table. Canonicalize with the existing canonical
contract encoding. Reuse `PrivateCommitmentService(keys.action_parameters)` with
purpose `memory.child.proposal.authority.v1`; introduce no key slot or dependency.
The strict frozen internal type is not a browser/provider wire DTO.

Constrain positive generations/versions, K2/N1 profile classes, non-null child
authority, valid JSON commitment, allowed child audiences, target/version pairing,
UUID/time storage shape, and actual proposal foreign-key ownership. No current
receipt/guardian backfill for old rows. Existing adult proposals have no side row.
No record-authority table or append-only deletion policy is introduced here.
Do not prohibit future authorized privacy deletion of proposal metadata.

## Staging transaction

For adult owner/adult profiles, preserve the current exact draft/context,
idempotency, expiry, and result behavior.

For K2/N1:

1. Require active same-household child. Load the current same-household active
   owner/adult guardian; missing, revoked, child-class, or cross-household guardian
   denies before insertion.
2. Require configured child consent and commitment authorities. Never accept a
   caller-provided consent ID, guardian snapshot, or allow-child boolean.
3. For create/replace, require non-working content and audience
   `guardian_child` or `household_all`. Staging household_all is not child-safe
   approval. For replacement, require the exact existing child target/version
   using metadata only. Child-origin delete staging is denied in this increment;
   its separate guardian deletion ceremony is not implemented by pending capture.
4. Call `ConsentService.require_current_in_uow` using the same UoW and current
   clock value. Require exact typed receipt, purpose, household, child, guardian,
   guardian generation, granted/time validity. The service performs receipt HMAC
   verification; no mocked or independently fabricated production receipt path.
5. Freeze the full draft/context and the current authority snapshot. Persist the
   proposal and side row atomically without a nested UoW or commit.
6. On idempotent retry, require exact stored draft/context, authenticated original
   snapshot, and exact equality with current child/guardian/receipt authority.
   Do not update the snapshot, capture timestamp, or commitment. Missing legacy
   side rows, changed receipt/generation, malformed commitment, or modified draft
   deny. A new proposal/idempotency key may capture newly current authority.
7. Preserve the existing proposal expiry duration; do not reinterpret the mapper's
   15-minute expiry as the separate planned 30-day pending retention schedule.
   An already-expired new draft must not leave a proposal or side row.

Use immutable data-only values across `run_sync`. No SQLAlchemy row, cursor,
closure, lazy object, or connected repository may escape the worker.

## Prevent an incomplete approval path

Until the next action-backed writer exists, the legacy direct
`LocalMemoryProposalService.decide` denies K2/N1. Public
`SqlMemoryRepository.create/replace/delete` also denies child targets; a
hand-built `ApprovedMemory` or `AuthContext` is not child approval.
Check the actual stored target subject for replacement/deletion, not only a
caller-selected replacement subject. Adult behavior remains unchanged.

This is an interim boundary, not the completed product. The next writer must use
the real consumed guardian passkey in the existing atomic action coordinator,
write record plus immutable version evidence together, and then enable authorized
child reads/reapproval through the accepted shared metadata-first policy. Do not
add a placeholder allow-child parameter or expose this pending snapshot as proof
of final approval.

## Compatibility and verification

Preserve all prior async, expiry, owner-read, and guest PTT edits. Capture and audit
the 206-path dirty baseline. No Git writes, dependencies, installs, live listeners,
installed databases/credentials, provider, SSH, robot, recording, or VPN actions.

Use real disposable SQLCipher and the real production identity/action-memory
composition for positive capture tests. Verify the actual provider receipt ->
current mapper -> AssistantProposalStager -> proposal/authority commit path.
Use real HMAC-valid consent receipts; any test fixture seeding legacy child records
must be explicitly named as fixture SQL, not a successful public approval path.

Cover both child classes, adult compatibility, invalid audiences/working/delete,
missing/expired/revoked/corrupt consent, inactive/wrong guardian, generation drift,
retry preservation, changed draft, exact replacement target/version, atomic
rollback and worker-boundary safety. Assert no memory record or approval grant is
created by staging. Negative direct writer/decision tests must leave data unchanged.

Advance package migration inventory, Makefile isolated-smoke assertions and
latest-head fixtures only where they assert the current head. Preserve historical
migration transition tests. Verify migration from 0018 with existing adult/legacy
child data leaves that data unchanged and creates no invented authority rows.
The downgrade must refuse to erase populated authority evidence; an empty table
may be removed for a disposable migration test.

## Follow-on boundary

The parallel persistence/prepared/projection design artifacts map the next work:
real action-backed approval/provider, full exact structured confirmation (the
existing 256-character summary cannot show a 2,000-character claim), opaque
approval discovery, explicit new-claim reapproval, versioned record evidence,
metadata-first recall/export, and exact consent-revocation cancellation. Internal
handle encoding and constructor wiring are implementation choices, not automatic
major product decisions. Any actual new disclosure/retention policy must still
be brought to the user.
