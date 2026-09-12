from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Iterable
from typing import Any, cast
from uuid import UUID

import pytest
from tuntun_contracts.poc.framing import (
    MAX_FEED_BYTES,
    MAX_TRANSPORT_PCM_FRAME_BYTES,
    TRANSPORT_AUDIO_FORMAT,
    AckPayload,
    ControlFrame,
    ControlKind,
    FrameDecoder,
    PcmFrame,
    PttControl,
    PttInputMode,
    PttSafetyReceipt,
    PttSessionOutcome,
    WireFrame,
    encode_control_frame,
    encode_pcm_frame,
)
from tuntun_contracts.speech import SpeechChunk
from tuntun_core.services.poc.ports import CapturedTurn, PttSendCommit
from tuntun_core.services.poc.wake_playback_supervisor import CoreWakePlaybackSupervisor

TURN_ID = UUID("50000000-0000-4000-8000-000000000001")
OTHER_TURN_ID = UUID("50000000-0000-4000-8000-000000000002")
REQUEST_ID = UUID("51000000-0000-4000-8000-000000000001")
CAPTURE_PCM = b"\x01\x00\x02\x00"
PLAYBACK_PCM = b"\x03\x00\x04\x00"


def _committed() -> PttSendCommit:
    return PttSendCommit.COMMITTED


def _uncommitted() -> PttSendCommit:
    return PttSendCommit.UNCOMMITTED


class _Clock:
    def __init__(self) -> None:
        self.current = 0.0
        self.sleepers: list[tuple[float, asyncio.Event]] = []

    def now(self) -> float:
        return self.current

    async def sleep_until(self, deadline: float) -> None:
        release = asyncio.Event()
        self.sleepers.append((deadline, release))
        await release.wait()

    def expire(self, deadline: float) -> None:
        self.current = deadline
        released = False
        for scheduled, event in self.sleepers:
            if scheduled == deadline:
                event.set()
                released = True
        assert released


class _Pipeline:
    def __init__(
        self,
        clock: _Clock,
        chunks: Iterable[object] | None = None,
    ) -> None:
        self.clock = clock
        self._chunks = tuple(
            chunks
            if chunks is not None
            else (
                SpeechChunk(
                    request_id=REQUEST_ID,
                    sequence=0,
                    pcm=PLAYBACK_PCM,
                    final=False,
                ),
                SpeechChunk(request_id=REQUEST_ID, sequence=1, pcm=b"", final=True),
            )
        )
        self.calls = 0
        self.captures: list[bytes] = []
        self.finalized = 0
        self.quarantine_observations = 0
        self.quarantine_result = True

    async def run(self, captured: CapturedTurn) -> AsyncIterator[SpeechChunk]:
        self.calls += 1
        pcm = captured.claim_pcm()
        self.captures.append(bytes(pcm))
        try:
            for chunk in self._chunks:
                yield cast(SpeechChunk, chunk)
        finally:
            pcm[:] = b"\x00" * len(pcm)
            pcm.clear()
            captured.clear()
            self.finalized += 1

    async def observe_quarantine(self, *, deadline: float) -> bool:
        self.quarantine_observations += 1
        return self.quarantine_result


class _BlockingPipeline(_Pipeline):
    def __init__(self, clock: _Clock) -> None:
        super().__init__(clock)
        self.entered = asyncio.Event()
        self.release = asyncio.Event()
        self.owned_pcm: bytearray | None = None

    async def run(self, captured: CapturedTurn) -> AsyncIterator[SpeechChunk]:
        self.calls += 1
        pcm = captured.claim_pcm()
        self.owned_pcm = pcm
        self.captures.append(bytes(pcm))
        self.entered.set()
        try:
            await self.release.wait()
            yield SpeechChunk(request_id=REQUEST_ID, sequence=0, pcm=PLAYBACK_PCM, final=False)
            yield SpeechChunk(request_id=REQUEST_ID, sequence=1, pcm=b"", final=True)
        finally:
            pcm[:] = b"\x00" * len(pcm)
            pcm.clear()
            captured.clear()
            self.finalized += 1


class _IteratorCloseFailurePipeline(_Pipeline):
    def __init__(self, clock: _Clock) -> None:
        super().__init__(clock)

    def run(self, captured: CapturedTurn) -> AsyncIterator[SpeechChunk]:
        self.calls += 1
        pcm = captured.claim_pcm()
        self.captures.append(bytes(pcm))
        pipeline = self

        class _Stream:
            def __aiter__(self) -> _Stream:
                return self

            async def __anext__(self) -> SpeechChunk:
                raise RuntimeError("private-provider-body")

            async def aclose(self) -> None:
                pcm[:] = b"\x00" * len(pcm)
                pcm.clear()
                captured.clear()
                pipeline.finalized += 1
                raise RuntimeError("private-provider-close")

        return _Stream()


class _Cancellation:
    def __init__(self) -> None:
        self.calls = 0
        self.turn_ids: list[UUID] = []

    async def close_active_transport(self, *, turn_id: UUID) -> None:
        self.calls += 1
        self.turn_ids.append(turn_id)


class _Bridge:
    def __init__(
        self,
        *,
        auto_ready: bool = True,
        receipt_complete: bool = True,
        receipt_on_playback_end: bool = True,
        receipt_on_abort: bool = True,
        eof_after_open: bool = False,
        poison_after_open: bool = False,
        block_pcm: bool = False,
        block_pcm_after: int = 0,
        uncommitted_pcm: bool = False,
        uncommitted_ack: bool = False,
    ) -> None:
        self.incoming: asyncio.Queue[bytes] = asyncio.Queue()
        self.decoder = FrameDecoder()
        self.sent: list[WireFrame] = []
        self.send_priorities: list[bool] = []
        self.receive_limits: list[int] = []
        self.edge_sequence = 0
        self.closed = 0
        self.auto_ready = auto_ready
        self.receipt_complete = receipt_complete
        self.receipt_on_playback_end = receipt_on_playback_end
        self.receipt_on_abort = receipt_on_abort
        self.eof_after_open = eof_after_open
        self.poison_after_open = poison_after_open
        self.block_pcm = block_pcm
        self.block_pcm_after = block_pcm_after
        self.uncommitted_pcm = uncommitted_pcm
        self.uncommitted_ack = uncommitted_ack
        self.pcm_send_entered = asyncio.Event()
        self.pcm_permits = asyncio.Semaphore(0)
        self.session_open_sent = asyncio.Event()
        self.output_fenced = False
        self.pcm_send_calls = 0

    def _edge_control(self, control: PttControl) -> None:
        self.incoming.put_nowait(encode_control_frame(sequence=self.edge_sequence, control=control))
        self.edge_sequence += 1

    def _edge_pcm(self, *, turn_id: UUID = TURN_ID, pcm: bytes = CAPTURE_PCM) -> None:
        self.incoming.put_nowait(
            encode_pcm_frame(turn_id=turn_id, sequence=self.edge_sequence, pcm=pcm)
        )
        self.edge_sequence += 1

    def _receipt(self) -> None:
        self._edge_control(
            PttControl.safety_receipt(
                TURN_ID,
                PttSafetyReceipt(
                    turn_id=TURN_ID,
                    new_capture_rejected=True,
                    recording_stopped=True,
                    playback_stopped=True,
                    motion_stopped=True,
                    audio_reactive_disabled=True,
                    owned_buffers_cleared=self.receipt_complete,
                ),
            )
        )

    def edge_stop_with_receipt(self) -> None:
        self._edge_control(PttControl.stop(TURN_ID))
        self._receipt()

    async def receive(self, max_bytes: int) -> bytes:
        self.receive_limits.append(max_bytes)
        return await self.incoming.get()

    async def send(self, frame: bytes, *, priority: bool = False) -> PttSendCommit:
        preview = FrameDecoder().feed(frame)
        assert len(preview) == 1
        wire = preview[0]
        if self.output_fenced:
            return _uncommitted()
        if isinstance(wire, ControlFrame) and wire.control.kind is ControlKind.SESSION_OPEN:
            self.session_open_sent.set()
        if isinstance(wire, PcmFrame):
            self.pcm_send_calls += 1
            self.pcm_send_entered.set()
            if self.uncommitted_pcm:
                return _uncommitted()
            if self.block_pcm or (
                self.block_pcm_after > 0 and self.pcm_send_calls > self.block_pcm_after
            ):
                await self.pcm_permits.acquire()
        if (
            isinstance(wire, ControlFrame)
            and wire.control.kind is ControlKind.SAFETY_ACK
            and self.uncommitted_ack
        ):
            return _uncommitted()
        if self.output_fenced:
            return _uncommitted()
        decoded = self.decoder.feed(frame)
        assert len(decoded) == 1
        wire = decoded[0]
        self.sent.append(wire)
        self.send_priorities.append(priority)
        if not isinstance(wire, ControlFrame):
            return _committed()
        kind = wire.control.kind
        if kind is ControlKind.SESSION_OPEN:
            if self.poison_after_open:
                self.incoming.put_nowait(b"X" * 32)
                return _committed()
            if self.eof_after_open:
                self.incoming.put_nowait(b"")
                return _committed()
            if self.auto_ready:
                self._edge_control(PttControl.session_ready(TURN_ID, PttInputMode.REACHY_LOCAL))
        elif (
            kind is ControlKind.PLAYBACK_END
            and self.receipt_on_playback_end
            or kind is ControlKind.ABORT
            and self.receipt_on_abort
        ):
            self._receipt()
        return _committed()

    def close(self) -> Awaitable[None]:
        self.output_fenced = True

        async def finish_close() -> None:
            self.closed += 1
            self.incoming.put_nowait(b"")

        return finish_close()


class _FailingSendBridge(_Bridge):
    async def send(self, frame: bytes, *, priority: bool = False) -> PttSendCommit:
        decoded = FrameDecoder().feed(frame)
        if decoded and isinstance(decoded[0], PcmFrame):
            raise RuntimeError("private-bridge-send-failure")
        return await super().send(frame, priority=priority)


class _StopAfterFirstPcmBridge(_Bridge):
    async def send(self, frame: bytes, *, priority: bool = False) -> PttSendCommit:
        decoded = FrameDecoder().feed(frame)
        result = await super().send(frame, priority=priority)
        if decoded and isinstance(decoded[0], PcmFrame) and self.pcm_send_calls == 1:
            self._edge_control(PttControl.stop(TURN_ID))
        return result


class _HangingCloseBridge(_Bridge):
    def __init__(self) -> None:
        super().__init__(eof_after_open=True)
        self.close_entered = asyncio.Event()

    def close(self) -> Awaitable[None]:
        self.output_fenced = True

        async def finish_close() -> None:
            self.closed += 1
            self.close_entered.set()
            await asyncio.Event().wait()

        return finish_close()


def _captured(
    pcm: bytearray | None = None,
    *,
    handoff_generation: int | None = 1,
) -> CapturedTurn:
    return CapturedTurn.take_ownership(
        turn_id=TURN_ID,
        audio_format=TRANSPORT_AUDIO_FORMAT,
        pcm=bytearray(CAPTURE_PCM) if pcm is None else pcm,
        handoff_generation=handoff_generation,
    )


def _supervisor(
    *,
    clock: _Clock,
    bridge: _Bridge,
    pipeline: _Pipeline,
    cancellation: _Cancellation | None = None,
) -> CoreWakePlaybackSupervisor:
    return CoreWakePlaybackSupervisor(
        bridge=bridge,
        pipeline=pipeline,
        provider_cancellation=_Cancellation() if cancellation is None else cancellation,
        clock=clock,
    )


def _control_kinds(bridge: _Bridge) -> list[ControlKind]:
    return [frame.control.kind for frame in bridge.sent if isinstance(frame, ControlFrame)]


def _sent_ack_payloads(bridge: _Bridge) -> list[AckPayload]:
    return [
        cast(AckPayload, frame.control.payload)
        for frame in bridge.sent
        if isinstance(frame, ControlFrame) and frame.control.kind is ControlKind.SAFETY_ACK
    ]


@pytest.mark.asyncio
async def test_happy_path_plays_owned_turn_once_and_never_emits_capture_or_ptt_controls() -> None:
    clock = _Clock()
    bridge = _Bridge()
    pipeline = _Pipeline(clock)
    pcm = bytearray(CAPTURE_PCM)
    supervisor = _supervisor(clock=clock, bridge=bridge, pipeline=pipeline)

    outcome = await asyncio.wait_for(supervisor.run(_captured(pcm)), timeout=1)

    assert outcome is PttSessionOutcome.COMPLETED
    assert pipeline.calls == 1
    assert pipeline.captures == [CAPTURE_PCM]
    assert pipeline.finalized == 1
    assert pcm == bytearray()
    assert bridge.closed == 1
    assert bridge.receive_limits and set(bridge.receive_limits) == {MAX_FEED_BYTES}
    assert [frame.sequence for frame in bridge.sent] == list(range(len(bridge.sent)))
    assert _control_kinds(bridge) == [
        ControlKind.SESSION_OPEN,
        ControlKind.PLAYBACK_START,
        ControlKind.PLAYBACK_END,
        ControlKind.SAFETY_ACK,
    ]
    assert [frame.pcm for frame in bridge.sent if isinstance(frame, PcmFrame)] == [PLAYBACK_PCM]
    assert not {
        ControlKind.HEARTBEAT,
        ControlKind.PTT_START,
        ControlKind.PTT_SUBMIT,
        ControlKind.CAPTURE_START,
        ControlKind.CAPTURE_END,
    }.intersection(_control_kinds(bridge))
    assert _sent_ack_payloads(bridge) == [AckPayload(accepted=True)]

    with pytest.raises(RuntimeError, match="^core-wake-playback-already-run$"):
        await supervisor.run(_captured())


def test_constructor_requires_shared_pipeline_clock() -> None:
    clock = _Clock()

    with pytest.raises(ValueError, match="^invalid-core-wake-playback-supervisor$"):
        _supervisor(clock=clock, bridge=_Bridge(), pipeline=_Pipeline(_Clock()))


@pytest.mark.asyncio
@pytest.mark.parametrize("generation", [None, 0])
async def test_invalid_or_missing_wake_generation_is_rejected_and_clears_capture(
    generation: int | None,
) -> None:
    clock = _Clock()
    bridge = _Bridge()
    pipeline = _Pipeline(clock)
    pcm = bytearray(CAPTURE_PCM)

    with pytest.raises(ValueError, match="^invalid-core-wake-playback-captured-turn$"):
        await _supervisor(clock=clock, bridge=bridge, pipeline=pipeline).run(
            _captured(pcm, handoff_generation=generation)
        )

    assert pcm == bytearray()
    assert pipeline.calls == 0
    assert bridge.sent == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "chunks",
    [
        pytest.param(
            (SpeechChunk(request_id=REQUEST_ID, sequence=0, pcm=PLAYBACK_PCM, final=False),),
            id="missing-final",
        ),
        pytest.param(
            (
                SpeechChunk(request_id=REQUEST_ID, sequence=0, pcm=PLAYBACK_PCM, final=False),
                SpeechChunk(request_id=REQUEST_ID, sequence=0, pcm=b"", final=True),
            ),
            id="duplicate-sequence",
        ),
        pytest.param(
            (SpeechChunk(request_id=REQUEST_ID, sequence=0, pcm=PLAYBACK_PCM, final=True),),
            id="pcm-on-final",
        ),
        pytest.param(
            (
                SpeechChunk(request_id=REQUEST_ID, sequence=0, pcm=b"", final=False),
                SpeechChunk(request_id=REQUEST_ID, sequence=1, pcm=b"", final=True),
            ),
            id="empty-nonfinal",
        ),
        pytest.param(
            (
                SpeechChunk(request_id=REQUEST_ID, sequence=0, pcm=b"\x01", final=False),
                SpeechChunk(request_id=REQUEST_ID, sequence=1, pcm=b"", final=True),
            ),
            id="odd-pcm",
        ),
        pytest.param(
            (
                SpeechChunk(
                    request_id=REQUEST_ID,
                    sequence=0,
                    pcm=b"\x00" * (MAX_TRANSPORT_PCM_FRAME_BYTES + 2),
                    final=False,
                ),
                SpeechChunk(request_id=REQUEST_ID, sequence=1, pcm=b"", final=True),
            ),
            id="oversized-frame",
        ),
        pytest.param(
            tuple(
                SpeechChunk(
                    request_id=REQUEST_ID,
                    sequence=sequence,
                    pcm=b"\x00" * MAX_TRANSPORT_PCM_FRAME_BYTES,
                    final=False,
                )
                for sequence in range(426)
            )
            + (SpeechChunk(request_id=REQUEST_ID, sequence=426, pcm=b"", final=True),),
            id="too-long-content",
        ),
    ],
)
async def test_provider_schema_or_bounds_failure_wipes_capture_and_runs_receipted_cleanup(
    chunks: tuple[SpeechChunk, ...],
) -> None:
    clock = _Clock()
    bridge = _Bridge()
    pipeline = _Pipeline(clock, chunks)
    cancellation = _Cancellation()
    pcm = bytearray(CAPTURE_PCM)

    outcome = await asyncio.wait_for(
        _supervisor(
            clock=clock,
            bridge=bridge,
            pipeline=pipeline,
            cancellation=cancellation,
        ).run(_captured(pcm)),
        timeout=1,
    )

    assert outcome is PttSessionOutcome.PROVIDER_FAILED
    assert pcm == bytearray()
    assert pipeline.finalized == 1
    assert cancellation.turn_ids == [TURN_ID]
    assert not any(isinstance(frame, PcmFrame) for frame in bridge.sent)
    assert ControlKind.ABORT in _control_kinds(bridge)
    assert _control_kinds(bridge)[-1] is ControlKind.SAFETY_ACK


@pytest.mark.asyncio
async def test_provider_iterator_close_failure_maps_to_provider_failed_and_cleans_up() -> None:
    clock = _Clock()
    bridge = _Bridge()
    pipeline = _IteratorCloseFailurePipeline(clock)
    cancellation = _Cancellation()

    outcome = await asyncio.wait_for(
        _supervisor(
            clock=clock,
            bridge=bridge,
            pipeline=pipeline,
            cancellation=cancellation,
        ).run(_captured()),
        timeout=1,
    )

    assert outcome is PttSessionOutcome.PROVIDER_FAILED
    assert pipeline.finalized == 1
    assert cancellation.turn_ids == [TURN_ID]
    assert ControlKind.ABORT in _control_kinds(bridge)
    assert ControlKind.SAFETY_ACK in _control_kinds(bridge)


@pytest.mark.asyncio
async def test_provider_timeout_cancels_provider_transport_and_cleans_up() -> None:
    clock = _Clock()
    bridge = _Bridge()
    pipeline = _BlockingPipeline(clock)
    cancellation = _Cancellation()
    supervisor = _supervisor(
        clock=clock,
        bridge=bridge,
        pipeline=pipeline,
        cancellation=cancellation,
    )
    run = asyncio.create_task(supervisor.run(_captured()))

    await asyncio.wait_for(pipeline.entered.wait(), timeout=1)
    clock.expire(120.0)

    outcome = await asyncio.wait_for(run, timeout=5)

    assert outcome is PttSessionOutcome.PROVIDER_FAILED
    assert cancellation.turn_ids == [TURN_ID]
    assert pipeline.owned_pcm == bytearray()
    assert ControlKind.ABORT in _control_kinds(bridge)
    assert ControlKind.SAFETY_ACK in _control_kinds(bridge)


@pytest.mark.asyncio
async def test_edge_stop_during_provider_latches_cancelled_and_closes_provider_transport() -> None:
    clock = _Clock()
    bridge = _Bridge()
    pipeline = _BlockingPipeline(clock)
    cancellation = _Cancellation()
    supervisor = _supervisor(
        clock=clock,
        bridge=bridge,
        pipeline=pipeline,
        cancellation=cancellation,
    )
    run = asyncio.create_task(supervisor.run(_captured()))

    await asyncio.wait_for(pipeline.entered.wait(), timeout=1)
    bridge.edge_stop_with_receipt()

    outcome = await asyncio.wait_for(run, timeout=5)

    assert outcome is PttSessionOutcome.CANCELLED
    assert cancellation.turn_ids == [TURN_ID]
    assert pipeline.owned_pcm == bytearray()
    assert _control_kinds(bridge)[-1] is ControlKind.SAFETY_ACK


@pytest.mark.asyncio
async def test_edge_stop_during_playback_without_exact_playback_end_fails_closed() -> None:
    clock = _Clock()
    bridge = _StopAfterFirstPcmBridge()
    pipeline = _Pipeline(
        clock,
        (
            SpeechChunk(
                request_id=REQUEST_ID,
                sequence=0,
                pcm=b"\x05\x00" * (MAX_TRANSPORT_PCM_FRAME_BYTES // 2),
                final=False,
            ),
            SpeechChunk(
                request_id=REQUEST_ID,
                sequence=1,
                pcm=b"\x06\x00" * (MAX_TRANSPORT_PCM_FRAME_BYTES // 2),
                final=False,
            ),
            SpeechChunk(request_id=REQUEST_ID, sequence=2, pcm=b"", final=True),
        ),
    )
    cancellation = _Cancellation()
    supervisor = _supervisor(
        clock=clock,
        bridge=bridge,
        pipeline=pipeline,
        cancellation=cancellation,
    )
    outcome = await asyncio.wait_for(supervisor.run(_captured()), timeout=5)

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert cancellation.turn_ids == [TURN_ID]
    assert ControlKind.ABORT in _control_kinds(bridge)
    assert ControlKind.SAFETY_ACK not in _control_kinds(bridge)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "feed",
    [
        pytest.param(lambda bridge: bridge._edge_pcm(), id="edge-pcm"),
        pytest.param(
            lambda bridge: bridge._edge_control(
                PttControl.capture_start(TURN_ID, TRANSPORT_AUDIO_FORMAT)
            ),
            id="edge-capture-control",
        ),
        pytest.param(
            lambda bridge: bridge._edge_control(PttControl.ptt_start(TURN_ID)),
            id="edge-ptt-control",
        ),
        pytest.param(lambda bridge: bridge._edge_pcm(turn_id=OTHER_TURN_ID), id="wrong-turn"),
    ],
)
async def test_malicious_edge_frames_fail_closed_without_ack(
    feed: Any,
) -> None:
    clock = _Clock()
    bridge = _Bridge(auto_ready=False)
    pipeline = _Pipeline(clock)
    supervisor = _supervisor(clock=clock, bridge=bridge, pipeline=pipeline)
    run = asyncio.create_task(supervisor.run(_captured()))

    await asyncio.wait_for(bridge.session_open_sent.wait(), timeout=1)
    bridge._edge_control(PttControl.session_ready(TURN_ID, PttInputMode.REACHY_LOCAL))
    feed(bridge)

    outcome = await asyncio.wait_for(run, timeout=1)

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert pipeline.calls == 0
    assert ControlKind.SAFETY_ACK not in _control_kinds(bridge)


@pytest.mark.asyncio
async def test_early_receipt_before_playback_end_fails_closed_without_ack() -> None:
    clock = _Clock()
    bridge = _Bridge(auto_ready=False)
    pipeline = _Pipeline(clock)
    supervisor = _supervisor(clock=clock, bridge=bridge, pipeline=pipeline)
    run = asyncio.create_task(supervisor.run(_captured()))

    await asyncio.wait_for(bridge.session_open_sent.wait(), timeout=1)
    bridge._edge_control(PttControl.session_ready(TURN_ID, PttInputMode.REACHY_LOCAL))
    bridge._receipt()

    outcome = await asyncio.wait_for(run, timeout=1)

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert ControlKind.SAFETY_ACK not in _control_kinds(bridge)


@pytest.mark.asyncio
async def test_incomplete_receipt_is_acknowledged_false_and_fails_closed() -> None:
    clock = _Clock()
    bridge = _Bridge(receipt_complete=False)
    pipeline = _Pipeline(clock)

    outcome = await asyncio.wait_for(
        _supervisor(clock=clock, bridge=bridge, pipeline=pipeline).run(_captured()),
        timeout=5,
    )

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert _sent_ack_payloads(bridge) == [AckPayload(accepted=False)]


@pytest.mark.asyncio
async def test_missing_receipt_after_playback_end_fails_cleanup_incomplete_without_ack() -> None:
    clock = _Clock()
    bridge = _Bridge(receipt_on_playback_end=False)
    pipeline = _Pipeline(clock)
    supervisor = _supervisor(clock=clock, bridge=bridge, pipeline=pipeline)
    run = asyncio.create_task(supervisor.run(_captured()))

    while ControlKind.PLAYBACK_END not in _control_kinds(bridge):
        await asyncio.sleep(0)
    while not any(deadline == 3.5 for deadline, _ in clock.sleepers):
        await asyncio.sleep(0)
    clock.expire(3.5)

    outcome = await asyncio.wait_for(run, timeout=1)

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert ControlKind.ABORT in _control_kinds(bridge)
    assert ControlKind.SAFETY_ACK in _control_kinds(bridge)


@pytest.mark.asyncio
async def test_uncommitted_playback_send_maps_to_playback_failed_with_receipted_cleanup() -> None:
    clock = _Clock()
    bridge = _Bridge(uncommitted_pcm=True)
    pipeline = _Pipeline(clock)

    outcome = await asyncio.wait_for(
        _supervisor(clock=clock, bridge=bridge, pipeline=pipeline).run(_captured()),
        timeout=5,
    )

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE


@pytest.mark.asyncio
async def test_uncommitted_safety_ack_downgrades_to_cleanup_incomplete() -> None:
    clock = _Clock()
    bridge = _Bridge(uncommitted_ack=True)
    pipeline = _Pipeline(clock)

    outcome = await asyncio.wait_for(
        _supervisor(clock=clock, bridge=bridge, pipeline=pipeline).run(_captured()),
        timeout=5,
    )

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE


@pytest.mark.asyncio
async def test_bridge_send_failure_maps_to_playback_failed_with_cleanup() -> None:
    clock = _Clock()
    bridge = _FailingSendBridge()
    pipeline = _Pipeline(clock)

    outcome = await asyncio.wait_for(
        _supervisor(clock=clock, bridge=bridge, pipeline=pipeline).run(_captured()),
        timeout=5,
    )

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE


@pytest.mark.asyncio
async def test_bridge_eof_after_session_open_fails_cleanup_incomplete() -> None:
    clock = _Clock()
    bridge = _Bridge(eof_after_open=True)
    pipeline = _Pipeline(clock)

    outcome = await asyncio.wait_for(
        _supervisor(clock=clock, bridge=bridge, pipeline=pipeline).run(_captured()),
        timeout=1,
    )

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert pipeline.calls == 0


@pytest.mark.asyncio
async def test_bridge_close_hang_is_reported_as_cleanup_incomplete() -> None:
    clock = _Clock()
    bridge = _HangingCloseBridge()
    pipeline = _Pipeline(clock)

    outcome = await asyncio.wait_for(
        _supervisor(clock=clock, bridge=bridge, pipeline=pipeline).run(_captured()),
        timeout=5,
    )

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert bridge.close_entered.is_set()


@pytest.mark.asyncio
async def test_pipeline_quarantine_failure_downgrades_otherwise_successful_turn() -> None:
    clock = _Clock()
    bridge = _Bridge()
    pipeline = _Pipeline(clock)
    pipeline.quarantine_result = False

    outcome = await asyncio.wait_for(
        _supervisor(clock=clock, bridge=bridge, pipeline=pipeline).run(_captured()),
        timeout=1,
    )

    assert outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
    assert pipeline.quarantine_observations == 1


@pytest.mark.asyncio
async def test_external_cancellation_runs_receipted_cleanup_then_reraises_cancelled_error() -> None:
    clock = _Clock()
    bridge = _Bridge()
    pipeline = _BlockingPipeline(clock)
    cancellation = _Cancellation()
    supervisor = _supervisor(
        clock=clock,
        bridge=bridge,
        pipeline=pipeline,
        cancellation=cancellation,
    )
    run = asyncio.create_task(supervisor.run(_captured()))

    await asyncio.wait_for(pipeline.entered.wait(), timeout=1)
    run.cancel()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(run, timeout=1)

    assert cancellation.turn_ids == [TURN_ID]
    assert ControlKind.ABORT in _control_kinds(bridge)
    assert ControlKind.SAFETY_ACK in _control_kinds(bridge)


@pytest.mark.asyncio
async def test_base_exception_from_provider_is_reraised_after_cleanup() -> None:
    class _FatalProbe(BaseException):
        pass

    class _FatalPipeline(_Pipeline):
        async def run(self, captured: CapturedTurn) -> AsyncIterator[SpeechChunk]:
            pcm = captured.claim_pcm()
            try:
                raise _FatalProbe
                yield SpeechChunk(request_id=REQUEST_ID, sequence=0, pcm=b"", final=True)
            finally:
                pcm[:] = b"\x00" * len(pcm)
                pcm.clear()
                captured.clear()

    clock = _Clock()
    bridge = _Bridge()
    pipeline = _FatalPipeline(clock)
    cancellation = _Cancellation()

    with pytest.raises(_FatalProbe):
        await asyncio.wait_for(
            _supervisor(
                clock=clock,
                bridge=bridge,
                pipeline=pipeline,
                cancellation=cancellation,
            ).run(_captured()),
            timeout=1,
        )

    assert cancellation.turn_ids == [TURN_ID]
    assert ControlKind.ABORT in _control_kinds(bridge)
    assert ControlKind.SAFETY_ACK in _control_kinds(bridge)
