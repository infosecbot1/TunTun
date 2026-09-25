# Task 1 independent review v1

## Spec Compliance

- **Implementation verdict: Approved.** No task-local functional requirement violation found in the incremental diff. Required dependency validation and admission-before-await are present in `apps/core/src/tuntun_core/services/search/workflow.py:753` and `apps/core/src/tuntun_core/services/search/operation_handoff.py:114`; identity-only plan consumption, active admission, and the terminal duplicate latch are implemented at `operation_handoff.py:125`, `:149`, and `:169`.
- **Evidence verdict: Incomplete against the literal brief.** The per-edge genuine RED/GREEN requirement in `.superpowers/sdd/search-operation-handoff-task-1-brief.md:136` is not fully met: `.superpowers/sdd/search-operation-handoff-task-1-report.md:93` explicitly identifies edge tests added after their implementation already passed. Root must disposition this historical evidence exception; this review does not invent RED runs or treat their absence as a demonstrated runtime defect.
- **Cross-task verification remains open.** Production injection/current-manager admission (`docs/superpowers/specs/2026-09-21-search-operation-handoff-design.md:180`), real transaction/coordinator cancellation ordering (`:202`), both actual engines and inspectable success citations (`:205`), and combined baseline/security/contracts/statics plus 417-path preservation (`:210`) cannot be established by this four-file increment. Root must resolve these in connected acceptance. Full Phase1 and live readiness remain explicitly open (`:16`).

## Strengths

- `workflow.py:810` and `:928` make the actual facade the lease producer. Checks surround authority, policy, authorization and orchestration awaits; `operation_handoff.py:141` suspends and publishes the identical plan synchronously, while `:169` finishes successful ownership before return.
- `operation_handoff.py:180` requests shared cleanup, suspends the body and resolves producer quiescence before waiting. `:224` publishes a gated owner; `:264` rejects owner/fallback self-join, observes base-Future terminal state, preserves waiter cancellation and settles the single fallback. `:306` joins the producer before lease adoption and final route/citation attempts, including newly added bounded citation scopes.
- `operation_handoff.py:192` keeps terminal direct cleanup invocation-local across replacement; `:208` attempts both lifecycle effects with safe base exception notes. No synthetic enclosing-caller child, public ownership fields, second reconciler, or private terminal metadata task was introduced in this diff.
- Behavioral witnesses use real tracking and actual facade calls: independent prepare/policy/authorize drain gates (`tests/integration/search/test_search_operation_handoff.py:83`), real TwoPassSearchOrchestrator and late citation dismissal (`:705`), exact plan handoff/replay (`:151`), concurrent consumption (`:580`), producer failure before caller termination (`:608`), wider-scope coalescing (`:670`), and real admitted replacement while old direct close is held (`:437`). Existing composition assertions remain intact and the pending plan is explicitly closed (`tests/integration/search/test_controlled_search_workflow_composition.py:417`).

## Issues

### Critical / Important

- None found in task-local runtime behavior or code quality.

### Minor

- **Required process evidence gap:** `.superpowers/sdd/search-operation-handoff-task-1-report.md:93` documents no separate initial RED for scalar/internal/repeated cancellation, owner/fallback self-join, and hostile `add_note` guards. Their direct witnesses exist at `tests/integration/search/test_search_operation_handoff.py:270`, `:338`, and `:378`, and the reviewed implementation supports their claimed behavior. This is an explicit brief exception requiring root disposition, not a request to manufacture historical evidence through artificial mutation controls.
- **Non-pristine reported validation output:** `.superpowers/sdd/search-operation-handoff-task-1-report.md:114` reports the existing LangChain pending-deprecation warning; `:129` reports unused mypy configuration sections. Neither originates in the reviewed increment, but neither should be described as warning-free validation. Root should retain these exact qualifications in combined acceptance.

## Assessment and evidence limits

- **Quality verdict: Approved.** The private helper has one lifecycle responsibility, bounded record/scope storage, explicit producer versus cleanup ownership, and focused behavioral witnesses. No corrective source change is requested by this review.
- Reviewed the supplied incremental package against the brief and full selected design. Base and HEAD are the supplied `f779ee813929fdcf142d4adc681d2704c83f3a09`; no Git command or Git mutation was performed. Initial batched tool output truncated the diff/spec, so unread content was subsequently obtained in bounded chunks. Source/test line lookups were used only to anchor report references.
- **Named outside-diff risk checked:** cleanup after sealing or sticky coverage failure must adopt the suspended body without new-work admission. Inspected `apps/core/src/tuntun_core/services/privacy/operation_lifetime.py:77`, `:83`, `:89`, `:338`, and `:385`, plus adjacent entry/state methods: suspend requires the producer owner; resume binds an existing body without active-admission recheck; finish checks ownership; coverage failure remains sticky. This supports the helper's cleanup ordering. Also inspected `apps/core/src/tuntun_core/services/sessions/manager.py:29` for the exact admission value contract used by `_admitted` and answer equality; it validates UUID fields and supplies a session ID. No broader codebase crawl was performed.
- **Checks performed:** read-only SHA256 calculation matched all four values in `.superpowers/sdd/search-operation-handoff-task-1-v1-hashes.json`. No existing covering tests were rerun and no new diagnostic test was needed. The reported 180-pass covering run and static results are implementer evidence, not independently reproduced results; root is running combined gates.
- Only this review artifact was written. No source/test edits, installs, network, listeners, hardware, provider, credentials, installed database, index or branch operations were performed.
