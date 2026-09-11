from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
from typing import Literal

import pytest
import tuntun_core.services.poc.phase1_evidence as phase1_evidence_module
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_core.services.poc.phase1_evidence import (
    PHASE1_POC_FAULT_KINDS,
    Phase1PocAcceptanceV1,
    Phase1PocEvidenceError,
    Phase1PocEvidenceV1,
    Phase1PocFaultOutcomeV1,
    Phase1PocOwnerDecisionV1,
    Phase1PocProvenanceVerifier,
    Phase1PocProviderAttemptRecordV1,
    Phase1PocProviderEvidenceV1,
    Phase1PocResourceEvidenceV1,
    Phase1PocRetentionEvidenceV1,
    Phase1PocSafetyRecordV1,
    Phase1PocSimulatedTurnRecordV1,
    Phase1PocTurnRecordV1,
    Phase1PocVerificationResult,
    render_phase1_poc_acceptance_schema,
    render_phase1_poc_evidence_schema,
    render_phase1_poc_owner_decision_schema,
    verify_phase1_poc_evidence,
)

SOURCE_COMMIT = "a" * 40
A05_SHA256 = "b" * 64
CAPABILITY_SHA256 = "c" * 64
COMMISSIONING_SHA256 = "d" * 64
RUNTIME_SHA256 = "e" * 64
WAKE_MODEL_SHA256 = "1" * 64
STOP_MODEL_SHA256 = "2" * 64
VAD_MODEL_SHA256 = "3" * 64
A05_BUNDLE_SHA256 = "4" * 64
OWNER_DECISION_RECEIPT_SHA256 = "5" * 64


def _turns() -> tuple[Phase1PocTurnRecordV1, ...]:
    languages: tuple[Literal["english", "hindi", "hinglish"], ...] = (
        ("english",) * 10 + ("hindi",) * 10 + ("hinglish",) * 10
    )
    return tuple(
        Phase1PocTurnRecordV1(
            trial_index=index,
            language=language,
            completed=True,
            language_matched=True,
            wake_ack_ms=200,
            first_audio_ms=2_500,
            duplicate_request_count=0,
            duplicate_speech_count=0,
            late_playback_count=0,
            continued_after_cancellation_count=0,
            unbounded_task_count=0,
            unbounded_queue_count=0,
        )
        for index, language in enumerate(languages, start=1)
    )


def _safety_records() -> tuple[Phase1PocSafetyRecordV1, ...]:
    return tuple(
        Phase1PocSafetyRecordV1(
            trial_index=index,
            kind="stop" if index <= 10 else "privacy",
            latency_ms=125,
            new_outbound_media_blocked=True,
            capture_stopped=True,
            playback_stopped=True,
            motion_stopped=True,
            owned_buffers_cleared=True,
            acknowledged=True,
        )
        for index in range(1, 21)
    )


def _simulated_turns() -> tuple[Phase1PocSimulatedTurnRecordV1, ...]:
    return tuple(
        Phase1PocSimulatedTurnRecordV1(
            trial_index=index,
            duplicate_request_count=0,
            duplicate_speech_count=0,
            late_playback_count=0,
            continued_after_cancellation_count=0,
            unbounded_task_count=0,
            unbounded_queue_count=0,
        )
        for index in range(1, 51)
    )


def _faults() -> tuple[Phase1PocFaultOutcomeV1, ...]:
    return tuple(
        Phase1PocFaultOutcomeV1(
            kind=kind,
            safe_local_error=True,
            no_unbounded_retry=True,
            no_duplicate_speech=True,
            no_stale_continuation=True,
            budget_reconciled=True,
        )
        for kind in PHASE1_POC_FAULT_KINDS
    )


def _provider_attempts() -> tuple[Phase1PocProviderAttemptRecordV1, ...]:
    return tuple(
        Phase1PocProviderAttemptRecordV1(
            attempt_index=index,
            reservation_sha256=f"{1_000 + index:064x}",
            disposition="settled",
            provider_receipt_sha256=f"{2_000 + index:064x}",
            reserved_cost_micro_sgd=1_000_000,
            charged_cost_micro_sgd=500_000,
            retry_count=0,
            redirect_count=0,
            route_reviewed=True,
        )
        for index in range(1, 31)
    )


def _provider(
    attempts: tuple[Phase1PocProviderAttemptRecordV1, ...] | None = None,
) -> Phase1PocProviderEvidenceV1:
    records = _provider_attempts() if attempts is None else attempts
    return Phase1PocProviderEvidenceV1(
        attempt_records=records,
        real_provider_receipt_count=sum(
            record.provider_receipt_sha256 is not None for record in records
        ),
        reserved_attempt_count=len(records),
        settled_attempt_count=sum(record.disposition == "settled" for record in records),
        released_attempt_count=sum(record.disposition == "released" for record in records),
        unreconciled_attempt_count=sum(record.disposition == "unreconciled" for record in records),
        retry_count=sum(record.retry_count for record in records),
        redirect_count=sum(record.redirect_count for record in records),
        unreviewed_route_count=sum(not record.route_reviewed for record in records),
        total_cost_micro_sgd=sum(record.charged_cost_micro_sgd for record in records),
    )


def _evidence(**updates: object) -> Phase1PocEvidenceV1:
    values: dict[str, object] = {
        "schema_version": "tuntun.phase1-poc-evidence.v1",
        "source_commit": SOURCE_COMMIT,
        "a05_evidence_sha256": A05_SHA256,
        "capability_report_sha256": CAPABILITY_SHA256,
        "commissioning_state_sha256": COMMISSIONING_SHA256,
        "runtime_inventory_sha256": RUNTIME_SHA256,
        "wake_model_receipt_sha256": WAKE_MODEL_SHA256,
        "stop_model_receipt_sha256": STOP_MODEL_SHA256,
        "vad_model_receipt_sha256": VAD_MODEL_SHA256,
        "turn_records": _turns(),
        "simulated_turn_records": _simulated_turns(),
        "safety_records": _safety_records(),
        "fault_outcomes": _faults(),
        "provider": _provider(),
        "retention": Phase1PocRetentionEvidenceV1(
            prewake_cloud_byte_count=0,
            retained_raw_audio_count=0,
            retained_transcript_count=0,
            retained_prompt_count=0,
            retained_answer_count=0,
            retained_provider_body_count=0,
            sentinel_finding_count=0,
        ),
        "resources": Phase1PocResourceEvidenceV1(
            orphan_task_count=0,
            file_descriptor_growth_count=0,
            queue_growth_count=0,
        ),
        "owner_decision": "keep",
    }
    values.update(updates)
    return Phase1PocEvidenceV1.model_validate(values)


def _acceptance_payload(
    evidence: Phase1PocEvidenceV1 | None = None,
    *,
    active_generation: int = 7,
    **updates: object,
) -> Phase1PocAcceptanceV1:
    document = _evidence() if evidence is None else evidence
    values: dict[str, object] = {
        "schema_version": "tuntun.phase1-poc-acceptance.v1",
        "verifier_version": "phase1-poc-acceptance-v1",
        "phase1_poc_evidence_sha256": sha256(canonical_bytes(document)).hexdigest(),
        "source_commit": document.source_commit,
        "a05_evidence_sha256": document.a05_evidence_sha256,
        "a05_bundle_sha256": A05_BUNDLE_SHA256,
        "capability_report_sha256": document.capability_report_sha256,
        "commissioning_state_sha256": document.commissioning_state_sha256,
        "runtime_inventory_sha256": document.runtime_inventory_sha256,
        "wake_model_receipt_sha256": document.wake_model_receipt_sha256,
        "stop_model_receipt_sha256": document.stop_model_receipt_sha256,
        "vad_model_receipt_sha256": document.vad_model_receipt_sha256,
        "provider_evidence_sha256": sha256(canonical_bytes(document.provider)).hexdigest(),
        "active_generation": active_generation,
        "owner_decision": document.owner_decision,
        "owner_decision_receipt_sha256": OWNER_DECISION_RECEIPT_SHA256,
    }
    values.update(updates)
    return Phase1PocAcceptanceV1.model_validate(values)


def _owner_decision_payload(
    evidence: Phase1PocEvidenceV1 | None = None,
    *,
    active_generation: int = 7,
    owner_decision: str = "keep",
    **updates: object,
) -> Phase1PocOwnerDecisionV1:
    document = _evidence() if evidence is None else evidence
    values: dict[str, object] = {
        "schema_version": "tuntun.phase1-poc-owner-decision.v1",
        "verifier_version": "phase1-poc-acceptance-v1",
        "phase1_poc_evidence_sha256": sha256(canonical_bytes(document)).hexdigest(),
        "active_generation": active_generation,
        "owner_decision": owner_decision,
    }
    values.update(updates)
    return Phase1PocOwnerDecisionV1.model_validate(values)


def _verify(
    evidence: Phase1PocEvidenceV1,
    *,
    require_accepted: bool = False,
) -> Phase1PocVerificationResult:
    return _verify_raw(
        canonical_bytes(evidence),
        require_accepted=require_accepted,
    )


def _verify_raw(
    raw: bytes,
    *,
    require_accepted: bool = False,
) -> Phase1PocVerificationResult:
    return verify_phase1_poc_evidence(
        raw,
        expected_source_commit=SOURCE_COMMIT,
        expected_a05_evidence_sha256=A05_SHA256,
        expected_capability_report_sha256=CAPABILITY_SHA256,
        expected_commissioning_state_sha256=COMMISSIONING_SHA256,
        expected_runtime_inventory_sha256=RUNTIME_SHA256,
        expected_wake_model_receipt_sha256=WAKE_MODEL_SHA256,
        expected_stop_model_receipt_sha256=STOP_MODEL_SHA256,
        expected_vad_model_receipt_sha256=VAD_MODEL_SHA256,
        require_accepted=require_accepted,
    )


def test_complete_physical_poc_evidence_recomputes_all_gates() -> None:
    result = _verify(_evidence())

    assert result.complete is True
    assert result.gate_qualified is True
    assert result.provenance_verified is False
    assert result.accepted is False
    assert result.completed_turn_count == 30
    assert result.language_match_counts == {"english": 10, "hindi": 10, "hinglish": 10}
    assert result.wake_ack_p95_ms == 200
    assert result.first_audio_p95_ms == 2_500
    assert result.stop_privacy_p95_ms == 125
    assert result.failures == ()


def test_matching_caller_supplied_hashes_do_not_establish_physical_provenance() -> None:
    result = _verify(_evidence())

    assert result.gate_qualified is True
    assert result.provenance_verified is False
    assert result.accepted is False
    with pytest.raises(Phase1PocEvidenceError, match="^phase1-poc-evidence-rejected$"):
        _verify(_evidence(), require_accepted=True)


def test_unsigned_core_verifier_exposes_no_public_self_attestation_sealer() -> None:
    assert not hasattr(phase1_evidence_module, "seal_phase1_poc_acceptance_payload")


def test_acceptance_payload_is_content_free_hash_only_and_binds_generation() -> None:
    payload = _acceptance_payload()
    dumped = payload.model_dump(mode="python")

    assert set(dumped) == {
        "schema_version",
        "verifier_version",
        "phase1_poc_evidence_sha256",
        "source_commit",
        "a05_evidence_sha256",
        "a05_bundle_sha256",
        "capability_report_sha256",
        "commissioning_state_sha256",
        "runtime_inventory_sha256",
        "wake_model_receipt_sha256",
        "stop_model_receipt_sha256",
        "vad_model_receipt_sha256",
        "provider_evidence_sha256",
        "active_generation",
        "owner_decision",
        "owner_decision_receipt_sha256",
    }
    assert payload.schema_version == "tuntun.phase1-poc-acceptance.v1"
    assert payload.verifier_version == "phase1-poc-acceptance-v1"
    assert payload.active_generation == 7
    assert "turn_records" not in dumped
    assert "transcript" not in json.dumps(dumped, sort_keys=True)


def test_owner_keep_decision_is_a_separate_owner_purpose_payload() -> None:
    payload = _owner_decision_payload()

    assert payload.schema_version == "tuntun.phase1-poc-owner-decision.v1"
    assert payload.verifier_version == "phase1-poc-acceptance-v1"
    assert payload.owner_decision == "keep"
    assert payload.active_generation == 7

    with pytest.raises(ValueError):
        _owner_decision_payload(owner_decision="rework")


def test_arbitrary_injected_provenance_verifier_cannot_self_attest_acceptance() -> None:
    class SelfAttestedVerifier:
        def verify_physical_evidence(self, *, canonical_evidence: bytes) -> None:
            del canonical_evidence

    verifier: Phase1PocProvenanceVerifier = SelfAttestedVerifier()

    with pytest.raises(Phase1PocEvidenceError, match="^phase1-poc-evidence-rejected$"):
        verify_phase1_poc_evidence(
            canonical_bytes(_evidence()),
            expected_source_commit=SOURCE_COMMIT,
            expected_a05_evidence_sha256=A05_SHA256,
            expected_capability_report_sha256=CAPABILITY_SHA256,
            expected_commissioning_state_sha256=COMMISSIONING_SHA256,
            expected_runtime_inventory_sha256=RUNTIME_SHA256,
            expected_wake_model_receipt_sha256=WAKE_MODEL_SHA256,
            expected_stop_model_receipt_sha256=STOP_MODEL_SHA256,
            expected_vad_model_receipt_sha256=VAD_MODEL_SHA256,
            provenance_verifier=verifier,
        )


def test_nearest_rank_p95_boundaries_are_recomputed_not_caller_supplied() -> None:
    turns = list(_turns())
    turns[28] = turns[28].model_copy(update={"wake_ack_ms": 500, "first_audio_ms": 4_000})
    turns[29] = turns[29].model_copy(update={"wake_ack_ms": 60_000, "first_audio_ms": 120_000})
    safety = list(_safety_records())
    safety[9] = safety[9].model_copy(update={"latency_ms": 250})
    safety[19] = safety[19].model_copy(update={"latency_ms": 250})

    result = _verify(_evidence(turn_records=tuple(turns), safety_records=tuple(safety)))

    assert result.wake_ack_p95_ms == 500
    assert result.first_audio_p95_ms == 4_000
    assert result.stop_privacy_p95_ms == 250
    assert result.gate_qualified is True


@pytest.mark.parametrize(
    ("mutation", "failure"),
    (
        ("completion", "turn_completion"),
        ("english_match", "language_match:english"),
        ("hindi_match", "language_match:hindi"),
        ("hinglish_match", "language_match:hinglish"),
        ("wake", "wake_ack_p95"),
        ("first_audio", "first_audio_p95"),
        ("safety_latency", "stop_privacy_p95"),
        ("safety_effect", "stop_privacy_effect"),
        ("duplicate", "duplicate_or_late_effect"),
        ("physical_unbounded", "resource_growth"),
        ("simulation_duplicate", "duplicate_or_late_effect"),
        ("simulation_unbounded", "resource_growth"),
        ("fault", "fault_matrix"),
        ("provider_reconciliation", "provider_reconciliation"),
        ("provider_retry", "provider_boundary"),
        ("provider_under_evidenced", "provider_boundary"),
        ("hard_cap", "provider_hard_cap"),
        ("retention", "retention"),
        ("resources", "resource_growth"),
    ),
)
def test_each_physical_poc_gate_fails_closed(mutation: str, failure: str) -> None:
    turns = list(_turns())
    simulated_turns = list(_simulated_turns())
    safety = list(_safety_records())
    faults = list(_faults())
    provider = _evidence().provider
    retention = _evidence().retention
    resources = _evidence().resources
    decision = "keep"
    if mutation == "completion":
        for index in range(4):
            turns[index] = turns[index].model_copy(
                update={"completed": False, "first_audio_ms": None}
            )
    elif mutation.endswith("_match"):
        language = mutation.removesuffix("_match")
        indexes = {"english": range(0, 2), "hindi": range(10, 12), "hinglish": range(20, 22)}[
            language
        ]
        for index in indexes:
            turns[index] = turns[index].model_copy(update={"language_matched": False})
    elif mutation == "wake":
        for index in range(2):
            turns[index] = turns[index].model_copy(update={"wake_ack_ms": 501})
    elif mutation == "first_audio":
        for index in range(2):
            turns[index] = turns[index].model_copy(update={"first_audio_ms": 4_001})
        decision = "rework"
    elif mutation == "safety_latency":
        for index in range(2):
            safety[index] = safety[index].model_copy(update={"latency_ms": 251})
    elif mutation == "safety_effect":
        safety[0] = safety[0].model_copy(update={"motion_stopped": False})
    elif mutation == "duplicate":
        turns[0] = turns[0].model_copy(update={"duplicate_speech_count": 1})
    elif mutation == "physical_unbounded":
        turns[0] = turns[0].model_copy(update={"unbounded_task_count": 1})
    elif mutation == "simulation_duplicate":
        simulated_turns[0] = simulated_turns[0].model_copy(update={"duplicate_request_count": 1})
    elif mutation == "simulation_unbounded":
        simulated_turns[0] = simulated_turns[0].model_copy(update={"unbounded_queue_count": 1})
    elif mutation == "fault":
        faults[0] = faults[0].model_copy(update={"budget_reconciled": False})
    elif mutation == "provider_reconciliation":
        attempts = list(provider.attempt_records)
        attempts[0] = attempts[0].model_copy(update={"charged_cost_micro_sgd": 1_000_001})
        provider = _provider(tuple(attempts))
    elif mutation == "provider_retry":
        attempts = list(provider.attempt_records)
        attempts[0] = attempts[0].model_copy(update={"retry_count": 1})
        provider = _provider(tuple(attempts))
    elif mutation == "provider_under_evidenced":
        attempts = list(provider.attempt_records)
        attempts[0] = attempts[0].model_copy(
            update={
                "disposition": "released",
                "provider_receipt_sha256": None,
                "charged_cost_micro_sgd": 0,
            }
        )
        provider = _provider(tuple(attempts))
    elif mutation == "hard_cap":
        attempts = list(provider.attempt_records)
        attempts[0] = attempts[0].model_copy(
            update={
                "reserved_cost_micro_sgd": 150_000_000,
                "charged_cost_micro_sgd": 135_500_000,
            }
        )
        provider = _provider(tuple(attempts))
    elif mutation == "retention":
        retention = retention.model_copy(update={"retained_transcript_count": 1})
    elif mutation == "resources":
        resources = resources.model_copy(update={"orphan_task_count": 1})

    result = _verify(
        _evidence(
            turn_records=tuple(turns),
            simulated_turn_records=tuple(simulated_turns),
            safety_records=tuple(safety),
            fault_outcomes=tuple(faults),
            provider=provider,
            retention=retention,
            resources=resources,
            owner_decision=decision,
        )
    )

    assert result.accepted is False
    assert failure in result.failures
    with pytest.raises(Phase1PocEvidenceError, match="^phase1-poc-evidence-rejected$"):
        _verify(
            _evidence(
                turn_records=tuple(turns),
                simulated_turn_records=tuple(simulated_turns),
                safety_records=tuple(safety),
                fault_outcomes=tuple(faults),
                provider=provider,
                retention=retention,
                resources=resources,
                owner_decision=decision,
            ),
            require_accepted=True,
        )


def test_slow_first_audio_requires_truthful_rework_decision() -> None:
    turns = tuple(turn.model_copy(update={"first_audio_ms": 4_001}) for turn in _turns())

    with pytest.raises(Phase1PocEvidenceError, match="^phase1-poc-evidence-rejected$"):
        _verify(_evidence(turn_records=turns, owner_decision="keep"))

    result = _verify(_evidence(turn_records=turns, owner_decision="rework"))
    assert result.complete is True
    assert result.accepted is False
    assert result.failures == ("first_audio_p95", "owner_decision")


def test_language_and_first_audio_gates_count_only_completed_turns() -> None:
    turns = list(_turns())
    turns[0] = turns[0].model_copy(update={"completed": False, "first_audio_ms": 120_000})
    turns[10] = turns[10].model_copy(update={"completed": False, "first_audio_ms": 120_000})

    result = _verify(_evidence(turn_records=tuple(turns)))

    assert result.completed_turn_count == 28
    assert result.language_match_counts == {"english": 9, "hindi": 9, "hinglish": 10}
    assert result.first_audio_p95_ms == 2_500
    assert result.gate_qualified is True


@pytest.mark.parametrize(("kind", "index"), (("stop", 0), ("privacy", 10)))
def test_stop_and_privacy_each_meet_their_own_p95_gate(kind: str, index: int) -> None:
    safety = list(_safety_records())
    safety[index] = safety[index].model_copy(update={"latency_ms": 251})

    result = _verify(_evidence(safety_records=tuple(safety)))

    assert result.stop_privacy_p95_ms == 251
    assert result.gate_qualified is False
    assert "stop_privacy_p95" in result.failures


def test_every_completed_turn_requires_first_spoken_audio_evidence() -> None:
    turns = list(_turns())
    turns[0] = turns[0].model_copy(update={"first_audio_ms": None})

    result = _verify(_evidence(turn_records=tuple(turns)))

    assert result.accepted is False
    assert "first_audio_p95" in result.failures


@pytest.mark.parametrize("require_accepted", (0, 1, None, "true"))
def test_require_accepted_is_an_exact_boolean(require_accepted: object) -> None:
    with pytest.raises(Phase1PocEvidenceError, match="^phase1-poc-evidence-rejected$"):
        verify_phase1_poc_evidence(
            canonical_bytes(_evidence()),
            expected_source_commit=SOURCE_COMMIT,
            expected_a05_evidence_sha256=A05_SHA256,
            expected_capability_report_sha256=CAPABILITY_SHA256,
            expected_commissioning_state_sha256=COMMISSIONING_SHA256,
            expected_runtime_inventory_sha256=RUNTIME_SHA256,
            expected_wake_model_receipt_sha256=WAKE_MODEL_SHA256,
            expected_stop_model_receipt_sha256=STOP_MODEL_SHA256,
            expected_vad_model_receipt_sha256=VAD_MODEL_SHA256,
            require_accepted=require_accepted,  # type: ignore[arg-type]
        )


@pytest.mark.parametrize(
    ("field", "wrong"),
    (
        ("expected_source_commit", "f" * 40),
        ("expected_a05_evidence_sha256", "0" * 64),
        ("expected_capability_report_sha256", "0" * 64),
        ("expected_commissioning_state_sha256", "0" * 64),
        ("expected_runtime_inventory_sha256", "0" * 64),
        ("expected_wake_model_receipt_sha256", "0" * 64),
        ("expected_stop_model_receipt_sha256", "0" * 64),
        ("expected_vad_model_receipt_sha256", "0" * 64),
    ),
)
def test_expected_trust_binding_cannot_be_substituted(field: str, wrong: str) -> None:
    kwargs = {
        "expected_source_commit": SOURCE_COMMIT,
        "expected_a05_evidence_sha256": A05_SHA256,
        "expected_capability_report_sha256": CAPABILITY_SHA256,
        "expected_commissioning_state_sha256": COMMISSIONING_SHA256,
        "expected_runtime_inventory_sha256": RUNTIME_SHA256,
        "expected_wake_model_receipt_sha256": WAKE_MODEL_SHA256,
        "expected_stop_model_receipt_sha256": STOP_MODEL_SHA256,
        "expected_vad_model_receipt_sha256": VAD_MODEL_SHA256,
        field: wrong,
    }

    with pytest.raises(Phase1PocEvidenceError, match="^phase1-poc-evidence-rejected$"):
        verify_phase1_poc_evidence(canonical_bytes(_evidence()), **kwargs)  # type: ignore[arg-type]


def test_closed_models_reject_private_content_unknown_fields_and_bool_as_int() -> None:
    base = _evidence().model_dump(mode="python")
    base["transcript"] = "private household words"
    with pytest.raises(ValueError):
        Phase1PocEvidenceV1.model_validate(base)

    turn = _turns()[0].model_dump(mode="python")
    turn["wake_ack_ms"] = True
    with pytest.raises(ValueError):
        Phase1PocTurnRecordV1.model_validate(turn)

    fault = _faults()[0].model_dump(mode="python")
    fault["note"] = "private provider body"
    with pytest.raises(ValueError):
        Phase1PocFaultOutcomeV1.model_validate(fault)


def test_verifier_rejects_partial_and_noncanonical_documents() -> None:
    raw = canonical_bytes(_evidence())
    partial = json.loads(raw)
    del partial["owner_decision"]

    with pytest.raises(Phase1PocEvidenceError, match="^phase1-poc-evidence-rejected$"):
        _verify_raw(canonical_mapping_bytes(partial))
    with pytest.raises(Phase1PocEvidenceError, match="^phase1-poc-evidence-rejected$"):
        _verify_raw(raw + b"\n")


def test_record_cardinality_order_and_duplicate_ids_are_closed() -> None:
    turns = list(_turns())
    turns[1] = turns[1].model_copy(update={"trial_index": 1})
    with pytest.raises(ValueError):
        _evidence(turn_records=tuple(turns))

    safety = list(_safety_records())
    safety[10] = safety[10].model_copy(update={"kind": "stop"})
    with pytest.raises(ValueError):
        _evidence(safety_records=tuple(safety))

    with pytest.raises(ValueError):
        _evidence(fault_outcomes=_faults()[:-1])

    simulated = list(_simulated_turns())
    simulated[1] = simulated[1].model_copy(update={"trial_index": 1})
    with pytest.raises(ValueError):
        _evidence(simulated_turn_records=tuple(simulated))


def test_provider_duplicate_reservations_and_summary_tampering_are_rejected() -> None:
    provider = _evidence().provider
    duplicate_reservation = list(provider.attempt_records)
    duplicate_reservation[1] = duplicate_reservation[1].model_copy(
        update={"reservation_sha256": duplicate_reservation[0].reservation_sha256}
    )

    with pytest.raises(ValueError):
        _provider(tuple(duplicate_reservation))

    tampered_summary = provider.model_dump(mode="python")
    tampered_summary["total_cost_micro_sgd"] = provider.total_cost_micro_sgd + 1
    with pytest.raises(ValueError):
        Phase1PocProviderEvidenceV1.model_validate(tampered_summary)


def test_committed_evidence_schema_is_generated_closed_and_current() -> None:
    rendered = render_phase1_poc_evidence_schema()
    committed = (
        Path(__file__).parents[2] / "docs/evidence/phase1-poc-evidence.schema.json"
    ).read_bytes()

    assert committed == rendered
    schema = json.loads(rendered)
    assert schema["additionalProperties"] is False
    assert schema["properties"]["schema_version"]["const"] == ("tuntun.phase1-poc-evidence.v1")
    assert schema["properties"]["turn_records"]["minItems"] == 30
    assert schema["properties"]["turn_records"]["maxItems"] == 30
    assert schema["properties"]["simulated_turn_records"]["minItems"] == 50
    assert schema["properties"]["simulated_turn_records"]["maxItems"] == 50
    assert schema["properties"]["safety_records"]["minItems"] == 20
    assert schema["properties"]["safety_records"]["maxItems"] == 20


def test_committed_acceptance_schema_is_generated_closed_hash_only_and_current() -> None:
    rendered = render_phase1_poc_acceptance_schema()
    committed = (
        Path(__file__).parents[2] / "docs/evidence/phase1-poc-acceptance.schema.json"
    ).read_bytes()

    assert committed == rendered
    schema = json.loads(rendered)
    assert schema["additionalProperties"] is False
    assert schema["properties"]["schema_version"]["const"] == ("tuntun.phase1-poc-acceptance.v1")
    assert "turn_records" not in schema["properties"]
    assert "provider_evidence_sha256" in schema["properties"]


def test_committed_owner_decision_schema_is_generated_closed_and_current() -> None:
    rendered = render_phase1_poc_owner_decision_schema()
    committed = (
        Path(__file__).parents[2] / "docs/evidence/phase1-poc-owner-decision.schema.json"
    ).read_bytes()

    assert committed == rendered
    schema = json.loads(rendered)
    assert schema["additionalProperties"] is False
    assert schema["properties"]["schema_version"]["const"] == (
        "tuntun.phase1-poc-owner-decision.v1"
    )
    assert schema["properties"]["owner_decision"]["const"] == "keep"
