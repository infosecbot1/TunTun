from __future__ import annotations

import asyncio
from contextlib import contextmanager
from uuid import uuid4

import pytest
from tuntun_core.services.privacy.operation_lifetime import PrivacyOperationTracker, TurnDrain
from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, SafetyBlockedError

from tests.integration.test_provider_operation_drain import _composition, _event


@contextmanager
def _close_task_factory(eager: bool):
    loop = asyncio.get_running_loop()
    previous = loop.get_task_factory()
    loop.set_task_factory(asyncio.eager_task_factory if eager else None)
    try:
        yield
    finally:
        loop.set_task_factory(previous)


@pytest.mark.parametrize("eager", (False, True))
@pytest.mark.parametrize("future_close", (False, True))
@pytest.mark.parametrize("error_type", (SystemExit, KeyboardInterrupt))
def test_execution_phase_scalar_close_stays_inside_runner(
    eager: bool, future_close: bool, error_type: type[BaseException]
) -> None:
    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase

    error = error_type("synthetic scalar close")
    progress: list[str] = []

    async def caller() -> None:
        tracker, budget, reachy, coordinator, sessions = _composition()
        household, turn = uuid4(), uuid4()
        await sessions.open(household, turn)
        binding = tracker.require_active_turn(household_id=household, turn_id=turn)
        phase = PttExecutionPhase(
            tracker=tracker,
            binding=binding,
            register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
        )

        async def coroutine_close() -> None:
            raise error

        source = asyncio.get_running_loop().create_future()

        def original_future_close():
            asyncio.get_running_loop().call_soon(source.set_exception, error)
            return source

        phase.install_transport(original_future_close if future_close else coroutine_close)
        phase.ready()
        phase.begin_execution()
        with _close_task_factory(eager):
            report = await phase.close_execution()
        assert report.error is error
        assert not report.complete and report.cancellation is None
        assert phase.require_closed() is report
        assert await phase.close_execution() is report
        assert tracker._fault is not None and not tracker._entries
        progress.append("report")
        with pytest.raises(SafetyBlockedError):
            await sessions.cancel(turn, "cancel")
        assert reachy.stopped_turns == [turn]
        assert not budget.reconciliations
        assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
        progress.append("remaining caller cleanup")

    escaped = None
    try:
        asyncio.run(caller())
    except BaseException as caught:
        escaped = caught
    assert escaped is None, f"close escaped asyncio.run: {escaped!r}; progress={progress}"
    assert progress == ["report", "remaining caller cleanup"]


@pytest.mark.asyncio
@pytest.mark.parametrize("creation_cancelled", (False, True))
async def test_execution_phase_note_hook_cannot_replace_creation_error(
    creation_cancelled: bool,
) -> None:
    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase

    hook_calls: list[str] = []

    class CreationError(RuntimeError):
        def add_note(self, note: str) -> None:
            hook_calls.append(note)
            raise RuntimeError("synthetic note hook failure")

    class CreationCancelled(asyncio.CancelledError):
        def add_note(self, note: str) -> None:
            hook_calls.append(note)
            raise RuntimeError("synthetic note hook failure")

    tracker, budget, reachy, coordinator, sessions = _composition()
    household, turn = uuid4(), uuid4()
    await sessions.open(household, turn)
    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
    phase = PttExecutionPhase(
        tracker=tracker,
        binding=binding,
        register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
    )
    error = CreationCancelled("creation cancelled") if creation_cancelled else CreationError()
    fallback_error = RuntimeError("synthetic fallback failure")
    owners = []
    creations = []

    async def close() -> None:
        owners.append(asyncio.current_task())
        raise fallback_error

    def reject(loop, coroutine, **kwargs):
        creations.append(coroutine)
        raise error

    phase.install_transport(close)
    loop = asyncio.get_running_loop()
    previous = loop.get_task_factory()
    loop.set_task_factory(reject)
    try:
        report = await phase.close_execution()
    finally:
        loop.set_task_factory(previous)
    assert not hook_calls
    assert report.error is error and not report.complete
    assert report.cancellation is (error if creation_cancelled else None)
    assert phase.require_closed() is report
    assert await phase.close_execution() is report
    assert owners == [asyncio.current_task()]
    assert len(creations) == 1 and creations[0].cr_frame is None
    assert tracker._fault is not None and not tracker._entries
    with pytest.raises(SafetyBlockedError):
        await sessions.cancel(turn, "cancel")
    assert reachy.stopped_turns == [turn]
    assert not budget.reconciliations
    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED


@pytest.mark.asyncio
async def test_cleanup_registration_runs_after_reachy_before_tracked_cancel() -> None:
    tracker, budget, reachy, coordinator, sessions = _composition()
    household, turn = uuid4(), uuid4()
    await sessions.open(household, turn)
    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
    lease = tracker.enter(binding)
    started, cancelled, requested = asyncio.Event(), asyncio.Event(), asyncio.Event()
    observations: list[tuple[bool, bool, float]] = []

    async def child() -> None:
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()

    def request(triggered_at: float) -> None:
        observations.append((reachy.stopped_turns == [turn], cancelled.is_set(), triggered_at))
        requested.set()

    registration = sessions.register_ptt_cleanup(binding, request)
    tracked = asyncio.create_task(child())
    coordinator.track_task(turn, tracked)
    completion = None
    try:
        await _event(started)
        completion = asyncio.create_task(sessions.cancel(turn, "privacy"))
        await _event(requested)
        assert observations[0][:2] == (True, False)
        assert len(observations) == 1
        assert observations[0][2] <= asyncio.get_running_loop().time()
        assert not budget.reconciliations
        assert registration.dispose() is True
        assert registration.dispose() is True
        lease.finish_body()
        await completion
        assert coordinator.state is CoordinatorState.IDLE
        assert len(budget.reconciliations) == 1
    finally:
        registration.dispose()
        lease.finish_body()
        tracked.cancel()
        async with asyncio.timeout(5):
            await asyncio.gather(
                tracked, *(() if completion is None else (completion,)), return_exceptions=True
            )


@pytest.mark.asyncio
async def test_cleanup_registration_disposed_before_normal_finish_is_not_called() -> None:
    tracker, budget, _, coordinator, sessions = _composition()
    household, turn = uuid4(), uuid4()
    await sessions.open(household, turn)
    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
    requested: list[float] = []
    registration = sessions.register_ptt_cleanup(binding, requested.append)
    assert registration.binding is binding
    assert registration.turn_id == turn
    assert registration.dispose() is False
    assert await sessions.finish(turn)
    assert not requested
    assert coordinator.state is CoordinatorState.IDLE
    assert len(budget.reconciliations) == 1
    assert registration.dispose() is False


@pytest.mark.asyncio
async def test_cleanup_registration_rejects_foreign_duplicate_and_stale_binding() -> None:
    tracker, _, _, _, sessions = _composition()
    household, turn = uuid4(), uuid4()
    await sessions.open(household, turn)
    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
    foreign = PrivacyOperationTracker(None).admit_turn(
        household_id=household, turn_id=turn, permit=None
    )
    with pytest.raises(RuntimeError, match="ptt_cleanup_binding"):
        sessions.register_ptt_cleanup(foreign, lambda _: None)
    old = sessions.register_ptt_cleanup(binding, lambda _: None)
    with pytest.raises(RuntimeError, match="ptt_cleanup_registered"):
        sessions.register_ptt_cleanup(binding, lambda _: None)
    old.dispose()
    requested: list[float] = []
    current = sessions.register_ptt_cleanup(binding, requested.append)
    old.dispose()
    await sessions.cancel(turn, "privacy")
    assert len(requested) == 1
    assert current.dispose() is True
    with pytest.raises(RuntimeError, match="ptt_cleanup_binding"):
        sessions.register_ptt_cleanup(binding, lambda _: None)


@pytest.mark.asyncio
async def test_cleanup_registration_failure_preserves_safety_but_blocks_budget() -> None:
    tracker, budget, reachy, coordinator, sessions = _composition()
    household, turn = uuid4(), uuid4()
    await sessions.open(household, turn)
    binding = tracker.require_active_turn(household_id=household, turn_id=turn)

    def request(_: float) -> None:
        raise RuntimeError("synthetic cleanup request failure")

    registration = sessions.register_ptt_cleanup(binding, request)
    with pytest.raises(SafetyBlockedError):
        await sessions.cancel(turn, "privacy")
    assert reachy.stopped_turns == [turn]
    assert not budget.reconciliations
    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
    assert tracker._fault is not None
    assert "ptt_cleanup:request_failed" in coordinator.safety_blocked_record.failure_codes
    assert registration.dispose() is True


@pytest.mark.asyncio
async def test_cleanup_registration_sealed_before_disposal_never_replays() -> None:
    tracker, _, _, _, sessions = _composition()
    household, turn = uuid4(), uuid4()
    await sessions.open(household, turn)
    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
    requested: list[float] = []
    registration = sessions.register_ptt_cleanup(binding, requested.append)
    completion = asyncio.create_task(sessions.cancel(turn, "privacy"))
    await _event(sessions._coordinator.cancel_started)
    assert registration.dispose() is True
    with pytest.raises(RuntimeError):
        sessions.register_ptt_cleanup(binding, requested.append)
    await completion
    assert not requested


@pytest.mark.asyncio
async def test_execution_phase_holds_real_session_until_transport_close() -> None:
    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase

    tracker, budget, _, coordinator, sessions = _composition()
    household, turn = uuid4(), uuid4()
    await sessions.open(household, turn)
    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
    phase = PttExecutionPhase(
        tracker=tracker,
        binding=binding,
        register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
    )
    entered, release = asyncio.Event(), asyncio.Event()
    close_calls = 0

    async def close() -> None:
        nonlocal close_calls
        close_calls += 1
        entered.set()
        await release.wait()

    phase.install_transport(close)
    phase.ready()
    phase.begin_execution()

    async def cancel_while_closing() -> None:
        await _event(entered)
        cancelling = asyncio.create_task(sessions.cancel(turn, "privacy"))
        try:
            await _event(coordinator.cancel_started)
            assert not budget.reconciliations
            assert not cancelling.done()
        finally:
            release.set()
        await cancelling

    cancelling = asyncio.create_task(cancel_while_closing())
    try:
        report = await phase.close_execution()
        await cancelling
        assert report.complete and report.seal_requested
        assert report.error is None and report.cancellation is None
        assert phase.require_closed() is report
        assert await phase.close_execution() is report
        assert close_calls == 1
        assert len(budget.reconciliations) == 1
        assert coordinator.state is CoordinatorState.IDLE
    finally:
        release.set()
        await asyncio.gather(cancelling, return_exceptions=True)


@pytest.mark.asyncio
async def test_execution_phase_rejects_wrong_task_and_repeated_begin() -> None:
    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase

    tracker, _, _, _, sessions = _composition()
    household, turn = uuid4(), uuid4()
    await sessions.open(household, turn)
    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
    phase = PttExecutionPhase(
        tracker=tracker,
        binding=binding,
        register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
    )

    async def close() -> None:
        return None

    phase.install_transport(close)
    phase.ready()

    async def foreign() -> None:
        with pytest.raises(RuntimeError, match="ptt_execution_owner"):
            phase.begin_execution()

    await asyncio.create_task(foreign())
    phase.begin_execution()
    with pytest.raises(RuntimeError, match="ptt_execution_state"):
        phase.begin_execution()
    assert (await phase.close_execution()).complete
    assert await sessions.finish(turn)


@pytest.mark.asyncio
@pytest.mark.parametrize("eager", (False, True))
async def test_execution_phase_close_report_preserves_repeated_cancellation(eager: bool) -> None:
    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase

    tracker, _, _, coordinator, sessions = _composition()
    household, turn = uuid4(), uuid4()
    await sessions.open(household, turn)
    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
    entered, released, observed = asyncio.Event(), asyncio.Event(), asyncio.Event()
    close_count = 0

    async def caller():
        phase = PttExecutionPhase(
            tracker=tracker,
            binding=binding,
            register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
        )

        async def close() -> None:
            nonlocal close_count
            close_count += 1
            entered.set()
            await released.wait()

        phase.install_transport(close)
        phase.ready()
        phase.begin_execution()
        with _close_task_factory(eager):
            report = await phase.close_execution()
        observed.set()
        await sessions.cancel(turn, "cancel")
        return report

    task = asyncio.create_task(caller())
    try:
        await _event(entered)
        task.cancel("first")
        task.cancel("second")
        assert not observed.is_set()
        released.set()
        report = await task
        assert report.complete
        assert isinstance(report.cancellation, asyncio.CancelledError)
        assert report.cancellation.args == ("first",)
        assert close_count == 1
        assert coordinator.state is CoordinatorState.IDLE
    finally:
        released.set()
        await asyncio.gather(task, return_exceptions=True)


@pytest.mark.asyncio
@pytest.mark.parametrize("eager", (False, True))
@pytest.mark.parametrize("error_type", (None, RuntimeError, asyncio.CancelledError))
async def test_execution_phase_retains_original_future_close(
    eager: bool, error_type: type[BaseException] | None
) -> None:
    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase

    tracker, budget, _, coordinator, sessions = _composition()
    household, turn = uuid4(), uuid4()
    await sessions.open(household, turn)
    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
    phase = PttExecutionPhase(
        tracker=tracker,
        binding=binding,
        register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
    )
    source = asyncio.get_running_loop().create_future()
    entered = asyncio.Event()
    error = error_type("original future error") if error_type is not None else None
    close_calls = 0

    def close():
        nonlocal close_calls
        close_calls += 1
        entered.set()
        return source

    phase.install_transport(close)
    phase.ready()
    phase.begin_execution()

    async def observe_and_complete() -> None:
        try:
            await _event(entered)
            entry = next(iter(tracker._entries.values()))
            assert entry.body_open
            assert entry.retained[id(source)].future is source
            assert not source.done() and not budget.reconciliations
        finally:
            if not source.done():
                if error is None:
                    source.set_result(None)
                else:
                    source.set_exception(error)

    observer = asyncio.create_task(observe_and_complete())
    try:
        with _close_task_factory(eager):
            report = await phase.close_execution()
        await observer
        assert report.complete is (error is None)
        assert report.error is error and report.cancellation is None
        assert source.done() and not source.cancelled()
        assert phase.require_closed() is report
        assert await phase.close_execution() is report
        assert close_calls == 1 and not tracker._entries
        if error is None:
            assert tracker._fault is None
            assert await sessions.finish(turn)
            assert coordinator.state is CoordinatorState.IDLE
            assert len(budget.reconciliations) == 1
        else:
            assert tracker._fault is not None
            with pytest.raises(SafetyBlockedError):
                await sessions.cancel(turn, "cancel")
            assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
            assert not budget.reconciliations
    finally:
        if not source.done():
            source.set_result(None)
        await asyncio.gather(observer, return_exceptions=True)


@pytest.mark.asyncio
@pytest.mark.parametrize("eager", (False, True))
async def test_execution_phase_retained_child_outlives_body(
    eager: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tuntun_core.services.poc.operation_tasks import _create_attached_task
    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase

    tracker, budget, reachy, coordinator, sessions = _composition()
    household, turn = uuid4(), uuid4()
    await sessions.open(household, turn)
    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
    entered, released, body_closed = asyncio.Event(), asyncio.Event(), asyncio.Event()
    draining = asyncio.Event()
    children = []
    original_wait = TurnDrain.wait

    async def observed_wait(drain: TurnDrain, *, deadline: float) -> None:
        draining.set()
        await original_wait(drain, deadline=deadline)

    monkeypatch.setattr(TurnDrain, "wait", observed_wait)

    async def caller():
        phase = PttExecutionPhase(
            tracker=tracker,
            binding=binding,
            register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
        )

        async def child() -> None:
            entered.set()
            await released.wait()

        async def close() -> None:
            return None

        phase.install_transport(close)
        phase.ready()
        phase.begin_execution()
        with _close_task_factory(eager):
            children.append(_create_attached_task(child(), operation_attachments=phase.attachments))
            await _event(entered)
            report = await phase.close_execution()
        body_closed.set()
        return phase, report

    owner = asyncio.create_task(caller())
    completion = None
    try:
        await _event(body_closed)
        phase, report = await owner
        assert report.complete and phase.require_closed() is report
        entry = next(iter(tracker._entries.values()))
        assert not entry.body_open and entry.task is None
        assert entry.retained[id(children[0])].future is children[0]
        assert not children[0].done() and tracker._fault is None
        completion = asyncio.create_task(sessions.finish(turn))
        await _event(draining)
        assert reachy.stopped_turns == [turn]
        assert not budget.reconciliations and not completion.done()
        released.set()
        assert await completion
        assert children[0].done() and not tracker._entries
        assert len(budget.reconciliations) == 1
        assert coordinator.state is CoordinatorState.IDLE
    finally:
        released.set()
        async with asyncio.timeout(5):
            await asyncio.gather(
                owner,
                *children,
                *(() if completion is None else (completion,)),
                return_exceptions=True,
            )


@pytest.mark.asyncio
async def test_execution_phase_failed_close_faults_before_body_exit() -> None:
    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase

    tracker, budget, _, coordinator, sessions = _composition()
    household, turn = uuid4(), uuid4()
    await sessions.open(household, turn)
    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
    phase = PttExecutionPhase(
        tracker=tracker,
        binding=binding,
        register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
    )
    error = RuntimeError("synthetic close failure")

    async def close() -> None:
        raise error

    phase.install_transport(close)
    phase.ready()
    report = await phase.close_execution()
    assert report.complete is False
    assert report.error is error
    assert tracker._fault is not None
    assert not tracker._entries
    with pytest.raises(SafetyBlockedError):
        await sessions.cancel(turn, "cancel")
    assert not budget.reconciliations
    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED


@pytest.mark.asyncio
async def test_cleanup_registration_rejects_foreign_loop_before_mutation() -> None:
    tracker, _, _, coordinator, sessions = _composition()
    household, turn = uuid4(), uuid4()
    await sessions.open(household, turn)
    binding = tracker.require_active_turn(household_id=household, turn_id=turn)

    async def foreign() -> None:
        with pytest.raises(RuntimeError, match="operation_affinity"):
            sessions.register_ptt_cleanup(binding, lambda _: None)

    await asyncio.to_thread(asyncio.run, foreign())
    assert coordinator._ptt_cleanup is None
    assert await sessions.finish(turn)


@pytest.mark.asyncio
async def test_execution_phase_preserves_prebind_request_timestamp() -> None:
    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase

    tracker, _, _, _, sessions = _composition()
    household, turn = uuid4(), uuid4()
    await sessions.open(household, turn)
    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
    delivered = asyncio.Event()
    timestamps: list[float] = []

    def register(request):
        def observed(timestamp):
            request(timestamp)
            timestamps.append(timestamp)
            delivered.set()

        return sessions.register_ptt_cleanup(binding, observed)

    phase = PttExecutionPhase(tracker=tracker, binding=binding, register_cleanup=register)

    async def close():
        return None

    class Target:
        def __init__(self):
            self.calls = []

        def request_operation_cleanup(self, *, turn_id, triggered_at):
            self.calls.append((turn_id, triggered_at))

    target = Target()
    phase.install_transport(close)
    phase.ready()
    phase.begin_execution()
    completion = asyncio.create_task(sessions.cancel(turn, "privacy"))
    try:
        await _event(delivered)
        assert not target.calls
        phase.bind_supervisor(turn_id=turn, supervisor=target)
        assert target.calls == [(turn, timestamps[0])]
        with pytest.raises(RuntimeError, match="ptt_execution_supervisor"):
            phase.bind_supervisor(turn_id=turn, supervisor=target)
        assert (await phase.close_execution()).seal_requested
        await completion
    finally:
        await phase.close_execution()
        await asyncio.gather(completion, return_exceptions=True)


@pytest.mark.asyncio
async def test_execution_phase_registration_failure_faults_without_open_body() -> None:
    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase

    tracker, budget, _, _, sessions = _composition()
    household, turn = uuid4(), uuid4()
    await sessions.open(household, turn)
    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
    failure = RuntimeError("synthetic registration failure")

    def reject(request):
        raise failure

    with pytest.raises(RuntimeError) as caught:
        PttExecutionPhase(tracker=tracker, binding=binding, register_cleanup=reject)
    assert caught.value is failure
    assert not tracker._entries
    assert tracker._fault is not None
    with pytest.raises(SafetyBlockedError):
        await sessions.cancel(turn, "cancel")
    assert not budget.reconciliations


@pytest.mark.asyncio
async def test_execution_phase_close_factory_failure_attempts_same_body_fallback(
    monkeypatch,
) -> None:
    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase

    tracker, _, _, coordinator, sessions = _composition()
    household, turn = uuid4(), uuid4()
    await sessions.open(household, turn)
    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
    phase = PttExecutionPhase(
        tracker=tracker,
        binding=binding,
        register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
    )
    owners = []

    async def close():
        owners.append(asyncio.current_task())

    phase.install_transport(close)
    phase.ready()
    failure = RuntimeError("synthetic creation failure")

    def reject(coroutine, *, name=None, context=None):
        raise failure

    with monkeypatch.context() as scope:
        scope.setattr(asyncio, "create_task", reject)
        report = await phase.close_execution()
    assert report.error is failure
    assert report.complete
    assert owners == [asyncio.current_task()]
    assert tracker._fault is None
    await sessions.cancel(turn, "cancel")
    assert coordinator.state is CoordinatorState.IDLE


@pytest.mark.asyncio
async def test_execution_phase_abandoned_creator_does_not_silently_release() -> None:
    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase

    tracker, budget, _, coordinator, sessions = _composition()
    household, turn = uuid4(), uuid4()
    await sessions.open(household, turn)
    binding = tracker.require_active_turn(household_id=household, turn_id=turn)

    async def creator():
        return PttExecutionPhase(
            tracker=tracker,
            binding=binding,
            register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
        )

    phase = await asyncio.create_task(creator())
    with pytest.raises(RuntimeError, match="ptt_execution_owner"):
        await phase.close_execution()
    with pytest.raises(SafetyBlockedError):
        await sessions.cancel(turn, "cancel")
    assert tracker._entries
    assert tracker._fault is not None
    assert not budget.reconciliations
    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED


@pytest.mark.asyncio
async def test_execution_phase_late_close_does_not_recover_timed_out_session() -> None:
    from tuntun_core.services.poc.ptt_execution import PttExecutionPhase

    tracker, budget, _, coordinator, sessions = _composition(timeout=0.01)
    household, turn = uuid4(), uuid4()
    await sessions.open(household, turn)
    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
    phase = PttExecutionPhase(
        tracker=tracker,
        binding=binding,
        register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
    )

    async def close():
        return None

    phase.install_transport(close)
    phase.ready()
    with pytest.raises(SafetyBlockedError):
        await asyncio.create_task(sessions.cancel(turn, "privacy"))
    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
    report = await phase.close_execution()
    assert report.complete and report.seal_requested
    assert not tracker._entries
    assert tracker._fault is None
    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
    assert not budget.reconciliations
    with pytest.raises(SafetyBlockedError):
        await sessions.cancel(turn, "cancel")


@pytest.mark.asyncio
async def test_execution_phase_interrupted_close_fallback_faults(monkeypatch) -> None:
    from tuntun_core.services.poc import ptt_execution

    tracker, budget, _, coordinator, sessions = _composition()
    household, turn = uuid4(), uuid4()
    await sessions.open(household, turn)
    binding = tracker.require_active_turn(household_id=household, turn_id=turn)
    entered = asyncio.Event()
    error = RuntimeError("synthetic close owner creation failure")
    creations = []

    def reject(coroutine, **kwargs):
        creations.append(coroutine)
        raise error

    async def caller():
        phase = ptt_execution.PttExecutionPhase(
            tracker=tracker,
            binding=binding,
            register_cleanup=lambda request: sessions.register_ptt_cleanup(binding, request),
        )

        async def close():
            entered.set()
            await asyncio.Event().wait()

        phase.install_transport(close)
        return await phase.close_execution()

    with monkeypatch.context() as scope:
        scope.setattr(ptt_execution, "_create_attached_task", reject)
        task = asyncio.create_task(caller())
        await _event(entered)
        task.cancel("fallback cancelled")
        report = await task
    assert report.error is error and not report.complete
    assert report.cancellation.args == ("fallback cancelled",)
    assert len(creations) == 1 and creations[0].cr_frame is None
    assert tracker._fault is not None
    assert not tracker._entries
    with pytest.raises(SafetyBlockedError):
        await sessions.cancel(turn, "cancel")
    assert not budget.reconciliations
    assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
