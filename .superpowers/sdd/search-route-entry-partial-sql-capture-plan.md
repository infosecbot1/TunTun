# Entry partial and SQL capture implementation plan

> **For agentic workers:** Use superpowers:subagent-driven-development or superpowers:executing-plans only after independent plan review and ROOT's explicit source release. This document releases no Python changes or runtime. Steps use checkbox syntax. ROOT has selected the grouped eight-case topology as a minor preapproved test-infrastructure change; no additional user approval is required.

**Goal:** Preserve the original recovered-partial and seven SQL-fault bodies while containing their genuine failed capture/session/database finalization until exact child exit.

**Architecture:** Two dedicated strict domain validators reuse the unchanged shared entry lifetime runner and one new fixed affirmative-rollback domain helper. ROOT exclusively owns the caller and new rollback helper; separate contributors may own the two new fixture modules. Each SQL parameter retains its public pytest ID and gets one separate child/database lifetime.

**Tech Stack:** Existing Python 3.12 pytest async tests, SQLCipher/SQLAlchemy, native AsyncUnitOfWork, standard-library exact-child launch, existing search/session custody helpers.

## Global constraints, source witness, and gates

- Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`. All relative paths below resolve here.
- Only four Python files are in proposed scope: modify `tests/integration/search/test_search_owned_route_entry_faults.py`; create `tests/fixtures/search_route_entry_partial_capture_probe.py`; create `tests/fixtures/search_route_entry_sql_capture_probe.py`; create `tests/fixtures/search_route_entry_rollback_domain.py`. ROOT selected the fourth path during plan preflight to avoid duplicating roughly 150 identical invariant lines. This minor preapproved refinement has no effect on the immutable existing lifetime helper or accepted factory/constructor code.
- Shared runner, factory fixture, constructor fixture, production, other tests/helpers and UNKNOWN remain byte-identical. No runner clone, generic acceptance mode, additional factory/constructor observer, native recovery, replay, new snapshot/SQL query, or error suppression.
- Contributors perform no imports, collection, tests, lint, formatting, runtime, Git, install, network, native/installed-database, robot, VPN, or deletion actions. ROOT alone owns authorized runtime; at most two bounded independent groups concurrently. No Git operations are planned.
- Current accepted manifest `.superpowers/sdd/search-route-entry-constructor-source.sha256`: `af90b9bfd23fec17a19ad87b62585dbc98c485861b51b802f03d2059df78b7a7`. Caller and frozen beforeimage `.superpowers/sdd/entry-partial-sql-before/test_search_owned_route_entry_faults.py`: `04e55f967d671e0b753fb8c7b8f786984ca391331b0f3f9b6f5e2e49d87a2289`; ROOT's beforeimage comparison `6bc364` matched.
- Immutable fixtures: shared `ab8d24532376da0b05bebf18c98dee5a628cd071515c680ca8f2f02e1a0615e4`; factory `1d7bbe61af01383c0f4a29f6f8cdb13559d2b8029819266f93a635366333f537`; constructor `abbf6ba6f84a864c27dfaf2d6de6a823428d69fc0e8ad8aaba38d288198a0b74`.
- Original full assessment `.superpowers/sdd/search-route-entry-partial-sql-design-assessment.md` was `9eb5cd60b01ffc9688a9d966c46eee8cc90f4735d6569b8653ecfd62b4b1b2ad`, ROOT full read `30599d`; its topology section is now updated to the ROOT-selected fourth path and frozen at `b6dd4c341f31eb29b90467de9a965a3eca2f09950b82adecd254ba6e8b6fb1af`.
- Exact RED partial1: raw `.superpowers/sdd/search-route-entry-partial-baseline-terminal.json`, SHA `9ab6e6ec263f9af8225fb1206ce297f70b76c81df5df69765fba2440c83d3215`, `cddc4a`/session13355/terminal`36d5c0`, exit1, 1FAIL+1teardownERROR+known warning, 2.45s.
- Exact RED SQL7: raw `.superpowers/sdd/search-route-entry-sql-baseline-terminal.json`, SHA `873b7ba0f1fbea3d6d883d87fe19b7e0b97994244a6cb125e37cfcbd88ea8e75`, `a26719`/session53006/terminal`ed73fc`, exit1, 7FAIL+7teardownERROR+known warning, 12.65s. ROOT inspected all 51,313 output characters. Both runs are terminal.
- Those REDs establish completed original body/harness (SQL includes trigger drop), normal await-anext unwind, and actual capture.finish_task manager error `SafetyBlockedError("turn_safety_blocked:provider_operations_unproven")` caused by `RuntimeError("operation_coverage_unproven")`. They do not establish the proposed extra predicates, C-first custody, repaired-child behavior, or actual first-C database-finalizer refusal.
- Gates remain separate: independent plan review; ROOT full read and explicit four-path source release; independent frozen source review and whole-beforeimage reconstruction before runtime; ROOT qualification; independent source/evidence review before accepting 72 distinct nodes. ROOT's separately launched exact UNKNOWN baseline (`970301`/session80285) is now terminal `06b350`, exit1, 1FAIL+1ERROR+known warning in2.47s; raw SHA `4054e56f65b9db37766f04728c1a966ebd17deaddb34237154b1d848b0dcfa54`. ROOT reports the actual line330 pending-close guard and unchanged caller `04e55f96`. This separately observed negative boundary remains outside grouped8 source/test scope; its completion does not itself release Python work.

## Task 1: ROOT-only caller extraction and stable evidence interface

**File:** `tests/integration/search/test_search_owned_route_entry_faults.py`.

**Interfaces produced:** `_run_owned_route_partial_entry_recovers_before_owner_returns(database, route_clock, catalog, budget_evidence, monkeypatch, *, capture_evidence=None)` and `_run_owned_route_sql_fault_rolls_back_every_destructive_stage(database, route_clock, catalog, budget_evidence, monkeypatch, stage, *, capture_evidence=None)`. Existing `_entry_case` remains untouched and supplies `route_fixture`, `entry`, `harness`, and `harness_complete`. All added writes are guarded by `capture_evidence is not None`; this default remains a functional uninstrumented original path.

- [ ] Add exactly these launcher imports, without changing accepted imports:

```python
from tests.fixtures.search_route_entry_partial_capture_probe import (
    run_capture_child as run_partial_capture_child,
)
from tests.fixtures.search_route_entry_sql_capture_probe import (
    run_capture_child as run_sql_capture_child,
)
```

- [ ] Replace only the two public function headers/bodies with these wrappers. Keep the existing entire SQL `@pytest.mark.parametrize` decorator directly above its public wrapper, including all seven literals and order; the private body is undecorated.

```python
async def test_owned_route_partial_entry_recovers_before_owner_returns(tmp_path):
    run_partial_capture_child(tmp_path, "partial_entry")


async def test_owned_route_sql_fault_rolls_back_every_destructive_stage(tmp_path, stage):
    run_sql_capture_child(tmp_path, stage)
```

- [ ] Move every original statement, assertion, callback, fault context, recovery gate, listener try/finally, consume/trigger operation, and snapshot equality unchanged into the corresponding private function. Use these exact headers and `_entry_case` invocation (SQL has the additional `stage` positional parameter shown in its interface):

```python
async def _run_owned_route_partial_entry_recovers_before_owner_returns(
    database, route_clock, catalog, budget_evidence, monkeypatch, *, capture_evidence=None
):
    async with _entry_case(
        database,
        route_clock,
        catalog,
        budget_evidence,
        monkeypatch,
        capture_evidence=capture_evidence,
    ) as case:
```

```python
async def _run_owned_route_sql_fault_rolls_back_every_destructive_stage(
    database, route_clock, catalog, budget_evidence, monkeypatch, stage,
    *, capture_evidence=None,
):
    async with _entry_case(
        database,
        route_clock,
        catalog,
        budget_evidence,
        monkeypatch,
        capture_evidence=capture_evidence,
    ) as case:
```

The snippets above replace headers/context calls only; the existing beforeimage supplies the complete unchanged original statements. The following are the complete additive blocks, with exact placement. Formatting may reflow signatures only under ROOT's later formatting step; reconstruction must reverse that mechanically.

### Partial checkpoints

- [ ] Immediately after the existing saved `native_enter, native_exit, native_aclose` tuple assignment and before `def enter_then_fail`, add:

```python
        if capture_evidence is not None:
            capture_evidence["partial_faults"] = dict(
                primary=primary,
                secondary=secondary,
                entered=entered,
                exit_calls=exit_calls,
                recovered=recovered,
                probe_errors=probe_errors,
                paused=paused,
                resume=resume,
                methods=(native_enter, native_exit, native_aclose),
            )
```

- [ ] Inside the existing `owned_recovery`, after the existing `except BaseException ... probe_errors.append(error)` completes and immediately before the original `paused.set()`, add this snapshot. Values are read from the real paused owner state, not set on production objects. The native outcome is frozen `TransactionOutcome` data; task/attempt/native references remain actual objects.

```python
            if capture_evidence is not None:
                capture_evidence["partial_active"] = dict(
                    original=original,
                    native=original._sync,
                    task=asyncio.current_task(),
                    cleanup=cleanup,
                    attempt=attempt,
                    outcome=active,
                    transaction_id=attempt.transaction_id,
                    original_owner=original._task_owner,
                    factory_owner=database.factory._active_owner,
                    owns_lock=original._owns_lock,
                    owner_claimed=original._owner_claimed,
                    locked=database.factory._transaction_lock.locked(),
                    released=original.terminal_release_complete,
                    noted=attempt.original,
                    entry_settled=attempt.entry_settled,
                    bound=attempt.bound,
                    claimed=attempt.claimed,
                    candidate=attempt.candidate,
                    settlement=attempt.settlement,
                    settlement_done=attempt.settlement.done(),
                    pending=case.owner.handoff.status._pending(case.slot),
                    record=(case.owner.record.lease, case.owner.record.cleanup,
                            case.owner.record.producer_quiescent, case.owner.record.phase),
                    finish_attempted=case.slot.finish_attempted,
                    finish_permit=case.slot.finish_permit,
                    factory_tasks=tuple(case.factory_tasks),
                    probes=tuple(case.pending_probes),
                    paused=paused.is_set(),
                    resume=resume.is_set(),
                    recovered=tuple(recovered),
                )
```

- [ ] Immediately after `cleanup = _request_cleanup(case)`, before the existing `try: await _wait_event(paused)`, add:

```python
            if capture_evidence is not None:
                capture_evidence["cleanup"] = dict(
                    case=case,
                    cleanup=cleanup,
                    cleanup_owner=cleanup.owner,
                    cleanup_settlement=cleanup.settlement,
                    primary=primary,
                    body_primary=case.body_primary,
                )
```

- [ ] Inside the original pause `try`, after its last existing `assert not case.slot.finish_attempted` and before its `finally`, add:

```python
                if capture_evidence is not None:
                    capture_evidence["partial_pause"] = dict(
                        task=asyncio.current_task(),
                        originals=tuple(case.originals),
                        entered=tuple(entered),
                        exit_calls=tuple(exit_calls),
                        attempt=case.slot.route_removal,
                        noted=case.slot.route_removal.original,
                        released=case.originals[0].terminal_release_complete,
                        record=(case.owner.record.lease, case.owner.record.cleanup,
                                case.owner.record.producer_quiescent,
                                case.owner.record.phase),
                        finish_attempted=case.slot.finish_attempted,
                        paused=paused.is_set(),
                        resume=resume.is_set(),
                        recovered=tuple(recovered),
                    )
```

Do not alter the original `finally`: it restores enter/exit and sets resume, with no native recovery and no new task. Keep the saved `aclose` call and `recovered.append(...)` in the original owner callback unchanged.

- [ ] After the final original `assert await _snapshot(database) == before`, outside the native patch context, add:

```python
        if capture_evidence is not None:
            capture_evidence["body"] = dict(
                case=case,
                before=before,
                primary=primary,
                original=original,
                outcome=original.transaction_outcome,
                attempt=attempt,
                cursor=case.slot.cursor,
                phase=case.owner.record.phase,
                owner_result=cleanup.owner.result(),
                settlement_result=cleanup.settlement.result(),
                primary_notes=tuple(getattr(case.body_primary, "__notes__", ())),
            )
            capture_evidence["partial_restored"] = (
                UnitOfWork.__enter__, UnitOfWork.__exit__, AsyncUnitOfWork.aclose
            )
            capture_evidence["body_complete"] = True
```

No new recovery-complete flag is needed: the original actual `recovered` list is the evidence. The existing `body_complete` checkpoint follows every original assertion and fault restoration; it cannot excuse an earlier failure.

### SQL checkpoints and helper seams

- [ ] At the beginning of the SQL private body, immediately inside `_entry_case` before the original consume context, add:

```python
        if capture_evidence is not None:
            capture_evidence["sql_stage"] = stage
            capture_evidence["sql_transactions"] = []
```

- [ ] Immediately after the original consume `async with` exits, before `before = await _snapshot(database)`, add:

```python
        if capture_evidence is not None:
            capture_evidence["sql_transactions"].append(dict(
                role="consume", original=original,
                outcome=original.transaction_outcome, task=asyncio.current_task(),
            ))
```

- [ ] Change the two private helper signatures only by the optional keyword, preserving all original SQL, awaits, commits and return values:

```python
async def _install_owned_sql_fault(database, case, stage: _OwnedSqlStage, *, capture_evidence=None):
```

```python
async def _drop_owned_sql_fault(database, trigger, *, capture_evidence=None):
```

In install, after the original context exits and before original `return result`, add:

```python
    if capture_evidence is not None:
        capture_evidence["sql_transactions"].append(dict(
            role="install", original=original,
            outcome=original.transaction_outcome, task=asyncio.current_task(),
        ))
```

At the end of drop, after its original context exits, add:

```python
    if capture_evidence is not None:
        capture_evidence["sql_transactions"].append(dict(
            role="drop", original=original,
            outcome=original.transaction_outcome, task=asyncio.current_task(),
        ))
        capture_evidence["sql_drop"] = dict(
            trigger=trigger, original=original, outcome=original.transaction_outcome,
            task=asyncio.current_task(),
        )
```

Change the existing two call sites only to pass that optional dictionary:

```python
        trigger, tag, fragment = await _install_owned_sql_fault(
            database, case, stage, capture_evidence=capture_evidence
        )
```

```python
        await _drop_owned_sql_fault(database, trigger, capture_evidence=capture_evidence)
```

- [ ] After the original `event.listen(...)` returns and before its original `try`, add:

```python
        if capture_evidence is not None:
            capture_evidence["sql_fault"] = dict(
                stage=stage, trigger=trigger, tag=tag, fragment=fragment,
                handled=handled, listener=observe_handle_error,
                engine=database.engine, body_thread=get_ident(),
                installed=event.contains(database.engine, "handle_error", observe_handle_error),
            )
```

- [ ] Inside the original `finally`, immediately after the original `event.remove(...)` returns, add:

```python
            if capture_evidence is not None:
                capture_evidence["sql_listener_after_remove"] = dict(
                    listener=observe_handle_error,
                    engine=database.engine,
                    present=event.contains(database.engine, "handle_error", observe_handle_error),
                    task=asyncio.current_task(),
                )
```

These are observations of actual SQLAlchemy listener registration, not declarations of successful removal. The close validator also queries `event.contains` against the actual engine/listener. This performs no SQL or added database query.

- [ ] After original `primary = case.route_errors[0]`, before original `_assert_cleanup_error`, add:

```python
        if capture_evidence is not None:
            capture_evidence["cleanup"] = dict(
                case=case, cleanup=cleanup, cleanup_owner=cleanup.owner,
                cleanup_settlement=cleanup.settlement, primary=primary,
                body_primary=case.body_primary,
            )
```

- [ ] After the final original awaited trigger-drop call returns (and nowhere earlier), add:

```python
        if capture_evidence is not None:
            capture_evidence["body"] = dict(
                case=case,
                before=before,
                primary=primary,
                original=faulted,
                outcome=faulted.transaction_outcome,
                attempt=attempt,
                cursor=case.slot.cursor,
                phase=case.owner.record.phase,
                owner_result=cleanup.owner.result(),
                settlement_result=cleanup.settlement.result(),
                primary_notes=tuple(getattr(case.body_primary, "__notes__", ())),
            )
            capture_evidence["body_complete"] = True
```

`sql_transactions` must remain exactly three distinct genuine originals in order consume/install/drop, all from the original direct factory calls. Do not append any to owner originals or deduplicate/merge lists. Original snapshot calls remain lexical read-only UoWs and are not added to an invented exhaustive inventory. Retain `assert await _snapshot(database) == before` byte-for-byte; no after-snapshot key or extra read is required.

## Task 2: dedicated fixture module shells and dispatch

**Files:** create the two exact fixture paths named below. The code in this task supplies complete module scaffolding; Task 3 supplies the concrete validator bodies at the declared names. Both fixture contributors are forbidden from editing the shared caller or the shared runner.

- [ ] Partial contributor creates `tests/fixtures/search_route_entry_partial_capture_probe.py` with the following imports, constants, launcher, probe, and main guard. Place its Task 3 validator before `_probe`.

```python
"""Recovered partial route entry with genuine failed-close custody."""
from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

from tests.fixtures.search_route_entry_capture_lifetime import (
    run_entry_capture_child,
    run_entry_capture_probe,
)
from tests.fixtures.search_route_entry_rollback_domain import require_rolled_back_entry

_SCENARIO = "partial_entry"
_PROBE_ROOTS: list[object] = []


def run_capture_child(tmp_path, scenario):
    assert scenario == _SCENARIO
    run_entry_capture_child(
        tmp_path, module_name=__name__, scenario=scenario, label="entry partial"
    )


async def _probe(root):
    from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
    from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
    from tests.integration.search.test_search_owned_route_entry_faults import (
        _run_owned_route_partial_entry_recovers_before_owner_returns as run_body,
    )

    genuine_methods = (UnitOfWork.__enter__, UnitOfWork.__exit__, AsyncUnitOfWork.aclose)

    def require_domain(state):
        return _require_partial_entry(state, genuine_methods)

    await run_entry_capture_probe(
        root, run_body=run_body, require_domain=require_domain, retained_roots=_PROBE_ROOTS
    )


if __name__ == "__main__":
    scenario, raw_root = sys.argv[1:]
    assert scenario == _SCENARIO
    selected_root = Path(raw_root)
    assert selected_root.is_absolute() and selected_root.is_dir()
    asyncio.run(_probe(selected_root))
    print(json.dumps({"scenario": scenario, "pid": os.getpid(), "pgid": os.getpgrp()}))
```

- [ ] SQL contributor creates `tests/fixtures/search_route_entry_sql_capture_probe.py` with this exact closed mapping and adapter. Place its Task 3 validator before `_probe`. Do not add partial/UNKNOWN/constructor modes to this module. Seven dictionary keys are the complete supported scenario set; values encode all three stage-specific fault identifiers, not just a generic tag substring.

```python
"""Seven original SQL route faults with genuine failed-close custody."""
from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

from tests.fixtures.search_route_entry_capture_lifetime import (
    run_entry_capture_child,
    run_entry_capture_probe,
)
from tests.fixtures.search_route_entry_rollback_domain import require_rolled_back_entry

_SQL_FAULTS = {
    "provider_call_close": (
        "owned_route_fault_provider_call_close", "injected owned route provider_call_close",
        "UPDATE provider_calls SET outcome='cancelled'",
    ),
    "reservation_release": (
        "owned_route_fault_reservation_release", "injected owned route reservation_release",
        "UPDATE budget_reservations SET state='released'",
    ),
    "marker_delete": (
        "owned_route_fault_marker_delete", "injected owned route marker_delete",
        "DELETE FROM idempotency_receipts WHERE id=?",
    ),
    "index_delete": (
        "owned_route_fault_index_delete", "injected owned route index_delete",
        "DELETE FROM search_status_route_index",
    ),
    "canonical_delete": (
        "owned_route_fault_canonical_delete", "injected owned route canonical_delete",
        "DELETE FROM runtime_settings WHERE key=?",
    ),
    "current_cas": (
        "owned_route_fault_current_cas", "injected owned route current_cas",
        "UPDATE search_status_current SET route_authorization_id=NULL",
    ),
    "outbox_insert": (
        "owned_route_fault_outbox_insert", "injected owned route outbox_insert",
        "INSERT INTO runtime_settings",
    ),
}
_PROBE_ROOTS: list[object] = []


def run_capture_child(tmp_path, scenario):
    assert type(scenario) is str and scenario in _SQL_FAULTS
    run_entry_capture_child(
        tmp_path, module_name=__name__, scenario=scenario, label=f"entry SQL {scenario}"
    )


async def _probe(root, stage):
    from tests.integration.search.test_search_owned_route_entry_faults import (
        _run_owned_route_sql_fault_rolls_back_every_destructive_stage,
    )

    assert type(stage) is str and stage in _SQL_FAULTS

    async def run_body(database, clock, catalog, budget_evidence, patch, *, capture_evidence):
        await _run_owned_route_sql_fault_rolls_back_every_destructive_stage(
            database, clock, catalog, budget_evidence, patch, stage,
            capture_evidence=capture_evidence,
        )

    def require_domain(state):
        return _require_sql_fault(state, stage)

    await run_entry_capture_probe(
        root, run_body=run_body, require_domain=require_domain, retained_roots=_PROBE_ROOTS
    )


if __name__ == "__main__":
    scenario, raw_root = sys.argv[1:]
    assert type(scenario) is str and scenario in _SQL_FAULTS
    selected_root = Path(raw_root)
    assert selected_root.is_absolute() and selected_root.is_dir()
    asyncio.run(_probe(selected_root, scenario))
    print(json.dumps({"scenario": scenario, "pid": os.getpid(), "pgid": os.getpgrp()}))
```

The parent-facing imports remain standard-library and the existing standard-library shared module. Native dependencies are lazy within `_probe`/validators. The shared launcher retains its exact 40-second communicate deadline, exact-child kill/reap with 5-second terminal wait, JSON PID/PGID/scenario check, normal exit0 and retained database-file check. A normal child exit is containment, not successful native cleanup.

## Task 3: complete strict validators

**Interfaces:** partial `_require_partial_entry(state, genuine_methods)`; SQL `_require_sql_fault(state, stage)`. Both return `None` only after all assertions. Neither validator mutates evidence or native state. They are independently called by the shared runner at selected close before C insertion, after real M, and after real first-C database refusal. There is no optional validation or returned boolean to bypass shared checks.

### ROOT-owned strict rollback helper

- [ ] ROOT creates `tests/fixtures/search_route_entry_rollback_domain.py` with this module header and function declaration, followed by the complete invariant body below and its explicit return dictionary. No other file owns copies of these predicates. The helper accepts only `state`, requires exactly `rolled_back`, and cannot select errors, outcomes, validator behavior, or lifetime handling.

```python
"""Fixed affirmative-rollback invariants for partial-entry and SQL probes."""
from __future__ import annotations

import asyncio


def require_rolled_back_entry(state):
    from uuid import UUID

    from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
    from tuntun_core.services.search.operation_handoff import _Result
    from tuntun_core.services.search.status_writes import _SourceIds
    from tests.fixtures.search_answer_direct_capture_probe import _same_items, _terminal
    from tests.fixtures.search_status_owned import _cursor

    assert set(state) == {
        "database", "body_task", "evidence", "native_evidence", "closes", "observed",
        "context", "custody", "engine", "pool", "factory", "lease",
    }
    database, body_task, evidence, factory = (
        state["database"], state["body_task"], state["evidence"], state["factory"]
    )
    fixture = evidence["route_fixture"]
    entry, details, body, harness = (
        evidence["entry"], evidence["cleanup"], evidence["body"], evidence["harness"]
    )
    case, owner, record, slot = entry["case"], entry["owner"], entry["record"], entry["slot"]
    assert case is details["case"] is body["case"] is harness["case"]
    assert case.owner is fixture["owner"] is owner
    assert owner.record is record and record.status is case.slot is slot
    assert entry["body_task"] is harness["task"] is body_task
    assert fixture["route"] is entry["route"] is case.route
    assert fixture["adapter"] is entry["adapter"]
    assert fixture["signals"] is entry["signals"] is case.signals
    assert case.signals == case.network_calls == []
    assert fixture["owner_originals"] is owner.originals is evidence["capture"].originals
    _same_items(fixture["adapter_originals"], entry["adapter_items"])
    assert owner.handoff._uow_factory is case.original_factory
    assert owner.handoff.routes is case.lifecycle
    assert case.producer_handoff_started and case.route_finished.is_set()
    assert case.factory_fault is None and not case.probe_unknown

    cleanup, task, settlement, primary = (
        details["cleanup"], details["cleanup_owner"], details["cleanup_settlement"],
        details["primary"],
    )
    assert case.cleanup is harness["cleanup"] is cleanup
    assert cleanup.owner is task and cleanup.settlement is settlement
    _terminal(task)
    assert task is not body_task and task.exception() is None
    assert settlement.done() and not settlement.cancelled()
    result = task.result()
    assert type(result) is _Result
    assert result is settlement.result() is body["owner_result"] is body["settlement_result"]
    assert result.error is primary is body["primary"]
    _same_items(case.route_errors, [primary])
    _same_items(case.route_tasks, [task])
    _same_items(case.factory_tasks, [task])
    cancellation = case.body_primary
    assert details["body_primary"] is cancellation and cancellation is not primary
    assert type(cancellation) is asyncio.CancelledError
    assert cancellation.args == ("original body cancellation",)
    assert tuple(getattr(cancellation, "__notes__", ())) == body["primary_notes"]

    assert case.originals is harness["originals"]
    (original,) = case.originals
    assert type(original) is AsyncUnitOfWork and body["original"] is original
    outcome = original.transaction_outcome
    assert outcome is not None and body["outcome"] is outcome
    assert type(outcome.transaction_id) is UUID and outcome.transaction_id.int != 0
    assert outcome.state == "rolled_back" and outcome.exit_complete is True
    assert original.terminal_release_complete is True
    assert original._task_owner is original._sync is None
    assert not original._owns_lock and not original._owner_claimed
    assert factory is database.factory
    assert factory._active_owner is None and not factory._transaction_lock.locked()
    assert not factory.terminal_cleanup_quarantined

    (attempt,) = case.preparations
    assert body["attempt"] is attempt and attempt.owner is task
    assert attempt.cursor is entry["cursor"] is body["cursor"] is slot.cursor
    assert attempt.start is slot.start
    assert attempt.original is attempt.candidate is attempt.capture is attempt.ownership is None
    assert attempt.source_fence is attempt.expected_sources is None
    assert attempt.transaction_id == outcome.transaction_id and attempt.entry_settled
    assert attempt.settlement is not settlement
    assert attempt.settlement.done() and not attempt.settlement.cancelled()
    assert attempt.settlement.result() is None
    token, acknowledgment = slot.route_removal_ack
    assert token is attempt.token and acknowledgment == "rolled_back"
    assert slot.acknowledged is entry["acknowledged"]
    assert slot.acknowledgment == entry["acknowledgment"]
    assert _cursor(owner) == case.cursor
    assert case.cursor[1:] == (
        3, "reserved", False, False,
        _SourceIds(reservation_id=case.route.budget_reservation_id,
                   route_authorization_id=case.route.route_authorization_id),
    )
    assert body["before"] is not None
    assert cleanup.started and cleanup.setup_error is None
    assert not cleanup.fallback_started and cleanup.fallback_driver is None
    assert cleanup.scopes == {False: "cancel"} and cleanup.applied_scopes == set()
    assert cleanup.causes == slot.causes == {"cancel"}
    assert cleanup.cause_generation == slot.cause_generation == 1
    assert cleanup.acknowledged_cause_generation == slot.acknowledged_cause_generation == 0
    assert record.phase == body["phase"] == "CLEANUP_FAILED" and record.closing
    assert record.lease is record.cleanup is record.plan is record.producer_quiescent is None
    assert slot.body_task is slot.attempt is slot.route_removal is slot.finish_permit is None
    assert slot.finish_attempted and not slot.retired
    assert entry["lease"] is not None
    producer = entry["producer"]
    assert producer.done() and not producer.cancelled() and producer.result() is None
    assert evidence["body_complete"] is evidence["harness_complete"] is True

    owner_inventory, adapter_inventory, setup_inventory = evidence["inventories"]
    owner_items, owner_outcomes = owner_inventory[1], owner_inventory[2]
    assert owner_inventory[0] is owner.originals is fixture["owner_originals"]
    _same_items(owner_items, owner.originals)
    _same_items(owner.originals, (*entry["owner_items"], original))
    assert all(item is not original for item in entry["owner_items"])
    assert sum(item is original for item in owner.originals) == 1
    assert owner_outcomes[-1] is outcome
    for prior, prior_outcome in zip(owner_items[:-1], owner_outcomes[:-1], strict=True):
        assert prior.transaction_outcome is prior_outcome
        assert prior_outcome.state in {"committed", "rolled_back"} and prior_outcome.exit_complete
    assert adapter_inventory[0] is fixture["adapter_originals"]
    _same_items(adapter_inventory[1], entry["adapter_items"])
    assert setup_inventory[0] is evidence["capture"].setup_originals
    for retained_items, originals, outcomes in (adapter_inventory, setup_inventory):
        _same_items(retained_items, originals)
        for retained, retained_outcome in zip(originals, outcomes, strict=True):
            assert retained.transaction_outcome is retained_outcome
            assert retained_outcome.state in {"committed", "rolled_back"}
            assert retained_outcome.exit_complete
    return dict(
        database=database, body_task=body_task, evidence=evidence,
        entry=entry, body=body, cleanup=cleanup, task=task,
        primary=primary, cancellation=cancellation, original=original,
        outcome=outcome, attempt=attempt,
    )
```

The two historical-inventory outcome checks above are inherited fixed accepted inventory invariants, not allowed outcomes for the lifecycle original. That original has already been required to be strictly rolled back. Do not add None/unknown/not_started acceptance.

### Partial-specific validator

- [ ] Partial contributor inserts this complete validator before `_probe`. The saved methods were captured in `_probe` before any body injection; no replacement observer or task is introduced. The common helper is mandatory and then all partial predicates run; its returned context cannot bypass the domain checks.

```python
def _require_partial_entry(state, genuine_methods):
    from uuid import UUID

    from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
    from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
    from tests.fixtures.search_answer_direct_capture_probe import _same_items
    from tests.integration.search.test_search_owned_route_entry_faults import _EntryFault

    validated = require_rolled_back_entry(state)
    evidence, entry, body = validated["evidence"], validated["entry"], validated["body"]
    body_task, cleanup, task = validated["body_task"], validated["cleanup"], validated["task"]
    primary, cancellation = validated["primary"], validated["cancellation"]
    original, outcome, attempt = validated["original"], validated["outcome"], validated["attempt"]
    case = entry["case"]
    faults = evidence["partial_faults"]
    active, pause = evidence["partial_active"], evidence["partial_pause"]
    assert primary is faults["primary"]
    assert type(primary) is _EntryFault
    assert primary.args == ("private failure after real BEGIN",)
    secondary = faults["secondary"]
    assert type(secondary) is RuntimeError
    assert secondary.args == ("private first native exit failure",)
    assert secondary is not primary and secondary is not cancellation
    assert body["primary_notes"] == ("additional search cleanup failure: _EntryFault",)
    assert any("cleanup failure" in note for note in primary.__notes__)
    assert all("private first native exit failure" not in note for note in primary.__notes__)
    assert not attempt.bound and not attempt.claimed and not attempt.sealed
    assert not attempt.capture_started and not attempt.capture_stored

    _same_items(faults["methods"], genuine_methods)
    _same_items(evidence["partial_restored"], genuine_methods)
    _same_items(
        (UnitOfWork.__enter__, UnitOfWork.__exit__, AsyncUnitOfWork.aclose),
        genuine_methods,
    )
    (native,) = faults["entered"]
    assert type(native) is UnitOfWork
    _same_items(faults["exit_calls"], [native])
    assert faults["probe_errors"] == []
    (recovery,) = faults["recovered"]
    recovered_original, recovery_task, identity = recovery
    assert recovered_original is original and recovery_task is task
    assert type(identity) is UUID and identity.int != 0
    assert identity == outcome.transaction_id
    (pending_probe,) = case.pending_probes
    _same_items(pending_probe, (attempt, task))

    assert active["original"] is original and active["native"] is native
    assert active["task"] is task and active["cleanup"] is cleanup
    assert active["attempt"] is attempt and active["noted"] is original
    active_outcome = active["outcome"]
    assert active_outcome is not outcome
    assert active_outcome.state == "active" and active_outcome.exit_complete is False
    assert active_outcome.transaction_id == active["transaction_id"] == identity
    assert active["original_owner"] is active["factory_owner"] is task
    assert active["owns_lock"] is active["owner_claimed"] is active["locked"] is True
    assert active["released"] is False
    assert active["entry_settled"] is True
    assert active["bound"] is active["claimed"] is False and active["candidate"] is None
    assert active["settlement"] is active["pending"] is attempt.settlement
    assert active["settlement_done"] is False
    retained_lease, retained_cleanup, retained_producer, retained_phase = active["record"]
    assert retained_lease is entry["lease"] and retained_cleanup is cleanup
    assert retained_producer is entry["producer"]
    assert active["finish_attempted"] is False and active["finish_permit"] is None
    _same_items(active["factory_tasks"], (task,))
    (active_probe,) = active["probes"]
    assert active_probe is pending_probe
    assert active["paused"] is active["resume"] is False
    assert active["recovered"] == ()

    assert pause["task"] is body_task
    _same_items(pause["originals"], (original,))
    _same_items(pause["entered"], (native,))
    _same_items(pause["exit_calls"], (native,))
    assert pause["attempt"] is attempt and pause["noted"] is original
    assert pause["released"] is pause["finish_attempted"] is False
    _same_items(pause["record"][:3], (retained_lease, retained_cleanup, retained_producer))
    assert pause["record"][3] == retained_phase
    assert pause["paused"] is True and pause["resume"] is False
    assert pause["recovered"] == ()
    assert faults["paused"].is_set() and faults["resume"].is_set()
    native_outcome = native.transaction_outcome
    assert native.closed and not native.active
    assert native_outcome.transaction_id == identity
    assert native_outcome.state == "rolled_back" and native_outcome.exit_complete is True
    return None
```

The past active state and body pause are validated as recorded values after mutable native/attempt references have changed. Their placement before resume is source-review-critical. The original pending probe still executes in the real cleanup owner and proves finish fencing and no second factory allocation; this plan does not replace it with snapshots. Retaining the actual native unit/outcome establishes affirmative same-original native rollback; no finalizer action is used as recovery evidence.

### SQL-specific validator

- [ ] SQL contributor inserts this complete validator before `_probe`. Its mandatory common-helper call returns explicitly validated context; every SQL-specific check still runs. The primary remains the actual route/cleanup error; its wrapper class and `.orig` relation are deliberately not guessed or constrained.

```python
def _require_sql_fault(state, stage):
    from threading import get_ident
    from uuid import UUID

    from sqlalchemy import event
    from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork

    validated = require_rolled_back_entry(state)
    database, body_task = validated["database"], validated["body_task"]
    evidence, entry, body = validated["evidence"], validated["entry"], validated["body"]
    primary = validated["primary"]
    original, outcome, attempt = validated["original"], validated["outcome"], validated["attempt"]
    case = entry["case"]
    assert type(stage) is str and stage in _SQL_FAULTS
    assert evidence["sql_stage"] == stage
    fault = evidence["sql_fault"]
    expected_trigger, expected_tag, expected_fragment = _SQL_FAULTS[stage]
    assert fault["stage"] == stage
    assert (fault["trigger"], fault["tag"], fault["fragment"]) == (
        expected_trigger, expected_tag, expected_fragment
    )
    assert fault["engine"] is database.engine is state["engine"]
    assert fault["installed"] is True
    removed = evidence["sql_listener_after_remove"]
    assert removed["listener"] is fault["listener"]
    assert removed["engine"] is database.engine and removed["task"] is body_task
    assert removed["present"] is False
    assert not event.contains(database.engine, "handle_error", fault["listener"])
    (handled,) = fault["handled"]
    statement, original_error, worker_thread = handled
    assert type(statement) is str and expected_fragment in statement
    assert expected_tag in str(original_error)
    assert type(worker_thread) is int and type(fault["body_thread"]) is int
    assert fault["body_thread"] == get_ident()
    assert worker_thread != fault["body_thread"]
    assert body["primary_notes"] == (
        f"additional search cleanup failure: {type(primary).__name__}",
    )
    assert case.pending_probes == []
    assert attempt.bound and attempt.claimed and attempt.sealed
    assert attempt.capture_started and attempt.capture_stored

    transactions = evidence["sql_transactions"]
    assert type(transactions) is list and len(transactions) == 3
    assert tuple(item["role"] for item in transactions) == ("consume", "install", "drop")
    sql_originals = tuple(item["original"] for item in transactions)
    assert len({id(item) for item in sql_originals}) == 3
    for item in transactions:
        assert set(item) == {"role", "original", "outcome", "task"}
        sql_original, sql_outcome = item["original"], item["outcome"]
        assert item["task"] is body_task
        assert type(sql_original) is AsyncUnitOfWork and sql_original is not original
        assert all(sql_original is not retained for inventory, _, _ in evidence["inventories"]
                   for retained in inventory)
        assert sql_original.transaction_outcome is sql_outcome
        assert sql_outcome is not None
        assert type(sql_outcome.transaction_id) is UUID and sql_outcome.transaction_id.int != 0
        assert sql_outcome.state == "committed" and sql_outcome.exit_complete is True
        assert sql_original.terminal_release_complete is True
        assert sql_original._sync is sql_original._task_owner is None
        assert not sql_original._owns_lock and not sql_original._owner_claimed
    assert len({item["outcome"].transaction_id for item in transactions}) == 3
    assert all(item["outcome"].transaction_id != outcome.transaction_id for item in transactions)
    dropped = evidence["sql_drop"]
    assert dropped["trigger"] == expected_trigger and dropped["task"] is body_task
    assert dropped["original"] is transactions[2]["original"]
    assert dropped["outcome"] is transactions[2]["outcome"]
    return None
```

`installed`, `present`, three released transaction outcomes, and the actual drop original are real observations, not unconditional success flags. All common-helper and domain-specific assertions execute at all three domain boundaries. No additional SQL checks for trigger absence are needed: the actual final drop transaction and preserved helper body/await/commit/context-exit establish that boundary. No all-UoW claim is made: `_snapshot` creates its own lexical read-only original and is intentionally outside these named lists.

The seven SQL stages still prove their original statement/tag/worker and progressively later abort locations. The `outbox_insert` candidate existed before its fault; first-six candidates did not. Both are cleared by the actual rollback acknowledgment, so the validator asserts the final cleared references without inventing a pre-fault candidate trace.

## Task 4: unchanged common lifetime contract and frozen source gate

- [ ] ROOT verifies source guards and beforeimage immediately before source release. Do not regenerate or overwrite the frozen beforeimage. Verify all three new fixture paths (partial, SQL, rollback helper) are absent before approving their creation; unexpected existing bytes require scoped inspection.

```sh
shasum -a 256 .superpowers/sdd/entry-partial-sql-before/test_search_owned_route_entry_faults.py tests/integration/search/test_search_owned_route_entry_faults.py tests/fixtures/search_route_entry_capture_lifetime.py tests/fixtures/search_route_entry_factory_capture_probe.py tests/fixtures/search_route_entry_constructor_capture_probe.py
cmp .superpowers/sdd/entry-partial-sql-before/test_search_owned_route_entry_faults.py tests/integration/search/test_search_owned_route_entry_faults.py
```

Expected pre-edit caller/beforeimage `04e55f96` and immutable fixture hashes above; `cmp` exit0. Independent plan review must account for exact boundaries/predicates and reject invented native proof before any source release.

- [ ] Once released and implemented, ROOT freezes all four source hashes and reads complete diffs against the beforeimage/new files. Contributors supply source-only reports and exact hashes, not runtime claims. The new rollback helper is reviewed independently for strict same-ID rollback, fixed context return, no acceptance options, and mandatory use by both domain validators at every callback. Run independent source review before imports/tests; completion flags cannot be accepted as substitutes for preserved original statements.
- [ ] Reconstruct the **whole** beforeimage, including all unrelated code, in an artifact under `.superpowers/sdd/entry-partial-sql-before/` without changing either original beforeimage or live source. Use the complete inverse edit map below; compare the reconstructed artifact byte-for-byte against the original beforeimage. Every inserted block has unique evidence-key anchors in Task 1 and every old header/call/decorator is present in the beforeimage. ROOT may use a text-only reconstruction script after release; it must operate on text without importing/compiling test modules. Record its complete source, inverse transforms, reconstructed hash, and `cmp` exit0.

| Inverse transform | Required exact result |
| --- | --- |
| Remove the two new fixture imports and two public wrapper definitions | Only accepted original imports remain; no moved unrelated import. |
| Rename each private `_run_...` definition to its original public test name; restore its exact original header from beforeimage | Original five-argument partial header and original six-argument SQL header restored verbatim. |
| Return the unchanged SQL parametrization immediately above its restored original function; remove only separator blank lines introduced by extraction | Original seven literals/order and adjacency restored. |
| Replace each expanded `_entry_case` invocation with its original single-line invocation from beforeimage | No optional capture keyword in reconstructed original bodies. |
| Remove exactly the five partial guarded blocks (`partial_faults`, `partial_active`, `cleanup`, `partial_pause`, final `body`/`partial_restored`/`body_complete` counts as one block) | Every original partial statement, nested callback, assertion, note check, restore/resume finally and snapshot equality restored, including the block boundary inside `owned_recovery`. |
| Remove exactly the SQL body guarded blocks (`sql_stage`/`sql_transactions`, consume append, `sql_fault`, `sql_listener_after_remove`, `cleanup`, final `body`/`body_complete`) | Six original-body additions removed, no original statement removed. |
| Remove install/drop optional keyword from definitions and call sites; restore original formatting from beforeimage | Exact original signatures, original one-line install call, original drop call. |
| Remove helper post-context guarded blocks | Install's original return tuple and drop's implicit return/context body restored. |
| Reverse only ROOT formatter changes in modified regions using recorded preformat text; do not replace whole old bodies from beforeimage | Actual preserved statements are compared, not overwritten with expected content to manufacture equality. |

Any unrelated formatter drift must be reverted in live source before re-freezing; reconstruction is not permission to hide that drift. A default-None path also requires review: every new evidence lookup/write is guarded, helpers preserve outputs, original statements remain executable in the original order. Existing capture callbacks outside the two selected bodies/helpers remain untouched.

- [ ] Independently confirm the shared helper's complete code remains byte-identical and thus enforces: one actual selected close after body/harness/real-route unwind; fixed held database/process/provider/source/session/capture graph; existing three capture lists and physical release; actual owner/result C inserted before native close; exact M/cause from terminal capture finish/manager/barrier tasks; unchanged background graph and `CLEANUP_REQUEST_FAILED`; `[C,M]` errors and `[cleanup.owner,capture.finish_task]` tasks; actual database finalizer outside M catch raising identical C; all roots/predicates rechecked after refusal. No callback may weaken/replace these checks or claim session success.
- [ ] UNKNOWN source must remain byte-identical and unqualified in this slice. It hits `search_capture_fixture_status_original_pending` before body release/finish-task creation. Do not clear its attempt or synthesize manager failure to fit this runner.

## Task 5: ROOT qualification, accepted controls once, and evidence acceptance

No contributor runs the commands below. ROOT runs them only after frozen source approval. Each group gets a fresh private scratch directory and separate process group. Preserve the established 512 MiB prelaunch disk floor, 180-second group deadline, exact group kill on interruption/timeout, 10-second reap, native child 40/5-second bounds, no pytest cache and no bytecode writes. Poll active tool sessions at bounded intervals; a test process's 180-second bound is not a blocking tool wait. At most two groups may be active concurrently, and both new groups must succeed before controls begin.

- [ ] ROOT runs source-only format/lint and complete diff review on only the four files, using the already-installed tooling and no cache. Record any resulting source changes and repeat frozen source review before execution. ROOT's local configured formatting/check commands, restricted to the four paths, are:

```sh
.venv/bin/ruff format --no-cache --check tests/integration/search/test_search_owned_route_entry_faults.py tests/fixtures/search_route_entry_partial_capture_probe.py tests/fixtures/search_route_entry_sql_capture_probe.py tests/fixtures/search_route_entry_rollback_domain.py
.venv/bin/ruff check --no-cache tests/integration/search/test_search_owned_route_entry_faults.py tests/fixtures/search_route_entry_partial_capture_probe.py tests/fixtures/search_route_entry_sql_capture_probe.py tests/fixtures/search_route_entry_rollback_domain.py
```

If formatting is needed, ROOT may run the same format command without `--check`, inspect the resulting complete diff, undo unrelated drift, refresh hashes/reconstruction, and obtain the independent frozen source gate. Expected result is exit0 for both final checks. No tests are added that mirror this evidence wiring; the exact existing eight original nodes provide the native assertions and negative baseline.

- [ ] Use this concrete bounded shell function for each positive selector group below. The function is a command recipe, not an instruction to add another Python source file. Invoke groups in separate ROOT tool sessions (repeat the definition in each session as needed); do not launch the whole matrix as an unbounded background job.

```sh
tuntun_entry_capture_group() {
    local tuntun_entry_group="$1"
    shift
    local tuntun_entry_scratch
    tuntun_entry_scratch=$(mktemp -d "/private/tmp/tuntun-entry-partial-sql-${tuntun_entry_group}.XXXXXX") || return
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -c '
import os, signal, subprocess, sys
disk = os.statvfs(".")
if disk.f_bavail * disk.f_frsize < 512 * 1024 * 1024:
    raise SystemExit("insufficient scratch space: test not launched")
def interrupted(signum, frame):
    raise KeyboardInterrupt
signal.signal(signal.SIGTERM, interrupted)
child_env = dict(os.environ, TMPDIR="/private/tmp", PYTHONDONTWRITEBYTECODE="1")
child = subprocess.Popen(sys.argv[1:], start_new_session=True, env=child_env)
try:
    result = child.wait(timeout=180)
except BaseException:
    try:
        os.killpg(child.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    child.wait(timeout=10)
    raise
raise SystemExit(result)
' .venv/bin/python -B -m pytest -q --tb=short -p no:cacheprovider \
        --basetemp="$tuntun_entry_scratch" "$@"
}
```

- [ ] New qualification uses these two commands, in this order or as two independently bounded concurrent groups. They must produce respectively one and seven passes, exit0, and retain all original SQL parameter IDs. Any new predicate failure stops acceptance for source-grounded review; do not weaken assertions to fit the baseline or genericize error/outcome acceptance.

```sh
tuntun_entry_capture_group partial1 'tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_partial_entry_recovers_before_owner_returns'
tuntun_entry_capture_group sql7 'tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_sql_fault_rolls_back_every_destructive_stage'
```

Full SQL7 positive function selection must actually collect:

```text
test_owned_route_sql_fault_rolls_back_every_destructive_stage[provider_call_close]
test_owned_route_sql_fault_rolls_back_every_destructive_stage[reservation_release]
test_owned_route_sql_fault_rolls_back_every_destructive_stage[marker_delete]
test_owned_route_sql_fault_rolls_back_every_destructive_stage[index_delete]
test_owned_route_sql_fault_rolls_back_every_destructive_stage[canonical_delete]
test_owned_route_sql_fault_rolls_back_every_destructive_stage[current_cas]
test_owned_route_sql_fault_rolls_back_every_destructive_stage[outbox_insert]
```

Use ROOT's no-cache collection witness on the same positive selectors if terminal output does not identify all IDs; collection is not execution evidence. A successful targeted run proves both strict domain calls and the unchanged shared runner's actual error/task/root/finalizer contract, since no acceptance branch can skip them. Capture complete stdout/stderr; an error in body/harness/listener/drop/restoration must fail.

- [ ] After both new groups pass on frozen reviewed bytes, execute every accepted64 control once with the same established positive splits and bounds. The two entry singleton controls remain separately bounded, matching their accepted verification. Do not run the complete entry module because UNKNOWN remains excluded.

```sh
tuntun_entry_capture_group factory1 'tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_factory_failure_abandons_only_unnoted_attempt'
tuntun_entry_capture_group constructor1 'tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_constructor_failure_observes_native_no_transaction'
tuntun_entry_capture_group route14 'tests/integration/search/test_search_owned_route_empty_released.py' 'tests/integration/search/test_search_route_persistence.py'
tuntun_entry_capture_group closing12 \
  'tests/integration/search/test_search_route_closing_capture_faults.py' \
  'tests/integration/search/test_search_owned_route_entry_faults.py::test_unowned_indexed_route_callers_fail_closed_without_mutation' \
  'tests/integration/search/test_search_owned_route_entry_faults.py::test_unowned_mixed_selected_set_rejects_before_first_financial_mutation' \
  'tests/integration/search/test_search_owned_route_entry_faults.py::test_unowned_route_guard_rejects_incomplete_status_proof_without_mutation' \
  'tests/integration/search/test_search_owned_route_entry_faults.py::test_privacy_revoke_rolls_back_real_earlier_deletes_on_indexed_route_guard'
tuntun_entry_capture_group policy8 \
  'tests/integration/search/test_search_status_route_policy.py::test_policy_closed_owner_blocks_release_despite_real_complete_rollback' \
  'tests/integration/search/test_search_status_route_policy.py::test_policy_nonaffirmative_rollback_never_releases_on_escaped_error'
tuntun_entry_capture_group policy13 \
  'tests/integration/search/test_search_status_route_policy.py::test_policy_issues_once_after_genuine_reservation_acknowledgment' \
  'tests/integration/search/test_search_status_route_policy.py::test_policy_cancelled_callback_retains_exact_private_continuation_before_close' \
  'tests/integration/search/test_search_status_route_policy.py::test_policy_completed_rollback_releases_exact_real_reservation_once_and_abandons' \
  'tests/integration/search/test_search_status_route_policy.py::test_policy_genuine_denied_reservation_stops_before_route_and_release' \
  'tests/integration/search/test_search_status_route_policy.py::test_policy_genuine_first_substitution_never_releases_arbitrary_identifier' \
  'tests/integration/search/test_search_status_route_policy.py::test_policy_valid_substituted_pricing_fails_real_source_proof_before_insert' \
  'tests/integration/search/test_search_status_route_policy.py::test_policy_real_release_failure_keeps_primary_and_only_opaque_secondary_note'
tuntun_entry_capture_group answer9 'tests/integration/search/test_search_status_answer_path.py'
tuntun_entry_capture_group components6 'tests/integration/search/test_search_status_answer_components.py'
```

Expected counts: `1 + 1 + 14 + 12 + 8 + 13 + 9 + 6 = 64` control passes, plus `1 + 7 = 8` new passes, exact union **72 distinct**. These commands select full parameterized families positively, not negative keyword filters. Preserve complete SQL and control parameter identity. A timeout/interruption is never a pass: inspect the terminal result, split only its existing positive selectors if required, and record the interrupted attempt separately. Do not silently rerun already-passing controls without a new change/failure reason.

- [ ] Save per-group commands, exact positive selector/collection witness, source hashes, all launch/session/chunk IDs, complete terminal output, exit status, counts, warning text, and any timeout/reap result. Freeze final source manifest with all four new/changed hashes and the unchanged accepted dependencies. Preserve native scratch and diagnostic artifacts; no cleanup/deletion is part of this plan.
- [ ] Independent evidence reviewer verifies exact source-to-run binding, whole-beforeimage reconstruction, immutable accepted dependencies, all 72 distinct IDs, preserved seven SQL stages, all group terminals and no hidden teardown error. Independently read full final source and source/evidence reports before accepting; a green parent alone cannot substitute for reviewing strict child predicates. If source changes after a group, explicitly identify which groups require requalification; do not claim old results bind new bytes.
- [ ] ROOT acceptance reports that the eight tests now contain **genuine failed finalization**, not that session/database cleanup succeeds. No production cleanup, UNKNOWN repair, Gate B/D, Phase1, installed-database, robot, VPN, or home acceptance is conveyed.

## Plan self-review and outstanding concerns

The topology is four paths: caller, two fixed domain validators, and one new strict affirmative-rollback helper; accepted lifetime code is unchanged. Task 1 fixes every added key/value and placement; Tasks 2-3 fix named interfaces, the explicit validated-context dictionary, closed stage mapping, complete validator/helper code and lazy imports; Task 4 fixes reverse edits and independent source custody; Task 5 fixes every positive selector, bound and acceptance count. ROOT retains exclusive caller and rollback-helper ownership; contributors can independently create the two domain fixture files after release, then report source hashes without native execution. The independent reviewer may reject either fixture while preserving the other contributor's work; integration waits until all four files satisfy the same frozen interface. No shared predicate copy, expected-outcome mode, or expected-error mode remains in the topology.

New predicates are source-derived until tested: partial historical owner/pause state, native outcome identity, method restoration; SQL listener presence/absence, three separately retained committed transactions, and all strict final state flags. If one fails, inspect the original source/control flow and runtime evidence before revising this plan or releasing a scoped correction. No outcome/error/state allowlist expansion is authorized. Ordinary original assertion preservation and real source action ordering remain mandatory even if all new checkpoints appear populated.

This document is plan-only. Preparing it changes no Python source and performs no import, collection, test, lint, formatting, runtime, native, Git, network, install, installed-database, robot, VPN, or deletion action.
