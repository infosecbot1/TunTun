# ROOT caller and rollback-helper binding brief

STATUS: RELEASED by ROOT after plan16d6f77c and independent review6e9ae5ce (Spec/Quality PASS, fully read be2c70). Only the exclusive paths below are released. Runtime remains ROOT-only and held until frozen source approval.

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


## ROOT strict rollback helper

Create tests/fixtures/search_route_entry_rollback_domain.py exactly as:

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

Source preservation, review, source freeze and qualification follow Tasks 4–5 of frozen plan16d6f77c. No source execution before release.
