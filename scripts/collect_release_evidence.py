from __future__ import annotations

import base64
import re
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from hashlib import sha256
from types import SimpleNamespace
from typing import Any
from uuid import UUID

from scripts.collect_target_runtime import collect_target_runtime
from scripts.evidence import (
    EvidenceSigningService,
    SignedEvidence,
    SignerRegistry,
    canonical,
    open_signed_evidence,
    signed_envelope_sha256,
)
from scripts.qualify_release_artifacts import open_qualified_artifacts
from scripts.release_command_specs import REQUIRED_RELEASE_COMMAND_SPECS
from scripts.run_network_vantage_scan import scan_target

REQUIRED_RUNTIME_FACTS = frozenset({"process_tree", "dns", "listeners", "sockets", "packet_egress"})
REQUIRED_REACHY_ARTIFACT_ROLES = frozenset(
    {"reachy_package", "reachy_package_sha256", "reachy_package_manifest"}
)
COLLECTION_ROLES = ("target_runtime", "lan_scan", "outer_scan")
MAX_RTT_NS = 30_000_000_000
MAX_OBSERVATION_NS = 15 * 60 * 1_000_000_000
MAX_TARGET_EVIDENCE_AGE_NS = 30 * 60 * 1_000_000_000
MAX_CLOCK_UNCERTAINTY_US = 2_000_000


@dataclass(frozen=True, slots=True)
class CollectionBracket:
    role: str
    ordinal: int
    run_id: str
    request_id: str
    nonce_b64: str
    request_bracket_commitment: str
    request_envelope_sha256: str
    sent_monotonic_ns: int
    received_monotonic_ns: int
    max_rtt_ns: int
    sent_at: str
    received_at: str
    receipt_sha256: str


@dataclass(frozen=True, slots=True)
class VerifiedTargetReceipts:
    runtime: Any
    lan_scan: Any
    outer_scan: Any
    envelope_hashes: dict[str, str]
    brackets: tuple[CollectionBracket, ...]


def _request_commitment(payload: Mapping[str, Any]) -> str:
    return sha256(canonical(payload)).hexdigest()


def _as_bracket(value: CollectionBracket | Mapping[str, Any]) -> CollectionBracket:
    if isinstance(value, CollectionBracket):
        return value
    return CollectionBracket(**dict(value))


def _role_map(values: Mapping[str, Any]) -> dict[str, Any]:
    return dict(values)


def _verify_remote_clock(
    item: Mapping[str, Any], envelope: SignedEvidence, bracket: CollectionBracket
) -> None:
    attestation = item.get("clock_attestation", {})
    if set(attestation) != {"source", "offset_us", "uncertainty_us", "attested_at"}:
        raise ValueError("clock attestation")
    if attestation.get("source") != "signed_ntp_v1":
        raise ValueError("clock attestation")
    offset = attestation.get("offset_us")
    uncertainty = attestation.get("uncertainty_us")
    if (
        type(offset) is not int
        or type(uncertainty) is not int
        or not 0 <= uncertainty <= MAX_CLOCK_UNCERTAINTY_US
    ):
        raise ValueError("clock attestation")
    remote_from = datetime.fromisoformat(item["observed_from"])
    remote_until = datetime.fromisoformat(item["observed_until"])
    attested_at = datetime.fromisoformat(attestation["attested_at"])
    if not remote_from < remote_until or remote_until - remote_from > timedelta(minutes=15):
        raise ValueError("clock attestation")
    correction = timedelta(microseconds=offset)
    tolerance = timedelta(microseconds=uncertainty)
    sent = datetime.fromisoformat(bracket.sent_at)
    received = datetime.fromisoformat(bracket.received_at)
    adjusted = (
        remote_from - correction,
        remote_until - correction,
        attested_at - correction,
        envelope.protected.signed_at - correction,
    )
    if any(value < sent - tolerance or value > received + tolerance for value in adjusted):
        raise ValueError("clock attestation")


def _verify_digest(value: Any, label: str) -> str:
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError(label)
    return value


def verify_target_receipts(
    candidate: Any,
    envelopes: Mapping[str, SignedEvidence],
    requests: Mapping[str, SignedEvidence],
    brackets: Mapping[str, CollectionBracket | Mapping[str, Any]],
    schemas: Mapping[str, dict[str, Any]],
    registry: SignerRegistry,
    commissioning_envelope: SignedEvidence,
    expected_config_sha256: str,
    verification_now: datetime,
    verification_monotonic_ns: int,
) -> VerifiedTargetReceipts:
    envelope_map = _role_map(envelopes)
    request_map = _role_map(requests)
    bracket_map = {role: _as_bracket(value) for role, value in brackets.items()}
    expected_roles = set(COLLECTION_ROLES)
    if (
        set(envelope_map) != expected_roles
        or set(request_map) != expected_roles
        or set(bracket_map) != expected_roles
    ):
        raise ValueError("target evidence incomplete")
    commissioned = open_signed_evidence(
        commissioning_envelope,
        schemas["target_commissioning"],
        registry,
        "target_commissioning",
        verification_now,
    )
    if commissioned.get("target_evidence_namespace") != "tuntun.release.qualification-target.v1":
        raise ValueError("commissioned target identity")
    valid_from = datetime.fromisoformat(commissioned["valid_from"])
    valid_until = datetime.fromisoformat(commissioned["valid_until"])
    if not valid_from <= verification_now < valid_until or valid_until - valid_from > timedelta(
        days=30
    ):
        raise ValueError("commissioned target identity")
    ordered = tuple(bracket_map[role] for role in COLLECTION_ROLES)
    if tuple((item.role, item.ordinal) for item in ordered) != tuple(
        zip(COLLECTION_ROLES, range(3), strict=True)
    ):
        raise ValueError("collection bracket")
    if any(
        item.sent_monotonic_ns >= item.received_monotonic_ns
        or item.received_monotonic_ns - item.sent_monotonic_ns > item.max_rtt_ns
        or item.max_rtt_ns != MAX_RTT_NS
        for item in ordered
    ):
        raise ValueError("collection bracket")
    if any(
        left.received_monotonic_ns > right.sent_monotonic_ns
        for left, right in zip(ordered, ordered[1:], strict=False)
    ):
        raise ValueError("collection bracket")
    if ordered[-1].received_monotonic_ns - ordered[0].sent_monotonic_ns > MAX_OBSERVATION_NS:
        raise ValueError("collection bracket")
    if any(
        item.received_monotonic_ns > verification_monotonic_ns
        or verification_monotonic_ns - item.received_monotonic_ns > MAX_TARGET_EVIDENCE_AGE_NS
        for item in ordered
    ):
        raise ValueError("target evidence age")
    request_payloads: dict[str, Mapping[str, Any]] = {}
    request_ids: set[str] = set()
    nonces: set[str] = set()
    run_ids: set[str] = set()
    for role, bracket in zip(COLLECTION_ROLES, ordered, strict=True):
        request = open_signed_evidence(
            request_map[role],
            schemas["collection_request"],
            registry,
            "collection_request",
            verification_now,
        )
        try:
            UUID(request["request_id"])
            nonce = base64.b64decode(request["nonce_b64"], validate=True)
        except (KeyError, ValueError) as error:
            raise ValueError("collection replay") from error
        if (
            len(nonce) != 32
            or request["role"] != role
            or request["ordinal"] != bracket.ordinal
            or request["run_id"] != bracket.run_id
        ):
            raise ValueError("collection replay")
        commitment = _request_commitment(request)
        if (
            request["request_id"] != bracket.request_id
            or request["nonce_b64"] != bracket.nonce_b64
            or request["sent_monotonic_ns"] != bracket.sent_monotonic_ns
            or request["max_rtt_ns"] != bracket.max_rtt_ns
            or commitment != bracket.request_bracket_commitment
            or signed_envelope_sha256(request_map[role]) != bracket.request_envelope_sha256
        ):
            raise ValueError("collection bracket")
        request_ids.add(request["request_id"])
        nonces.add(request["nonce_b64"])
        run_ids.add(request["run_id"])
        request_payloads[role] = request
    if len(request_ids) != 3 or len(nonces) != 3 or len(run_ids) != 1:
        raise ValueError("collection replay")
    payloads: dict[str, Mapping[str, Any]] = {}
    for role, bracket in zip(COLLECTION_ROLES, ordered, strict=True):
        envelope = envelope_map[role]
        item = open_signed_evidence(
            envelope,
            schemas[role],
            registry,
            "target_runtime" if role == "target_runtime" else "network_scan",
            verification_now,
        )
        request = request_payloads[role]
        binding = {
            "collection_run_id": request["run_id"],
            "collection_request_id": request["request_id"],
            "collection_nonce_b64": request["nonce_b64"],
            "request_bracket_commitment": bracket.request_bracket_commitment,
            "collection_request_sha256": bracket.request_envelope_sha256,
        }
        if any(item.get(key) != value for key, value in binding.items()):
            raise ValueError("collection replay")
        if signed_envelope_sha256(envelope) != bracket.receipt_sha256:
            raise ValueError("collection bracket")
        _verify_remote_clock(item, envelope, bracket)
        payloads[role] = item
    runtime = payloads["target_runtime"]
    commissioned_scope = {
        "target_host_id": commissioned["target_host_id"],
        "hardware_identity_sha256": commissioned["hardware_identity_sha256"],
        "target_evidence_namespace": commissioned["target_evidence_namespace"],
        "target_evidence_key_id": commissioned["target_evidence_key_id"],
        "target_evidence_cert_fingerprint": commissioned["target_evidence_cert_fingerprint"],
    }
    if any(runtime.get(name) != value for name, value in commissioned_scope.items()):
        raise ValueError("commissioned target identity")
    for name in ("installed_manifest_sha256", "installed_core_leaf_fingerprint"):
        _verify_digest(runtime.get(name), "target receipt binding")
    expected = {
        "candidate_version": candidate.version,
        "commit": candidate.commit,
        "installed_artifact_sha256": candidate.installed_artifact_sha256,
        "config_sha256": expected_config_sha256,
    }
    if any(runtime.get(name) != value for name, value in expected.items()):
        raise ValueError("target receipt binding")
    if (
        set(runtime["fact_artifacts"]) != REQUIRED_RUNTIME_FACTS
        or runtime["unexpected_endpoint_count"] != 0
    ):
        raise ValueError("target evidence incomplete")
    for name, record in runtime["fact_artifacts"].items():
        if candidate.target_fact_sha256(name) != record["sha256"]:
            raise ValueError("target receipt binding")
    scans: dict[str, SimpleNamespace] = {}
    runtime_sha = signed_envelope_sha256(envelope_map["target_runtime"])
    for role, vantage in (("lan_scan", "lan"), ("outer_scan", "outer")):
        item = payloads[role]
        shared = {
            **expected,
            **commissioned_scope,
            "installed_manifest_sha256": runtime["installed_manifest_sha256"],
            "installed_core_leaf_fingerprint": runtime["installed_core_leaf_fingerprint"],
            "boot_id": runtime["boot_id"],
            "runtime_receipt_sha256": runtime_sha,
        }
        if item.get("vantage") != vantage or any(
            item.get(name) != value for name, value in shared.items()
        ):
            raise ValueError("target receipt binding")
        if (
            item.get("scan_target") != commissioned["scan_targets"][vantage]
            or item["scanner_identity"] not in commissioned["scanner_identities"][vantage]
        ):
            raise ValueError("commissioned target identity")
        if candidate.target_fact_sha256(role) != item["scan_artifact_sha256"]:
            raise ValueError("target receipt binding")
        if item["unexpected_open_ports"]:
            raise ValueError("target evidence incomplete")
        scans[role] = SimpleNamespace(**item)
    hashes = {"target_commissioning": signed_envelope_sha256(commissioning_envelope)}
    hashes.update(
        {role: signed_envelope_sha256(envelope) for role, envelope in envelope_map.items()}
    )
    hashes.update(
        {
            f"request_{role}": signed_envelope_sha256(envelope)
            for role, envelope in request_map.items()
        }
    )
    return VerifiedTargetReceipts(
        runtime=SimpleNamespace(**runtime),
        lan_scan=scans["lan_scan"],
        outer_scan=scans["outer_scan"],
        envelope_hashes=hashes,
        brackets=ordered,
    )


def _run_required_tools(runner: Any) -> Mapping[str, Any]:
    run_spec = getattr(runner, "run_release_command", None)
    if run_spec is None:
        results = {spec.command: runner.run(spec.argv) for spec in REQUIRED_RELEASE_COMMAND_SPECS}
    else:
        results = {spec.command: run_spec(spec) for spec in REQUIRED_RELEASE_COMMAND_SPECS}
    if any(item.returncode for item in results.values()):
        raise RuntimeError("release tool failed")
    return results


def collect(
    candidate: Any,
    qualification_envelope: SignedEvidence,
    commissioning_envelope: SignedEvidence,
    runner: Any,
    signer: EvidenceSigningService,
) -> SignedEvidence:
    if signer.purpose != "security":
        raise ValueError("security signer required")
    try:
        results = _run_required_tools(runner)
        schemas = runner.target_receipt_schemas()
        registry = runner.signer_registry()
        qualification_now = runner.now()
        qualified = open_qualified_artifacts(
            qualification_envelope,
            schemas["qualification_artifact"],
            registry,
            qualification_now,
            runner.qualification_root(),
        )
        qualification = qualified.payload
        if (
            qualification["candidate_version"] != candidate.version
            or qualification["commit"] != candidate.commit
            or qualification["source_date_epoch"] != candidate.source_date_epoch
        ):
            raise RuntimeError("qualified artifact mismatch")
        artifact_roles = [item["role"] for item in qualified.artifacts]
        if (
            len(artifact_roles) != len(set(artifact_roles))
            or not set(artifact_roles) >= REQUIRED_REACHY_ARTIFACT_ROLES
        ):
            raise RuntimeError("Reachy artifact roles incomplete")
        commissioning_now = runner.now()
        commissioning = open_signed_evidence(
            commissioning_envelope,
            schemas["target_commissioning"],
            registry,
            "target_commissioning",
            commissioning_now,
        )
        if commissioning["qualification_manifest_sha256"] != qualified.sha256:
            raise RuntimeError("qualification ceremony incomplete")
        runner.require_evidence_pending_install(
            commissioning["target_host_id"], qualified.sha256, qualified.role_paths
        )
        run_id = str(runner.new_uuid())
        request_signer = runner.evidence_signer("collection_request")
        envelopes: dict[str, SignedEvidence] = {}
        requests: dict[str, SignedEvidence] = {}
        brackets: dict[str, CollectionBracket] = {}

        def invoke(role: str, ordinal: int, operation: Any) -> None:
            sent_tick = runner.monotonic_ns()
            sent_at = runner.now()
            payload = {
                "schema_version": "tuntun.collection-request.v1",
                "run_id": run_id,
                "request_id": str(runner.new_uuid()),
                "nonce_b64": base64.b64encode(runner.random_bytes(32)).decode("ascii"),
                "role": role,
                "ordinal": ordinal,
                "sent_monotonic_ns": sent_tick,
                "max_rtt_ns": MAX_RTT_NS,
            }
            request = request_signer.sign(payload)
            receipt = operation(request)
            received_tick = runner.monotonic_ns()
            received_at = runner.now()
            requests[role] = request
            envelopes[role] = receipt
            brackets[role] = CollectionBracket(
                role=role,
                ordinal=ordinal,
                run_id=run_id,
                request_id=payload["request_id"],
                nonce_b64=payload["nonce_b64"],
                request_bracket_commitment=_request_commitment(payload),
                request_envelope_sha256=signed_envelope_sha256(request),
                sent_monotonic_ns=sent_tick,
                received_monotonic_ns=received_tick,
                max_rtt_ns=MAX_RTT_NS,
                sent_at=sent_at.isoformat(),
                received_at=received_at.isoformat(),
                receipt_sha256=signed_envelope_sha256(receipt),
            )

        invoke(
            "target_runtime",
            0,
            lambda request: collect_target_runtime(
                commissioning_envelope,
                schemas["target_commissioning"],
                request,
                schemas["collection_request"],
                registry,
                runner.target_collector(),
                runner.evidence_signer("target_runtime"),
                runtime_root=runner.runtime_root,
                config_root=runner.config_root,
            ),
        )
        invoke(
            "lan_scan",
            1,
            lambda request: scan_target(
                commissioning_envelope,
                schemas["target_commissioning"],
                request,
                schemas["collection_request"],
                envelopes["target_runtime"],
                schemas["target_runtime"],
                registry,
                "lan",
                runner.network_scanner("lan"),
                runner.evidence_signer("network_scan"),
            ),
        )
        invoke(
            "outer_scan",
            2,
            lambda request: scan_target(
                commissioning_envelope,
                schemas["target_commissioning"],
                request,
                schemas["collection_request"],
                envelopes["target_runtime"],
                schemas["target_runtime"],
                registry,
                "outer",
                runner.network_scanner("outer"),
                runner.evidence_signer("network_scan"),
            ),
        )
        verification_now = runner.now()
        verification_monotonic_ns = runner.monotonic_ns()
        target_receipts = verify_target_receipts(
            candidate,
            envelopes,
            requests,
            brackets,
            schemas,
            registry,
            commissioning_envelope,
            runner.config_sha256(),
            verification_now,
            verification_monotonic_ns,
        )
        record_collection_evidence = getattr(runner, "record_collection_evidence", None)
        if record_collection_evidence is not None:
            record_collection_evidence(
                requests,
                envelopes,
                verification_monotonic_ns=verification_monotonic_ns,
            )
        artifacts = tuple(qualified.artifacts) + (
            runner.qualification_manifest_artifact(qualification_envelope),
        )
        payload = {
            "schema_version": "tuntun.security-evidence.v1",
            "candidate_version": candidate.version,
            "commit": candidate.commit,
            "source_date_epoch": candidate.source_date_epoch,
            "tool_versions": runner.tool_versions(),
            "scan_results": runner.scan_results(results),
            "history_scan": {"scope": "all_reachable_history", "clean": True},
            "sboms": runner.sboms(),
            "licenses": runner.licenses(),
            "model_manifest_sha256": runner.sha256("models/manifest.yaml"),
            "reproducibility": qualification["reproducibility"],
            "qualification_manifest_sha256": qualified.sha256,
            "target_receipt_hashes": target_receipts.envelope_hashes,
            "target_collection_brackets": [asdict(item) for item in target_receipts.brackets],
            "artifacts": artifacts,
            "provenance": runner.provenance(),
            "generated_at": verification_now.isoformat(),
        }
        return signer.sign(payload)
    except Exception:
        cleanup = getattr(runner, "cleanup_partial_evidence", None)
        if cleanup is not None:
            cleanup()
        raise
