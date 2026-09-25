# Capacity probe timeout: bounded source diagnosis

Source-only, 2026-09-24. Used the systematic-debugging skill to trace the actual failure before considering a correction. No Python/source edits, imports, tests, runtime, Git or network. No timeout widening is proposed.

## What the evidence establishes

ROOT's `owner-lockout-record-connected-result2.json` reports four passing cases, then `owner_lockout_canonical_wait_timeout` at `_snapshot_probe` → `_canonical_await`. The parameter is `six-artifact-slots` (4,091 members). It does **not** locate which inner await/work stage consumed the deadline or demonstrate CPU contention. ROOT's isolated same-bounds retry is the appropriate next discriminator, not an inferred successful optimization.

The one 10-second wait at `tests/owner_lockout_support.py:953–966` covers the whole `invoke` coroutine in `test_owner_lockout_record_boundaries.py:138–160`: positive snapshot, seed, independent selector inspection, full pre-operation database snapshot, negative production snapshot, full post-operation database snapshot, rollback and genuine original exit. The outside durable snapshots are separate waits. Thus the observed error is not a measurement of only production member materialization.

## Concrete avoidable work

`owner_lockout_repositories.py:1061–1079` receives the complete actual selector result, builds and sorts every `RetirementMember`, constructs/validates the snapshot and calculates preserved state, then calls `require_retirement_capacity`.

For 4,091 rows, `require_retirement_capacity` (`owner_lockout_records.py:466–479`) immediately rejects `4091 + 6 > 4096`. Before reaching that known rejection, `_member_from_row` (`owner_lockout_repositories.py:363–407`) performs two canonical projection commitments per member—8,182 total—plus UUID/timestamp/version/lifecycle validation. Each private commitment includes purpose-key derivation/HMAC and a commitment model. Snapshot sorting/validation and preserved-state work follow. None can make the member-count impossibility acceptable.

The 4,097 case follows a materially cheaper path: `_select_prior_in_tx` (`412–432`) rejects at its existing >4,096 bound before member models/commitments are built. Its earlier passing result therefore does not refute excessive materialization cost in the slightly smaller 4,091 case.

**Safe narrow candidate, if ROOT decides a correction is needed:** after the real complete `_select_prior_in_tx` result, before member construction, reject `len(packed) + 6 > 4096` with the existing `owner_lockout_retirement_capacity_exceeded`. Retain scope/epoch checks, the actual selector and its complete scope/link validation, its >4,096 error, and the final `require_retirement_capacity(snapshot)` for admitted counts. Do not truncate rows, change the six-slot rule, return synthetic authority, alter snapshots, or bypass the 2,048-member receipt-byte test. This early rejection is acceptance-equivalent: an over-count set can never succeed. For additionally malformed over-capacity rows it can change which rejection wins (member-projection/preserved-state validation versus capacity); do not describe it as universal error-precedence equivalence. It performs no effects and grants no authority.

Placing the count check after the awaited selector still pays SQL/packed-result transfer cost; it specifically removes member construction and later work. The source alone does not establish that this reduction is sufficient for the current deadline. No broader generic transfer or cryptography optimization is justified by this result.

## Complexity and test work

- `_seed_total_members` (test 101–128) inserts `total - existing_count` credential rows individually, with actual constraints/indexes, inside the same owner original. This is approximately linear SQL-call volume plus database index maintenance, not an identified Python quadratic loop.
- The test `inspect` branch (181–201) runs the real selector again and checks exact count. For 4,091 it does not build member commitments; the 2,048 branch does so intentionally to prove the byte-limit case satisfies the member-count/snapshot-size constraints.
- `_snapshot_in_uow` (`test_search_status_budget_writes.py:284–296`) selects every table and orders by all columns; the two in-probe calls each materialize the complete staged database. This is substantial deliberate unchanged-state evidence, not redundant authority work to discard without changing the test contract.
- Production selection is bounded to 4,097 aggregate rows, performs constant-family SQL queries, and packs each row. Per-member linked-record queries occur only for relevant linked families; the added capacity credentials have no such link lookup. Member and snapshot sorting is O(n log n); per-row canonicalization/HMAC work is linear in total row data. No avoidable quadratic membership scan was found in this path.
- Worker-result inspection uses identity sets/dictionaries (`repository_facade.py:64–112,1361+`); async result-source adoption likewise uses sets (`async_unit_of_work.py:227–270`). Neither shows a list-based O(n²) deduplication explanation here. Their existing ownership/retention checks must not be weakened.

## Pins and disposition

- Test `test_owner_lockout_record_boundaries.py`: `191fc3521c41c486ff89a93876a44efe5bd638b4b6ece78992342ace5186b0a3`.
- Repository `owner_lockout_repositories.py`: `95dd41d9898f753acbc69dcd4a3d9be6540fb3aa1133b24a7ab60f513584bfce`.
- Records `owner_lockout_records.py`: `ceb067e35ddc56a023995a3be467f77a59b6864f8c7d9bb8b788c7971954595a`.

Concrete finding: an impossible count is rejected later than necessary. Confirmed timeout root cause: **not established by the saved aggregate trace**. Keep the unchanged bound and full cleanup custody; await ROOT's isolated observation before attributing failure to load or selecting an implementation correction. This report adds neither tests nor a plan/matrix.
