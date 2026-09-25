# Persisted suppression accepted migration — independent review

2026-09-25. Source-only review by `family_activation_builder`; no Python, imports, tests, native runtime, Git operations, or Python edits performed. **Full proposal reviewed: no blocking source/spec/quality finding.** Runtime acceptance remains ROOT's responsibility.

## Original oracle: exactly 14 async cases

The target has five async definitions: one successful persisted-chain read; six caller-binding substitutions; five stored tamper/authority-removal variants; one policy-substitution case containing two assertions; and one current-candidate replay denial. CLI production-database construction/reopen tests and the remaining synchronous constructor/input tests are outside the migration slice.

| Existing case | Predicate to preserve |
| --- | --- |
| Positive | Returned real consumed authentication has `PASSKEY_VERIFIED`, source `passkey`, action `security.finding.suppress`, and action policy `phase1-v1`. |
| Caller bindings (6) | Candidate version/commit, finding ID/fingerprint, issue time minus two seconds, expiry time plus one day relative to original expiry each deny with `PermissionError` matching `suppression receipt`. Preserve the original Finding reconstruction for only ID/fingerprint. |
| Tamper/revocation (5) | Persisted receipt HMAC, claim HMAC, real grant binding HMAC, proposal ciphertext corruption, and actual current-owner pointer removal each deny with the same public error. |
| Policy | Supplied security policy `2.0` denies; constructor action policy `phase1-v2` rejects with `TypeError` matching `suppression receipt verifier`. |
| Replay | A real verifier with current candidate `p1-r1` / `b` repeated 40 times rejects the original `p1-r0` / `a` repeated 40 times suppression. |

The legacy caller-binding test's candidate/time variants leave `finding.suppression` unchanged, so they may deny at request equality before exact-draft comparison. Retaining this behavior preserves the existing test; do not overstate it as independent deep-draft binding coverage. No new case is required by this review.

The real chain must remain: issue source evidence, attach provenance, stage the exact `SecurityFindingActionDraft`, offline local credential bootstrap, real start/verify, real consume, signed claim creation, sent transition, signed exact receipt insertion, succeeded transition, proposal executed transition, and commit. Preserve manual `ActionReceipt` reason `security.finding.suppress.executed`, provider name `phase1_external_services`, created/inserted assertions, and the exact finding/security-policy/candidate fields. A synthetic response string supplied to the existing offline `LocalCredentialBootstrapService` is legacy local-secret factor input, not native authenticator or WebAuthn issuance, family qualification, or new authorization policy.

## Dates and keys

The old async clock is 2026-09-04 21:30 UTC; accepted `action_evidence` begins 2026-09-05 12:00 UTC. The entire migrated chain must use the same accepted clock: suppression issue, proposal creation, challenge/response/consume, receipt, sent/succeeded, and verification. Preserve proposal expiry +5 minutes and suppression expiry +1 day. Caller date replacements must retain their offsets from the old `_NOW` relative to the accepted issue time; do not backdate the accepted fixture or leave an old absolute time in the chain.

Legacy proposal/parameter signing used a separate test root and key ID; the accepted evidence runtime uses `case.keys.action_parameters`. Commitment generation and the real verifier must both use that exact material. Authentication binding uses the same bundle's action-parameter key, and actual receipt/claim storage uses its receipt key. Source audit/provenance use the already-composed audit keys. Do not mix old helper roots into only one end or rebuild the shared facade set.

## Actual verifier chain

Read the complete `PersistedSuppressionReceiptVerifier` implementation. It validates exact request types/equality, policy, active time interval and revocation; reopens its supplied factory original; resolves receipt to proposal; reloads authenticated/decrypted proposal; checks exact draft/resource/policy/finding/candidate/time bindings; loads authenticated claim and receipt; checks exact receipt fields plus executed/succeeded IDs and chronological order; requires the genuinely consumed bound grant/current subject generation; independently requires the subject still be the active household owner; checks the real parameter commitment; and rolls back its successful read. Public denial normalization remains unchanged. None of these steps may be stubbed or replaced with a recovery/family denial.

## Current-owner deletion and custody

Source inspection supports preserving the actual deletion, scoped to the accepted household and owner. `0002_profiles_consent_enrollment.py` defines outgoing foreign keys from `current_owner_authority` to households/subjects. Repository-wide migration search found no incoming FK or immutable trigger targeting this pointer table. The `0024_installation_ownership.py` immutability protections apply to `installation_ownership`; the `0026_owner_lockout_transaction.py` protections apply to lockout evidence tables. Neither should be modified, disabled, or deleted.

Delete only `current_owner_authority WHERE household_id=? AND subject_id=?` through `_canonical_sql(..., commit=True)`, preserving the active subject, generation, proposal, grant and signed evidence. This retains the independent `_current_owner_matches` denial instead of turning it into an earlier inactive-subject/generation failure. Narrowing grant corruption to the actual returned grant ID likewise preserves the oracle while avoiding unrelated accepted-store rows. Committed mutations remain fixture data; no manual restore/cleanup is needed.

`action_evidence` branches before full identity composition, canonical credential insertion, or lockout runs/qualifications. Reuse its exact factory/authentication/evidence/keys/clock and existing owner/household. A new device/session row is necessary for the original local proposal FK context and is ordinary data in the same original, not another runtime owner. All explicit originals must use `owner_original`; service-owned transactions remain observed by the same factory and should execute under `_canonical_await`. No fixture or test may construct an engine/factory, reopen a database, call factory close, dispose, or transfer cleanup ownership.

Reviewed `require_owner_observation`, `_canonical_await`, `_canonical_sql`, and `close_owner_custody`: they enforce observed original/native release and terminal factory/engine cleanup, not continued presence of a current-owner pointer. Thus the committed revocation variant does not require bypassing custody. This is a source conclusion; ROOT alone supplies runtime evidence.

## Full-delta verdict

Read the complete `suppression-accepted-migration-delta.md` after its ready notification. It preserves all five original definitions and 14 case selections, four positive assertions, six original parameter pairs, five mutation labels, both policy assertions, replay binding, exception types/matches, exact draft fields, receipt reason, and successful claim transition ordering. Per-test indirect markers leave synchronous CLI tests outside the accepted fixture; the obsolete imported async environment/fixture and parameter constants are removed without changing the legacy CLI helper/body. Whole-module native execution remains excluded.

The proposed helper reuses the exact accepted factory/authentication/evidence/clock/keys/owner and creates only device/session data. The source/proposal and offline-authentication services are genuine; manually constructing the original receipt is not treated as successful persistence until real signed storage and claim authority accept it. All setup/service work, mutation, verifier operations, and snapshots execute in canonical tracked workers. Explicit originals use `owner_original`; there is no test-owned close, engine access, new factory, second lifecycle, or authority replacement.

Date translation and matching parameter-key usage are coherent. The targeted owner-pointer/grant-HMAC mutations affect the same intended surfaces as the originals and assert exactly one changed row. Every negative has an untampered positive first, so a missing chain cannot satisfy a denial. Snapshots are taken after committed tamper and around subsequent verification, so they assert verification leaves the tampered relational contents unchanged rather than claiming to roll back or repair the test mutation. The actual snapshot helper enumerates every non-`sqlite_%` table and ordered row contents; equality proves unchanged captured relational contents, not that no transient SQL statement ever executed. No SQL no-DML trace claim is made here.

The positive helper asserts the returned grant ID is the actual newly generated/consumed grant. No authentication validator is patched, no grant or AuthContext is premanufactured, and no recovery/family failure substitutes for suppression failure. The existing local-secret `passkey` label remains explicitly offline legacy input. These are sound accepted-custody migration mechanics at source level; they do not establish CLI reopen behavior, script-native lifetime acceptance, or test success before ROOT's actual selected-node results.
