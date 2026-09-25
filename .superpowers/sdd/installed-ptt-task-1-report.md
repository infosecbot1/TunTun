# Installed PTT Task 1 report

Date: 2026-09-20 (Asia/Singapore)

Status: DONE. No production source was edited and no production defect was found by
Task 1.

## Owned files

- `tests/fixtures/offline_reachy_ptt.py`
- `tests/integration/test_offline_reachy_ptt_boundary.py`
- `.superpowers/sdd/installed-ptt-task-1-report.md`

The pre-existing dirty worktree was preserved. Task 1 used only `apply_patch` for
edits and did not stage or commit. The helper/tests did not invoke network,
listeners, application subprocesses, hardware, installed secrets/DB/Keychain,
provider calls, or package installation.

## Boundary fidelity self-review

- `install_offline_ptt_boundary(monkeypatch)` patches only the physical PTT boundary:
  `production_ptt.SshPttBridge.connect` and `production_ptt.TerminalPttInput`. It does
  not patch SQL, providers, the core supervisor, readiness, outcomes, receipts, or
  acknowledgements.
- The returned bridge is an actual `SshPttBridge`; each edge task runs an actual
  `ReachyPttSession`; `ReachyA05TalkRuntime.run_fake_turn()` uses the actual
  `CorePttSessionSupervisor` and fake-provider pipeline.
- Two queue-backed byte pipes preserve async write/read/EOF behavior and honor
  `max_bytes`. Persistent `FrameDecoder` instances record decoded core-to-edge and
  edge-to-core frames without credentials.
- The scripted terminal input emits START, then waits for a decoded 20 ms PCM16
  capture frame to be committed to the edge-to-core queue before emitting SUBMIT.
- The safety receipt is assembled only by the edge session from positive synthetic
  media cleanup results. The actual bridge validates it and sends the actual
  SAFETY_ACK. The success test observes exactly one core-to-edge SAFETY_ACK and no
  edge-to-core SAFETY_ACK.
- Process close is idempotent, sends core EOF where needed, and directly joins its
  owned edge task. Both success and event-gated caller cancellation assert the edge
  tasks are done, inputs are closed, and processes are closed exactly once.
- The media clock uses the running event loop's monotonic time. There are no
  arbitrary sleeps; the only bounded test wait is the one-second wait for the
  input-created cancellation gate.

## TDD evidence

### Qualification RED: helper absent

Command:

```text
./.venv/bin/pytest -q tests/integration/test_offline_reachy_ptt_boundary.py
```

Relevant complete result:

```text
ERROR collecting tests/integration/test_offline_reachy_ptt_boundary.py
tests/integration/test_offline_reachy_ptt_boundary.py:11: in <module>
    from tests.fixtures.offline_reachy_ptt import install_offline_ptt_boundary
E   ModuleNotFoundError: No module named 'tests.fixtures.offline_reachy_ptt'
!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
1 warning, 1 error in 0.35s
```

This was the required absent-helper failure, not a production regression.

### Fixture correction before helper qualification

The first run after helper creation reached the real commissioning repository and
failed with `ReachyA05RepositoryError: Reachy ordinary lifecycle binding drift`.
The test had changed the PTT input mode only after the initial state. The test fixture
was corrected so `CORE_TERMINAL_TOGGLE` is bound from initial COMMISSIONED through
STAGED and ACTIVE. No production code changed.

### Failure-cleanup RED

Command:

```text
./.venv/bin/pytest -q tests/integration/test_offline_reachy_ptt_boundary.py
```

Relevant complete result:

```text
.F                                                                       [100%]
E       AttributeError: 'OfflinePttBoundary' object has no attribute 'input_created'
FAILED tests/integration/test_offline_reachy_ptt_boundary.py::test_caller_cancellation_closes_all_offline_boundary_owners
1 failed, 1 passed, 1 warning in 7.10s
```

The missing observation gate was then added. The final rerun below is clean apart
from the repository's existing LangChain pending-deprecation warning.

## Fresh final verification

Commands and complete concise outputs:

```text
$ ./.venv/bin/pytest -q tests/integration/test_offline_reachy_ptt_boundary.py
..                                                                       [100%]
2 passed, 1 warning in 0.49s

$ ./.venv/bin/pytest -q tests/integration/test_poc_ptt_loop.py::test_direct_core_edge_loop_completes_for_terminal_and_reachy_local_modes tests/integration/test_poc_ptt_loop.py::test_faults_fail_closed_and_cleanup_owned_tasks
........                                                                 [100%]
8 passed, 1 warning in 0.48s

$ ./.venv/bin/pytest -q tests/unit/poc/test_reachy_a05_talk_runtime.py
.........                                                                [100%]
9 passed, 1 warning in 1.40s

$ ./.venv/bin/ruff check tests/fixtures/offline_reachy_ptt.py tests/integration/test_offline_reachy_ptt_boundary.py
All checks passed!

$ ./.venv/bin/ruff format --check tests/fixtures/offline_reachy_ptt.py tests/integration/test_offline_reachy_ptt_boundary.py
2 files already formatted
```

Each pytest invocation emitted the same existing warning:

```text
LangChainPendingDeprecationWarning: The default value of `allowed_objects` will
change in a future version. Pass an explicit value to suppress this warning.
```

Per the no-subprocess constraint, Task 1 did not run the standalone simulator test
in `test_poc_ptt_loop.py`; only the two explicitly permitted direct/fault test nodes
above were run.

## SHA-256 evidence

Command:

```text
shasum -a 256 tests/fixtures/offline_reachy_ptt.py tests/integration/test_offline_reachy_ptt_boundary.py apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py apps/core/src/tuntun_core/adapters/reachy/production_ptt.py
```

Output:

```text
11027df94b6eb96d120c5b0c4f16c741e67625fb84bda85463362489da29055e  tests/fixtures/offline_reachy_ptt.py
dd34200b6ac5a6c989eed7110ccad94636ee76780c51ee4ee4959131ff5f9b62  tests/integration/test_offline_reachy_ptt_boundary.py
50b8307bc1a972a3f248daf3058bf7cb9c0dd16425a3ab0574f514762ad77632  apps/core/src/tuntun_core/adapters/reachy/ssh_ptt.py
1481562a4e601aec33e08069f84d46014ca38031ecacbfb122c012e59b29aef0  apps/core/src/tuntun_core/adapters/reachy/production_ptt.py
```

The production hashes identify the exact already-present sources inspected by Task
1; they are not claims that those files were clean before this task.

## Scope statement

This qualification proves a full offline in-memory physical-boundary rehearsal for
the installed terminal-toggle PTT protocol. It is not live-home readiness and does
not claim full Phase 1 completion.
