# Search Status private bridge — independent contract review

2026-09-23. SOURCE-ONLY, report-only review. No Python, Node, imports, SQL,
runtime, tests, installations, external access, Git writes, worktrees or child
agents. The repository implementer remains the sole runtime owner. This review
does not approve policy, source implementation, production readiness or Task 3.

Reviewed contract SHA-256:
`4212285509b8cb13038c34376271ccac359a00a5fcec632a36b306b468ad45b4`.
Accepted repository blueprint SHA-256:
`b5f415f9fedf9ba5ef679c3960484ee139447a752b7049b3f287a01d85bece10`.
All source paths below are relative to this worktree. References identify the
source read, not runtime evidence.

## Verdict

**C0 / I2 / M1. Spec alignment: PASS in architecture and authority boundaries,
with the two sequencing clarifications below required. Executable-contract
readiness: WITH FIXES.** The proposed bounded body bridge is implementable with
the accepted unchanged UoW/facade. The lifecycle sequencing and late-cause
linearization are insufficiently explicit for an executable contract; both can
be corrected within the accepted design. No new phase, owner, lease, scheduler,
task, Gate B proof, optional production bypass or broad functionality is needed.

Read the complete bridge contract, governing blueprint §4 and §10, design
acceptance, writer source map, original transaction-outcome contract and root
acceptance, and the actual relevant handoff, workflow, lease, sync/async UoW,
facade, route lifecycle, consent, privacy, profile-deletion and startup sources.
Used the requesting-code-review skill and its reviewer checklist. The writer
map's missing-outcome assertions are superseded by the accepted source.

## Important findings

### I1 — Split lifecycle owner fencing/draining from the transaction worker

**Contract:** `search-status-private-bridge-execution-contract.md:416–425`;
related requirements at :310–325 and :353.

The sentence placing issuance inside the synchronous removal helper, followed
by “Read/capture exact source fence in that transaction, fence/drain matching
live slot first,” does not identify the boundary at which the existing loop
owner is authorized to fence and await settlement. A worker cannot perform the
loop-owned owner checks or await. Moving that await into the already-entered
UoW caller also fails to specify the required ordering: the contract requires
the prior bound transaction to settle before a competing status transaction.

Actual source makes the distinction material:

- `services/search/route_authorization.py:553–584` enters its UoW at :559,
  reads at :560 and calls the synchronous removal helper at :566. The helper
  at :974–1027 selects candidates and can mutate budget at :1006, before route
  deletion. It is not an async ownership seam.
- Consent `apply_in_uow` at :1801–1825 receives an already-entered UoW;
  `invalidate_subject_purpose_in_uow` at :1710–1732 forwards it to the worker.
  `services/identity/consent.py:423–432` can reuse an active outer UoW, and
  :490–501 has already appended the consent receipt before the search handler.
  Therefore adding a drain solely inside that handler is not a complete plan.
- `services/privacy/route_receipts.py:420–463` owns the outer transaction but
  its worker deletes privacy receipts at :446 before calling search removal at
  :453. `adapters/sqlcipher/data_lifecycle.py:2853–2875` similarly invokes real
  provider finalization before its synchronous search destruction helper.
- `adapters/sqlcipher/async_unit_of_work.py:320–345` acquires the writer lock
  before creating/entering the sync UoW; :363–376 invokes a synchronous worker.
  `unit_of_work.py:95` uses BEGIN IMMEDIATE. Async original exit releases the
  writer lock and result ownership at :268–293, and :428–461 reserves close
  recovery to the original owning task.

This is an ordering ambiguity, **not a demonstrated deadlock in current code**:
the shared writer lock already prevents a second transaction from entering
while the first still holds it. It also does not establish bridge settlement
or lifecycle authority by itself. The corrected contract should explicitly
forbid awaiting another claimed original while holding the new lifecycle
writer transaction/SQL callback, and must not cancel producers merely because
a caller knows target IDs.

**Correction:** identify the existing authorized outer lifecycle owner or
state the required caller refactor. At that authorized loop boundary, establish
the exact scope, synchronously fence/revoke matching unclaimed work, and drain
only already-bound attempts to known terminal exit/acknowledgment. Keep that
owner's fence effective across subsequent transaction entry. Unknown or
incomplete exit leaves deletion pending. Only then enter the mutation UoW,
capture and revalidate the exact authoritative source/index/current target,
issue/bind its private lifecycle permit through owner-controlled plumbing,
claim before the first associated source mutation, execute the existing atomic
release/removal plus status CAS/deletion, capture its candidate, and commit,
exit and acknowledge through that same outer owner.

If worker-read target fields must return to the loop for issuance, return only
permitted primitive/method-free descriptors; revalidate them in the writing
callback in the same UoW. Do not return a validated SearchOperationKey or a
private permit through run_sync. For consent or other already-entered callers,
either their genuine outer owner supplies this preflight before entry, or the
flow requires an explicit outer-owner refactor with authorization/source
revalidation; an in-UoW helper must fail closed when the precondition is absent,
not wait, commit someone else's UoW or invent cancellation authority. Keep
these variants rejected by the small body slice until that plumbing exists.

**Verification to specify later:** event-barrier cases for authorized outer
fence/drain before writer entry; entered consent caller missing preflight;
source drift after preflight; and unknown original outcome. These are future
owned lifecycle integration cases, not claims about tests run here.

### I2 — Define the cause-generation boundary at terminal worker claim

**Contract:** :336–343, :351, :375–381 and :483–485.

The generation snapshot/recheck around an awaited terminal transaction detects
a new cause, but does not distinguish a new higher-priority cause before worker
claim from one arriving after the terminal event was already admitted. “Must
be processed before finish” alone does not say which event may run next.

For example, error selects failure_finalized; cancel arrives while that
transaction is queued or committing. If it arrives before claim, the selected
error-only terminalization is stale. If the original transaction has already
claimed and commits failed, applying interruption_finalized to failed would
violate the accepted closed relation. Re-running only the same narrow resource
scope and immediately sealing completion leaves the additional cause/scope
acknowledgment unspecified.

The accepted blueprint provides the pieces without requiring a new transition:
§10.3 :1007 allows close_requested to preserve failed/no_web/interrupted,
:1010–1011 restrict terminalization to closing, :1018–1023 prohibit ordinary
terminal rewrites, and :1035–1041 give interruption precedence when selecting
the requested event. §10.1 retains an already-claimed transaction's admission
point. Actual `operation_handoff.py:224–248` can add causes while `_clean`
awaits; its resource scopes coalesce by bool at :230 and :323–333, so the cause
set/generation must carry this distinction independently.

**Correction:** capture the bounded cleanup cause/scope generation used to
select the terminal event and validate it atomically under the same lock as
worker claim. A new higher-priority cause before claim invalidates/revokes the
unclaimed old finalization; settle its original bound UoW before issuing the
correct next owned event. Do not refresh a stale permit. After claim, resolve
that original transaction normally. A known committed terminal result remains
immutable; process additional resource scopes/causes using the accepted
terminal-preserving close_requested edge and acknowledge it before finish.
On rollback, use the unchanged cursor and the now-current cause set under the
actual cleanup owner. Recheck generation immediately before synchronous
finish_body/sealing, as already required. Receipt preservation still wins.

This interpretation fits the accepted event relation; it does not choose Gate
B or authorize a failure→interruption rewrite. Missing authentic terminal proof
continues to reject. Add separate queued-before-claim and claimed-before-new-
cause cases, including error→cancel in the same narrow resource bucket and a
new wide scope. Fixture-only terminal candidates may test mechanics but cannot
prove genuine audit/source integration.

## Minor clarification

### M1 — Name the surviving completion-owner identity witness

Contract :125–134 says task references clear at finish, while :372–394 and
:396 require the exact designated finishing owner through completion binding,
acknowledgment and rollback retry. Current `operation_handoff.py:169–178`
clears the lease and cleanup, and `OperationLease.finish_body` at
`services/privacy/operation_lifetime.py:92–107` unbinds the original task.

State explicitly how the one-shot finish state checks this identity after body
ownership is cleared—for example, a non-owning weak identity witness for the
exact finishing task, cleared on acknowledgment/retirement. The body task must
not remain usable as body authority; possession of the finish permit alone
must not become completion ownership. This is a bounded representation
clarification, not a request for another task or lifetime owner.

## Confirmed alignment and implementation limits

- Actual handoff checks precede private minting. Exact current record, task,
  admission/lease and cleanup owner/fallback are required; private copied
  records or value equality cannot mint authority. The one slot/one outstanding
  attempt/candidate design remains bounded and blocks unresolved replacement.
- Original async source identity is retained privately and its internally
  generated transaction ID is compared against the worker's actual sync
  outcome accessor. `async_unit_of_work.py:363–373` calls operation(sync);
  `repository_facade.py:1577–1585` forwards that same worker transaction.
  `tests/integration/storage/test_transaction_outcomes.py:336–359` already
  expresses the corresponding real-adapter identity check. No UoW protocol
  widening, private `_sync` probing or facade rewrite is needed.
- Before-write single-entry claim, same-transaction source/CAS, candidate
  capture before callback return, and acknowledgment after retained original
  commit plus complete exit are coherent. Returning None avoids the result
  validator's restriction on custom validated dataclasses. Cancellation is
  correctly not rollback proof; known commit advances once despite lost result
  delivery, unknown remains unresolved, and same-task aclose recovery stays
  with the existing owner. No fake DTO acknowledgment is proposed.
- Lifecycle legacy/current/index-only and route-less profile removal remain
  distinct from body admissions; startup uses the actual held process lease
  after existing budget recovery/session cancellation. The small body slice
  rejects unavailable variants. Gate B remains unresolved and is not supplied
  by a private cause, disposition, no reservation or resource cleanup success.

## Staged dependency and TDD assessment

The required `_OperationHandoff(..., status=...)` is an honest staged breaking
dependency, not an optional hook. `workflow.py:748–763` has no dependency for it
and :795–797 constructs the handoff with four arguments; :817 and :933 finish
without a completion transaction. The contract explicitly acknowledges this
at :498–525. That is **not an additional finding** or justification for
status=None, no-op repositories, monkeypatched production authority, or fake
completion proof.

Direct real-handoff tests with a test-only synchronous candidate writer and
actual scratch UoW can establish the bounded bridge mechanics first. Existing
`test_search_operation_handoff.py:26–52,:74–78,:437–479` fixtures construct the
full ControlledSearchWorkflow, so their existing full-module green state
cannot be claimed after the required constructor changes without the actual
workflow/composition integration. Name any intentionally unavailable integration
gate in the stage report. Follow with mandatory dependency threading,
repository/source writers, real start/decision/completion awaits, and upgraded
workflow fixtures before claiming production construction or producer coverage.

The proposed cancellation/identity/retry/replacement cases otherwise provide a
plausible TDD sequence. Missing-API RED is only prerequisite evidence; later
behavioral RED and real UoW barriers are still required. Source inspection alone
does not establish passing tests, runtime correctness or production readiness.
