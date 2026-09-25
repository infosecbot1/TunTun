# Owner action session persistence repair

Implemented in the `live-cloud-production-composition` worktree. No commits,
staging, real databases, hardware, Keychain, or external services were used.
All test databases are temporary and synthetic. Existing unrelated dirty work
was preserved.

## Result

- Added `0015_owner_action_sessions`, following `0014_argon2id_human_credentials`.
- Kept the logical `session_id` and its original NOT NULL/length constraints.
- Added the nullable, checked admin-session FK and the VIRTUAL generated
  conversation-session FK. Removed only the original logical session FK with
  exact schema-fragment/count validation and the existing writable-schema pattern.
  No parent table rebuild/drop/rename occurs on upgrade.
- The SQL adapter selects an admin reference only when origin, session ID,
  household, and actor match. Other proposals retain the conversation reference.
- Database triggers enforce the admin household/actor binding, make the proposal
  session branch and identity immutable, and prevent changing the household/actor
  of an admin session referenced by a proposal. Ordinary status transitions and
  admin-session revocation remain possible.
- Downgrade rejects any admin-backed proposal before changing schema. Otherwise
  it removes the new triggers/columns and restores the exact original schema;
  tests compare every legacy column and incoming receipt/claim row before/after.
- Upgrade and downgrade both require successful integrity and foreign-key checks.
  Foreign-key enforcement is never disabled.
- Added the migration to the core wheel manifest, Makefile wheel smoke checks,
  current-head expectations, and the shared manually migrated identity fixture.
  Explicit historical 0014 revision/import assertions remain intact.

## Red before implementation

After correcting test-only provenance fixture construction, ran:

```text
.venv/bin/pytest tests/integration/storage/test_owner_action_sessions.py -q --tb=short
10 failed, 4 passed, 1 warning in 25.11s
```

The admin-only repository round trip failed at `action_proposals` INSERT with
`sqlalchemy.exc.IntegrityError: FOREIGN KEY constraint failed`. The other new
migration cases failed because `admin_session_id` did not exist. The four existing
invalid-reference rejection cases already passed. This measured red run preceded
both migration and adapter implementation.

The packaging test updates also ran before their implementation:

```text
.venv/bin/pytest tests/unit/test_package_smoke.py tests/security/test_scenario_guard.py -q --tb=short -k 'wheel or force_include'
2 failed, 2 passed, 67 deselected, 1 warning in 3.27s
```

Both failures were missing revision 0015 in the wheel smoke Makefile checks.

## Green and regression checks

```text
.venv/bin/pytest tests/integration/storage/test_owner_action_sessions.py -q --tb=short
14 passed, 1 warning in 3.62s

.venv/bin/pytest tests/integration/storage/test_migrations.py tests/integration/actions/test_action_repository.py tests/integration/storage/test_owner_action_sessions.py -q --tb=short
143 passed, 1 warning in 81.89s

.venv/bin/pytest tests/unit/test_package_smoke.py tests/security/test_scenario_guard.py tests/integration/deploy/test_core_macos_lifecycle.py -q --tb=short -k 'wheel or force_include or current_authoritative_head'
5 passed, 159 deselected, 1 warning in 1.07s

.venv/bin/mypy --strict apps/core/migrations/versions/0015_owner_action_sessions.py apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py
Success: no issues found in 2 source files

.venv/bin/pytest tests/integration/storage/test_owner_action_sessions.py tests/integration/storage/test_owner_profile_mutations.py -q --tb=short
16 passed, 1 warning in 6.85s
```

The actual SQLCipher SQLite runtime reports version `3.51.1`. The real migrated
database tests exercise generated-column foreign keys, no-conversation admin
insertion/loading, invalid household/actor/origin/session rejection, both immutable
reference branches, parent deletion rejection, permitted status changes, preserved
incoming references, exact downgrade restoration, and downgrade refusal.

Ruff and `git diff --check` passed across the owned files. The only test warning
is the existing LangChain `allowed_objects` pending deprecation warning. Mypy also
reports the existing unused platform-specific override note.

## Packaged wheel verification

An initial offline `uv build` could not resolve Hatchling in the newly selected
temporary cache. Located the already installed Hatchling, pathspec, and
trove-classifiers in the existing read-only user cache and built without network:

```text
env PYTHONPATH=/Users/smishra9/.cache/uv/archive-v0/WhsTwLoItvtGdwrG:/Users/smishra9/.cache/uv/archive-v0/0GLv6eLRYgTcjoKY:/Users/smishra9/.cache/uv/archive-v0/wQ49I3mRBwpNNHNS PYTHONDONTWRITEBYTECODE=1 ../../.venv/bin/python -m hatchling build -t wheel -d /private/tmp/tuntun-owner-session-wheel
/private/tmp/tuntun-owner-session-wheel/tuntun_core-0.1.0b1-py3-none-any.whl
```

Ran a separate Python subprocess with the extracted wheel first on `PYTHONPATH`
and a temporary working directory. Asserted `_migration_assets` was the migration
source, revision 0015 was present, a fresh SQLCipher DB reached head 0015, the two
new FKs existed, the old logical session FK was absent, `foreign_keys=1`, integrity
was `ok`, and the foreign-key check was empty. Output:

```text
Packaged wheel migration 0015: PASS; integrity/FK checks: PASS
```

This checks the built wheel and packaged migrations using existing local runtime
dependencies; it is not the Makefile's network-dependent clean dependency install.

## Broader run limitations

The full package/security/deploy selection returned `156 passed, 5 skipped,
3 failed` in 100.59s. The migration/package/head checks passed. Unchanged failures:

```text
.venv/bin/pytest tests/unit/test_package_smoke.py tests/security/test_scenario_guard.py tests/integration/deploy/test_core_macos_lifecycle.py -q --tb=short
```

- `test_descriptor_workspace_loader_handles_package_relative_import_without_lexical_fallback[runner]`
  and `test_site_packages_imports_remain_bound_to_retained_directory_after_replacement[runner]`:
  subprocess control-frame failure followed by `process-group-cleanup-permission-denied`.
- `test_isolated_launcher_owns_mypy_path_instead_of_trusting_the_caller`:
  expected `Success: no issues found in 14 source files`, actual
  `Success: no issues found in 16 source files`, with return code zero and empty
  stderr. The isolated launcher's direct inputs are 11 already committed files in
  `packages/testing/src` plus five explicit files; the expected count is stale and
  unrelated to the two new core modules. Reported to the root agent; left unchanged.

### Root follow-through

Root subsequently repaired these stale fixtures without changing the production
runner or weakening its guards. Independent diagnosis confirmed the two loader tests
used an obsolete runner file limit, and the renamed-root fixture also violated the
current retained-root working-directory check. The fixtures now use the runner's
production limit and retained working directory, keep all replacement-path assertions,
and expect the verified 16 direct mypy sources. The four loader variants now pass;
the corrected mypy test also passes. Independent review accepted all four test-only
line changes. Final broad-run evidence is in owner-profile-preparation-report.md.
