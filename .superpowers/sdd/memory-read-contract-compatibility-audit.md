# Memory read contract compatibility audit

Read-only audit against `docs/superpowers/specs/2026-09-20-memory-read-contract-design.md` and the named Task 1 selection in `docs/superpowers/plans/2026-09-20-memory-read-contract.md`. No tests, browser, app server, listener, install, network, real-system access, or git writes were performed.

## Required compatibility edits

1. `tests/e2e/memory.spec.ts:25` is the only affected positive fixture found outside the named Task 1 test selection. Its `memory_handle: "memory_opaque_e2e"` violates the published `^memh_v1_[A-Za-z0-9_]+$` handle contract. Replace it with a valid total-length-16..128 value, for example `memh_v1_memory_opaque_e2e`. The list item is already opaque and needs no body/list-shape edit. Do not run Playwright under this task's constraints.

2. Two positive fixtures inside the named selection also need alignment and were reported to the implementer:
   - `apps/admin/src/app.test.tsx:851`: replace `memory_opaque_test` with a valid prefixed handle.
   - `tests/unit/admin/client.test.ts:2322`: replace the 13-character `memh_v1_alpha` used by the unrelated response-status test with a valid 16..128-character handle. Otherwise corrected shared path validation rejects before the asserted response-status branch.

Do not change the intentional negative fixtures `tests/integration/api/test_owner_app_composition.py:1190` (`memh_v1_short`) or the malformed values around `tests/contract/test_owner_api_identity_memory_dtos.py:764-805`; they prove rejection.

## Consumer audit

### `MemoryListView` and body-bearing list constructions

- No body-bearing memory list construction exists outside the named Task 1 tests. `tests/e2e/memory.spec.ts:11-34` constructs an opaque item and remains shape-compatible after the handle correction.
- `apps/core/src/tuntun_core/api/owner_reads.py:92,187-191` only exposes/pass-throughs the `MemoryListView` reader type; it constructs no list and requires no compatibility edit. Its `MemoryBodyView` use at line 335 is the detail reader guard and must remain a two-variant detail contract.
- The named integration suite has empty-list construction at `tests/integration/api/test_owner_app_composition.py:423` and an opaque item construction at lines 1019-1025 (the helper's `memory()` return type/value is `OpaqueAdminMemoryView` at lines 366-397). These remain valid. The new bypass-constructed body-list rejection belongs in that task-owned suite, not elsewhere.

### Five-state memory consent filter

- No additional hard-coded four-state/`maximumItems: 4` consumer was found outside the implementation-owned fields:
  - `apps/core/src/tuntun_core/api/identity_memory_dtos.py:179-182`
  - `apps/admin/src/api/client.ts:191-202`
- `tests/integration/api/test_owner_filtered_read_query_parser.py:93-140` is an external parser consumer. Its existing two-value repeated-query case remains compatible and needs no mandatory edit. For bounded verification, run this test after the DTO bound changes; optionally extend its accepted case to the canonical five values and add a six-value rejection if the named route test does not already exercise the same generic parser path.
- Preserve `states` at four, `sensitivity_bands` at three, and approval enums/bounds. Only memory `consent_health` widens to five.

### Generated-schema dependents

- `packages/contracts/openapi/admin-v1.yaml` and `apps/admin/src/api/generated/admin-v1.ts` must be regenerated together. The generated `MemoryListView.items` must reference only `OpaqueAdminMemoryView`; its `maxItems` must be 100; memory-only enums must include `unavailable`; `MemoryFilter.consent_health.maxItems` must be 5; and the separate `MemoryView` must remain the opaque/body union.
- `tests/contract/test_contract_generators.py:324-374,427-462` generically compares rendered OpenAPI with the committed artifact and resolves local references. No assertion source edit is needed, but its deterministic/rendered-output, nonmutating `--check`, and reference-resolution tests are relevant compatibility verification after regeneration.
- `tests/contract/test_owner_api_dto_registry.py:162-172` explicitly asserts that detail `MemoryView` retains `(OpaqueAdminMemoryView, MemoryBodyView)`. No edit is needed; keep this test as a preservation gate.
- `tests/contract/test_owner_api_contract.py:126-130,296-303` pins route target names only. Route names do not change, so no edit is needed.
- `tests/e2e/memory.spec.ts:3-6,34` derives `MemoryListView` through `ManagementViews`; after regeneration its opaque fixture remains compile-compatible. No cast or local widening should be introduced.

## Exact additional verification (not run here)

These are compatibility checks beyond the named task's focused selection; they do not require browser or listener use:

```sh
.venv/bin/python -m pytest -q \
  tests/integration/api/test_owner_filtered_read_query_parser.py::test_fastapi_memory_parser_accepts_repeated_arrays_and_rejects_comma_joined \
  tests/contract/test_owner_api_dto_registry.py::test_owner_api_aggregate_memory_view_is_explicit_closed_union_not_guessed_class \
  tests/contract/test_contract_generators.py::test_generators_freeze_metadata_exact_models_and_independent_process_determinism \
  tests/contract/test_contract_generators.py::test_generator_process_cli_has_closed_error_codes_and_nonmutating_check \
  tests/contract/test_contract_generators.py::test_every_generated_local_reference_resolves \
  --tb=short
```

The existing admin typecheck remains the non-browser check for `ManagementViews` consumers. Do not add or run an e2e/browser command merely to validate the corrected static e2e fixture.
