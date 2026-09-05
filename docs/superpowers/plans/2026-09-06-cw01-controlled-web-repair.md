# CW01 controlled-web production repair plan

> **For /root/controlled_web_cw01_repair_55x_v2:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to execute this plan.

## Goal

Finish the in-place CW01 controlled-web repair on `feat/cw01-controlled-web-contracts` without touching any other checkout. The repair must make controlled web deny-by-default and production-safe: only an approved owner/adult with current consent, policy, provider review, citation/terms review, budget pricing snapshot, and a fresh single-use route may authorize one bounded adapter call. Unknown, child, guest, stale, revoked, or failed-persistence states must produce zero network/provider calls.

## Constraints

- Preserve all existing uncommitted work; never reset or discard.
- Use strict TDD: write/confirm failing regression coverage before production edits.
- Production revocation effects must be post-commit, durable/replayable/idempotent, and must not claim provider-side recall.
- Direct search adapter entry must require an immediate-before-I/O consumed route claim, not caller-provided booleans or versions.
- Search route versions must be derived from server authority, not copied from `SearchModeContext`.
- Regenerate/check OpenAPI and TypeScript admin client drift.

## Implementation plan

1. Verify the three review findings against current code and document root cause.
2. Add RED tests for consent revocation:
   - rollback does not cancel active search work;
   - successful commit enqueues/executes cancellation only after the commit signal;
   - restart/replay is idempotent;
   - consumed/in-flight budget reservations are conservatively settled.
3. Replace the no-op/default revocation effect with explicit production wiring:
   - durable search revocation outbox entry written in the transaction;
   - after-commit signal worker drains outbox;
   - live adapter-facing active-task registry/cancellation hook;
   - conservative budget/provider-call reconciliation for consume-first races.
4. Add RED tests for immediate-before-adapter-I/O authorization:
   - current subject authority generation;
   - adult self `web_search` consent/receipt generation;
   - route TTL and single-use;
   - privacy generation;
   - provider review freshness;
   - citation review/terms freshness;
   - budget reservation/pricing/attempt binding;
   - child/guest/unknown/stale states yield no provider call.
5. Implement an explicit route-consumer/preflight service and consumed-claim contract; make direct adapter request models require the claim.
6. Add RED tests proving route metadata is derived from authoritative provider-review, active policy, citation review, and persisted budget pricing snapshot/reservation, and rejecting caller substitutions/mismatches.
7. Remove caller-owned version fields from `SearchModeContext` and derive/bind metadata through server-owned ports/stores.
8. Regenerate deterministic search schema/fixtures and OpenAPI TypeScript client, then check for no drift.
9. Run focused CW01 and adjacent provider/budget/identity tests, Ruff, strict mypy for changed Python, and `git diff --check`.
10. Write `.superpowers/sdd/cw01-repair-report.md`, commit all repair changes, verify a clean worktree, and report only the required status summary.

## Second review repair addendum for `1a34cd6`

### Findings to verify

- [ ] Route consumption currently inserts only `search.route.consume`, leaving
  budget `reserved/not_claimed` and no `provider_calls` record across a crash.
- [ ] Unconsumed search route deletion paths delete runtime settings without
  releasing linked proven-unsent budget reservations.
- [ ] Adapter `mode` is caller-supplied instead of derived from the persisted
  route parent/pass shape.

### TDD repair tasks

- [ ] Add RED regression tests proving adapter authorization atomically consumes
  the route, moves the budget to `claim_begun`, and inserts one started
  `provider_calls` row with the returned provider-call id.
- [ ] Add RED rollback/crash/restart/concurrency/idempotency regressions:
  provider-call insertion failure rolls back route consumption and budget claim;
  competing adapter consumers produce exactly one claim; restart-time revocation
  releases a consumed-but-unsent `claim_begun` search call exactly once.
- [ ] Add RED deletion-path regressions for adult consent revocation, privacy
  turn revocation, and profile deletion: each collects the route's
  reservation/attempt pair and releases proven-unsent budget in the same
  transaction before deleting the route setting; rollback preserves both.
- [ ] Add RED mode-substitution regressions: parentless single-pass controlled
  route cannot be emitted as `experimental_multi_pass`; experimental parent and
  child route shapes derive `experimental_multi_pass`; invalid parent/pass shape
  fails before consumption.
- [ ] Implement the smallest shared helpers in
  `apps/core/src/tuntun_core/services/search/route_authorization.py` for
  authoritative mode derivation, atomic search provider-call claim, and
  proven-unsent route-budget release.
- [ ] Replace privacy/profile bulk search-route deletes with parsed per-route
  release/delete loops using the shared helper.
- [ ] Regenerate schemas/fixtures/OpenAPI/TS client and rerun bounded CW01,
  contract, adjacent provider/budget/identity/privacy/data-lifecycle tests,
  Ruff, strict mypy for changed source Python, and diff checks.
