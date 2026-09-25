# Capture-Free Edge Wake Playback Session

## Goal

Implement a bounded Edge session that receives one already-generated Core response and plays it on Reachy, while proving the session has no microphone/capture capability.

## Global constraints

- Strict TDD: write focused failing tests and record RED before production code.
- Do not touch dispatcher, bundle, Core bridge, or CLI/bootstrap files; another worker owns those.
- Do not access physical hardware, network, Keychain, providers, or `/opt`.
- Build a sibling to `ReachyPttSession`, not a subclass/mode. Do not refactor the large PTT implementation in this slice.
- Use committed `WakePlaybackDuplexGuard` and existing binary frame types.
- The constructor must not accept, create, or retain `EdgeCaptureInputPort`, a capture buffer, or any capture binding.
- No code path may call `open_capture`, `read_capture`, `close_capture`, `start_recording`, `get_audio_sample`, or `stop_recording`.
- All public errors and protocol failures are content-free; private PCM never enters logs/errors/reprs.

## Required session flow

Create `apps/edge/src/tuntun_edge/poc/reachy_wake_playback.py` with `ReachyWakePlaybackSession` and focused tests in `tests/unit/edge/test_wake_playback_session.py`.

1. Start bounded reader/writer/playback/cleanup/watchdog tasks. No capture or acoustic-stop task.
2. Accept Core `SESSION_OPEN(REACHY_LOCAL)` within the existing session-ready boundary and emit Edge `SESSION_READY(REACHY_LOCAL)`.
3. Wait under one absolute turn deadline for Core `PLAYBACK_START`; no heartbeat frames are used because the wake guard intentionally rejects them.
4. On `PLAYBACK_START`, open playback; on Core PCM, perform bounded writes; on `PLAYBACK_END`, close playback and clear the owned playback buffer.
5. Run the same conservative local safety barrier: new capture remains rejected, recording stopped, playback stopped, motion stopped, audio reactive disabled, and owned buffers cleared.
6. Emit exact `PttSafetyReceipt`, wait for Core `SAFETY_ACK`, and return the guard/final outcome.
7. Expose `final_outcome`, `final_safety_receipt`, and an idempotent bounded `stop(source)`/close path suitable for later production composition.

## Stop/privacy/error behavior

- Stop/cancel before playback emits Edge STOP/CANCEL as appropriate, runs local safety cleanup, sends a receipt, and cannot subsequently begin playback.
- Stop during playback immediately prevents new media effects and closes playback/buffers. Continue protocol observation only long enough to receive late Core `PLAYBACK_END`; the guard must not accept/send a receipt while logical playback is still open. Timeout yields `CLEANUP_INCOMPLETE`.
- Core ABORT/ERROR, peer EOF, malformed/capture frames, watchdog expiry, send/read failure, ordinary cancellation, repeated cancellation, task-factory failure, and arbitrary `BaseException` must all fail closed, observe owned tasks, clear buffers, and attempt all independent safety cleanup legs.
- Do not implement acoustic stop or no-AEC mic fallback in this session; there is deliberately no microphone.

## Deadlines and bounds

Reuse the existing PTT constants/semantics where compatible: 5s handshake, 0.5s transport send, 90s playback wall, 310s absolute turn, 2s cleanup observation, 2.5s receipt send, 3.5s safety ack, and 4s teardown. Do not silently broaden them. Bound queue sizes and retained tasks.

## Required tests

Use real frame encoding/decoding and deterministic fakes. At minimum prove:

- exact happy path and complete receipt/ack;
- a `CaptureForbiddenMedia` fake whose capture methods raise is never touched;
- every emitted Edge frame contains no PCM/CAPTURE_START/CAPTURE_END/PTT control;
- malicious capture/PTT controls and Edge-directed PCM cause protocol rejection with zero new media effects;
- provider-delay stop cannot later start playback;
- stop during playback closes local media and waits for late `PLAYBACK_END` before receipt;
- missing late end, incomplete cleanup, missing/negative ack, peer EOF, read/write/open/write/close failure, deadline, cancellation storms, task construction failures, and scalar-fatal errors leave conservative final outcome and no task/buffer leak;
- exact turn/direction/sequence and transport format enforcement comes through the guard;
- existing PTT session tests remain green.

Run the new full test file, the wake framing subset, the most relevant existing PTT stop/cleanup regressions, Ruff format/check, strict mypy for the new production module, Python 3.11 parse/compile check, and `git diff --check`. Commit only the new session and its tests.
