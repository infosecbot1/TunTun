from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
import tuntun_core.adapters.reachy.production_ptt as production_ptt
from tuntun_contracts.poc.framing import PttInputMode, PttSessionOutcome
from tuntun_core.adapters.reachy.production_ptt import ReachyA05TalkRuntime, ReachyTalkError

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
