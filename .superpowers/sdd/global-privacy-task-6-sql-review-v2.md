# Task 6 SQL partition review v2

## Spec compliance

- **Spec compliant for the authorized SQL partition.** All three Important findings in v1 are resolved. This verdict covers the six SQL witnesses and their cleanup; it does not grant root connected, historical timing, full-global or Phase 1 acceptance.
- Verified packet SHA-256 `c024e5dfa0cab1f10a29bd0bfd033f76d4ce4d5f8138eb038ca87b97d7cd75d0`, source SHA-256 `971600b79ca93b84ebe9303d1d8bca6acd7687fb1bd3e056e267c328068fc513`, and report SHA-256 `ba440af1bb97cdc3622a9fc1a66bd280143589f2448992409c6d566147abdfbd` against root's dispatch. Base/HEAD remains root-supplied `f779ee813929fdcf142d4adc681d2704c83f3a09`; no Git command was run.
- The 886-line local module is within root's explicit revised authorization. No shared support or production ownership expansion is present in the supplied packet.

## Strengths and closure evidence

- **I1 closed — producer drain is distinguished from SQL lock blocking.** `tests/integration/privacy/test_global_reconciliation_sql_lifetime.py:548` delegates the real boundary proof and signals completion only after it returns. `:560` records the budget task's UoW entry attempt before forwarding to actual writer acquisition. While the real reserve commit is held, `:608` identifies the exact AttemptRunner task in the native tracker's entries and asserts neither proof completion nor SQL-entry attempt has occurred. After release, the test requires producer cancellation, observes both Events, and checks proof-before-entry ordering at `:618`. An omitted producer that lets proof return and merely waits on the SQL lock now fails the negative assertions.
- **I2 closed — a late successful receipt fails.** `tests/integration/privacy/test_global_reconciliation_sql_lifetime.py:787` directly awaits the retained budget effect under `pytest.raises(asyncio.CancelledError)`. A normal return or a different exception fails the body. The old-scope, live `_owned_tasks` membership, retry-cache, zero-counter and historical row-transition assertions remain in the witness beginning at `:714`.
- **I3 closed — setup and cleanup failures remain visible.** `tests/integration/privacy/test_global_reconciliation_sql_lifetime.py:229` deduplicates unexpected failures, performs a final exact gather after the bounded join at `:255`, independently catches native-close failure at `:263`, and attaches cleanup failures to the active exception or raises them at `:271`. All six tests place fixture/native/proof setup inside their outer `try`; their `finally` blocks at `:345`, `:426`, `:495`, `:627`, `:793`, and `:882` release gates before joins, continue through task groups/native close, perform final joins, and finish error reporting. Producer-retirement, session-cleanup and terminalizer errors are no longer silently discarded. The late-worker body's exact cancellation assertion remains stricter than its failure-path cleanup allowances.
- `tests/integration/privacy/test_global_reconciliation_sql_lifetime.py:289`, `:357`, `:443`: the fresh-before-lock, fresh-writer-waits and between-pages cases preserve the real SQL tags, exact native Guard/factory/tracker composition and original authority transitions reviewed in v1. The cleanup rewrite does not replace their interleavings or durable-state assertions.
- `tests/integration/privacy/test_global_reconciliation_sql_lifetime.py:825`, `:872`: the three concurrent terminalizers still have exact retained handles and assert one terminalizer accounts for the row, one reservation-specific ledger row, and zero remaining open rows with the unfiltered final SELECT.

## Issues

- **Critical:** none identified.
- **Important:** none remaining in this bounded partition.
- **Minor / carried baseline noise:** `.superpowers/sdd/global-privacy-task-6-sql-report.md:224` still reports the inherited LangGraph/LangChain pending-deprecation warning. It is explicitly identified, not new test output attributed to this change; no dependency or warning-suppression change is requested here.

## Limits and root items

- **Cannot verify from this packet:** the full connected/regression gates, actual ProductionContainer qualification, runtime Qwen/search/PTT witnesses, durable audit/job replay, and explanation or bounding of the historical search cancellation timing failure. Root retains those acceptance decisions. The synthetic global audit in this SQL partition still proves only isolated worker bookkeeping.
- The actual graph, tracker, AttemptRunner, SQL cancellation/lock behavior, scope/native checks and worker ownership contracts were inspected in the focused v1 review. V2 changes only this new test module; no additional external-source search was required to assess these closures. Native-in-SQL ordering remains accepted-component/source evidence rather than a claim that the pre-lock test isolates every individual native check.
- `.superpowers/sdd/global-privacy-task-6-sql-report.md:190` and `:221` report focused correction passes, six whole-module passes, eight covering passes and successful Ruff check/format-check. These are implementer evidence; no reported suite was rerun by this reviewer. Root's fresh covering run and full connected run are separately owned and are not certified by this review.

## Assessment and review checks

- **Task quality: Approved.** The fixes make the required negative outcomes observable without replacing the real producer, proof, SQL or worker paths. Local cleanup growth is justified by independent joins and error preservation, with one shared local helper instead of repeated exception-handling implementations.
- Reviewed the appended correction report and complete v2 changed-file packet. The initial combined output truncated a middle span; read only that missing packet span to complete the review. Subsequent packet access extracted line-number metadata only; the changed source file was not separately reread.
- Hash checks and all reviewer tool calls completed with terminal results. No reviewer task/process/session handle remains live. No suites, Git writes, network, installs, live systems, process discovery/control, production/test edits or shared-artifact edits were performed. Root-owned process handle `8887` was not polled or modified by this reviewer, and its status is not asserted here.
- The sole write is this frozen `.superpowers/sdd/global-privacy-task-6-sql-review-v2.md` report.
