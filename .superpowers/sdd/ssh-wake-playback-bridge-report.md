# SSH Wake Playback Bridge Implementation Report

## Scope

Implemented a Core-side playback-only SSH bridge for the dedicated
`run_wake_playback` forced-command path.  The bridge binds the already-captured
turn to the exact active deployment generation, validates both directions with
`WakePlaybackDuplexGuard`, and supplies the existing `PttBridgePort` contract to
the captured-turn supervisor.

## TDD evidence

The first focused test failed at collection because
`tuntun_core.adapters.reachy.ssh_wake_playback` did not exist.  Subsequent RED
tests exposed and drove repairs for:

- a test process incorrectly presenting itself as already exited before
  dispatch;
- public close suppressing an SSH-process close failure;
- an already-received incomplete receipt being skipped rather than negatively
  acknowledged;
- `close()` not fencing later sends synchronously at call time;
- scalar fatal cleanup failures being hidden behind an ordinary stream error;
- peer EOF being converted into a second bridge exception rather than the
  transport's empty-read signal.

## Implemented invariants

- `connect()` requires exact UUID/value types, a positive captured handoff
  generation, active `reachy_local` state, exact state-generation equality, and
  the exact turn-bound ready response.
- Dispatcher stdin stays open after `RUN_WAKE_PLAYBACK` and the subsequent
  binary frames are validated with independent per-direction sequences.
- Core capture/PTT frames and all Edge PCM fail closed.
- A cancelled write after synchronous stdin admission resolves as committed and
  immediately starts retained cleanup.
- The first `close()` call synchronously fences future sends/receives and starts
  one retained cleanup task; cancelled/repeated waiters cannot cancel it.
- Existing complete or incomplete receipts are always acknowledged with the
  matching boolean before process teardown.  `guard.finish()` preserves Edge
  STOP/CANCEL/ERROR outcomes instead of rewriting them as completion.
- Missing/malformed receipts, failed ACKs, failed process close, and poisoned
  guards remain cleanup-incomplete.  A public close surfaces that state to the
  supervisor.
- Caller cancellation and scalar fatal errors retain precedence while ordinary
  failures expose only `SshWakePlaybackBridgeError`.

## Verification

- `tests/unit/poc/test_ssh_wake_playback.py`: 17 tests collected and passed.
- Bridge plus forced-dispatch contract: 25 passed.
- Ruff check/format: passed.
- Strict mypy for the new production module: passed.
- Python project-venv compile: passed.
- `git diff --check`: passed.

No hardware, network, provider, Keychain, model, or `/opt` access was used.
Physical SSH/Reachy behavior remains part of the later owner-attended POC
qualification gate.
