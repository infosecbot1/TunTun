# Local presence async — independent task review

Reviewer: local_presence_async_review. Source-only; no tests/statics/native actions.

Final Spec Compliance: COMPLIANT.
Final Code Quality: APPROVED.
No Critical, Important or Minor code findings remain.

## Initial finding and resolution

Initial review was ISSUES / NEEDS FIXES. Important: a cancelled asyncio wrapper
could detach the eventual underlying thread exception, despite retaining safe
admission. _finished skipped a cancelled task and run published only its terminal
event. No authority bypass was found.

ROOT reproduced four failing regressions, then added synchronous worker-origin
reporting. Re-review confirms services/auth/local_presence.py:206-225 observes
escaping BaseException before wrapper detachment, emits fixed sanitized messages,
re-raises, and acknowledges terminal state in finally. At :213-218 expected
cancellation requires token cancellation, exact built-in RuntimeError, exact args.
Logging occurs outside the attempt lock and includes no native payload/traceback.
_finished only consumes the task outcome, so it does not duplicate diagnostics.

Tests/unit/auth/test_local_presence_async.py:342-445 covers caller/wrapper
cancellation, worker-thread reporting, secret suppression, zero service delivery,
retained admission, actual-thread-terminal acknowledgement, expected cancellation
and a matching error without token cancellation.

## Strengths and limits

Full before/native/after sampling stays outside the loop; snapshot equality remains.
Cancelled/late/reentrant callbacks cannot issue authority. Ordinary denial reaches
the unchanged service denial audit. Native invalidation occurs outside state locks.
Binding mismatch is checked before observation; focused outside-diff review found
AuthContext/binding frozen through ContractModel, avoiding mutable-binding TOCTOU.
Existing two-argument evaluator injection remains compatible.

Inherited LangChain PendingDeprecationWarning is a non-blocking Minor environmental
warning, retained unsuppressed. Actual native/PyObjC, physical presence and installed
qualification remain unverified. This is a task gate, not full Phase 1/branch review.

