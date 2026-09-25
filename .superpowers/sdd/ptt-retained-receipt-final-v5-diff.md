# ptt-retained-receipt incremental review final-v5

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-retained-receipt-review-before/apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py
index 4b7bcd4..8724a85 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-retained-receipt-review-before/apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py
@@ -62,20 +62,21 @@ class SshPttBridge:
         turn_id: UUID,
         input_mode: PttInputMode,
         expected_generation: int,
     ) -> None:
         self._process = process
         self._turn_id = turn_id
         self._input_mode = input_mode
         self._expected_generation = expected_generation
         self._guard = PttDuplexGuard(turn_id=turn_id, input_mode=input_mode)
         self._receive_decoder = FrameDecoder()
+        self._receive_decoder_finished = False
         self._closed = False
         self._cleanup_started = False
         self._final_outcome: PttSessionOutcome | None = None
         self._final_safety_receipt: PttSafetyReceipt | None = None
         self._next_core_sequence = 0
         self._next_edge_sequence = 0
         self._now = 0.0
         self._close_lock = asyncio.Lock()
 
     @classmethod
@@ -138,42 +139,51 @@ class SshPttBridge:
     async def send(
         self,
         frame: bytes,
         *,
         priority: bool = False,
     ) -> PttSendCommit:
         if self._closed:
             raise SshPttBridgeError()
         if type(priority) is not bool:
             raise SshPttBridgeError()
+        committed_outcome: PttSessionOutcome | None = None
         try:
-            parsed = _decode_one_frame(frame)
+            try:
+                parsed = _decode_one_frame(frame)
+            except (SshPttBridgeError, FrameProtocolError):
+                self._guard.abort()
+                raise
             self._guard.accept(StreamDirection.CORE_TO_EDGE, parsed, now=self._tick())
             self._next_core_sequence = max(self._next_core_sequence, parsed.sequence + 1)
             if isinstance(parsed, ControlFrame):
                 if parsed.control.kind in {
                     ControlKind.ABORT,
                     ControlKind.ERROR,
                     ControlKind.SAFETY_ACK,
                 }:
                     self._cleanup_started = True
                 if parsed.control.kind is ControlKind.SAFETY_ACK:
                     if not isinstance(parsed.control.payload, AckPayload):
                         raise SshPttBridgeError()
-                    self._final_outcome = (
+                    committed_outcome = (
                         PttSessionOutcome.COMPLETED
                         if parsed.control.payload.accepted
                         else PttSessionOutcome.CLEANUP_INCOMPLETE
                     )
             await self._process.write(frame)
+            if committed_outcome is not None:
+                self._publish_committed_outcome(committed_outcome)
             return PttSendCommit.COMMITTED
         except asyncio.CancelledError as error:
+            if committed_outcome is not None:
+                self._publish_committed_outcome(committed_outcome)
             await self._fail_closed(PttErrorReason.PROTOCOL_REJECTED, primary_error=error)
             # SshForcedCommandProcess.write admits the complete frame synchronously before its
             # first cancellation point (the drain).  Resolve this cancellation tie as committed
             # so the supervisor cannot roll back its duplex guard after bytes entered the pipe.
             return PttSendCommit.COMMITTED
         except (SshPttBridgeError, FrameProtocolError, SshBridgeError):
             bridge_error = SshPttBridgeError()
             await self._fail_closed(
                 PttErrorReason.PROTOCOL_REJECTED,
                 primary_error=bridge_error,
@@ -181,23 +191,28 @@ class SshPttBridge:
             raise bridge_error from None
 
     async def receive(self, max_bytes: int) -> bytes:
         if self._closed:
             raise SshPttBridgeError()
         try:
             if type(max_bytes) is not int or not 1 <= max_bytes <= MAX_FEED_BYTES:
                 raise SshPttBridgeError()
             raw = await self._process.read(max_bytes)
             if not raw:
+                self._finish_receive_decoder()
                 await self._fail_closed(PttErrorReason.PEER_CLOSED)
                 return b""
-            frames = self._receive_decoder.feed(raw)
+            try:
+                frames = self._receive_decoder.feed(raw)
+            except FrameProtocolError:
+                self._guard.abort()
+                raise
             for frame in frames:
                 self._guard.accept(StreamDirection.EDGE_TO_CORE, frame, now=self._tick())
                 self._next_edge_sequence = max(self._next_edge_sequence, frame.sequence + 1)
                 if isinstance(frame, ControlFrame):
                     self._observe_edge_control(frame.control)
             return raw
         except asyncio.CancelledError as error:
             await self._fail_closed(PttErrorReason.PROTOCOL_REJECTED, primary_error=error)
             raise
         except (SshPttBridgeError, FrameProtocolError, SshBridgeError):
@@ -250,94 +265,127 @@ class SshPttBridge:
             elif isinstance(close_error, asyncio.CancelledError):
                 raise
             else:
                 raise SshPttBridgeError() from None
         if local_error is not None and primary_error is None:
             raise local_error
 
     def _force_cleanup_incomplete(self) -> None:
         self._final_outcome = PttSessionOutcome.CLEANUP_INCOMPLETE
 
+    def _publish_committed_outcome(self, outcome: PttSessionOutcome) -> None:
+        if self._final_outcome is not PttSessionOutcome.CLEANUP_INCOMPLETE:
+            self._final_outcome = outcome
+
     async def _cleanup_protocol(self, reason: PttErrorReason) -> None:
         if self._final_outcome is not None:
             return
         if not self._cleanup_started:
             abort = encode_control_frame(
                 sequence=self._next_core_sequence,
                 control=PttControl.abort(self._turn_id, reason),
             )
             with contextlib.suppress(SshPttBridgeError, FrameProtocolError):
                 self._guard.accept(
                     StreamDirection.CORE_TO_EDGE,
                     _decode_one_frame(abort),
                     now=self._tick(),
                 )
             self._next_core_sequence += 1
             self._cleanup_started = True
             with contextlib.suppress(SshBridgeError):
                 await self._process.write(abort)
+        received_receipt = self._final_safety_receipt
+        if received_receipt is None:
+            try:
+                receipt = await asyncio.wait_for(
+                    self._read_until_receipt(),
+                    timeout=PTT_CLEANUP_SECONDS,
+                )
+            except (TimeoutError, SshBridgeError, FrameProtocolError):
+                self._force_cleanup_incomplete()
+                return
+            if receipt is None:
+                self._force_cleanup_incomplete()
+                return
+            received_receipt = receipt.receipt
         try:
-            receipt = await asyncio.wait_for(
-                self._read_until_receipt(),
-                timeout=PTT_CLEANUP_SECONDS,
-            )
-        except (TimeoutError, SshBridgeError, FrameProtocolError):
-            self._final_outcome = PttSessionOutcome.CLEANUP_INCOMPLETE
-            return
-        if receipt is None:
-            self._final_outcome = PttSessionOutcome.CLEANUP_INCOMPLETE
+            self._finish_receive_decoder()
+        except FrameProtocolError:
+            self._force_cleanup_incomplete()
             return
-        accepted = receipt.receipt.is_complete()
+        accepted = received_receipt.is_complete()
         ack = encode_control_frame(
             sequence=self._next_core_sequence,
             control=PttControl.safety_ack(self._turn_id, accepted=accepted),
         )
-        self._next_core_sequence += 1
         try:
+            self._guard.accept(
+                StreamDirection.CORE_TO_EDGE,
+                _decode_one_frame(ack),
+                now=self._tick(),
+            )
+            self._next_core_sequence += 1
             await self._process.write(ack)
-        except SshBridgeError:
-            self._final_outcome = PttSessionOutcome.CLEANUP_INCOMPLETE
+        except (SshBridgeError, FrameProtocolError):
+            self._force_cleanup_incomplete()
             return
         self._final_outcome = (
             _reason_to_outcome(reason) if accepted else PttSessionOutcome.CLEANUP_INCOMPLETE
         )
 
     async def _read_until_receipt(self) -> SafetyPayload | None:
         while True:
             raw = await self._process.read(MAX_FEED_BYTES)
             if not raw:
+                self._finish_receive_decoder()
                 return None
-            frames = self._receive_decoder.feed(raw)
+            try:
+                frames = self._receive_decoder.feed(raw)
+            except FrameProtocolError:
+                self._guard.abort()
+                raise
+            received_receipt: SafetyPayload | None = None
             for frame in frames:
                 self._guard.accept(StreamDirection.EDGE_TO_CORE, frame, now=self._tick())
                 self._next_edge_sequence = max(self._next_edge_sequence, frame.sequence + 1)
                 if isinstance(frame, ControlFrame):
                     self._observe_edge_control(frame.control)
                     if frame.control.kind is ControlKind.SAFETY_RECEIPT:
                         if not isinstance(frame.control.payload, SafetyPayload):
                             raise FrameProtocolError(FrameErrorCode.INVALID_CONTROL)
-                        return frame.control.payload
+                        received_receipt = frame.control.payload
+            if received_receipt is not None:
+                return received_receipt
 
     def _observe_edge_control(self, control: PttControl) -> None:
         if control.kind in {ControlKind.STOP, ControlKind.CANCEL, ControlKind.ERROR}:
             self._cleanup_started = True
         if control.kind is ControlKind.SAFETY_RECEIPT and isinstance(
             control.payload, SafetyPayload
         ):
             self._final_safety_receipt = control.payload.receipt
-            if not control.payload.receipt.is_complete():
-                self._final_outcome = PttSessionOutcome.CLEANUP_INCOMPLETE
 
     def _tick(self) -> float:
         self._now += 0.001
         return self._now
 
+    def _finish_receive_decoder(self) -> None:
+        if self._receive_decoder_finished:
+            return
+        try:
+            self._receive_decoder.finish()
+        except FrameProtocolError:
+            self._guard.abort()
+            raise
+        self._receive_decoder_finished = True
+
 
 def _decode_one_frame(raw: bytes) -> ControlFrame | PcmFrame:
     decoder = FrameDecoder()
     frames = decoder.feed(raw)
     decoder.finish()
     if len(frames) != 1:
         raise SshPttBridgeError()
     return frames[0]
 
 

## tests/unit/poc/test_ssh_ptt.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-retained-receipt-review-before/tests/unit/poc/test_ssh_ptt.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/poc/test_ssh_ptt.py
index 19769eb..e46d15d 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-retained-receipt-review-before/tests/unit/poc/test_ssh_ptt.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/poc/test_ssh_ptt.py
@@ -18,20 +18,22 @@ from tuntun_contracts.poc.framing import (
     PttSafetyReceipt,
     PttSessionOutcome,
     encode_control_frame,
 )
 from tuntun_core.adapters.reachy.commissioning import (
     ReachyA05CommissioningRepository,
     ReachyA05CommissioningStateV1,
     ReachyA05StateStatus,
 )
 from tuntun_core.adapters.reachy.ssh_forced import (
+    SshBridgeError,
+    SshBridgeErrorCode,
     SshDispatcherResponse,
 )
 from tuntun_core.adapters.reachy.ssh_ptt import SshPttBridge, SshPttBridgeError
 from tuntun_core.services.poc.ports import PttSendCommit
 
 from tests.fixtures.reachy_a05_commissioning import (
     private_repository,
     publish_state_with_status,
     valid_expectation,
 )
@@ -126,20 +128,79 @@ class _AckFailingProcess(_FakeProcess):
         super().__init__(stdout)
         self.stdin = _AckFailingStdin()
 
 
 class _CancelOnReadProcess(_FakeProcess):
     def __init__(self, stdout: bytes) -> None:
         super().__init__(stdout)
         self.stdout = _CancelOnReadStdout(stdout)
 
 
+class _SyntheticBridgeProcess:
+    def __init__(
+        self,
+        reads: list[bytes],
+        *,
+        ack_error: BaseException | None = None,
+    ) -> None:
+        self.reads = reads
+        self.ack_error = ack_error
+        self.writes: list[bytes] = []
+        self.events: list[tuple[str, bytes | None]] = []
+        self.read_calls = 0
+        self.close_calls = 0
+
+    async def write(self, data: bytes) -> None:
+        if (
+            self.ack_error is not None
+            and _decode_control_frame(data).control.kind.value == "safety_ack"
+        ):
+            self.events.append(("ack_error", data))
+            raise self.ack_error
+        self.events.append(("write", data))
+        self.writes.append(data)
+
+    async def read(self, _max_bytes: int) -> bytes:
+        self.events.append(("read", None))
+        self.read_calls += 1
+        return self.reads.pop(0) if self.reads else b""
+
+    async def close(self) -> None:
+        self.events.append(("close", None))
+        self.close_calls += 1
+
+
+class _PendingAckCloseFailingProcess(_SyntheticBridgeProcess):
+    def __init__(self, reads: list[bytes], *, cancel_ack: bool) -> None:
+        super().__init__(reads)
+        self.cancel_ack = cancel_ack
+        self.ack_started = asyncio.Event()
+        self.release_ack = asyncio.Event()
+
+    async def write(self, data: bytes) -> None:
+        if _decode_control_frame(data).control.kind.value != "safety_ack":
+            await super().write(data)
+            return
+        self.events.append(("ack_pending", data))
+        self.writes.append(data)
+        self.ack_started.set()
+        await self.release_ack.wait()
+        if self.cancel_ack:
+            raise asyncio.CancelledError
+        self.events.append(("ack_complete", data))
+
+    async def close(self) -> None:
+        self.events.append(("close", None))
+        self.close_calls += 1
+        raise SshBridgeError(SshBridgeErrorCode.IO_TIMEOUT)
+
+
 def _exit_after_sigkill(
     monkeypatch: pytest.MonkeyPatch,
     fake_process: _FakeProcess,
     signals: list[int] | None = None,
 ) -> None:
     def killpg(_pid: int, sig: int) -> None:
         if signals is not None:
             signals.append(sig)
         if sig == signal.SIGKILL:
             fake_process.returncode = -sig
@@ -178,20 +239,442 @@ def _complete_receipt() -> PttSafetyReceipt:
 def _decode_control_frame(raw: bytes) -> ControlFrame:
     decoder = FrameDecoder()
     frames = decoder.feed(raw)
     decoder.finish()
     assert len(frames) == 1
     frame = frames[0]
     assert isinstance(frame, ControlFrame)
     return frame
 
 
+def _accepted_safety_acks(writes: list[bytes]) -> list[bytes]:
+    return [
+        raw
+        for raw in writes
+        if _decode_control_frame(raw).control == PttControl.safety_ack(TURN_ID, accepted=True)
+    ]
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("finish", ("eof", "explicit_close"))
+async def test_ptt_bridge_retains_received_receipt_until_cleanup_ack(finish: str) -> None:
+    error = encode_control_frame(
+        sequence=0,
+        control=PttControl.error(TURN_ID, PttErrorReason.PLAYBACK_FAILED),
+    )
+    receipt = encode_control_frame(
+        sequence=0,
+        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
+    )
+    process = _SyntheticBridgeProcess([receipt])
+    bridge = SshPttBridge(
+        process=process,  # type: ignore[arg-type]
+        turn_id=TURN_ID,
+        input_mode=PttInputMode.REACHY_LOCAL,
+        expected_generation=3,
+    )
+
+    assert await bridge.send(error, priority=True) is PttSendCommit.COMMITTED
+    assert await bridge.receive(65_536) == receipt
+    assert bridge.final_safety_receipt == _complete_receipt()
+
+    if finish == "eof":
+        assert await bridge.receive(65_536) == b""
+    else:
+        await bridge.close(reason=PttErrorReason.PLAYBACK_FAILED)
+
+    assert bridge.final_safety_receipt == _complete_receipt()
+    accepted_acks = _accepted_safety_acks(process.writes)
+    assert len(accepted_acks) == 1
+    ack_event = process.events.index(("write", accepted_acks[0]))
+    assert ack_event < process.events.index(("close", None))
+    assert bridge.final_outcome is not PttSessionOutcome.CLEANUP_INCOMPLETE
+    assert process.read_calls == (2 if finish == "eof" else 1)
+    assert process.close_calls == 1
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("poison", ("wrong_turn", "duplicate", "bad_sequence", "malformed"))
+async def test_ptt_bridge_never_reuses_cached_receipt_after_protocol_poison(
+    poison: str,
+) -> None:
+    other_turn = UUID("52000000-0000-4000-8000-000000000002")
+    error = encode_control_frame(
+        sequence=0,
+        control=PttControl.error(TURN_ID, PttErrorReason.PLAYBACK_FAILED),
+    )
+    receipt = encode_control_frame(
+        sequence=0,
+        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
+    )
+    poison_frames = {
+        "wrong_turn": encode_control_frame(
+            sequence=1,
+            control=PttControl.cancel(other_turn),
+        ),
+        "duplicate": receipt,
+        "bad_sequence": encode_control_frame(
+            sequence=2,
+            control=PttControl.cancel(TURN_ID),
+        ),
+        "malformed": PREFIX.pack(
+            b"BAD!",
+            1,
+            FrameKind.CONTROL,
+            0,
+            1,
+            1,
+            TURN_ID.bytes,
+        )
+        + b"x",
+    }
+    process = _SyntheticBridgeProcess([receipt, poison_frames[poison]])
+    bridge = SshPttBridge(
+        process=process,  # type: ignore[arg-type]
+        turn_id=TURN_ID,
+        input_mode=PttInputMode.REACHY_LOCAL,
+        expected_generation=3,
+    )
+
+    await bridge.send(error, priority=True)
+    await bridge.receive(65_536)
+    with pytest.raises(SshPttBridgeError):
+        await bridge.receive(65_536)
+
+    assert bridge.final_safety_receipt == _complete_receipt()
+    assert _accepted_safety_acks(process.writes) == []
+    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
+    assert process.close_calls == 1
+
+
+@pytest.mark.asyncio
+async def test_ptt_bridge_never_reuses_cached_receipt_after_send_decode_error() -> None:
+    error = encode_control_frame(
+        sequence=0,
+        control=PttControl.error(TURN_ID, PttErrorReason.PLAYBACK_FAILED),
+    )
+    receipt = encode_control_frame(
+        sequence=0,
+        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
+    )
+    malformed = (
+        PREFIX.pack(
+            b"BAD!",
+            1,
+            FrameKind.CONTROL,
+            0,
+            1,
+            1,
+            TURN_ID.bytes,
+        )
+        + b"x"
+    )
+    process = _SyntheticBridgeProcess([receipt])
+    bridge = SshPttBridge(
+        process=process,  # type: ignore[arg-type]
+        turn_id=TURN_ID,
+        input_mode=PttInputMode.REACHY_LOCAL,
+        expected_generation=3,
+    )
+
+    await bridge.send(error, priority=True)
+    await bridge.receive(65_536)
+    with pytest.raises(SshPttBridgeError):
+        await bridge.send(malformed, priority=True)
+
+    assert bridge.final_safety_receipt == _complete_receipt()
+    assert _accepted_safety_acks(process.writes) == []
+    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
+    assert process.close_calls == 1
+
+
+@pytest.mark.asyncio
+async def test_ptt_bridge_never_reuses_cached_receipt_after_truncated_frame_at_eof() -> None:
+    error = encode_control_frame(
+        sequence=0,
+        control=PttControl.error(TURN_ID, PttErrorReason.PLAYBACK_FAILED),
+    )
+    receipt = encode_control_frame(
+        sequence=0,
+        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
+    )
+    process = _SyntheticBridgeProcess([receipt, receipt[:10]])
+    bridge = SshPttBridge(
+        process=process,  # type: ignore[arg-type]
+        turn_id=TURN_ID,
+        input_mode=PttInputMode.REACHY_LOCAL,
+        expected_generation=3,
+    )
+
+    await bridge.send(error, priority=True)
+    await bridge.receive(65_536)
+    assert await bridge.receive(65_536) == receipt[:10]
+    with pytest.raises(SshPttBridgeError):
+        await bridge.receive(65_536)
+
+    assert bridge.final_safety_receipt == _complete_receipt()
+    assert _accepted_safety_acks(process.writes) == []
+    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
+    assert process.close_calls == 1
+
+
+@pytest.mark.asyncio
+async def test_ptt_bridge_never_reuses_cached_receipt_after_truncated_frame_at_close() -> None:
+    error = encode_control_frame(
+        sequence=0,
+        control=PttControl.error(TURN_ID, PttErrorReason.PLAYBACK_FAILED),
+    )
+    receipt = encode_control_frame(
+        sequence=0,
+        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
+    )
+    process = _SyntheticBridgeProcess([receipt, receipt[:10]])
+    bridge = SshPttBridge(
+        process=process,  # type: ignore[arg-type]
+        turn_id=TURN_ID,
+        input_mode=PttInputMode.REACHY_LOCAL,
+        expected_generation=3,
+    )
+
+    await bridge.send(error, priority=True)
+    await bridge.receive(65_536)
+    assert await bridge.receive(65_536) == receipt[:10]
+    await bridge.close(reason=PttErrorReason.PLAYBACK_FAILED)
+
+    assert bridge.final_safety_receipt == _complete_receipt()
+    assert _accepted_safety_acks(process.writes) == []
+    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
+    assert process.close_calls == 1
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("poison", ("wrong_turn", "duplicate", "bad_sequence"))
+async def test_ptt_bridge_validates_trailing_frames_in_cleanup_receipt_batch(
+    poison: str,
+) -> None:
+    other_turn = UUID("52000000-0000-4000-8000-000000000999")
+    receipt = encode_control_frame(
+        sequence=0,
+        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
+    )
+    poison_frames = {
+        "wrong_turn": encode_control_frame(
+            sequence=1,
+            control=PttControl.cancel(other_turn),
+        ),
+        "duplicate": encode_control_frame(
+            sequence=1,
+            control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
+        ),
+        "bad_sequence": encode_control_frame(
+            sequence=2,
+            control=PttControl.cancel(TURN_ID),
+        ),
+    }
+    process = _SyntheticBridgeProcess([receipt + poison_frames[poison]])
+    bridge = SshPttBridge(
+        process=process,  # type: ignore[arg-type]
+        turn_id=TURN_ID,
+        input_mode=PttInputMode.REACHY_LOCAL,
+        expected_generation=3,
+    )
+
+    await bridge.close(reason=PttErrorReason.TURN_CANCELLED)
+
+    assert bridge.final_safety_receipt == _complete_receipt()
+    assert _accepted_safety_acks(process.writes) == []
+    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
+    assert process.read_calls == 1
+    assert process.close_calls == 1
+
+
+@pytest.mark.asyncio
+async def test_ptt_bridge_accepts_fragmented_receipt_with_valid_trailing_control() -> None:
+    receipt = encode_control_frame(
+        sequence=0,
+        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
+    )
+    cancel = encode_control_frame(
+        sequence=1,
+        control=PttControl.cancel(TURN_ID),
+    )
+    process = _SyntheticBridgeProcess([receipt[:10], receipt[10:] + cancel])
+    bridge = SshPttBridge(
+        process=process,  # type: ignore[arg-type]
+        turn_id=TURN_ID,
+        input_mode=PttInputMode.REACHY_LOCAL,
+        expected_generation=3,
+    )
+
+    await bridge.close(reason=PttErrorReason.TURN_CANCELLED)
+
+    assert bridge.final_safety_receipt == _complete_receipt()
+    assert len(_accepted_safety_acks(process.writes)) == 1
+    assert bridge.final_outcome is PttSessionOutcome.CANCELLED
+    assert process.read_calls == 2
+    assert process.close_calls == 1
+
+
+@pytest.mark.asyncio
+async def test_ptt_bridge_missing_receipt_cannot_produce_positive_ack() -> None:
+    process = _SyntheticBridgeProcess([])
+    bridge = SshPttBridge(
+        process=process,  # type: ignore[arg-type]
+        turn_id=TURN_ID,
+        input_mode=PttInputMode.REACHY_LOCAL,
+        expected_generation=3,
+    )
+
+    await bridge.close(reason=PttErrorReason.TURN_CANCELLED)
+
+    assert bridge.final_safety_receipt is None
+    assert _accepted_safety_acks(process.writes) == []
+    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
+    assert process.close_calls == 1
+
+
+@pytest.mark.asyncio
+async def test_ptt_bridge_cached_incomplete_receipt_is_only_acknowledged_negative() -> None:
+    incomplete = _complete_receipt().model_copy(update={"motion_stopped": False})
+    error = encode_control_frame(
+        sequence=0,
+        control=PttControl.error(TURN_ID, PttErrorReason.PLAYBACK_FAILED),
+    )
+    receipt = encode_control_frame(
+        sequence=0,
+        control=PttControl.safety_receipt(TURN_ID, incomplete),
+    )
+    process = _SyntheticBridgeProcess([receipt])
+    bridge = SshPttBridge(
+        process=process,  # type: ignore[arg-type]
+        turn_id=TURN_ID,
+        input_mode=PttInputMode.REACHY_LOCAL,
+        expected_generation=3,
+    )
+
+    await bridge.send(error, priority=True)
+    await bridge.receive(65_536)
+    await bridge.close(reason=PttErrorReason.PLAYBACK_FAILED)
+
+    safety_acks = [
+        _decode_control_frame(raw).control
+        for raw in process.writes
+        if _decode_control_frame(raw).control.kind.value == "safety_ack"
+    ]
+    assert safety_acks == [PttControl.safety_ack(TURN_ID, accepted=False)]
+    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
+    assert process.read_calls == 1
+    assert process.close_calls == 1
+
+
+@pytest.mark.asyncio
+async def test_ptt_bridge_public_ack_write_error_cannot_retain_success() -> None:
+    error = encode_control_frame(
+        sequence=0,
+        control=PttControl.error(TURN_ID, PttErrorReason.PLAYBACK_FAILED),
+    )
+    receipt = encode_control_frame(
+        sequence=0,
+        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
+    )
+    process = _SyntheticBridgeProcess(
+        [receipt],
+        ack_error=SshBridgeError(SshBridgeErrorCode.IO_TIMEOUT),
+    )
+    bridge = SshPttBridge(
+        process=process,  # type: ignore[arg-type]
+        turn_id=TURN_ID,
+        input_mode=PttInputMode.REACHY_LOCAL,
+        expected_generation=3,
+    )
+    ack = encode_control_frame(
+        sequence=1,
+        control=PttControl.safety_ack(TURN_ID, accepted=True),
+    )
+
+    await bridge.send(error, priority=True)
+    await bridge.receive(65_536)
+    with pytest.raises(SshPttBridgeError):
+        await bridge.send(ack, priority=True)
+
+    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
+    assert _accepted_safety_acks(process.writes) == []
+    assert process.close_calls == 1
+
+
+@pytest.mark.asyncio
+async def test_ptt_bridge_cleanup_ack_cancellation_is_cleanup_incomplete() -> None:
+    error = encode_control_frame(
+        sequence=0,
+        control=PttControl.error(TURN_ID, PttErrorReason.PLAYBACK_FAILED),
+    )
+    receipt = encode_control_frame(
+        sequence=0,
+        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
+    )
+    process = _SyntheticBridgeProcess([receipt], ack_error=asyncio.CancelledError())
+    bridge = SshPttBridge(
+        process=process,  # type: ignore[arg-type]
+        turn_id=TURN_ID,
+        input_mode=PttInputMode.REACHY_LOCAL,
+        expected_generation=3,
+    )
+
+    await bridge.send(error, priority=True)
+    await bridge.receive(65_536)
+    with pytest.raises(asyncio.CancelledError):
+        await bridge.close(reason=PttErrorReason.PLAYBACK_FAILED)
+
+    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
+    assert process.close_calls == 1
+
+
+@pytest.mark.asyncio
+@pytest.mark.parametrize("cancel_ack", (False, True))
+async def test_ptt_bridge_late_ack_completion_cannot_overwrite_failed_close(
+    cancel_ack: bool,
+) -> None:
+    error = encode_control_frame(
+        sequence=0,
+        control=PttControl.error(TURN_ID, PttErrorReason.PLAYBACK_FAILED),
+    )
+    receipt = encode_control_frame(
+        sequence=0,
+        control=PttControl.safety_receipt(TURN_ID, _complete_receipt()),
+    )
+    process = _PendingAckCloseFailingProcess([receipt], cancel_ack=cancel_ack)
+    bridge = SshPttBridge(
+        process=process,  # type: ignore[arg-type]
+        turn_id=TURN_ID,
+        input_mode=PttInputMode.REACHY_LOCAL,
+        expected_generation=3,
+    )
+    ack = encode_control_frame(
+        sequence=1,
+        control=PttControl.safety_ack(TURN_ID, accepted=True),
+    )
+
+    await bridge.send(error, priority=True)
+    await bridge.receive(65_536)
+    ack_task = asyncio.create_task(bridge.send(ack, priority=True))
+    await process.ack_started.wait()
+
+    with pytest.raises(SshPttBridgeError):
+        await bridge.close(reason=PttErrorReason.PLAYBACK_FAILED)
+    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
+
+    process.release_ack.set()
+    assert await ack_task is PttSendCommit.COMMITTED
+    assert bridge.final_outcome is PttSessionOutcome.CLEANUP_INCOMPLETE
+    assert process.close_calls == 1
+
+
 @pytest.mark.asyncio
 async def test_ptt_bridge_sends_run_ptt_then_switches_stdio_to_wire_frames(
     tmp_path: Path,
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     edge_ready = encode_control_frame(
         sequence=0,
         control=PttControl.session_ready(TURN_ID, PttInputMode.REACHY_LOCAL),
     )
     repository, state = _active_repository(tmp_path)

## tests/fixtures/offline_reachy_ptt.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-retained-receipt-review-before/tests/fixtures/offline_reachy_ptt.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/fixtures/offline_reachy_ptt.py
index 04b7e16..5888764 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-retained-receipt-review-before/tests/fixtures/offline_reachy_ptt.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/fixtures/offline_reachy_ptt.py
@@ -24,32 +24,36 @@ from tuntun_core.services.poc.ports import CorePttEvent
 from tuntun_edge.poc.reachy_ptt import ReachyPttSession
 
 _CAPTURE_20MS_PCM16 = b"\x01\x00" * 320
 
 
 class _BytePipe:
     def __init__(self) -> None:
         self._queue: asyncio.Queue[bytes] = asyncio.Queue()
         self._pending = b""
         self._eof_sent = False
+        self._eof_received = False
 
     async def write(self, data: bytes) -> None:
         if type(data) is not bytes or not data or self._eof_sent:
             raise RuntimeError("offline PTT pipe is closed")
         await self._queue.put(data)
 
     async def read(self, max_bytes: int) -> bytes:
         if type(max_bytes) is not int or not 1 <= max_bytes <= MAX_FEED_BYTES:
             raise RuntimeError("invalid offline PTT read size")
+        if self._eof_received:
+            return b""
         if not self._pending:
             self._pending = await self._queue.get()
         if not self._pending:
+            self._eof_received = True
             return b""
         result = self._pending[:max_bytes]
         self._pending = self._pending[max_bytes:]
         return result
 
     async def close_writer(self) -> None:
         if self._eof_sent:
             return
         self._eof_sent = True
         await self._queue.put(b"")

## tests/integration/test_offline_reachy_ptt_boundary.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-retained-receipt-review-before/tests/integration/test_offline_reachy_ptt_boundary.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_offline_reachy_ptt_boundary.py
index 20fc87b..22281df 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-retained-receipt-review-before/tests/integration/test_offline_reachy_ptt_boundary.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_offline_reachy_ptt_boundary.py
@@ -11,21 +11,21 @@ from tuntun_contracts.poc.framing import (
     PttInputMode,
     PttSessionOutcome,
 )
 from tuntun_core.adapters.reachy.commissioning import (
     ReachyA05CommissioningRepository,
     ReachyA05StateStatus,
 )
 from tuntun_core.adapters.reachy.production_ptt import ReachyA05TalkRuntime
 
 import tests.fixtures.reachy_a05_commissioning as commissioning_fixture
-from tests.fixtures.offline_reachy_ptt import install_offline_ptt_boundary
+from tests.fixtures.offline_reachy_ptt import _BytePipe, install_offline_ptt_boundary
 from tests.fixtures.reachy_a05_commissioning import (
     private_repository,
     publish_state_with_status,
 )
 
 
 def _publish_terminal_toggle_active(
     repository: ReachyA05CommissioningRepository,
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
@@ -52,20 +52,36 @@ def _publish_terminal_toggle_active(
         "deployment_for_status",
         terminal_deployment_for_status,
     )
     publish_state_with_status(repository, ReachyA05StateStatus.ACTIVE)
 
 
 def _control_counts(frames: list[object]) -> Counter[ControlKind]:
     return Counter(frame.control.kind for frame in frames if isinstance(frame, ControlFrame))
 
 
+@pytest.mark.asyncio
+async def test_offline_pipe_retains_eof_after_draining_queued_bytes() -> None:
+    pipe = _BytePipe()
+    await pipe.write(b"abcd")
+    await pipe.write(b"ef")
+    await pipe.close_writer()
+
+    assert await pipe.read(2) == b"ab"
+    assert await pipe.read(2) == b"cd"
+    assert await pipe.read(2) == b"ef"
+    assert await pipe.read(2) == b""
+    assert await asyncio.wait_for(pipe.read(2), timeout=0.25) == b""
+    with pytest.raises(RuntimeError, match="closed"):
+        await pipe.write(b"late")
+
+
 @pytest.mark.asyncio
 async def test_real_core_edge_protocol_crosses_offline_physical_boundary(
     tmp_path: Path,
     monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     boundary = install_offline_ptt_boundary(monkeypatch)
     repository = private_repository(tmp_path)
     _publish_terminal_toggle_active(repository, monkeypatch)
 
     outcome = await ReachyA05TalkRuntime(repository).run_fake_turn()

## tests/integration/test_installed_guest_ptt_offline.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-retained-receipt-review-before/tests/integration/test_installed_guest_ptt_offline.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_installed_guest_ptt_offline.py
index 2494f70..3d941fc 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-retained-receipt-review-before/tests/integration/test_installed_guest_ptt_offline.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/test_installed_guest_ptt_offline.py
@@ -17,20 +17,21 @@ from types import SimpleNamespace
 from typing import Any
 from uuid import uuid4
 
 import httpx
 import pytest
 from alembic import command
 from alembic.config import Config
 from alembic.script import ScriptDirectory
 from tuntun_contracts.base import canonical_bytes
 from tuntun_contracts.poc.framing import (
+    AckPayload,
     ControlFrame,
     ControlKind,
     ErrorPayload,
     PcmFrame,
     PttControl,
     PttErrorReason,
     PttInputMode,
     PttSessionOutcome,
 )
 from tuntun_core.adapters.keychain.provider import SECRET_IDS
@@ -59,20 +60,21 @@ from tuntun_core.services.providers.tts_activation import (
     encode_cloud_tts_activation_evidence,
 )
 from tuntun_core.services.storage_time import utc_storage
 from tuntun_testing.openai_runtime_identity import (
     TestProductionMacOSKeychainSecretProvider as FixtureKeychain,
 )
 from tuntun_testing.openai_runtime_identity import (
     installed_test_production_openai_runtime_identity,
 )
 
+from tests.fixtures import offline_reachy_ptt as boundary_module
 from tests.fixtures import reachy_a05_commissioning as commissioning
 from tests.fixtures.offline_reachy_ptt import (
     InMemoryPttProcess,
     _BoundaryEdgeTransport,
     install_offline_ptt_boundary,
 )
 from tests.integration.providers.test_route_authorization_once import _openai_review
 from tests.integration.providers.test_sql_cloud_activation_evidence_store import (
     _cloud_stt_evidence,
     _cloud_tts_evidence,
@@ -568,24 +570,100 @@ def installed_offline_ptt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> It
             )
             previous = current
         state.repository = repository
         try:
             yield state
         finally:
             for access in state.accesses:
                 access.engine.dispose()
 
 
-def test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities(
+def test_installed_startup_timeout_preserves_received_safety_proof(
     installed_offline_ptt: Any,
+    monkeypatch: pytest.MonkeyPatch,
 ) -> None:
     state = installed_offline_ptt
+
+    class HandshakeClock:
+        def __init__(self) -> None:
+            self.current = 10.0
+            self.handshake_waiting = asyncio.Event()
+            self.waiters: list[tuple[float, asyncio.Event]] = []
+
+        def now(self) -> float:
+            return self.current
+
+        async def sleep_until(self, deadline: float) -> None:
+            if deadline == 15.0:
+                self.handshake_waiting.set()
+            if self.current >= deadline:
+                return
+            event = asyncio.Event()
+            self.waiters.append((deadline, event))
+            try:
+                await event.wait()
+            finally:
+                self.waiters.remove((deadline, event))
+
+        def expire_handshake(self) -> None:
+            self.current = 15.0
+            for deadline, event in self.waiters:
+                if self.current >= deadline:
+                    event.set()
+
+    clock = HandshakeClock()
+    monkeypatch.setattr(boundary_module, "_BoundaryClock", lambda: clock)
+    original_open = installed.OpenAILiveVoiceTurnFactory.open
+
+    async def delayed_open(factory: Any, **kwargs: Any) -> Any:
+        # Wait for the actual Edge watchdog registration, not elapsed wall time.
+        await asyncio.wait_for(clock.handshake_waiting.wait(), timeout=2)
+        assert len(state.boundary.edge_tasks) == 1
+        assert not state.boundary.processes[0].core_frames
+        clock.expire_handshake()
+        edge_outcome = await asyncio.wait_for(
+            asyncio.shield(state.boundary.edge_tasks[0]), timeout=3
+        )
+        assert edge_outcome is PttSessionOutcome.SESSION_TIMEOUT
+        return await original_open(factory, **kwargs)
+
+    monkeypatch.setattr(installed.OpenAILiveVoiceTurnFactory, "open", delayed_open)
+    outcomes = _rehearse_installed_guest_turn(state)
+
+    # The peer closed before Core could open its session. The supervisor keeps
+    # its conservative transport-unusable outcome; physical proof must still
+    # be acknowledged and the actual session owners released below.
+    assert outcomes == [PttSessionOutcome.CLEANUP_INCOMPLETE]
+    assert state.boundary.edge_outcomes == [PttSessionOutcome.SESSION_TIMEOUT]
+    assert state.requests == []
+    bridge = state.boundary.bridges[0]
+    assert bridge.final_outcome not in (None, PttSessionOutcome.CLEANUP_INCOMPLETE)
+    receipt = bridge.final_safety_receipt
+    assert receipt is not None and receipt.is_complete()
+    assert receipt.turn_id == bridge._turn_id
+    acknowledgements = [
+        frame.control.payload
+        for frame in state.boundary.processes[0].core_frames
+        if isinstance(frame, ControlFrame) and frame.control.kind is ControlKind.SAFETY_ACK
+    ]
+    assert len(acknowledgements) == 1
+    assert isinstance(acknowledgements[0], AckPayload) and acknowledgements[0].accepted
+    coordinator = state.containers[0].turn_coordinator
+    tracker = state.containers[0].core.operations
+    assert coordinator.state.value == "idle"
+    assert coordinator.safety_blocked_record is None
+    assert tracker._fault is None
+    assert not tracker._entries and not tracker._turns and not tracker._waiters
+    assert not clock.waiters
+
+
+def _rehearse_installed_guest_turn(state: Any) -> list[PttSessionOutcome]:
     assert live_cloud_talk_gate_available() is True
     dependencies = production_live_cloud_dependencies()
 
     async def rehearse() -> list[PttSessionOutcome]:
         primary: BaseException | None = None
         preexisting_tasks = asyncio.all_tasks()
         try:
             outcomes = await run_live_cloud_reachy_managed(
                 dependencies,
                 runtime=ReachyA05TalkRuntime(state.repository),
@@ -680,21 +758,28 @@ def test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities(
                     owned = {
                         *state.background_tasks,
                         *state.boundary.edge_tasks,
                         *(asyncio.all_tasks() - preexisting_tasks),
                     }
                     for task in owned:
                         if not task.done():
                             task.cancel()
                     await asyncio.gather(*owned, return_exceptions=True)
 
-    outcomes = asyncio.run(rehearse())
+    return asyncio.run(rehearse())
+
+
+def test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities(
+    installed_offline_ptt: Any,
+) -> None:
+    state = installed_offline_ptt
+    outcomes = _rehearse_installed_guest_turn(state)
     assert outcomes == [PttSessionOutcome.COMPLETED], {
         "lifecycle_trace": state.lifecycle_trace,
         "control_trace": state.control_trace,
         "edge_outcomes": state.boundary.edge_outcomes,
         "provider_requests": state.requests,
     }
     assert len(state.containers) == len(state.factories) == len(state.clients) == 1
     tracker = state.containers[0].core.operations
     assert tracker is not None
     assert state.containers[0].turn_coordinator.operations is tracker

## docs/superpowers/specs/2026-09-21-ptt-retained-receipt-design.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-retained-receipt-review-before/docs/superpowers/specs/2026-09-21-ptt-retained-receipt-design.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-ptt-retained-receipt-design.md
index e69de29..7b2fce6 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-retained-receipt-review-before/docs/superpowers/specs/2026-09-21-ptt-retained-receipt-design.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/specs/2026-09-21-ptt-retained-receipt-design.md
@@ -0,0 +1,67 @@
+# Retain validated PTT cleanup proof
+
+Accepted 2026-09-21, SOURCE/OFFLINE only, uncommitted. Root final-v4: 914 passed;
+independent reviews, statics, exact reviewed hashes and preservation verified.
+Full Phase 1, global privacy coverage and real home/robot qualification remain open.
+
+## Scope and authority
+
+Small internal correction covered by the user's standing approval. No new public
+authority, deadline, protocol message, dependency or cancellation controller.
+Source/offline work only; no Git writes, installs, live network, robot, VPN,
+credentials, real recording or installed-database actions. Existing isolated
+`feat/live-cloud-production-composition` worktree is preserved.
+
+## Observed defect
+
+An event-clock probe holds live factory setup until the real offline Edge has
+timed out and emitted ERROR and a complete SAFETY_RECEIPT. Actual bridge receive
+consumes both, then sees EOF. Cleanup ignores the retained receipt and waits for
+another. Supervisor teardown cancels that wait, leaving CLEANUP_INCOMPLETE,
+SAFETY_BLOCKED and the same cleanup-note shape as the earlier installed failure.
+The original combined-run initiating cause remains unproven.
+
+The offline byte-pipe also consumes EOF only once. Repeated reads should continue
+returning EOF after buffered bytes drain, as a real stream does. That fixture
+defect changes timing but is distinct from the bridge's discarded proof.
+
+## Options and selected design
+
+1. Reuse the exact guard-accepted receipt already owned by this bridge, validate
+   the ACK through the existing duplex guard, and commit success only after the
+   actual write. Selected: consistent with the wake-playback bridge precedent.
+2. Change startup ordering/introduce a preparatory handshake. This affects session
+   admission and safety-binding ownership and is not needed for this correction.
+3. Increase deadlines or accept EOF without proof. Rejected: neither repairs the
+   ownership defect and the latter weakens the safety contract.
+
+Retained proof is not a success override: missing/incomplete proof, poisoned
+protocol state, ACK failure/cancellation and process-close failure remain
+unsuccessful. Wrong-turn, duplicate, invalid-sequence or malformed subsequent
+input cannot be laundered into success by a previously valid receipt. Repeated
+close must not emit a second ACK. Both cleanup-acquired and receive-acquired
+receipts use the same validated ACK path. Existing cancellation propagation and
+committed-send semantics remain unchanged.
+
+Correct the offline pipe's EOF fidelity independently. Promote the delayed
+factory probe to an installed integration regression using the real SQL owners,
+factory, supervisor, bridge and Edge, with only external boundaries and the Edge
+clock synthetic. Assert no provider requests, real owner release, complete proof,
+one positive ACK and no owned tasks before loop teardown. Edge timeout remains a
+non-completed turn. Core's existing transport-unusable cleanup branch reports
+CLEANUP_INCOMPLETE when that peer is already closed; preserve that conservative
+conversation result while proving physical receipt acceptance and owner release.
+The test must not relabel it as successful conversation or alter the supervisor.
+
+## Acceptance
+
+- [x] Bridge regression fails before repair and passes afterward; negative
+  controls preserve fail-closed behavior and no duplicate ACK.
+- [x] Offline pipe repeats EOF after draining buffered data without blocking.
+- [x] Delayed installed startup terminates without the proof-loss cleanup error,
+  keeps its non-completed outcome, and releases all actual owners.
+- [x] Focused and covering tests, statics, independent reviews and preservation
+  audit pass. No original-v1-causation or home-readiness claim follows.
+
+Self-review: scope is limited to retained proof and deterministic regression
+fidelity. No new approval or unresolved public-policy decision is introduced.

## docs/superpowers/plans/2026-09-21-ptt-retained-receipt.md

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-retained-receipt-review-before/docs/superpowers/plans/2026-09-21-ptt-retained-receipt.md b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-ptt-retained-receipt.md
index e69de29..fee364d 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-retained-receipt-review-before/docs/superpowers/plans/2026-09-21-ptt-retained-receipt.md
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/docs/superpowers/plans/2026-09-21-ptt-retained-receipt.md
@@ -0,0 +1,124 @@
+# Retained PTT Receipt Implementation Plan
+
+Accepted 2026-09-21, SOURCE/OFFLINE only, uncommitted. Root final-v4: 914 passed;
+independent reviews, statics, exact reviewed hashes and preservation verified.
+Full Phase 1, global privacy coverage and real home/robot qualification remain open.
+
+> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking.
+
+**Goal:** Preserve already validated PTT safety proof through EOF cleanup while
+retaining fail-closed protocol and physical-close checks.
+
+**Architecture:** Reuse bridge-owned proof, not a second receive or substitute
+receipt. Existing duplex guard admits the ACK, actual write commits it, and
+existing close handling remains authoritative. Correct fixture EOF semantics
+and exercise real installed ownership under event-controlled startup timeout.
+
+**Tech Stack:** Existing Python 3.12, asyncio, pytest, SQLCipher, Ruff and mypy.
+
+## Global Constraints
+
+- No Git writes, installs, new dependencies, live network, robot, VPN, credentials,
+  real recording or installed-database actions.
+- No production timeout changes, new cancellation controller, forged receipt or
+  weakened safety acceptance.
+- Only same-bridge, same-turn, guard-accepted proof is reusable. Poisoned protocol,
+  absent/incomplete proof, failed ACK and failed process close remain unsuccessful.
+- Preserve all prior dirty work. Baseline prefix `ptt-retained-receipt` has 401
+  paths; baseline is immutable. Parent operation-drain acceptance is recorded with this repair.
+- No original-v1-causation or home-readiness claim follows from this repair.
+
+## Task 1: Bridge proof ownership (subagent)
+
+Files: `apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py`,
+`tests/unit/poc/test_ssh_ptt.py` only.
+Report: `.superpowers/sdd/ptt-retained-receipt-task-1-report.md`.
+Interfaces: existing `SshPttBridge.receive`, `close`, `final_outcome` and
+`final_safety_receipt`; no new public signature.
+
+- [x] Write a regression with an actual bridge and synthetic process that sends
+  ERROR then complete matching receipt through `receive`, then EOF. Assert the
+  cached receipt is preserved, exactly one accepted ACK precedes process close,
+  and the final outcome is not CLEANUP_INCOMPLETE. Also exercise explicit close
+  after receipt without requiring EOF.
+- [x] Run `.venv/bin/pytest -q tests/unit/poc/test_ssh_ptt.py`; preserve expected
+  RED output showing the existing implementation loses already received proof.
+- [x] Implement the same retained-receipt pattern as the existing wake-playback
+  bridge, without copying its larger owner/controller design:
+
+  ```python
+  received_receipt = self._final_safety_receipt
+  if received_receipt is None:
+      receipt = await asyncio.wait_for(self._read_until_receipt(), timeout=PTT_CLEANUP_SECONDS)
+      # Preserve current timeout/EOF failure handling.
+      if receipt is None:
+          self._force_cleanup_incomplete()
+          return
+      received_receipt = receipt.receipt
+  accepted = received_receipt.is_complete()
+  ack = encode_control_frame(sequence=self._next_core_sequence,
+      control=PttControl.safety_ack(self._turn_id, accepted=accepted))
+  self._guard.accept(StreamDirection.CORE_TO_EDGE, _decode_one_frame(ack), now=self._tick())
+  self._next_core_sequence += 1
+  await self._process.write(ack)
+  # Only then publish the existing reason-derived outcome, or CLEANUP_INCOMPLETE.
+  ```
+
+  Preserve appropriate exception-to-incomplete handling. Protocol decode errors
+  must poison the guard (`abort`) before reuse, as guard validation errors already
+  do. Guard-rejected ACKs cannot be sent as positive proof.
+- [x] Add negative controls: cached receipt followed by wrong-turn, duplicate,
+  bad sequence or malformed input; missing/incomplete proof; ACK write error and
+  cancellation; process-close failure; repeated close. Use real frame decoding
+  and actual bridge methods, not direct private receipt/guard assignments.
+- [x] Run covering unit suite, Ruff/format for both files and strict source mypy.
+  Write RED/GREEN results and any concerns; freeze files for independent review.
+
+## Task 2: Faithful EOF and installed regression (root)
+
+Files: `tests/fixtures/offline_reachy_ptt.py`,
+`tests/integration/test_offline_reachy_ptt_boundary.py`,
+`tests/integration/test_installed_guest_ptt_offline.py`.
+Report: `.superpowers/sdd/ptt-retained-receipt-task-2-report.md`.
+Interfaces: retain existing installed fixture and one-turn assertions; extract
+the existing async rehearsal/cleanup body into a private shared test helper.
+
+- [x] Add a bounded regression that writes data, closes the byte pipe, drains
+  remaining chunks, then reads EOF twice. Observe the second read currently times
+  out. Add reader-side EOF state; do not treat writer closure as immediate EOF
+  while queued data remains:
+
+  ```python
+  if self._eof_received:
+      return b""
+  if not self._pending:
+      self._pending = await self._queue.get()
+  if not self._pending:
+      self._eof_received = True
+      return b""
+  ```
+
+- [x] Run boundary tests; preserve RED/GREEN. Extract existing rehearsal body
+  without semantic changes and keep its actual owner-closure assertions and
+  failure-only cleanup. Existing successful turn uses the same helper.
+- [x] Add an Edge event clock that signals registration of its actual 5-second
+  handshake deadline. Hold real factory.open until that deadline is advanced and
+  real Edge task has emitted timeout and complete receipt. Then release original
+  factory.open; no lowered production deadlines or wall-clock delay triggers.
+- [x] Assert actual managed result is non-COMPLETED, Edge SESSION_TIMEOUT, complete
+  matching bridge receipt, final outcome not CLEANUP_INCOMPLETE, exactly one
+  positive ACK, zero provider calls, no operation fault/entries/turns and owner
+  IDLE. Shared helper must prove task/resource teardown before loop shutdown.
+- [x] Run installed/boundary/bridge/safety suites and statics. Obtain independent
+  task and integrated review, audit preservation, then record bounded acceptance.
+
+## Final gate
+
+- [x] Re-run the connected operation-drain covering gate including these new
+  regressions; fresh statics, review packets and preservation audit.
+- [x] Update checkpoint/ledger with the exact repaired defect and original
+  failure's remaining causation uncertainty. Keep broader Phase 1 active.
+
+Self-review: two disjoint editing domains; Task 2 integration depends on Task 1
+source, but fixture and regression preparation can proceed concurrently. No
+commits or new environment setup. Existing isolated worktree is already verified.
