# Real guardian-approved child memory path

## Outcome and authority

Build the real in-process path from a production-staged child claim, through exact
prepared guardian review and actual WebAuthn grant issuance, to one atomic approved
record/history/action transaction. Make existing recall/profile-export/single-export
paths enforce that exact record authority before body access. This is unfinished
accepted Phase1 implementation, not a new privacy policy. Full project, browser
discovery/UI, new-claim reapproval and separate delete ceremonies remain requirements
outside this increment; none is replaced by a permanent opaque/empty fallback.

Existing pending capture0019 and exact consent cancellation are accepted. Preserve
them. Current217dirty-path baseline/HEAD/index are captured under
child-memory-approved-path. No Git writes, install/download, live listener/browser/
service/SSH/VPN/robot/provider/recording/installed DB/Keychain/credentials allowed.
Private synthetic SQLCipher, in-process tests and ephemeral test authenticators are
allowed. All edits via apply_patch except generators/formatters. Small internal
interfaces are delegated by the user; no routine design approval pause.

The architecture reuses existing stager, proposal provenance, MutationCoordinator,
ActionMutationCoordinator, LocalAuthenticationService and SQL worker. Do not add a
second approval engine or consume a grant twice. Do not widen the provider mapper:
it currently emits child preference creates. The internal writer must support the
six existing durable content kinds and create/replace so this is not a dead-end
preference-only storage design. Working/delete remain denied in this child path.

## Accepted-policy interpretation

Anchor3.2 and10.2 require current child authority for EVERY durable child kind and
owner-only policy bodies. Apply both conditions conjunctively for child policy:
owner status does not exempt the current child/guardian/receipt checks. The older
plan example returning owner policy before child checks does not override these
explicit normative requirements. No new disclosure is introduced. Current owner
checks must use actual owner authority, not merely an old profile-class string.
Procedural/relational/policy writes also retain their existing owner-approval rule;
one owner who is current guardian can satisfy both, unrelated owner/guardian cannot.
Current eligible K2/N1 membership plus captured child generation is required; do not
invent K2-to-N1 equality policy or a guardian-account-generation snapshot.

## Task1: Atomic action-backed writer and record authority

Add ChildMemoryDecisionEvidence as a closed registered contract, and optional
MemoryActionDraft.child_decision_evidence=None for legacy adult compatibility.
Fields: subject_authority_generation>=1, guardian_id UUID, guardian_generation>=1,
child_consent_receipt_id UUID, proposal_authority_commitment Commitment,
original_kind closed six-durable-kind literal (required), result_memory_id UUID|null,
target_valid_until UTCdatetime|null. It is permitted only
on approve/edit_approve/reject. Reject has no result ID; approval requires result ID
(new ID for create; exact target ID for replace). Runtime loads actual subject and
requires evidence for any child; evidence is not an authority capability. Strict
revalidation rejects constructed/extra/wrong-operation payloads.

Final-review clarification: original_kind is server-loaded from the authenticated
resolved original claim, bound by canonical decision parameters and the existing
encrypted/authenticated action. Parameter construction requires exact original
claim-kind equality. After validating the actual consumed grant and stored action,
the writer compares stored kind with authenticated original_kind before body access
and applies actual-owner policy access for every decision. This avoids trusting
unsigned kind metadata. Full post-body claim/parameter integrity checks remain.
No inference fallback for incomplete old child drafts; adult evidence None unchanged.

Add one canonical child_memory_decision_parameters(*, draft:MemoryActionDraft,
memory_proposal:MemoryProposalDraft, final_content:MemoryContent|None)->dict[str,object]
shared by future mapper and writer. Include full exact canonical memory proposal,
full child evidence, action_name/decision, exact edited and final content, audience,
sensitivity, operation, target/version and proposal/version; explicit nulls and
ordered source receipts remain bound. ActionBinding separately binds distinct action
proposal ID, guardian actor, household/admin session/turn/idempotency/policy. Never
reuse the assistant claim commitment as guardian decision parameter authorization.

Identifiers are distinct: binding.proposal_id=draft.proposal_id=new ACTION ID;
draft.proposal_id_ref=resource_id=MEMORY proposal ID; binding.subject_id=current
guardian; draft.subject_id=child. Action ProposalContext subject/actor both guardian;
original memory context both child. Never rewrite AuthContext to collapse these.

Extend child_authority.py using existing PrivateCommitmentService(keys.action_parameters).
Keep accepted proposal purpose memory.child.proposal.authority.v1 unchanged. Add
unsigned/signed ChildMemoryRecordAuthority types and methods commit_final_claim,
require_final_claim, commit_record, require_record. Use purpose-separated
memory.child.final.claim.v1 and memory.child.record.authority.v1 with existing
canonical_mapping_bytes/HMAC, exact algorithm/key and constant-time comparison.
Final-claim payload binds complete finally approved content plus exact record ID,
version, household/child, kind/audience/sensitivity, source receipt IDs and validity.
Record-authority payload binds every metadata field plus proposal commitment and
final-claim commitment. No body text in audit, locator, or authority metadata.

Record fields: memory_id/version; household_id/subject_id; captured child class and
subject_authority_generation; guardian_id/generation; child_consent_receipt_id;
kind/audience/sensitivity; proposal_id/version and exact proposal commitment;
action_proposal_id; approval_grant_id; child_safe_audience_approval_grant_id nullable;
decision_kind approve|edit_approve; decision_policy_version; approved_at; valid_until;
source_receipt_ids tuple; final_claim_commitment; authority commitment. household_all
requires child_safe grant equal to the exact approval grant; guardian_child requires
null child_safe grant. Reject working/private/adults audience and inconsistent IDs.

Migration0020_child_memory_record_auth follows0019_child_memory_proposal_auth and
creates memory_record_child_authorities only. PK(memory_id,memory_version); FK to
memory_records.memory_id ONLY (not current version, so replacements preserve history),
exact proposal capture FK, household/subject/guardian/consent/action/grant references.
Bounded canonical commitment/source JSON and UUID/time/integer/enum/operation checks.
No historical backfill. UPDATE is prohibited to preserve version evidence. Do NOT
add permanent no-delete retention or cascading deletion. Downgrade with populated
evidence refuses erasure, matching0019. Update packaging/current-head fixtures while
preserving historical feature-revision tests and all prior rows byte-for-byte.

Add a focused SqlChildMemoryDecisionService in adapters/sqlcipher/child_memory_decisions.py
to keep new transaction logic out of the already large local_memory.py. Consume
existing current-consent verifier, MemoryChildAuthorityCommitments, real
LocalAuthenticationService, ActionParameterBindingVerifier, clock and audit dependencies.
Public internal method:

    async decide_in_uow(uow, command:DecideMemoryProposal, auth:AuthContext,
                        *, action:ValidatedActionProposal)->MemoryProposal

LocalMemoryProposalService.decide_in_uow delegates child decisions to it; existing
standalone decide remains adult-only and retains its behavior. Register a real
MemoryLocalActionProvider for exactly memory.approve/edit_approve/reject in the same
ActionMemoryRuntime provider registry before sealing. Provider returns a validated
receipt, owns no UoW/commit/second consume, and calls the real service. Do not claim
memory.propose/delete/export providers from this action-name set.

In the consuming coordinator UoW, revalidate actual consumed grant via
require_consumed_context_in_uow and exact supplied context equality. Require fresh
PASSKEY_VERIFIED/source=passkey, nonfuture age<=120s, real current guardian, child
active same household and captured child/guardian generations, exact original
receipt current through real ConsentService, full persisted proposal HMAC and
pending/unexpired/exact version. A newer receipt never rebinds old evidence. Current
adult status cannot bypass historically child-captured authority. Check distinct
action/memory IDs, exact typed evidence, parameter HMAC and current target metadata.

Approve/edit uses prepared result ID and exact final typed content; insert/replace
record and new authority row, proposal terminal status and minimized decision audit
inside this UoW. Coordinator owns grant consumption/action receipt/status/audit.
For replace preserve stored valid_until exactly (finite/past/null), require it equals
bound target_valid_until and exact target version; no stale body is read/copied.
Episodic CREATE gets existing180-day default using one approval timestamp; other
existing lifecycle behavior is preserved. Reject creates no record/history. Any
failed check/CAS/insert/audit rolls back ALL writes and grant consumption. Lower-level
child-write helper cannot accept a bare ApprovedMemory or signed DTO as permission:
require same-UoW database-backed decision/action/consumed-grant proof. Keep public
child repository create/replace/delete and legacy decide closed.

Per-proposal assurance must be real, not response decoration. Typed child decision
evidence raises the ActionValidator floor to PASSKEY_VERIFIED; adults with None
retain packaged PIN rule. Keep encrypted/persisted/reload comparisons. Implement the
monotonic proposal floor in ActionPolicyRequestFactory/PolicyRequest/PolicyEngine
and ActionExecutor (including external completion consistency) as specified by
child-memory-passkey-assurance-seam.md. Recovery never substitutes for passkey.
No global YAML elevation or async profile lookup inside pure validator.

Task1 tests use real private SQL, actual action provenance/staging, real grant
consumption/coordinator/provider and real consent capture. A credential-boundary
seeded grant may isolate core tests, but is explicitly NOT WebAuthn proof; Task3
must supply the actual ceremony. Test six durable kinds, create/replace/edit/reject,
owner-only kinds, exact IDs/evidence, PIN/recovery/child/other adult denial, target
collision/CAS, consent/guardian/generation/expiry changes, HMAC/key/substitution,
history preservation, episodic and replacement retention and post-consumption
rollback. Generated contracts/fixtures and affected integration expectations must
be updated with normal local generators, not handwritten generated patches.

## Task2: Shared metadata-first recall and export

Implement the precise public in-UoW metadata/authorization/body methods from
child-memory-projection-implementation-design.md, with this spec overriding stale
names/authority/schema/policy choices. Use a focused memory_projection.py for new
internal immutable types/helpers; LocalMemoryQueryService remains public boundary.
No internal BaseModel escapes the SQL worker: return safe immutable scalar/JSON
snapshots and reconstruct strict models after handoff; do not widen repository
facade allowlists. Metadata authorization is not a bearer capability: body phase
reloads metadata/current authority in a fresh UoW and exact-compares before SELECT.

Every child record needs exact current-version record HMAC plus original receipt,
guardian/relation/child generation and complete grant/approval evidence. Check
child-class membership, not equality to captured K2/N1 class. Missing legacy proof
is ineligible pending explicit reapproval/delete; corrupt proof is an integrity
failure, not empty success. Final claim is verified after permitted body read.
Guest gets none; child only its own guardian_child/explicit child-safe household_all,
never policy/other namespaces; current guardian gets guardian_child; same-household
adults get explicitly child-safe household_all. Policy bodies require actual current
owner AND child authority where applicable. Adults' existing valid audiences and
expiry/order/count behavior remain. All recall/profile/single exports use same
boundary, including final provider/export serialization revalidation.

Replace body-bearing single-export repository/policy/decrypt interfaces with one
MemoryExportProjectorPort.project_exact(command,auth)->MemoryRecord and production
SqlMemoryExportProjector. Keep authorization first, then metadata, then fresh body
check. Profile export retains64 limit and exact final revalidation; recall retains6
limit. Preserve legal adult exports and all consent/expiry race protections.
Use real SQL statement observation to prove denied cases never select content_json;
allowed cases verify metadata before body. Race metadata and body UoWs across
revocation/new consent/reassignment/replacement/delete/expiry and integrity changes.

Source-grounded clarification: memory-recall-consumer-seam.md confirms no current
conversation/provider recall consumer exists; installed guest composition correctly
passes zero memories. Task2 secures the canonical query and both actual export
consumers, including fresh final batch authority revalidation after per-record
awaits. It does not claim identified conversation/provider delivery from query
return alone. That missing broader integration remains explicit full-goal work;
no fake context consumer is added to satisfy an imagined existing caller.

## Task3: Production prepared path and real passkey integration

Add strict memory approve/edit/reject intents and MemoryDecisionActionMapper plus
exact-type owner mapper dispatcher; profile operations continue unchanged. Use
server-only opaque ApprovalHandle issuer/resolver (random32byte token, purpose-
separated keyed stored digest, exact household/proposal/version/guardian scoping,
token is locator not authority). Implement a production authenticated internal
issuance method returning the real handle; no raw UUID public authority, fake token
or hard-coded resolver. Its persisted mapping is migration0021 added only when
used. Browser delivery/list/notification remains a separate explicit unfinished
integration, not falsely claimed by this internal port.

Mapper resolves in UoW, verifies original proposal/current authority, generates
distinct action/result IDs, freezes target deadline, canonical parameters, genuine
admin source receipt/provenance and guardian action context. Bounded public edit
value512 remains preference-only; ordinary approval/rejection can carry all six
durable kinds without truncating review. Add a typed internal exact structured
review containing complete final MemoryContent, opaque approval handle, target
child ID, operation, version, audience, sensitivity and expiry, no internal authority
IDs. Short display_text remains256 heading only. Regenerate review on retry from
frozen action/proposal plus fresh authority via mapper.review_in_uow; don't persist
plaintext claim or add a second unchecked confirmation source. Any later wire
projection must use the existing closed MemoryContentView variants, not raw contracts.

Owner prepared-authority loading must include required_assurance and reject
confirmation/PIN issuance below the stored child floor; real passkey creation and
verification remain same service, binding and grant. See precise assurance seam.
Build one actual owner runtime/coordinator using the shared actual authentication,
memory/provider registry and identity authorities, no second isolated auth service.

Run corrected real-passkey-fixture-recipe.md: ephemeral external P256 authenticator,
real session/challenge/assertion verification/grant row, production staged preference
claim and issued opaque handle, actual prepare/exact review, real grant consumption,
atomic provider decision/history/action/audits and exact replay. Prerequisite consent
credential boundary may be synthetic but ConsentService signing/persistence/currentness
is real. Never seed the memory approval grant/prepared action in this full success
test. Test post-consumption rollback and all scope/factor/receipt/expiry negatives.
No browser listener, installed credentials or physical readiness is exercised.

## Completion and remaining full goal

Task1 or2 alone is not this increment's completed deliverable. Final acceptance
requires all3 tasks and their independent reviews, real Task3 ceremony, selected
regressions/statics/generated drift, baseline preservation and final integrated
review. Do not prematurely stop at unused schema, pure HMAC tests or fake approval.
Keep fullgoal active: browser reachability, current-owner memory readers, trusted
new-claim reapproval/delete flows, non-owner guardian auth surface, other delivery
integrations and attended home/physical acceptance remain explicitly unfinished.
