# Owner app composition fixture migration

## Scope

Only tests/integration/api/test_owner_app_composition.py plus report
.superpowers/sdd/owner-budget-provider-fixture-fix-report.md. No production,
DTO/generated/client or other test edits. This file existed in original306 dirty
baseline, so preserve all prior assertions and unrelated fixture behavior.

## Observed failure and source cause

Root combined27-file pytest14114 is TERMINAL exit1:777passed,2failed,2inherited
warnings,259.67s. Both failures:
test_owner_read_routes_delegate_exact_verified_context[providers-/api/v1/providers]
test_owner_read_routes_delegate_exact_verified_context[budget-/api/v1/budget]
expected200, got503. The _Reads methods at lines246/250 still return legacy
ProviderListView/BudgetView. GET now deliberately requires exact GET-only
OwnerProviderListView/OwnerBudgetView; mutation DTOs are unchanged. Other777 pass,
including real authenticated nonzero budget/provider ASGI.

## Required fix

Reproduce the two focused failures before editing. Migrate only provider/budget
read fixture types and values to current exact GET contracts, including required
nullable metadata, truthful source states, exact fixed routes, independent FX,
accounting/freeze and null updated_at. Reuse a focused existing fixture if it
does not drag heavyweight storage or tests into this fast boundary suite; do not
invent production helpers or weaken route validators. Read current GET models
and nearby accepted contract fixture as reference. Update annotations/casts for
intentionally wrong read results consistently while preserving rejection tests.
Keep exact owner-context, DPoP nonce, no-store, generic error, filtering, unknown-
key and result-shape assertions intact. Add explicit legacy DTO rejection coverage
if the existing cases do not prove it; no success stub substitution in production.

Run focused RED/GREEN, then full test_owner_app_composition.py, scoped Ruff and
format. Report exact commands/results, file hash and concerns in the report.
Use apply_patch for edits. No Git writes, installs/dependency changes, network,
listener/browser, real DB/Keychain/provider/robot/VPN/capture/release operations.
Final source review and combined rerun are root-owned. Return concise final
status when frozen so the slot can be reused.
