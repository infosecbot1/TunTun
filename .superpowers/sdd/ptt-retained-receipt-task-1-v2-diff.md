# ptt-retained-receipt incremental review task-1-v2

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-retained-receipt-review-before/apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py
index 4b7bcd4..4b96e9a 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-retained-receipt-review-before/apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py
@@ -138,42 +138,51 @@ class SshPttBridge:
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
@@ -181,23 +190,32 @@ class SshPttBridge:
             raise bridge_error from None
 
     async def receive(self, max_bytes: int) -> bytes:
         if self._closed:
             raise SshPttBridgeError()
         try:
             if type(max_bytes) is not int or not 1 <= max_bytes <= MAX_FEED_BYTES:
                 raise SshPttBridgeError()
             raw = await self._process.read(max_bytes)
             if not raw:
+                try:
+                    self._receive_decoder.finish()
+                except FrameProtocolError:
+                    self._guard.abort()
+                    raise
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
@@ -250,89 +268,103 @@ class SshPttBridge:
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
-        try:
-            receipt = await asyncio.wait_for(
-                self._read_until_receipt(),
-                timeout=PTT_CLEANUP_SECONDS,
-            )
-        except (TimeoutError, SshBridgeError, FrameProtocolError):
-            self._final_outcome = PttSessionOutcome.CLEANUP_INCOMPLETE
-            return
-        if receipt is None:
-            self._final_outcome = PttSessionOutcome.CLEANUP_INCOMPLETE
-            return
-        accepted = receipt.receipt.is_complete()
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
                 return None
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
                     if frame.control.kind is ControlKind.SAFETY_RECEIPT:
                         if not isinstance(frame.control.payload, SafetyPayload):
                             raise FrameProtocolError(FrameErrorCode.INVALID_CONTROL)
                         return frame.control.payload
 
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
 
 
 def _decode_one_frame(raw: bytes) -> ControlFrame | PcmFrame:
     decoder = FrameDecoder()
     frames = decoder.feed(raw)
     decoder.finish()

## tests/unit/poc/test_ssh_ptt.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/ptt-retained-receipt-review-before/tests/unit/poc/test_ssh_ptt.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/unit/poc/test_ssh_ptt.py
index 19769eb..457d878 100644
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
@@ -178,20 +239,345 @@ def _complete_receipt() -> PttSafetyReceipt:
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
