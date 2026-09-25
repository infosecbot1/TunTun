# Suppression migration — independent final source review

2026-09-25. Reviewer: `family_custody_review`. **No concrete source/specification/quality blocker found.** Reviewed the complete 824-line proposal and the applied source against the captured baseline, actual action-evidence composition, local authentication, suppression verifier, accepted fixture and custody helpers. Only read-only shell and this Markdown edit were performed; no Python, imports, tests, native operations, network or Git operations.

## Reviewed bytes and excluded CLI preservation

- Proposal `suppression-accepted-migration-delta.md`: SHA-256 `6fdc5f88d8a67a9fe02c5c39d8a18cb481d4408dbb9f64782cc222c6de43e5fe`.
- Applied `tests/security/test_persisted_suppression_receipts.py`: SHA-256 `bcf4eb11679cfafe47ee22d291e4a681c6748eba9d8bd64e8255829476660b51`.
- The captured `suppression-accepted-before.txt` has one extra final blank line introduced by capture. Removing only that line reproduces the proposal's true pre-edit SHA-256 `bd59435ee350c8f6f100848cf2592f70a5741103d8f10be8d62ca83cad86f3a8`. This is an evidence-capture difference, not a source modification.
- Independent textual comparisons found the entire `_executed_production_suppression_database` block byte-identical and the complete tail starting at `test_security_gate_cli_reopens_production_suppression_authority` byte-identical after accounting for that capture artifact. This includes all three CLI tests and the trailing synchronous constructor/value tests.
- The applied migrated helper and five test definitions compare exactly to the proposal's replacement additions. The full baseline diff contains only the proposed imports/plugin/constants and migrated async slice, apart from the capture EOF artifact.

The CLI helper still owns its separate legacy construction/close path. It is neither repaired nor accepted by this migration. Per-test indirect markers do not apply the accepted fixture to the CLI tests; no module-wide marker was added. Whole-module native execution remains excluded.

## All original predicates survive: 14 cases

| Original selection | Cases | Preserved oracle |
| --- | ---: | --- |
| Exact owner passkey chain | 1 | All four original assurance, source, action and policy assertions. |
| Caller substitutions | 6 | Exact candidate version/commit, finding ID/fingerprint and time parameter pairs; same public denial; Finding reconstruction still occurs only for ID/fingerprint. |
| Stored tamper/revocation | 5 | Receipt MAC, claim MAC, grant binding MAC, proposal ciphertext and actual current-owner pointer removal; same public denial. |
| Policy substitution | 1 | Verification with `2.0` denies, and constructor policy `phase1-v2` rejects with the original `TypeError` match. |
| Candidate replay | 1 | Real verifier with `p1-r1` / `b * 40` rejects the original suppression. |

The complete original draft fields, manually constructed receipt reason `security.finding.suppress.executed`, provider `phase1_external_services`, creation/insertion assertions and claim sent → succeeded → proposal executed ordering remain. Every original exception type and message match remains.

The accepted `FakeClock` does not advance merely on reads. Translating date replacements by their offset from `_NOW` preserves issue-time minus two seconds and expiry at issue-time plus two days, while the genuine chain consistently uses the accepted issue time. Proposal expiry remains plus five minutes and suppression expiry plus one day. The original candidate/time substitutions may deny at request/Finding equality before deeper draft binding; the migration correctly does not present them as six independent deep-binding checks.

## Real capability and custody ownership

The helper reuses the exact fixture factory, authentication, evidence services, keys, clock, household and active owner. Authentication explicitly requires that factory. The fixture composes real proposal, signed receipt and signed claim facades before its first original; the claim authority uses those real proposal/authentication services. No general identity/family runtime, engine, factory, lease or cleanup owner is constructed by the migrated helper.

Only the missing device/session data is seeded. Real local source issuance and attached provenance lead to real encrypted proposal staging. The existing offline `LocalCredentialBootstrapService` provisions the local secret credential; actual start, verify and consume produce the grant. Real claim authority, signed receipt persistence and state transitions accept the manually constructed original receipt. Commitment generation and the verifier both use the fixture's actual action-parameter key slot. No authentication, provenance, claim, receipt or suppression validator is replaced, and no successful grant/AuthContext is seeded.

All setup/service calls, explicit SQL, snapshots and verification run through canonical tracked workers. Explicit originals use `owner_original`; service-owned originals remain observed by the same exact factory. The fixture is the sole closer. The applied migrated slice contains no engine access, factory close, dispose, resource reopen, close replacement or ownership transfer.

## Current-owner deletion and read-only oracles

The revocation variant commits `DELETE FROM current_owner_authority WHERE household_id=? AND subject_id=?` for the actual case owner and requires one affected row. It leaves the subject active, subject authority generation, credential and signed chain intact. Thus it preserves the independent current-owner join denial instead of substituting inactive-subject or generation failure. Grant corruption similarly targets the actual generated grant and requires one affected row. The other three mutations preserve their exact original stored surface and now require one changed row.

Source inspection confirms that this owner-pointer deletion does not delete installation ownership or lockout evidence, and the pointer table's outgoing foreign keys do not prevent deletion. No incoming FK/immutable trigger targeting that table was found in the migration sources. The accepted `action_evidence` branch precedes identity/family qualification setup. Custody teardown checks real original/native/factory/engine release, not continued SQL presence of a current owner; no authority restoration or compensating cleanup is added.

Every negative first successfully reopens its own untampered real chain. The positive helper checks the returned grant ID equals the newly generated/consumed grant. This rules out a missing setup chain as the reason all negative cases pass. Snapshots enumerate all non-`sqlite_%` tables and ordered contents. Equality around positive and negative verification establishes unchanged captured relational contents. Tamper snapshots correctly begin after committed corruption, so denial is not mistaken for repair or rollback of the test mutation. Snapshot equality is not a claim that no transient SQL write occurred.

## Evidence boundary

This is source approval of the bounded migration, not independent runtime acceptance. ROOT reported selections of one positive and thirteen negatives, but this review did not run or audit those result artifacts. The retained local-secret `passkey` label is offline test authentication, not a WebAuthn ceremony, attended recovery/family qualification, native authenticator, or installed-home proof. No CLI-native, whole-suite, production-home or full-goal completion claim follows from this review.
