# Release-install manifest preservation implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Preserve every qualified candidate file while retaining the existing installed observation producer and both readers.

**Architecture:** Store the unchanged installed-release.v1 observation as a sibling of its release directory: runtime/releases/<release-name>.installed-release.json. Resolve current before selecting its per-release sibling; verify the entire candidate tree.

**Tech Stack:** Existing Python 3.12, pytest, cryptography and release scripts.

## Global Constraints

- Python 3.12, existing dependencies only; no installs or downloads.
- No Git writes, staging, commits, branch changes or cleanup.
- No network/listener, installed data, Keychain, real credentials, native clock, robot, VPN, provider or actual release ceremony execution.
- Only synthetic private temporary fixtures and recording external-command boundaries may execute.
- Preserve record schema, canonical bytes, qualification/commissioning checks and evidence hash semantics.
- No legacy path fallback, automatic migration, new trust root, signed native manifest change or running-service commit claim.
- One explicit runtime owner; ROOT hands ownership to the implementer only for this task and resumes after all handles are terminal.
- Worktree: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition.
- Full Phase 1 remains unfinished; no acceptance beyond this connected repair.

## Task 1: Separate installer observation from candidate bytes

**Files (relative to the exact worktree above):**
- Modify: scripts/run_release_ceremony.py
- Modify: scripts/collect_target_runtime.py
- Modify: tests/release/test_release_ceremony_production.py
- Modify: tests/security/task5_evidence_support.py
- Create: tests/unit/test_installed_release_record_location.py

**Interfaces:** Public runner/collector methods and private _read_installed_manifest(release_dir: Path) signature remain unchanged. Shared INSTALLED_RELEASE_RECORD_SUFFIX is ".installed-release.json".

- [x] **Step 1: Complete regression tests and observe RED before production edits.**

Root original reproduction19727b: one control passes/one candidate-manifest case fails. The previous runtime-root-layout proposal was superseded BEFORE production edits: its author RED10 failed, no live handles. Preserve the author's test work but adapt it to the final sibling layout below.

In the actual install test use candidate_manifest_names with values (), ("release-manifest.json",), ("installed-release.json",), and both names. Write original candidate_manifest bytes to each selected name before qualification, assert each remains exact after installation, and compare the complete trees:

```python
@pytest.mark.parametrize(
    "candidate_manifest_names",
    [
        (),
        ("release-manifest.json",),
        ("installed-release.json",),
        ("release-manifest.json", "installed-release.json"),
    ],
)
def test_production_runner_installs_and_verifies_exact_bytes_on_clean_target(
    tmp_path, monkeypatch, candidate_manifest_names: tuple[str, ...]
) -> None:

```

Replace creation and post-install assertions using the existing candidate_manifest bytes:

```python
    for name in candidate_manifest_names:
        (candidate_dir / name).write_bytes(candidate_manifest)
    # After obtaining installed_release:
    for name in candidate_manifest_names:
        assert (installed_release / name).read_bytes() == candidate_manifest
    assert _tree_manifest(installed_release) == _tree_manifest(candidate_dir)
    manifest = evidence.parse_control_json(
        installed_release.with_name(installed_release.name + ".installed-release.json"),
        max_bytes=65_536,
        require_canonical=True,
    )

```

Retain the existing four-field manifest assertion and qualified-artifact tamper test. Between successful verification and artifact tampering, add:

```python
    for name in candidate_manifest_names:
        (installed_release / name).write_bytes(b"changed candidate manifest")
        with pytest.raises(RuntimeError, match="qualified artifact mismatch"):
            runner.verify_evidence_pending_install(
                qualification,
                commissioning,
                expected_manifest_sha256=evidence.signed_envelope_sha256(qualification),
            )
        (installed_release / name).write_bytes(candidate_manifest)

```

Replace the new unit file with this complete content (formatting adjustments allowed):

```python
from __future__ import annotations

from hashlib import sha256
from pathlib import Path

import pytest

from scripts import collect_target_runtime as collector
from scripts import run_release_ceremony as ceremony
from scripts.evidence import canonical
from tests.security.task5_evidence_support import make_target_receipts


RECORD = {
    "schema_version": "tuntun.installed-release.v1",
    "version": "0.1.0-beta.1",
    "commit": "a" * 40,
    "installed_artifact_sha256": "b" * 64,
}


class ForbiddenCollector:
    def run_checked(self, command: tuple[str, ...]) -> None:
        raise AssertionError("invalid metadata reached an external command")


def layout(tmp_path: Path) -> tuple[Path, Path]:
    runtime = tmp_path / "runtime"
    release = runtime / "releases" / "candidate"
    release.mkdir(parents=True)
    (runtime / "current").symlink_to(Path("releases/candidate"))
    return runtime, release


def record_path(release: Path) -> Path:
    return release.with_name(release.name + ".installed-release.json")


def observe(reader: str, runtime: Path) -> object:
    if reader == "ceremony":
        return ceremony._read_installed_manifest(ceremony._current_release_dir(runtime))
    return collector._installed_binding(runtime, runtime.parent / "config", ForbiddenCollector(), {})


def test_ceremony_reads_only_release_sibling_record(tmp_path: Path) -> None:
    runtime, release = layout(tmp_path)
    record_path(release).write_bytes(canonical(RECORD))
    (release / "release-manifest.json").write_bytes(b"original signed candidate bytes")
    (release / "installed-release.json").write_bytes(b"candidate-owned same-name file")
    assert observe("ceremony", runtime) == RECORD


def test_collector_hashes_sibling_record_with_both_candidate_names(tmp_path: Path) -> None:
    receipts = make_target_receipts(tmp_path)
    runtime = receipts.runner.runtime_root
    release = (runtime / "current").resolve(strict=True)
    for name in ("release-manifest.json", "installed-release.json"):
        (release / name).write_bytes(b"candidate-owned bytes, not an installed observation")
    binding = collector._installed_binding(
        runtime,
        receipts.runner.config_root,
        receipts.runner.target_runner,
        receipts.commissioning.payload,
    )
    assert binding["installed_manifest_sha256"] == sha256(record_path(release).read_bytes()).hexdigest()
    assert binding["commit"] == receipts.candidate.commit


@pytest.mark.parametrize("reader", ["ceremony", "collector"])
@pytest.mark.parametrize("record_state", ["missing", "symlink"])
def test_invalid_sibling_record_never_falls_back_to_candidate_files(
    tmp_path: Path, reader: str, record_state: str
) -> None:
    runtime, release = layout(tmp_path)
    for path in (
        runtime / "installed-release.json",
        release / "release-manifest.json",
        release / "installed-release.json",
    ):
        path.write_bytes(canonical(RECORD))
    if record_state == "symlink":
        record_path(release).symlink_to(release / "installed-release.json")
    with pytest.raises(RuntimeError, match="installed release manifest invalid"):
        observe(reader, runtime)


@pytest.mark.parametrize("reader", ["ceremony", "collector"])
def test_current_switch_never_reuses_previous_release_record(tmp_path: Path, reader: str) -> None:
    runtime, release = layout(tmp_path)
    record_path(release).write_bytes(canonical(RECORD))
    replacement = release.with_name("replacement")
    replacement.mkdir()
    (runtime / "current").unlink()
    (runtime / "current").symlink_to(Path("releases/replacement"))
    with pytest.raises(RuntimeError, match="installed release manifest invalid"):
        observe(reader, runtime)
    assert record_path(release).read_bytes() == canonical(RECORD)


@pytest.mark.parametrize("reader", ["ceremony", "collector"])
@pytest.mark.parametrize("target_kind", ["releases_root", "regular_file", "outside"])
def test_sibling_lookup_requires_contained_release_directory(
    tmp_path: Path, reader: str, target_kind: str
) -> None:
    runtime, release = layout(tmp_path)
    if target_kind == "releases_root":
        target = release.parent
    elif target_kind == "regular_file":
        target = release.with_name("not-a-directory")
        target.write_bytes(b"not a release")
    else:
        target = tmp_path / "outside"
        target.mkdir()
    record_path(target).write_bytes(canonical(RECORD))
    (runtime / "current").unlink()
    (runtime / "current").symlink_to(target)
    with pytest.raises(RuntimeError, match="installed release link invalid"):
        observe(reader, runtime)
```

Run .venv/bin/python -m pytest tests/release/test_release_ceremony_production.py::test_production_runner_installs_and_verifies_exact_bytes_on_clean_target tests/unit/test_installed_release_record_location.py -q. Eighteen cases; expect location/overwrite/invalid-target failures before production edits (some pre-existing negative protections may already pass). Record exact failures, not an assumed count.

- [x] **Step 2: Implement the connected producer/reader repair.**

In scripts/collect_target_runtime.py add the suffix beside MAX_CONTROL_BYTES, and replace the existing current containment check and metadata path:

```python
INSTALLED_RELEASE_RECORD_SUFFIX = ".installed-release.json"

```

```python
    if current == releases or not current.is_relative_to(releases) or not current.is_dir():
        raise RuntimeError("installed release link invalid")
    manifest_path = current.with_name(current.name + INSTALLED_RELEASE_RECORD_SUFFIX)

```

In scripts/run_release_ceremony.py expand the existing collector import:

```python
from scripts.collect_target_runtime import (  # noqa: E402
    INSTALLED_RELEASE_RECORD_SUFFIX,
    PACKET_FACT_COMMAND,
)

```

Use the same strengthened current-directory check inside _current_release_dir, keeping the rest of that function intact. _read_installed_manifest keeps its release_dir argument and sets:

```python
    manifest_path = release_dir.with_name(release_dir.name + INSTALLED_RELEASE_RECORD_SUFFIX)

```

In _verify_evidence_pending_install retain _read_installed_manifest(release_dir) but use the complete tree:

```python
        installed_tree = _tree_manifest(release_dir)

```

Replace the installer's original in-candidate metadata write:

```python
        installed_record = runtime_release.with_name(
            runtime_release.name + INSTALLED_RELEASE_RECORD_SUFFIX
        )
        installed_record.write_bytes(canonical(installed_manifest))

```

Update only the shared fixture metadata path in tests/security/task5_evidence_support.py:

```python
        installed_record = release.with_name(release.name + ".installed-release.json")
        installed_record.write_bytes(evidence.canonical(manifest))

```

No fallback, dual-write, candidate-file exclusion or installed data migration. Existing _tree_manifest_excluding may remain behind _tree_manifest. Do not add a runtime-root global record: selection must stay per-release.

- [x] **Step 3: Verify GREEN, covering behavior and scoped statics.**

Rerun Step1 unchanged. After source-auditing selections for external effects, run:

```sh
.venv/bin/python -m pytest tests/release/test_release_ceremony_production.py tests/security/test_target_collectors.py tests/security/test_release_qualification.py tests/unit/test_installed_release_record_location.py -q
.venv/bin/python -m ruff check scripts/run_release_ceremony.py scripts/collect_target_runtime.py tests/release/test_release_ceremony_production.py tests/security/task5_evidence_support.py tests/unit/test_installed_release_record_location.py
.venv/bin/python -m ruff format --check scripts/run_release_ceremony.py scripts/collect_target_runtime.py tests/release/test_release_ceremony_production.py tests/security/task5_evidence_support.py tests/unit/test_installed_release_record_location.py
env MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/python -m mypy --no-incremental --cache-dir=/dev/null scripts/evidence.py scripts/run_release_ceremony.py scripts/collect_target_runtime.py

```

Recording executors, synthetic in-memory keys, temporary roots and patched packet processes only. Never invoke real script main/qualify or unmocked collectors. If a selected node can execute an external boundary, stop and report its exact node. Capture terminal outputs and inherited warnings. No live runtime handles may be abandoned.

- [x] **Step 4: Self-review, report, explicit runtime handback.**

Write .superpowers/sdd/release-manifest-task-1-report.md using apply_patch: changes, both RED sequences, GREEN/covering commands and results, statics/warnings, all terminal handles, five-file hashes, concerns and unchanged full-scope holds. No commits. Root owns the ledger and plan.

- [x] **Step 5: Independent review and root final gate.**

Root obtains spec-compliance/code-quality review, resolves Critical/Important findings, checks the exact five-file diff, reruns final covering tests/statics and verifies prior repair preservation before source/offline acceptance. Full Phase1 and running-service startup provenance remain unfinished.

## Root preflight self-review

Completion: all five steps complete source/offline, uncommitted. Evidence:
.superpowers/sdd/release-manifest-root-acceptance.md. Follow-up diagnosis:
.superpowers/sdd/release-typing-root-diagnosis.md. The direct mypy invocation
lacked workspace import paths; the corrected strict no-cache command above
passes all three source files without suppressions. Original raw diagnostics
are retained. Full Phase1, installed/home and release acceptance remain unfinished.

The first runtime-root design was amended before production changes to preserve per-release current selection. Both current resolvers must reject the releases root itself and non-directory targets before sibling lookup. This is ordinary internal repair, not a new trust or ownership policy. One task covers the actual producer, both readers, fixture and positive/negative source-connected tests. No commits or external actions are included.
