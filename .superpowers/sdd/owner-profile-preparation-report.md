# Owner profile preparation — working report

Requirements are accepted C12/C13 and master Task 25: owner actor remains distinct
from selected profile; closed desired intent, exact typed label, server-loaded
target version, canonical lifecycle action parameters, admin source audit/provenance,
short-lived encrypted prepared state, current owner revalidation, and fresh passkey.
No caller AuthContext, fake conversation-session alias, or relaxed memory visibility.

Root added `api/profile_action_mapper.py` and `bootstrap/owner_mutations.py`.
Mapper covers only the two lifecycle intents (not the full C12 action registry),
revalidates current owner before target reads, decrypts current scoped label with
ProfileCrypto, compares exact UTF-8 label, derives target version and all authority
IDs server-side, and attests the exact canonical draft using the durable admin
source audit in the caller transaction. Intent HMAC includes the complete owner
principal, nullable LAN generation, idempotency key, and closed intent. Composition
requires installed lifecycle providers and shares one production WebAuthn service
between public auth ports and transactional authority; grant material matches the
existing identity/action key bundle. It uses AtomicMutationScope around SQLCipher.

TDD: mapper test initially failed import for absent module; then 21 cases passed.
Factory tests initially failed import for absent module; current combined mapper,
factory, existing coordinator and dependency suite: 46 passed, one upstream
LangGraph warning. Strict mypy of both new production modules passed after an
explicit structural cast at the existing action-coordinator UoW protocol boundary.
Ruff checks/format pass. Tests include actual canonical validator/command mapper,
real profile-label AEAD, full principal/intent commitment sensitivity, rejected
factory-bypassed intents before reads, exact-label mismatch, and invalid target
before decryption (spy count).

The real SQLCipher integration test deliberately uses zero `sessions` rows, a real
admin principal and synthetic P-256 WebAuthn credential, existing production identity/
action/lifecycle providers, and the new production builder. Its first run exposed
the pre-existing action_proposals.session_id conversation-only FK during prepare.
Migration 0015 is implemented and undergoing independent review. The integrated
export/delete path now passes: 2 passed, one upstream warning in 8.97 seconds.
It covers exact prepare retries, changed-intent rejection, real signed assertion
and grant consumption, rejected mismatched grant, stable execution replay,
one-time encrypted TTBK download, deletion status, and clean foreign-key checks.

Independent review found that ContractModel and canonical_mapping_bytes both
normalize Unicode. A regression first failed for a decomposed exact label. The
intent now uses a strict frozen non-normalizing base and commits UTF-8 bytes so
canonically equivalent but differently encoded labels remain distinct. Mapper
tests now pass 22 cases; the regression proves composed input cannot confirm a
decomposed stored label and cannot reuse its intent commitment.

Final scoped root verification after the Unicode repair:

```text
.venv/bin/python -m pytest tests/unit/api/test_profile_action_mapper.py tests/unit/api/test_owner_profile_composition.py tests/unit/api/test_prepared_display_crypto.py tests/unit/api/test_owner_mutation_coordinator.py tests/unit/poc/test_core_poc_dependency_direction.py tests/integration/storage/test_owner_profile_mutations.py -q --tb=short
88 passed, 1 warning in 3.33s

.venv/bin/python -m pytest tests/security/test_record_crypto.py tests/security/test_action_proposal_crypto.py tests/integration/storage/test_production_owner_passkeys.py tests/integration/storage/test_owner_auth_persistence.py tests/contract/test_dependency_direction.py -q --tb=short
153 passed, 1 warning in 47.06s
```

Independent reviews cleared the prepared-display cipher, the owner authority /
mapper / composition (after repairing Unicode), and migration/repository/packaging.
The migration reviewer independently reran 14 schema tests. Implementer regression
covered 143 migration/action/storage tests, and offline wheel extraction reached
head 0015 with both intended FKs and clean integrity/FK checks. See the separate
owner-action-session-migration report for exact commands and packaging limits.

All 29 currently changed Python files passed Ruff check and format check. All 12
changed production/migration Python files passed strict mypy and compilation;
git diff --check passed. The deprecation warning and mypy's unused LocalAuthentication
platform-override note are pre-existing. A stale isolated-mypy success-count assertion
was corrected from 14 to the confirmed 16 direct files; its focused test passed.

## Existing broad-suite fixture repairs

The broader package/security/deploy run first exposed three stale assertions.
Besides the mypy count, two descriptor-import fixtures used the simulate-only
65536-byte file limit for the runner, which now requires its production constant
33554432. The renamed-root fixture also launched from the replacement inode despite
the runner's current retained-root cwd identity check. The initial handshake failure
was masked by sandbox process-group cleanup denial; the supervisor was still reaped,
and the bad-limit path rejected before creating any worker.

An independent read-only diagnosis matched both preconditions to existing production
code and commit e43a83f. Four test-only lines now use the per-bootstrap limit, launch
the renamed-root fixture from its retained `moved` directory, and expect 16 mypy inputs.
All replacement-package, no-lexical-fallback, and marker assertions remain. Production
runner/loader/launcher guards were not changed. The targeted parameterized cases pass
4 tests (60 deselected), and independent review reports no actionable findings.

Final full broad rerun after all fixture corrections:

```text
.venv/bin/python -m pytest tests/unit/test_package_smoke.py tests/security/test_scenario_guard.py tests/integration/deploy/test_core_macos_lifecycle.py -q --tb=short
1 failed, 158 passed, 5 skipped, 1 warning in 133.30s
```

The sole failure was the existing 30-second subprocess deadline in
`test_isolated_launcher_owns_mypy_path_instead_of_trusting_the_caller`, not a mypy
diagnostic or failed assertion. Its unchanged isolated retry passed:

```text
.venv/bin/python -m pytest tests/security/test_scenario_guard.py::test_isolated_launcher_owns_mypy_path_instead_of_trusting_the_caller -q --tb=short
1 passed, 1 warning in 22.80s
```

It had also passed in 21.39 seconds earlier. Independent review classified the result
as a timing-sensitive test allowance, not evidence of a profile regression. The timeout
was not raised, no test was skipped to hide a failure, and the full broad selection is
NOT claimed green. A future test-infrastructure follow-up may evaluate a larger budget
for this deliberately nonincremental, cache-disabled full mypy run. All root test
processes are finished. Changes remain unstaged and uncommitted.

Remaining beyond this preparation work: executable API routes and wire/client DTO
alignment, per-request download lookup, CLI/browser ceremony, UI confirmation,
expiry display/draft DEK cleanup, external export recipients, other Phase 1 scope
and physical gates. No broad C12/Task25/Phase1 completion is claimed. No commits,
staging, provider, hardware, real-secret, or external service actions occurred.
