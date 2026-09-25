# Task 2 independent re-review v2 — closed operation SQL drain

## Verdicts

- **Spec compliance: Compliant.** The v1 P2 is resolved, and the Task 2 witness satisfies the brief's real runner/native/UoW/lease, causal pending-proof, orphan reconciliation, default-timeout, and terminal-cleanup requirements.
- **Code quality: Approved.** The added test-only cleanup ownership is explicit, forwarding, bounded in scope, and preserves primary failures without masking cleanup failures.

## Findings

No blocking or non-blocking findings.

## V1 P2 resolution

The correction in `tests/integration/budget/test_closed_operation_sql_drain.py:90-105` forwards to the unchanged real `SessionManager._spawn_operation`, returns the exact task to the manager, and retains every actual `cancel` owner. It does not introduce a substitute cancellation path or a new production owner.

The corrected `finally` at `tests/integration/budget/test_closed_operation_sql_drain.py:215-297` now:

- releases the real SQL commit gate and requests cancellation of a still-live runner first;
- records a bounded runner/proof join failure and then unconditionally observes both explicit task handles terminal;
- starts session cleanup in a separate phase even if the earlier join failed;
- shields the public `SessionManager.cancel` waiter from its observation timeout, then unconditionally rejoins that waiter;
- unconditionally gathers every retained real manager cancellation owner, including an owner created by the normal-path privacy cancellation or by failure-path cleanup; and
- deduplicates cleanup exception objects, attaches them as notes to an existing primary exception, or raises the first cleanup failure with later failures attached when there is no primary exception.

This closes both parts of the v1 finding: an explicit-task timeout can no longer skip session cleanup, and an observation timeout can no longer detach a shielded manager cancellation owner. The unconditional terminal rejoins are appropriate here because the SQL thread gate is released first, the proof has its absolute deadline, and the unchanged coordinator cancellation path retains its production deadlines.

## Consistency and evidence

- The functional witness remains unchanged in substance: one real unregistered `AttemptRunner`, one real gated `UnitOfWork.commit`, the same native authority/tracker for coordinator and runner, no enclosing coordinator-tracked task, and a causally entered proof wait that remains pending while the SQL gate is held.
- Coordinator timeout arguments remain omitted, preserving the exact production defaults.
- The real request-ID lookup, canonical binding, `reserved/not_claimed` orphan state, zero provider/ledger activity, existing session cancellation, `released/finished` result, repeated reconciliation no-op, and proof validity after retirement remain covered.
- The report correctly distinguishes the initial test-harness RED from the first corrected GREEN; it does not claim a fabricated production behavioral RED.
- Current hashes match the appended report: test `34041dee34b7b970aed4bb89bb3b3673e7277a13f149b2c25c3e75ec0f9ceafe`, Task 1 source `d3c51a0cccee85416a479aab6256eb7bfbaf7f021aec91a85abb1ac3a221de9d`, and covering XML `0b8f8b5cba1986e83914102b7481194a12bc5f66dfb37898e6c1feee1973e1fa`.
- The covering XML records all three required tests passing. The report records a fresh focused pass, required three-file pass, Ruff check, and Ruff format check. Per the bounded re-review instruction, these routine suites were not rerun.
- Repository HEAD remains `f779ee813929fdcf142d4adc681d2704c83f3a09`; no production source changed in this correction.

## Cross-task / cannot-verify items

- Exhaustive Task 1 closed-observation API conformance remains owned by the Task 1 review. Its source hash is unchanged, and this re-review relied only on the already-reviewed interface plus the Task 2 integration behavior.
- The root's refreshed 374-test full gate was still running at handoff and is therefore not independently verified here. It is a root-owned final-gate item, not a Task 2 defect.
- The large declared pre-existing dirty baseline cannot be attributed path-by-path from this Task 2 packet alone; the v2 packet and matching test hash show only the assigned test correction.

## Review process

The v2 diff was read once. Unchanged source was inspected only to confirm the named risk: that `SessionManager.cancel` shields the exact task created by `_spawn_operation`, caches that owner, and removes/observes it on completion. No routine suite, source/test edit, Git write, dependency action, installed database, credential, provider, network, or live-I/O operation was performed. No subagents were used, and all review tool handles are terminal.
