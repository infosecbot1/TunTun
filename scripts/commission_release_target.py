from __future__ import annotations

import re
from collections.abc import Mapping
from hashlib import sha256
from typing import Any

from scripts.evidence import EvidenceSigningService, SignedEvidence

HARDWARE_ID_COMMAND = ("ioreg", "-rd1", "-c", "IOPlatformExpertDevice")
TARGET_EVIDENCE_NAMESPACE = "tuntun.release.qualification-target.v1"


def _single_platform_uuid(raw: str) -> str:
    matches: list[str] = re.findall(r'"IOPlatformUUID"\s*=\s*"([0-9A-Fa-f-]{36})"', raw)
    if len(matches) != 1:
        raise RuntimeError("single target platform UUID required")
    return matches[0].lower()


def commission_target(
    runner: Any,
    owner_signer: EvidenceSigningService,
    scanner_identities: Mapping[str, tuple[str, ...]],
    scan_targets: Mapping[str, str],
    valid_until: Any,
    qualification_manifest_sha256: str,
) -> SignedEvidence:
    if owner_signer.purpose != "target_commissioning":
        raise ValueError("target commissioning owner signer required")
    if re.fullmatch(r"[0-9a-f]{64}", qualification_manifest_sha256) is None:
        raise ValueError("qualification manifest hash required")
    if set(scanner_identities) != {"lan", "outer"} or set(scan_targets) != {"lan", "outer"}:
        raise ValueError("both LAN and outer scanner identities/targets required")
    runner.require_clean_uncommissioned_target()
    observed = runner.run_checked(HARDWARE_ID_COMMAND)
    parser = getattr(runner, "parse_single_platform_uuid", _single_platform_uuid)
    hardware_uuid = str(parser(observed.stdout)).lower()
    hardware_sha256 = sha256(hardware_uuid.encode("ascii")).hexdigest()
    evidence_identity = runner.provision_target_evidence_identity(
        namespace=TARGET_EVIDENCE_NAMESPACE,
        hardware_identity_sha256=hardware_sha256,
        qualification_manifest_sha256=qualification_manifest_sha256,
    )
    target_host_id = sha256(
        (
            TARGET_EVIDENCE_NAMESPACE
            + ":"
            + hardware_sha256
            + ":"
            + evidence_identity.key_id
            + ":"
            + evidence_identity.cert_fingerprint
            + ":"
            + qualification_manifest_sha256
        ).encode("utf-8")
    ).hexdigest()
    payload = {
        "schema_version": "tuntun.target-commissioning.v1",
        "target_host_id": target_host_id,
        "hardware_identity_sha256": hardware_sha256,
        "target_evidence_namespace": TARGET_EVIDENCE_NAMESPACE,
        "target_evidence_key_id": evidence_identity.key_id,
        "target_evidence_cert_fingerprint": evidence_identity.cert_fingerprint,
        "qualification_manifest_sha256": qualification_manifest_sha256,
        "scanner_identities": {
            "lan": tuple(scanner_identities["lan"]),
            "outer": tuple(scanner_identities["outer"]),
        },
        "scan_targets": {"lan": scan_targets["lan"], "outer": scan_targets["outer"]},
        "valid_from": runner.now().isoformat(),
        "valid_until": valid_until.isoformat(),
    }
    runner.require_local_owner_passkey_review(payload)
    return owner_signer.sign(payload)
