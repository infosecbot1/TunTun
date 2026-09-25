# Async assembly promotion review fix

Date: 2026-09-20

Status: DONE; source frozen for independent review.

## Scope and root cause

Addressed the Important finding in `async-task-3-review-v1.md`. The real `assemble`
renamed its internal candidate staging directory to the requested final output before
`_cmd_assemble` drained its terminal verification-context cleanup. Held, failed, or
cancelled cleanup therefore exposed a complete candidate from an unfinished/failed CLI.

Only these source/test files changed for this fix:

- `scripts/assemble_release.py`
- `tests/release/test_candidate_assembly.py`

`tests/acceptance/test_release_async_callers.py` was inspected and exercised but is
byte-for-byte unchanged from this task's before copy. This report is the only other write.
Exact before copies are in `/private/tmp/tuntun-assembly-promotion-before.dN4gtI/`.

## Implementation

The CLI creates a private `TemporaryDirectory` adjacent to the intended output and calls
the unchanged real `assemble` with a candidate path inside that directory. Its `ExitStack`
keeps that owned directory alive throughout the operation and drained terminal close.
Only after successful close does the CLI recheck that the final destination is absent,
atomically rename the completed private candidate to that destination, and fsync the
output parent. Failure/cancellation unwinds only the owned temporary directory.

The initial destination check still rejects existing directories/symlinks, and the final
check also rejects an output created while terminal cleanup was pending. Existing output
is left intact. The operation-error/cleanup-error chaining is preserved.

No public API, direct `assemble` behavior, injected sync/async verifier behavior, raw
evidence ordering, frozen descriptor/snapshot lifetime, authorization policy, or ceremony
changed. Existing direct-assembly regressions run in the focused suite.

## RED before production edits

Added real-driver tests using the existing synthetic `assembly_fixture`; neither
`_cmd_assemble` nor `assemble` is mocked. Context/loaders and evidence/package verification
dependencies are synthetic. Tests cover held terminal close, successful promotion with
schema validation and artifact hashes, cleanup failure, repeated cancellation, repeated
cancellation plus cleanup failure, real P1R0 denial remaining primary over cleanup failure,
no leftover private staging, and preexisting output before/during cleanup.

```text
.venv/bin/python -m pytest -q tests/release/test_candidate_assembly.py -k real_assembly_cli

5 failed, 2 passed, 31 deselected, 1 warning in 1.24s
```

Four cases failed at `assert not visible_during_cleanup` because final output was already
visible. The output-created-during-cleanup case failed because the directory already
contained the incorrectly promoted candidate. Existing operation-error precedence and
preexisting-output rejection passed before the implementation change.

## GREEN and static verification

```text
.venv/bin/python -m pytest -q tests/release/test_candidate_assembly.py -k real_assembly_cli
7 passed, 31 deselected, 1 warning in 1.12s

.venv/bin/python -m pytest -q tests/acceptance/test_release_async_callers.py tests/release/test_candidate_assembly.py
52 passed, 1 warning in 2.31s

.venv/bin/ruff check scripts/assemble_release.py tests/release/test_candidate_assembly.py tests/acceptance/test_release_async_callers.py
All checks passed!

.venv/bin/ruff format --check scripts/assemble_release.py tests/release/test_candidate_assembly.py tests/acceptance/test_release_async_callers.py
3 files already formatted

.venv/bin/python -m py_compile scripts/assemble_release.py tests/release/test_candidate_assembly.py tests/acceptance/test_release_async_callers.py
exit 0

git diff --check
exit 0
```

The single warning is the existing LangChain `allowed_objects` pending-deprecation warning.
Reviewed the exact source/test diffs against this task's before copies, not HEAD.

Frozen SHA-256 values:

```text
d693de54b1f74a2327a2d5c8765cae9dfad605e45cf45d573ecf8276955996e9  scripts/assemble_release.py
0caf47267ecdbbfa17792b3e56a2695c4bc92c30b07cb536e7f07308f896df99  tests/release/test_candidate_assembly.py
472e4b983cf2708d35825062faedaab508c08ce73bab59e1f91a1379b14f8295  tests/acceptance/test_release_async_callers.py
```

Used only the existing `.venv`. No installs/network/real DB/secrets/Keychain/providers/
hardware or actual release/publication/tag/deploy/git staging/commit operations occurred.
Synthetic candidate files existed only inside pytest temporary directories. The root agent
owns independent review and the combined regression matrix after all source changes freeze.
