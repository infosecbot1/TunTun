# Restart fallback review repair

Independent review of restart-task-factory-review.diff found an Important issue:
recovery.py's primary catch-all constructor handler swallows a factory-raised
CancelledError and executes the operation through fallback. This contradicts the
existing global requirement to preserve cancellation precedence. The controller's
implementation-plan example was corrected to match that governing requirement;
no new product behavior or authority is being requested.

Requirements:

1. Add a focused synthetic regression in
   tests/integration/faults/test_disk_and_key_failures.py before the production fix.
   Configure a task factory that raises one specific CancelledError instance. Verify
   that public restart reconciliation preserves that cancellation as primary, no
   recovery operation executes, and no unawaited-coroutine warning is emitted.
   Always restore the original factory in finally. Keep real asyncio control flow;
   do not weaken existing tests.
2. Record expected RED before editing recovery.py. Close the rejected wrapper on
   every constructor failure; re-raise non-Exception BaseException control flow
   before creating fallback. Ordinary Exception construction failures still use
   a fresh wrapper/direct Task as before. Preserve the fallback's own close-and-raise
   cleanup and all bounded-runner timeout/cancel/observation behavior.
3. Run focused new regression, the original four cleanup_uses_task_fallback cases,
   both full budget/fault files, Ruff check/format, strict mypy and diff checks.
   Root will rerun the adjacent lifecycle selection after your frozen repair.
4. Append complete RED/GREEN commands/results and self-review to
   restart-task-factory-report.md. Return concise completion and source-freeze status.

Only recovery.py and the named fault test may change. Preserve all other dirty work;
no stage/commit, real systems, secrets, hardware, providers, installs or deployment.
Do not classify the task as accepted until independent re-review is clean.
