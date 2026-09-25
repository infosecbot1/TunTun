# External ingress seven — independent source review

2026-09-25. Reviewer `family_custody_review`. **No concrete source/specification/quality blocker found.** Read the complete 741-line proposal, all seven original definitions, shared ingress/signing/key-resolver/socket helpers, actual session/production ingress/sequence-store behavior and canonical custody/closed-result rules. Read-only shell and this Markdown edit only; no Python/import/runtime/native/Git execution.

Proposal SHA-256: `3d1a85e49abbebd704971e0530b40c1b2f8328e124b107190b9dbc8fc38eca81`. The proposal references original complete module `1506ba8b5314d018f0b71d242192d31bfa1674b4121498fcad3dcdea64e04b67`; ROOT's disjoint device/clock/import changes are outside this seven-definition review.

## Exact original case/oracle preservation

Seven definitions remain six single cases plus the unchanged ten-mutation forgery matrix: **16 cases**, not seven and not an expanded matrix.

1. **Signed positive:** genuine signed frame through the actual session/ingress/store; exact event dictionary, presentation receipt linkage, actual device sequence one, literal global subject count zero and zero generic handler calls remain.
2. **Resolver freshness:** original independent `_MutableClock`, actual async resolver yield, exact 31-second advance and real `stale event timestamp` denial remain. The production session samples event verification time after resolving keys; zero event/challenge/receipt counts and unchanged device sequence zero remain. This is intentionally not replaced by the ceremony clock adapter or a pre-stale initial event.
3. **Forward gap:** signed device sequence two against stored zero still requires `replayed device sequence`, all three receipt counts zero and unchanged device sequence zero. It is not replaced with invalid signing or absent device setup.
4. **Per-live-purpose:** all three signed presentations still persist in sequence 1/2/3 before the actual ceremony. Exact alternating present/respond event order, responder/result purpose order, presentation linkage and ordered persisted event types remain.
5. **Forgery matrix:** all ten original labels, input mutations and public errors remain: signature, HMAC, inner device, inner signing key, stale time, malformed, noncanonical, oversize, outer sequence and outer correlation. The nine non-oversize paths retain their actual ingress denial, subsequent real presentation-mismatch denial and `(0, 0, 0)` counts. Oversize retains its original `ValueError` and zero-count check, then exits without adding the later challenge check.
6. **Replay:** actual first successful persisted presentation precedes both original retry paths. Same-receipt retry still allows the original `replayed device sequence|duplicate event receipt` public reason; a fresh receipt at the reused device sequence still requires `replayed device sequence`. Exactly one persisted event remains.
7. **Mid-sequence:** only the original first signed STT presentation is persisted; the real ceremony commits STT before the missing reasoning presentation denies. The exact one-entry accepted-STT challenge list and first-presentation granted receipt dictionary remain. No encompassing rollback or earlier failure substitutes for partial prior commit.

Every original SQL predicate/order and assertion is retained; some negative assertions are moved intact into the synchronous read callback, which returns `None`. Existing fixed-time ingress helper behavior is unchanged. Initial times derive from the accepted clock without backdating or advancing that clock except the original separate resolver-time mechanism.

## Genuine crypto and service path

The original generated Ed25519 keys, payload commitment material, signed inner envelopes and signed outer control frames remain. Existing helpers still exercise actual `CoreReachySession` parsing/outer authentication, real `ProductionReachySignedEventIngress` canonical parsing/inner signature and scope/outer-binding checks, and the actual `PersistentSequenceStore` sequence UPDATE/event INSERT/commit. No successful envelope, receipt, challenge, grant or exception is substituted.

The no-generic-state/handler objects remain failure tripwires. Actual guest consent/challenge/receipt/audit services are reused from the accepted identity composition. Scripted transport, supplied pairing key resolver/TLS digest and seeded device fields remain isolated test context, not installed device or physical attendance proof. No broader privacy or authentication claim is inferred beyond the original selected-field and authority oracles.

## Worker and early-return safety

Each test has exactly one `_canonical_await(factory, exercise())`; all setup/read SQL uses `_canonical_sql` and the existing owned original. Setup commits and read rollback remain explicit, and real service transactions retain their independent commit boundaries. There is no new native owner, engine, factory, late facade registration, raw engine access, local closer or cleanup replacement.

The oversize branch's return moved from the outer test into `exercise()` only after awaiting its owned zero-count read. It therefore preserves the original skipped remainder while still returning through the outer canonical worker's settlement and fixture-owned teardown. It does not strand a SQL original or bypass canonical ownership.

Callbacks either return `None` after original assertions or exact built-in data: a dictionary of string/integer fields plus counters, a tuple of event-type strings built inside the worker, or lists of plain dictionaries constructed from row mappings inside the worker. No SQLAlchemy Row/RowMapping, result, cursor, generator or connection crosses `run_sync`. An assertion failure inside a callback propagates normally; it is not caught as the expected ingress denial, because those denial contexts have already ended.

The accepted `guest_identity_base` has no SQL owner/household seed, so the original household/device/session setup remains valid and subject count zero is literal. No owner deletion, family qualification or authorization fallback is introduced.

## Scope and evidence limits

Only the seven named decorated definitions should change; ROOT must use any-top-level-declaration boundaries and preserve shared helpers and separately migrated groups. Stop, clock and missing/revoked-device decisions have their own review/verification slices. Import reconciliation belongs to ROOT, and no whole-module legacy run is authorized by this proposal.

This is source approval only. ROOT alone supplies selected-node runtime, cleanup, static and final-source evidence. No broader-suite, native-script, installed-home, physical Reachy or full-goal completion claim is made.
