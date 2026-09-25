# Child memory proposal authority packaging/head report

Status: DONE

## Scope

Implemented only the delegated packaging/current-head slice. No migration source,
runtime, new capture test, fixture, production wiring, dependency, Git, or live-system
changes were made.

## RED

Command:

```text
.venv/bin/python -m pytest -q tests/unit/test_package_smoke.py tests/integration/deploy/test_core_macos_lifecycle.py::test_storage_migration_graph_accepts_packaged_current_authoritative_head --tb=short
```

Observed before the packaging change:

```text
.....F..                                                                 [100%]
FAILED tests/unit/test_package_smoke.py::test_core_wheel_smoke_assertions_track_packaged_migration_head
E   KeyError: 'migrations/versions/0019_child_memory_proposal_auth.py'
1 failed, 7 passed, 1 warning in 0.60s
```

This was the expected failure: the source migration graph already resolved to 0019,
but the wheel force-include inventory and Makefile smoke assertions still stopped at
0018.

## GREEN

The same command after the minimal packaging change:

```text
........                                                                 [100%]
8 passed, 1 warning in 0.32s
```

Actual next-link verification:

```text
.venv/bin/python -m pytest -q tests/integration/storage/test_migrations.py::test_release_migration_graph_has_single_child_memory_proposal_authority_head --tb=short
```

Observed:

```text
.                                                                        [100%]
1 passed, 1 warning in 0.43s
```

The warning in both runs is the pre-existing LangChain pending-deprecation warning
from the installed environment.

Formatting/lint command:

```text
.venv/bin/ruff check tests/unit/test_package_smoke.py tests/security/test_scenario_guard.py tests/security/test_identity_negative_reachability.py tests/integration/deploy/test_core_macos_lifecycle.py tests/integration/storage/test_owner_action_sessions.py tests/integration/storage/test_migrations.py tests/integration/storage/test_durable_face_liveness.py tests/integration/storage/test_enrolled_face_templates.py
.venv/bin/ruff format --check tests/unit/test_package_smoke.py tests/security/test_scenario_guard.py tests/security/test_identity_negative_reachability.py tests/integration/deploy/test_core_macos_lifecycle.py tests/integration/storage/test_owner_action_sessions.py tests/integration/storage/test_migrations.py tests/integration/storage/test_durable_face_liveness.py tests/integration/storage/test_enrolled_face_templates.py
```

Observed:

```text
All checks passed!
8 files already formatted
```

## Changed files

- `Makefile`: assert installed 0019 migration asset and expect the 0019 database head.
- `apps/core/pyproject.toml`: force-include the 0019 migration in the core wheel.
- `tests/unit/test_package_smoke.py`: source-only mapping, installed-file, and latest-head assertions.
- `tests/security/test_scenario_guard.py`: keep package inventory and Makefile head assertions current.
- `tests/security/test_identity_negative_reachability.py`: current migrated head expectation.
- `tests/integration/deploy/test_core_macos_lifecycle.py`: packaged source graph head expectation.
- `tests/integration/storage/test_owner_action_sessions.py`: current migrated head expectation.
- `tests/integration/storage/test_migrations.py`: 0019 graph head and actual 0019-to-0018 link, current-head expectations, and the new table in the exact head inventory (54 tables).
- `tests/integration/storage/test_durable_face_liveness.py`: current migrated head expectation.
- `tests/integration/storage/test_enrolled_face_templates.py`: current migrated head expectation.

## Coverage and deferrals

Source-only validation covers the wheel mapping, installed migration-file assertion,
Makefile current head, migration graph head, and the actual 0019-to-0018 link. Existing
0018-to-0017 and older historical links remain asserted and unchanged.

Per the delegation constraints, `make core-wheel-smoke`, broad migration/storage
suites, live subprocess/bootstrap tests, installed databases, credentials, and live
systems were not run. The root implementer owns integrated runtime verification after
the concurrent migration/runtime work settles.
