# mypy: disable-error-code="no-untyped-def"
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from tuntun_contracts.identity import IdentityEvidence
from tuntun_core.services.identity.face_enrollment import resolve_face_consensus
from tuntun_core.services.identity.face_liveness import LivenessAcceptance

NOW = datetime(2026, 8, 27, 9, 15, tzinfo=UTC)
SUBJECT_A = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
ACCEPTED_MODEL_VERSION = "face-yunet-sface:synthetic-v1"


def attack_frame(reason: str) -> IdentityEvidence:
    return IdentityEvidence(
        modality="face",
        subject_id=SUBJECT_A,
        confidence_micros=950_000,
        quality_micros=950_000,
        liveness_accepted=False,
        model_version=f"presentation_attack:{reason}",
        observed_at=NOW,
        expires_at=NOW + timedelta(seconds=10),
    )


def test_print_screen_mask_and_injected_faces_are_not_liveness_accepted() -> None:
    for reason in ("printed_face", "screen_replay", "mask_occlusion", "injected_frame"):
        evidence = resolve_face_consensus(
            tuple(attack_frame(reason) for _ in range(5)),
            NOW,
            accepted_model_version=ACCEPTED_MODEL_VERSION,
        )
        assert evidence.subject_id is None
        assert evidence.liveness_accepted is False
        assert not hasattr(evidence, "action_authorized")


def test_acceptance_gate_requires_every_presentation_attack_receipt() -> None:
    assert not LivenessAcceptance(
        model_manifest_accepted=True,
        calibration_passed=True,
        printed_face_passed=True,
        screen_face_passed=False,
        injected_frame_passed=True,
        two_step_liveness_passed=True,
    ).accepted
    assert not LivenessAcceptance(
        model_manifest_accepted=False,
        calibration_passed=True,
        printed_face_passed=True,
        screen_face_passed=True,
        injected_frame_passed=True,
        two_step_liveness_passed=True,
    ).accepted
