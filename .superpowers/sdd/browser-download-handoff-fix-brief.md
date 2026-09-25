# Durable response ownership repair (v2 review)

Read browser-download-brief.md and the appended review cycle in
browser-download-report.md. Current code passes144 admin tests, but is NOT accepted.
Known-fresh-nonce logout during pending503 is fixed and must remain fixed.
The remaining defect is response cleanup ownership across asynchronous handoffs.

## Verified remaining defect

Both root source reasoning and independent read-only reviewer repros agree:

1. client.ts around1212: headerOperation.then checks aborted and returns the result.
   Abort may then happen before waitForSignalAbort receives it. That waiter rejects
   and discards the value; the outer response variable remains undefined, so the
   untouched body is never cancelled. Repro schedules clear immediately after that
   continuation returns, before the abort waiter receives it.
2. client.ts around1271: raw response can be accepted (including fresh nonce rotation)
   but discarded by the inner abort waiter before assigning its local response. The
   header operation then rejects, so the late successful-result continuation never
   receives a response to cancel. Repro queues clear from the DPoP-Nonce header getter.

Both cases reject correctly and clear auth, but cancel count remains0, bodyUsed=false,
bodyLocked=false. Existing original metadata-getter regression remains green and does
not cover these later/earlier windows. Repeated signal checks alone are insufficient.

## Required invariant and scope

Establish one durable response cleanup owner synchronously at raw response acceptance,
before its promise resolves (at the same boundary as the now-correct nonce certainty
publication). Retain that ownership across every await until successful completion.
The owner's final cleanup can then cancel the response regardless of which waiter
wins; raw late/invalid/aborted responses remain cleaned by the raw boundary. Do not
rely on a series of post-await checks or a successful-result-only continuation to
discover a response which was discarded by an earlier waiter.

Possible minimal structure is a per-download state/closure owned by the outer download
operation, with a private accepted-response callback receiving the actual Response
and atomically recording it together with header certainty. This is implementation
guidance, not a requirement to add a generic abstraction or a public API. Remove any
redundant workaround only when tests prove the invariant still holds.

Own only apps/admin/src/api/client.ts and tests/unit/admin/client.test.ts; optional
client-types.ts only if genuinely necessary. Preserve the high-level client (reviewed
and frozen), earlier dirty profile-label changes, body bounds/deadlines, two-lane
serialization, logout semantics, exact metadata, and all cancellation guarantees.
No retry/UI protocol, server edits, new dependencies, network/services/real DB/keys,
staging or commits. Use apply_patch.

## Tests and report

- Use TDD. Reproduce both residual windows as failing focused tests before changing
  production. Prefer deterministic scheduling/instrumentation narrowly targeted to
  the real promise/Headers boundaries; restore any test-only instrumentation.
- Assert prompt rejection/no artifact; exactly one underlying source cancellation;
  unlocked response body; auth remains cleared; zero timers/listeners where observable.
- Preserve and rerun original metadata-getter, error-body logout, late transport,
  unknown-outcome logout, queue, deadline and Privacy Shield tests.
- Focused command from apps/admin:
  node_modules/.bin/vitest run ../../tests/unit/admin/client.test.ts
- Final: full admin node_modules/.bin/vitest run; root TypeScript command
  apps/admin/node_modules/.bin/tsc --noEmit -p apps/admin/tsconfig.json; scoped ESLint
  and git diff --check. Report exact commands/results, not just "green".
- Append the new RED/GREEN evidence and invariant explanation to
  .superpowers/sdd/browser-download-report.md. Return concise status/counts/report.
  Parent will prepare v3 delta and request the same reviewer's re-review.
