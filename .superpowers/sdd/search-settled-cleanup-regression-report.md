# Settled-search cleanup regression report

Date: 2026-09-22

## Status

The bounded test-only release is complete at genuine RED. The new parametrized
`test_completed_receipt_survives_ordinary_turn_close` has exactly the required
`answered_with_citations` and `no_accepted_public_sources` cases. Both use the
real migrated SQLCipher unit of work, `_settled_route`, `_store`, `_draft`, the
existing rejected-draft construction, authenticated provider usage and pricing
evidence, the cost ledger, `ControlledSearchReceiptStore`, and the production
turn lifecycle/revocation outbox/worker registered on the same unit-of-work
factory and clock.

No production, migration, fixture, or other test file was edited. This RED is
regression evidence only; it is not an accepted implementation or passing gate.

## Final command and terminal evidence

Exact command:

```text
.venv/bin/python -m pytest tests/integration/search/test_search_receipts.py -q -k completed_receipt_survives_ordinary_turn_close -m "not live_cloud and not reachy_hardware"
```

Final terminal handle: chunk `7e48b2`; exit code `1`; wall time `6.353864959s`.

Exact terminal summary:

```text
FF                                                                       [100%]
FAILED tests/integration/search/test_search_receipts.py::test_completed_receipt_survives_ordinary_turn_close[answered_with_citations]
FAILED tests/integration/search/test_search_receipts.py::test_completed_receipt_survives_ordinary_turn_close[no_accepted_public_sources]
2 failed, 8 deselected, 2 warnings in 1.87s
```

Both traces fail at the same intended production boundary:

```text
tests/integration/search/test_search_receipts.py:430
apps/core/src/tuntun_core/services/search/route_authorization.py:1161
apps/core/src/tuntun_core/services/search/route_authorization.py:1158
PermissionError: unknown_search_route_authorization
```

The two warnings are the existing LangChain pending-deprecation warning and the
existing pytest assertion-rewrite warning for `tests.fixtures.provider_routes`;
neither was suppressed.

Two earlier construction runs were corrected before accepting RED:

- session `63633`: the initial full-row ledger assertion used the wrong column
  offset (`month_key` instead of `charged_micros_sgd`).
- session `27586`: the real SQLCipher factory had no registered
  `search_route_revocation` post-commit target. The test now registers the real
  `SearchRouteRevocationWorker` before the first unit-of-work opens.
- session `53094`: first confirmed behavioral RED at the route boundary; the
  final fresh run above reproduced it.

## Why this is the intended defect

Before `close_turn`, each case successfully records and reloads the exact
receipt, reopens the exact persisted route, and reopens the complete matching
budget-reservation, provider-call, and cost-ledger rows. After the real
`SearchRouteTurnLifecycle.close_turn(turn_id=route.turn_id, reason="cancel")`,
the exact receipt still reloads and the three complete accounting rows compare
equal to their pre-close snapshots. The next production route lookup alone is
rejected as unknown.

The observed behavior matches the adjudicated defect. In
`_release_proven_unsent_search_route_budget_in_transaction`, an authenticated
settled reservation is treated as a successful release/delete disposition
(`route_authorization.py:773`). The caller then deletes the route setting
unconditionally (`route_authorization.py:860`). The retained receipt therefore
loses the persisted route required by `ControlledSearchReceiptStore.record` to
reverify the original draft. The test includes the real idempotent
`store.record(draft) == receipt` assertion immediately after successful route
reopening; current production cannot reach it because the route boundary rejects
first.

## Hashes

Test source and immutable before-copy:

```text
2a503bf2b4a1b99f4b657a57dfd7091a90bd04e0021759b997c67549333af633  tests/integration/search/test_search_receipts.py
c6ddaa1d24fa56a0926144c8e9c4f0d134bdcbb026b88c9b7142f24e0e3862e8  .superpowers/sdd/search-settled-cleanup-before/test_search_receipts.py
```

Inspected production and governing source:

```text
6ae3a65c514e43729bcff82c063f9a15b789e0c6c7e63660c4b05822aa9f5254  apps/core/src/tuntun_core/services/search/route_authorization.py
2a2313316dafbc2541e3f4b288d98846761ae2ccd96d6aeee9d5fca3f6729d06  apps/core/src/tuntun_core/services/search/receipts.py
a59eecb52a5d548ce048fea2185f806096b91ed5f6d7abf6bac6b3ab1e106da2  apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py
bedebc06c89d88396fd1fded9a3e2b7cc5a90c357ba9ee9138aa205f8f66bcee  apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py
b4c347bd640321d014b9b16d916a9010e872aaed4cde44fc3782fad1a55fecb1  apps/core/src/tuntun_core/adapters/sqlcipher/foundation_0001.py
8d772c77b835eb50006b5a303eec7fd890a3d6fccaade943ce0b473139a1a89b  .superpowers/sdd/search-status-settled-route-lifecycle-adjudication.md
```

## Changed paths

- `tests/integration/search/test_search_receipts.py`
- `.superpowers/sdd/search-settled-cleanup-regression-review.diff`
- `.superpowers/sdd/search-settled-cleanup-regression-report.md`

The review diff is a complete unified diff of the test source relative to the
immutable before-copy.

## Remaining repair scope

The next root-owned production release still must exclude consumed/settled
routes from the ordinary-close, consent-revocation, and privacy-revocation
proven-unsent deletion path while the durable receipt/source chain remains.
Existing proven-unsent cleanup expectations must stay intact.

Full profile deletion remains a separate required source/backup repair. Its real
integration gates must remove the exact target-linked route, ordinary
SearchReceipt, consume marker, and Search Status index; preserve the audit chain,
profile-unlinked deletion tombstone, cost ledger, and established accounting
evidence; delete containing managed backups; and prove the verified
post-deletion archive cannot resurrect any target-linked search artifact. No
status index, profile-deletion behavior, backup behavior, migration, or retention
duration was introduced or changed in this bounded regression release.

Runtime lane is returned to root after this report.

## Test-quality follow-up

Root requested one bounded test-only cleanup after reading the first report and
diff. The duplicated pre/post accounting SQL now lives in one narrow
`_accounting_snapshot` helper. It still captures every column of the exact
budget-reservation, provider-call, and cost-ledger rows, but returns named table
and column mappings. Ledger identity and charge assertions now use `id` and
`charged_micros_sgd` rather than numeric row offsets. The two outcomes, real
SQLCipher/accounting paths, lifecycle boundary, receipt reload, complete row
equality, route reopen, and idempotent receipt retry remain unchanged.

Final fresh verification after the formatting-only adjustment:

```text
chunk 3ecf0e, exit 1
FF                                                                       [100%]
FAILED tests/integration/search/test_search_receipts.py::test_completed_receipt_survives_ordinary_turn_close[answered_with_citations]
FAILED tests/integration/search/test_search_receipts.py::test_completed_receipt_survives_ordinary_turn_close[no_accepted_public_sources]
2 failed, 8 deselected, 2 warnings in 2.01s
```

Both failures remain the intended production rejection at
`tests/integration/search/test_search_receipts.py:425` through
`route_authorization.py:1161/1158` with
`PermissionError: unknown_search_route_authorization`. The exact receipt reload
and complete named accounting-snapshot equality execute successfully first.

```text
chunk 603d9e, exit 0
All checks passed!

chunk 2cf357, exit 0
1 file already formatted
```

The commands were:

```text
.venv/bin/ruff check tests/integration/search/test_search_receipts.py
.venv/bin/ruff format --check tests/integration/search/test_search_receipts.py
```

The first follow-up check set used chunks `7ed048` (same intended two-case RED),
`b7fa38` (Ruff lint pass), and `861c9f` (format check identified only the final
assertion wrapping). The mechanical wrap was corrected via `apply_patch` before
the final fresh checks above.

Earlier sessions `63633`, `27586`, and `53094` remain terminal with the observed
outcomes already recorded above: respectively the ledger-offset construction
failure, unregistered-signal construction failure, and first genuine two-case
behavioral RED. None was restarted or resumed during this follow-up.

No production, migration, fixture, backup, profile-deletion, or other test file
was changed. Runtime lane is returned to root after this follow-up.
