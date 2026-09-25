# Task1 — authenticated initial event state

Root read the complete independent boundary review1390b0, actual repository
request/event methods d102c2/8856cc, schema and both request-reader staging callers
b4ceff. This is a narrow internal correction under delegated small-design
authority; no public capability, policy, schema or transaction-owner change.

## Diagnosis

The request-only read opens no event slots. A valid request plus a valid closure,
prior decision, or malformed event can therefore pass initial semantic preflight
and fail only at later put_decision after consumption/local execution. Current
schema allows closure-only evidence; this is not an FK-disabled hypothetical.
Conversely, marker0/no-request/retained-event is unreachable with the actual event
FK CASCADE, so do not invent that fixture or disable constraints.

Keep the existing request-only methods unchanged: both action and memory staging
use them for idempotent retries, which may legitimately already have events.
The paired original-decision read is still required for replay and cannot serve
normal first execution without a decision.

## Exact added interface

Add only this asynchronous method to ApprovalEventEvidencePort and its repository:

    async def require_initial_request_in_uow(
        self, uow: AsyncUnitOfWorkProtocol, *,
        key: ApprovalRequestKey, household_id: UUID,
    ) -> ApprovalRequestEvidence | None: ...

No synchronous public variant is needed by the current callers.
Use one run_sync returning a primitive parent/request/all-event snapshot;
authenticate/reconstruct outside the worker. Reuse the same exact event opener,
owning-request commitment, namespace/version, chronology and opposite-slot
validation as the new pair read and existing insert/retry paths.

Return None only for canonical marker0/no request/no events. For marker1, return
the authenticated request only when BOTH decision and closure slots are absent.
Any existing decision or closure is rejected, valid or invalid. No state is repaired,
deleted or re-signed by a read.

"Initial" here means initial EVENT state, not a new source-status restriction:
record executes after mark_executed in the same transaction. Do not require a
pending parent status here; existing current-authority/coordinator lifecycle
checks retain that responsibility. Preserve the existing complete parent/request
matching and marker rules.

Both AcceptedActionApprovalHistory.require_action_request_in_uow and
record_accepted_action_in_uow must use this initial read. Record rechecks after
local/claim work; preflight is not a transferable authority token. Replay keeps
the pair read. No optional fallback or getattr path is allowed.

## Required tests and release

Task1 author's exact five source/test paths remain owned: semantic service/unit,
event port/repository/event-storage tests; original beforecopies remain preserved.
The paired-read scaffolds produced genuine4-case RED67474->39faa0 already.
Author now has sole heavy SQL lane; root28045 terminal82pass8e48ce.

1. Extend real-storage tests for clean format1/no-event and canonical format0;
   valid prior decision, closure-only, bad decision/closure, cross-binding,
   marker mismatch and missing request rejection. Include both namespaces where
   meaningful; retain actual-UoW rollback/source and exact-byte oracles.
2. Establish real callable RED for the added method before implementing.
3. Change strict unit storage fake to expose the initial method and assert preflight
   and record use it, while replay uses the pair. Prove the service rejects initial
   state errors without writes. Do not claim this double proves database authenticity.
4. Implement paired/initial reads sharing exact existing validation. Existing
   low-level put/idempotency/closure semantics stay unchanged.
5. Full event-storage + request-producer SQL, complete semantic/evidence unit
   compatibility, dependency-direction tests, exact Ruff/format and three-source
   strict mypy. All handles must reach terminal and source freeze before review.

Later Task2 must prove initial-state failures cause zero grant consumption and
zero provider calls in real coordinator paths; storage/pure passes are not that
proof. It must keep current authority/policy admission and transaction ordering.
Record/replay still enforce local-only identity enrollment and real returned ID.
