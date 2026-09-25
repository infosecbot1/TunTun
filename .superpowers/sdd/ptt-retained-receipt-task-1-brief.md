## Task 1: Bridge proof ownership (subagent)

Files: `apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py`,
`tests/unit/poc/test_ssh_ptt.py` only.
Report: `.superpowers/sdd/ptt-retained-receipt-task-1-report.md`.
Interfaces: existing `SshPttBridge.receive`, `close`, `final_outcome` and
`final_safety_receipt`; no new public signature.

- [ ] Write a regression with an actual bridge and synthetic process that sends
  ERROR then complete matching receipt through `receive`, then EOF. Assert the
  cached receipt is preserved, exactly one accepted ACK precedes process close,
  and the final outcome is not CLEANUP_INCOMPLETE. Also exercise explicit close
  after receipt without requiring EOF.
- [ ] Run `.venv/bin/pytest -q tests/unit/poc/test_ssh_ptt.py`; preserve expected
  RED output showing the existing implementation loses already received proof.
- [ ] Implement the same retained-receipt pattern as the existing wake-playback
  bridge, without copying its larger owner/controller design:

  ```python
  received_receipt = self._final_safety_receipt
  if received_receipt is None:
      receipt = await asyncio.wait_for(self._read_until_receipt(), timeout=PTT_CLEANUP_SECONDS)
      # Preserve current timeout/EOF failure handling.
      if receipt is None:
          self._force_cleanup_incomplete()
          return
      received_receipt = receipt.receipt
  accepted = received_receipt.is_complete()
  ack = encode_control_frame(sequence=self._next_core_sequence,
      control=PttControl.safety_ack(self._turn_id, accepted=accepted))
  self._guard.accept(StreamDirection.CORE_TO_EDGE, _decode_one_frame(ack), now=self._tick())
  self._next_core_sequence += 1
  await self._process.write(ack)
  # Only then publish the existing reason-derived outcome, or CLEANUP_INCOMPLETE.
  ```

  Preserve appropriate exception-to-incomplete handling. Protocol decode errors
  must poison the guard (`abort`) before reuse, as guard validation errors already
  do. Guard-rejected ACKs cannot be sent as positive proof.
- [ ] Add negative controls: cached receipt followed by wrong-turn, duplicate,
  bad sequence or malformed input; missing/incomplete proof; ACK write error and
  cancellation; process-close failure; repeated close. Use real frame decoding
  and actual bridge methods, not direct private receipt/guard assignments.
- [ ] Run covering unit suite, Ruff/format for both files and strict source mypy.
  Write RED/GREEN results and any concerns; freeze files for independent review.
