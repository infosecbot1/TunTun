# Guest-consent accepted migration — independent source review

2026-09-25. **Corrected applied source reviewed: no remaining source blocker found. Initial proposal approval was superseded by the result-adapter failure recorded below.** Read both original test bodies, original device/presentation/session helpers, real guest-consent service and exact-presentation repository checks, production guest composition, and accepted fixture/custody APIs. Source/Markdown only; no Python/import/runtime/native or Git execution. ROOT owns application and selected-node verification.

## Both original behavioral oracles survive

The roundtrip keeps CLOUD_REASONING, disclosure `phase1-disclosure-v1`, response `haan`, actual challenge/accept/current/revoke calls, current/granted receipt ID equality, false revoked grant, exact `now + 1 second` revocation time, and `current_guest_session_consent_required` afterward. It preserves the exact accepted/consumed challenge tuple, ordered receipt rows `(1, None)` then `(0, utc_storage(revoke_time))`, and membership of both grant/revoke audit actions. Readback SQL predicates and orderings are unchanged.

The decline keeps CLOUD_TTS, the same disclosure version, actual challenge issuance, response `no`, exact `guest_disclosure_declined`, committed challenge tuple `("denied", utc_storage(now))`, and zero receipts for the exact challenge. Real `GuestSessionConsentService.accept_challenge` commits the denial before raising; the proposal does not inject the exception or roll back the intended denial. The canonical worker catches/settles its own terminal original before propagating that public error.

These remain two original definitions with one test-local indirect value each. No scenario or matrix expansion occurs.

## Test inputs versus real signed decisions

The new narrow helper omits only duplicate household insertion. Its device fields match the original exactly: `reachy`, `fixture-{device_id}`, `b"public-key"`, `guest-disclosure-test-key`, last sequence 1, paired time now, unrevoked. It reuses the existing event helper with sequence 1 and default accepted remote presentation, and the existing active-session helper with no speaker. No subject/owner or alternate household is created.

The exact-presentation reader still checks the same event/session/device/time relationships. Those presentation/device records are explicitly synthetic historical fixture inputs, not cryptographically verified Reachy ingress, real device provenance or attended disclosure. After this unchanged input boundary, challenge signatures, accepted/revoked receipt signatures, current-receipt HMAC verification, decisions and audits use the actual already-composed guest service, receipt signer and audit ledger; no validator/signer/repository is replaced.

All explicit operation times derive from the existing accepted clock. Keeping `revoke_time=now+1 second` without advancing the fake clock preserves the original explicit-time service API behavior; it is not a time mismatch introduced by this migration. Receipt and audit keys remain those already wired by the same accepted identity composition.

## Custody and scope

The helper asserts identity-base phase and exact container/services/observed factory identity. Setup uses canonical committed SQL; each real service operation and each readback is executed via `_canonical_await` on the same factory. `_canonical_sql` uses the actual `owner_original` with rollback for reads and positive terminal-release checks. **Correction:** fetching a SQLAlchemy Row does not make it an accepted synchronous-data result. Both original proposed callbacks returned such objects across `run_sync`; those callbacks require conversion to exact built-in tuples inside the synchronous callback. There is no raw engine access, factory/engine construction, registration, closer, reopen, native owner or ownership transfer in the migrated slice. Fixture teardown remains sole owner.

No family mutation, qualification, synthetic successful AuthContext/grant, or installation authority is added. The patch leaves every original shared helper and the next test's decorator/body unchanged. The helper's ten other original consumers remain legacy; its direct full-builder expression remains outstanding. Plugin registration does not mark those siblings or make whole-module native execution acceptable.

## Verification boundary

The complete import patch and bounded replacement anchors are unambiguous. Only the two specified nodes should be verified through ROOT's existing bounded native-alone supervisor. A proposed missing-helper RED would demonstrate that boundary only, not an old-behavior regression. Resulting-source preservation, selected-node execution, final cleanup and statics remain ROOT obligations. This review supports neither whole-module nor production-home/full-goal completion.

## Runtime-discovered adapter defect — initial review correction

Read ROOT's saved `guest-consent-first-terminal.json`: terminal `3fbcb4`, exit 1, both cases fail when `_canonical_sql` passes their `read_state` return into `AsyncUnitOfWork.run_sync`'s `_reject_worker_result`. The nested `challenge_state` Row in both callbacks, and nested receipt Rows in the roundtrip callback, violate the existing synchronous-data guard. My initial fully-fetched-row statement missed that explicit type boundary and was wrong; the initial no-blocker verdict is withdrawn for these adapters.

The narrow correction is materialization inside each callback: challenge row to `tuple`, all receipt rows to a tuple of tuples, and audit action collection to plain values. The existing auth-revocation callback already returns tuples and is the working source pattern. Do not relax the production guard, clear quarantine, replace custody, or infer service/policy failure from this result-adapter error.

After ROOT's applied-source notification, inspected both complete corrected guest bodies: roundtrip returns `tuple(challenge_state), tuple(tuple(row) for row in receipt_rows), tuple(audit_actions)`; decline returns `tuple(challenge_state), receipt_count`. These conversions execute before the `run_sync` result guard, leaving no Row or generator in the return graph. All SQL, assertions, ordering, times, services and custody paths remain as reviewed. Current inspected guest hash is `75d6209e8d09956a7eabc09683eb3198e44869206b4d1251a3b27f9b4b95732d`; final formatting may produce a separately recorded successor. See `auth-guest-applied-independent-review.md`. ROOT's corrected run was still pending at this source review; no GREEN claim is made.
@@
-No family mutation, qualification, synthetic successful AuthContext/grant, or installation authority is added. The patch leaves every original shared helper and the next test's decorator/body unchanged. The helper's ten other original consumers remain legacy; its direct full-builder expression remains outstanding. Plugin registration does not mark those siblings or make whole-module native execution acceptable.
+No family mutation, qualification, synthetic successful AuthContext/grant, or installation authority is added. The patch leaves every original shared helper and the next test's decorator/body unchanged. The helper's ten other original consumers **in this module** remain legacy, in addition to fifteen external uses in `test_guest_cloud_signed_event_ingress.py`; its direct full-builder expression remains outstanding. Migrating the ten in-module callers cannot justify deleting the shared helper. Plugin registration does not mark those siblings or make whole-module native execution acceptable.
