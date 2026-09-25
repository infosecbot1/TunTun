# Three route-persistence capture cases — bounded proposal

Planning only; no source implementation is released. ROOT fresh baseline `67ad0e` / session `51600` is terminal: 3 FAIL + 3 teardown ERROR in 3.36s at module hash `c48bb771…` (verified `a5b8f7`). Saved raw: `search-route-persistence-next-baseline-terminal.json`. ROOT confirms all three original bodies returned normally through `_real_route` and `_owner` (`contextlib.__aexit__`, normal `anext`), then actual manager `SafetyBlockedError("turn_safety_blocked:provider_operations_unproven")` M arose from `RuntimeError("operation_coverage_unproven")`. The earlier inventory's unverified body-completion question is therefore resolved by this fresh evidence, not historical aggregate counts.

## Scope, guards, selectors

Baseline artifact SHA-256 supplied by ROOT: `04fb47a07c87efc80495de46df03f8ad6d37e548d52d27fdf04345a0e13b8ef2`. No baseline rerun or independent runtime claim is made here.

Proposed future scope is exactly:

1. `tests/integration/search/test_search_route_persistence.py`, SHA-256 `c48bb771160f41038b5a4862a43523deccfddc71323e07e5145aa9d114d79178`.
2. NEW `tests/fixtures/search_route_persistence_capture_probe.py` (ROOT verifies absence before release).

Keep four native non-cleanup identities and every other function/assertion unchanged except the two narrowly optional evidence helpers below. Do not edit shared owner/capture, other route modules, policy/probes or production. Freeze guards: owner `74b69ddbc6b3b80ee4f47f31934aed37d1852e9ef56283c91d671eee640d17d0`; capture `ec8a488ebf0e058d3433c3bee4d7d2595cadd67b68063a42c203f3173fa33759`; reused direct-task utilities `2aaa86d5e3a08863e4c74950093eab89c511d9708c4b94af6935186a01e65934`. ROOT saves beforeimages and rechecks current guard hashes; do not restore older bytes over later accepted work.

All selectors are under `tests/integration/search/test_search_route_persistence.py::`:

| Original selector | Exact child scenario | Fixed positive outcome retained |
| --- | --- | --- |
| `test_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity[False]` | `unsent_unconsumed` | Real reservation released/finished; no provider call; source/index/owned consume marker removed, unrelated marker retained; one revocation signal/event; exact revision-4 closing current and unchanged household; strict signed source selection. Existing wrong-owner denial before allocation remains. |
| `test_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity[True]` | `unsent_consumed` | Same removal/release and strict status proofs after real consume; provider call cancelled/finished, its ID retained in surviving status sources; unrelated marker retained. |
| `test_turn_lifecycle_reconciles_real_in_flight_route_without_unsent_release` | `in_flight` | Actual sent/marked_sent finance, issued route/index retained, exact revision-3 reserved current/household; one revocation event with empty revoked IDs; final full snapshot identical after subtracting precisely the outbox row. |

No positive SQL, signed accounting, worker, owner-task or no-network assertion becomes an expected-error substitute. Missing durable completion is already an explicit expected helper outcome; this proposal does not commission its terminal-source/Gate B/D authority.

## Exact body and optional evidence interface

Factor the two bodies into private async helpers with their original inputs/order, adding only keyword-only `capture_evidence=None`:

- `_run_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity(database, route_clock, catalog, budget_evidence, consumed, monkeypatch, *, capture_evidence=None)`.
- `_run_turn_lifecycle_reconciles_real_in_flight_route_without_unsent_release(database, route_clock, catalog, budget_evidence, monkeypatch, *, capture_evidence=None)`.

Preserve every original statement/assertion and lexical SQL context, except forwarding the optional dictionary to `_real_route` and `_close_through_actual_cleanup` and appending passive final evidence. Neither helper catches native fixture finalization. Ultimately original public functions become tmp_path-only child parents (plus original `consumed` parameter/False,True IDs), with their original asyncio markers. No parent database/clock/catalog/monkeypatch allocation for a child case.

Add optional keyword-only `capture_evidence=None` to `_real_route`; just before its existing yield, publish `route_fixture` containing exact `owner`, `route`, `adapter`, `signals`, `adapter_originals` and `owner_originals`. This exposes its existing local adapter list without introspecting/replacing factory closures. Preserve its tuple yield, genuine prepare/persist/bound-source assertions and same-task finally unchanged. Existing callers omitting the keyword behave identically.

Add the same optional keyword to `_close_through_actual_cleanup`, after its existing keyword arguments; default behavior and None return remain unchanged for every existing caller. Its **only additions are passive dictionary writes**:

- After actual cleanup creation and P construction, before the existing try/await: publish `cleanup_evidence` holding the actual `cleanup`, `cleanup_owner`, `cleanup_settlement`, `primary`, `lifecycle`, `citations`, `native_factory`, `lifecycle_originals`, `allocation_tasks`, `returns`, `network_calls`, `before_cursor`, `removed_sources`, `wrong_owner`. Retain these existing lists/objects, not copies that become new custody owners.
- After the existing try/finally has fully completed, publish exact `result`, `error`, final native lifecycle outcome and P note tuple, then `helper_complete=True` last. Never publish completion merely when `close_owned_turn` returns: the remaining original cancellation/settlement/finally assertions must also have passed.

The final **body** checkpoint is separate. Unsent: after the final real read transaction exits (following strict selected-source checks). In-flight: after the final `assert after == before`. Publish `owner`, `record`, `slot`, `route`, exact body cursor/phase, key/current/household baseline primitives, call/ledger IDs, events/signals and relevant original body variables (unsent unrelated marker and removed_sources; in-flight before/normalized-after snapshots). Set `body_complete=True` last. Do not add SQL or another UoW to build evidence.

## Child observation, originals and real tasks

Use a standard-library-only launcher with lazy child imports, actual `_database_at`, process lease/factory/epoch, clock/catalog/evidence, and scoped `pytest.MonkeyPatch`. Require exact scenario/PID/process-group JSON, zero normal exit, bounded exact-child timeout kill/reap and retained scratch path. No broader process cleanup.

The child passively wraps only the route-persistence module's `_close_through_actual_cleanup` binding, delegates once in the same body task with unchanged arguments/dictionary, and never alters its actual factory observer/lifecycle. Before delegation, validate `route_fixture` and locate exactly one genuine globally retained capture by database + record + owner originals. Save exact native process binding/provider/context/subject/bridge/session/tracker/admission roots; set separate `native_evidence["fixture"]` to that **actual capture**. No facade, source swap, second capture or rebinding.

The shared helper exposes the already-created cleanup owner and settlement before its first wait; keep those references through child exit. After saved helper returns, require helper_complete and the strict C/result facts below, then append actual cleanup owner once to database tasks and actual C once to database errors. This is deliberately **new passive retention before later body SQL and manager exit**. It does not suppress helper/body errors; any failure before the final body checkpoint fails qualification regardless of a later M.

Keep adapter originals, owner originals and capture setup originals as separate native inventories with exact identity/multiplicity and outcomes. The lifecycle originals list is an **overlapping subset witness**: its sole object was allocated by the saved owner factory, so it must occur exactly once in owner originals and in lifecycle originals, with allocation task exactly cleanup.owner. Never append it to owner originals a second time, deduplicate lists or demand false disjointness. Adapter/setup inventories remain distinct from owner custody. Snapshot completed native inventories after the helper returns; original later body reads remain lexical originals with original SQL/exit assertions, not an invented new allocation observer. No task/factory replacement, extra native original or acknowledgment is introduced.

Reuse unchanged `_observe_native_tasks`, `_check_background`, `_same_items`, `_terminal` from the direct probe, not its answer outcome checks or policy cleanup checks. Native observations start before body execution with empty native_evidence; graph selection begins at the wrapper's capture correlation. Require default task factory, one real manager finish, one outer barrier, the three actual reachy_safety/reachy_attempt/tracked_task_join background tasks and **no reconciliation task**. Retain exact returned tasks before registry eviction; call `_check_background(..., reconciled=False)`. Construction fallback, timeout or alternate task shape fails qualification.

## One fixed lifetime contract for all three, with table-specific SQL

1. P is the exact original `CancelledError("original search body cancellation")`, caught inside the original helper, with its unchanged single note `additional search cleanup failure: PermissionError`. P is not an accepted escaped fixture error or database cleanup error.
2. Cleanup owner is done/noncancelled, task exception None. Its exact native `_Result` is also the **DONE, noncancelled settlement result**. C is its actual error, exact type PermissionError, args `("search_status_pending_recovery",)`. This is neither policy's NoResources AssertionError nor its pending cleanup future. Preserve one lifecycle original with UUID transaction identity, committed/full exit, released ownership, exact allocation task, returns and no network work. No cleanup setup/fallback error is accepted.
3. The source-specific record phase is **CLOSED**, not CLEANUP_FAILED: `_clean` has successfully run real resource cleanup, calls `finish(..., "CLOSED")`, obtains no completion permit, then creates C and faults coverage. Original helper later `finish("CLOSED")` returns None without changing it. Record lease/cleanup/plan/producer signal are None, record closing; slot cause generation 1, acknowledged generation 0, finish attempted, unretired, no finish permit/route-removal/bound pending original, cleanup_complete false. Exact per-scenario cursor/SQL from the table remains intact. Completed resource mutation is not durable search completion.
4. After body_complete, genuine capture finalization separately creates its actual finish task and raises M: exact SafetyBlockedError args `("turn_safety_blocked:provider_operations_unproven",)`, caused by RuntimeError args `("operation_coverage_unproven",)`. Exact native manager/barrier tasks propagate that M. Capture errors `[M]`, body released True, session finished False, held global custody; native manager admission/TurnBinding retained, coordinator SAFETY_BLOCKED with its sealed native drain, tracker sticky CLEANUP_REQUEST_FAILED. All originals are terminal and factory unlocked/unquarantined; no pending-original branch is accepted.
5. New observed database custody is exactly tasks `[cleanup.owner, capture.finish_task]`, errors `[C, M]`; internal manager/background tasks are separately retained. The uninstrumented baseline proves native M but does not establish this new C-first custody ordering. No replacement errors or broad type-only catches: verify actual object identity and args after scoped expected-error assertions.
6. Invoke actual database finalizer outside the catch of M. It must raise **the same C**, its first retained error, before factory shutdown/disposal/scratch deletion/process-lease release. Keep exact originals, process roots, result/error identities, native tasks, state and global capture custody through exact normal child exit. Never clear faults/errors, retry cleanup/finish or reclassify source authority to release the database.

## Finite staged gates

1. Baseline gate is satisfied only for original body completion + real M/cause by ROOT `67ad0e`; detailed proposed custody invariants still need strict qualification. Independently review this plan and save exact beforeimages before any source release.
2. Representative stage: factor the two bodies and optional evidence, but preserve all three original public wrappers/signatures as default native helper calls. Add ONE temporary tmp_path-only parent in the same module, `test_route_persistence_capture_representative_unsent`, invoking `unsent_unconsumed`. Only that scenario is activated in the new probe. Original unactivated IDs retain baseline semantics. Freeze both paths, review full preservation/default behavior and then ROOT alone runs that representative plus agreed native non-cleanup controls.
3. After strict representative proof and review, release remaining two fixed scenarios, migrate all three original IDs to final child parents, and remove the temporary parent. Freeze/review before ROOT qualifies each new scenario, all seven module cases, and agreed directly shared-helper regression controls. No mutation of other callers is implied by running controls.
4. Unexpected original assertion, cleanup error/settlement, CLOSED state, native task identity, M/cause or first-error refusal stops the stage for source-grounded review. Do not introduce runtime-selected success/error alternatives. No whole-module GREEN or Gate B/D completion claim until corresponding evidence exists; no authority work is part of this proposal.
