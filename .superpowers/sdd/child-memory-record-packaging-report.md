# Child memory record authority migration and packaging report

Status: DONE

## Scope

Implemented the delegated Task 1 migration, package inventory, and actual-current-head
fixture slice only. The frozen assurance component, contracts, runtime repositories,
providers, generated artifacts, broad SQL suites, Git state, dependencies, and live
systems were not changed by this slice.

## RED

Focused migration command before strengthening `0020`:

```text
.venv/bin/pytest -q tests/integration/storage/test_child_memory_record_authority_migration.py
```

Observed:

```text
7 failed, 18 passed, 1 warning
```

The seven failures demonstrated that the starting migration accepted non-canonical
commitment JSON, non-canonical source-receipt JSON, malformed or uppercase UUID text,
and duplicate source receipt identifiers. One uppercase grant case reached the parent
foreign-key check rather than failing its own canonical UUID check.

Packaging/head command before adding the `0020` wheel mapping:

```text
.venv/bin/pytest -q tests/unit/test_package_smoke.py::test_core_wheel_smoke_assertions_track_packaged_migration_head tests/integration/storage/test_migrations.py::test_release_migration_graph_has_single_child_memory_record_authority_head
```

Observed:

```text
1 failed, 1 passed, 1 warning
```

The expected package test failure showed that `0020_child_memory_record_auth.py` was
not yet present in the wheel force-include inventory.

## GREEN

Focused migration, package, and graph command after implementation:

```text
.venv/bin/pytest -q tests/integration/storage/test_child_memory_record_authority_migration.py tests/unit/test_package_smoke.py::test_core_wheel_smoke_assertions_track_packaged_migration_head tests/integration/storage/test_migrations.py::test_release_migration_graph_has_single_child_memory_record_authority_head
```

Observed:

```text
27 passed, 1 warning in 13.05s
```

Selected regression command covering the focused migration, package assertions,
encrypted head lifecycle, related storage fixtures, deployment graph, and security
head assertions:

```text
.venv/bin/pytest -q tests/integration/storage/test_child_memory_record_authority_migration.py tests/unit/test_package_smoke.py tests/integration/storage/test_migrations.py::test_release_migration_graph_has_single_child_memory_record_authority_head tests/integration/storage/test_migrations.py::test_foundation_upgrade_downgrade_upgrade tests/integration/storage/test_migrations.py::test_lifecycle_migration_state_verifier_accepts_exact_main_head_and_absent_search tests/integration/storage/test_migrations.py::test_lifecycle_migration_state_verifier_accepts_exact_search_namespace tests/integration/storage/test_migrations.py::test_downgrade_ddl_is_atomic_when_revision_fails tests/integration/storage/test_owner_action_sessions.py tests/integration/storage/test_durable_face_liveness.py tests/integration/storage/test_enrolled_face_templates.py tests/integration/deploy/test_core_macos_lifecycle.py::test_storage_migration_graph_accepts_packaged_current_authoritative_head tests/security/test_identity_negative_reachability.py tests/security/test_scenario_guard.py::test_core_wheel_smoke_uses_private_cache_and_highest_current_ranges
```

Observed:

```text
113 passed, 1 warning in 31.58s
```

The warning is the existing LangGraph pending-deprecation warning from the installed
environment.

## Static verification

Commands:

```text
.venv/bin/ruff check <migration, focused test, and eight affected fixture files>
.venv/bin/ruff format --check <migration, focused test, and eight affected fixture files>
.venv/bin/mypy apps/core/migrations/versions/0020_child_memory_record_auth.py
git diff --check
```

Observed:

```text
All checks passed!
10 files already formatted
Success: no issues found in 1 source file
git diff --check: clean
```

Mypy also emitted only its existing note about unused configured module sections.

## Migration guarantees exercised

- `0020` descends directly from `0019` and creates only
  `memory_record_child_authorities`.
- The primary key is exactly `(memory_id, memory_version)`; `memory_id` alone is the
  only memory-record foreign key, so historical v1/v2 authority rows survive the
  mutable current record version advancing.
- The exact proposal capture is bound through the composite proposal/version foreign
  key, while household, subject, guardian, consent, action-proposal, approval-grant,
  and optional child-safe grant references are enforced.
- UUID, UTC-time, integer, enum, decision policy version, audience/grant shape,
  commitment JSON, and one-to-eight unique source receipt JSON checks reject drift.
- UPDATE is prohibited. DELETE remains permitted and no cascade/backfill behavior is
  introduced.
- Empty downgrade succeeds; populated downgrade refuses evidence erasure and leaves
  both the table and revision intact.

## Changed files and ownership

- `apps/core/migrations/versions/0020_child_memory_record_auth.py`
- `apps/core/pyproject.toml`
- `Makefile`
- `tests/integration/storage/test_child_memory_record_authority_migration.py`
- Current-head/package assertions only in `tests/integration/storage/test_migrations.py`,
  `tests/integration/storage/test_owner_action_sessions.py`,
  `tests/integration/storage/test_durable_face_liveness.py`,
  `tests/integration/storage/test_enrolled_face_templates.py`,
  `tests/integration/deploy/test_core_macos_lifecycle.py`,
  `tests/security/test_identity_negative_reachability.py`,
  `tests/security/test_scenario_guard.py`, and `tests/unit/test_package_smoke.py`.

Historical feature-revision assertions remain in place; actual current-head assertions
now resolve through `0020`.

## Source freeze and concerns

Migration and packaging source is frozen after the 113-test regression and static
checks. No further source or package-interface changes are planned in this slice.

Per the bounded delegation, the full repository suite and isolated wheel build were
not run. The selected package tests validate the wheel mapping and Makefile smoke
contract source, but the root integrator retains the combined Task 1 suite and actual
wheel-smoke gate. No production foreign-key conclusion is inferred from seeded test
fixtures; missing-parent cases are asserted narrowly as database constraint tests.

## Bounded offline wheel inventory follow-up

The existing project virtualenv was checked before attempting a build:

```text
.venv/bin/python -c 'import importlib.util; print("build=", importlib.util.find_spec("build")); print("hatchling=", importlib.util.find_spec("hatchling"))'
.venv/bin/python -m hatchling --help
```

Observed:

```text
build= None
hatchling= None
.venv/bin/python: No module named hatchling
```

The declared build backend is `hatchling.build` with requirement
`hatchling>=1.27,<2`. Because that backend is not already available, the authorized
offline/no-isolation wheel build and ZIP byte comparison are unavailable in the
current environment. The check stopped at the backend gate: no package installation,
dependency resolution, fetch, wheel build, wheel installation, listener, or installed
system execution was attempted. The source/package freeze remains unchanged.

## Review fix wave: canonical JSON strings and Base64 pad bits

The two Important review findings were reproduced first with actual encrypted SQLite
inserts. Three parameterized cases exercised every commitment column, and one case
used a JSON Unicode escape for the first character of a source-receipt UUID:

```text
.venv/bin/pytest -q tests/integration/storage/test_child_memory_record_authority_migration.py -k 'noncanonical_base64_pad_bits or json_escaped_uuid'
```

RED before the migration repair:

```text
4 failed, 25 deselected, 1 warning in 1.19s
```

All four failures were `DID NOT RAISE`: SQLite accepted the three alternate Base64
spellings and the escaped UUID spelling. This confirmed both findings against the
actual table rather than only inspecting the SQL text.

The bounded repair now requires the final Base64 sextet for each 32-byte commitment
to be one of `AEIMQUYcgkosw048`, which are exactly the alphabet positions whose low
two padding bits are zero. Source receipt arrays of each supported length 1 through 8
must exactly equal `json_array(...)` reconstructed from their extracted UUID values;
decoded escaped aliases therefore cannot equal the stored canonical serialization.

GREEN for the same four cases:

```text
4 passed, 25 deselected, 1 warning in 1.91s
```

Full focused migration plus selected current-head/package regression:

```text
.venv/bin/pytest -q tests/integration/storage/test_child_memory_record_authority_migration.py tests/unit/test_package_smoke.py tests/integration/storage/test_migrations.py::test_release_migration_graph_has_single_child_memory_record_authority_head tests/integration/storage/test_migrations.py::test_foundation_upgrade_downgrade_upgrade tests/integration/storage/test_migrations.py::test_lifecycle_migration_state_verifier_accepts_exact_main_head_and_absent_search tests/integration/storage/test_migrations.py::test_lifecycle_migration_state_verifier_accepts_exact_search_namespace tests/integration/storage/test_migrations.py::test_downgrade_ddl_is_atomic_when_revision_fails tests/integration/deploy/test_core_macos_lifecycle.py::test_storage_migration_graph_accepts_packaged_current_authoritative_head tests/security/test_scenario_guard.py::test_core_wheel_smoke_uses_private_cache_and_highest_current_ranges
```

Observed:

```text
43 passed, 1 warning in 8.56s
```

Final static verification:

```text
.venv/bin/ruff check apps/core/migrations/versions/0020_child_memory_record_auth.py tests/integration/storage/test_child_memory_record_authority_migration.py
.venv/bin/ruff format --check apps/core/migrations/versions/0020_child_memory_record_auth.py tests/integration/storage/test_child_memory_record_authority_migration.py
.venv/bin/mypy apps/core/migrations/versions/0020_child_memory_record_auth.py
git diff --check
```

Observed:

```text
All checks passed!
2 files already formatted
Success: no issues found in 1 source file
git diff --check: clean
```

The warning remains the existing LangGraph pending-deprecation warning and was not
suppressed. No missing build backend was installed. The only source/test files changed
in this review wave are `0020_child_memory_record_auth.py` and
`test_child_memory_record_authority_migration.py`; all prior FK, history, UPDATE,
DELETE, and downgrade behaviors stayed covered by the focused suite. Migration source
is frozen again at this evidence point for independent v2 review.
