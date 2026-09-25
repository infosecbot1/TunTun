# Task 1 review v1

## Scope and evidence

Reviewed the Task 1 brief, implementation report, and supplied exact pre-task working-tree diff (`async-task-1-review-v1.diff`). This review covers only `scripts/release_async.py`, the receipt-verifier changes in `scripts/release_action_approval.py`, and their two new test files. It does not derive changes from HEAD or review the concurrent composition/caller work.

The implementer's recorded covering run is 28 passed, with Ruff/format/compile checks passing. The parent additionally reports strict mypy passing with the repository source paths configured. Those checks were not repeated. Two small existing-venv, in-memory thread diagnostics investigated the specific thread-identity concern below; neither touched a database or external service.

## Spec verdict

Nearly compliant, but changes are required for the shared terminal-close contract. Atomic admission, lazy single-worker ownership, FIFO finalization, repeated-cancellation draining, outcome retrieval, sync-loop rejection, and receipt Runner/dependency ownership are implemented. The retained numeric worker-thread identity can reject a legitimate later close after shutdown, preventing that caller from observing the shared terminal result.

## Strengths

- Admission and finalizer scheduling use the same lock, so close seals later jobs while retaining already admitted work.
- Cancellation shields are repeated until the owned future terminates, and the final outcome is retrieved; cancellation retains a late operation failure as its cause.
- Sync and async verification both enter the same worker, retaining the Runner and its loop. Factory cleanup precedes Runner cleanup, and a factory failure does not skip Runner closure.
- The receipt regression holds execution only after the real persisted proposal reload, and asserts the real transaction remains owned until verification drains. Authorization code remains unchanged in the supplied diff.
- The tests use explicit event gates and check thread joining, concurrent close, unused close, and secondary cleanup failures.

## Findings

### Critical

None.

### Important

**[P2] Recycled thread IDs break later shared close calls — `scripts/release_async.py:144-148`.** `_reject_reentrant_call()` compares the caller's numeric `get_ident()` with an identifier retained indefinitely after executor shutdown. Python can reuse a terminated thread's identifier for an unrelated thread. If that happens, a legitimate `close()` or `aclose()` rejects as reentrant before it can return the retained terminal outcome. This also affects the verifier's close facades. Reentry is only possible on the actual owned worker; retain and compare the `Thread` object identity (or an equivalent execution-scoped ownership marker) instead of treating a recycled number as permanent identity. Add a deterministic regression for closing from an unrelated thread whose numeric identifier matches the retired worker.

Focused reproduction used the existing `.venv/bin/python`, created three workers, recorded their identifiers, closed them, and started ten sequential unrelated threads. Each thread called `close()` on all three completed workers. The worker identifiers were `[6184579072, 6201405440, 6218231808]`; ten later calls failed with `RuntimeError: serial worker reentrant call rejected` after unrelated threads reused `6184579072` or `6201405440`. A preceding single-worker diagnostic did not happen to reuse an identifier, illustrating why the regression should control the identity condition rather than depend on OS scheduling.

### Minor

None.

## Quality verdict

The implementation is compact, the main concurrency boundaries are explicit, and the recorded validation meaningfully exercises the original receipt-lifetime failures. Request changes for the reproducible thread-ID reuse defect above; no other actionable finding was identified in this task scope. No product or test files were modified by this review.
