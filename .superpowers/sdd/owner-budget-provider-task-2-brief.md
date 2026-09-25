### Task 2: GET contracts, generated schema and strict client

**Files:**
- Create: `apps/core/src/tuntun_core/api/provider_budget_read_dtos.py`.
- Modify: `api/route_contract.py`, `api/owner_dto_registry.py`, `api/owner_reads.py`, `api/routes/owner_reads.py` under `apps/core/src/tuntun_core/`.
- Modify: `packages/contracts/openapi/admin-v1.yaml`, `apps/admin/src/api/generated/admin-v1.ts` (generated only).
- Modify: `apps/admin/src/api/owner-console-client.ts`, `apps/admin/src/api/owner-console-client.test.ts`.
- Create: `tests/contract/test_owner_provider_budget_read_dtos.py`.
- Modify: `tests/contract/test_owner_api_contract.py`, `tests/contract/test_owner_admin_dtos.py` (GET row expectations only), `tests/unit/admin/client-types.ts`, `tests/unit/admin/owner-console-client-types.ts`.

**Interfaces:** exact public models/fields/state enums in the design table.
GET `/providers` returns OwnerProviderListView; GET `/budget` returns OwnerBudgetView.
Mutation result types remain legacy, and domain provider/budget fixtures unchanged.

- [ ] Capture canonical legacy mutation schemas in tests before changing registry.
  Write failing Python and TS tests for truthful missing/invalid/unknown models,
  per-route distinct hashes, null aggregate timestamps, exact-safe aggregate
  limits, independent FX, exact frozen routes, optional absence, all state
  relationships, bool/float/unknown-key denial and preserved mutation types.
  ```python
  assert get_response_name('/budget') == 'OwnerBudgetView'
  assert patch_response_name('/budget') == 'BudgetView'
  ```
  Use actual registry helpers/test fixtures instead of adding production helpers.
- [ ] Run the new focused pytest/Vitest tests and record intended RED before code.
- [ ] Implement strict models and validators, register module, update only GET
  route/port models. Replace budget/provider runtime validators with exact key
  sets and cross-field checks mirroring Python; `AdminReadViews` follows generated
  paths. Do not edit legacy owner_admin_dtos.py or low-level mutation client.
- [ ] Generate using `.venv/bin/python scripts/generate_openapi.py --write` and
  `node apps/admin/node_modules/openapi-typescript/bin/cli.js packages/contracts/openapi/admin-v1.yaml -o apps/admin/src/api/generated/admin-v1.ts`.
- [ ] Verify focused contracts plus full owner-console-client tests, TypeScript
  noEmit, scoped Ruff/mypy/ESLint, and `.venv/bin/python scripts/generate_openapi.py --check`.
  Confirm legacy mutation schema snapshots unchanged. Report and obtain review.

