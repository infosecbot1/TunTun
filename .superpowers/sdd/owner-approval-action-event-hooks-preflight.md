# Owner approval action-event hooks — Task3 call-site preflight

Date: 2026-09-21

Status: executable preflight; no implementation or acceptance claim.

## Scope read

Read only the promoted Task3 plan slice (`owner-approval-read.md:547-665`), the
frozen `ApprovalDecisionEvidence` / `ApprovalClosureEvidence` shapes, the unchanged
`ActionMutationCoordinator` local/external/replay branches, and
`ActionAuthoritySubjectRevocationHandler` plus its existing synchronous revocation
transaction. Targeted symbol searches located constructor sites. I did not read
or import Task2C's actively changing local-memory, validator, proposal, bootstrap
or test-fixture implementations, and ran no tests.

## 1. Accepted-action decision hook

### Mandatory service-owned port

Add a mandatory constructor dependency to `ActionMutationCoordinator`; do not use
a default or an always-success implementation. The narrow semantic port should
fix the cause/decision internally rather than accept caller-selected history:

```python
class _AcceptedActionApprovalHistoryPort(Protocol):
    async def record_accepted_action_in_uow(
        self,
        uow: object,
        *,
        request_key: ApprovalRequestKey,
        household_id: UUID,
        actor_subject_id: UUID | None,
        reviewed_at: datetime,
        grant_id: UUID,
        decision_action_id: UUID,
        claim_id: UUID | None,
        receipt_id: UUID,
    ) -> None: ...

    async def require_accepted_action_in_uow(
        self,
        uow: object,
        *,
        request_key: ApprovalRequestKey,
        household_id: UUID,
        decision_action_id: UUID,
        claim_id: UUID | None,
        receipt_id: UUID,
    ) -> None: ...
```

The implementation belongs with the Task3 signed-history service/repository, not
the coordinator. It resolves and verifies the format-1 signed request and its
request commitment, constructs/opens the frozen event outside the SQL worker, and
passes only SQL primitives through the repository's worker callback. For a source
marker of format 0, both methods preserve existing mutation/replay behavior and
return without fabricating history. Marker 1 with absent, malformed or
contradictory evidence fails closed.

`record_accepted_action_in_uow` always writes `decision="approved"` and
`cause="accepted_action"`. `require_accepted_action_in_uow` authenticates the
stored original decision and any retained support; it never accepts the retry
grant as a replacement. Present contradictory retained grant/claim/receipt state
fails, while independently purged optional support is not reconstructed.

### Fields already available at the call sites

No grant reload or clock sample is needed:

- `request_key = ApprovalRequestKey("action", proposal.proposal_id, 1)` from the
  exact staged proposal.
- `household_id = proposal.validated.binding.household_id`.
- `actor_subject_id = auth.subject_id` (nullable exactly as the binding/context).
- `reviewed_at = auth.consumed_at`: this is the original consumed-grant time. Do
  not use receipt `occurred_at`, claim `finished_at`, a new clock sample, or a
  subsequently mutated scalar grant timestamp.
- `grant_id = auth.grant_id`, already required to be an exact UUID for execution.
- `decision_action_id = proposal.proposal_id` for the action request itself,
  subject to the one adjudication called out below.
- `receipt_id = exact.receipt_id` / `exact_stored.receipt_id`.
- Local execution has `claim_id=None`; external execution uses the exact locked
  claim's `claim_id`. The claim already binds proposal, provider, and original
  grant before finalization.

The service obtains `request_commitment` from the verified signed request; the
coordinator must not receive, synthesize, or recompute it.

### First local execution hook

In `apps/core/src/tuntun_core/services/actions/executor.py:804-940`, the accepted
local branch is the `ActionReceipt` path. The exact insertion point is after:

1. the original grant is consumed and exact `AuthContext` retained (`:893-901`),
2. pending/current proposal verification (`:902-908`),
3. exact provider receipt insertion/validation (`:932-937`), and
4. `action_proposals.mark_executed` succeeds (`:938`).

Call `record_accepted_action_in_uow` between `:938` and the existing receipt audit
at `:939`. All receipt outcomes that the unchanged coordinator already accepts and
marks executed receive the approval decision: the decision records owner acceptance,
not provider success. If the writer or later audit fails, the same caller-owned UoW
rolls back receipt, executed transition, grant consumption, audit and decision.
The coordinator still performs no commit inside `execute_in_uow`.

### External success hook shared by all paths

All normal external completion, durable-receipt recovery, and authority-lost
self-delete recovery converge in
`ActionMutationCoordinator._finalize_external_in_uow`
(`executor.py:994-1063`). Insert `record_accepted_action_in_uow` after the exact
receipt is stored, the exact claim is marked `succeeded`, and the proposal is
marked executed (`:1024-1045`), before the receipt audit/result publication
(`:1046-1062`). Pass the locked/succeeded claim ID and the original `auth` carried
by that flow. This single placement covers:

- ordinary `_finalize_external` (`:970-992`),
- durable receipt found during `complete_post_commit` (`:678-694`), and
- `_try_finalize_authority_lost_self_delete_in_uow` (`:750-802`).

The outer methods retain their current commit ownership. A later result-publication
cancellation/failure does not erase the accepted decision; the current path already
commits the executed receipt/claim before surfacing `action_result_cancelled`.
Sent/ambiguous/cancelled claims without an accepted transition get no decision.

### Replay verification hooks

There are two already-completed entry paths, and neither may write from the retry
grant:

1. `complete_post_commit` returns a succeeded claim at `executor.py:604-609`.
   Extend `_require_succeeded_receipt_in_uow` (`:952-968`) to await
   `require_accepted_action_in_uow` after its exact claim/proposal/receipt checks,
   passing the claim and receipt IDs. It remains read-only.
2. `execute_in_uow` finds an existing receipt at `:815-866`. After exact proposal,
   receipt, and optional succeeded-claim consistency (`:817-835`), call the same
   verifier with the external claim ID or `None` for local execution **before** the
   existing current retry-grant consume/require calls (`:836-865`). The retry grant
   still follows existing mutation semantics but never becomes the historical
   `grant_id` or `reviewed_at`.

Pending/sent/ambiguous claim resume at `:867-931` has no decision to verify or
write; its eventual success reaches the shared finalizer.

## 2. Actor-generation closure hook

### Mandatory synchronous port

`ActionAuthoritySubjectRevocationHandler` currently has no constructor and drops
`through_generation` (`apps/core/src/tuntun_core/services/auth/local.py:195-216`).
Add a mandatory stateless history dependency with a synchronous transaction API:

```python
class _ActionApprovalClosurePort(Protocol):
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

Replace the lambda with one local callback that first preserves
`_revoke_local_auth_authorities(...)` unchanged and then invokes this method. Pass
that single callback to the existing `uow.run_sync`. Do not call an async UoW
method from inside the worker and do not use a second `run_sync`: credentials,
challenges, grants, sessions, selected closures, and any WebAuthn revocations must
share one caller-owned transaction and rollback boundary.

Validate exact UUIDs, UTC `now`, and exact integer `through_generation` in
`1..2**53-1` before entering the worker. `reason` remains outside the signed cause;
the cause is fixed to `subject_revoked` and the closure actor is `None`, because
this callback has no initiating actor. Do not substitute `subject_id` as actor.

The service method must, in the same transaction:

- select only format-1 action sources for the exact household and actor, source
  `status='pending'`, and captured `subject_authority_generation <= threshold`;
- verify every signed request's key/household/actor/captured generation against
  its source before writing;
- create `ApprovalClosureEvidence` with the exact action key/version, verified
  request commitment, `cause='subject_revoked'`, actor `None`, and `closed_at=now`;
- preserve an already verified first closure and any earlier decision; do not
  overwrite it merely because a later invalidation has a different time/cause;
  the low-level insert API remains strict for a directly replayed contradictory
  event; and
- leave `action_proposals.status`, current-generation admission, consumed-context
  behavior, and claim disposal unchanged.

The existing callback mutates local authorities at `local.py:2241-2274`; evidence
failure therefore rolls all of those changes back with the closure. Newer
generation, another actor/household, actorless sources and format-0 sources are
ignored rather than assigned fabricated closure evidence.

## 3. Constructor and fixture update sites

### `ActionMutationCoordinator`

- Production construction is in
  `apps/core/src/tuntun_core/bootstrap/action_memory.py`, function
  `build_sqlcipher_action_memory_runtime`; the frozen pre-Task2C image places the
  call at line 656 (`action_mutations = ActionMutationCoordinator(...)`). Task2C
  currently owns this changing bootstrap, so Task3 must obtain its freeze/hash and
  re-resolve the final line before adding the mandatory port.
- Real external fixture construction is in
  `tests/integration/actions/test_external_execution.py::_build_environment`; the
  frozen pre-Task2C image places the call at line 579. It must receive the real
  stateless history service built from the fixture's existing
  `keys.action_parameters` material.
- Bounded unit constructor fixtures named by the promoted plan are
  `tests/unit/actions/test_coordinator.py` and
  `tests/unit/actions/test_external_coordinator.py`. Every direct constructor must
  receive an explicit recording/verifying fake; no permissive default. Their live
  line numbers were intentionally not read while Task2C fixture edits were active.

### `ActionAuthoritySubjectRevocationHandler`

Targeted exact-symbol search found these direct constructors:

- production mapping:
  `apps/core/src/tuntun_core/bootstrap/container.py:3929`;
- real SQL/auth fixture:
  `tests/integration/storage/test_production_owner_passkeys.py:777`; and
- unit revocation fixture:
  `tests/unit/identity/test_subject_revocation.py:321`.

All three must pass an explicit closure port. The production identity builder runs
before action-memory composition, so it constructs a separate stateless service/
repository from the same exact `keys.action_parameters` material; it must not
depend on the later action-memory instance or acquire factory ownership.

## 4. Concrete gaps requiring root adjudication

1. **`decision_action_id` mapping for an accepted action.** The frozen event has
   both request key and `decision_action_id`, but the promoted plan does not state
   the action-namespace mapping explicitly. The source-grounded mapping is the same
   `proposal.proposal_id`: the accepted action is its own deciding action. Root
   should record this before implementation so writers/readers do not diverge.
2. **Task2C freeze handoff.** The only production coordinator construction and its
   active fixtures are currently in Task2C-owned changing files. Task3 cannot safely
   patch or collect them until Task2C supplies final hashes and terminal handles.
   This is coordination, not a product-semantics gap.

No adjudication is needed for review time: the only original accepted-review time
already available at both local and external hooks is `auth.consumed_at`, and the
formal mutation test explicitly requires later scalar `consumed_at` changes not to
replace the signed value. No new authority, clock, grant-history API or speculative
legacy adapter is needed.

## 5. Required executable witnesses for the next task

- Local first execution writes one approved event atomically; rollback/cancellation
  leaves neither executed state nor event. Local replay with a different valid
  retry grant verifies the original event and leaves its grant/time unchanged.
- External normal finalize, durable-receipt recovery and authority-lost self-delete
  recovery all write the same exact field mapping through the shared finalizer.
  Succeeded fast replay verifies; pending/sent/ambiguous do not pre-write. A
  conflicting retry cannot replace the first event.
- A present retained original grant whose `consumed_at` contradicts the signed
  decision fails verification; absent independently purged support is not
  reconstructed and does not rewrite the signed time.
- Actor revocation closes only matching format-1 pending generations at/below the
  threshold, with actor `None`, inside the same rollback boundary as existing local
  authority revocation. SQL action status stays pending and current-generation
  admission still rejects it. Format 0, actorless, newer generation, other subject/
  household and malformed signed/source rows behave exactly as the promoted plan
  requires.
- Existing approved decision survives later closure; repeated legitimate closure
  preserves the first event. Direct contradictory low-level replay remains an
  error.

## Boundary

This preflight does not accept Task2C, storage schema/repository, memory decision
writers, invalidation owners, history reduction, tokens, composition or HTTP. It
adds no source/history helper and makes no legacy availability claim.
