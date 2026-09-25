# Child-trial durable storage and consent authority report

Date: 2026-09-20

Status: `DONE_WITH_CONCERNS` for Task 1. The requested storage and consent-authority repair is implemented and its safe, scoped verification is green. The concerns are validation-boundary disclosures, not known defects: install/new-venv package gates were intentionally not run, the whole scenario-guard module was intentionally not run, and Task 2's production family-verifier lifetime work remains separate. No overall physical/release-readiness claim is made.

## Scope and outcome

- Added Alembic revision `0016_private_beta_child_trial_consent`, immediately after `0015_owner_action_sessions`, using a targeted one-occurrence `sqlite_master` CHECK-fragment rewrite rather than a table rebuild.
- Added the ninth durable purpose and the exact child-trial guardian-shape CHECK while preserving every unrelated byte of supported legacy DDL.
- Added pre-write shape validation, exact one-row mutation/readback checks, exactly one `schema_version` increment, `writable_schema` restoration/verification, integrity and foreign-key checks, and stable failures. Downgrade refuses any granted or revoked/history child-trial receipt before mutation.
- Added the child-only authority gate to grant/revoke and current lookup before receipt reads, using the existing `ConsentDenied("private_beta_child_trial_guardian_consent_required")` contract. The existing current-child actor/guardian/generation branch now includes this purpose. No expiry policy or owner exception was added.
- Updated current migration-head, enum, manual-fixture, packaging-asset, lifecycle, negative-reachability, and adjacent storage assertions only in the authorized files.
- Added real SQLCipher coverage using the production `ConsentService`, unit of work, and repositories for persistence/reload, replacement, revocation/pointers, expiry/corruption/stale or reassigned guardians, cap behavior, invalid raw shapes, migration snapshots, rollback, and fault injection.

## TDD evidence

RED command:

```text
.venv/bin/python -m pytest tests/unit/identity/test_consent.py -k 'private_beta_child_trial' tests/integration/storage/test_child_trial_consent.py -q --tb=short
```

RED result: `8 failed, 1 passed, 79 deselected, 1 warning in 0.66s`. The failures demonstrated six missing adult/owner denial paths, missing current actor/guardian mismatch denial, and failure of the ninth direct SQL purpose insertion under the old CHECK. The warning was the existing `LangChainPendingDeprecationWarning`.

First focused GREEN command:

```text
.venv/bin/python -m pytest tests/unit/identity/test_consent.py -k 'private_beta_child_trial' -q --tb=short
```

Result: `8 passed, 79 deselected, 1 warning`.

Final 0016/service lifecycle command:

```text
.venv/bin/python -m pytest tests/integration/storage/test_child_trial_consent.py -q --tb=short
```

Result: `30 passed, 1 warning in 5.26s`.

## Final GREEN verification

Prescribed focused selection:

```text
.venv/bin/python -m pytest tests/contract/test_v1_types_and_ports.py::test_prepared_consent_action_schema_has_exact_durable_purposes tests/unit/identity/test_consent.py tests/integration/identity/test_profile_consent_migration.py tests/integration/storage/test_child_trial_consent.py tests/integration/storage/test_migrations.py -q --tb=short
```

Result: `272 passed, 1 warning in 32.06s`.

Changed adjacent suites, excluding the separately isolated scenario case:

```text
.venv/bin/python -m pytest tests/unit/test_package_smoke.py tests/security/test_identity_negative_reachability.py tests/integration/deploy/test_core_macos_lifecycle.py tests/integration/storage/test_durable_face_liveness.py tests/integration/storage/test_owner_action_sessions.py tests/integration/storage/test_enrolled_face_templates.py -q --tb=short
```

Result: `174 passed, 1 warning in 30.75s`.

Audited-safe scenario-guard case:

```text
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider -q tests/security/test_scenario_guard.py::test_core_wheel_smoke_uses_private_cache_and_highest_current_ranges --tb=short
```

Result: `1 passed, 1 warning in 3.71s`.

Root's final combined rerun of those prescribed safe selections: `447 passed, 1 warning in 68.18s`. Every pytest warning above is the same pre-existing `LangChainPendingDeprecationWarning`; it was recorded rather than suppressed.

Static gates:

- `.venv/bin/ruff check` over all 15 changed Python files: `All checks passed!`
- `.venv/bin/ruff format --check` over those files: `15 files already formatted`
- `.venv/bin/mypy --strict apps/core/migrations/versions/0016_private_beta_child_trial_consent.py apps/core/src/tuntun_core/services/identity/consent.py`: `Success: no issues found in 2 source files` (with only existing unused-config-section notices)
- `PYTHONPYCACHEPREFIX=<temporary directory> .venv/bin/python -m compileall` over the changed Python files: exit 0
- `git diff --check`: exit 0

## Final wheel-asset evidence

Root built the frozen source directly with already-cached Hatchling in the existing `.venv`; no installer, new environment, or network command was used. Full extracted migration-tree comparison against source passed. Running `.superpowers/sdd/verify-child-trial-wheel-assets.py` against the extracted assets passed real synthetic SQLCipher upgrade/downgrade/re-upgrade, exact 0016 head, byte-identical final DDL, one schema-version increment per rewrite, integrity/FK checks, and `writable_schema` OFF at every stage. Details are in `.superpowers/sdd/child-trial-wheel-verification.md`.

Frozen hashes:

```text
a211648808309feb6cc8ce3b92c84d74417f149076723851eaf1e75cc57f87e6  apps/core/migrations/versions/0016_private_beta_child_trial_consent.py
95d045c3afb7edc046ec96f3b8fa1d77714855c9ec8d938e0d9cc33e7c18cbf4  apps/core/src/tuntun_core/services/identity/consent.py
76fb5707bf4d4e93b7e110a5f53dd48d0e59709d9a8f74a73a2a080a42c44dcf  apps/core/pyproject.toml
a16ff2ad208f9187aef392fb766b3c10f08594e5fe4e13380b1246ffec6d37c5  final wheel
```

This proves the final source migration assets are packaged and executable with the existing dependencies/source runtime. It is not an isolated installed-wheel, dependency-resolution, entry-point, or source-leakage proof.

## Changed files

Modified existing files:

- `Makefile`
- `apps/core/pyproject.toml`
- `apps/core/src/tuntun_core/services/identity/consent.py`
- `tests/contract/test_v1_types_and_ports.py`
- `tests/unit/identity/test_consent.py`
- `tests/identity_support.py`
- `tests/integration/identity/test_profile_consent_migration.py`
- `tests/integration/storage/test_migrations.py`
- `tests/unit/test_package_smoke.py`
- `tests/security/test_scenario_guard.py`
- `tests/integration/deploy/test_core_macos_lifecycle.py`
- `tests/security/test_identity_negative_reachability.py`
- `tests/integration/storage/test_durable_face_liveness.py`
- `tests/integration/storage/test_owner_action_sessions.py`
- `tests/integration/storage/test_enrolled_face_templates.py`

Created:

- `apps/core/migrations/versions/0016_private_beta_child_trial_consent.py`
- `tests/integration/storage/test_child_trial_consent.py`
- `.superpowers/sdd/child-trial-storage-report.md`

The focused new test file is 1,290 lines after the review fix. It is unusually large, but intentionally keeps the authorized, cohesive 0016 migration-safety/snapshot matrix and real service/UoW lifecycle proofs in one file, as allowed by the placement clarification; graph/current-head assertions remain in `test_migrations.py`.

## Preservation and self-review

- Compared the task-owned diff with the exact pre-task copies at `/private/tmp/tuntun-child-consent-before.N0HFvI`; the changes stay within the authorized behavior and files.
- Historical migrations 0001 through 0014 have no task diff. The pre-existing untracked 0015 hash remains `ae2b16c3c6bab561f4fce10ce5f44705e8528192f59563092b40797989fc3ee4`, matching the baseline.
- Reviewed upgrade/downgrade targeted-fragment counts, explicit transaction rollback behavior, fault-injection cleanup, guardian-authority ordering, existing exception types, purpose-cap behavior, and packaging-head synchronization.
- No known implementation defect remains. No files were staged or committed; no install, external network, real system, secret, production database, Keychain, provider, camera, or hardware was used.
- Root prepared `.superpowers/sdd/child-trial-storage-review-v1.diff` for the required independent review. That review/fix/re-review step is owned by root and follows this implementation handoff.

## Independent-review fix

Independent review approved Task 1 with no Critical or Important findings. Its one requested code/test change identified that the ninth-pointer test originally checked receipt counts only after rollback, so an insert-then-raise implementation could have escaped that assertion. The test now reads both the child-trial receipt count and total subject receipt count via the same still-active UoW immediately after the expected exception and before rollback. It requires zero child-trial rows and exactly the eight seed rows, proving no inserted trial row remains pending when denial returns. Together with the independently inspected cap-before-insert source ordering, this closes the identified regression-proof gap; the test is not a trace of every attempted SQL statement. No production file changed.

Review-fix focused command:

```text
.venv/bin/python -m pytest tests/integration/storage/test_child_trial_consent.py::test_ninth_current_pointer_is_rejected_before_receipt_insertion -q --tb=short
```

Result: `1 passed, 1 warning in 0.74s`.

Review-fix full file command:

```text
.venv/bin/python -m pytest tests/integration/storage/test_child_trial_consent.py -q --tb=short
```

Result: `30 passed, 1 warning in 6.42s`.

Post-fix static results:

- `.venv/bin/ruff check tests/integration/storage/test_child_trial_consent.py`: exit 0
- `.venv/bin/ruff format --check tests/integration/storage/test_child_trial_consent.py`: `1 file already formatted`
- `git diff --check`: exit 0
- Updated test-file hash: `6f412c018cdf9798ad65fc6afe43876177a0577be9e8a45ed4b5acf7e077be80`
- Migration, service, and packaging metadata hashes are unchanged from the final-wheel verification above.

## Intentionally unrun gates and remaining work

- `make core-wheel-smoke` and `make check`: not run because they create a new environment, install/resolve packages, and may fetch from the network.
- `make privacy-atomic-wheel-smoke`: not run because it creates a new environment and installs, despite offline flags.
- Full `tests/security/test_scenario_guard.py`: not run because cases bind loopback sockets and temporarily mutate the shared `.venv`; the audited-safe packaging case passed in isolation.
- Isolated installed-wheel dependency, metadata, console-entry-point, runtime, and source-tree-leakage gates: not run under the no-install/no-new-environment constraint.
- Task 2, production family-verifier lifetime repair and its release acceptance, is explicitly outside this task.
