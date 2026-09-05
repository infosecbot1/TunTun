from __future__ import annotations

import json
from pathlib import Path

import pytest

import scripts.evidence as evidence
from scripts.collect_release_evidence import (
    REQUIRED_PREFIXES,
    REQUIRED_REACHY_ARTIFACT_ROLES,
    collect,
)
from scripts.verify_release_evidence import (
    check_license_policy,
    check_tool_versions,
    verify_security_evidence,
)
from tests.security.task5_evidence_support import (
    NOW,
    Candidate,
    ReleaseEvidenceRunner,
    make_commissioning_envelope,
    make_qualification_envelope,
    signer_specs,
)


def _collect_security_evidence(tmp_path: Path):
    candidate = Candidate()
    keys = signer_specs()
    runner = ReleaseEvidenceRunner(tmp_path, candidate, keys)
    qualification = make_qualification_envelope(
        candidate, runner.qualification, keys["qualification"].signer
    )
    commissioning = make_commissioning_envelope(
        runner.qualification,
        keys["target_commissioning"].signer,
        runner.qualification.sha256_envelope(qualification),
    )
    envelope = collect(candidate, qualification, commissioning, runner, keys["security"].signer)
    return candidate, keys, runner, qualification, envelope


def test_every_required_tool_consumes_qualified_bytes_without_rebuild(tmp_path) -> None:
    candidate, _keys, runner, _qualification, envelope = _collect_security_evidence(tmp_path)

    calls = tuple(" ".join(call) for call in runner.calls)
    assert all(any(call.startswith(prefix) for call in calls) for prefix in REQUIRED_PREFIXES)
    assert envelope.payload["history_scan"]["scope"] == "all_reachable_history"
    assert envelope.payload["reproducibility"] == {
        "build_count": 2,
        "identical": True,
        "manifest_sha256": envelope.payload["reproducibility"]["manifest_sha256"],
    }
    assert runner.build_calls == ()
    assert runner.evidence_pending_install_verified
    assert runner.private_scan_roots == (".", "dist", "var")
    assert set(envelope.payload["target_receipt_hashes"]) == {
        "target_commissioning",
        "target_runtime",
        "lan_scan",
        "outer_scan",
        "request_target_runtime",
        "request_lan_scan",
        "request_outer_scan",
    }
    assert tuple(runner.target_execution_requests) == ("target_runtime", "lan_scan", "outer_scan")
    assert not hasattr(runner, "target_receipts")
    artifacts = {item["role"] for item in envelope.payload["artifacts"]}
    assert artifacts >= REQUIRED_REACHY_ARTIFACT_ROLES
    assert "qualification_manifest" in artifacts


def test_security_evidence_verifier_requires_exact_semantic_bindings(tmp_path) -> None:
    candidate, _keys, runner, qualification, envelope = _collect_security_evidence(tmp_path)

    opened = verify_security_evidence(
        envelope,
        runner.target_receipt_schemas()["security"],
        runner.registry,
        expected_version=candidate.version,
        expected_commit=candidate.commit,
        expected_qualification_manifest_sha256=evidence.signed_envelope_sha256(qualification),
        now=NOW,
    )

    assert opened["candidate_version"] == candidate.version


@pytest.mark.parametrize(
    "mutation",
    (
        "empty_python_sbom",
        "missing_bracket",
        "duplicate_artifact_role",
        "missing_reachy_sidecar",
        "qualification_hash_mismatch",
        "wrong_commit",
    ),
)
def test_security_evidence_verifier_rejects_schema_valid_incomplete_payload(
    tmp_path, mutation: str
) -> None:
    candidate, keys, runner, qualification, envelope = _collect_security_evidence(tmp_path)
    payload = dict(envelope.payload)
    if mutation == "empty_python_sbom":
        payload["sboms"] = {**payload["sboms"], "python": []}
    elif mutation == "missing_bracket":
        payload["target_collection_brackets"] = payload["target_collection_brackets"][:-1]
    elif mutation == "duplicate_artifact_role":
        artifact = dict(payload["artifacts"][0])
        payload["artifacts"] = [artifact, *payload["artifacts"]]
    elif mutation == "missing_reachy_sidecar":
        payload["artifacts"] = [
            item for item in payload["artifacts"] if item["role"] != "reachy_package_sha256"
        ]
    elif mutation == "qualification_hash_mismatch":
        payload["qualification_manifest_sha256"] = "f" * 64
    elif mutation == "wrong_commit":
        payload["commit"] = "f" * 40
        payload["provenance"] = {**payload["provenance"], "source_commit": "f" * 40}
    bad = keys["security"].signer.sign(payload)

    with pytest.raises(
        ValueError,
        match=(
            "security evidence incomplete|security evidence binding|"
            "invalid evidence envelope or payload schema"
        ),
    ):
        verify_security_evidence(
            bad,
            runner.target_receipt_schemas()["security"],
            runner.registry,
            expected_version=candidate.version,
            expected_commit=candidate.commit,
            expected_qualification_manifest_sha256=evidence.signed_envelope_sha256(qualification),
            now=NOW,
        )


def test_verify_signed_payload_rejects_symlinked_envelope_input(tmp_path) -> None:
    from scripts.verify_release_evidence import verify_signed_payload

    candidate, _keys, runner, _qualification, envelope = _collect_security_evidence(tmp_path)
    envelope_path = tmp_path / "security-evidence.json"
    envelope_path.write_bytes(evidence.canonical(envelope.model_dump(mode="json")))
    link = tmp_path / "linked-security-evidence.json"
    link.symlink_to(envelope_path)

    with pytest.raises(ValueError, match="bounded regular file"):
        verify_signed_payload(
            envelope_path=link,
            schema_path=Path("security/schemas/security-evidence-v1.schema.json"),
            registry_path=tmp_path / "evidence-signers-v1.json",
            purpose="security",
            now=NOW,
            expected_version=candidate.version,
            expected_commit=candidate.commit,
        )


def test_ceremony_verify_cli_checks_signed_security_evidence_semantics(tmp_path) -> None:
    from scripts.verify_release_evidence import main as verify_release_evidence

    candidate, _keys, _runner, qualification, envelope = _collect_security_evidence(tmp_path)
    envelope_path = tmp_path / "security-evidence.json"
    envelope_path.write_bytes(evidence.canonical(envelope.model_dump(mode="json")))

    assert (
        verify_release_evidence(
            (
                str(envelope_path),
                "--schema",
                "security/schemas/security-evidence-v1.schema.json",
                "--signer-registry",
                str(tmp_path / "evidence-signers-v1.json"),
                "--signer-registry-schema",
                "security/schemas/evidence-signers-v1.schema.json",
                "--expected-purpose",
                "security",
                "--version",
                candidate.version,
                "--commit",
                candidate.commit,
                "--qualification-manifest-sha256",
                evidence.signed_envelope_sha256(qualification),
            )
        )
        == 0
    )


def test_tool_version_policy_declares_every_required_release_gate() -> None:
    policy = json.loads(Path("security/tool-versions-v1.json").read_text(encoding="utf-8"))
    declared_commands = {record["command"] for record in policy["tools"].values()}

    assert set(REQUIRED_PREFIXES) <= declared_commands


def test_tool_version_policy_rejects_missing_required_release_gate(tmp_path) -> None:
    policy = json.loads(Path("security/tool-versions-v1.json").read_text(encoding="utf-8"))
    policy["tools"].pop("semgrep")
    path = tmp_path / "tool-versions-v1.json"
    path.write_text(json.dumps(policy), encoding="utf-8")

    with pytest.raises(ValueError, match="release tool command missing: uv run semgrep"):
        check_tool_versions(path)


def test_license_policy_rejects_symlink_and_unexpected_fields(tmp_path) -> None:
    source = Path("security/license-policy-v1.yaml")
    link = tmp_path / "license-policy-v1.yaml"
    link.symlink_to(source.resolve())
    with pytest.raises(ValueError, match="bounded regular file"):
        check_license_policy(link)

    path = tmp_path / "license-policy-extra.yaml"
    path.write_text(source.read_text(encoding="utf-8") + "unexpected: true\n", encoding="utf-8")
    with pytest.raises(ValueError, match="license-policy"):
        check_license_policy(path)


@pytest.mark.parametrize(
    "role",
    ("reachy_package", "reachy_package_sha256", "reachy_package_manifest"),
)
def test_security_evidence_rejects_missing_reachy_package_sidecar(tmp_path, role) -> None:
    candidate = Candidate()
    keys = signer_specs()
    runner = ReleaseEvidenceRunner(tmp_path, candidate, keys)
    qualification = make_qualification_envelope(
        candidate, runner.qualification, keys["qualification"].signer
    )
    payload = dict(qualification.payload)
    payload["artifacts"] = tuple(item for item in payload["artifacts"] if item["role"] != role)
    qualification = keys["qualification"].signer.sign(payload)
    commissioning = make_commissioning_envelope(
        runner.qualification,
        keys["target_commissioning"].signer,
        runner.qualification.sha256_envelope(qualification),
    )

    with pytest.raises(RuntimeError, match="Reachy artifact roles incomplete"):
        collect(candidate, qualification, commissioning, runner, keys["security"].signer)


def test_partial_collection_failure_cleans_request_and_receipt_fragments(tmp_path) -> None:
    candidate = Candidate()
    keys = signer_specs()
    runner = ReleaseEvidenceRunner(tmp_path, candidate, keys)
    qualification = make_qualification_envelope(
        candidate, runner.qualification, keys["qualification"].signer
    )
    commissioning = make_commissioning_envelope(
        runner.qualification,
        keys["target_commissioning"].signer,
        runner.qualification.sha256_envelope(qualification),
    )

    def failing_scanner(_vantage: str):
        raise RuntimeError("scanner unavailable")

    runner.network_scanner = failing_scanner  # type: ignore[method-assign]
    with pytest.raises(RuntimeError, match="scanner unavailable"):
        collect(candidate, qualification, commissioning, runner, keys["security"].signer)
    assert runner.cleanup_calls == 1
