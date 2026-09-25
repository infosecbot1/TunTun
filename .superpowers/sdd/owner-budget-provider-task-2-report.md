# Task 2 report: GET contracts, generated schema, and strict client

## Root formatting-only closure after component acceptance

Root broader format verification found readDTO and two contract test files needed
formatting. Mechanically formatted only those three files; Python AST hashes
before/after matched exactly. No behavior or generated schema change. Superseding
task-2-v3 diff/hash packet retains the14-file scope. Fresh contract selection45
passed/1 inherited warning, both generator drift checks passed (95565 terminal),
and all35increment Python paths pass Ruff/owned formatting plus strict16production
mypy (71461 terminal). Prior component v2 approval remains the semantic review;
final integrated review consumes the v3 formatted bytes.

## Status

Implemented the GET-only provider and budget public contracts, registered them in
the owner route/DTO registries, bound the read ports/routes to the new models,
regenerated OpenAPI and TypeScript, and replaced the two legacy browser-read
validators with exact-key, cross-field validators matching the Python models.

The mutation surface remains separate and unchanged:

- `GET /api/v1/providers` -> `OwnerProviderListView`
- `PATCH /api/v1/providers/{provider}` -> legacy `ProviderView`
- `POST /api/v1/providers/{provider}/review` -> legacy `ProviderReviewView`
- `GET /api/v1/budget` -> `OwnerBudgetView`
- `PATCH /api/v1/budget` -> legacy `BudgetView`

No changes were made to `owner_admin_dtos.py`, the low-level mutation client,
`app.tsx`, i18n files, bootstrap/runtime readers, or provider/budget fixtures.

## Contract implementation

The new strict/frozen/extra-forbid DTO module defines the exact required-nullable
wire models for review, route price, FX, activation, provider routes/providers,
provider list, freeze, and budget. It enforces:

- exact aware UTC datetimes, bounded nonzero digests, bounded non-control Unicode
  price/FX versions, and a separate ASCII model slug;
- complete-or-null evidence groups, review lifetime <= 90 days, exact numeric
  integer bounds, and boolean/float denial;
- exact OpenAI route order and tuples, optional Qwen absence, Qwen toggle shape,
  configuration/availability relationships, and null aggregate timestamps;
- route-specific review facts with aggregate precedence
  `invalid > drifted > unavailable > missing > not_covered > not_yet_valid > stale > current`;
- common review interval coherence: structural states agree across routes, while
  current-interval facts may independently be current/not-covered/unavailable/drifted;
- independent FX evidence and route readiness, activation requirements, provider
  aggregate availability, and required runtime identity observation for current
  or drifted review;
- exact-safe aggregate budget totals through `9_000_000_000_000_000`, exact
  `spent + reserved == projected`, Singapore month coherence, freeze/accounting
  truthfulness, and specified budget-state precedence/equality behavior;
- invalid or unknown-overage freezes with readable exact amounts require
  `accounting_state=unknown`; when accounting itself is unreadable they allow
  `accounting_state=unavailable` with all three amounts null and still force the
  higher-precedence `hard_stopped` state. No internal reservation UUID is exposed.

The TypeScript validator mirrors these relationships and rejects unknown keys,
partial groups, missing required-nullable keys, unsafe numbers, malformed times,
unsupported states, route contradictions, and legacy GET response shapes.

### Independent review fixes

The independent Task 2 review reported two Important gaps and one precision gap.
All three were reproduced before implementation and fixed in the same owned paths:

1. Known invalid/unknown-overage freezes no longer require `unknown` accounting
   unconditionally. `recorded` with a readable known floor remains rejected;
   `unknown` with readable amounts and `unavailable` with all-null amounts are
   accepted, and both freeze cases remain `hard_stopped` by precedence.
2. Runtime identity observation is now required when any route review is
   `current` or `drifted`, not merely when the aggregate review has that state.
   A mixed current STT/TTS plus uncovered reasoning projection with a null
   observation is rejected in Python and TypeScript.
3. The browser's 90-day review lifetime comparison now retains arbitrary RFC3339
   fractional precision using exact scaled integer units. Exact 90-day equality
   is accepted and 90 days plus one microsecond is rejected, matching Python.

## Compatibility hashes

Before changing the registry, a passing regression test captured canonical
`model_json_schema()` JSON (sorted keys, compact separators) SHA-256 hashes for
the legacy mutation response models:

- `ProviderView`: `705640ac9aa2f3c11a512ff9c388ccf6f175a2d676318941de04f5caa433410a`
- `ProviderReviewView`: `95c3a5549d7c93e546bc0c19d14809160d2bd01027b5a7d67949ee883f9aedc5`
- `BudgetView`: `b7926b049ff7360a43b672d64d5e41313bcb4f2a9ddaa9e71b9b2c917426b6fa`

The focused final contract run rechecked the same hashes after registry and
generation changes. For reference, the new canonical schema hashes are:

- `OwnerProviderListView`: `f7fe1b9594e2b611a34502cc3359b1b8608c137c89f8bf0e484ca6a82de70a31`
- `OwnerBudgetView`: `21431a0a359ac641ff436fe8fa6e128a44872dcadd23f4a6822745d21f14b826`

## TDD evidence

1. Added and ran the legacy hash test before registry changes:
   `PYTHONPATH=apps/core/src:packages/contracts/src .venv/bin/pytest -q tests/contract/test_owner_admin_dtos.py -k legacy_provider_and_budget_mutation_response_schemas_are_frozen`
   -> `1 passed, 13 deselected`.
2. Added the new Python contract tests before the module existed:
   `PYTHONPATH=apps/core/src:packages/contracts/src .venv/bin/pytest -q tests/contract/test_owner_provider_budget_read_dtos.py`
   -> intended RED: collection failed with
   `ModuleNotFoundError: tuntun_core.api.provider_budget_read_dtos`.
3. Added the strict DTOs and iterated to GREEN. The initial implementation run
   exposed three incorrect test fixtures/messages; after correcting those test
   inputs, the DTO suite passed. Root integration review then supplied three
   additional truthfulness constraints (route aggregation, Unicode versions,
   freeze/accounting), which received Python and TypeScript regression cases.
4. Added a valid GET-specific TypeScript fixture before changing the client:
   `node node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts -t 'GET-specific provider and budget'`
   -> intended RED: `providers response is invalid`.
5. Implemented the strict client validator and reached GREEN.
6. Independent-review RED commands:
   - Python selector `-k 'route_review_states or budget_accounting_freeze or evidence_contracts'`
     -> `2 failed, 1 passed` (null mixed-route observation and unreadable known
     freeze failures; the existing Python microsecond boundary already passed).
   - Vitest selector `-t 'known freeze hard stops|provider projections'`
     -> `2 failed` (unreadable freeze rejected and mixed route/null identity accepted).
7. After the minimal mirrored fixes, the same selectors passed:
   Python `3 passed, 16 deselected`; Vitest `2 passed, 58 skipped`.
   The final full client run is `60 passed`.

## Generation

Executed exactly:

- `.venv/bin/python scripts/generate_openapi.py --write` -> exit 0.
- `node apps/admin/node_modules/openapi-typescript/bin/cli.js packages/contracts/openapi/admin-v1.yaml -o apps/admin/src/api/generated/admin-v1.ts`
  -> generated successfully with openapi-typescript 7.9.1.
- `.venv/bin/python scripts/generate_openapi.py --check` -> exit 0 in final gate.

The generated YAML/TS include other already-present shared-worktree source
changes because generation is whole-registry and deterministic; they were not
manually edited.

## Final verification

One fresh combined final gate exited 0 and produced:

- focused Python/OpenAPI contracts:
  `61 passed, 1 pre-existing LangChainPendingDeprecationWarning`;
- Ruff on all Task 2 Python/test files: `All checks passed!`;
- strict mypy on six Task 2 source/test targets: `Success: no issues found`;
- full `owner-console-client.test.ts`: `60 passed`;
- scoped TypeScript `--noEmit` over the client, client test, generated-client
  type assertions, and facade type assertions: exit 0;
- scoped ESLint over the same authored TS/test files: exit 0;
- OpenAPI generator check: exit 0;
- `git diff --check` over every Task 2-owned file: exit 0.

The repository-wide admin `tsc --noEmit` was also run. At that checkpoint it
reported only legacy-shape consumers in separately owned Task 5 files:
`src/app.tsx`, `src/app.test.tsx`, `tests/e2e/admin-a11y-localization.spec.ts`,
and `tests/e2e/providers-budget.spec.ts`. No Task 2-owned TypeScript file
appeared in the diagnostics. Root explicitly assigned those UI/e2e migrations
to Task 5, so this task did not edit them.

## Files owned/changed

- `apps/core/src/tuntun_core/api/provider_budget_read_dtos.py` (new)
- `apps/core/src/tuntun_core/api/route_contract.py`
- `apps/core/src/tuntun_core/api/owner_dto_registry.py`
- `apps/core/src/tuntun_core/api/owner_reads.py`
- `apps/core/src/tuntun_core/api/routes/owner_reads.py`
- `packages/contracts/openapi/admin-v1.yaml` (generated)
- `apps/admin/src/api/generated/admin-v1.ts` (generated)
- `apps/admin/src/api/owner-console-client.ts`
- `apps/admin/src/api/owner-console-client.test.ts`
- `tests/contract/test_owner_provider_budget_read_dtos.py` (new)
- `tests/contract/test_owner_api_contract.py`
- `tests/contract/test_owner_admin_dtos.py` (GET rows plus legacy hash lock)
- `tests/unit/admin/client-types.ts`
- `tests/unit/admin/owner-console-client-types.ts`
- `.superpowers/sdd/owner-budget-provider-task-2-report.md` (this report)

## Remaining integration/review notes

- Task 3 must construct these exact DTOs from authenticated real readers; the
  contract deliberately provides no healthy substitute or unsupported field.
- Task 5 must finish the separate UI/e2e fixture migration and preserve
  independent budget/provider card failure behavior.
- The shared worktree was heavily dirty before Task 2. No unrelated edits were
  reverted, no Git writes were performed, and no network/install/listener/browser/
  real database/Keychain/provider/robot/VPN action was used.
- Root owns the combined 306-path accounting and final independent/integrated
  review. This worker did not duplicate root's live provider/pricing baseline.
