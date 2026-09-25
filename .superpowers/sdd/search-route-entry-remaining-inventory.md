# Owned route entry: remaining UNKNOWN and SQL-fault inventory

Read-only source inventory captured at `2026-09-24T06:51:18Z`. Scope is the one remaining UNKNOWN singleton and the seven SQL-fault parameter IDs in `tests/integration/search/test_search_owned_route_entry_faults.py`. The accepted factory and current constructor cases, and the separately inventoried partial-entry case, are excluded. This is not a plan, implementation, test result, or release claim. No Python source, import, collection, runtime, test, lint, format, Git, network, native/installed database, robot, VPN, or deletion action was performed.

## Exact selectors

- `tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_unknown_commit_retains_original_without_finish_or_replay`
- `tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_sql_fault_rolls_back_every_destructive_stage[provider_call_close]`
- `tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_sql_fault_rolls_back_every_destructive_stage[reservation_release]`
- `tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_sql_fault_rolls_back_every_destructive_stage[marker_delete]`
- `tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_sql_fault_rolls_back_every_destructive_stage[index_delete]`
- `tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_sql_fault_rolls_back_every_destructive_stage[canonical_delete]`
- `tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_sql_fault_rolls_back_every_destructive_stage[current_cas]`
- `tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_sql_fault_rolls_back_every_destructive_stage[outbox_insert]`

The singleton is at lines 497-572. The stage literals and trigger installer are at 575-666; the parametrization and body are at 678-764.

## Shared original-body contract

`_entry_case` retains the real lifecycle original, route-removal attempt, factory/route task lists, route error, cleanup object, original producer cancellation, pending probes, and network calls. `_request_cleanup` requires one real cleanup owner different from the body task. Factory allocation and `close_owned_turn` both execute in that exact cleanup owner. `_quiesce_producer_once` calls `failed` exactly once with the original `CancelledError` identity.

Every listed node reaches `_assert_cleanup_error`: cleanup owner and cleanup settlement are done; both return the same result whose `.error` is the exact route primary; `route_errors == [primary]`; route and lifecycle-factory task lists are each `[cleanup.owner]`; the body cancellation has the single opaque `_EntryFault`/database-error subtype note; the slot is installed and not retired; no finish permit, acknowledged cause, applied scope, cursor change, or network call exists. Harness exit merely checks that local originals are already terminally released; it is not recovery evidence.

## UNKNOWN singleton: original assertions and native meaning

The fault wrapper at 508-515 calls the real `Connection.commit` on the exact lifecycle original, records that connection, then raises the exact `_EntryFault("private original commit delivery failure")`. The original assertions require:

- exactly one physical commit, one lifecycle original, and one authorized-owner pending probe;
- final `transaction_outcome.state == "unknown"`, `exit_complete is True`, and terminal release complete, with `_sync`, `_task_owner`, and the factory writer lock released;
- the exact route attempt remains installed and retains the exact original and cleanup owner; its transaction UUID equals the outcome UUID; entry is settled, bound, and claimed; its candidate exists and settlement is done;
- no route-removal acknowledgment exists; status `_pending(slot)` remains that attempt settlement;
- the original lease, cleanup, and producer-quiescent signal remain retained, the producer signal is done, finish was not attempted, no finish permit exists, the slot is not retired, and the in-memory cursor is unchanged;
- read-only SQL observes the actual committed effects: one revocation outbox event for the route, canonical route removal, reservation `("released", "finished")`, and current status revision 4/`closing` with no route ID;
- that read cannot acknowledge, replace, or repair the original: the same attempt/original and UNKNOWN outcome remain, the cursor remains unchanged, and lifecycle factory allocation count remains one.

The pending probe at 104-126 runs in `cleanup.owner`. It requires the same attempt/original/owner and retained record tuple, proves `finish(..., "CLEANUP_FAILED")` remains a no-op, and proves authorized re-entry raises before a second lifecycle factory call. This is an owner-task observation after the lifecycle route wrapper catches the primary, not a teardown retry.

Native reason: `UnitOfWork.commit` changes `active -> unknown` before calling `Connection.commit`. The injected failure occurs after SQLite committed but before Python can record `committed` or `_finished`. Same-owner `__aexit__` then attempts rollback, but `_begin_terminal_outcome` sees the state is already UNKNOWN, so successful rollback/close cannot manufacture affirmative rollback evidence. Async release therefore yields UNKNOWN/full exit. `_ack_route_original` settles the attempt because the outcome is no longer active but cannot acknowledge or clear it; `_route_recovery_failed` only ensures settlement. Physical release and durable commit are therefore deliberately separate from status authority.

## SQL seven: parameter-specific fault prefixes

Each parameter first genuinely consumes the route and commits that setup transaction, snapshots the post-consumption database, installs and commits one stage-specific SQLite trigger, observes one actual SQLAlchemy `handle_error`, runs cleanup, checks rollback, then commits `DROP TRIGGER IF EXISTS ...` at the end. The primary is the actual database error; its concrete wrapper class is intentionally not asserted.

| Parameter ID | Triggered statement fragment | Successfully attempted prefix before the abort |
| --- | --- | --- |
| `provider_call_close` | `UPDATE provider_calls SET outcome='cancelled'` | Claim is recorded; the first destructive update aborts. |
| `reservation_release` | `UPDATE budget_reservations SET state='released'` | Provider-call close succeeds; reservation release aborts. |
| `marker_delete` | `DELETE FROM idempotency_receipts WHERE id=?` | Provider and reservation updates succeed; consumed-marker deletion aborts. |
| `index_delete` | `DELETE FROM search_status_route_index` | Finance updates and marker deletion succeed; route-index deletion aborts. |
| `canonical_delete` | `DELETE FROM runtime_settings WHERE key=?` | Earlier updates/deletes through the index succeed; canonical route deletion aborts. |
| `current_cas` | `UPDATE search_status_current SET route_authorization_id=NULL` | Earlier finance/marker/index/canonical mutations succeed; current-status CAS aborts. |
| `outbox_insert` | `INSERT INTO runtime_settings` | All route removals and the current CAS succeed, verification and candidate recording complete, then revocation-outbox insertion aborts in the same transaction. |

The first six faults occur before `_record_route_removal_candidate`; `outbox_insert` occurs after the candidate exists. All seven are already claimed before their first destructive statement. The original body observes only the post-ack cleared candidate, so any future passive evidence must not pretend this pre-fault distinction was already asserted.

For every parameter, the original assertions require exactly one matching `handle_error` observation, the parameter's exact tag and statement fragment, and a worker thread different from the body thread. They then require one lifecycle original with same-ID `rolled_back`/full-exit outcome, terminal release complete, cleared sync/task/lock/owner state, and an inactive/unlocked factory. The retained attempt has its original/capture/candidate/ownership proof references cleared, preserves the same transaction UUID, remains entry-settled/bound/claimed, and has a done settlement. The slot has no pending attempt and acknowledges the exact token as `"rolled_back"`; cursor and signals are unchanged and the full data snapshot equals the post-consumption baseline. The final trigger-drop transaction occurs after those assertions and remains part of body completion.

Native reason: these SQL aborts occur while the native outcome is still `active`, before `original.commit()`. Same-owner `__aexit__` therefore runs `_terminate(primary)`, whose real rollback observes `was_active == True` and records affirmative `rolled_back`; terminal close and async ownership release make exit/release complete. `_ack_route_original` can then clear native proof references and install the rollback acknowledgment. No explicit second recovery gate or pending-owner probe is used.

## Why these eight cannot be indiscriminately batched

- UNKNOWN and SQL faults prove opposite status outcomes from similar terminal release: UNKNOWN is physically committed but unacknowledgeable and retains attempt/original/record custody; SQL faults are affirmatively rolled back and clear that custody. A shared “released original” branch would erase the core contract.
- UNKNOWN includes a cleanup-owner pending probe plus a later body-task read-only UoW. SQL nodes instead include setup-consume, trigger-install, lifecycle, and trigger-drop UoWs; only the lifecycle original belongs to `case.originals`/`factory_tasks`.
- SQL error delivery is asserted on the executor worker thread while lifecycle ownership and native exit remain with the cleanup owner. UNKNOWN asserts connection/commit cardinality and owner-side fencing, not the SQL `handle_error` tuple.
- The seven SQL IDs intercept distinct ordered statements. Later IDs prove rollback of progressively longer mutation prefixes; `outbox_insert` alone faults after candidate construction. Collapsing them into one loop, one trigger set, or one shared database lifetime would lose per-ID statement/tag evidence and the required per-body trigger teardown boundary.
- UNKNOWN must finish with a retained pending attempt even though both native release and attempt settlement are complete. The SQL family must finish with no pending attempt and an exact rollback acknowledgment. Neither state may be normalized into the other, replayed, repaired, or inferred from teardown.

## Evidence required before any later success claim

1. Freeze and report the exact exercised hashes, and collect/run each exact selector from the intended environment; a pass against other bytes is not evidence for this inventory.
2. Preserve original primary identity, cleanup-owner identity, producer handoff identity, lifecycle-original identity/multiplicity, transaction UUID, and the shared helper assertions. Do not add a replacement factory/UoW, second `failed`, synthetic finish, replay, or teardown recovery.
3. UNKNOWN evidence must capture the real commit-before-failure ordering, UNKNOWN/full-exit/release state, one authorized pending probe with zero new factory calls, retained attempt/original/record custody, and committed SQL readback without repair.
4. Each SQL parameter must independently capture its exact tag/statement/worker-thread error, real active-to-rolled-back native transition, same-ID full release, cleared attempt proof references, exact rollback acknowledgment, unchanged post-consumption snapshot, and successful final trigger drop.
5. Distinguish body completion, `_entry_case` harness completion, outer real-route/native unwind, and any later capture close. Fixture teardown cannot supply missing body or native recovery evidence.

## Source hashes read

| Source | SHA-256 |
| --- | --- |
| `tests/integration/search/test_search_owned_route_entry_faults.py` | `04e55f967d671e0b753fb8c7b8f786984ca391331b0f3f9b6f5e2e49d87a2289` |
| `apps/core/src/tuntun_core/services/search/route_authorization.py` | `18f2e2fbf61252405435e76674abdb3aafe6a7674c38e70b0fe55c95f182bb35` |
| `apps/core/src/tuntun_core/services/search/status_writes.py` | `b20942e10acda979dbeb2190eeeb7285f1ad3c5696757c707366f45e87879242` |
| `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py` | `6a0fb07c17dc1297c222b8e721dae92d2bb173c622d546642bab6e29bc6e8963` |
| `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py` | `b00ee41d8c2a8ba6f8cdd7fde7a3d1e400a38e84b6ba75f1de139c940821dec0` |
| `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py` | `bea4b00823d68edf04bdd1160d5a0d59842b8de4b693da0153b1dfa22f7cc2b2` |

These hashes identify only the bytes read. They do not establish collection, execution, runtime safety, cleanup success, release readiness, or source provenance.
