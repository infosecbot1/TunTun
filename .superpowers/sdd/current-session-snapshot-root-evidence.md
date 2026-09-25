# Current-session snapshot root verification — 2026-09-20

Scope: the two-file authenticated-session snapshot prerequisite. This is not full
active-face integration, model/physical acceptance, or whole-goal completion.

## Fresh final-source checks

Root ran the exact scoped transport selection after implementer DONE:

```sh
.venv/bin/python -m pytest tests/integration/reachy/test_production_composition.py tests/integration/reachy/test_wss_lifecycle.py tests/contract/reachy/test_foundation_reachy_port.py tests/contract/reachy/test_guest_disclosure_transport.py -q --tb=short
```

Result: **187 passed, 3 warnings in 4.05 seconds**, exit 0. The existing tests
need ephemeral localhost WebSocket binds and ran with the narrowly requested
sandbox permission. No external service or hardware was contacted. The
implementer's first sandboxed attempt had three bind denials; its authorized
identical retry also passed 187. Neither the tests nor assertions were excluded.

Warnings, unsuppressed: existing LangChainPendingDeprecationWarning,
tests.fixtures.provider_routes PytestAssertRewriteWarning, and Edge audioop
deprecation. These remain maintenance follow-ups; the snapshot adds none.

Root also ran:

```sh
.venv/bin/python -m ruff check apps/core/src/tuntun_core/adapters/reachy/current_session.py tests/integration/reachy/test_production_composition.py
.venv/bin/python -m ruff format --check apps/core/src/tuntun_core/adapters/reachy/current_session.py tests/integration/reachy/test_production_composition.py
.venv/bin/python -m mypy --strict apps/core/src/tuntun_core/adapters/reachy/current_session.py
.venv/bin/python -m compileall -q apps/core/src/tuntun_core/adapters/reachy/current_session.py tests/integration/reachy/test_production_composition.py
git diff --check
```

All passed. Ruff reports two already-formatted files; mypy reports one source
without issues plus the existing unused-override note. Compile and diff were
also checked as separate exit 0 commands.

## Source identity and preservation

The following SHA256 values were identical before and after root verification
and match the independently supplied review packet:

```text
c32f659a63067209f465055aae9b7d19f5d9c6d34aeb3226f7a247cd72087711  apps/core/src/tuntun_core/adapters/reachy/current_session.py
153a7138ebc2369167668dd22c44ced5e03ec69919dadddc25929be41c2177f7  tests/integration/reachy/test_production_composition.py
```

`current-session-snapshot-before.sha256` records 87 pre-existing dirty files;
86 remain byte-identical. The only changed pre-existing dirty file is the
authorized production-composition test. The review packet is generated against
its exact pre-task copy, so its earlier unrelated edits are excluded from this
task's diff. `current_session.py` was clean before this task. The implementation
plan is newly added; ignored reports/checkpoints are local work records.

HEAD is unchanged at `f779ee813929fdcf142d4adc681d2704c83f3a09`, and
`git diff --cached --name-only` is empty. No staging, commits, reset, clean,
installs, deployment, real database/secrets/Keychain/models/providers/camera or
hardware operations occurred.

## Separate open defect

The root synthetic worker-lifetime diagnostic failed as expected and remains
unrepaired. See `face-worker-ownership-diagnostic.md` and
`face-worker-ownership-design.md`. It is not part of the 187 passing transport
cases. Changing the original-frame cancellation retention guarantee is awaiting
the user's choice. No face-recognition activation is inferred from either result.
