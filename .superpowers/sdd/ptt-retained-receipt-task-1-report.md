# PTT retained receipt Task 1 report

## Scope and result

Implemented only bridge-owned retained-receipt handling in the two assigned code/test
files. A complete, same-turn receipt admitted through `SshPttBridge.receive()` is now
reused by cleanup instead of being lost to a second read. The generated ACK is admitted
by the existing duplex guard before it is written, and the final outcome is published
only after the ACK write commits. No public signature, timeout, controller, dependency,
or live-system behavior was added.

Fail-closed controls cover wrong-turn, duplicate, bad-sequence, malformed inbound,
malformed outbound, and truncated-at-EOF input after a cached receipt; absent or
incomplete proof; ACK write failure and cleanup cancellation; process-close failure;
and repeated close. Decoder failures abort the guard before cached proof can be reused.
The documented public `send()` cancellation tie remains COMMITTED, while an ACK write
error cannot retain a successful outcome and cleanup-path ACK cancellation remains
`CLEANUP_INCOMPLETE`.

## TDD evidence

Initial retained-receipt RED, before the source edit:

```text
.venv/bin/pytest -q tests/unit/poc/test_ssh_ptt.py
exit 1
FAILED ...test_ptt_bridge_retains_received_receipt_until_cleanup_ack[eof]
FAILED ...test_ptt_bridge_retains_received_receipt_until_cleanup_ack[explicit_close]
2 failed, 9 passed, 1 warning in 2.53s
```

Both cases preserved `final_safety_receipt`, but failed at `len(accepted_acks) == 1`
because cleanup emitted zero ACKs after rereading EOF.

Expanded negative-control RED, still before the source edit:

```text
.venv/bin/pytest -q tests/unit/poc/test_ssh_ptt.py
exit 1
5 failed, 14 passed, 1 warning in 2.62s
```

The additional failures showed no ACK for cached incomplete proof, a public positive
ACK write error retaining `COMPLETED`, and cleanup never reaching the cancellation
case because it reread EOF.

Send-side decode-poison RED:

```text
.venv/bin/pytest -q \
  tests/unit/poc/test_ssh_ptt.py::test_ptt_bridge_never_reuses_cached_receipt_after_send_decode_error
exit 1
1 failed, 1 warning in 1.02s
```

The malformed outbound frame left the guard reusable and cleanup wrote one positive
ACK from the earlier cached receipt.

Truncated trailing frame at EOF RED:

```text
.venv/bin/pytest -q \
  tests/unit/poc/test_ssh_ptt.py::test_ptt_bridge_never_reuses_cached_receipt_after_truncated_frame_at_eof
exit 1
1 failed, 1 warning in 0.64s
```

EOF skipped `FrameDecoder.finish()`, so buffered truncated input was not rejected.

Final focused GREEN:

```text
.venv/bin/pytest -q tests/unit/poc/test_ssh_ptt.py
exit 0
21 passed, 1 warning in 7.45s
```

Broader protocol/supervisor/bridge GREEN:

```text
.venv/bin/pytest -q \
  tests/unit/poc/test_framing.py \
  tests/unit/poc/test_session_supervisor.py \
  tests/unit/poc/test_ssh_ptt.py
exit 0
285 passed, 1 warning in 14.57s
```

Static verification:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py tests/unit/poc/test_ssh_ptt.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py tests/unit/poc/test_ssh_ptt.py
.venv/bin/mypy --strict apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py
git diff --check -- apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py tests/unit/poc/test_ssh_ptt.py
exit 0
All checks passed!
2 files already formatted
Success: no issues found in 1 source file
```

The pytest warning is the existing LangGraph `allowed_objects` pending-deprecation
warning. Mypy also reports the existing note about unused platform-specific config
sections; neither is introduced by this task.

## Self-review and freeze

Self-review found and regression-tested two additional cached-proof hazards within the
requested protocol-poisoning boundary: outbound decode failure and EOF with a buffered
truncated frame. The final diff has no whitespace errors. Process-close failure and
repeated close remain exercised by the pre-existing actual-bridge tests. No Task 2,
supervisor, fixture, installed-database, timeout, or live-action changes were made.

Frozen for independent review:

- `apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py`
- `tests/unit/poc/test_ssh_ptt.py`
- `.superpowers/sdd/ptt-retained-receipt-task-1-report.md`

Concern: integration-level final-outcome policy after an already closed transport is
owned by the existing supervisor and Task 2 review, not this bridge patch. This repair
does not establish original-v1 causation or home readiness.

## Independent-review P1 repair

Independent review found a concurrent publication race: public `send(SAFETY_ACK)`
admits the ACK into the guard before awaiting the process write. While that write was
pending, concurrent `close()` could establish `CLEANUP_INCOMPLETE` (including a process
close failure), after which normal ACK completion or the documented cancellation-as-
COMMITTED path unconditionally replaced the unsuccessful cleanup outcome with
`COMPLETED`.

A deterministic synthetic process now gates the admitted ACK write, allows concurrent
close and process-close failure to complete first, and then exercises both normal write
completion and cancellation.

Review-fix RED, before the source repair:

```text
.venv/bin/pytest -q \
  tests/unit/poc/test_ssh_ptt.py::test_ptt_bridge_late_ack_completion_cannot_overwrite_failed_close
exit 1
2 failed, 1 warning in 0.58s
```

Both parameter cases observed `CLEANUP_INCOMPLETE` after close, then failed because the
late ACK path changed `final_outcome` to `COMPLETED`.

Minimal repair: committed ACK outcomes publish only when the already established final
outcome is not `CLEANUP_INCOMPLETE`. This synchronous check-and-publish has no await
boundary, keeps unsuccessful cleanup sticky, and retains the cancellation result of
`PttSendCommit.COMMITTED`.

Focused review-fix GREEN:

```text
.venv/bin/pytest -q \
  tests/unit/poc/test_ssh_ptt.py::test_ptt_bridge_late_ack_completion_cannot_overwrite_failed_close
exit 0
2 passed, 1 warning in 0.30s
```

Fresh requested covering GREEN:

```text
.venv/bin/pytest -q \
  tests/unit/poc/test_ssh_ptt.py \
  tests/unit/poc/test_session_supervisor.py \
  tests/unit/poc/test_framing.py
exit 0
287 passed, 1 warning in 8.91s
```

Fresh post-review statics:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py tests/unit/poc/test_ssh_ptt.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py tests/unit/poc/test_ssh_ptt.py
.venv/bin/mypy --strict apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py
git diff --check -- apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py tests/unit/poc/test_ssh_ptt.py
exit 0
All checks passed!
2 files already formatted
Success: no issues found in 1 source file
```

The same three Task 1 paths listed above are frozen again for post-fix independent
review. No other file, Git, dependency, timeout, fixture, supervisor, database, or live
action was changed for this repair.

## Final-review explicit-close decoder repair

Final review found that the EOF path finalized the incremental receive decoder, but
explicit close did not. After `receive()` admitted a valid complete receipt and consumed
a 10-byte trailing frame fragment, `close()` reused the cached proof, emitted a positive
ACK, and published `PLAYBACK_FAILED` without rejecting the unfinished wire input.

Explicit-close RED, before the decoder repair:

```text
.venv/bin/pytest -q \
  tests/unit/poc/test_ssh_ptt.py::test_ptt_bridge_never_reuses_cached_receipt_after_truncated_frame_at_close
exit 1
1 failed, 1 warning in 0.39s
```

The failure showed one positive safety ACK where none was permitted.

Minimal repair: the bridge now owns an explicit receive-decoder-finished flag and a
single finish path. Cleanup finalizes consumed decoder state before accepting retained
proof. A clean decoder previously finished by EOF is a no-op through owned state, while
unfinished or poisoned decoder state still raises `FrameProtocolError`, aborts the
guard, and forces `CLEANUP_INCOMPLETE`. Receipt acquisition may still span fragmented
reads before terminal cleanup.

Focused explicit-close, EOF, and clean retained-proof GREEN:

```text
.venv/bin/pytest -q \
  tests/unit/poc/test_ssh_ptt.py::test_ptt_bridge_never_reuses_cached_receipt_after_truncated_frame_at_close \
  tests/unit/poc/test_ssh_ptt.py::test_ptt_bridge_never_reuses_cached_receipt_after_truncated_frame_at_eof \
  tests/unit/poc/test_ssh_ptt.py::test_ptt_bridge_retains_received_receipt_until_cleanup_ack
exit 0
4 passed, 1 warning in 0.25s
```

Fresh final requested covering GREEN:

```text
.venv/bin/pytest -q \
  tests/unit/poc/test_ssh_ptt.py \
  tests/unit/poc/test_framing.py \
  tests/unit/poc/test_session_supervisor.py
exit 0
288 passed, 1 warning in 7.66s
```

Fresh final statics:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py tests/unit/poc/test_ssh_ptt.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py tests/unit/poc/test_ssh_ptt.py
.venv/bin/mypy --strict apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py
git diff --check -- apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py tests/unit/poc/test_ssh_ptt.py
exit 0
All checks passed!
2 files already formatted
Success: no issues found in 1 source file
```

The same three Task 1 paths are frozen after this repair. No other file, Git,
dependency, timeout, fixture, supervisor, database, or live action was changed.

## Same-read trailing-frame validation repair

Root's bounded diagnostic found that cleanup acquisition returned immediately when the
first safety receipt appeared in a decoded batch. Later complete frames from the same
already-consumed read were discarded without duplex-guard validation, allowing a
wrong-turn, duplicate-receipt, or bad-sequence frame to coexist with a positive ACK.
This is a confirmed requirement gap, not a claim about the v3 incident's cause.

Same-read RED, before the source repair:

```text
.venv/bin/pytest -q \
  tests/unit/poc/test_ssh_ptt.py::test_ptt_bridge_validates_trailing_frames_in_cleanup_receipt_batch \
  tests/unit/poc/test_ssh_ptt.py::test_ptt_bridge_accepts_fragmented_receipt_with_valid_trailing_control
exit 1
3 failed, 1 passed, 1 warning in 0.53s
```

Each poison variant emitted one positive ACK. The valid control proved that receipt
fragmentation remained supported before the loop change.

Minimal repair: `_read_until_receipt()` stores the admitted receipt for the current
decoded batch, validates all remaining frames through the existing guard, and returns
the receipt only after that entire batch succeeds. No controller, deadline, frame
acceptance, or public interface changed.

The first placement of the batch accumulator was caught by the valid fragmentation
control (`3 passed, 1 failed` with `UnboundLocalError` in 0.38s); it was moved into the
cleanup-read loop before final verification.

Focused GREEN:

```text
.venv/bin/pytest -q \
  tests/unit/poc/test_ssh_ptt.py::test_ptt_bridge_validates_trailing_frames_in_cleanup_receipt_batch \
  tests/unit/poc/test_ssh_ptt.py::test_ptt_bridge_accepts_fragmented_receipt_with_valid_trailing_control
exit 0
4 passed, 1 warning in 0.35s
```

Fresh final requested covering GREEN:

```text
.venv/bin/pytest -q \
  tests/unit/poc/test_ssh_ptt.py \
  tests/unit/poc/test_framing.py \
  tests/unit/poc/test_session_supervisor.py
exit 0
292 passed, 1 warning in 8.48s
```

Fresh final statics:

```text
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py tests/unit/poc/test_ssh_ptt.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py tests/unit/poc/test_ssh_ptt.py
.venv/bin/mypy --strict apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py
git diff --check -- apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py tests/unit/poc/test_ssh_ptt.py
exit 0
All checks passed!
2 files already formatted
Success: no issues found in 1 source file
```

The same three Task 1 paths are frozen after this repair. No other file, Git,
dependency, deadline, controller, fixture, supervisor, database, or live action was
changed.
