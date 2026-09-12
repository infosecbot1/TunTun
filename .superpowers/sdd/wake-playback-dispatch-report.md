# Wake Playback Forced-Command and Entrypoint Slice Report

## Result

Implemented the approved `run_wake_playback` forced-command/entrypoint slice with strict legacy compatibility:

- Core now exposes `DispatchVerb.RUN_WAKE_PLAYBACK = "run_wake_playback"`.
- Core validates request payloads as exactly `{"turn_id": "<canonical-lowercase-UUID>"}` before accepting an exact ready response payload.
- Core leaves stdin open for `RUN_PTT` and `RUN_WAKE_PLAYBACK`, while `RUN_WAKE` still half-closes stdin and still rejects trailing bytes.
- Dispatcher accepts queued post-frame bytes only for `stage`, `run_ptt`, and `run_wake_playback`.
- Dispatcher validates the new wake-playback payload, requires active `reachy_local`, binds the dedicated `wake_playback_entrypoint`, and passes `--turn-id` before the existing private binding args.
- Bundle builder emits `wake_playback_entrypoint = ["bin/python", "-m", "tuntun_edge.cli.wake_playback"]`.
- Edge bootstrap adds typed wake-playback invocation parsing and binding validation.
- Edge CLI adds `tuntun_edge.cli.wake_playback` with `main()` and `wake_playback()`, generic stderr, post-validation ACK ordering, runtime injection for tests, and fail-closed production runtime construction until the next slice.
- Legacy manifests without `wake_playback_entrypoint` remain valid for existing verbs and fail closed only for `run_wake_playback`.

## TDD RED evidence

Initial tests were added before production implementation and run against the missing verb/entrypoint path.

Command:

```bash
./.venv/bin/pytest tests/unit/poc/test_ssh_wake_playback_dispatch.py tests/unit/edge/test_reachy_wake_playback_entrypoint.py tests/unit/poc/test_reachy_a05_dispatcher.py::test_run_wake_playback_returns_ready_frame_then_execs_bound_duplex_entrypoint tests/unit/poc/test_reachy_a05_dispatcher.py::test_run_wake_playback_rejects_invalid_payload_before_handoff tests/unit/poc/test_reachy_a05_dispatcher.py::test_run_wake_playback_rejects_terminal_toggle_deployment_before_handoff tests/unit/poc/test_reachy_a05_dispatcher.py::test_legacy_manifest_existing_verbs_pass_but_wake_playback_fails_closed tests/unit/poc/test_reachy_a05_dispatcher.py::test_main_run_wake_playback_pipe_stdin_preserves_queued_child_input_after_ready tests/ci/test_reachy_a05_bundle.py::test_build_bundle_accepts_exact_contracts_and_edge_project_wheels
```

Expected RED signatures observed:

- `AttributeError: RUN_WAKE_PLAYBACK` from Core tests.
- Missing `parse_private_wake_playback_invocation` / `tuntun_edge.cli.wake_playback` from Edge tests.
- Dispatcher rejected unknown `run_wake_playback` and bundles lacking the new manifest field/import chain.
- Bundle output lacked `wake_playback_entrypoint`.

After initial implementation, focused tests were driven through intermediate failures before GREEN:

- Edge bootstrap indentation regression produced `IndentationError`, then was fixed.
- Core request validation was tightened from `.get("turn_id")` to exact keys plus canonical lowercase UUID after review feedback.
- UUID fixtures were changed to include lowercase `a-f` characters so uppercase/noncanonical tests are meaningful.
- Dispatcher test helper regression in wheel member generation was fixed before final GREEN.

## Final verification

Commands run successfully:

```bash
./.venv/bin/pytest tests/unit/poc/test_ssh_wake_playback_dispatch.py tests/unit/edge/test_reachy_wake_playback_entrypoint.py tests/unit/poc/test_reachy_a05_dispatcher.py tests/unit/poc/test_ssh_ptt.py tests/unit/poc/test_ssh_wake.py tests/unit/edge/test_reachy_ptt_entrypoint.py tests/ci/test_reachy_a05_bundle.py
```

Result:

```text
238 passed, 1 skipped, 2 warnings in 465.39s (0:07:45)
```

Additional focused checks:

```bash
./.venv/bin/pytest tests/unit/edge/test_reachy_wake_playback_entrypoint.py tests/unit/poc/test_reachy_a05_dispatcher.py::test_run_wake_playback_returns_ready_frame_then_execs_bound_duplex_entrypoint tests/unit/poc/test_reachy_a05_dispatcher.py::test_run_wake_playback_rejects_invalid_payload_before_handoff tests/unit/poc/test_reachy_a05_dispatcher.py::test_run_wake_playback_rejects_terminal_toggle_deployment_before_handoff tests/unit/poc/test_reachy_a05_dispatcher.py::test_run_wake_playback_rejects_inactive_deployment_before_handoff tests/unit/poc/test_reachy_a05_dispatcher.py::test_run_wake_playback_rejects_stale_generation_before_handoff tests/unit/poc/test_reachy_a05_dispatcher.py::test_legacy_manifest_existing_verbs_pass_but_wake_playback_fails_closed tests/unit/poc/test_reachy_a05_dispatcher.py::test_main_run_wake_playback_pipe_stdin_preserves_queued_child_input_after_ready
```

Result:

```text
27 passed, 2 warnings
```

Static gates:

```bash
./.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/reachy/ssh_forced.py apps/edge/src/tuntun_edge/bootstrap/ptt.py apps/edge/src/tuntun_edge/cli/main.py apps/edge/src/tuntun_edge/cli/wake_playback.py scripts/build_reachy_a05_bundle.py scripts/reachy_a05_forced_dispatcher.py tests/unit/poc/test_ssh_wake_playback_dispatch.py tests/unit/edge/test_reachy_wake_playback_entrypoint.py tests/unit/poc/test_reachy_a05_dispatcher.py tests/ci/test_reachy_a05_bundle.py
./.venv/bin/ruff check apps/core/src/tuntun_core/adapters/reachy/ssh_forced.py apps/edge/src/tuntun_edge/bootstrap/ptt.py apps/edge/src/tuntun_edge/cli/main.py apps/edge/src/tuntun_edge/cli/wake_playback.py scripts/build_reachy_a05_bundle.py scripts/reachy_a05_forced_dispatcher.py tests/unit/poc/test_ssh_wake_playback_dispatch.py tests/unit/edge/test_reachy_wake_playback_entrypoint.py tests/unit/poc/test_reachy_a05_dispatcher.py tests/ci/test_reachy_a05_bundle.py
./.venv/bin/mypy apps/core/src/tuntun_core/adapters/reachy/ssh_forced.py apps/edge/src/tuntun_edge/bootstrap/ptt.py apps/edge/src/tuntun_edge/cli/main.py apps/edge/src/tuntun_edge/cli/wake_playback.py scripts/build_reachy_a05_bundle.py scripts/reachy_a05_forced_dispatcher.py
./.venv/bin/python -m py_compile apps/core/src/tuntun_core/adapters/reachy/ssh_forced.py apps/edge/src/tuntun_edge/bootstrap/ptt.py apps/edge/src/tuntun_edge/cli/main.py apps/edge/src/tuntun_edge/cli/wake_playback.py scripts/build_reachy_a05_bundle.py scripts/reachy_a05_forced_dispatcher.py
git diff --check
```

Results:

- Ruff format: `10 files already formatted`.
- Ruff lint: `All checks passed!`
- Mypy: `Success: no issues found in 6 source files`.
- Python compile: clean under project venv Python 3.12.14.
- `git diff --check`: clean.

Root also independently ran a post-edit focused check:

```text
23 passed, 117 deselected (132.47s)
```

## Scoped files

Production:

- `apps/core/src/tuntun_core/adapters/reachy/ssh_forced.py`
- `apps/edge/src/tuntun_edge/bootstrap/ptt.py`
- `apps/edge/src/tuntun_edge/cli/main.py`
- `apps/edge/src/tuntun_edge/cli/wake_playback.py`
- `scripts/build_reachy_a05_bundle.py`
- `scripts/reachy_a05_forced_dispatcher.py`

Tests:

- `tests/unit/poc/test_ssh_wake_playback_dispatch.py`
- `tests/unit/edge/test_reachy_wake_playback_entrypoint.py`
- `tests/unit/poc/test_reachy_a05_dispatcher.py`
- `tests/ci/test_reachy_a05_bundle.py`

Report:

- `.superpowers/sdd/wake-playback-dispatch-report.md`

## Explicit non-changes

- Did not modify playback guard files from commits `6ca3dc9` / `76dcc54`:
  - `packages/contracts/src/tuntun_contracts/poc/framing.py`
  - `tests/unit/poc/test_framing.py`
- Did not access hardware, network, Keychain, providers, or `/opt`.
- Did not widen `RUN_WAKE` stdin semantics.
- Did not add duplicate state-generation payload fields.
- Did not include unrelated untracked wake-playback supervisor/session files in this slice.

## Concerns

- `python3.11` was not available in this shell, so the requested 3.11 compile check could not be run directly. The project declares `requires-python = "==3.12.*"` and all compile/type/test gates were run with the project venv Python 3.12.14.
- The shell prints `pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable` before commands. It did not affect command exit status or test/lint/type outcomes.
