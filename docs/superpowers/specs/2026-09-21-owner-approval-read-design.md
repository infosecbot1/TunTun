# Owner approval requests — design

2026-09-21. Root-adopted design. Supersedes the earlier every-retained-workflow union.
Root adopted the decision-centered unit after reading the accepted product text.
Reconciled with `owner-approval-read-root-adjudication.md`: root adopted the narrow
historical display compatibility below under delegated small-design authority.
Root technical adjudication in owner-approval-read-plan-root-adjudication.md
resolves the internal codec, producer and presentation interfaces. Implementation
is authorized only through an explicitly promoted task plan and brief.

## Product unit and completeness

One row represents one logical approval request and immutable request version,
with permitted retained history of that same decision. Prepared actions, grants,
claims, execution receipts and workflow progress supply evidence, not extra rows.
Cover memory, identity_enrollment, sensitive_change, budget and provider.
Do not substitute a child-only or pending-only implementation.

Authority: anchor design :479–487 separates approval requests from enrollment
status; six-phase UI design :243–252 defines requested action/resource, immutable
parameters and approve/edit/reject consequences. UI :269–273 permits opaque owner
administration without granting approval of another adult's private claim or a
non-guardian child's claim. A visible row is not a mutation grant.

Approved/rejected/expired/closed history applies to retained logical requests, not every
retained transaction. No implicit active-profile-only filter, private-body reveal,
permanent archive, or resurrection of purged rows. History remains subject to
existing retention/deletion and exact household ownership.

## Canonical identities and deduplication

1. Memory create/replace/delete proposal: canonical identity is
   (memory_proposal, proposal_id, proposal_version).
   memory.approve/edit_approve/reject and memory.expire actions referring to that
   proposal are decision/closure evidence, not separately listed requests.
   memory.propose is staging machinery only when independently signed underlying
   request evidence matches its exact full immutable-draft commitment. The signed
   link records intended staging, not causal execution or success. An intention
   without an underlying request remains its own read-only action request.
   An independent memory.delete/export action against an existing record remains
   a distinct request; do not collapse it merely because its action prefix is memory.
   A failed staging command does not fabricate an underlying memory request.
2. Enrollment request: canonical identity is its initiating identity.enroll
   action proposal/version. The enrollment session is the authorized ceremony,
   not a second pending approval. Capturing/calibrating/technical approval do not
   overwrite the initiating authorization decision. A later identity.enrollment.cancel
   action is a genuinely new request to stop that ceremony, not rejection of the
   already approved enrollment request. It uses its own action identity.
3. Other action-backed request: canonical identity is
   (action_proposal, proposal_id, immutable draft version). Same-id idempotent retry,
   prepared record, repeated challenge or grant does not create another request.
   Editing creates a new immutable request version/identity and invalidates the
   old authorization, per UI :252. Do not infer lineage by subject/time.
4. Kind mapping: underlying memory proposals and independent memory actions→memory;
   identity.enroll/cancel→identity_enrollment; budget.change→budget;
   provider.review/configure→provider; other approval-bearing Phase 1 changes→
   sensitive_change through an exhaustively checked closed registry.
   Non-proposal preemptive/read-only actions do not become approvals.
   Provider installation is not evidence that a logical request ceased to exist.

### Checked persisted links; no guessed joins

All paths below are under apps/core/src/tuntun_core unless prefixed otherwise.

- api/memory_action_mapper.py:151–159 emits resource_id=proposal_id_ref equal to
  the memory proposal ID and expected_version=captured.proposal_version.
  services/actions/proposals.py:139–169 retains action ID/household/resource/
  policy/assurance; the indexed resource alone does not authenticate the hidden
  expected version. The closed MemoryActionDraft enforces resource/ref consistency
  (packages/contracts/src/tuntun_contracts/actions.py:196,301–305).
- adapters/sqlcipher/local_memory.py:758–784 stores status, decided_at, deciding
  subject and decision_grant_id on the exact proposal/version. The child decision
  writer also records action_proposal_id in immutable authority evidence
  (adapters/sqlcipher/child_memory_decisions.py:359,435).
  Join exact proposal/version→decision grant→authenticated action binding, plus
  actual decision evidence; actor guardian must not be mistaken for target child.
- adapters/sqlcipher/identity_repositories.py:1017–1057 creates a random enrollment
  ID and explicitly stores auth.grant_id in auth_receipt_id. Resolve its exact
  authenticated grant binding to the initiating action; never join enrollment
  subject/time to action.resource_id (which denotes the target subject for enroll).
  Workflow rows with no retained initiating request do not become synthetic
  approvals. A verifiable historical initiating request can use the same canonical
  action identity; missing evidence is a source gap, not a workflow fallback.
- PreparedMutationRecord retains proposal_id, grant_id, claim_id, receipt_id and
  executed_at (services/auth/persistence.py:27–47). ActionExecutionClaim retains
  proposal_id/grant_id/receipt_id (services/actions/claims.py:55–65).
  ActionReceipt has proposal_id but NO grant_id (contracts/actions.py:826–836).

Dedup requires an authenticated body-free link with expected version, not merely
an untrusted scalar resource ID. If that fact currently exists only inside a
private draft, add it to the actual staging transaction and verify it in this
reader. No GET decryption of another person's claim to discover the relationship.
Every new producer fact must be emitted by existing called writers, read by this
endpoint, and exercised end-to-end. A declared but uncalled interface is not delivery.

The existing closed MemoryActionDraft also supplies memory.expire's exact reference.
For memory.propose, actual action and memory staging writers independently compute
the same full MemoryProposalDraft HMAC with purpose
owner.approval.memory-draft.identity.v1. Only matching authenticated identity,
version, household, target and commitment permit deduplication. GET never loads
the draft to recompute it. No new propose/expire provider or causal link is invented.

## Original decision evidence and lifecycle

A grant issued by owner_passkeys.py:588–620 is persisted before execute; it is not
a completed request decision. Nor is consumed_at alone proof: auth/local.py:2265–2270
sets it when revoking unused grants. Use exact committed decision evidence.

- Memory approved/rejected: exact retained proposal decision, grant/action binding
  where required and immutable child authority where applicable. reviewed_at is
  its actual decided_at, never GET time. Decision action rows remain evidence.
- Generic action approved: original authorization accepted into a committed
  operation, evidenced by exact original grant plus prepared or claim/receipt
  linkage. reviewed_at is original accepted grant consumption, not issuance,
  completion time, later retry consumption or revocation invalidation.
  api/mutations.py:456–508 commits prepared/grant/claim transitions together;
  actions/executor.py:805–920 consumes exact binding before dispatch.
- Important source gap: local non-prepared actions persist receipt/proposal
  execution at executor.py:936–943, but ActionReceipt contains no grant ID.
  Do not select an arbitrary consumed grant from binding equality or latest time.
  Future writers must retain the minimal original-link evidence. Legacy absence
  cannot be repaired by inventing a link: use the adopted timestamp/closure rules
  only when the remaining decision or terminal evidence is independently verified.
  A current-authority verifier is not a historical verifier.
- Approved request remains approved if subsequent execution or enrollment progress
  fails/cancels. That is execution/workflow outcome, not retroactive rejection.
  A denied/failed action receipt is not a human rejection.
- Pending means no recorded completed decision, request still valid, and no known
  invalidation. An unused issued grant does not change it.
- Expired is the actual decision-validity deadline elapsed without a completed
  decision, not a generic name for cancellation/revocation.
- Genuine request rejection requires exact rejection evidence. Enrollment workflow
  cancellation does not need a new ApprovalState: it does not replace the initiating
  decision. A distinct request to cancel can itself be pending/approved/etc.
- Genuine request invalidation uses the adopted closed state: memory subject
  revocation writes status='expired',decided_at even before expires_at
  (identity/subject_revocation.py:434–462). This terminates the underlying request,
  not merely its execution. Do not display rejected or elapsed-expiry from that fact.
  A verified approved/rejected decision takes precedence over later invalidation.
  Otherwise the first signed closure strictly before the signed original deadline
  means closed; closure at/after that deadline preserves expired. Expired/closed
  have no review timestamp. A scalar decided_at/grant on an expiry transition is
  not evidence of a human decision. The closure time remains private evidence.

## Adopted historical display compatibility

Root adjudication supersedes the earlier pending-adjudication block. The current
source DTO at api/owner_admin_dtos.py:74–75,111–113,203–238 has not yet changed;
the following coordinated display-contract changes are adopted for future work.

1. Add `unavailable` to ApprovalRisk, ApprovalStorageImpact, ApprovalCountImpact
   and ApprovalSensitivityBand display literals. The specific fact must be genuinely
   unrecorded/unrecoverable in a positively identified, otherwise integrity-verified
   historical evidence shape. Render neutral “Not recorded”; never low/none by
   default. This is not a new policy risk/assurance value or authorization input.
   Known-risk filters exclude it; explicit unavailable filtering may select it;
   unfiltered pages retain it. Root's later source-backed sensitivity correction
   applies the same absence semantics: generic persisted action metadata has no
   universal sensitivity fact. Do not derive it from risk or default low/restricted.
   Underlying domain sensitivity and authorization enums remain unchanged.
2. Keep reviewed_at nullable and permit null for independently proved approved
   or rejected history whose original review time is genuinely absent. Render
   “Review time not recorded.” If present, preserve existing creation/deadline
   ordering checks. Missing original grant linkage proves no decision: receipt,
   completion, retry, revocation and GET timestamps are never substitutes.
3. Add `closed`: the exact logical request/version is affirmatively proved
   terminal and non-actionable, but evidence cannot justify approved, rejected
   or deadline-expired. Proved invalidation uses safe “Request invalidated”; an
   ambiguous retained closure uses “Request closed; decision unavailable.” This
   is not a workflow state or error catch-all. reviewed_at is null; preserve actual
   expires_at as the original validity deadline. Add no closed_at. Prefer proved
   specific states; a known approved request remains approved after execution or
   workflow failure. A missing review timestamp alone does not force closed.

Exact DTO literals, lifecycle validators, generated schema, client decoders,
list filters and EN/HI display copy must agree in future implementation. The
validator must distinguish decided states explicitly rather than treat every
non-pending/non-expired state as a dated human decision. No new request kind.

These absence exceptions apply only to documented verified legacy cohorts, never
missing identity/version/provenance, bad commitments, contradictory joins, foreign
scope, malformed timestamps or failed integrity. Those still fail the whole page.
If neither decision nor terminal closure is provable, fail unavailable; uncertainty
is not closure. Do not silently omit a genuine request or return a partial page.
New producers retain supported facts and explicitly record descriptive fact absence
where no defined source/mapping exists; they cannot backfill old facts from current
policy or guessed time. Absence never covers mandatory identity/version/integrity.
Historical integrity verification confers
no current execution authority. Closed/history locators and requires_step_up do
not bypass adult/guardian, consent, immutable-version, passkey or state admission.

## Metadata, handles and read path

Exact current owner/household authentication precedes scoped scalar selection.
No content_json, claim, reason, audience, title, private provenance, commitments
or ciphertext length is exposed or used as hidden filter/count evidence.
Risk requires actual bound historical policy evidence; a retained policy-version
string alone does not identify immutable original rules. If genuinely absent in
an otherwise verified legacy cohort, use the adopted unavailable display value.
Actual required assurance includes the child-specific passkey floor.
Safe server summaries are action/operation/version
descriptions with only permitted coarse metadata. Never substitute a new guessed
sensitivity/impact policy for missing source evidence.

Count-band thresholds and coarse structural-impact definitions can be internal
documented mappings once their actual safe source facts exist; they cannot
change unknown to zero or replace storage estimates with structural counts silently.
Consent health retains its existing semantics; risk/impact unavailable has the
distinct historical-absence meaning adopted above. Declared classifications
require exhaustive source tests.

Stateless authenticated appr_ request/version locators and filter/session-bound
keyset cursors use existing keys and limits; GET does not call the write-issuing
child locator service. Extend the ACTUAL memory decision locator resolver for
read-token compatibility while retaining its current exact guardian/consent/
proposal-version admission; no universal owner decision authority. Wrong namespace,
stale version and terminal/non-actionable request tokens cannot authorize decisions.

Select one canonical request/version per verified logical identity. Order by
(created_at, namespace, id, version). Scan batches of 128 physical candidates,
authenticate the complete bounded scoped set up to 4096 requests, and inspect one
extra to detect overflow. Bounded support sets also fail on overflow; no truncated
success. Dedup before filtering and selecting limit+1 eligible matches (default
page 50, maximum 100). Validate corruption beyond the requested page as well.
Filter by safe projected kind/state/risk, not source workflow state. Retained
history is not current executability.
Revalidate membership, owner/scope, assessment and earliest expiry after awaits
in rollback-only UoWs, then synchronous post-exit exact model reconstruction.
No partial page on source failure, GET writes, listener, or live integration.

Read handles use the action_parameters key slot and appr_r1_ prefix. Their
51-byte payload includes target-presence and pending-at-issuance flag bits, so
nullable action resources cannot collide with a real zero UUID and historical
handles cannot be used for decisions. Exact encrypted length is 114 characters.
Memory token target is the child subject; generic action target is its resource
ID, not its actor. Actual resolver compares expected target before private body
loading and keeps all existing current guardian/consent/version/state checks.
Actual composition is in bootstrap/owner_mutations.py, not a new runtime path.

The finite summary code approval.memory.guardian_review is only a presentation
eligibility hint emitted by the current reader after metadata preflight for
existing child-memory admission prerequisites. UI decisions require that exact
code, memory kind, pending state, existing route capability and freshness. Other
rows remain read-only. Pure history projection cannot assert current eligibility;
requires_step_up is not eligibility. The actual mutation resolver still verifies
full current authority and body integrity, including when a displayed hint becomes
stale. Finite English/Hindi copy never renders arbitrary backend summary text.

Prospective signed request/decision evidence is written by the actual staging and
ActionMutationCoordinator transactions. Source invalidation hooks include subject
revocation, captured-consent revocation and profile deletion. Action evidence uses
FK to source id with request_version=1 check; memory uses its exact composite key.
Decision evidence and later invalidation remain separate, with no retention-extending
support FK. Existing profile deletion soft-closes requests; physical-delete cascade
tests are schema compatibility tests, not a claim of a wired proposal purge worker.

Action evidence captures the actor authority generation from the actual staged
candidate. The existing ActionAuthoritySubjectRevocationHandler also writes a
same-transaction closure for affected pending format1 requests through the revoked
generation, without changing their source status or current authorization rules.
Underlying memory has no action-binding generation and records None. Early identity
builders and later action-memory composition may construct separate stateless
evidence repositories using the same exact action_parameters material.

Known legacy signed child-record/claim-audit anchors prove decision subfacts but
not the complete mandatory original request certificate. They are not sufficient
for whole-row admission. Unsupported legacy requests fail the whole page without
backfill, decryption or omission. Do not add uncalled subproof helpers that cannot
admit any complete row; a complete additional cohort needs a positive proof/test.

Valid approval deadlines remain distinct from 30-day pending retention
(anchor :429; child capture design :99–102). No validity extension, extra archive,
or preservation of rejected/purged bodies.

## Bounded implementation-plan inputs, not implementation authority

Subject to root's later formal planning/source authorization:
- Exact logical identity/projection and token modules; body-free scoped snapshot
  adapter; real owner reader/envelope and bootstrap/route wiring.
- Only necessary called writer changes for authenticated memory-decision links,
  recorded policy/impact facts and original accepted-grant linkage. Any migration
  must have actual producers/consumers and no invented historical backfill.
- Focused projection/token/storage/signed-HTTP tests plus existing auth,
  enrollment, memory-decision/expiry and composition regressions.

Acceptance cases: all five kinds and retained supported terminal states;
one memory request despite multiple decision challenges/actions; enroll authorization
distinct from workflow progress; independent cancellation request without relabeling
the initiating decision; actor/target/version exactness; issued/revocation-consumed
grant not approved; original versus retry grant; genuine early invalidation;
no private-body load on opaque metadata/dedup; no writes; dedup-aware pagination;
authority/consent/guardian/expiry races and real producer→reader evidence.

No new disclosure/retention policy. Internal joins, codecs and projection machinery
are delegated work. Historical display compatibility is resolved; no blanket
product-approval blocker remains. Concrete evidence work still must identify the
exact legacy cohorts with verifiable body-free identity/version/dedup and decision
or terminal proof, distinguish never-recorded display facts from integrity loss,
and define supported fixed-effect impact mappings. In particular, a generic local
receipt without original grant linkage must not be assumed to prove an approved
decision, and a scalar memory resource ID must not be assumed to prove its version.
Where those mandatory facts cannot be verified under existing authority, retain
whole-page failure rather than expanding the absence exceptions. These are bounded
source-evidence/admission questions, not reasons to reopen the request model or
seek approval for ordinary internal helpers. No endpoint completion is claimed.

## Internal metadata completeness correction — 2026-09-21

The body-free verifier preflight found three concrete information gaps. The SQL
source already holds the exact memory target version and raw sensitivity, but a
private-draft HMAC cannot reveal those scalars. Memory review time can differ from
the verified grant's original consumption instant. Action parameter commitment
columns were omitted from the primitive snapshot despite being checked by the
accepted request repository.

Adopt the bounded correction below under delegated small internal design authority.
It preserves one request/version, current mutation authorization, retention and
body-free GET. It changes no public DTO or installed database. Approval evidence
is still source/offline, uncommitted and undeployed. The unreleased format1 record
vocabulary is tightened: earlier synthetic payloads missing required fields fail
closed, with no inferred defaults or backfill.

Alternatives considered: omitting these equalities weakens required integrity;
requiring deciding-action/grant support forever adds a retention dependency.
Instead carry actual metadata in its existing signed record and caller transaction,
using the same purpose-separated signer, canonical grammar and byte bound.

- ApprovalRequestEvidence adds mandatory memory_target_version (int|None) and
  memory_source_sensitivity (exact public|household|personal|sensitive|restricted
  string or None). Both are None for actions, including intentions/references.
  Underlying memory copies actual draft.expected_version and sensitivity.value.
  Create has no target version; replace/delete requires positive exact int. The
  raw sensitivity must agree with the already specified display-band mapping.
- Target version retains the actual MemoryProposalDraft effective domain1..2**53-1:
  its inherited ContractModel before-validator rejects larger integers before the
  field-level ge1 validator. It is NOT the unbounded actor-generation dataclass
  domain. New signed target versions remain safe JSON integers; no new string
  encoding or full-draft identity transform is needed. Keep the original full-draft
  canonicalization/revalidation and actor-generation extension unchanged. Raw SQL
  snapshot positive-int normalization is separate and is not source authentication.
- ApprovalDecisionEvidence adds mandatory grant_consumed_at: exact aware UTC,
  <=reviewed_at, and equal for accepted_action. A memory decision keeps actual
  transition reviewed_at and separately binds already verified AuthContext.consumed_at.
  Subsequent writers use those real values. Present original-grant support compares
  to signed grant_consumed_at, never a retry grant or guessed transition time.
- Action snapshot adds parameter_commitment_key_id (exact str) and
  parameter_commitment_hmac (exact32bytes). Normalization uses real CommitmentValue
  envelope grammar; verification compares with the signed parameter commitment.
  No private action parameters cross this boundary.

Closure encoding: a verified closed fact carries its signed closed_at, including
at/after deadline. Projection applies its existing strict-before-deadline rule to
choose closed versus expired. Without decision/closure there is no terminal fact;
projection derives pending/elapsed expiry from authenticated request/observation.
Approved/rejected decisions retain precedence over later valid closure.

Self-review: actual existing producer facts, same signer and transaction, no new
authority/IO/key/retention owner. Full verifier, event writers, direct nonchild
provenance and retained support-association adjudication remain separate open
obligations; this correction must not be labeled complete signed history.

## Same-transaction selection and direct decision provenance — 2026-09-21

Root adopted two bounded scalar selection stages in the same owned rollback-only
transaction. Authenticate all candidate evidence outside the worker before using
signed IDs to select related support; fully verify the combined primitive snapshot
before projection. This replaces an infeasible keyless single-pass selector, not
the public API. Include prepared provider/idempotency scalars for exact comparisons.
No unsigned payload parsing, whole-household support scan, missing-row inference,
private-body access, or partial success. Exact interfaces, bounds, sequencing,
alternatives and self-review: .superpowers/sdd/owner-approval-history-next-boundaries.md.

The retained direct non-child memory decision API must use the existing actual
consumed-grant verifier in its own transaction, with returned-context equality and
all existing checks preserved. Its signed event has explicit cause
direct_memory_decision and no invented deciding action ID. Action-backed events
retain their real action IDs; no generalized missing-action fallback. This is an
intentional admission correction for formerly field-only contexts, not a new grant
or a reconsumption/freshness policy. Existing unsigned histories remain unsupported.
Implementation follows current metadata acceptance and an exact scoped writer brief.

Enrollment-create decisions also retain the real generated EnrollmentSession.id
as mandatory nullable signed enrollment_id (nonnull only for accepted creation).
Its missing local action-provider bridge and narrow internal result carrier must
be implemented and proved in the real caller transaction, not replaced by a
subject/grant guess. Exact result-ID plus original-grant selection detects retained
detached associations. Cancellation remains an independent request using its own
signed resource ID. No public receipt/draft or retention change is required.
