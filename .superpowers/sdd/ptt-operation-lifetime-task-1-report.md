# Task 1: passive descendants and terminal processors

Status: DONE. Owned implementation and test paths are frozen for independent
specification and quality review. No commits, Git writes, dependencies, live
services or external resources were used.

## Changed files

- `apps/core/src/tuntun_core/services/privacy/operation_lifetime.py`
- `tests/unit/privacy/test_operation_lifetime.py`
- `.superpowers/sdd/ptt-operation-lifetime-task-1-report.md`

Extended the accepted lexical registry and its existing entry map. Each entry
keeps body-open state and identity-keyed retained records. Body close only retires
an entry once its real Futures are done and all reserved terminal processors
successfully finish. Base Future descriptors bypass subclass hooks, results are
never consumed, and actual live Tasks or active scoped processors authorize
descendants after seal. Reclaimed records do not accumulate historical state.

## Frozen public interface

```python
lease.attachments -> OperationAttachments  # stable capability for this lease
attachments.retain(future: asyncio.Future[T], *, completion: bool = False) -> CompletionTicket | None
attachments.coverage_failed(*, code: CoverageFaultCode) -> None
ticket.finish(process: Callable[[OperationAttachments], None]) -> None
```

The generic Future argument accepts every result type for strict consumers.
There is no retained-owner public handle. New tracker keywords are
`max_retained_records=128` (exact ints 1..128 per entry) and
`max_pending_completion_tickets=8` (exact ints 1..8 per record). Added closed
fault codes: `RETAINED_CAPACITY`, `ATTACHMENT_FAILED`,
`COMPLETION_PROCESSING_FAILED`, and `CLEANUP_REQUEST_FAILED`.

Ordinary `coverage_failed` forwards a fault even from a callback lacking Task
ownership, which allows failures to remain fail-closed after body finish.
Retaining work requires actual execution authority. Scoped capabilities expire
on every processor exit. Wrong-loop/thread calls reject before mutation.

## RED evidence before implementation

1. `.venv/bin/pytest -q tests/unit/privacy/test_operation_lifetime.py -k retained`
   failed **1 test / 30 deselected** with
   `AttributeError: 'OperationLease' object has no attribute 'attachments'`.
   The test used a real Future, sealed the turn, and closed the body.
2. Expanded the real Future/Task matrix before editing source. The same command
   failed **31 tests / 30 deselected**, all for missing attachments or constructor
   capacity keywords.
3. Initial implementation passed **31 tests / 30 deselected**. Additional
   capacity-before-callback test failed with `operation_retained_capacity`
   (**1 failed / 4 passed / 61 deselected**), proving terminal ticketless records
   needed reclamation during new retention. Added reclamation, then all
   **36 retained tests passed / 30 deselected**.
4. Body-close-before-callback regression failed with `operation_pending`
   (**1 failed / 2 passed / 66 deselected**). Added trusted-done reclamation on
   body finish. All **39 retained cases passed / 30 deselected**.

The added cases cover blocked descendants, distinct already-done tickets,
body migration, retained Task self-join and late attachment, dead/unrelated Task
rejection, copied ContextVars, distinct expiring processor scopes, replay and
premature processing, exception/awaitable/non-None processing failure, hooked
unhashable Futures, wrong callback owners, inserted records/tickets before
callback registration, registration failure retention, tiny record/ticket
capacities, two 260-record turnover paths, postfault cleanup, stale record reuse,
closed revival rejection, foreign loops/threads, and native close/drain/reopen.
Test-owned coroutine returns are explicitly closed after misuse assertions.

## Final verification

After the last source edit and formatting:

```text
.venv/bin/pytest -q tests/unit/privacy/test_operation_lifetime.py tests/integration/providers/test_attempt_operation_lifetime.py tests/integration/test_provider_operation_drain.py
95 passed, 1 warning in 0.40s

.venv/bin/ruff check apps/core/src/tuntun_core/services/privacy/operation_lifetime.py tests/unit/privacy/test_operation_lifetime.py
All checks passed!

.venv/bin/ruff format --check apps/core/src/tuntun_core/services/privacy/operation_lifetime.py tests/unit/privacy/test_operation_lifetime.py
2 files already formatted

.venv/bin/mypy --strict apps/core/src/tuntun_core/services/privacy/operation_lifetime.py
Success: no issues found in 1 source file

git diff --check -- apps/core/src/tuntun_core/services/privacy/operation_lifetime.py tests/unit/privacy/test_operation_lifetime.py
exit 0; no output
```

The pytest warning is the existing LangChain pending deprecation warning from
test imports. Mypy notes existing unused platform override sections. No remaining
implementation concern was identified. Integration with connected consumers is
owned by the parent and Task 2; this report claims only the assigned registry
work and its stated verification.
