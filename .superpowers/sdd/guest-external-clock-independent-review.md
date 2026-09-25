# External guest clock two — independent source review

2026-09-25. Reviewer `family_custody_review`. **No concrete source/specification/quality blocker found.** Read the complete 219-line proposal, both original test bodies, unchanged responder/ingress helpers, accepted clock API, production clock wrapper/composition and actual guest coordinator/consent expiry behavior. Only read-only shell and this Markdown edit; no Python/import/runtime/native/Git operation.

Proposal SHA-256: `96e5486ff888ef146510949e465a23a8890fd5038d87c71db46bfc0f749aeee2`.

## The adapter preserves one underlying clock

The existing `_AdvancingChallengeResponder` calls `self._clock.advance(seconds=...)`. The accepted testing `FakeClock.advance` instead accepts `delay` positionally, and mutates that object's monotonic/time state. The proposed `SimpleNamespace` only adapts that call through `advance=lambda *, seconds: case.clock.advance(seconds)` and delegates `now` to `case.clock.now`. It stores no independent time, advances no copy and replaces no production clock method.

The existing production services are composed with `_Task1RuntimeClock(case.clock)`; its `now()` delegates directly to the same underlying clock. `GuestCloudConsentBootstrapService` samples that clock before every challenge issue and after every response. The adapter is supplied only to the test responder, not injected into production services. Thus the responder changes the exact time source production subsequently observes.

ROOT's proposed adapter-absent run with `responder_clock = case.clock` is expected to expose the genuine `advance(seconds=...)` argument mismatch. Such a RED proves only the test-API seam and must not be reported as the intended consent expiry denial. This source review does not claim that run or the adapter run passed.

## Both original timing oracles survive

- **Delayed response:** the unchanged delay tuple is `(121,)`. The real STT challenge is issued at initial `now` with the real two-minute lifetime, and the same clock reaches +121 seconds before real acceptance. The exact `active_guest_disclosure_challenge_required` denial, responder seeing only STT, exact stored open/STT/initial-issued-time dictionary and zero guest receipts all remain. This is not an earlier synthetic failure or a changed expected expiry.
- **Resampling:** the unchanged tuple is `(31, 29, 0)`. Exact challenge-issued offsets remain `(0, 31, 60)` seconds; exact receipt-issued offsets remain `(31, 60, 60)`. The original explicit initial `now` argument stays unchanged and does not override production `_trusted_now` reads. Presentation age stays within its real two-minute bound, so a stale-presentation failure is not substituted for the successful resampling oracle.

The real responder still appends each actual challenge before advancing and returns `haan`. No challenge/receipt timestamp, result or exception is fabricated. Both tests remain one definition/one case, with a single test-local `guest_identity_base` parameter. No extra matrix is introduced.

## Real ingress, services and owned data

Original household/device/session setup is preserved, including initial device sequence zero. All three actual signed presentation events are persisted through the unchanged helper's real session, outer/inner signature verification, production ingress and sequence store before the responder advances time. Those helpers retain their original fixed `_Clock(now)` snapshot for scripted ingress; the ceremony itself uses the accepted shared clock described above. The proposal correctly distinguishes these two roles rather than claiming ingress clock object identity.

Actual guest service/signer/receipt/audit behavior remains intact. No cryptographic validator, key resolver behavior, service or result is replaced. Scripted transport, seeded device and supplied pairing keys remain explicit test context, not installed or attended Reachy provenance.

Each complete flow runs under exactly one `_canonical_await` tracked worker. Explicit setup and read SQL use the existing `_canonical_sql`/owned original, with setup commit and read rollback. The read callback turns each SQLAlchemy row into a plain dictionary inside the synchronous worker and returns only lists/dicts/tuples of strings plus an integer. No Row/RowMapping, cursor or connection escapes `run_sync`. Both exercise callbacks return `None`. No native engine/factory allocation, late registration, local close, resource reopen or cleanup override is introduced.

The shared helpers/responder remain unchanged, and import/plugin scaffolding is explicitly deduplicated. Root must preserve any separately migrated definitions and avoid whole-module execution. Missing/revoked-device FK setup changes belong to another bounded proposal, not these two tests.

## Evidence boundary

This is a source verdict, not a runtime, cleanup, whole-suite or installed-home acceptance claim. ROOT alone supplies RED/GREEN/static/final-source evidence for these two exact nodes. No broader goal completion follows.
