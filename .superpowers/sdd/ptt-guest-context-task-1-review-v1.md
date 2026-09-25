# Guest context task review v1

Spec Compliance: Mostly compliant; exception preservation needs fixes.
Task Quality: Needs fixes.
Independent reviewer: ptt_guest_context_review. No suites rerun or checkout changes.

## Strengths
- installed_live_cloud.py:483,575 uses context-only admission and validates exact household/device/context bindings; purpose and freshness checks unchanged.
- live_voice.py:93,142,322 separates SQL admission, records manager ownership immediately, retains insertion ownership before commit.
- Real SQLCipher consent, repeated cancellation, replacement preservation, bound safety and unbound fail-closed tests cover substantive behavior.

## Important
live_voice.py:448 rethrows SystemExit/KeyboardInterrupt inside the separate task created by _observe_to_completion (:455), newly used by close, abort and failed-open cleanup (:215,224,232). Asyncio propagates these out of its task callback before the observer catches them. Actual helper probes confirmed both escaped loop.run_until_complete while the caller remained unfinished. Capture BaseException as an owned-task result and apply propagation/preservation in the caller.

## Minor
live_voice.py:467 checks caller.cancelling() as a boolean. A previously caught cancellation leaves it positive, so a later internal CancelledError is replaced by the empty shield proxy. Actual helper probe confirmed original identity was not preserved. Capture-as-result removes the ambiguity; cover prior handled cancellation.

## Boundary
No Critical findings. Current-schema timestamp witness limitation accepted; no schema expansion. Only focused in-memory asyncio probes ran. Root dispatched these two fixes to the existing implementer.

