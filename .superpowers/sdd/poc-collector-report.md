# POC Collector Scaffold Report

## Scope

Finished the owner-private Phase 1 POC journal/report ingestion scaffold in the requested worktree.

Touched implementation paths:

- `apps/core/src/tuntun_core/services/poc/phase1_hardware_harness.py`
- `apps/core/src/tuntun_core/adapters/poc/phase1_hardware_harness.py`
- `scripts/collect_phase1_poc_hardware_evidence.py`
- `tests/ci/test_phase1_poc_hardware_collector_script.py`

Also wrote this required report:

- `.superpowers/sdd/poc-collector-report.md`

Unrelated dirty/staged wake-handoff files were present in the shared worktree and were not modified for this task.

## Implementation Summary

- Added service-layer owner-private run journal and collector report contracts, plus a pure assembly function that converts those content-free artifacts into existing `Phase1PocHardwareObservations`.
- Added adapter-layer owner-private artifact ingestion with exact SHA-256 binding, canonical contract parsing, size limits, final-component symlink rejection, literal ancestor symlink rejection, unsafe directory/file ownership and mode rejection, identity checks around open/read, and content-free normalized failures.
- Added CLI support for the complete artifact argument set while preserving fail-closed placeholder behavior when artifact arguments are absent.
- Kept output visibly `phase1-poc-hardware-evidence=written-untrusted`; `require_accepted=True` still rejects the produced evidence.

## TDD Evidence

### RED: new path-boundary behavior

Command:

```bash
env UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/ci/test_phase1_poc_hardware_collector_script.py -q -k 'relative_owner_private_artifact_paths or malformed_noncanonical_or_duplicate_key_report or oversized_owner_private_artifact or unsafe_parent_directory or symlinked_ancestor or normalizes_owner_private_artifact_failures_without_private_text'
```

Output:

```text
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
F.....FF.                                                                [100%]
=================================== FAILURES ===================================
__________ test_script_rejects_relative_owner_private_artifact_paths ___________

E       Failed: DID NOT RAISE <class 'SystemExit'>
----------------------------- Captured stdout call -----------------------------
phase1-poc-hardware-evidence=written-untrusted
____ test_script_rejects_owner_private_artifact_in_unsafe_parent_directory _____

E       Failed: DID NOT RAISE <class 'SystemExit'>
----------------------------- Captured stdout call -----------------------------
phase1-poc-hardware-evidence=written-untrusted
________ test_script_rejects_owner_private_artifact_symlinked_ancestor _________

E       Failed: DID NOT RAISE <class 'SystemExit'>
----------------------------- Captured stdout call -----------------------------
phase1-poc-hardware-evidence=written-untrusted
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ============================
FAILED tests/ci/test_phase1_poc_hardware_collector_script.py::test_script_rejects_relative_owner_private_artifact_paths
FAILED tests/ci/test_phase1_poc_hardware_collector_script.py::test_script_rejects_owner_private_artifact_in_unsafe_parent_directory
FAILED tests/ci/test_phase1_poc_hardware_collector_script.py::test_script_rejects_owner_private_artifact_symlinked_ancestor
3 failed, 6 passed, 22 deselected, 1 warning in 2.62s
```

The malformed report, oversized artifact, and content-free private-text tests were already green in the prior WIP, so I do not claim RED evidence for those inherited behaviors.

### GREEN: new path-boundary behavior

Command:

```bash
env UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/ci/test_phase1_poc_hardware_collector_script.py -q -k 'relative_owner_private_artifact_paths or malformed_noncanonical_or_duplicate_key_report or oversized_owner_private_artifact or unsafe_parent_directory or symlinked_ancestor or normalizes_owner_private_artifact_failures_without_private_text'
```

Output:

```text
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
.........                                                                [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
9 passed, 22 deselected, 1 warning in 1.38s
```

### Mypy fix evidence

Command:

```bash
env UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run mypy --strict apps/core/src/tuntun_core/services/poc/phase1_hardware_harness.py apps/core/src/tuntun_core/adapters/poc/phase1_hardware_harness.py scripts/collect_phase1_poc_hardware_evidence.py tests/ci/test_phase1_poc_hardware_collector_script.py
```

Initial output:

```text
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
tests/ci/test_phase1_poc_hardware_collector_script.py:602: error: Value of type "object" is not indexable  [index]
tests/ci/test_phase1_poc_hardware_collector_script.py:603: error: Value of type "object" is not indexable  [index]
pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']
Found 2 errors in 1 file (checked 4 source files)
```

After adding a typed test helper:

```text
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']
Success: no issues found in 4 source files
```

## Final Verification

Command:

```bash
env UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/ci/test_phase1_poc_hardware_collector_script.py tests/unit/poc/test_phase1_poc_hardware_harness.py tests/ci/test_phase1_poc_evidence.py tests/ci/test_phase1_poc_verifier_script.py -q
```

Output:

```text
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
........................................................................ [ 59%]
..................................................                       [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
122 passed, 1 warning in 23.13s
```

Command:

```bash
env UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/ci/test_phase1_poc_hardware_collector_script.py -q
```

Output:

```text
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
.................................                                        [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
33 passed, 1 warning in 2.78s
```

Command:

```bash
env UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/unit/poc/test_phase1_poc_hardware_harness.py -q
```

Output:

```text
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
........                                                                 [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
8 passed, 1 warning in 0.93s
```

Command:

```bash
env UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/ci/test_phase1_poc_evidence.py -q
```

Output:

```text
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
..................................................                       [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
50 passed, 1 warning in 8.86s
```

Command:

```bash
env UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/ci/test_phase1_poc_verifier_script.py -q
```

Output:

```text
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
...............................                                          [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
31 passed, 1 warning in 10.25s
```

Command:

```bash
env UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run ruff format --check apps/core/src/tuntun_core/services/poc/phase1_hardware_harness.py apps/core/src/tuntun_core/adapters/poc/phase1_hardware_harness.py scripts/collect_phase1_poc_hardware_evidence.py tests/ci/test_phase1_poc_hardware_collector_script.py
```

Output:

```text
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
4 files already formatted
```

Command:

```bash
env UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run ruff check apps/core/src/tuntun_core/services/poc/phase1_hardware_harness.py apps/core/src/tuntun_core/adapters/poc/phase1_hardware_harness.py scripts/collect_phase1_poc_hardware_evidence.py tests/ci/test_phase1_poc_hardware_collector_script.py
```

Output:

```text
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
All checks passed!
```

Command:

```bash
env UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run mypy --strict apps/core/src/tuntun_core/services/poc/phase1_hardware_harness.py apps/core/src/tuntun_core/adapters/poc/phase1_hardware_harness.py scripts/collect_phase1_poc_hardware_evidence.py tests/ci/test_phase1_poc_hardware_collector_script.py
```

Output:

```text
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']
Success: no issues found in 4 source files
```

Command:

```bash
git diff --check
```

Output:

```text
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
```

## Notes And Concerns

- The shell consistently emitted `pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable`; commands still completed successfully.
- `uv run` initially failed with the default home-directory cache because the sandbox cannot create `/Users/smishra9/.cache/uv`. All subsequent `uv` commands used `UV_CACHE_DIR=/private/tmp/tuntun-uv-cache`.
- The prior WIP already implemented several parser-level protections, so I only have fresh RED evidence for the missing path-boundary behaviors I finished: relative path rejection, unsafe parent directory rejection, and symlinked ancestor rejection.
- This remains an owner-private untrusted ingestion scaffold only. It does not add production telemetry, independent provenance verification, accepted evidence, cloud access, Keychain access, LAN access, or physical Reachy access.
