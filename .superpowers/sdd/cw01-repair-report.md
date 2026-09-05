# CW01 Controlled Web Repair Report

## Scope

Continued the interrupted CW01 controlled-web repair in-place on branch
`feat/cw01-controlled-web-contracts`, preserving the existing uncommitted repair work.

CW01 remains a contracts/spine implementation only: no live browser or live web-search provider
adapter was added. The implemented behavior is deny-by-default and limited to one bounded,
production-reviewed controlled-web route.

## Findings verified and repaired

- Production BudgetGuard/web-purpose route:
  - Verified the budget guard did not previously recognize `web_search` as an activated purpose
    in the same production prerequisite path as cloud routes.
  - Repaired category/purpose mapping so web-search reservations require current activation and
    matching reservation ownership.
- Provider terms/review path:
  - Verified web search now uses the production provider-review/current-review path for
    `("web_search", "gpt-5.6-sol")`.
  - Kept provider review hard-limit and drift checks production-backed rather than fixture-only.
- Unknown identity state:
  - Repaired search consent authorization to allow only exact `identity_state == "identified"`
    with an owner/adult profile and non-null subject id.
  - Child, Guest, null subject, and unknown/stale/conflicting states deny before consent/provider
    work.
- Expiry/revocation cleanup and active work:
  - Added consume-time expiry/clock-boundary checks for search route authorizations.
  - Retained consumed search route metadata so active provider calls can still be reconciled and
    conservatively settled after revocation.
  - Wired subject authority revocation to invalidate search routes alongside cloud provider routes.
  - Added the CW01 active-search cancellation/conservative-settlement seam; production keeps the
    no-op default because CW01 intentionally has no live web adapter.
  - Extended privacy turn cleanup and profile deletion cleanup to delete matching unconsumed search
    route settings.
- Reservation orphaning:
  - Repaired the web mode policy so if route persistence fails after budget reservation, the
    unsent web-search reservation is released with a transport proof before the failure is
    propagated.
- Reservation/persistence/finalization atomicity:
  - Added exact replay-safe route persistence.
  - Fixed SQLAlchemy row comparison in route persistence/consume checks.
  - Kept route metadata after consume and made second consume fail through the idempotency receipt.
  - Fixed search route persistence/consume SQL timestamps to use canonical UTC storage strings.
- Controlled one-pass/source/parent invariants:
  - Added validators and generated schema extensions for controlled search request, mode decision,
    and receipt invariants.
  - Locked controlled mode to one parentless pass, pass cap 1, and source cap 8.
- Root export/fixture registry:
  - Added deterministic search fixture generation and root exports.
  - Updated the registry count/order assertions to include the new search contract slice before
    speech contracts.

## RED/GREEN evidence

- RED regression run:
  - `.venv/bin/python -m pytest tests/integration/search/test_search_route_persistence.py::test_route_attempt_survives_restart_and_drives_consume_provider_and_settlement tests/integration/identity/test_subject_revocation_handlers.py::test_sql_provider_revocation_uses_consumed_search_route_metadata_to_settle_active_call -q`
  - Result before production fixes: 2 failed.
  - Exposed duplicate route persistence not being replay-safe and real SQL budget/route persistence
    failures.
- GREEN regression run:
  - Same command.
  - Result after fixes: 2 passed, 1 warning.
- Focused registry/regression check:
  - `.venv/bin/python -m pytest tests/contract/test_v1_types_and_ports.py::test_root_exports_registry_and_public_type_families_are_exact tests/contract/test_v1_types_and_ports.py::test_reachy_and_search_registry_order_precedes_speech tests/integration/search/test_search_route_persistence.py::test_route_attempt_survives_restart_and_drives_consume_provider_and_settlement tests/integration/identity/test_subject_revocation_handlers.py::test_sql_provider_revocation_uses_consumed_search_route_metadata_to_settle_active_call -q`
  - Result: 4 passed, 1 warning.

## Verification commands

- Affected CW01 unit/integration/security/contract suite:
  - `.venv/bin/python -m pytest tests/unit/search/test_mode_policy.py tests/security/search/test_search_consent.py tests/integration/search/test_search_route_persistence.py tests/integration/search/test_search_revocation.py tests/unit/budget/test_boundaries.py tests/security/test_provider_review_freshness.py tests/unit/identity/test_subject_revocation.py tests/unit/privacy/test_route_receipts.py tests/contract/search/test_search_contracts.py tests/contract/test_v1_fixtures.py tests/contract/test_v1_types_and_ports.py tests/integration/data_lifecycle/test_export_delete.py tests/integration/identity/test_subject_revocation_handlers.py`
  - Result: 344 passed, 2 warnings.
- Adjacent budget/provider integration coverage:
  - `.venv/bin/python -m pytest tests/integration/search/test_search_budget.py tests/integration/providers/test_route_authorization_once.py tests/integration/providers/test_call_proof_repository.py -q`
  - Result: 98 passed, 2 warnings.
- Generated schema/fixture/OpenAPI determinism:
  - `.venv/bin/python scripts/generate_schemas.py --check`
  - Result: passed.
  - `.venv/bin/python scripts/generate_contract_fixtures.py --check`
  - Result: passed.
  - `.venv/bin/python scripts/generate_openapi.py --check`
  - Result: passed.
- Ruff:
  - `.venv/bin/python -m ruff check .`
  - Result: all checks passed.
- Strict mypy, package source paths:
  - `.venv/bin/python -m mypy apps/core/src apps/edge/src packages/contracts/src packages/testing/src`
  - Result: success, no issues found in 293 source files.
- Strict mypy, changed generator scripts:
  - `env MYPYPATH=apps/core/src:packages/contracts/src .venv/bin/python -m mypy scripts/contract_fixture_builders.py scripts/generate_contract_fixtures.py scripts/generate_schemas.py scripts/generate_openapi.py`
  - Result: success, no issues found in 4 source files.
- Whitespace:
  - `git diff --check`
  - Result: passed.

## Concerns

- Non-blocking test-environment warnings remain:
  - `LangChainPendingDeprecationWarning` from `langgraph.checkpoint.serde.jsonplus`.
  - `PytestAssertRewriteWarning` for `tests.fixtures.provider_routes` already being imported.
- The production search revocation effect is intentionally a no-op until a live controlled-web
  adapter/task registry exists; tests pin the cancellation/conservative-settlement interface future
  adapter work must implement.
