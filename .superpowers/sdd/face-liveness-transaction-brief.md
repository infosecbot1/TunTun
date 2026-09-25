# Face-liveness early-denial transaction repair

2026-09-20. This restores the accepted governed face foundation's existing
consume-on-denial behavior; it does not design or activate active face identity.
Both scoped files were clean at HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09`
before this repair. The foundation originated in `425e8bf`.

## Evidence and scope

`FaceLivenessService.verify` calls `_consume_failed` for snapshot binding and
expiry denials while its read UoW is still open. `_consume_failed` opens a new
UoW; the production shared async transaction lock is non-reentrant and is held
until the first context exits. The current fake UoW does not model that boundary.

Move only those two existing checks after the snapshot read context exits.
Keep the same error codes, binding-before-expiry priority, final lock, fresh
failure clock, failure consumption/commit, no-inference early denial, and
concurrent single-use semantics. Do not weaken checks, reuse an unlocked
challenge for mutation, catch denial/cancellation errors, or change repositories,
contracts, migrations, camera grants, production composition, or hardware access.

## Test-first sequence

- [x] Add the parameterized unit regression in
  `tests/unit/identity/test_face_liveness.py` for binding and expiry early denials.
  Its exclusive-UoW context rejects nested entry synchronously rather than
  hanging. Assert exact PermissionError, no classifier call/success, a fresh
  failure timestamp, and commit counts `[1, 0, 1]` (start/read/failure).
- [x] Run `.venv/bin/python -m pytest tests/unit/identity/test_face_liveness.py
  -k early_denial -q --tb=short`; expect two assertion failures at nested entry.
- [x] Dedent the two checks in
  `apps/core/src/tuntun_core/services/identity/face_liveness.py` out of the read
  context. Leave `_consume_failed` unchanged.
- [x] Run the complete liveness tests and adjacent face/governance checks,
  Ruff/format, strict typing of changed production code, compile, and diff check.
- [x] Obtain independent review of the two-file diff, inspect any findings,
  then rerun the final bounded verification and record its exact evidence.

All tests are local synthetic fixtures. No staging, commits, dependency installs,
new public authority, listener activation, real camera/biometrics, or production
SQLCipher state. This repair is not completion of master Task 18 or Phase 1.
