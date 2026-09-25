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

## 2026-09-12 re-review hardening follow-up

Scope:

- Normalized hostile public path coercion failures for both read and write, including `RuntimeError` and private `BaseException`, while preserving `asyncio.CancelledError`, `KeyboardInterrupt`, `SystemExit`, and `GeneratorExit`.
- Replaced direct final-output creation with owner-only sibling temp creation, data fsync, close, atomic no-replace hard-link publication, inode/mode/uid/nlink validation, owner-private ancestor revalidation around publication, and cleanup of owned temp/final links on failure.
- Required absolute output paths and rejected symlinked or group/world-writable ancestors before any output creation.
- Updated the relative-path RED test to target `tmp_path` and clean up in `finally`; removed the accidental root-level `relative-phase1-poc.json` test artifact after verifying it was a 2-byte `{}` file.

### RED: re-review adversarial subset before implementation

Command observed before this implementation:

```bash
env UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/ci/test_phase1_poc_hardware_collector_script.py -q -k 'private_fspath_failures or control_flow_fspath_failures or output_writer_rejects_relative or output_writer_rejects_symlinked_parent or output_writer_rejects_unsafe_parent_mode or output_writer_cleans_temp or output_writer_removes_final or output_writer_does_not_overwrite or output_writer_publishes_canonical'
```

Observed output summary:

```text
13 failed, 9 passed, 40 deselected, 1 warning in 0.61s
```

Observed failure reasons:

- Hostile `RuntimeError` and private `BaseException` from `__fspath__` leaked from read/write instead of becoming content-free `Phase1PocHardwareHarnessError`.
- Relative, symlinked-parent, and unsafe-parent output path tests did not raise.
- Partial write and fsync failures left a final output path.
- Close failure leaked raw `OSError(PRIVATE_SENTINEL)`.
- Link failure and destination-race tests did not raise because the old writer opened the final artifact directly.
- Directory fsync failure test failed because `_fsync_owner_private_directory` did not exist.

The RED run also created `relative-phase1-poc.json` in the worktree root through the intentionally failing old relative-output behavior. It was verified as a generated 2-byte `{}` artifact and removed before commit; the test now uses a `tmp_path` target plus `finally` cleanup.

### GREEN: focused hardening subset

Command:

```bash
env UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/ci/test_phase1_poc_hardware_collector_script.py -q -k 'private_fspath_failures or control_flow_fspath_failures or output_writer_rejects_relative or output_writer_rejects_symlinked_parent or output_writer_rejects_unsafe_parent_mode or output_writer_cleans_temp or output_writer_removes_final or output_writer_does_not_overwrite or output_writer_publishes_canonical'
```

Output:

```text
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
......................                                                   [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
22 passed, 40 deselected, 1 warning in 0.72s
```

### GREEN: focused/adjacent POC tests

Command:

```bash
env UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/ci/test_phase1_poc_hardware_collector_script.py tests/unit/poc/test_phase1_poc_hardware_harness.py tests/ci/test_phase1_poc_evidence.py tests/ci/test_phase1_poc_verifier_script.py -q
```

Output:

```text
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
........................................................................ [ 47%]
........................................................................ [ 95%]
.......                                                                  [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
151 passed, 1 warning in 16.92s
```

### GREEN: Ruff format/check on owned collector files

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

### GREEN: strict mypy on owned collector files

Command:

```bash
env UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run mypy apps/core/src/tuntun_core/services/poc/phase1_hardware_harness.py apps/core/src/tuntun_core/adapters/poc/phase1_hardware_harness.py scripts/collect_phase1_poc_hardware_evidence.py tests/ci/test_phase1_poc_hardware_collector_script.py
```

Output:

```text
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
pyproject.toml: note: unused section(s): module = ['LocalAuthentication', 'Quartz', 'Security']
Success: no issues found in 4 source files
```

### GREEN: py_compile and diff check

Command:

```bash
env UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run python -m py_compile apps/core/src/tuntun_core/services/poc/phase1_hardware_harness.py apps/core/src/tuntun_core/adapters/poc/phase1_hardware_harness.py scripts/collect_phase1_poc_hardware_evidence.py tests/ci/test_phase1_poc_hardware_collector_script.py
```

Output:

```text
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
```

Command:

```bash
git diff --check
```

Output:

```text
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
```

### Concern: repo-wide Python mypy currently fails outside owned collector paths

Command:

```bash
env UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run mypy apps/core/src apps/edge/src packages/contracts/src packages/testing/src
```

Output:

```text
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
apps/core/src/tuntun_core/adapters/reachy/ssh_wake.py:242: error: Argument 1 to "isfinite" has incompatible type "object"; expected "SupportsFloat | SupportsIndex"  [arg-type]
apps/core/src/tuntun_core/adapters/reachy/ssh_wake.py:243: error: Argument 1 to "float" has incompatible type "object"; expected "str | Buffer | SupportsFloat | SupportsIndex"  [arg-type]
apps/edge/src/tuntun_edge/audio/session.py:282: error: Unused "type: ignore" comment  [unused-ignore]
apps/edge/src/tuntun_edge/audio/model_adapters.py:1577: error: Argument 1 to "float" has incompatible type "object"; expected "str | Buffer | SupportsFloat | SupportsIndex"  [arg-type]
Found 4 errors in 3 files (checked 419 source files)
```

These files are unrelated dirty WIP from other agents and were not staged for this collector commit.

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

## Review Follow-Up Evidence

### RED: mixed mode, hostile path inputs, and untrusted envelope persistence

Command:

```bash
env UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/ci/test_phase1_poc_hardware_collector_script.py -q -k 'mixed_injected_collector or accepts_string_path_inputs or normalizes_hostile_path_inputs or writes_untrusted_evidence_from_explicit_owner_private_artifacts or untrusted_evidence_envelope_rejects or owner_only_untrusted_envelope'
```

Output excerpt:

```text
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
FFFFFFFFF                                                                [100%]
=================================== FAILURES ===================================
___ test_script_rejects_mixed_injected_collector_and_owner_private_artifacts ___
E       Failed: DID NOT RAISE <class 'SystemExit'>
----------------------------- Captured stdout call -----------------------------
phase1-poc-hardware-evidence=written-untrusted
________ test_owner_private_artifact_reader_accepts_string_path_inputs _________
E       AttributeError: 'str' object has no attribute 'is_absolute'
_ test_owner_private_artifact_reader_normalizes_hostile_path_inputs[path_value0] _
E       AttributeError: '_HostilePathLike' object has no attribute 'is_absolute'
_ test_owner_private_artifact_reader_normalizes_hostile_path_inputs[path_value1] _
E       AttributeError: '_BytesPathLike' object has no attribute 'is_absolute'
_ test_owner_private_artifact_reader_normalizes_hostile_path_inputs[path_value2] _
E       AttributeError: 'object' object has no attribute 'is_absolute'
_ test_script_writes_untrusted_evidence_from_explicit_owner_private_artifacts __
E       assert b'owner-private-untrusted' in b'{"a05_evidence_sha256":"bbbb...
____________ test_untrusted_evidence_envelope_rejects_tampered_hash ____________
E       AttributeError: module 'tuntun_core.services.poc.phase1_hardware_harness' has no attribute 'Phase1PocUntrustedEvidenceEnvelopeV1'
_____ test_untrusted_evidence_envelope_rejects_tampered_embedded_evidence ______
E       AttributeError: module 'tuntun_core.services.poc.phase1_hardware_harness' has no attribute 'Phase1PocUntrustedEvidenceEnvelopeV1'
___ test_script_writes_owner_only_untrusted_envelope_from_injected_collector ___
E       Failed: DID NOT RAISE <class 'tuntun_core.services.poc.phase1_evidence.Phase1PocEvidenceError'>
=========================== short test summary info ============================
FAILED tests/ci/test_phase1_poc_hardware_collector_script.py::test_script_rejects_mixed_injected_collector_and_owner_private_artifacts
FAILED tests/ci/test_phase1_poc_hardware_collector_script.py::test_owner_private_artifact_reader_accepts_string_path_inputs
FAILED tests/ci/test_phase1_poc_hardware_collector_script.py::test_owner_private_artifact_reader_normalizes_hostile_path_inputs[path_value0]
FAILED tests/ci/test_phase1_poc_hardware_collector_script.py::test_owner_private_artifact_reader_normalizes_hostile_path_inputs[path_value1]
FAILED tests/ci/test_phase1_poc_hardware_collector_script.py::test_owner_private_artifact_reader_normalizes_hostile_path_inputs[path_value2]
FAILED tests/ci/test_phase1_poc_hardware_collector_script.py::test_script_writes_untrusted_evidence_from_explicit_owner_private_artifacts
FAILED tests/ci/test_phase1_poc_hardware_collector_script.py::test_untrusted_evidence_envelope_rejects_tampered_hash
FAILED tests/ci/test_phase1_poc_hardware_collector_script.py::test_untrusted_evidence_envelope_rejects_tampered_embedded_evidence
FAILED tests/ci/test_phase1_poc_hardware_collector_script.py::test_script_writes_owner_only_untrusted_envelope_from_injected_collector
9 failed, 31 deselected, 1 warning in 1.82s
```

The command output also included pytest temporary-directory cleanup warnings from unrelated prior temp model directories; those warnings were not related to the collector assertions.

### GREEN: review follow-up subset

Command:

```bash
env UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/ci/test_phase1_poc_hardware_collector_script.py -q -k 'mixed_injected_collector or accepts_string_path_inputs or normalizes_hostile_path_inputs or writes_untrusted_evidence_from_explicit_owner_private_artifacts or untrusted_evidence_envelope_rejects or owner_only_untrusted_envelope'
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
9 passed, 31 deselected, 1 warning in 3.48s
```

### GREEN: review follow-up full collector file

Command:

```bash
env UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/ci/test_phase1_poc_hardware_collector_script.py -q
```

Output:

```text
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
........................................                                 [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
40 passed, 1 warning in 3.88s
```

### GREEN: review follow-up final focused verification

Command:

```bash
env UV_CACHE_DIR=/private/tmp/tuntun-uv-cache uv run pytest tests/ci/test_phase1_poc_hardware_collector_script.py tests/unit/poc/test_phase1_poc_hardware_harness.py tests/ci/test_phase1_poc_evidence.py tests/ci/test_phase1_poc_verifier_script.py -q
```

Output:

```text
pyenv: cannot rehash: /Users/smishra9/.pyenv/shims isn't writable
........................................................................ [ 55%]
.........................................................                [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
129 passed, 1 warning in 17.08s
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
