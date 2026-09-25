# Owner approval action-event implementation brief

> **For agentic workers:** REQUIRED SUB-SKILL: use
> `superpowers:test-driven-development` for every behavior change and
> `superpowers:verification-before-completion` before any freeze claim. Execute
> the tasks below only after root grants the named source ownership and confirms
> every accepted C2/event-storage/history dependency is frozen.

**Status (2026-09-22):** all four bounded tasks ACCEPTED SOURCE/OFFLINE through
their explicit release briefs and independent reviews; see integrated-root-final
and its exact30path manifest. Root631+16+32 integrated tests pass. This is not
approval GET, memory-event integration, installed/home or full Phase1 acceptance.
Standing Git/install/network/provider/live-system restrictions remain.

**Goal:** install the mandatory format-1 accepted-action semantic writer and
original-event replay verifier in the real action coordinator, close matching
pending action requests during actor-generation revocation, and carry the real
repository-generated enrollment ID through local identity execution into the
same-transaction signed event.

**Architecture:** services depend on a mandatory service-owned history protocol,
never on SQL classes. A concrete semantic service uses the frozen low-level event
port plus the frozen pure signer; the SQL actor-closure implementation additionally
performs the one bounded source selection in the existing worker transaction.
Local providers return a narrow internal execution result, while all public action
receipt/coordinator APIs remain unchanged.

**Tech stack:** Python 3.12, frozen Pydantic action contracts, async caller-owned
UoWs, SQLAlchemy driver SQL over private synthetic SQLCipher, and the accepted
`ApprovalEvidenceCommitments` / `ApprovalEvidenceRepository` boundaries.

## Controlling authority and non-negotiable constraints

- Formal Task 3 in `.superpowers/sdd/owner-approval-read-plan-draft.md`,
  `.superpowers/sdd/owner-approval-action-event-hooks-root-adjudication.md`, and
  `.superpowers/sdd/owner-approval-enrollment-result-hook.md` control this task.
- The accepted event storage, pure evidence grammar, pure history verifier, and
  current mutation authority remain unchanged unless a later root handoff names
  an exact corrective path. Do not edit them merely for convenience.
- Format 0 preserves existing execution/replay/revocation behavior and receives no
  retroactive event. Format 1 with missing, malformed, cross-bound or contradictory
  request/decision evidence fails before new consumption, provider I/O or mutation.
- There is no optional/default/no-op/always-success history dependency. Every real
  and test coordinator/handler constructor supplies an explicit implementation.
- The semantic writer fixes `decision="approved"`, `cause="accepted_action"`, and
  `decision_action_id=proposal.proposal_id`; callers cannot choose them.
- Original acceptance time is exactly `AuthContext.consumed_at`. Do not sample a
  clock, use receipt/claim timestamps, reload an arbitrary grant timestamp, or
  replace it with a retry grant.
- The initial external event is written after the exact pending claim exists and
  before the caller commits prepared `external_pending`. It has the exact claim ID,
  `receipt_id=None`, and stays immutable through dispatch/finalization/failure.
- Local event insertion follows exact receipt persistence and proposal execution,
  before receipt audit/return, in the same UoW.
- Later pending/sent/ambiguous/succeeded/finalizer/replay paths authenticate and
  require the original event. They do not write a second event or fill its receipt.
- Actor revocation keeps current local authority mutation, current-generation
  admission and claim disposal unchanged. `through_generation` retains the existing
  exact `int >= 1` domain; do not add a JavaScript-safe upper bound.
- No public schema, DTO, client, endpoint, current authorization, retention, private
  body read, grant policy or transaction owner changes are part of this task.
- No invented enrollment ID: only `EnrollmentService.request_in_uow`'s exact
  returned `EnrollmentSession.id` may populate the signed field.

## Locked file decomposition

Root should capture beforecopies/hashes and grant ownership for this exact set
before execution. If another direct constructor is found, stop and request an
explicit manifest expansion rather than adding a default.

**Create:**

- `apps/core/src/tuntun_core/services/actions/approval_history.py` — service-owned
  semantic protocol and accepted-action service.
- `apps/core/src/tuntun_core/services/actions/local_execution.py` — exact internal
  `LocalActionExecution` carrier.
- `apps/core/src/tuntun_core/services/actions/providers/identity.py` — real identity
  enrollment/cancellation local provider.
- `apps/core/src/tuntun_core/adapters/sqlcipher/approval_action_history.py` — bounded
  SQL actor-closure selector implementing the service-owned closure protocol.
- `tests/unit/actions/test_approval_history.py` — pure semantic service RED/GREEN.
- `tests/unit/actions/test_identity_provider.py` — exact provider/result mapping.
- `tests/integration/actions/test_owner_approval_identity_history.py` — real
  enrollment ID, rollback and detached-association production witness.

**Modify:**

- `apps/core/src/tuntun_core/services/actions/approval_evidence_port.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py`
- `apps/core/src/tuntun_core/services/actions/executor.py`
- `apps/core/src/tuntun_core/services/auth/local.py`
- `apps/core/src/tuntun_core/bootstrap/action_memory.py`
- `apps/core/src/tuntun_core/bootstrap/container.py`
- `tests/integration/actions/test_owner_approval_action_history.py` (already authored,
  static-only; first execution must produce behavioral RED)
- `tests/unit/actions/test_coordinator.py`
- `tests/unit/actions/test_external_coordinator.py`
- `tests/integration/actions/test_external_execution.py`
- `tests/unit/identity/test_subject_revocation.py`
- `tests/integration/storage/test_production_owner_passkeys.py`

The real owner-memory runtime used by the authored local test should require no
special test hook because it consumes production composition. If constructor
fallout proves otherwise, request only the exact fixture path from root.

## Frozen interfaces produced by this task

### 1. Authenticated original-event repository read

Extend `ApprovalEventEvidencePort` with exactly these two methods and type alias:

```python
type ExistingApprovalDecision = tuple[
    ApprovalRequestEvidence,
    ApprovalDecisionEvidence,
]

class ApprovalEventEvidencePort(ApprovalRequestEvidencePort, Protocol):
    # Existing four put decision/closure methods remain unchanged.

    def require_existing_decision_in_tx(
        self,
        tx: UnitOfWorkProtocol,
        *,
        key: ApprovalRequestKey,
        household_id: UUID,
    ) -> ExistingApprovalDecision | None: ...

    async def require_existing_decision_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        *,
        key: ApprovalRequestKey,
        household_id: UUID,
    ) -> ExistingApprovalDecision | None: ...
```

Contract:

- `None` means only a canonical marker-0 source with no request/event evidence.
- Marker 1 requires one authenticated request and exactly one authenticated
  decision. Missing decision, bad MAC, wrong purpose/key/namespace/version,
  cross-linked request commitment, duplicate/opposite-slot corruption, or parent
  mismatch raises. A closure may coexist but cannot substitute for a decision.
- The returned pair is the exact authenticated owning request and immutable
  original decision. It never reconstructs from source scalars.
- The async method performs one `run_sync` primitive snapshot load and reconstructs,
  opens and validates outside the worker. Do not return dataclasses from the
  callback or call the synchronous method inside `run_sync`.
- Refactor the existing private snapshot/event parsing rather than adding a second
  looser parser. Existing insert/retry semantics stay byte-for-byte equivalent.

This is the minimum repository addition required for replay. A method returning
only the decision would force a second potentially divergent request load and
would prevent the semantic service from checking signed actor/action ownership.

### 2. Mandatory semantic history protocol and implementation

Create `services/actions/approval_history.py` with:

```python
class AcceptedActionApprovalHistoryPort(Protocol):
    async def record_accepted_action_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        *,
        proposal: StagedActionProposal,
        auth: AuthContext,
        claim_id: UUID | None,
        receipt_id: UUID | None,
        enrollment_id: UUID | None,
    ) -> None: ...

    async def require_accepted_action_in_uow(
        self,
        uow: AsyncUnitOfWorkProtocol,
        *,
        proposal: StagedActionProposal,
        claim_id: UUID | None,
        receipt_id: UUID | None,
    ) -> None: ...


class ActionApprovalClosurePort(Protocol):
    def close_pending_actor_requests_in_tx(
        self,
        tx: UnitOfWorkProtocol,
        *,
        household_id: UUID,
        actor_subject_id: UUID,
        through_generation: int,
        closed_at: datetime,
    ) -> None: ...
```

The concrete `AcceptedActionApprovalHistory` constructor is mandatory:

```python
def __init__(
    self,
    *,
    evidence: ApprovalEventEvidencePort,
    commitments: ApprovalEvidenceCommitments,
) -> None: ...
```

It performs no SQL and owns no transaction. Both methods require exact frozen
`StagedActionProposal`/`AuthContext` models and validate their exact binding.
For `record_accepted_action_in_uow`:

1. derive `ApprovalRequestKey("action", proposal.proposal_id, 1)` and exact
   household from the staged proposal;
2. call the existing authenticated request read;
3. return only when it reports canonical format 0;
4. require the signed request key/household/action/actor/generation and retained
   proposal binding to agree, and require exact non-null `auth.grant_id`, matching
   binding/actor, and `auth.consumed_at`;
5. enforce exactly one of claim/receipt, external enrollment null, and
   `identity.enroll` iff enrollment ID is non-null on local receipt acceptance;
6. derive the request commitment using the injected pure commitments service,
   construct the fixed approved event with original grant/time, and call the
   existing low-level `put_decision_in_uow`.

For `require_accepted_action_in_uow`, call the new pair read. Return only for
canonical format 0. For format 1 require fixed cause/decision/self action ID,
request actor equality, exact claim/receipt shape supplied by the current retained
workflow, and enrollment presence iff the authenticated request action is
`identity.enroll`. Do not accept a current/retry grant argument; the signed event's
original grant/time are deliberately not caller-selectable.

### 3. Internal local result

Create `services/actions/local_execution.py`:

```python
@dataclass(frozen=True, slots=True)
class LocalActionExecution:
    receipt: ActionReceipt
    enrollment_id: UUID | None

    def __post_init__(self) -> None:
        if type(self.receipt) is not ActionReceipt:
            raise TypeError("exact action receipt required")
        if self.enrollment_id is not None and type(self.enrollment_id) is not UUID:
            raise TypeError("exact enrollment id required")
```

`ActionExecutor.prepare_in_uow` changes internally to
`LocalActionExecution | PreparedExternalExecution`. Existing local providers may
still return plain exact `ActionReceipt`; normalize those to
`LocalActionExecution(validated_receipt, None)`. If a provider returns the carrier,
validate its receipt exactly, then require non-null enrollment only for exact
`IdentityActionDraft(action_name="identity.enroll")`; every other local action,
including cancellation, requires null. `_ExecutorPort` changes accordingly.
`ActionMutationCoordinator.execute_in_uow` still publicly returns only
`ActionReceipt | PreparedExternalExecution` after extracting the carrier.

## Task 1 — low-level read and semantic service (TDD)

- [x] Add unit REDs in `test_approval_history.py` for local/external event field
  mapping, format-0 skip, marker-1 missing/bad failure, wrong actor/action/binding,
  exact enrollment shape, and replay that preserves original grant/time without
  accepting a retry grant.
- [x] Add storage REDs beside the accepted event-storage tests for the new paired
  read: canonical legacy returns `None`; valid pair returns exact models; missing,
  bad-MAC, cross-request and closure-only marker-1 rows fail. Assert the async
  wrapper uses one worker snapshot and no write.
- [x] Run only those named tests and record behavioral RED at the real callable,
  not import/fixture failure.
- [x] Extend the port/repository and implement `AcceptedActionApprovalHistory` as
  specified. Reuse the accepted opener/checker and constant-time commitment checks.
- [x] Run focused GREEN, strict mypy for the changed service/adapter sources,
  dependency-direction tests, Ruff and format.

Expected command shape:

```sh
.venv/bin/pytest tests/unit/actions/test_approval_history.py tests/integration/storage/test_owner_approval_event_storage.py -q --tb=short
.venv/bin/pytest tests/contract/test_dependency_direction.py -q --tb=short
```

Freeze the service interface and repository read before Task 2 begins.

## Task 2 — coordinator record/require placement and real action history

Inject `history: AcceptedActionApprovalHistoryPort` as a required keyword into
every `ActionMutationCoordinator` constructor.

- [x] First run the already-authored
  `test_owner_approval_action_history.py` against real composition. Its genuine RED
  must be missing semantic integration, not a stale fixture constructor.
- [x] In the new local branch, after exact receipt `add_or_get_exact`, exact receipt
  validation and `mark_executed`, call `record_accepted_action_in_uow` with
  `claim_id=None`, exact receipt ID, and carried enrollment ID; then perform the
  existing receipt audit. Writer/audit failure remains in the caller's UoW.
- [x] In the newly created external claim branch, after the exact pending claim is
  reloaded/validated and before prepared audit/return, call record with exact claim,
  `receipt_id=None`, `enrollment_id=None`. If `claim_created` is false, require the
  original instead of recording.
- [x] In the early existing pending/sent/ambiguous claim branch of
  `execute_in_uow`, require the original claim-bound event before returning
  `PreparedExternalExecution`. Do not consume or substitute a different grant.
- [x] In the existing-receipt branch, determine the exact retained succeeded claim
  when present. Require external history as claim-bound/receipt-null; require local
  history as claim-null/exact-receipt. Perform this before current retry-grant
  consume/require logic.
- [x] In `complete_post_commit`, authenticate the original claim-bound event after
  exact claim/proposal load and before any state fast-return, disposal, commit or
  provider I/O. This includes pending, sent, ambiguous, succeeded, cancelled and
  settled retained claims.
- [x] Re-require that same immutable claim-bound event at the start of
  `_finalize_external_in_uow`, after exact locked claim/proposal/auth association
  and before storing receipt or mutating claim/proposal. This closes the separate
  transaction window between pre-dispatch verification and finalization.
- [x] Never record in the external finalizer. Its later receipt remains mutable
  support; the signed original event keeps `receipt_id=None`.
- [x] Preserve all existing receipt/claim/current-authority/policy/audit/result
  checks and commit ordering. History verification adds no provider calls and no
  commit.

Required test extensions:

- Every direct unit coordinator constructor gets a strict recorder/verifier fake;
  assert exact order and arguments, no permissive default.
- Local first execution/rollback, local replay with a different valid grant,
  external pre-dispatch commit/rollback/cancellation, pending same-grant resume,
  succeeded replay, corrupted/missing original event, ambiguous/failure/cancelled
  retention, durable receipt recovery and authority-lost self-delete recovery.
- Provider-call counts prove missing/bad format-1 evidence fails before I/O.
- Format 0 executes/replays with zero event backfill.
- The real local memory provider test authenticates the signed event; tests never
  call `put_decision*` themselves.

Commands:

```sh
.venv/bin/pytest tests/unit/actions/test_coordinator.py tests/unit/actions/test_external_coordinator.py -q --tb=short
.venv/bin/pytest tests/integration/actions/test_owner_approval_action_history.py tests/integration/actions/test_external_execution.py -q --tb=short
```

Freeze executor/coordinator/history interfaces before Task 3.

## Task 3 — identity local provider and exact enrollment result (independent subordinate)

This is a separately reviewable subordinate task, but the action-event increment
is incomplete until it is accepted and integrated. It may begin after
`LocalActionExecution` freezes; it must not be silently deferred.

`services/actions/providers/identity.py` defines:

```python
class EnrollmentActionServicePort(Protocol):
    async def request_in_uow(
        self, uow: IdentityUnitOfWork, command: RequestEnrollment,
        auth: AuthContext,
    ) -> EnrollmentSession: ...

    async def cancel_in_uow(
        self, uow: IdentityUnitOfWork, command: CancelEnrollment,
        auth: AuthContext,
    ) -> EnrollmentSession: ...


class IdentityLocalActionProvider:
    provider_name = "identity"
    action_names = frozenset({"identity.enroll", "identity.enrollment.cancel"})
```

The provider receives the real `EnrollmentService` through the protocol and the
existing `ActionReceiptFactoryPort`. It closes the exact
`ValidatedActionProposal`; requires exact `IdentityActionDraft`, scope and binding;
maps enroll to `RequestEnrollment` (including exact `Modality(draft.modality)`) and
cancel to `CancelEnrollment`; calls only
the corresponding `*_in_uow`; and validates the returned exact
`EnrollmentSession` against household, subject, modality/state and requested or
cancelled ID. It returns `LocalActionExecution(receipt, session.id)` only for
enroll and `(receipt, None)` for cancel. It never calls the committing
`EnrollmentMutationCoordinator` and never infers an ID from subject/grant.

Production `action_memory.py` registers this provider with
`identity_services.enrollments` and the existing production receipt factory before
registry sealing. No new factory or transaction is created.

Tests:

- pure exact mapping and malformed result rejection for both actions;
- a real SQLCipher owner-passkey/child-profile/current FACE-consent enrollment
  action through the actual coordinator;
- after commit, signed event enrollment ID equals the exact inserted
  `enrollment_sessions.id`, whose `auth_receipt_id` equals the original grant;
- a transaction-local failing event-insert trigger rolls back enrollment, grant
  consumption, receipt, proposal execution, requested audit and event, with
  failure-safe trigger/factory cleanup;
- a second legitimate same-subject enrollment plus controlled detached
  `auth_receipt_id` corruption proves later selection uses the signed exact ID and
  cannot substitute subject/grant equivalence. The future history selector owns
  final detection; this task must at least prove the writer emitted the exact ID.

Commands:

```sh
.venv/bin/pytest tests/unit/actions/test_identity_provider.py tests/integration/actions/test_owner_approval_identity_history.py -q --tb=short
```

## Task 4 — actor-generation closure in the existing revocation transaction

Create `SqlActionApprovalClosureWriter` in
`adapters/sqlcipher/approval_action_history.py`, injected with the exact accepted
repository and pure commitments service. It implements only the service-owned
`ActionApprovalClosurePort`.

Its one bounded query selects exact action ID/household/actor/generation (action
request version is the existing canonical constant `1`; there is no proposal
version column)
for the supplied household+actor, `status='pending'`,
`approval_evidence_format=1`, and generation `<= through_generation`. For every
row it calls the synchronous authenticated request read, verifies all selected
fields against the signed request, derives the exact request commitment, and calls
the existing `put_closure_in_tx` with fixed `subject_revoked`, actor `None`, and
the supplied UTC time. Format-0 rows are excluded without backfill. A selected
format-1 row with missing/bad/conflicting evidence fails the transaction. Existing
first decision/closure preservation stays delegated to accepted event storage.

Change `ActionAuthoritySubjectRevocationHandler` to require the closure port.
Validate exact UUIDs, UTC `now`, and exact `int >= 1`; keep the existing public
`reason` parameter but leave it unused as today and never sign it as a
caller-chosen cause. Use one
`run_sync` callback:

```python
def revoke_and_close(tx: UnitOfWorkProtocol) -> None:
    _revoke_local_auth_authorities(
        tx,
        household_id=household_id,
        subject_id=subject_id,
        now=now,
    )
    closures.close_pending_actor_requests_in_tx(
        tx,
        household_id=household_id,
        actor_subject_id=subject_id,
        through_generation=through_generation,
        closed_at=now,
    )
```

Production `container.py` constructs a separate stateless repository/signer/writer
from the same exact `keys.action_parameters` material because identity composition
precedes action-memory composition. It shares no later runtime instance and owns
no factory. Update the mapping constructor plus the two existing direct fixtures.

Tests cover exact household/actor/generation threshold; newer generation,
actorless, other scope and format0 exclusion; malformed selected format1 rollback;
source status remaining pending; current-generation admission still rejecting;
earlier accepted decision surviving later closure; first closure preservation;
and closure failure rolling back credentials/challenges/grants/sessions together.

Commands:

```sh
.venv/bin/pytest tests/unit/identity/test_subject_revocation.py tests/integration/storage/test_production_owner_passkeys.py -q --tb=short
```

## Composition and fixture checklist

- `bootstrap/action_memory.py`: construct one real
  `AcceptedActionApprovalHistory(evidence=approval_evidence,
  commitments=approval_commitments)`; pass it to the coordinator; register identity
  provider. Do not extract keys from the repository.
- `bootstrap/container.py`: construct the independent stateless closure writer from
  exact `keys.action_parameters` and inject the handler mapping.
- `test_external_execution._build_environment`: reuse its existing exact keys,
  commitments and repository; add real history to coordinator and expose no fake
  success path.
- `test_coordinator.py` / `test_external_coordinator.py`: explicit strict fakes at
  every direct constructor listed by `rg 'ActionMutationCoordinator\('`.
- `test_subject_revocation.py` and
  `test_production_owner_passkeys.py`: explicit closure fake/real writer at every
  `ActionAuthoritySubjectRevocationHandler(` constructor.
- Re-run both symbol searches after edits. Any new unresolved constructor is a
  blocker, not permission to add a default.

## Final integrated verification and freeze

After all four tasks are independently reviewed and their bytes frozen, run once:

```sh
.venv/bin/pytest \
  tests/unit/actions/test_approval_history.py \
  tests/unit/actions/test_identity_provider.py \
  tests/unit/actions/test_coordinator.py \
  tests/unit/actions/test_external_coordinator.py \
  tests/unit/identity/test_subject_revocation.py \
  tests/integration/storage/test_owner_approval_event_storage.py \
  tests/integration/storage/test_production_owner_passkeys.py \
  tests/integration/actions/test_owner_approval_action_history.py \
  tests/integration/actions/test_owner_approval_identity_history.py \
  tests/integration/actions/test_external_execution.py -q --tb=short

.venv/bin/pytest tests/contract/test_dependency_direction.py -q --tb=short

.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-owner-approval-action-history-mypy \
  apps/core/src/tuntun_core/services/actions/approval_history.py \
  apps/core/src/tuntun_core/services/actions/local_execution.py \
  apps/core/src/tuntun_core/services/actions/providers/identity.py \
  apps/core/src/tuntun_core/services/actions/executor.py \
  apps/core/src/tuntun_core/services/auth/local.py \
  apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py \
  apps/core/src/tuntun_core/adapters/sqlcipher/approval_action_history.py \
  apps/core/src/tuntun_core/bootstrap/action_memory.py \
  apps/core/src/tuntun_core/bootstrap/container.py
```

Run Ruff and `ruff format --check` on the exact manifest. Record every RED/GREEN,
full command/output, warnings, nested session ID and terminal poll, exact hashes,
beforecopy comparison, cleanup handle, and unresolved concern. Do not use quiet
time as proof that a yielded command ended. Root performs the final broader
integration gate and independent spec/quality review.

## Self-review / explicit exclusions

- Complete local/external accepted-action production paths, replay checks,
  actor-generation closure, and real identity enrollment result propagation all
  have an owned task; none is deferred to a future unspecified component.
- The new repository read is bounded to the original authenticated pair and is not
  a history selector, GET, private-body loader or repair API.
- The semantic service never receives caller-selected decision/cause/action ID or
  retry grant/time. The closure writer never receives caller-selected cause/actor.
- Later receipt/claim/enrollment support remains independently verified by the
  accepted pure history verifier/Task5 selector. This writer does not fabricate
  purged support or claim endpoint availability.
- Memory decisions and memory/profile/consent closure writers are separate formal
  Task3 obligations and are not reimplemented here; this brief is specifically the
  action acceptance/actor-revocation/enrollment slice requested by root.
- No placeholder/default implementation, nested UoW, new commit, public receipt
  field, current-authority weakening, legacy backfill or provider success fiction is
  permitted.
