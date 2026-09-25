# Installed PTT timeout investigation and diagnostics

2026-09-21. Synthetic/offline tests only. No production timeout, source behavior,
authority boundary, external adapter or admission check was changed.

## Evidence and limits

- Original combined gate80669:755 passed,1 SESSION_TIMEOUT failure. The failed
  installed Guest PTT case took7.973s; its original failure had no frame trace.
  Preserve `owner-offline-readiness-root-final-v1.xml` unchanged.
- Focused original test22528:1 passed in4.11s. This did not resolve the failure.
- Diagnostic same29file run96009:756 passed,1 inherited LangGraph warning,159.52s.
  `owner-offline-readiness-diagnostic-v2.xml` has exactly the same756 test IDs as
  v1 (independently checked), zero failures/errors/skips.
- Source trace found core handshake/input deadlines and edge-forwarded timeout
  outcomes. Bridge startup precedes durable factory admission and core handshake;
  delayed admission is a hypothesis, not a proved cause of the original failure.
  The new readiness lifecycle is unbound in this installed path and performs no
  recognizer/model work. This does not prove the increments are unrelated.
- The selected preceding tests contain no direct handshake/turn deadline or
  event-loop policy/task-factory substitutions found by the bounded source scan.

The original cause remains unestablished. Do not claim fixed, deterministic
reproduction, flakiness, physical readiness, or a timeout-policy correction.
Retain this as an unresolved delivery risk and use future frame evidence if it
recurs. A fresh all-green combined gate supports bounded source/offline acceptance,
not a broader reliability or installed/home claim.

## Diagnostic-only delta

`tests/integration/test_installed_guest_ptt_offline.py` wraps the existing private
in-memory process write and edge send, always awaiting the original operations.
It retains only relative monotonic time, direction, control kind and closed error
reason, then includes that trace, edge outcomes and existing method/path/model/store
summaries only in the failing completion assertion. No PCM, text, key, path,
credential or arbitrary payload is added. No deadlines or assertions were relaxed.
The trace origin is the first observed frame; it cannot measure pre-frame startup.

Independent review caught an incorrect reason attribute. Two new ERROR/ABORT
tests first had a fixture constructor mistake (67265:2 TypeErrors, not RED proof),
then correctly reproduced the missing reason (68405:2 intended assertion failures).
The helper now uses `ErrorPayload.reason_code.value`, with a third non-error
payload omission test. Focused23127:4 passed,1 inherited warning,4.21s; Ruff check
and format pass. Diagnostic-v2 review Approved/no C/I/Minor, exact hash
`eecdc4ffb740762129644b596b42cd8b17a3fd2726a8a7840558f605894aaa8c`.

Final29file root gate68648 is TERMINAL exit0 on corrected diagnostics:759 passed,
1 inherited warning,163.17s. All756 original test IDs retained plus3 diagnostics,
zero failures/errors/skips. Final44path packet is `owner-offline-readiness-final-v2-*`;
all44 hashes match and original43 hashes remain unchanged. This supports bounded
offline increment acceptance only; the original timeout risk remains unresolved.
