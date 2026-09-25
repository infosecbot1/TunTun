# Global privacy — preconnected root verification

2026-09-21. Components1–5 accepted individually; Task6 in progress. No overall
global, historical timing, installed/home or Phase1 acceptance follows.

## Root commands and terminal results

| Gate | Fresh artifact | Root terminal result |
| --- | --- | --- |
| Task3 accounting | global-privacy-task-3-root-v3.xml | 58 passed;1 warning;13.71s;61326 exit0 |
| Task4 worker/replay/e2e | global-privacy-task-4-root-v2.xml | 86 passed;1 warning;7.93s;70946 exit0 |
| Task4 worker-only faults | global-privacy-task-4-fault-root-v2.xml | 2 passed/42 deselected;1 warning;3.07s;same70946 |
| Task5 production/fault wiring | global-privacy-task-5-root-v2.xml | 116 passed;2 warnings;89.20s;93536 exit0 |
| Required producer regressions | global-privacy-producer-regressions-v1.xml | 226 passed;1 warning;16.06s;21021 exit0 |

XML parser independently confirms zero failures/errors/skips in these artifacts.
These are overlapping selections, not additive project coverage or a completion
percentage. The Task4 unchanged failure-path cleanup probe ran first and exited0.
Combined15-file Ruff/format,5strict production modules/full diff check passed in
31185 (terminal). Exact commands are in component root-verification documents;
the producer command below was run once, not as an acceptance-by-retry loop.

```
PYTHONPATH=.superpowers/sdd .venv/bin/pytest -q -p search_cancel_diagnostic tests/unit/privacy/test_closed_operation_observation.py tests/unit/privacy/test_operation_lifetime.py tests/integration/search/test_search_operation_handoff.py tests/integration/search/test_search_operation_engine_handoff.py tests/integration/search/test_search_operation_budget_drain.py tests/integration/test_ptt_execution_lifetime.py tests/integration/budget/test_closed_operation_sql_drain.py tests/integration/budget/test_provider_operation_budget_drain.py tests/integration/budget/test_turn_cancellation_drain.py tests/integration/budget/test_expiry_reconciliation.py --junitxml=.superpowers/sdd/global-privacy-producer-regressions-v1.xml
```

The existing plugin was main-read, forwards real operations, and was used without
the artificial SQL hold option. Pytest's default passing-test logging did not
retain its captured trace in this XML (trace_count0). The historical target case
passed in0.194s overall; do not infer a join interval or original cause from that.
Failure output would retain captured diagnostic stdout. No new natural miss was
observed in this required run, and its pass does not discharge the earlier miss.

## Hashes

```
0eb357a7f482a37fbe1aad90b24c77233aa6ba4341aa35feb8c187ba610609b5  global-privacy-task-3-root-v3.xml
a631d52933937d7fd20e65ea74b2df82adc7e0b526dc1771ef0244d400bb9a58  global-privacy-task-4-root-v2.xml
f2cbddb377bb97282e25b567176f17b473aad2efe409bd3dc6048d91ecbd22c8  global-privacy-task-4-fault-root-v2.xml
fc627684ae63503d479477e777b17f81941ea9276c003f278fc7f9b9a445dad4  global-privacy-task-5-root-v2.xml
953b4e744975115abd8ed9df1e09650a33db2f3929056f94a0e87daf6a9782c9  global-privacy-producer-regressions-v1.xml
```

All pre-Task6 Python hashes match frozen component reports. Root baseline audit
matched425/432 original paths; the7 differences are exactly authorized overlaps.
The Task4 review-v2 report wording correction does not change Python. The formal
plan table now reflects its already-authorized shared test fixture.

## Final-review carry-forward ledger

- Task1 initial absent-module RED was collection, not behavioral; later owned
  Guard/graph regression has genuine RED/GREEN. Keep chronology, no retroactive claim.
- Task2 inherited pending-deprecation and exploratory test-inclusive typing notes;
  changed production strict checks pass.
- Task3 M2 setup cleanup protection can cover proof/observer/blocker acquisition;
  exercised body/failure paths have finally, no observed leak.
- Task4 cleanup/shared-fixture findings closed; finite-deadline report overclaim
  corrected to expiry checking. Worker-only fixture is not production proof.
- Task5 tighter SQL capture and explicit completion instrumentation remain a
  regression-precision suggestion; actual worker and snapshot/final SELECTs pass.
- LangGraph warning has inherited evidence; provider_routes assertion-rewrite
  warning provenance is not established. No warning suppression/dependency change.
- Original natural search timeout has no original per-await trace. New read-only
  qualification recommends a real default-deadline containment witness, not cause
  attribution or availability acceptance. Third Task6 test-only partition now
  implements it; root/final reviewer must judge its actual evidence.

## Remaining connected gate

Runtime agent: concrete independence, sticky coverage, committed-budget/failed
marker retry, final stale/cache/concurrent credit, physical orphan, actual Qwen,
search and PTT producers. SQL agent: before-lock, during-commit, between-page,
cancelled-producer commit, cancelled-worker commit and terminal-writer uniqueness.
Timeout agent: actual receipt/LangGraph default-deadline containment and shutdown.
Each has disjoint NEW-file ownership and no production editing authority.

Root still owes fresh combined connected tests including all three new files,
all changed Python statics, final expanded preservation, independent whole-increment
review and resolution of actual findings. Formal acceptance checkboxes remain open.
Full Phase1 goal remains active; no external/Git authority inferred or used.
