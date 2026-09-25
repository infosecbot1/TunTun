# Core Captured-Turn Wake Playback Supervisor

## Goal

Consume one already-owned post-wake `CapturedTurn`, run it through the existing governed `VoiceTurnPort`, send only playback frames over a playback-only bridge, and finish only after an exact Edge safety receipt/ack—without any second capture.

## Scope and constraints

- Strict TDD: write focused tests, run them RED, then implement.
- Create `apps/core/src/tuntun_core/services/poc/wake_playback_supervisor.py` and `tests/unit/poc/test_wake_playback_supervisor.py`.
- Do not touch dispatcher/SSH/bundle/Edge files; parallel workers own them.
- Avoid a broad refactor of `CorePttSessionSupervisor` in this slice. Reuse small proven deadline/PCM/wiping helpers only where their semantics are exact; do not subclass the full PTT supervisor and do not synthesize capture frames.
- Use existing `CapturedTurn`, `VoiceTurnPort`, `ProviderCancellationPort`, `PttBridgePort`, `PttSendCommit`, `MonotonicClock`, `DeadlineGuard`, `SpeechChunk`, transport bounds, and `WakePlaybackDuplexGuard`.
- No hardware, network, Keychain, real provider, filesystem, or `/opt` access.
- The supervisor owns every task and mutable byte buffer after `run(captured)` starts. All errors are content-free.

## Public interface

```python
class CoreWakePlaybackSupervisor:
    def __init__(
        self,
        *,
        bridge: PttBridgePort,
        pipeline: VoiceTurnPort,
        provider_cancellation: ProviderCancellationPort,
        clock: MonotonicClock,
    ) -> None: ...

    async def run(self, captured: CapturedTurn) -> PttSessionOutcome: ...
```

One instance runs once. `pipeline.clock is clock` is mandatory. `CapturedTurn.handoff_generation` must be a positive integer; exact deployment equality is enforced by the later runtime composition before construction/provider open, but the supervisor rejects a missing/nonpositive wake generation and clears the turn.

## Exact normal flow

1. Take ownership of the exact `CapturedTurn.turn_id`; initialize `WakePlaybackDuplexGuard` and bounded reader/writer tasks. Do not spawn heartbeat.
2. Send Core `SESSION_OPEN(REACHY_LOCAL)` and wait at most 5s for exact Edge `SESSION_READY`.
3. Only after ready, invoke the existing `VoiceTurnPort.run(captured)` once. It owns/clears the captured PCM according to the existing pipeline contract.
4. Collect strict `SpeechChunk` items into an owned mutable playback buffer with the existing 120s provider, 85s content, frame, byte, sample, final-marker, and iterator-close bounds. No empty/duplicate/missing-final or PCM-on-final chunk is accepted.
5. Send `PLAYBACK_START`, bounded Core PCM chunks, and `PLAYBACK_END` under existing 90s playback/310s total limits. Never send `PTT_START`, `PTT_SUBMIT`, `CAPTURE_START`, `CAPTURE_END`, heartbeat, or Edge-direction media.
6. Wait at most the existing cleanup-ack budget for an exact complete `PttSafetyReceipt` from Edge, send `SAFETY_ACK(accepted=True)` only when complete, then call guard `finish()` and return its outcome.
7. Close/observe bridge and all tasks and wipe all owned buffers before return.

## Interrupt and failure semantics

- Edge STOP/CANCEL/ERROR at any stage latches the corresponding conservative outcome, closes provider transport for this turn if provider work may exist, wipes buffers, sends priority ABORT/ERROR only when allowed by guard state, and completes receipt/ack cleanup.
- Provider open/iteration/schema/final-marker/timeout failure maps to `PROVIDER_FAILED`; partial playback is wiped.
- Playback/send failure maps to `PLAYBACK_FAILED` unless cleanup itself is incomplete.
- Peer EOF, malformed/capture/PTT/Edge-PCM frames, turn/sequence/direction mismatch, receipt before end, incomplete receipt, missing/negative ack, and poisoned guard fail closed.
- External cancellation is remembered, cleanup proceeds in an owned shielded task despite repeated cancellation, then the original `CancelledError` is re-raised.
- Scalar fatal `BaseException` is remembered, cleanup/teardown is attempted, then the fatal is re-raised unless a prior caller cancellation governs. Every displaced error is terminally observed/detached.
- `provider_cancellation.close_active_transport(turn_id=...)`, iterator `aclose`, `pipeline.observe_quarantine`, bridge close, and task joins are independently bounded. Failure/hang yields `CLEANUP_INCOMPLETE` and no clean completion claim.
- No detached task, queued future, captured PCM, playback PCM, decoder buffer, or exception retaining private content may survive teardown.

## Required tests

At minimum cover:

1. exact happy flow with real encoded frames and complete receipt;
2. emitted Core controls contain only session-open/playback-start/playback-end/safety-ack plus necessary cleanup ABORT/ERROR;
3. captured PCM is claimed once and cleared; playback buffer wiped after success and every failure;
4. no heartbeat/PTT/capture controls ever emitted;
5. provider missing/duplicate final, PCM-on-final, empty/oversize/odd/too-long chunks, timeout, iterator close failure, quarantine failure;
6. stop during provider and during playback, ensuring provider transport cancellation and receipt/ack cleanup;
7. malicious Edge PCM/capture/PTT controls, wrong turn/sequence, early/incomplete receipt, negative or missing ack, EOF;
8. partial/cancelled send commit semantics and priority cleanup admission;
9. bridge receive/send/close failure and hangs;
10. ordinary/repeated cancellation, task creation failure, BaseException from provider/bridge/clock, and no leaked asyncio tasks;
11. run-twice/invalid constructor/invalid captured generation rejection;
12. existing Core PTT supervisor/stop integration tests remain green.

Run the new full test file, existing `tests/unit/poc/test_session_supervisor.py` (or actual current PTT supervisor test file), relevant stop-cleanup integration tests, wake framing subset, Ruff format/check, strict mypy for the new source, Python 3.11 syntax compile, and `git diff --check`. Commit only this slice and write `.superpowers/sdd/wake-playback-core-supervisor-report.md`.
