# Task 1 report: registered-turn cancellation ordering prerequisite

Date: 2026-09-21

Status: implemented and locally verified; no Git writes or commits.

## Scope and source state

- Starting and current HEAD: `f779ee813929fdcf142d4adc681d2704c83f3a09`.
- Production file changed: `apps/core/src/tuntun_core/services/sessions/turn_coordinator.py`.
- Behavioral test file changed: `tests/integration/test_turn_cancellation.py`.
- This report added: `.superpowers/sdd/privacy-turn-drain-task-1-report.md`.
- The inherited dirty worktree was preserved. No install, network, live hardware,
  credentials, environment, Git staging, commit, or push operation was performed.

## TDD evidence

RED, before any production edit:

```text
.venv/bin/pytest tests/integration/test_turn_cancellation.py -q --tb=short
3 failed, 47 passed, 1 warning in 0.50s
```

The three intended failures were:

- registered-work ordering observed `[False]` instead of required `[True]`;
- an injected empty-task join failure did not raise `SafetyBlockedError`;
- the stubborn-task path had one reconciliation request instead of zero.

Root independently reported the required real SQL RED before granting production
GO: observed scan-before-drain and durable state `reserved/not_claimed`, rather
than drain-before-scan and terminal release.

After the Task 1 source repair, root independently reran that SQL regression:
`1 passed, 1 warning in 0.52s`; the late reservation was `released/finished`, no
charge or provider call was created, and empty-proof replay left state unchanged.

Focused GREEN after the bounded production edit:

```text
.venv/bin/pytest tests/integration/test_turn_cancellation.py -q --tb=short
50 passed, 1 warning in 0.42s
```

The warning is inherited from `langgraph.checkpoint.base`:
`LangChainPendingDeprecationWarning` for the future `allowed_objects` default.

## Implementation and behavioral coverage

- Reachy initiation and tracked-join creation/order remain unchanged.
- Reconciliation creation is gated on a successful join with no pending task.
- `join_failed` prevents an exception with an empty original task tuple from
  qualifying as a drain; the active turn remains safety-blocked and no budget
  request is made.
- Stubborn tasks make zero reconciliation requests until terminal recovery,
  after which recovery makes exactly one.
- Failed physical safety still permits accounting after a successful drain and
  retains physical-safety failure precedence.
- The event-gated ordering regression observes the real delegating join stage;
  cleanup release does not depend on a budget call and all spawned test tasks are
  boundedly joined in `finally`.

## Covering verification

```text
.venv/bin/pytest tests/integration/test_turn_cancellation.py tests/integration/budget/test_expiry_reconciliation.py -q --tb=short
84 passed, 2 warnings in 8.96s
```

Warnings: the inherited LangChain pending deprecation above, plus
`PytestAssertRewriteWarning` because `tests.fixtures.provider_routes` was already
imported before pytest attempted assertion rewriting.

```text
.venv/bin/ruff check apps/core/src/tuntun_core/services/sessions/turn_coordinator.py tests/integration/test_turn_cancellation.py
All checks passed!

.venv/bin/ruff format --check apps/core/src/tuntun_core/services/sessions/turn_coordinator.py tests/integration/test_turn_cancellation.py
2 files already formatted

.venv/bin/mypy --strict apps/core/src/tuntun_core/services/sessions/turn_coordinator.py
Success: no issues found in 1 source file
```

Mypy also emitted the inherited configuration note that module sections for
`LocalAuthentication`, `Quartz`, and `Security` are unused.

The first formatter check exposed only pre-existing HEAD formatting in
`_matches_active_consent_challenge` at lines 141-150. `git show HEAD` confirmed
the baseline. With root's explicit authorization, Ruff mechanically formatted
the owned coordinator file. The file SHA-256 changed from
`86a4871972faf6433bb88b2ef95a0d13dd9fcea15d685ad825fd70c28632b550` to
`b538ae3fc27936070f79c2ed924c7e16fb4a8af56257878b9e8ba1b91f5e1469`, while
the `ast.parse`/`ast.dump(include_attributes=False)` SHA-256 remained exactly
`cd3f1b33ca05b5f6bcf8fd4a629ece2cee2169889d5289116719dd3af258ad55` before
and after, proving the formatter-only baseline correction preserved Python AST.

`git diff --check` passes for both owned code/test paths.

## Self-review

The diff is limited to the specified ordering move, explicit join-failure state,
and the required behavioral tests. Public APIs, proof caching, task names,
timeouts, retained reconciliation ownership, late-registration rejection,
failure precedence, and recovery semantics are unchanged. This establishes only
drain-before-reconciliation for coordinator-registered tasks; it does not claim
global privacy quiescence for PTT, search, or detached operations.
