# Privacy session fence Task 1 implementation report

Date: 2026-09-21
Packet: `privacy-session-fence-task-1-v1`
Status: source/offline implementation complete; no commit created.

## Scope and changed paths

- `apps/core/src/tuntun_core/services/sessions/turn_coordinator.py`
- `apps/core/src/tuntun_core/services/sessions/manager.py`
- `tests/integration/test_native_session_admission.py`
- `.superpowers/sdd/privacy-session-fence-task-1-report.md`

Pre-existing dirty changes in `turn_coordinator.py` (cancellation ordering and formatting)
were preserved. No other pre-existing dirty path was edited by this task.

## Behavioral RED evidence

Initial required RED, before production edits:

```text
$ .venv/bin/pytest tests/integration/test_native_session_admission.py -q --tb=short
F                                                                        [100%]
E   Failed: DID NOT RAISE <class 'tuntun_core.services.sessions.manager.SessionRejected'>
1 failed, 1 warning in 0.31s
```

The failure was admission-not-rejected, not an import/fixture error. The transitional
fixture attached the exact native store to the exact coordinator and cancelled the
unexpectedly admitted turn in `finally`. It was replaced with the real constructor
as soon as the API existed.

Post-start exception-order regression RED (the narrow fix was temporarily removed
only to observe this test fail, then restored):

```text
$ .venv/bin/pytest tests/integration/test_native_session_admission.py::test_post_start_native_close_rejects_and_retains_actual_cancellation -q --tb=short
E   AssertionError: Regex pattern did not match.
E    Regex: 'session_rejected:privacy_blocked'
E    Input: 'session_rejected:busy'
1 failed, 1 warning in 0.44s
```

Capacity fallback / repeated caller-cancellation ownership RED:

```text
$ .venv/bin/pytest tests/integration/test_native_session_admission.py::test_cancelled_capacity_fallback_cannot_orphan_post_start_turn -q --tb=short
E   AssertionError: coordinator did not become idle
1 failed, 1 warning in 0.30s
```

This established that a caller cancellation received while direct fallback was
waiting for the coordinator lock could otherwise leave an unpublished ACTIVE turn
without an owner.

## GREEN implementation

`TurnCoordinator` now accepts and exposes one exact optional native authority and
checks an exact, current permit from that same store inside its lock immediately
before ACTIVE publication. The no-authority positional path remains supported and
rejects unexpected permits.

`SessionManager` captures before its lock await, rechecks the same permit after
coordinator start, translates privacy denials to `privacy_blocked`, retains the
original deferred permit, and clears all deferred fields together. Promotion never
recaptures. Post-start invalidation leaves manager/context maps unpublished and
signals cleanup outside the manager lock.

Rejected-start cleanup first uses the existing retained `_spawn_operation` owner.
If retention is unavailable, direct cancellation retries through caller
`CancelledError` only while that exact turn is still ACTIVE. Once coordinator state
shows a barrier, safety failure, or release, the remembered caller cancellation is
propagated. Other cleanup failures are contained and recorded.

Targeted GREEN evidence:

```text
$ .venv/bin/pytest tests/integration/test_native_session_admission.py::test_post_start_native_close_rejects_and_retains_actual_cancellation -q --tb=short
1 passed, 1 warning in 0.17s

$ .venv/bin/pytest tests/integration/test_native_session_admission.py::test_cancelled_capacity_fallback_cannot_orphan_post_start_turn -q --tb=short
1 passed, 1 warning in 0.16s

$ .venv/bin/pytest tests/integration/test_native_session_admission.py -q --tb=short
12 passed, 1 warning in 0.23s
```

## Final covering and static evidence

```text
$ .venv/bin/pytest tests/integration/test_native_session_admission.py tests/integration/test_session_exclusivity.py tests/integration/test_turn_cancellation.py tests/integration/test_turn_lifecycle.py -q --tb=short
109 passed, 1 warning in 0.72s

$ .venv/bin/ruff check apps/core/src/tuntun_core/services/sessions/turn_coordinator.py apps/core/src/tuntun_core/services/sessions/manager.py tests/integration/test_native_session_admission.py
All checks passed!

$ .venv/bin/ruff format --check apps/core/src/tuntun_core/services/sessions/turn_coordinator.py apps/core/src/tuntun_core/services/sessions/manager.py tests/integration/test_native_session_admission.py
3 files already formatted

$ .venv/bin/mypy --strict apps/core/src/tuntun_core/services/sessions/turn_coordinator.py apps/core/src/tuntun_core/services/sessions/manager.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']
Success: no issues found in 2 source files

$ .venv/bin/pytest tests/integration/test_native_session_admission_queue.py -q --tb=short
21 passed, 1 warning in 0.24s

$ .venv/bin/pytest tests/integration/test_native_session_admission.py tests/integration/test_native_session_admission_queue.py tests/integration/test_session_exclusivity.py tests/integration/test_turn_cancellation.py tests/integration/test_turn_lifecycle.py -q --tb=short
130 passed, 1 warning in 0.94s
```

The single pytest warning is inherited from `langgraph.checkpoint` about a future
`allowed_objects` default and is unrelated to this change.

## Self-review

- Exact authority identity, missing/foreign/closed/stale permits, no-authority
  compatibility, and reopened independently fresh admission are covered.
- Post-start tests assert the actual coordinator start returned before native close;
  phantom manager/context publication is rejected.
- Cleanup is dispatched outside the manager lock, remains retained after waiter
  cancellation, handles manager task-factory fallback and capacity fallback, and
  preserves coordinator SAFETY_BLOCKED ownership on physical/factory failure.
- Repeated fallback cancellation is intentionally retried only while the exact turn
  remains ACTIVE. The loop does not fabricate IDLE or bypass coordinator barriers.
- Existing 97 session/cancellation/lifecycle tests remain green.

## Concerns / handoff

- Native authority storage is process-global in the test runtime; every synthetic
  fixture explicitly reopens a previously closed word and post-start tests carry
  positive start controls to prevent vacuous passes.
- Complementary Task 1B queue and lock-wait regressions passed both independently
  and in the 130-test integrated session gate.
- Source is frozen for independent review. No network, installed database, real
  system, dependency, Git write, or commit was used.

## Review fix: remembered cancellation after safety ownership

The independent review found that the direct fallback recorded a
`SafetyBlockedError` and returned before propagating a caller cancellation already
deferred while waiting for the coordinator lock. A deterministic test gates that
lock, disables both task factory paths, cancels the requester twice, and releases
the gate before awaiting the request.

RED before the production fix:

```text
$ .venv/bin/pytest tests/integration/test_native_session_admission.py::test_repeated_cancellation_survives_both_factory_failure_until_safety_owned -q --tb=short
E   tuntun_core.services.sessions.manager.SessionRejected: session_rejected:privacy_blocked
1 failed, 1 warning in 0.37s
```

The minimal fix changes the recorded cleanup-failure exit from `return` to `break`.
This preserves the health record and reaches the existing cancellation epilogue
after the coordinator has published SAFETY_BLOCKED ownership.

GREEN and final review gates:

```text
$ .venv/bin/pytest tests/integration/test_native_session_admission.py::test_repeated_cancellation_survives_both_factory_failure_until_safety_owned -q --tb=short
1 passed, 1 warning in 0.29s

$ .venv/bin/pytest tests/integration/test_native_session_admission.py -q --tb=short
13 passed, 1 warning in 0.86s

$ .venv/bin/pytest tests/integration/test_native_session_admission.py tests/integration/test_native_session_admission_queue.py tests/integration/test_session_exclusivity.py tests/integration/test_turn_cancellation.py tests/integration/test_turn_lifecycle.py -q --tb=short
131 passed, 1 warning in 1.14s

$ .venv/bin/ruff check apps/core/src/tuntun_core/services/sessions/manager.py tests/integration/test_native_session_admission.py
All checks passed!

$ .venv/bin/ruff format --check apps/core/src/tuntun_core/services/sessions/manager.py tests/integration/test_native_session_admission.py
2 files already formatted

$ .venv/bin/mypy --strict apps/core/src/tuntun_core/services/sessions/manager.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']
Success: no issues found in 1 source file
```

The retained-cleanup test was also renamed and reworked to state what it actually
proves: denial has already completed while the separately retained cancellation
continues through a gated physical stop. Live repeated-cancellation behavior remains
covered by the gated fallback regressions. The inherited LangGraph warning remains
disclosed and unsuppressed.
