# Core Wake Playback Supervisor Report

## Scope

- Added `apps/core/src/tuntun_core/services/poc/wake_playback_supervisor.py`.
- Added `tests/unit/poc/test_wake_playback_supervisor.py`.
- Did not edit dispatcher, SSH, bundle, or Edge-owned files.

## TDD trail

- Wrote the focused wake playback supervisor test file before production code.
- Observed RED with:
  - `UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/unit/poc/test_wake_playback_supervisor.py -q`
  - Failure: `ModuleNotFoundError: No module named 'tuntun_core.services.poc.wake_playback_supervisor'`.
- Implemented the minimal supervisor against the existing `CapturedTurn`, `VoiceTurnPort`, `ProviderCancellationPort`, `PttBridgePort`, `DeadlineGuard`, `SpeechChunk`, transport limits, and `WakePlaybackDuplexGuard`.

## Behavior covered

- Happy path consumes one already-owned post-wake `CapturedTurn`, sends `SESSION_OPEN`, waits for `SESSION_READY`, invokes the pipeline once, emits playback-only media/control frames, waits for a complete safety receipt, sends `SAFETY_ACK(accepted=True)`, and returns `COMPLETED`.
- No heartbeat, PTT, capture controls, or Edge-to-Core media are emitted by the supervisor.
- Invalid/missing nonpositive wake handoff generations are rejected and clear the captured PCM before any bridge or pipeline work.
- Provider schema/bounds failures, missing/duplicate/final-marker errors, timeout, iterator close failure, quarantine failure, cancellation, and scalar fatal behavior are covered.
- STOP during provider cancels provider transport and completes receipt/ack cleanup as `CANCELLED`.
- STOP during playback without an exact locally closed playback lane fails closed as `CLEANUP_INCOMPLETE`; provider transport is still closed and no unsafe ack is emitted.
- Malicious Edge PCM/capture/PTT/wrong-turn/early-receipt/EOF/missing-receipt/incomplete-receipt/send/close failure paths are covered.
- Run-twice, constructor clock mismatch, captured PCM clearing, playback buffer wiping, bridge close, task teardown, and external cancellation are covered.

## Verification

- `UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/unit/poc/test_wake_playback_supervisor.py -q` -> 30 passed.
- `UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/unit/poc/test_session_supervisor.py -q` -> 116 passed.
- `UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/contract/test_poc_wake_handoff_contract.py tests/integration/test_wake_handoff_contract.py -q` -> 19 passed.
- `UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/integration/test_poc_stop_cleanup.py -q` -> 3 passed.
- `UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/integration/test_poc_ptt_loop.py -q` -> 20 passed.
- `UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/contract/reachy/test_duplex_transport.py -q` -> 29 passed.
- `UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/unit/poc/test_framing.py -q` -> 148 passed.
- `UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run ruff check apps/core/src/tuntun_core/services/poc/wake_playback_supervisor.py tests/unit/poc/test_wake_playback_supervisor.py` -> passed.
- `UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run mypy --strict apps/core/src/tuntun_core/services/poc/wake_playback_supervisor.py` -> passed.
- `UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run python -m py_compile apps/core/src/tuntun_core/services/poc/wake_playback_supervisor.py tests/unit/poc/test_wake_playback_supervisor.py` -> passed.
- `git diff --check -- apps/core/src/tuntun_core/services/poc/wake_playback_supervisor.py tests/unit/poc/test_wake_playback_supervisor.py` -> passed.

## Concerns

- The implemented supervisor deliberately fails closed when Edge STOP arrives during playback before Core can prove an exact `PLAYBACK_END` and receipt/ack sequence. This preserves the guard's safety receipt ordering, but it means that particular interrupted-playback path reports `CLEANUP_INCOMPLETE` rather than `CANCELLED`.
- The implementation reuses service-local private helpers from `session_supervisor.py` (`_OutboundLane`, `_Draft`, strict `SpeechChunk` validation, wiping, and cleanup helpers) to avoid duplicating proven bounded-send and content-scrubbing behavior. This is intentionally narrow, but those helpers are still private.
