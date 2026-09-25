# Actual repository mutation — independent scoped review

2026-09-23. SOURCE-ONLY spec-compliance and code-quality review of actual start
and initial active CAS. Do not infer production/full-state/Phase1 readiness.
Dispatch only after author supplies the frozen report/delta/manifest below.

## Exact inputs

- Requirements: `search-status-repository-mutation-implementation-brief.md`,
  SHA0f572dd5e96b9735b424ff9705a5b496d0d0727faf347abd4f13664597ba991b.
- Author report: `search-status-repository-mutation-implementation-report.md`.
- Exact dirty-before delta:
  `search-status-repository-mutation-implementation-final-scoped.patch`.
- Freeze: `search-status-repository-mutation-implementation-frozen.sha256`.
- Existing approved contracts named by the requirements, particularly blueprint
  sections4/6/10 and real bridge execution contract, govern the checked subset.

All paths above are under `.superpowers/sdd/` of worktree
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
HEAD f779ee813929fdcf142d4adc681d2704c83f3a09 is unchanged, index empty2887f1.
This is a dirty-before/final patch, NOT HEAD or HEAD~1 delta. Existing changes
belong to the user. The prepared 46-case draft predates this implementation;
review its full final source/fixture as well as the implementation delta.

## Binding requirements copied from the implementation brief

> Actual handoff supplies one immutable permit, binds the real outer UoW, and acknowledges only its commit/exit. Repository validates its mandatory worker facet, immutable inputs, coverage and exact current/watermark predicates before writes, then captures its verified candidate before callback return.

> Require constructor keyword `status: _WorkerFacet` alongside existing budget_evidence/clock. Same bridge facet as actual handoff; no optional/status=None/disabled/no-op fallback.

> Fresh start claims once before first INSERT. Match exact permit identity and all immutable UUID/time inputs; reject invalid nil/type/tz values. Require complete coverage, authenticate any existing predecessor and replacement gate, preserve watermark and exact pointer. Reject operation UUID conflicts across both current and retained new index before first insert; no INSERT OR IGNORE.

> Transition claims exactly once, checks immutable key/revision/event/input against the actual permit, complete coverage/current-pointer agreement and no cleanup freeze. Reopen exact source state through accepted helpers.

> Record exact _Candidate only after all SQL predicates succeed; no test/caller candidate injection.

> Known-committed start token may NOT be rebound/claimed. Same-token affirmative rollback retry is required now.

Review scope includes genuine fresh start, decision_entered and same-phase
starting/deciding refresh, fail-closed unimplemented events, ownership/CAS/clock,
coverage/source corruption and all rowcount/rollback behavior. Required future
financial/terminal/removal/recovery/replay/workflow groups are not implemented
in this task; evaluate whether the chosen boundaries leave a defect or violate
the controlling contract, and report any concern on its merits.

## Review procedure and authority

Follow SDD task-reviewer template: spec verdict plus quality verdict, concrete
file:line evidence, Critical/Important/Minor findings and named cannot-verify
items. Treat report claims as unverified until checked against the exact source.
Read full delta, final new mutation tests and the source around any cut-off hunk.
Inspect unchanged dependencies only for a named concrete risk. The real bridge,
original async/sync UoW, accepted read foundation and event table are relevant
dependencies; do not repeat unrelated broad source audits.

Current bridge acceptance is mechanics-only (d1e39289). Full facade remains
39 constructor failures/4 passes until required actual status composition.
GateB/installed/home/release holds persist. Scoped verdict cannot waive them.
Author executes tests; review has NO Python/SQL/Node/import/collection, no Git
writes, no source/test edits, installs/network/browser/robot/installed access,
new worktree, cleanup or process discovery. One exception: write ONLY your
review report via apply_patch at
`.superpowers/sdd/search-status-repository-mutation-independent-review.md`.
No children. Do not request broad runtime to confirm reported results; recommend
a precise missing test if a concrete doubt requires it. Root owns acceptance.

Check frozen manifest before and after review; report mismatches immediately.
Freeze can update for a concrete correction only with explicit author/controller
coordination. Author may still run full gates; mark pending evidence as pending,
not passing. Inherited warnings must be identified and assessed with their
actual provenance, not suppressed or mistaken for clean whole-project output.

Return short spec/quality verdict, finding counts, report path/SHA and any
blocking question. Report full proof/cross-task limitations in the file.
