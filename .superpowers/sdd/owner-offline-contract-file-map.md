# Owner offline GET contract file map

Date: 2026-09-21. Read-only mapping; only this report was written. No tests,
generators, Git commands, dependency changes, runtime/lifecycle operations,
network or live systems were invoked. The 345-path owner-offline-readiness
baseline was not changed. Final DTO fields and state semantics remain owned by
the pending offline-readiness spec; this map does not propose initialization or
lifecycle behavior.

## Exact contract/client edit set

Reuse the existing `api/operational_read_dtos.py` module. These twelve paths
cover the GET-only contract, strict client, generated outputs and direct tests:

| Path | Current reference and bounded change |
| --- | --- |
| `apps/core/src/tuntun_core/api/operational_read_dtos.py` | Add `OwnerOfflineStatusView` using strict/frozen/extra-forbidden `OwnerApiModel` and the existing UTC type. Add it to `OWNER_OPERATIONAL_READ_DTO_MODELS` (currently the exact Reachy/access pair, line 65). Export it. Reuse presentation-only prompt types/registry if required by the final spec. |
| `apps/core/src/tuntun_core/api/route_contract.py` | Line 197: change only GET `/offline` response from `OfflineCapabilityView` to `OwnerOfflineStatusView`. POST `/offline/prompts/test` remains `OfflinePromptTestRequest` → `AcceptedOperationView`. |
| `apps/core/src/tuntun_core/api/owner_reads.py` | Lines 30, 79, 149: change import, `OfflineCapabilityReader` return type, and `OwnerReadPorts.offline` return type. Keep the existing callable field name and forwarding contract unless the plan explicitly requires a rename. |
| `apps/core/src/tuntun_core/api/routes/owner_reads.py` | Lines 23, 177–184, 419: new import, handler annotation, exact-result model check and FastAPI response model. Preserve request-authority rejection and existing terminal owner revalidation. |
| `apps/admin/src/api/owner-console-client.ts` | Line 1524: replace the permissive offline validator with closed keys, strict booleans/nulls, state/fact consistency, UTC timestamp and exact presentation registry per final spec. Existing `isUtcRfc3339Timestamp` is at line 2278. Read dispatch at line 834 and the `/api/v1/offline` path remain unchanged. `AdminReadViews`/`ManagementViews` at lines 107–115 derive the new type automatically from generated GET responses. |
| `apps/admin/src/api/owner-console-client.test.ts` | Add actual `client.read("offline")` acceptance/rejection cases: final state matrix, unknown versus omitted values, malformed booleans/time/registry, extra keys and legacy GET shape rejection. No existing explicit offline DTO fixture was found here. |
| `tests/contract/test_owner_operational_read_dtos.py` | Extend strict read-model tests and the exact `OWNER_OPERATIONAL_READ_DTO_MODELS` tuple assertion at line 285. Extend the existing captured legacy-schema hash oracle at line 305 to include `OfflineCapabilityView` and relevant prompt mutation models before implementation. |
| `tests/contract/test_owner_operational_dtos.py` | Change only GET tuple at line 22 and the current route-name set at line 288; add the new read DTO to exact aggregate-registry assertions. Retain `OfflineCapabilityView` in the exact legacy registry expectation at line 273 and preserve all its payload/state/strictness/registry tests at lines 191, 368, 396, 778–809. This split avoids repeating the previous stale legacy route-fixture failure. |
| `tests/contract/test_owner_api_contract.py` | Line 173: migrate exactly the GET `/offline` expected response name; leave prompt POST unchanged. |
| `tests/integration/api/test_owner_app_composition.py` | Migrate `_Reads.offline` fixture at lines 372–380 and `wrong_offline` annotation/cast at lines 2090–2091. Retain legacy import only for an explicit old-result-rejection test, analogous to Reachy/access. Existing route enumeration and callable wiring need no path changes. |
| `packages/contracts/openapi/admin-v1.yaml` | Generated: `owner_get_offline` metadata/reference at lines 1523–1535 changes to the new model. Publish the new schema while retaining the legacy `OfflineCapabilityView` schema at line 22565. |
| `apps/admin/src/api/generated/admin-v1.ts` | Generated: add new schema and change `owner_get_offline` response at lines 18285–18300. Keep legacy schema at line 12324 and mutation operation types. |

## Registry and generator paths to inspect, not edit

- `apps/core/src/tuntun_core/api/owner_dto_registry.py:399` already consumes
  `operational_read_dtos.OWNER_OPERATIONAL_READ_DTO_MODELS`; adding the DTO to
  that tuple automatically registers it. No aggregate-registry edit is needed.
- `scripts/generate_openapi.py` already builds from concrete DTOs and route
  bindings. No generator implementation change is needed.
- `apps/admin/src/api/client.ts:52`,
  `apps/admin/src/api/owner-console-client.ts:96`, and
  `tests/e2e/admin-api-fixtures.ts:25` contain the unchanged GET path allowlist
  or mapping, not legacy response fixtures.
- `tests/contract/test_owner_api_dto_registry.py` and
  `tests/contract/test_owner_api_openapi.py` derive route expectations; exercise
  them without weakening their exactness checks.
- `tests/contract/test_owner_admin_dtos.py`,
  `tests/unit/admin/client-types.ts`, and
  `tests/unit/admin/owner-console-client-types.ts` contain no explicit offline
  GET response fixture requiring migration. Keep them unchanged unless typing
  reveals an actual affected consumer.

## UI consumers and fixtures

| Path | Exact impact |
| --- | --- |
| `apps/admin/src/app.tsx` | `ReachyOfflineView` at line 2166 consumes `ManagementResource<"offline">`; display at lines 2244–2268 reads `offline_asr_available`, `prompt_catalog_version`, `prompt_tests`. Adapt display to final observed facts/time without treating readiness as execution authority. Preserve the paired-resource mutation gate at line 2183, capability check at line 2187, freshness/prompt-registry check at line 2227, and prepared POST callback. Reachy must stay independently visible. |
| `apps/admin/src/operational-status-cards.test.tsx` | Lines 87–91 contain the concrete offline GET fixture used by the stale-gesture gate regression. Migrate it to the strict new GET shape; do not remove the gate assertion. This file is also the existing home for independent resource/EN-HI DOM tests. |
| `tests/e2e/phase1-management.spec.ts` | Lines 13, 34–47 contain the typed offline GET alias/fixture. Migrate its fields; its local alias may be renamed for clarity. No browser execution is implied. |
| `apps/admin/src/operational-status-cards.tsx` | Existing read-only status-card home; edit if the final UI plan adds `OfflineStatusCard` here. Not needed for the contract switch alone. |
| `apps/admin/src/i18n.ts` | Existing offline labels at lines 357/833 only describe ASR and route names. Add final observation/unknown/status wording in both catalogs if the final UI plan introduces those labels. |
| `apps/admin/src/i18n.test.ts`, `apps/admin/src/app.test.tsx` | Exercise existing catalog completeness and app mutation/freshness coverage. No explicit offline GET fixture was found in either file; additional tests may be located in the operational-card suite. |

The existing canonical `OFFLINE_PROMPT_TEST_REGISTRY` in
`api/operational_dtos.py` contains **nine** ordered entries: three prompt IDs
(`guest_cloud_stt`, `guest_cloud_reasoning`, `guest_cloud_tts`) × three languages
(`en`, `hi`, `hinglish`), all `guest-1`, with fixed display text. Both concrete TS
fixtures above currently use only one entry; the E2E entry also uses noncanonical
display text. If the new GET requires the exact registry, migrate these fixtures
to all nine entries rather than weakening validation. Presentation metadata does
not grant prompt execution.

No offline GET fixture was found in `tests/e2e/privacy-access.spec.ts`,
`tests/e2e/admin-a11y-localization.spec.ts`, or its normalized route-state text
snapshot. Do not preemptively change those files.

## Preserve and coordinate

Leave `apps/core/src/tuntun_core/api/operational_dtos.py` and its legacy
`OPERATIONAL_ROUTE_DTO_MODELS` intact, including `OfflineCapabilityView`,
`OfflinePromptTestRequest`, `OfflinePromptOptionView`, prompt selection and
presentation registry. Do not remove legacy generated schemas just because
the GET now targets a different model. No POST, prepared mutation envelope,
receipt or authorization policy changes belong to this contract slice.

The runtime owner will separately replace
`bootstrap/owner_read_views.py:126`'s unavailable offline reader. Coordinate its
required source arguments and the unavailable-port expectations in
`tests/unit/api/test_owner_read_composition.py:438` and
`tests/integration/storage/test_owner_read_runtime.py:524`. These are runtime
integration dependencies, not reasons to expand this contract mapping into
initialization/lifecycle design.

## Exact focused commands for implementation owners

Commands below are recommendations only; none ran during this mapping task.
Use the existing environment. Repository-root cwd unless stated otherwise.

```sh
.venv/bin/python -m pytest -q --tb=short tests/contract/test_owner_operational_read_dtos.py tests/contract/test_owner_operational_dtos.py tests/contract/test_owner_api_contract.py tests/contract/test_owner_api_dto_registry.py tests/contract/test_owner_api_openapi.py tests/integration/api/test_owner_app_composition.py

# cwd apps/admin; avoid repository-root Vitest snapshot discovery
node ../../node_modules/vitest/vitest.mjs run src/api/owner-console-client.test.ts src/operational-status-cards.test.tsx src/app.test.tsx src/i18n.test.ts --reporter=dot

# repository root; tsconfig includes E2E and unit-admin fixtures
node node_modules/typescript/bin/tsc --noEmit -p apps/admin/tsconfig.json

.venv/bin/ruff check apps/core/src/tuntun_core/api/operational_read_dtos.py apps/core/src/tuntun_core/api/route_contract.py apps/core/src/tuntun_core/api/owner_reads.py apps/core/src/tuntun_core/api/routes/owner_reads.py tests/contract/test_owner_operational_read_dtos.py tests/contract/test_owner_operational_dtos.py tests/contract/test_owner_api_contract.py tests/integration/api/test_owner_app_composition.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/api/operational_read_dtos.py apps/core/src/tuntun_core/api/route_contract.py apps/core/src/tuntun_core/api/owner_reads.py apps/core/src/tuntun_core/api/routes/owner_reads.py tests/contract/test_owner_operational_read_dtos.py tests/contract/test_owner_operational_dtos.py tests/contract/test_owner_api_contract.py tests/integration/api/test_owner_app_composition.py
env MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/testing/src:packages/privacy_atomic/src .venv/bin/python -m mypy --strict --follow-imports=silent apps/core/src/tuntun_core/api/operational_read_dtos.py apps/core/src/tuntun_core/api/route_contract.py apps/core/src/tuntun_core/api/owner_reads.py apps/core/src/tuntun_core/api/routes/owner_reads.py
node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src/api/owner-console-client.ts apps/admin/src/api/owner-console-client.test.ts apps/admin/src/app.tsx apps/admin/src/operational-status-cards.tsx apps/admin/src/operational-status-cards.test.tsx apps/admin/src/i18n.ts tests/e2e/phase1-management.spec.ts --max-warnings 0
```

Authorized implementation generation, in dependency order:

```sh
.venv/bin/python scripts/generate_openapi.py --write && node apps/admin/node_modules/openapi-typescript/bin/cli.js packages/contracts/openapi/admin-v1.yaml -o apps/admin/src/api/generated/admin-v1.ts
```

Drift checks must use explicit `--check`; omitting it is invalid CLI, not success:

```sh
offline_types_check=$(mktemp /private/tmp/owner-offline-admin-v1.XXXXXX) && .venv/bin/python scripts/generate_openapi.py --check && node apps/admin/node_modules/openapi-typescript/bin/cli.js packages/contracts/openapi/admin-v1.yaml -o "$offline_types_check" && cmp apps/admin/src/api/generated/admin-v1.ts "$offline_types_check"
```

Full console tests/build and combined runtime tests remain root-owned final
gates, not additional work performed by this mapping task.
