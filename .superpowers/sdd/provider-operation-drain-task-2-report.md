# Provider operation drain Task2 — session and genuine SQL boundary

Root34975 TERMINALexit1 was fixture setup error (RecordingTurnAttempts needs
budget), not behavioral RED. Removed unnecessary synthetic attempt tracker and
used real coordinator as runner's turn_attempts instead. No source changes then.

Root83291 TERMINALexit1, chunk244ad5: expected behavioral RED,1failed1inherited
LangChainwarning5.07s. Command `.venv/bin/pytest tests/integration/budget/test_provider_operation_drain.py -q --tb=short --junitxml=.superpowers/sdd/provider-operation-drain-sql-red-v2.xml`.
Actual manager/coordinator canceled while actual AttemptRunner was Event-gated
before first reserve; no task or reservation registered. Original genuine UoW
commit was then gated in its executor thread, runner cancelled during commit,
gate released and real runner/UoW joined. Actual database query showed reservation
still reserved/not_claimed and scan observed producer nonterminal: expected
([True],released/finished), got([False],reserved/not_claimed). No provider invocation.
All gates released/tasks joined in finally. This proves lost first-reserve outcome
can outlive old scan; it is not a RecordingBudget inference.

## Implementation and verification

Coordinator now admits the exact household/native pair, seals before CANCELLING,
checks original requester before manager task indirection, joins lexical bodies
after registered work and rechecks before the genuine budget scan. Timeout/fault
retains SAFETY_BLOCKED and never scans; owner recovery reuses the sealed drain.
Release retires the binding before publishing IDLE. Manager supplies household
for fresh/deferred admission and checks self-join before existing operation waits.

Root49175:10 session checks passed; root89688:134 covering checks passed before
the extra waiter/deferred cases. Root80196 terminal exit2 was collection error:
two new files had identical basenames in non-package test directories. Renamed
new SQL module to test_provider_operation_budget_drain.py, no production workaround.
Original RED commands above intentionally retain their historical pathname.

Root23099 terminal exit0:14 passed,1 inherited LangChain warning,1.82s. Actual
connected SQL regression now proves scan after real UoW/runner termination with
reservation released/finished, exact canonical binding, zero calls/charges, and
idempotent replay. It retains original guard/runner/UoW rather than mock accounting.
Combined with 10 session and 3 production/factory checks in connected-v2.xml.

Added five regression cases for cancellation of finish/cancel requesters while
the original manager operation/barrier remains owned, plus native deferred
unchanged/closed/reopened admission with exact household rejection and fresh
readmission. These extend coverage of the implemented behavior; not claimed as
five additional behavioral RED cycles. Root37109 ran all15 session cases passing;
its one failure was unrelated legacy search fixture missing the new optional field.

Root5805 terminal exit0:140 passed,1 inherited LangChain warning,1.14s:

```sh
.venv/bin/pytest tests/integration/test_provider_operation_drain.py tests/integration/budget/test_provider_operation_budget_drain.py tests/integration/test_turn_cancellation.py tests/integration/test_session_exclusivity.py tests/integration/test_native_session_admission.py tests/integration/test_native_session_admission_queue.py tests/integration/budget/test_turn_cancellation_drain.py -q --tb=short --junitxml=.superpowers/sdd/provider-operation-drain-task-2-v1.xml
```

Formatting then normalized two test files; no behavior changed. Final aggregate
statics and root gate still required. Task2 source/test frozen for review after
the final scoped static command recorded below. No Git/live actions.

Root31217 terminal exit0: Ruff check four owned source/test paths all checks
passed; format --check four already formatted; mypy --strict --follow-imports=silent
on coordinator.py and manager.py: Success, no issues in two source files. Existing
unused override note for LocalAuthentication/Quartz/Security. Source frozen v1.
