# Production wake composition brief

## Goal

Compose one production Reachy wake turn without a second microphone capture:

`SshWakeBridge.capture()` -> revalidate the exact active deployment generation ->
`SshWakePlaybackBridge.connect()` -> open the governed voice turn ->
`CoreWakePlaybackSupervisor.run(captured)`.

## Required behavior

- Admit only a current `ACTIVE` `reachy_local` deployment with an active bundle.
- Bind capture dispatch to the complete initial commissioning-state expectation.
- After capture and before provider creation, reopen current commissioning state and
  require the complete expectation and `CapturedTurn.handoff_generation` to match.
- Bind playback dispatch to the captured turn ID and exact captured generation.
- Open the provider only after the playback bridge reports ready.
- Pass the original one-shot `CapturedTurn` to the wake playback supervisor; never
  create or invoke a PTT/capture bridge for the reply session.
- Reuse the existing governed live-voice lease and safety binding.
- Clear captured PCM on every path that does not transfer it to the supervisor.
- Finalize provider state, close/verify the playback bridge, and release the safety
  binding on success, ordinary failure, scalar fatal failure, and cancellation.
- Sanitize expected repository/SSH/composition failures to one content-free runtime
  error while preserving caller cancellation and scalar fatal exceptions.

## TDD evidence

- Happy-path ordering and exact identity/generation/turn binding.
- Generation/state drift rejection before playback/provider open, with PCM wiped.
- Non-local/inactive admission rejection before capture.
- Provider-open, supervisor, provider-finalizer, bridge-close, and safety-release
  failure/cancellation cleanup.
- Exact original `CapturedTurn` reaches the supervisor once; no PTT bridge is used.
- Focused test suite plus adjacent wake bridge/supervisor regressions, Ruff, strict
  mypy, compile, and diff review.

## Non-goals

- No hardware, LAN, provider, Keychain, model download, installation, or CLI exposure.
- No claim of physical POC or Phase 1 completion.
