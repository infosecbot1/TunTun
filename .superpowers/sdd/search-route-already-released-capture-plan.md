# Already-released route pair — bounded capture proposal

Plan only; no Python source release. ROOT baseline `9eac58` / session `39581` is terminal: entire unchanged empty/released module 7 FAIL + 7 ERROR in 5.05s. ROOT read the complete raw and confirms all original bodies return normally through genuine `_owner`/`_real_route`, then actual `SafetyBlockedError("turn_safety_blocked:provider_operations_unproven")` arises from `RuntimeError("operation_coverage_unproven")`. Artifact `search-route-empty-next-baseline-terminal.json` SHA-256 `fb93b0c74b35514027d638e4ef33e4d0d8ddf82435c759658248bda67b482a65`. This supplies fresh original-body/finalization evidence, not proof of any future C-first fixture custody.

## Exact scope and guards

Only these two original selectors are proposed, under `tests/integration/search/test_search_owned_route_empty_released.py::`:

- `test_owned_already_released_unsent_route_removes_only_owned_sources[False]`
- `test_owned_already_released_unsent_route_removes_only_owned_sources[True]`

Recommended future source paths, exactly two existing files:

1. `tests/integration/search/test_search_owned_route_empty_released.py`, current SHA-256 `7c84f0ee954f73686357af829f1a0c84031536709027d311230f38feac7da7ed`.
2. `tests/fixtures/search_route_persistence_capture_probe.py`, inspected SHA-256 `114f503ae962835c91c4091359d928ae7eaebddfa4907b9d052bc3e1cfbc2be8`.

Protected optional-helper module: `tests/integration/search/test_search_route_persistence.py`, `2f4bcd39bdc67f11e9472a1e483cc25a4d62c088bf74e5bbd6b28ae7cbcbb46e`. No further helper edits are proposed. ROOT must first finish its current persistence qualification, then save accepted beforeimages/recheck hashes; the inspected probe hash is not a claim that ongoing gates passed. Owner/capture/native-task utility dependencies and all other currently frozen paths remain unchanged.

Empty/read-only three and orphan-rejection two remain separate native tests, byte-identical. In particular, do not extend this probe's PermissionError/CLOSED contract to the orphan's actual SearchStatusSourceUnavailable rejection or manufacture route/cursor setup for empty cases.

## Reuse choice and tradeoffs

**Recommend narrow additive reuse of the existing persistence probe**, not a new copied probe. Its real graph, three inventory checks, lifecycle-original subset, exact P/C/DONE result, CLOSED state, manager/background tasks, M, database first-C refusal and held-root checks match this pair's existing shared helper. Differences are explicit caller-module binding, private body arguments and body-specific positive observations.

Copying roughly 400 lines to another probe would duplicate all lifetime/custody checks and invite divergence. Extracting a generic runner into a new fixture module would add a third path and risk changing an accepted sensitive flow merely to parameterize two callers. Extraction is therefore not needed now. If implementation reveals a genuine common-code incompatibility, stop for review rather than widening to callbacks/accepted-error modes; any extraction requires a separate behavior-preserving extraction-only freeze/review and ROOT rerun of all three existing persistence scenarios **before** new caller activation. No extraction is implicitly authorized by this plan.

Add explicit literals `already_released_unconsumed` and `already_released_consumed` to the existing standard-library launcher's allowlist and child dispatcher. Preserve its exact subprocess, timeout, PID/group, zero-exit/reap and retained-scratch assertions. Native imports remain child-only. Select the already-released module only for these literals; existing persistence scenarios continue through their existing paths. No scenario-derived error acceptance or catch-all dispatch is allowed.

## Original body and passive evidence

Extract only the pair's shared body into:

`_run_owned_already_released_unsent_route_removes_only_owned_sources(database, route_clock, catalog, budget_evidence, monkeypatch, consumed, *, capture_evidence=None)`.

Preserve original argument order, statements, assertions and SQL contexts. Forward optional evidence to the **already implemented** `_real_route(..., capture_evidence=...)` and `_close_through_actual_cleanup(..., removed_sources=removed, capture_evidence=...)`. Default None preserves native behavior and implicit shared-helper return; no new helper implementation or route setup is needed.

The existing nested `route_fixture` exposes exact owner/route/adapter/signals and adapter/owner original lists. Existing `cleanup_evidence` exposes real cleanup owner/settlement/P/lifecycle/citations/native factory/subset/task lists before awaiting, then exact result/error/outcome/notes and helper_complete only after original try/finally. Do not overwrite these dictionaries with copied or inferred facts.

Add only a final `body` dictionary after the **last original read transaction exits**—outside the `async with database.factory()` containing `selected == ("closing", 4, 0, None)`, but still inside `_real_route`. Required common keys: `owner`, `record`, `slot`, `route`, `body_cursor`, `body_phase`, `signals`. Pair-specific keys: `consumed`, `call_id` (actual UUID or None), `removed_sources` (the exact existing `removed` object), `before`, `after` (existing snapshots), `events`, `selected` (actual tuple). Set top-level body_complete=True last. Do not invent a persistence-body `key`/current/household baseline absent from this original body or add another SQL read to obtain one.

Final public wrapper keeps its original node name, module asyncio mark and `consumed` False/True parametrization/IDs, becoming `(tmp_path, consumed)` and invoking the exact mapped scenario. It must not allocate parent database/clock/catalog/monkeypatch fixtures. All positive assertions remain in the private body.

## Exact caller-binding observation and preservation boundary

The empty/released module imports both helpers by value. Before patching, new scenarios must select that **actual caller module**, verify its `_close_through_actual_cleanup` is the expected shared persistence helper, save it, and patch only that imported binding for the current child. Patching only the defining persistence module would miss this caller. Existing scenarios still select the persistence module exactly as before.

Reuse the existing passive helper wrapper unchanged: same arguments, same actual body task, same dictionary, saved helper called once; retain genuine cleanup result C/owner only after all helper assertions return, before the remaining original body reads and native manager exit. No wrapper around `_real_route`, provider/source/factory or acknowledgment is needed. Existing optional route evidence already exposes its hidden local inventory.

The common native predicate blocks (`require_graph`, `require_inventories`, `require_cleanup`, `require_record`, helper observation, native M/task/state/custody and actual database-finalizer checks) should remain byte-identical. Limit existing probe changes to exact allowlist/consumed mapping, lazy caller/body selection, the patch-target expression, invocation of the new private body and a distinct pair-specific body-check branch. Any wider edit requires rationale and fresh review. Preserve current unsent_unconsumed wrong-owner behavior; the new pair always has `wrong_owner=False`, including its unconsumed sibling.

## Fixed outcomes, no acceptance alternatives

Both scenarios preserve actual pre-cleanup proven-unsent financial release. False has no consume claim/provider-call ID; True actually consumes and retains the real provider-call UUID. The subsequent cleanup must leave all three before/after finance tables (reservations, provider calls, cost ledger) identical, remove only the owned route source, emit exactly the existing one revocation signal/event naming that route, and return selected status exactly `("closing", 4, 0, None)`. Do not substitute the persistence test's initial reservation-release oracle: these rows were already released **before** cleanup.

Pair-specific retained-body checks require consumed identity, `removed_sources is cleanup_evidence["removed_sources"]`, wrong_owner False, correct call-ID/removed-source relationship, original finance-table equality, event route ID, selected tuple, revision-4/closing cursor, body phase CLOSED and exact shared signals. Original SQL assertions remain the authoritative body checks; added checks do not replace them.

Both use the common **single** native contract:

- Exact caught P = CancelledError("original search body cancellation"), existing single opaque PermissionError note unchanged.
- Actual cleanup owner done/noncancelled/task exception None; actual `_Result` is identical to the DONE noncancelled settlement result. C is exact PermissionError with args `("search_status_pending_recovery",)`. No setup/fallback error, `_NoResources`, pending cleanup settlement or pending-original refusal alternative.
- Exactly one native committed/full-exit lifecycle original, allocated on cleanup.owner and appearing once in the existing owner-originals list. Lifecycle list is an overlapping **subset witness**, not a fourth disjoint custodian. Adapter/owner/capture-setup inventory identity/multiplicity stays intact; no repeated append or deduplication. Lexical original reads/financial setup are not fabricated as observer entries.
- Record CLOSED/closing with lease/plan/cleanup/producer cleared; generation 1 vs acknowledged generation 0, no bound pending original, route-removal or finish permit, finish attempted but unretired. This is not durable cleanup success.
- Actual capture finish separately raises M of exact SafetyBlockedError with the baseline args/cause, same M propagated by real manager/barrier tasks; capture body released, session unfinished/held. Existing three native background results, no reconciliation/fallback, correlated admission/TurnBinding/sealed drain and sticky CLEANUP_REQUEST_FAILED remain exact. No fabricated tasks or production authority.
- New passive fixture retention explicitly yields database tasks `[cleanup.owner, capture.finish_task]`, errors `[C, M]`, while capture errors are `[M]`. This C-before-M order is **new observation**, not inferred from the unchanged module baseline. Actual database finalizer, outside M's handler, must raise identical C before shutdown/disposal/deletion/lease release. Hold roots/tasks/errors until exact normal child termination; no retries/reset or synthetic successful close.

## Staged gates

1. Current persistence final qualification/freeze must complete first. ROOT baseline9eac58 establishes this pair's original body return and native M/cause. Independent review of this proposal and accepted-hash beforeimages are required before source release.
2. Representative stage: extract the private body and evidence forwarding while keeping the original pair's public signature/native default calls unchanged. Add one temporary tmp_path-only parent in the same module, `test_owned_already_released_capture_representative`, selecting only `already_released_unconsumed`. Extend the probe only for that literal. Freeze/review both files, including exact old common-block preservation, before ROOT runs the representative plus all three existing persistence child scenarios and relevant accepted native default controls. Other five empty/orphan IDs are neither activated nor claimed passing.
3. After observed representative proof and independent review, release only the consumed literal/check branch and final pair-wrapper migration; remove the temporary parent. Freeze/review, then ROOT qualifies new consumed case, original pair together, all seven persistence cases, and agreed shared-helper regressions. The empty/released whole module is **not expected GREEN** while its other five native failures remain separately scoped.
4. Any unexpected helper result, body checkpoint, state/task shape or custody order stops for source-grounded review. No dynamic alternate acceptance, shared-helper rewrite, orphan repair or scope expansion. Passing this pair would qualify preserved positive assertions with authentic failed lifetime containment, not Gate B/D completion.
