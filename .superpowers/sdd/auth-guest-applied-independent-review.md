# Auth and corrected guest migrations — applied independent review

2026-09-25. **No remaining applied-source blocker found.** Read complete applied auth target, complete guest helper/two targets, ROOT's readback diagnosis and preservation record, actual result guard, and original semantic oracles. No Python/import/runtime/native, quarantine operation, or Git execution was performed. This is not a passing-test claim.

Inspected hashes:

- `test_local_authentication.py`: `a1e2064a22b989ed2a4bf80d79a98a4b73772200661fe7f04f0483d35be2ffc2`.
- `test_profile_consent_migration.py`: `75d6209e8d09956a7eabc09683eb3198e44869206b4d1251a3b27f9b4b95732d`.

## Auth target

The applied code matches the reviewed migration: exact existing accepted container/services/authentication/factory and keys/time/current owner; unchanged offline bootstrap and open challenge/confirmation grant/passkey session sequence; real action-authority handler with generation 2/reason/time; one tracked exercise worker; same owned commit/read/rollback transactions. The four exact closed-row assertions and consumed-grant denial remain verbatim. Its synchronous read callback converts all four database rows to built-in tuples before returning. The sole old full-builder and migrated-database uses are removed; `_binding`, `_bootstrap`, neighboring tests and fixture finalizer are not replaced.

## Guest correction and complete oracles

The initial `3fbcb4` run is a real two-case failure, exit 1, not an expected missing-helper RED or a pass. My initial review incorrectly treated fully fetched SQLAlchemy Rows as acceptable across `run_sync`; that statement and initial approval have been explicitly corrected in `guest-consent-accepted-review.md`.

`run_sync` passes its callback return through `_reject_worker_result`; `_inspect_data_value` accepts exact built-in containers recursively, not arbitrary fetched Row wrappers. The applied fix changes only the two callback returns. Roundtrip materializes its challenge row, each receipt row and audit-action sequence into tuples; decline materializes its challenge row while retaining the scalar count. Tuple comprehensions finish inside the callback, so neither Row nor generator escapes. Selected cells are strings/integers/None and audit action strings, matching the existing closed-data types. No production guard or rejection/quarantine behavior is weakened.

The complete guest behavioral checks are unchanged: CLOUD_REASONING/`haan`, genuine issued/accepted/current/revoked service results, current ID equality, false revoked grant, exact now+1 second revocation, subsequent exact current-consent denial, accepted challenge timestamp, two ordered receipt rows and both audit events; CLOUD_TTS/`no`, committed decline error, denied timestamp and zero receipts. SQL filters/orderings, actual signer/audit services, explicit timestamps, synthetic input fields and accepted household reuse remain unchanged. There is no alternate denial or recovery/family substitute.

The helper seeds only the original synthetic device/event/session data; this is not genuine Reachy ingress/attended disclosure evidence. Each service/SQL operation remains tracked on the same accepted factory. No new owner, factory, engine, reopen, late facade registration, test-local close or cleanup replacement is present. Rejected objects from the failed process are not manually cleared or closed by this change.

## Preservation and evidence limits

ROOT's `auth-guest-source-preservation.json` records exact unaffected prefixes except planned imports and entire unaffected tails; guest shared-helper callers decrease from 12 to 10, not to zero. Applied surrounding boundaries are consistent with that record. The fixture and production services/guard are outside these edits. Only the three original selected cases are in scope; whole legacy modules and remaining guest helper users are not accepted by these migrations.

ROOT reported corrected guest session `47662` live while this review was written. Final runtime/cleanup/static results and any formatting successor hashes must be recorded separately. No native rerun, full-suite, family qualification, installed/home or whole-goal completion claim follows from this source review. The systematic-debugging skill guided the error-to-guard trace and narrow adapter review; implementation and execution remained ROOT-only.
