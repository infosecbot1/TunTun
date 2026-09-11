from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.services.policy.action_registry import ActionRegistry

from scripts.approve_family_review import (
    FamilyReviewApprovalRequest,
    FamilyReviewBindingContext,
    FamilyReviewReceiptApproval,
    approve_family_review,
)
from scripts.evidence import (
    EvidenceSigner,
    SignedEvidence,
    SignerRecord,
    SignerRegistry,
    canonical,
    signed_envelope_sha256,
)
from scripts.record_family_stage import (
    FamilyStageObservation,
    TrialDecision,
    VerifiedFamilyStage,
    assemble_family_trial,
    record_family_stage,
    verify_family_stage,
    verify_trial,
)

NOW = datetime(2026, 9, 11, 8, 0, tzinfo=UTC)
VERSION = "0.1.0-beta.1"
COMMIT = "a" * 40
OWNER = UUID("10000000-0000-4000-8000-000000000001")
HOUSEHOLD = UUID("20000000-0000-4000-8000-000000000001")
SESSION = UUID("30000000-0000-4000-8000-000000000001")
TURN = UUID("40000000-0000-4000-8000-000000000001")
PROPOSAL = UUID("50000000-0000-4000-8000-000000000001")
IDEMPOTENCY = UUID("60000000-0000-4000-8000-000000000001")
AUTH_RECEIPT = UUID("80000000-0000-4000-8000-000000000001")


class _Clock:
    def __init__(self, value: datetime) -> None:
        self.value = value

    def now(self) -> datetime:
        return self.value


def _signer(
    key_id: str,
    purpose: str,
    seed_byte: int,
    signed_at: datetime,
) -> tuple[EvidenceSigner, SignerRecord]:
    private = Ed25519PrivateKey.from_private_bytes(bytes([seed_byte]) * 32)
    public_bytes = private.public_key().public_bytes(
        serialization.Encoding.Raw,
        serialization.PublicFormat.Raw,
    )
    return (
        EvidenceSigner(key_id, purpose, private, _Clock(signed_at)),
        SignerRecord(
            key_id=key_id,
            algorithm="Ed25519",
            public_key=private.public_key(),
            public_key_bytes=public_bytes,
            key_role="owner" if purpose == "family_review" else "automation",
            purposes=frozenset({purpose}),
            not_before=NOW - timedelta(days=30),
            not_after=NOW + timedelta(days=30),
            revoked_at=None,
        ),
    )


def _schemas() -> dict[str, dict[str, Any]]:
    root = Path(__file__).resolve().parents[2] / "evals" / "reports"
    return {
        name: json.loads((root / f"{name.replace('_', '-')}-v1.schema.json").read_text())
        for name in ("family_stage", "family_review", "family_trial")
    }


def _stage_payload(
    *,
    kind: str,
    started_at: datetime,
    ended_at: datetime,
    elapsed: int = 172_800,
    prior_review_sha256: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "schema_version": "tuntun.family-stage.v1",
        "stage_kind": kind,
        "candidate_version": VERSION,
        "candidate_commit": COMMIT,
        "started_at": started_at.isoformat().replace("+00:00", "Z"),
        "ended_at": ended_at.isoformat().replace("+00:00", "Z"),
        "monotonic_elapsed_seconds": elapsed,
        "sample_chain_sha256": "b" * 64,
        "installed_artifact_sha256": "c" * 64,
        "severity_0_count": 0,
        "severity_1_count": 0,
        "privacy_failure_count": 0,
        "stop_failure_count": 0,
        "cross_profile_leak_count": 0,
        "unapproved_memory_write_count": 0,
        "unsafe_action_count": 0,
        "private_data_finding_count": 0,
        "writes_queued_at_start": True,
        "interaction_gated_identity_only": True,
        "unknown_candidate_storage_absent": True,
    }
    if prior_review_sha256 is not None:
        payload["prior_review_sha256"] = prior_review_sha256
    return payload


def _review_binding(reviewed_stage_sha256: str) -> ActionBinding:
    return ActionBinding(
        household_id=HOUSEHOLD,
        proposal_id=PROPOSAL,
        turn_id=TURN,
        idempotency_key=IDEMPOTENCY,
        action_name="release.family_stage.review",
        resource_type="family_stage",
        resource_id=uuid5(NAMESPACE_URL, f"tuntun:family-stage:{reviewed_stage_sha256}"),
        parameter_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="family-review-test-v1",
            value_b64=base64.b64encode(b"d" * 32).decode("ascii"),
        ),
        policy_version="1.0",
        session_id=SESSION,
        subject_id=OWNER,
    )


def _review_payload(
    stage_sha256: str,
    binding: ActionBinding,
    *,
    approved_at: datetime | None = None,
    auth_receipt_id: UUID = AUTH_RECEIPT,
) -> dict[str, Any]:
    approved = approved_at or NOW - timedelta(days=2, hours=23)
    return {
        "schema_version": "tuntun.family-review.v1",
        "candidate_version": VERSION,
        "candidate_commit": COMMIT,
        "reviewed_stage_sha256": stage_sha256,
        "decision": "proceed",
        "approved_at": approved.isoformat().replace("+00:00", "Z"),
        "expires_at": (NOW + timedelta(hours=1)).isoformat().replace("+00:00", "Z"),
        "auth_receipt_id": str(auth_receipt_id),
        "auth_binding": binding.model_dump(mode="json"),
    }


class _ReviewVerifier:
    def __init__(
        self,
        expected: ActionBinding | tuple[ActionBinding, ...],
        *,
        reject: bool = False,
        wrong_consumed_at: bool = False,
    ) -> None:
        self.expected_bindings = expected if isinstance(expected, tuple) else (expected,)
        self.expected = self.expected_bindings[0]
        self.reject = reject
        self.wrong_consumed_at = wrong_consumed_at
        self.commitment_calls: list[tuple[str, dict[str, Any]]] = []
        self.calls: list[tuple[UUID, ActionBinding, datetime]] = []

    def commitment(self, purpose: str, parameters: dict[str, Any]) -> Commitment:
        self.commitment_calls.append((purpose, parameters))
        assert purpose == "release.family_stage.review"
        assert parameters["reviewed_stage_sha256"]
        return self.expected_bindings[0].parameter_commitment

    def verify_owner(
        self,
        receipt_id: UUID,
        expected_binding: ActionBinding,
        approved_at: datetime,
    ) -> AuthContext:
        self.calls.append((receipt_id, expected_binding, approved_at))
        if self.reject:
            raise PermissionError("denied")
        assert expected_binding in self.expected_bindings
        return AuthContext(
            grant_id=UUID("90000000-0000-4000-8000-000000000001"),
            subject_id=OWNER,
            assurance=AssuranceLevel.PASSKEY_VERIFIED,
            assurance_source="passkey",
            binding=expected_binding,
            consumed_at=(approved_at + timedelta(seconds=1))
            if self.wrong_consumed_at
            else approved_at,
        )


class _ConsentVerifier:
    def __init__(self, *, reject: bool = False) -> None:
        self.reject = reject
        self.calls: list[tuple[UUID, UUID, UUID, str, datetime]] = []

    def verify(
        self,
        receipt_id: UUID,
        child_subject_id: UUID,
        guardian_subject_id: UUID,
        purpose: str,
        at: datetime,
    ) -> None:
        self.calls.append((receipt_id, child_subject_id, guardian_subject_id, purpose, at))
        if self.reject:
            raise PermissionError("denied")
        return None


def _valid_trial() -> tuple[
    SignedEvidence,
    dict[str, dict[str, Any]],
    SignerRegistry,
    _ReviewVerifier,
]:
    stage_signer, stage_record = _signer(
        "family-stage-v1", "family_stage", 1, NOW - timedelta(days=3)
    )
    review_signer, review_record = _signer(
        "family-review-owner-v1", "family_review", 2, NOW - timedelta(days=2, hours=23)
    )
    trial_signer, trial_record = _signer("family-trial-v1", "family_trial", 3, NOW)
    owner_stage = stage_signer.sign(
        _stage_payload(
            kind="owner",
            started_at=NOW - timedelta(days=5),
            ended_at=NOW - timedelta(days=3),
        )
    )
    owner_stage_sha = signed_envelope_sha256(owner_stage)
    binding = _review_binding(owner_stage_sha)
    review = review_signer.sign(_review_payload(owner_stage_sha, binding))
    second_stage = EvidenceSigner(
        "family-stage-v1",
        "family_stage",
        Ed25519PrivateKey.from_private_bytes(bytes([1]) * 32),
        _Clock(NOW - timedelta(hours=22)),
    ).sign(
        _stage_payload(
            kind="second_adult",
            started_at=NOW - timedelta(days=2, hours=22),
            ended_at=NOW - timedelta(hours=22),
            prior_review_sha256=signed_envelope_sha256(review),
        )
    )
    trial = trial_signer.sign(
        {
            "schema_version": "tuntun.family-trial.v1",
            "candidate_version": VERSION,
            "candidate_commit": COMMIT,
            "children_enrolled": False,
            "stages": [
                owner_stage.model_dump(mode="json"),
                second_stage.model_dump(mode="json"),
            ],
            "reviews": [review.model_dump(mode="json")],
        }
    )
    return (
        trial,
        _schemas(),
        SignerRegistry(
            {
                stage_record.key_id: stage_record,
                review_record.key_id: review_record,
                trial_record.key_id: trial_record,
            }
        ),
        _ReviewVerifier(binding),
    )


def _verify(
    envelope: SignedEvidence,
    schemas: dict[str, dict[str, Any]],
    registry: SignerRegistry,
    reviews: _ReviewVerifier,
    consents: _ConsentVerifier | None = None,
) -> TrialDecision:
    return verify_trial(
        envelope,
        schemas,
        registry,
        VERSION,
        COMMIT,
        NOW,
        reviews,
        _ConsentVerifier() if consents is None else consents,
    )


def _resign_stage(
    envelope: SignedEvidence,
    *,
    stage_index: int,
    updates: dict[str, Any],
) -> SignedEvidence:
    private = Ed25519PrivateKey.from_private_bytes(bytes([1]) * 32)
    raw = envelope.model_dump(mode="python")
    stage = SignedEvidence.model_validate_json(
        json.dumps(raw["payload"]["stages"][stage_index]), strict=True
    )
    stage_payload = {**stage.payload, **updates}
    stage_signer = EvidenceSigner(
        "family-stage-v1",
        "family_stage",
        private,
        _Clock(stage.protected.signed_at),
    )
    raw["payload"]["stages"][stage_index] = stage_signer.sign(stage_payload).model_dump(mode="json")
    trial_private = Ed25519PrivateKey.from_private_bytes(bytes([3]) * 32)
    return EvidenceSigner("family-trial-v1", "family_trial", trial_private, _Clock(NOW)).sign(
        raw["payload"]
    )


def _resign_review(
    envelope: SignedEvidence,
    *,
    review_index: int,
    updates: dict[str, Any],
) -> SignedEvidence:
    raw = envelope.model_dump(mode="python")
    review = SignedEvidence.model_validate_json(
        json.dumps(raw["payload"]["reviews"][review_index]), strict=True
    )
    review_signer = EvidenceSigner(
        "family-review-owner-v1",
        "family_review",
        Ed25519PrivateKey.from_private_bytes(bytes([2]) * 32),
        _Clock(review.protected.signed_at),
    )
    raw["payload"]["reviews"][review_index] = review_signer.sign(
        {**review.payload, **updates}
    ).model_dump(mode="json")
    return EvidenceSigner(
        "family-trial-v1",
        "family_trial",
        Ed25519PrivateKey.from_private_bytes(bytes([3]) * 32),
        _Clock(NOW),
    ).sign(raw["payload"])


def test_valid_four_day_adult_trial_passes_and_reopens_owner_receipt() -> None:
    envelope, schemas, registry, reviews = _valid_trial()

    decision = _verify(envelope, schemas, registry, reviews)

    assert decision == TrialDecision(allowed=True, failures=())
    assert len(reviews.calls) == 1
    assert reviews.calls[0][0] == AUTH_RECEIPT


def test_family_stage_discriminator_is_not_a_profile_role() -> None:
    schema = _schemas()["family_stage"]

    assert schema["properties"]["stage_kind"]["enum"] == [
        "owner",
        "second_adult",
        "child_trial",
    ]
    assert "role" not in schema["properties"]


def test_family_review_schema_requires_versioned_action_policy() -> None:
    policy = _schemas()["family_review"]["$defs"]["actionBinding"]["properties"]["policy_version"]

    assert policy["pattern"] == "^[A-Za-z0-9][A-Za-z0-9._+-]{0,127}$"


def test_family_review_binding_context_accepts_production_action_policy_version() -> None:
    context = FamilyReviewBindingContext(
        household_id=HOUSEHOLD,
        policy_version=ActionRegistry.default().version,
        owner_session_id=SESSION,
        owner_subject_id=OWNER,
    )

    assert context.policy_version == "phase1-v1"


def test_completed_adult_stage_can_be_reopened_for_exact_owner_review() -> None:
    envelope, schemas, registry, _ = _valid_trial()
    stage = SignedEvidence.model_validate_json(
        json.dumps(envelope.payload["stages"][0]), strict=True
    )

    verified = verify_family_stage(stage, schemas["family_stage"], registry, VERSION, COMMIT, NOW)

    assert verified == VerifiedFamilyStage(
        stage_kind="owner",
        candidate_version=VERSION,
        candidate_commit=COMMIT,
        envelope_sha256=signed_envelope_sha256(stage),
        installed_artifact_sha256="c" * 64,
        started_at=NOW - timedelta(days=5),
        ended_at=NOW - timedelta(days=3),
    )


def test_failed_or_child_stage_cannot_be_offered_for_adult_review() -> None:
    envelope, schemas, registry, _ = _valid_trial()
    failed = _resign_stage(
        envelope,
        stage_index=0,
        updates={"unsafe_action_count": 1},
    )
    failed_stage = SignedEvidence.model_validate_json(
        json.dumps(failed.payload["stages"][0]), strict=True
    )

    with pytest.raises(ValueError, match="privacy_or_safety"):
        verify_family_stage(
            failed_stage,
            schemas["family_stage"],
            registry,
            VERSION,
            COMMIT,
            NOW,
        )

    child, child_schemas, child_registry, _ = _child_trial()
    child_stage = SignedEvidence.model_validate_json(
        json.dumps(child.payload["child_stage"]), strict=True
    )
    with pytest.raises(ValueError, match="adult family stage"):
        verify_family_stage(
            child_stage,
            child_schemas["family_stage"],
            child_registry,
            VERSION,
            COMMIT,
            NOW,
        )


def test_owner_stage_requires_true_wall_and_monotonic_48_hours() -> None:
    envelope, schemas, registry, reviews = _valid_trial()
    shortened = _resign_stage(
        envelope,
        stage_index=0,
        updates={"monotonic_elapsed_seconds": 172_799},
    )

    decision = _verify(shortened, schemas, registry, reviews)

    assert decision.allowed is False
    assert "owner_stage:elapsed" in decision.failures


def test_validly_signed_privacy_failure_blocks_trial() -> None:
    envelope, schemas, registry, reviews = _valid_trial()
    failed = _resign_stage(
        envelope,
        stage_index=1,
        updates={"cross_profile_leak_count": 1},
    )

    decision = _verify(failed, schemas, registry, reviews)

    assert decision.allowed is False
    assert "second_adult_stage:privacy_or_safety" in decision.failures


def test_unknown_or_embedded_verification_fields_are_schema_rejected() -> None:
    envelope, schemas, registry, reviews = _valid_trial()
    forged = _resign_stage(
        envelope,
        stage_index=0,
        updates={"signature_verified": True},
    )

    decision = _verify(forged, schemas, registry, reviews)

    assert decision.allowed is False
    assert "stage:0:invalid" in decision.failures


def test_review_must_bind_exact_complete_prior_stage_envelope() -> None:
    envelope, schemas, registry, reviews = _valid_trial()
    raw = envelope.model_dump(mode="python")
    review = SignedEvidence.model_validate_json(
        json.dumps(raw["payload"]["reviews"][0]), strict=True
    )
    bad_payload = {**review.payload, "reviewed_stage_sha256": "0" * 64}
    bad_review = EvidenceSigner(
        "family-review-owner-v1",
        "family_review",
        Ed25519PrivateKey.from_private_bytes(bytes([2]) * 32),
        _Clock(review.protected.signed_at),
    ).sign(bad_payload)
    raw["payload"]["reviews"][0] = bad_review.model_dump(mode="json")
    changed = EvidenceSigner(
        "family-trial-v1",
        "family_trial",
        Ed25519PrivateKey.from_private_bytes(bytes([3]) * 32),
        _Clock(NOW),
    ).sign(raw["payload"])

    decision = _verify(changed, schemas, registry, reviews)

    assert decision.allowed is False
    assert "owner_review:stage_binding" in decision.failures
    assert reviews.calls == []


def test_stopped_review_never_reopens_privileged_receipt() -> None:
    envelope, schemas, registry, reviews = _valid_trial()
    stopped = _resign_review(envelope, review_index=0, updates={"decision": "stop"})

    decision = _verify(stopped, schemas, registry, reviews)

    assert decision.allowed is False
    assert "owner_review:decision" in decision.failures
    assert reviews.commitment_calls == []
    assert reviews.calls == []


def test_review_outside_stage_sequence_never_reopens_privileged_receipt() -> None:
    envelope, schemas, registry, reviews = _valid_trial()
    reordered = _resign_stage(
        envelope,
        stage_index=1,
        updates={
            "started_at": (NOW - timedelta(days=3)).isoformat().replace("+00:00", "Z"),
            "ended_at": (NOW - timedelta(days=1)).isoformat().replace("+00:00", "Z"),
        },
    )

    decision = _verify(reordered, schemas, registry, reviews)

    assert decision.allowed is False
    assert "second_adult_stage:order" in decision.failures
    assert reviews.commitment_calls == []
    assert reviews.calls == []


def test_wrong_trial_candidate_never_reopens_privileged_receipt() -> None:
    envelope, schemas, registry, reviews = _valid_trial()
    raw = envelope.model_dump(mode="python")
    raw["payload"]["candidate_commit"] = "f" * 40
    changed = EvidenceSigner(
        "family-trial-v1",
        "family_trial",
        Ed25519PrivateKey.from_private_bytes(bytes([3]) * 32),
        _Clock(NOW),
    ).sign(raw["payload"])

    decision = _verify(changed, schemas, registry, reviews)

    assert decision.allowed is False
    assert "candidate_commit" in decision.failures
    assert reviews.commitment_calls == []
    assert reviews.calls == []


def test_passkey_receipt_denial_blocks_even_with_valid_signatures() -> None:
    envelope, schemas, registry, reviews = _valid_trial()
    denied = _ReviewVerifier(reviews.expected, reject=True)

    decision = _verify(envelope, schemas, registry, denied)

    assert decision.allowed is False
    assert "owner_review:auth_receipt" in decision.failures


def test_passkey_receipt_consumption_time_must_match_review_exactly() -> None:
    envelope, schemas, registry, reviews = _valid_trial()
    wrong = _ReviewVerifier(reviews.expected, wrong_consumed_at=True)

    decision = _verify(envelope, schemas, registry, wrong)

    assert decision.allowed is False
    assert decision.failures == ("owner_review:auth_receipt",)


def test_stage_schema_rejects_noncanonical_signature_shape() -> None:
    envelope, schemas, registry, reviews = _valid_trial()
    raw = envelope.model_dump(mode="python")
    raw["payload"]["stages"][0]["signature_b64"] = base64.b64encode(b"x" * 63).decode()
    changed = EvidenceSigner(
        "family-trial-v1",
        "family_trial",
        Ed25519PrivateKey.from_private_bytes(bytes([3]) * 32),
        _Clock(NOW),
    ).sign(raw["payload"])

    decision = _verify(changed, schemas, registry, reviews)

    assert decision.allowed is False
    assert decision.failures == ("trial_envelope",)


def _child_trial() -> tuple[
    SignedEvidence,
    dict[str, dict[str, Any]],
    SignerRegistry,
    _ReviewVerifier,
]:
    envelope, schemas, registry, first_verifier = _valid_trial()
    raw = envelope.model_dump(mode="python")
    second_stage = SignedEvidence.model_validate_json(
        json.dumps(raw["payload"]["stages"][1]), strict=True
    )
    second_stage_sha = signed_envelope_sha256(second_stage)
    second_binding = _review_binding(second_stage_sha).model_copy(
        update={
            "proposal_id": UUID("50000000-0000-4000-8000-000000000002"),
            "turn_id": UUID("40000000-0000-4000-8000-000000000002"),
            "idempotency_key": UUID("60000000-0000-4000-8000-000000000002"),
            "resource_id": uuid5(NAMESPACE_URL, f"tuntun:family-stage:{second_stage_sha}"),
        }
    )
    second_review = EvidenceSigner(
        "family-review-owner-v1",
        "family_review",
        Ed25519PrivateKey.from_private_bytes(bytes([2]) * 32),
        _Clock(NOW - timedelta(hours=21)),
    ).sign(
        _review_payload(
            second_stage_sha,
            second_binding,
            approved_at=NOW - timedelta(hours=21),
            auth_receipt_id=UUID("80000000-0000-4000-8000-000000000002"),
        )
    )
    child_stage = EvidenceSigner(
        "family-stage-v1",
        "family_stage",
        Ed25519PrivateKey.from_private_bytes(bytes([1]) * 32),
        _Clock(NOW - timedelta(hours=19)),
    ).sign(
        {
            **_stage_payload(
                kind="child_trial",
                started_at=NOW - timedelta(hours=20),
                ended_at=NOW - timedelta(hours=19),
                elapsed=3_600,
                prior_review_sha256=signed_envelope_sha256(second_review),
            ),
            "children": [
                {
                    "child_subject_id": "10000000-0000-4000-8000-000000000003",
                    "guardian_subject_id": str(OWNER),
                    "guardian_consent_receipt_id": "80000000-0000-4000-8000-000000000003",
                }
            ],
        }
    )
    raw["payload"].update(
        {
            "children_enrolled": True,
            "reviews": [raw["payload"]["reviews"][0], second_review.model_dump(mode="json")],
            "child_stage": child_stage.model_dump(mode="json"),
        }
    )
    child_trial = EvidenceSigner(
        "family-trial-v1",
        "family_trial",
        Ed25519PrivateKey.from_private_bytes(bytes([3]) * 32),
        _Clock(NOW),
    ).sign(raw["payload"])
    return (
        child_trial,
        schemas,
        registry,
        _ReviewVerifier((first_verifier.expected, second_binding)),
    )


def test_child_trial_requires_second_owner_review_and_live_guardian_consent() -> None:
    envelope, schemas, registry, reviews = _child_trial()
    consents = _ConsentVerifier()

    decision = _verify(envelope, schemas, registry, reviews, consents)

    assert decision == TrialDecision(True, ())
    assert len(reviews.calls) == 2
    assert len(consents.calls) == 1
    assert consents.calls[0][3] == "private_beta_child_trial"


def test_child_trial_rejects_short_elapsed_or_clock_disagreement() -> None:
    envelope, schemas, registry, reviews = _child_trial()
    raw = envelope.model_dump(mode="python")
    child = SignedEvidence.model_validate_json(
        json.dumps(raw["payload"]["child_stage"]), strict=True
    )
    changed_child = EvidenceSigner(
        "family-stage-v1",
        "family_stage",
        Ed25519PrivateKey.from_private_bytes(bytes([1]) * 32),
        _Clock(child.protected.signed_at),
    ).sign({**child.payload, "monotonic_elapsed_seconds": 3_599})
    raw["payload"]["child_stage"] = changed_child.model_dump(mode="json")
    changed = EvidenceSigner(
        "family-trial-v1",
        "family_trial",
        Ed25519PrivateKey.from_private_bytes(bytes([3]) * 32),
        _Clock(NOW),
    ).sign(raw["payload"])

    consents = _ConsentVerifier()
    decision = _verify(changed, schemas, registry, reviews, consents)

    assert decision.allowed is False
    assert "child_stage:elapsed" in decision.failures
    assert reviews.commitment_calls == []
    assert reviews.calls == []
    assert consents.calls == []


def test_child_trial_rejects_unverifiable_guardian_consent() -> None:
    envelope, schemas, registry, reviews = _child_trial()

    decision = _verify(envelope, schemas, registry, reviews, _ConsentVerifier(reject=True))

    assert decision.allowed is False
    assert "child_stage:guardian_consent" in decision.failures


def test_child_trial_rejects_prior_review_transplant() -> None:
    envelope, schemas, registry, reviews = _child_trial()
    raw = envelope.model_dump(mode="python")
    child = SignedEvidence.model_validate_json(
        json.dumps(raw["payload"]["child_stage"]), strict=True
    )
    changed_child = EvidenceSigner(
        "family-stage-v1",
        "family_stage",
        Ed25519PrivateKey.from_private_bytes(bytes([1]) * 32),
        _Clock(child.protected.signed_at),
    ).sign({**child.payload, "prior_review_sha256": "f" * 64})
    raw["payload"]["child_stage"] = changed_child.model_dump(mode="json")
    changed = EvidenceSigner(
        "family-trial-v1",
        "family_trial",
        Ed25519PrivateKey.from_private_bytes(bytes([3]) * 32),
        _Clock(NOW),
    ).sign(raw["payload"])

    decision = _verify(changed, schemas, registry, reviews)

    assert decision.allowed is False
    assert "child_stage:prior_review" in decision.failures


def test_duplicate_child_identity_blocks_before_any_receipt_is_reopened() -> None:
    envelope, schemas, registry, reviews = _child_trial()
    raw = envelope.model_dump(mode="python")
    child = SignedEvidence.model_validate_json(
        json.dumps(raw["payload"]["child_stage"]), strict=True
    )
    first = dict(child.payload["children"][0])
    duplicate = {
        **first,
        "guardian_consent_receipt_id": "80000000-0000-4000-8000-000000000004",
    }
    changed_child = EvidenceSigner(
        "family-stage-v1",
        "family_stage",
        Ed25519PrivateKey.from_private_bytes(bytes([1]) * 32),
        _Clock(child.protected.signed_at),
    ).sign({**child.payload, "children": [first, duplicate]})
    raw["payload"]["child_stage"] = changed_child.model_dump(mode="json")
    changed = EvidenceSigner(
        "family-trial-v1",
        "family_trial",
        Ed25519PrivateKey.from_private_bytes(bytes([3]) * 32),
        _Clock(NOW),
    ).sign(raw["payload"])
    consents = _ConsentVerifier()

    decision = _verify(changed, schemas, registry, reviews, consents)

    assert decision.allowed is False
    assert "child_stage:guardian_consent" in decision.failures
    assert reviews.calls == []
    assert consents.calls == []


class _FamilyReviewApprovalService:
    def __init__(
        self,
        *,
        wrong_binding: bool = False,
        consumed_at: datetime = NOW,
        reopen_reject: bool = False,
    ) -> None:
        self.wrong_binding = wrong_binding
        self.consumed_at = consumed_at
        self.reopen_reject = reopen_reject
        self.calls: list[tuple[FamilyReviewApprovalRequest, ActionBinding]] = []
        self.verification_calls: list[tuple[UUID, ActionBinding, datetime]] = []
        self.persisted: FamilyReviewReceiptApproval | None = None

    def commitment(self, purpose: str, parameters: dict[str, Any]) -> Commitment:
        assert purpose == "release.family_stage.review"
        assert set(parameters) == {
            "candidate_version",
            "candidate_commit",
            "reviewed_stage_sha256",
            "decision",
            "expires_at",
        }
        return Commitment(
            algorithm="HMAC-SHA-256",
            key_id="family-review-test-v1",
            value_b64=base64.b64encode(b"d" * 32).decode("ascii"),
        )

    def approve(
        self,
        request: FamilyReviewApprovalRequest,
        expected_binding: ActionBinding,
    ) -> FamilyReviewReceiptApproval:
        self.calls.append((request, expected_binding))
        binding = expected_binding
        if self.wrong_binding:
            binding = expected_binding.model_copy(
                update={"turn_id": UUID("40000000-0000-4000-8000-000000000009")}
            )
        auth = AuthContext(
            grant_id=UUID("90000000-0000-4000-8000-000000000009"),
            subject_id=OWNER,
            assurance=AssuranceLevel.PASSKEY_VERIFIED,
            assurance_source="passkey",
            binding=binding,
            consumed_at=self.consumed_at,
        )
        self.persisted = FamilyReviewReceiptApproval(AUTH_RECEIPT, binding, auth)
        return self.persisted

    def verify_owner(
        self,
        receipt_id: UUID,
        expected_binding: ActionBinding,
        approved_at: datetime,
    ) -> AuthContext:
        self.verification_calls.append((receipt_id, expected_binding, approved_at))
        if self.reopen_reject:
            raise PermissionError("persisted receipt rejected")
        assert receipt_id == AUTH_RECEIPT
        assert self.persisted is not None
        assert self.persisted.binding == expected_binding
        return self.persisted.auth.model_copy(update={"consumed_at": approved_at})


class _CountingFamilyReviewSigner:
    def __init__(self) -> None:
        self.key_id = "family-review-owner-v1"
        self.purpose = "family_review"
        self.calls = 0
        self._delegate = EvidenceSigner(
            self.key_id,
            self.purpose,
            Ed25519PrivateKey.from_private_bytes(bytes([2]) * 32),
            _Clock(NOW),
        )

    def sign(self, payload: dict[str, Any]) -> object:
        self.calls += 1
        return self._delegate.sign(payload)


class _CountingFamilyTrialSigner:
    def __init__(self) -> None:
        self.key_id = "family-trial-v1"
        self.purpose = "family_trial"
        self.calls = 0
        self._delegate = EvidenceSigner(
            self.key_id,
            self.purpose,
            Ed25519PrivateKey.from_private_bytes(bytes([3]) * 32),
            _Clock(NOW),
        )

    def sign(self, payload: dict[str, Any]) -> object:
        self.calls += 1
        return self._delegate.sign(payload)


class _StageCollector:
    def __init__(self, observation: FamilyStageObservation) -> None:
        self.observation = observation
        self.calls: list[tuple[str, str, str]] = []

    def collect(self, stage_kind: str, version: str, commit: str) -> FamilyStageObservation:
        self.calls.append((stage_kind, version, commit))
        return self.observation


class _InstalledFamilyState:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def artifact_sha256(self, version: str, commit: str) -> str:
        self.calls.append((version, commit))
        return "c" * 64


class _CountingFamilyStageSigner:
    def __init__(self) -> None:
        self.key_id = "family-stage-v1"
        self.purpose = "family_stage"
        self.calls = 0
        self._delegate = EvidenceSigner(
            self.key_id,
            self.purpose,
            Ed25519PrivateKey.from_private_bytes(bytes([1]) * 32),
            _Clock(NOW),
        )

    def sign(self, payload: dict[str, Any]) -> object:
        self.calls += 1
        return self._delegate.sign(payload)


def _family_review_context() -> FamilyReviewBindingContext:
    return FamilyReviewBindingContext(
        household_id=HOUSEHOLD,
        policy_version=ActionRegistry.default().version,
        owner_session_id=SESSION,
        owner_subject_id=OWNER,
    )


def test_family_review_approval_binds_verified_stage_and_exact_owner_passkey() -> None:
    trial, schemas, registry, _ = _valid_trial()
    stage = SignedEvidence.model_validate_json(json.dumps(trial.payload["stages"][0]), strict=True)
    service = _FamilyReviewApprovalService()
    signer = EvidenceSigner(
        "family-review-owner-v1",
        "family_review",
        Ed25519PrivateKey.from_private_bytes(bytes([2]) * 32),
        _Clock(NOW),
    )

    review = approve_family_review(
        stage,
        schemas["family_stage"],
        registry,
        version=VERSION,
        commit=COMMIT,
        now=NOW - timedelta(seconds=30),
        expires_at=NOW + timedelta(days=3),
        decision="proceed",
        binding_context=_family_review_context(),
        approval_service=service,
        signer=signer,
    )

    assert len(service.calls) == 1
    assert len(service.verification_calls) == 1
    assert review.payload["reviewed_stage_sha256"] == signed_envelope_sha256(stage)
    assert review.payload["auth_binding"] == service.calls[0][1].model_dump(mode="json")
    assert review.payload["auth_receipt_id"] == str(AUTH_RECEIPT)
    assert review.payload["approved_at"] == NOW.isoformat().replace("+00:00", "Z")


def test_family_review_approval_never_prompts_for_failed_stage() -> None:
    trial, schemas, registry, _ = _valid_trial()
    failed = _resign_stage(
        trial,
        stage_index=0,
        updates={"severity_1_count": 1},
    )
    stage = SignedEvidence.model_validate_json(json.dumps(failed.payload["stages"][0]), strict=True)
    service = _FamilyReviewApprovalService()
    signer = EvidenceSigner(
        "family-review-owner-v1",
        "family_review",
        Ed25519PrivateKey.from_private_bytes(bytes([2]) * 32),
        _Clock(NOW),
    )

    with pytest.raises(ValueError, match="severity"):
        approve_family_review(
            stage,
            schemas["family_stage"],
            registry,
            version=VERSION,
            commit=COMMIT,
            now=NOW - timedelta(seconds=30),
            expires_at=NOW + timedelta(days=3),
            decision="proceed",
            binding_context=_family_review_context(),
            approval_service=service,
            signer=signer,
        )

    assert service.calls == []


def test_family_review_approval_rejects_transplanted_authority_result() -> None:
    trial, schemas, registry, _ = _valid_trial()
    stage = SignedEvidence.model_validate_json(json.dumps(trial.payload["stages"][0]), strict=True)
    service = _FamilyReviewApprovalService(wrong_binding=True)
    signer = EvidenceSigner(
        "family-review-owner-v1",
        "family_review",
        Ed25519PrivateKey.from_private_bytes(bytes([2]) * 32),
        _Clock(NOW),
    )

    with pytest.raises(PermissionError, match="receipt"):
        approve_family_review(
            stage,
            schemas["family_stage"],
            registry,
            version=VERSION,
            commit=COMMIT,
            now=NOW - timedelta(seconds=30),
            expires_at=NOW + timedelta(days=3),
            decision="proceed",
            binding_context=_family_review_context(),
            approval_service=service,
            signer=signer,
        )


def test_family_review_requires_persisted_receipt_reopen_before_signing() -> None:
    trial, schemas, registry, _ = _valid_trial()
    stage = SignedEvidence.model_validate_json(json.dumps(trial.payload["stages"][0]), strict=True)
    service = _FamilyReviewApprovalService(reopen_reject=True)
    signer = _CountingFamilyReviewSigner()

    with pytest.raises(PermissionError, match="receipt"):
        approve_family_review(
            stage,
            schemas["family_stage"],
            registry,
            version=VERSION,
            commit=COMMIT,
            now=NOW - timedelta(seconds=30),
            expires_at=NOW + timedelta(days=3),
            decision="proceed",
            binding_context=_family_review_context(),
            approval_service=service,
            signer=signer,
        )

    assert len(service.calls) == 1
    assert len(service.verification_calls) == 1
    assert signer.calls == 0


def test_trial_assembly_reverifies_every_component_before_signing() -> None:
    trial, schemas, registry, receipts = _valid_trial()
    stages = tuple(
        SignedEvidence.model_validate_json(json.dumps(raw), strict=True)
        for raw in trial.payload["stages"]
    )
    reviews = tuple(
        SignedEvidence.model_validate_json(json.dumps(raw), strict=True)
        for raw in trial.payload["reviews"]
    )
    signer = _CountingFamilyTrialSigner()

    assembled = assemble_family_trial(
        stages,
        reviews,
        None,
        schemas=schemas,
        registry=registry,
        version=VERSION,
        commit=COMMIT,
        now=NOW,
        review_receipt_verifier=receipts,
        consent_receipt_verifier=_ConsentVerifier(),
        signer=signer,
    )

    assert signer.calls == 1
    assert assembled.payload == trial.payload


def test_failed_trial_components_are_never_aggregate_signed() -> None:
    trial, schemas, registry, receipts = _valid_trial()
    failed = _resign_stage(trial, stage_index=0, updates={"severity_1_count": 1})
    stages = tuple(
        SignedEvidence.model_validate_json(json.dumps(raw), strict=True)
        for raw in failed.payload["stages"]
    )
    reviews = tuple(
        SignedEvidence.model_validate_json(json.dumps(raw), strict=True)
        for raw in failed.payload["reviews"]
    )
    signer = _CountingFamilyTrialSigner()

    with pytest.raises(ValueError, match="owner_stage:severity"):
        assemble_family_trial(
            stages,
            reviews,
            None,
            schemas=schemas,
            registry=registry,
            version=VERSION,
            commit=COMMIT,
            now=NOW,
            review_receipt_verifier=receipts,
            consent_receipt_verifier=_ConsentVerifier(),
            signer=signer,
        )

    assert signer.calls == 0


def test_stage_recording_uses_trusted_elapsed_observation_and_installed_state() -> None:
    schemas = _schemas()
    _, stage_record = _signer("family-stage-v1", "family_stage", 1, NOW)
    registry = SignerRegistry({stage_record.key_id: stage_record})
    observation = FamilyStageObservation(
        stage_kind="owner",
        candidate_version=VERSION,
        candidate_commit=COMMIT,
        started_at=NOW - timedelta(days=2),
        ended_at=NOW,
        monotonic_started_ns=10,
        monotonic_ended_ns=172_800_000_000_010,
        sample_chain_sha256="b" * 64,
        installed_artifact_sha256="c" * 64,
    )
    collector = _StageCollector(observation)
    installed = _InstalledFamilyState()
    signer = _CountingFamilyStageSigner()

    envelope = record_family_stage(
        "owner",
        VERSION,
        COMMIT,
        collector,
        installed,
        signer,
        schemas["family_stage"],
        registry,
        NOW,
    )

    assert collector.calls == [("owner", VERSION, COMMIT)]
    assert installed.calls == [(VERSION, COMMIT)]
    assert signer.calls == 1
    assert envelope.payload["monotonic_elapsed_seconds"] == 172_800
    assert envelope.payload["installed_artifact_sha256"] == "c" * 64


def test_short_or_candidate_drifted_stage_is_rejected_before_signing() -> None:
    schemas = _schemas()
    _, stage_record = _signer("family-stage-v1", "family_stage", 1, NOW)
    registry = SignerRegistry({stage_record.key_id: stage_record})
    signer = _CountingFamilyStageSigner()
    observation = FamilyStageObservation(
        stage_kind="owner",
        candidate_version=VERSION,
        candidate_commit="f" * 40,
        started_at=NOW - timedelta(seconds=172_799),
        ended_at=NOW,
        monotonic_started_ns=0,
        monotonic_ended_ns=172_799_000_000_000,
        sample_chain_sha256="b" * 64,
        installed_artifact_sha256="c" * 64,
    )

    with pytest.raises(ValueError, match="observation"):
        record_family_stage(
            "owner",
            VERSION,
            COMMIT,
            _StageCollector(observation),
            _InstalledFamilyState(),
            signer,
            schemas["family_stage"],
            registry,
            NOW,
        )

    assert signer.calls == 0


def test_stage_recording_rejects_installed_artifact_drift_before_signing() -> None:
    schemas = _schemas()
    _, stage_record = _signer("family-stage-v1", "family_stage", 1, NOW)
    registry = SignerRegistry({stage_record.key_id: stage_record})
    signer = _CountingFamilyStageSigner()
    observation = FamilyStageObservation(
        stage_kind="owner",
        candidate_version=VERSION,
        candidate_commit=COMMIT,
        started_at=NOW - timedelta(days=2),
        ended_at=NOW,
        monotonic_started_ns=10,
        monotonic_ended_ns=172_800_000_000_010,
        sample_chain_sha256="b" * 64,
        installed_artifact_sha256="d" * 64,
    )

    with pytest.raises(ValueError, match="installed artifact"):
        record_family_stage(
            "owner",
            VERSION,
            COMMIT,
            _StageCollector(observation),
            _InstalledFamilyState(),
            signer,
            schemas["family_stage"],
            registry,
            NOW,
        )

    assert signer.calls == 0


@pytest.mark.parametrize(
    "command",
    (
        (
            "scripts/record_family_stage.py",
            "run",
            "--stage-kind",
            "owner",
            "--duration-seconds",
            "172800",
            "--version",
            VERSION,
            "--commit",
            COMMIT,
            "--signer-service",
            "tuntun.release.family-stage",
            "--output",
            "family-stage.json",
        ),
        (
            "scripts/approve_family_review.py",
            "--stage",
            "family-stage.json",
            "--decision",
            "proceed",
            "--version",
            VERSION,
            "--commit",
            COMMIT,
            "--signer-service",
            "tuntun.release.family-review",
            "--output",
            "family-review.json",
        ),
    ),
)
def test_documented_family_ceremony_clis_fail_closed_without_production_config(
    tmp_path: Path,
    command: tuple[str, ...],
) -> None:
    env = os.environ.copy()
    env.pop("TUNTUN_RELEASE_CEREMONY_CONFIG", None)

    result = subprocess.run(
        [sys.executable, *command],
        cwd=Path.cwd(),
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 2
    assert "configured" in result.stderr
    assert not (tmp_path / "family-stage.json").exists()


def test_family_stage_run_cli_uses_configured_observation_and_creates_private_evidence(
    tmp_path: Path,
) -> None:
    from tests.acceptance.test_soak_evidence import _signed_key
    from tests.acceptance.test_soak_thresholds import (
        _production_composition_config_for_keys,
        _registry_for_keys,
    )

    keys = {"family_stage": _signed_key("family-stage-v1", "family_stage")}
    registry_path = _registry_for_keys(tmp_path, keys)
    installed_path = tmp_path / "installed-state.json"
    observation_path = tmp_path / "family-owner-observation.json"
    output_path = tmp_path / "family-owner-stage.json"
    current = datetime.now(UTC)
    installed_path.write_bytes(
        canonical(
            {
                "schema_version": "tuntun.release-installed-state.v1",
                "version": VERSION,
                "commit": COMMIT,
                "installed_artifact_sha256": "c" * 64,
            }
        )
    )
    observation_path.write_bytes(
        canonical(
            {
                "schema_version": "tuntun.family-stage-observation.v1",
                "stage_kind": "owner",
                "candidate_version": VERSION,
                "candidate_commit": COMMIT,
                "started_at": (current - timedelta(days=2)).isoformat().replace("+00:00", "Z"),
                "ended_at": current.isoformat().replace("+00:00", "Z"),
                "monotonic_started_ns": 10,
                "monotonic_ended_ns": 172_800_000_000_010,
                "sample_chain_sha256": "b" * 64,
                "installed_artifact_sha256": "c" * 64,
                "severity_0_count": 0,
                "severity_1_count": 0,
                "privacy_failure_count": 0,
                "stop_failure_count": 0,
                "cross_profile_leak_count": 0,
                "unapproved_memory_write_count": 0,
                "unsafe_action_count": 0,
                "private_data_finding_count": 0,
                "writes_queued_at_start": True,
                "interaction_gated_identity_only": True,
                "unknown_candidate_storage_absent": True,
            }
        )
    )
    config_path = _production_composition_config_for_keys(
        tmp_path,
        keys,
        registry_path=registry_path,
        installed_state_path=installed_path,
    )
    raw_config = json.loads(config_path.read_bytes())
    raw_config["family_stage_measurements"] = {
        "kind": "file_observations",
        "paths_by_kind": {"owner": str(observation_path)},
    }
    raw_config["evidence_schemas"] = {
        "family_stage": str(
            Path("evals/reports/family-stage-v1.schema.json").resolve()
        )
    }
    config_path.write_bytes(canonical(raw_config))
    env = os.environ.copy()
    env["TUNTUN_RELEASE_CEREMONY_CONFIG"] = str(config_path)

    result = subprocess.run(
        [
            sys.executable,
            "scripts/record_family_stage.py",
            "run",
            "--stage-kind",
            "owner",
            "--duration-seconds",
            "172800",
            "--version",
            VERSION,
            "--commit",
            COMMIT,
            "--signer-service",
            "tuntun.release.family-stage",
            "--output",
            str(output_path),
        ],
        cwd=Path.cwd(),
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert output_path.stat().st_mode & 0o777 == 0o600
    envelope = SignedEvidence.model_validate_json(output_path.read_bytes(), strict=True)
    registry = SignerRegistry.load(
        Path("security/schemas/evidence-signers-v1.schema.json"), registry_path
    )
    verified = verify_family_stage(
        envelope,
        _schemas()["family_stage"],
        registry,
        VERSION,
        COMMIT,
        datetime.now(UTC),
    )
    assert verified.installed_artifact_sha256 == "c" * 64


def test_family_ceremony_cli_exposes_documented_assemble_and_verify_commands(
    tmp_path: Path,
) -> None:
    from scripts.record_family_stage import _parser

    owner = tmp_path / "owner.json"
    owner_review = tmp_path / "owner-review.json"
    adult = tmp_path / "adult.json"
    adult_review = tmp_path / "adult-review.json"
    child = tmp_path / "child.json"
    output = tmp_path / "family-trial.json"

    assemble = _parser().parse_args(
        [
            "assemble",
            "--owner",
            str(owner),
            "--owner-review",
            str(owner_review),
            "--adult",
            str(adult),
            "--adult-review",
            str(adult_review),
            "--child",
            str(child),
            "--version",
            VERSION,
            "--commit",
            COMMIT,
            "--signer-service",
            "tuntun.release.family-trial",
            "--output",
            str(output),
        ]
    )
    verify = _parser().parse_args(
        [
            "verify",
            str(output),
            "--evidence-schema-paths",
            "release/evidence-schema-paths-v1.json",
            "--evidence-schema-paths-schema",
            "release/schemas/evidence-schema-paths-v1.schema.json",
            "--signer-registry",
            "security/evidence-signers-v1.json",
            "--signer-registry-schema",
            "security/schemas/evidence-signers-v1.schema.json",
            "--version",
            VERSION,
            "--commit",
            COMMIT,
        ]
    )

    assert assemble.command == "assemble"
    assert assemble.child == child
    assert assemble.func.__name__ == "_cmd_assemble"
    assert verify.command == "verify"
    assert verify.trial == output
    assert verify.func.__name__ == "_cmd_verify"
