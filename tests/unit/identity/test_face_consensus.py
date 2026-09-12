# mypy: disable-error-code="no-untyped-def"
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from tuntun_contracts.identity import IdentityEvidence
from tuntun_core.services.identity.face_enrollment import resolve_face_consensus

NOW = datetime(2026, 8, 27, 8, 30, tzinfo=UTC)
SUBJECT_A = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
SUBJECT_B = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
ACCEPTED_MODEL_VERSION = "face-yunet-sface:synthetic-v1"


def face(
    subject_id: UUID | None,
    *,
    modality: Literal["face", "voice"] = "face",
    confidence: int = 920_000,
    quality: int = 920_000,
    live: bool = True,
    model_version: str = "face-yunet-sface:synthetic-v1",
    observed_at: datetime = NOW,
    expires_at: datetime | None = None,
) -> IdentityEvidence:
    return IdentityEvidence(
        modality=modality,
        subject_id=subject_id,
        confidence_micros=confidence,
        quality_micros=quality,
        liveness_accepted=live,
        model_version=model_version,
        observed_at=observed_at,
        expires_at=expires_at or observed_at + timedelta(seconds=10),
    )


def assert_guest(evidence: IdentityEvidence, reason: str) -> None:
    assert evidence.subject_id is None
    assert evidence.confidence_micros == 0
    assert evidence.quality_micros == 0
    assert evidence.liveness_accepted is False
    assert evidence.expires_at == evidence.observed_at
    assert evidence.model_version == f"unaccepted:{reason}"


def test_three_of_five_consistent_frames_personalize_for_at_most_ten_seconds() -> None:
    evidence = resolve_face_consensus(
        (
            face(SUBJECT_A, confidence=920_000, quality=930_000),
            face(SUBJECT_A, confidence=910_000, quality=920_000),
            face(SUBJECT_A, confidence=900_000, quality=910_000),
            face(None, quality=600_000, live=False),
            face(None, quality=500_000, live=False),
        ),
        NOW,
        accepted_model_version=ACCEPTED_MODEL_VERSION,
    )

    assert evidence.subject_id == SUBJECT_A
    assert evidence.modality == "face"
    assert evidence.confidence_micros == 900_000
    assert evidence.quality_micros == 910_000
    assert evidence.liveness_accepted is True
    assert evidence.expires_at == NOW + timedelta(seconds=10)
    assert not hasattr(evidence, "action_authorized")


def test_consensus_requires_exactly_five_observations() -> None:
    too_few = resolve_face_consensus(
        tuple(face(SUBJECT_A) for _ in range(3)),
        NOW,
        accepted_model_version=ACCEPTED_MODEL_VERSION,
    )
    too_many = resolve_face_consensus(
        tuple(face(SUBJECT_A) for _ in range(6)),
        NOW,
        accepted_model_version=ACCEPTED_MODEL_VERSION,
    )

    assert_guest(too_few, "observation_count_not_five")
    assert_guest(too_many, "observation_count_not_five")


def test_unaccepted_liveness_resolves_to_guest() -> None:
    evidence = resolve_face_consensus(
        tuple(face(SUBJECT_A, live=False) for _ in range(5)),
        NOW,
        accepted_model_version=ACCEPTED_MODEL_VERSION,
    )

    assert_guest(evidence, "liveness_not_accepted")


def test_ambiguous_close_candidates_resolve_to_guest() -> None:
    evidence = resolve_face_consensus(
        (
            face(SUBJECT_A),
            face(SUBJECT_A, confidence=910_000),
            face(SUBJECT_A, confidence=900_000),
            face(SUBJECT_B, confidence=915_000),
            face(SUBJECT_B, confidence=905_000),
        ),
        NOW,
        accepted_model_version=ACCEPTED_MODEL_VERSION,
    )

    assert_guest(evidence, "ambiguous_candidates")


def test_no_face_multiple_face_and_low_quality_resolve_to_guest() -> None:
    no_face = resolve_face_consensus(
        tuple(face(None, quality=900_000) for _ in range(5)),
        NOW,
        accepted_model_version=ACCEPTED_MODEL_VERSION,
    )
    multiple = resolve_face_consensus(
        tuple(face(None, quality=900_000, model_version="multiple_faces") for _ in range(5)),
        NOW,
        accepted_model_version=ACCEPTED_MODEL_VERSION,
    )
    low_quality = resolve_face_consensus(
        tuple(face(SUBJECT_A, quality=699_999) for _ in range(5)),
        NOW,
        accepted_model_version=ACCEPTED_MODEL_VERSION,
    )

    assert_guest(no_face, "insufficient_consensus")
    assert_guest(multiple, "multiple_or_no_face")
    assert_guest(low_quality, "insufficient_quality")


def test_unapproved_or_mixed_face_model_versions_resolve_to_guest() -> None:
    unapproved = resolve_face_consensus(
        tuple(
            face(SUBJECT_A, model_version="blocked_owner_acceptance:face-yunet-sface")
            for _ in range(5)
        ),
        NOW,
        accepted_model_version=ACCEPTED_MODEL_VERSION,
    )
    mixed = resolve_face_consensus(
        (
            face(SUBJECT_A, model_version="face-yunet-sface:synthetic-v1"),
            face(SUBJECT_A, model_version="face-yunet-sface:synthetic-v1"),
            face(SUBJECT_A, model_version="other-face-model:v1"),
            face(SUBJECT_A, model_version="face-yunet-sface:synthetic-v1"),
            face(SUBJECT_A, model_version="face-yunet-sface:synthetic-v1"),
        ),
        NOW,
        accepted_model_version=ACCEPTED_MODEL_VERSION,
    )

    assert_guest(unapproved, "model_not_accepted")
    assert_guest(mixed, "model_not_accepted")


def test_wrong_model_on_discarded_ordinary_observations_fails_closed() -> None:
    low_quality_wrong_model = resolve_face_consensus(
        (
            face(SUBJECT_A),
            face(SUBJECT_A),
            face(SUBJECT_A),
            face(None, quality=100_000, live=False, model_version="other-face-model:v1"),
            face(None, quality=100_000, live=False),
        ),
        NOW,
        accepted_model_version=ACCEPTED_MODEL_VERSION,
    )
    no_subject_wrong_model = resolve_face_consensus(
        (
            face(SUBJECT_A),
            face(SUBJECT_A),
            face(SUBJECT_A),
            face(None, quality=900_000, live=False, model_version="other-face-model:v1"),
            face(None, quality=900_000, live=False),
        ),
        NOW,
        accepted_model_version=ACCEPTED_MODEL_VERSION,
    )

    assert_guest(low_quality_wrong_model, "model_not_accepted")
    assert_guest(no_subject_wrong_model, "model_not_accepted")


def test_forged_non_face_stale_future_or_wrong_revision_evidence_resolves_to_guest() -> None:
    non_face = resolve_face_consensus(
        tuple(face(SUBJECT_A, modality="voice") for _ in range(5)),
        NOW,
        accepted_model_version=ACCEPTED_MODEL_VERSION,
    )
    future = resolve_face_consensus(
        tuple(face(SUBJECT_A, observed_at=NOW + timedelta(milliseconds=1)) for _ in range(5)),
        NOW,
        accepted_model_version=ACCEPTED_MODEL_VERSION,
    )
    stale = resolve_face_consensus(
        tuple(face(SUBJECT_A, observed_at=NOW - timedelta(seconds=11)) for _ in range(5)),
        NOW,
        accepted_model_version=ACCEPTED_MODEL_VERSION,
    )
    expired = resolve_face_consensus(
        tuple(
            face(
                SUBJECT_A,
                observed_at=NOW - timedelta(seconds=1),
                expires_at=NOW,
            )
            for _ in range(5)
        ),
        NOW,
        accepted_model_version=ACCEPTED_MODEL_VERSION,
    )
    wrong_revision = resolve_face_consensus(
        tuple(face(SUBJECT_A, model_version="face-yunet-sface:caller-authored") for _ in range(5)),
        NOW,
        accepted_model_version="face-yunet-sface:synthetic-v1",
    )

    assert_guest(non_face, "non_face_evidence")
    assert_guest(future, "future_evidence")
    assert_guest(stale, "stale_or_expired_evidence")
    assert_guest(expired, "stale_or_expired_evidence")
    assert_guest(wrong_revision, "model_not_accepted")


def test_success_expiry_is_capped_by_matching_source_evidence_expiry() -> None:
    evidence = resolve_face_consensus(
        (
            face(SUBJECT_A, expires_at=NOW + timedelta(seconds=4)),
            face(SUBJECT_A, expires_at=NOW + timedelta(seconds=7)),
            face(SUBJECT_A, expires_at=NOW + timedelta(seconds=9)),
            face(None, expires_at=NOW + timedelta(seconds=1)),
            face(None, expires_at=NOW + timedelta(seconds=1)),
        ),
        NOW,
        accepted_model_version=ACCEPTED_MODEL_VERSION,
    )

    assert evidence.subject_id == SUBJECT_A
    assert evidence.expires_at == NOW + timedelta(seconds=4)


def test_consensus_requires_exact_accepted_model_version() -> None:
    evidence = resolve_face_consensus(
        tuple(face(SUBJECT_A) for _ in range(5)),
        NOW,
        accepted_model_version=None,  # type: ignore[arg-type]
    )

    assert_guest(evidence, "model_not_accepted")
