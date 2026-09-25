# Monthly budget accounting — root verification

## Scope and state

Offline source increment only; no endpoint, owner authority, installed/home or
full Phase 1 acceptance. Baseline HEAD is
`f779ee813929fdcf142d4adc681d2704c83f3a09`; existing linked worktree and branch
`feat/live-cloud-production-composition` reverified with read-only Git commands.
No Git, dependency or real-system writes are authorized or performed.

## Fresh root checks before Task 1 acceptance

1. Read Task 1 source/unit tests/report, original guard aggregation loops and
   pricing checked arithmetic. Selector formula and bounds match the design;
   guard integration is still a separate pending task.
2. `.venv/bin/pytest tests/unit/budget/test_accounting.py -q --tb=short`
   - Session 45921 TERMINAL, exit 0: **32 passed, 1 warning in 0.57s**.
   - Inherited `LangChainPendingDeprecationWarning` for `allowed_objects` retained.
3. Node crypto hash check: all **2** paths in
   `monthly-budget-accounting-task-1-v1-hashes.json` matched the frozen source.
4. Artifact-helper preservation audit: baseline **302**, **301 unchanged**,
   one planned overlap (the new monthly implementation plan), three new paths
   (accounting.py, its unit test, and Task 2 integration test), current **305**.
   HEAD unchanged; index empty. All earlier accepted source preserved.
5. Read actual `AsyncUnitOfWork.run_sync` at async_unit_of_work.py:345 and Task 2
   report. Closed worker-result validation intentionally rejects the new service
   dataclass; callback projection returns only supported primitive values.
   Plan/brief corrected, boundary source unchanged. The authoring failure is not
   claimed as the intended selector-consumption RED.

## Acceptance

Task 1 v2, Task 2 v1 and final integrated review are **Approved**, with no Critical
or Important findings. Final reviewer independently verified all six frozen
final-v1 hashes, HEAD/index and JUnit351/0failures/0errors/0skips. Root closes only
the two remaining plan bookkeeping checkboxes and design completion checkbox;
production source/tests stay unchanged. Final-v2 is documentation-only closure.
Bounded accounting increment accepted offline/uncommitted; full Phase 1 remains
active. No installed/home or public owner/provider endpoint acceptance is implied.

## Fresh root combined frozen-source gate

Command:

```text
.venv/bin/pytest tests/unit/budget tests/integration/budget tests/integration/test_usage_view.py tests/integration/test_operational_sql_views.py tests/integration/providers/test_route_authorization_once.py tests/integration/providers/test_attempt_runner.py tests/integration/test_installed_guest_ptt_offline.py -q --tb=short --junitxml=.superpowers/sdd/monthly-budget-accounting-root-final-v1.xml
```

Session **68239 TERMINAL exit 0**: **351 passed, 2 warnings in 53.79s**. This
includes the whole unit/integration budget directories, historical usage and SQL
views, real provider authorization/attempt orchestration, and the installed guest
PTT offline rehearsal. It is not a live robot/provider or home acceptance test.
Warnings remain inherited LangChainPendingDeprecationWarning and the provider_routes
PytestAssertRewriteWarning; no suppression or dependency changes were made.

Root scoped checks across accounting.py, guard.py and both new test files:

- Ruff check: All checks passed.
- Ruff format --check: 4 files already formatted.
- Strict mypy: no issues in 4 source files, with existing unused configuration
  section note (LocalAuthentication, Quartz, Security).

Root verified all **4** component paths against task-1-v2 and task-2-v1 hashes.
Final worker Task 2 report is main-read: after mechanical formatting its exact
nine-file gate passed **188 tests, 2 warnings, 37.64s** (3815 terminal), with
scoped statics. Root read the complete guard diff and new transition/mapping
tests. Only imports and the two monthly loops changed in guard; price/evidence,
freeze lookup, side effects and comparison ordering remain in place. The new
mapping-only tests explicitly inject selector errors; they are not claimed as
persisted corrupt-schema coverage. Unit tests cover malformed stored amounts on
real SQLite and the production SQLCipher constraints remain enabled.

Preservation audit now: baseline **302**, **301 unchanged**, one planned plan
overlap, four newly dirty paths (guard.py plus the three new source/test files),
current **306**. HEAD unchanged; index empty. No unrelated source changed.

Next real owner budget/provider projection design inputs are saved separately in
owner-budget-provider-projection-reconciliation.md. That memo is not an endpoint
implementation or final approved public spec; no new authority was introduced.

No active root process remains at this checkpoint. Worker-owned handles, if any,
belong in their reports; never restart a process because an observation timed out.

## Final documentation closeout

Final-v2 six-path hash check passed. Compared with independently approved final-v1,
only the design and plan completion checkboxes changed; all four source/test paths
are byte-identical. Final preservation audit: original **302** dirty paths,
**300 unchanged**, **2 planned documentation overlaps**, **4 newly dirty**
source/test paths, **306 current** paths. HEAD unchanged and index empty.
All root and worker test/review handles are terminal. Keep branch/worktree as-is;
no Git writes, deployment, dependency or installed-system changes occurred.
