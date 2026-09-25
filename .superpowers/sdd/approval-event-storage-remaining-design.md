# Remaining event-storage migration plan

Source-only continuation design, not implementation authorization. ROOT baseline: first 13 definitions / 92 cases migrated; remaining 13 definitions / 57 cases below. Counts are literal decorator products, not pytest collection. Fixtures do not add case multipliers.

## Exact inventory

All names below are exact suffixes after `test_`.

| Definition | Matrix in original order | Cases | Route |
| --- | --- | ---: | --- |
| async_storage_uses_one_real_run_sync_and_returns_none | kind(decision,closure) | 2 | Next |
| post_insert_failure_rolls_back_event_and_preserves_unrelated_request | namespace(action,memory) × kind(decision,closure) | 4 | Next |
| actual_async_cancellation_drains_worker_and_rolls_back | kind(decision,closure) | 2 | Separate cancellation design |
| source_request_and_event_share_exact_caller_transaction | namespace(action,memory) × commit(False,True) | 4 | Existing owned original |
| schema_rejects_unsupported_outer_slots_without_disabling_constraints | (column,value): (request_version,2), (record_kind,unknown) | 2 | Existing failed-write route |
| real_event_immutability_trigger_is_preserved | none | 1 | Existing failed-write route |
| original_pair_read_returns_authenticated_original_without_writes | namespace(action,memory) × synchronous(False,True) | 4 | Existing read route |
| original_pair_async_uses_one_primitive_worker_and_opens_outside_worker | none | 1 | Separate observer interval review |
| original_pair_canonical_legacy_none_and_rollback | namespace(action,memory) × reader(require_existing_decision_in_uow,require_initial_request_in_uow) | 4 | Existing mutation/read route |
| initial_request_clean_format1_requires_no_event_and_never_writes | namespace(action,memory) | 2 | Per-original observer review |
| initial_request_rejects_any_event_and_preserves_original_state | namespace(action,memory) × damage(prior_decision,closure_only,bad_decision,bad_closure,crosslink,marker_mismatch,missing_request) | 14 | Existing mutation/read route |
| initial_event_state_allows_executed_parent_before_first_decision | none | 1 | Existing mutation/read route |
| original_pair_fails_closed_and_preserves_rollback_bytes | namespace(action,memory) × damage(missing_decision,closure_only,bad_decision,bad_closure,crosslink,source_drift,marker0_with_evidence,missing_request) | 16 | Existing mutation/read route |
| Total | | 57 | |

## Safest next coherent group: first two definitions / six cases

Use one canonical exercise each, applied genuine action-memory composition and accepted event helpers unchanged.

1. **one_real_run_sync (2):** allocate one owner_original; save that exact original's run_sync; patch that instance only. Observed wrapper awaits the real callable and records the returned value. Keep the original repository call, `is None` and `results == [None]` checks in their original order before rollback; do not route the observed call through another helper or add observed read operations. Finally rollback and the separate post-rollback empty-row assertion remain. This is a local method observer, not a new worker or ownership capability.
2. **post_insert_failure (4):** stage both real requests, commit unrelated closure, capture unrelated bytes. One owner_original encloses the original native fail callback: actual put-in-tx, None assertion, inserted-row positive assertion, deliberate RuntimeError. Keep pytest.raises around run_sync only, then finally rollback. Both empty target and unchanged unrelated-byte checks remain. Callback raises rather than returning an unsafe model. Existing accepted failed-write ownership suffices; no transaction splitting or helper changes.

Following that, the adjacent caller-transaction/schema/immutability group can supply another seven cases using existing ownership. Keep stage_in_uow, request load, event insertion and optional commit inside one actual original; accepted attach must precede it as originally. Schema and trigger tests preserve real IntegrityError scopes and enabled constraints. Failed writes alone do not require new lifecycle capability.

## Cancellation two: explicit design checkpoint, not a mechanical helper swap

Original uses a real repository-class pause after insertion, loop.call_soon_threadsafe(entered.set), threading.Event release.wait(10), separately created operation task, wait_for(entered.wait(),10), task.cancel(), release.set(), observed CancelledError, and finally release/cancel/gather. It must still prove real native drain, target rollback and unrelated committed-byte preservation.

Source-verified existing APIs:
- _tracked_worker(factory, coroutine) creates a task and registers (factory,task).
- _settle_worker(factory, worker, release, primary) first sets release, cancels if needed, bounded-waits 10 seconds, retrieves exception, proves that worker's original releases, then unregisters. Cleanup failures are retained in custody and attached to a primary.
- _canonical_await uses these same APIs with its unchanged 10-second outer budget.
- owner_original records the actual allocating task, executes actual exit, same-owner close and release proof; it must be entered inside operation, not allocated on the controller and handed over.

Thus no evidence yet of a missing production lifecycle capability, but cancellation requires explicitly approved test orchestration, not merely helper renaming. A candidate would keep the real operation as a separately tracked worker and settle it with the actual release event and retained primary, preserving original cancel/await/oracles. Before exact proposal, resolve how original final gather and custody settlement coexist: do not silently drop its join, add an unbounded pre-settlement await that defeats the bounded gate, or double-own the worker. Preserve every existing 10-second limit; controller must release the native pause on every failure path before draining. Outer canonical cancellation must not leave an untracked child. No retries, second graph, replacement task owning an existing UoW, new cap, or fake cancellation. Recommend exclude these two from the next six-case batch pending that specific review.

## Remaining read/observer groups

The 39 ordinary read/mutation cases (4+4+14+1+16) can use existing owned originals and accepted event/sealed helpers. _stored_pair_source_scalars currently allocates legacy factory contexts; preserve that shared helper and use an accepted local counterpart or explicit owned read when that batch is designed. _pair_source_scalars already returns tuple(row). Synchronous original-pair test deliberately returns only equality bool from native callback; never return authenticated model pair through run_sync.

Observer group is three cases (1+2). SQL observer target must be case.custody["engine"], only for original listen/remove interval; no proxy engine. Keep caller thread identity captured inside canonical exercise, actual per-original run_sync count, signer opening thread/count evidence, SELECT-only statements, and original removal/finally rollback order. These appear to use existing capabilities but need exact interval review, not a new cleanup policy.

## Pins and limits

- Frozen originals fully read for remaining bodies: /private/tmp/tuntun-event-storage-opening.4EtHjf/before.py, previously pinned SHA256 6a464e96f93cdd7d8acc11503a003f0e184f9120d835884398c207e25bac08e7.
- Current event source: 38ff34743592f3cd6f7d5b4a1b167a6d9c3867b7fc42d03ad136a802ed1a635d.
- tests/owner_lockout_support.py: 17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc (_tracked_worker:216; _settle_worker:222; _canonical_await:920).
- tests/fixtures/owner_lockout_custody.py: 329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97 (release proof and owner_original inspected).

No Python/imports/statics/native/Git/source edits. No exact implementation or execution claim. Group arithmetic: next6 + cancellation2 + caller/schema/trigger7 + ordinary39 + observers3 =57.

