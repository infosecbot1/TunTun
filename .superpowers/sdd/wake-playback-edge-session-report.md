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

## Verification

- `.venv/bin/python -m pytest tests/unit/edge/test_wake_playback_session.py -q`
  - `24 passed, 1 warning`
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
- `git diff --check -- apps/edge/src/tuntun_edge/poc/reachy_wake_playback.py tests/unit/edge/test_wake_playback_session.py`
  - passed

## Notes and concerns

- The session intentionally treats `recording_stopped=True` as structural: it never owns or opens recording and never calls `stop_recording`.
- Protocol-poison paths emit emergency content-free ERROR/receipt frames without trying to revive the closed guard; final outcome remains conservative `CLEANUP_INCOMPLETE`.
- Existing unrelated worktree changes from other workers were present and left untouched.
