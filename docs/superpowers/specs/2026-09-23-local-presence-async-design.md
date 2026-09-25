# Local presence: connected async cancellation repair

Status: minor repair adopted under the user's async-repair request and delegated
small-design authority. Source/offline only; no native or installed execution.

## Observed defect

The real backup receipt source in bootstrap/action_memory.py calls synchronous
MacOSLocalConsoleInspector.observe() within its async callback. Console probes and
the native authentication wait block the event loop. The native evaluator does not
invalidate its LAContext after timeout and its callback can mutate a terminal result.
The accepted before/after console revalidation remains correct and must be preserved.

## Required outcome

Move the entire observation into one cancellation-aware worker. Keep native probes,
authentication and post-auth sampling outside the event loop. Only the awaiting
event-loop caller may invoke LocalPresenceService.issue after current observation
delivery. Cancellation must prevent that call, including late native callbacks and
late worker completion. Preserve ordinary unconfirmed-observation delivery to the
service so its existing issue_denied audit and rejection still occur; native failure
must never become positive receipt authority or silently bypass that denial audit.

Keep existing synchronous observe(), verify() and two-argument evaluator injection
compatible. Do not infer cancellation support by catching arbitrary TypeError.
Use per-attempt terminal/cancellation state; native callback writes only while pending.
Invalidate every allocated LAContext in worker cleanup, outside state locks so callback
reentrancy cannot deadlock. Timeout/cancellation closes the result before invalidation.
Do not reuse native contexts, cache positive presence or relax any factor/console gate.

One composed inspector admits at most one outstanding worker. Cancellation shields
the worker handle, signals cooperative shutdown, boundedly drains, and propagates.
If a native call/loader is uninterruptible, retain ownership and deny another attempt
until actual worker terminal acknowledgement; wrapper Task.done is not thread-exit
proof. Observe eventual exceptions. No accumulation of abandoned prompts or silently
released admission slots. Python cannot forcibly terminate the native worker.

Preserve binding mismatch rejection before starting observation. Do not issue receipts
inside workers, native callbacks or completion callbacks. Do not claim this fixes
cancellation after SQL receipt issuance has already begun; that retains existing
transaction/outcome rules. This slice wires the actual backup source, not an unused
generic executor. Later first-owner/recovery integration must use the same boundary.

## Verification

Use deterministic fake-native callbacks/loaders and synchronization barriers. Prove
event-loop progress while authentication is pending, successful single issuance on
the loop, mismatch before work, cancellation before start/during auth/after success
before delivery, timeout and late callback rejection, reentrant invalidation, bounded
cleanup and retained busy admission for unfinished workers, fresh later attempts and
all accepted synchronous/post-auth drift behavior. No real OS authentication or
installed authority is involved. Preserve unsuppressed inherited warnings.

Source basis: local-presence-async-design.md in .superpowers/sdd and installed macOS
SDK LAContext.h declarations for private-queue callbacks and idempotent invalidation.
SDK declarations are not PyObjC runtime or physical-attendance validation.

No Git writes, dependency changes/installs, network/listeners/browser, native capture,
installed DB/Keychain/credentials/clock/settings, provider/Reachy/VPN or authority-policy
changes. Single explicit runtime owner. Preserve all unrelated dirty work and prior
accepted repairs. Independent review and fresh ROOT verification precede acceptance;
full Phase 1, first-owner, recovery and home delivery remain unverified.

## Review correction: detached worker outcomes

Task cancellation can detach the eventual exception of an already-running thread.
The worker itself must synchronously report unexpected failures with a fixed,
non-sensitive logging message before re-raising. Never log native exception text
or tracebacks. Classify expected cancellation only when the attempt was cancelled
and the error is the exact internal cancellation RuntimeError; report it at DEBUG.
Keep terminal acknowledgement in the outer finally and avoid duplicate reporting
from task completion. Four deterministic regressions cover caller/wrapper cancel,
sanitized exactly-once worker reporting, expected cancellation and a matching error
without token cancellation. This is a minor implementation correction, not new
authority or installed/native qualification.
