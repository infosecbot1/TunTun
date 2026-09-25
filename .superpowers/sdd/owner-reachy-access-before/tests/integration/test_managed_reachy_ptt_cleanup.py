from __future__ import annotations

import asyncio
import traceback
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
import tuntun_core.adapters.reachy.production_ptt as production_ptt
from tuntun_contracts.poc.framing import (
    PttErrorReason,
    PttSafetyReceipt,
    PttSessionOutcome,
)
from tuntun_core.adapters.openai.poc_voice import (
    OpenAITurnTransport,
    _OpenAITurnFinalizer,
)
from tuntun_core.adapters.reachy.production_ptt import (
    ReachyA05TalkRuntime,
    ReachyLivePttSafetyAuthority,
    ReachyLiveVoiceTurn,
)
from tuntun_core.bootstrap.live_cloud_poc import (
    LiveCloudPocDependencies,
    run_live_cloud_reachy_managed,
)
from tuntun_core.bootstrap.managed_live_cloud import (
    LiveCloudAdmission,
    ManagedLiveCloudComposition,
)

from tests.fixtures.reachy_a05_commissioning import (
    private_repository,
    publish_state_with_status,
)


class _Ready:
    def require_ready(self) -> None:
        return None


class _Production:
    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.readiness_dependencies = (_Ready(),)
        self.stopped = False

    async def start(self) -> None:
        self.events.append("production.start")

    async def stop(self) -> None:
        self.events.append("production.stop")
        self.stopped = True


class _ContextSessions:
    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.closed = False

    async def close_context(self) -> bool:
        self.events.append("context.close")
        self.closed = True
        return True


class _ProviderClient:
    def __init__(
        self,
        events: list[str],
        *,
        close_error: BaseException | None = None,
    ) -> None:
        self.events = events
        self.close_error = close_error
        self.close_entered = asyncio.Event()
        self.close_release = asyncio.Event()
        self.closed = False
        self.close_calls = 0

    async def close(self) -> None:
        self.close_calls += 1
        self.events.append("provider.close.enter")
        self.close_entered.set()
        await self.close_release.wait()
        if self.close_error is not None:
            raise self.close_error
        self.closed = True
        self.events.append("provider.close.complete")


class _Bridge:
    def __init__(
        self,
        events: list[str],
        *,
        close_error: BaseException | None = None,
    ) -> None:
        self.events = events
        self.close_error = close_error
        self._turn_id: UUID | None = None
        self._outcome: PttSessionOutcome | None = None
        self._receipt: PttSafetyReceipt | None = None
        self.close_calls = 0
        self.close_entered = asyncio.Event()
        self.close_release = asyncio.Event()
        self.close_release.set()

    @property
    def final_outcome(self) -> PttSessionOutcome | None:
        return self._outcome

    @property
    def final_safety_receipt(self) -> PttSafetyReceipt | None:
        return self._receipt

    async def close(
        self,
        *,
        reason: PttErrorReason = PttErrorReason.TURN_CANCELLED,
    ) -> None:
        del reason
        self.close_calls += 1
        if self._receipt is None:
            assert self._turn_id is not None
            self.events.append("bridge.safety.close")
            self._outcome = PttSessionOutcome.CANCELLED
            self._receipt = PttSafetyReceipt(
                turn_id=self._turn_id,
                new_capture_rejected=True,
                recording_stopped=True,
                playback_stopped=True,
                motion_stopped=True,
                audio_reactive_disabled=True,
                owned_buffers_cleared=True,
            )
        else:
            self.events.append("bridge.close.enter")
            self.close_entered.set()
            await self.close_release.wait()
            if self.close_error is not None:
                raise self.close_error
            self.events.append("bridge.close")


class _Pipeline:
    def __init__(self, clock: Any) -> None:
        self.clock = clock

    def run(self, _captured: object) -> AsyncIterator[object]:
        raise AssertionError("completed supervisor must not run the provider pipeline")

    async def observe_quarantine(self, *, deadline: float) -> bool:
        del deadline
        return True


class _TurnSessions:
    def __init__(
        self,
        events: list[str],
        authority: ReachyLivePttSafetyAuthority,
    ) -> None:
        self.events = events
        self.authority = authority
        self.terminal = False

    async def finish(self, turn_id: UUID) -> bool:
        await self.authority.stop_all(turn_id)
        self.events.append("session.finish")
        self.terminal = True
        return True

    async def cancel(self, turn_id: UUID, reason: str) -> None:
        del reason
        await self.authority.stop_all(turn_id)
        self.events.append("session.cancel")
        self.terminal = True


class _Factory:
    def __init__(
        self,
        events: list[str],
        authority: ReachyLivePttSafetyAuthority,
        client: _ProviderClient,
        sessions: _TurnSessions,
    ) -> None:
        self.events = events
        self.authority = authority
        self.client = client
        self.sessions = sessions
        self.binding_released = False
        self.release_entered = asyncio.Event()
        self.release_release = asyncio.Event()
        self.release_release.set()
        self.release_error: BaseException | None = None

    @asynccontextmanager
    async def bind_live_ptt_bridge(
        self,
        *,
        turn_id: UUID,
        bridge: _Bridge,
    ) -> AsyncIterator[None]:
        bridge._turn_id = turn_id
        binding = self.authority.bind(turn_id=turn_id, bridge=bridge)
        await binding.__aenter__()
        try:
            yield
        finally:
            self.events.append("binding.release.enter")
            self.release_entered.set()
            await self.release_release.wait()
            try:
                await binding.__aexit__(None, None, None)
            finally:
                self.events.append("binding.release")
                self.binding_released = True
            if self.release_error is not None:
                raise self.release_error

    async def open(self, *, turn_id: UUID, clock: Any) -> ReachyLiveVoiceTurn:
        transport = OpenAITurnTransport(self.client, turn_id=turn_id)
        finalizer = _OpenAITurnFinalizer(
            transport=transport,
            sessions=self.sessions,
            turn_id=turn_id,
        )
        return ReachyLiveVoiceTurn(
            pipeline=_Pipeline(clock),  # type: ignore[arg-type]
            provider_cancellation=transport,
            finalizer=finalizer.finalize,
        )


async def _event_loop_barrier() -> None:
    loop = asyncio.get_running_loop()
    reached = loop.create_future()
    loop.call_soon(reached.set_result, None)
    await reached


@dataclass(slots=True)
class _Case:
    authority: ReachyLivePttSafetyAuthority
    bridge: _Bridge
    client: _ProviderClient
    context_sessions: _ContextSessions
    events: list[str]
    factory: _Factory
    production: _Production
    task: asyncio.Task[list[PttSessionOutcome]]
    turn_sessions: _TurnSessions


def _start_case(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    client_error: BaseException | None = None,
    bridge_error: BaseException | None = None,
    operation_error: BaseException | None = None,
    release_error: BaseException | None = None,
) -> _Case:
    events: list[str] = []
    repository = private_repository(tmp_path)
    publish_state_with_status(repository, production_ptt.ReachyA05StateStatus.ACTIVE)
    authority = ReachyLivePttSafetyAuthority()
    client = _ProviderClient(events, close_error=client_error)
    client.close_release.set()
    turn_sessions = _TurnSessions(events, authority)
    factory = _Factory(events, authority, client, turn_sessions)
    factory.release_error = release_error
    bridge = _Bridge(events, close_error=bridge_error)
    production = _Production(events)
    context_sessions = _ContextSessions(events)

    async def connect(*_args: object, **_kwargs: object) -> _Bridge:
        return bridge

    class Supervisor:
        def __init__(self, **_kwargs: object) -> None:
            pass

        async def run(self, _turn_id: UUID) -> PttSessionOutcome:
            if operation_error is not None:
                raise operation_error
            return PttSessionOutcome.COMPLETED

    def build() -> _Production:
        return production

    async def admit(candidate: _Production) -> LiveCloudAdmission:
        assert candidate is production
        return LiveCloudAdmission(evidence=object(), sessions=context_sessions)

    async def compose(
        candidate: _Production,
        admission: LiveCloudAdmission,
    ) -> ManagedLiveCloudComposition:
        assert candidate is production
        assert admission.sessions is context_sessions
        return ManagedLiveCloudComposition(factory=factory)

    monkeypatch.setattr(production_ptt.SshPttBridge, "connect", connect)
    monkeypatch.setattr(production_ptt, "CorePttSessionSupervisor", Supervisor)
    dependencies = LiveCloudPocDependencies(
        build_provider_free_container=build,
        admit_before_provider=admit,
        compose_after_admission=compose,
    )
    task = asyncio.create_task(
        run_live_cloud_reachy_managed(
            dependencies,
            runtime=ReachyA05TalkRuntime(repository),
            turns=1,
        ),
        name="test-managed-reachy-cleanup",
    )
    return _Case(
        authority=authority,
        bridge=bridge,
        client=client,
        context_sessions=context_sessions,
        events=events,
        factory=factory,
        production=production,
        task=task,
        turn_sessions=turn_sessions,
    )


async def _drain_case(case: _Case) -> None:
    case.client.close_release.set()
    case.bridge.close_release.set()
    case.factory.release_release.set()
    if not case.task.done():
        await asyncio.gather(case.task, return_exceptions=True)


def _assert_no_live_cleanup_task() -> None:
    current = asyncio.current_task()
    assert not [
        task
        for task in asyncio.all_tasks()
        if task is not current
        and not task.done()
        and (
            task.get_name() == "reachy-ptt-turn-cleanup"
            or task.get_name().startswith("reachy_live_ptt_close:")
        )
    ]


@pytest.mark.asyncio
async def test_managed_reachy_cancellation_waits_for_owned_provider_cleanup(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = _start_case(tmp_path, monkeypatch)
    case.client.close_release.clear()
    await case.client.close_entered.wait()
    case.task.cancel()
    try:
        await _event_loop_barrier()
        assert not case.task.done()
        assert case.client.closed is False
        assert case.turn_sessions.terminal is False
        assert case.bridge.final_safety_receipt is None
        assert case.factory.binding_released is False
        assert case.context_sessions.closed is False
        assert case.production.stopped is False

        case.client.close_release.set()
        with pytest.raises(asyncio.CancelledError):
            await case.task

        assert case.client.closed is True
        assert case.client.close_calls == 1
        assert case.turn_sessions.terminal is True
        assert case.bridge.final_safety_receipt is not None
        assert case.factory.binding_released is True
        assert case.context_sessions.closed is True
        assert case.production.stopped is True
        assert case.events.index("provider.close.complete") < case.events.index("session.finish")
        assert case.events.index("session.finish") < case.events.index("bridge.close")
        assert case.events.index("bridge.close") < case.events.index("binding.release")
        assert case.events.index("binding.release") < case.events.index("context.close")
        assert case.events.index("context.close") < case.events.index("production.stop")
        assert await case.authority.stop_all(None) == production_ptt.SafetyReceipt(
            turn_id=None,
            playback_stopped=True,
            motion_stopped=True,
            buffers_cleared=True,
        )
    finally:
        await _drain_case(case)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("stage", "cancellations"),
    (("provider", 3), ("bridge", 2), ("safety_release", 4)),
)
async def test_repeated_cancellation_does_not_interrupt_any_cleanup_stage(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    stage: str,
    cancellations: int,
) -> None:
    case = _start_case(tmp_path, monkeypatch)
    if stage == "provider":
        case.client.close_release.clear()
        entered = case.client.close_entered
    elif stage == "bridge":
        case.bridge.close_release.clear()
        entered = case.bridge.close_entered
    else:
        case.factory.release_release.clear()
        entered = case.factory.release_entered

    await entered.wait()
    try:
        for _index in range(cancellations):
            case.task.cancel()
            await _event_loop_barrier()
        assert not case.task.done()
        if stage == "provider":
            assert case.client.closed is False
            assert case.turn_sessions.terminal is False
            assert case.factory.binding_released is False
        elif stage == "bridge":
            assert case.client.closed is True
            assert case.turn_sessions.terminal is True
            assert case.factory.binding_released is False
        else:
            assert case.client.closed is True
            assert case.turn_sessions.terminal is True
            assert case.factory.binding_released is False
            with pytest.raises(production_ptt.ReachyLivePttSafetyError):
                await case.authority.stop_all(None)

        case.client.close_release.set()
        case.bridge.close_release.set()
        case.factory.release_release.set()
        with pytest.raises(asyncio.CancelledError):
            await case.task

        assert case.client.close_calls == 1
        assert case.turn_sessions.terminal is True
        assert case.bridge.final_safety_receipt is not None
        assert case.factory.binding_released is True
        assert case.context_sessions.closed is True
        assert case.production.stopped is True
        await case.authority.stop_all(None)
        _assert_no_live_cleanup_task()
    finally:
        await _drain_case(case)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "provider_error",
    (
        RuntimeError("private provider close failure"),
        asyncio.CancelledError("private provider close cancellation"),
    ),
    ids=("failure", "internal-cancellation"),
)
async def test_provider_internal_close_error_is_not_success(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    provider_error: BaseException,
) -> None:
    case = _start_case(tmp_path, monkeypatch, client_error=provider_error)
    try:
        if isinstance(provider_error, asyncio.CancelledError):
            with pytest.raises(asyncio.CancelledError) as captured:
                await case.task
            assert captured.value is provider_error
        else:
            with pytest.raises(production_ptt.ReachyTalkError) as captured:
                await case.task
            assert "private provider close failure" not in repr(captured.value)

        assert case.client.closed is False
        assert case.client.close_calls == 1
        assert case.turn_sessions.terminal is True
        assert case.bridge.final_safety_receipt is not None
        assert case.factory.binding_released is True
        assert case.context_sessions.closed is True
        assert case.production.stopped is True
        await case.authority.stop_all(None)
        _assert_no_live_cleanup_task()
    finally:
        await _drain_case(case)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "cleanup_error",
    (
        RuntimeError("private provider cleanup failure"),
        asyncio.CancelledError("private provider cleanup cancellation"),
    ),
    ids=("failure", "internal-cancellation"),
)
async def test_operation_failure_stays_primary_when_provider_cleanup_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    cleanup_error: BaseException,
) -> None:
    operation_error = LookupError("operation-primary")
    case = _start_case(
        tmp_path,
        monkeypatch,
        client_error=cleanup_error,
        operation_error=operation_error,
    )
    try:
        with pytest.raises(LookupError, match="operation-primary") as captured:
            await case.task

        assert captured.value is operation_error
        assert "private provider cleanup" not in repr(captured.value)
        notes = getattr(captured.value, "__notes__", ())
        assert notes == ["additional Reachy turn cleanup failure"]
        assert case.turn_sessions.terminal is True
        assert case.bridge.final_safety_receipt is not None
        assert case.factory.binding_released is True
        assert case.context_sessions.closed is True
        assert case.production.stopped is True
        _assert_no_live_cleanup_task()
    finally:
        await _drain_case(case)


class _ProviderBaseControl(BaseException):
    pass


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "cleanup_error",
    (
        asyncio.CancelledError("provider cleanup cancelled"),
        _ProviderBaseControl("provider cleanup control"),
    ),
    ids=("cancelled-error", "arbitrary-base-exception"),
)
async def test_operation_primary_never_copies_provider_owned_exception_notes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    cleanup_error: BaseException,
) -> None:
    marker = "synthetic provider-only detail from formatted traceback"
    cleanup_error.add_note(marker)
    operation_error = LookupError("operation-primary")
    case = _start_case(
        tmp_path,
        monkeypatch,
        client_error=cleanup_error,
        operation_error=operation_error,
    )
    try:
        with pytest.raises(LookupError, match="operation-primary") as captured:
            await case.task

        assert captured.value is operation_error
        notes = getattr(captured.value, "__notes__", ())
        formatted = "".join(
            traceback.format_exception(
                type(captured.value),
                captured.value,
                captured.value.__traceback__,
            )
        )
        assert notes == ["additional Reachy turn cleanup failure"]
        assert marker not in notes
        assert marker not in formatted
        assert case.turn_sessions.terminal is True
        assert case.factory.binding_released is True
        assert case.context_sessions.closed is True
        assert case.production.stopped is True
        _assert_no_live_cleanup_task()
    finally:
        await _drain_case(case)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "cleanup_stage",
    ("bridge", "safety_release"),
)
async def test_later_cleanup_failure_runs_every_remaining_stage(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    cleanup_stage: str,
) -> None:
    error = RuntimeError(f"private {cleanup_stage} failure")
    case = _start_case(
        tmp_path,
        monkeypatch,
        bridge_error=error if cleanup_stage == "bridge" else None,
        release_error=error if cleanup_stage == "safety_release" else None,
    )
    try:
        with pytest.raises(production_ptt.ReachyTalkError) as captured:
            await case.task

        assert f"private {cleanup_stage} failure" not in repr(captured.value)
        assert case.client.closed is True
        assert case.turn_sessions.terminal is True
        assert case.factory.binding_released is True
        assert case.context_sessions.closed is True
        assert case.production.stopped is True
        await case.authority.stop_all(None)
        _assert_no_live_cleanup_task()
    finally:
        await _drain_case(case)


@pytest.mark.asyncio
async def test_cleanup_task_factory_rejection_uses_joined_direct_task_and_fails_closed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_create_task = asyncio.create_task
    rejected = False

    def reject_cleanup_owner_once(
        coroutine: Any,
        *,
        name: str | None = None,
        context: object | None = None,
    ) -> asyncio.Task[Any]:
        nonlocal rejected
        del context
        if name == "reachy-ptt-turn-cleanup" and not rejected:
            rejected = True
            raise RuntimeError("private task factory rejection")
        return original_create_task(coroutine, name=name)

    monkeypatch.setattr(production_ptt.asyncio, "create_task", reject_cleanup_owner_once)
    case = _start_case(tmp_path, monkeypatch)
    try:
        with pytest.raises(production_ptt.ReachyTalkError) as captured:
            await case.task

        assert rejected is True
        assert "private task factory rejection" not in repr(captured.value)
        assert case.client.closed is True
        assert case.client.close_calls == 1
        assert case.turn_sessions.terminal is True
        assert case.bridge.final_safety_receipt is not None
        assert case.factory.binding_released is True
        assert case.context_sessions.closed is True
        assert case.production.stopped is True
        await case.authority.stop_all(None)
        _assert_no_live_cleanup_task()
    finally:
        await _drain_case(case)


class _CleanupProbe:
    def __init__(self) -> None:
        self.close_calls = 0
        self.completed = False

    async def close(self) -> None:
        self.close_calls += 1
        self.completed = True


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "creation_error",
    (
        asyncio.CancelledError("cleanup owner cancellation"),
        KeyboardInterrupt("cleanup owner interrupt"),
        SystemExit("cleanup owner exit"),
    ),
    ids=("cancelled-error", "keyboard-interrupt", "system-exit"),
)
async def test_cleanup_task_factory_control_rejection_preserves_exact_identity_after_drain(
    monkeypatch: pytest.MonkeyPatch,
    creation_error: BaseException,
) -> None:
    original_create_task = asyncio.create_task
    probe = _CleanupProbe()

    def reject_cleanup_owner(
        coroutine: Any,
        *,
        name: str | None = None,
        context: object | None = None,
    ) -> asyncio.Task[Any]:
        del context
        if name == "reachy-ptt-turn-cleanup":
            raise creation_error
        return original_create_task(coroutine, name=name)

    monkeypatch.setattr(production_ptt.asyncio, "create_task", reject_cleanup_owner)

    cleanup_error, cancellation = await production_ptt._run_turn_cleanup_uninterrupted(
        live_voice=None,
        outcome=None,
        bridge=probe,  # type: ignore[arg-type]
        safety_binding=None,
        safety_binding_entered=False,
    )

    assert cleanup_error is creation_error
    assert cancellation is None
    assert probe.close_calls == 1
    assert probe.completed is True
    _assert_no_live_cleanup_task()
