#!/usr/bin/env python3
"""Verify content-minimized Phase 1 physical POC evidence offline."""

from __future__ import annotations

import argparse
import os
import stat
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import Any

from tuntun_contracts.base import canonical_bytes
from tuntun_core.services.poc.phase1_evidence import (
    Phase1PocAcceptanceV1,
    Phase1PocEvidenceError,
    Phase1PocEvidenceV1,
    Phase1PocOwnerDecisionV1,
    Phase1PocVerificationResult,
    verify_phase1_poc_evidence,
)
from tuntun_core.services.poc.reachy_evidence import (
    ReachyA05EvidenceError,
    verify_reachy_a05_evidence,
)

import scripts.evidence as signed_evidence

_MAX_EVIDENCE_BYTES = 262_144
_MAX_A05_EVIDENCE_BYTES = 65_536
_MAX_ACCEPTANCE_AGE = timedelta(hours=24)
_READ_FLAGS = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
_PINNED_SIGNER_REGISTRY = _REPOSITORY_ROOT / "security/evidence-signers-v1.json"
_PINNED_SIGNER_REGISTRY_SCHEMA = (
    _REPOSITORY_ROOT / "security/schemas/evidence-signers-v1.schema.json"
)
_PINNED_ACCEPTANCE_SCHEMA = _REPOSITORY_ROOT / "docs/evidence/phase1-poc-acceptance.schema.json"
_PINNED_OWNER_DECISION_SCHEMA = (
    _REPOSITORY_ROOT / "docs/evidence/phase1-poc-owner-decision.schema.json"
)
_PINNED_SIGNER_REGISTRY_SHA256 = "b038a28ccd255a0d8055e82dbdfdd3fe784ef74acc47c8d8c8687c8e7698cdde"
_PINNED_SIGNER_REGISTRY_SCHEMA_SHA256 = (
    "43ea2fcb5a4d81195fb7697222b051257b3d7bb684a8c8190f5a01ed365df4ba"
)
_PINNED_ACCEPTANCE_SCHEMA_SHA256 = (
    "ce4b7f3f732697b49778112e404562b322b9b311e3767441f0eafb5996a36673"
)
_PINNED_OWNER_DECISION_SCHEMA_SHA256 = (
    "d382aba53126fe49e626b58a1aa208a00be2ff9bccc43272255aa1e62486831e"
)


@dataclass(frozen=True, slots=True)
class _Phase1PocTrustRoots:
    signer_registry_path: Path
    signer_registry_sha256: str
    signer_registry_schema_path: Path
    signer_registry_schema_sha256: str
    acceptance_schema_path: Path
    acceptance_schema_sha256: str
    owner_decision_schema_path: Path
    owner_decision_schema_sha256: str


_PINNED_TRUST_ROOTS = _Phase1PocTrustRoots(
    signer_registry_path=_PINNED_SIGNER_REGISTRY,
    signer_registry_sha256=_PINNED_SIGNER_REGISTRY_SHA256,
    signer_registry_schema_path=_PINNED_SIGNER_REGISTRY_SCHEMA,
    signer_registry_schema_sha256=_PINNED_SIGNER_REGISTRY_SCHEMA_SHA256,
    acceptance_schema_path=_PINNED_ACCEPTANCE_SCHEMA,
    acceptance_schema_sha256=_PINNED_ACCEPTANCE_SCHEMA_SHA256,
    owner_decision_schema_path=_PINNED_OWNER_DECISION_SCHEMA,
    owner_decision_schema_sha256=_PINNED_OWNER_DECISION_SCHEMA_SHA256,
)


def main(argv: Sequence[str] | None = None) -> int:
    return _main(argv, trust_roots=_PINNED_TRUST_ROOTS)


def _main(
    argv: Sequence[str] | None = None,
    *,
    trust_roots: _Phase1PocTrustRoots,
    now: datetime | None = None,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence")
    parser.add_argument("--expected-source-commit", required=True)
    parser.add_argument("--expected-a05-evidence-sha256", required=True)
    parser.add_argument("--expected-capability-report-sha256", required=True)
    parser.add_argument("--expected-commissioning-state-sha256", required=True)
    parser.add_argument("--expected-runtime-inventory-sha256", required=True)
    parser.add_argument("--expected-wake-model-receipt-sha256", required=True)
    parser.add_argument("--expected-stop-model-receipt-sha256", required=True)
    parser.add_argument("--expected-vad-model-receipt-sha256", required=True)
    parser.add_argument("--acceptance-envelope")
    parser.add_argument("--owner-decision-envelope")
    parser.add_argument("--a05-evidence")
    parser.add_argument("--expected-a05-bundle-sha256")
    parser.add_argument("--expected-active-generation", type=int)
    parser.add_argument("--require-accepted", action="store_true")
    args = parser.parse_args(argv)
    try:
        evidence_raw = _read_owner_evidence_file(Path(args.evidence))
        signed_inputs = (
            args.acceptance_envelope,
            args.owner_decision_envelope,
            args.a05_evidence,
            args.expected_a05_bundle_sha256,
            args.expected_active_generation,
        )
        if any(value is not None for value in signed_inputs):
            if any(value is None for value in signed_inputs):
                raise Phase1PocEvidenceError
            result = _verify_signed_acceptance(
                evidence_raw,
                expected_source_commit=args.expected_source_commit,
                expected_a05_evidence_sha256=args.expected_a05_evidence_sha256,
                expected_capability_report_sha256=args.expected_capability_report_sha256,
                expected_commissioning_state_sha256=args.expected_commissioning_state_sha256,
                expected_runtime_inventory_sha256=args.expected_runtime_inventory_sha256,
                expected_wake_model_receipt_sha256=args.expected_wake_model_receipt_sha256,
                expected_stop_model_receipt_sha256=args.expected_stop_model_receipt_sha256,
                expected_vad_model_receipt_sha256=args.expected_vad_model_receipt_sha256,
                acceptance_envelope_path=Path(args.acceptance_envelope),
                owner_decision_envelope_path=Path(args.owner_decision_envelope),
                a05_evidence_path=Path(args.a05_evidence),
                expected_a05_bundle_sha256=args.expected_a05_bundle_sha256,
                expected_active_generation=args.expected_active_generation,
                trust_roots=trust_roots,
                now=datetime.now(UTC) if now is None else now,
                require_accepted=args.require_accepted,
            )
        else:
            result = verify_phase1_poc_evidence(
                evidence_raw,
                expected_source_commit=args.expected_source_commit,
                expected_a05_evidence_sha256=args.expected_a05_evidence_sha256,
                expected_capability_report_sha256=args.expected_capability_report_sha256,
                expected_commissioning_state_sha256=(args.expected_commissioning_state_sha256),
                expected_runtime_inventory_sha256=args.expected_runtime_inventory_sha256,
                expected_wake_model_receipt_sha256=(args.expected_wake_model_receipt_sha256),
                expected_stop_model_receipt_sha256=(args.expected_stop_model_receipt_sha256),
                expected_vad_model_receipt_sha256=args.expected_vad_model_receipt_sha256,
                require_accepted=args.require_accepted,
            )
    except (
        OSError,
        TypeError,
        ValueError,
        Phase1PocEvidenceError,
        ReachyA05EvidenceError,
    ):
        parser.exit(70, "phase1-poc-evidence-rejected\n")

    if result.accepted:
        status = "accepted"
    elif result.gate_qualified:
        status = "gate-qualified-untrusted"
    else:
        status = "not-qualified-untrusted"
    print(f"phase1-poc-evidence={status}")
    return 0


def _verify_signed_acceptance(
    raw: bytes,
    *,
    expected_source_commit: str,
    expected_a05_evidence_sha256: str,
    expected_capability_report_sha256: str,
    expected_commissioning_state_sha256: str,
    expected_runtime_inventory_sha256: str,
    expected_wake_model_receipt_sha256: str,
    expected_stop_model_receipt_sha256: str,
    expected_vad_model_receipt_sha256: str,
    acceptance_envelope_path: Path,
    owner_decision_envelope_path: Path,
    a05_evidence_path: Path,
    expected_a05_bundle_sha256: str,
    expected_active_generation: int,
    trust_roots: _Phase1PocTrustRoots,
    now: datetime,
    require_accepted: bool,
) -> Phase1PocVerificationResult:
    base = verify_phase1_poc_evidence(
        raw,
        expected_source_commit=expected_source_commit,
        expected_a05_evidence_sha256=expected_a05_evidence_sha256,
        expected_capability_report_sha256=expected_capability_report_sha256,
        expected_commissioning_state_sha256=expected_commissioning_state_sha256,
        expected_runtime_inventory_sha256=expected_runtime_inventory_sha256,
        expected_wake_model_receipt_sha256=expected_wake_model_receipt_sha256,
        expected_stop_model_receipt_sha256=expected_stop_model_receipt_sha256,
        expected_vad_model_receipt_sha256=expected_vad_model_receipt_sha256,
        expected_active_generation=expected_active_generation,
        require_accepted=False,
    )
    if not base.gate_qualified:
        raise Phase1PocEvidenceError
    evidence = Phase1PocEvidenceV1.model_validate_json(raw)
    registry_schema_raw = _require_pinned_file(
        trust_roots.signer_registry_schema_path,
        trust_roots.signer_registry_schema_sha256,
    )
    registry_raw = _require_pinned_file(
        trust_roots.signer_registry_path,
        trust_roots.signer_registry_sha256,
    )
    registry = signed_evidence.SignerRegistry.load_bytes(registry_schema_raw, registry_raw)
    acceptance_schema = _load_schema(
        trust_roots.acceptance_schema_path,
        expected_sha256=trust_roots.acceptance_schema_sha256,
    )
    owner_decision_schema = _load_schema(
        trust_roots.owner_decision_schema_path,
        expected_sha256=trust_roots.owner_decision_schema_sha256,
    )
    acceptance_envelope = signed_evidence.parse_signed_evidence(
        signed_evidence.read_stable_bytes(
            acceptance_envelope_path,
            max_bytes=signed_evidence.MAX_SIGNED_EVIDENCE_BYTES,
        )
    )
    owner_decision_envelope = signed_evidence.parse_signed_evidence(
        signed_evidence.read_stable_bytes(
            owner_decision_envelope_path,
            max_bytes=signed_evidence.MAX_SIGNED_EVIDENCE_BYTES,
        )
    )
    acceptance_payload = signed_evidence.open_signed_evidence(
        acceptance_envelope,
        acceptance_schema,
        registry,
        "acceptance",
        now,
    )
    owner_decision_payload = signed_evidence.open_signed_evidence(
        owner_decision_envelope,
        owner_decision_schema,
        registry,
        "p1r0_approval",
        now,
    )
    _require_current(acceptance_envelope, now)
    _require_current(owner_decision_envelope, now)
    acceptance = Phase1PocAcceptanceV1.model_validate(dict(acceptance_payload))
    owner_decision = Phase1PocOwnerDecisionV1.model_validate(dict(owner_decision_payload))
    a05_raw = signed_evidence.read_stable_bytes(
        a05_evidence_path,
        max_bytes=_MAX_A05_EVIDENCE_BYTES,
    )
    _require_signed_acceptance_bindings(
        raw,
        evidence=evidence,
        a05_raw=a05_raw,
        acceptance=acceptance,
        owner_decision=owner_decision,
        owner_decision_envelope=owner_decision_envelope,
        expected_a05_bundle_sha256=expected_a05_bundle_sha256,
        expected_active_generation=expected_active_generation,
    )
    verify_reachy_a05_evidence(
        a05_raw,
        expected_source_commit=evidence.source_commit,
        expected_bundle_sha256=expected_a05_bundle_sha256,
        expected_capability_report_sha256=evidence.capability_report_sha256,
        expected_commissioning_state_sha256=evidence.commissioning_state_sha256,
        expected_runtime_inventory_sha256=evidence.runtime_inventory_sha256,
        expected_active_state_generation=expected_active_generation,
        require_complete=True,
    )
    # The signed acceptance/owner/A0.5 chain is necessary but not sufficient
    # for final acceptance. Capability, commissioning, runtime, wake/stop/VAD,
    # and provider constituents still need concrete independent verifiers.
    if require_accepted:
        raise Phase1PocEvidenceError
    return Phase1PocVerificationResult(
        complete=base.complete,
        gate_qualified=base.gate_qualified,
        provenance_verified=False,
        accepted=False,
        completed_turn_count=base.completed_turn_count,
        language_match_counts=base.language_match_counts,
        wake_ack_p95_ms=base.wake_ack_p95_ms,
        first_audio_p95_ms=base.first_audio_p95_ms,
        stop_privacy_p95_ms=base.stop_privacy_p95_ms,
        failures=base.failures,
    )


def _load_schema(path: Path, *, expected_sha256: str) -> Mapping[str, Any]:
    value = signed_evidence.parse_control_json_bytes(
        _require_pinned_file(path, expected_sha256),
        max_bytes=262_144,
    )
    if not isinstance(value, Mapping):
        raise Phase1PocEvidenceError
    return value


def _require_current(envelope: signed_evidence.SignedEvidence, now: datetime) -> None:
    if now.tzinfo is None:
        raise Phase1PocEvidenceError
    signed_at = envelope.protected.signed_at
    if signed_at.tzinfo is None or signed_at > now or signed_at < now - _MAX_ACCEPTANCE_AGE:
        raise Phase1PocEvidenceError


def _require_pinned_file(path: Path, expected_sha256: str) -> bytes:
    raw = signed_evidence.read_stable_bytes(
        path,
        max_bytes=signed_evidence.MAX_CONTROL_JSON_BYTES,
    )
    if sha256(raw).hexdigest() != expected_sha256:
        raise Phase1PocEvidenceError
    return raw


def _require_signed_acceptance_bindings(
    raw: bytes,
    *,
    evidence: Phase1PocEvidenceV1,
    a05_raw: bytes,
    acceptance: Phase1PocAcceptanceV1,
    owner_decision: Phase1PocOwnerDecisionV1,
    owner_decision_envelope: signed_evidence.SignedEvidence,
    expected_a05_bundle_sha256: str,
    expected_active_generation: int,
) -> None:
    evidence_sha256 = sha256(raw).hexdigest()
    a05_sha256 = sha256(a05_raw).hexdigest()
    provider_evidence_sha256 = sha256(canonical_bytes(evidence.provider)).hexdigest()
    owner_decision_receipt_sha256 = signed_evidence.signed_envelope_sha256(owner_decision_envelope)
    expected = (
        (acceptance.phase1_poc_evidence_sha256, evidence_sha256),
        (owner_decision.phase1_poc_evidence_sha256, evidence_sha256),
        (acceptance.source_commit, evidence.source_commit),
        (acceptance.a05_evidence_sha256, evidence.a05_evidence_sha256),
        (acceptance.a05_evidence_sha256, a05_sha256),
        (acceptance.a05_bundle_sha256, expected_a05_bundle_sha256),
        (acceptance.capability_report_sha256, evidence.capability_report_sha256),
        (acceptance.commissioning_state_sha256, evidence.commissioning_state_sha256),
        (acceptance.runtime_inventory_sha256, evidence.runtime_inventory_sha256),
        (acceptance.wake_model_receipt_sha256, evidence.wake_model_receipt_sha256),
        (acceptance.stop_model_receipt_sha256, evidence.stop_model_receipt_sha256),
        (acceptance.vad_model_receipt_sha256, evidence.vad_model_receipt_sha256),
        (acceptance.provider_evidence_sha256, provider_evidence_sha256),
        (acceptance.active_generation, expected_active_generation),
        (owner_decision.active_generation, expected_active_generation),
        (acceptance.owner_decision, "keep"),
        (owner_decision.owner_decision, "keep"),
        (evidence.owner_decision, "keep"),
        (acceptance.owner_decision_receipt_sha256, owner_decision_receipt_sha256),
    )
    if any(observed != bound for observed, bound in expected):
        raise Phase1PocEvidenceError


def _read_owner_evidence_file(path: Path) -> bytes:
    fd: int | None = None
    try:
        before = path.stat(follow_symlinks=False)
        _require_owner_evidence_file(before)
        fd = os.open(path, _READ_FLAGS)
        opened = os.fstat(fd)
        _require_owner_evidence_file(opened)
        after = path.stat(follow_symlinks=False)
        _require_owner_evidence_file(after)
        if _file_identity(before) != _file_identity(opened):
            raise Phase1PocEvidenceError
        if _file_identity(opened) != _file_identity(after):
            raise Phase1PocEvidenceError
        raw = _read_exact_evidence(fd, opened.st_size)
        final = os.fstat(fd)
        if _file_identity(opened) != _file_identity(final):
            raise Phase1PocEvidenceError
        return raw
    except Phase1PocEvidenceError:
        raise
    except OSError:
        raise Phase1PocEvidenceError from None
    finally:
        if fd is not None:
            os.close(fd)


def _read_exact_evidence(fd: int, size: int) -> bytes:
    remaining = size
    chunks: list[bytes] = []
    while remaining:
        chunk = os.read(fd, min(remaining, 8192))
        if not chunk:
            raise Phase1PocEvidenceError
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def _require_owner_evidence_file(value: os.stat_result) -> None:
    if (
        not stat.S_ISREG(value.st_mode)
        or stat.S_IMODE(value.st_mode) != 0o600
        or value.st_uid != os.geteuid()
        or value.st_nlink != 1
        or not 1 <= value.st_size <= _MAX_EVIDENCE_BYTES
    ):
        raise Phase1PocEvidenceError


def _file_identity(value: os.stat_result) -> tuple[int, int, int, int, int, int, int]:
    return (
        value.st_dev,
        value.st_ino,
        stat.S_IMODE(value.st_mode),
        value.st_uid,
        value.st_nlink,
        value.st_size,
        value.st_ctime_ns,
    )


if __name__ == "__main__":
    raise SystemExit(main())
