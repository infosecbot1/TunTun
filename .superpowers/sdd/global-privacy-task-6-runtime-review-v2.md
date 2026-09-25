# Spec compliance: Approved for the bounded runtime partition

Task quality: **Approved**. Both v1 Important findings and the concurrent-loser Minor finding are resolved. No remaining Critical or Important finding was identified in this partition. This verdict does not accept the full connected increment, SQL partition, historical timeout qualification, or Phase 1.

## Review basis

Same Task6 runtime brief, preflight, global constraints, and reviewer template as v1. Reviewed the revised implementation report and v2 diff against base/HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09` (uncommitted new test, 1003 lines). SHA-256 verification matched all dispatched artifacts:

- Diff: `c6e075780690117959a2b24df2f8456b987f6dd7598db2772d7074907524527f`.
- Source: `0c8f917d998dccf22995aa9fd69cb953155d3a464381e621e8780133267d28f7`.
- Implementer report: `c12c7d499b411ba44270dc36f22aeff60d202656e4b01dd0bfeb6e62509b078e`.

All source references below mean `tests/integration/privacy/test_global_reconciliation_runtime.py`.

## Findings resolved and strengths

- **I1, cleanup — resolved.** `_cleanup_native` at lines 386–409 attempts each cleanup action separately and attempts `native.aclose` after earlier action failures. It preserves an existing primary exception and annotates cleanup errors, while otherwise raising an exception group. `_join_tasks` at lines 363–383 joins exact retained handles, bounds diagnostic waiting, and surfaces unexpected task failures; only cancellation and explicitly matched type/message outcomes are exempted. This replaces the earlier unconditional suppression of task exceptions.
- Native session setup and scope/claim work that can create or retain owners now execute inside protected bodies: independence lines 472–482, marker replay lines 572–575, physical orphan lines 733–754, Qwen lines 779–800, search lines 853 onward, and PTT's protected body in the node beginning at line 939. Remaining synchronous local declarations/monkeypatch setup before some try blocks do not park native owners. The dangerous awaited setup paths identified in v1 are covered.
- Search cleanup at lines 926–935 releases the reserve gate, joins its producer, closes the real pending handoff, then joins the dependent budget task. Facade/session errors cannot bypass the final native close because those actions run through `_cleanup_native`. PTT releases the child before owner/child/budget joins at lines 996–1003; Qwen releases its authorizer gate before cleanup at lines 813–823; global and old Reachy gates likewise release before their exact joins at lines 661–669, 712–721, and 761–763.
- **I2, exact cache identity — resolved.** Lines 638–643 capture the original key and attempt object while the component gate is held, and prove both concrete adapter scopes target its exact receipt. Line 651 requires that exact key still map to that exact attempt after final scope failure. Lines 653–660 separately require a new current-generation receipt and successful cache clearing. The test now distinguishes retaining the failed attempt from successful replacement on the subsequent generation.
- **Concurrent-loser Minor — resolved.** Lines 700–711 retain distinct-scope/shared-target assertions, require one success and one failure, and now require the exact `privacy_global_sweep_partial:scope` loser message before asserting a single credit and an empty cache.
- The revised source retains concrete native/Guard/tracker composition, real marker-transaction commit injection and original-job replay (lines 551–600), and the actual Qwen, search, and PTT producer paths. The permitted synthetic global audit boundary remains explicit at lines 164–189; durable job audit remains delegated to the real adapter. These claims and the resolved drain-entry concern retain the bounded source rationale documented in v1.

## Remaining Minor observation

The implementer reports the same inherited `LangChainPendingDeprecationWarning` from `.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17`. This is existing verification noise, not a runtime-partition regression. Dependency changes are outside this assignment. No new source-quality issue is identified.

## Evidence and limits

- The revised report records the full module as 9 passed / 1 warning in 4.07 seconds, exact terminal chunk `29f542`; the four named producer selectors yield 6 passed / 1 warning in 1.16 seconds, terminal chunk `002bfe`; Ruff check/format checks are reported clean. These are accurately treated as execution claims supplied with this source, not independently reproduced results. No already-reported suite was rerun.
- Root reports separate static gates and an in-progress connected gate. This reviewer neither polls that root-owned process nor infers a final result from it. The final connected gate and whole-increment review remain root obligations.
- The cleanup correction is assessed from its control flow. This review did not inject failures into every setup/cleanup operation or claim arbitrary cancellation-resistant tasks can always be terminated within the diagnostic deadline. The exact gates and retained owners in these tests are released before their dependent joins.
- No new outside-diff source checks were needed. The focused unchanged-code checks recorded in v1 remain the basis for native cleanup semantics, current-generation attempt replacement, real search forwarding, and synchronous proof validation immediately after drain return. Requirements spanning production wiring, accepted fixtures, SQL lifetime, preserved dirty paths, and the historical search timeout remain outside this source diff.
- The v2 diff was requested once. The tool's combined response truncated the middle of its single new-file hunk; under the allowed cut-off-hunk exception, source lines 500–858 were read with line numbers to recover the marker/global/orphan/Qwen functions and search setup. A later query returned line-number indexes only. No other separate changed-file read occurred.

## Reviewer command status

All read/hash/index commands completed with exit 0. Exact terminal chunk handles: `c30a4a` (diff), `74e3d6` (report), `f5c85c` (hash verification), `866ade` (truncated-hunk recovery), `1bc290` (line-number index). No live session_id or functions cell handle exists for this reviewer. No tests, Git commands, production writes, dependency changes, network/live-system access, or process discovery occurred. Only this review report was written, through apply_patch.
