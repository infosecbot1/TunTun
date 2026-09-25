# Profile-search SQL integrity regression preparation

Date: 2026-09-23

## Frozen source

- Test source: `tests/integration/data_lifecycle/test_profile_search_integrity.py`
- SHA-256: `aeeb3a73f22edf415ceaa94a3e77d86d58f565dbd97810c8838e24b4d33531b4`
- The test source and this report are frozen at handoff. Any source edit requires an explicit ownership transfer and a new hash.

## Focused inventory

Ten test functions represent sixteen cases:

1. Empty search graph succeeds and preserves the exact source snapshot.
2. A genuine settled target route/receipt/marker/accounting graph raises exact `profile_search_evidence_retained` and remains byte-for-byte unchanged.
3. A genuine target settled route without a receipt raises retained evidence both with its valid marker and after narrowly removing that marker (two cases), proving route-independent discovery.
4. A genuine stored receipt whose route and marker are then removed raises exact `profile_search_receipt_orphan_unassignable`.
5. A malformed persisted receipt and a receipt stored under the wrong canonical turn key each raise exact `profile_search_receipt_integrity` (two cases).
6. One valid-shaped two-route receipt built from two independent genuine settled/stored chains is a combined counterexample with mixed subjects, households, and turns and raises receipt integrity; it is not independent proof of each mismatch axis, and no accounting row is fabricated.
7. A receipt-referenced route with a missing marker or a marker whose expiry mismatches the route raises receipt integrity for an unrelated third deletion target (two cases).
8. A marker whose genuine route and receipt are removed raises exact `profile_search_consumption_orphan_unassignable` both before and after marker expiry (two cases).
9. A complete canonical unrelated graph succeeds and preserves exact route, receipt, marker, provider-call, reservation, and ledger source bytes.
10. A pure three-case classifier regression rejects direct, comment-prefixed, and CTE-prefixed writes as unknown rather than silently allowing an unclassified statement.

All negative fixture mutations occur only after the relevant genuine producer chain has persisted its real route, marker, provider call, signed usage, settlement ledger, and SearchReceipt. Mutation callbacks consume/close their cursor inside `run_sync`, return `None`, and commit outside the callback. Adapter checks use only the public future method and compare complete before/after snapshots.

Every public adapter invocation, on both success and failure paths, is additionally wrapped by a scoped SQLAlchemy `before_cursor_execute` listener on the actual `route_database.engine`. Fixture mutations and snapshots occur outside the observation window. The listener records the executed statements, is removed in `finally`, and requires that validation executed observed SQL. It positively permits only `SELECT` and transaction-control statement classes (`BEGIN`, including the existing `BEGIN IMMEDIATE`, plus `COMMIT`, `END`, `RELEASE`, `ROLLBACK`, and `SAVEPOINT`). Every unknown class is rejected, including unclassified `WITH` and comment prefixes, so direct, comment-prefixed, and CTE-prefixed writes fail closed without asserting exact query or table spelling. This closes the rollback-write proof gap that committed-state snapshots alone cannot detect. It remains source-only prepared evidence until the runtime owner executes it against the published adapter.

## Producer and future dependency

The prepared source uses the confirmed current helpers from `tests/integration/search/test_search_receipts.py`:

- `_settled_route(*, async_uow_factory, route_clock, catalog, provider_reviews, budget_evidence, settle=True)`
- `_draft(route)`
- `_store(async_uow_factory, route_clock, budget_evidence)`

Its exact future production dependency is:

```python
SqlProfileDeletionSourceIntegrity(async_uow_factory)
await adapter.require_profile_search_cleanup_complete(profile_id)
```

At preparation time `SqlProfileDeletionSourceIntegrity` is not yet published from `tuntun_core.adapters.sqlcipher.data_lifecycle`. The blueprint's shared top-level `search_receipt_key_for_turn` and `parse_persisted_search_receipt` functions are also not yet published from `services/search/receipts.py`. These are known implementation prerequisites, not behavioral RED results. The later runtime owner must first land/confirm them and confirm the reused producer helpers before interpreting adapter assertions.

## Interface questions

No unresolved interface question remains for this bounded test source: the adapter location, constructor, async method, exact pending reasons, canonical ownership rules, and read-only contract are explicit. If production publishes a different symbol or signature, that is a contract change requiring owner direction rather than a test-side workaround.

## Source-only status

- Created only the named test module and this report.
- No prior prepared test, caller slice, production source, helper, migration, or ledger was changed.
- No Python/application import, pytest collection/execution, static analysis, SQL execution, Node, Git, network, device, credential, installed-state, external action, or child agent was used.
- No RED, GREEN, passing-test, production-integrity, destruction, archive-content, migration, acceptance, or release claim is made.
- Main accounting gates must not collect this future-dependency module until the adapter prerequisite is available.
