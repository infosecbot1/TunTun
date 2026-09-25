# Missing/revoked ingress device — source obstruction and separate decision

2026-09-25. Source-only analysis; no Python/import/runtime/native/Git execution or Python edits. This is **not** an applied migration or authorization to change either parameter. ROOT decides and reproduces only through the accepted fixture.

## Original intended predicate versus setup

`tests/integration/identity/test_guest_cloud_signed_event_ingress.py::test_core_session_signed_presentation_rejects_missing_or_revoked_db_device` has exactly two parameters: `revoked` and `missing`. Both generate a valid signed guest-presentation frame for the target device, expect actual ingress `ValueError("replayed device sequence")`, then assert global `(event_receipts, guest_disclosure_challenges, guest_session_consent_receipts) == (0, 0, 0)`.

The `revoked` setup inserts household/device, marks that device revoked, and inserts an active session referencing it. The `missing` setup inserts only the household but then also inserts that active session referencing the absent device. This is a pre-service setup problem: `adapters/sqlcipher/foundation_0001.py::sessions` declares `device_id` both `nullable=False` and `ForeignKey("devices.id")`; real `adapters/sqlcipher/connection.py` enables `PRAGMA foreign_keys=ON`. A null device ID is not a schema-valid alternative. No relevant migration removing this relationship was found. Source predicts FK failure at the old missing-device session insert; no such runtime failure has been observed by this author.

## Actual call order: no session lookup before device rejection

1. `_persist_presentation_via_core_session` creates the real event with nonzero session/correlation IDs, signs the nested envelope and outer control frame, and calls the existing scripted receive helper. It does not load a database session.
2. `CoreReachySession._receive_loop` parses/authenticates the outer frame using the synthetic test pairing resolver, checks legal frame state, then calls real `ProductionReachySignedEventIngress.accept` with a freshly sampled time. Its Python session object is a transport protocol object, not an SQL `sessions` row.
3. Production ingress verifies the inner signature/HMAC, household/device/time, outer sequence/correlation and event IDs. For a `GuestDisclosurePresentedPayload`, it calls `PersistentSequenceStore.accept` directly. No guest-consent service or SQL session repository is called here.
4. `PersistentSequenceStore._require_exact_event` checks exact UUID types and non-null/equal event session/correlation IDs, not existence of a session row. Its worker's **first SQL statement** is `UPDATE devices SET last_sequence=? WHERE id=? AND household_id=? AND revoked_at IS NULL AND last_sequence=?`. An absent or revoked target gives rowcount 0 and immediately raises `ValueError("replayed device sequence")`. Receipt insertion comes after this check and is never reached on these intended paths.
5. SQL active-session checks occur later in `GuestSessionConsentService.issue_challenge`/`accept_challenge`; this particular test never invokes either. Its generated session ID must remain in the signed event, but an SQL session row is not a precondition of the device-rejection path.

## Recommended minimal predicate-preserving resolution for ROOT decision

In a separately reviewed migration of this two-parameter definition, retain the original household insert for `missing`, retain original device insert/revocation and active-session insert for `revoked`, but execute `_insert_active_session(...)` **only when `device_state == "revoked"`**. Keep the generated session UUID in both signed event paths. This removes the impossible missing-device FK seed only; it does not insert a substitute device or add any state that could satisfy the device UPDATE.

Minimal decision hunk, to be integrated into the future canonical seed callback rather than applied to legacy runtime now:

```diff
-            _insert_active_session(
-                connection,
-                household_id=household_id,
-                device_id=device_id,
-                session_id=session_id,
-                now=now,
-            )
+            if device_state == "revoked":
+                _insert_active_session(
+                    connection,
+                    household_id=household_id,
+                    device_id=device_id,
+                    session_id=session_id,
+                    now=now,
+                )
```

This is a deliberate seed correction, **not** a byte-preserving mechanical migration, and must be recorded as such. It retains actual device-missing rejection at the same production UPDATE, exact public error, signed input verification and all existing zero-receipt oracles. It does not weaken constraints, mask a valid-device success, replace rejection with a consent/session error, or call a mocked sequence store. The revoked parameter's setup and path remain unchanged.

Do not disable/defer foreign keys, make the column nullable, insert a fake target device then delete it, broaden the expected exception to accept `IntegrityError`, or remove assertions. Adding an unrelated real device/session solely to satisfy an unused setup step introduces a new state with no oracle benefit and is not the recommended minimal correction.

## ROOT proof obligations before acceptance

ROOT can first apply the accepted-lifetime migration preserving the original missing seed and record the exact setup error/cleanup for the original selected parameter, without executing the old lifecycle. Only after choosing the correction should ROOT apply it and run the same two original selected parameter cases. The terminal evidence must distinguish the FK setup failure from real missing-device sequence rejection. Preserve the original exception matcher and counts. Read-only canonical state checks, if ROOT deems necessary, may confirm the exact target device is absent/revoked; they must not replace the existing assertions or relax the accepted custody boundary. No new scenarios or broader module run are proposed.
