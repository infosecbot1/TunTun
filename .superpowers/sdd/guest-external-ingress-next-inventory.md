# External signed-ingress consumers — next-step source inventory

2026-09-25. Read the entire 1,781-line `tests/integration/identity/test_guest_cloud_signed_event_ingress.py`, its imported helper definitions, current guest fixture, real session receive loop, production signed ingress, sequence store, stop-input queue, clocks and relevant schema/connection setup. Source/Markdown only; no Python/import/runtime/native/Git execution. This inventory does not expand the current ten-case task or authorize execution.

Inspected external module SHA-256: `1506ba8b5314d018f0b71d242192d31bfa1674b4121498fcad3dcdea64e04b67`.

## Exact count and callers

There are **15 full-builder helper call expressions in 15 async test definitions, expanding to 27 cases**: twelve single cases plus parameter groups of 3, 10 and 2. `_build_sql_identity_container` is imported at line 35. No direct production-builder expression occurs in this module; that expression remains in the shared helper in `test_profile_consent_migration.py`.

| Definition in `tests/integration/identity/test_guest_cloud_signed_event_ingress.py` | Line | Cases | Existing essential predicates / attention |
| --- | ---: | ---: | --- |
| `test_core_session_signed_reachy_presentation_persists_and_enables_one_challenge` | 586 | 1 | Real signed presentation → exact stored event fields → actual challenge; sequence 1; literal subjects 0; generic handler calls 0. Good first positive. |
| `test_core_session_rechecks_signed_event_freshness_after_key_resolution_delay` | 673 | 1 | Dedicated resolver clock advances 31 seconds after an async scheduling yield; real second time sample rejects stale event; all receipt counts/sequence remain 0. Preserve separate resolver clock. |
| `test_core_session_signed_presentation_rejects_forward_sequence_gap` | 760 | 1 | First presented sequence 2 denied, all receipts/sequence remain 0. Good first negative. |
| `test_core_session_signed_wake_and_stop_events_fail_closed_without_receipt_or_raw_handler` | 822 | 1 | Loop over wake and stop without sink; both unsupported; no receipt/sequence advance. Two loop inputs remain one test case. |
| `test_core_session_signed_wake_with_stop_sink_fails_closed_without_signal_or_sequence` | 888 | 1 | Wake still unsupported with real stop sink; queue, receipt and sequence remain 0. |
| `test_core_session_signed_stop_event_persists_and_emits_stop_signal` | 949 | 1 | Real signed stop persisted then exact `StopSignal`, generic handler 0, sequence 1 and matching event type. |
| `test_core_session_signed_stop_replay_does_not_emit_duplicate_signal` | 1017 | 1 | First stop persisted and drained; replay denied; no second queued signal, sequence 1 and one receipt. |
| `test_core_session_signed_stop_invalid_input_preserves_sequence_before_retry` | 1089 | 3 | `malformed`, `bad_signature`, `wrong_inner_device`; no initial signal/receipt/sequence then real valid retry at sequence 1 emits retry event ID. |
| `test_core_session_signed_presentations_are_decided_per_live_purpose_challenge` | 1189 | 1 | Three signed ingress events; exact alternating presentation/response order, purposes, linkage and ordered event types. |
| `test_guest_cloud_ceremony_rechecks_clock_after_delayed_response` | 1284 | 1 | Advance shared ceremony clock 121 seconds; first STT remains open at original issue time, no receipt, only first response. **Clock API adaptation needed.** |
| `test_guest_cloud_ceremony_resamples_clock_before_each_next_challenge` | 1362 | 1 | Shared-clock advances 31/29/0; challenge offsets 0/31/60 and receipt offsets 31/60/60. **Clock API adaptation needed.** |
| `test_core_session_signed_presentation_rejects_forged_or_unbound_evidence_without_receipts` | 1443 | 10 | `forged_signature`, `forged_hmac`, `wrong_inner_device`, `wrong_inner_signing_key`, `stale_timestamp`, `malformed`, `noncanonical`, `oversize`, `outer_sequence_mismatch`, `outer_correlation_mismatch`. Preserve oversize early-return path separately from other nine follow-up challenge denials. |
| `test_core_session_signed_presentation_rejects_missing_or_revoked_db_device` | 1562 | 2 | `revoked`, `missing`; ingress sequence denial and all receipt counts 0. **Missing-device session seed has an actual FK setup concern.** |
| `test_core_session_signed_presentation_replay_rejects_outer_or_device_sequence_duplicates` | 1624 | 1 | First successful receipt; same-ID replay and new-ID/same-sequence replay denied; exactly one receipt. |
| `test_signed_mid_sequence_failure_preserves_only_earlier_committed_purpose` | 1703 | 1 | Only first signed presentation persisted; missing second fails ceremony; exact accepted-STT challenge and single granted STT receipt survive. |

## Common current lifecycle and suitable accepted seam

Every definition receives `migrated_sqlcipher_engine` and `clock`, calls the shared full builder exactly once, creates independent UUID guest data and a fresh in-memory Ed25519 signing key, seeds through synchronous `engine.begin()`, uses real async session/ingress/consent operations, reads through `engine.connect()`, and closes the factory in its own `finally`. Migration must replace that legacy ownership with the existing guest fixture's single observed factory and sole finalizer, not wrap the old builder or keep its closer.

The current `guest_identity_base` view provides the needed real services, keys, clock and factory without a fixture household/owner/credential. Its empty subject baseline preserves the first case's exact global count and empty guest tables preserve the many global receipt counts. Original household/device/session seeds remain necessary. These cases do not enter family mutation scope or require qualified owner authentication. No separate native lifetime is apparent in their real ingress path: `PersistentSequenceStore` binds the supplied factory and opens an original for each atomic sequence-update/receipt insert; its worker callback returns `None`.

The existing `_receive_signed_event_frame` constructs a real `CoreReachySession` with `_ScriptedSocket`, exact real `ProductionReachySignedEventIngress(PersistentSequenceStore(factory))`, and explicit synthetic key/TLS binding inputs, then directly awaits `_receive_loop`. It does **not** call the session's task-group `run` path, open a real socket or introduce another SQL owner. Preserve that path and its expected `ConnectionError("reachy websocket closed")` only on successful exhausted scripted input; negative helper calls deliberately vary `expect_closed`.

Future adapters should keep one canonical tracked exercise per test, committed canonical SQL for original seeds and rollback readers with exact built-in results. Existing readbacks are scalar counters, tuple-of-string extraction or `dict(row._mapping)` lists; materialize those inside the synchronous callback. Keep service/ingress operation order and separate commits. The stop helper's `asyncio.wait_for(stop_input.receive(), timeout=1)` is a bounded queue consumer with no SQL access, not another factory lifetime; preserve actual queue contents/type checks and do not route StopSignal/handler objects through `run_sync`.

## Concrete seams that prevent blind mechanical migration

1. **Two shared-clock ceremony cases:** `_AdvancingChallengeResponder` currently calls `self._clock.advance(seconds=...)`. The accepted fixture imports `tuntun_testing.fake_clock.FakeClock`, whose signature is `advance(delay: float | timedelta)`, not the keyword-based legacy clock API. Passing `case.clock` unchanged to the existing responder would raise `TypeError`, not test expiry. A future narrow test adapter must delegate `now()` and keyword advances to the **same** accepted clock (e.g. translate seconds to positional delay), or introduce an equally narrow responder variant for these selected cases. Do not create a second independent ceremony clock or change production clock wiring. Exact 121 and 31/29/0 behavior remains mandatory.

2. **Key-resolution freshness has deliberately separate time:** `_MutableClock(now)` uses positional `advance(timedelta)` and is shared only by the session and `_AdvancingInboundKeyResolver`. The resolver explicitly `await asyncio.sleep(0)` before advancing 31 seconds. The real receive loop samples before key resolution and again before ingress verification. Preserve this local instrumented clock and yield rather than replacing all clocks with `case.clock`; no native owner is associated with it.

3. **Missing-device seed is unresolved source-level obstruction:** the `missing` parameter inserts a household but no device, then unconditionally `_insert_active_session(..., device_id=missing_id)`. `adapters/sqlcipher/foundation_0001.py` defines `sessions.device_id` with `ForeignKey("devices.id")`, and real `connection.py` enables `PRAGMA foreign_keys=ON`. No relevant migration dropping that relationship was found. The setup appears capable of failing before the intended ingress assertion in both old and proposed paths. This is not proof of an observed runtime failure; it is a real source concern requiring focused review before migrating that parameter. Do not disable FK enforcement, inject a replacement device, delete a device/owner, or silently omit original setup under a mechanical migration. ROOT must decide a predicate-preserving resolution separately if needed. The `revoked` parameter's existing device/update seed does not have this particular concern.

4. **Ten-case forgery matrix contains one distinct control flow:** `oversize` verifies malformed-frame rejection and counts, then returns without attempting challenge issuance. Other mutations verify rejection, then actual challenge denial, then counts. Keep the early return inside the tracked exercise so accepted worker settlement and fixture teardown still occur. Do not invent a common follow-up oracle for oversize.

5. **Stop side effects and retry order:** real ingress awaits atomic `sequence_store.accept(event)` before publishing to the real queue. Invalid input and replay cases inspect no signal and preserve sequence before retry. Keeping only error assertions would lose these semantics. Do not replace the queue with a fake successful signal or use a real robot/socket.

## Recommended smallest next task (not authorized here)

Propose only the first positive (`...persists_and_enables_one_challenge`) and forward-gap negative (`...rejects_forward_sequence_gap`) as a two-node slice on `guest_identity_base`. They exercise the complete actual signed frame → session → production ingress → persistent sequence path, positive challenge linkage, global empty subjects and failure-before-persistence, without clock-interface changes, stop queue adaptation, or the unresolved missing-device seed. Retain all helpers and all other callers. After separate approval/application, ROOT alone can verify those two exact original nodes through the existing accepted supervisor.

Subsequent existing slices can separate plain replay/forgery, stop queue/retry, and clock cases. This inventory proposes no whole-27 patch, execution, matrix expansion, new lifecycle or approval. Shared-helper deletion remains out of scope until its actual remaining references are audited after future migrations.

## Provenance limit

Unlike the historical-row-only guest bootstrap tests, this module genuinely signs synthetic nested envelopes/outer frames with generated test Ed25519 keys and exercises the real cryptographic verifiers plus durable sequence store. Its device records, key resolver, TLS-peer digest and transport are still test-controlled fixtures. This is not an installed-device pairing, live TLS/Reachy, attended disclosure, WebAuthn/family authentication, or production-home result. No source-only inventory establishes that any of these 27 cases currently passes.
