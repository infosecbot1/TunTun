# Task 3 corrective independent review v2

## Spec compliance

- **Spec compliant for this task scope.** I1, I2 and I3 are closed by the corrective packet; the unchanged production composition retains the v1 assessment. No new public contract, authority or production behavior is introduced by these three test-file corrections.
- Reviewed both corrective reports in full and the 1,048-line v1-relative packet. Independently verified packet SHA256 `3a0611e0ca42337f528f0350437746fb5bc68f66ce61aa0e83717901bebe8dde`. Recovered the initially truncated opening diff fragment only; no changed-source reread or test rerun.
- **Cannot verify from this diff:** the still-running root 19-module final gate and unchanged Task 1/2/4 implementations are outside this corrective review. The installed `create_owner_app` caller assembly remains separate unfinished project work. This approval does not assert whole-project completion or external-connection/native-thread/HTTP-delivery atomicity.

## Strengths and prior finding closure

- **I1 closed:** `tests/integration/test_owner_privacy_http.py:426,541` now records the exact preparation, second ordinary authentication, separate external commit and second combined-reader authorization sequence. Both owner-generation and second-eligible-owner cases require the real combined helper's exact `PermissionError`, no finalization, no reader commit, distinct closed reader transactions and exact unavailable HTTP response. The external commit happens after successful ordinary authentication has completely returned, not inside the reader UoW.
- **I2 closed, final cleanup drift:** `tests/integration/test_owner_privacy_http.py:607,634` gates the exact second reader's sync `UnitOfWork.__exit__`. Assertions establish completed explicit rollback, inactive but not-yet-closed sync transaction, request ownership and both successful authorization passes before mutation. Native token, same-token observation revision and installed graph identity changes occur during actual awaited cleanup. The real worker exit executes in `finally`; failed validation prevents finalization and returns unavailable.
- **I2 closed, queued contender:** `tests/integration/test_owner_privacy_http.py:691` positively signals a contender attempting the locked same factory while final worker cleanup is held. There is no intervening await between its signal and lock acquisition. The test observes the pending contender and request ownership before releasing cleanup, then asserts exact cleanup-complete → synchronous finalize → contender-resumed order. Finalization verifies closed/inactive sync objects, cleared async references, unlocked factory, no factory owner and no reader commits. Request and contender creation are protected, and both tasks are cancelled/joined in `finally` if necessary.
- **I3 closed:** `tests/integration/test_owner_privacy_http.py:767` injects the real observation-store constructor fault before production construction. Authority, worker, supervisor and reconciler consistently retain missing observers; native CLOSED remains installed. Actual accessor/binding and builder composition succeed, GET is unavailable, and the constructor count remains one. The former snapshot-fault test is preserved under an accurate name.
- **M1 closed:** `tests/integration/test_owner_offline_http.py:125,255` and `tests/integration/test_owner_reachy_access_http.py:49,169` protect newly owned resources from factory creation onward and independently attempt cleanup, preserving an existing primary failure with notes. The offline witness at `:516` invokes each real cleanup before injecting failure and proves later lease/factory cleanup still occurs.

## Issues

### Critical

- None.

### Important

- None remaining in this corrective scope.

### Minor / retained qualification

- **M2 retained as a nonblocking validation qualification:** both reports explicitly retain the existing LangGraph `allowed_objects` warning. The prior combined run also had pytest assertion-rewrite warnings and an existing strict-check configuration note. Author-reported 15 Privacy HTTP tests and 13 offline/Reachy tests are not warning-free or independent reviewer executions. No dependency/configuration change is requested within this task to hide those warnings.

## Named outside-packet check

- Risk: a contender's signal might precede a different await rather than prove queuing on the factory lock. Checked unchanged `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:302–328`: the first await in `__aenter__` is `_transaction_lock.acquire()`. Combined with the packet's no-await signal-to-entry path and asserted locked/request-owned factory, the event barrier establishes the intended queued contender. No other outside implementation investigation or suite rerun was needed.

## Assessment

**Task quality: Approved.** The corrections replace generic 503 and loosely selected exit witnesses with specific real-authorization outcomes, exact transaction identity selection and event-controlled cleanup ordering. Prior production review remains applicable; acceptance of the final combined test gate belongs to root.
