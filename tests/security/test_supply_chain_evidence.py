from __future__ import annotations

import json
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path

import pytest

import scripts.evidence as evidence
from scripts.collect_release_evidence import (
    REQUIRED_REACHY_ARTIFACT_ROLES,
    collect,
)
from scripts.release_command_specs import REQUIRED_RELEASE_COMMAND_SPECS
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
    make_target_receipts,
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

    calls = tuple(runner.calls)
    assert all(spec.argv in calls for spec in REQUIRED_RELEASE_COMMAND_SPECS)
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


def test_ceremony_verify_cli_requires_complete_subordinate_security_bundle(tmp_path) -> None:
    from scripts.verify_release_evidence import main as verify_release_evidence

    candidate, _keys, _runner, qualification, envelope = _collect_security_evidence(tmp_path)
    envelope_path = tmp_path / "security-evidence.json"
    envelope_path.write_bytes(evidence.canonical(envelope.model_dump(mode="json")))

    with pytest.raises(ValueError, match="complete subordinate release evidence bundle"):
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


def test_ceremony_verify_cli_accepts_complete_subordinate_security_bundle(tmp_path) -> None:
    from scripts.verify_release_evidence import main as verify_release_evidence

    receipts, qualification, security = _security_envelope_for_target_receipts(tmp_path)
    paths: dict[str, Path] = {}
    for name, envelope in {
        "security": security,
        "qualification": qualification,
        "target_commissioning": receipts.commissioning,
        "target_runtime": receipts.receipts["target_runtime"],
        "lan_scan": receipts.receipts["lan_scan"],
        "outer_scan": receipts.receipts["outer_scan"],
        "request_target_runtime": receipts.requests["target_runtime"],
        "request_lan_scan": receipts.requests["lan_scan"],
        "request_outer_scan": receipts.requests["outer_scan"],
    }.items():
        path = tmp_path / f"{name}.json"
        path.write_bytes(evidence.canonical(envelope.model_dump(mode="json")))
        paths[name] = path
    target_facts = tmp_path / "target-fact-hashes.json"
    target_facts.write_bytes(evidence.canonical(dict(receipts.candidate.fact_hashes)))

    assert (
        verify_release_evidence(
            (
                str(paths["security"]),
                "--schema",
                "security/schemas/security-evidence-v1.schema.json",
                "--signer-registry",
                str(tmp_path / "evidence-signers-v1.json"),
                "--signer-registry-schema",
                "security/schemas/evidence-signers-v1.schema.json",
                "--expected-purpose",
                "security",
                "--version",
                receipts.candidate.version,
                "--commit",
                receipts.candidate.commit,
                "--qualification-manifest-sha256",
                evidence.signed_envelope_sha256(qualification),
                "--qualification-envelope",
                str(paths["qualification"]),
                "--target-commissioning-envelope",
                str(paths["target_commissioning"]),
                "--target-runtime-envelope",
                str(paths["target_runtime"]),
                "--lan-scan-envelope",
                str(paths["lan_scan"]),
                "--outer-scan-envelope",
                str(paths["outer_scan"]),
                "--request-target-runtime-envelope",
                str(paths["request_target_runtime"]),
                "--request-lan-scan-envelope",
                str(paths["request_lan_scan"]),
                "--request-outer-scan-envelope",
                str(paths["request_outer_scan"]),
                "--target-fact-hashes",
                str(target_facts),
                "--expected-config-sha256",
                receipts.runner.config_sha256(),
                "--installed-artifact-sha256",
                receipts.candidate.installed_artifact_sha256,
                "--verification-monotonic-ns",
                str(receipts.verification_monotonic_ns),
            )
        )
        == 0
    )


def _security_envelope_for_target_receipts(tmp_path: Path):
    receipts = make_target_receipts(tmp_path)
    qualification = make_qualification_envelope(
        receipts.candidate, receipts.runner.qualification, receipts.keys["qualification"].signer
    )
    target_hashes = {
        "target_commissioning": evidence.signed_envelope_sha256(receipts.commissioning)
    }
    target_hashes.update(
        {
            role: evidence.signed_envelope_sha256(envelope)
            for role, envelope in receipts.receipts.items()
        }
    )
    target_hashes.update(
        {
            f"request_{role}": evidence.signed_envelope_sha256(envelope)
            for role, envelope in receipts.requests.items()
        }
    )
    payload = {
        "schema_version": "tuntun.security-evidence.v1",
        "candidate_version": receipts.candidate.version,
        "commit": receipts.candidate.commit,
        "source_date_epoch": receipts.candidate.source_date_epoch,
        "tool_versions": receipts.runner.tool_versions(),
        "scan_results": {
            "vulnerabilities": {"critical": 0, "high": 0, "suppressed": 0},
            "secrets": {"findings": 0, "scope": "all_reachable_history"},
            "private_data": {"roots": [".", "dist", "var"], "findings": 0},
        },
        "history_scan": {"scope": "all_reachable_history", "clean": True},
        "sboms": receipts.runner.sboms(),
        "licenses": receipts.runner.licenses(),
        "model_manifest_sha256": "c" * 64,
        "reproducibility": qualification.payload["reproducibility"],
        "qualification_manifest_sha256": evidence.signed_envelope_sha256(qualification),
        "target_receipt_hashes": target_hashes,
        "target_collection_brackets": [
            asdict(receipts.brackets[role]) for role in receipts.brackets
        ],
        "artifacts": (
            *receipts.runner.qualification.artifacts,
            receipts.runner.qualification_manifest_artifact(qualification),
        ),
        "provenance": receipts.runner.provenance(),
        "generated_at": receipts.verification_now.isoformat(),
    }
    return receipts, qualification, receipts.keys["security"].signer.sign(payload)


def test_standalone_verifier_reopens_every_subordinate_signed_envelope(tmp_path) -> None:
    from scripts.verify_release_evidence import (
        SignedReleaseEvidenceBundle,
        verify_security_evidence_bundle,
    )

    receipts, qualification, security = _security_envelope_for_target_receipts(tmp_path)
    bundle = SignedReleaseEvidenceBundle(
        qualification=qualification,
        target_commissioning=receipts.commissioning,
        collection_requests=receipts.requests,
        target_receipts=receipts.receipts,
    )

    opened = verify_security_evidence_bundle(
        security,
        receipts.schemas["security"],
        receipts.registry,
        subordinate=bundle,
        candidate=receipts.candidate,
        expected_config_sha256=receipts.runner.config_sha256(),
        expected_version=receipts.candidate.version,
        expected_commit=receipts.candidate.commit,
        now=receipts.verification_now,
        verification_monotonic_ns=receipts.verification_monotonic_ns,
    )

    assert opened["qualification_manifest_sha256"] == evidence.signed_envelope_sha256(qualification)

    forged_payload = dict(receipts.receipts["lan_scan"].payload)
    forged_payload["scan_artifact_sha256"] = sha256(b"forged-lan-scan").hexdigest()
    forged_lan = receipts.keys["network_scan"].signer.sign(forged_payload)
    forged = SignedReleaseEvidenceBundle(
        qualification=qualification,
        target_commissioning=receipts.commissioning,
        collection_requests=receipts.requests,
        target_receipts={**receipts.receipts, "lan_scan": forged_lan},
    )

    with pytest.raises(
        ValueError, match="security evidence binding|target receipt binding|collection bracket"
    ):
        verify_security_evidence_bundle(
            security,
            receipts.schemas["security"],
            receipts.registry,
            subordinate=forged,
            candidate=receipts.candidate,
            expected_config_sha256=receipts.runner.config_sha256(),
            expected_version=receipts.candidate.version,
            expected_commit=receipts.candidate.commit,
            now=receipts.verification_now,
            verification_monotonic_ns=receipts.verification_monotonic_ns,
        )


@pytest.mark.parametrize(
    "mutation",
    (
        "empty_artifacts",
        "missing_reachy_sidecar",
        "duplicate_path",
        "digest_mismatch",
        "size_mismatch",
    ),
)
def test_standalone_verifier_rejects_semantically_unqualified_subordinate_qualification(
    tmp_path, mutation
) -> None:
    from scripts.verify_release_evidence import (
        SignedReleaseEvidenceBundle,
        verify_security_evidence_bundle,
    )

    receipts, qualification, security = _security_envelope_for_target_receipts(tmp_path)
    artifacts = [dict(item) for item in qualification.payload["artifacts"]]
    if mutation == "empty_artifacts":
        artifacts = []
    elif mutation == "missing_reachy_sidecar":
        artifacts = [item for item in artifacts if item["role"] != "reachy_package_sha256"]
    elif mutation == "duplicate_path":
        artifacts[0]["path"] = artifacts[1]["path"]
    elif mutation == "digest_mismatch":
        artifacts[0]["sha256"] = "f" * 64
    elif mutation == "size_mismatch":
        artifacts[0]["size"] += 1
    forged_qualification = receipts.keys["qualification"].signer.sign(
        {**qualification.payload, "artifacts": artifacts}
    )
    forged_qualification_bytes = evidence.canonical(forged_qualification.model_dump(mode="json"))
    forged_qualification_sha = evidence.signed_envelope_sha256(forged_qualification)
    security_payload = dict(security.payload)
    security_payload["qualification_manifest_sha256"] = forged_qualification_sha
    security_payload["artifacts"] = tuple(
        {
            **item,
            "sha256": sha256(forged_qualification_bytes).hexdigest(),
            "size": len(forged_qualification_bytes),
        }
        if item["role"] == "qualification_manifest"
        else item
        for item in security.payload["artifacts"]
    )
    forged_security = receipts.keys["security"].signer.sign(security_payload)
    bundle = SignedReleaseEvidenceBundle(
        qualification=forged_qualification,
        target_commissioning=receipts.commissioning,
        collection_requests=receipts.requests,
        target_receipts=receipts.receipts,
    )

    with pytest.raises(ValueError, match="qualification artifact set|security evidence binding"):
        verify_security_evidence_bundle(
            forged_security,
            receipts.schemas["security"],
            receipts.registry,
            subordinate=bundle,
            candidate=receipts.candidate,
            expected_config_sha256=receipts.runner.config_sha256(),
            expected_version=receipts.candidate.version,
            expected_commit=receipts.candidate.commit,
            now=receipts.verification_now,
            verification_monotonic_ns=receipts.verification_monotonic_ns,
        )


def test_tool_version_policy_declares_every_required_release_gate() -> None:
    policy = json.loads(Path("security/tool-versions-v1.json").read_text(encoding="utf-8"))
    declared_commands = {record["command"] for record in policy["tools"].values()}

    assert {spec.command for spec in REQUIRED_RELEASE_COMMAND_SPECS} <= declared_commands


def test_tool_version_policy_rejects_missing_required_release_gate(tmp_path) -> None:
    policy = json.loads(Path("security/tool-versions-v1.json").read_text(encoding="utf-8"))
    policy["tools"].pop("semgrep")
    path = tmp_path / "tool-versions-v1.json"
    path.write_text(json.dumps(policy), encoding="utf-8")

    with pytest.raises(ValueError, match="release tool command missing: uv run semgrep scan"):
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
