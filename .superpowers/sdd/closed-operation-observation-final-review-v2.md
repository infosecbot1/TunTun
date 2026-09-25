# Closed operation observation — independent final correction review v2

Date: 2026-09-21. Bounded test-only re-review; no merge authorization.

## Verdicts

- **Specification: compliant for this correction.** I1 exceptional task/Future cleanup and M1 actual retained-child self-join coverage are resolved by the supplied delta.
- **Quality: approved for this correction.** No actionable Critical, Important, or Minor finding identified.
- **Connected increment acceptance: still held.** This review does not resolve the historical natural root-final-v3 timeout or replace the root's refreshed connected gate and preservation evidence.

## Review boundary

Read, in order, `closed-operation-observation-final-fix-brief.md`, the complete correction report, the complete `closed-operation-observation-final-fix-v1.diff`, and the complete `closed-operation-observation-final-review-v1.md`. Inspected current test context to complete the functions cut off by the delta and establish current line numbers. Reviewed the supplied pre-fix-to-current test delta, not a Git revision range: base and HEAD are both supplied as `f779ee813929fdcf142d4adc681d2704c83f3a09`, with changes intentionally uncommitted.

Independently calculated the current production source, corrected test, and covering XML hashes. They match the correction report:

```text
d3c51a0cccee85416a479aab6256eb7bfbaf7f021aec91a85abb1ac3a221de9d  apps/core/src/tuntun_core/services/privacy/operation_lifetime.py
e5a0bca8ff96245487fc6810a1f0fa0c940f4e15d53d33a6cbbea37b56a270d2  tests/unit/privacy/test_closed_operation_observation.py
77bd728d0cd655488605a106d28cefe82e7af49e60ca4b400cf4929bcc0a7516  .superpowers/sdd/closed-operation-observation-final-fix-covering.xml
```

The source hash equals the binding unchanged-source value. The supplied delta changes only the specified unit test, with no production behavior or deadline changes. This is not an independent audit of every other working-tree path.

No routine suites or diagnostic probes were rerun. Execution results below are explicitly attributed to the supplied correction report. No production-source rereview, dependency actions, Git writes, network operations, external effects, or further agents were used. This report is the only reviewer write.

## I1: exceptional ownership and primary failures

The six identified task-owning cases now retain their original normal-path assertions and add unconditional `finally` cleanup:

| Case | Current task creation | Current cleanup |
| --- | --- | --- |
| Body / suspended body | `tests/unit/privacy/test_closed_operation_observation.py:73` | `:82` |
| Retirement while waiting | `tests/unit/privacy/test_closed_operation_observation.py:150` | `:159` |
| Mixed turn/global capacity | `tests/unit/privacy/test_closed_operation_observation.py:311` and `:312` | `:327` |
| Timeout / cancellation | `tests/unit/privacy/test_closed_operation_observation.py:352` | `:361` |
| Ordinary close invalidation | `tests/unit/privacy/test_closed_operation_observation.py:406` | `:415` |
| Threaded transition | `tests/unit/privacy/test_closed_operation_observation.py:441` | `:455` |

At each site, assertions, waits, and lease transitions following task creation are inside the protected body. Cleanup cancels unfinished tasks, then gathers every retained task with `return_exceptions=True`. Thus a child cancellation, timeout, stale-observation error, or other terminal child exception does not replace the test's primary assertion during cleanup. Already-terminal tasks are also gathered. Mixed-capacity cleanup cancels both tasks before awaiting either, removing the specific two-waiter escape identified in v1.

Lease resume/finish operations remain in the parent test's normal flow and in their original order. Cleanup does not introduce owner-sensitive lease transitions that could replace a primary failure. The existing late-child task/Future cleanup at `tests/unit/privacy/test_closed_operation_observation.py:125` remains intact.

The hostile retained Future's self-join assertions are protected at `tests/unit/privacy/test_closed_operation_observation.py:239`. Cleanup at `:250` calls base `asyncio.Future.done(retained)` and resolves the Future only if unfinished; it does not invoke the overridden `done()` that deliberately raises. Normal-path resume and lexical finish remain at `:248` and `:249`.

The correction report supplies the unchanged controlled assertion probe's RED/GREEN evidence: before the fix, two owned waiters remained live after the test escaped; after the fix, zero remained live, and the injected primary assertion was still reached. This is test-harness evidence, not a production defect reproduction. Source inspection supports the reported result and the corresponding cleanup at the other named sites.

## M1: actual retained child and terminal proof

`tests/unit/privacy/test_closed_operation_observation.py:256` adds a real child Task. It is retained at `:275` before lexical body finish at `:276`. Native close and observation precede releasing its explicit Event at `:279`. Consequently the child performs its assertions while it is an unfinished retained obligation after the parent body has finished.

Inside that actual child, `require_not_joining(asyncio.current_task())` at `:267` and global `wait` at `:270` each must raise `operation_self_join`. The adjacent assertions at `:268` and `:271` check that neither leaves a waiter slot occupied. An assertion failure in either child check propagates through the parent `await task` at `:280`; cleanup does not hide it.

After that Task terminates, the test yields for callback processing at `:281`, obtains the actual drain proof at `:282`, validates it at `:283`, and checks the empty waiter registry at `:284`. Its `finally` at `:285` releases the gate, cancels an unfinished child, and gathers it on exceptional exits as well. This directly covers the formerly missing global retained-Task path, including the transition to successful proof. The report correctly labels this first-green coverage of existing implementation, not production RED/GREEN evidence.

## Verification evidence and limits

The supplied correction report records:

- Focused corrected file: **24 passed**, one existing LangChain deprecation warning.
- Required six-file covering set: **196 passed**, the same warning.
- Ruff lint and format checks: passed.
- `git diff --check`: passed, with an explicit and correct caveat that it does not inspect this untracked test path; the direct Ruff format check provides that file's formatting evidence.
- Controlled cleanup probe: **exit 0**, `owned=2, still_live_after_test=0`.

No pending-task or unobserved-task-exception warnings are reported. These are implementer execution results; this independent review verified the delta's control flow and artifact identities without repeating routine execution.

## Findings

### Critical

None.

### Important

None in this correction. Prior I1 is resolved.

### Minor

None in this correction. Prior M1 is resolved.

## Unresolved cross-task evidence

The v1 review preserves the historical natural root-final-v3 result: **373 passed, 1 failed**, with `test_real_session_cancel_joins_search_at_each_handoff[receipt-langgraph]` reaching `tracked_task_restart_required` after the default 1.0-second join. Its original cause remains unresolved. The later instrumented passing run and controlled SQL-delay reproduction do not establish that cause.

Neither this cleanup correction nor its focused/covering passes explain or close that failure. A refreshed connected passing run, if obtained by the root, must be recorded separately from causal resolution of the historical failure. The root retains responsibility for the full connected gate, preservation audit, final acceptance record, and the wider unfinished integration work named in v1. This review approves only the bounded I1/M1 correction.
