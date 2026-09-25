# Retained PTT Receipt Implementation Plan

Accepted 2026-09-21, SOURCE/OFFLINE only, uncommitted. Root final-v4: 914 passed;
independent reviews, statics, exact reviewed hashes and preservation verified.
Full Phase 1, global privacy coverage and real home/robot qualification remain open.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Preserve already validated PTT safety proof through EOF cleanup while
retaining fail-closed protocol and physical-close checks.

**Architecture:** Reuse bridge-owned proof, not a second receive or substitute
receipt. Existing duplex guard admits the ACK, actual write commits it, and
existing close handling remains authoritative. Correct fixture EOF semantics
and exercise real installed ownership under event-controlled startup timeout.

**Tech Stack:** Existing Python 3.12, asyncio, pytest, SQLCipher, Ruff and mypy.

## Global Constraints

- No Git writes, installs, new dependencies, live network, robot, VPN, credentials,
  real recording or installed-database actions.
- No production timeout changes, new cancellation controller, forged receipt or
  weakened safety acceptance.
- Only same-bridge, same-turn, guard-accepted proof is reusable. Poisoned protocol,
  absent/incomplete proof, failed ACK and failed process close remain unsuccessful.
- Preserve all prior dirty work. Baseline prefix `ptt-retained-receipt` has 401
  paths; baseline is immutable. Parent operation-drain acceptance is recorded with this repair.
- No original-v1-causation or home-readiness claim follows from this repair.

## Task 1: Bridge proof ownership (subagent)

Files: `apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py`,
`tests/unit/poc/test_ssh_ptt.py` only.
Report: `.superpowers/sdd/ptt-retained-receipt-task-1-report.md`.
Interfaces: existing `SshPttBridge.receive`, `close`, `final_outcome` and
`final_safety_receipt`; no new public signature.

- [x] Write a regression with an actual bridge and synthetic process that sends
  ERROR then complete matching receipt through `receive`, then EOF. Assert the
  cached receipt is preserved, exactly one accepted ACK precedes process close,
  and the final outcome is not CLEANUP_INCOMPLETE. Also exercise explicit close
  after receipt without requiring EOF.
- [x] Run `.venv/bin/pytest -q tests/unit/poc/test_ssh_ptt.py`; preserve expected
  RED output showing the existing implementation loses already received proof.
- [x] Implement the same retained-receipt pattern as the existing wake-playback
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
- [x] Add negative controls: cached receipt followed by wrong-turn, duplicate,
  bad sequence or malformed input; missing/incomplete proof; ACK write error and
  cancellation; process-close failure; repeated close. Use real frame decoding
  and actual bridge methods, not direct private receipt/guard assignments.
- [x] Run covering unit suite, Ruff/format for both files and strict source mypy.
  Write RED/GREEN results and any concerns; freeze files for independent review.

## Task 2: Faithful EOF and installed regression (root)

Files: `tests/fixtures/offline_reachy_ptt.py`,
`tests/integration/test_offline_reachy_ptt_boundary.py`,
`tests/integration/test_installed_guest_ptt_offline.py`.
Report: `.superpowers/sdd/ptt-retained-receipt-task-2-report.md`.
Interfaces: retain existing installed fixture and one-turn assertions; extract
the existing async rehearsal/cleanup body into a private shared test helper.

- [x] Add a bounded regression that writes data, closes the byte pipe, drains
  remaining chunks, then reads EOF twice. Observe the second read currently times
  out. Add reader-side EOF state; do not treat writer closure as immediate EOF
  while queued data remains:

  ```python
  if self._eof_received:
      return b""
  if not self._pending:
      self._pending = await self._queue.get()
  if not self._pending:
      self._eof_received = True
      return b""
  ```

- [x] Run boundary tests; preserve RED/GREEN. Extract existing rehearsal body
  without semantic changes and keep its actual owner-closure assertions and
  failure-only cleanup. Existing successful turn uses the same helper.
- [x] Add an Edge event clock that signals registration of its actual 5-second
  handshake deadline. Hold real factory.open until that deadline is advanced and
  real Edge task has emitted timeout and complete receipt. Then release original
  factory.open; no lowered production deadlines or wall-clock delay triggers.
- [x] Assert actual managed result is non-COMPLETED, Edge SESSION_TIMEOUT, complete
  matching bridge receipt, final outcome not CLEANUP_INCOMPLETE, exactly one
  positive ACK, zero provider calls, no operation fault/entries/turns and owner
  IDLE. Shared helper must prove task/resource teardown before loop shutdown.
- [x] Run installed/boundary/bridge/safety suites and statics. Obtain independent
  task and integrated review, audit preservation, then record bounded acceptance.

## Final gate

- [x] Re-run the connected operation-drain covering gate including these new
  regressions; fresh statics, review packets and preservation audit.
- [x] Update checkpoint/ledger with the exact repaired defect and original
  failure's remaining causation uncertainty. Keep broader Phase 1 active.

Self-review: two disjoint editing domains; Task 2 integration depends on Task 1
source, but fixture and regression preparation can proceed concurrently. No
commits or new environment setup. Existing isolated worktree is already verified.
