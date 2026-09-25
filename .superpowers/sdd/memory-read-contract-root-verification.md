# Memory read contract — root verification

2026-09-20. Offline/private/in-process validation only. Task and integrated final v2 reviews Approved; accepted with final preservation recorded below. Goal remains active and incomplete; no reader, child memory authority, installed service or physical readiness claim.

## Snapshot and tests

Root ran the following combined gate while implementer finished independent checks, then verified all 15 selected production/generated/test hashes stayed unchanged:

```sh
.venv/bin/python -m pytest -q tests/contract/test_owner_api_identity_memory_dtos.py tests/contract/test_owner_api_openapi.py tests/integration/api/test_owner_app_composition.py tests/unit/api/test_owner_read_composition.py tests/integration/api/test_owner_filtered_read_query_parser.py tests/contract/test_owner_api_dto_registry.py tests/contract/test_owner_api_contract.py tests/contract/test_contract_generators.py::test_generators_freeze_metadata_exact_models_and_independent_process_determinism tests/contract/test_contract_generators.py::test_generator_process_cli_has_closed_error_codes_and_nonmutating_check tests/contract/test_contract_generators.py::test_every_generated_local_reference_resolves --tb=short
```

Result: **197 passed, 1 warning in 61.27s**, exit0. The warning is the previously recorded LangChain `allowed_objects` pending deprecation. Tests use in-process ASGI and local generator subprocesses, not installed app/listener/robot/provider. Do not add the implementer's overlapping163 or focused47 counts to this distinct197-case matrix.

From `apps/admin`:

```sh
node node_modules/vitest/vitest.mjs run --pool=threads --maxWorkers=1 src/api/owner-console-client.test.ts ../../tests/unit/admin/client.test.ts src/app.test.tsx src/i18n.test.ts
```

Result: **151 passed**, four files,11.18s, exit0: app40, low-level client75, owner-console client32, i18n4. No warnings. Existing installed Node modules used directly. An initial `./node_modules/.bin/vitest` invocation exited127 because that shim is absent; it ran no tests and installed nothing. Do not treat that tooling failure as a failing product test.

## Static gates

- `node node_modules/typescript/bin/tsc --noEmit` from apps/admin: exit0, no output. Includes the updated static e2e fixture; no browser run.
- `node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src apps/admin/vite.config.ts tests/unit/admin tests/e2e tests/ui --max-warnings 0`: exit0, no output.
- `.venv/bin/ruff check` and `ruff format --check` over changed DTO, route and three Python tests: all checks pass; five files formatted.
- `.venv/bin/mypy --strict apps/core/src/tuntun_core/api/identity_memory_dtos.py apps/core/src/tuntun_core/api/routes/owner_reads.py`: no issues in2 source files. Existing unused override note names LocalAuthentication, Quartz and Security; not suppressed.
- `git diff --check`: clean at the first root check; final preservation gate must repeat after any review edits.

## Preservation before independent review

All four accepted installed-loop final-v2 hashes and all five accepted expiry final-v5 hashes remain unchanged. Fresh contract baseline has200 paths. Full changed-path/HEAD/index audit and final review hashes remain to be recorded at acceptance. No commits, staging, dependency installation, live systems, VPN changes or real data access.

## Final-review coverage correction

Task review v1 was Spec Compliant / Quality Approved. Integrated final review found no production defect but required a genuinely valid body-list rejection/opaque top-level private-field regression (P2) and the successful64 pending-action bound (P3). One fresh fixer changed only owner-console-client.test.ts; see appended implementation report and memory-read-contract-final-fix-delta.md.

Root compared all19 final-v1 and final-v2 hashes: exactly that single test differs. The remaining18 production/generated/test/spec/plan files are identical. Root independently reran the same four-file Vitest gate on v2: **151 passed in6.10s**, no warnings. This replaces, not adds to, the earlier151 total. The197 Python tests still cover identical Python/generated files; no production changes were made by the fix. Both reviewers are checking v2; acceptance remains pending.

Full200 baseline audit before the re-review:187 earlier dirty files byte-identical,13 expected overlaps,6 expected new dirty paths,206 total, unchanged HEAD and empty index. Every changed path is in the19-file package. Existing dependency warning and mypy override note remain maintenance findings, not suppressed.

## Final acceptance

Both v2 reviewers independently Approved after the test-only fix, with no outstanding introduced finding. Root repeated full TypeScript and ESLint: exit0, no output. Repeated full baseline audit after reviews returned the same187 unchanged/13 overlaps/6 additions/206 total; HEAD unchanged and index empty. `git diff --check` clean. All19 final-v2 hashes match current bytes; all4 loop and5 expiry accepted hashes also match. The only subsequent product-artifact change is marking the plan's Step5 complete, recorded in final-v3. No source/generated/test changes follow the reviewed v2 snapshot. All processes and delegated tasks are terminal; worktree preserved uncommitted under the existing user constraint.
