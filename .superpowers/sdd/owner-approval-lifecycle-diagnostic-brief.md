# Owner approval full-gate lifecycle failure — diagnostic release

2026-09-22. Existing isolated checkout /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition. User permits small internal changes; goal remains fullPhase1. Current owner-approval source acceptance is withheld.

## Actual failure

Root full69-module aggregate29544 ended36a877 exit1:1failed,2882passed,2warnings,1853.26s. Exact failure is tests/integration/identity/test_production_container_wiring.py::test_production_stop_joins_inflight_expiry_drain_before_lease_release at1133 await entered.wait() within asyncio.timeout(2) at1132. No failure of the actual release-order assertion was reported. Unchanged isolated diagnostic22135/ae7dd4 passed1case1warning0.91s before aggregate finished; that does NOT clear the failure. Root all122 frozen inputs poste25647 and E2E134ab9 matched. All root runtime handles now TERMINAL. Sole Python/SQL lane RELEASED to assigned diagnostician; root remains text-only.

Full terminal output:

=================================== FAILURES ===================================
____ test_production_stop_joins_inflight_expiry_drain_before_lease_release _____
tests/integration/identity/test_production_container_wiring.py:1133: in test_production_stop_joins_inflight_expiry_drain_before_lease_release
    await entered.wait()
/Users/smishra9/.local/share/uv/python/cpython-3.12.14-macos-aarch64-none/lib/python3.12/asyncio/locks.py:212: in wait
    await fut
E   asyncio.exceptions.CancelledError

The above exception was the direct cause of the following exception:
tests/integration/identity/test_production_container_wiring.py:1132: in test_production_stop_joins_inflight_expiry_drain_before_lease_release
    async with asyncio.timeout(2):
               ^^^^^^^^^^^^^^^^^^
/Users/smishra9/.local/share/uv/python/cpython-3.12.14-macos-aarch64-none/lib/python3.12/asyncio/timeouts.py:115: in __aexit__
    raise TimeoutError from exc_val
E   TimeoutError
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

tests/integration/memory/test_direct_memory_approval_history.py::test_supplied_context_drift_is_denied_without_mutation[nested_binding]
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/pydantic/main.py:475: UserWarning: Pydantic serializer warnings:
    PydanticSerializationUnexpectedValue(Expected `uuid` - serialized value may not be as expected [field_name='proposal_id', input_value='forged', input_type=str])
    return self.__pydantic_serializer__.to_python(

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ============================
FAILED tests/integration/identity/test_production_container_wiring.py::test_production_stop_joins_inflight_expiry_drain_before_lease_release
1 failed, 2882 passed, 2 warnings in 1853.26s (0:30:53)

## Goal and allowed work

Determine actual cause with evidence, then report a minimal supported correction proposal. Do not classify as flaky or fixed solely because a rerun passes. Distinguish early startup exception hidden by gather(return_exceptions=True), slow realSQL setup, failure to enter second factory scope, and genuine start/stop coordination defect. Diagnose before any production change.

You may edit ONLY the named failing test function and tightly scoped diagnostic support in the same tests/integration/identity/test_production_container_wiring.py, plus the report .superpowers/sdd/owner-approval-lifecycle-diagnostic-report.md. Preserve existing2s timeout and all current ordering/safety assertions. You may add failure-preserving observation of the actual starting task and stage timings/stacks/errors to diagnose; it must not detach tasks or swallow secondary failures. No broad harness rewrite, increased timeout, production edit, warning suppression, xfail/deselect or test replacement. Ask root with evidence for production or other-file scope extension. Existing original beforecopy is .superpowers/sdd/owner-approval-lifecycle-diagnostic-before/tests/integration/identity/test_production_container_wiring.py, cmpca8301 equal, SHA4bd875dae4324f53f97d25a163dd9f6b1f8efc3328dca4a2edb7143b95595131.

Suggested sequence: read exact test and real lifecycle callers; run containing module once unchanged with useful traceback; add bounded diagnostic visibility if needed; use focused/preceding-module prefix evidence to distinguish hidden failure from delay. Do NOT repeat full69/31minute aggregate merely to rediscover an uninstrumented timeout. Do not repeatedly run passing selector and call it proof of repair. Maintain literal command/handle/outcome log and freeze bytes while each run consumes them. Report every live handle promptly, then terminal. Finish with concrete cause supported by observation OR precise remaining uncertainty and next discriminate—not a speculative patch.

## Source leads (not causal findings)

Source-only reviewer traced test single2s budget covering initial expiry SQL drain plus second factory entry before entered(:1104–1107), then stop/cancel and joined shutdown. Finalizer currently gathers starting with return_exceptions=True(:1150), which could obscure startup exception. Intended lifecycle: container.py:3085→1469 drain; stop:3162 sets stop_requested; before_lease_release:2527→lifecycle.py:365→container.py:1552 cancels and gathers starting with close_factory_on_failed_start=False. Then lease release; identity.stop:3194→1625 closes factory. Required release tuple(True,True,False). These paths/test were unchanged by current correction except EnrollmentService dependency construction. See .superpowers/sdd/prepared-expiry-lifecycle-report.md V2 section for original genuineRED/core_process_lease_not_held and accepted ordering repair. Do not undo it.

## Authority

Use systematic-debugging and TDD for any later proposed implementation. No Git writes/stage/commit/worktree/cleanup; no install/network/browser/listener/SSH/VPN/Reachy/provider/native/realDB/credentials. Existing venv/private synthetic SQLCipher only. apply_patch for edits; no Python fileIO. No process discovery/broad kill, only exact owned handles. No overlapping source edits/import consumers. No futureOwnerSearch implementation release. Report alone is not final owner-approval/Phase1/home acceptance.
