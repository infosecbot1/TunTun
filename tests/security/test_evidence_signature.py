from __future__ import annotations

import base64
from datetime import timedelta
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from tuntun_core.adapters.keychain.provider import InMemorySecretProvider

import scripts.evidence as evidence
from tests.security.task5_evidence_support import (
    DIGEST_A,
    NOW,
    TOOL_VERSIONS,
    FixedClock,
    SignedKeys,
    build_registry,
    make_signer,
    schema,
)


def test_signed_evidence_outer_bytes_are_bounded_duplicate_free_and_canonical(tmp_path) -> None:
    signed = make_signer("security-v1", "security")
    registry = build_registry(tmp_path, {"security": signed})
    payload = {
        "schema_version": "tuntun.security-evidence.v1",
        "candidate_version": "0.1.0-beta.1",
        "commit": "a" * 40,
        "source_date_epoch": 1_777_777_777,
        "tool_versions": TOOL_VERSIONS,
        "scan_results": {
            "vulnerabilities": {"critical": 0, "high": 0, "suppressed": 0},
            "secrets": {"findings": 0, "scope": "all_reachable_history"},
            "private_data": {"roots": [".", "dist", "var"], "findings": 0},
        },
        "history_scan": {"scope": "all_reachable_history", "clean": True},
        "sboms": {"python": [{"name": "pkg", "version": "1", "sha256": DIGEST_A}], "npm": []},
        "licenses": {"allowed": ["Apache-2.0"], "review": [], "denied": []},
        "model_manifest_sha256": DIGEST_A,
        "reproducibility": {"build_count": 2, "identical": True, "manifest_sha256": DIGEST_A},
        "qualification_manifest_sha256": DIGEST_A,
        "target_receipt_hashes": {
            "target_commissioning": DIGEST_A,
            "target_runtime": DIGEST_A,
            "lan_scan": DIGEST_A,
            "outer_scan": DIGEST_A,
            "request_target_runtime": DIGEST_A,
            "request_lan_scan": DIGEST_A,
            "request_outer_scan": DIGEST_A,
        },
        "target_collection_brackets": [],
        "artifacts": [
            {
                "role": "reachy_package",
                "path": "dist/reachy.tgz",
                "sha256": DIGEST_A,
                "size": 1,
                "platform": "darwin-arm64",
                "toolchain": "uv",
            },
            {
                "role": "reachy_package_sha256",
                "path": "dist/reachy.tgz.sha256",
                "sha256": DIGEST_A,
                "size": 1,
                "platform": "darwin-arm64",
                "toolchain": "uv",
            },
            {
                "role": "reachy_package_manifest",
                "path": "dist/reachy.manifest.json",
                "sha256": DIGEST_A,
                "size": 1,
                "platform": "darwin-arm64",
                "toolchain": "uv",
            },
        ],
        "provenance": {
            "builder": "synthetic",
            "build_type": "tuntun.phase1.release-evidence.v1",
            "source_commit": "a" * 40,
            "source_date_epoch": 1_777_777_777,
        },
        "generated_at": NOW.isoformat(),
    }
    envelope = signed.signer.sign(payload)
    canonical = evidence.canonical(envelope.model_dump(mode="json"))

    assert evidence.parse_signed_evidence(canonical) == envelope
    assert (
        evidence.open_signed_evidence(
            envelope, schema("security-evidence-v1.schema.json"), registry, "security", NOW
        )["history_scan"]["scope"]
        == "all_reachable_history"
    )

    duplicate = canonical.replace(b'"payload":', b'"payload":{},"payload":', 1)
    for raw in (
        duplicate,
        b" " + canonical,
        b"[" + b",".join((b"0",) * 16_385) + b"]",
        b" " * (evidence.MAX_SIGNED_EVIDENCE_BYTES + 1),
    ):
        with pytest.raises((TypeError, ValueError)):
            evidence.parse_signed_evidence(raw)


def test_local_signing_is_bounded_and_opened_payload_is_recursively_immutable(tmp_path) -> None:
    signed = make_signer("security-v1", "security")
    registry = build_registry(tmp_path, {"security": signed})
    nested = {"value": 0}
    for _ in range(33):
        nested = {"value": nested}
    with pytest.raises(ValueError):
        signed.signer.sign(nested)

    envelope = signed.signer.sign(
        {
            "schema_version": "tuntun.security-evidence.v1",
            "candidate_version": "0.1.0-beta.1",
            "commit": "a" * 40,
            "source_date_epoch": 1,
            "tool_versions": TOOL_VERSIONS,
            "scan_results": {
                "vulnerabilities": {"critical": 0, "high": 0, "suppressed": 0},
                "secrets": {"findings": 0, "scope": "all_reachable_history"},
                "private_data": {"roots": [".", "dist", "var"], "findings": 0},
            },
            "history_scan": {"scope": "all_reachable_history", "clean": True},
            "sboms": {"python": [{"name": "pkg", "version": "1", "sha256": DIGEST_A}], "npm": []},
            "licenses": {"allowed": ["Apache-2.0"], "review": [], "denied": []},
            "model_manifest_sha256": DIGEST_A,
            "reproducibility": {"build_count": 2, "identical": True, "manifest_sha256": DIGEST_A},
            "qualification_manifest_sha256": DIGEST_A,
            "target_receipt_hashes": {
                key: DIGEST_A
                for key in (
                    "target_commissioning",
                    "target_runtime",
                    "lan_scan",
                    "outer_scan",
                    "request_target_runtime",
                    "request_lan_scan",
                    "request_outer_scan",
                )
            },
            "target_collection_brackets": [],
            "artifacts": [],
            "provenance": {
                "builder": "synthetic",
                "build_type": "tuntun.phase1.release-evidence.v1",
                "source_commit": "a" * 40,
                "source_date_epoch": 1,
            },
            "generated_at": NOW.isoformat(),
        }
    )
    opened = evidence.open_signed_evidence(
        envelope, schema("security-evidence-v1.schema.json"), registry, "security", NOW
    )
    with pytest.raises(TypeError):
        opened["new_field"] = "late mutation"
    with pytest.raises((AttributeError, TypeError)):
        opened["target_collection_brackets"].append("late mutation")


@pytest.mark.parametrize(
    "mutation",
    ("duplicate_key", "noncanonical", "overdeep", "flat_overflow", "oversize"),
)
def test_signer_registry_is_bounded_duplicate_safe_and_canonical(tmp_path, mutation) -> None:
    signed = make_signer("security-v1", "security")
    with pytest.raises((PermissionError, TypeError, ValueError)):
        build_registry(tmp_path, {"security": signed}, mutation=mutation)


def test_signer_registry_rejects_placeholder_public_key_material(tmp_path) -> None:
    registry_path = tmp_path / "evidence-signers-v1.json"
    registry_path.write_bytes(
        evidence.canonical(
            {
                "schema_version": "tuntun.evidence-signers.v1",
                "signers": [
                    {
                        "key_id": "security-v1",
                        "algorithm": "Ed25519",
                        "public_key_b64": base64.b64encode(b"\x01" * 32).decode("ascii"),
                        "key_role": "automation",
                        "purposes": ["security"],
                        "not_before": (NOW - timedelta(days=1)).isoformat(),
                        "not_after": (NOW + timedelta(days=30)).isoformat(),
                        "revoked_at": None,
                    }
                ],
            }
        )
    )

    with pytest.raises(ValueError, match="placeholder evidence public key"):
        evidence.SignerRegistry.load(
            Path("security/schemas/evidence-signers-v1.schema.json"), registry_path
        )


def test_keychain_signer_provisioning_writes_bound_non_placeholder_registry(tmp_path) -> None:
    provider = InMemorySecretProvider()
    specs = (
        evidence.ReleaseEvidenceKeySpec(
            key_id="security-v1",
            purpose="security",
            key_role="automation",
            service="tuntun.release.security",
            account="ed25519-v1",
        ),
        evidence.ReleaseEvidenceKeySpec(
            key_id="target-commissioning-owner-v1",
            purpose="target_commissioning",
            key_role="owner",
            service="tuntun.release.target-commissioning",
            account="ed25519-v1",
        ),
    )
    registry_path = tmp_path / "evidence-signers-v1.json"

    evidence.provision_keychain_signer_registry(
        provider,
        specs,
        registry_path=registry_path,
        now=NOW,
        not_after=NOW + timedelta(days=30),
    )

    registry = evidence.SignerRegistry.load(
        Path("security/schemas/evidence-signers-v1.schema.json"), registry_path
    )
    assert set(registry.records) == {"security-v1", "target-commissioning-owner-v1"}
    assert all(len(set(record.public_key_bytes)) > 1 for record in registry.records.values())
    evidence.verify_keychain_signer_registry_binding(provider, registry, specs)

    provider.set("tuntun.release.security", "ed25519-v1", b"\x10" * 32)
    with pytest.raises(RuntimeError, match="release evidence signer registry binding mismatch"):
        evidence.verify_keychain_signer_registry_binding(provider, registry, specs)


def test_payload_and_every_protected_header_field_are_signed(tmp_path) -> None:
    signed = make_signer("security-v1", "security")
    registry = build_registry(tmp_path, {"security": signed})
    envelope = signed.signer.sign(
        {
            "schema_version": "tuntun.security-evidence.v1",
            "candidate_version": "0.1.0-beta.1",
            "commit": "a" * 40,
            "source_date_epoch": 1,
            "tool_versions": TOOL_VERSIONS,
            "scan_results": {
                "vulnerabilities": {"critical": 0, "high": 0, "suppressed": 0},
                "secrets": {"findings": 0, "scope": "all_reachable_history"},
                "private_data": {"roots": [".", "dist", "var"], "findings": 0},
            },
            "history_scan": {"scope": "all_reachable_history", "clean": True},
            "sboms": {"python": [], "npm": []},
            "licenses": {"allowed": ["Apache-2.0"], "review": [], "denied": []},
            "model_manifest_sha256": DIGEST_A,
            "reproducibility": {"build_count": 2, "identical": True, "manifest_sha256": DIGEST_A},
            "qualification_manifest_sha256": DIGEST_A,
            "target_receipt_hashes": {
                key: DIGEST_A
                for key in (
                    "target_commissioning",
                    "target_runtime",
                    "lan_scan",
                    "outer_scan",
                    "request_target_runtime",
                    "request_lan_scan",
                    "request_outer_scan",
                )
            },
            "target_collection_brackets": [],
            "artifacts": [],
            "provenance": {
                "builder": "synthetic",
                "build_type": "tuntun.phase1.release-evidence.v1",
                "source_commit": "a" * 40,
                "source_date_epoch": 1,
            },
            "generated_at": NOW.isoformat(),
        }
    )
    for change in (
        {"payload": {**envelope.payload, "commit": "b" * 40}},
        {"protected": envelope.protected.model_copy(update={"key_id": "other-security-v1"})},
        {"protected": envelope.protected.model_copy(update={"purpose": "acceptance"})},
        {
            "protected": envelope.protected.model_copy(
                update={"signed_at": NOW + timedelta(seconds=1)}
            )
        },
        {"protected": envelope.protected.model_copy(update={"algorithm": "Ed25519ph"})},
    ):
        with pytest.raises(ValueError):
            evidence.open_signed_evidence(
                envelope.model_copy(update=change),
                schema("security-evidence-v1.schema.json"),
                registry,
                "security",
                NOW,
            )


@pytest.mark.parametrize(
    "registry_kind",
    (
        "wrong_purpose",
        "wrong_key_role",
        "wrong_algorithm",
        "expired",
        "revoked",
        "duplicate_public_key_alias",
    ),
)
def test_registry_policy_rejects_purpose_role_algorithm_lifecycle_and_key_aliases(
    tmp_path, registry_kind
) -> None:
    signed = make_signer("qualification-v1", "qualification")
    envelope = signed.signer.sign(
        {
            "schema_version": "tuntun.qualification-artifact-manifest.v1",
            "candidate_version": "0.1.0-beta.1",
            "commit": "a" * 40,
            "source_date_epoch": 1,
            "reproducibility": {"build_count": 2, "identical": True, "manifest_sha256": DIGEST_A},
            "artifacts": [],
        }
    )
    with pytest.raises(ValueError):
        registry = build_registry(tmp_path, {"qualification": signed}, mutation=registry_kind)
        evidence.open_signed_evidence(
            envelope,
            schema("qualification-artifact-manifest-v1.schema.json"),
            registry,
            "qualification",
            NOW,
        )


@pytest.mark.parametrize(
    "mutation",
    (
        "short_key_id",
        "long_key_id",
        "bad_key_id",
        "short_signature",
        "noncanonical_signature",
        "too_many_payload_keys",
        "payload_not_json",
    ),
)
def test_evidence_outer_envelope_is_closed_bounded_and_revalidated(tmp_path, mutation) -> None:
    signed = make_signer("security-v1", "security")
    registry = build_registry(tmp_path, {"security": signed})
    envelope = signed.signer.sign(
        {
            "schema_version": "tuntun.security-evidence.v1",
            "candidate_version": "0.1.0-beta.1",
            "commit": "a" * 40,
            "source_date_epoch": 1,
            "tool_versions": TOOL_VERSIONS,
            "scan_results": {
                "vulnerabilities": {"critical": 0, "high": 0, "suppressed": 0},
                "secrets": {"findings": 0, "scope": "all_reachable_history"},
                "private_data": {"roots": [".", "dist", "var"], "findings": 0},
            },
            "history_scan": {"scope": "all_reachable_history", "clean": True},
            "sboms": {"python": [], "npm": []},
            "licenses": {"allowed": ["Apache-2.0"], "review": [], "denied": []},
            "model_manifest_sha256": DIGEST_A,
            "reproducibility": {"build_count": 2, "identical": True, "manifest_sha256": DIGEST_A},
            "qualification_manifest_sha256": DIGEST_A,
            "target_receipt_hashes": {
                key: DIGEST_A
                for key in (
                    "target_commissioning",
                    "target_runtime",
                    "lan_scan",
                    "outer_scan",
                    "request_target_runtime",
                    "request_lan_scan",
                    "request_outer_scan",
                )
            },
            "target_collection_brackets": [],
            "artifacts": [],
            "provenance": {
                "builder": "synthetic",
                "build_type": "tuntun.phase1.release-evidence.v1",
                "source_commit": "a" * 40,
                "source_date_epoch": 1,
            },
            "generated_at": NOW.isoformat(),
        }
    )
    malformed = envelope
    if mutation == "short_key_id":
        malformed = envelope.model_copy(
            update={"protected": envelope.protected.model_copy(update={"key_id": "short"})}
        )
    elif mutation == "long_key_id":
        malformed = envelope.model_copy(
            update={"protected": envelope.protected.model_copy(update={"key_id": "x" * 129})}
        )
    elif mutation == "bad_key_id":
        malformed = envelope.model_copy(
            update={"protected": envelope.protected.model_copy(update={"key_id": "bad key"})}
        )
    elif mutation == "short_signature":
        malformed = envelope.model_copy(
            update={"signature_b64": base64.b64encode(b"x" * 63).decode("ascii")}
        )
    elif mutation == "noncanonical_signature":
        malformed = envelope.model_copy(
            update={"signature_b64": envelope.signature_b64[:-2] + "AA"}
        )
    elif mutation == "too_many_payload_keys":
        malformed = envelope.model_copy(update={"payload": {f"k{i}": i for i in range(4097)}})
    elif mutation == "payload_not_json":
        malformed = envelope.model_copy(update={"payload": {"bad": object()}})
    with pytest.raises((TypeError, ValueError)):
        evidence.open_signed_evidence(
            malformed, schema("security-evidence-v1.schema.json"), registry, "security", NOW
        )


def test_payload_schema_validation_precedes_semantic_payload_use(tmp_path, monkeypatch) -> None:
    signed = make_signer("security-v1", "security")
    registry = build_registry(tmp_path, {"security": signed})
    malformed = signed.signer.sign({"schema_version": "tuntun.security-evidence.v1"})

    def forbidden_signature_payload_access(_envelope):
        raise AssertionError("payload reached signature/semantic use before schema validation")

    monkeypatch.setattr(evidence, "signed_body", forbidden_signature_payload_access)
    with pytest.raises(ValueError):
        evidence.open_signed_evidence(
            malformed, schema("security-evidence-v1.schema.json"), registry, "security", NOW
        )


def test_keychain_evidence_signer_reads_purpose_bound_seed_without_retaining_private_key(
    tmp_path,
) -> None:
    seed = b"\x11" * 32
    provider = InMemorySecretProvider()
    provider.set("tuntun.release.security", "ed25519-v1", seed)
    signer = evidence.KeychainEvidenceSigner(
        key_id="security-v1",
        purpose="security",
        provider=provider,
        service="tuntun.release.security",
        account="ed25519-v1",
        clock=FixedClock(NOW),
    )
    private_key = Ed25519PrivateKey.from_private_bytes(seed)
    registry = build_registry(
        tmp_path,
        {"security": SignedKeys(private_key, signer)},
    )
    payload = {
        "schema_version": "tuntun.security-evidence.v1",
        "candidate_version": "0.1.0-beta.1",
        "commit": "a" * 40,
        "source_date_epoch": 1,
        "tool_versions": TOOL_VERSIONS,
        "scan_results": {
            "vulnerabilities": {"critical": 0, "high": 0, "suppressed": 0},
            "secrets": {"findings": 0, "scope": "all_reachable_history"},
            "private_data": {"roots": [".", "dist", "var"], "findings": 0},
        },
        "history_scan": {"scope": "all_reachable_history", "clean": True},
        "sboms": {
            "python": [{"name": "pkg", "version": "1", "sha256": DIGEST_A}],
            "npm": [{"name": "pkg", "version": "1", "sha256": DIGEST_A}],
        },
        "licenses": {"allowed": ["Apache-2.0"], "review": [], "denied": []},
        "model_manifest_sha256": DIGEST_A,
        "reproducibility": {"build_count": 2, "identical": True, "manifest_sha256": DIGEST_A},
        "qualification_manifest_sha256": DIGEST_A,
        "target_receipt_hashes": {
            key: DIGEST_A
            for key in (
                "target_commissioning",
                "target_runtime",
                "lan_scan",
                "outer_scan",
                "request_target_runtime",
                "request_lan_scan",
                "request_outer_scan",
            )
        },
        "target_collection_brackets": [],
        "artifacts": [],
        "provenance": {
            "builder": "synthetic",
            "build_type": "tuntun.phase1.release-evidence.v1",
            "source_commit": "a" * 40,
            "source_date_epoch": 1,
        },
        "generated_at": NOW.isoformat(),
    }

    envelope = signer.sign(payload)

    assert not hasattr(signer, "private_key")
    assert (
        evidence.open_signed_evidence(
            envelope, schema("security-evidence-v1.schema.json"), registry, "security", NOW
        )["commit"]
        == "a" * 40
    )


def test_keychain_evidence_signer_rejects_bad_service_and_seed_length() -> None:
    provider = InMemorySecretProvider()
    provider.set("tuntun.release.security", "ed25519-v1", b"\x11" * 31)

    with pytest.raises(ValueError, match="release evidence signer service"):
        evidence.KeychainEvidenceSigner(
            key_id="security-v1",
            purpose="security",
            provider=provider,
            service="bad/service",
            account="ed25519-v1",
            clock=FixedClock(NOW),
        )
    signer = evidence.KeychainEvidenceSigner(
        key_id="security-v1",
        purpose="security",
        provider=provider,
        service="tuntun.release.security",
        account="ed25519-v1",
        clock=FixedClock(NOW),
    )
    with pytest.raises(RuntimeError, match="invalid release evidence signing key"):
        signer.sign({"schema_version": "tuntun.security-evidence.v1"})
