from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
import tuntun_core.adapters.reachy.production_ptt as production_ptt
from tuntun_contracts.poc.framing import PttInputMode, PttSessionOutcome
from tuntun_core.adapters.reachy.production_ptt import (
    ReachyA05TalkRuntime,
    ReachyLiveVoiceTurn,
    ReachyTalkError,
)

from tests.fixtures.reachy_a05_commissioning import (
    private_repository,
    publish_state_with_status,
    valid_expectation,
)


class _Bridge:
    def __init__(self, *, close_error: BaseException | None = None) -> None:
        self.close_error = close_error
        self.close_calls = 0

    async def close(self) -> None:
        self.close_calls += 1
        if self.close_error is not None:
            raise self.close_error


@pytest.mark.asyncio
async def test_talk_runtime_binds_active_state_to_ssh_and_supervisor(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = private_repository(tmp_path)
    active = publish_state_with_status(repository, production_ptt.ReachyA05StateStatus.ACTIVE)
    bridge = _Bridge()
    captured: dict[str, object] = {}

    async def connect(*args: object, **kwargs: object) -> _Bridge:
        captured["connect_args"] = args
        captured["connect_kwargs"] = kwargs
        return bridge

    class Supervisor:
        def __init__(self, **kwargs: object) -> None:
            captured["supervisor"] = kwargs

        async def run(self, turn_id: object) -> PttSessionOutcome:
            captured["turn_id"] = turn_id
            return PttSessionOutcome.COMPLETED

    monkeypatch.setattr(production_ptt.SshPttBridge, "connect", connect)
    monkeypatch.setattr(production_ptt, "CorePttSessionSupervisor", Supervisor)

    result = await ReachyA05TalkRuntime(repository).run_fake_turn()

    assert result is PttSessionOutcome.COMPLETED
    assert captured["connect_args"] == (repository,)
    connect_kwargs = captured["connect_kwargs"]
    assert connect_kwargs["input_mode"] is PttInputMode.REACHY_LOCAL
    assert connect_kwargs["expectation"] == valid_expectation(active)
    supervisor = captured["supervisor"]
    assert supervisor["input_mode"] is PttInputMode.REACHY_LOCAL
    assert supervisor["input_port"] is None
    assert supervisor["bridge"] is bridge
    assert bridge.close_calls == 1


@pytest.mark.asyncio
async def test_talk_runtime_never_reports_success_when_final_ssh_cleanup_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = private_repository(tmp_path)
    publish_state_with_status(repository, production_ptt.ReachyA05StateStatus.ACTIVE)
    bridge = _Bridge(close_error=RuntimeError("synthetic close failure"))

    async def connect(*_args: object, **_kwargs: object) -> _Bridge:
        return bridge

    class Supervisor:
        def __init__(self, **_kwargs: object) -> None:
            pass

        async def run(self, _turn_id: object) -> PttSessionOutcome:
            return PttSessionOutcome.COMPLETED

    monkeypatch.setattr(production_ptt.SshPttBridge, "connect", connect)
    monkeypatch.setattr(production_ptt, "CorePttSessionSupervisor", Supervisor)

    with pytest.raises(ReachyTalkError, match="^reachy-talk-rejected$"):
        await ReachyA05TalkRuntime(repository).run_fake_turn()

    assert bridge.close_calls == 1


@pytest.mark.asyncio
async def test_talk_runtime_preserves_cancellation_during_final_cleanup(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = private_repository(tmp_path)
    publish_state_with_status(repository, production_ptt.ReachyA05StateStatus.ACTIVE)
    cancellation = asyncio.CancelledError()
    bridge = _Bridge(close_error=cancellation)

    async def connect(*_args: object, **_kwargs: object) -> _Bridge:
        return bridge

    class Supervisor:
        def __init__(self, **_kwargs: object) -> None:
            pass

        async def run(self, _turn_id: object) -> PttSessionOutcome:
            return PttSessionOutcome.COMPLETED

    monkeypatch.setattr(production_ptt.SshPttBridge, "connect", connect)
    monkeypatch.setattr(production_ptt, "CorePttSessionSupervisor", Supervisor)

    with pytest.raises(asyncio.CancelledError) as captured:
        await ReachyA05TalkRuntime(repository).run_fake_turn()

    assert captured.value is cancellation


@pytest.mark.asyncio
async def test_talk_runtime_binds_live_factory_to_same_turn_and_closes_before_ssh(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = private_repository(tmp_path)
    publish_state_with_status(repository, production_ptt.ReachyA05StateStatus.ACTIVE)
    events: list[str] = []
    captured: dict[str, object] = {}

    class Bridge(_Bridge):
        async def close(self) -> None:
            events.append("bridge.close")
            await super().close()

    bridge = Bridge()

    async def connect(*_args: object, **_kwargs: object) -> _Bridge:
        events.append("bridge.connect")
        return bridge

    class Pipeline:
        def __init__(self, clock: object) -> None:
            self.clock = clock

        def run(self, _captured: object) -> object:
            raise AssertionError("supervisor fake must not execute pipeline")

        async def observe_quarantine(self, *, deadline: float) -> bool:
            del deadline
            return True

    class Cancellation:
        async def close_active_transport(self, *, turn_id: object) -> None:
            captured["cancel_turn_id"] = turn_id

    async def close_live(outcome: PttSessionOutcome | None) -> None:
        captured["finalized_outcome"] = outcome
        events.append("live.close")

    class Factory:
        @asynccontextmanager
        async def bind_live_ptt_bridge(
            self,
            *,
            turn_id: object,
            bridge: object,
        ) -> AsyncIterator[None]:
            events.append("safety.bind")
            captured["safety_bind_turn_id"] = turn_id
            captured["safety_bind_bridge"] = bridge
            try:
                yield
            finally:
                events.append("safety.release")

        async def open(self, *, turn_id: object, clock: object) -> ReachyLiveVoiceTurn:
            events.append("live.open")
            captured["factory_turn_id"] = turn_id
            captured["factory_clock"] = clock
            lease = ReachyLiveVoiceTurn(
                pipeline=Pipeline(clock),  # type: ignore[arg-type]
                provider_cancellation=Cancellation(),  # type: ignore[arg-type]
                finalizer=close_live,
            )
            captured["lease"] = lease
            return lease

    class Supervisor:
        def __init__(self, **kwargs: object) -> None:
            events.append("supervisor.init")
            captured["supervisor"] = kwargs

        async def run(self, turn_id: object) -> PttSessionOutcome:
            events.append("supervisor.run")
            captured["supervisor_turn_id"] = turn_id
            return PttSessionOutcome.COMPLETED

    monkeypatch.setattr(production_ptt.SshPttBridge, "connect", connect)
    monkeypatch.setattr(production_ptt, "CorePttSessionSupervisor", Supervisor)

    result = await ReachyA05TalkRuntime(repository).run_live_cloud_turn(Factory())

    assert result is PttSessionOutcome.COMPLETED
    lease = captured["lease"]
    supervisor = captured["supervisor"]
    assert captured["factory_turn_id"] == captured["supervisor_turn_id"]
    assert captured["safety_bind_turn_id"] == captured["supervisor_turn_id"]
    assert captured["safety_bind_bridge"] is bridge
    assert supervisor["pipeline"] is lease.pipeline
    assert supervisor["provider_cancellation"] is lease.provider_cancellation
    assert supervisor["clock"] is captured["factory_clock"]
    assert lease.pipeline.clock is captured["factory_clock"]
    assert captured["finalized_outcome"] is PttSessionOutcome.COMPLETED
    assert events == [
        "bridge.connect",
        "safety.bind",
        "live.open",
        "supervisor.init",
        "supervisor.run",
        "live.close",
        "bridge.close",
        "safety.release",
    ]


@pytest.mark.asyncio
async def test_live_talk_runtime_never_reports_success_when_live_cleanup_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = private_repository(tmp_path)
    publish_state_with_status(repository, production_ptt.ReachyA05StateStatus.ACTIVE)
    bridge = _Bridge()

    async def connect(*_args: object, **_kwargs: object) -> _Bridge:
        return bridge

    class Pipeline:
        def __init__(self, clock: object) -> None:
            self.clock = clock

        def run(self, _captured: object) -> object:
            raise AssertionError

        async def observe_quarantine(self, *, deadline: float) -> bool:
            del deadline
            return True

    class Cancellation:
        async def close_active_transport(self, *, turn_id: object) -> None:
            del turn_id

    async def fail_close(_outcome: PttSessionOutcome | None) -> None:
        raise RuntimeError("sensitive provider cleanup detail")

    class Factory:
        @asynccontextmanager
        async def bind_live_ptt_bridge(
            self,
            *,
            turn_id: object,
            bridge: object,
        ) -> AsyncIterator[None]:
            del turn_id, bridge
            yield

        async def open(self, *, turn_id: object, clock: object) -> ReachyLiveVoiceTurn:
            del turn_id
            return ReachyLiveVoiceTurn(
                pipeline=Pipeline(clock),  # type: ignore[arg-type]
                provider_cancellation=Cancellation(),  # type: ignore[arg-type]
                finalizer=fail_close,
            )

    class Supervisor:
        def __init__(self, **_kwargs: object) -> None:
            pass

        async def run(self, _turn_id: object) -> PttSessionOutcome:
            return PttSessionOutcome.COMPLETED

    monkeypatch.setattr(production_ptt.SshPttBridge, "connect", connect)
    monkeypatch.setattr(production_ptt, "CorePttSessionSupervisor", Supervisor)

    with pytest.raises(ReachyTalkError, match="^reachy-talk-rejected$") as captured:
        await ReachyA05TalkRuntime(repository).run_live_cloud_turn(Factory())

    assert "sensitive provider cleanup detail" not in repr(captured.value)
    assert bridge.close_calls == 1


@pytest.mark.asyncio
async def test_live_talk_runtime_finalizes_exact_lease_when_clock_validation_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = private_repository(tmp_path)
    publish_state_with_status(repository, production_ptt.ReachyA05StateStatus.ACTIVE)
    events: list[str] = []
    finalized: list[PttSessionOutcome | None] = []

    class Bridge(_Bridge):
        async def close(self) -> None:
            events.append("bridge.close")
            await super().close()

    bridge = Bridge()

    async def connect(*_args: object, **_kwargs: object) -> _Bridge:
        events.append("bridge.connect")
        return bridge

    class Pipeline:
        def __init__(self) -> None:
            self.clock = object()

        def run(self, _captured: object) -> object:
            raise AssertionError

        async def observe_quarantine(self, *, deadline: float) -> bool:
            del deadline
            return True

    class Cancellation:
        async def close_active_transport(self, *, turn_id: object) -> None:
            del turn_id

    async def finalize(outcome: PttSessionOutcome | None) -> None:
        finalized.append(outcome)
        events.append("live.close")

    class Factory:
        @asynccontextmanager
        async def bind_live_ptt_bridge(
            self,
            *,
            turn_id: object,
            bridge: object,
        ) -> AsyncIterator[None]:
            del turn_id, bridge
            events.append("safety.bind")
            try:
                yield
            finally:
                events.append("safety.release")

        async def open(self, *, turn_id: object, clock: object) -> ReachyLiveVoiceTurn:
            del turn_id, clock
            events.append("live.open")
            return ReachyLiveVoiceTurn(
                pipeline=Pipeline(),  # type: ignore[arg-type]
                provider_cancellation=Cancellation(),  # type: ignore[arg-type]
                finalizer=finalize,
            )

    class Supervisor:
        def __init__(self, **_kwargs: object) -> None:
            raise AssertionError("supervisor must not start with mismatched live clock")

    monkeypatch.setattr(production_ptt.SshPttBridge, "connect", connect)
    monkeypatch.setattr(production_ptt, "CorePttSessionSupervisor", Supervisor)

    with pytest.raises(ReachyTalkError, match="^reachy-talk-rejected$"):
        await ReachyA05TalkRuntime(repository).run_live_cloud_turn(Factory())

    assert finalized == [None]
    assert bridge.close_calls == 1
    assert events == [
        "bridge.connect",
        "safety.bind",
        "live.open",
        "live.close",
        "bridge.close",
        "safety.release",
    ]


@pytest.mark.asyncio
async def test_live_talk_runtime_rejects_factory_without_ptt_safety_binding(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = private_repository(tmp_path)
    publish_state_with_status(repository, production_ptt.ReachyA05StateStatus.ACTIVE)
    events: list[str] = []

    class Bridge(_Bridge):
        async def close(self) -> None:
            events.append("bridge.close")
            await super().close()

    bridge = Bridge()

    async def connect(*_args: object, **_kwargs: object) -> _Bridge:
        events.append("bridge.connect")
        return bridge

    class Factory:
        async def open(self, *, turn_id: object, clock: object) -> ReachyLiveVoiceTurn:
            del turn_id, clock
            raise AssertionError("factory open must not run without safety binding")

    monkeypatch.setattr(production_ptt.SshPttBridge, "connect", connect)

    with pytest.raises(ReachyTalkError, match="^reachy-talk-rejected$"):
        await ReachyA05TalkRuntime(repository).run_live_cloud_turn(Factory())

    assert events == ["bridge.connect", "bridge.close"]


@pytest.mark.asyncio
async def test_live_talk_runtime_safety_binding_release_failure_is_fail_closed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = private_repository(tmp_path)
    publish_state_with_status(repository, production_ptt.ReachyA05StateStatus.ACTIVE)
    events: list[str] = []

    class Bridge(_Bridge):
        async def close(self) -> None:
            events.append("bridge.close")
            await super().close()

    bridge = Bridge()

    async def connect(*_args: object, **_kwargs: object) -> _Bridge:
        events.append("bridge.connect")
        return bridge

    class Pipeline:
        def __init__(self, clock: object) -> None:
            self.clock = clock

        def run(self, _captured: object) -> object:
            raise AssertionError

        async def observe_quarantine(self, *, deadline: float) -> bool:
            del deadline
            return True

    class Cancellation:
        async def close_active_transport(self, *, turn_id: object) -> None:
            del turn_id

    async def finalize(outcome: PttSessionOutcome | None) -> None:
        assert outcome is PttSessionOutcome.COMPLETED
        events.append("live.close")

    class Factory:
        @asynccontextmanager
        async def bind_live_ptt_bridge(
            self,
            *,
            turn_id: object,
            bridge: object,
        ) -> AsyncIterator[None]:
            del turn_id, bridge
            events.append("safety.bind")
            try:
                yield
            finally:
                events.append("safety.release")
                raise RuntimeError("private release detail")

        async def open(self, *, turn_id: object, clock: object) -> ReachyLiveVoiceTurn:
            del turn_id
            events.append("live.open")
            return ReachyLiveVoiceTurn(
                pipeline=Pipeline(clock),  # type: ignore[arg-type]
                provider_cancellation=Cancellation(),  # type: ignore[arg-type]
                finalizer=finalize,
            )

    class Supervisor:
        def __init__(self, **_kwargs: object) -> None:
            events.append("supervisor.init")

        async def run(self, _turn_id: object) -> PttSessionOutcome:
            events.append("supervisor.run")
            return PttSessionOutcome.COMPLETED

    monkeypatch.setattr(production_ptt.SshPttBridge, "connect", connect)
    monkeypatch.setattr(production_ptt, "CorePttSessionSupervisor", Supervisor)

    with pytest.raises(ReachyTalkError, match="^reachy-talk-rejected$") as captured:
        await ReachyA05TalkRuntime(repository).run_live_cloud_turn(Factory())

    assert "private release detail" not in repr(captured.value)
    assert events == [
        "bridge.connect",
        "safety.bind",
        "live.open",
        "supervisor.init",
        "supervisor.run",
        "live.close",
        "bridge.close",
        "safety.release",
    ]


@pytest.mark.asyncio
async def test_live_talk_runtime_finalizes_noncompleted_outcome_as_noncompleted(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = private_repository(tmp_path)
    publish_state_with_status(repository, production_ptt.ReachyA05StateStatus.ACTIVE)
    bridge = _Bridge()
    finalized: list[PttSessionOutcome | None] = []

    async def connect(*_args: object, **_kwargs: object) -> _Bridge:
        return bridge

    class Pipeline:
        def __init__(self, clock: object) -> None:
            self.clock = clock

        def run(self, _captured: object) -> object:
            raise AssertionError

        async def observe_quarantine(self, *, deadline: float) -> bool:
            del deadline
            return True

    class Cancellation:
        async def close_active_transport(self, *, turn_id: object) -> None:
            del turn_id

    async def finalize(outcome: PttSessionOutcome | None) -> None:
        finalized.append(outcome)

    class Factory:
        @asynccontextmanager
        async def bind_live_ptt_bridge(
            self,
            *,
            turn_id: object,
            bridge: object,
        ) -> AsyncIterator[None]:
            del turn_id, bridge
            yield

        async def open(self, *, turn_id: object, clock: object) -> ReachyLiveVoiceTurn:
            del turn_id
            return ReachyLiveVoiceTurn(
                pipeline=Pipeline(clock),  # type: ignore[arg-type]
                provider_cancellation=Cancellation(),  # type: ignore[arg-type]
                finalizer=finalize,
            )

    class Supervisor:
        def __init__(self, **_kwargs: object) -> None:
            pass

        async def run(self, _turn_id: object) -> PttSessionOutcome:
            return PttSessionOutcome.PROVIDER_FAILED

    monkeypatch.setattr(production_ptt.SshPttBridge, "connect", connect)
    monkeypatch.setattr(production_ptt, "CorePttSessionSupervisor", Supervisor)

    result = await ReachyA05TalkRuntime(repository).run_live_cloud_turn(Factory())

    assert result is PttSessionOutcome.PROVIDER_FAILED
    assert finalized == [PttSessionOutcome.PROVIDER_FAILED]
