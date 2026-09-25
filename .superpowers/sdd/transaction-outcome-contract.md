# Original transaction outcome — bounded internal contract

2026-09-23. Root implementation decision under delegated minor-design authority.
Prerequisite for accepted Search Status Task 3 section 10 original-UoW commit
and exit acknowledgement. No change to audit policy, release authority, SQL
retry policy, admission ownership or user-visible API. Not full Task 3.

## Evidence and approach

Current sync UnitOfWork `_finished` conflates commit and rollback and is set in
rollback's finally even when rollback fails. Async `_terminal_call` preserves
worker completion through cancellation but may rethrow cancellation instead of
the successful worker result; `_release_terminal_ownership` then clears `_sync`.
Neither exception type, inactive/closed state nor missing SQL row proves rollback.
See `search-status-writer-current-source-map.md` and current three source files.

Selected approach: retain one immutable content-free observation per original
UoW. Alternatives rejected: using post-commit signals (before exit, no original
outcome), or storing callbacks/results in a generic transaction broker (unneeded
new scheduler/ownership). No extra task, connection or transaction is introduced.

## Exact service value and read interface

In `services/transactions/protocols.py` add a frozen/slotted `TransactionOutcome`
with exact fields:

```python
transaction_id: UUID
state: Literal["not_started", "active", "committed", "rolled_back", "unknown"]
exit_complete: bool
```

Construction validates exact non-nil UUID, exact closed string and exact bool;
active + exit_complete is invalid. `not_started` means no successful BEGIN was
observed; it never proves rollback. Identity is unique per actual sync UoW,
generated internally, not a caller-supplied constructor argument.

Add separate runtime-checkable `TransactionOutcomeSource` protocol:
`@property def transaction_outcome(self) -> TransactionOutcome | None: ...`.
Do not add methods to the existing broad sync/async protocols or break their
current structural users. Both real adapters implement the property. A value
alone is observation, not mutation authority: the private Search Status bridge
must bind its exact claimed original UoW/source and identity, then acknowledge
its result at most once. Consumers cannot supply a fabricated value as authority.

Sync returns a value immediately after construction; async returns None until
its actual sync UoW exists. Async before-entry cancellation/close may remain
None. Once a transaction ID exists, it is stable across worker callbacks,
commit/cancellation, close retries and post-exit reads. Old snapshots are frozen.
No rows, errors, callbacks, task, connection, SQL, provider data or candidate
result is retained in this value. Only one latest outcome retained per UoW.

## Sync state machine

- Constructed: not_started, exit false. Successful BEGIN: active, exit false.
- Entering actual connection.commit: state unknown before driver call. A normal
  return establishes committed ONLY if the prior state was active. Any driver
  exception leaves unknown. A later successful commit/rollback must never upgrade
  unknown: the original commit may already have taken effect before raising.
- Entering actual connection.rollback: state unknown before driver call. A normal
  return establishes rolled_back ONLY if the prior state was active. A driver
  exception leaves unknown, including later successful connection.close.
- Existing `_finished`/active/exception/cleanup behavior is preserved; this change
  observes original outcome, not a new permission to retry or skip cleanup.
- Successful actual connection close sets exit_complete true without changing
  committed/rolled_back/unknown state. Close failure leaves it false for a real
  owned retry. No connection / failed entry closed before any successful BEGIN
  may become not_started + exit true; that is not a rollback claim.
- Keep snapshot replacement coherent using a short thread lock. Never hold it
  across SQL or connection close; in-flight terminal calls are observable unknown.

## Async retention and exit

Property reads the original sync snapshot while held and returns a new immutable
snapshot with exit_complete false until BOTH original SQL connection close and
actual async ownership/writer-lock/result-source release have completed. The
state/ID remain those of the sync transaction even if commit raises cancellation.
Cache the last original value before clearing `_sync`, and mark exit complete
only after release succeeds. Release failure leaves the cached exit false and
permits only existing owned close/release recovery, not new transaction work.
The post-unlock result-source-release stage needs its own bounded completion
flag, independent of `_owns_lock`: it must be retryable after the lock is already
released. Do not clear the original `_task_owner` until that stage has succeeded;
same-task close recovery remains required. Idempotent repeated clearing is safe
only after actual SQL close and writer-lock release. A confirmed pre-effect
owner-release failure may retry that existing stage; an ambiguous callback
failure is not evidence that ownership was released. No generic callback retry
or observer takeover authority is introduced.
No use of `sync.active == false` as proof of commit. Preserve fixed signal and
result-quarantine behavior. Property performs no SQL, awaits or ownership changes.
After successful exit it remains readable without retaining `_sync` or a task.
This accessor does not call the loop-affine admission tracker from a worker.

## Authorized future implementation files

- `apps/core/src/tuntun_core/services/transactions/protocols.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py`
- `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py`
- New `tests/integration/storage/test_transaction_outcomes.py`
- Own `.superpowers/sdd/transaction-outcome-*` artifacts.

No production edits before genuine test-first runtime release from root. Runtime
currently belongs solely to search_status_accounting_verifier_implementation.
Other agents are source-only. No imports/tests/Python/SQL/Node, no Git writes,
installs, network, live targets or credentials. apply_patch for all local writes.

## Required test matrix

New test module uses genuine migrated_database + real sync/async adapters for
success/rollback/cancellation/retained identity. Reuse bounded scripted driver
failure helpers from existing test_transactions.py only for ambiguous driver
failures; these tests inspect the real UnitOfWork's recorded state, not mocks.

1. Constructed/no-entry, successful begin, immutable old snapshot; actual commit
   retains ID, reports committed before exit but exit false, then true afterward.
2. Explicit rollback, implicit normal exit and exception exit report rolled_back
   and actual persisted row absence. Commit reports row present.
3. Failed commit followed by successful rollback/close remains unknown; failed
   rollback followed by close remains unknown. Do not manufacture rollback proof.
4. Committed then preterminal close failure: committed/exit false until owned
   retry, then same ID/committed/exit true. Rollback equivalent and repeated close.
5. Failed entry never looks committed/rolled_back. Separate UoWs have distinct IDs.
6. Exact dataclass field/type validation and frozen/slotted shape; existing base
   protocols and new outcome source structurally match their intended adapters.
7. Actual async run_sync reads same ID as owning facade; construction returns
   None. Successful commit and rollback survive `_sync` clearance after exit.
8. Cancellation delayed until original successful commit then close yields
   committed + exit true while caller still receives CancelledError; row exists.
9. Cancellation during original run_sync (real insert) then implicit rollback
   yields rolled_back + exit true; row absent. Use Events, no sleeps as proof.
10. Async preterminal close failure retains state/ID and exit false until same
    owning task's aclose completes; preserve factory writer lock ownership.
11. Async cancellation + original commit failure does not turn exception into
    rollback proof; original driver failure recorded unknown through actual exit.
12. Async ownership-release failure after actual SQL close retains cached state
    and exit false, then existing owned retry can establish complete exit.
    Separately test result-source-release failure after lock release: retain
    original task ownership and pending release state until same-task retry;
    cross-task retry cannot claim completion. Repeat close after success is a
    read-only no-op with the same outcome.
13. Terminal state observations contain only exact primitive value fields, not
    worker results/SQL connection/tasks/errors, and snapshots remain immutable.

TDD: initially missing accessor/API may fail; report honestly as prerequisite
failure, then observe relevant behavioral assertions before production change.
Never count a syntax/fixture mistake as behavioral RED. No broad collection of
future Search Status persistence tests. Final regression must include existing
test_transactions.py and test_async_transactions.py plus new outcome tests,
Ruff and source-aware mypy for three changed production files. Scoped review
must independently check unknown-state monotonicity and exit-release ordering.
