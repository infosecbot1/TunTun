# Task 1 — bounded lexical operation registry

Status: DONE, frozen for independent review.

## Changed paths

- `apps/core/src/tuntun_core/services/privacy/operation_lifetime.py` (new)
- `tests/unit/privacy/test_operation_lifetime.py` (new)
- `.superpowers/sdd/provider-operation-drain-task-1-report.md` (new)

No other files intentionally changed; no Git writes, commits, installations,
network, live services, credentials, browser, VPN or external databases used.
Baseline preservation across other agents remains the root agent's aggregate gate.

## Implementation

Exact optional native-authority pairing; opaque identity-checked bindings, leases
and drains; read-only authority property; lazy thread/loop affinity; defaults
1/16/4 and exact positive integer upper limits 16/256/16. Admissions insert then
revalidate native permits and roll back failures. Turn retirement deletes live
state without tombstones. Entry identity keys avoid task hashing/equality.

Lexical task binding uses base Future callback/done/removal APIs and binding tokens.
Suspension keeps coverage live across actual generator driver migration; cleanup
resume permits native closure and sealed turns. Finish requires the executing
owner (or a dead owner's terminal cleanup), is idempotent, and removes callbacks.
Other live tasks cannot erase coverage. First fault enum and saturated count are
private; sticky faults expose `operation_coverage_unproven` and permit cleanup.

Bounded private waiters never cancel work. Drain waiting validates finite numeric
deadlines and rechecks identity, seal and coverage on successful or exceptional
wake. No retained-future, global drain, transport, native reopen or cancellation
controller API was introduced.

## TDD evidence

All commands ran from the assigned worktree. Initial tests preceded implementation.

1. `.venv/bin/pytest tests/unit/privacy/test_operation_lifetime.py -q --tb=short`
   - RED exit 2: `ModuleNotFoundError: No module named
     'tuntun_core.services.privacy.operation_lifetime'`.
   - `1 warning, 1 error in 0.64s`.
2. Same command after initial implementation:
   - GREEN exit 0: `9 passed, 1 warning in 0.27s`.
3. Same command after additional adversarial coverage:
   - GREEN exit 0: `15 passed, 1 warning in 0.62s`.
4. Root clarified the omitted plan's upper limits, public fault string and finite
   deadline requirement. Added tests before implementation; same command:
   - RED exit 1: `9 failed, 18 passed, 1 warning in 2.40s`.
   - Three excessive-capacity cases and five invalid-deadline cases failed to
     reject; the common fault string assertion detected the old per-code string.
   - GREEN after implementation: `27 passed, 1 warning in 1.20s`.
5. Root inspection raised foreign-live-task finish and exceptional drain wake
   revalidation. Added real-task regressions first; same command:
   - RED exit 1: `3 failed, 27 passed, 1 warning in 0.76s`.
   - Foreign finish and suspended finish failed to reject; cancellation surfaced
     CancelledError instead of the concurrent sticky coverage failure.
   - Final GREEN exit 0: `30 passed, 1 warning in 0.52s`.

The one pytest warning is the existing LangChainPendingDeprecationWarning about
`allowed_objects` in langgraph/checkpoint/base, not a registry warning.

## Static verification

Initial `.venv/bin/ruff check apps/core/src/tuntun_core/services/privacy/operation_lifetime.py tests/unit/privacy/test_operation_lifetime.py`
reported one I001 import separation issue. Applied the normal formatter command:

`.venv/bin/ruff check --fix apps/core/src/tuntun_core/services/privacy/operation_lifetime.py tests/unit/privacy/test_operation_lifetime.py && .venv/bin/ruff format apps/core/src/tuntun_core/services/privacy/operation_lifetime.py tests/unit/privacy/test_operation_lifetime.py`

Output: `Found 1 error (1 fixed, 0 remaining).` and
`1 file reformatted, 1 file left unchanged`.

Final verification command (exit 0):

```sh
.venv/bin/pytest tests/unit/privacy/test_operation_lifetime.py -q --tb=short && .venv/bin/ruff check apps/core/src/tuntun_core/services/privacy/operation_lifetime.py tests/unit/privacy/test_operation_lifetime.py && .venv/bin/ruff format --check apps/core/src/tuntun_core/services/privacy/operation_lifetime.py tests/unit/privacy/test_operation_lifetime.py && .venv/bin/mypy --strict apps/core/src/tuntun_core/services/privacy/operation_lifetime.py
```

Output: `30 passed, 1 warning in 0.52s`; `All checks passed!`;
`2 files already formatted`; `Success: no issues found in 1 source file`.
Mypy additionally notes existing unused configuration sections for
LocalAuthentication, Quartz and Security.

## Self-review and coverage

Tests cover real native exact/None/foreign/stale/reopen cases, insertion rollback,
actual lexical owner exit, queued stale callbacks, callback rejection rollback,
actual generator task migration and explicit close, sealed retry rejection,
unknown household/turn identity, expired deadlines, cancelled waiters, 16/17 entry
capacity and 4/5 waiter capacity, 100 retired turns without live-map growth,
foreign thread and same-thread foreign loop, first fault preservation and count
saturation, fault after empty notification, and exceptional-wake fault checking.

No unresolved Task 1 implementation concern identified. Callback registration
failure is injected through the private callback-install method because the real
base Future method is immutable; owner exit and migration use actual asyncio
tasks. Independent consumer integration, aggregate baseline checks and review
remain owned by root.
