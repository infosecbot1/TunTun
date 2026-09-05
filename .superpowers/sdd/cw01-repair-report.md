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
