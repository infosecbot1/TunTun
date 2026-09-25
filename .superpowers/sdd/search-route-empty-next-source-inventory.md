# Empty/already-released routes: next source inventory

Read-only inventory, not implementation or source activation. Read the complete 398-line requested module and the corresponding earlier inventory. No Python source changes, imports, runtime, lint/format or Git operations. No entry-fault or other module investigation is included.

## Source and exact seven IDs

Module: `tests/integration/search/test_search_owned_route_empty_released.py`, SHA-256 `7c84f0ee954f73686357af829f1a0c84031536709027d311230f38feac7da7ed`.

Earlier inventory: `.superpowers/sdd/search-route-next-capture-inventory.md`, SHA-256 `536306f56537135e0e9c0e7cfe66385750c3debf8dcd7ba8719b4a01bcd3f293`. Historical 7 FAIL + 7 ERROR is not a fresh result or evidence of body completion.

Each exact suffix below belongs to the module above:

1. `test_owned_empty_route_is_read_only_and_fully_released[never_started]`
2. `test_owned_empty_route_is_read_only_and_fully_released[rolled_back_start]`
3. `test_owned_empty_route_is_read_only_and_fully_released[deciding]`
4. `test_owned_already_released_unsent_route_removes_only_owned_sources[False]`
5. `test_owned_already_released_unsent_route_removes_only_owned_sources[True]`
6. `test_owned_no_cursor_orphan_receipt_rejects_empty_capture[never_started]`
7. `test_owned_no_cursor_orphan_receipt_rejects_empty_capture[rolled_back_start]`

All seven already use genuine captured ownership, directly through `_owner` or the existing `_real_route`. There is no unprepared-fixture switch to flip.

## Three distinct original contracts

### Empty/read-only, :36–140 — three IDs

Setup preserves actual never-started, genuinely rolled-back/acknowledged start, or deciding status. No route authorization object is created. Existing inline lifecycle instrumentation saves the actual handoff factory, observes one native original on the actual cleanup owner, and verifies real `close_owned_turn` returns with unchanged cleanup-completion state and cursor, no route-removal residue, rolled-back transaction/full exit and released native task/sync ownership. Its `returned` list records that original's transaction ID.

The body requests actual cancel cleanup, preserves exact P = `CancelledError("genuine empty route producer cancellation")` through `handoff.failed`, requires cleanup owner done/noncancelled, cleanup settlement done, exactly one lifecycle return, no retirement/finish permit, zero cause acknowledgment, and final full database snapshot unchanged. Final-body checkpoint is **after** `assert await _snapshot(database) == before` at :140.

The source-grounded expected lifetime limitation is missing durable completion after successful empty resource cleanup: C should be `PermissionError("search_status_pending_recovery")`, with the owner/settlement sharing the actual result, and record CLOSED. **The current inline body does not assert C's type/args, same-result identity, P note or record phase.** These are proposed additional native observations needing fresh evidence, not existing test assertions or measured outcomes. Do not infer them solely from done futures. No pending-original failure is required by the original body; it already demands route-removal cleared and the observed original fully released.

The newly optional `_real_route` and `_close_through_actual_cleanup` are **not drop-in replacements**. `_real_route` creates a real route/reservation, and the shared close helper expects a nonempty cursor and route. Using either to synthesize prerequisites would change these empty-state tests. Keep the inline lifecycle logic; future evidence would have to expose its actual locals passively, before the wait and after the final original assertion. Generic native task/held-root utilities may be reusable, but not the route-persistence body/state contract.

### Already released/owned removal, :143–189 — two IDs

These already call both reusable helpers. `_real_route` supplies actual persisted route/reservation; the body genuinely releases proven-unsent finance first, with optional real consumed provider-call claim. It then calls `_close_through_actual_cleanup(..., removed_sources=removed)` and requires budget reservations, provider calls and ledger unchanged by this later cleanup. One revocation signal/event must name the route, and current projection must be exactly `("closing", 4, 0, None)`.

The shared helper already asserts P = `CancelledError("original search body cancellation")`, its exact opaque PermissionError note, actual C = `PermissionError("search_status_pending_recovery")`, and one native `_Result` shared by owner and DONE settlement. Its lifecycle original is committed/full-exit; missing durable completion does not undo the positive real source removal. Expected record disposition is CLOSED, not the failed-resource phase.

Both optional helper evidence dictionaries can be forwarded without replacing assertions, native setup or default behavior. `_real_route` exposes its existing adapter list through `route_fixture` while preserving its four-item yield; the cleanup helper exposes exact actual locals/result after its original finally. A separate local final-body checkpoint remains essential **after the final read context has exited**, not merely after `selected == ...` within the transaction. Its evidence must preserve the body-specific before/after finance snapshots, consumed/call ID/removed sources, event and selected tuple; copying the persistence body's different SQL assertions is not a substitute.

These two are the smallest likely reuse slice after the current helper representative is accepted, subject to a fresh baseline. This is a source compatibility assessment, not a release or predicted GREEN.

### Orphan-source rejection, :192–398 — two IDs

Both preserve a genuinely absent cursor and an intentionally inserted orphan receipt. The rolled-back-start sibling must retain its actual rollback/full-exit acknowledgment. Existing instrumentation traces the real repository capture on the worker, requires **no write SQL**, and retains actual original/attempt/factory-task/route-task/error objects.

The original body expressly requires one exact `SearchStatusSourceUnavailable` rejection with reason `coverage_mismatch`, shared by capture errors, route errors and cleanup's actual same owner/settlement `_Result.error`. It must not be replaced by pending-recovery PermissionError. Original P is `CancelledError("orphan receipt producer cancellation")`, with its exact opaque SearchStatusSourceUnavailable note. Route acknowledgment is genuinely `rolled_back`, never `checked_empty`; capture flags are exactly `(True, False, False, False, None)`; transaction is rolled back/full-exit and released; full snapshot remains unchanged. Retained attempt has DONE settlement, original/capture/candidate/ownership cleared, unsealed/unclaimed; slot route-removal cleared with exact rolled-back acknowledgment, cursor absent, no retired/finish permit, record lease/cleanup cleared, no network calls.

This is a real authority rejection of an invalid source, deliberately tested—not permission to repair/delete the orphan or grant completion. Source predicts failed-resource disposition CLEANUP_FAILED, unlike successful empty/removal followed by missing completion; the current body does not explicitly assert that phase, so fresh native observation must verify it. Final-body checkpoint belongs after **all** the assertions through `network_calls == []` at :398; the earlier snapshot check at :369 is insufficient.

Neither route-building `_real_route` nor the shared successful-owned-close observer is compatible with these original rejection checkpoints. Replacing them would erase no-cursor/no-write/error-identity coverage. Future observation would retain the existing inline locals and its actual rejection; only generic child/task/capture custody utilities are potentially shared.

## Custody/subset relationship and fresh evidence boundary

All three groups' lifecycle observer lists receive originals from a saved native handoff factory that already appends those objects to owner originals. The lifecycle list is an **overlapping subset witness**, not a new disjoint inventory: require exact singleton identity/multiplicity and original allocating task; never append again or deduplicate. In the already-released pair, genuine adapter, owner and capture-setup inventories remain separate. Direct lexical setup/consume/release/read UoWs are not automatically members of those lists; do not invent observer entries or force counts to imply complete capture of allocations that were never observed.

Already-released imports the shared helpers into this module's own bindings. Any future narrowly scoped observation must target the actual caller binding; patching only the defining module would not intercept the already-imported name. Shared default None behavior must remain identical for every existing caller. Current representative source and all other frozen sources remain untouched.

ROOT fresh exact seven-ID baselines must establish final body completion (including transaction exit), actual escaped capture/manager error and cause, database first-error order, and whether refusal occurs before or after body release/finish creation. Historical uniform counts cannot establish one lifetime result across different C types. Same-result settlement/native phase assertions not already in empty-body source require explicit qualification, not an inference upgraded to proof. Any earlier failure of positive snapshot/source/acknowledgment assertions is a body issue, not admissible finalizer containment.

If later observation newly retains actual C before native M, that changes fixture error custody and must be explicitly reviewed; it is not an existing baseline fact. Preserve real cleanup and manager tasks/errors, primary identity/notes and actual first-error database refusal, with no terminal-source fabrication, fault reset, duplicate owner, added acknowledgment or cleanup-success substitution. This report authorizes none of those changes and supplies no Gate B/D completion.
