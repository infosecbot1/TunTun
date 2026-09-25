# Budget shell test preparation — frozen source only

2026-09-23. All **31 parameter cases UNEXECUTED**; eight test functions counted
from source (2 + 4 + 8 + 4 + 4 + 2 + 5 + 2), not pytest collection. No Python,
SQL, import, collection, static checker, installer, external activity or Git write
was run. No production or existing test file was edited. TDD preparation only:
the runtime owner must stage any prerequisites and obtain genuine RED/GREEN.

New file: `tests/integration/search/test_search_status_budget_shell.py`.
SHA256: `376765baf2e1bbe7299d6d65a97e4066323806548f9b0064f03cbe6ebff49154`.
Full-context new-file patch: `search-status-budget-shell-tests-preparation-full.patch`.

## Helper wiring and genuine seams

Explicit imports from `test_search_status_budget_writes` reuse `_owner`, `_ready`,
`_request`, `_prepare`, `_reserve`, `_cursor`, `_snapshot`, `_assert_bound`,
`_source_inserts`, `database`, and `route_clock`. `_owner`/`_cursor` are currently
stable re-exports from `tests/fixtures/search_status_owned.py`. The budget fixture
plugin supplies `catalog`/`budget_evidence`. Only the real database fixture begins
in a fixture task; every handoff body begins with `_owner` inside its TEST TASK.
The established `WAIT_SECONDS` constant is imported from the real bridge test.
These module imports have NOT been tried; writer may factor/re-export fixtures
without changing the assertions. No copied financial setup, synthetic source,
positive outcome accessor, candidate, signature or permit owner is introduced.

Source-read contracts: writer brief (including release/addition), root amendment,
draft handoff, actual guard owned write/read shells, AsyncUnitOfWork entry/run/
commit/exit/aclose/outcomes, synchronous UoW transaction semantics, actual bridge
claim/ack/close/suspend, handoff cleanup, shared owner helper, genuine bridge tests.

## Case matrix — each row and every listed parameter is UNEXECUTED

| Test suffix | Cases | Proof intent |
| --- | ---: | --- |
| actual_owner_cancellation_waits_for_original_worker_and_acknowledges | 2 | `source`, `commit`: actual task cancellation while real worker result is gated; source rollback has identical full DB/cursor; completed commit gets one shell acknowledgment, one revision advance, canonical read-only continuation. |
| original_result_delivery_loss_keeps_genuine_outcome | 4 | callback result versus completed commit return, each failure/cancel: preserve loop-side primary identity; real rollback can resume same UUID; real committed continuation has no write/claim/bind/ack/retry/commit. |
| secondary_failure_never_replaces_primary_or_invents_outcome | 8 | source/commit-delivery × failure/cancel × exit/ack: real underlying method first, negative fault second; preserve primary, safe shell notes, restore fault and genuinely acknowledge; rollback snapshot or canonical committed read. |
| preclaim_failure_exits_original_without_granting_rollback_retry | 4 | entry/bind × failure/cancel: no insert; no secondary ack invocation; genuinely entered original exits; unclaimed does not grant retry/resume; DB/cursor identical. |
| actual_unknown_and_incomplete_exit_are_fenced_until_original_close | 4 | genuine committed/unknown driver outcome × complete/incomplete exit: real post-driver-commit fault creates unknown; blocked driver close preserves incomplete; foreign task close rejects; only original test task restores/closes; unknown never turns into affirmative rollback/retry. |
| close_linearizes_at_actual_worker_claim_without_later_body_write | 2 | close before/after actual claim: no insertion before claim; only claimed original settles afterward; later reserve/retry/resume reject; actual cleanup is signaled and drained with its genuine failure retained. |
| failed_committed_read_preserves_primary_and_exact_write_eligibility | 5 | failure/cancel after real read result with/without exit failure, plus exit failure alone: no returned result, unchanged DB/cursor/original write outcome and exact retained committed eligibility; later canonical read equals prior result. |
| actual_committed_read_worker_cancellation_preserves_write_ack | 2 | actual owner cancellation while real verifier worker is gated, with/without driver-close failure: cancellation survives exit failure, no write authority, real read exits, original write acknowledgment unchanged and recoverable. |

## Teardown and evidence limits

Worker barriers use loop.call_soon_threadsafe and the existing bridge wait bound;
no sleeps or polling. The scheduled loop action always releases the worker event
in finally. The outer context also releases it and cancels outstanding handles.
No test-created task owns a financial operation. The sole explicit outsider task
only tests that a foreign task cannot close an incomplete original, then is joined
and finally cancelled/drained under the established bound if needed.

All monkeypatch contexts restore before original-task recovery. Every owner scope
finally calls aclose on its actual originals. Close-order teardown uses nested
finally: restore/close actual originals, genuinely acknowledge the bound original,
suspend the real body/status owner, signal actual producer quiescence, and use
bounded asyncio.wait on the EXISTING genuine cleanup task. It checks task terminal
state and its error, never fabricates cleanup success. A bound timeout is an
explicit failed test, not proof of terminal state. Actual dependencies are released
before that wait even if earlier assertions or ack fail. No new-UoW/cleanup-task
transaction recovery or unsupported task kill is attempted.

Primary object identity is asserted for loop-side delivery failures and ordinary
worker failures. Worker-origin CancelledError can be translated by asyncio.shield
inside the unchanged original UoW; those two source/entry cases assert cancellation
type rather than falsely requiring cross-thread exception object identity. Actual
task.cancel paths have separate deterministic worker cases.

Safe-note assertions specifically cover notes ADDED BY THE BUDGET SHELL: the exit
observer calls the real __aexit__ and then raises an opaque secondary fault. They
do not prove native UoW notes safe. Source inspection found unchanged native
UnitOfWork._record_cleanup_failure includes exception type AND text; the native
driver-close cases therefore make no unsupported type-only-note claim. If the
requirement intends all inherited native notes to be sanitized, this remains an
explicit contract/implementation gap outside this source-only task's authority;
do not label these shell tests complete proof of that broader requirement.

All seven requested behavior groups have source cases. Remaining required work:
runtime owner must inspect fixture/API wiring, run targeted RED/GREEN including
actual assertion-failure teardown, format/check the new file and run full gates.
No source review can establish real cleanup termination, finance authenticity or
RED/GREEN execution. Faults/unknown tests do not infer rollback from absent rows
or complete close. Unknown outcomes remain fenced even after successful close.

File ownership released to root for review and explicit writer handoff. No runtime
authority was acquired or transferred by this preparation.
