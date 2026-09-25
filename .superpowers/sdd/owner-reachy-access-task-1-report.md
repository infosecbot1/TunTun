# Owner Reachy/access Task 1 report

## Status

`DONE` for the bounded Task 1 contract/client slice. The interfaces
are frozen below for independent review and Task 2 wiring. No Git write, install,
dependency, network, browser, listener, database, Keychain, provider, robot,
VPN, audio, bootstrap or storage action was performed. The Git index remained
empty (`git diff --cached --quiet`, exit 0).

No correctness concern remains within Task 1. The expected downstream dependency
is that Task 2 must provide the authenticated runtime readers and set
`OwnerReadPorts(bound_boundary=sources.boundary)`; this task intentionally does
not make the two GETs operational by itself.

## Implemented contract

- Added strict, frozen, extra-forbidden `OwnerReachyStatusView` and
  `OwnerAccessStatusView` in the dedicated operational-read DTO module.
- `OwnerReachyStatusView` preserves the four independent observation facts,
  requires the exact one-item presentation registry, requires aware UTC
  `observed_at`, and implements the binding first-match decision chain.
- `OwnerAccessStatusView` requires exactly loopback, required-null `lan_https`,
  and aware UTC `observed_at`.
- Added `OWNER_OPERATIONAL_READ_DTO_MODELS` containing only those two models,
  registered it without changing the legacy mutation registry, and changed only
  GET `/reachy` and GET `/access` route targets. PATCH `/access`, gesture POST,
  and all legacy mutation DTOs remain on their original types.
- Changed `ReachyReader`/`AccessConfigReader`, `OwnerReadPorts` forwarding
  methods, and FastAPI response models to the new GET-only DTOs.
- Added nullable `OwnerReadPorts.bound_boundary`; metadata is validated
  separately from all nineteen callable readers. `OwnerAppDependencies` accepts
  null for ordinary/test bundles and rejects nonnull metadata unless it is the
  exact same boundary object.
- Regenerated OpenAPI and `openapi-typescript` output. Both legacy mutation DTO
  schemas remain published, while the two GET operations reference the new DTOs.
- Replaced the two permissive browser validators with closed key sets, strict
  booleans/nulls, exact gesture registry, canonical UTC timestamp validation and
  the same first-match state decision chain.
- Migrated only the Reachy/access GET fixtures in owner-app composition tests;
  added explicit legacy-result, identity-boundary, wrong-type metadata, null
  metadata, no-construction-read and no-auth-bypass tests.

## Changed files

1. `apps/core/src/tuntun_core/api/operational_read_dtos.py` (new)
2. `apps/core/src/tuntun_core/api/owner_dto_registry.py`
3. `apps/core/src/tuntun_core/api/route_contract.py`
4. `apps/core/src/tuntun_core/api/owner_reads.py`
5. `apps/core/src/tuntun_core/api/routes/owner_reads.py`
6. `apps/core/src/tuntun_core/api/owner_app.py`
7. `packages/contracts/openapi/admin-v1.yaml` (generated)
8. `apps/admin/src/api/generated/admin-v1.ts` (generated)
9. `apps/admin/src/api/owner-console-client.ts`
10. `apps/admin/src/api/owner-console-client.test.ts`
11. `tests/contract/test_owner_operational_read_dtos.py` (new)
12. `tests/contract/test_owner_api_contract.py`
13. `tests/integration/api/test_owner_app_composition.py`

`tests/contract/test_owner_admin_dtos.py` had no Reachy/access GET expectation,
so it was exercised but not edited. Generated typing did not require changes to
`tests/unit/admin/client-types.ts` or
`tests/unit/admin/owner-console-client-types.ts`; the full TypeScript project
typecheck passed with those fixtures unchanged.

## TDD RED evidence

### Python RED

Command:

```text
.venv/bin/pytest tests/contract/test_owner_operational_read_dtos.py -q --tb=short
```

Pre-implementation result: exit 1, `34 failed, 1 passed`. The failures were the
expected missing `tuntun_core.api.operational_read_dtos` module and the unchanged
GET route names (`ReachyView` versus `OwnerReachyStatusView`). The one passing
test was the pre-captured legacy schema-hash oracle.

### client RED

Initial command:

```text
node apps/admin/node_modules/vitest/vitest.mjs run apps/admin/src/api/owner-console-client.test.ts -t 'truthful Reachy|illegal Reachy'
```

Pre-implementation targeted result: both new tests failed for the intended
reasons: a truthful new Reachy payload was rejected by the legacy validator,
and the legacy Reachy GET shape resolved instead of rejecting. This invocation
also exposed that running Vitest from the repository root discovers archived
`.superpowers` snapshots; all subsequent focused runs used `apps/admin` as cwd.

## GREEN and verification evidence

### Fresh covered Python suites

Command:

```text
.venv/bin/pytest tests/contract/test_owner_operational_read_dtos.py tests/contract/test_owner_api_contract.py tests/contract/test_owner_admin_dtos.py tests/contract/test_owner_api_openapi.py tests/integration/api/test_owner_app_composition.py -q --tb=short
```

Result: exit 0, `206 passed, 1 warning in 21.49s`. The warning is the inherited
third-party LangGraph pending-deprecation warning; there were no test failures.

### Full owner-console client file

Command from `apps/admin`:

```text
node node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts
```

Result: exit 0, `1 passed` test file, `62 passed` tests. After expanding the
state matrix to all meaningful rows and every wrong state pairing, the focused
two-test command also exited 0 (`2 passed`, `60 skipped`).

### Python formatting/lint

Command:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/api/operational_read_dtos.py apps/core/src/tuntun_core/api/owner_dto_registry.py apps/core/src/tuntun_core/api/route_contract.py apps/core/src/tuntun_core/api/owner_reads.py apps/core/src/tuntun_core/api/routes/owner_reads.py apps/core/src/tuntun_core/api/owner_app.py tests/contract/test_owner_operational_read_dtos.py tests/contract/test_owner_api_contract.py tests/contract/test_owner_admin_dtos.py tests/integration/api/test_owner_app_composition.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/api/operational_read_dtos.py apps/core/src/tuntun_core/api/owner_dto_registry.py apps/core/src/tuntun_core/api/route_contract.py apps/core/src/tuntun_core/api/owner_reads.py apps/core/src/tuntun_core/api/routes/owner_reads.py apps/core/src/tuntun_core/api/owner_app.py tests/contract/test_owner_operational_read_dtos.py tests/contract/test_owner_api_contract.py tests/contract/test_owner_admin_dtos.py tests/integration/api/test_owner_app_composition.py
```

Result: exit 0, `All checks passed!`, `10 files already formatted`.

### strict mypy

Command:

```text
env MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src .venv/bin/python -m mypy --strict --follow-imports=silent apps/core/src/tuntun_core/api/operational_read_dtos.py apps/core/src/tuntun_core/api/owner_dto_registry.py apps/core/src/tuntun_core/api/route_contract.py apps/core/src/tuntun_core/api/owner_reads.py apps/core/src/tuntun_core/api/routes/owner_reads.py apps/core/src/tuntun_core/api/owner_app.py
```

Result: exit 0, `Success: no issues found in 6 source files`. Mypy also printed
its inherited unused `LocalAuthentication` configuration note.

### TypeScript typing and lint

Commands:

```text
# cwd apps/admin
node node_modules/typescript/bin/tsc --noEmit

# cwd repository root
node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src/api/owner-console-client.ts apps/admin/src/api/owner-console-client.test.ts --max-warnings 0
```

Both exited 0 with no diagnostics.

### generator write and drift

Root evidence correction: the check-only command below originally omitted
required --check. Running with no option exits1 rather than checking drift.
The corrected explicit --check and &&-linked TypeScript regeneration/comparison
are freshly verified separately in owner-reachy-access-root-verification.md.
This corrects a command/evidence claim, not generated source bytes or schemas.

Write commands:

```text
.venv/bin/python scripts/generate_openapi.py --write
node apps/admin/node_modules/openapi-typescript/bin/cli.js packages/contracts/openapi/admin-v1.yaml -o apps/admin/src/api/generated/admin-v1.ts
```

Fresh drift commands:

```text
.venv/bin/python scripts/generate_openapi.py --check
node apps/admin/node_modules/openapi-typescript/bin/cli.js packages/contracts/openapi/admin-v1.yaml -o /private/tmp/owner-reachy-admin-v1.ts
cmp apps/admin/src/api/generated/admin-v1.ts /private/tmp/owner-reachy-admin-v1.ts
```

Result: exit 0. OpenAPI check was silent; `openapi-typescript 7.9.1` regenerated
the temporary file and byte comparison found no drift.

### diff/index hygiene

Commands:

```text
git diff --check -- <the 13 changed Task 1 paths>
git diff --cached --quiet
```

Both exited 0 with no output. No staging or other Git write occurred.

## Test coverage details

- Python: all meaningful decision rows; every other state for representative
  facts at each decision level; unconfigured illegal fact pairs; required null
  versus omitted; strict booleans; naive/non-UTC/malformed dates; exact gesture
  registry; forbidden mutation-era fields; exact field order/config/registry;
  access loopback/null shape; unchanged legacy schema hashes; GET/PATCH route
  separation.
- TypeScript: all meaningful decision rows and every alternate state for each;
  strict bools; required omitted fields; exact/duplicate/wrong gesture registry;
  UTC/malformed dates; exact access shape; forbidden extra and legacy payloads.
- Owner app: exact new result types, explicit rejection of legacy results,
  nullable provenance, wrong provenance type, exact identity acceptance,
  equal-but-distinct identity rejection, no reader call at construction, and
  unchanged authentication requirement.

## Self-review

- Compared every modified pre-existing Task 1 path against the unique
  `.superpowers/sdd/owner-reachy-access-before` copy, rather than against the
  older Git HEAD with unrelated accepted work.
- Confirmed the only route-table changes are the two GET response names; access
  PATCH and gesture POST still reference legacy mutation models.
- Confirmed the registry adds only the two new models and does not alter any
  mutation-model source.
- Confirmed no defaults convert missing evidence to false/current time and no
  validator reads runtime sources.
- Confirmed `bound_boundary` is skipped only by name during callable validation,
  independently exact-type checked, and compared by `is`, not value equality.
- Confirmed browser validation uses the already-existing
  `isUtcRfc3339Timestamp` parser, exact keys and actual registry label/order.
- Confirmed generated GET operation refs point to
  `operational_read_dtos.Owner*StatusView`, while generated legacy schemas remain.
- No Critical, Important or known correctness finding remains in this bounded
  self-review. Independent spec/quality review is still required before Task 2
  production integration proceeds.

## Frozen SHA-256 values

```text
c08a51f0f44d9b4273a0a10b3fd15b0dd53a1162fd6e73ffdf3bbbcef8d82bfc  apps/core/src/tuntun_core/api/operational_read_dtos.py
17c805d145379c8edf175ef4cc4b4bd845b2b0db4fbaf6fbf73bdd1758b00374  apps/core/src/tuntun_core/api/owner_dto_registry.py
ae99cc30ce0dcd314afbfb6a52598fc17902a70eea3ede1b3c748b1d402c9efc  apps/core/src/tuntun_core/api/route_contract.py
67c9a6e52f0ace4d43c968d7c3afd4971528e945d96b39d108e1d138c8a39505  apps/core/src/tuntun_core/api/owner_reads.py
1addf6288767778390d7715d92cd5d62514bf830a0b69fe2d5c8852431df3d2e  apps/core/src/tuntun_core/api/routes/owner_reads.py
6552a68032f5360691907628f7be2968ea0352a89b6b94f5e183705f6adff0e0  apps/core/src/tuntun_core/api/owner_app.py
8058f8298fda68f17022008be683626ce62c162a0249663f499d9989021fb831  packages/contracts/openapi/admin-v1.yaml
6d544466c0f7d90f991a35fe3f0aabc44792df6798a4c479e9464030f581e2b3  apps/admin/src/api/generated/admin-v1.ts
bd86e3312ec4bf5d8e9519133506cb6e990162cc5818aa1a97aaa34f064fa62e  apps/admin/src/api/owner-console-client.ts
c1b1a5abcf48202d9464b40bc7951bfe84a2615fc34da62daefa90e2a3c74b5d  apps/admin/src/api/owner-console-client.test.ts
9d19163093202fc18cb930cbe6be1210637190564e1addfd86e690f1d17a2baa  tests/contract/test_owner_operational_read_dtos.py
d465217f4723c4dfe07c95cdefa3765c125a1747f0051c72acea5a8bbd9f93f3  tests/contract/test_owner_api_contract.py
e798fcecb62489082bd578174a0d99ed7db037a951111b250d62417ae140e124  tests/integration/api/test_owner_app_composition.py
```
