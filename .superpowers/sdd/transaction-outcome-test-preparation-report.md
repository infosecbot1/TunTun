# Transaction outcome tests — source-only preparation

Prepared 2026-09-23 by transaction_outcome_test_preparation. Scope: only the new
`tests/integration/storage/test_transaction_outcomes.py` and this report.

The new module was handed back to root at SHA256
`059fa4de7b4e1f9aad1fc976251a241e8f0ee67bf7834eb0121733f46fd30626`
(643 lines). Root confirmed sole runtime ownership before handoff. The preparer
has ceased test-file edits; root may now execute and revise it. The test file was
quarantined throughout preparation.

## Status and evidence limits

SOURCE PREPARED ONLY. No test, import, Python, SQL, Node, collection, lint, Git
write, installation, network, credential access, or live-target operation was
performed. No runtime success, behavioral RED, or fixture validity is claimed.
17 named test functions and 37 parameter-expanded cases are a manual source
count, not a pytest collection result. Source inspection, text searches, line
counts and SHA256 hashing were the only inspection mechanisms.

The missing outcome API is accessed inside test functions and helpers through
the existing protocols module. It is not imported as a new top-level name, so
the intended initial failure can identify the missing accessor/API instead of
blocking the whole module on a missing named import. Root must distinguish such
prerequisite failures from actual behavioral RED and from syntax/fixture errors.

## Exact prepared test inventory

1. `test_sync_construct_begin_commit_and_exit_keep_identity_and_old_snapshots`
   (1): genuine BEGIN, insert, commit, persisted row, retained ID and old values.
2. `test_sync_rollback_modes_retain_identity_and_remove_actual_row` (3): explicit,
   implicit normal, and exception exit; real persisted row absence.
3. `test_sync_close_without_entry_is_not_a_rollback_and_ids_are_distinct` (1):
   separate internally assigned IDs, repeated close, rejected entry after close.
4. `test_failed_driver_commit_remains_unknown_after_later_success` (2): failed
   original driver commit followed by a successful commit or rollback and close.
5. `test_failed_driver_rollback_remains_unknown_after_successful_close` (1):
   original rollback driver failure stays unknown despite successful close.
6. `test_sync_driver_close_failure_requires_owned_retry` (2): committed and
   rolled-back real connections; one pre-effect driver close fault, owned retry,
   repeated close, unchanged ID/state, corresponding actual row presence/absence.
7. `test_failed_begin_never_claims_rollback_or_commit_and_retains_id_on_close_retry`
   (1): BEGIN failure plus initial close failure, then successful owned close.
8. `test_outcome_value_has_exact_frozen_slotted_content_free_fields` (1): exact
   annotations, slots, fields, allowed combinations, and frozen field assignment.
9. `test_outcome_value_rejects_invalid_field_types_and_values` (12): nil UUID,
   UUID string, None and integer identities; invalid state values/types; integer,
   None, and string values instead of exact bool.
10. `test_outcome_value_rejects_uuid_and_string_subclasses_and_active_complete`
    (1): exact UUID/string rejection and invalid active + exit complete.
11. `test_outcome_source_is_separate_from_existing_protocols` (1): real sync and
    async structural protocol matching; base protocols remain without accessor;
    async construction and close without entry retain None.
12. `test_async_worker_identity_and_terminal_snapshot_survive_sync_clearance`
    (2): actual run_sync reads the original ID; commit and rollback observations,
    real row effects, immutable pre-exit values, post-exit reads and repeated close.
13. `test_cancelled_original_commit_still_reports_committed_after_actual_exit`
    (1): real original commit completes before cancellation; caller still receives
    CancelledError, outcome remains committed, actual row exists, ownership clears.
14. `test_cancelled_original_insert_rolls_back_then_retains_outcome` (1): actual
    worker insert is held by an Event, then cancelled; original implicit rollback,
    row absence, final retained identity and rolled_back outcome.
15. `test_async_connection_close_failure_retains_outcome_and_writer_ownership`
    (2): actual commit/rollback before pre-effect connection close fault; original
    task and factory writer ownership persist until the same task retries close.
16. `test_cancelled_original_driver_commit_failure_remains_unknown_through_exit`
    (1): real UoW enters its original connection commit; Event-held driver failure
    overlaps cancellation; in-flight unknown, CancelledError with worker-failure
    note, actual close and row absence never relabel the transaction rolled_back.
17. `test_async_release_failure_masks_sql_exit_until_owned_retry` (4): commit and
    rollback crossed with owner-release and post-unlock result-source-release
    faults. Actual original connection is already closed; facade remains incomplete.
    A real returned worker record is retained before and after the fault. Original
    task ownership persists; another task's close is rejected without retrying;
    same-task close finishes release and empties retained sources; repeated close
    performs no extra release and preserves the final outcome.

## Source assumptions and mechanisms

- `migrated_database` remains the genuine private temporary migrated SQLCipher
  fixture. Successful persistence and cancellation tests use real UnitOfWork and
  AsyncUnitOfWorkFactory instances, genuine inserts, and actual post-exit SELECTs.
- Imports of existing storage test support follow the repository's existing
  `tests.integration.storage` import convention. The two existing scripted driver
  classes/helpers are reused only for failed driver operations and failed entry;
  they supply connection behavior to the real UnitOfWork, never fabricated outcome
  values or substitute UoW wrappers.
- Successful cancelled commit uses a wrapper that calls the original
  UnitOfWork.commit first. Its Event is signaled only afterward. Close faults and
  ambiguous cancelled commit faults are injected at the original owned
  SQLAlchemy Connection methods, preserving the real UoW outcome logic.
- Cancellation ordering uses threading Events, each with a ten-second bound;
  no sleeps are used as ordering evidence. Finally blocks release gates, drain
  worker-owning tasks with a bounded asyncio.wait, and close the factory. Nested
  finally ensures factory close is attempted even if task.result surfaces a
  prerequisite or worker failure. Same-task aclose is not moved into wait_for's
  separate task. Async timeout contexts bound ordinary waits/factory cleanup.
- `_sync`, `_task_owner`, writer-lock ownership, and retained-source collections
  are inspected only to assert the accepted internal lifecycle contract. Outcome
  shape is checked through exactly three dataclass fields with exact primitive
  value types; no result, connection, task, error, callback, or SQL field exists.
- Runtime exceptions for invalid value construction may be TypeError or ValueError
  because the contract specifies rejection, not a specific exception subclass.
- The amended contract's result-source-release retry requirement is included.
  No contract contradiction remained after root explicitly specified retention of
  original task ownership and a separate pending-release completion flag.

## Remaining validation and limitations

Root owns prerequisite/API failure observation, meaningful behavioral RED,
production implementation, execution of the full three-module regression, Ruff,
source-aware mypy for the three production files, and independent scoped review.
The preparer did not validate those steps. Existing fixed-signal, quarantine, and
broader storage behavior remain the responsibility of the original regression
modules, not duplicated in this focused module.

The suite directly observes unknown while a driver commit is in flight. It does
not separately create an in-flight successful rollback gate, exhaust every engine
connect failure, prove unique UUIDs statistically, or measure heap retention beyond
the exact value shape and explicit async ownership/source-clearance assertions.
The timeout bounds are test coordination bounds, not a claim that cancellation can
interrupt an arbitrary blocking SQL driver or forcibly stop the adapter's shielded
terminal worker. The existing scratch driver fixture assumptions require runtime
confirmation. No claimed test result substitutes for those checks.

## Source hashes at preparation

These are source snapshots read before root began production implementation;
later root edits may intentionally change them.

| Source | SHA256 |
| --- | --- |
| `.superpowers/sdd/transaction-outcome-contract.md` | `7dcb23158a9af1b8988b2c9a4e5d2a3770290b873860a8c7e15b38e06ca7ed36` |
| `apps/core/src/tuntun_core/services/transactions/protocols.py` | `4dd0c2102ae7330f5f3be5b109c554f4e24a7f400f294eda05b808b00e665db3` |
| `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py` | `3fce834e8c7bc59244868482c0dac1d6ace38a5fa512dd1db02d7b5cc0e72f2b` |
| `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py` | `a59eecb52a5d548ce048fea2185f806096b91ed5f6d7abf6bac6b3ab1e106da2` |
| `tests/integration/storage/test_transactions.py` | `4558d90e478dc52be302808f2cb041199d265d2a2adfd5d82ab5a2b3b3d395d2` |
| `tests/integration/storage/test_async_transactions.py` | `e3e4dac1030fcd3a463f04b653416a4f384df38428849bce67e9528f3f1db68d` |
| `tests/integration/storage/conftest.py` | `10f52a4a70d8de02758ba6c3518293558fc34621bdfd7eae0564d7d25885694d` |
| `tests/integration/storage/test_transaction_outcomes.py` | `059fa4de7b4e1f9aad1fc976251a241e8f0ee67bf7834eb0121733f46fd30626` |
