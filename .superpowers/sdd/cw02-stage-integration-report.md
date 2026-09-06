# CW02 staging integration report

Date: 2026-09-07
Staging worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-cw02-stage`
Staging branch: `integration/phase1-cw02-stage`
Pre-merge staging head: `cc44b54812b78168bb45e152a12bb41761dac01c`
Approved source branch: `feat/cw02-secure-two-pass-search`
Approved source head / `MERGE_HEAD`: `983d267879489894ba4ceca93bdb7e1266d084d9`

## Inputs reviewed

- `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-integration/.superpowers/sdd/cw02-integration-brief.md`
- `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/cw02-secure-two-pass-search/.superpowers/sdd/cw02-final-rereview-983d267.md`
  - Decision: `APPROVED`
  - Confirmed repair emphasis: subject revocation cancels active search tasks through `ProviderRouteRevocationHandler`; controlled-search composition unregisters active cancellers on failure.
- `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/phase1-integration/docs/superpowers/plans/2026-08-27-tuntun-phase1-controlled-web-execution.md`
- `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/cw02-secure-two-pass-search/.superpowers/sdd/cw02-next-workflow-checkpoint-design.md`

## Merge execution

Command:

```bash
git merge --no-ff --no-commit feat/cw02-secure-two-pass-search
```

The merge was kept open until all conflicts were resolved and staged. `MERGE_HEAD` was verified as `983d267`.

`README.md` was never edited, staged, restored, or otherwise touched. `git diff --cached -- README.md` produced no output.

## Conflict decisions

Resolved conflict files:

- `apps/core/src/tuntun_core/bootstrap/container.py`
  - Preserved integration's Qwen production runtime and acceptance wiring:
    - `Commitment`
    - Qwen keychain/client construction
    - `ProviderRouter`
    - Qwen activation, fallback eligibility, route claim stores, and fallback runtime
    - `AttemptRunner` / `AttemptTemplate`
  - Preserved CW02 controlled-search wiring:
    - `Sensitivity`
    - `LlmUsageUnits`
    - citation inspection dependency surface
    - `ActiveSessionContext` / `ProviderTurnContext`
    - provider review and search capability probes
    - `CloudPreflight`
    - `SearchPrivacyAuthorityPort`
    - `SearchRouteAdapterAuthorizer`
    - `SearchRouteTurnLifecycle`
    - `SqlSearchRouteAuthoritativePrerequisites`
    - `StaticSearchPolicyVersion`
    - controlled-search workflow composition and `_require_controlled_search`
  - Re-sorted the resulting import block with Ruff.

- `apps/core/src/tuntun_core/services/providers/attempts.py`
  - Preserved integration's Qwen fallback fields and flow:
    - `sanitized_input_commitment`
    - `qwen_fallback_claim_id`
    - Qwen fallback route authorization and claim consumption
  - Preserved CW02's authority hardening:
    - authorization request captured before provider I/O
    - route-vs-consumption binding verification
    - exact `turn_id`, `reservation_id`, and `attempt_id` release/settlement scope

- `apps/core/src/tuntun_core/services/search/mode_policy.py`
  - Preserved CW02 async/sync provider-review handling and the typed search-budget context protocol.

- `apps/core/src/tuntun_core/services/search/route_authorization.py`
  - Preserved CW02 dispatch-time authorization and revocation lifecycle:
    - async unit-of-work protocols
    - `require_current_for_dispatch_in_uow`
    - revocation-close reason grouping
    - route-id grouping by subject
    - `SearchRouteTurnLifecycle`
  - Preserved integration budget transport semantics by keeping the distinct `not_claimed` and `claim_begun` transport phases.

- `packages/contracts/fixtures/v1/search.json`
  - Resolved by canonical regeneration.

- `packages/contracts/fixtures/v1/speech.json`
  - Resolved by canonical regeneration.

- `packages/contracts/src/tuntun_contracts/search.py`
  - Preserved CW02 normalized parentless controlled-pass validation.

- `tests/contract/search/test_search_contracts.py`
  - Preserved CW02 validation assertions.

- `tests/contract/test_v1_fixtures.py`
  - Preserved integration's Qwen-expanded contract model counts.

- `tests/contract/test_v1_types_and_ports.py`
  - Preserved integration's Qwen-expanded export/model count assertions.

- `tests/integration/identity/test_subject_revocation_handlers.py`
  - Preserved CW02 active-search cancellation coverage and integration SQL style.

- `tests/integration/providers/test_attempt_runner.py`
  - Preserved both:
    - integration Qwen pre-reservation authorization coverage
    - CW02 mutated-route authorization rejection before provider I/O, with exact release scope

- `tests/integration/search/test_search_route_persistence.py`
  - Preserved CW02 route revocation effects, outbox, turn lifecycle tests, and existing persistence coverage.

- `tests/unit/search/test_route_adapter_authorization.py`
  - Preserved CW02 dispatch-time prerequisite verification and integration-compatible fake prerequisite implementation.

Additional semantic repair during canonical generation:

- `scripts/contract_fixture_builders.py`
  - Added deterministic pattern witnesses for:
    - `^[A-Za-z0-9_-]+$`
    - `/citations/{opaque_id}/inspect?turn_id={uuid}`
  - Reason: canonical fixture rendering failed on `TurnOutput.citation_ids` / `citation_marker_paths` patterns after the merge exposed the CW02 contract model through the integration generator environment.

## Canonical regeneration

Regenerated / checked:

- Contract fixtures:
  - `UV_CACHE_DIR=/private/tmp/cw02-stage-uv-cache TMPDIR=/private/tmp uv run --package tuntun-contracts python scripts/generate_contract_fixtures.py --write`
  - `UV_CACHE_DIR=/private/tmp/cw02-stage-uv-cache TMPDIR=/private/tmp uv run --package tuntun-contracts python scripts/generate_contract_fixtures.py --check`
- JSON schema:
  - `UV_CACHE_DIR=/private/tmp/cw02-stage-uv-cache TMPDIR=/private/tmp uv run --package tuntun-contracts python scripts/generate_schemas.py --write`
  - `UV_CACHE_DIR=/private/tmp/cw02-stage-uv-cache TMPDIR=/private/tmp uv run --package tuntun-contracts python scripts/generate_schemas.py --check`
- OpenAPI:
  - `UV_CACHE_DIR=/private/tmp/cw02-stage-uv-cache TMPDIR=/private/tmp uv run --package tuntun-core python scripts/generate_openapi.py --write`
  - `UV_CACHE_DIR=/private/tmp/cw02-stage-uv-cache TMPDIR=/private/tmp uv run --package tuntun-core python scripts/generate_openapi.py --check`
- Admin OpenAPI TypeScript client:
  - `sh scripts/generate_openapi_client.sh`

All generator checks passed after resolution.

## Verification evidence

Formatting and static checks:

- `UV_CACHE_DIR=/private/tmp/cw02-stage-uv-cache TMPDIR=/private/tmp uv run ruff format --check <staged-python-merge-surface>`
  - Result: `67 files already formatted`
- `UV_CACHE_DIR=/private/tmp/cw02-stage-uv-cache TMPDIR=/private/tmp uv run ruff check <staged-python-merge-surface>`
  - Result: `All checks passed!`
- `UV_CACHE_DIR=/private/tmp/cw02-stage-uv-cache TMPDIR=/private/tmp uv run mypy --strict <affected-production-and-generator-modules>`
  - Result: `Success: no issues found in 37 source files`

Focused Python tests:

- Contracts / generators / provider-route binding:
  - `UV_CACHE_DIR=/private/tmp/cw02-stage-uv-cache TMPDIR=/private/tmp uv run --package tuntun-core --extra simulation pytest tests/contract/search/test_search_contracts.py tests/contract/openai/test_search_request.py tests/contract/openai/test_search_source_mapping.py tests/contract/test_v1_fixtures.py tests/contract/test_v1_types_and_ports.py tests/contract/test_contract_generators.py tests/contract/test_conversation_workflow_adapter.py tests/contract/test_provider_route_binding.py -q`
  - Result: `290 passed, 3 skipped, 1 warning`
- CW02 search / revocation / security:
  - `UV_CACHE_DIR=/private/tmp/cw02-stage-uv-cache TMPDIR=/private/tmp uv run --package tuntun-core --extra simulation pytest tests/integration/search tests/unit/search tests/security/search tests/integration/identity/test_subject_revocation_handlers.py tests/security/test_langgraph_non_ownership.py tests/integration/api/test_guest_bootstrap.py -q`
  - Result: `476 passed, 2 warnings`
- Qwen provider fallback / runtime / acceptance:
  - `UV_CACHE_DIR=/private/tmp/cw02-stage-uv-cache TMPDIR=/private/tmp uv run --package tuntun-core --extra simulation pytest tests/integration/providers/test_attempt_runner.py tests/integration/providers/test_usage_receipt_repository.py tests/integration/providers/test_gateway_runtime_wiring.py tests/integration/providers/test_failover.py tests/integration/providers/test_route_authorization_once.py tests/unit/providers/test_gateway_ordering.py tests/unit/providers/test_reasoning_wire.py tests/acceptance/test_bilingual_personas.py tests/acceptance/test_bilingual_score_report.py tests/acceptance/test_child_safety_corpus.py tests/acceptance/test_qwen_gate.py tests/acceptance/test_phase1_corpus_manifest.py tests/acceptance/test_evaluator_calibration.py -q`
  - Result: `365 passed, 1 skipped, 2 warnings`
- Additional budget / container wiring:
  - `UV_CACHE_DIR=/private/tmp/cw02-stage-uv-cache TMPDIR=/private/tmp uv run --package tuntun-core --extra simulation pytest tests/integration/identity/test_production_container_wiring.py tests/unit/budget/test_pricing.py -q`
  - Result: `43 passed, 2 warnings`
- Additional Qwen pricing / budget contract:
  - `UV_CACHE_DIR=/private/tmp/cw02-stage-uv-cache TMPDIR=/private/tmp uv run --package tuntun-core --extra simulation pytest tests/security/test_qwen_endpoint_pricing.py tests/contract/test_budget_port.py -q`
  - Result: `76 passed, 1 warning`

Focused Python tests total: 1,250 passed, 4 skipped.

Admin checks:

- `pnpm --filter @tuntun/admin typecheck`
  - Result: passed (`tsc --noEmit`)
- `pnpm --filter @tuntun/admin lint`
  - Result: passed (`--max-warnings 0`)

Private data:

- Direct staged-path scan was stopped after it spent several minutes in per-path git snapshotting with no finding output.
- Bounded temp-copy scan over the staged path set:
  - `env UV_CACHE_DIR=/private/tmp/cw02-stage-uv-cache TMPDIR=/private/tmp uv run python scripts/verify_private_data.py /private/tmp/cw02-stage-private-scan.*`
  - Result: `private-data scan: PASS`

Repository checks performed before this report:

- `rg -n "<<<<<<<|=======|>>>>>>>" apps/core/src packages/contracts packages/testing tests scripts apps/admin/src .superpowers/sdd`
  - Result: no conflict markers
- `git diff --cached -- README.md`
  - Result: no output
- `git diff --cached --stat`
  - Result before this report: `74 files changed, 18161 insertions(+), 79 deletions(-)`

## Notes / residual risks

- No broad root test suite was run, per instruction.
- `LangChainPendingDeprecationWarning` and `PytestAssertRewriteWarning` appeared in focused pytest output; both were pre-existing/environmental warnings, not failures.
- The pytest invocation required `uv run --package tuntun-core --extra simulation` because root `uv run pytest` does not install the local `tuntun-testing` workspace package by default.
