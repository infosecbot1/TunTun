# Closed operation observation final test correction report

Date: 2026-09-21

## Scope and edits

Only `tests/unit/privacy/test_closed_operation_observation.py` changed for the
correction. Production source, SQL witnesses, unrelated tests, formal design and
plan documents, Git state, dependencies, and external systems were not changed.

- Wrapped every started waiter task in the identified body, retirement,
  mixed-capacity, timeout/cancellation, ordinary-close, and threaded-transition
  cases in unconditional `finally` cleanup. Each cleanup cancels a still-live
  task and gathers every retained task with `return_exceptions=True`, preserving
  the primary test failure while consuming terminal exceptions.
- Retained the existing late-child cleanup unchanged.
- Resolved the hostile `HookedFuture` with base `asyncio.Future.done` inspection
  on every exit, without invoking its overridden `done` hook.
- Added a real retained child `Task` which blocks on an explicit `Event`, is
  retained before lexical body finish, and after native close calls both global
  `require_not_joining(asyncio.current_task())` and global `wait`. Both reject
  `operation_self_join` with no waiter slot used. After the child is terminal
  and callback processing gets a loop turn, a real closed-operation proof is
  acquired and checked. The child is also unconditionally cancelled/joined.

No production deadline was increased and no production behavior changed.

## RED/GREEN and first-green evidence

### I1 test-harness RED

Before the edit:

```text
PYTHONPATH=. .venv/bin/python .superpowers/sdd/closed_observation_cleanup_probe.py
exit 1
controlled_test_failure: owned=2, still_live_after_test=2
AssertionError: test failure escaped with 2 live waiters
terminal chunk: cc24de
```

This is a test-harness cleanup RED, not a production behavioral RED. The probe's
own diagnostic cleanup joined both escaped tasks before it raised.

### I1 test-harness GREEN

After the final edit, the same probe was run unchanged:

```text
PYTHONPATH=. .venv/bin/python .superpowers/sdd/closed_observation_cleanup_probe.py
exit 0
controlled_test_failure: owned=2, still_live_after_test=0
terminal chunk: fc3323
```

The injected primary assertion was still reached, and no waiter escaped the
test.

### M1 first-green coverage

`test_retained_task_rejects_global_self_join_without_waiter` passed on its first
execution as part of the focused file run. This is first-green coverage of the
existing implementation, not evidence of a production defect or a production
RED/GREEN cycle. The final focused run also passed it.

## Verification

- `.venv/bin/pytest -q tests/unit/privacy/test_closed_operation_observation.py`
  — exit 0; `24 passed, 1 warning in 0.34s`; terminal chunk `06031a`.
- `.venv/bin/pytest -q tests/unit/privacy/test_closed_operation_observation.py tests/unit/privacy/test_operation_lifetime.py tests/unit/privacy/test_authority_store.py tests/integration/test_provider_operation_drain.py tests/integration/test_ptt_execution_lifetime.py tests/integration/search/test_search_operation_handoff.py --junitxml=.superpowers/sdd/closed-operation-observation-final-fix-covering.xml`
  — exit 0; `196 passed, 1 warning in 0.61s`; terminal chunk `2ff96b`.
- `.venv/bin/ruff check tests/unit/privacy/test_closed_operation_observation.py`
  — exit 0; `All checks passed!`; terminal chunk `e18572`.
- `.venv/bin/ruff format --check tests/unit/privacy/test_closed_operation_observation.py`
  — exit 0; `1 file already formatted`; terminal chunk `d83cce`.
- `git diff --check` — exit 0 with no output; terminal chunk `7051e2`.
  The corrected test is an existing untracked increment path in this worktree,
  so this Git command does not inspect that path; the Ruff format gate above is
  the direct formatting evidence for it.

Both pytest runs emitted the same pre-existing
`LangChainPendingDeprecationWarning` from
`langgraph/checkpoint/base/__init__.py:17` about the future default for
`allowed_objects`. There were no test failures, errors, skips, pending-task
warnings, or unobserved task-exception warnings.

The unresolved natural root-v3 search join failure remains outside this
correction. These passing focused/covering runs do not explain or close it.

## Final hashes and handle status

```text
d3c51a0cccee85416a479aab6256eb7bfbaf7f021aec91a85abb1ac3a221de9d  apps/core/src/tuntun_core/services/privacy/operation_lifetime.py
e5a0bca8ff96245487fc6810a1f0fa0c940f4e15d53d33a6cbbea37b56a270d2  tests/unit/privacy/test_closed_operation_observation.py
77bd728d0cd655488605a106d28cefe82e7af49e60ca4b400cf4929bcc0a7516  .superpowers/sdd/closed-operation-observation-final-fix-covering.xml
```

The production source hash is unchanged and matches the required value.

Terminal ownership at every edited site:

- body waiter: cancel-if-live plus gather;
- retirement waiter: cancel-if-live plus gather;
- mixed capacity turn/global waiters: both cancel-if-live plus one gather;
- timeout/cancellation waiter: cancel-if-live plus gather;
- ordinary-close waiter: cancel-if-live plus gather;
- threaded-transition waiter: cancel-if-live plus gather;
- real retained child task: gate release, cancel-if-live, plus gather;
- hostile retained `HookedFuture`: base-done checked and resolved if live;
- pre-existing late-child waiter and its two retained futures: unchanged
  unconditional terminal cleanup.

The final controlled failure probe independently observed zero live owned waiter
tasks on return.
