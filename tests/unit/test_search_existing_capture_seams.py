from __future__ import annotations

import asyncio
import inspect
import warnings
from types import CoroutineType, SimpleNamespace
from uuid import UUID

import pytest

from tests.fixtures import search_subject_capture as captures


class _StopBeforeNative(RuntimeError):
    pass


@pytest.fixture
def capture_model(monkeypatch):
    # Construction control models only. No engine, original, executor, native
    # privacy authority, process lease, real session or cleanup result exists.
    events = []
    epoch = UUID("00000000-0000-4000-8000-00000000ca01")
    clock = object()
    stop = _StopBeforeNative("modeled_original_entry_boundary")

    class ModelFactory:
        def __call__(self):
            events.append("original.allocate")
            return ModelOriginal()

    class ModelOriginal:
        async def __aenter__(self):
            events.append("original.enter")
            raise stop

        async def __aexit__(self, *args):
            raise AssertionError("failed entry must not invoke modeled exit")

    class ModelBridge:
        def __init__(self):
            self.clock = clock
            self.process_epoch = epoch
            self._slot = self._subject_preparation = self._subject_source = None

    class ModelPrivacy:
        def state_snapshot(self):
            return SimpleNamespace(process_epoch=epoch)

        def require_open(self):
            events.append("privacy.require_open")

    class ModelTracker:
        def __init__(self, authority):
            self.authority = authority

    class ModelAdmission:
        household_id = UUID("00000000-0000-4000-8000-00000000ca02")
        turn_id = UUID("00000000-0000-4000-8000-00000000ca03")
        context_session_id = UUID("00000000-0000-4000-8000-00000000ca04")
        one_turn_context = False

    class ModelCoordinator:
        def __init__(self, budget, reachy, selected_clock, *, privacy_authority, operations):
            events.append("coordinator.construct")
            self.budget, self.reachy, self.clock = budget, reachy, selected_clock
            self.privacy, self.operations = privacy_authority, operations

    class ModelSessions:
        def __init__(self, coordinator):
            events.append("sessions.construct")
            self.coordinator = coordinator

    monkeypatch.setattr(captures, "AsyncUnitOfWorkFactory", ModelFactory)
    monkeypatch.setattr(captures, "_SearchStatusBridge", ModelBridge)
    monkeypatch.setattr(captures, "PrivacyAuthorityStore", ModelPrivacy)
    monkeypatch.setattr(captures, "PrivacyOperationTracker", ModelTracker)
    monkeypatch.setattr(captures, "SessionAdmission", ModelAdmission)
    monkeypatch.setattr(captures, "TurnCoordinator", ModelCoordinator)
    monkeypatch.setattr(captures, "SessionManager", ModelSessions)
    monkeypatch.setattr(captures, "_CAPTURE_FIXTURE_CUSTODY", [])
    monkeypatch.setattr(captures, "task1_test_identity_keys", lambda: object())
    factory = ModelFactory()
    database = SimpleNamespace(factory=factory, additional_cleanup_errors=[])
    privacy = ModelPrivacy()
    values = dict(
        database=database,
        clock=clock,
        bridge=ModelBridge(),
        tracker=ModelTracker(privacy),
        admission=ModelAdmission(),
        originals=[],
        subject_id=UUID("00000000-0000-4000-8000-00000000ca05"),
        profile_source=object(),
        consent_evidence=object(),
        expected_display_label="Synthetic capture seam adult",
    )
    return SimpleNamespace(
        events=events,
        stop=stop,
        values=values,
        database=database,
        privacy=privacy,
        supplied_budget=[],
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("entry", ("legacy_prepare", "observed_prepare", "observed_context"))
async def test_existing_capture_preserves_budget_and_roots_before_setup(capture_model, entry):
    model = capture_model
    observed = []

    def observe(capture):
        model.events.append("capture.observe")
        assert [capture] == captures._CAPTURE_FIXTURE_CUSTODY
        assert capture.database is model.database
        assert capture.clock is model.values["clock"]
        assert capture.bridge is model.values["bridge"]
        assert capture.tracker is model.values["tracker"]
        assert capture.admission is model.values["admission"]
        assert capture.source_privacy is model.privacy
        assert capture.originals is model.values["originals"]
        assert capture.setup_originals == []
        assert capture.record is None and not capture.setup_complete
        assert "original.allocate" not in model.events
        coordinator = capture.sessions.coordinator
        assert coordinator.budget is model.supplied_budget
        assert coordinator.clock is model.values["clock"]
        assert coordinator.operations is model.values["tracker"]
        assert coordinator.privacy is model.privacy
        assert type(coordinator.reachy) is captures._Reachy
        observed.append(capture)

    kwargs = dict(model.values)
    if entry != "legacy_prepare":
        kwargs.update(budget=model.supplied_budget, on_capture=observe)
    with pytest.raises(_StopBeforeNative, match="modeled_original_entry_boundary") as raised:
        if entry == "observed_context":
            async with captures.existing_search_subject_capture(**kwargs):
                raise AssertionError("setup failure cannot yield a capture")
        else:
            await captures.prepare_existing_search_subject_capture(**kwargs)
    assert raised.value is model.stop
    assert len(captures._CAPTURE_FIXTURE_CUSTODY) == 1
    capture = captures._CAPTURE_FIXTURE_CUSTODY[0]
    assert capture.setup_error is model.stop
    assert model.database.additional_cleanup_errors == [model.stop]
    assert len(capture.setup_originals) == 1
    assert capture.finish_task is None and not capture.session_finished
    expected = ["privacy.require_open", "coordinator.construct", "sessions.construct"]
    if entry == "legacy_prepare":
        assert observed == []
        assert type(capture.sessions.coordinator.budget) is captures._Budget
    else:
        assert observed == [capture]
        expected.append("capture.observe")
    assert model.events == [*expected, "original.allocate", "original.enter"]


@pytest.mark.asyncio
async def test_existing_capture_observer_failure_is_sticky_before_original(capture_model):
    model = capture_model
    primary = RuntimeError("modeled_observer_failed")
    observed = []

    def fail(capture):
        assert [capture] == captures._CAPTURE_FIXTURE_CUSTODY
        observed.append(capture)
        raise primary

    with pytest.raises(RuntimeError, match="modeled_observer_failed") as raised:
        await captures.prepare_existing_search_subject_capture(
            **model.values, budget=model.supplied_budget, on_capture=fail
        )
    assert raised.value is primary
    assert observed == captures._CAPTURE_FIXTURE_CUSTODY
    assert len(observed) == 1
    capture = observed[0]
    assert capture.setup_error is primary
    assert capture.setup_originals == [] and capture.finish_task is None
    assert model.database.additional_cleanup_errors == [primary]
    assert model.events == ["privacy.require_open", "coordinator.construct", "sessions.construct"]


@pytest.mark.asyncio
async def test_existing_capture_requires_default_task_factory_before_construction(
    capture_model, monkeypatch
):
    model = capture_model
    observed = []
    loop = asyncio.get_running_loop()
    # Model only the getter's observation. Do not install or execute a task factory.
    with monkeypatch.context() as patch:
        patch.setattr(loop, "get_task_factory", lambda: object())
        with pytest.raises(RuntimeError, match="search_capture_default_task_factory_required"):
            await captures.prepare_existing_search_subject_capture(
                **model.values,
                budget=model.supplied_budget,
                on_capture=lambda capture: observed.append(capture),
            )
    assert observed == [] and model.events == []
    assert captures._CAPTURE_FIXTURE_CUSTODY == []
    assert model.database.additional_cleanup_errors == []


@pytest.mark.asyncio
async def test_existing_capture_rejects_observer_result_without_starting_setup(capture_model):
    model = capture_model
    with pytest.raises(TypeError, match="search_capture_observer_must_return_none") as raised:
        await captures.prepare_existing_search_subject_capture(
            **model.values, budget=model.supplied_budget, on_capture=lambda capture: object()
        )
    assert len(captures._CAPTURE_FIXTURE_CUSTODY) == 1
    capture = captures._CAPTURE_FIXTURE_CUSTODY[0]
    assert capture.setup_error is raised.value
    assert model.database.additional_cleanup_errors == [raised.value]
    assert capture.setup_originals == [] and capture.finish_task is None
    assert model.events == ["privacy.require_open", "coordinator.construct", "sessions.construct"]


@pytest.mark.asyncio
@pytest.mark.parametrize("invalid", ("noncallable", "async_function", "async_instance"))
async def test_existing_capture_rejects_invalid_callback_before_construction(
    capture_model, invalid
):
    model = capture_model
    executed = []

    async def async_observer(capture):
        executed.append(capture)

    class AsyncObserver:
        async def __call__(self, capture):
            executed.append(capture)

    if invalid == "noncallable":
        callback = object()
        reason = "search_capture_observer_callable_required"
    elif invalid == "async_function":
        callback = async_observer
        reason = "search_capture_synchronous_observer_required"
    else:
        callback = AsyncObserver()
        reason = "search_capture_synchronous_observer_required"
    with pytest.raises(TypeError, match=reason):
        await captures.prepare_existing_search_subject_capture(
            **model.values, budget=model.supplied_budget, on_capture=callback
        )
    assert executed == [] and model.events == []
    assert captures._CAPTURE_FIXTURE_CUSTODY == []
    assert model.database.additional_cleanup_errors == []


@pytest.mark.asyncio
async def test_existing_capture_discards_only_fresh_native_coroutine_without_running_it(
    capture_model, monkeypatch
):
    model = capture_model
    executed, returned, scheduling = [], [], []

    async def unused_body():
        executed.append("body ran")

    def returning_coroutine(capture):
        assert [capture] == captures._CAPTURE_FIXTURE_CUSTODY
        value = unused_body()
        assert type(value) is CoroutineType
        assert inspect.getcoroutinestate(value) == inspect.CORO_CREATED
        returned.append(value)
        return value

    def reject_scheduling(*args, **kwargs):
        scheduling.append((args, kwargs))
        raise AssertionError("observer result must never be scheduled")

    with warnings.catch_warnings(record=True) as observed_warnings:
        warnings.simplefilter("always", RuntimeWarning)
        with monkeypatch.context() as patch:
            patch.setattr(captures.asyncio, "create_task", reject_scheduling)
            with pytest.raises(
                TypeError, match="search_capture_observer_must_return_none"
            ) as raised:
                await captures.prepare_existing_search_subject_capture(
                    **model.values,
                    budget=model.supplied_budget,
                    on_capture=returning_coroutine,
                )
        assert len(returned) == 1
        # A CLOSED native coroutine cannot later emit an unawaited warning;
        # an empty warning list alone, while a coroutine is retained, cannot prove this.
        assert inspect.getcoroutinestate(returned[0]) == inspect.CORO_CLOSED
        assert not any(
            issubclass(item.category, RuntimeWarning) and "was never awaited" in str(item.message)
            for item in observed_warnings
        )
    assert executed == scheduling == []
    assert len(captures._CAPTURE_FIXTURE_CUSTODY) == 1
    capture = captures._CAPTURE_FIXTURE_CUSTODY[0]
    assert capture.setup_error is raised.value
    assert model.database.additional_cleanup_errors == [raised.value]
    assert capture.setup_originals == [] and capture.finish_task is None
    assert model.events == ["privacy.require_open", "coordinator.construct", "sessions.construct"]
