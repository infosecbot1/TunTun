# Task3 connected HTTP evidence correction

Read the full original task-3 brief, formal design and task-3-review-v1.md.
Root fully read and checked findings I1/I2/I3 against actual code. They are
test-evidence defects, not demonstrated production defects. Keep all production,
accepted Task1/2/4 and other Task3 code frozen. Root full19-module gate88293 is
TERMINALexit0:472passed/1existingwarning/244.18s; it does not close these findings.

Sole code ownership: tests/integration/test_owner_privacy_http.py. Sole report:
.superpowers/sdd/owner-privacy-read-task-3-http-fix-v2-report.md. Root retained exact
v1 beforecopy at owner-privacy-read-task-3-v1-before/tests/integration/test_owner_privacy_http.py.
Another agent owns only offline/reachy fixture cleanup M1, with a separate report.
Do not edit its files or the shared Task3 report. All edits via apply_patch. No
Git/network/install/live provider/robot/real DB/Keychain/process-list action.

Correct all I1/I2/I3 in one bounded wave:

- Select successful terminal ordinary route authentication AFTER preparation,
  not the initial dependency authentication. Commit external synthetic owner
  generation/second-eligible-owner changes after that auth returns and BEFORE
  final reader UoW entry. Preserve real combined auth and rollback-only reader
  transactions. Prove preparation and final authorization were reached and the
  finalizer did not publish. Never commit the reader's UoW or accept a lifecycle
  error as evidence of authorization rejection.
- Select the exact final reader UoW, not an earlier auth exit. Change native,
  same-token observation revision and graph identity during its REAL awaited
  exit; preserve real rollback/worker cleanup. Assert rejection/no partial DTO.
  Reuse the accepted direct-reader actual worker-exit pattern at
  tests/integration/storage/test_owner_privacy_views.py:630 as a reference, not
  as a replacement for connected signed HTTP proof.
- For ordering, positively handshake a same-factory contender waiting during
  final cleanup. No sleep-based sequencing. Record actual cleanup completion,
  synchronous finalize with no active SQL/factory owner, then contender resume.
  Own every created request/contender/task/event handle and release/cancel/join
  in finally from first creation, including assertion/request-failure paths.
  Keep the stated same-loop/factory limit; do not claim external-write atomicity.
- Retain a separately named snapshot-fault case. Add a real production
  observation-construction fault yielding enabled authority with consistent
  observations=None across consumers. Prove accessor/composition still bind,
  native closure remains installed, GET is unavailable, and no observer is
  constructed at GET time. No field-rebinding shortcut replacing construction.

Use stage/sentinel RED assertions on the old incorrect witnesses where feasible
to demonstrate the prior false positive, then corrected GREEN. No production
auth bypass or guard weakening. Test only the HTTP module while iterating and
run its complete final suite once, plus Ruff/format on that file. Root will run
combined affected coverage after both disjoint partitions freeze. Report exact
commands/output, stage/order assertions, warnings, hashes, terminal handles and
any unresolved requirement; do not claim Task3 acceptance yourself.
