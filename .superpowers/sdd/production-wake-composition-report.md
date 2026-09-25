# Production wake composition report

## Result

Implemented a non-reentrant `ReachyA05WakeRuntime` that composes one exact
Reachy-local capture into the governed provider and playback-only supervisor path.

## Safety properties

- Active `reachy_local` deployment and active bundle are required before capture.
- The complete commissioning expectation is checked before capture, after capture,
  by the playback SSH bridge, and once more after playback readiness before provider
  creation.
- Playback dispatch is bound to the captured turn ID and handoff generation.
- The original one-shot `CapturedTurn` enters the supervisor exactly once; no PTT or
  second-capture bridge is used.
- Concurrent turns on one runtime are rejected before a second capture starts.
- Captured PCM is cleared synchronously before asynchronous provider/SSH cleanup.
- Provider finalization, playback close verification, and safety release all run on
  success/failure/cancellation paths.
- Expected failures are content-free; caller cancellation and scalar fatal cleanup
  failures retain precedence.

## Verification

- 11 focused runtime tests passed.
- 69 combined runtime, SSH wake capture, SSH wake playback, and Core wake playback
  supervisor tests passed.
- Ruff check and format, strict mypy, py_compile, Python 3.11 AST grammar, and Git
  diff checks passed.
- Only the repository's existing LangGraph pending-deprecation warning appeared.

## Remaining boundary

This is local software composition only. It neither enables hardware/provider access
nor proves the physical POC. The Edge production playback builder, signed real model
assets, owner-attended device/provider qualification, and physical evidence remain
separate gates.
