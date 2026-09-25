# Task 4: packaged migration inventory and frozen-head fixtures

## Scope and implementation

- Added the exact Hatch wheel force-include mapping for
  `migrations/versions/0017_failed_backup_creation.py` while retaining all existing migration
  asset mappings.
- Added the packaged `0017_failed_backup_creation.py` file assertion and the
  `0017_failed_backup_creation` migrated-head assertion to the Makefile smoke code.
- Added pure package-smoke and security textual coverage for the new inventory/head.
- Updated true current-head assertions in the named deploy/runtime fixtures to 0017.
- Pinned the child-trial migration's historical upgrade, downgrade, rollback, and
  schema-version tests explicitly to `0016_private_beta_child_trial_consent`, retaining their
  exact schema-version increments and historical revision expectations.
- Preserved the pre-existing asset and guard assertions. `tests/identity_support.py` was not
  changed.

## RED

After adding the new pure package-smoke expectations, and before changing `Makefile` or
`apps/core/pyproject.toml`, ran:

```text
.venv/bin/python -m pytest -q tests/unit/test_package_smoke.py
```

Observed the intended missing-inventory failure:

```text
.....F.                                                                  [100%]
E       KeyError: 'migrations/versions/0017_failed_backup_creation.py'
FAILED tests/unit/test_package_smoke.py::test_core_wheel_smoke_assertions_track_packaged_migration_head
1 failed, 6 passed, 1 warning in 0.25s
```

## GREEN

After the minimal build-metadata and Makefile changes, ran:

```text
.venv/bin/python -m pytest -q tests/unit/test_package_smoke.py
```

Result:

```text
7 passed, 1 warning in 0.18s
```

After all named frozen-head fixture updates, ran:

```text
.venv/bin/python -m pytest -q tests/integration/deploy/test_core_macos_lifecycle.py::test_storage_migration_graph_accepts_packaged_current_authoritative_head tests/security/test_identity_negative_reachability.py::test_head_migrated_sqlcipher_schema_excludes_unknown_candidates tests/integration/storage/test_durable_face_liveness.py tests/integration/storage/test_owner_action_sessions.py tests/integration/storage/test_enrolled_face_templates.py tests/integration/storage/test_child_trial_consent.py
```

Result:

```text
93 passed, 1 warning in 28.53s
```

Ruff initially reported one formatting-only line wrap in the newly edited package-smoke test:

```text
.venv/bin/ruff check tests/unit/test_package_smoke.py tests/security/test_scenario_guard.py tests/security/test_identity_negative_reachability.py tests/integration/storage/test_durable_face_liveness.py tests/integration/storage/test_owner_action_sessions.py tests/integration/storage/test_enrolled_face_templates.py tests/integration/deploy/test_core_macos_lifecycle.py tests/integration/storage/test_child_trial_consent.py && .venv/bin/ruff format --check tests/unit/test_package_smoke.py tests/security/test_scenario_guard.py tests/security/test_identity_negative_reachability.py tests/integration/storage/test_durable_face_liveness.py tests/integration/storage/test_owner_action_sessions.py tests/integration/storage/test_enrolled_face_templates.py tests/integration/deploy/test_core_macos_lifecycle.py tests/integration/storage/test_child_trial_consent.py
```

Result:

```text
All checks passed!
unformatted: File would be reformatted
  --> tests/unit/test_package_smoke.py:43:82
1 file would be reformatted, 7 files already formatted
```

Formatted only that edited file:

```text
.venv/bin/ruff format tests/unit/test_package_smoke.py
```

Result:

```text
1 file reformatted
```

## Final verification

Ran the following chained final verification after formatting:

```text
.venv/bin/python -m pytest -q tests/unit/test_package_smoke.py && .venv/bin/python -m pytest -q tests/integration/deploy/test_core_macos_lifecycle.py::test_storage_migration_graph_accepts_packaged_current_authoritative_head tests/security/test_identity_negative_reachability.py::test_head_migrated_sqlcipher_schema_excludes_unknown_candidates tests/integration/storage/test_durable_face_liveness.py tests/integration/storage/test_owner_action_sessions.py tests/integration/storage/test_enrolled_face_templates.py tests/integration/storage/test_child_trial_consent.py && .venv/bin/ruff check tests/unit/test_package_smoke.py tests/security/test_scenario_guard.py tests/security/test_identity_negative_reachability.py tests/integration/storage/test_durable_face_liveness.py tests/integration/storage/test_owner_action_sessions.py tests/integration/storage/test_enrolled_face_templates.py tests/integration/deploy/test_core_macos_lifecycle.py tests/integration/storage/test_child_trial_consent.py && .venv/bin/ruff format --check tests/unit/test_package_smoke.py tests/security/test_scenario_guard.py tests/security/test_identity_negative_reachability.py tests/integration/storage/test_durable_face_liveness.py tests/integration/storage/test_owner_action_sessions.py tests/integration/storage/test_enrolled_face_templates.py tests/integration/deploy/test_core_macos_lifecycle.py tests/integration/storage/test_child_trial_consent.py
```

Result:

```text
7 passed, 1 warning in 0.15s
93 passed, 1 warning in 28.36s
All checks passed!
8 files already formatted
```

The warning in both pytest runs is the existing LangChain pending-deprecation warning from the
local virtual environment.

No wheel build, installation recipe, external application subprocess test, network access,
listener, hardware, real key/database, git write, or deployment was run or claimed. In
particular, the security test that executes `make core-wheel-smoke` was deliberately not run;
its textual expectations were updated and covered by read-only source/package checks instead.
