# Budget original-owner shell — parallel test preparation

Prepare a separate source-only test module for the actual budget transaction
shell. The implementer explicitly confirms these cases are unclaimed and helper
interfaces stable. This is independent of its codec/retirement/caller migrations.
No source implementation, runtime or positive transaction proof is delegated.

Work only in the existing live-cloud-production-composition worktree. Read the
full budget writer brief6670e85c (sections1/3/4 and its release), root amendment
aa17f70b and draft root handoffaa314b1a. Inspect current real BudgetGuard owned
write/read methods and relevant actual async_unit_of_work outcome/exit methods,
plus existing genuine bridge transaction fault tests as needed for exact seams.
The writer may change its owned source in parallel: target the named interfaces
and actual behaviors, not incidental line numbers or private implementation locals.

Own ONLY NEW `tests/integration/search/test_search_status_budget_shell.py` and
artifacts with prefix `.superpowers/sdd/search-status-budget-shell-tests-preparation-`
(except this root brief). All other sources/tests are read-only. Apply_patch for
every edit. No children. No Python/pytest/import/collection/statics/Node/SQL
runtime, dependencies/install, external/installed/credential/robot activity,
Git writes, cleanup, process discovery or kill. Sole runtime belongs to
/root/search_status_budget_writer_execution. Mark all cases UNEXECUTED; no
claim of behavioral RED/GREEN.

Reuse real budget draft fixtures/helpers by explicit imports or the writer's
later stable re-exports: `_owner`, `_ready`, `_prepare`, `_reserve`, `_rolled_back`,
`_cursor`, `_assert_bound`, `_snapshot`, `_source_inserts`, `_fail_after_source`,
`_Database`, plus database/clock/catalog/evidence fixtures. Actual fixture body
must start in the TEST TASK, not a different async fixture task. Do not copy the
financial setup or fabricate positive source/candidates/outcomes. Writer may
factor helpers but will preserve re-exports; report needed import wiring honestly.

Required focused cases, genuine originals and deterministic barriers/faults:

1. Failure/cancellation during source callback and after source callback result
   becomes unavailable: actual original transaction rolls back or retains its
   genuine known outcome; no source/status/cursor leak or duplicate insertion.
2. Cancellation/lost delivery after actual commit, including commit-call delivery
   failure: commit plus complete exit still acknowledge exactly once and advance
   cursor; cancellation/primary failure still propagates; same-owner committed
   continuation is read-only and returns canonical existing source. No retry write.
3. Primary callback/commit failure combined with exit or ack failure: preserve the
   primary exception (including CancelledError), only safe secondary notes; no
   fabricated resolved outcome. Restore fault seam for subsequent genuine recovery.
4. Entry/bind failures before worker claim: no insertion; unclaimed is NOT rollback
   permission; secondary ack cannot replace the original error. A genuinely entered
   original is still exited. Use actual outcomes, not fake accessors.
5. Unknown and exit-incomplete actual originals remain fenced. When supported by
   the original UoW semantics, only the original task may call that same object's
   aclose before surrendering authority; no new-UoW or cleanup-task recovery.
   A later successful close does not invent affirmative rollback for unknown.
6. Close-before-claim forbids source insertion. Claim-before-close permits only the
   actual already-claimed original to settle; no later body write or retry. Genuine
   handoff cleanup must be signaled/drained in finally; no fabricated cleanup success.
7. Cancellation/failure during committed read and its exit never delivers a result,
   does not mutate/claim the source or replace original write authority, and preserves
   primary cancellation if read exit also fails. Exact post-read eligibility remains.

Use existing deterministic actual SQL/worker hooks and class method observers
that call the real underlying implementation; negative fault injection can raise
but cannot fabricate positive outcome tokens, commit success, finance signatures,
permit owners, or candidates. Do not use arbitrary sleeps, new timeout policy,
driver process kill or unbounded task waits. Every test-created task/barrier/fault
has finally recovery/drain even when assertions fail. If a case needs missing
interface authority or would conflict with actual UoW semantics, report a precise
gap instead of inventing a test-only production seam.

Write report `.superpowers/sdd/search-status-budget-shell-tests-preparation-report.md`
with exact new file hash, source-counted case count, helper assumptions, per-case
proof intent and unresolved required cases. Save a full-context new-file patch.
Return under15 lines; release file ownership to root for review/handoff. The writer
will stage any prerequisites, obtain real RED/GREEN and run full gates; you do not.
