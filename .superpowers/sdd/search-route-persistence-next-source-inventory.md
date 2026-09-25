# Route-persistence next-scope source inventory

Read-only inventory, not an implementation plan or release. No runtime/import/collection/lint/format was performed, and no Python source was edited. Reviewed the actual route-persistence module's imports, relevant helpers and original cleanup bodies, together with the existing next-route inventory. No other module family was inspected or added to scope.

## Exact module and source guards

The actual path is `tests/integration/search/test_search_route_persistence.py`; there is no `test_search_status_route_persistence.py` match in this checkout.

- Actual module SHA-256: `c48bb771160f41038b5a4862a43523deccfddc71323e07e5145aa9d114d79178`.
- Existing inventory `.superpowers/sdd/search-route-next-capture-inventory.md`: `536306f56537135e0e9c0e7cfe66385750c3debf8dcd7ba8719b4a01bcd3f293`.

The module hash matches the earlier inventory. Its supplied historical aggregate is 4 PASS / 3 FAIL + 3 ERROR; that aggregate does **not** prove which body checkpoints returned or the current exact exception/teardown sequence.

## Only the three historical cleanup candidates

All selectors begin `tests/integration/search/test_search_route_persistence.py::`:

| Exact test suffix | Source | Assertions that must remain |
| --- | --- | --- |
| `test_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity[False]` | :765–918 | Real unconsumed unsent reservation releases to `released/finished`; no provider-call row; route source/index and owned consume marker absent; unrelated marker retained; one real revocation signal/outbox event; revision 4/closing, exact surviving current/household and strict accounting selection. Also exercises wrong cleanup-owner denial before any allocation/mutation. |
| `test_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity[True]` | Same body | Same actual release/removal/current proofs after real consume; provider call becomes `cancelled/finished`; owned consume marker removed and unrelated marker retained; exact provider-call source survives in the strict selected status. |
| `test_turn_lifecycle_reconciles_real_in_flight_route_without_unsent_release` | :922–1014 | Real consumed/marked-sent reservation stays `sent/marked_sent`; route remains issued and indexed; revision 3/reserved current and household unchanged; strict selected provider-call/status proof; one revocation event with **empty** revoked-route IDs; full before/after snapshot identical after subtracting only that one outbox row. |

Four controls stay outside this inventory's repair candidates: `test_route_attempt_survives_read_reopen_and_drives_real_consume`, `test_persist_rejects_route_budget_attempt_mismatch`, and `test_consume_rejects_invalid_time_before_real_mutation[naive/expired]`.

## Admission and native cleanup classification

`_real_route:1077–1104` enters the existing genuine `_owner`, creates the real reservation/route permit, persists it with actual original transactions, verifies bound route authority, and yields the same owner/route/adapter/signals. Its finally closes the actual adapter and owner originals. This is not a default-unprepared answer fixture or an admission-rebinding task. The exported fake Db/Uow support classes are not these callers' lifecycle path.

All three invoke `_close_through_actual_cleanup:622–761`. This installs the **real** `SearchRouteTurnLifecycle` plus `InMemoryCitationRegistryManager` with a network transport that must never be used. Its existing observed factory delegates to the handoff's actual original factory, retains the returned original and allocating task, and requires exactly one lifecycle allocation on `cleanup.owner`. The actual owner lifecycle must return with committed, fully released native original; unchanged cleanup completion/cause bookkeeping; no finish attempt/permit or retirement at that checkpoint; and the correct retained/advanced cursor. These are positive native route-operation assertions, not permits to fake complete cleanup.

The helper then requires exact original P = `CancelledError("original search body cancellation")` preserved through real `handoff.failed`, with exactly the existing opaque PermissionError note. The real cleanup owner is done/noncancelled, its result is the **same `_Result` as the DONE cleanup settlement**, and its error is `PermissionError("search_status_pending_recovery")`. It also requires real native allocation/task/transaction facts, generation 1 vs unacknowledged generation 0, record lease/cleanup cleared, record closing, status unretired/no finish permit/cleanup_complete false, and `handoff.finish(record, "CLOSED") is None`. No network calls may occur.

This is **not the policy pending-original contract**. A native cleanup PermissionError whose message contains `pending_recovery` is not capture's `RuntimeError("search_capture_fixture_status_original_pending")`. The lifecycle original is already committed/full-exit; the helper requires the producer lease and record cleanup to be relinquished. There is no source justification to assume an outstanding bound original is the intended obstruction. It is also not policy closed-owner's `_NoResources` AssertionError or pending cleanup future: the actual resource lifecycle ran, and `handoff.failed` settled its exact result.

The genuine missing authority is **durable search completion**, not the tested release/removal operation: cleanup cause acknowledgment remains zero and no terminal finish authority is obtained. The existing assertions deliberately preserve this limitation. They do not require successful whole-session/durable cleanup. Thus containment could potentially qualify the already-expected failed lifetime without inventing a Gate B/D producer, but no containment may replace failed positive route/accounting assertions or change sent finance into unsent release. If an original strict source verifier fails, that is a substantive body issue to report, not an acceptable teardown branch.

## Body completion is not yet established

Source shows substantial assertions **after** `_close_through_actual_cleanup` returns, including native SQL/source checks and the in-flight whole-snapshot comparison. No fresh baseline or historical traceback establishing those final checkpoints was supplied for these exact three cases. Accordingly this inventory cannot claim their bodies complete.

Source predicts the already-expected cleanup failure can leave sticky lifetime coverage and subsequently cause native manager refusal when genuine capture exits. The exact capture/manager error, body-release state, task identities and database error order must come from ROOT's fresh evidence; they are not measured here. A normal `_real_route`/`_owner` exit with no active body exception, or equivalent final-body checkpoint, is necessary evidence before classifying a failure as containment-only. Earlier failures must remain failures.

## Smallest reusable observation seams (not a release)

The common seam is the existing `_close_through_actual_cleanup`, not policy's direct-owner drain and not a source/provider replacement. Its local `cleanup`, P, actual result/error, lifecycle originals, allocation tasks and returns already supply the needed evidence but disappear at return. A future narrowly passive evidence output there could retain those exact objects without constructing another cleanup or changing its monkeypatches. Since the helper is shared with other modules, any later optional evidence default must preserve existing behavior and signature compatibility; modifying other callers is not implied.

A separate final checkpoint is needed in each of the two original public body implementations **after every original assertion** and before `_real_route` exits. A helper-complete flag alone is insufficient. Adapter originals, owner originals and capture setup originals must remain distinct. The lifecycle observer's originals deliberately overlap the owner factory's inventory; they are a read-only subset witness, not a new independent allocation custodian or permission to append/deduplicate owner originals. Its existing one-allocation/task assertion remains exact.

Reusable infrastructure is limited to the accepted exact-child launcher/custody pattern and narrow passive native-task utilities. Do not import policy outcome assertions: its closed-owner cleanup error/settlement differs, and its pending-original case has no finish task. Any additional passive database retention would be a new explicit observation affecting first-error order, not a fact about the current uninstrumented fixture. The actual saved result/error, actual manager outcome and actual first-error database finalizer must remain distinct.

No implementation scope is released by this inventory. ROOT would first need exact three-case baselines at the guarded source, then a separately reviewed bounded proposal if final body completion and the predicted finalization mismatch are established. Current frozen representative policy/probe source remains untouched.
