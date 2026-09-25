# Task 6 report: production owner backup-list composition

## Result

- Composed `SqlOwnerBackupReader` in `build_owner_read_ports` with the exact existing
  household, async UoW factory, clock, Task 1 key bundle, and production owner authority.
- Bound `OwnerReadPorts.backup_list_reader` to `backups.backups`; the other unsupported read
  sources remain fail-closed and their asserted count is now 14.
- Extended the existing production runtime/HTTP acceptance test rather than duplicating its large
  setup. It stores 101 writer-backed creating/failed rows, traverses both direct and ASGI/DPoP
  pages with the opaque cursor, decodes every returned handle through the real reader token codec,
  and proves the exact 101 seeded UUID-to-state pairs and truthful NULL metadata are returned.
- Runtime coverage observes one SQL rollback per successful page, records the exact real
  `AsyncUnitOfWork` supplied to current-authority checks, rejects stale credential and session
  epochs, verifies the post-await HTTP revalidation denial, and proves the lifecycle archive
  catalog is never called.
- No optional second runtime fixture was needed. No source-reader, token, route, DTO, migration,
  generated artifact, admin UI, provider, archive, or writer implementation was edited.

## TDD evidence

### RED before binding

Command:

```text
./.venv/bin/python -m pytest tests/unit/api/test_owner_read_composition.py -q
```

Observed before the production import/construction/binding:

```text
..F...                                                                   [100%]
FAILED test_owner_read_builder_reuses_exact_sources_and_fails_closed
assert backup_captured == expected_dependencies
E AssertionError: assert {} == {...}
1 failed, 5 passed, 1 warning in 0.54s
```

The failure was the intended missing composition: the backup constructor had not received any of
the required instances and the port still pointed to `unavailable`.

### GREEN after the minimal binding

Command:

```text
./.venv/bin/python -m pytest tests/unit/api/test_owner_read_composition.py -q
```

Output:

```text
6 passed, 1 warning in 0.22s
```

Focused real runtime command:

```text
./.venv/bin/python -m pytest tests/integration/storage/test_owner_read_runtime.py::test_owner_mutation_runtime_exposes_real_reads_and_http_routes -q
```

Output after correcting the test setup order so commit signals were registered before writer use:

```text
1 passed, 1 warning in 4.55s
```

## Regression verification

Composition/runtime, SQL reader, token, route, DTO, metadata, profile, and passkey command:

```text
./.venv/bin/python -m pytest -q \
  tests/unit/api/test_owner_read_composition.py \
  tests/integration/storage/test_owner_read_runtime.py \
  tests/integration/storage/test_owner_backup_views.py \
  tests/unit/api/test_owner_backup_tokens.py \
  tests/integration/api/test_owner_backup_list_routes.py \
  tests/contract/test_owner_backup_list_dtos.py \
  tests/integration/storage/test_owner_metadata_views.py \
  tests/unit/api/test_owner_profile_composition.py \
  tests/integration/api/test_owner_profile_routes.py \
  tests/integration/storage/test_production_owner_passkeys.py
```

Output:

```text
326 passed, 1 warning in 104.62s
```

Installed offline PTT regression:

```text
./.venv/bin/python -m pytest -q tests/integration/test_installed_guest_ptt_offline.py
```

Output:

```text
1 passed, 1 warning in 4.82s
```

Migration/package inventory and generated contract checks:

```text
./.venv/bin/python -m pytest -q \
  tests/integration/storage/test_owner_backup_page_index.py \
  tests/integration/storage/test_failed_backup_creation_migration.py \
  tests/unit/test_package_smoke.py
./.venv/bin/python scripts/generate_openapi.py --check
```

Output:

```text
25 passed, 1 warning in 3.31s
```

The OpenAPI check exited 0 with no output.

Targeted admin client/UI integration, from `apps/admin`:

```text
node node_modules/typescript/bin/tsc --noEmit && \
node node_modules/vitest/vitest.mjs run --pool=threads --maxWorkers=1 \
  src/api/owner-console-client.test.ts src/app.test.tsx src/i18n.test.ts \
  ../../tests/unit/admin/client.test.ts
```

Output:

```text
Test Files  4 passed (4)
Tests       139 passed (139)
Duration    4.71s
```

TypeScript emitted no diagnostics.

Final owned-slice verification:

```text
./.venv/bin/ruff check \
  apps/core/src/tuntun_core/bootstrap/owner_read_views.py \
  tests/unit/api/test_owner_read_composition.py \
  tests/integration/storage/test_owner_read_runtime.py
./.venv/bin/ruff format --check <same three files>
./.venv/bin/mypy --strict apps/core/src/tuntun_core/bootstrap/owner_read_views.py
./.venv/bin/python -m pytest -q \
  tests/unit/api/test_owner_read_composition.py \
  tests/integration/storage/test_owner_read_runtime.py
```

Output:

```text
All checks passed!
3 files already formatted
Success: no issues found in 1 source file
13 passed, 1 warning in 5.95s
```

Every Python test run has the single inherited `LangChainPendingDeprecationWarning` already noted
in the baseline.

## Files

Modified relative to the preserved Task 6 baseline:

- `apps/core/src/tuntun_core/bootstrap/owner_read_views.py`
- `tests/unit/api/test_owner_read_composition.py`
- `tests/integration/storage/test_owner_read_runtime.py`

Created:

- `.superpowers/sdd/backup-view-task-6-report.md`

## Self-review and concerns

- The production diff is intentionally limited to one import, one reader construction using the
  specified five dependencies, and one port binding.
- The runtime uses the pre-existing production fixture, private synthetic migrated SQLCipher
  storage, real current owner/session/WebAuthn authority, real writer states, ASGI transport, and
  DPoP. It starts no listener and invokes no external system.
- The cursor is treated as opaque at the route and replayed exactly. Direct and HTTP page unions
  decode through the real `BackupTokenCipher` and equal the exact 101 seeded UUID-to-state pairs;
  duplicate IDs cannot pass merely because independently sealed handles use random nonces.
- The archive trap remains untouched across direct and HTTP reads. Successful list reads emit
  rollback events; no list read commits.
- No commit, staging, install, download, live application subprocess, fork/crash test, network
  listener, or real-system action was performed.
- No unresolved Task 6 concern remains. The inherited LangChain warning is unchanged.

## Independent review correction

Parent review identified that the original direct/HTTP traversal checks counted randomized opaque
handle strings. Because each seal uses a random nonce, duplicate backup IDs could still have
produced 101 distinct strings. The runtime test now opens every handle with the production reader's
real token codec and the exact request context, rejects a repeated decoded UUID, and requires both
the direct and HTTP page unions to equal the complete seeded `UUID -> lifecycle state` mapping.
No production code changed.

Focused corrected runtime command:

```text
./.venv/bin/python -m pytest -q \
  tests/integration/storage/test_owner_read_runtime.py::test_owner_mutation_runtime_exposes_real_reads_and_http_routes
```

Output:

```text
1 passed, 1 warning in 4.19s
```

Fresh owned composition/runtime and static verification:

```text
./.venv/bin/python -m pytest -q \
  tests/unit/api/test_owner_read_composition.py \
  tests/integration/storage/test_owner_read_runtime.py
./.venv/bin/ruff check \
  apps/core/src/tuntun_core/bootstrap/owner_read_views.py \
  tests/unit/api/test_owner_read_composition.py \
  tests/integration/storage/test_owner_read_runtime.py
./.venv/bin/ruff format --check <same three files>
```

Output:

```text
13 passed, 1 warning in 6.06s
All checks passed!
3 files already formatted
```
