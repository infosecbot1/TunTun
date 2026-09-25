# Action-backed child memory decision evidence Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans after root's exact source/lane release. Use superpowers:test-driven-development for each behavior change and superpowers:verification-before-completion before freeze. Steps use checkbox syntax.

**Goal:** Persist the authentic child guardian's approve/edit-approve/reject decision for the underlying memory request in the same transaction as its actual memory transition.

**Architecture:** Add one synchronous service-owned semantic writer over the accepted evidence port and signer. The actual child decision service calls it in its existing persistence callback, after successful source/result mutation and before returning. Production injects the existing same-key evidence repository and signer; the action coordinator continues to write the separate action acceptance event and own the transaction.

**Tech Stack:** Existing Python 3.12, protocols, dataclasses, pytest, SQLCipher private fixtures, frozen approval evidence and real child/auth services. No dependencies or migrations.

## Global Constraints

- DESIGN ONLY: no source/test/import/collection/SQL execution is authorized by this document. Root must preserve exact beforecopies and release the mutable graph and sole SQL lane after Task4 freezes.
- Controlling contract is `owner-approval-history-next-boundaries.md`, current frozen evidence/port/repository, and `owner-approval-memory-event-source-map.md`; historical notes calling direct decisions unresolved are superseded.
- This slice is action-backed child decisions only. Direct non-child consumed-context/writer integration and all subject/consent/profile closures remain mandatory subsequent slices. Do not silently restrict whole history support to this slice.
- No public fields/routes, schema, policy, authority, retention, decryption, provider behavior, new transaction owner, factory, or implicit commit.
- Mandatory semantic dependency; no default/optional/no-op writer, guessed request commitment, synthetic success authority, or raw event construction by the child mutation owner.
- Preserve every existing child/current guardian/consent/original-kind/parameter/source/version/result check and its order. Review actor is the current guardian, **not** the underlying request actor (normally the child).
- Cause is fixed `memory_decision`; deciding action ID is the actual distinct action proposal ID; claim/receipt/enrollment are null. `reviewed_at` is the actual existing transition `now`; `grant_consumed_at` is the real checked consumed context's original time. Never replace either with the other or with a replay clock/grant.
- Format0 remains unbackfilled; selected format1 missing/malformed/conflicting evidence fails the caller transaction. Existing event first-slot/strict replay rules remain authoritative.
- No Git/install/network/live/credential/robot operations. Apply_patch for edits after release. No source/test edits during consuming gates. Root handles independent review and final shared acceptance.

## Exact ownership / constructor inventory

Create:

1. `apps/core/src/tuntun_core/services/memory/approval_history.py` — `ActionBackedMemoryApprovalHistoryPort` and `ActionBackedMemoryApprovalHistory` only.
2. `tests/unit/memory/test_approval_history.py` — pure semantic writer tests; no conftest/auth substitutes.

Modify:

3. `apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py` — mandatory keyword dependency and two synchronous insertion points.
4. `apps/core/src/tuntun_core/bootstrap/action_memory.py` — instantiate writer using already-constructed `approval_evidence` and `approval_commitments`.
5. `tests/integration/memory/test_child_memory_decisions.py` — real production fixture tests, preserving existing cases and fixture definitions elsewhere.

Only one current `SqlChildMemoryDecisionService(...)` constructor exists: `bootstrap/action_memory.py:686`. `child_runtime` is imported from `test_child_memory_proposal_authority.py:97` and builds actual identity/action runtime at lines185–214; it needs no source change. `LocalMemoryProposalService` direct fixtures do not construct the child service and are outside this slice. Recheck this symbol inventory before source edits; any new site needs exact release. Do not edit active Task4 local.py/container.py or accepted evidence/port/domain/repository.

## Frozen semantic interface

Consumes existing `ApprovalEventEvidencePort.require_existing_request_in_tx(tx, *, key, household_id)` and `put_decision_in_tx(tx, value)`, plus exact `ApprovalEvidenceCommitments.seal_request`. The first API authenticates source/request metadata for both pending and decided source states, so it is valid after the actual transition; it returns None only for canonical legacy. The second authenticates both event slots and enforces exact retry equality and closure conflict. No new repository interface is needed.

Produces:

```python
class ActionBackedMemoryApprovalHistoryPort(Protocol):
    def record_action_backed_memory_decision_in_tx(
        self, tx: UnitOfWorkProtocol, *, key: ApprovalRequestKey,
        household_id: UUID, decision: Literal["approved", "rejected"],
        actor_subject_id: UUID, reviewed_at: datetime,
        grant_consumed_at: datetime, grant_id: UUID, decision_action_id: UUID,
    ) -> None: ...

class ActionBackedMemoryApprovalHistory:
    def __init__(
        self, *, evidence: ApprovalEventEvidencePort,
        commitments: ApprovalEvidenceCommitments,
    ) -> None:
        if type(commitments) is not ApprovalEvidenceCommitments:
            raise TypeError("exact approval commitments required")
        self._evidence = evidence
        self._commitments = commitments
```

The operation validates closed scalar input even for legacy before port invocation: exact ApprovalRequestKey + `__post_init__`, memory namespace; exact UUID for household/actor/grant/action; distinct action versus memory request ID; exact string decision in approved/rejected; exact datetime values with aware zero UTC offset; grant time <= review time. Do not add an arbitrary positive-UUID constraint or equate actor with signed request.actor/target. Revalidate the returned exact ApprovalRequestEvidence and key/household identity before commitment derivation. Require `request.created_at <= reviewed_at < request.expires_at`. Original-grant chronology uses the established child authority checks and frozen evidence grammar; do not copy a new direct-path freshness policy into this helper.

Complete method algorithm after scalar validation:

```python
request = self._evidence.require_existing_request_in_tx(
    tx, key=key, household_id=household_id
)
if request is None:
    return
if type(request) is not ApprovalRequestEvidence:
    raise TypeError("exact approval request required")
request.__post_init__()
if request.key != key or request.household_id != household_id:
    raise PermissionError("memory approval request mismatch")
if not request.created_at <= reviewed_at < request.expires_at:
    raise PermissionError("memory approval review interval invalid")
value = ApprovalDecisionEvidence(
    key=key, household_id=household_id,
    request_commitment=self._commitments.seal_request(request).commitment,
    decision=decision, cause="memory_decision", actor_subject_id=actor_subject_id,
    reviewed_at=reviewed_at, grant_consumed_at=grant_consumed_at,
    grant_id=grant_id, decision_action_id=decision_action_id,
    claim_id=None, receipt_id=None, enrollment_id=None,
)
self._evidence.put_decision_in_tx(tx, value)
```

Scalar validation code should use public exact types, not import private frozen `_time`/`_require` helpers:

```python
if type(key) is not ApprovalRequestKey:
    raise TypeError("exact memory request key required")
key.__post_init__()
if key.namespace != "memory":
    raise ValueError("memory request namespace required")
if any(type(value) is not UUID for value in
       (household_id, actor_subject_id, grant_id, decision_action_id)):
    raise TypeError("exact decision UUIDs required")
if decision_action_id == key.request_id:
    raise ValueError("distinct deciding action required")
if type(decision) is not str or decision not in ("approved", "rejected"):
    raise ValueError("human memory decision required")
for value in (reviewed_at, grant_consumed_at):
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise ValueError("UTC decision time required")
if grant_consumed_at > reviewed_at:
    raise ValueError("decision precedes grant consumption")
```

## Task 1: Pure semantic writer with actual signer

- [ ] Preserve five paths/baselines, verify dependencies frozen; create unit tests before implementation. Use `tests.unit.actions.test_approval_evidence.memory()` and `.signer()` as real exact fixtures. Use a narrow scripted evidence port to check transaction/read/write arguments, not an authentication fake. No SQL imports.
- [ ] Minimal production callable scaffold may raise NotImplementedError in the actual method; run the positive test to establish callable behavioral RED, not ModuleNotFoundError. No successful placeholder remains.
- [ ] Implement the protocol, constructor, input validation and method above. Run exact unit module GREEN.

Executable positive unit witness (the scripted port is a storage interaction witness, not real authentication):

```python
class _Storage:
    def __init__(self, tx, request):
        self.tx, self.request, self.writes = tx, request, []

    def require_existing_request_in_tx(self, tx, *, key, household_id):
        assert tx is self.tx
        assert key == self.request.key and household_id == self.request.household_id
        return self.request

    def put_decision_in_tx(self, tx, value):
        assert tx is self.tx
        self.writes.append((tx, value))

    def __getattr__(self, name):
        raise AssertionError(f"unexpected storage operation: {name}")

def test_guardian_differs_from_child_and_original_time_is_retained():
    request = evidence_support.memory()
    tx = object()
    storage = _Storage(tx, request)
    signer = evidence_support.signer()
    service = ActionBackedMemoryApprovalHistory(evidence=storage, commitments=signer)
    guardian, grant, action = UUID(int=91), UUID(int=92), UUID(int=93)
    consumed = request.created_at + timedelta(seconds=1)
    reviewed = consumed + timedelta(seconds=2)
    service.record_action_backed_memory_decision_in_tx(
        tx, key=request.key, household_id=request.household_id, decision="approved",
        actor_subject_id=guardian, reviewed_at=reviewed, grant_consumed_at=consumed,
        grant_id=grant, decision_action_id=action,
    )
    [(actual_tx, value)] = storage.writes
    assert actual_tx is tx and guardian != request.actor_subject_id
    assert value == ApprovalDecisionEvidence(
        request.key, request.household_id, signer.seal_request(request).commitment,
        "approved", "memory_decision", guardian, reviewed, consumed, grant, action,
        None, None, None,
    )
    assert signer.open_decision(signer.seal_decision(value)) == value
```

Required matrix: approved/rejected; actual differing guardian/child; version retained; exact legacy None/no write; read/write failures propagate same object; invalid scalar/frozen-model bypass inputs before read; wrong returned key/household/type before write; review just-before creation/equal expiry/after expiry denied; exact creation and just-before expiry accepted; grant after review denied; three null support fields fixed. Same-fact retry sends exactly the same immutable value, not a newly sampled timestamp; changed-grant/time replay must be rejected by a strict scripted slot, with actual storage replay separately witnessed below. No clock is injected.

Command: `.venv/bin/python -m pytest --noconftest tests/unit/memory/test_approval_history.py -q --tb=short`.

## Task 2: Real child service and production wiring

- [ ] Before wiring, add the connected positive test below to the owned integration module and run it: actual coordinator succeeds but underlying memory event is absent. That missing row is the intended genuine production RED. Fix fixture errors separately, never count them as RED.
- [ ] Add required `history: ActionBackedMemoryApprovalHistoryPort` keyword to SqlChildMemoryDecisionService; store `_history`. Add this local helper in `decide_in_uow` before `persist`, closing over already-revalidated exact auth/action/command/now:

```python
def record_decision(tx: UnitOfWorkProtocol, decision: Literal["approved", "rejected"]) -> None:
    assert exact_auth.subject_id is not None and exact_auth.grant_id is not None
    self._history.record_action_backed_memory_decision_in_tx(
        tx, key=ApprovalRequestKey("memory", command.proposal_id, command.expected_version),
        household_id=action.binding.household_id, decision=decision,
        actor_subject_id=exact_auth.subject_id, reviewed_at=now,
        grant_consumed_at=exact_auth.consumed_at, grant_id=exact_auth.grant_id,
        decision_action_id=draft.proposal_id,
    )
```

- [ ] Reject branch: call `record_decision(tx, "rejected")` immediately after `_update_proposal_status` and before return. Approve/edit branch: call `record_decision(tx, "approved")` after `_insert_record_authority` and `_update_proposal_status`, before return. Do not add an await/run_sync inside `persist`; the same tx already owns memory/result/authority writes. Existing audit remains after the callback, same outer UoW.
- [ ] Wire only actual constructor in action_memory.py:

```python
history=ActionBackedMemoryApprovalHistory(
    evidence=approval_evidence, commitments=approval_commitments
),
```

Do not confuse MemoryChildAuthorityCommitments (original child content authority) with ApprovalEvidenceCommitments (history signer). Both remain necessary. No raw root extraction or later runtime reference.

## Task 3: Real transaction, time, failure and replay evidence

Reuse `child_runtime` (both k2/n1), `_prepare`, `_contents` and `_make_current_owner` in the owned module. `_prepare` stages real signed memory/action requests and uses a credential-boundary seeded passkey grant; real consume/HMAC/current authority/coordinator are exercised, but this fixture is not actual WebAuthn ceremony proof. Preserve that qualification.

Add these exact helpers (import the frozen evidence classes, PrivateCommitmentService and `tests.identity_support.task1_test_identity_keys`). No unsigned decoding or guessed commitment:

```python
def _memory_event_rows(h, proposal_id):
    with h.engine.connect() as tx:
        return tuple(tuple(row) for row in tx.exec_driver_sql(
            "SELECT request_id,request_version,record_kind,payload,key_id,mac "
            "FROM memory_approval_event_evidence WHERE request_id=? ORDER BY record_kind",
            (str(proposal_id),),
        ))

def _open_memory_decision(row):
    request_id, version, kind, payload, key_id, mac = row
    assert kind == "decision"
    signer = ApprovalEvidenceCommitments(
        PrivateCommitmentService(task1_test_identity_keys().action_parameters)
    )
    value = signer.open_decision(SealedApprovalEvidence(
        payload, CommitmentValue("HMAC-SHA-256", key_id, mac)
    ))
    assert value.key == ApprovalRequestKey("memory", UUID(request_id), version)
    return value
```

Initial connected RED/GREEN test body:

```python
@pytest.mark.asyncio
async def test_child_review_writes_underlying_signed_memory_decision(child_runtime):
    h = child_runtime
    staged, grant, _, proposal = await _prepare(h)
    await h.runtime.action_mutations.execute(staged.proposal_id, grant)
    rows = _memory_event_rows(h, proposal.proposal_id)
    assert len(rows) == 1
    event = _open_memory_decision(rows[0])
    assert event.key == ApprovalRequestKey("memory", proposal.proposal_id, 1)
    assert event.cause == "memory_decision" and event.decision == "approved"
    assert event.actor_subject_id == h.guardian_id != proposal.subject_id
    assert event.decision_action_id == staged.proposal_id != proposal.proposal_id
    assert event.grant_id == grant
    assert event.claim_id is event.receipt_id is event.enrollment_id is None
```

- [ ] Parameterize approve/edit/reject and create/replace using existing six-kind/replacement setup. Retain exact version, source decided_at/decided_by_subject_id/decision_grant_id, child result and authenticated authority assertions. Independently open both memory decision and action acceptance: same guardian/grant/original consumed time; separate request commitments, actual distinct action ID; action reviewed time remains consumption while memory reviewed time is transition.
- [ ] Differing-time witness: temporarily wrap the actual LocalAuthenticationService.consume_in_uow on its class. Await original, retain exact returned context, advance `h.clock.current` by one second, return that unchanged context. Existing child service samples `now` after coordinator consume. Restore wrapper in finally/monkeypatch cleanup; assert actual persisted grant time < memory decided_at/reviewed_at and exact equality to captured authentic fields. No fake consumed-context verifier and no post-hoc event/time SQL mutation.
- [ ] Canonical legacy memory request: before action execution legally delete its request evidence and set its marker0 (no event exists). Actual decision executes with no memory backfill; action format1 event remains normal. Missing marker1 request, bad MAC, crosslinked real envelope, source metadata drift and preexisting valid closure all deny and roll back the actual mutation. No FK disabling/global orphan invention.
- [ ] Event insertion failure: SQLAlchemy before_cursor_execute listener on `INSERT INTO memory_approval_event_evidence`, after actual consumed grant and source/result writes; raise one sentinel RuntimeError. Snapshot full rows before execution and require exact equality after rollback for this fixed table list: `memory_proposals`, `memory_records`, `memory_proposal_child_authorities`, `memory_record_child_authorities`, `action_proposals`, `action_receipts`, `authentication_grants`, `action_approval_request_evidence`, `action_approval_event_evidence`, `memory_approval_request_evidence`, `memory_approval_event_evidence`, `audit_receipts`, `audit_segments`. Use `tuple(sorted((tuple(row) for row in tx.exec_driver_sql(f"SELECT * FROM {table}")), key=repr))` with only these test constants (no dynamic user table identifier). Child immutable record history is the multiple-version authority table, not an invented memory_history table. Include approve and reject, with an in-transaction positive observation of changed source status and consumed grant before injecting. Listener removed in finally.
- [ ] Cancellation: wrap the real `uow.run_sync` only through a narrow test adapter or actual AsyncUnitOfWork class method that awaits original callback and then gates **only after the real memory event appears**, before returning to the child service. Start execute under finally-owned task/waiter, wait for gate or early task completion with timeout, cancel task, join in finally, then compare the same complete baseline. Do not raise CancelledError on the worker thread as a substitute for actual task cancellation; no private ownership context patch or factory change.
- [ ] Exact replay: first real coordinator execution commits both events. Issue a distinct valid credential-boundary grant for the same staged action using the existing real authentication.start + grant insertion pattern from `_prepare` (extract that existing block into a local helper within this owned test file if needed). Replay returns identical receipt, consumes retry grant, does not call child provider again, and leaves both event byte tuples unchanged. Direct repeat of child.decide_in_uow on a decided source still fails pending admission; do not change it into a new replay authority. Low-level semantic identical original facts are idempotent via real repository; changing original time/grant/decision conflicts and preserves first bytes.
- [ ] Later actual audit failure/cancellation must roll back the memory event together with all existing writes. Preserve existing test_fault_after_observed_consumption_rolls_back_every_write and add event-table assertions, not weaken its positive controls.

The existing coordinator's retained-receipt branch authenticates its original **action** acceptance and does not re-enter the memory decision writer. This slice promises original underlying bytes remain unchanged, not a new read-time memory-history admission on every action replay. Full history reader authentication remains its separate mandatory boundary; do not add a second semantic mutation on replay.

## Exact gates / review and freeze

- [ ] Run each focused RED to terminal before implementation; then focused GREEN and full owned unit/integration modules. Correct only named paths; if fixture construction needs an external change, stop for exact release.
- [ ] Freeze all five paths before consuming final gates; root coordinates the sole SQL lane and active Task4 graph. Sequential final commands:

```sh
.venv/bin/python -m pytest --noconftest tests/unit/memory/test_approval_history.py -q --tb=short
.venv/bin/python -m pytest tests/integration/memory/test_child_memory_decisions.py tests/integration/memory/test_child_memory_proposal_authority.py -q --tb=short
.venv/bin/python -m pytest tests/integration/storage/test_owner_memory_mutations.py tests/integration/actions/test_owner_approval_action_history.py tests/contract/test_dependency_direction.py -q --tb=short
.venv/bin/ruff check apps/core/src/tuntun_core/services/memory/approval_history.py apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py apps/core/src/tuntun_core/bootstrap/action_memory.py tests/unit/memory/test_approval_history.py tests/integration/memory/test_child_memory_decisions.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/memory/approval_history.py apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py apps/core/src/tuntun_core/bootstrap/action_memory.py tests/unit/memory/test_approval_history.py tests/integration/memory/test_child_memory_decisions.py
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-child-memory-history-mypy apps/core/src/tuntun_core/services/memory/approval_history.py apps/core/src/tuntun_core/adapters/sqlcipher/child_memory_decisions.py apps/core/src/tuntun_core/bootstrap/action_memory.py
```

- [ ] Record full commands, actual counts/errors/warnings, same-handle terminal results, five hashes/beforecopy comparison, test-fixture qualifications and any concrete blockers in `owner-approval-child-memory-event-report.md`. No completion claim from authored tests or missing-import RED.
- [ ] Independent spec + quality review and root fresh gates are required. No commits/source promotion by the implementer. Direct writer and closure slices require later exact manifests and may not be declared complete here.

## Self-review / concrete risks

No missing evidence field or new repository API was found: current frozen model already distinguishes memory_decision/direct_memory_decision and original grant time, and accepts guardian different from original child actor. Existing authenticated request reader accepts decided source status; insertion validates both slots and chronology. Source-map line numbers predate some accepted Task2 work, but exact constructor inventory remains one.

Risks to handle, not product blockers: credential-boundary fixture is not WebAuthn proof; cancellation must cancel the owning asyncio task outside worker; rejection has no memory result row but still needs a decision; replacement target version is not request version; exact old grant time must survive retry; malformed selected evidence must never commit source-only success. Rollback tests need the specified in-transaction positive observations rather than treating empty tables as positive evidence. No source/test edit, import, collection, SQL, or test run was performed while drafting this brief.
