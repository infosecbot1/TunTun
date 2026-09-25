# Already-released pair: independent plan review

Spec: PASS for the bounded representative-first proposal. Quality: PASS. No blocking source/API mismatch found. This is plan review, not implementation release or new runtime acceptance.

Reviewed the complete plan, complete 398-line caller module, existing persistence probe, relevant shared helper bodies and native `_clean` ordering, source inventory, and the two target baseline traces. No imports, tests, lint, format, Git or native operations were run; only this report was written.

## Source-backed assessment

- The exact pair at `test_search_owned_route_empty_released.py:143–189` has the proposed argument order: `monkeypatch` precedes `consumed`. Its actual pre-cleanup finance release, optional consume claim, three finance-table equalities, one signal/event and exact selected tuple are preserved by the plan. The evidence checkpoint belongs after the final read context exits at :189, still inside `_real_route`; merely observing the tuple inside that context is insufficient.
- The import-by-value seam at that module's :19–23 requires patching its local `_close_through_actual_cleanup`, not just the persistence definition. Plan :45–49 correctly requires identity validation, one saved-helper delegation and a new body branch. The helper's existing `wrong_owner=False` default at persistence :622–631 must apply to BOTH new cases. Reusing the existing unconsumed persistence branch would incorrectly require a wrong-owner probe; the plan explicitly prevents that.
- Existing optional evidence APIs are compatible: persistence `_real_route` :1185 onward retains the four-item yield and exposes adapter/owner inventories; `_close_through_actual_cleanup` :622–810 retains actual cleanup/settlement/primary and lifecycle objects before awaiting and publishes completion only after its original finally. No shared helper edit or invented allocation inventory is needed. The lifecycle list overlaps owner originals and cannot become a fourth disjoint list.
- The fixed C/CLOSED contract is grounded in the already-used helper's exact primary/PermissionError assertions and `operation_handoff.py:778–847`: resource cleanup can return before `finish(..., "CLOSED")` fails to supply durable completion, producing `PermissionError("search_status_pending_recovery")`. DONE settlement and same `_Result` identity must remain required; neither pending settlement nor successful durable cleanup is an alternative.
- The current probe's graph, inventory, cleanup, record, native-task/error and real database-finalizer blocks can remain unchanged. The proposed additions fit its existing body-dispatch and retained-body branches. Child-only imports avoid a top-level persistence-probe/caller import cycle; the launcher remains standard-library-only. Exact normal PID/PGID/JSON/zero-exit/reap proof stays mandatory.

## Evidence and release boundaries

The baseline raw confirms 7 failures and 7 teardown errors in 5.05s. Both target traces reach normal `contextlib.__aexit__`/`anext` through `_real_route` and `_owner`, then exact native M with `operation_coverage_unproven` cause. This establishes original-body completion, not future database `[C, M]` order. The planned earlier passive retention of actual C and real finalizer refusal by identical C require representative qualification.

Plan :68–71 provides a stage-safe gate: one temporary tmp_path-only unconsumed representative, original pair signatures/default native calls retained, existing three persistence children rerun, then independent evidence review and explicit ROOT release before consumed activation and public-wrapper migration. Empty/read-only three and orphan-rejection two stay byte-identical and unqualified by this slice. No Gate B/D claim follows from containment.

Implementation review must verify byte preservation of the named common blocks, the pair's original assertions, the other five bodies, and the consumed UUID/removed-source relationship. These are specified acceptance checks, not unresolved plan defects. ROOT subsequently reported the prior persistence gates terminal/PASS; their independent evidence review is a separate artifact.

## Verified frozen hashes

- Plan: `d9c19612a9641dd1c9888e3ed5efd37676c3d43ccbae4946328647042f40f222`
- Caller module: `7c84f0ee954f73686357af829f1a0c84031536709027d311230f38feac7da7ed`
- Existing probe: `114f503ae962835c91c4091359d928ae7eaebddfa4907b9d052bc3e1cfbc2be8`
- Protected persistence helper module: `2f4bcd39bdc67f11e9472a1e483cc25a4d62c088bf74e5bbd6b28ae7cbcbb46e`
- Baseline raw: `fb93b0c74b35514027d638e4ef33e4d0d8ddf82435c759658248bda67b482a65`
