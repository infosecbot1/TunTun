# Canonical monthly budget accounting

Date: 2026-09-21. Ordinary internal integration under the user's preapproval of
small design changes. No authorization or spending-policy change is proposed.

## Outcome and full delivery relationship

Provide one transaction-scoped accounting selector used by actual BudgetGuard
reservation/settlement and by a new read-only current-month snapshot. This is a
working production accounting prerequisite for the remaining owner budget reader,
not a substitute for that reader, the provider/status projection, or Phase 1.

The existing UsageView is a historical usage report. Its SQL adapter starts from
settled cost-ledger rows, excludes outstanding reservations, and carries original
reserved amounts as historical measurements. Those fields cannot be renamed into
current owner spend/reservation/projected totals. Preserve that report's behavior.

## Alternatives and selection

1. Reuse the historical usage report: rejected because its accounting population
   and reserve semantics do not describe the live budget.
2. Add an independent monthly sum only for the console: feasible, but duplicates
   the enforcement formula and can diverge from reservation/settlement.
3. Share the existing guard formula and add a caller-transaction snapshot:
   selected. Actual enforcement remains a consumer, so the helper is not an
   unused presentation-only calculation.

## Exact accounting contract

For one canonical Singapore month, settled accounting charges are the sum of
`charged_micros_sgd` for `state='settled'`. Outstanding commitments are the sum of
`reserved_micros_sgd` for `state IN ('reserved','sent')`. Committed accounting is
their checked sum. `released` and `denied` do not contribute. Expired reservations
still contribute until canonical reconciliation changes their state. Existing
exact-cap behavior is unchanged: the guard permits a new total equal to the cap
and denies a total above it.

These are the existing database-wide BudgetGuard accounting semantics, not a new
household/audience-filtered read model or a verified provider invoice. A later
public reader must establish owner/household scope, evidence validity and public
projection semantics before publishing them. The new helper alone authenticates
no caller and enables no route.

Read amounts as exact integers, not coercible strings, floats or booleans. Each
amount is bounded by `MAX_CHARGE_MICROS_SGD`; checked sums use the existing
`MAX_AGGREGATE_MICROS_SGD`. Missing/invalid contributing amounts fail closed, and
overflow retains the existing arithmetic error. No partial sum is returned.

The selector streams rows in batches of 256, with no report/page limit and no
silent truncation. Settlement can exclude exactly one typed reservation UUID,
then add its newly established charge as before. Missing-amount errors retain the
existing reserve denial and settlement quarantine reason. A malformed nonmissing
amount causes denial; settlement quarantines it as
`budget_total_invalid_unknown_overage`.

The read-only `BudgetAccountingSnapshot` contains the Singapore `month_key`, an
exact UTC `observed_at`, the `MonthlyCommitments`, and `cloud_egress_frozen`.
Freeze means the exact monthly freeze marker exists, as in BudgetGuard; even a
malformed marker must not produce an unfrozen claim. It is not a claim that the
freeze payload or provider usage has been validated. An unknown overage can exist
with no settled charges. The snapshot must preserve that distinction, not turn
it into a healthy zero-spend budget. There is no invented `updated_at`.

Both selectors use the caller's synchronous transaction through `run_sync`.
They open no transaction, commit/rollback nothing, perform no provider/Keychain
I/O, and cannot mutate, release reservations, clear freezes or register APIs.
The guard retains its current transaction, review, pricing, receipt and audit
ordering, apart from replacing the duplicated arithmetic loops with the shared
selector. Preserve all existing reserve/settle side-effect ordering and errors
unrelated to the monthly aggregation.

## Components and interfaces

New `services/budget/accounting.py` provides:

- Frozen `MonthlyCommitments(settled_charges_micros_sgd,
  outstanding_reservations_micros_sgd)` with checked
  `committed_micros_sgd` property and strict construction.
- Frozen `BudgetAccountingSnapshot(month_key, observed_at, commitments,
  cloud_egress_frozen)` with strict construction and current Singapore-month
  consistency.
- `BudgetAccountingUnavailable(PermissionError)`.
- `select_monthly_commitments(transaction, *, month_key,
  exclude_reservation_id=None) -> MonthlyCommitments`.
- `read_budget_accounting_snapshot(transaction, *, observed_at)
  -> BudgetAccountingSnapshot`.

The implementation belongs to the service layer because the actual guard and
future SQL owner read share it. `transaction` is `UnitOfWorkProtocol`; no special
owner-only factory, bootstrap credential, new dependency or migration is needed.

## Verification

Observe failing tests before source changes. Unit tests use real in-memory SQLite
for SQL selection/streaming and controlled malformed rows; private SQLCipher
integration uses the existing synthetic budget/egress fixtures and actual guard.
Cover empty month, every contributing/noncontributing state, zero, multiple
months, Singapore rollover, expired outstanding reservations, exact exclusion,
more than 256 and 5,000 rows, missing/invalid amounts, bounds/overflow, exact UTC,
freeze presence without ledger charges, and caller-owned rollback/no writes.

Integration must prove actual guard reserve/settle/release transitions and current
snapshots agree, including conservative settlement, exact hard/soft thresholds,
unknown-overage freeze and month retention. Run existing budget/settlement/
reconciliation and historical usage suites to establish unchanged behavior.
Independent task and integrated review are required before offline acceptance.

## Boundaries and design checklist

No Git writes, installs, new dependencies, listener, real browser, live database,
Keychain, provider, VPN or robot access. Preserve the dirty worktree and completed
components. Only source/docs and existing offline validation are authorized.

- [x] Existing source and accounting consumers inspected.
- [x] Alternatives compared; shared canonical accounting selected.
- [x] No new permissions, provider state semantics or limit policy introduced.
- [x] No visual question; browser companion is unnecessary.
- [x] Design presented and covered by small-change preapproval.
- [x] Self-review: historical usage and public readiness remain separate.
- [x] Implementation, tests and independent reviews complete.

Provider review/pricing/public timestamp contract reconciliation, owner API/UI
integration and actual installed/home acceptance remain required full-goal work.
