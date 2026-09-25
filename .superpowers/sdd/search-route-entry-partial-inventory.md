# Owned search route partial-entry inventory

## Scope and read witness

- Exact singleton: `tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_partial_entry_recovers_before_owner_returns` (body observed at lines 360-453).
- This is the recovered partial-entry case immediately after the constructor case. It is not the factory-failure, constructor-failure, unknown-commit, or parametrized SQL-fault case.
- Read-only source witness captured at `2026-09-24T06:32:42Z`. No import, collection, test, lint, formatter, application runtime, native operation, robot/VPN operation, installed-database operation, network access, cleanup, or Git write was performed.
- The listed source paths were already dirty in the shared worktree when read (`M` for both unit-of-work files and `route_authorization.py`; `??` for `operation_handoff.py`, `status_writes.py`, and the test). These hashes identify the exact bytes inventoried; they are not a clean-tree or provenance claim.

| Read source | SHA-256 |
| --- | --- |
| `tests/integration/search/test_search_owned_route_entry_faults.py` | `6e94104629537c6525d4527e4fde0553675e6a1d0fd98df25a9b9218a5c3021f` |
| `apps/core/src/tuntun_core/services/search/route_authorization.py` | `18f2e2fbf61252405435e76674abdb3aafe6a7674c38e70b0fe55c95f182bb35` |
| `apps/core/src/tuntun_core/services/search/operation_handoff.py` | `14bc25e723e5e322ac0d8f804359b5f5f6c4351eaa02b9e1ddbf0a396dfb39fc` |
| `apps/core/src/tuntun_core/services/search/status_writes.py` | `b20942e10acda979dbeb2190eeeb7285f1ad3c5696757c707366f45e87879242` |
| `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py` | `6a0fb07c17dc1297c222b8e721dae92d2bb173c622d546642bab6e29bc6e8963` |
| `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py` | `b00ee41d8c2a8ba6f8cdd7fde7a3d1e400a38e84b6ba75f1de139c940821dec0` |

The constructor region may be edited independently after this witness. Nothing was written to the test or production sources during this inventory.

## Exact fault and control-flow identity

The node saves the native `UnitOfWork.__enter__`, `UnitOfWork.__exit__`, and `AsyncUnitOfWork.aclose`, then installs three test-only wrappers:

1. `enter_then_fail(unit)` calls the real native `UnitOfWork.__enter__` through a successful `BEGIN IMMEDIATE`, asserts `unit.active and unit.connection is not None`, records that exact native unit, and raises the primary `_EntryFault("private failure after real BEGIN")`.
2. `fail_first_exit(...)` records calls for that exact native unit and raises `RuntimeError("private first native exit failure")` only on the first exit call. A later exit delegates to the saved native exit.
3. `owned_recovery(original)` intercepts `AsyncUnitOfWork.aclose` only for the exact factory original while terminal release is incomplete. It observes the retained active transaction in the actual cleanup owner, probes pending state, pauses, then invokes the saved native `AsyncUnitOfWork.aclose` on that same original and records the recovery task and transaction ID.

Production control flow is important here. `SearchRouteTurnLifecycle.close_owned_turn` notes the returned original before awaiting `original.__aenter__`. Although the synchronous/native enter completed, the asynchronous `__aenter__` raises, so lifecycle locals remain `entered == False` and `bound == False`. The exception path therefore calls `_status_route_entry_failed`, then the `finally` path calls `original.aclose()` rather than `original.__aexit__()`.

Inside `AsyncUnitOfWork.__aenter__`, the writer lock and factory owner have already been claimed and `_sync` already holds the real native unit. Its `_finish_exit` catches the injected first exit failure and records it against the primary, but `_release_terminal_ownership` refuses to release because `_sync` still exists and is not closed. Consequently the original, native transaction, task owner, factory owner, and writer lock remain live for same-owner recovery.

The saved `AsyncUnitOfWork.aclose` retries `UnitOfWork.close`. Native `_terminate(None)` rolls the active transaction back, closes the native terminal, and records `rolled_back` with native exit complete. Only then does async `_release_terminal_ownership` copy the outcome, clear `_sync`, release the factory owner and writer lock, clear `_task_owner`, set async `exit_complete`, and set `terminal_release_complete`.

Finally `_ack_route_original` sees matching transaction identity, `entry_settled`, `not bound`, complete release, and a complete `rolled_back` outcome. It acknowledges `"rolled_back"`, clears `slot.route_removal`, drops retained attempt references, and settles the attempt.

## Exact assertions owned by this singleton

### Fault-injection and paused partial-entry assertions

- Native entry must have produced a live unit: `unit.active and unit.connection is not None`.
- During intercepted recovery, `cleanup is not None and asyncio.current_task() is cleanup.owner`.
- The recovered async original is exactly `case.originals[0]`, and `original._sync is entered[0]`.
- `active = original.transaction_outcome` must satisfy `active is not None`, `active.state == "active"`, and `not active.exit_complete`.
- `case.slot.route_removal` must exist and retain that exact original.
- The attempt must be `entry_settled` but not `bound`.
- `attempt.transaction_id == active.transaction_id`.
- The attempt is neither claimed nor populated with a candidate.
- `database.factory._transaction_lock.locked()` remains true.
- At the producer-side pause, `len(case.originals) == len(entered) == len(exit_calls) == 1`.
- `case.slot.route_removal.original is case.originals[0]`.
- The original has not yet completed terminal release.
- `case.owner.record.cleanup is cleanup` and `not case.slot.finish_attempted`.

### Pending-owner probe assertions

The singleton calls `_probe_pending_in_actual_owner`, which requires all of the following while the first close remains unrecovered:

- The current task is the cleanup owner; the attempt owner is that same cleanup owner.
- The route attempt retains the exact singleton original and its settlement is the status manager's `_pending(slot)` result.
- The record retains its lease, cleanup object, producer-quiescent signal, and phase; the lease is non-null and the cleanup identity is unchanged.
- `finish(record, "CLEANUP_FAILED")` returns `None`, does not set `finish_attempted` or a finish permit, and does not change the retained record tuple.
- A reentrant `close_owned_turn` from the authorized owner raises `PermissionError` before another factory call: the factory-task count is unchanged.
- The same route attempt and original remain installed, the retained record tuple remains identical, and the slot is neither finish-attempted nor retired.
- The probe records exactly the current task for later cardinality/identity checking.

### Recovered terminal assertions

- `probe_errors == []`.
- There is exactly one recorded recovery and exactly one pending-owner probe.
- The recovered original is `case.originals[0]`, and the recovery task is `cleanup.owner`.
- The retained transaction identity is an exact, non-zero `UUID`.
- The final `transaction_outcome` exists and has the same transaction ID.
- The final outcome is exactly `state == "rolled_back"` with `exit_complete is True`.
- `original.terminal_release_complete is True`, `original._sync is None`, and `original._task_owner is None`.
- The factory transaction lock is no longer locked.
- The original attempt settlement is done, `case.slot.route_removal is None`, and `case.slot.route_removal_ack == (attempt.token, "rolled_back")`.
- At least one primary note contains `"cleanup failure"`; no primary note contains the secondary error text `"private first native exit failure"`.
- No commit signal was emitted and the database snapshot is byte-for-value equal to the pre-fault snapshot.

### Shared harness assertions exercised by this node

- Factory and route entry run only in the cleanup owner task; the cleanup task differs from the calling body task.
- Exactly the recorded primary is the route error and cleanup settlement error; route and factory task lists each contain only `cleanup.owner`.
- The cleanup owner is done, is not cancelled, and its result is the settlement result.
- The body cancellation receives exactly `additional search cleanup failure: _EntryFault`.
- The status slot remains installed, not retired, with no finish permit; acknowledged cause generations remain zero; cleanup scopes remain unapplied; the cursor is unchanged; there are no network calls.
- Producer quiescence is handed off once with the original `CancelledError` identity.
- Harness exit requires every factory original to have `terminal_release_complete`.

## Native outcome, release, and task semantics

- **Outcome:** this is a genuine active transaction, not a no-transaction entry. `UnitOfWork.__enter__` has changed the native outcome from `not_started` to `active` before the primary is raised. The first injected exit failure prevents rollback/close, so the observable async outcome stays `active`, carries a stable non-zero transaction ID, and has `exit_complete == False`. Same-original recovery performs native rollback and ends at `rolled_back`, same transaction ID, `exit_complete == True`.
- **Release:** terminal release is deliberately false while the native unit remains open. The async wrapper must not clear `_sync`, `_task_owner`, factory ownership, or the writer lock at that point. Release becomes true only after the retry closes the native unit and the async release stage clears ownership and lock state.
- **Task:** factory acquisition, route close, partial-state observation, and recovery all occur in the one cleanup-owner task. The lifecycle retry is a direct await on the same original; there is no new factory result and no shield-created replacement recovery task. The internal worker task used by `_terminal_call` is only the executor-call carrier and does not own lifecycle recovery authority.
- **Status attempt:** the exact original is retained before entry observation. Failed entry marks the attempt settled and pins its transaction ID, but does not bind, claim, seal, capture, or create a candidate. While active recovery is pending, finish remains fenced and reentry cannot allocate another original. After affirmative rollback and terminal release, acknowledgment is `rolled_back`, not `no_transaction` or `unresolved`.
- **Errors:** the primary `_EntryFault` remains the propagated route/cleanup error. The first native exit failure is secondary diagnostic evidence only. Error annotation must bypass the primary's overridden `add_note`; the secondary message itself must not leak into the note text.

## Distinctions from the constructor-failure singleton

| Property | Constructor failure | Recovered partial entry |
| --- | --- | --- |
| Fault point | Replacement `UnitOfWork(engine)` raises before `_sync` receives a native unit | Real native `UnitOfWork.__enter__` completes `BEGIN IMMEDIATE`; wrapper then raises |
| Native transaction | None | One exact active native unit and transaction |
| `transaction_outcome` before recovery | `None` | `active`, stable non-zero transaction ID, exit incomplete |
| Attempt after entry failure | `entry_settled`, not bound, transaction ID `None` | `entry_settled`, not bound, transaction ID pinned from active outcome |
| Ownership while observed | Async cleanup has already released task/factory/lock ownership | Same cleanup owner retains original, native unit, factory ownership, and writer lock |
| Recovery requirement | No native transaction exists; release completes directly | Same original must retry native close in the same cleanup-owner task |
| Final acknowledgment | `no_transaction` | `rolled_back` |
| Final outcome | Still `None` | Same-ID `rolled_back`, exit complete |
| Pending probe | None | Finish fencing, retained record tuple, and no second factory call are observed before recovery resumes |
| Secondary cleanup failure | None | First native exit failure is annotated without replacing the primary |

Both cases share a lifecycle-level subtlety: asynchronous `__aenter__` did not return, so lifecycle `entered` and `bound` remain false. Only the partial-entry case nevertheless has a successfully entered native transaction underneath and therefore requires affirmative same-original rollback evidence.

## Boundaries and future evidence requirements

- This inventory establishes only a source-reading witness at the hashes above. It does not establish test collection, execution, native success, runtime safety, release readiness, cleanup authorization, or any approval.
- The evidence-bearing boundary is this exact singleton plus the shared `_entry_case`, `_assert_cleanup_error`, `_probe_pending_in_actual_owner`, and `_quiesce_producer_once` helpers it actually invokes. Factory, unknown-commit, SQL-stage, and other route nodes are outside this case's proof.
- Any future completion claim for this node must show the exact node was collected and passed from the intended environment, and must identify the source hashes actually exercised. A pass against different bytes does not validate this read witness.
- The future evidence must preserve the paused-state observation before recovery is unblocked: one original/native unit/failed exit; active same-ID incomplete outcome; retained task/original/lock; entry settled but unbound; pending settlement; finish fencing; no replacement factory call.
- It must also preserve terminal observation after recovery: one same-owner same-original recovery; affirmative same-ID rollback; native and async exit complete; `_sync` and task owner cleared; factory lock released; attempt settled and acknowledged `rolled_back`; primary identity retained; secondary diagnostic not promoted; no network call, no commit signal, and unchanged database snapshot.
- Harness teardown is not recovery evidence: it runs only after the test-specific recovery gate has unwound and merely checks that originals are already terminally released.
