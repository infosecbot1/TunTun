# Applied suppression migration: source-preservation review

2026-09-25. **PASS: no source-preservation blocker found.** This is an audit of the applied test migration against the captured original, not a runtime result or a new production/security review. No Python, import, test runner, type checker, native operation, Git, or runtime waiting was performed.

## Reviewed pins

- Applied `tests/security/test_persisted_suppression_receipts.py`: SHA-256 `bcf4eb11679cfafe47ee22d291e4a681c6748eba9d8bd64e8255829476660b51`.
- Saved `.superpowers/sdd/suppression-accepted-before.txt`: SHA-256 `37bf4f1e2840dd98057b988fe2b118348e3609b7e2c11239715229031eec647f`.
- Complete accepted proposal: `.superpowers/sdd/suppression-accepted-migration-delta.md`.

Read the entire applied migrated block, original block, imports/markers and relevant unchanged boundaries. The applied helper/test block at lines 303–701 matches the proposal's complete added block byte-for-byte.

## Exact preservation checks

Shell `diff -u` comparisons returned no differences for the following source regions:

| Region | Saved original | Applied file |
| --- | --- | --- |
| All CLI-support helpers, including provider/control/flow/candidate helpers | 64–301 | 65–302 |
| Complete `_executed_production_suppression_database` body specifically | 132–299 | 133–300 |
| Entire CLI/test tail: three CLI tests plus constructor/value tests | 624–827 | 704–907 |
| Six caller-binding parameter pairs and parametrization | 483–493 | 535–545 |
| Five tamper labels and parametrization | 527–536 | 586–595 |
| Four original positive authentication assertions | 474–477 | 527–530 |

The positive-assertion comparison removes only the original extra four spaces from its now-removed `try` indentation. The lines themselves are unchanged. The captured baseline has an additional empty line at line 828 after the original file's last statement; excluding this capture-only terminal blank, the whole CLI/test tail is byte-identical. No CLI helper or CLI test body was changed.

The top-level change is restricted to the planned imports/plugin declaration and removal of obsolete async-only parameter constants/environment/fixture imports. Imports, constants and helper dependencies required by the untouched CLI path remain. No module-wide `pytestmark` was added; there is one `action_evidence` indirect mark on each of the five existing async definitions. The CLI cases do not acquire the accepted fixture through these marks.

## All 14 existing case predicates remain

- Positive: one case; same `PASSKEY_VERIFIED`, `assurance_source == "passkey"`, `security.finding.suppress` action and `phase1-v1` binding-policy assertions.
- Caller binding: six cases; exact original values for candidate version/commit, finding ID/fingerprint, issue-time offset and expiry offset. The original finding reconstruction is still limited to ID/fingerprint. All six retain `PermissionError` with `match="suppression receipt"`. No claim is made that the other four bypass the earlier request-coherence check to independently exercise deep draft matching.
- Tamper/authority: five cases; same `b"x" * 32` receipt MAC, claim MAC, grant binding MAC and proposal ciphertext corruption, plus removal of current owner authority. Every case keeps the original permission-denial match. The grant UPDATE and current-owner DELETE are narrowed to the actual produced grant ID and accepted household/owner, with an added exactly-one-row assertion; no original corruption surface is dropped or replaced with a different denial scenario.
- Policy: one case; both the `"2.0"` verification denial and `"phase1-v2"` constructor rejection with the original exception matches remain.
- Candidate replay: one case; the same `ReleaseCandidateBinding("p1-r1", "b" * 40)` and original permission-denial match remain.

Thus source parametrization remains 1 + 6 + 5 + 1 + 1 = 14, not a new matrix. The added positive-before-negative checks and before/after full-store snapshots strengthen existing cases without changing their scenario set. Tamper-case denial snapshots are deliberately taken after the committed corruption, so they check that verification does not write or repair the tampered store.

## Current clock and genuine collaborators

The setup captures `issued_at = case.clock.now()`. Suppression expiry is `issued_at + 1 day`, draft expiry is `issued_at + 5 minutes`, and auth response, action receipt and claim transitions use that same issued time. Verifier calls use the accepted case clock. There is no clock advance/backdating in the migrated block.

The original matrix dates remain textually unchanged, then datetime replacements are mapped as `case.clock.now() + (replacement - _NOW)`. This preserves exactly the original issue-time -2-second and expiry +2-day mutations on the accepted timeline. `_NOW` has no other operational use in the migrated block.

Both parameter commitment and parameter verification use `case.keys.action_parameters.root_key`/`key_id`. The helper uses the existing `case.evidence`, `case.authentication` and exact `case.factory`, checks their factory/authentication identity, and seeds only device/session rows on the already-owned fixture household and subject. It does not reseed households, subjects, owner generations or qualification evidence.

The complete security-finding draft and manually constructed action receipt are preserved, including exact reason `security.finding.suppress.executed`. Actual local-source issuance, provenance attachment, proposal staging, offline `LocalCredentialBootstrapService`, real start/verify/consume, claim creation/sent/succeeded, authenticated receipt insertion and proposal execution transition remain. The positive helper checks the reopened grant ID against the one actually produced. This is the retained offline local-authentication flow, not a new WebAuthn, attended-setup or recovery-qualification claim.

## Custody and cleanup

The migrated block contains no `aclose`, `dispose`, engine access, engine creation, factory construction, `_build_environment`, or `migrated_database` reference. Test-authored setup/consume transactions use `owner_original(case.factory)` inside the tracked `_canonical_await` setup worker. Actual services' internally opened originals execute inside that same tracked worker using the existing factory. Tamper SQL uses `_canonical_sql(case.factory, mutate, commit=True)` under `_canonical_await`; each verifier call and full-store snapshot is similarly tracked.

There is no test-local closer, no no-op closer, no cleanup replacement, and no factory/engine lifetime transfer. The unchanged accepted fixture remains the sole owner of finalization. Current-owner tampering deletes only the exact existing pointer; it does not remove the active subject, mutate profile/credential generation, or invoke recovery cleanup.

## Boundary

No source change requested. ROOT owns runtime/static verification and its reported outcomes. This review did not poll or await the live negative cases. The unchanged CLI helper and all three CLI tests remain excluded from execution; their preserved source does not establish native CLI lifetime acceptance.
