# Entry constructor singleton: source inventory

Read-only, constructor-specific inventory. No implementation plan/source release, Python edits, imports/runtime/collection/tests/lint/format/Git/network/native/deletion. ROOT owns ongoing factory qualification and any future constructor baseline.

Exact selector: `tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_constructor_failure_observes_native_no_transaction`, current lines316–357. Its complete signature/body was text-compared to the d13913bf factory-beforeimage: byte-identical. Current entry module SHA-256 `6e94104629537c6525d4527e4fde0553675e6a1d0fd98df25a9b9218a5c3021f`.

## Baseline limits

No fresh constructor baseline has been run for this assignment. Historical `search-accounting-entry-compatibility-terminal.json` (SHA `1eedbfe470083190826e9054d725c8a6142cfdd4af4b22bf617e9f8d86592d4b`, session92368, terminal205dfe) contains the old module's 11 failures/7 passes/11 errors. Its constructor stack takes normal context exit after the original body, then genuine capture/session SafetyBlockedError(provider_operations_unproven) caused by operation_coverage_unproven. That historical result is context only, not fresh constructor qualification. New factory results do not qualify constructor ownership/outcome predicates.

## Exact native sequence and contrast

| Boundary | Factory singleton | Constructor singleton |
| --- | --- | --- |
| Allocation | Existing observer raises case.factory_fault before calling original_factory; local originals[] | Observer calls the actual original_factory and records exactly one genuine AsyncUnitOfWork, initially outcome None and release false. |
| Fault | _EntryFault("private factory failure") before original exists | Exact body C = _EntryFault("private constructor failure"), raised by the existing UnitOfWork constructor replacement while actual async entry owns lock/task/factory owner. |
| Attempt | Never noted, entry_settled false, no original | Same real original noted before entry; entry_settled true after native failed entry, bound false, transaction ID None. |
| Release | No lifecycle original to release | Actual native async entry error path releases this original; outcome stays **None**, release true, task/sync/lock/owner cleared. |
| Ack | Actual abandonment gives no_transaction | Actual _ack_route_original observes released original + settled unbound entry + None outcome, gives no_transaction; not abandonment. |

**Allocation/custody:** entry module :187–201 records the genuine preparation and actual cleanup task, calls case.original_factory, checks exact AsyncUnitOfWork type, outcome None/release false, then appends the same object to case.originals. Shared owner `search_status_owned.py:166–169` already appends that same allocation to owner.originals before returning it. Async factory `async_unit_of_work.py:675–691` constructs the real wrapper with native lock, owner claim/release and entry guards. No fake UoW or transaction result is needed.

**Fault point:** body :324–334 asserts exact cleanup.owner task and database.engine, singleton local original, slot.route_removal.original identity, locked transaction lock, database.factory._active_owner is cleanup.owner, original._owns_lock and _owner_claimed, and _sync None; it records that exact task then raises C. Its patch affects the `async_uow_module.UnitOfWork` name used by real async __aenter__, not the AsyncUnitOfWork allocation.

**Entry/release implementation:** native `async_unit_of_work.py:330–354` sets the actual task owner, acquires the lock, claims factory ownership, and executes `self._sync = UnitOfWork(self._engine)`. The constructor raises before assignment and before :355's sync __enter__ call. Therefore there is no native sync object, BEGIN, transaction UUID or rollback to invent. :363–371 invokes real _finish_exit with C and reraises that same error. _finish_exit :305–328 skips sync exit when _sync is None, then calls _release_terminal_ownership.

The real release function :278–303 clears native sync/signals, terminal-closes the original, calls factory release-owner before unlocking, releases retained result sources after unlock, clears _task_owner and finally marks terminal_release_complete. _last_outcome remains None because it was initialized None (:116) and no sync outcome existed to copy; transaction_outcome :130–135 consequently stays None. “None” is an authentic no-transaction outcome here, not missing evidence or permission to fabricate TransactionOutcome(not_started).

**Lifecycle handling:** `route_authorization.py:635–638` notes the exact original, awaits entry, and sets entered/bound only after success. Since entry raises, both flags stay false; :669–675 preserves C and calls native _status_route_entry_failed. The finally executes actual same-owner original.aclose at :684–685, not __aexit__ of a successful entry. This close is already-terminal/no-sync; :438–459 and :278–280 make it idempotent and native, not an invented recovery. No secondary fault/retry branch is exercised by this test.

**Status/ack:** `status_writes.py:2119–2151` validates exact original/unbound/no claim, marks entry_settled, and leaves transaction_id None when the actual outcome is None. _ack_route_original :2380–2434 checks exact retained original, native release and settled entry, then returns no_transaction for unbound/no transaction ID. :2469–2483 records same token/ack, clears native slot and attempt references and settles the actual route future DONE/None. It does not use the factory-only _abandon_route_preparation branch. Lifecycle :703–704 reraises original C before generic pending-recovery logic.

## Original assertions and source-derived lifetime

Current body :336–355 scopes the original constructor fault patch, requests one cleanup, waits route_finished, quiesces producer once and invokes unchanged _assert_cleanup_error. It requires constructors == [cleanup.owner], one original, outcome None, genuine terminal release, no task/sync/lock ownership, factory unlocked/no active owner, entry_settled true/unbound, no transaction ID, DONE future, no remaining route attempt and same-token no_transaction acknowledgment. After the patch context restores the constructor, final signals[] and full snapshot equality (:356–357) must also return. A future body-complete checkpoint cannot be inside the still-active constructor patch or before final snapshot.

Common helper :54–99 preserves exact body P CancelledError("original body cancellation"), one opaque _EntryFault note, actual owner/DONE cleanup settlement sharing the same _Result(C), task identity lists, unchanged cursor, no applied scope/acknowledged cause/permit/retirement/network calls. Existing original assertions must remain; no type-only catch replaces them.

Additional source inference from handoff failed/_capture/_wait/_clean and finish (:576–621,674–839): C remains the exact constructor _EntryFault, final record CLEANUP_FAILED, actual producer/lease released through native handoff, sticky CLEANUP_REQUEST_FAILED; actual capture close should reach its manager barrier rather than pending-original refusal. Detailed manager tasks/identity/order and any future C-first database registration are **not freshly measured here**. They require ROOT's exact constructor baseline and a separately reviewed proposal; factory qualification cannot substitute for them.

## Inventory identity and reusable seams—without generalizing factory probe

The local singleton is an overlapping subset of owner.originals, not a separate disjoint custodian. Existing pre-body `entry.owner_items` snapshot (:236) excludes this later allocation; unlike factory failure, final owner inventory must include this **one actual additional object**, in real insertion order, exactly once. The accepted factory check that owner items remain unchanged must not be relaxed to an optional count/error alternative.

Adapter originals from unchanged _real_route are separate; capture setup originals also remain separate/disjoint. Real route reservation/persistence already populated relevant inventories. Do not equate None outcome with no allocation, impose nonzero transaction IDs on this wrapper, omit it from retained owner custody, or append/deduplicate it during observation.

Current optional _entry_case forwarding (:127–137) exposes unchanged real-route four-tuple/default semantics; _real_route :1209–1218 publishes actual route_fixture owner/route/adapter/signals/adapter-original and owner-original lists. Existing `entry` evidence (:221–238) gives real roots, cursor/ordinary acknowledgment/lease/producer and pre-body identity tuples. Existing `harness` evidence (:250–257) is after all original finally assertions. Both default None guards preserve normal constructor behavior today; the constructor currently passes no evidence.

The original case already supplies preparations, local originals, task/error lists, P and cleanup. Constructor's existing constructors list is sufficient actual fault-task evidence; no new factory or constructor observer is warranted. A future scoped proposal could expose those actual local references and native owner/result/settlement after the existing checkpoints, keeping defaults and body intact. It must distinguish final body, harness, real-route aclose unwind, actual capture close and actual database refusal. This inventory does not choose a file layout/interface or authorize implementation.

Narrow immutable native-task/DB-root utilities may be reusable, but **do not generalize the factory probe** with accepted-error, outcome-None-or-empty-list, entry_settled alternatives, or inventory-count parameters. Preserve its zero-lifecycle-allocation contract. No constructor, recovered-entry, UNKNOWN or SQL-stage code release is implied.

## Exact source witnesses

Paths under `apps/core/src/tuntun_core/`:

- `adapters/sqlcipher/async_unit_of_work.py`: `6a0fb07c17dc1297c222b8e721dae92d2bb173c622d546642bab6e29bc6e8963`.
- `services/search/route_authorization.py`: `18f2e2fbf61252405435e76674abdb3aafe6a7674c38e70b0fe55c95f182bb35`.
- `services/search/status_writes.py`: `b20942e10acda979dbeb2190eeeb7285f1ad3c5696757c707366f45e87879242`.
- `services/search/operation_handoff.py`: `14bc25e723e5e322ac0d8f804359b5f5f6c4351eaa02b9e1ddbf0a396dfb39fc`.

Fixture/helper witnesses:

- `tests/fixtures/search_status_owned.py`: `74b69ddbc6b3b80ee4f47f31934aed37d1852e9ef56283c91d671eee640d17d0`.
- `tests/fixtures/search_subject_capture.py`: `ec8a488ebf0e058d3433c3bee4d7d2595cadd67b68063a42c203f3173fa33759`; real close :304–376.
- `tests/integration/search/test_search_route_persistence.py`: `2f4bcd39bdc67f11e9472a1e483cc25a4d62c088bf74e5bbd6b28ae7cbcbb46e`; real route :1185–1223.

All are read witnesses only. This report makes no new runtime, production cleanup, authority, Phase1 or Gate B/D success claim.

