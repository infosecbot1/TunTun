# Task 2 independent review — closed operation SQL drain

## Verdicts

- **Spec compliance: Needs fixes.** The intended real SQL cancellation/drain witness is present and its normal path meets the behavioral requirements, but the required all-failure cleanup is not unconditional.
- **Code quality: Needs fixes.** One test-only cleanup-control-flow defect can leave session-owned state or an internally spawned cancellation task live when a timeout is the failure being diagnosed.

## Findings

### [P2] Session cleanup is skipped or detached on timeout

`tests/integration/budget/test_closed_operation_sql_drain.py:201-207`

The `finally` block awaits the runner/proof gather inside `asyncio.timeout(10.0)` before it reaches the session cleanup. If that gather times out, the timeout exception exits the `finally` block and lines 204-207 never run, leaving the opened session unreconciled. There is a second terminal-handle gap at lines 205-207: `SessionManager.cancel` shields its internally spawned cancellation operation, so if this outer timeout fires, the manager operation may continue after the test task has stopped awaiting it. This conflicts with the brief's requirement to perform existing session cleanup in `finally` and join every started task on all failure paths. Make the cleanup phases independent (for example, put session cleanup in a nested `finally` that runs even if the explicit task join fails), and ensure a timed-out manager cancellation is subsequently rejoined/observed terminal while preserving the original test failure.

## Confirmed behavior

- The supplied diff adds exactly one test file and no production change.
- The test constructs the real `BudgetGuard`, `TurnCoordinator`, `SessionManager`, `AttemptRunner`, native `PrivacyAuthorityStore`, shared exact `PrivacyOperationTracker`, migrated temporary SQLCipher fixture, and real `UnitOfWork.commit` forwarding gate.
- `AttemptRunner.run` is covered by its lexical operation lease across `_prepare_attempt` and the reserve commit. `AsyncUnitOfWork._terminal_call` defers cancellation until the shielded executor operation is terminal, so the held commit is a real worker-boundary witness.
- The runner task is created directly and is not registered through `SessionManager.track_task` or `TurnCoordinator.track_task`. Before the gate release, the test also proves the reservation has not yet reached coordinator attempt tracking.
- The proof-wait entry event is set immediately before awaiting `drain.wait`; because there is no intervening suspension, observing that event and then finding the proof task pending is a causal pending proof rather than a sleep-based race.
- The coordinator constructor receives no timeout overrides. Unchanged source confirms the production defaults remain `0.250`, `1.0`, and `2.0` seconds.
- After gate release, the test observes the orphan by the real request ID, checks `reserved/not_claimed`, the canonical turn binding, zero provider calls and zero ledger rows, then uses `sessions.cancel(..., "privacy")` to obtain `released/finished`, checks repeated direct reconciliation is `()`, and revalidates the same proof after retirement.
- The route database fixture is a per-test private migrated SQLCipher database under `tmp_path`; no installed database is used.
- Repository HEAD is still `f779ee813929fdcf142d4adc681d2704c83f3a09`.
- The current test, Task 1 source, and covering XML hashes match the report. The XML records all three required covering tests passing. Per the review brief, I did not rerun the reported suites because source comparison exposed no functional doubt that required a focused execution.

## Cross-task / cannot-verify items

- Exhaustive correctness of Task 1's closed-observation API remains owned by the Task 1 review. This review inspected the relevant current implementation only to confirm that Task 2 exercises a real registry obligation and proof, and the recorded Task 1 source hash matches the handoff.
- The worktree contains the declared large pre-existing dirty baseline. From the frozen Task 2 diff I can verify that Task 2's code delta is only the new integration test, but I cannot independently attribute every other dirty path to its originating task from this artifact alone.

## Review process

The supplied review diff was read once. Unchanged source was inspected only for the named risks of lexical lease coverage, cancellation deferral at the native UoW worker boundary, coordinator default deadlines, session cancellation ownership, and private migrated fixture use. No source, test, Git state, dependency, installed database, credential, provider, network, or live-I/O action was performed. No subagents were used.
