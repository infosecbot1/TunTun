# Task review v1: persona profile-version coherence

## Spec compliance

- **PASS for the bounded implementation and downstream contribution.** The exact-baseline package implements the requested service reseal, required repository argument, single CAS statement, matching fake, two direct-call adaptations, real SQLCipher regressions, and separate lifecycle mapper regression. No Critical or Important finding.
- Reviewed `.superpowers/sdd/profile-persona-version-review-v1.diff` against the task brief and the plan's downstream contribution paragraph. Baseline/head supplied by the controller: `f779ee813929fdcf142d4adc681d2704c83f3a09`; exact pre-task copies: `/private/tmp/tuntun-persona-version-before.ssFiF6`. This is a task gate, not whole-project completion or merge authorization.
- `apps/core/src/tuntun_core/services/identity/profiles.py:110` adds the existing crypto operation without a new wire format. At line 348 the service rejects inactive/revoked and stale targets before label opening; retained subject/guardian, replacement-consent and traits checks precede the exact current-version open and next-version reseal at line 372. Clear follows the same authority path without requiring personalization consent. Existing audit and returned-profile behavior are preserved.
- `apps/core/src/tuntun_core/services/transactions/identity_uow.py:61`, `apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py:735`, and `tests/identity_support.py:914` consistently require the keyword-only label argument. The SQL update at line 749 writes label, traits, version and timestamp in one version-checked statement; the fake updates both encrypted fields in one model replacement. The direct calls at `tests/integration/identity/test_profile_consent_migration.py:2165` and line 2173 supply the new argument without weakening their existing expectations.
- `tests/integration/storage/test_profile_persona_version_coherence.py:332` exercises successive real service/SQLCipher replacement and clear, signed consent revocation before clear, new-version label/traits opening, old-version label rejection, exact Unicode preservation, plaintext absence and persisted rereads. Lines 395, 428 and 484 cover corrupt/swapped envelopes, rejection-before-open and an exception after the SQL update respectively.
- `tests/unit/identity/test_persona_profile_lifecycle_compatibility.py:69` uses the actual service, crypto and lifecycle mapper with the disclosed in-memory collaborators. Its two cases prove replace/export and clear/delete compatibility, exact decomposed Unicode confirmation, new version binding and changed-label rejection. It does not claim SQLCipher or owner authentication coverage.
- **Not independently verifiable from this diff:** chronological RED-before-edit evidence, all reported test/static-check execution results, frozen hashes, unchanged HEAD/index and preservation of every pre-existing dirty file. Reports describe these; the controller owns independent verification. No suites or Git commands were rerun during this review.
- **Scope limitation:** unchanged outer current-guardian policy and revoked/deleted visibility, retention and recovery implementations are not re-audited here. The diff retains the persona authority call and does not modify those other paths. It deliberately does not repair historical envelopes.

## Strengths

- `apps/core/src/tuntun_core/services/identity/profiles.py:372`: both new envelopes are prepared before persistence, so label decoding/resealing failure cannot partially advance the row. The current version is compared with the command version before either new envelope is written.
- `apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py:749`: the existing CAS guard remains in addition to the new service precheck, protecting the actual write rather than relying solely on the earlier read.
- `tests/integration/storage/test_profile_persona_version_coherence.py:365` and line 389: fresh UoW rereads prove persisted values, rather than trusting only the returned model.
- `tests/unit/identity/test_persona_profile_lifecycle_compatibility.py:108`: the downstream check crosses the real mapper boundary and proves an exact-label mismatch still fails closed.

## Findings

### Critical

None.

### Important

None.

### Minor

1. `tests/integration/storage/test_profile_persona_version_coherence.py:490`: the audit-failure case begins with no persona traits and clears them to `None`, while the clock also remains unchanged. It proves rollback of the changed label/version and equality of the whole row, but does not directly exercise rollback of an actually changed traits value or timestamp despite the test name/report wording. Seed encrypted traits before clear (or perform a consented replacement) and advance the synthetic clock before mutation to make that evidence stronger. The single SQL statement and existing UoW rollback path substantiate atomicity, so this is a nonblocking coverage refinement.
2. `.superpowers/sdd/profile-persona-version-task-1-report.md:107`: the reported runs contain the pre-existing LangGraph `allowed_objects` pending-deprecation warning. This is inherited output noise, not a regression introduced by the change; retain the caveat and track its cleanup separately without broadening this task or suppressing it merely for a clean report.

## Focused checks outside the diff

- **Shared-signature completeness risk:** searched `apps`, `packages` and `tests` for `update_persona_expected_version` and crypto implementations. All ordinary calls/definitions are covered by the diff. The unchanged injected repository failure at `tests/unit/identity/test_profile_fail_closed_tail.py:251` accepts `*args, **kwargs`, so the new required keyword does not break it. No missing direct caller was found.
- **Authority ordering risk:** inspected only `_require_persona_authority` / adjacent traits validation at `apps/core/src/tuntun_core/services/identity/profiles.py:460`, because their bodies are outside the diff. The retained call still checks self-authority for adults and stored guardian ID/generation for children before label decryption. The broader current-guardian policy remains outside this task's review scope.
- **Real crypto / exact-payload assertion risk:** inspected the existing adapter methods and context builder at `apps/core/src/tuntun_core/adapters/sqlcipher/profile_crypto.py:27`, line 43, line 80 and line 180. Label bytes are UTF-8, traits use the exact `model_dump_json().encode("utf-8")` asserted in the test, and the existing context includes household, subject row, purpose and profile version. The production repair passes those exact current/new arguments and adds no fallback.
- **Fixture wiring and post-update rollback risk:** checked the construction referenced by `.superpowers/sdd/owner-metadata-contract-check.md:16` against `apps/core/src/tuntun_core/bootstrap/container.py:3549`, line 3581 and line 3638. The regression uses the real installed repository facades, mutation scope, profile crypto and audit ledger. Checked exception delegation at `apps/core/src/tuntun_core/services/identity/runtime.py:263`, active transaction execution and cleanup at `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:277`, line 345 and line 433, and rollback of unfinished transactions at `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py:138`. The injected audit exception escapes before commit and rolls back the same transaction.
- The first diff tool response was truncated in its middle; only the omitted fake/direct-call/import sections were subsequently fetched to complete the initial reading. The changed source was otherwise reviewed using diff context; the authority helper was the named focused exception above. Two initial guessed UoW filenames did not exist; the existing implementation was located by its class name and then inspected at the cited paths.
- No diagnostic test was needed: the source resolved the concrete risks, and the controller is independently running the broad matrix. No source, tests, index or branch state was modified by this review.

## Assessment

**Spec verdict: PASS, with verification limits disclosed above.**

**Task quality: Approved.** The repair is small, preserves the existing encryption and authorization boundaries, and couples both ciphertexts to one CAS version transition. The remaining findings are nonblocking test-evidence polish and inherited warning noise; integration/preservation verification remains the controller's separate gate.
