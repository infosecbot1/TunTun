# Search cancellation deadline investigation — 2026-09-21

Status: historical natural failure unresolved; no production fix claimed.
No production/test source changed during this investigation. Offline instrumentation
is an explicitly loaded ignored-scratch pytest plugin, search_cancel_diagnostic.py.
No timeout change, selector removal, dependency/network/device or Git write.

## Natural failure retained

Root final-v3 session49406 terminal exit1:373passed/1failed,40.54s. The unchanged
test_real_session_cancel_joins_search_at_each_handoff[receipt-langgraph] raised
tracked_task_restart_required because its tracked conversation Task was still
pending after the coordinator's unchanged1.0s join. Its original XML is retained.
No per-await/thread trace was present in that original run, so its exact delayed
operation cannot retrospectively be identified from the failure stack.

Comparison of existing XMLs shows broader latency in that run:15 later cases
exceeded0.15s and3x their v2 duration, including both engines, non-search decisions
and multiple separate SQL fixtures. v3 sum of case times38.572s vs v2 9.052s;
original failed case3.114s vs0.340s. This is consistent with wider runtime/SQL
delay, but does NOT prove host scheduling, resource contention or a specific cause.
The newly changed SQL witness executes after the failing case, not before it.

## Forwarding instrumentation

Plugin forwards actual coordinator join, route close and AsyncUnitOfWork._call.
It timestamps worker submission/entry/exit and SQL-result observation; snapshots
at0.2/0.6/0.95s record only task coroutine source locations and SQL worker thread
source locations, not arguments/content. It does not alter production deadlines.

Focused natural case session69929 terminal exit0:1passed1warning0.77s. Join
0.195586–0.231413=35.827ms; two actual route SQL closes complete serially.

Full unchanged16-module/374-case gate with instrumentation session28404 terminal
exit0:374passed1warning8.71s. XML search-cancel-diagnostic-v2.xml records all traces.
The formerly failing case joined0.164505–0.278922=114.417ms; first route close
98.967ms, second14.863ms. No0.2s sampling probe fired in these joins. This is
diagnostic evidence, not resolution merely because another run passed.

## Controlled delay experiment

Added explicit --cancel-hold-sql plugin option, used only in this experiment.
After join begins, the actual first cleanup UnitOfWork.__enter__ worker is gated
with a threading.Event; join completion releases it in finally. Worker operations
are still forwarded unchanged after release. The natural success test is expected
to FAIL under this deliberately delayed worker.

Session72379 terminal exit1:1failed1warning1.74s with the identical SafetyBlockedError.
XML search-cancel-diagnostic-held-sql.xml: join starts0.242948; SQL gate enters
0.243061; join returns one still-pending tracked Task at1.243595 (1.000647s);
gate releases1.243639; first close finishes1.261051; terminal metadata close
finishes1.275989. All three probes show the cleanup owner waiting for AsyncUOW
entry, the worker waiting on the explicit test gate, and the LangGraph node
waiting for its cleanup owner. No tracker event-wait helper was called.

This causally proves a delayed actual SQL cleanup is sufficient to produce this
fail-closed branch without a task ownership cycle or executing the new drain wait
helper. It does NOT establish that the original natural failure had that cause.
Normal test cleanup joins the released worker and graph; process is terminal.

## Source trace independently checked

- ContractConversationWorkflow tracks its execute child, not the wrapper that
  joins session cancellation: contract_workflow.py:110–120,154–160.
- Receipt cancellation propagates through LangGraph's nested unshielded node
  Tasks; nodes._content_free_await catches Exception, not CancelledError.
- Handoff.failed suspends body and marks producer_quiescent before waiting for
  its owned cleanup: operation_handoff.py:180–188. No normal mutual wait found.
- Completed handoff cleanup is followed by the separately specified engine
  terminal metadata close. Both route closes await real SQL; neither may simply
  be removed to shorten the test. In-memory checkpoint, fixture finish and citation
  close introduce no slow external await in this witness.
- Async UoW entry can wait its factory transaction lock/worker. Each unpooled
  SQLCipher open holds the global open lock across keyed read, WAL/write check and
  integrity checks. Worker snapshots distinguish those waits if natural delay recurs.
- The coordinator's second cancellation is sent only after timeout, so any later
  unwind effects cannot explain the original deadline miss.

## Scope and next action

Closed-operation-observation Task1 and Task2 have approved independent task reviews,
but root connected acceptance remains held. Fresh integrated source review gets
this unresolved evidence explicitly. Keep default deadlines and preserve original
failure; do not label it flaky/fixed or infer home readiness. The next global
privacy implementation spec/plan is being prepared independently; not implemented.

All diagnostic root process handles69929/28404/72379 are terminal; never repoll.
Current five increment file hashes match final-v3 manifest exactly.
Diagnostic-v2 XML SHA25640a50133eacec63a1db4787559b3267ae47415d33e2933c75e23b0397e5f74e4.
Controlled-delay XML SHA256da9c94ffc5c19635627c2aeb12358c7ce85e4c255ed054e33fecadd84c0bb1f5.
