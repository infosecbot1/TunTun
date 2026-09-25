# Increment A I1 queued-before-claim test correction

2026-09-23. Test-fidelity correction only under the explicit I1 fix brief.
Read the full independent implementation review and root adjudication, actual
guard reservation shell, handoff ownership/bind/close paths, real tracker
seal/drain and coordinator/session cancellation/reconciliation paths. Applied
test-driven-development and verification-before-completion skills. No production
fix or successful D cleanup is claimed.

## Source scope and missing witness

Only `tests/integration/search/test_search_operation_budget_drain.py` changed:
one appended test, `test_unregistered_search_drain_covers_queued_reserve_before_claim`,
beginning at line 434. The entire prior 431-line module, including both original
tests, `_ObservedBudget`, `search_harness`, `_assert_settled`, `_cleanup`, and the
claimed-before-close late-commit test, is byte-for-byte preserved. No shared
observer/helper changed, so the conditional global-privacy collateral node was
not run. No held validation draft was edited/imported/collected. No skips,
xfails, expected D failure, manufactured status/terminal rows or outcome DTOs.

The prior late-commit test releases reservation and reaches commit before
cancellation; it does not establish an actual sealed drain while the body is
still queued before first claim. The new test uses the real harness,
`_ObservedBudget.allow_reserve`, `sessions.cancel`, and original `TurnDrain.wait`.
Its observer retains the actual coordinator barrier task and forwards original
wait without an added tracked wrapper. Event observation waits are bounded and
surface actual premature owner exceptions instead of waiting for a timeout.
The guard-reserve observer forwards the genuine guard and retains its actual
exception. The factory observer returns the genuine native original unchanged
if invoked, recording only creation by the actual reservation-body task.

## Reached assertions and honest failure boundary

Both the final focused run and final complete-module run reached all of these:

- Real reserve entry observed with `allow_reserve` still held.
- Real cancellation entered the exact coordinator sealed drain; there is no
  tracked execute task and no tracked budget attempt for the turn.
- `require_drained()` rejects with `operation_pending`. The retained actual
  barrier, reservation body and cancellation caller all remain unfinished through
  a bounded wait; the real tracker waiter is registered and drain has not exited.
- Before release, no reservation terminal, reconciliation scan, provider
  invocation, reservation original creation or reservation exception exists.
  SQL independently shows zero request reservation, route authorization,
  provider-call and ledger rows. Cancellation and drain remain blocked after
  that SQL observation, still with no scan.
- Releasing `allow_reserve` invokes the actual guard. `handoff.check(record)`
  calls `lease.require_active()` and raises exact `RuntimeError` with args
  `("operation_turn_sealed",)`. The work task preserves the identical exception
  object caught at the guard boundary; the genuine reservation wrapper finishes.
- No reservation original was created: rejection precedes the factory and
  native entry. Consequently no native reservation rollback/exit is claimed or
  fabricated. This run does not cover the distinct entered-original/bind race.
- After that rejection, SQL again proves zero request reservation, route,
  provider-call and ledger rows, and no forbidden provider invocation.

The first unsatisfied integration obligation is line 563, `await cancellation`.
It raises real `SafetyBlockedError("turn_safety_blocked:provider_operations_unproven")`,
caused by the real drain's `RuntimeError("operation_coverage_unproven")`.
The still-missing D terminal/completion cleanup remains a genuine failure.
Subsequent successful drain, empty tracker, real reconciliation result,
session release, IDLE coordinator and repeat reconciliation assertions remain
active but were NOT reached. No assertion after line 563 is claimed as proven.

Finally always releases the independent reserve gate, joins actual retained
work/cancellation/barrier handles and invokes real facade/session cleanup.
A secondary cleanup failure cannot overwrite the primary: it adds only a static
opaque note using `BaseException.add_note`, without secondary str/repr or a
potentially overridden note method. The new test never expects owner recovery
as a substitute for successful cleanup.

## Runtime ledger (all terminal)

1. Focused initial RED: `54776 / bb97f4 -> fc5358`, exit 1, one failure and
   one warning in 1.29s. Exact command:

   `.venv/bin/pytest -q tests/integration/search/test_search_operation_budget_drain.py::test_unregistered_search_drain_covers_queued_reserve_before_claim --tb=short`

   All preclaim assertions reached. The real sealed-owner exception acquired
   a genuine opaque cleanup note; pytest matches notes as well as the message,
   so the initial anchored regex incorrectly rejected it. Corrected only that
   new test's observation to exact type/args plus identity, without formatting.
   This first failure was a test-observer defect, not evidence of a production
   regression or of successful D cleanup.

2. Focused final: `36558 / a7e486 -> 7e2207`, exit 1, one failure and one warning
   in 1.34s. Same exact command. All reached assertions listed above hold; the
   authentic D failure occurs at awaiting cancellation, as described above.

3. Ruff `0734aa`, terminal exit 0, commands:

   `.venv/bin/ruff check tests/integration/search/test_search_operation_budget_drain.py`

   `.venv/bin/ruff format --check tests/integration/search/test_search_operation_budget_drain.py`

   Output: `All checks passed!` and `1 file already formatted`. No source
   modification occurred after the focused final test or these checks.

4. Complete module: `22937 / 227ffb -> 3567ae`, exit 1, three failures and one
   warning in 2.27s. Exact command:

   `.venv/bin/pytest -q tests/integration/search/test_search_operation_budget_drain.py --tb=short`

   Preserved existing failures:
   `test_actual_wrapper_joins_search_reserve_worker_before_reconciliation` and
   `test_unregistered_search_drain_covers_late_reserve_commit` both reach actual
   `provider_operations_unproven` caused by `operation_coverage_unproven`, then
   their unchanged `_cleanup` raises `owner_recovery_required` (lines 382/431
   through helper line 315). Their settlement assertions are not reached or
   relabeled passing. New test fails at the exact later boundary above and
   preserves the primary error instead of masking it during final cleanup.

All three runs retain the existing LangChain `allowed_objects` pending
deprecation warning. No warning suppression was added. I2 remains root's
separate-shell design adjudication; M1 remains scoped follow-up. No full 233
rerun, broad test discovery, held-draft collection, network, Git action,
environment install, external service, process discovery, child agent or other
source edit occurred.

## Freeze and ownership handback

Before capture was verified against the released baseline, then independently
checked after writing the snapshot (`122f48`, terminal 0):

- Before SHA256: `b92babd020f61b0c9f51bbd5f75eaec42ff359ecb262c6bf8030b3f0f752ed54`
- Final SHA256: `d5db0a1024fdd1079d2fcdc01f9e1be6fd147333a0907051a4a48d99f19ea863`
- Manifest SHA256: `d6a639ed69f3eb02c69d8b8bac916ad8f9bc0f83ed177fcad2d549196b9b3ec0`
- Full-context patch SHA256: `c98c2c1380726bc759e9441d82caf23f968b2eb2abca2c37f5e9bc9e409adf7e`

Artifacts share `.superpowers/sdd/search-status-workflow-start-I1-fix` prefix:
`-before.py`, `-manifest.json`, `.patch`, and this `-report.md`.
The manifest carries before/final hashes for all 15 prior Increment A files.
Fresh shell hashes (`3d3b34`, terminal 0) confirm all other 14 still match the
prior freeze. An independent second hash pass (`b33c69`, terminal 0) confirms
the final test, snapshot, new manifest and patch; hashing exactly the first 431
lines of the final test gives the same released before hash, independently
confirming original helpers/tests were not changed.

All test/static handles are terminal; source is frozen. Sole runtime and the
one test-source ownership are explicitly returned to root. Root owns fresh
affected proof and independent re-review. This delivers the distinct missing
source-fidelity witness, with actual remaining D failure exposed, and does not
claim passing integration, whole-workflow acceptance or completion of the goal.
