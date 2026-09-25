# Bounded local-presence async repair

Source-only design; no runtime checks or native operations performed. Brainstorming guidance informed this bounded proposal; existing user approval and the assigned report path govern scope. No source/tests changed.

## Evidence

- `bootstrap/action_memory.py:360–373` constructs one inspector and calls synchronous `console.observe()` inside async `issue`. This blocks the loop through console probes and authentication.
- `services/auth/local_presence.py:191–204` already samples before and after authentication and requires identical snapshots. Preserve this accepted behavior.
- Its native evaluator at line 728 waits on `threading.Event`, lacks context invalidation, and allows its callback to modify a result after timeout.
- `services/data_lifecycle/backup.py:1233–1236` already awaits asynchronous receipt sources. No provider contract change is needed.
- `tests/security/test_local_presence.py:113` provides fake LAContext with an immediate callback but no `invalidate`; extend this fixture. The two-argument injected evaluator at line 725 and synchronous inspector harness in `tests/unit/auth/test_local_console_post_auth.py` must remain compatible.
- Local SDK source `/Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk/System/Library/Frameworks/LocalAuthentication.framework/Versions/A/Headers/LAContext.h:130–139` requires retaining context and documents callback execution on an unspecified private thread. Lines 179–187 document that `invalidate` terminates evaluation with AppCancel and is idempotent. These are SDK declarations, not evidence of validated PyObjC runtime behavior.

## Recommended connected design

Add a small async adapter in the existing local-presence module, with per-invocation cancellation state, rather than a general job framework. Keep `observe()`, `verify()`, and the injected two-argument evaluator unchanged for synchronous callers. Factor their implementation through private cancellation-aware methods; the production async entry uses these methods explicitly. Do not infer support by catching TypeError from arbitrary injected verifiers.

Each async observation creates its own attempt token and worker task. The worker performs the entire existing before/authenticate/after sequence; it never receives the service, binding, receipt signer, or database access. A cancellation token contains a wake event plus a lock-protected terminal state. The native callback records a result only while pending and wakes the worker. Cancellation closes the attempt before waking it. The worker checks cancellation before every probe phase, before starting native evaluation, and before publishing an observation. Retain the existing bounded subprocess timeouts.

The native evaluator owns its LAContext in the worker. Use the shared wake event for reply or cancellation, with a monotonic authentication deadline. On timeout/cancellation, mark terminal under the state lock before calling `context.invalidate()` outside the lock; callbacks triggered by invalidation must not deadlock or revive success. Invalidate in cleanup for every allocated context, including denial and exceptions. Never reuse a context across attempts. Check the token even when reply and cancellation arrive together, so cancellation wins until the event-loop caller accepts the observation.

The async adapter awaits a shielded worker future so task cancellation does not discard its completion handle. On CancelledError, close/wake the attempt, await bounded cooperative cleanup, then re-raise. A native call or injected loader can still be uninterruptible: do not claim Python can kill that thread. Keep any unfinished worker registered, consume its eventual exception, and retain the per-adapter admission slot until it exits. Reject another attempt as busy while that slot remains occupied; do not accumulate replacement workers or pending prompts. A single non-queued admission slot per composed inspector is sufficient for this slice. Cleanup grace expiry must fail closed, never turn an abandoned worker result into authority.

In `_backup_local_presence_receipt_source`, retain the binding mismatch check, await the adapter, and only then call `await local_presence.issue(observation, auth.binding)` on the event loop. Cancellation and timeout must propagate before this call. Native callbacks and worker completion callbacks must never call `issue`. This guarantees a late authentication reply cannot issue authority after cancellation during observation. Cancellation once database issuance has begun is a separate transaction concern; do not claim this adapter solves commit/cancel races.

Alternatives: bare `asyncio.to_thread(console.observe)` fixes loop blockage but cannot cancel the prompt or drain lifecycle; a full async rewrite of native authentication and both snapshot passes expands the change unnecessarily. Recommend the cooperative worker adapter above.

## Smallest independently useful TDD slice

Implement native invalidation/terminal-state handling, the production async observation adapter, and the backup composition wiring together. A native-only cleanup patch is useful as an intermediate commit but does not complete the approved async repair.

Use only fake loaders/native modules and deterministic synchronization barriers:

1. While authentication is pending, a loop sentinel runs; matching observation issues exactly once on the loop.
2. Binding mismatch starts no observation or worker.
3. Cancel before worker start, during authentication, and after native success but before delivery: cancellation propagates, no receipt issuance, context invalidates where allocated.
4. Timeout invalidates; a saved callback invoked later cannot issue, confirm, or change the terminal result.
5. Callback racing invalidation cannot deadlock; worker completion is observed. Repeated attempts cannot overlap when a previous worker has not exited.
6. Existing synchronous verifier injection, snapshot drift, denial, and backup-provider receipt tests retain their contracts. Extend fake context with recorded invalidation and a deferred callback; avoid sleep-based timing tests.

## Required later work for first-owner and owner lockout

This backup recipient path does not provide first-owner bootstrap or the approved narrow PIN + unused recovery code + fresh local Mac authentication flow. Wire the same observation boundary into those actual authority entry points, preserving physical console checks and atomic one-time code consumption and credential replacement. Verify cancellation before authority mutation, binding to the intended owner/installation, replay denial, and delegate exclusion from owner recovery. Do not broaden delegates beyond approved minor changes.

`services/data_lifecycle/recovery.py:2837` also has a separate `_macos_local_authentication` evaluator with a 60-second Event wait and no explicit invalidation. Audit its callers before reusing or replacing it; this report does not establish that it is the first-owner path. Native launch/thread behavior and real prompt cleanup remain future authorized macOS verification, not demonstrated by fake-module tests.
