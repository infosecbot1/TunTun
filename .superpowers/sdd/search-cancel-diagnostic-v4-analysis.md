# Search cancellation root-final-v4 trace analysis — 2026-09-21

## Scope and result

This is a read-only analysis of the single natural v4 observation for
`test_real_session_cancel_joins_search_at_each_handoff[receipt-langgraph]` in
`closed-operation-observation-root-final-v4.xml`, using the event semantics in
`search_cancel_diagnostic.py`. The case passed in 1.221 s. The trace does **not**
contain a roughly one-second coordinator join: its recorded join was 485.296 ms,
from 0.524411 to 1.009707, and ended with `stubborn=[]`. That consumed 48.530% of
the unchanged 1.0 s join deadline and left 514.704 ms of deadline margin.

The two real route closes were serialized and occupied 471.794 ms (97.21%) of
the join:

| Interval | Trace time | Duration |
|---|---:|---:|
| Join start to first close start | 0.524411–0.524486 | 0.075 ms |
| First close (`search-operation-cleanup`) | 0.524486–0.726526 | 202.040 ms |
| Between closes | 0.726526–0.727327 | 0.801 ms |
| Second close (`Task-3019`) | 0.727327–0.997081 | 269.754 ms |
| Second close end to join end | 0.997081–1.009707 | 12.626 ms |

No `tracker_event_wait` event occurred.

## SQL timing decomposition

For each forwarded SQL operation, **queue** is `sql_submit` to
`sql_worker_start`, **worker** is `sql_worker_start` to `sql_worker_end`, and
**resume** is `sql_worker_end` to `sql_observed` (the time until the awaiting
coroutine observed worker completion).

| Phase | Operations | Queue total | Worker total | Resume total |
|---|---:|---:|---:|---:|
| Before join | 4 | 0.361 ms | 29.152 ms | 0.486 ms |
| First route close | 4 | 0.141 ms | 201.035 ms | 0.427 ms |
| Second route close | 4 | 28.059 ms | 78.158 ms | 45.206 ms |
| After join | 4 | 11.054 ms | 171.967 ms | 0.549 ms |
| Whole case trace | 16 | 39.615 ms | 480.312 ms | 46.668 ms |

Join-relevant operations were:

| Close | Operation | Queue | Worker | Resume |
|---|---|---:|---:|---:|
| First | `UnitOfWork.__enter__` | 0.035 ms | 197.247 ms | 0.103 ms |
| First | `run_sync(...).invoke` | 0.025 ms | 0.177 ms | 0.090 ms |
| First | `UnitOfWork.rollback` | 0.023 ms | 0.023 ms | 0.074 ms |
| First | `_finish_exit(...lambda)` | 0.058 ms | 3.588 ms | 0.160 ms |
| Second | `UnitOfWork.__enter__` | 0.033 ms | 35.039 ms | 15.045 ms |
| Second | `run_sync(...).invoke` | 3.026 ms | 24.109 ms | 6.433 ms |
| Second | `UnitOfWork.rollback` | 18.627 ms | 0.040 ms | 12.851 ms |
| Second | `_finish_exit(...lambda)` | 6.373 ms | 18.970 ms | 10.877 ms |

The first close was almost entirely actual worker execution: 201.035 ms of its
202.040 ms. Its `UnitOfWork.__enter__` alone spent 197.247 ms in the worker.

The second close had 118.331 ms outside the instrumented queue, worker, and
worker-completion-to-observation intervals. Most of that was two coroutine-side
gaps: 13.803 ms from observing `run_sync` to submitting rollback, and 102.681 ms
from observing rollback to the `_finish_exit` SQL submission. The other such gaps
totalled 1.847 ms. A focused source check shows that the no-routes branch awaits
rollback and returns, after which `AsyncUnitOfWork.__aexit__` calls `_finish_exit`;
`_terminal_call` creates a child task whose eventual entry into the instrumented
`_call` produces `sql_submit`. Therefore the 102.681 ms interval includes
event-loop scheduling before that child task began. The trace cannot separate
host scheduling, other runnable coroutine work, or instrumentation overhead
within that interval, so it is not assigned a deeper cause.

The 170.101 ms post-join `UnitOfWork.__enter__` worker execution is real latency
in this case but occurred after `join_end`; it did not consume the coordinator
join deadline.

## Sampled stacks

Only the 0.2 s probe fired, at 0.726223 (201.812 ms after join start); the join
ended before the 0.6 s and 0.95 s probes.

- The tracked conversation was at `contract_workflow.execute:100` ->
  `langgraph_adapter.run:266` -> LangGraph `ainvoke:3137`.
- A cancelled nested LangGraph node was at `_runnable.ainvoke:473` ->
  `nodes.generate:169` -> `_content_free_await:59` -> `search.workflow.answer:936`
  -> `operation_handoff.failed:188` -> `_wait:271` -> `_join_terminal:58`.
- `search-operation-cleanup` was in `route_authorization.close_turn:559`, awaiting
  `AsyncUnitOfWork.__aexit__:442` -> `_finish_exit:287` -> `_terminal_call:152`.
- At that instant, the SQL worker was in the first close's finish-exit operation:
  synchronous `UnitOfWork.__exit__:178` / `_terminate:152`, through SQLAlchemy
  connection return/close, project `connection.close:441` and
  `_close_parent_after_release:302`, down to `secure_paths._close_fd:138`.
- The coordinator join task was awaiting `asyncio.wait`; the node waited for its
  owned cleanup, and the cleanup waited for its worker. This sample does not show
  a mutual task-ownership wait cycle.

The worker stack is one instantaneous sample near the end of the first close. It
does not establish where the earlier 197.247 ms `UnitOfWork.__enter__` worker
time was spent, and there is no sample covering the second close's 102.681 ms
coroutine-side gap.

## What this supports about the open risk

This natural passing observation concretely shows that required, serialized
cleanup can consume nearly half of the fixed join deadline without an injected
hold. It also shows two distinct contributors in the same join: long actual
worker execution in the first close and queue/resumption/coroutine scheduling
delay in the second. That is evidence of limited timing margin on the real path,
so the open deadline risk is not discharged merely by the v4 pass.

It does **not** establish why original final-v3 failed. That run was not traced,
and v4 neither reproduced its timeout nor provided evidence that v3 had the same
worker or scheduling profile. It also does not establish a host-contention cause,
a failure probability, a remediation, or an acceptance decision.

Evidence-backed next action: preserve this v4 trace as a passing comparator and,
if a natural deadline miss recurs, compare the already-defined join, route-close,
queue, worker, resume, and sampled-stack fields against it. In particular, a
failure trace is needed before attributing the original v3 miss; no deadline or
production change follows from this single v4 observation.
