# Task 2 — authorized SQL owner metadata reader

Status: DONE for the assigned implementation slice; files frozen for independent review.
Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
HEAD remains `f779ee813929fdcf142d4adc681d2704c83f3a09`.

## Ownership and implementation

Created only:

- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_views.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py` (the explicitly allowed focused private snapshot/query sibling)
- `tests/integration/storage/test_owner_metadata_views.py`
- this report

The reader exposes the exact `OwnerMetadataAuthority` protocol and `SqlOwnerMetadataReader` constructor/profile/profiles/enrollment interfaces from the task brief. It retains supplied household/factory/clock/keys/authority references and derives profile crypto and cursor crypto from supplied profile key material. It does not inspect private composition attributes.

Inputs are checked before source access, including exact context/principal/UUID/filter shapes and installed household. Each read enters the supplied UoW before sampling UTC time, calls the supplied production owner authority inside that same UoW, requires an unchanged exact context and half-open session validity, then selects scoped metadata. Success explicitly rolls back; exceptional exits use existing UoW rollback cleanup. No metadata read commits or touches authority/audit state.

Profile selection validates bounded immutable snapshots inside `run_sync`: canonical UUIDs and timestamps, supported stored class, exact integer flags/version, household/ID scope, label-envelope bounds, chronological metadata, and list order/filter match. Profile lists preserve supplied filters, select `limit+1` in `(created_at,id)` order, validate the lookahead before any label decoding, decode only returned rows, and mint a next cursor from the last returned row only when an extra row exists. Cursor validation happens after current authority and before profile SQL. Labels open only at the current stored version. Consent health remains explicitly unavailable.

Enrollment selection uses the exact narrow join and both integrity EXISTS flags from the design input. It does not select subject reminder, profile bodies, consent bodies, template ciphertext/nonce/wrapped keys or key IDs. Projection validates binding, known values, canonical times and schedule invariants; only an unrevoked approved child's own close+days and exact persisted close+365-day expiry become its historical schedule. Adult/nonapproved/revoked-template schedules have paired nulls. There is no MIN aggregate, automatic expiry, mutation or template decode.

## Evidence-driven internal corrections

1. Domain `ProfileClass` enum values are not an approved atomic type at the existing worker-result boundary. Private snapshots therefore carry validated class strings; DTO enum construction happens after detachment. No worker-boundary rules were changed.
2. The 101-row real SQL case exposed the existing 64 caller-record retention cap when every returned row was a dataclass. List rows now cross the worker boundary as fixed immutable tuples of already-validated primitive fields and are reconstructed into private typed snapshots afterward. Every selected row is still validated inside the worker; the query/count limit remains 101 maximum. No UoW cap or shared transaction source changed.
3. Existing public DTO NFC normalization changed valid decomposed labels. The root dispatched the narrowly scoped Task 4 public DTO exact-label repair; this task retained a positive exact-decomposed-Unicode detail/list regression and did not edit DTO files, reject valid labels, or bypass normal DTO construction. Final GREEN includes the Task 4 correction.

## RED and GREEN

All commands below ran from the linked worktree using its existing `.venv`.

Initial feature RED, before either production file existed:

```text
.venv/bin/python -m pytest -q tests/integration/storage/test_owner_metadata_views.py::test_reader_feature_exists
1 failed, 1 warning
AssertionError: owner metadata reader is required
```

The new real SQL tests were written before production source. The initial integration run exposed unsupported enum snapshots. Expanding the keyset test to 101 rows then exposed the record-retention issue:

```text
.venv/bin/python -m pytest -xq tests/integration/storage/test_owner_metadata_views.py -k 'equal_time or invalid_cursor'
1 failed, 1 passed, 74 deselected
unit-of-work operations must return a synchronous data value; record retention bound exceeded
```

After the validated tuple-transport correction and valid synthetic alternate-key fixture repair:

```text
.venv/bin/python -m pytest -q tests/integration/storage/test_owner_metadata_views.py -k 'equal_time or invalid_cursor'
5 passed, 74 deselected, 1 warning in 17.20s
```

Final required combined GREEN:

```text
.venv/bin/python -m pytest -q tests/integration/storage/test_owner_metadata_views.py tests/integration/storage/test_profile_persona_version_coherence.py tests/integration/storage/test_production_owner_passkeys.py tests/unit/api/test_owner_profile_cursor.py
211 passed, 1 warning in 176.84s
```

The owned module contains 83 collected cases. Coverage includes:

- Every stored profile class; exact canonical and decomposed Unicode labels/timestamps; current-version real persona replace and clear followed by detail/list reads; missing/cross-household/corrupt rows, current-version ciphertext mismatch, invalid label/control text and shape, canonical UUIDs, noninteger versions, and no historical-version retry.
- Limit 1 and limit 100 traversal (101 equal-time selected rows), class and active=None/True filters, genuinely empty Guest filter, label/updated-time changes without reordering, no lookahead decryption, all-row shape checks before decryption, and explicit inactive/revoked lookahead/detail/active=False unavailability.
- Real production owner/session/credential checks before metadata SQL; owner/profile/session epoch drift, revoked credentials/session, RP/origin drift, expired session, wrong installed household, exact input shapes, clock sampled after UoW entry, changed returned authority context, exception rollback, malformed/tampered/filter/session/root/key-identity cursor rejection before profile SQL and label decode.
- All six enrollment states for adult/child and face/voice; legacy-null nonapproved linkage; independent real child approvals after real request/capture/calibration and real encrypted-template staging; later owner-session fixture permitting unchanged historical reads past hard deadlines; real repository expiry and early modality revocation suppressing both schedules; missing/mismatched approved linkage across each binding dimension and extra backlink; malformed UUID/times, invalid terminal/active close ordering, missing child expiry, unexpected adult expiry, template creation after approval, inactive/revoked subjects, and the days=365 unavailable edge.
- SQL column-selection checks, negative payload-decoder sentinels, no write/commit SQL, and unchanged complete synthetic subject/enrollment/template/consent/session/credential/audit table snapshots.

Positive tests use migrated synthetic SQLCipher, real `ProfileCrypto` and template AEAD, the real task1 factory, and real `ProductionOwnerPasskeyAuthService`. Persisted owner/session/WebAuthn authority fixtures are synthetic seeds, not real user passkey ceremonies. Persona/enrollment mutation setup uses the existing test mutation authorization helpers; metadata reads always use production owner context and authority, never a synthetic `AuthContext`. Spies observe execution order or forbid negative-path decode; they do not replace positive core behavior.

Only the inherited `LangChainPendingDeprecationWarning` at `langgraph/checkpoint/base/__init__.py:17` remains. No warning was suppressed, and no dependency was installed.

## Scoped static gates

```text
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_views.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py tests/integration/storage/test_owner_metadata_views.py
All checks passed!

.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_views.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py tests/integration/storage/test_owner_metadata_views.py
3 files already formatted

MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/python -m mypy --follow-imports=silent apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_views.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py
Success: no issues found in 2 source files

.venv/bin/python -m compileall -q apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_views.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py tests/integration/storage/test_owner_metadata_views.py
exit 0
```

Mypy used the repository strict configuration and emitted only its pre-existing unused `LocalAuthentication` override note. `git diff --check` on the owned paths returned zero; the owned files remain untracked, and Ruff supplied the substantive file-format checks.

## Frozen SHA-256

```text
d5b51576b3aad44e3e1873ba0b63eb3d15d6299463564ee185e6f0d0ac9af300  apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_views.py
f2be8f44f2c4324c21a872997cfbebd2bc8bcde4e6e030730386b3cb47eb757f  apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py
9a86f611db2cfebaf027e69d223b75c08976948ef64c525434fe18e1c8dcccdb  tests/integration/storage/test_owner_metadata_views.py
```

## Remaining boundaries

Inactive/revoked subject visibility remains an unanswered policy decision: encountered rows and active=False requests are explicitly unavailable, never silently hidden. Child days=365 still conflicts with the existing strict DTO schedule ordering and remains explicitly unavailable. Neither is accepted final policy or removed scope. Keyset pagination does not promise a snapshot across requests.

This task does not complete installed owner transport, all 19 owner sources, all Group 1 policy coverage, unfinished Phase 1 work or project delivery. It performed no network/install/new-venv/production-data/secret/Keychain/provider/hardware/listener/activation/release action, no git writes, and no shared helper or repository edits. Earlier dirty work was preserved. Final integration/independent review remains the root task's responsibility.
