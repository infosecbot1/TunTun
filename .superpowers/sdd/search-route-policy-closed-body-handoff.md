# Route-policy closed-owner body handoff

Source implementation DONE and frozen; no runtime qualification claimed. ROOT owns the parallel new probe and all formatting/lint/import/tests. Release: `search-route-policy-closed-task-brief.md`, accepted plan `27ff49df`, independent plan review `f344d747`, actual baseline `8c51a2` (1 failure + 1 teardown error).

## Owned source

`tests/integration/search/test_search_status_route_policy.py`, 813 lines.

- Beforeimage: `.superpowers/sdd/route-policy-closed-before/test_search_status_route_policy.py`.
- Before/current pre-edit SHA-256 both verified: `c555981c7c4a4e379d5f1e33916dee996a6db8e352d517bbc124fbfa7bfa6c81`.
- Frozen implementation SHA-256: `98caef299155edb12fd61bf95f9ed7b7ccf45ca2e6aef6d35bd0f8e2159d86a7`.

## Complete delta and interface

One import of the ROOT-owned probe's standard-library launcher `run_capture_child`. The existing public `test_policy_closed_owner_blocks_release_despite_real_complete_rollback` keeps its exact node name and module-level asyncio marker; it now accepts only `tmp_path` and invokes `run_capture_child(tmp_path, "closed_owner")`.

Its original body lives in `_run_policy_closed_owner_blocks_release_despite_real_complete_rollback(database, route_clock, catalog, budget_evidence, monkeypatch, *, capture_evidence=None)`. The exact `_case` yielded object is recorded before the body's first await. After every original assertion and the final real signed accounting read return, the optional dictionary receives `primary`, `owner`, `record`, `slot`, `cleanup`, `route`, `permit`, `original`, `adapter_originals`, `owner_originals`, `body_cursor`, `body_phase`, `acknowledged`, and `acknowledgment`. `body_complete=True` is assigned last. These are the actual existing objects/fields; evidence performs no native operation or custody append. The default helper path does no evidence work.

## Source preservation checks

Read the full 781-line original source and full resulting three-hunk unified diff. Read-only textual checks established:

- All bytes outside the target function are identical after subtracting the single authorized import. Thus every other function, decorator, parameter ID, fixture and `_case` finally block remains unchanged; the other 20 policy identities are not migrated.
- The original target body from its docstring through the existing cleanup comment is byte-identical after subtracting the two authorized evidence blocks. No original assertion, callback/fault scope, real rollback, acknowledgment, closed-owner exception check, release-count assertion or signed accounting read changed.
- The only remaining target delta is the private-helper/public-parent split and optional evidence keyword.

No helper, production body, prior probe, other integration module or protected-source path was edited. No imports, Python execution, collection, runtime, lint, formatting, Git, external access or cleanup was performed. Source checks are not runtime proof.

No interface uncertainty identified. The new probe must exist and provide the agreed launcher/private-body invocation before ROOT performs import or collection. Native C/M/settlement/state and genuine database-refusal qualification remain ROOT's pending strict child gate; this body handoff does not establish them or broaden scope to the four other policy faults. No further source edits after this freeze without explicit release.
