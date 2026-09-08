# Failure recovery

Tuntun treats provider, storage, key, audit, queue, clock, and restart failures as
capability changes rather than reasons to bypass controls.

## Provider isolation

Each remote provider boundary owns a monotonic circuit breaker. Consecutive transient
failures open the circuit for a bounded interval. Calls made while it is open are rejected
before transport, and exactly one half-open probe is admitted after the interval. Wall-clock
changes cannot shorten the interval; monotonic-clock regression fails closed.

## Backpressure

Safety work and ordinary work use distinct bounded lanes. Safety always runs first. A full
ordinary lane rejects new work immediately. A full safety lane retains the newest bounded
safety requests and records only a numeric eviction count. Closing a lane discards every
retained item and wakes blocked consumers.

## Restart reconciliation

Startup settles ambiguous external reservations and idempotency records, discards all stale
media, and leaves unapproved proposals pending for explicit owner action. Every cleanup is
attempted even when another fails. Any failure enters `error_safe` and emits only fixed step
identifiers; private exception text is never included.

Database, Keychain, or audit-integrity failure enters `error_safe`: edge privacy controls and
offline essentials remain available, while cloud use and memory or authentication mutations
stop. Tuntun never creates a plaintext substitute database. Reconnect never resumes old
speech, gestures, enrollment media, or proposals.

## Phase 1 B2 validation

The B2 scenario gate performs exactly 50 unmeasured warm-up turns before a campaign of at
least 500 measured turns. It fails unless file-descriptor and pending-task deltas are zero,
terminal RSS growth is at most 32 MiB, peak RSS growth is at most 128 MiB, the synthetic edge
privacy-stop P95 is at most 250 ms, and duplicate effects and private sentinels are both zero.
Current RSS is sampled from the running process, with macOS and Linux peak-RSS units normalized
to bytes; an unsupported sampler fails the gate. The parent process independently validates
the child evidence and rejects a missing B2 result or any threshold exceeded by one unit.

The deterministic crash matrix injects immediately before and after each of the 20 Phase 1
state-boundary names: `wake`, `session`, `audio`, `stt`, `identity`, `policy`, `recall`,
`redaction`, `budget`, `llm`, `validation`, `tts`, `playback`, `proposal`, `audit`, `timer`,
`export`, `backup`, `restore`, and `privacy_ack`. Its content-free SQLite ledger verifies the
shared fault policy and restart-recovery ordering—settle ambiguous work, reconcile idempotency,
discard stale media, then preserve unapproved proposals—without persisting the private test
sentinel. This matrix is a synthetic deterministic recovery oracle; it does not substitute for
the separate production-path privacy tests or physical Reachy commissioning evidence.

Privacy activation deadlines use the same native `CLOCK_MONOTONIC` domain that timestamps the
atomic authority-close operation. Python `time.monotonic()` or event-loop absolute timestamps
must never be compared with that native timestamp on macOS. A missing, non-finite, expired, or
regressed native-domain reading returns a locally blocked degraded receipt and requests the
global recovery sweep.

## Phase 1 C23 privacy recovery

When production post-response privacy is enabled, the process creates exactly one
`PrivacyAuthorityStore` before identity and action runtimes are composed. The supervisor and
worker close that authority during privacy activation, and the same instance is wired into the
SQL one-time action result store, lifecycle external action provider, lifecycle deletion service,
and enrollment service.

After authority closure, action result publish, receipt-token recovery, and authenticated result
consumption fail with `privacy_authority_closed` before SQL result state can be created or read.
Enrollment request/capture/calibration/completion paths use the same closed authority and stop
before biometric enrollment state changes. Startup and periodic recovery may still reconcile the
content-free privacy job/effect ledger, but recovery must not reopen or bypass the authority; only
the verified owner reopen ceremony can advance the local generation.
