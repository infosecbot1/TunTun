# Task3C2 — authenticated history and support selection

SOURCE RELEASED to owner_privacy_ui_implementation after metadata acceptance:
root383pure+223integration/statics all terminalpass, independent review approved.
Four exact existing beforecopies and manifest are preserved under
owner-approval-history-verifier-before and freshly byte-equal0109a4.
The same author owns all five listed paths; no other shared-graph source writer.
This task implements the pure verifier, not event writers, SQL selection or GET.

## Exact ownership and constraints

- Modify apps/core/src/tuntun_core/services/actions/approval_evidence.py only for
  the adopted decision cause/result vocabulary and its closed invariants.
- Modify apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py for
  prepared provider/idempotency normalization and actual pure authentication,
  verified output and authenticated primitive support-selection functions.
- Modify tests/unit/actions/test_approval_evidence.py for the decision grammar.
- Modify tests/unit/api/test_owner_approval_history_snapshot.py only for prepared
  fields/shape and preserving existing normalization coverage.
- Create tests/unit/api/test_owner_approval_history_verifier.py for the complete
  pure source/event/support matrix with the REAL signer, no successful callbacks.

Read owner-approval-history-next-boundaries.md first; it is the adopted exact
interface and query-selection specification. Read formal plan Frozen pure history
boundary and source-to-request/decision/support rules below. Existing metadata
root-final (once written) governs all request metadata and original grant time.
Use apply_patch and existing environment; no Git writes, installs/downloads,
network/browser/listeners, credentials/Keychain, real DB/robot/native/provider/VPN,
process discovery or scope expansion. No SQL needed for this pure component.

## Decision grammar

Mandatory new field enrollment_id: UUID|None, canonical UUID wire form through
the existing codec. Add cause direct_memory_decision; decision_action_id optional
ONLY in that branch. Keep grant_consumed_at mandatory with grant<=review, and
accepted_action equality. All old actor-generation/full-draft/request metadata
rules remain byte-identical outside unavoidable record vocabulary changes.

- accepted_action: action namespace, decision approved, decision_action_id equals
  key.request_id, exactly one nonnull original local receipt or external claim.
- memory_decision: memory namespace, nonnull distinct decision_action_id, nonnull
  actor, claim/receipt/enrollment IDs all None.
- direct_memory_decision: memory namespace, decision_action_id/claim/receipt/
  enrollment IDs all None, nonnull actual actor and grant.
- enrollment_id nonnull only for accepted identity.enroll, as verified against the
  signed request (the record itself has no action name). Every other action has
  None. Identity creation is local (receipt nonnull, claim None). This field's real
  producer/provider bridge is later work and must not be claimed delivered here.

## Exact pure interfaces

Keep normalization callable unchanged. Add frozen/slotted exact classes from the
formal plan: ApprovalHistoryVerificationKeys(request_decision_material),
VerifiedDecisionFacts(key, decision, reviewed_at, closed_at, cause), and
VerifiedApprovalHistory(requests, decisions). Material is exact
Task1IdentityKeyMaterial and must pass actual PrivateCommitmentService validation;
revalidate at call boundary to reject bypassed/mutated dataclasses. No arbitrary
verifier port, clock, UoW, current-auth input, registry lookup or IO.

```python
def verify_approval_history(
    snapshot: ApprovalHistorySnapshot, *, keys: ApprovalHistoryVerificationKeys
) -> VerifiedApprovalHistory:
    # Actual finite source/evidence/support validation described below.
    ...

def approval_history_support_selection(
    snapshot: ApprovalHistorySnapshot, *, keys: ApprovalHistoryVerificationKeys
) -> ApprovalSupportSelectionData:
    # Actual MAC-authenticated stage1 derivation, not partial verified history.
    ...
```

Use the exact nine-element primitive selection tuple in next-boundaries. Both
functions share the actual authentication implementation. Selection accepts ONLY
source/request/event rows, authenticates every one, checks source invariants and
all present candidate/event relationships, and produces sorted unique bounded
UUID vectors. Final verifier accepts the complete normalized snapshot and
reconciles ALL reached support before producing any result. Missing optional
support is allowed; a partial subset of candidates/evidence is not.

## Finite verifier algorithm

1. Reconstruct snapshot input through actual normalization (including exact type,
   tuple, identity, field and4096+4096 bounds); never trust frozen constructors.
   Build indexes by actual primary identity and request(namespace,id,version).
   Require all candidate household IDs equal snapshot household, creation<=observed.
2. Every action/memory source is format1 and has exactly one signed request. Open
   every envelope using ApprovalEvidenceCommitments(PrivateCommitmentService(...))
   BEFORE decoding/using references. Outer identity/record-kind/key/version and
   signed inner key/household agree. Reject legacy0, missing/orphan/extra evidence,
   bad key/MAC/purpose/grammar, duplicate or cross-household data wholesale.
3. Match exact signed immutable source values: common actor/household/session/turn/
   idempotency/created/expiry/key/version; action generation, resource type/ID/scope,
   origin/action/assurance.value/policy_version and exact parameter commitment
   key+MAC; memory subject(target==source actor), operation/resource ID, exact raw
   sensitivity and target version. Display facts come ONLY from signed request;
   do not reconstruct risk/policy/sensitivity/body from current policy or HMACs.
4. Authenticate decision/closure and exact request-envelope commitment, not just
   identity. All signed review/closure times are >=request.created_at and
   <=observed_at; review is strictly before request.expires_at. Action review is
   its original consumed time. Direct memory grant time need NOT be >=creation
   and has no invented freshness rule; it is <=review and exact when grant retained.
   Action-backed memory likewise retains original grant time separately, compares
   it with present deciding-action evidence, and never substitutes completion time.
   If decision and closure coexist, decision wins, but closure cannot predate its
   actual review. A closed fact keeps signed closed_at even at/after deadline;
   projection, not this function, chooses closed versus expired. No decision or
   closure yields no terminal fact. Do not infer rejection from failed receipts.
5. Require cause-specific source consistency. Local accepted action has executed
   source and matching signed receipt ID. External accepted action remains approved
   through pending/sent/ambiguous/cancelled/settled/later failure; final receipt
   remains an optional later support, never filled into original signed decision.
   Source executed without decision is unsupported. Profile deletion can mark
   an already accepted external pending action expired; with valid closure/support
   its signed approval survives. Do not restrict external approval to pending or
   executed sources (actual data_lifecycle.py1971-1983).
   Pending source without decision
   is undecided; early expired source requires signed closure; elapsed deadline
   expiry without human event is allowed. Memory approved/rejected source requires
   exact matching signed decision, decided_at/actor/grant. Undecided pending memory
   does not acquire a decision from grant/scalar timestamps. Expired memory scalar
   time/grant is not human proof; before-deadline invalidation requires closure.
6. If a deciding action remains, require authenticated reference to exact underlying
   key/version/target/household, corresponding approve/edit_approve or reject,
   actual deciding actor, and matching accepted-action grant/consumed time. Purged
   deciding action is optional ONLY because standalone signed memory event retains
   complete original provenance. Direct cause has no action reference and requires
   actor==underlying target; never use its exception for action-backed events.
   Retained reference actions require their exact underlying request for dedup.
   memory.propose intention with no underlying request remains an independent
   action; when underlying exists require exact signed draft identity/target/key.
7. Reconcile all prepared/claim/receipt/grant/enrollment rows reached by candidate,
   authenticated IDs or reached support references. Reject unrelated injected rows,
   wrong cross-household references, wrong per-proposal ID/cardinality, or conflicts;
   do not silently filter. Request/source disappearance cannot be repaired from
   support. Missing independently purged support is not a conflict or positive fact.
8. Return deterministic tuples ordered by request created_at, namespace ASCII,
   UUID.bytes and version; decisions use their corresponding request order. No
   DTO/token minting, pagination/filtering/dedup projection, guardian hint or SQL.

## Actual support rules

Use real ActionExecutionClaim for all six local state/time/receipt checks. A claim
referenced by signed ID or linked to proposal must bind exact proposal/original
grant, expected ID/provider where prepared supplies it. Original claim.created_at
is >=accepted review; sent/finished may be after deadline, but not after observation.
Succeeding receipt link must agree with retained source/receipt. Signed external
decision receipt remains None. Different retry grants never replace original.

Every receipt associated by proposal or reached exact ID matches proposal,
household, action_name, resource_scope, resource_id and idempotency; NO invented
resource_type column. Actual receipt time is >=accepted review and<=observation,
not required equal review or before deadline. Outcome failure does not mean rejection.
Missing later external claim/receipt leaves complete signed acceptance intact;
only present evidence is crosschecked, no inferred fulfillment fields.

Prepared provider_name is nullable canonical text and idempotency_key exact UUID.
Reuse actual SQL/state rules: open/expired all grant/claim/provider/receipt/
executed_at null; external_pending grant+claim+provider, receipt/time null; executed
grant+receipt+time, claim/provider both present or both None. Match idempotency and
retained grant/claim/provider/receipt to original acceptance where populated.
created_at may precede request.created_at; require local valid ordering and
expiry<=request expiry. admin_session_id is NOT action.session_id. Open/expired
prepared workflow does not by itself decide the request or erase signed approval.
For prepared executed, actual repository _require_execution_order requires
created_at<=executed_at<prepared.expires_at and executed_at<=observed_at. A durable
late external receipt may coexist with prepared external_pending; it must not be
misrepresented as a late prepared executed row. Include paired fixtures.

Grants referenced by signed event compare exact household/actor/consumed_at with
signed original grant_consumed_at. Merely present/issued/revocation-consumed or
retry grants confer no decision. All relevant rows must have reached associations.

Enrollment-create: signed result ID plus all rows for original grant; require
0..1 real matching row, exact ID/target/household/original grant. A signed-ID row
with changed grant must fail, not disappear. Cancel: signed request resource ID
and exact target/household, but original creation auth_receipt_id need not equal
cancel grant. Enrollment workflow state never changes the approval decision.

## TDD and tests

- [ ] Author new verifier tests first while existing graph stays frozen; no imports
  or execution yet. Reuse public real signer/types, not other test modules or mocks.
- [ ] After source release, introduce only the declared tiny callable skeleton
  raising NotImplementedError and run one positive empty-history test to establish
  genuine callable RED, not a missing-import/constructor fixture error. It is a
  temporary TDD step, never accepted behavior or an exposed successful stub.

```python
def test_empty_verified_history_is_exact_and_has_no_facts():
    snapshot = approval_history_snapshot_from_data((HOUSEHOLD, OBSERVED, ()))
    result = verify_approval_history(snapshot, keys=KEYS)
    assert type(result) is VerifiedApprovalHistory
    assert result.requests == () and result.decisions == ()
```

- [ ] Implement grammar/normalization/pure algorithm. Use genuine positive signed
  action local/external, memory action-backed/direct, closures and enrollment
  create/cancel fixtures; pair each scalar mutation with an unmutated success.
  Real signed metadata requests must match exact scalar rows, not constructed
  contradictory base fixtures. Assertions compare exact output facts/selection.
- [ ] Parameterize every immutable source field, envelope association/commitment,
  wrong key/MAC/purpose/unknown field, foreign/dangling supports, missing original
  vs present contradictory optional rows, retry vs original grants, complete
  all-kind matrix, all external claim states and failure-after-acceptance.
- [ ] Verify direct pre-creation grant time accepted but future/after-review denied;
  memory grant/review/completion instants distinct; prepared-before-source valid;
  closure just-before/equal/after deadline, with and without earlier decisions;
  no human event for elapsed expiry; revoked closure actor not assumed target.
- [ ] Test selection vectors include signed references even when retained source
  references disagree, enrollment signed ID+create grant+cancel target, original
  household/time/count preserved, stable sorted unique vectors, no support-table
  input in intermediate stage and no metadata parsing before MAC (real corrupted
  signer payload). Test all4096bounds, orphan/duplicate/late corruption, exact
  dataclass bypass rejection, no successful subset and no private strings in output.
  A contradiction already observable in stage1 source/event metadata must reject
  before selection, not return a vector merely to test a later query union.
- [ ] Preserve existing383tests plus update only newly required prepared/decision
  vocabulary. Run the following final gate only after all production bytes frozen:

```sh
.venv/bin/pytest --noconftest tests/unit/actions/test_approval_evidence.py tests/unit/api/test_owner_approval_history_snapshot.py tests/unit/api/test_owner_approval_history_verifier.py -q --tb=short
.venv/bin/ruff check apps/core/src/tuntun_core/services/actions/approval_evidence.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py tests/unit/actions/test_approval_evidence.py tests/unit/api/test_owner_approval_history_snapshot.py tests/unit/api/test_owner_approval_history_verifier.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/actions/approval_evidence.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py tests/unit/actions/test_approval_evidence.py tests/unit/api/test_owner_approval_history_snapshot.py tests/unit/api/test_owner_approval_history_verifier.py
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-approval-history-verifier-mypy apps/core/src/tuntun_core/services/actions/approval_evidence.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py
```

Report .superpowers/sdd/owner-approval-history-verifier-task-report.md with exact
RED/GREEN/final commands/results/warnings, all handles terminal/live, before/final
hashes and self-review against this matrix. Freeze for independent spec/quality
review and root fresh verification. No event writer/GET/installed/Phase1 claim.

## Root self-review

Independent bounded plan review994dc3 Approved; root read it in full and source-
checked external profile expiry1f8587 and exact prepared execution ordering. These
two source-local matrix details are incorporated above before implementation.

This covers finite pure verification and the authenticated intermediate boundary;
all actual producer/selector/current-authority/HTTP requirements remain later
explicit tasks. No contract claim is replaced by successful synthetic evidence.
The five-file source manifest is disjoint from later SQL selector files, enabling
safe authoring-only parallel work until the shared imported interfaces freeze.
