# Next route-capture slice: source inventory and bounded recommendation

Read-only inventory of the four requested modules and directly used owner/capture, route setup/drain and SQL-observation seams. No runtime, imports, collection, lint/format or source edits. Only this report was written. The supplied aggregate results are historical, not freshly reproduced or sufficient to assign exact failure sites.

## Outcome and smallest candidate

Recommend **one case first**:

`tests/integration/search/test_search_status_route_policy.py::test_policy_closed_owner_blocks_release_despite_real_complete_rollback`

It already uses genuine capture and has a single non-parametrized body with a known native same-task drain seam. It is a containment/custody candidate, **not another unprepared-admission migration**. It closely matches the qualified route-closing child pattern, including an owner task returning an error while the cleanup settlement remains pending. Establish its fresh exact RED before approving any implementation.

Do not initially batch UNKNOWN, incomplete acknowledgment, real route-removal/terminal-source cases, or all four modules. Those have materially different pending-original and error/settlement contracts.

## Current source guards

| Path | SHA-256 |
| --- | --- |
| `tests/integration/search/test_search_route_persistence.py` | `c48bb771160f41038b5a4862a43523deccfddc71323e07e5145aa9d114d79178` |
| `tests/integration/search/test_search_owned_route_empty_released.py` | `7c84f0ee954f73686357af829f1a0c84031536709027d311230f38feac7da7ed` |
| `tests/integration/search/test_search_status_route_policy.py` | `c555981c7c4a4e379d5f1e33916dee996a6db8e352d517bbc124fbfa7bfa6c81` |
| `tests/integration/search/test_search_owned_route_entry_faults.py` | `d13913bf2e0cc9681e052ea44556db09b7647c37454f209b04491ca57ee7be28` |
| `tests/fixtures/search_status_owned.py` | `74b69ddbc6b3b80ee4f47f31934aed37d1852e9ef56283c91d671eee640d17d0` |
| `tests/fixtures/search_subject_capture.py` | `ec8a488ebf0e058d3433c3bee4d7d2595cadd67b68063a42c203f3173fa33759` |
| Qualified reference `tests/fixtures/search_route_closing_capture_probe.py` | `e232233bfb6fe44733382cf2c5ed91c78d4a10557c7aeb04ab07dad279295b62` |

## Admission is already authentic

All four modules reach `search_status_owned._owner:141–220`, directly or through `_real_route`/`_entry_case`. `_owner` configures the real process binding, tracker, worker/repository, calls accepted `search_subject_capture`, resolves the actual manager admission and calls `handoff.begin(..., provider_context=capture.context)`. It binds `capture.record` and exposes the genuine subject. `_reserved_route` derives subject/session/turn fields from that owner; route-policy `_case:78–207` likewise derives its context from `owner.subject` and admission. There is no current default-unprepared switch to flip in this graph.

The fake `Db`/`Uow` classes exported by route-persistence are not the ownership path for its seven current real-database tests. Replacing them or copying a provider context would not address these callers. No helper rewrite, re-admission, source replacement, acknowledgment repair or manager bypass is proposed.

## Exact inventory by native behavior

Selectors below use the module basename under `tests/integration/search/`. The source-derived candidate subsets align with the supplied totals, but **fresh terminal evidence must confirm each**, rather than treating count agreement as proof.

### `test_search_route_persistence.py` — historical 4 PASS / 3 FAIL + 3 ERROR

Three explicit cleanup cases share `_close_through_actual_cleanup:622–761`:

- `test_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity[False]`
- `test_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity[True]`
- `test_turn_lifecycle_reconciles_real_in_flight_route_without_unsent_release`

`_real_route:1077–1104` already creates a captured owner, actual reservation, sealed route, native persistence and full bound-source proof. The close helper installs the **real** route lifecycle/citation manager, not `_NoResources`, and uses `handoff.failed` to join the existing owner. Its body explicitly requires `cleanup.owner.result() is cleanup.settlement.result()`, native `PermissionError("search_status_pending_recovery")`, unretired status and no finish permit. It distinguishes real committed unsent removal (revision 4/closing and preserved finance/current/household projection) from actual in-flight preservation (revision 3/reserved, sent/marked_sent, only outbox addition). These are durable completion limitations after authentic route operations, not missing admission. Retain every positive route/accounting/outbox assertion; never reinterpret “release unsent route” as permission to declare full search cleanup complete.

Leave the other four identities as ordinary regression controls: `test_route_attempt_survives_read_reopen_and_drives_real_consume`, `test_persist_rejects_route_budget_attempt_mismatch`, and `test_consume_rejects_invalid_time_before_real_mutation[naive/expired]`. Their bodies do not request handoff cleanup.

### `test_search_owned_route_empty_released.py` — historical 7 FAIL + 7 ERROR

- `test_owned_empty_route_is_read_only_and_fully_released[never_started/rolled_back_start/deciding]` (37): genuine captured owner in each state; empty route transaction must really roll back and fully release; no SQL change, route-removal residue, retirement or finish permit. The title's “fully released” refers to the observed native original, not an invented durable completion. `handoff.failed` joins the actual cleanup and settles its result.
- `test_owned_already_released_unsent_route_removes_only_owned_sources[False/True]` (144): genuine prior unsent release, then actual removal through `_close_through_actual_cleanup`; exact finance tables unchanged, one outbox event, cursor `(closing, 4, 0, None)` preserved. Same pending-recovery cleanup error contract as persistence.
- `test_owned_no_cursor_orphan_receipt_rejects_empty_capture[never_started/rolled_back_start]` (193): intentional invalid/orphan source must produce the actual `SearchStatusSourceUnavailable` with reason `coverage_mismatch`, rolled-back acknowledgment and no writes; exact error identity is shared by capture/route/cleanup result. Settlement is done, route-removal original relinquished, no candidate/permit/retirement. Do not replace that authority rejection with pending-recovery or erase the orphan to make teardown clean.

All seven explicitly exercise cleanup. Their manager-finish outcome remains to be freshly established; do not assume one common cleanup error type merely because the historical total is uniform.

### `test_search_status_route_policy.py` — historical 16 PASS / 5 FAIL + 5 ERROR

Source identifies five lifetime-sensitive candidates:

- `test_policy_closed_owner_blocks_release_despite_real_complete_rollback` (534): actual `_request("error")` occurs during a real worker callback. Body requires the exact `_PrimaryFailure("closed route callback")`, genuine rollback/full exit and rolled-back acknowledgment, real closed-owner denial, **no reservation release**, and signed reserved accounting. `_case` finally invokes unchanged `_close_originals_and_drain_cleanup` after fault restoration.
- `test_policy_nonaffirmative_rollback_never_releases_on_escaped_error[unknown]`
- `test_policy_nonaffirmative_rollback_never_releases_on_escaped_error[unknown_incomplete]`
- `test_policy_nonaffirmative_rollback_never_releases_on_escaped_error[committed_incomplete]`
- `test_policy_nonaffirmative_rollback_never_releases_on_escaped_error[rollback_incomplete]`

The latter four close the same native original but **do not add a later status acknowledgment**. UNKNOWN stays UNKNOWN; completed SQL is not in-memory authority. Capture may reject an outstanding original-bound status attempt before releasing body/creating finish task. Its original-bound settlement and cleanup-request absence differ from closed-owner. Preserve every `_accounting`, no-release, cursor, exact-original and resume-denial assertion; do not add acknowledgment to obtain manager success.

The other 16 identities are controls: that seven-stage function's `[committed/entry/bind]`, issue-once, cancelled-private-continuation, completed-rollback-release, genuine-denied-reservation, five first-substitution IDs, valid-substituted-pricing, and three real-release-failure IDs `[write/commit/cancel]`. These were not freshly tested here; leave them unchanged in the proposed first slice.

### `test_search_owned_route_entry_faults.py` — historical 7 PASS / 11 FAIL + 11 ERROR

Eleven owned cleanup cases use `_entry_case:126–226`, `_request_cleanup`, actual owner-task lifecycle, and exact producer cancellation:

- `test_owned_route_factory_failure_abandons_only_unnoted_attempt` (229): exact `_EntryFault("private factory failure")`; no allocated route-removal original, genuine `no_transaction` acknowledgment.
- `test_owned_route_constructor_failure_observes_native_no_transaction` (252): exact `_EntryFault("private constructor failure")`; allocated original with native outcome `None`, terminal release true, `no_transaction` acknowledgment.
- `test_owned_route_partial_entry_recovers_before_owner_returns` (296): actual BEGIN, exact primary/secondary error, recovery by the same cleanup task before delivery; real rolled-back/full exit, no repaired/fabricated owner.
- `test_owned_route_unknown_commit_retains_original_without_finish_or_replay` (392): actual commit lost delivery; terminal native release yet UNKNOWN outcome; same retained route-removal original/owner/candidate and done attempt settlement, no acknowledgment. Actual producer lease/cleanup/signal remain retained and `finish` must refuse. This is an earlier capture pending-status-original refusal, **not** the manager-finish pattern for the other ten.
- `test_owned_route_sql_fault_rolls_back_every_destructive_stage[provider_call_close/reservation_release/marker_delete/index_delete/canonical_delete/current_cas/outbox_insert]` (585): seven genuine SQL-trigger failures; original SQLAlchemy/native error identity, worker thread, real rollback, status/candidate disposal and full snapshot are required. Dropping the installed test trigger at the end is already in each body; it is not authority to reset sticky tracker/capture errors.

Leave seven unowned negative controls unchanged: `test_unowned_indexed_route_callers_fail_closed_without_mutation[direct_helper/turn_lifecycle/subject_purpose]`, `test_unowned_mixed_selected_set_rejects_before_first_financial_mutation`, `test_unowned_route_guard_rejects_incomplete_status_proof_without_mutation[missing_index/incomplete_coverage]`, and `test_privacy_revoke_rolls_back_real_earlier_deletes_on_indexed_route_guard`. They deny unauthorized mutation through real source guards without asking the captured handoff to clean up. The mixed-owner test uses two genuine distinct owners; do not collapse them.

## Proposed one-case representative plan (not a release)

1. ROOT reruns only the recommended closed-owner policy node at the frozen source hash and saves its complete failure/teardown evidence. Require proof whether the body reaches the final signed `_accounting(..., "reserved")` assertion. If the actual failure is earlier or not the source-predicted manager refusal, stop and revise the diagnosis; historical 5-failure totals are insufficient.
2. If confirmed, minimal future source scope is **two paths**: the existing policy module plus NEW `tests/fixtures/search_route_policy_capture_probe.py`. Preserve the exact public node as a `tmp_path`-only child parent; move its complete original body into a private async helper retaining its original database/clock/catalog/evidence/monkeypatch inputs and optional passive evidence dictionary. The same `_case`, `_owner`, native source and lifecycle run in the actual child task. Do not edit shared owner, capture helper, route-writes drain, the existing qualified route-closing probe, or the other three inventory modules.
3. Child uses a standard-library-only launcher/lazy native imports, real `_database_at` process binding and exact-child reap pattern. At `_case` yield retain case/owner and locate the one genuine capture by database + record + `owner.originals` identity. Retain the original callback P and mark body completion only after **all** original assertions. Keep adapter originals, owner originals and setup originals separate; preserve original counts and all native transaction outcomes. Never install the answer-fixture observer: it expects a different fixture graph and could create duplicate custody.
4. Passive scoped observation of the policy module's existing `_close_originals_and_drain_cleanup` binding must call the exact original helper in the same owner task. Retain the **existing** cleanup/owner/settlement before waiting. After the real helper returns, assert owner done/non-cancelled, task exception absent, and actual returned `_Result.error` is exact `AssertionError("these fixtures never claim resource cleanup")`. The helper awaits the owner directly and does not call `_wait`: settlement must remain **pending**, and it adds no primary cleanup note. Do not settle it in the probe.
5. After successful body checkpoint and actual helper return, passively retain that exact cleanup error C in database custody before `_owner` exits. Strict source-predicted contract is database errors `[C, M]`, tasks `[cleanup.owner, capture.finish_task]`; M is the distinct actual `SafetyBlockedError("turn_safety_blocked:provider_operations_unproven")` raised by native capture finish, with actual operation-coverage cause. P was already caught in the body and is not substituted for either. Capture has body released but session unfinished/held; actual coordinator/tracker stay safety-blocked/faulted. Preserve all real setup/operation/local originals and SQL/cursor evidence unchanged. An unexpected task-construction, pending timeout, error order or native outcome is a failed qualification, not an alternate accepted branch.
6. Run the real database finalizer outside the original exception handler and require the first retained exact C; no shutdown/disposal/lease release, no fault reset or successful cleanup fabrication. Keep roots/tasks/errors strongly held until that exact child exits normally. Parent requires matching PID/scenario/process group, zero exit and reap; timeout fails. Child containment proves original **body assertions plus authentic failed lifetime**, not durable cleanup success.
7. Freeze both paths, obtain independent source review, then ROOT qualifies the one exact node and unchanged controls. Full policy module is not expected GREEN while its four distinct unresolved-original cases remain unmigrated. Gate those four separately with their exact no-finish contracts; only afterward consider real route-persistence/empty/owned-entry groups. No bulk “catch any finalizer error” migration.

## Deferred authority decisions

The actual route lifecycle can release proven unsent finance/remove only authorized sources while still lacking a terminal completion writer/cause acknowledgment. In-flight finance may correctly remain sent; empty capture cannot adopt orphan authority; UNKNOWN cannot become committed/rolled-back merely because native exit completed. Genuine capture and manager ownership do not resolve those Gate B/D or recovery semantics. Preserve all positive release/removal, no-write, original identity, signed-accounting, cursor and strict source-verifier assertions. Any case that genuinely requires successful durable cleanup needs separately approved authentic terminal-source authority, not conversion into a denial or a permissive child result.
