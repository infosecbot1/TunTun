# Task 1 review v2

## Scope and evidence

Reviewed the Task 1 brief, implementation report including the appended numeric-thread-ID fix RED/GREEN evidence, v1 findings, and the complete supplied `async-task-1-review-v2.diff`. The supplied snapshot is the exact pre-task working-tree baseline diff and identifies unchanged HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09`. Review is limited to the worker, receipt-verifier integration, and their two test files; no concurrent caller/composition changes were reviewed.

The reported final covering run is 30 passed, with Ruff, formatting, and compilation successful. Those checks were not repeated. No additional source reads were needed because the supplied diff includes the relevant complete functions.

One focused in-memory check using the existing `.venv/bin/python` addressed an additional shared-close outcome question: after a finalizer fails and its worker is joined, two distinct later threads call `close()` and `aclose()` concurrently. Both received the exact original exception object, the finalizer ran once, and all threads terminated. Result: PASS. This check used no database, network, installation, or external system.

## Spec compliance verdict

PASS. The v1 shared terminal-close finding is resolved. `scripts/release_async.py:144` now compares the retained `Thread` object with `current_thread()` by object identity. A distinct later thread cannot match the retained worker merely because its numeric identifier was recycled. `_execute()` likewise retains and checks the actual worker object before running the operation, preserving rejection of reentry from the live owned worker.

The deterministic parameterized regression exercises both close facades from a distinct thread after worker shutdown and controls the old numeric identity boundary. The appended report records both cases failing before the fix and passing afterward, together with the existing live-worker reentry regression.

The remaining Task 1 contracts remain intact in the supplied diff: atomic admission and sealing, one lazy executor, FIFO finalization behind admitted jobs, shared terminal finalizer result, repeated-cancellation draining and outcome retrieval, executor joining, and active-event-loop sync rejection. Receipt verification and dependency/Runner cleanup retain worker ownership, including unused close. Factory cleanup failure still allows Runner closure and preserves the primary failure. Authorization validation is unchanged by the shown changes.

## Findings

No actionable critical, important, or minor findings. The v1 P2 finding is closed. No new Task 1 concurrency, authority, or lifetime regression was identified.

## Quality verdict

APPROVE. The fix directly corrects the ownership predicate without changing admission, cancellation, finalization, or authorization behavior. The regression meaningfully distinguishes the previous numeric-ID implementation from the corrected implementation, and the focused additional check confirms terminal failure sharing across later sync and async callers.

Only this review artifact was created. No product/test edits, installs, network activity, real-system operations, commits, staging, or other git mutations were performed.
