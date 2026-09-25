# Action-event brief — root implementation corrections

Root main-read the complete 535-line implementation brief (b6d016/803dec),
current evidence repository/port, proposal reload/current-admission, actual
coordinator branches, AuthContext/ActionBinding/ValidatedActionProposal, and
constructor/caller inventories (482764/ded08d/f70514/e2fb59). The brief remains
design authority, not a blanket source release. These corrections control it.

## 1. Required initial request preflight

The current proposal reload authenticates encrypted proposal/provenance, but does
not open the separate approval request evidence. Writing the decision only after
provider execution cannot prove the brief's initial missing/bad-request rejection
before consumption and local provider invocation. Rollback is necessary but is
not proof that these earlier calls did not occur.

Add this mandatory method to AcceptedActionApprovalHistoryPort and its concrete
service (no default implementation):

```python
async def require_action_request_in_uow(
    self,
    uow: AsyncUnitOfWorkProtocol,
    *,
    proposal: StagedActionProposal,
) -> None: ...
```

It uses the existing authenticated request read, accepts only canonical format0
as a legacy skip, and validates the signed request against the exact staged
proposal. It neither requires a decision before first execution nor writes one.
Call it in the genuinely new execution branch immediately before consuming the
grant, after existing receipt/claim branches have been handled. Existing accepted
branches instead require the original decision before retry consumption/I/O as
already specified. Record reopens/rechecks the same request in its original
same-UoW hook; preflight is not a transferable authorization token.

Tests must observe zero grant-consume and provider calls when initial request
preflight fails; checking only post-rollback persistent rows is insufficient.
Preserve the existing actual current-authority/policy checks and their order.

## 2. Complete owned test manifest before source release

The brief requires new paired-read tests in the existing event-storage module,
but omitted that module from its Modify list. Add explicitly:

- tests/integration/storage/test_owner_approval_event_storage.py

ActionExecutor's local return changes from ActionReceipt to LocalActionExecution.
The direct positive assertion at tests/unit/actions/test_executor.py:713 currently
expects the receipt itself; the return contract and carrier-shape coverage must
therefore also explicitly own:

- tests/unit/actions/test_executor.py

Include both in beforecopies, review, final unit/integration and static gates.
Do not broaden coordinator/provider interfaces or add permissive test fakes to
avoid the required updates. Constructor inventory e2fb59 matches the remaining
production/fixture paths already listed in the brief.

The pure carrier is separately released now to owner_privacy_ui_implementation:
NEW services/actions/local_execution.py, NEW tests/unit/actions/test_local_execution.py,
and its NEW task report. No existing import graph or SQL source may change for
that subtask. Review/fresh root gates remain required before acceptance.

## 3. Narrow first shared-source release

Task1 will own only the new semantic service/unit tests, existing evidence
port/repository/event-storage tests, and its task report, after root preserves
beforecopies and the current selector SQL lane is fully terminal and released.
No executor/auth/composition/provider edits are implied by Task1. Its service
includes the initial request-preflight method above so later wiring need not
reopen the interface.

The new original-pair repository read must share the exact existing event
authentication and cross-binding checker. Both event slots are examined, including
an opposite closure slot; malformed evidence cannot be hidden by selecting only
the desired decision. Async returns primitive snapshot data from exactly one
run_sync and authenticates/reconstructs outside the worker. Canonical format0
requires no request or events; format1 requires the authenticated original
decision. Existing storage insert/retry/closure semantics are not weakened.

## 4. Actor threshold remains the adopted unrestricted positive integer

Do not narrow through_generation to the JSON-safe domain. SQLite bind limitations
also must not make otherwise valid large positive thresholds fail accidentally:
the later closure adapter can compare using a semantically equivalent representable
bound for stored SQLite INTEGER generations, or omit that upper predicate when
the supplied threshold exceeds every representable stored generation. Document
and test that implementation with a positive threshold above 2**63-1. This is
not permission to change stored generation contracts or current authority checks.

## Scope and status

These are small internal implementation corrections under delegated authority,
not a new public capability, request field, policy, provider side effect or
transaction owner. The full action-event increment still includes all four tasks
and actual identity-result integration. Memory decision/closure writers, GET,
installation, real home checks and full Phase1 are not completed by this plan.
