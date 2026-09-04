from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from tuntun_core.adapters.local_audio.player import PlaybackReceipt
from tuntun_core.bootstrap.timers import TimerRuntime, TimerRuntimeSupervisor
from tuntun_core.domain.timer import TimerView
from tuntun_core.services.timers.service import TimerAnnouncementCoordinator

NOW = datetime(2026, 9, 4, tzinfo=UTC)


def _timer(state: str = "announcing") -> TimerView:
    claim_id = uuid4() if state in {"announcing", "announced", "missed"} else None
    claimed_at = NOW + timedelta(seconds=5) if claim_id is not None else None
    terminal_at = NOW + timedelta(seconds=6) if state in {"announced", "missed"} else None
    receipt_id = uuid4() if state == "announced" else None
    return TimerView(
        timer_id=uuid4(),
        household_id=uuid4(),
        session_id=uuid4(),
        subject_id=uuid4(),
        created_at=NOW,
        due_at=NOW + timedelta(seconds=5),
        duration_seconds=5,
        state=state,  # type: ignore[arg-type]
        version=2,
        claim_id=claim_id,
        claimed_at=claimed_at,
        announcement_receipt_id=receipt_id,
        terminal_at=terminal_at,
    )


class _TimerBackend:
    def __init__(
        self,
        *,
        recovered: tuple[TimerView, ...] = (),
        claimed: tuple[TimerView, ...] = (),
        claim_error: BaseException | None = None,
        claim_started: asyncio.Event | None = None,
        unblock_claim: asyncio.Event | None = None,
    ) -> None:
        self.recovered = recovered
        self.claimed = claimed
        self.claim_error = claim_error
        self.claim_started = claim_started
        self.unblock_claim = unblock_claim
        self.recover_calls: list[datetime] = []
        self.claim_calls: list[datetime] = []
        self.announced_calls: list[tuple[UUID, UUID, UUID]] = []
        self.missed_calls: list[tuple[UUID, UUID]] = []

    async def recover_interrupted(self, now: datetime) -> tuple[TimerView, ...]:
        self.recover_calls.append(now)
        result, self.recovered = self.recovered, ()
        return result

    async def claim_due(self, now: datetime) -> tuple[TimerView, ...]:
        self.claim_calls.append(now)
        if self.claim_started is not None:
            self.claim_started.set()
        if self.unblock_claim is not None:
            await self.unblock_claim.wait()
        if self.claim_error is not None:
            raise self.claim_error
        result, self.claimed = self.claimed, ()
        return result

    async def mark_announced(
        self,
        timer_id: UUID,
        claim_id: UUID,
        receipt_id: UUID,
    ) -> TimerView:
        self.announced_calls.append((timer_id, claim_id, receipt_id))
        return _timer("announced")

    async def mark_missed(self, timer_id: UUID, claim_id: UUID) -> TimerView:
        self.missed_calls.append((timer_id, claim_id))
        return _timer("missed")


class _Player:
    def __init__(
        self,
        *,
        fail_on_call: int | None = None,
        played: asyncio.Event | None = None,
    ) -> None:
        self.fail_on_call = fail_on_call
        self.played = played
        self.calls: list[tuple[str, UUID]] = []

    def require_prompt(self, prompt_id: str) -> None:
        if prompt_id != "confirm":
            raise ValueError("offline prompt asset unknown")

    async def play(self, prompt_id: str, turn_id: UUID) -> PlaybackReceipt:
        self.calls.append((prompt_id, turn_id))
        if self.played is not None:
            self.played.set()
        if len(self.calls) == self.fail_on_call:
            raise RuntimeError("synthetic playback failure")
        return PlaybackReceipt(
            turn_id=turn_id,
            prompt_id=prompt_id,
            asset_sha256="a" * 64,
            accepted=True,
            reason_code="accepted",
        )


class _Clock:
    def now(self) -> datetime:
        return NOW


class _MisbindingPlayer(_Player):
    async def play(self, prompt_id: str, turn_id: UUID) -> PlaybackReceipt:
        self.calls.append((prompt_id, turn_id))
        return PlaybackReceipt(
            turn_id=uuid4(),
            prompt_id=prompt_id,
            asset_sha256="a" * 64,
            accepted=True,
            reason_code="accepted",
        )


class _WrongPromptPlayer(_Player):
    async def play(self, prompt_id: str, turn_id: UUID) -> PlaybackReceipt:
        self.calls.append((prompt_id, turn_id))
        return PlaybackReceipt(
            turn_id=turn_id,
            prompt_id="unavailable",
            asset_sha256="a" * 64,
            accepted=True,
            reason_code="accepted",
        )


class _MissingPromptPlayer(_Player):
    def require_prompt(self, prompt_id: str) -> None:
        raise ValueError("offline prompt asset unknown")


@pytest.mark.parametrize(
    "prompt_id",
    ("", "Confirm", "../confirm", "confirm tone", "a" * 65),
)
def test_timer_announcement_rejects_invalid_prompt_id_at_composition(
    prompt_id: str,
) -> None:
    with pytest.raises(ValueError, match="timer prompt id must be valid"):
        TimerAnnouncementCoordinator(_TimerBackend(), _Player(), prompt_id=prompt_id)


def test_timer_runtime_supervisor_validates_prompt_asset_before_readiness() -> None:
    timers = _TimerBackend()
    runtime = TimerRuntime(
        service=timers,  # type: ignore[arg-type]
        repository=object(),  # type: ignore[arg-type]
        prompt_id="timer_due",
    )

    with pytest.raises(ValueError, match="offline prompt asset unknown"):
        TimerRuntimeSupervisor(runtime, _Clock(), _MissingPromptPlayer())

    assert timers.recover_calls == []
    assert timers.claim_calls == []


@pytest.mark.asyncio
async def test_timer_announcement_requires_startup_recovery_before_claiming() -> None:
    timers = _TimerBackend(claimed=(_timer(),))
    player = _Player()
    coordinator = TimerAnnouncementCoordinator(timers, player, prompt_id="confirm")

    with pytest.raises(RuntimeError, match="timer coordinator startup recovery required"):
        await coordinator.run_once(NOW)

    assert timers.claim_calls == []
    assert player.calls == []


@pytest.mark.asyncio
async def test_timer_announcement_recovers_interrupted_claims_once_before_playback() -> None:
    recovered = _timer("missed")
    timers = _TimerBackend(recovered=(recovered,))
    player = _Player()
    coordinator = TimerAnnouncementCoordinator(timers, player, prompt_id="confirm")

    assert await coordinator.start(NOW) == (recovered,)
    assert await coordinator.start(NOW) == ()
    assert timers.recover_calls == [NOW]
    assert player.calls == []


@pytest.mark.asyncio
async def test_timer_announcement_claims_before_playback_and_never_retries_failure() -> None:
    first, second = _timer(), _timer()
    assert first.claim_id is not None and second.claim_id is not None
    timers = _TimerBackend(claimed=(first, second))
    player = _Player(fail_on_call=2)
    coordinator = TimerAnnouncementCoordinator(timers, player, prompt_id="confirm")
    await coordinator.start(NOW)

    results = await coordinator.run_once(NOW)

    assert [item.state for item in results] == ["announced", "missed"]
    assert timers.claim_calls == [NOW]
    assert player.calls == [("confirm", first.claim_id), ("confirm", second.claim_id)]
    assert timers.announced_calls[0][:2] == (first.timer_id, first.claim_id)
    assert timers.missed_calls == [(second.timer_id, second.claim_id)]
    assert await coordinator.run_once(NOW) == ()
    assert len(player.calls) == 2


@pytest.mark.asyncio
async def test_timer_announcement_rejects_misbound_playback_receipt_without_replay() -> None:
    claimed = _timer()
    assert claimed.claim_id is not None
    timers = _TimerBackend(claimed=(claimed,))
    player = _MisbindingPlayer()
    coordinator = TimerAnnouncementCoordinator(timers, player, prompt_id="confirm")
    await coordinator.start(NOW)

    with pytest.raises(RuntimeError, match="timer playback receipt invalid"):
        await coordinator.run_once(NOW)

    assert timers.announced_calls == []
    assert timers.missed_calls == []
    assert await coordinator.run_once(NOW) == ()
    assert player.calls == [("confirm", claimed.claim_id)]


@pytest.mark.asyncio
async def test_timer_supervisor_runs_owned_background_tick_after_recovery() -> None:
    claimed = _timer()
    assert claimed.claim_id is not None
    played = asyncio.Event()
    timers = _TimerBackend(claimed=(claimed,))
    player = _Player(played=played)
    runtime = TimerRuntime(
        service=timers,  # type: ignore[arg-type]
        repository=object(),  # type: ignore[arg-type]
        prompt_id="confirm",
    )
    supervisor = TimerRuntimeSupervisor(runtime, _Clock(), player, tick_seconds=0.01)

    await supervisor.start()
    try:
        assert timers.recover_calls == [NOW]
        supervisor.require_ready()

        await asyncio.wait_for(played.wait(), timeout=1)

        assert timers.claim_calls
        assert player.calls == [("confirm", claimed.claim_id)]
        assert timers.announced_calls[0][:2] == (claimed.timer_id, claimed.claim_id)
        supervisor.require_ready()
    finally:
        await supervisor.stop()


@pytest.mark.asyncio
async def test_timer_runtime_supervisor_reports_background_failure_truthfully() -> None:
    claim_started = asyncio.Event()
    timers = _TimerBackend(
        claim_error=RuntimeError("synthetic timer claim failure"),
        claim_started=claim_started,
    )
    player = _Player()
    runtime = TimerRuntime(
        service=timers,  # type: ignore[arg-type]
        repository=object(),  # type: ignore[arg-type]
        prompt_id="confirm",
    )
    supervisor = TimerRuntimeSupervisor(runtime, _Clock(), player, tick_seconds=0.01)

    await supervisor.start()
    try:
        await asyncio.wait_for(claim_started.wait(), timeout=1)
        await asyncio.sleep(0)

        with pytest.raises(RuntimeError, match="timer_runtime_unhealthy"):
            supervisor.require_ready()
    finally:
        await supervisor.stop()


@pytest.mark.asyncio
async def test_timer_runtime_supervisor_stop_cancels_owned_background_ticks() -> None:
    claim_started = asyncio.Event()
    unblock_claim = asyncio.Event()
    timers = _TimerBackend(claim_started=claim_started, unblock_claim=unblock_claim)
    player = _Player()
    runtime = TimerRuntime(
        service=timers,  # type: ignore[arg-type]
        repository=object(),  # type: ignore[arg-type]
        prompt_id="confirm",
    )
    supervisor = TimerRuntimeSupervisor(runtime, _Clock(), player, tick_seconds=0.01)

    await supervisor.start()
    await asyncio.wait_for(claim_started.wait(), timeout=1)
    await asyncio.wait_for(supervisor.stop(), timeout=1)

    assert timers.claim_calls == [NOW]
    assert player.calls == []
    with pytest.raises(RuntimeError, match="timer_runtime_unhealthy"):
        supervisor.require_ready()


@pytest.mark.asyncio
async def test_timer_announcement_rejects_wrong_prompt_receipt_without_replay() -> None:
    claimed = _timer()
    assert claimed.claim_id is not None
    timers = _TimerBackend(claimed=(claimed,))
    player = _WrongPromptPlayer()
    coordinator = TimerAnnouncementCoordinator(timers, player, prompt_id="confirm")
    await coordinator.start(NOW)

    with pytest.raises(RuntimeError, match="timer playback receipt invalid"):
        await coordinator.run_once(NOW)

    assert timers.announced_calls == []
    assert timers.missed_calls == []
    assert await coordinator.run_once(NOW) == ()
    assert player.calls == [("confirm", claimed.claim_id)]
