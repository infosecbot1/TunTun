# Task 1 review v1 and root adjudication

Independent reviewer: /root/monthly_accounting_selector_review, sol/high, fresh
task-scoped read-only review of task-1-v1. Initial/revised verdict: Spec needs fixes,
Quality needs fixes; no Critical findings. Production source matches the formula,
strict validation, streaming and read-only/finally-close design.

## Confirmed Important findings

1. tests/unit/budget/test_accounting.py:156 and :162 assert eventual month/UUID
   errors on a usable connection, but do not prove zero SQL before rejection.
   Root verified; worker must add the actual statement observer assertion.
2. test_accounting.py:143 covers 9,001 maximum contributions overflowing but not
   exactly 9,000 succeeding at MAX_AGGREGATE_MICROS_SGD. Root verified; worker
   must protect the exact-cap success boundary as well as overflow.

## Withdrawn finding / plan clarification

Reviewer initially requested a third monetary column because the brief incorrectly
said three accounting columns plus id/month/state. Actual production schema at
foundation_0001.py:356–357 has exactly reserved_micros_sgd and charged_micros_sgd,
plus state at :369. The canonical SELECT returns those three values. Root checked
and reviewer explicitly withdrew the finding. Plan/brief wording clarified to
id/month/state plus the two named amount columns. No schema change is warranted.

## Retained observations and cross-task checks

- Minor: inherited LangChainPendingDeprecationWarning remains disclosed; output
  is not pristine. No warning suppression/dependency change in this increment.
- Historical initial RED cannot be proved by final source alone. Reviewer accepts
  worker's exact recorded runtime absent-module assertion as historical evidence;
  final module-level import is not a current defect. Do not fabricate fresh RED.
- Guard consumption/order, public authority/invoice distinction and schema
  compatibility are root/Task 2 checks. Root has inspected current schema,
  aggregation loops and checked_add; actual guard integration still awaits GO.
- Root also asked worker to make cursor-close coverage claim accurate: distinguish
  source inspection from executed tests or add real result tracking, not fake rows.

## Action

Same worker owns one test-only fix wave and must report covering pytest/Ruff/
format/strict-mypy results before unique task-1-v2 re-review. accounting.py remains
frozen. Task 2 stays test-only until the revised gate is accepted.
