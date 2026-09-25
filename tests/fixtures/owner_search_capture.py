from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, field
from types import SimpleNamespace

import pytest
from tuntun_contracts.reachy import SafetyReceipt
from tuntun_core.services.budget.guard import BudgetGuard
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker, TurnBinding
from tuntun_core.services.search.status_writes import _SearchStatusBridge
from tuntun_core.services.sessions.manager import SessionAdmission, SessionManager
from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, TurnCoordinator

from tests.fixtures import owner_lockout_custody as owner_custody
from tests.fixtures import search_subject_capture as captures
from tests.identity_support import task1_test_identity_keys

_NATIVE_TASK = asyncio.Task


def _require(condition, reason="owner_fixture_search_capture_unproven"):
    if not condition:
        raise RuntimeError(reason)


def _default_tasks():
    _require(
        asyncio.get_running_loop().get_task_factory() is None,
        "owner_fixture_search_capture_default_task_factory_required",
    )


class _OuterTasks(list):
    def __init__(self, aggregate):
        super().__init__()
        self.aggregate = aggregate

    def append(self, task):
        # Preserve the actual returned child even if subsequent validation fails.
        super().append(task)
        self.aggregate._retain_task(task, "outer")


@dataclass(eq=False)
class OwnerSearchCapture:
    custody: dict
    process: dict
    errors: list
    case: object = None
    view: object = None
    started: bool = False
    body_task: object = None
    capture: object = None
    patch: object = None
    privacy: object = None
    tracker: object = None
    bridge: object = None
    binding: object = None
    closed: bool = False
    tasks: list = field(default_factory=list)
    results: list = field(default_factory=list)
    setup_error: object = None
    body_error: object = None
    begin_error: object = None

    def _remember(self, error):
        if not any(item is error for item in self.errors):
            self.errors.append(error)

    def _require_bound(self):
        owner_custody._require_owner_search_process_only(self.custody)
        case = self.case
        _require(case is not None and case.custody is self.custody)
        _require(self.custody.get("search_capture") is self)
        _require(self.process is self.custody["search"])
        _require(self.errors is self.custody["errors"])
        _require(case.phase == "search_capture_inputs")
        _require(case.search is self.process["view"])
        _require(case.search.uow_factory is case.factory is self.custody["factory"])
        _require(case.identity.uow_factory is case.factory)
        _require(case.services is case.identity.identity_services)
        _require(type(case.budget_guard) is BudgetGuard)
        _require(case.budget_guard._uow_factory is case.factory)
        _require(case.budget_guard._clock is case.clock)
        _require(self.view.factory is case.factory)
        _require(self.view.process_lease is case.search.lease)
        _require(self.view.process_epoch is case.search.epoch)
        _require(self.view.path == case.search.database == case.layout.database)
        _require(self.view.additional_cleanup_errors is self.errors)
        _require(type(self.view.additional_cleanup_tasks) is _OuterTasks)
        _require(self.view.additional_cleanup_tasks.aggregate is self)
        case.search.lease.require_held()

    def _deny_begin(self, *args, **kwargs):
        error = RuntimeError("owner_fixture_search_capture_begin_unsupported")
        if self.begin_error is None:
            self.begin_error = error
        self._remember(error)
        raise error

    def _require_capture_only(self):
        _require(self.begin_error is None)
        _require(self.bridge is not None and self.bridge._slot is None)
        _require(self.capture is not None and self.capture.record is None)

    def _retain_task(self, task, role):
        previous = [(item, label) for item, label in self.tasks if item is task]
        # Root before type/name/duplicate checks; rejection never discards a task.
        self.tasks.append((task, role))
        try:
            _default_tasks()
            _require(type(task) is _NATIVE_TASK)
            _require(task.get_loop() is asyncio.get_running_loop())
            _require(task is not self.body_task)
            if previous:
                _require(
                    len(previous) == 1
                    and previous[0][1] == "background:budget_reconciliation"
                    and role == "reconciliation"
                )
            turn = self.capture.admission.turn_id
            names = {
                "manager:finish": f"session_finish:{turn}",
                "barrier": f"outer_barrier:{turn}",
                "reconciliation": f"budget_reconciliation:{turn}",
            }
            if role.startswith("background:"):
                kind = role.removeprefix("background:")
                _require(
                    kind
                    in {
                        "reachy_safety",
                        "reachy_attempt",
                        "tracked_task_join",
                        "budget_reconciliation",
                    }
                )
                _require(task.get_name() == f"{kind}:{turn}")
            elif role == "outer":
                _require(self.capture.finish_task is task)
            else:
                _require(role in names and task.get_name() == names[role])
        except BaseException as error:
            self._remember(error)
            raise

    def _on_capture(self, capture):
        # First statement roots the exact helper object, even if installation fails.
        self.capture = capture
        try:
            _default_tasks()
            _require(type(capture) is captures.CapturedSearchSubject)
            _require(capture in captures._CAPTURE_FIXTURE_CUSTODY)
            _require(capture.database is self.view)
            _require(capture.clock is self.case.clock)
            _require(capture.bridge is self.bridge and capture.tracker is self.tracker)
            _require(capture.source_privacy is self.privacy)
            sessions = capture.sessions
            coordinator = sessions._coordinator
            _require(type(sessions) is SessionManager)
            _require(type(coordinator) is TurnCoordinator)
            _require(coordinator._budget is self.case.budget_guard)
            _require(coordinator._clock is self.case.clock)
            _require(coordinator.operations is self.tracker)
            _require(coordinator.privacy_authority is self.privacy)
            _require(not sessions._operations and not coordinator._cancelling)
            _require(not coordinator._background and not coordinator._reconciliation_tasks)
            _require(not coordinator._tasks and not coordinator._attempts)
            turn = capture.admission.turn_id
            spawn = sessions._spawn_operation
            barrier = coordinator._create_barrier
            reconciliation = coordinator._retain_reconciliation
            background = coordinator._retain_background
            factory_failure = coordinator.health.record_task_factory_failure
            barrier_failure = coordinator.health.record_barrier_exception

            def observe_spawn(selected_turn, kind, factory, *, name):
                try:
                    _default_tasks()
                    _require(selected_turn == turn and kind == "finish")
                    task = spawn(selected_turn, kind, factory, name=name)
                    self._retain_task(task, "manager:finish")
                    _require(sessions._operations[(selected_turn, kind)] is task)
                    return task
                except BaseException as error:
                    self._remember(error)
                    raise

            def observe_barrier(selected_turn, reason):
                try:
                    _default_tasks()
                    _require(selected_turn == turn and reason == "normal_finish")
                    task = barrier(selected_turn, reason)
                    self._retain_task(task, "barrier")
                    _require(coordinator._cancelling[selected_turn] is task)
                    return task
                except BaseException as error:
                    self._remember(error)
                    raise

            def observe_reconciliation(selected_turn, task):
                try:
                    _default_tasks()
                    _require(selected_turn == turn)
                    result = reconciliation(selected_turn, task)
                    self._retain_task(task, "reconciliation")
                    _require(result is task)
                    _require(task in coordinator._reconciliation_tasks[selected_turn])
                    return result
                except BaseException as error:
                    self._remember(error)
                    raise

            def observe_background(task):
                try:
                    _default_tasks()
                    result = background(task)
                    role = "background:" + task.get_name().split(":", 1)[0]
                    self._retain_task(task, role)
                    _require(result is task and task in coordinator._background)
                    return result
                except BaseException as error:
                    self._remember(error)
                    raise

            def observe_factory_failure(name, error):
                self._remember(error)
                factory_failure(name, error)

            def observe_barrier_failure(error):
                self._remember(error)
                barrier_failure(error)

            self.patch.setattr(sessions, "_spawn_operation", observe_spawn)
            self.patch.setattr(coordinator, "_create_barrier", observe_barrier)
            self.patch.setattr(coordinator, "_retain_reconciliation", observe_reconciliation)
            self.patch.setattr(coordinator, "_retain_background", observe_background)
            self.patch.setattr(
                coordinator.health, "record_task_factory_failure", observe_factory_failure
            )
            self.patch.setattr(
                coordinator.health, "record_barrier_exception", observe_barrier_failure
            )
        except BaseException as error:
            self._remember(error)
            raise

    def _require_tasks(self):
        roles = {role for _, role in self.tasks}
        _require(
            roles
            == {
                "outer",
                "manager:finish",
                "barrier",
                "reconciliation",
                "background:reachy_safety",
                "background:reachy_attempt",
                "background:tracked_task_join",
                "background:budget_reconciliation",
            }
        )
        turn = self.capture.admission.turn_id
        for task, role in self.tasks:
            _require(
                type(task) is _NATIVE_TASK and task.done() and not task.cancelled(),
                "owner_fixture_search_capture_child_pending",
            )
            result = task.result()
            self.results.append((task, role, result))
            if role in {"outer", "barrier"}:
                _require(result is None)
            elif role == "manager:finish":
                _require(result is True)
            elif role == "background:reachy_safety":
                _require(type(result) is tuple and len(result) == 2)
                _require(result[0] is True and type(result[1]) is tuple and result[1] == ())
            elif role == "background:reachy_attempt":
                _require(type(result) is SafetyReceipt)
                _require(result.turn_id == turn)
                _require(result.playback_stopped is True and result.motion_stopped is True)
                _require(result.buffers_cleared is True)
            else:
                _require(type(result) is tuple and result == ())
        _require(not self.errors, "owner_fixture_search_capture_retained_error")

    def _require_session_drained(self):
        self._require_bound()
        self._require_capture_only()
        self._require_tasks()
        capture = self.capture
        _require(capture.setup_complete and capture.session_finished and capture.body_released)
        _require(capture.setup_error is None and not capture.cleanup_errors)
        _require(self.setup_error is None and not self.errors)
        _require(capture not in captures._CAPTURE_FIXTURE_CUSTODY)
        _require(not any(item.database is self.view for item in captures._CAPTURE_FIXTURE_CUSTODY))
        _require(capture.bridge._subject_preparation is None)
        _require(capture.bridge._subject_source is capture.source)
        _require(capture.bridge._process_binding is self.case.search.binding)
        _require(capture.bridge.process_epoch is self.case.search.epoch)
        _require(capture.bridge.clock is self.case.clock)
        _require(capture.source._uow_factory is self.case.factory)
        _require(capture.source._profiles is self.case.services.profiles)
        _require(capture.source._consent_evidence is self.case.services.consent_evidence)
        _require(capture.source._clock is self.case.clock)
        _require(capture.source._status is capture.bridge)
        _require(capture.source._privacy_authority is self.privacy)
        sessions = capture.sessions
        coordinator = sessions._coordinator
        _require(capture.source._sessions is sessions and capture.provider._sessions is sessions)
        _require(coordinator._budget is self.case.budget_guard)
        _require(coordinator.operations is self.tracker is capture.tracker)
        _require(coordinator.privacy_authority is self.privacy is capture.source_privacy)
        _require(sessions._active is None and sessions.inflight_operation_count == 0)
        _require(not sessions._context_leases and not sessions._context_lease_sessions)
        _require(not sessions._ending_turns and not sessions._ending_context_sessions)
        _require(sessions._deferred is None and sessions._deferred_for_turn is None)
        context = capture.admission.context_session_id
        _require(context in sessions._ended_context_sessions)
        _require(context in sessions._notified_context_sessions)
        _require(coordinator.state is CoordinatorState.IDLE)
        _require(
            coordinator._active
            is coordinator._operation_binding
            is coordinator._operation_drain
            is None
        )
        _require(not coordinator._tasks and not coordinator._attempts)
        _require(not coordinator._cancelling and not coordinator._background)
        _require(not coordinator._reconciliation_tasks)
        _require(coordinator._safety_blocked_record is None)
        _require(not coordinator._process_restart_required)
        _require(not coordinator.health.safety_blocks)
        _require(not coordinator.health.detached_barrier_errors)
        _require(not coordinator.health.task_factory_failure_points)
        _require(type(self.binding) is TurnBinding and self.binding._tracker is self.tracker)
        _require(self.binding._turn == capture.admission.turn_id)
        _require(self.binding._household == capture.admission.household_id)
        _require(not any(state.binding is self.binding for state in self.tracker._turns.values()))
        _require(
            not any(
                entry.lease._binding is self.binding for entry in self.tracker._entries.values()
            )
        )
        _require(self.tracker._fault is None)
        # retire_turn itself requires its genuine TurnDrain before removal. The
        # actual barrier success plus exact retained binding absence proves this
        # path; calling require_drained after retirement would be an invalid API.
        factory = self.case.factory
        _require(not factory._closing and not factory._closed)
        _require(not factory.terminal_cleanup_quarantined)
        _require(factory._publisher_quarantine is None and factory._active_owner is None)
        _require(not factory._transaction_lock.locked())
        owner_custody.require_owner_observation(self.custody)


def register_owner_search_capture(custody):
    owner_custody._require_owner_search_held(custody)
    _require(custody.get("search") is not None and custody.get("search_capture") is None)
    _require(custody["engine"] is None and custody["factory"] is None)
    aggregate = OwnerSearchCapture(custody, custody["search"], custody["errors"])
    custody["search_capture"] = aggregate
    return aggregate


def bind_owner_search_capture(custody, case):
    aggregate = custody["search_capture"]
    _require(type(aggregate) is OwnerSearchCapture)
    _require(aggregate.case is None and aggregate.view is None and not aggregate.started)
    aggregate.case = case
    aggregate.view = SimpleNamespace(
        factory=case.factory,
        path=case.search.database,
        process_lease=case.search.lease,
        process_epoch=case.search.epoch,
        additional_cleanup_tasks=_OuterTasks(aggregate),
        additional_cleanup_errors=custody["errors"],
    )
    aggregate._require_bound()
    return aggregate


@asynccontextmanager
async def owner_search_subject_capture(case, *, admission, subject_id, expected_display_label):
    aggregate = case.search_capture
    aggregate._require_bound()
    _default_tasks()
    _require(not aggregate.started and type(admission) is SessionAdmission)
    _require(not admission.one_turn_context)
    _require(admission.household_id == case.household_id)
    # Existing helper deliberately uses deterministic fixture keys internally.
    _require(case.keys == task1_test_identity_keys())
    aggregate.started = True
    aggregate.body_task = asyncio.current_task()
    try:
        aggregate.patch = pytest.MonkeyPatch()
        aggregate.privacy = PrivacyAuthorityStore(case.search.epoch)
        # Explicit synthetic fixture-open input, not evidence of human/owner auth.
        aggregate.privacy.reopen_after_verified_owner(
            aggregate.privacy.observe_closed_for_verified_owner()
        )
        aggregate.tracker = PrivacyOperationTracker(aggregate.privacy)
        aggregate.bridge = _SearchStatusBridge(process_epoch=case.search.epoch, clock=case.clock)
        aggregate.bridge._configure_process_binding(case.search.binding)
        aggregate.patch.setattr(aggregate.bridge, "_begin", aggregate._deny_begin)
        capture = await captures.prepare_existing_search_subject_capture(
            database=aggregate.view,
            clock=case.clock,
            bridge=aggregate.bridge,
            tracker=aggregate.tracker,
            admission=admission,
            originals=[],
            subject_id=subject_id,
            profile_source=case.services.profiles,
            consent_evidence=case.services.consent_evidence,
            expected_display_label=expected_display_label,
            budget=case.budget_guard,
            on_capture=aggregate._on_capture,
        )
        _require(capture is aggregate.capture)
        aggregate.binding = capture.sessions._coordinator._operation_binding
        _require(type(aggregate.binding) is TurnBinding)
        _require(aggregate.binding._tracker is aggregate.tracker)
        _require(aggregate.binding._turn == admission.turn_id)
        aggregate._require_capture_only()
    except BaseException as error:
        aggregate.setup_error = error
        aggregate._remember(error)
        # Failed setup has no inferred cleanup path. Keep the patch, capture,
        # exact errors and partially constructed resources under owner custody.
        raise
    primary = None
    try:
        yield capture
    except BaseException as error:
        primary = aggregate.body_error = error
        raise
    finally:
        try:
            aggregate._require_capture_only()
            _default_tasks()
            await captures.close_search_subject_capture(capture, record=None, primary=primary)
            aggregate._require_session_drained()
            aggregate.closed = True
        except BaseException as cleanup:
            aggregate._remember(cleanup)
            if primary is None:
                raise
            with suppress(BaseException):
                BaseException.add_note(
                    primary, f"owner_search_capture_cleanup_retained:{type(cleanup).__name__}"
                )


def require_owner_search_capture_drained(custody):
    aggregate = custody.get("search_capture")
    if aggregate is None:
        return
    _require(type(aggregate) is OwnerSearchCapture)
    _require(aggregate.custody is custody and aggregate.errors is custody["errors"])
    _require(aggregate.process is custody["search"])
    if not aggregate.started:
        # Pure optional view/binding setup creates no capture/session resources.
        _require(not aggregate.errors)
        _require(
            all(
                value is None
                for value in (
                    aggregate.body_task,
                    aggregate.capture,
                    aggregate.patch,
                    aggregate.privacy,
                    aggregate.tracker,
                    aggregate.bridge,
                    aggregate.binding,
                    aggregate.setup_error,
                    aggregate.body_error,
                    aggregate.begin_error,
                )
            )
        )
        _require(not aggregate.tasks and not aggregate.results and not aggregate.closed)
        return
    _require(aggregate.closed, "owner_fixture_search_capture_cleanup_unproven")
    _require(
        type(aggregate.body_task) is _NATIVE_TASK and aggregate.body_task.done(),
        "owner_fixture_search_capture_body_pending",
    )
    # The canonical body may have failed/cancelled after a genuinely drained
    # context. Its primary remains owned by the canonical caller, not rewritten
    # into a cleanup failure; retrieve without mistaking it for child success.
    if not aggregate.body_task.cancelled():
        aggregate.body_task.exception()
    aggregate._require_session_drained()
