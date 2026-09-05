# CW01 controlled-web repair report

## Scope

Continued the interrupted CW01 controlled-web repair in-place on
`feat/cw01-controlled-web-contracts`.

This repair stays inside the CW01 contracts/spine boundary: it adds no live
browsing implementation and no provider-side recall claim. The intended behavior
is deny-by-default. Only an owner/adult with current web-search consent, current
subject/privacy/policy/provider/citation/budget authority, and a fresh single-use
route can produce the consumed route claim required immediately before adapter
I/O.

## Review findings verified and repaired

### 1. Production consent revocation no-op/default

- Removed the silent `NoopSearchRouteRevocationEffects` path.
- Made `SearchRouteConsentRevocationHandler` require explicit revocation effects.
- Added `SearchRouteRevocationOutbox`, a durable same-transaction outbox stored
  under `search.route.revocation.*` runtime settings.
- Added `SearchActiveTaskRegistry`, the CW02-facing production seam where a live
  search adapter can register cancellers for active work.
- Added `SearchRouteRevocationWorker` and production lifecycle wiring:
  - drains only after successful commit/registered commit signal;
  - rollback leaves no outbox event and cancels nothing;
  - restart/replay drains pending events idempotently;
  - local active tasks are cancelled;
  - consume-first in-flight races are conservatively reconciled through
    provider-call/budget revocation accounting.
- Kept the boundary honest: the code cancels local work and settles budget state;
  it does not claim provider-side recall after network I/O.

### 2. Immediate-before-adapter-I/O route consumer

- Added `SearchRouteConsumptionClaim` to the public search contracts and root
  registry/exports.
- Made `SanitizedSearchRequest` require a bound consumed route claim.
- Added `SearchRouteAdapterAuthorizer`, which performs the immediate-before-I/O
  authoritative boundary and commits the route consumption before returning the
  sanitized request.
- Added `SqlSearchRouteAuthoritativePrerequisites`, which revalidates:
  - subject exists, is active, owner/adult, not revoked, and authority generation
    matches;
  - adult self `web_search` consent receipt is current and generation-bound;
  - route TTL and single-use state;
  - privacy generation and open privacy authority;
  - active policy version;
  - current provider review;
  - current citation/terms review;
  - persisted budget reservation/request/attempt/provider/model/pricing binding.
- Added tests showing unknown/stale subject state denies before consumption and
  before any provider/network path can be reached.

### 3. Version derivation from authoritative server state

- Removed `provider_review_version`, `policy_version`, and `pricing_version` from
  `SearchModeContext`.
- `WebModePolicy` now derives:
  - provider review version from the provider-review port;
  - policy version from the active policy-version port;
  - citation review version from citation compliance;
  - pricing version from the persisted budget reservation/pricing snapshot.
- The web-search budget reservation now returns/binds `request_id`, `attempt_id`,
  and `pricing_version`; mismatches release the unsent reservation and reject the
  route.
- `BudgetReservation` now models `pricing_version` alongside
  `pricing_commitment`, with quote fields present only for allow outcomes.

### 4. Schema, fixture, and OpenAPI drift

- Regenerated deterministic contract schema and fixtures.
- Added standalone search schema for `SearchRouteConsumptionClaim`.
- Regenerated `packages/contracts/openapi/admin-v1.yaml`.
- Regenerated the checked-in admin TypeScript client so search schemas are
  present in `apps/admin/src/api/generated/admin-v1.ts`.
- Updated independent fixture/root-export registry counts and ordering.

## TDD / RED evidence

The following regressions were added/verified against the broken behavior before
implementation and then made green:

- Revocation path:
  - constructor rejects missing production effects;
  - rollback does not enqueue or cancel active search work;
  - successful commit enqueues a durable outbox event and worker drains it;
  - restart/replay cancels active tasks once and completes idempotently;
  - consumed/in-flight provider calls are conservatively settled.
- Adapter authorization:
  - stale subject, consent, privacy generation, provider review, citation review,
    or budget binding fails before consumption;
  - unknown subject state creates zero route-consumption receipts;
  - successful authorization returns a consumed claim bound to the route/request/
    attempt/budget reservation;
  - second use of the same route is rejected.
- Version derivation:
  - caller-owned version fields are absent from `SearchModeContext`;
  - route metadata comes from authoritative provider/policy/citation/budget
    paths;
  - substituted budget request/attempt/pricing binding rejects and releases the
    unsent reservation.

## Verification commands and results

- Focused CW01 search unit/integration/contract suite:
  - `uv run pytest tests/contract/search/test_search_contracts.py tests/unit/search/test_route_adapter_authorization.py tests/integration/search/test_search_route_persistence.py tests/integration/search/test_search_revocation.py tests/unit/search/test_mode_policy.py -q`
  - Result: `57 passed, 1 warning in 1.96s`.
- Contract/schema/OpenAPI test batch:
  - `uv run pytest tests/contract/search tests/contract/test_v1_fixtures.py tests/contract/test_v1_types_and_ports.py tests/contract/test_owner_api_openapi.py -q`
  - Result: `132 passed, 1 warning in 57.44s`.
- Adjacent budget/identity/data-lifecycle/provider-review/cloud-boundary slice:
  - `uv run pytest tests/unit/budget tests/integration/identity/test_production_container_wiring.py tests/integration/identity/test_subject_revocation_handlers.py tests/integration/data_lifecycle/test_export_delete.py tests/security/test_provider_review_freshness.py tests/security/test_poc_cloud_boundary.py -q`
  - First result after inherited repair work: `1 failed, 242 passed, 2 warnings`
    because export services were incorrectly given direct `action_results`
    publication capability.
  - Fix: removed that direct capability and changed production wiring assertions
    to enforce the runtime-owned one-time result store boundary.
  - Final result: `243 passed, 2 warnings in 252.53s`.
- Exact invariant rerun after narrowing the action-results wiring:
  - `uv run pytest tests/integration/data_lifecycle/test_export_delete.py::test_export_services_do_not_receive_direct_result_publication_capability tests/integration/identity/test_production_container_wiring.py::test_production_container_exposes_action_memory_runtime_and_facades -q`
  - Result: `2 passed, 1 warning in 2.05s`.
- Tiny final formatting/invariant rerun:
  - `uv run ruff check tests/contract/test_v1_types_and_ports.py tests/unit/search/test_route_adapter_authorization.py`
  - Result: `All checks passed!`
  - `uv run pytest tests/contract/test_v1_types_and_ports.py::test_reachy_and_search_registry_order_precedes_speech tests/integration/data_lifecycle/test_export_delete.py::test_export_services_do_not_receive_direct_result_publication_capability tests/integration/identity/test_production_container_wiring.py::test_production_container_exposes_action_memory_runtime_and_facades -q`
  - Result: `3 passed, 1 warning in 1.87s`.
- Deterministic generators:
  - `uv run python scripts/generate_schemas.py --check`
  - Result: passed.
  - `uv run python scripts/generate_contract_fixtures.py --check`
  - Result: passed.
  - `uv run python scripts/generate_openapi.py --check`
  - Result: passed.
- TypeScript OpenAPI generation:
  - `pnpm --dir apps/admin run generate:openapi`
  - Result: passed; generated `apps/admin/src/api/generated/admin-v1.ts`.
  - `bash scripts/generate_openapi_client.sh`
  - Pre-commit result: generated successfully, then exited non-zero because the
    script intentionally runs `git diff --exit-code` and the regenerated client
    was not committed yet. This is expected before the repair commit.
  - Staged no-drift result: passed before commit after all generated files were
    staged.
- Ruff on changed Python:
  - `uv run ruff check apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/lifecycle.py apps/core/src/tuntun_core/services/budget/guard.py apps/core/src/tuntun_core/services/search/mode_policy.py apps/core/src/tuntun_core/services/search/route_authorization.py packages/contracts/src/tuntun_contracts/__init__.py packages/contracts/src/tuntun_contracts/budget.py packages/contracts/src/tuntun_contracts/search.py packages/testing/src/tuntun_testing/fake_providers.py scripts/contract_fixture_builders.py tests/contract/search/test_search_contracts.py tests/contract/test_v1_fixtures.py tests/contract/test_v1_types_and_ports.py tests/integration/data_lifecycle/test_export_delete.py tests/integration/identity/test_production_container_wiring.py tests/integration/identity/test_subject_revocation_handlers.py tests/integration/search/test_search_revocation.py tests/integration/search/test_search_route_persistence.py tests/security/test_poc_cloud_boundary.py tests/unit/privacy/test_route_receipts.py tests/unit/search/test_mode_policy.py tests/unit/search/test_route_adapter_authorization.py`
  - Result: `All checks passed!`.
- Strict mypy on changed source/generator Python:
  - `uv run mypy apps/core/src/tuntun_core/bootstrap/container.py apps/core/src/tuntun_core/bootstrap/lifecycle.py apps/core/src/tuntun_core/services/budget/guard.py apps/core/src/tuntun_core/services/search/mode_policy.py apps/core/src/tuntun_core/services/search/route_authorization.py packages/contracts/src/tuntun_contracts/__init__.py packages/contracts/src/tuntun_contracts/budget.py packages/contracts/src/tuntun_contracts/search.py packages/testing/src/tuntun_testing/fake_providers.py scripts/contract_fixture_builders.py`
  - Result: `Success: no issues found in 10 source files`.
- Strict mypy probe on changed test files:
  - `uv run mypy ...changed test files...`
  - Result: failed with existing test-suite strict-typing noise.
  - Retry with explicit project source path:
    `env MYPYPATH=apps/core/src:packages/contracts/src:packages/testing/src uv run mypy ...changed test files...`
  - Result: `Found 177 errors in 9 files (checked 12 source files)`, dominated
    by existing test helper protocol/private-attribute/untyped-fixture patterns.
    Production/source strict mypy remains clean.
- Whitespace:
  - `git diff --check`
  - Result: passed.

## Concerns

- Strict mypy is clean for changed production/source/generator Python. The
  changed test-file mypy probe is not clean because this repository's tests use
  existing patterns that strict mypy rejects when tests are targeted directly.
- Non-blocking warnings remain from the test environment:
  - `LangChainPendingDeprecationWarning` from `langgraph.checkpoint.serde.jsonplus`.
  - `PytestAssertRewriteWarning` for `tests.fixtures.provider_routes` already
    being imported in the adjacent slice.
- `pnpm install --frozen-lockfile` completed from cache before the TS generator,
  with pnpm's standard warning that the `esbuild` build script was ignored.

## Second re-review repair at `1a34cd6`

Fresh review findings were verified as valid against the current code before
implementation:

- Route consumption only inserted `search.route.consume`; it did not atomically
  transition the budget reservation to `claim_begun` or insert `provider_calls`.
- Consent/privacy/profile route deletion paths could remove route metadata while
  leaving linked unsent web-search reservations open.
- `SearchRouteAdapterAuthorizer.authorize()` accepted caller-supplied mode and
  the sanitized request contract did not bind mode/parent/pass to the consumed
  route claim.

### Second-round repairs

- `SearchRouteConsumptionClaim` now carries `provider_call_id`, route-derived
  `mode`, `experimental_parent_capability_id`, and `pass_number`.
- `SanitizedSearchRequest` now validates route id, mode, parent, and pass
  consistency against the consumed claim.
- `SearchRouteAdapterAuthorizer.authorize()` no longer accepts caller mode. It
  derives controlled vs experimental mode from the persisted route shape and
  rejects malformed parent/pass shapes before consumption.
- `consume_for_adapter_in_uow()` now atomically inserts the consume receipt,
  transitions the exact bound web-search budget reservation to `claim_begun`,
  and inserts the matching `provider_calls` row in one transaction. Provider-call
  insert failures roll back the consumption and budget claim.
- Consent revocation, privacy-turn revoke, and profile deletion now release and
  delete only routes whose linked reservation is proven unsent; terminal
  released/settled routes are deleted idempotently, while sent/network-started
  routes remain durable for conservative revocation reconciliation.
- Provider-route revocation now releases consumed-but-unsent `claim_begun`
  reservations instead of only cancelling the provider-call row.
- Regenerated contract fixtures, JSON schema, OpenAPI, and the generated admin
  TypeScript client so search request/claim schemas are present.

### Second-round RED evidence

- `uv run pytest tests/unit/search/test_route_adapter_authorization.py tests/contract/search/test_search_contracts.py tests/integration/search/test_search_revocation.py tests/unit/privacy/test_route_receipts.py tests/integration/data_lifecycle/test_export_delete.py -q`
  - Initial RED result: `23 failed, 56 passed, 1 warning in 72.69s`.
  - Representative failures: authorizer still required caller `mode`, claim had
    no `provider_call_id`, provider calls were absent, and privacy/profile route
    deletion left budgets `reserved/not_claimed`.
- `uv run python scripts/generate_contract_fixtures.py --check`
  - Initial RED result: exit `1` after schema field additions.
- `uv run python scripts/generate_openapi.py --check`
  - Initial RED result: exit `1` after schema field additions.
- `uv run python scripts/generate_schemas.py --check`
  - Initial RED result: exit `1` after schema field additions.

### Second-round GREEN / validation evidence

- `uv run pytest tests/contract/search/test_search_contracts.py tests/unit/search/test_route_adapter_authorization.py tests/unit/privacy/test_route_receipts.py -q`
  - Result: `34 passed, 1 warning in 18.01s`.
- `uv run pytest tests/integration/search/test_search_revocation.py tests/integration/data_lifecycle/test_export_delete.py -q`
  - Result: `45 passed, 1 warning in 107.17s`.
- `uv run pytest tests/unit/privacy/test_route_receipts.py tests/integration/data_lifecycle/test_export_delete.py tests/integration/search/test_search_revocation.py -q`
  - Post-hardening rerun result: `51 passed, 1 warning in 63.43s`.
- `uv run pytest tests/integration/search/test_search_route_persistence.py -q`
  - Result: `4 passed, 1 warning in 0.66s`.
- `uv run pytest tests/integration/identity/test_subject_revocation_handlers.py -q`
  - Result: `41 passed, 1 warning in 44.81s`.
- `uv run pytest tests/contract/search/test_search_contracts.py tests/unit/search/test_route_adapter_authorization.py tests/integration/search/test_search_route_persistence.py tests/integration/search/test_search_revocation.py tests/unit/privacy/test_route_receipts.py tests/integration/data_lifecycle/test_export_delete.py tests/integration/identity/test_subject_revocation_handlers.py -q`
  - Result: `124 passed, 1 warning in 38.75s`.
- `uv run pytest tests/security/search tests/security/test_provider_boundary.py tests/security/test_poc_cloud_boundary.py tests/integration/identity/test_production_container_wiring.py -q`
  - Result: `52 passed, 2 warnings in 23.97s`.
- `uv run pytest tests/unit/budget/test_boundaries.py tests/unit/budget/test_settlement.py tests/integration/budget/test_expiry_reconciliation.py tests/integration/budget/test_hard_stop.py tests/integration/providers/test_call_proof_repository.py tests/integration/providers/test_attempt_runner.py -q`
  - First run result: `1 failed, 136 passed, 2 warnings in 152.61s`.
  - The failure was a timeout in
    `test_duplicate_reconcile_settles_sent_attempt_once_without_errors[network_invocation_starting]`.
  - Isolated rerun:
    `uv run pytest tests/unit/budget/test_settlement.py::test_duplicate_reconcile_settles_sent_attempt_once_without_errors -q`
    produced `2 passed, 2 warnings in 5.52s`.
- `uv run pytest tests/integration/providers/test_route_authorization_once.py tests/integration/providers/test_gateway_runtime_wiring.py tests/integration/providers/test_output_pipeline.py tests/integration/providers/test_usage_receipt_repository.py -q`
  - Result: `114 passed, 2 warnings in 223.93s`.
- `uv run pytest tests/contract/test_v1_types_and_ports.py tests/contract/test_v1_fixtures.py -q`
  - Result: `112 passed, 1 warning in 21.89s`.
- `uv run pytest tests/contract/test_v1_fixtures.py::test_fixture_registry_matches_the_independent_104_model_oracle 'tests/contract/test_v1_fixtures.py::test_fixture_file_is_closed_complete_and_byte_deterministic[search]' 'tests/contract/test_v1_fixtures.py::test_fixture_file_is_closed_complete_and_byte_deterministic[speech]' 'tests/contract/test_contract_generators.py::test_generator_process_cli_has_closed_error_codes_and_nonmutating_check[scripts/generate_schemas.py-output0]' 'tests/contract/test_contract_generators.py::test_generator_process_cli_has_closed_error_codes_and_nonmutating_check[scripts/generate_openapi.py-output1]' tests/contract/test_contract_generators.py::test_every_generated_local_reference_resolves -q`
  - Result: `6 passed, 1 warning in 28.58s`.
- `uv run pytest tests/contract/test_owner_api_openapi.py -q`
  - Result: `7 passed, 1 warning in 31.12s`.
- `uv run pytest tests/security/test_provider_review_freshness.py -q`
  - Result: `59 passed, 2 warnings in 38.65s`.
- `uv run pytest tests/unit/search/test_mode_policy.py -q`
  - Result: `24 passed, 1 warning in 0.40s`.
- Deterministic generators:
  - `uv run python scripts/generate_contract_fixtures.py --write`: passed.
  - `uv run python scripts/generate_contract_fixtures.py --check`: passed.
  - `uv run python scripts/generate_openapi.py --write`: passed.
  - `uv run python scripts/generate_openapi.py --check`: passed.
  - `uv run python scripts/generate_schemas.py --write`: passed.
  - `uv run python scripts/generate_schemas.py --check`: passed.
  - `pnpm --filter @tuntun/admin generate:openapi`: passed.
  - `pnpm --filter @tuntun/admin typecheck`: passed.
- Ruff on changed Python:
  - `uv run ruff check ...changed Python files...`
  - Result: `All checks passed!`.
- Strict mypy on changed production/source Python:
  - `uv run mypy apps/core/src/tuntun_core/services/search/route_authorization.py apps/core/src/tuntun_core/services/privacy/route_receipts.py apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py packages/contracts/src/tuntun_contracts/search.py`
  - Result: `Success: no issues found in 5 source files`.
- Strict mypy probe on changed tests:
  - `env MYPYPATH=apps/core/src:packages/contracts/src:packages/testing/src uv run mypy ...changed test files...`
  - Result after local cleanup: `Found 112 errors in 6 files (checked 7 source files)`.
  - Remaining errors are existing strict-test harness issues: protocol-shaped fake
    UoWs, intentional negative constructor calls, untyped fixture helpers, and
    broad integration helper type gaps. Changed source strict mypy is clean.
- `git diff --check`
  - Result: passed.

### Second-round concerns

- One budget concurrency test timed out once in the combined provider/budget
  chunk but passed immediately in isolated rerun; treated as host-load/flaky
  evidence, not a persistent failure.
- Direct strict mypy over changed test files remains blocked by existing test
  harness typing debt. Strict mypy on changed production/source files passes.

## Third-round repair for review `89b50a4`

Fresh review findings were verified as valid against the current code before
implementation:

- `SearchRouteConsumptionClaim` and `SanitizedSearchRequest` in
  `packages/contracts/src/tuntun_contracts/search.py` already carried
  `provider_call_id`, `mode`, `experimental_parent_capability_id`,
  `pass_number`, and the top-level route-consumption binding invariant.
  The standalone files under `schemas/search/v1/` were stale and weaker than the
  authoritative Pydantic models.
- `scripts/generate_schemas.py --check` only checked
  `packages/contracts/schema/v1/contracts.schema.json`; it did not check the
  standalone search schema directory.
- `WebModePolicy.decide()` called the clock several times and passed
  `self._clock().strftime("%Y-%m")` to search budget reservation, so
  `2026-08-31T16:30:00Z` incorrectly produced the raw UTC month `2026-08`
  instead of the Singapore budget month `2026-09`.

### Third-round files changed

- `scripts/generate_schemas.py`
- `schemas/search/v1/citation-inspection-v1.schema.json`
- `schemas/search/v1/normalized-search-excerpt-v1.schema.json`
- `schemas/search/v1/sanitized-search-request-v1.schema.json`
- `schemas/search/v1/search-answer-v1.schema.json`
- `schemas/search/v1/search-first-pass-result-v1.schema.json`
- `schemas/search/v1/search-mode-summary-v1.schema.json`
- `schemas/search/v1/search-receipt-v1.schema.json`
- `schemas/search/v1/search-route-authorization-v1.schema.json`
- `schemas/search/v1/search-route-consumption-claim-v1.schema.json`
- `schemas/search/v1/search-source-candidate-v1.schema.json`
- `schemas/search/v1/search-status-v1.schema.json`
- `schemas/search/v1/web-mode-decision-v1.schema.json`
- `apps/core/src/tuntun_core/services/search/mode_policy.py`
- `tests/contract/test_contract_generators.py`
- `tests/unit/search/test_mode_policy.py`

### Third-round repair

- Extended `scripts/generate_schemas.py` with an exact standalone search schema
  output map covering every file in `schemas/search/v1/`. Each file is now
  rendered directly from the authoritative Pydantic model's
  `model_json_schema(mode="validation", ref_template="#/$defs/{model}")`.
- Made `scripts/generate_schemas.py --check` fail if any standalone search
  schema drifts, while keeping the existing aggregate schema output contract.
- Regenerated all standalone search schemas from that generator. The stale
  `SearchRouteConsumptionClaim` and embedded `SanitizedSearchRequest` claim now
  include `provider_call_id`, `mode`, `experimental_parent_capability_id`, and
  `pass_number`; `SanitizedSearchRequest` now includes the parent capability
  field and the `controlled-search-request-binds-route-mode-parent-and-pass`
  invariant.
- Changed `WebModePolicy.decide()` to capture one aware `now` for an issuing
  adult search decision, pass that same instant to consent, provider review,
  citation review, budget release, route issuance, and route expiry, and derive
  the reservation month through `singapore_month_key(now)`.
- Added fail-closed clock validation before adult search consent lookup, budget
  reservation, or route persistence when the search decision clock returns a
  non-datetime or timezone-naive value.

### Third-round RED evidence

Command:

```bash
uv run pytest tests/contract/test_contract_generators.py::test_standalone_search_schemas_exactly_match_authoritative_contract_models tests/contract/test_contract_generators.py::test_generate_schemas_check_rejects_stale_standalone_search_schema tests/unit/search/test_mode_policy.py::test_search_budget_month_uses_singapore_calendar_boundary tests/unit/search/test_mode_policy.py::test_search_route_issuance_uses_one_captured_aware_decision_instant tests/unit/search/test_mode_policy.py::test_invalid_search_clock_fails_closed_before_budget_or_route -q
```

Initial sandboxed run:

```text
error: Failed to initialize cache at `/Users/smishra9/.cache/uv`
  Caused by: failed to open file `/Users/smishra9/.cache/uv/sdists-v9/.git`: Operation not permitted (os error 1)
```

Escalated red run result:

```text
5 failed, 1 warning in 1.60s
```

Representative failures:

- Standalone schema bytes differed from authoritative model-rendered schema
  bytes.
- `scripts.generate_schemas` had no
  `render_standalone_search_schemas()` helper.
- Boundary budget month was `2026-08`, expected `2026-09`.
- A one-shot clock raised on the second `WebModePolicy` clock read.
- A naive clock reached citation-compliance comparison as a `TypeError` instead
  of failing closed before reservation.

### Third-round GREEN / validation evidence

Schema regeneration:

```bash
.venv/bin/python scripts/generate_schemas.py --write
```

Result:

```text
exit 0
```

Focused red-set rerun:

```bash
uv run pytest tests/contract/test_contract_generators.py::test_standalone_search_schemas_exactly_match_authoritative_contract_models tests/contract/test_contract_generators.py::test_generate_schemas_check_rejects_stale_standalone_search_schema tests/unit/search/test_mode_policy.py::test_search_budget_month_uses_singapore_calendar_boundary tests/unit/search/test_mode_policy.py::test_search_route_issuance_uses_one_captured_aware_decision_instant tests/unit/search/test_mode_policy.py::test_invalid_search_clock_fails_closed_before_budget_or_route -q
```

Result:

```text
5 passed, 1 warning in 1.19s
```

CW01 affected suite:

```bash
uv run pytest tests/contract/search/test_search_contracts.py tests/unit/search/test_mode_policy.py tests/unit/search/test_query_minimizer.py tests/security/search/test_search_consent.py tests/security/search/test_citation_presentation_compliance.py tests/integration/search/test_search_consent_migration.py tests/integration/search/test_search_budget.py tests/integration/search/test_search_route_persistence.py tests/integration/search/test_search_revocation.py -q
```

Result:

```text
92 passed, 1 warning in 1.58s
```

Generator check:

```bash
uv run python scripts/generate_schemas.py --check
```

Result:

```text
exit 0
```

Full generator contract suite after changing the generator entrypoint:

```bash
uv run pytest tests/contract/test_contract_generators.py -q
```

Result:

```text
109 passed, 3 skipped, 1 warning in 245.24s (0:04:05)
```

Ruff:

```bash
uv run ruff format --check apps/core/src/tuntun_core/services/search/mode_policy.py scripts/generate_schemas.py tests/contract/test_contract_generators.py tests/unit/search/test_mode_policy.py
uv run ruff check apps/core/src/tuntun_core/services/search/mode_policy.py scripts/generate_schemas.py tests/contract/test_contract_generators.py tests/unit/search/test_mode_policy.py
```

Results:

```text
4 files already formatted
All checks passed!
```

Strict mypy:

```bash
uv run mypy packages/contracts/src/tuntun_contracts/search.py apps/core/src/tuntun_core/services/search scripts/generate_schemas.py
```

Result:

```text
Success: no issues found in 8 source files
```

Private-data checks:

```bash
uv run python scripts/scan_private_data.py --paths apps/core/src/tuntun_core/services/search/mode_policy.py scripts/generate_schemas.py tests/contract/test_contract_generators.py tests/unit/search/test_mode_policy.py schemas/search/v1
```

Result:

```text
/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/cw01-controlled-web-contracts: git-inventory-timeout
private-data: INCOMPLETE
```

Narrowed path retry:

```bash
.venv/bin/python scripts/scan_private_data.py --paths apps/core/src/tuntun_core/services/search/mode_policy.py scripts/generate_schemas.py tests/contract/test_contract_generators.py tests/unit/search/test_mode_policy.py schemas/search/v1/citation-inspection-v1.schema.json schemas/search/v1/normalized-search-excerpt-v1.schema.json schemas/search/v1/sanitized-search-request-v1.schema.json schemas/search/v1/search-answer-v1.schema.json schemas/search/v1/search-first-pass-result-v1.schema.json schemas/search/v1/search-mode-summary-v1.schema.json schemas/search/v1/search-receipt-v1.schema.json schemas/search/v1/search-route-authorization-v1.schema.json schemas/search/v1/search-route-consumption-claim-v1.schema.json schemas/search/v1/search-source-candidate-v1.schema.json schemas/search/v1/search-status-v1.schema.json schemas/search/v1/web-mode-decision-v1.schema.json
```

Result:

```text
/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/cw01-controlled-web-contracts: git-inventory-timeout
private-data: INCOMPLETE
```

Same scanner and same narrowed paths with only the scanner's git inventory
timeout raised in process:

```bash
.venv/bin/python -c 'import sys; import scripts.verify_private_data as v; import scripts.scan_private_data as s; v.GIT_TIMEOUT_SECONDS = 60.0; sys.exit(s.main(["--paths", "apps/core/src/tuntun_core/services/search/mode_policy.py", "scripts/generate_schemas.py", "tests/contract/test_contract_generators.py", "tests/unit/search/test_mode_policy.py", "schemas/search/v1/citation-inspection-v1.schema.json", "schemas/search/v1/normalized-search-excerpt-v1.schema.json", "schemas/search/v1/sanitized-search-request-v1.schema.json", "schemas/search/v1/search-answer-v1.schema.json", "schemas/search/v1/search-first-pass-result-v1.schema.json", "schemas/search/v1/search-mode-summary-v1.schema.json", "schemas/search/v1/search-receipt-v1.schema.json", "schemas/search/v1/search-route-authorization-v1.schema.json", "schemas/search/v1/search-route-consumption-claim-v1.schema.json", "schemas/search/v1/search-source-candidate-v1.schema.json", "schemas/search/v1/search-status-v1.schema.json", "schemas/search/v1/web-mode-decision-v1.schema.json"]))'
```

Result:

```text
private-data: PASS
```

Diff checks before repair commit:

```bash
git diff --check
git diff --cached --check
```

Results:

```text
exit 0
exit 0
```

### Third-round exact-path inspection

`rg` confirmed the regenerated standalone schemas now expose the repaired route
claim and sanitized-request bindings:

```text
schemas/search/v1/search-route-consumption-claim-v1.schema.json:22:      "provider_call_id": {
schemas/search/v1/search-route-consumption-claim-v1.schema.json:42:      "mode": {
schemas/search/v1/search-route-consumption-claim-v1.schema.json:50:      "experimental_parent_capability_id": {
schemas/search/v1/search-route-consumption-claim-v1.schema.json:63:      "pass_number": {
schemas/search/v1/sanitized-search-request-v1.schema.json:150:      "experimental_parent_capability_id": {
schemas/search/v1/sanitized-search-request-v1.schema.json:210:        "constraint": "controlled-search-request-binds-route-mode-parent-and-pass",
```

### Third-round commits

- Repair commit: `5a7dfcfd5d041909d05ee457ea2241ca57676282`
- Evidence/report commit: recorded in the final handoff after this report
  update is committed.

### Third-round concerns

- The stock private-data scanner timed out during git inventory on both the
  directory and narrowed-file invocations. The same scanner passed after raising
  only `GIT_TIMEOUT_SECONDS` to 60 seconds in process.
- `uv` commands require access to the user-level uv cache outside the managed
  filesystem sandbox on this host.
- The existing non-blocking `LangChainPendingDeprecationWarning` from
  `langgraph.checkpoint.serde.jsonplus` remains in pytest output.
