# Successful-terminal search revocation replay test preparation

Status: **SOURCE-PREPARED ONLY** on 2026-09-23. No Python, imports, pytest,
Ruff, mypy, SQL, Node, or other runtime/static execution was performed. These
tests have not been observed RED or PASS and do not accept the accounting
repair. The accounting owner retains the sole runtime lane and both accepted
first-finalization corrections.

## Owned source

- `tests/integration/search/test_search_revocation_successful_replay.py`

No production, existing test, or shared-helper source was edited. The new file
reuses `_started_revocation_case` without changing it and uses the current
genuine provider/budget fixtures.

## Numbered case inventory

1. **Succeeded exact-usage terminal replay.** Builds a genuine reservation,
   persisted/consumed search route, call, sent/network-starting transition,
   provider-attested exact-usage receipt, succeeded call, and real guard
   settlement. Two real `SqlProviderCallsRevocationPort` reconciliations must be
   read-only and retain the exact whole route, consume marker, call,
   reservation, and single ledger row.
2. **Succeeded conservative-full-reservation receipt terminal replay.** Uses a
   signed successful receipt whose accounting basis is
   `conservative_full_reservation` and whose usage equals the authentic
   reservation ceiling, as required by
   `BudgetEvidenceService.require_provider_usage_receipt`. The same two-replay,
   read-only, exact-chain assertions apply; the ledger must charge the reserved
   amount and record conservative settlement.
3. **Historical replay after unrelated monthly commitments change.** Proves one
   successful target replay, then creates a separate genuine settled route/call/
   receipt/ledger commitment in the same month through the same guard. Target
   replay must still be read-only and validate the retained historical proof,
   without recomputing it from current monthly totals.
4. **Tampered signed receipt.** After one valid terminal replay, changes only the
   signed receipt body in both call and ledger while retaining its original
   commitment columns. Replay must reject
   `budget_usage_receipt_invalid_unknown_overage`, preserve the corrupt source
   and accounting rows byte-for-byte, and let the real outer revocation port
   write exactly the freeze and owner-alert quarantine settings after rollback.
5. **Coherent contradictory route/call binding.** After one valid terminal
   replay, changes the retained route and call to the same different request ID
   while leaving the authentic reservation unchanged. Foreign keys are disabled
   only on the corruption connection and restored in `finally`. Replay must
   reject `budget_terminal_settlement_unproven`, execute no writes, preserve the
   contradictory source/accounting state for investigation, and create no
   cryptographic-evidence quarantine because this reason is not a
   `BudgetEvidenceQuarantined` reason.

## Evidence boundaries

- Target snapshots detach every selected row into primitive tuples inside the
  UoW callback. They include `SELECT *` for the exact target call, reservation,
  and unique ledger plus the retained route setting and consume marker.
- Successful and non-quarantinable rejection replays install a scoped
  SQLAlchemy statement listener and positively allow only reads or transaction
  control. Unknown/write-prefixed statements fail the assertion.
- The tampered-receipt replay uses the same scoped listener but permits exactly
  the two actual outer-owner `runtime_settings` inserts whose bound keys are the
  cloud-egress freeze and owner alert. Protected chain equality is asserted
  independently before and after rejection.
- Every statement listener is removed in `finally`; the foreign-key corruption
  hook is restored and checked in `finally`. No cursor result, engine, SQL row,
  or custom module dataclass leaves a `run_sync` callback.

## Dependency assumptions for runtime owner

1. `_started_revocation_case` remains importable from
   `tests/integration/search/test_search_revocation_accounting.py` and returns
   its genuine factory, clock, guard, route, claim, and real revocation port.
2. `_settled_route` continues to accept the optional `budget_guard` argument so
   the unrelated commitment is created through the target case's exact guard.
3. Search pricing retains `missing_evidence_policy` equal to
   `conservative_full_reservation`; therefore a successful conservative receipt
   is permitted only with `billable_usage` exactly equal to the reservation
   ceiling. Omitting the receipt would exercise missing-evidence quarantine,
   not the required successful conservative-receipt replay.
4. The actual outer `SqlProviderCallsRevocationPort` continues to translate
   `BudgetEvidenceQuarantined` into rollback, detached freeze/alert writes, and
   the exact `PermissionError` reason. Plain terminal relational contradiction
   remains fail-closed without evidence quarantine.
5. Runtime ownership must re-read this source after the accounting author's
   concurrent fixes, then run the file first as RED evidence and later in the
   focused combined gate. This preparation deliberately makes no syntax,
   collection, RED, or PASS claim.
