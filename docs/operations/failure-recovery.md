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
