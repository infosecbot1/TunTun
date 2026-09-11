from __future__ import annotations

import base64
import os
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from tuntun_contracts.base import canonical_bytes
from tuntun_contracts.poc.framing import PttInputMode
from tuntun_core.services.poc.phase1_evidence import (
    PHASE1_POC_FAULT_KINDS,
    Phase1PocAcceptanceV1,
    Phase1PocEvidenceV1,
    Phase1PocOwnerDecisionV1,
)
from tuntun_core.services.poc.reachy_evidence import (
    ReachyA05EvidenceV1,
    ReachyA05StopRecordV1,
    ReachyA05StopStatisticsV1,
)

import scripts.evidence as signed_evidence
from scripts.verify_phase1_poc_evidence import _main, _Phase1PocTrustRoots, main

SOURCE_COMMIT = "a" * 40
CAPABILITY_SHA256 = "c" * 64
COMMISSIONING_SHA256 = "d" * 64
RUNTIME_SHA256 = "e" * 64
WAKE_MODEL_SHA256 = "1" * 64
STOP_MODEL_SHA256 = "2" * 64
VAD_MODEL_SHA256 = "3" * 64
A05_BUNDLE_SHA256 = "4" * 64
ACTIVE_GENERATION = 7
NOW = datetime(2026, 9, 11, 12, 0, tzinfo=UTC)
REGISTRY_SCHEMA = Path("security/schemas/evidence-signers-v1.schema.json")
ACCEPTANCE_SCHEMA = Path("docs/evidence/phase1-poc-acceptance.schema.json")
OWNER_DECISION_SCHEMA = Path("docs/evidence/phase1-poc-owner-decision.schema.json")


def _file_sha256(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _trust_roots(
    registry_path: Path,
    *,
    registry_sha256: str | None = None,
    registry_schema_sha256: str | None = None,
    acceptance_schema_sha256: str | None = None,
    owner_decision_schema_sha256: str | None = None,
) -> _Phase1PocTrustRoots:
    return _Phase1PocTrustRoots(
        signer_registry_path=registry_path,
        signer_registry_sha256=_file_sha256(registry_path)
        if registry_sha256 is None
        else registry_sha256,
        signer_registry_schema_path=REGISTRY_SCHEMA,
        signer_registry_schema_sha256=_file_sha256(REGISTRY_SCHEMA)
        if registry_schema_sha256 is None
        else registry_schema_sha256,
        acceptance_schema_path=ACCEPTANCE_SCHEMA,
        acceptance_schema_sha256=_file_sha256(ACCEPTANCE_SCHEMA)
        if acceptance_schema_sha256 is None
        else acceptance_schema_sha256,
        owner_decision_schema_path=OWNER_DECISION_SCHEMA,
        owner_decision_schema_sha256=_file_sha256(OWNER_DECISION_SCHEMA)
        if owner_decision_schema_sha256 is None
        else owner_decision_schema_sha256,
    )


@dataclass(frozen=True, slots=True)
class _TestSigner:
    signer: signed_evidence.EvidenceSigner
    private_key: Ed25519PrivateKey
    key_role: str


class _Clock:
    def __init__(self, now: datetime) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now


def _make_signer(
    key_id: str,
    purpose: str,
    *,
    key_role: str,
    now: datetime = NOW,
) -> _TestSigner:
    private_key = Ed25519PrivateKey.generate()
    return _TestSigner(
        signer=signed_evidence.EvidenceSigner(key_id, purpose, private_key, _Clock(now)),
        private_key=private_key,
        key_role=key_role,
    )


def _public_key_b64(private_key: Ed25519PrivateKey) -> str:
    public_key = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return base64.b64encode(public_key).decode("ascii")


def _write_registry(
    tmp_path: Path,
    signers: tuple[_TestSigner, ...],
    *,
    mutation: str | None = None,
) -> Path:
    records: list[dict[str, object]] = []
    for item in signers:
        not_before = NOW - timedelta(days=30)
        not_after = NOW + timedelta(days=30)
        revoked_at: str | None = None
        if mutation == "revoked" and item.signer.purpose == "acceptance":
            revoked_at = NOW.isoformat().replace("+00:00", "Z")
        if mutation == "expired" and item.signer.purpose == "acceptance":
            not_before = NOW - timedelta(days=30)
            not_after = NOW - timedelta(days=1)
        records.append(
            {
                "key_id": item.signer.key_id,
                "algorithm": "Ed25519",
                "public_key_b64": _public_key_b64(item.private_key),
                "key_role": item.key_role,
                "purposes": [item.signer.purpose],
                "not_before": not_before.isoformat().replace("+00:00", "Z"),
                "not_after": not_after.isoformat().replace("+00:00", "Z"),
                "revoked_at": revoked_at,
            }
        )
    path = tmp_path / "evidence-signers-v1.json"
    path.write_bytes(
        signed_evidence.canonical(
            {
                "schema_version": "tuntun.evidence-signers.v1",
                "signers": sorted(records, key=lambda record: str(record["key_id"])),
            }
        )
    )
    return path


def _a05_stop_records() -> tuple[ReachyA05StopRecordV1, ...]:
    return tuple(
        ReachyA05StopRecordV1(
            trial_index=index,
            latency_ms=125,
            new_capture_rejected=True,
            recording_stopped=True,
            playback_stopped=True,
            motion_stopped=True,
            audio_reactive_disabled=True,
            owned_buffers_cleared=True,
            receipt_sent=True,
            acknowledged=True,
        )
        for index in range(1, 21)
    )


def _a05_evidence_bytes(
    *, complete: bool = True, active_generation: int = ACTIVE_GENERATION
) -> bytes:
    records = _a05_stop_records() if complete else ()
    evidence = ReachyA05EvidenceV1.model_validate(
        {
            "schema_version": "tuntun.reachy-a05-result.v1",
            "source_commit": SOURCE_COMMIT,
            "capability_report_sha256": CAPABILITY_SHA256,
            "commissioning_state_sha256": COMMISSIONING_SHA256,
            "bundle_sha256": A05_BUNDLE_SHA256,
            "runtime_inventory_sha256": RUNTIME_SHA256,
            "active_state_generation": active_generation if complete else None,
            "input_mode": PttInputMode.CORE_TERMINAL_TOGGLE,
            "media_eof": "passed" if complete else "not_run",
            "core_abort": "passed" if complete else "not_run",
            "terminal_cancel": "passed" if complete else "not_run",
            "local_cancel": "passed" if complete else "not_run",
            "stop_records": records,
            "stop_statistics": ReachyA05StopStatisticsV1.from_records(records)
            if complete
            else None,
            "language_outcomes": {
                "english": "passed" if complete else "not_run",
                "hindi": "passed" if complete else "not_run",
                "hinglish": "passed" if complete else "not_run",
            },
            "live_cloud": "passed" if complete else "not_run",
            "removal": "passed" if complete else "not_run",
            "decommission": "passed" if complete else "not_run",
            "daemon_health": "passed" if complete else "not_run",
            "limitations": ()
            if complete
            else (
                "physical_gate_not_run",
                "live_cloud_gate_not_run",
                "removal_pending",
                "decommission_pending",
            ),
        }
    )
    return canonical_bytes(evidence)


def _evidence_bytes(
    *,
    a05_raw: bytes | None = None,
    owner_decision: str = "keep",
) -> bytes:
    a05 = _a05_evidence_bytes() if a05_raw is None else a05_raw
    languages = ("english",) * 10 + ("hindi",) * 10 + ("hinglish",) * 10
    evidence = Phase1PocEvidenceV1.model_validate(
        {
            "schema_version": "tuntun.phase1-poc-evidence.v1",
            "source_commit": SOURCE_COMMIT,
            "a05_evidence_sha256": sha256(a05).hexdigest(),
            "capability_report_sha256": CAPABILITY_SHA256,
            "commissioning_state_sha256": COMMISSIONING_SHA256,
            "runtime_inventory_sha256": RUNTIME_SHA256,
            "wake_model_receipt_sha256": WAKE_MODEL_SHA256,
            "stop_model_receipt_sha256": STOP_MODEL_SHA256,
            "vad_model_receipt_sha256": VAD_MODEL_SHA256,
            "turn_records": tuple(
                {
                    "trial_index": index,
                    "language": language,
                    "completed": True,
                    "language_matched": True,
                    "wake_ack_ms": 200,
                    "first_audio_ms": 2_500,
                    "duplicate_request_count": 0,
                    "duplicate_speech_count": 0,
                    "late_playback_count": 0,
                    "continued_after_cancellation_count": 0,
                    "unbounded_task_count": 0,
                    "unbounded_queue_count": 0,
                }
                for index, language in enumerate(languages, start=1)
            ),
            "simulated_turn_records": tuple(
                {
                    "trial_index": index,
                    "duplicate_request_count": 0,
                    "duplicate_speech_count": 0,
                    "late_playback_count": 0,
                    "continued_after_cancellation_count": 0,
                    "unbounded_task_count": 0,
                    "unbounded_queue_count": 0,
                }
                for index in range(1, 51)
            ),
            "safety_records": tuple(
                {
                    "trial_index": index,
                    "kind": "stop" if index <= 10 else "privacy",
                    "latency_ms": 125,
                    "new_outbound_media_blocked": True,
                    "capture_stopped": True,
                    "playback_stopped": True,
                    "motion_stopped": True,
                    "owned_buffers_cleared": True,
                    "acknowledged": True,
                }
                for index in range(1, 21)
            ),
            "fault_outcomes": tuple(
                {
                    "kind": kind,
                    "safe_local_error": True,
                    "no_unbounded_retry": True,
                    "no_duplicate_speech": True,
                    "no_stale_continuation": True,
                    "budget_reconciled": True,
                }
                for kind in PHASE1_POC_FAULT_KINDS
            ),
            "provider": {
                "attempt_records": tuple(
                    {
                        "attempt_index": index,
                        "reservation_sha256": f"{1_000 + index:064x}",
                        "disposition": "settled",
                        "provider_receipt_sha256": f"{2_000 + index:064x}",
                        "reserved_cost_micro_sgd": 1_000_000,
                        "charged_cost_micro_sgd": 500_000,
                        "retry_count": 0,
                        "redirect_count": 0,
                        "route_reviewed": True,
                    }
                    for index in range(1, 31)
                ),
                "real_provider_receipt_count": 30,
                "reserved_attempt_count": 30,
                "settled_attempt_count": 30,
                "released_attempt_count": 0,
                "unreconciled_attempt_count": 0,
                "retry_count": 0,
                "redirect_count": 0,
                "unreviewed_route_count": 0,
                "total_cost_micro_sgd": 15_000_000,
            },
            "retention": {
                "prewake_cloud_byte_count": 0,
                "retained_raw_audio_count": 0,
                "retained_transcript_count": 0,
                "retained_prompt_count": 0,
                "retained_answer_count": 0,
                "retained_provider_body_count": 0,
                "sentinel_finding_count": 0,
            },
            "resources": {
                "orphan_task_count": 0,
                "file_descriptor_growth_count": 0,
                "queue_growth_count": 0,
            },
            "owner_decision": owner_decision,
        }
    )
    return canonical_bytes(evidence)


def _owner_decision_payload(
    raw: bytes, *, active_generation: int = ACTIVE_GENERATION
) -> dict[str, object]:
    payload = Phase1PocOwnerDecisionV1(
        schema_version="tuntun.phase1-poc-owner-decision.v1",
        verifier_version="phase1-poc-acceptance-v1",
        phase1_poc_evidence_sha256=sha256(raw).hexdigest(),
        active_generation=active_generation,
        owner_decision="keep",
    )
    return payload.model_dump(mode="python")


def _acceptance_payload(
    raw: bytes,
    owner_envelope: signed_evidence.SignedEvidence,
    *,
    active_generation: int = ACTIVE_GENERATION,
    payload_updates: dict[str, object] | None = None,
) -> dict[str, object]:
    evidence = Phase1PocEvidenceV1.model_validate_json(raw)
    payload = Phase1PocAcceptanceV1(
        schema_version="tuntun.phase1-poc-acceptance.v1",
        verifier_version="phase1-poc-acceptance-v1",
        phase1_poc_evidence_sha256=sha256(raw).hexdigest(),
        source_commit=evidence.source_commit,
        a05_evidence_sha256=evidence.a05_evidence_sha256,
        a05_bundle_sha256=A05_BUNDLE_SHA256,
        capability_report_sha256=evidence.capability_report_sha256,
        commissioning_state_sha256=evidence.commissioning_state_sha256,
        runtime_inventory_sha256=evidence.runtime_inventory_sha256,
        wake_model_receipt_sha256=evidence.wake_model_receipt_sha256,
        stop_model_receipt_sha256=evidence.stop_model_receipt_sha256,
        vad_model_receipt_sha256=evidence.vad_model_receipt_sha256,
        provider_evidence_sha256=sha256(canonical_bytes(evidence.provider)).hexdigest(),
        active_generation=active_generation,
        owner_decision="keep",
        owner_decision_receipt_sha256=signed_evidence.signed_envelope_sha256(owner_envelope),
    ).model_dump(mode="python")
    payload.update(payload_updates or {})
    return payload


def _arguments(path: Path, *, a05_sha256: str | None = None) -> list[str]:
    resolved_a05_sha256 = (
        sha256(_a05_evidence_bytes()).hexdigest() if a05_sha256 is None else a05_sha256
    )
    return [
        str(path),
        "--expected-source-commit",
        SOURCE_COMMIT,
        "--expected-a05-evidence-sha256",
        resolved_a05_sha256,
        "--expected-capability-report-sha256",
        CAPABILITY_SHA256,
        "--expected-commissioning-state-sha256",
        COMMISSIONING_SHA256,
        "--expected-runtime-inventory-sha256",
        RUNTIME_SHA256,
        "--expected-wake-model-receipt-sha256",
        WAKE_MODEL_SHA256,
        "--expected-stop-model-receipt-sha256",
        STOP_MODEL_SHA256,
        "--expected-vad-model-receipt-sha256",
        VAD_MODEL_SHA256,
    ]


def _acceptance_arguments(
    evidence_path: Path,
    acceptance_envelope_path: Path,
    owner_decision_envelope_path: Path,
    a05_path: Path,
    *,
    a05_sha256: str | None = None,
    active_generation: int = ACTIVE_GENERATION,
    a05_bundle_sha256: str = A05_BUNDLE_SHA256,
) -> list[str]:
    return [
        *_arguments(evidence_path, a05_sha256=a05_sha256),
        "--acceptance-envelope",
        str(acceptance_envelope_path),
        "--owner-decision-envelope",
        str(owner_decision_envelope_path),
        "--a05-evidence",
        str(a05_path),
        "--expected-a05-bundle-sha256",
        a05_bundle_sha256,
        "--expected-active-generation",
        str(active_generation),
    ]


def _write_evidence(path: Path, raw: bytes | None = None) -> bytes:
    payload = _evidence_bytes() if raw is None else raw
    path.write_bytes(payload)
    path.chmod(0o600)
    return payload


def _write_a05_evidence(path: Path, raw: bytes | None = None) -> bytes:
    payload = _a05_evidence_bytes() if raw is None else raw
    path.write_bytes(payload)
    path.chmod(0o600)
    return payload


def _write_signed_acceptance(
    tmp_path: Path,
    *,
    evidence_raw: bytes | None = None,
    signer_purpose: str = "acceptance",
    registry_mutation: str | None = None,
    acceptance_time: datetime = NOW,
    payload_updates: dict[str, object] | None = None,
    tamper_payload: bool = False,
    noncanonical: bool = False,
) -> tuple[Path, Path, Path]:
    raw = _evidence_bytes() if evidence_raw is None else evidence_raw
    key_role = "automation" if signer_purpose != "p1r0_approval" else "owner"
    acceptance_signer = _make_signer(
        f"{signer_purpose}-v1",
        signer_purpose,
        key_role=key_role,
        now=acceptance_time,
    )
    owner_signer = _make_signer(
        "p1r0-approval-owner-v1",
        "p1r0_approval",
        key_role="owner",
    )
    registry_path = _write_registry(
        tmp_path,
        (acceptance_signer, owner_signer),
        mutation=registry_mutation,
    )

    owner_envelope = owner_signer.signer.sign(_owner_decision_payload(raw))
    owner_path = tmp_path / "phase1-poc-owner-decision-envelope.json"
    owner_path.write_bytes(signed_evidence.canonical(owner_envelope.model_dump(mode="json")))

    acceptance_envelope = acceptance_signer.signer.sign(
        _acceptance_payload(raw, owner_envelope, payload_updates=payload_updates)
    )
    envelope_value = acceptance_envelope.model_dump(mode="json")
    if tamper_payload:
        envelope_value["payload"]["phase1_poc_evidence_sha256"] = "0" * 64
    acceptance_path = tmp_path / "phase1-poc-acceptance-envelope.json"
    payload = signed_evidence.canonical(envelope_value)
    acceptance_path.write_bytes(payload + (b"\n" if noncanonical else b""))
    return acceptance_path, owner_path, registry_path


def test_verifier_reports_gate_qualified_but_never_physical_acceptance(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "phase1-poc-evidence.json"
    _write_evidence(path)

    assert main(_arguments(path)) == 0
    assert capsys.readouterr().out == ("phase1-poc-evidence=gate-qualified-untrusted\n")


def test_verifier_rejects_untrusted_evidence_when_acceptance_is_required(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "phase1-poc-evidence.json"
    _write_evidence(path)

    with pytest.raises(SystemExit) as raised:
        main([*_arguments(path), "--require-accepted"])

    assert raised.value.code == 70
    assert capsys.readouterr().err == "phase1-poc-evidence-rejected\n"


def test_verifier_checks_signed_hash_only_envelopes_but_keeps_acceptance_unavailable(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "phase1-poc-evidence.json"
    a05_path = tmp_path / "reachy-a05-evidence.json"
    a05_raw = _write_a05_evidence(a05_path)
    raw = _write_evidence(path, _evidence_bytes(a05_raw=a05_raw))
    acceptance_path, owner_path, registry_path = _write_signed_acceptance(
        tmp_path,
        evidence_raw=raw,
    )

    assert (
        _main(
            _acceptance_arguments(path, acceptance_path, owner_path, a05_path),
            trust_roots=_trust_roots(registry_path),
            now=NOW,
        )
        == 0
    )
    assert capsys.readouterr().out == "phase1-poc-evidence=gate-qualified-untrusted\n"

    with pytest.raises(SystemExit) as raised:
        _main(
            [
                *_acceptance_arguments(path, acceptance_path, owner_path, a05_path),
                "--require-accepted",
            ],
            trust_roots=_trust_roots(registry_path),
            now=NOW,
        )

    assert raised.value.code == 70


@pytest.mark.parametrize(
    "digest_mutation",
    (
        "registry",
        "registry_schema",
        "acceptance_schema",
        "owner_decision_schema",
    ),
)
def test_signed_acceptance_rejects_pinned_trust_root_drift(
    tmp_path: Path,
    digest_mutation: str,
) -> None:
    path = tmp_path / "phase1-poc-evidence.json"
    a05_path = tmp_path / "reachy-a05-evidence.json"
    a05_raw = _write_a05_evidence(a05_path)
    raw = _write_evidence(path, _evidence_bytes(a05_raw=a05_raw))
    acceptance_path, owner_path, registry_path = _write_signed_acceptance(
        tmp_path,
        evidence_raw=raw,
    )
    kwargs = {
        "registry_sha256": "0" * 64 if digest_mutation == "registry" else None,
        "registry_schema_sha256": "0" * 64 if digest_mutation == "registry_schema" else None,
        "acceptance_schema_sha256": "0" * 64 if digest_mutation == "acceptance_schema" else None,
        "owner_decision_schema_sha256": "0" * 64
        if digest_mutation == "owner_decision_schema"
        else None,
    }

    with pytest.raises(SystemExit) as raised:
        _main(
            _acceptance_arguments(path, acceptance_path, owner_path, a05_path),
            trust_roots=_trust_roots(registry_path, **kwargs),
            now=NOW,
        )

    assert raised.value.code == 70


def test_cli_does_not_offer_caller_supplied_registry_authority(tmp_path: Path) -> None:
    path = tmp_path / "phase1-poc-evidence.json"
    registry_path = tmp_path / "attacker-registry.json"
    _write_evidence(path)
    registry_path.write_bytes(b"{}")

    with pytest.raises(SystemExit) as raised:
        main([*_arguments(path), "--signer-registry", str(registry_path)])

    assert raised.value.code == 2


def test_public_main_does_not_accept_python_trust_root_overrides(tmp_path: Path) -> None:
    path = tmp_path / "phase1-poc-evidence.json"
    registry_path = tmp_path / "attacker-registry.json"
    _write_evidence(path)
    registry_path.write_bytes(b"{}")

    with pytest.raises(TypeError):
        main(_arguments(path), signer_registry_path=registry_path)  # type: ignore[call-arg]


@pytest.mark.parametrize(
    "mutation",
    (
        "wrong_purpose",
        "bad_signature",
        "revoked",
        "expired",
        "stale",
        "future",
        "noncanonical_envelope",
        "hash_mismatch",
        "owner_receipt_hash_mismatch",
        "active_generation",
        "a05_hash_mismatch",
        "a05_bundle_mismatch",
        "partial_a05",
    ),
)
def test_signed_acceptance_envelope_failures_are_closed(
    tmp_path: Path,
    mutation: str,
) -> None:
    if mutation == "a05_hash_mismatch":
        evidence_raw = _evidence_bytes(a05_raw=_a05_evidence_bytes())
        a05_raw = _a05_evidence_bytes(active_generation=ACTIVE_GENERATION + 1)
    else:
        a05_raw = _a05_evidence_bytes(complete=mutation != "partial_a05")
        evidence_raw = _evidence_bytes(a05_raw=a05_raw)
    path = tmp_path / "phase1-poc-evidence.json"
    a05_path = tmp_path / "reachy-a05-evidence.json"
    _write_evidence(path, evidence_raw)
    _write_a05_evidence(a05_path, a05_raw)

    signer_purpose = "security" if mutation == "wrong_purpose" else "acceptance"
    registry_mutation = mutation if mutation in {"revoked", "expired"} else None
    acceptance_path, owner_path, registry_path = _write_signed_acceptance(
        tmp_path,
        evidence_raw=evidence_raw,
        signer_purpose=signer_purpose,
        registry_mutation=registry_mutation,
        acceptance_time=(
            NOW - timedelta(days=2)
            if mutation == "stale"
            else NOW + timedelta(seconds=1)
            if mutation == "future"
            else NOW
        ),
        payload_updates=(
            {"phase1_poc_evidence_sha256": "0" * 64}
            if mutation == "hash_mismatch"
            else (
                {"owner_decision_receipt_sha256": "0" * 64}
                if mutation == "owner_receipt_hash_mismatch"
                else None
            )
        ),
        tamper_payload=mutation == "bad_signature",
        noncanonical=mutation == "noncanonical_envelope",
    )

    with pytest.raises(SystemExit) as raised:
        _main(
            _acceptance_arguments(
                path,
                acceptance_path,
                owner_path,
                a05_path,
                active_generation=8 if mutation == "active_generation" else ACTIVE_GENERATION,
                a05_bundle_sha256=(
                    "0" * 64 if mutation == "a05_bundle_mismatch" else A05_BUNDLE_SHA256
                ),
            ),
            trust_roots=_trust_roots(registry_path),
            now=NOW,
        )

    assert raised.value.code == 70


@pytest.mark.parametrize("owner_decision", ("rework", "stop"))
def test_signed_acceptance_does_not_accept_owner_rework_or_stop(
    tmp_path: Path,
    owner_decision: str,
) -> None:
    a05_path = tmp_path / "reachy-a05-evidence.json"
    a05_raw = _write_a05_evidence(a05_path)
    raw = _evidence_bytes(a05_raw=a05_raw, owner_decision=owner_decision)
    path = tmp_path / "phase1-poc-evidence.json"
    _write_evidence(path, raw)
    acceptance_path, owner_path, registry_path = _write_signed_acceptance(
        tmp_path,
        evidence_raw=raw,
    )

    with pytest.raises(SystemExit) as raised:
        _main(
            _acceptance_arguments(path, acceptance_path, owner_path, a05_path),
            trust_roots=_trust_roots(registry_path),
            now=NOW,
        )

    assert raised.value.code == 70


def test_verifier_rejects_bound_digest_mismatch(tmp_path: Path) -> None:
    path = tmp_path / "phase1-poc-evidence.json"
    _write_evidence(path)
    arguments = _arguments(path)
    arguments[-1] = "0" * 64

    with pytest.raises(SystemExit) as raised:
        main(arguments)

    assert raised.value.code == 70


def test_verifier_reports_gate_failure_without_leaking_failure_detail(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    raw = _evidence_bytes()
    document = Phase1PocEvidenceV1.model_validate_json(raw)
    turns = list(document.turn_records)
    turns[0] = turns[0].model_copy(update={"duplicate_speech_count": 1})
    raw = canonical_bytes(document.model_copy(update={"turn_records": tuple(turns)}))
    path = tmp_path / "phase1-poc-evidence.json"
    _write_evidence(path, raw)

    assert main(_arguments(path)) == 0
    assert capsys.readouterr().out == ("phase1-poc-evidence=not-qualified-untrusted\n")


def test_verifier_rejects_non_owner_only_evidence_file(tmp_path: Path) -> None:
    path = tmp_path / "phase1-poc-evidence.json"
    _write_evidence(path)
    path.chmod(0o644)

    with pytest.raises(SystemExit) as raised:
        main(_arguments(path))

    assert raised.value.code == 70


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="symlink support required")
def test_verifier_rejects_symlinked_evidence_file(tmp_path: Path) -> None:
    target = tmp_path / "phase1-poc-evidence.json"
    _write_evidence(target)
    link = tmp_path / "linked-evidence.json"
    link.symlink_to(target)

    with pytest.raises(SystemExit) as raised:
        main(_arguments(link))

    assert raised.value.code == 70


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="FIFO support required")
def test_verifier_rejects_fifo_without_opening_it(tmp_path: Path) -> None:
    path = tmp_path / "phase1-poc-evidence.fifo"
    os.mkfifo(path, mode=0o600)

    with pytest.raises(SystemExit) as raised:
        main(_arguments(path))

    assert raised.value.code == 70


def test_verifier_rejects_hardlinked_evidence_file(tmp_path: Path) -> None:
    target = tmp_path / "phase1-poc-evidence.json"
    _write_evidence(target)
    link = tmp_path / "hardlinked-evidence.json"
    os.link(target, link)

    with pytest.raises(SystemExit) as raised:
        main(_arguments(link))

    assert raised.value.code == 70


def test_verifier_rejects_oversized_evidence_before_parsing(tmp_path: Path) -> None:
    path = tmp_path / "phase1-poc-evidence.json"
    _write_evidence(path, b"x" * 262_145)

    with pytest.raises(SystemExit) as raised:
        main(_arguments(path))

    assert raised.value.code == 70
