# Child memory approval locator migration and packaging report

Status: DONE_WITH_CONCERNS

## Scope and contract resolution

Implemented only the delegated `0021` locator migration, its focused encrypted
migration test, package inventory, and actual-current-head fixture assertions. No
`0020`, locator adapter/mapper, shared projection, generated artifact, dependency,
Git state, listener, browser, service, network, hardware, key, or live-system change
was made by this slice.

The integrator confirmed two schema interpretations before freeze:

- `proposal_version` uses the existing RFC 8785/JCS safe-integer ceiling
  `9007199254740991`, because the live locator scope commitment passes it through
  `canonical_mapping_bytes`. The parent v1 proposal constraint and foreign key are
  unchanged.
- `key_id` exactly mirrors `PrivateCommitmentService`:
  `^[A-Za-z0-9][A-Za-z0-9_.:-]{7,127}$`.

The initial handed-over filename did not equal the revision ID, which violated the
established release graph invariant. With integrator authorization, the new file was
renamed to `0021_child_memory_locators.py`; the revision and all database semantics
remain `0021_child_memory_locators`.

## TDD RED

Focused encrypted migration command against the handed-over starter:

```text
.venv/bin/pytest -q tests/integration/storage/test_child_memory_approval_locator_migration.py
```

Observed:

```text
10 failed, 17 passed, 1 warning in 6.86s
```

Nine actionable failures were `DID NOT RAISE`: malformed Base64 alphabet, non-zero
unused Base64 pad bits, missing `=`, invalid key-ID prefix/alphabet, and a
non-canonical calendar timestamp were accepted. The tenth failure showed that the
test could not seed an oversized v1 parent because the existing parent schema fixes
`proposal_version = 1`; that fixture was corrected to disable only foreign-key
checking on the isolated locator-bound connection.

The corrected upper-bound test was then observed RED independently:

```text
.venv/bin/pytest -q tests/integration/storage/test_child_memory_approval_locator_migration.py::test_0021_rejects_proposal_version_above_canonical_contract_bound
```

Observed:

```text
1 failed, 1 warning in 0.93s
```

The expected failure was `DID NOT RAISE`, proving the starter lacked the JCS bound.

Packaging/head RED after adding the new package expectations but before the package
mapping:

```text
.venv/bin/pytest -q tests/unit/test_package_smoke.py::test_core_wheel_smoke_assertions_track_packaged_migration_head tests/integration/storage/test_migrations.py::test_release_migration_graph_has_single_child_memory_approval_locator_head
```

Observed:

```text
1 failed, 1 passed, 1 warning in 0.43s
```

The expected failure was the missing `0021` wheel force-include entry.

## GREEN and covering regression

Focused migration after the minimal constraints:

```text
.venv/bin/pytest -q tests/integration/storage/test_child_memory_approval_locator_migration.py
```

Final observed result:

```text
27 passed, 1 warning in 6.08s
```

The selected affected package/head/storage/deploy/security regression was:

```text
.venv/bin/pytest -q tests/integration/storage/test_child_memory_approval_locator_migration.py tests/unit/test_package_smoke.py tests/integration/storage/test_migrations.py::test_release_migration_graph_has_single_child_memory_approval_locator_head tests/integration/storage/test_migrations.py::test_foundation_upgrade_downgrade_upgrade tests/integration/storage/test_migrations.py::test_lifecycle_migration_state_verifier_accepts_exact_main_head_and_absent_search tests/integration/storage/test_migrations.py::test_lifecycle_migration_state_verifier_accepts_exact_search_namespace tests/integration/storage/test_migrations.py::test_downgrade_ddl_is_atomic_when_revision_fails tests/integration/storage/test_owner_action_sessions.py tests/integration/storage/test_durable_face_liveness.py tests/integration/storage/test_enrolled_face_templates.py tests/integration/deploy/test_core_macos_lifecycle.py::test_storage_migration_graph_accepts_packaged_current_authoritative_head tests/security/test_identity_negative_reachability.py tests/security/test_scenario_guard.py::test_core_wheel_smoke_uses_private_cache_and_highest_current_ranges
```

Final observed result:

```text
115 passed, 1 warning in 29.65s
```

The warning is the existing LangGraph pending-deprecation warning from the installed
environment.

Before the authorized rename, the same selection produced `114 passed, 1 failed`:
the release verifier rejected a filename/revision mismatch. After the rename, the
focused graph/package/deploy regression produced `3 passed, 1 warning`, and the full
selection above passed.

## Static and graph verification

Commands after the final migration rename:

```text
.venv/bin/python scripts/check_migration_graph.py --root . --core-version-table alembic_version --exact-head 0021_child_memory_locators --exact-edge 0021_child_memory_locators:0020_child_memory_record_auth --forbid-forks --forbid-merges --forbid-orphans
.venv/bin/python scripts/check_migration_ownership.py --root . --revisions 0001 0002 0003 0004 0005 0006 0007 0008 0009 0010 0011 0012 0013 0014 0015 0016 0017 0018 0019 0020 0021 --exact-head 0021_child_memory_locators --forbid-branch-merge-orphan
.venv/bin/ruff check apps/core/migrations/versions/0021_child_memory_locators.py tests/integration/storage/test_child_memory_approval_locator_migration.py tests/integration/storage/test_migrations.py tests/integration/storage/test_owner_action_sessions.py tests/integration/storage/test_durable_face_liveness.py tests/integration/storage/test_enrolled_face_templates.py tests/integration/deploy/test_core_macos_lifecycle.py tests/security/test_identity_negative_reachability.py tests/security/test_scenario_guard.py tests/unit/test_package_smoke.py
.venv/bin/ruff format --check apps/core/migrations/versions/0021_child_memory_locators.py tests/integration/storage/test_child_memory_approval_locator_migration.py tests/integration/storage/test_migrations.py tests/integration/storage/test_owner_action_sessions.py tests/integration/storage/test_durable_face_liveness.py tests/integration/storage/test_enrolled_face_templates.py tests/integration/deploy/test_core_macos_lifecycle.py tests/security/test_identity_negative_reachability.py tests/security/test_scenario_guard.py tests/unit/test_package_smoke.py
.venv/bin/mypy apps/core/migrations/versions/0021_child_memory_locators.py
git diff --check
```

Observed after the rename:

```text
migration-graph: PASS
migration-ownership: PASS
All checks passed!
10 files already formatted
Success: no issues found in 1 source file
git diff --check: clean
```

Mypy also emitted only its existing unused configured module-section note.

A later final rerun of the repository-wide migration scanner returned `INCOMPLETE`
because another assigned agent was actively writing
`apps/core/src/tuntun_core/adapters/sqlcipher/memory_projection.py` during the scan:

```text
input-changed-during-scan
migration-graph: INCOMPLETE
```

This is recorded as concurrent shared-worktree input drift, not treated as a pass.
The slice-local Ruff, format, mypy, and diff checks were rerun after that event and
again produced the clean results above. The final 115-test selection also includes
the production linear-graph verifier and passed after the rename.

## Migration guarantees exercised

- The table contains only `digest`, `key_id`, `scope_hmac`, household/guardian and
  exact proposal/version scope, plus canonical creation/expiry timestamps. No raw
  handle, memory body, plaintext claim, approval capability, or durable evidence
  column exists.
- `digest` is the primary key. Both HMAC columns require canonical 44-character
  Base64 for exactly 32 bytes, one trailing `=`, and zero unused pad bits.
- Key IDs follow the existing private commitment service pattern. Household,
  guardian, and proposal identifiers require canonical lower-case UUID text.
- Proposal versions require exact SQLite integer storage in the positive JCS domain.
  Both timestamps require valid canonical UTC storage strings with six microseconds
  and `Z`; expiry must be strictly later than creation.
- Household, guardian, and exact composite proposal/version foreign keys are
  enforced with cascade deletion limited to this ephemeral mapping. The expiry index
  is selected by the pruning delete plan, expired rows are removed, and active rows
  remain.
- Upgrade preserves seeded parent data and performs no backfill. Populated downgrade
  deliberately discards only the ephemeral locator table and preserves proposal
  authority data at revision `0020`.
- No UPDATE immutability trigger, populated-downgrade ban, or permanent-retention
  policy was added.

## Package inventory and wheel limitation

`0021_child_memory_locators.py` is force-included in the core wheel. The Makefile
wheel smoke asserts the file, exact current revision, and locator table, while source
inventory tests require packaged migrations to equal source migrations.

Existing environment check:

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

Therefore no actual wheel build was attempted. No dependency was installed or
fetched.

## Changed files and ownership

- `apps/core/migrations/versions/0021_child_memory_locators.py`
- `tests/integration/storage/test_child_memory_approval_locator_migration.py`
- `apps/core/pyproject.toml`
- `Makefile`
- `tests/unit/test_package_smoke.py`
- Actual-current-head/package assertions only in:
  - `tests/integration/storage/test_migrations.py`
  - `tests/integration/storage/test_owner_action_sessions.py`
  - `tests/integration/storage/test_durable_face_liveness.py`
  - `tests/integration/storage/test_enrolled_face_templates.py`
  - `tests/integration/deploy/test_core_macos_lifecycle.py`
  - `tests/security/test_identity_negative_reachability.py`
  - `tests/security/test_scenario_guard.py`
- `.superpowers/sdd/child-memory-locator-packaging-brief.md` (authorized filename
  correction only)
- `.superpowers/sdd/child-memory-locator-packaging-report.md`

The `child-memory-approved-followon` dirty baseline was not overwritten. Pre-existing
dirty content in shared fixture/package files was preserved; this slice changed only
the assigned current-head/package assertions.

## Self-review, concerns, and freeze

Self-review found no raw locator capability storage, missing scope FK, unexpected
durable-history cascade, backfill, UPDATE trigger, or destructive populated-downgrade
guard. The sole outstanding limitations are the unavailable wheel backend, the
concurrent-input `INCOMPLETE` result on the last repository-wide scanner retry, and
the intentionally bounded rather than full-repository pytest selection. Root retains
the combined integration, wheel-build, and quiet-worktree graph gates.

Migration/package source and the focused/current-head tests are frozen at the
27-test focused, 115-test covering, and final slice-local static evidence above. No
further source or test changes are planned without notifying the integrator.

## Important review fix addendum: fail-closed UTC parsing

Status: DONE

The bounded task review identified one Important finding in `_utc_check`: SQLite
returns `NULL` when `strftime` cannot parse a syntactically shaped timestamp, and a
SQLite `CHECK` accepts a result of `NULL`. The final equality therefore did not fail
closed for parse-range errors. The fix changes only that equality to
`COALESCE(strftime(...) = seconds, 0)`. Values that parse and round-trip exactly are
unchanged, including canonical dates and the separately constrained six-digit
microsecond suffix.

### Review-fix TDD RED

Three real encrypted migration cases were added across both timestamp fields: a
zero `created_at` month, a thirteenth `expires_at` month, and an hour of 99 in
`expires_at`.

```text
.venv/bin/pytest -q 'tests/integration/storage/test_child_memory_approval_locator_migration.py::test_0021_rejects_noncanonical_or_out_of_contract_locator_fields[created-month-zero]' 'tests/integration/storage/test_child_memory_approval_locator_migration.py::test_0021_rejects_noncanonical_or_out_of_contract_locator_fields[expiry-month-thirteen]' 'tests/integration/storage/test_child_memory_approval_locator_migration.py::test_0021_rejects_noncanonical_or_out_of_contract_locator_fields[expiry-hour-ninety-nine]'
```

Observed before changing the migration:

```text
FFF                                                                      [100%]
FAILED ...[created-month-zero] - Failed: DID NOT RAISE <class 'sqlalchemy.exc.IntegrityError'>
FAILED ...[expiry-month-thirteen] - Failed: DID NOT RAISE <class 'sqlalchemy.exc.IntegrityError'>
FAILED ...[expiry-hour-ninety-nine] - Failed: DID NOT RAISE <class 'sqlalchemy.exc.IntegrityError'>
3 failed, 1 warning in 1.52s
```

This confirmed the reported `NULL`-propagation bypass independently for
`created_at` and `expires_at`.

### Review-fix GREEN and covering regression

The same focused command after the minimal `COALESCE` change produced:

```text
...                                                                      [100%]
3 passed, 1 warning in 0.72s
```

The complete focused migration file was then rerun:

```text
.venv/bin/pytest -q tests/integration/storage/test_child_memory_approval_locator_migration.py
```

Observed:

```text
..............................                                           [100%]
30 passed, 1 warning in 5.50s
```

The original report's selected 115-case covering command was rerun unchanged:

```text
.venv/bin/pytest -q tests/integration/storage/test_child_memory_approval_locator_migration.py tests/unit/test_package_smoke.py tests/integration/storage/test_migrations.py::test_release_migration_graph_has_single_child_memory_approval_locator_head tests/integration/storage/test_migrations.py::test_foundation_upgrade_downgrade_upgrade tests/integration/storage/test_migrations.py::test_lifecycle_migration_state_verifier_accepts_exact_main_head_and_absent_search tests/integration/storage/test_migrations.py::test_lifecycle_migration_state_verifier_accepts_exact_search_namespace tests/integration/storage/test_migrations.py::test_downgrade_ddl_is_atomic_when_revision_fails tests/integration/storage/test_owner_action_sessions.py tests/integration/storage/test_durable_face_liveness.py tests/integration/storage/test_enrolled_face_templates.py tests/integration/deploy/test_core_macos_lifecycle.py::test_storage_migration_graph_accepts_packaged_current_authoritative_head tests/security/test_identity_negative_reachability.py tests/security/test_scenario_guard.py::test_core_wheel_smoke_uses_private_cache_and_highest_current_ranges
```

Observed with the three added cases:

```text
........................................................................ [ 61%]
..............................................                           [100%]
118 passed, 1 warning in 40.73s
```

All pytest runs emitted only the already-recorded installed LangGraph
pending-deprecation warning.

### Review-fix static and diff checks

```text
.venv/bin/ruff check apps/core/migrations/versions/0021_child_memory_locators.py tests/integration/storage/test_child_memory_approval_locator_migration.py
All checks passed!

.venv/bin/ruff format --check apps/core/migrations/versions/0021_child_memory_locators.py tests/integration/storage/test_child_memory_approval_locator_migration.py
2 files already formatted

.venv/bin/mypy apps/core/migrations/versions/0021_child_memory_locators.py
pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']
Success: no issues found in 1 source file

git diff --check
(no output; exit 0)
```

Per integrator direction, the repository-wide graph scanner was not rerun while
another agent owns that gate.

### Review-fix final freeze and file list

The review fix is frozen at the 3-case RED/GREEN, 30-test focused, 118-test
covering, and clean slice-local static/diff evidence above. The review fix changed
only:

- `apps/core/migrations/versions/0021_child_memory_locators.py`
- `tests/integration/storage/test_child_memory_approval_locator_migration.py`
- `.superpowers/sdd/child-memory-locator-packaging-report.md`

The revision, filename/package paths, columns, foreign keys, cascade scope,
expiry index, downgrade behavior, no-backfill policy, and all other ephemeral
locator policy remain unchanged. No `0020` or unrelated file was changed by this
review fix.
