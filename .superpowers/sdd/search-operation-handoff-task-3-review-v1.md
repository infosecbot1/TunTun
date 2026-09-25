# Task 3 review — v1

## Spec Compliance

- **Issues found, pending the already assigned correction.** The v1 test constructor extends `tracked_join_timeout` to 5.0 at `tests/integration/search/test_search_operation_budget_drain.py:126`, contrary to the brief's unchanged-deadline constraint. The supplied fixture-map skeleton also contains that override; this is a plan-mandated conflict, not an unexplained implementation deviation. Remove the override and validate against the existing default 1.0. Root has already assigned this exact correction; this review does not claim the amended code is reviewed.
- All other Task 3 behavior visible in the snapshot matches the brief: real policy/SQL construction and admitted shared tracker (`:111`), exact worker transaction gate (`:184`), forwarding cancellation boundaries (`:284`, `:351`), exact durable settlement and idempotency checks (`:218`), and gate release followed by application cleanup (`:269`).
- **Cannot verify from this diff:** Task 1's direct drain/state-machine coverage; Task 2's constructor/engine behavior; all417path preservation; the complete all366 baseline inventory; and actual execution/hashes of the historical replay. These require the controller's respective packets and run evidence. Root reports a 647-case combined v1 pass containing all366 baseline IDs and the Task 3 covering suites; that is reported evidence, not an independent execution by this reviewer.

## Strengths

- `tests/integration/search/test_search_operation_budget_drain.py:111`: registers the revocation signal before the first UoW, uses the real BudgetGuard/SearchBudgetService/WebModePolicy/persistence/lifecycle stack, and derives admission from the actual SessionManager. Consent and compliance witnesses use the same route clock.
- `tests/integration/search/test_search_operation_budget_drain.py:184`: targets the recorded request/attempt with category `web_search`, excluding completed-audio commits. The independent threading gate holds the actual synchronous commit, and its `finally` separately records worker termination. `_ObservedBudget.reserve` records guard/UoW exit at `:74`; reconciliation records both markers before delegating at `:81`.
- `tests/integration/search/test_search_operation_budget_drain.py:284`: uses the actual linear builder/wrapper and persistent audio claims. Cancellation comes through SessionManager, and the join observer forwards the real coordinator method. No extra manual cancellation makes this composed witness pass.
- `tests/integration/search/test_search_operation_budget_drain.py:351`: independently exercises a direct, unregistered facade caller. The pre-reserve gate permits a real legacy empty scan; the later worker gate independently exposes live SQL commit. Existing caller cancellation occurs only after that worker enters, with zero tracked attempts asserted. This complements the wrapper control rather than treating wrapper ownership as proof of the new lease.
- `tests/integration/search/test_search_operation_budget_drain.py:218`: asserts released/finished state, canonical household/turn/request/attempt binding, zero provider calls and ledger entries, no routes, idle manager/coordinator and no tracked attempts. Repeating actual guard reconciliation must return empty and preserve durable state. The only reconciliation owner in the successful cancellation path is the existing coordinator.
- `.superpowers/sdd/search-operation-handoff-task-3-report.md:118`: honestly identifies the historical wrapper pass and direct-facade failure. The separate replay at `:126` waits for a completed empty guard scan, then demonstrates a terminal worker/UoW with a durable reserved orphan and no route. The report correctly limits this to coordinator ordering; it makes no outbox-completion or global privacy claim.

## Issues

### Critical

- None found in the supplied Task 3 snapshot.

### Important

- **Known pending correction — plan-mandated deadline conflict:** `tests/integration/search/test_search_operation_budget_drain.py:126` overrides the coordinator join timeout to 5.0. This validates the witness with a larger cancellation budget than the unchanged production default, weakening the required composition claim. Remove the keyword and provide the amended diff plus covering results. Do not remove independent test wait/commit-gate bounds; those are test failure containment, not coordinator policy.

### Minor

- `.superpowers/sdd/search-operation-handoff-task-3-report.md:56`, `:59`, `:69`: reported passing runs contain one existing LangChain `allowed_objects` pending-deprecation warning. This is disclosed baseline noise, not evidence of a Task 3 regression; output is nevertheless not pristine. Keep its provenance explicit in the final run report and address it in the owning dependency configuration if required, without introducing blanket warning suppression here.

## Focused checks and evidence limits

- Reviewed the complete v1 incremental diff once, with base=HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09`; no commits are represented. Source line citations above refer to that 393-line snapshot, not the concurrently amended working file.
- Read the brief, implementer report, selected design, fixture map, root notes, and state-contract input including its superseding terminal-close addendum. The explicit unchanged-deadline global constraint takes precedence over the fixture-map constructor skeleton.
- **Named external-code risk: cancelling a test cancellation waiter could detach the actual manager/coordinator cleanup owner.** Focused inspection of `apps/core/src/tuntun_core/services/sessions/manager.py:278` confirms a shielded, retained cancellation operation and reuse on another cancel; `:307` finalizes the manager after coordinator cancellation. `apps/core/src/tuntun_core/services/sessions/turn_coordinator.py:485` retains/shields its barrier and refuses implicit recovery from safety block. The test releases both independent gates, gathers its own callers, directly awaits facade close, and rejoins manager cancellation while active at `tests/integration/search/test_search_operation_budget_drain.py:269`. This supports cleanup for these gated scenarios; it is not a general fault-injection proof for every possible cleanup failure.
- **Named external-code risk: fixture disposal racing a live UoW worker.** Focused inspection of `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:645` and `:653` confirms factory shutdown acquires the transaction lock, joins its executor, and shields/observes the shutdown owner through cancellation. The test's independent gate release and owner joins precede fixture teardown. No worker-drain conclusion is inferred from route close alone.
- Checked `tests/integration/budget/test_turn_cancellation_drain.py:80` solely to confirm that reused event waits are bounded; they use a five-second test timeout.
- No tests were rerun: the reported covering runs answer the inspected behavior, and no unresolved focused doubt justified an additional execution. No Git commands, installs, network, providers, listeners, hardware, credentials, or database operations were performed during review. All reviewer command processes terminated. Only this review file was written.

## Assessment

**Spec verdict: needs the known timeout correction. Quality verdict: needs that same correction; no additional blocking defect found.**

The witnesses are causally connected to the actual SQL worker and coordinator reconciliation, and the legacy controls distinguish existing wrapper protection from missing pre-reserve coverage. Final Task 3 approval remains pending the exact amended packet and covering evidence at the unchanged coordinator deadline; v1 success alone cannot approve that amendment.
