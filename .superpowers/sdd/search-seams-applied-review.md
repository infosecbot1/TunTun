# Search capture seams: independent applied-source review

**Spec: ACCEPT. Quality: ACCEPT. No actionable defect found in the reviewed applied source.** This is source/preservation acceptance for Slice 1 only, not native capture/drainage or full-search acceptance.

## Exact reconstruction and pins

- Baseline: `/private/tmp/tuntun-search-seams.UBAOt9/search_subject_capture.before.py`, `ec8a488ebf0e058d3433c3bee4d7d2595cadd67b68063a42c203f3173fa33759`, 64,261 characters.
- Final reviewed proposal: `search-capture-native-plan-proposal.md`, `a43b300154784c5f2b91cd29b52374cbf274b062afeee6b8c6288b8cda3ee022`.
- Applied helper: `tests/fixtures/search_subject_capture.py`, `0223330d55d46f38df561fea7c4540f60d44b29c10ee51b3e753ac5d3126593d`, 65,507 characters.
- Applied controls: `tests/unit/test_search_existing_capture_seams.py`, `aa1faecff7da61a0c411a0d627a1b7336fa437c81dd003023675dd247b79143b`, 12,368 characters.

Independently reconstructed the entire helper as plain JavaScript strings from the baseline and the proposal's exact diff hunks, scoped to the two named existing-subject functions where context repeats. The reconstructed string equals the entire applied helper exactly. Independently extracted the complete proposed Python control block as text; it equals the entire applied unit file exactly. These are string comparisons, not Python parsing or execution.

Consequently the helper changes are exactly two standard-library imports (`inspect`, `CoroutineType`) and the two functions `prepare_existing_search_subject_capture` / `existing_search_subject_capture`: signatures, optional callback preflight, budget selection, callback invocation/result rejection and forwarding. The prefix outside those imports and the complete suffix beginning with `SearchCaptureTurn` are unchanged. Random-subject setup, actual closer, series/borrowed helpers, SQL/profile/source/clock/session statements and existing exception handlers are untouched. The recorded `search-seams-applied.diff` agrees with this independently reconstructed scope.

## Contract and failure behavior

Omitted/None budget still constructs legacy `_Budget()`. A supplied value is passed by exact identity, including a falsey value; the final proposal's `supplied_budget=[]` is present in the applied model and existing observed direct/wrapper assertions verify identity. No production authorization is made optional.

The optional callback is checked for callability and recognizable coroutine/async-generator function forms, including the callable type's `__call__`, before privacy/session construction. The selected route requires the default task factory. The legacy None route runs neither added callback nor task-factory preflight. Existing exact-type/bridge/label guards remain earlier.

The capture is registered synchronously before callback invocation and before its first setup await, keys lookup or original allocation. Callback exceptions and invalid returns are inside the unchanged sticky error handler: exact primary error on the exact retained capture, same database cleanup-error list, then propagation. Early invalid-callback rejection creates no capture; post-registration invalidity never pretends setup succeeded or removes custody.

The corrected result handling binds the value. Only an exact native `CoroutineType` positively in `CORO_CREATED` is synchronously closed before rejection; its body cannot run. No started/closed coroutine, arbitrary awaitable, task or future is awaited, scheduled, cancelled or closed. Unsupported returned values remain referenced through the retained error frame rather than being reported drained. This narrow unstarted Python-coroutine disposal is not native cleanup or session completion. The genuine closer and failure-retention paths are unchanged.

## Honest control boundary

The six definitions expand to ten cases (3 + 1 + 1 + 1 + 3 + 1). Construction inputs and reached constructors are explicit models; the original raises at modeled `__aenter__` before repository/key use. There is no actual engine, native factory, lease, authority, session or cleanup result in these controls. The model is intentionally insufficient for a successful production path and claims none.

Coverage includes legacy/default forwarding, exact supplied-budget identity, pre-await root ordering, observed wrapper forwarding, primary error identity/retention, default-task-factory prerequisite, invalid object return, noncallable/async callable early rejection and fresh-coroutine rejection. The last checks real `CORO_CLOSED`, zero coroutine body execution, no observed scheduling and sticky error; its warning-list check is not relied upon alone while a coroutine remains referenced. Import isolation was source-reviewed in `search-capture-native-plan-review.md`; models do not by themselves prove safe collection of future changed dependencies.

No accepted owner phase, aggregate, view, task-drainage gate, fixture finalizer or production source changes are in this slice. The process-only rejection boundary is not broadened. Slice 2 still requires one coherent aggregate/observer/gate/native-witness review before any capture-compatible accepted capability is exposed.

## Runtime provenance and limits

ROOT reports authentic test-first RED `4e0248`, exit 1 with nine unsupported-budget failures and one legacy pass, followed by GREEN `61d723`, exit 0 with 24 cases (ten new plus fourteen existing process controls), 0.18 seconds and one known warning. Those counts agree with source expectations. This reviewer did not execute or independently audit those terminal artifacts; the warning is not attributed or erased by this source review. ROOT's static checks and any formatting successor remain separately recorded evidence.

Only read-only shell/source reads, JavaScript string comparisons and this Markdown write were performed. No Python/import/test/static/native execution, Git write, source edit or cleanup was performed. No installed/home, Gate B, full-operation or full Phase 1 completion claim follows.

## Final formatting successor and execution-artifact audit

**Final successor and bounded execution evidence: ACCEPT.** This section supersedes the earlier pending-static/ROOT-report-only qualifications above for the explicitly read artifacts; it does not enlarge the acceptance boundary.

Final helper `e7c013a69460c23d07b1c2130c50ab1a07a93ce02f683fef2945c3509d3cc4a3` is 65,638 characters. Independently reconstructed it exactly from the previously reviewed applied helper by replacing only the `observer_forms` line with its multiline layout, explanatory comment and narrow `# noqa: B004`. The actual callable check remains earlier; the suppressed diagnostic misidentifies subsequent async-`__call__` metadata inspection as a callability test. No predicate or callable execution changed.

Final unit module `0d0ecbbb03c0efd3e3d0df2b5de2d8c9a7aed3f1b68bda38a4aa3de44ee0f52c` is 12,386 characters. Independent whole-file reconstruction exactly matches the prior reviewed module plus three `[capture]` equality operand reversals, one `observed` equality operand reversal, multiline `pytest.raises` formatting and the joined warning predicate line. The registry and compared values are ordinary model lists containing the same exact captures; these style changes preserve the assertions. No case or construction boundary changed.

Read `search-seams-statics.json` completely. Initial Ruff `e80eec` / format `2f8522` failures remain recorded, including B004, four SIM300 findings and line layout. Final Ruff `6ddc09`, format `928ac9` and AST preservation `74391d` each have actual exit 0; the AST output reports 24 neighboring declarations unchanged and whole-original AST restoration after additive normalization. The independent string reconstruction above is separate supporting source evidence, not an agent-executed AST/static check.

Read the actual RED, GREEN, final launch and final terminal JSON. RED `4e0248` has exit 1, nine failures whose originating exception is unsupported `budget` (some additionally fail the intended error regex), and one passing legacy case. It is authentic missing-seam RED, not collection failure, nine distinct product failures or native evidence. GREEN `61d723` has exit 0 / 24 passed. The final launch `df1eae` / session 27011 is not itself terminal proof; the saved final terminal **`04efed`, exit 0, 24 passed in 0.32 seconds** is. The two unique literal module selectors are exactly the new seam control module and existing process custody control module: **ten new + fourteen existing = 24 non-native cases**, with no native/integration selection. Repeated GREEN/final runs do not increase the distinct count.

The one final warning is explicitly a `LangChainPendingDeprecationWarning` from `langgraph/checkpoint/base/__init__.py` concerning `allowed_objects`, also present in RED/GREEN. The terminal record has no unawaited-coroutine warning; this does not replace the specific fresh-coroutine state assertions or claim unrelated warnings fixed.

Compared final pin JSON against `metadata-positive-final-pins.json`: 39 prior entries, 40 final entries, no removals, exactly one changed prior entry (`tests/fixtures/search_subject_capture.py`) and one added entry (the new unit module). All 38 other prior entries are identical, including production, shared accepted owner support/custody and existing process controls. Independently ran read-only SHA-256 hashing of all 40 listed current files; all match the final manifest. Pin equality preserves prior source evidence, not a claim that those prior tests were rerun in this 24-case batch.

The root execution plan restricts this work to Slice 1 and retains full-search/Gate B/home/full Phase 1 as incomplete. The checked artifacts contain no native-capture capability, new owner/lifecycle, successful receipt, installed/home trial or broad test-suite acceptance claim. Only source/artifact reading, JavaScript text comparison, read-only hashing and this Markdown amendment were performed by the reviewer.
