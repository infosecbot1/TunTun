# Same-owner capture aggregate — complete Slice 2 proposal

> **For agentic workers:** ROOT reviews and applies this coherent slice using the existing plan/review workflow. This artifact is source-only: no Python, import, test, native acquisition, phase enablement, Git, network or cleanup was performed by its author.

**Goal:** One opt-in accepted capture-only session, using the existing custody's process lease, engine, factory, identity services and actual budget reconciliation, with a proof-only gate before the unchanged native finalizer.

**Architecture:** Retain the aggregate before the main engine, bind its narrow view after the existing identity-base setup, root the actual capture synchronously before setup awaits, and retain all actual cleanup tasks independently of their live registries. The aggregate never closes a factory, engine or lease. The existing capture closer owns the actual session finish. The existing owner closer remains the sole physical shutdown/unlink/release path.

**Tech stack:** Existing pytest fixtures and observers, actual SessionManager/TurnCoordinator/privacy tracker/production subject source/BudgetGuard. No production changes or new dependency.

Controlling inputs are `search-capture-native-plan-proposal.md` Slice 2 and `post-process-search-next-review.md`. Slice 1 is now applied (helper `e7c013a6…`); this proposal uses only its final `budget` and strict synchronous `on_capture` seams. The original interrupted-search singleton, audit-backed terminal producer and unanswered Gate B decisions remain outside this slice and still required. Synthetic upstream identity and the existing synthetic Reachy stop port are explicit fixture inputs, not human authentication or physical robot-safety evidence.

Read-only source baseline pins for application/preservation: owner custody `8a268925bfef967a7727cdd7ecd91d3a16d27f44b39c19f38adb4e7e41993c24`; owner support `36a20b9eafd9ed23ba1d3be7624cd6ed7e742bf94ee843c08ed39c405cbb9d6f`; existing capture helper `e7c013a69460c23d07b1c2130c50ab1a07a93ce02f683fef2945c3509d3cc4a3`; session manager `948947986f587554d976ecf250d420eefb868cf59962375586a3244fb57d088d`; coordinator `977cae8403194e49e468a768d26f6350679a02a206b483216e89318be18bd04f`; actual budget guard `382f226cfd4f60876a69166e6d5c75cf380c9fcf79464fa2f546c29db9138bb1`. Only the first two receive the explicit opt-in integration hunks below. The other four remain unchanged.

## 1. New `tests/fixtures/owner_search_capture.py` (complete module)

```python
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
                _require(kind in {
                    "reachy_safety", "reachy_attempt", "tracked_task_join",
                    "budget_reconciliation",
                })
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
        _require(roles == {
            "outer", "manager:finish", "barrier", "reconciliation",
            "background:reachy_safety", "background:reachy_attempt",
            "background:tracked_task_join", "background:budget_reconciliation",
        })
        turn = self.capture.admission.turn_id
        for task, role in self.tasks:
            _require(type(task) is _NATIVE_TASK and task.done() and not task.cancelled(),
                     "owner_fixture_search_capture_child_pending")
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
        _require(capture.source._consent_evidence is self.case.services.consents)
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
        _require(not any(
            entry.lease._binding is self.binding for entry in self.tracker._entries.values()
        ))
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
            consent_evidence=case.services.consents,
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
        _require(all(value is None for value in (
            aggregate.body_task, aggregate.capture, aggregate.patch, aggregate.privacy,
            aggregate.tracker, aggregate.bridge, aggregate.binding, aggregate.setup_error,
            aggregate.body_error, aggregate.begin_error,
        )))
        _require(not aggregate.tasks and not aggregate.results and not aggregate.closed)
        return
    _require(aggregate.closed, "owner_fixture_search_capture_cleanup_unproven")
    _require(type(aggregate.body_task) is _NATIVE_TASK and aggregate.body_task.done(),
             "owner_fixture_search_capture_body_pending")
    # The canonical body may have failed/cancelled after a genuinely drained
    # context. Its primary remains owned by the canonical caller, not rewritten
    # into a cleanup failure; retrieve without mistaking it for child success.
    if not aggregate.body_task.cancelled():
        aggregate.body_task.exception()
    aggregate._require_session_drained()
```

The successful path retains seven unique native tasks under eight role references in current source because reconciliation is also a background child. This is a source prediction, not a hard-coded count or an observed result. An attempt failure followed by a successful retry remains rejected by the structured safety result. A factory failure followed by a native fallback remains rejected by the exact retained exception. The `_begin` tripwire is a supported-use contract, not a sandbox against arbitrary test mutation or a claim to undo an external operation lease.

All aggregate patches are on its own single-use bridge/session/coordinator/health instances, never a class or global task factory. They deliberately remain installed and rooted through the final custody proof, including the `_begin` tripwire after inner context exit. They need no restoration for unrelated objects; the aggregate and its instance-only observer graph remain owned until ordinary custody removal. The existing global native-observation patch's `undo()` remains solely in the unchanged finalizer tail.

## 2. Exact integration patch (apply together with the module and both test modules)

```diff
*** Begin Patch
*** Update File: tests/fixtures/owner_lockout_custody.py
@@
     try:
         _require_owner_search_process_only(custody)
+        if custody.get("search_capture") is not None:
+            from tests.fixtures.owner_search_capture import require_owner_search_capture_drained
+
+            require_owner_search_capture_drained(custody)
         require_owner_observation(custody)
*** Update File: tests/owner_lockout_support.py
@@
-        if getattr(request, "param", "pending_action") == "search_identity_inputs":
+        if getattr(request, "param", "pending_action") in {
+            "search_identity_inputs", "search_capture_inputs",
+        }:
             acquire_owner_search_inputs(custody)
+            if request.param == "search_capture_inputs":
+                from tests.fixtures.owner_search_capture import register_owner_search_capture
+
+                register_owner_search_capture(custody)
         engine = create_sqlcipher_engine(path, KEY)
@@
             "identity_base",
             "search_identity_inputs",
+            "search_capture_inputs",
             "identity_services_only_inputs",
@@
         if getattr(request, "param", "pending_action") in {
             "identity_base",
             "search_identity_inputs",
+            "search_capture_inputs",
         }:
@@
-            if getattr(request, "param", "pending_action") == "search_identity_inputs":
-                base.phase = "search_identity_inputs"
+            if getattr(request, "param", "pending_action") in {
+                "search_identity_inputs", "search_capture_inputs",
+            }:
+                base.phase = request.param
                 base.search = bind_owner_search_inputs(custody, factory)
+                if request.param == "search_capture_inputs":
+                    from tests.fixtures.owner_search_capture import bind_owner_search_capture
+
+                    base.search_capture = bind_owner_search_capture(custody, base)
             yield base
*** End Patch
```

The first hunk is uniquely within `close_owner_custody`. Its process check, native observation, factory close, engine dispose, observer undo, exact unlink while held, lease release, retained primary and final custody removal remain unchanged. Existing process-only payload and early `factory` rejection remain unchanged. Neither the new view nor the new gate performs cleanup or retries a failed capture. Registration/import/pure binding failure is handled by the existing partial-setup tail if no capture resource was started; once started, missing proof blocks the tail.

## 3. New accepted native witness (complete module)

`tests/integration/storage/test_owner_search_capture_accepted.py`:

```python
from __future__ import annotations

from uuid import UUID

import pytest
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.sessions.manager import SessionAdmission
from tuntun_core.services.storage_time import utc_storage

from tests import owner_lockout_support as lockout_support
from tests.fixtures.owner_lockout_custody import require_owner_observation
from tests.fixtures.owner_search_capture import (
    owner_search_subject_capture,
    require_owner_search_capture_drained,
)

pytest_plugins = ("tests.owner_lockout_support",)


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["search_capture_inputs"], indirect=True)
async def test_owner_search_capture_uses_one_custody_and_drains_real_session(lockout_case):
    case = lockout_case
    adult = UUID("00000000-0000-4000-8000-00000000cc01")
    turn = UUID("00000000-0000-4000-8000-00000000cc02")
    context = UUID("00000000-0000-4000-8000-00000000cc03")
    label = "Synthetic same-owner search adult"

    async def exercise():
        assert case.phase == "search_capture_inputs"
        encrypted = ProfileCrypto(
            case.keys.profile.root_key, key_id=case.keys.profile.key_id
        ).seal_display_label(case.household_id, adult, 1, label)
        now = utc_storage(case.clock.now())

        def seed(tx):
            tx.exec_driver_sql(
                "INSERT INTO subjects "
                "(id,household_id,guardian_id,guardian_generation,profile_class,"
                "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,"
                "active,authority_generation,version,next_reenrollment_reminder_at,"
                "created_at,updated_at,revoked_at) "
                "VALUES (?,?,NULL,0,'adult',?,NULL,?,1,1,1,NULL,?,?,NULL)",
                (str(adult), str(case.household_id), encrypted, b"[]", now, now),
            )

        def snapshot(tx):
            return (
                tuple(tx.exec_driver_sql(
                    "SELECT subject_id,owner_generation FROM current_owner_authority "
                    "WHERE household_id=?", (str(case.household_id),)
                ).one()),
                tuple(tx.exec_driver_sql(
                    "SELECT active,authority_generation,version FROM subjects WHERE id=?",
                    (str(case.owner_subject_id),),
                ).one()),
                tuple(tx.exec_driver_sql(
                    "SELECT (SELECT count(*) FROM owner_lockout_runs),"
                    "(SELECT count(*) FROM owner_lockout_qualifications),"
                    "(SELECT count(*) FROM budget_reservations),"
                    "(SELECT count(*) FROM provider_calls),"
                    "(SELECT count(*) FROM search_status_current)"
                ).one()),
            )

        await lockout_support._canonical_sql(case.factory, seed, commit=True)
        before = await lockout_support._canonical_sql(case.factory, snapshot)
        assert before == ((str(case.owner_subject_id), 1), (1, 1, 1), (0, 0, 0, 0, 0))
        admission = SessionAdmission(
            case.household_id, turn, context_session_id=context, one_turn_context=False
        )
        async with owner_search_subject_capture(
            case, admission=admission, subject_id=adult, expected_display_label=label
        ) as capture:
            aggregate = case.search_capture
            assert aggregate.capture is capture
            assert capture.admission == admission
            assert capture.subject.subject_id == adult
            assert capture.subject.profile_class is ProfileClass.ADULT
            assert capture.subject.subject_authority_generation == 1
            assert capture.subject.context_session_id == context
            assert capture.source._identity.calls == 1
            assert capture.source._uow_factory is case.factory
            assert capture.source._profiles is case.services.profiles
            assert capture.source._consent_evidence is case.services.consents
            assert capture.source._privacy_authority is aggregate.privacy
            assert capture.bridge._process_binding is case.search.binding
            assert aggregate.privacy.state_snapshot().process_epoch == case.search.epoch
            assert capture.sessions._coordinator._budget is case.budget_guard
            assert capture.record is None and capture.bridge._slot is None
            assert aggregate.begin_error is None
            assert await lockout_support._canonical_sql(case.factory, snapshot) == before
        assert case.search_capture.closed
        case.search_capture._require_session_drained()
        assert await lockout_support._canonical_sql(case.factory, snapshot) == before
        require_owner_observation(case.custody)
        case.search.lease.require_held()

    await lockout_support._canonical_await(case.factory, exercise())
    # The actual body task is now terminal; never self-join or require that fact
    # inside the context it owns. The fixture still owns the later physical tail.
    require_owner_search_capture_drained(case.custody)
    assert not case.custody["errors"]
    case.search.lease.require_held()
```

No label/profile object crosses a SQL worker boundary. The only returned SQL data are exact nested tuples/scalars. No record, operation handoff, status permit, reservation, route issue, provider call or fabricated terminal result is used. The real no-reservation BudgetGuard reconciliation still opens/rolls back a same-factory original in its child task; ordinary custody observes and proves that original as well as setup/profile originals.

## 4. No-native finite controls

`tests/unit/test_owner_search_capture_control.py` (complete module):

Eight definitions / sixteen cases: absent or unstarted 2; sticky error 1; denied begin 1; missing terminal, observer-prefix failure, non-null record or slot 4; valid modeled task semantics 1; incorrect structured results 3; pending/cancelled/failed child 3; retained original factory error despite successful modeled task values 1. These are finite control predicates, never native lifecycle positives. They reuse the existing process-control model; the only actual constructors used for observer plumbing are unopened SessionManager/TurnCoordinator with no privacy authority or tracker. The lazy implementation import keeps an absent module inside the test body.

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

The manufactured task graph must still fail the complete lifecycle gate. Its seven task/eight reference counts describe that fixed unit input, not a generic lifecycle count requirement. Only the native witness can prove actual admission, context completion, budget reconciliation and physical original drainage.

## ROOT-only execution and evidence sequence

1. Apply the complete new control module only and record genuine missing-API RED; a collection/import failure is separate evidence, not the intended RED.
2. Review and apply all modules/integration hunks coherently. Run only the finite no-native controls plus existing process/Slice 1 controls first. Do not infer native cleanup from models.
3. Run exactly the one new accepted native witness, alone, under the established 180-second/512-MiB launcher. Capture the terminal fixture outcome, not just a body assertion. Do not retry or clear retained/quarantined native state after uncertain termination.
4. ROOT chooses the relevant frozen-source regression selection and records exact selectors, terminal handles, nonoverlap, pins and static evidence. Existing Slice 1/process/other-phase controls are compatibility evidence; do not add their historical counts to fresh results.
5. Independently reconstruct custody/support: only the explicit optional gate/phase hunks may differ. Existing finalizer tail, process-only view, legacy helpers and production remain byte-identical except separately recorded formatter changes. No whole-suite, home/device, complete-search or Gate B acceptance follows.

## Status

The exact aggregate, optional gate/phase patch, finite sixteen-control module and one genuine native witness are now complete together and ready for independent review, not automatic application. All code remains unexecuted. No native positive is claimed. The full interrupted revocation singleton and genuine audit-backed interruption producer remain outstanding.
