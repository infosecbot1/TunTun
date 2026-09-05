from __future__ import annotations

import pytest

from scripts.qualify_release_artifacts import open_qualified_artifacts, qualify
from tests.security.task5_evidence_support import (
    Candidate,
    QualificationRunner,
    build_registry,
    schema,
    signer_specs,
)


def test_qualification_manifest_binds_exact_files_toolchain_and_two_identical_builds(
    tmp_path,
) -> None:
    candidate = Candidate()
    keys = signer_specs()
    runner = QualificationRunner(tmp_path, candidate)
    envelope = qualify(candidate, runner, keys["qualification"].signer)
    registry = build_registry(tmp_path / "registry", {"qualification": keys["qualification"]})

    opened = open_qualified_artifacts(
        envelope,
        schema("qualification-artifact-manifest-v1.schema.json"),
        registry,
        keys["qualification"].signer.clock.now(),
        tmp_path,
    )

    assert opened.payload["candidate_version"] == candidate.version
    assert opened.payload["commit"] == candidate.commit
    assert opened.payload["source_date_epoch"] == candidate.source_date_epoch
    assert opened.payload["reproducibility"]["build_count"] == 2
    assert opened.payload["reproducibility"]["identical"] is True
    assert {item["role"] for item in opened.artifacts} == {
        "source_archive",
        "python_wheels",
        "admin_assets",
        "reachy_package",
        "reachy_package_sha256",
        "reachy_package_manifest",
        "python_sbom",
        "npm_sbom",
        "license_inventory",
        "model_manifest",
        "provenance",
    }
    assert all(not item["path"].startswith("/") for item in opened.artifacts)


def test_qualification_rejects_non_reproducible_second_build(tmp_path) -> None:
    candidate = Candidate()
    keys = signer_specs()
    runner = QualificationRunner(tmp_path, candidate)
    runner.rebuild_after_qualification = True

    with pytest.raises(RuntimeError, match="qualification reproducibility mismatch"):
        qualify(candidate, runner, keys["qualification"].signer)


def test_qualified_artifact_reopen_fails_closed_on_hash_or_path_substitution(tmp_path) -> None:
    candidate = Candidate()
    keys = signer_specs()
    runner = QualificationRunner(tmp_path, candidate)
    envelope = qualify(candidate, runner, keys["qualification"].signer)
    registry = build_registry(tmp_path / "registry", {"qualification": keys["qualification"]})
    first = runner.artifacts[0]
    (tmp_path / first["path"]).write_bytes(b"substituted")

    with pytest.raises(RuntimeError, match="qualified artifact mismatch"):
        open_qualified_artifacts(
            envelope,
            schema("qualification-artifact-manifest-v1.schema.json"),
            registry,
            keys["qualification"].signer.clock.now(),
            tmp_path,
        )
