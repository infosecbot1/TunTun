# PTT turn finalization ownership repair

## Scope and evidence

Offline reproduction in .superpowers/sdd/ptt-offline-cleanup-gap.md proves that
caller cancellation during the actual OpenAI turn finalizer interrupts the
turn-owned client close. Reachy bridge, safety binding and managed container then
close without joining that provider close. This is a direct first-home PTT seam,
separate from the accepted release async repair.

## Selected design

ReachyA05TalkRuntime owns one cleanup operation covering live finalizer, bridge
close and safety-binding exit in their existing order. Run this operation in a
retained task, shield caller cancellation, and join it to a terminal result before
returning or rethrowing. Preserve the pre-cleanup primary exception, remember
caller cancellation arriving during cleanup, and retain sanitized secondary
cleanup notes. All cleanup stages still run if an earlier stage fails. Finalizer
receives the already-established outcome; cancellation during completed-turn
cleanup must still propagate to the caller after cleanup.

The cleanup task itself must not leak if a custom task factory rejects creation:
close the unstarted coroutine and use a fresh direct asyncio.Task on the current
loop as the emergency owner, as existing lifetime ownership patterns do. Do not
silently turn this setup failure into success. This fallback is bounded to cleanup,
not normal work scheduling.

Alternatives rejected: shielding without retaining/joining creates orphan work;
retrying client.close after interruption assumes arbitrary provider close is
restartable; suppressing cancellation misreports a user cancellation as success.
No new public API, schema, provider policy or hardware access is needed. User
authorization for small design repairs applies.

## Requirements

- Caller cancellation, including repeated cancellation, never interrupts owned cleanup.
- Await provider finalization, bridge close and safety release to completion in that order.
- Preserve an existing primary error/cancellation and sanitize secondary notes.
- If there was no primary error, caller cancellation during cleanup propagates after cleanup.
- An operation that fails during cleanup is not successful.
- Provider-internal cancellation/failure is not mistaken for successful provider closure.
- Preserve all existing readiness, authority, Stop receipt and outcome checks.
- Test with the real managed wrapper, Reachy runtime, OpenAI finalizer and PTT
  safety authority; substitute only bounded external/in-memory test boundaries.
- No installs, network, listeners, real DB, secrets, Keychain, provider or hardware calls.
- Existing .venv only, apply_patch edits, no staging/commit/git mutation, preserve dirty work.

## Verification boundary

Event-gated regressions prove ownership and ordering, not physical Stop, spoken
Stop or real provider socket behavior. Independent review and root scoped tests
are required. Full installed admission/rehearsal and Phase 1 remain outstanding.
