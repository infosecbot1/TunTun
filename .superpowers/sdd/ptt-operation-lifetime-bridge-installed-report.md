# Task 6 root installed regression

2026-09-21. Existing installed SQL/actual Core+Edge rehearsal, only private
external boundary substitutions. No Git/install/network/provider/hardware action.

Added test_installed_eof_cleanup_survives_supervisor_reader_cancellation to
tests/integration/test_installed_guest_ptt_offline.py. Gates actual Edge EOF return
on actual reader cleanup entry + process close start, then resumes at supervisor
teardown via loop.call_soon. No production deadline or success assertion changed.
Also records content-free bridge outcome/receipt and Edge terminal/cancel states
in failure snapshot before fallback cleanup. Existing fixture untouched.

RED on unchanged bridge, terminal root64671 exit1:

```
.venv/bin/pytest -q tests/integration/test_installed_guest_ptt_offline.py::test_installed_eof_cleanup_survives_supervisor_reader_cancellation --tb=short --junitxml=.superpowers/sdd/ptt-operation-lifetime-bridge-installed-red.xml
1 failed, 1 inherited warning in 6.73s
```

Expected actual ReachyTalkError with safety-release and managed RuntimeError notes.
Controls receipt3.934356/ACK3.940920; Edge outcomes empty; coordinator safety_blocked
with three ReachyLivePttSafetyError; operation_faultNone/count0. Bridge closedTrue,
cleanup_incomplete, receipt_completeTrue; Edge doneTrue/cancelledTrue/cancelling1.
This matches the independent bounded diagnostic. It is not proof of the original
combined run's exact interleaving; it is genuine causal RED before bridge edits.

One import sorting and assert formatting issue corrected after RED via Ruff.
Current installed file frozen while bridge worker implements; GREEN pending.
No root process live; never repoll64671. Current acceptance remains open.

## Initial installed GREEN

After the shared-owner implementation, root8287 TERMINALexit0:

```
.venv/bin/pytest -q tests/integration/test_installed_guest_ptt_offline.py::test_installed_eof_cleanup_survives_supervisor_reader_cancellation --tb=short --junitxml=.superpowers/sdd/ptt-operation-lifetime-bridge-installed-green-v1.xml
1 passed, 1 inherited warning in 12.20s
```

The unchanged regression asserts the actual reader received cancellation, Edge
consumed accepted ACK and finished uncancelled, exactly one ACK/process close,
COMPLETED bridge/turn, coordinator idle with no safety record, and healthy empty
tracker. The actual managed rehearsal verifies all background/Edge/tasks, client,
transport, inputs, private SQL access and process lease released before loop exit.
This is causal before/after proof for the demonstrated race, not a passing rerun
alone. Worker still refining setup/self-join edge cases; full frozen gate/review
remain pending. Root has no live process; never repoll8287.
