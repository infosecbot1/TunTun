# Retained route-cleanup original: pre-entry exit observation

2026-09-23. Independent source-only review `/root/unsent_preentry_outcome_contract`;
root also read native exit/entry and the relevant protocol/outcome tests. This
artifact is next-design input, not an implementation release or proof of a fix.

## Contract gap

`AsyncUnitOfWork.transaction_outcome` deliberately stays None before sync UoW
allocation, including after close-before-entry. The existing test at
`tests/integration/storage/test_transaction_outcomes.py:310` requires this behavior.
None cannot distinguish an unreleased pre-entry original from fully completed
cleanup; inventing a rollback or transaction ID would violate the source contract.

The native `_terminal_release_complete` bit already supplies the missing fact. It
is set only after SQL closure (if allocated), factory owner/lock release, retained
result-source release and task-owner clearance. A source-release failure can occur
after the lock is gone, so unlocked alone is not enough. Root read these stages at
`apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:266`.

## Smallest recommended addition

Expose read-only `terminal_release_complete: bool` on native AsyncUnitOfWork via
a separate observer protocol. Do not add it to UnitOfWorkProtocol or
AsyncUnitOfWorkProtocol, alter TransactionOutcome's fields/states, mint an early
identity, or change native cleanup ordering.

The future lifecycle can settle its exact retained original as never-created only
after entry has settled, original-task cleanup has run, no callback was bound or
claimed, and both observations agree: transaction_outcome is None and
terminal_release_complete is True. This is not SQL rollback and not general
permission to replay. A real not_started transaction has its real ID and follows
the existing transaction-observation branch instead.

## Exact native test matrix

1. Extend close-before-entry: flag initially false, then true after aclose while
   outcome remains None; idempotent close; later entry rejected.
2. Cancel while factory lock is held by a separate owner. No sync constructor or
   owner claim occurs. Flag stays false through cancellation, becomes true after
   same-task aclose; the original must not release the other owner's held lock.
3. Fail `_claim_owner` before success versus fail sync construction after successful
   owner claim. Both outcomes stay None; owner-release counts are zero versus one.
   Both release their own acquired lock; successful full cleanup sets the bit.
4. Real failed BEGIN and successful BEGIN followed by entry failure retain the
   actual transaction ID. Known not_started is not None; successful BEGIN cleanup
   is real rolled_back. Incomplete close keeps the flag false until owned recovery.
   Reuse native partial-entry seams in test_async_transactions.py:1235.
5. Preallocation failure plus result-source release failure: outcome None, bit
   false even after writer unlock, exact original task retained. Foreign aclose
   rejects; same-owner recovery changes bit to true. Extend entered-transaction
   owner/source-release faults at test_transaction_outcomes.py:582 with this bit.

The observer removes a liveness gap in acknowledging retained originals. It does
not alone implement owned route removal, transaction recovery orchestration,
terminal search completion, historical authority or any Phase 1 acceptance gate.
