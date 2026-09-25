# Shared uncaptured-prebind denial — ROOT acceptance

Accepted source/offline on 2026-09-24, uncommitted. Exactly native_terminal.py,
unit_of_work.py and new test_prebind_native_terminal.py are covered.

The exact initialization cleanup exception retains the uncaptured native and
separate guard before UnitOfWork termination. NativeTerminal completion remains
false permanently for this negative-only state. No captured worker is manufactured,
no outer native close is attempted, and ordinary captured/rejected cleanup remains
unchanged. AsyncUnitOfWork therefore retains its original, owning task and admission
instead of falsely reporting terminal release.

## Verification

- Implementer reported meaningful RED2 before source edits, GREEN4 and bounded
  compatibility188 plus producer2. Its raw-output transcription was inaccurate;
  this is explicitly qualified in its report and is not ROOT's raw evidence.
- ROOT fresh combined gate: 234 passed, one inherited LangChain warning, 33.97s
  (8c19c6/session53630 exit0). Includes all four new cases, accepted native/transaction/
  outcome/migration suites and all46 connected producer tests.
- ROOT Ruff3 (d84b9d), format3 (738fb1) and strict mypy2 (87e1b9) all pass.
  Existing mypy unused platform-module note only.
- Independent specification compliance and task quality approved, no findings.
  Cross-file checks confirm exact opener resources and AsyncUoW retention behavior.
- Commands and unaltered ROOT tool results: native-prebind-denial-task-root-terminal.json.
  Beforeimages, complete3path review.diff, final SHA256 manifest and review retained.
  Implementer SHA1 values were independently verified, not mistaken for SHA256.

The async regression cancels/drains a blocked admission waiter, physically closes
only exact fixture-owned resources on the actual creator executor, then shuts down
that idle executor. It never resets production denial, lock ownership or outcome.
Normal unused/pre-open-error controls still acknowledge complete; captured
initialization, returned-native rejection and wrapper ordering regressions pass.

## Limits and next work

This is a negative primitive prerequisite, not operational recovery. A different
task can still wait on the retained factory until the next connected managed slice
adds fail-fast quarantine and a pre-registered strong lease holder. Do not claim
restore qualification, installed readiness or whole Phase1 completion here.

Accepted producer-local lease retention and migration policy are unchanged; do not
remove them on the assumption this primitive replaces their responsibility. Current
native_terminal.py/unit_of_work.py hashes intentionally supersede those two entries
in the historical standalone native manifest. Other historical acceptance remains.

ROOT owns all runtime and has no live commands. Next managed restore brief is being
authored source-only in managed-restore-continuity-task-brief.md, including corrected
publisher/projection retention and service-level negative classification preserving
dependency direction. No managed implementation is yet accepted or dispatched.
Full Phase1 remains ACTIVE; all external/installed/Git/device/VPN holds and pending
major choices remain unchanged. No dependable home delivery ETA is asserted.
