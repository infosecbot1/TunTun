# Task 3 — SQL reserve cancellation witness

Implemented only `tests/integration/search/test_search_operation_budget_drain.py`
and this report. No production edits, Git writes, installs, network, listeners,
hardware, credentials, provider calls or installed database access. Tests use the
existing migrated private temporary SQLCipher fixture and real worker/UoW joins.

Status: implementation and baseline controls verified; frozen-dependency covering
confirmation and independent review remain pending with root.

## Witnesses

1. Actual `build_workflow(..., workflow_name="linear")` and contract wrapper,
   real `SessionManager`/`TurnCoordinator`, real persistent completed-audio claim,
   actual façade, `WebModePolicy`, `SearchBudgetService`, `BudgetGuard`, production
   `_SqlSearchRoutePersistence` and `SearchRouteTurnLifecycle`. Real citation
   manager uses synthetic source resolution/HEAD; forbidden adapter/orchestrator
   leaves fail if reached. Route revocation signal registered before first UoW.
2. Direct façade invocation without any tracked execute task. Existing session
   cancellation seals/drains while reserve is held before entering the guard.
   Independent reserve release permits the real synchronous SQL commit to start;
   the direct caller then cancels its own task, following the existing unregistered
   AttemptRunner test pattern. The unfinished search lease prevents reconciliation
   through both pre-reserve and commit-worker windows.

Both tests gate only the transaction containing the recorded request/attempt's
`web_search` reservation, never the earlier audio claim. The commit gate is an
independent `threading.Event`; forwarding coordinator/drain observers invoke their
original methods. ObservedBudget delegates actual reserve/release/reconcile,
records real reconciliation results, and marks reserve terminal only after the
guard's UoW exits. It separately records synchronous commit-worker terminal state.
No extra UoW queries run while the deliberately held transaction lock is occupied.

After release: public wrapper returns `cancelled`; direct caller raises its actual
CancelledError. Real coordinator reconciliation observes `(True, True)` terminal
markers. Exact request/attempt query and reused `_durable_state` establish
`released/finished`, canonical household/turn/request/attempt `BudgetTurnBindingV1`,
zero provider calls and ledger rows, zero search routes, inactive manager, idle
coordinator and zero tracked attempts. A second actual guard reconciliation returns
`()`, with unchanged durable state. Finally releases all independent gates before
joining caller/cancellation tasks, real façade cleanup and any remaining session
cancel barrier, before fixture factory close and engine disposal.

This proves coordinator reconciliation of a reservation committed before any route
exists. Route scanning cannot discover that orphan. It does not prove outbox-worker
completion or global provider/privacy shutdown. Wrapper ownership alone already
protects the composed case; it is explicitly an existing composition control.

## Executed current-source verification

Working directory:
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

```
.venv/bin/python -m pytest -q tests/integration/search/test_search_operation_budget_drain.py
# 2 passed, 1 warning in 1.79s

.venv/bin/python -m pytest -q tests/integration/search/test_search_operation_budget_drain.py tests/integration/search/test_search_budget.py tests/integration/search/test_search_route_persistence.py tests/integration/search/test_search_revocation.py tests/integration/budget/test_provider_operation_budget_drain.py tests/integration/budget/test_turn_cancellation_drain.py
# 28 passed, 1 warning in 3.90s

.venv/bin/ruff check tests/integration/search/test_search_operation_budget_drain.py
# All checks passed!
.venv/bin/ruff format --check tests/integration/search/test_search_operation_budget_drain.py
# 1 file already formatted
git diff --check
# exit 0, no output
```

The warning is existing LangChain `allowed_objects` pending deprecation. Initial
Ruff autofix sorted imports; format fixed the initial overlong constructor line.

SHA-256 captured after the 28-case covering run:

```
77d2cb06a59a6c5f1b5357ffa152e3ecfc22dd62abde74755d27a955d622fe5b  tests/integration/search/test_search_operation_budget_drain.py
5981734b0a7e0c43ee089776753812dc1adbf52731a186bade35868e3c0dd2dc  apps/core/src/tuntun_core/services/search/workflow.py
5be7f233e411730a85bfc1f0be124b03c900453c2e25ee3b58b5021c0d0ff260  apps/core/src/tuntun_core/services/search/operation_handoff.py
```

## Honest pre-handoff RED and existing control

Root confirmed workflow.py was clean at immutable baseline HEAD
`f779ee813929fdcf142d4adc681d2704c83f3a09`. Read-only `git show` yielded SHA-256
`15db86df807245c080a5b005428ff3d5725664ebe461b278a1f08f00b049e0ff`.
Loaded exactly those bytes into a separate in-memory Python module. The only
compatibility adaptation removes the newly required `operations` and
`resolve_admission` constructor kwargs before constructing the original class.
Authority dataclasses come from that same isolated module. No working source was
overwritten and no lease/cleanup implementation was patched out.

Reproduction (executed as `.venv/bin/python - <<'PY' ... PY`):

```python
import hashlib, subprocess, sys, types, pytest
source = subprocess.check_output([
    "git", "show",
    "f779ee813929fdcf142d4adc681d2704c83f3a09:apps/core/src/tuntun_core/services/search/workflow.py",
])
print("PRE_HANDOFF_SHA256", hashlib.sha256(source).hexdigest())
module = types.ModuleType("tuntun_core.services.search._sql_baseline_control")
sys.modules[module.__name__] = module
exec(compile(source, "<pre-handoff-workflow>", "exec"), module.__dict__)
original = module.ControlledSearchWorkflow
def build_legacy(**kwargs):
    kwargs.pop("operations")
    kwargs.pop("resolve_admission")
    return original(**kwargs)
module.ControlledSearchWorkflow = build_legacy
class BaselineControl:
    def pytest_collection_modifyitems(self, items):
        for item in items:
            item.module.search_workflow = module
raise SystemExit(pytest.main([
    "-q", "tests/integration/search/test_search_operation_budget_drain.py",
], plugins=[BaselineControl()]))
```

Result: **1 failed, 1 passed, 1 warning in 1.43s**, exit 1. Wrapper control passes.
Direct test fails at its post-worker-entry `not scans_after_terminal` assertion:
actual observation `[(False, False)]` proves reconciliation entered while both
worker and reserve were nonterminal. This is the intended missing pre-reserve
coverage, not a fabricated wrapper RED.

## Completed empty scan followed by durable orphan

A second isolated replay strengthens the RED by waiting for the actual guard scan
to complete while the direct producer is still held before reserve. It then
releases reserve, holds the actual worker, cancels the direct caller, releases
commit, joins the actual UoW, and runs the legacy façade's real route close.
It performs no second reconciliation that could hide the late orphan.

Reproduction: use the same source/module/constructor setup above, add
`import asyncio` and `from uuid import UUID`, and replace `BaselineControl` and
the final pytest invocation with the following (the executed diagnostic used the
equivalent local names `legacy` for `module` and `DurableControl` for the plugin):

```python
class DurableControl:
    def pytest_collection_modifyitems(self, items):
        for item in items:
            support = item.module
            support.search_workflow = module
            async def prove_late_orphan(search_harness, route_uow_factory, monkeypatch):
                h = search_harness
                entered, allow_commit = support._gate_commit(monkeypatch, h.budget)
                work = cancellation = None
                try:
                    await h.sessions.open(
                        support.composition.HOUSEHOLD_ID, support.composition.TURN_ID,
                        context_session_id=support.composition.SESSION_ID,
                    )
                    work = asyncio.create_task(h.facade.decide(
                        support.composition.TURN_ID, support.composition._provider_context(),
                    ))
                    await support._event(h.budget.entered)
                    cancellation = asyncio.create_task(h.sessions.cancel(
                        support.composition.TURN_ID, "privacy",
                    ))
                    await support._event(h.budget.scan_completed)
                    await cancellation
                    assert h.budget.scans_after_terminal == [(False, False)]
                    assert h.budget.scan_results == [()]
                    assert h.sessions.active is None and not work.done()
                    h.budget.allow_reserve.set()
                    await support._event(entered)
                    work.cancel()
                    allow_commit.set()
                    with pytest.raises(asyncio.CancelledError):
                        await work
                    await h.facade.close_turn(support.composition.TURN_ID, "cancel")
                    request, = h.budget.reservations
                    async with route_uow_factory() as uow:
                        reservation_id = await uow.run_sync(lambda db: UUID(
                            db.exec_driver_sql(
                                "SELECT id FROM budget_reservations WHERE request_id=? AND attempt_id=?",
                                (str(request.request_id), str(request.attempt_id)),
                            ).scalar_one()
                        ))
                        routes = await uow.run_sync(lambda db: db.exec_driver_sql(
                            "SELECT count(*) FROM runtime_settings WHERE key LIKE 'search.route.authorization.%'"
                        ).scalar_one())
                        await uow.rollback()
                    state = await support._durable_state(route_uow_factory, reservation_id)
                    print("BASELINE_DURABLE_ORPHAN", state[0], "provider_calls", state[2],
                          "ledger", state[3], "routes", routes, "completed_scans", h.budget.scan_results,
                          "worker_terminal", h.budget.worker_terminal.is_set(),
                          "reserve_terminal", h.budget.reserve_terminal.is_set())
                    assert state[0][0] == "reserved" and state[2:] == (0, 0) and routes == 0
                    assert h.budget.worker_terminal.is_set() and h.budget.reserve_terminal.is_set()
                finally:
                    await support._cleanup(h, (work, cancellation), allow_commit)
            item.obj = prove_late_orphan
raise SystemExit(pytest.main([
    "-q", "-s",
    "tests/integration/search/test_search_operation_budget_drain.py::test_unregistered_search_drain_covers_late_reserve_commit",
], plugins=[DurableControl()]))
```

Result: **1 passed, 1 warning in 1.15s**, exit 0, with terminal evidence:

```
BASELINE_DURABLE_ORPHAN ('reserved', 'not_claimed', 1, None, None) provider_calls 0 ledger 0 routes 0 completed_scans [()] worker_terminal True reserve_terminal True
```

The pass is a diagnostic proof of the legacy defect; it is not a passing legacy
regression or a current production gap. Current-source tests produce the required
released/finished durable state. No production gap was identified in this scope.
