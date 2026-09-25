# Monthly budget accounting Task 2 report

## Scope

- Owner: Task 2 integration coverage and, only after explicit production GO,
  the shared-selector imports and two aggregation-loop replacements in
  `apps/core/src/tuntun_core/services/budget/guard.py`.
- Initial gate: tests only. No production source was edited.
- Constraints retained: offline synthetic private SQLCipher only; no Git writes,
  installs, network, listeners, browser, real database, Keychain, provider, robot,
  or VPN access.

## Initial RED

Task 1's accounting module appeared before the focused execution completed, so
the missing-module assertion was not misreported as RED. After correcting two
test-authoring boundary mistakes, the focused behavior RED is the missing real
guard consumption of the shared selector:

- reserve: tracking wrapper calls were `[]`, expected `[("2026-08", None)]`;
- settlement: tracking wrapper calls were `[]`, expected the Singapore month and
  the exact typed settling reservation UUID exclusion.

The wrapper delegates to the real Task 1 selector over the real SQLCipher caller
transaction. Six other real-transition/snapshot cases pass with `guard.py`
unchanged.

## Coverage prepared

- Actual guard reservation and read-only caller-transaction snapshot behavior.
- Actual reserve -> mark-sent -> conservative settlement transition.
- Actual never-sent release without a ledger charge.
- Exact soft and hard cap behavior tied to persisted snapshots.
- Expired open reservation retention and canonical month scoping.
- Actual succeeded provider call with missing usage: evidence quarantine, monthly
  freeze, outstanding commitment retained, and no settled ledger charge.
- Focused shared-selector consumption checks for both guard reservation and
  settlement. A tracking wrapper delegates to the real selector over the real
  SQLCipher transaction and proves reserve uses the month and settlement uses
  the exact typed reservation exclusion; success objects are not fabricated.
- Mapping-only selector-seam injection for the documented missing and invalid
  accounting errors. Each case first establishes a real successful provider
  call, then proves exact quarantine mapping, transaction rollback, zero ledger
  charge, and a durable unknown-overage freeze. Production schema protections
  remain enabled.

## Commands and results

1. `.venv/bin/pytest tests/integration/budget/test_accounting_snapshot.py::test_actual_reservation_snapshot_is_read_only_and_caller_transaction_scoped -q --tb=short`
   - Initial test-authoring RED: `1 failed, 2 warnings in 1.15s`.
   - Cause: the hardened async UOW correctly rejected returning the snapshot
     dataclass itself across the worker boundary. The test now copies primitive
     values inside `run_sync`.
2. Parallel focused rerun of the snapshot case and the reserve-selector case.
   - Snapshot: `1 failed, 2 warnings in 0.60s`; test fixture timestamp used ISO
     offset form instead of canonical storage form.
   - Reserve selector: `1 failed, 2 warnings in 0.56s`; attempted corruption was
     correctly rejected by the production schema's integer-storage constraint.
   - Both test-authoring issues were removed; the coverage now uses
     `utc_storage` and a real-selector tracking delegate.
3. Parallel focused rerun after corrections.
   - Snapshot: `1 passed, 2 warnings in 0.71s`.
   - Reserve selector intended RED: `1 failed, 2 warnings in 0.69s`, with no
     shared-selector call observed.
4. `.venv/bin/pytest tests/integration/budget/test_accounting_snapshot.py -q --tb=short`
   - Intended integration RED: `2 failed, 6 passed, 2 warnings in 3.51s`.
   - The only failures are the reserve and settlement shared-selector
     consumption assertions; both observed `calls == []`.
5. `.venv/bin/ruff check tests/integration/budget/test_accounting_snapshot.py`
   - `All checks passed!`
6. `.venv/bin/ruff format --check tests/integration/budget/test_accounting_snapshot.py`
   - Initial check identified mechanical formatting only. After applying that
     formatting with `apply_patch`, rerun: `1 file already formatted`.
7. `.venv/bin/pytest tests/integration/budget/test_accounting_snapshot.py::test_guard_settlement_maps_monthly_accounting_unavailable_and_freezes -q --tb=short`
   - Intended mapping RED: `2 failed, 2 warnings in 1.73s`.
   - Both cases reported `DID NOT RAISE PermissionError` because the unchanged
     settlement loop did not consume the injected shared-selector failure.
8. Ruff checks after adding mapping coverage:
   - `ruff check`: `All checks passed!`
   - `ruff format --check`: `1 file already formatted`.
9. `.venv/bin/pytest tests/integration/budget/test_accounting_snapshot.py -q --tb=short`
   - Expanded intended integration RED: `4 failed, 6 passed, 2 warnings in 5.84s`.
   - The four failures are exactly reserve selector consumption, settlement
     selector consumption, missing-amount quarantine mapping, and invalid-amount
     quarantine mapping.
10. After production GO, `.venv/bin/pytest tests/integration/budget/test_accounting_snapshot.py -q --tb=short`
    - GREEN: `10 passed, 2 warnings in 8.48s`.
11. Prescribed nine-file covering command from the task brief, first stable-source
    run on handle `89338`:
    - `188 passed, 2 warnings in 31.32s`; exit 0 and handle closed.
12. Scoped static checks over `guard.py` and the integration test:
    - `.venv/bin/ruff check ...`: `All checks passed!`.
    - `.venv/bin/ruff format --check ...`: identified one mechanical line
      collapse in `guard.py`; applied with `apply_patch`.
    - `.venv/bin/mypy --strict ...`: `Success: no issues found in 2 source files`
      plus the existing pyproject note for unused module sections
      `LocalAuthentication`, `Quartz`, and `Security`.
13. Fresh post-format scoped static checks:
    - Ruff: `All checks passed!`.
    - Format: `2 files already formatted`.
    - Strict mypy: `Success: no issues found in 2 source files`, with the same
      existing unused-section note.
14. Fresh post-format prescribed nine-file covering command on handle `3815`:
    - `188 passed, 2 warnings in 37.64s`; exit 0 and handle closed.

Warnings on each pytest run:

- inherited `LangChainPendingDeprecationWarning` for `allowed_objects`;
- inherited `PytestAssertRewriteWarning` because
  `tests.fixtures.provider_routes` was already imported.

## Live handles

None.

## Production change and self-review

- Added only `BudgetAccountingUnavailable` and `select_monthly_commitments`
  imports in `guard.py`; removed the now-unused aggregate constant import.
- Reserve freeze lookup and its ordering are unchanged; only the following
  duplicated row loop is replaced by the shared current-month committed total.
- Settlement evidence verification and charged-value bound remain before monthly
  accounting. Only the excluded-row loop is replaced by the typed UUID selector,
  exact missing/invalid quarantine mapping, and checked addition.
- Reservation/ledger writes, exact cap comparisons, alerts, freeze recording,
  accounting states, pricing/review contracts, and downstream ordering are
  unchanged.
- `BudgetAccountingUnavailable` alone is mapped; `OverflowError` continues to
  flow to the existing outer fail-closed handler.
- No changes were made to `accounting.py`, design docs, migrations, public APIs,
  installed state, or historical usage behavior.

## Frozen files

- `apps/core/src/tuntun_core/services/budget/guard.py`:
  `6c99a82e57151f59dce1a28e149005b84112fffde7dd20501f1d5002f5797f42`
- `tests/integration/budget/test_accounting_snapshot.py`:
  `d8df42e54149512aac9ae5c4e22d9cc31c81b17f4fa54f053c047b728a4ca724`

No further Task 2 source or test edits are planned before independent review.
