# Closed operation observation — independent final review v1

Date: 2026-09-21. Review only; no merge authorization.

## Verdicts

- **Spec: production implementation compliant; increment acceptance held.** The operation-observation API and real SQL witness meet their functional scope. The unit-test terminal-cleanup requirement has one remaining actionable gap (I1), and the required connected gate remains unresolved.
- **Quality: with fixes.** No production-source defect identified in this increment. Resolve I1 before approving the test increment. M1 is a nonblocking coverage improvement.
- **Ready to accept/merge: no.** Source review does not override the unresolved natural root-final-v3 failure or authorize Git operations.

## Reviewed boundary and evidence

Read the exact five-path `closed-operation-observation-final-review-v1.diff` once, with direct source inspection for the truncated test portions and concrete ownership/identity risks. Read both specified design/plan documents, Task 1/2 reports, both task review-v2 reports, root verification, and the search cancellation diagnostic report. Inspected the native authority snapshot implementation, existing per-turn retained-task coverage, and the manager's shielded cancellation ownership where relevant.

HEAD was independently read as `f779ee813929fdcf142d4adc681d2704c83f3a09`. Current five-path hashes independently match the supplied final evidence:

```text
d3c51a0cccee85416a479aab6256eb7bfbaf7f021aec91a85abb1ac3a221de9d  apps/core/src/tuntun_core/services/privacy/operation_lifetime.py
54a840742d85f1cfea84a8e47076bd922c08edc8f892e53f14c07e5532716d91  tests/unit/privacy/test_closed_operation_observation.py
34041dee34b7b970aed4bb89bb3b3673e7277a13f149b2c25c3e75ec0f9ceafe  tests/integration/budget/test_closed_operation_sql_drain.py
7a81737520e7c71a416252d71a69f428b9d2b14ba7c761329c2cc8142c1c999c  docs/superpowers/specs/2026-09-21-closed-operation-observation-design.md
17b496dbbb2515d1348990a1867ddec03297f796cafdf0ab8ea2db9cb38d0d02  docs/superpowers/plans/2026-09-21-closed-operation-observation.md
```

No routine test suite was rerun during review. Reported static/covering passes are execution evidence from the supplied reports, not reviewer executions. The 425 unchanged baseline paths and empty index are root-reported preservation evidence; this review did not independently recompute that complete audit. The separately prepared next-global-design documents are outside this review.

## Strengths and source checks

- `operation_lifetime.py:215` validates the exact observation type and field types, including rejection of bool-as-int, and compares all fields against one fresh native snapshot. The existing tracker constructor rejects a nonexact authority type. The handles retain the exact authority object; `_require_closed_observation` also checks that the tracker still owns that object, preventing same-UUID store replacement from validating an old handle.
- `operation_lifetime.py:294` requires the exact issuing tracker, affinity, healthy coverage, current closed observation, empty complete `_entries`, and a second native/health check. There is no cached-success flag or frozen task list. The copied frozen observation and slotted handles remain constant-sized, and native exhaustion uses `state_snapshot` rather than the reopening observation API.
- `operation_lifetime.py:469` examines every current body owner and retained unfinished Future by identity, using base `asyncio.Future.done`. Suspended bodies retain their registry obligation without being assigned a former execution owner. The global path does not dereference retired turn bindings.
- `operation_lifetime.py:152` extracts the old per-turn waiter block without changing its capacity test, absolute timeout, exceptional recheck, or finally removal/cancellation. Both drains share `_waiters`; the existing TurnDrain validation and empty fast path remain in place. The global path validates before waiting and after wake/exception, and repeats validation when constructing proof. Empty healthy scope retains the specified synchronous behavior even with an elapsed deadline.
- The late-child unit test now makes actual expired-deadline drain calls while the completion ticket and then child remain pending. Those probes cannot silently pass on premature empty-registry success. Ordinary close, threaded reopen/reclose, exhausted closure, foreign issuer, affinity, sticky fault, suspended body, retirement, and bounded repeated scopes have direct controls.
- `test_closed_operation_sql_drain.py:134` forwards the actual `UnitOfWork.commit` after its explicit thread gate. The runner is unregistered with the coordinator and shares the real tracker, so the pending proof relies on lexical operation coverage. Its request-ID lookup and canonical binding distinguish operation quiescence from the still-open reservation. Real session cancellation then releases the reservation and repeated reconciliation is a no-op.
- The corrected SQL witness cleanup retains the actual manager cancellation owners, releases the SQL gate first, rejoins explicit tasks and shielded cleanup owners, and preserves primary exceptions. No coordinator timeout is overridden, and neither provider nor authorization invocation can silently succeed.

## Findings

### Critical

None identified in the reviewed increment.

### Important — I1: finish unit-test task ownership on exceptional exits

**Primary location:** `tests/unit/privacy/test_closed_operation_observation.py:261`.

The mixed-capacity test starts two real waiters with 30-second deadlines, then performs capacity and cancellation assertions before its only joins. There is no `finally`. An assertion or unexpected result from the capacity probe at lines 265–267 exits the test with both tasks still pending. This violates the design's requirement that every started task be joined, including negative tests, and can leave asynchronous work and unobserved failures during teardown precisely when a regression occurs.

The root independently reported a bounded early-assertion diagnostic against this exact test: terminal chunk `0bedf4`, `owned=2`, `still_live_after_test=2`. The diagnostic itself cancelled and joined those tasks before terminating. That execution was performed by the root, not this reviewer, and corroborates the source-control-flow finding. It is not evidence for the cause of the historical search failure.

Apply one bounded test-only correction to the other same-pattern ownership sites as well:

- body/suspended-body test: task creation at line 73, join at line 79;
- retirement test: creation at line 145, join at line 151;
- mixed-capacity test: creations at lines 261–262, joins at lines 270 and 274;
- timeout/cancellation test: creation at line 296, join at line 300;
- ordinary-close invalidation test: creation at line 345, join at line 351;
- threaded-transition test: creation at line 375, thread await at line 382, waiter join at line 387.

Also resolve the retained `HookedFuture` created at line 225 on exceptional exit from its self-join assertions; currently it is resolved only at line 237 on the normal path. Preserve the existing late-child test's unconditional cleanup.

**Fix:** retain each started task explicitly; use `try/finally` to cancel still-live waiter tasks and gather every retained task on all exits, with deliberate lease/Future cleanup where required. Do not replace the tested production semantics or lengthen deadlines. Preserve the original assertion failure. Verify the corrected mixed-capacity failure path with the same controlled assertion diagnostic, then run appropriate changed-test checks and review the bounded diff. Do not represent this test-harness diagnostic as a production behavioral RED.

### Minor — M1: directly exercise a retained Task calling the global API

**Location:** `tests/unit/privacy/test_closed_operation_observation.py:217`.

The current global test verifies actual current-task body self-join and explicitly supplies a hostile Future to `require_not_joining`, which is useful for base-Future inspection. It does not make an actual retained child Task invoke global `wait` while that child is itself a retained obligation. The predecessor test at `test_operation_lifetime.py:513` covers that behavior only through TurnDrain's separate scanner.

A causal retained-child test would complete the explicitly named retained-task coverage: after the lexical body finishes, let the retained child call global `require_not_joining(asyncio.current_task())` and `wait`, require self-join rejection without consuming a waiter, then join the child and obtain proof. This is a coverage improvement, not a demonstrated source defect; the reviewed global scanner handles the case correctly by inspection.

## Unresolved connected gate and acceptance conditions

The authoritative natural root-final-v3 result is **373 passed, 1 failed, 0 errors/skips**. Its unchanged `test_real_session_cancel_joins_search_at_each_handoff[receipt-langgraph]` reaches `tracked_task_restart_required` after the default 1.0-second tracked-task join. The original failing case has no per-await/thread trace, and its exact cause remains unknown. The failure occurs before operation drain is reached; this bounds the observed path but does not establish that the increment or its execution context is unrelated.

The later instrumented **374-pass** run is diagnostic evidence only. The controlled real-SQL delay producing the same failure proves that delayed SQL cleanup is sufficient to reach that branch; it does not prove the original natural failure had that cause. Broader slow case durations are consistent with wider runtime delay but do not identify it. Neither a passing rerun nor the controlled reproduction resolves acceptance.

Required before closing the increment:

1. Resolve I1 and independently review the test-only correction and its terminal-cleanup evidence.
2. Keep the original failing XML and causal investigation status intact. Resolve the natural connected-gate failure with evidence sufficient to explain and address it, retaining selectors and production deadlines; do not declare it fixed from a retry or controlled-delay analogy.
3. Refresh the necessary changed-source/test evidence and root preservation/connected acceptance record against the final hashes. Do not close the connected passing-gate checkbox while its cause remains unresolved.
4. Keep the stated scope: this proof covers tracked operations. Global worker effects, retained transport owners, all-open reservation reconciliation, and Phase 1/home qualification remain separate unfinished integration work.

All reviewer commands are terminal. No subagents, suites, source/test edits, Git/index/HEAD changes, dependency actions, network calls, device operations, or next-design edits were performed. This report is the only reviewer write.
