# Shared identity/action scope repair report

Status: exact FOUR released source/test files FROZEN for independent review. No further source/test edit without root HOLD handoff. All listed gates TERMINAL GREEN; no live handles. Sole SQL lane released back to root. This is the scope-repair component, not complete Task3/approval GET acceptance.

## Implementation and preserved boundaries

Implemented the adopted plan with a shared `MutationScopeAuthority` and typed `MutationScopeToken` in transactions/mutation_scope.py. Its immutable ContextVar record contains exact UoW, current task, and factory identity. Both AtomicMutationScope and SqlIdentityMutationScope delegate ownership checks/activation/clear. Exact factory comparison uses `is`, never equality; same-factory separate scope instances recognize the same owner. Nested/copy contexts are rejected before factory entry and rechecked after entry. Wrong-factory lookup raises its distinct non-absence error.

Identity's existing `_SqlIdentityMutationContext` entry/exit lifecycle and activation-failure unwind remain unchanged except token annotation. Existing enrollment/consent/profile exact-UoW guards are untouched. No commit, rollback, new factory, service authentication, provider, container, schema, or action-history source change. Same caller UoW flows through actual provider/enrollment/event paths.

Added scope-pair matrix, equality-hostile factory identity probe, copied task lookup/open rejection with zero acquisition, both-class exception/cancellation cleanup, and Atomic post-enter reentrancy rejection. Added identity activation-cleanup RuntimeError/CancelledError preservation tests and extended real SQL task-local test to both scope classes, factory mismatch, bidirectional nesting and child-task checks. Owned tasks have finally cancellation/join; real factory closes in finally. Existing cleanup witness remains intact.

## Genuine RED before source implementation

1. `.venv/bin/python -m pytest tests/unit/transactions/test_mutation_scope.py -q --tb=short`
   983249/session14056 → 8054c0 exit 1: **12 failed, 6 passed, one existing warning, 1.03s**. Genuine failures: wrong-factory Atomic read succeeds; same-factory cross-class/separate identity reader reports absent; copied identity/mixed scope opens acquire authority; cross-class cleanup fixtures cannot enter; Atomic post-enter ownership is overwritten. No import/fixture errors.
2. `.venv/bin/python -m pytest tests/integration/identity/test_subject_revocation_handlers.py -k 'mutation_scope or activation_cleanup' -q --tb=short`
   9895aa/session78953 → 0b77ee exit 1: **1 failed, 3 passed, 40 deselected, one warning, 0.71s**. Actual SQL same-owner Atomic reader cannot see identity-owned UoW. Existing cleanup plus new primary-error cleanup preservation cases already pass and are preservation evidence, not new behavior RED.
3. Root's prior unchanged real identity-history three failures 57150 → e1e679 were reported at actual EnrollmentService scope check. This author did not rerun that pre-fix gate; the post-fix exact unchanged module is included below.

## GREEN / final verification commands and terminal results

```sh
.venv/bin/python -m pytest tests/unit/transactions/test_mutation_scope.py tests/unit/identity/test_enrollment.py -q --tb=short
```
Initial fb4aac/session48460 → 2f02ff: **46 passed, 1.14s**. Final after mechanical formatting/test-only SIM117 correction: 8f67fb/session46380 → 5a8234 exit 0: **46 passed, 1.00s**. Each retains one existing LangGraph warning. Unchanged enrollment exact-UoW guard tests pass.

```sh
.venv/bin/python -m pytest tests/integration/identity/test_subject_revocation_handlers.py tests/integration/actions/test_owner_approval_identity_history.py -q --tb=short
```
2083b4/session64149 → a2697e exit 0: **47 passed, one warning, 21.67s**. Includes all three unchanged real identity-history witnesses: real generated enrollment ID and original consumed passkey, rollback of enrollment/action effects on failed event insert, and detached original enrollment association. No additional service gap exposed. No fixture/context injection or source broadening.

```sh
.venv/bin/python -m pytest tests/integration/identity/test_enrollment_sql.py tests/integration/identity/test_consent_revocation.py tests/integration/identity/test_profile_revocation.py -q --tb=short
```
a02a1a/session34042 → 7d96c3 exit 0: **29 passed, one warning, 3.60s**.

```sh
.venv/bin/python -m pytest tests/integration/actions/test_owner_approval_action_history.py tests/integration/storage/test_owner_memory_mutations.py tests/contract/test_dependency_direction.py -q --tb=short
```
d8a615/session79989 → bb6c4f exit 0: **56 passed, one existing warning, 102.23s**. All same-handle polls completed; no live handles.

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/services/transactions/mutation_scope.py apps/core/src/tuntun_core/services/identity/runtime.py tests/unit/transactions/test_mutation_scope.py tests/integration/identity/test_subject_revocation_handlers.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/services/transactions/mutation_scope.py apps/core/src/tuntun_core/services/identity/runtime.py tests/unit/transactions/test_mutation_scope.py tests/integration/identity/test_subject_revocation_handlers.py
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-identity-scope-repair-mypy apps/core/src/tuntun_core/services/transactions/mutation_scope.py apps/core/src/tuntun_core/services/identity/runtime.py
```
Final four-file Ruff/format: 8f67fb all checks pass, four already formatted. Strict e77cf7/session11606 → d09693 exit 0: two source files clean; existing unused LocalAuthentication config note. Initial Ruff diagnosed import wrapping/line lengths/SIM117; formatting corrected wraps and final test-only multi-context rewrite corrected SIM117 after consuming runs terminated. No suppressed errors.

## Frozen hashes and preservation

f4cc2a verified these current hashes and all five preserved beforecopies via `shasum -a 256 -c .superpowers/sdd/owner-approval-identity-scope-before.sha256` (all OK):

```text
48384cb2ceda21f626edd479bb97353b1a66eef024c5eecd37f82acc04a3b838  apps/core/src/tuntun_core/services/transactions/mutation_scope.py
6f25300bcbc40aa83e9fab84151aa5287c967d2a37437524880a2e83c75cc296  apps/core/src/tuntun_core/services/identity/runtime.py
6744695cbe87ebbb9ef5eb55e0b9d5c88cb736ab53ec9df6197e2820ad4b1f40  tests/unit/transactions/test_mutation_scope.py
5ec3292c01ea147ee7f77f03b28967cb8354a9bc1b699ae37568be0035c612eb  tests/integration/identity/test_subject_revocation_handlers.py
```
READ/RUN ONLY identity-history module remains exactly:
`c164639d06e2ba19d32e3195940ac397990a982561adf2d233756de9a140da98`.

Self-review read final shared primitive and identity delegate/lifecycle. No edits to container, enrollment, provider, authentication, C2, Task2 or existing shared fixtures. No known implementation concern at checkpoint. Independent review remains required before acceptance; all prescribed author gates have passed. All test storage is private synthetic; no live systems, installs, network, or Git changes.
