# PTT turn finalization ownership implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkbox syntax for tracking.

**Goal:** Prevent cancellation from abandoning an already-owned PTT provider finalizer.
**Architecture:** One retained, shielded, joined cleanup task owns ordered finalizer/bridge/binding release.
**Tech Stack:** Python 3.12 asyncio and pytest using existing .venv.

## Global Constraints

- Caller cancellation, including repeated cancellation, never interrupts owned cleanup.
- Await provider finalization, bridge close and safety release to completion in that order.
- Preserve an existing primary error/cancellation and sanitize secondary notes.
- If there was no primary error, caller cancellation during cleanup propagates after cleanup.
- An operation that fails during cleanup is not successful.
- Provider-internal cancellation/failure is not mistaken for successful provider closure.
- Preserve all existing readiness, authority, Stop receipt and outcome checks.
- No installs, network, listeners, real DB, secrets, Keychain, provider or hardware calls.
- Existing .venv only, apply_patch edits, no staging/commit/git mutation, preserve dirty work.

## Task 1: Retain and join PTT turn cleanup

**Files:**
- Modify: `apps/core/src/tuntun_core/adapters/reachy/production_ptt.py`
- Create: `tests/integration/test_managed_reachy_ptt_cleanup.py`
- Report: `.superpowers/sdd/ptt-cleanup-task-1-report.md`

**Interfaces:** Preserve `ReachyA05TalkRuntime._run_turn`,
`ReachyLiveVoiceTurn.finalize(outcome)`, bridge.close and safety binding exit.
Consume real `OpenAITurnTransport`, `_OpenAITurnFinalizer`,
`run_live_cloud_reachy_managed`, and `ReachyLivePttSafetyAuthority` in tests.

- [x] Recreate the report's deterministic offline harness as a test. Reuse
  `tests.fixtures.reachy_a05_commissioning` for private synthetic ACTIVE state.
  Replace SSH connect/bridge, completed supervisor, provider client, sessions and
  outer production runtime with in-memory boundaries. Do not stub the real
  cleanup owners listed above. Event-gate provider.close:

```python
async def close(self) -> None:
    self.close_entered.set()
    await self.close_release.wait()
    self.closed = True
```

  Start the managed task, await close_entered, cancel it, let the loop process
  cancellation via a deterministic event/callback barrier (no elapsed sleeps),
  assert it is pending and later cleanup has not run. Release the close gate;
  require caller CancelledError only after client.closed, session terminalization,
  bridge safety receipt, binding release, context close and container stop.
  Always release gates/drain tasks in test finally so RED cannot leak tasks.
- [x] Run the new regression and record the expected failure before source edits.
- [x] Extract existing three-stage finally cleanup to a local async helper that
  returns its primary BaseException or None while retaining existing sanitation
  and secondary-note behavior. _run_turn owns a shielded task and records incoming
  caller cancellation while draining it. Core waiting pattern:

```python
cancellation: asyncio.CancelledError | None = None
while not cleanup.done():
    try:
        await asyncio.shield(cleanup)
    except asyncio.CancelledError as error:
        if cancellation is None:
            cancellation = error
    except BaseException:
        pass
try:
    cleanup_error = cleanup.result()
except BaseException as error:
    cleanup_error = error
```

  Keep ownership local to the adapter. Do not import bootstrap or release scripts.
  Combine results in priority order: original operation failure, then caller
  cancellation recorded during cleanup, then cleanup failure. Attach sanitized
  secondary notes instead of masking an earlier primary. No success when any exists.
- [x] Handle task-creation rejection without unawaited coroutine or orphan work:
  close the never-started coroutine, construct a fresh direct asyncio.Task on the
  running loop for the cleanup, drain it, and preserve creation failure as a
  sanitized failure when no earlier primary. Add a focused factory-rejection test.
- [x] Add event-gated parametrized regressions for repeated caller cancellation;
  cancellation during bridge close and safety release; existing operation
  failure plus cleanup cancellation/failure; provider-internal close failure or
  cancellation. Verify all later stages still run, no duplicate provider close,
  no early authority release, and no live task remains. Reuse fixtures to avoid
  duplicating the harness for every case.
- [x] Run `.venv/bin/python -m pytest -q tests/integration/test_managed_reachy_ptt_cleanup.py tests/unit/poc/test_reachy_a05_talk_runtime.py tests/unit/poc/test_openai_poc_voice.py tests/unit/poc/test_managed_live_cloud_runtime.py tests/unit/reachy/test_live_ptt_safety_authority.py`.
  Run scoped Ruff/format and strict mypy over production_ptt.py; disclose baseline diagnostics.
- [x] Self-review and write exact RED/GREEN results and limitations to the report.
- [x] Root prepares unstaged diff package, obtains independent spec/quality review,
  resolves findings, runs scoped verification and updates ledger. No commit.

## Self-review

The change remains at the resource owner and adds no provider retry or deadline
policy. Caller cancellation and cleanup-internal failure have separate evidence.
Only one source file and one new test module are owned by this task, independent
of the activation comparison repair.
