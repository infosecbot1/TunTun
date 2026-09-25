# Same-owner capture aggregate: finite no-native controls fragment

Source-only companion to sections 1–3 of `search-capture-aggregate-proposal.md`. This fragment proposes the complete `tests/unit/test_owner_search_capture_control.py` below. It reuses the existing process-custody `model` fixture verbatim: no new lease/native owner model, no engine, SQL original, executor, native privacy authority, process descriptor, live session admission, provider or hardware operation.

Eight definitions expand to sixteen cases: optional absent/unstarted 2; identity-sticky error 1; denied begin 1; started/setup-prefix/unsupported-record-or-slot failure 4; task semantics 1; wrong result 3; pending/cancelled/failed child 3; retained factory error observer 1. The semantic task graph is deliberately manufactured **unit input**, not a genuine SessionManager execution. Its successful result predicate must still fail the full lifecycle gate. The sole real positive and complete session/native proof remain in the aggregate author's accepted native witness.

The observer plumbing control constructs real but never-opened `SessionManager`/`TurnCoordinator` objects with `privacy_authority=None` and `operations=None`; it invokes no session method and uses no native tracker/privacy object. It tests only `_on_capture`'s observer installation and exact error retention, with a test-isolated capture registry. It does not claim that these incomplete modeled capture inputs pass `_require_bound` or session drainage.

No Python/import/runtime/native, Git, network or source edit occurred while preparing this fragment. ROOT owns application/collection/execution. The new implementation is imported inside the test body through `_implementation`, so an absent module is test-body setup RED, not a collection or product/runtime failure. The exact observed RED remains ROOT's evidence to record, not a promised runtime result.

## Complete proposed module

```python
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import UUID

import pytest
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.services.sessions.manager import SessionAdmission, SessionManager
from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator

from tests.fixtures import owner_lockout_custody as owner_custody
from tests.fixtures import search_subject_capture as capture_helpers
from tests.unit.test_search_process_custody_control import model  # noqa: F401

_TURN = UUID("00000000-0000-4000-8000-00000000cb01")


def _implementation():
    # Keep an absent implementation a test-body setup failure, not collection.
    from tests.fixtures import owner_search_capture as capture_custody

    return capture_custody


def _registered(model):
    capture_custody = _implementation()
    owner_custody.acquire_owner_search_inputs(model.custody)
    aggregate = capture_custody.register_owner_search_capture(model.custody)
    assert aggregate.custody is model.custody
    assert aggregate.process is model.custody["search"]
    assert aggregate.errors is model.custody["errors"]
    assert model.custody["search_capture"] is aggregate
    factory = model.install_runtime()
    owner_custody.bind_owner_search_inputs(model.custody, factory)
    return aggregate


def _semantic_aggregate(model):
    aggregate = _registered(model)
    aggregate.started = True
    aggregate.body_task = asyncio.current_task()
    aggregate.capture = SimpleNamespace(
        admission=SimpleNamespace(turn_id=_TURN), finish_task=None
    )
    return aggregate


async def _result(value, *, wait=None, error=None):
    if wait is not None:
        await wait.wait()
    if error is not None:
        raise error
    return value


@asynccontextmanager
async def _task_graph(aggregate, *, replacements=None, child_state=None, child_error=None):
    # Real asyncio Tasks with modeled values, not real session/capture evidence.
    # This graph deliberately contains no SQL/native/resource operation.
    turn = aggregate.capture.admission.turn_id
    values = {
        "outer": None,
        "manager:finish": True,
        "barrier": None,
        "background:reachy_safety": (True, ()),
        "background:reachy_attempt": SafetyReceipt(
            turn_id=turn,
            playback_stopped=True,
            motion_stopped=True,
            buffers_cleared=True,
        ),
        "background:tracked_task_join": (),
        "background:budget_reconciliation": (),
    }
    values.update({} if replacements is None else replacements)
    names = {
        "outer": "unit-capture-outer",
        "manager:finish": f"session_finish:{turn}",
        "barrier": f"outer_barrier:{turn}",
    }
    tasks = {}
    target_role = "background:reachy_attempt"
    wait = asyncio.Event() if child_state in {"pending", "cancelled"} else None
    try:
        for role, value in values.items():
            target = role == target_role and child_state is not None
            coroutine = _result(
                value,
                wait=wait if target else None,
                error=child_error if target and child_state == "failed" else None,
            )
            name = names.get(role, f"{role.removeprefix('background:')}:{turn}")
            try:
                task = asyncio.create_task(coroutine, name=name)
            except BaseException:
                coroutine.close()
                raise
            tasks[role] = task
            if role == "outer":
                aggregate.capture.finish_task = task
            aggregate._retain_task(task, role)
            if role == "background:budget_reconciliation":
                # Production retains this identical task through both seams.
                aggregate._retain_task(task, "reconciliation")
        if child_state == "cancelled":
            tasks[target_role].cancel()
        joinable = [
            task
            for role, task in tasks.items()
            if not (role == target_role and child_state == "pending")
        ]
        await asyncio.gather(*joinable, return_exceptions=True)
        yield tasks
    finally:
        # Join only these actual unit-owned tasks. This is not a substitute
        # session/native closer and cannot make the aggregate lifecycle pass.
        for task in tasks.values():
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks.values(), return_exceptions=True)


@pytest.mark.asyncio
@pytest.mark.parametrize("registered", (False, True))
async def test_capture_absent_or_never_started_preserves_the_existing_tail(model, registered):
    capture_custody = _implementation()
    owner_custody.acquire_owner_search_inputs(model.custody)
    aggregate = None
    if registered:
        aggregate = capture_custody.register_owner_search_capture(model.custody)
        assert aggregate.case is aggregate.view is None
        assert aggregate.started is aggregate.closed is False
        assert aggregate.tasks == aggregate.results == []
    factory = model.install_runtime()
    owner_custody.bind_owner_search_inputs(model.custody, factory)
    capture_custody.require_owner_search_capture_drained(model.custody)
    primary = RuntimeError("modeled_failure_before_capture_setup")
    await owner_custody.close_owner_custody(model.custody, primary)
    assert model.custody["primary"] is primary
    assert model.custody["errors"] == []
    assert model.events == [
        "lease.acquire",
        "main_engine.construct",
        "binding.construct",
        "factory.aclose",
        "engine.dispose",
        "patch.undo",
        "unlink:state.db",
        "unlink:state.db-wal",
        "unlink:state.db-shm",
        "lease.release",
    ]
    assert model.lease.registration.stage == "released"
    assert model.lease._held is False
    assert owner_custody.OWNER_LOCKOUT_CUSTODY == []
    if aggregate is not None:
        assert model.custody["search_capture"] is aggregate
        assert aggregate.started is aggregate.closed is False


@pytest.mark.asyncio
async def test_capture_remember_is_identity_sticky_and_preserves_primary(model):
    aggregate = _registered(model)
    fault = RuntimeError("modeled_capture_retained_error")
    aggregate._remember(fault)
    aggregate._remember(fault)
    assert aggregate.errors == [fault]
    primary = RuntimeError("modeled_body_primary")
    before = tuple(model.events)
    await owner_custody.close_owner_custody(model.custody, primary)
    assert model.custody["primary"] is primary
    assert tuple(model.events) == before
    assert model.custody["errors"][0] is fault
    assert [model.custody] == owner_custody.OWNER_LOCKOUT_CUSTODY
    assert model.lease._held is True
    assert "owner_fixture_cleanup_retained:RuntimeError" in primary.__notes__


@pytest.mark.asyncio
async def test_capture_denied_begin_retains_the_exact_error_without_tail_work(model):
    aggregate = _registered(model)
    before = tuple(model.events)
    with pytest.raises(RuntimeError, match="owner_fixture_search_capture_begin_unsupported") as raised:
        aggregate._deny_begin(object(), untrusted=object())
    assert aggregate.begin_error is raised.value
    assert aggregate.errors == [raised.value]
    await owner_custody.close_owner_custody(model.custody, raised.value)
    assert model.custody["primary"] is raised.value
    assert tuple(model.events) == before
    assert model.lease._held is True
    assert [model.custody] == owner_custody.OWNER_LOCKOUT_CUSTODY


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "failure", ("missing_terminal", "capture_observer", "capture_record", "bridge_slot")
)
async def test_started_capture_or_observer_failure_cannot_reach_the_native_tail(model, failure):
    capture_custody = _implementation()
    aggregate = _registered(model)
    aggregate.started = True
    before = tuple(model.events)
    if failure == "capture_observer":
        sentinel = object()
        with pytest.raises(RuntimeError, match="owner_fixture_search_capture_unproven") as raised:
            aggregate._on_capture(sentinel)
        assert aggregate.capture is sentinel
        assert aggregate.errors == [raised.value]
        assert aggregate.patch is aggregate.privacy is aggregate.tracker is None
        primary = raised.value
    elif failure in {"capture_record", "bridge_slot"}:
        # Modeled prohibited roots only: do not construct a record, slot,
        # native tracker, privacy authority or owned search operation.
        record = object() if failure == "capture_record" else None
        slot = object() if failure == "bridge_slot" else None
        aggregate.capture = SimpleNamespace(record=record)
        aggregate.bridge = SimpleNamespace(_slot=slot)
        with pytest.raises(RuntimeError, match="owner_fixture_search_capture_unproven") as raised:
            aggregate._require_capture_only()
        assert aggregate.capture.record is record
        assert aggregate.bridge._slot is slot
        primary = raised.value
    else:
        with pytest.raises(RuntimeError, match="owner_fixture_search_capture_cleanup_unproven") as raised:
            capture_custody.require_owner_search_capture_drained(model.custody)
        primary = raised.value
    await owner_custody.close_owner_custody(model.custody, primary)
    assert model.custody["primary"] is primary
    assert tuple(model.events) == before
    assert aggregate.closed is False
    assert model.lease._held is True
    assert [model.custody] == owner_custody.OWNER_LOCKOUT_CUSTODY


@pytest.mark.asyncio
async def test_capture_task_semantics_allow_the_same_budget_task_in_both_roles(model):
    capture_custody = _implementation()
    aggregate = _semantic_aggregate(model)
    async with _task_graph(aggregate) as tasks:
        aggregate._require_tasks()
        assert len(tasks) == 7
        assert len(aggregate.tasks) == len(aggregate.results) == 8
        budget = tasks["background:budget_reconciliation"]
        assert [role for task, role in aggregate.tasks if task is budget] == [
            "background:budget_reconciliation", "reconciliation"
        ]
        assert [(role, result) for task, role, result in aggregate.results if task is budget] == [
            ("background:budget_reconciliation", ()), ("reconciliation", ())
        ]
        assert all(task.done() and not task.cancelled() for task in tasks.values())
        assert aggregate.errors == []
        # This manufactured graph satisfies only task-result semantics. It is
        # deliberately not a real completed capture/session and must stay denied.
        with pytest.raises(RuntimeError, match="owner_fixture_search_capture_cleanup_unproven"):
            capture_custody.require_owner_search_capture_drained(model.custody)
        assert aggregate.closed is False


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("role", "wrong"),
    (
        ("manager:finish", False),
        ("background:reachy_safety", (True, ("modeled_prior_attempt_failure",))),
        ("background:budget_reconciliation", ("unexpected_settlement",)),
    ),
)
async def test_capture_rejects_wrong_or_recovered_failure_results(model, role, wrong):
    aggregate = _semantic_aggregate(model)
    async with _task_graph(aggregate, replacements={role: wrong}):
        with pytest.raises(RuntimeError, match="owner_fixture_search_capture_unproven"):
            aggregate._require_tasks()
        assert aggregate.closed is False


@pytest.mark.asyncio
@pytest.mark.parametrize("child_state", ("pending", "cancelled", "failed"))
async def test_capture_rejects_a_non_successful_retained_child(model, child_state):
    aggregate = _semantic_aggregate(model)
    fault = RuntimeError("modeled_reachy_attempt_failure")
    async with _task_graph(
        aggregate, child_state=child_state, child_error=fault
    ) as tasks:
        child = tasks["background:reachy_attempt"]
        if child_state == "failed":
            with pytest.raises(RuntimeError, match="modeled_reachy_attempt_failure") as raised:
                aggregate._require_tasks()
            assert raised.value is fault
        else:
            with pytest.raises(RuntimeError, match="owner_fixture_search_capture_child_pending"):
                aggregate._require_tasks()
            if child_state == "cancelled":
                assert child.cancelled()
            else:
                assert not child.done()
        assert aggregate.closed is False
    assert all(task.done() for task in tasks.values())


@pytest.mark.asyncio
async def test_capture_observer_retains_factory_error_despite_successful_task_values(
    model, monkeypatch
):
    aggregate = _registered(model)
    aggregate.started = True
    aggregate.body_task = asyncio.current_task()
    clock, budget, reachy = object(), object(), object()
    aggregate.case = SimpleNamespace(clock=clock, budget_guard=budget)
    aggregate.view = object()
    aggregate.bridge = object()
    # Pure constructor/observer plumbing: no tracker/privacy object, admission
    # open, SQL, budget method or Reachy method is executed in this control.
    coordinator = TurnCoordinator(budget, reachy, clock)
    sessions = SessionManager(coordinator)
    admission = SessionAdmission(
        UUID("00000000-0000-4000-8000-00000000cb02"),
        _TURN,
        UUID("00000000-0000-4000-8000-00000000cb03"),
        False,
    )
    capture = capture_helpers.CapturedSearchSubject(
        aggregate.view, clock, aggregate.bridge, None, sessions, admission, None, []
    )
    fault = RuntimeError("modeled_native_task_factory_failure")
    with monkeypatch.context() as patch:
        patch.setattr(capture_helpers, "_CAPTURE_FIXTURE_CUSTODY", [capture])
        aggregate.patch = patch
        aggregate._on_capture(capture)
        coordinator.health.record_task_factory_failure("session_finish", fault)
        assert aggregate.capture is capture
        assert aggregate.errors == [fault]
        assert coordinator.health.task_factory_failure_points == ("session_finish",)
        # Model successful child values after an observed factory failure. This
        # does not execute, simulate away or accept any native fallback cleanup.
        async with _task_graph(aggregate):
            with pytest.raises(RuntimeError, match="owner_fixture_search_capture_retained_error"):
                aggregate._require_tasks()
        assert aggregate.errors == [fault]
        assert sessions._active is None and sessions.inflight_operation_count == 0
        assert aggregate.closed is False
```

## Coverage and deliberate limits

- The existing `model` fixture continues to prove the exact ordinary mocked shutdown/unlink/release event order; it is not duplicated or presented as native observation.
- `_on_capture(object())` tests first-statement root retention and negative pre-observer validation. The health observer control separately uses real pure session/coordinator constructors to reach the installed callback and retain the exact original error; no fake completed session is used.
- The non-null record and non-null bridge slot cases exercise `_require_capture_only` directly and then prove the started aggregate cannot reach the modeled physical tail. Their sentinel objects are prohibited input, never manufactured successful ownership.
- `_require_tasks` is exercised against all eight required roles and exact task names. Its budget task appears in both legitimate roles. The role-positive control expressly fails the complete lifecycle gate.
- The pending/cancelled/failed matrix uses actual asyncio task terminal states. Its finally joins only unit-owned tasks; it does not call the aggregate closer or mark a failed lifecycle successful.
- The genuine native witness must still supply the real budget guard, actual open/admission/source and complete session/native terminal proof. This unit fragment covers none of those positives and starts no owned search operation.
