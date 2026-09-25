# Owner backup list Task 2 report

## Scope delivered

- Added cursor-only `BackupFilter` to the lifecycle DTO registries, route contract, read port, and
  `/api/v1/backups` GET route.
- Made summary `confirmation_label`, `size_band`, and `chunk_count_band` required-nullable and
  enforced all-or-none NULL metadata only for exact `creating`/`unavailable` and
  `failed`/`failed` states with no public manifest hash.
- Preserved complete `creating` summary compatibility. `BackupView` explicitly redeclares the
  three fields as non-null and retains the original verified/restoring and restore-addressability
  predicates.
- Allowed persisted `restore_running`/`not_verified` evidence in summaries without weakening the
  detail DTO.
- Added exact `post-deletion-[0-9a-f]{12}-[0-9a-f]{12}` label support while preserving ordinary
  labels byte-for-byte.
- Used the existing exact filtered-result helper, including exact result/item types and post-await
  owner authority revalidation. Unknown query fields, public `limit`, duplicate cursor values, and
  request bodies fail before the reader.
- Regenerated the OpenAPI YAML and TypeScript client types. No client, UI, bootstrap, runtime,
  package-manager, listener, subprocess-app, or real-system work was performed.

The public lifecycle state enum remains backward compatible by design. The SQL source task owns
the stricter rule that only the six persisted states are emitted and never manufactures
`verifying`, `restore_pending`, or `expired`.

## TDD evidence

### RED

Initial collection-oriented RED:

```text
.venv/bin/pytest -q tests/contract/test_owner_backup_list_dtos.py tests/integration/api/test_owner_backup_list_routes.py
```

Exited 2 because the deliberately adapted existing fake imported the not-yet-existent
`BackupFilter`. The test import was made feature-tolerant so the next run exercised semantics.

Semantic RED, same command:

```text
7 failed, 18 passed, 1 warning in 0.56s
```

The failures demonstrated the missing `BackupFilter`, rejection of explicit NULL incomplete
metadata, rejection of real `restore_running`/`not_verified`, missing post-deletion labels, missing
cursor threading, and absent post-await backup reader execution.

### GREEN

After the minimal implementation, the same focused command produced:

```text
25 passed, 1 warning in 0.58s
```

The final focused tests remain included in the consolidated verification below.

## Generation

The task brief's no-argument command was attempted exactly:

```text
.venv/bin/python scripts/generate_openapi.py
```

It exited 1 without output and did not write because the repository's current closed generator CLI
requires exactly `--check` or `--write`. The initial generated-ready notice was premature; the stale
markers were detected when the UI agent/root checked the actual file, then corrected immediately.
The effective generation commands, from the active worktree root, were:

```text
.venv/bin/python scripts/generate_openapi.py --write
node apps/admin/node_modules/openapi-typescript/bin/cli.js packages/contracts/openapi/admin-v1.yaml -o apps/admin/src/api/generated/admin-v1.ts
```

Both exited 0; openapi-typescript reported version 7.9.1 and completed normally. Then:

```text
.venv/bin/python scripts/generate_openapi.py --check
```

exited 0. Compared with `.superpowers/sdd/backup-view-before`, the generated-only changes are:

```text
packages/contracts/openapi/admin-v1.yaml: 48 insertions, 11 deletions
apps/admin/src/api/generated/admin-v1.ts: 17 insertions, 7 deletions
```

Inspection confirmed cursor query typing, required-nullable summary label/bands, non-null detail
label/bands, and the exact expanded label grammar. No extra JSON schema output was required.

## Final verification

Fresh consolidated owner contract/API verification:

```text
.venv/bin/pytest -q tests/contract/test_owner_backup_list_dtos.py tests/integration/api/test_owner_backup_list_routes.py tests/contract/test_owner_api_contract.py tests/contract/test_owner_api_lifecycle_dtos.py tests/contract/test_owner_api_openapi.py tests/integration/api/test_owner_app_composition.py
```

Result:

```text
163 passed, 1 inherited LangChainPendingDeprecationWarning in 18.30s
```

Static and formatting verification:

```text
.venv/bin/mypy apps/core/src/tuntun_core/api/lifecycle_dtos.py apps/core/src/tuntun_core/api/owner_reads.py apps/core/src/tuntun_core/api/route_contract.py apps/core/src/tuntun_core/api/routes/owner_reads.py
```

Result: `Success: no issues found in 4 source files` (plus existing unused-config notes).

```text
.venv/bin/ruff format --check <10 assigned Python source/test files>
.venv/bin/ruff check <10 assigned Python source/test files>
.venv/bin/python scripts/generate_openapi.py --check
git diff --check
```

Results: all assigned files formatted, Ruff clean, generated YAML current, and no whitespace
errors. A broader exploratory mypy call that followed imported integration test helpers surfaced two
pre-existing `reads.arguments["search"]` object-attribute errors in
`test_owner_app_composition.py`; the assigned production modules are clean and this task did not
broaden that unrelated test typing.

## Files

Modified:

- `apps/core/src/tuntun_core/api/lifecycle_dtos.py`
- `apps/core/src/tuntun_core/api/owner_reads.py`
- `apps/core/src/tuntun_core/api/route_contract.py`
- `apps/core/src/tuntun_core/api/routes/owner_reads.py`
- `tests/contract/test_owner_api_contract.py`
- `tests/contract/test_owner_api_lifecycle_dtos.py` (ownership expanded by parent)
- `tests/contract/test_owner_api_openapi.py`
- `tests/integration/api/test_owner_app_composition.py`
- `packages/contracts/openapi/admin-v1.yaml` (generated)
- `apps/admin/src/api/generated/admin-v1.ts` (generated)

Created:

- `tests/contract/test_owner_backup_list_dtos.py`
- `tests/integration/api/test_owner_backup_list_routes.py`
- `.superpowers/sdd/backup-view-task-2-report.md`

Pre-existing edits in shared modified test/generated files were preserved. No files were staged or
committed.

## Self-review and concerns

- Reviewed the assigned source/test diff and the generated artifacts against the preserved
  `backup-view-before` copies. The generated diff contains only the cursor filter, nullable summary
  fields, and label grammar changes expected from this task.
- The existing exact filtered helper intentionally rejects result/list-item subclasses and wrong
  row types; this task did not broaden validation across unrelated routes.
- The backup read callable signature change intentionally leaves concrete bootstrap/runtime wiring
  to Task 6. Those files and their owned tests were not edited here.
- No unresolved Task 2 correctness concern remains. The only warning in Python test output is the
  inherited LangChain pending-deprecation warning recorded in the baseline.
