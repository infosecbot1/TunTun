# Release manifest task 1 report

## Superseded-design RED evidence

The original runtime-root record proposal was tested before any production edits.
Command:

```text
.venv/bin/python -m pytest tests/release/test_release_ceremony_production.py::test_production_runner_installs_and_verifies_exact_bytes_on_clean_target tests/unit/test_installed_release_record_location.py -q
```

Result: exit status 1, terminal command completed synchronously (no session ID;
no live handles). Ten tests failed and one warning was emitted. The failures
showed the old in-candidate overwrite and in-tree reader path: the clean and
candidate-manifest installation cases failed tree equality or verification,
the ceremony reader rejected a runtime-root record, the collector read the
candidate-local decoy, and invalid-record cases reached the forbidden external
boundary. This evidence is retained as superseded-design history only; it does
not validate the final per-release-sibling layout.

## Scope and status

Implementation resumed under the amended per-release sibling design. Final RED,
GREEN, static checks, hashes, concerns, and runtime handback will be appended
after the final five-file change is verified.

## Final-layout RED evidence

Command:

```text
.venv/bin/python -m pytest tests/release/test_release_ceremony_production.py::test_production_runner_installs_and_verifies_exact_bytes_on_clean_target tests/unit/test_installed_release_record_location.py -q
```

It reached terminal synchronously with exit status 1 (tool chunk id
`8d3441`, no session ID and no live handles). Final-layout tests reported
`14 failed, 4 passed, 1 warning`. Failures covered candidate-tree overwrite,
missing sibling readers, candidate-local decoy reads, and missing containment
guards. The four existing current-switch/negative cases that already passed
are retained as evidence; this RED run precedes all production edits.

## Final implementation

The producer now writes `<release-name>.installed-release.json` beside the staged release directory. Both readers share `INSTALLED_RELEASE_RECORD_SUFFIX`, resolve `current`, reject the releases root, outside paths, and non-directories, then read only that release sibling. The ceremony verifier hashes the complete candidate tree. No fallback, dual-write, migration, candidate exclusion, or runtime-root global record was added.

## Verification

Exact regression: `.venv/bin/python -m pytest tests/release/test_release_ceremony_production.py::test_production_runner_installs_and_verifies_exact_bytes_on_clean_target tests/unit/test_installed_release_record_location.py -q` — exit 0, `18 passed, 1 warning in 0.86s` (LangChainPendingDeprecationWarning at `langgraph/checkpoint/base/__init__.py:17`).

Covering: `.venv/bin/python -m pytest tests/release/test_release_ceremony_production.py tests/security/test_target_collectors.py tests/security/test_release_qualification.py tests/unit/test_installed_release_record_location.py -q` — exit 0, `41 passed, 1 warning in 1.02s` (same inherited warning).

Ruff check exited 0 with `All checks passed!`; ruff format check exited 0 with `5 files already formatted`. Mypy exited 1 only on inherited missing stubs for `tuntun_core.adapters.keychain.provider`/`.macos`, `scripts/evidence.py:634` returning Any, and the existing unused pyproject module section; no new changed-file error. `git diff --check` exited 0. Exercised tests used recording executors, synthetic keys, temporary roots, and patched packet processes; no live boundary was invoked.

Hashes: `d89533234d9b0543e6705d4cb2a7b5bd4b75a23d2b22dd744beaf58ada8b89c2 scripts/run_release_ceremony.py`; `ac7bab86a269bfae4e6dd278a4b00f13770a0a120de746c9167ca39ab02fb64f scripts/collect_target_runtime.py`; `8cad0a9dc846277915bc6cd8717abd6da168e64f9f7c8b8f66ab74ebaa6227a1 tests/release/test_release_ceremony_production.py`; `9858bb48aa5f744522cf427ec39d8320f1025b0cf9d51b10afdf90472c84fad8 tests/security/task5_evidence_support.py`; `677740743b6c14938f5d66738e96daf9fea11767064f87ad89f1281eb59b1ede tests/unit/test_installed_release_record_location.py`.

Mypy and the one LangChain warning are concerns; broad Phase 1, installed/home acceptance, running-service provenance, and independent root review remain unfinished. All commands reached terminal; no session IDs or live runtime handles remain. Runtime/source ownership is handed back to ROOT. No Git writes, installs, downloads, network actions, or ceremony invocation were performed.
