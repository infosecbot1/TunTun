# Task 2 independent review fixes

Read prepared-expiry-brief.md and prepared-expiry-lifecycle-report.md first. Worktree
is dirty, HEAD f779ee8; no commits/staging. Task1 agent owns repo/service and their tests.
You own bootstrap/container.py, tests/unit/auth/test_prepared_expiry_lifecycle.py,
tests/integration/identity/test_production_container_wiring.py. Expand only if required
for a concrete lifecycle seam and notify root before doing so.

Independent review findings (all must be resolved):

1. P1: ProductionContainer.start unconditionally releases the lease when identity
   start raises, including already_started. Duplicate/concurrent start can release
   another invocation's active lease. Rejected starts must not mutate running ownership.
2. P2: startup CancelledError is replaced if awaited cleanup/close raises. _await_cleanup
   also loses a recorded caller cancellation if cleanup later raises. Keep cancellation
   primary after owned cleanup; attach content-free evidence of cleanup failure.
3. Relevant shutdown ordering: ProductionContainer stops foundation before identity;
   foundation shutdown releases process lease while new expiry worker remains active.
   Ensure expiry work is stopped/awaited before lease release. Preserve storage for
   foundation safety shutdown and do not close shared factory early. Preserve existing
   identity/task readiness and reverse shutdown contracts where compatible. Any needed
   staged stop seam must be real composition, not a conditional missing fake capability.

Use TDD: tests reproducing duplicate + concurrent production start ownership, cleanup
failure during initial/repeated cancellation and shutdown, and actual production
expiry stop-before-lease ordering. Existing9 supervisor tests and production wiring
failure case must continue passing. Re-run covering files, Ruff/format and strict
container mypy; append commands/results and RED/GREEN to lifecycle report. No hardware,
network, Keychain, provider, real DB/secrets. Temporary SQLCipher and synthetic test
adapters only. Existing upstream LangGraph warning is documented; don't chase it.

If the cleanest repair requires a material design change beyond this lifecycle seam,
report NEEDS_CONTEXT rather than silently restructuring unrelated shutdown paths.
