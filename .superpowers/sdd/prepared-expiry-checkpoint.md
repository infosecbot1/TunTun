# Prepared expiry checkpoint — 2026-09-20

Active goal: **Finish the remaining work!** Phase1 remains incomplete. HEAD f779ee8;
all existing and new edits remain unstaged/uncommitted. No real database/secrets,
Keychain, hardware, providers, deployments, installs or network actions.

## Current status

This bounded offline slice is implemented and independently approved. Task1 storage
review passed; Task2 V3 lifecycle re-review and the final Reachy test-only review
passed with no remaining findings. The initial-drain/stop race is repaired: the gate
cancels and joins startup reconciliation before releasing the lease, keeps storage
available for foundation shutdown, and closes it during final identity shutdown.
The new blocked-UoW test observes exactly one lease release with startup finished,
reconciliation finished, and storage still open, followed by final storage closure.

Briefs/reports/packages:

- prepared-expiry-brief.md — scope and acceptance, Task1 unit file corrected to
  tests/unit/auth/test_prepared_expiry_service.py to avoid pytest basename collision.
- prepared-expiry-report.md — Task1 RED/GREEN and evidence.
- prepared-expiry-lifecycle-report.md — root + fixes, baseline failure evidence.
- prepared-expiry-lifecycle-fix-brief.md — first review fixes.
- prepared-expiry-storage-review.diff — approved Task1 diff.
- prepared-expiry-lifecycle-review-v3.diff — approved lifecycle changes.
- prepared-expiry-reachy-test-review.diff — approved adjacent assertion alignment.
- owner-entrypoint-audit.md — installed service/browser/CLI/expiry follow-up gaps.

## Implemented scope

Only stale open/expired, unexecuted, exact-admin-bound preparation/proposal pairs are
eligible. The repository validates the bounded deterministic batch before writes;
any linked claim/receipt or ownership inconsistency fails closed. Both wrapped DEKs
become 48-byte zero tombstones and both statuses expire in one locked UoW. Ciphertext,
nonces, IDs, commitments, issued grants and audit evidence remain. Fully tombstoned
rows do not starve the next batch. External_pending/executed remain untouched.

The service samples time after UoW acquisition, drains before readiness, processes
bounded periodic batches and propagates failure/cancellation. Production builds it
from the authoritative shared factory/clock. Identity owns the worker and storage;
budget foundation lease release now has a concrete production-wired expiry-stop gate.
Duplicate production start cannot release another invocation's lease; cleanup is
awaited despite repeated cancellation, which stays primary even if cleanup fails.

The wiring test file now has a temporary head-migrated real SQLCipher fixture instead
of the inherited partial SQLite schema. Its timer proposal test now seeds the required
synthetic budget reservation/provider-call evidence under real FK enforcement. No shared
fixture or production schema was changed.

## Final root verification

- 172 passed (59.13s): owner mutation coordinator, owner profile mutation/results,
  prepared display crypto, dependency direction and owner auth persistence.
- 103 passed, 4 deselected (19.10s): expiry service/storage/runtime, identity lifecycle,
  production wiring and adjacent budget cases, after the final startup/stop race repair.
- 33 passed (5.40s): Reachy production and operational composition, after updating
  the expected container lifetime-guard error while retaining the direct Reachy
  cleanup-pending assertion. Independent test-only re-review approved the change.
- Ruff check/format passed all 11 changed Python files; strict mypy passed all five
  production modules; compilation and diff whitespace checks passed.
- A real production-container/SQLCipher test proves expired live keys are tombstoned
  before all readiness dependencies pass, while a not-yet-expired pair is unchanged.

The three non-overlapping root selections total **308 passed**. Commands:

```sh
.venv/bin/python -m pytest tests/unit/api/test_owner_mutation_coordinator.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_profile_results.py tests/unit/api/test_prepared_display_crypto.py tests/contract/test_dependency_direction.py tests/integration/storage/test_owner_auth_persistence.py -q --tb=short
.venv/bin/python -m pytest tests/unit/auth/test_prepared_expiry_service.py tests/unit/auth/test_prepared_expiry_lifecycle.py tests/integration/storage/test_prepared_expiry.py tests/integration/storage/test_prepared_expiry_runtime.py tests/integration/identity/test_production_container_wiring.py tests/integration/budget/test_expiry_reconciliation.py -k 'not cleanup_uses_task_fallback' -q --tb=short
.venv/bin/python -m pytest tests/integration/reachy/test_production_composition.py tests/integration/test_operational_runtime_composition.py -q --tb=short
```

Four budget task-factory tests were excluded as unchanged baseline failures at this
historical checkpoint. They are now repaired and independently approved in
restart-task-factory-checkpoint.md, whose final246-test root selection includes the
complete budget file without exclusions. Original baseline commands and names remain
in the lifecycle report; the308 count above describes only the earlier expiry slice.
Warnings are upstream LangGraph and pytest import-rewrite noise; mypy reports the
existing unused LocalAuthentication override note. All root and agent commands are
finished. Agent runs overlap these counts and must not be added to the total.

## Boundaries and next work

This is logical live-row key erasure, not forensic purge of historical SQLite/WAL
pages or backups. Terminal replay/result/claim retention requires separate policy.
The installed service still serves a readiness-only app through an incomplete custom
HTTP transport (per-request loop, no lifespan/streaming, insufficient body framing,
same app on admin and edge). Do not expose owner mutations there without fixing it.
Production owner read adapters and browser UI/CLI handoff remain unfinished.
The browser cap/deadline mismatch and higher-level client are now repaired in
browser-workflow-checkpoint.md; external_pending recovery still needs the unresolved
UI operation-identity design. CLI/browser ceremony protocol is not yet specified.
External recipients, remaining exact Phase1 software, real physical/provider/Keychain
acceptance and release evidence remain separate work. Goal stays active.
