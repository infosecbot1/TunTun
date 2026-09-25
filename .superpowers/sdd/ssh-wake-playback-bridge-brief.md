# SSH Wake Playback Bridge

## Goal

Upgrade one pinned `run_wake_playback` forced-command process into a Core-side
`PttBridgePort` for the already-captured wake turn.  The bridge is bound to the
exact captured handoff generation and uses `WakePlaybackDuplexGuard`; it cannot
admit capture/PTT traffic or Edge-originated PCM.

## Scope

- Add `apps/core/src/tuntun_core/adapters/reachy/ssh_wake_playback.py` and a
  focused `tests/unit/poc/test_ssh_wake_playback.py`.
- Do not change the dispatcher, Edge runtime, or supervisor in this slice.
- Use strict TDD.  No hardware, network, provider, Keychain, model, or `/opt`
  access.
- Keep every error and stderr representation content-free.

## Connection contract

- `connect(...)` requires canonical `UUID` values for `turn_id` and
  `operation_id`, a positive exact `expected_state_generation`, a concrete
  commissioning repository/expectation, and an optional callable process
  factory.
- Spawn through `SshForcedCommandProcess.spawn` and require an active
  `reachy_local` target whose `state_generation` equals the captured handoff
  generation before dispatch.
- Dispatch `RUN_WAKE_PLAYBACK` with that exact generation and payload
  `{"turn_id": str(turn_id)}`.
- Require the exact response payload
  `{"input_mode":"reachy_local","ready":true,"turn_id":str(turn_id)}`.
- Any construction, target, dispatch, response, cancellation, or scalar-fatal
  failure must retain/reap process cleanup.  Normal failures surface only
  `SshWakePlaybackBridgeError`; caller cancellation and scalar fatal errors are
  re-raised after cleanup.

## Stream contract

- Implement `receive(max_bytes)`, `send(frame, priority=...)`, and `close()` as
  `PttBridgePort`.
- Validate every complete frame with `WakePlaybackDuplexGuard`, exact turn and
  independent per-direction sequences.  Decoder partial state stays owned by
  the bridge and is discarded on close.
- `send` accepts one exact encoded frame.  Validate the `priority` type.  A
  cancellation after synchronous stdin admission resolves as `COMMITTED`; an
  ordinary failed write cannot later report a commit.
- `receive` validates `1..MAX_FEED_BYTES`, rejects malformed/wrong-direction/
  capture/PTT/Edge-PCM traffic, and fails closed on EOF.
- Observe exact complete/incomplete receipts.  A committed final safety ACK
  calls `guard.finish()` so STOP/CANCEL/ERROR outcomes are preserved rather than
  incorrectly rewritten as success.

## Cleanup contract

- First `close()` atomically fences future send/receive operations and owns one
  nonrenewable cleanup attempt; concurrent/repeated callers await the same
  retained task.
- If the supervisor has not committed a final ACK, send a permitted priority
  ABORT when possible, drain only until an exact receipt within the existing
  cleanup bound, ACK true only for a complete receipt, then close/reap the SSH
  process.
- Cleanup cancellation cannot cancel the retained raw-process close.  Preserve
  the first caller cancellation or scalar fatal error after observing all
  displaced errors.  Any timeout, malformed receipt, failed ACK, or failed
  process close makes cleanup incomplete.

## Required tests

1. exact connect request/response, generation and reachy-local binding;
2. stale/nonpositive generation and terminal/inactive target reject before
   child stream use;
3. SESSION_OPEN/READY and playback/receipt/ACK happy flow;
4. capture/PTT/Edge PCM, wrong turn/sequence, fragmented malformed input, and
   EOF fail closed;
5. send admission cancellation tie and ordinary write failure semantics;
6. STOP/CANCEL/ERROR outcomes survive final ACK;
7. incomplete/missing receipt and failed ACK are cleanup-incomplete;
8. concurrent/repeated close shares one retained cleanup/process close;
9. cancellation and scalar `BaseException` at spawn, dispatch, read, write,
   cleanup, and process close preserve the governing error after cleanup;
10. no leaked task, decoder bytes, user PCM, or stderr content after teardown.

Run the focused file, existing SSH PTT/wake/forced-process tests, framing tests,
Ruff, strict mypy, Python 3.11 parsing, and `git diff --check` before commit.
