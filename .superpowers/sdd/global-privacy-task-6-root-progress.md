# Task6 root evidence — in progress, not acceptance

2026-09-21. Previous user/status turn yielded actual new review evidence and
bounded fix dispatches; this continuation makes fresh verification progress.
No full Phase1, home, integrated feature or historical availability acceptance.

Update: SQL corrected v2 root covering run is terminal8pass/1warning3.25s,
session8887 ->00a46a exit0. Command:
`.venv/bin/pytest -q tests/integration/privacy/test_global_reconciliation_sql_lifetime.py tests/integration/budget/test_closed_operation_sql_drain.py tests/integration/budget/test_provider_operation_budget_drain.py --junitxml=.superpowers/sdd/global-privacy-task-6-sql-root-v2.xml`.
Source971600b7/reportba440af1 fully frozen; packetc024e5df rereview active.
Runtime v1 review returned I1 failure-path cleanup and I2 exact old attempt
identity; same owner fixing both plus the losing concurrent error assertion.
No production defect/change or new deadline was inferred from these test gaps.

Root current source search confirms job120/global15/coordinator1/budget2 defaults
unchanged. Removed build-override identifiers appear only in two negative
signature assertions (identity wiring640/641), not production/build callers.

## Fresh root commands

- `.venv/bin/pytest -q tests/integration/privacy/test_global_reconciliation_runtime.py --junitxml=.superpowers/sdd/global-privacy-task-6-runtime-root-v1.xml`
  — exact session87706 terminal exit0 (99d902), 9passed/1 inherited warning5.34s.
  Runtime hashdd446359 at execution. Independent runtime review remains active;
  this pass does not close missing oracles or failure-path cleanup findings.
- `.venv/bin/pytest -q tests/integration/search/test_search_timeout_ownership.py --junitxml=.superpowers/sdd/global-privacy-task-6-timeout-root-v2.xml`
  — exact session75157 terminal exit0 (12f299), 2passed/1 inherited warning2.61s.
  Timeout hash82fa2e52. Root main-read amended full test/report and review-v2:
  SpecCompliant/QualityApproved, I1 closed; expected public timeout is distinct
  from the engine's unexpected second-close error. Sensitivity variant injects
  the second close failure; only the success variant proves two successful SQL
  closes. Full connected gate is still pending.
- `.venv/bin/mypy --strict` on all nine changed production paths — session8417
  terminal exit0 (42374d), no issues in9files; unused LocalAuthentication config
  section note remains. Exact path inventory is the formal plan's production
  ownership list (boundary, transport, manager, coordinator, reconciler, budget
  adapter, worker, container and testing supervisor probe).

Runtime XML SHA256:
`9e0f5a30595529bde27a423ea2c6aa396a6de7c2b9c4935092cb94ca21df1ad9`.
Timeout XML SHA256:
`15235653bc39d8ad6705e669faa408386ddc1be6530d44d5a4677b6a7146277f`.

## Preservation and qualification

Fresh HEAD=f779ee813929fdcf142d4adc681d2704c83f3a09, indexempty.
Original432-path manifest hash867a4c17 unchanged; shasum check matches425,
with exactly7 authorized differences: container, manager, coordinator,
identity/provider wiring, audit replay and formal plan. Expanded current dirty
inventory451paths =432prior +10newPython +9previously-clean assigned files.
Final freeze hashes/preservation and 25-file Ruff/format remain required.

Timeout review-v2 recommends bounded offline safety qualification only after
root's connected gate. Historical natural cause/frequency/worst-case latency,
reliable1s cancellation, permanent-stall cleanup and owner recovery remain open.
The historical failed run is not rewritten. Runtime/SQL fixes and whole-increment
review remain required. All root test/static tool handles above are terminal.
