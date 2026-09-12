# Wake Playback Edge Session Report

## Result

DONE

Implemented `ReachyWakePlaybackSession` in `apps/edge/src/tuntun_edge/poc/reachy_wake_playback.py` with focused coverage in `tests/unit/edge/test_wake_playback_session.py`.

## Scope kept

- Added only the capture-free wake playback session module.
- Added only the focused wake playback session unit test file.
- Did not touch dispatcher, bundle, CLI, bootstrap, Core bridge, or existing `ReachyPttSession` implementation files.
- Did not access hardware, network, Keychain, providers, or `/opt`.

## TDD record

- RED 1: `tests/unit/edge/test_wake_playback_session.py` failed with `ModuleNotFoundError: No module named 'tuntun_edge.poc.reachy_wake_playback'`.
- GREEN 1: Happy path passed after adding the new session module.
- RED 2: Malicious capture/PTT controls failed because cleanup attempted to send through an already-closed guard.
- GREEN 2: Added poisoned-guard emergency send path for content-free ERROR/receipt and conservative `CLEANUP_INCOMPLETE`.
- RED 3: Peer EOF hung because `run()` waited for the handshake boundary after terminal cleanup.
- GREEN 3: Added terminal-aware handshake wait.
- RED 4: Runtime task creation failure leaked already-created wake tasks.
- GREEN 4: Added startup rollback teardown before returning `CLEANUP_INCOMPLETE`.
- RED 5: `stop()` before `run()` hung because no writer existed to flush STOP/receipt.
- GREEN 5: Added local-only pre-run cleanup path with idempotent receipt return.
- RED 6: Review regressions exposed unbounded `close_playback` / `transport.close` teardown and a cleanup coroutine leak when `task_spawner.start()` raised.
- GREEN 6: Added real-loop bounded cleanup tasks, retained pending cleanup tasks, bounded transport close, cancellation-preserving close handling, and explicit candidate coroutine closure on failed spawn.
- RED 7: Cancellation-resistant `close_playback` did not complete within the focused regression timeout because the post-cancel join awaited the child task unbounded.
- GREEN 7: Changed the post-cancel join to shield and retain pending cleanup tasks without swallowing caller cancellation.
- RED 8: Cancellation-resistant local cleanup leg left `run()` pending because timed-out cleanup observations cancelled and then gathered pending tasks unbounded.
- GREEN 8: Added bounded cleanup-leg cancellation observation with retained pending-task ownership and truthful incomplete receipt/outcome.
- RED 9: Cancellation-resistant `transport.close()` could remain pending after `run()` returned because transport close happened after the only retained-task drain.
- GREEN 9: Added a final bounded retained-task drain after transport close so retained close tasks receive final cancellation/observation before session return.
- RED 10: Scalar `BaseException` from cleanup legs and `close_playback` was mapped to ordinary cleanup/playback failure instead of preserving fatal precedence.
- GREEN 10: Deferred scalar fatal propagation until after safe receipt/local cleanup, while ordinary exceptions remain conservative incomplete/failed cleanup evidence.

## Behavioral coverage

The focused session tests prove:

- Exact happy path with real binary frame encoding/decoding, `SESSION_OPEN -> SESSION_READY -> PLAYBACK_START -> PCM -> PLAYBACK_END -> SAFETY_RECEIPT -> SAFETY_ACK`, complete receipt, and completed outcome.
- Capture-forbidden media fake raises on capture/recording APIs; production does not call capture methods or `stop_recording`.
- Edge emits no PCM, capture controls, or PTT controls.
- Malicious capture/PTT controls fail closed with no media effects.
- Stop before provider playback cannot later start playback.
- Stop during playback closes local playback, suppresses late PCM effects, and waits for late `PLAYBACK_END` before receipt.
- Missing late `PLAYBACK_END`, missing ack, negative ack, peer EOF, handshake timeout, and absolute turn timeout are conservative terminal outcomes.
- Playback open/write/close failures fail closed with `PLAYBACK_FAILED`.
- Runtime task construction failure at writer/playback/reader/watchdog creation has no pending wake task leak.
- Stop before run and concurrent stop calls are idempotent and bounded.
- Run cancellation emits CANCEL, completes cleanup, and re-raises cancellation.
- Cleanup leg false/raise/hang produces an incomplete receipt and `CLEANUP_INCOMPLETE`.
- Hanging and cancellation-resistant playback close paths are bounded and leave no wake task after retained cleanup completes.
- Hanging transport close is bounded after a completed turn.
- Cleanup operation spawn failure closes candidate coroutines; warning-as-error coverage verifies no unawaited coroutine warning.
- Cancellation-resistant cleanup legs and transport close paths are bounded, retained, and drained without unobserved pending wake tasks.
- Scalar fatal cleanup and close failures are re-raised by identity after safety receipt/local cleanup completes.

## Verification

- `.venv/bin/python -m pytest tests/unit/edge/test_wake_playback_session.py -q`
  - `32 passed, 1 warning`
- `.venv/bin/python -m pytest tests/unit/edge/test_wake_playback_session.py::test_cancellation_resistant_cleanup_leg_timeout_is_bounded_and_retained tests/unit/edge/test_wake_playback_session.py::test_scalar_fatal_cleanup_leg_is_preserved_after_safe_receipt tests/unit/edge/test_wake_playback_session.py::test_scalar_fatal_close_playback_is_preserved_after_safe_receipt tests/unit/edge/test_wake_playback_session.py::test_cancellation_resistant_transport_close_gets_final_bounded_drain -q`
  - `4 passed, 1 warning`
- `.venv/bin/python -m pytest tests/unit/edge/test_wake_playback_session.py::test_hanging_close_playback_is_bounded_and_does_not_leak_tasks tests/unit/edge/test_wake_playback_session.py::test_cancellation_resistant_close_playback_is_retained_without_blocking tests/unit/edge/test_wake_playback_session.py::test_hanging_transport_close_is_bounded_after_completed_turn tests/unit/edge/test_wake_playback_session.py::test_failed_cleanup_task_spawn_closes_candidate_coroutines -q`
  - `4 passed, 1 warning`
- `.venv/bin/python -m pytest tests/unit/poc/test_framing.py -k wake_playback -q`
  - `26 passed, 122 deselected, 1 warning`
- `.venv/bin/python -m pytest tests/unit/edge/test_reachy_ptt.py -k 'stop or cleanup' -q`
  - `124 passed, 140 deselected, 1 warning`
- `.venv/bin/python -m ruff format apps/edge/src/tuntun_edge/poc/reachy_wake_playback.py tests/unit/edge/test_wake_playback_session.py --check`
  - `2 files already formatted`
- `.venv/bin/python -m ruff check apps/edge/src/tuntun_edge/poc/reachy_wake_playback.py tests/unit/edge/test_wake_playback_session.py`
  - `All checks passed!`
- `.venv/bin/python -m mypy --strict apps/edge/src/tuntun_edge/poc/reachy_wake_playback.py`
  - `Success: no issues found in 1 source file`
- `.venv/bin/python -m py_compile apps/edge/src/tuntun_edge/poc/reachy_wake_playback.py tests/unit/edge/test_wake_playback_session.py`
  - passed
- `.venv/bin/python -c "import ast, pathlib; paths=('apps/edge/src/tuntun_edge/poc/reachy_wake_playback.py','tests/unit/edge/test_wake_playback_session.py'); [ast.parse(pathlib.Path(path).read_text(), filename=path, feature_version=(3, 11)) for path in paths]"`
  - passed
- `git diff --check -- apps/edge/src/tuntun_edge/poc/reachy_wake_playback.py tests/unit/edge/test_wake_playback_session.py`
  - passed

## Notes and concerns

- The session intentionally treats `recording_stopped=True` as structural: it never owns or opens recording and never calls `stop_recording`.
- Protocol-poison paths emit emergency content-free ERROR/receipt frames without trying to revive the closed guard; final outcome remains conservative `CLEANUP_INCOMPLETE`.
- Existing unrelated worktree changes from other workers were present and left untouched.
