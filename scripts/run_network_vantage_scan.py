from __future__ import annotations

from datetime import timedelta
from hashlib import sha256
from typing import Any, Literal

from scripts.evidence import (
    EvidenceSigningService,
    SignedEvidence,
    SignerRegistry,
    canonical,
    open_signed_evidence,
    signed_envelope_sha256,
)

MAX_OBSERVATION_DURATION = timedelta(minutes=15)


def scan_target(
    commissioning_envelope: SignedEvidence,
    commissioning_schema: dict[str, Any],
    request_envelope: SignedEvidence,
    request_schema: dict[str, Any],
    runtime_envelope: SignedEvidence,
    runtime_schema: dict[str, Any],
    registry: SignerRegistry,
    vantage: Literal["lan", "outer"],
    scanner: Any,
    signer: EvidenceSigningService,
) -> SignedEvidence:
    if signer.purpose != "network_scan":
        raise ValueError("network scan signer required")
    clock_attestation = scanner.read_clock_attestation()
    scanner.verify_clock_attestation(
        clock_attestation, source="signed_ntp_v1", max_uncertainty_us=2_000_000
    )
    corrected_now = scanner.now() - timedelta(microseconds=clock_attestation["offset_us"])
    request = open_signed_evidence(
        request_envelope, request_schema, registry, "collection_request", corrected_now
    )
    commissioning = open_signed_evidence(
        commissioning_envelope,
        commissioning_schema,
        registry,
        "target_commissioning",
        corrected_now,
    )
    scanner.require_identity_in(commissioning["scanner_identities"][vantage])
    expected_role = "lan_scan" if vantage == "lan" else "outer_scan"
    expected_ordinal = 1 if vantage == "lan" else 2
    if (
        request["role"] != expected_role
        or request["ordinal"] != expected_ordinal
        or request["max_rtt_ns"] != 30_000_000_000
    ):
        raise RuntimeError("collection request binding")
    request_commitment = sha256(canonical(request)).hexdigest()
    observed_from = scanner.now()
    runtime = open_signed_evidence(
        runtime_envelope, runtime_schema, registry, "target_runtime", corrected_now
    )
    target = commissioning["scan_targets"][vantage]
    scanner.require_target_evidence_peer(
        namespace=commissioning["target_evidence_namespace"],
        key_id=commissioning["target_evidence_key_id"],
        cert_fingerprint=commissioning["target_evidence_cert_fingerprint"],
        target=target,
    )
    command = ("nmap", "-sT", "-Pn", "-p-", "--reason", "-oX", "-", target)
    completed = scanner.run_checked(command)
    result = scanner.parse_nmap_xml(completed.stdout)
    artifact = scanner.write_minimized_scan_fact(vantage, result)
    observed_until = scanner.now()
    if (
        not observed_from < observed_until
        or observed_until - observed_from > MAX_OBSERVATION_DURATION
    ):
        raise RuntimeError("network scan observation window invalid")
    return signer.sign(
        {
            "schema_version": "tuntun.target-network-scan.v1",
            **{
                name: runtime[name]
                for name in (
                    "candidate_version",
                    "commit",
                    "installed_artifact_sha256",
                    "installed_manifest_sha256",
                    "installed_core_leaf_fingerprint",
                    "target_host_id",
                    "hardware_identity_sha256",
                    "target_evidence_namespace",
                    "target_evidence_key_id",
                    "target_evidence_cert_fingerprint",
                    "config_sha256",
                    "boot_id",
                )
            },
            "collection_run_id": request["run_id"],
            "collection_request_id": request["request_id"],
            "collection_nonce_b64": request["nonce_b64"],
            "request_bracket_commitment": request_commitment,
            "collection_request_sha256": signed_envelope_sha256(request_envelope),
            "runtime_receipt_sha256": signed_envelope_sha256(runtime_envelope),
            "vantage": vantage,
            "scanner_identity": scanner.identity(),
            "scan_target": target,
            "observed_from": observed_from.isoformat(),
            "observed_until": observed_until.isoformat(),
            "scanner_version": scanner.version(),
            "clock_attestation": clock_attestation,
            "scan_artifact_sha256": artifact.sha256,
            "scan_artifact_size": artifact.size,
            "unexpected_open_ports": tuple(result.unexpected_open_ports),
        }
    )
