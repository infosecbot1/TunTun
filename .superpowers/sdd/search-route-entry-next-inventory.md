# Owned route entry: next-frontier inventory

Read-only inventory, not an implementation plan or release. No Python/import/runtime/collection/test/lint/format/Git/network/native actions. Existing empty source/probe and orphan proposal remain untouched.

## Recommendation after orphan two

Start with the single `test_owned_route_factory_failure_abandons_only_unnoted_attempt` node. It has no new route-removal UoW, no native recovery gate, no SQL trigger and no retained UNKNOWN original. Its exact factory error, abandoned real preparation/DONE settlement/no_transaction acknowledgment and unchanged final snapshot are already asserted. This is the smallest coherent next containment candidate. Constructor failure is a logical subsequent sibling but has a materially different actual-original inventory; do not silently combine its None-outcome original with “no original.”

First finish/accept orphan two, then ROOT should establish a fresh exact-node baseline before any separate plan/source release. Nothing here authorizes caller activation or production changes.

## Existing artifact and authentic historical evidence

The earlier `search-route-next-capture-inventory.md` already lists these eleven, but its recommendation targeted policy and it lacked an identified entry-specific saved baseline. This narrower report adds that artifact provenance and current grouping; it does not redo completed policy/persistence/empty work.

Found authentic saved `search-accounting-entry-compatibility-terminal.json`, job index 1 selecting the whole entry module; initial chunk `348e9c`, session `92368`, terminal chunk `205dfe`, exit 1: **11 failed, 7 passed, 1 warning, 11 errors in 15.05s**. SHA-256 `1eedbfe470083190826e9054d725c8a6142cfdd4af4b22bf617e9f8d86592d4b`. Its companion `search-accounting-entry-compatibility-source.sha256` (SHA `ebe12d47f0419b6f238b3f253b4061e4ebeb1ffc291ef0812dd92f1db8dfe96c`) records the same entry source hash as current.

Historical individual failure sections enter contextlib's normal `__aexit__`/await-anext path through `_entry_case` and `_real_route`: the original bodies/harness final checks returned at that checkpoint. Ten then reach actual capture.finish_task.result and manager SafetyBlockedError args `turn_safety_blocked:provider_operations_unproven`, caused by RuntimeError `operation_coverage_unproven`. UNKNOWN instead raises `RuntimeError("search_capture_fixture_status_original_pending")` at the pre-body-release capture guard. Failure and teardown sections agree. This is historical measured evidence, **not a fresh run** under all current dependencies. The route-persistence helper has since gained accepted optional evidence, leaving default behavior unchanged; revalidation remains necessary.

Do not mistake `search-route-cleanup-direct-baseline-terminal.json` for entry evidence: it selects only persistence and empty/released modules.

## Exact remaining eleven and distinct contracts

All selectors below are under `tests/integration/search/test_search_owned_route_entry_faults.py`. Four singleton public nodes plus seven IDs of the fifth function remain unrepaired.

| Source/node | Native contract asserted by original body; additional lifetime distinction |
| --- | --- |
| :229 `test_owned_route_factory_failure_abandons_only_unnoted_attempt` | Exact C = _EntryFault("private factory failure"); zero local cleanup originals; one real preparation never noted/bound/claimed, candidate None; genuine no_transaction ack removes attempt and settles its future. Snapshot/signals unchanged. Source predicts CLEANUP_FAILED and later genuine manager M, not pending-original refusal. |
| :252 `test_owned_route_constructor_failure_observes_native_no_transaction` | Exact C = _EntryFault("private constructor failure"); one actually allocated AsyncUnitOfWork, native outcome **None**, terminal release true. Fault occurs after lock/owner acquisition but before a native sync UoW exists; original releases task/sync/lock ownership. Attempt entry_settled, not bound, no transaction ID; no_transaction ack and DONE settlement. Constructor runs in exact cleanup.owner. Later manager path differs from factory only after preserving this real None-outcome original. |
| :296 `test_owned_route_partial_entry_recovers_before_owner_returns` | Real BEGIN then exact C = _EntryFault("private failure after real BEGIN"); secondary RuntimeError("private first native exit failure"). Real owner pauses with active original/lock and unresolved attempt; authorized finish/re-entry probes must refuse without allocating. Test restores native enter/exit and signals its existing gate; the **same cleanup task/original** performs aclose recovery. Final real rolled_back/full exit, same UUID, DONE/rolled_back ack; C identity retained, secondary only opaque note (private text absent). Separate recovered-entry contract, not no_transaction. |
| :392 `test_owned_route_unknown_commit_retains_original_without_finish_or_replay` | Real commit executes then exact C = _EntryFault("private original commit delivery failure"). Native outcome remains unknown/full-exit/physically released. Same bound/claimed attempt still owns original/candidate, DONE attempt settlement, **no ack**. Lease/cleanup/producer stay retained and finish_attempted remains false. Read-only SQL proves actual committed removal/released finance/outbox/revision4 while in-memory cursor remains old; SQL cannot repair authority. Capture must refuse pending status original before body release/manager finish. |
| :585 `test_owned_route_sql_fault_rolls_back_every_destructive_stage[provider_call_close]` | Real trigger aborts provider-call close; fixed rollback group below. |
| same `[reservation_release]` | Real trigger aborts reservation release. |
| same `[marker_delete]` | Real trigger aborts consumed idempotency-marker deletion. |
| same `[index_delete]` | Real trigger aborts route-index deletion. |
| same `[canonical_delete]` | Real trigger aborts canonical route row deletion. |
| same `[current_cas]` | Real trigger aborts current-status CAS. |
| same `[outbox_insert]` | Real trigger aborts revocation outbox insert after earlier attempted writes. |

**SQL seven:** real consumed route, actual SQLite/SQLAlchemy error observed by existing handle_error listener in a different worker thread; route error is the cleanup result's identical C. Do not invent its exact driver/wrapper class from a generic traceback. Each asserts one handler hit, exact statement fragment/tag, same native original fully rolled back/released, bound/claimed preparation cleared, DONE/rolled_back ack, unchanged cursor/signals/full snapshot. Existing listener removal and actual DROP TRIGGER transaction are part of each body; any future final checkpoint must follow the drop, not merely the earlier snapshot. Dropping the test trigger is not permission to clear sticky lifetime faults.

**Common body producer/cleanup:** `_request_cleanup:68–73` creates one actual owner. `_quiesce_producer_once:54–65` raises/catches the exact case.body_primary CancelledError("original body cancellation"), calls failed exactly once and preserves identity. `_assert_cleanup_error:76–99` requires actual owner/cleanup settlement DONE with same _Result.error C, route/factory task lists [cleanup.owner], one opaque subtype note on body P, unchanged cursor, no applied scope/cause acknowledgment/permit/retirement/network work. It is not a type-only expected-error catch.

For ten non-UNKNOWN rows, native handoff source predicts phase CLEANUP_FAILED, record lease/cleanup/plan/producer cleared and sticky CLEANUP_REQUEST_FAILED, followed by authentic manager barrier failure. UNKNOWN instead retains phase CLEANING/lease/cleanup/producer and its same original even though both settlement futures are done. That detailed final phase/custody/task contract needs fresh observation; the saved stack proves the earlier refusal, not all proposed future predicate values.

## Current genuine seams, inventories and API witnesses

There is no missing admission switch. `_entry_case:126–226` uses accepted `_real_route`, which uses genuine `search_status_owned._owner:141–220`/search_subject_capture and handoff provider context. The seven accepted default controls already run this graph.

The local case object already retains original factory, local originals, preparations, factory/route tasks/errors, exact P, cleanup, network calls and recovery observations. Its four variants intentionally control different native operations; add no duplicate wrapper or replacement factory. A future bounded proposal could expose this same case at yield and a final body checkpoint, and forward the already-optional `_real_route(..., capture_evidence=None)` to expose the **actual** adapter-original list while preserving its four-item yield/default and identical finally. No such edit is released now.

The helper's finally first quiesces only if needed, requires owner done and every local original physically released, then unwinds real-route aclose calls before genuine capture close. Any later qualification must distinguish completed public body, completed harness and actual capture close. It must not move recovery into fixture teardown or call failed twice.

Inventories are not interchangeable: local case.originals is an overlapping subset of owner.originals; adapter originals and capture setup originals are separate. Factory-failure local [] does **not** mean all owner/setup inventories are empty—real route reservation/persistence happened first. Never deduplicate or fabricate original custody. A future C-first database convention would be an explicit new passive observation after complete body/harness, not historical baseline data. UNKNOWN needs its separate exact capture-error/no-finish ordering and cannot reuse the ten manager-error acceptance branches.

Native sources read:

- `route_authorization.py:609–628`: real factory failure invokes abandonment; :630–713 retains primary through actual entry/exit/recovery/ack.
- `status_writes.py:1824–1878`: pending route reference blocks finish even if future done; :2119–2155 records real failed entry; :2380–2483 native outcome/release drives acknowledgment and clearing; :2486–2513 unnoted abandonment marks no_transaction without fabricating an original.
- `operation_handoff.py:609–621,674–839`: request/capture/failed/wait preserve exact cleanup result, one owner, no applied scope on failure, fixed failed finish path.
- `search_subject_capture.py:304–376`: pending-original guards precede provider body release and actual manager task; failed close retains exact error/custody. No synthetic manager result can satisfy it.

## Frozen source hashes and limits

| Witness | Current SHA-256 |
| --- | --- |
| entry module | `d13913bf2e0cc9681e052ea44556db09b7647c37454f209b04491ca57ee7be28` |
| route-persistence helper module | `2f4bcd39bdc67f11e9472a1e483cc25a4d62c088bf74e5bbd6b28ae7cbcbb46e` |
| search_status_owned.py | `74b69ddbc6b3b80ee4f47f31934aed37d1852e9ef56283c91d671eee640d17d0` |
| search_subject_capture.py | `ec8a488ebf0e058d3433c3bee4d7d2595cadd67b68063a42c203f3173fa33759` |
| route_authorization.py | `18f2e2fbf61252405435e76674abdb3aafe6a7674c38e70b0fe55c95f182bb35` |
| status_writes.py | `b20942e10acda979dbeb2190eeeb7285f1ad3c5696757c707366f45e87879242` |
| operation_handoff.py | `14bc25e723e5e322ac0d8f804359b5f5f6c4351eaa02b9e1ddbf0a396dfb39fc` |

Seven accepted controls remain untouched: indexed unowned callers [direct_helper, turn_lifecycle, subject_purpose], mixed selected-set rejection, incomplete-proof guard [missing_index, incomplete_coverage], and privacy-revoke rollback. No widening to their two-owner graph is warranted.

Verified frozen empty caller `1cf63951491db6f021b9d31c78b6381518f5da15c698b365fb993237fbb00cf4` and probe `f56b44f1cc8396a90523fc855764312345da5bdb525a3c5c6b1f8218ed093c71` unchanged. Orphan plan remains proposal only. No new runtime claim, source activation, positive cleanup reinterpretation or Gate B/D authority is supplied here.

