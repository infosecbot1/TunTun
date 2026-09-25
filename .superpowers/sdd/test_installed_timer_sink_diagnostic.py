"""Synthetic SQL diagnostic; no installed resources or physical playback."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from tuntun_core.adapters.local_audio.player import (
    FixedPromptManifest,
    FixedPromptPlayer,
    PlaybackReceipt,
)
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.adapters.sqlcipher.migrations import upgrade_encrypted
from tuntun_core.adapters.sqlcipher.timer_repository import SqlTimerRepository
from tuntun_core.bootstrap.installed_live_cloud_production import _UnavailableFixedPromptSink
from tuntun_core.bootstrap.timers import TimerRuntime, TimerRuntimeSupervisor
from tuntun_core.domain.timer import TimerCreate, TimerView
from tuntun_testing.fake_clock import FakeClock

from tests.integration.timers.test_timer_restart import (
    DATABASE_KEY,
    NOW,
    _auth,
    _seed_scope,
    _service,
)


class _WorkingSyntheticSink:
    async def play_fixed_asset(
        self, turn_id: UUID, prompt_id: str, audio: bytes, sha256: str
    ) -> PlaybackReceipt:
        assert audio
        return PlaybackReceipt(turn_id, prompt_id, sha256, True, "accepted")


@pytest.mark.asyncio
@pytest.mark.parametrize("due_before_start", [True, False], ids=["overdue", "newly_due"])
@pytest.mark.parametrize("unavailable", [True, False], ids=["unavailable", "working_control"])
async def test_timer_is_not_consumed_by_known_unavailable_installed_sink(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, due_before_start: bool, unavailable: bool
) -> None:
    private = Path(os.path.realpath(tmp_path)) / "private"
    private.mkdir(mode=0o700)
    private.chmod(0o700)
    path = private / "timers.db"
    upgrade_encrypted(path, DATABASE_KEY, None)
    household_id, session_id, subject_id = uuid4(), uuid4(), uuid4()
    _seed_scope(path, household_id, session_id, subject_id)
    clock = FakeClock(NOW)
    engine = create_sqlcipher_engine(path, DATABASE_KEY)
    factory = AsyncUnitOfWorkFactory(engine)
    timers = _service(factory, clock)
    completed = asyncio.Event()
    terminal: list[TimerView] = []
    sink_failures: list[str] = []
    sink_calls: list[UUID] = []
    sink = _UnavailableFixedPromptSink() if unavailable else _WorkingSyntheticSink()
    actual_play = sink.play_fixed_asset

    async def observe_play(
        turn_id: UUID, prompt_id: str, audio: bytes, sha256: str
    ) -> PlaybackReceipt:
        sink_calls.append(turn_id)
        try:
            return await actual_play(turn_id, prompt_id, audio, sha256)
        except RuntimeError as error:
            sink_failures.append(str(error))
            raise

    monkeypatch.setattr(sink, "play_fixed_asset", observe_play)
    actual_missed = timers.mark_missed
    actual_announced = timers.mark_announced

    async def observe_missed(timer_id: UUID, claim_id: UUID) -> TimerView:
        result = await actual_missed(timer_id, claim_id)
        terminal.append(result)
        completed.set()
        return result

    async def observe_announced(
        timer_id: UUID, claim_id: UUID, receipt_id: UUID
    ) -> TimerView:
        result = await actual_announced(timer_id, claim_id, receipt_id)
        terminal.append(result)
        completed.set()
        return result

    monkeypatch.setattr(timers, "mark_missed", observe_missed)
    monkeypatch.setattr(timers, "mark_announced", observe_announced)
    manifest = FixedPromptManifest.load(
        Path.cwd() / "assets" / "offline-prompts" / "manifest.json"
    )
    player = FixedPromptPlayer(sink, manifest)
    supervisor = TimerRuntimeSupervisor(
        TimerRuntime(timers, SqlTimerRepository()),
        clock,
        player,
        tick_seconds=0.01,
    )
    request = TimerCreate(
        timer_id=uuid4(),
        household_id=household_id,
        session_id=session_id,
        subject_id=subject_id,
        duration_seconds=5,
        label="synthetic timer",
        idempotency_key=uuid4(),
    )
    try:
        async with factory() as uow:
            created = await timers.create_in_uow(
                uow, request, _auth(request, action_name="timer.create")
            )
            await uow.commit()
        assert created.state == "scheduled"
        if due_before_start:
            clock.advance(5)
        await supervisor.start()
        supervisor.require_ready()
        assert supervisor.recovered_count == 0
        if not due_before_start:
            with engine.connect() as db:
                state = db.exec_driver_sql(
                    "SELECT state FROM timers WHERE timer_id=?", (str(request.timer_id),)
                ).scalar_one()
            assert state == "scheduled"
            clock.advance(5)
        await asyncio.wait_for(completed.wait(), timeout=10)
        assert len(terminal) == 1
        assert sink_calls == [terminal[0].claim_id]
        supervisor.require_ready()
        with engine.connect() as db:
            state, claim_id, receipt_id = db.exec_driver_sql(
                "SELECT state,claim_id,announcement_receipt_id FROM timers WHERE timer_id=?",
                (str(request.timer_id),),
            ).one()
        assert claim_id == str(terminal[0].claim_id)
        if unavailable:
            assert sink_failures == ["installed_timer_prompt_sink_unavailable"]
            assert receipt_id is None
            assert state == "scheduled", (
                "Known-unavailable installed playback consumed a real scheduled timer: "
                f"state={state}; supervisor still reports ready"
            )
        else:
            assert sink_failures == []
            assert state == "announced"
            assert receipt_id is not None
    finally:
        await supervisor.stop()
        await factory.aclose()
        engine.dispose()
