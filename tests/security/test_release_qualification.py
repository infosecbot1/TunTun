from __future__ import annotations

import inspect

import pytest

from scripts.commission_release_target import commission_target
from scripts.qualify_release_artifacts import prepare_evidence_target, qualify
from tests.security.task5_evidence_support import (
    Candidate,
    QualificationRunner,
    ReleaseEvidenceRunner,
    make_commissioning_envelope,
    make_qualification_envelope,
    signer_specs,
)


def test_clean_target_is_qualified_commissioned_and_installed_before_evidence(tmp_path) -> None:
    candidate = Candidate()
    keys = signer_specs()
    runner = QualificationRunner(tmp_path, candidate)

    prepared = prepare_evidence_target(
        candidate,
        runner,
        keys["qualification"].signer,
        keys["target_commissioning"].signer,
        runner.scanner_identities,
        runner.scan_targets,
        runner.valid_until,
    )

    assert runner.calls == [
        "assert_clean_frozen_commit",
        "build_qualification_a",
        "build_qualification_b",
        "assert_clean_uncommissioned_target",
        "commission_target",
        "provision_target_evidence_identity",
        "install_evidence_pending_exact_bytes",
        "verify_evidence_pending_install",
    ]
    assert prepared.qualification.payload["reproducibility"]["build_count"] == 2
    assert prepared.commissioning.payload[
        "qualification_manifest_sha256"
    ] == runner.sha256_envelope(prepared.qualification)
    assert (
        prepared.commissioning.payload["target_evidence_namespace"]
        == "tuntun.release.qualification-target.v1"
    )
    assert runner.current_core_leaf_fingerprint_calls == 0


def test_commissioning_starts_from_truly_blank_runtime_target(tmp_path) -> None:
    candidate = Candidate()
    runner = QualificationRunner(tmp_path, candidate)
    keys = signer_specs()

    receipt = commission_target(
        runner,
        keys["target_commissioning"].signer,
        runner.scanner_identities,
        runner.scan_targets,
        runner.valid_until,
        "a" * 64,
    )

    assert receipt.payload["target_evidence_key_id"]
    assert receipt.payload["target_evidence_cert_fingerprint"]
    assert "installed_core_leaf_fingerprint" not in receipt.payload
    assert runner.current_core_leaf_fingerprint_calls == 0


@pytest.mark.parametrize("omission", ("commissioning", "evidence_pending_install"))
def test_evidence_cannot_start_without_preparation_step(tmp_path, omission) -> None:
    from scripts.collect_release_evidence import collect

    candidate = Candidate()
    keys = signer_specs()
    runner = ReleaseEvidenceRunner(tmp_path, candidate, keys)
    qualification = make_qualification_envelope(
        candidate, runner.qualification, keys["qualification"].signer
    )
    if omission == "commissioning":
        commissioning = make_commissioning_envelope(
            runner.qualification,
            keys["target_commissioning"].signer,
            "f" * 64,
        )
    else:
        commissioning = make_commissioning_envelope(
            runner.qualification,
            keys["target_commissioning"].signer,
            runner.qualification.sha256_envelope(qualification),
        )
        runner.require_evidence_pending_install = lambda *_args, **_kwargs: (_ for _ in ()).throw(
            RuntimeError("qualification ceremony incomplete")
        )
    with pytest.raises(RuntimeError, match="qualification ceremony incomplete"):
        collect(candidate, qualification, commissioning, runner, keys["security"].signer)


@pytest.mark.parametrize("mutation", ("wrong_installed_bytes", "later_rebuild"))
def test_wrong_or_rebuilt_bytes_never_replace_qualification(tmp_path, mutation) -> None:
    candidate = Candidate()
    keys = signer_specs()
    runner = QualificationRunner(tmp_path, candidate)
    runner.mutate_after_qualification(mutation)
    with pytest.raises(
        RuntimeError, match="qualification reproducibility mismatch|qualified artifact mismatch"
    ):
        qualify(candidate, runner, keys["qualification"].signer)


def test_commission_target_interface_matches_implementation() -> None:
    assert tuple(inspect.signature(commission_target).parameters) == (
        "runner",
        "owner_signer",
        "scanner_identities",
        "scan_targets",
        "valid_until",
        "qualification_manifest_sha256",
    )
    assert tuple(inspect.signature(qualify).parameters) == (
        "candidate",
        "runner",
        "signer",
    )
