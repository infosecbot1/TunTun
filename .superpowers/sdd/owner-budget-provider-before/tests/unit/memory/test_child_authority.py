from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from pydantic import BaseModel
from tuntun_contracts.base import Commitment, Sensitivity, canonical_mapping_bytes
from tuntun_contracts.memory import (
    MemoryAudience,
    MemoryProposalDraft,
    PreferenceContent,
    ProposalContext,
)
from tuntun_core.services.identity.runtime import (
    PrivateCommitmentService,
    Task1IdentityKeyMaterial,
)
from tuntun_core.services.memory.child_authority import (
    AuthenticatedChildMemoryProposalAuthority,
    AuthenticatedChildMemoryRecordAuthority,
    ChildMemoryProposalAuthority,
    ChildMemoryRecordAuthority,
    MemoryChildAuthorityCommitments,
)

PURPOSE = "memory.child.proposal.authority.v1"
ROOT = bytes(range(1, 33))
OTHER_ROOT = bytes(range(33, 65))
KEY_ID = "child-memory-authority-test-v1"
NOW = datetime(2026, 9, 20, 8, 15, 30, 123456, tzinfo=UTC)


def _record_authority() -> ChildMemoryRecordAuthority:
    return ChildMemoryRecordAuthority(
        memory_id=_uuid(20),
        memory_version=1,
        household_id=_uuid(2),
        subject_id=_uuid(3),
        child_profile_class="k2",
        subject_authority_generation=5,
        guardian_id=_uuid(10),
        guardian_generation=6,
        child_consent_receipt_id=_uuid(11),
        kind="preference",
        audience="guardian_child",
        sensitivity=Sensitivity.PERSONAL,
        proposal_id=_uuid(1),
        proposal_version=2,
        proposal_authority_commitment=_claim_commitment(),
        action_proposal_id=_uuid(21),
        approval_grant_id=_uuid(22),
        child_safe_audience_approval_grant_id=None,
        decision_kind="approve",
        decision_policy_version="phase1-v1",
        approved_at=NOW,
        valid_until=None,
        source_receipt_ids=(_uuid(8), _uuid(9)),
        final_claim_commitment=_claim_commitment(),
    )


def test_record_and_final_claim_are_deterministic_and_separate_from_capture() -> None:
    service = MemoryChildAuthorityCommitments(_private_commitments())
    unsigned = _record_authority()
    content = _draft().content
    final = service.commit_final_claim(content, unsigned)
    unsigned = _updated(unsigned, {"final_claim_commitment": final})
    record = service.commit_record(unsigned)
    assert record == _private_commitments().commit_private(
        "memory.child.record.authority.v1",
        canonical_mapping_bytes(unsigned.model_dump(mode="json")),
    )
    assert record != final != unsigned.proposal_authority_commitment
    signed = AuthenticatedChildMemoryRecordAuthority(
        **unsigned.model_dump(mode="python"), commitment=record
    )
    assert service.require_record(signed) == unsigned
    assert service.require_final_claim(content, unsigned) is None
    with pytest.raises(PermissionError):
        MemoryChildAuthorityCommitments(_private_commitments(root=OTHER_ROOT)).require_record(
            signed
        )
    with pytest.raises(PermissionError):
        MemoryChildAuthorityCommitments(
            _private_commitments(key_id="another-authority-key-v1")
        ).require_record(signed)


@pytest.mark.parametrize(
    "changes",
    (
        {"memory_id": UUID(int=50)},
        {"memory_version": 2},
        {"household_id": UUID(int=51)},
        {"subject_id": UUID(int=52)},
        {"subject_authority_generation": 6},
        {"guardian_id": UUID(int=53)},
        {"guardian_generation": 7},
        {"child_consent_receipt_id": UUID(int=54)},
        {"proposal_id": UUID(int=55)},
        {"proposal_version": 3},
        {"action_proposal_id": UUID(int=56)},
        {"approval_grant_id": UUID(int=57)},
        {"decision_kind": "edit_approve"},
        {"decision_policy_version": "other-v1"},
        {"approved_at": NOW + timedelta(seconds=1)},
        {"valid_until": NOW},
        {"source_receipt_ids": (UUID(int=9), UUID(int=8))},
        {"sensitivity": Sensitivity.SENSITIVE},
        {"child_profile_class": "n1"},
    ),
)
def test_record_hmac_binds_metadata(changes) -> None:
    service = MemoryChildAuthorityCommitments(_private_commitments())
    unsigned = _record_authority()
    signed = AuthenticatedChildMemoryRecordAuthority(
        **unsigned.model_dump(mode="python"), commitment=service.commit_record(unsigned)
    )
    with pytest.raises(PermissionError):
        service.require_record(_updated(signed, changes))


@pytest.mark.parametrize(
    "changes",
    (
        {"memory_id": UUID(int=50)},
        {"memory_version": 2},
        {"household_id": UUID(int=51)},
        {"subject_id": UUID(int=52)},
        {"valid_until": NOW},
        {"source_receipt_ids": (UUID(int=9), UUID(int=8))},
        {"sensitivity": Sensitivity.SENSITIVE},
    ),
)
def test_final_claim_binds_version_scope_retention_and_ordered_sources(changes) -> None:
    service = MemoryChildAuthorityCommitments(_private_commitments())
    unsigned = _record_authority()
    content = _draft().content
    unsigned = _updated(
        unsigned, {"final_claim_commitment": service.commit_final_claim(content, unsigned)}
    )
    with pytest.raises(PermissionError):
        service.require_final_claim(content, _updated(unsigned, changes))


def _uuid(value: int) -> UUID:
    return UUID(int=value)


def _private_commitments(
    *,
    root: bytes = ROOT,
    key_id: str = KEY_ID,
) -> PrivateCommitmentService:
    return PrivateCommitmentService(Task1IdentityKeyMaterial(root, key_id))


def _claim_commitment(label: bytes = b"claim-one") -> Commitment:
    return _private_commitments().commit_private("memory.claim.test.v1", label)


def _draft() -> MemoryProposalDraft:
    return MemoryProposalDraft(
        proposal_id=_uuid(1),
        schema_version="1.0",
        operation="replace",
        household_id=_uuid(2),
        subject_id=_uuid(3),
        session_id=_uuid(4),
        turn_id=_uuid(5),
        idempotency_key=_uuid(6),
        content=PreferenceContent(
            category="food",
            key="breakfast",
            value="mango",
            strength_micros=800_000,
        ),
        audience=MemoryAudience.GUARDIAN_CHILD,
        target_memory_id=_uuid(7),
        expected_version=4,
        sensitivity=Sensitivity.PERSONAL,
        confidence_micros=900_000,
        reason="The child stated a durable preference.",
        claim_commitment=_claim_commitment(),
        source_receipt_ids=(_uuid(8), _uuid(9)),
        expires_at=NOW + timedelta(minutes=15),
    )


def _context() -> ProposalContext:
    return ProposalContext(
        household_id=_uuid(2),
        subject_id=_uuid(3),
        session_id=_uuid(4),
        turn_id=_uuid(5),
        actor_subject_id=_uuid(3),
    )


def _authority(
    *,
    child_profile_class: str = "k2",
) -> ChildMemoryProposalAuthority:
    return ChildMemoryProposalAuthority(
        proposal_id=_uuid(1),
        proposal_version=2,
        household_id=_uuid(2),
        subject_id=_uuid(3),
        child_profile_class=child_profile_class,
        subject_authority_generation=5,
        guardian_id=_uuid(10),
        guardian_generation=6,
        child_consent_receipt_id=_uuid(11),
        operation="replace",
        audience="guardian_child",
        target_memory_id=_uuid(7),
        target_memory_version=4,
        captured_at=NOW,
    )


def _updated(model: BaseModel, changes: Mapping[str, Any]) -> Any:
    values = model.model_dump(mode="python")
    values.update(changes)
    return type(model).model_validate(values, strict=True)


def _authenticated(
    draft: MemoryProposalDraft,
    context: ProposalContext,
    authority: ChildMemoryProposalAuthority,
    *,
    commitment: Commitment | None = None,
) -> AuthenticatedChildMemoryProposalAuthority:
    signer = MemoryChildAuthorityCommitments(_private_commitments())
    return AuthenticatedChildMemoryProposalAuthority(
        **authority.model_dump(mode="python"),
        commitment=commitment or signer.commit_proposal(draft, context, authority),
    )


def _canonical_payload(
    draft: MemoryProposalDraft,
    context: ProposalContext,
    authority: ChildMemoryProposalAuthority,
) -> bytes:
    return canonical_mapping_bytes(
        {
            "draft": draft.model_dump(mode="json"),
            "context": context.model_dump(mode="json"),
            "authority": authority.model_dump(mode="json"),
        }
    )


@pytest.mark.parametrize("child_profile_class", ("k2", "n1"))
def test_signed_authority_round_trips_for_both_child_classes(
    child_profile_class: str,
) -> None:
    draft = _draft()
    context = _context()
    authority = _authority(child_profile_class=child_profile_class)
    commitments = MemoryChildAuthorityCommitments(_private_commitments())
    signed = _authenticated(draft, context, authority)

    assert commitments.require_proposal(draft, context, signed) == authority


def test_fixed_capture_is_deterministic_and_uses_canonical_purpose_separated_hmac() -> None:
    draft = _draft()
    context = _context()
    authority = _authority()
    private = _private_commitments()
    commitments = MemoryChildAuthorityCommitments(private)

    first = commitments.commit_proposal(draft, context, authority)
    second = commitments.commit_proposal(draft, context, authority)
    expected = private.commit_private(PURPOSE, _canonical_payload(draft, context, authority))

    assert first == second == expected
    assert first.algorithm == "HMAC-SHA-256"
    assert first.key_id == KEY_ID


@pytest.mark.parametrize(
    ("case", "changes"),
    [
        pytest.param("proposal-id", {"proposal_id": _uuid(101)}, id="proposal-id"),
        pytest.param(
            "operation",
            {"operation": "create", "target_memory_id": None, "expected_version": None},
            id="operation-with-valid-create-shape",
        ),
        pytest.param("household", {"household_id": _uuid(102)}, id="household"),
        pytest.param("subject", {"subject_id": _uuid(103)}, id="subject"),
        pytest.param("session", {"session_id": _uuid(104)}, id="session"),
        pytest.param("turn", {"turn_id": _uuid(105)}, id="turn"),
        pytest.param("idempotency", {"idempotency_key": _uuid(106)}, id="idempotency"),
        pytest.param(
            "content",
            {
                "content": PreferenceContent(
                    category="food",
                    key="breakfast",
                    value="papaya",
                    strength_micros=800_000,
                )
            },
            id="content",
        ),
        pytest.param(
            "audience",
            {"audience": MemoryAudience.HOUSEHOLD_ALL},
            id="audience",
        ),
        pytest.param("target", {"target_memory_id": _uuid(107)}, id="target"),
        pytest.param("version", {"expected_version": 5}, id="version"),
        pytest.param(
            "sensitivity",
            {"sensitivity": Sensitivity.SENSITIVE},
            id="sensitivity",
        ),
        pytest.param("confidence", {"confidence_micros": 899_999}, id="confidence"),
        pytest.param("reason", {"reason": "A different durable reason."}, id="reason"),
        pytest.param(
            "claim-commitment",
            {"claim_commitment": _claim_commitment(b"claim-two")},
            id="claim-commitment",
        ),
        pytest.param(
            "source-order",
            {"source_receipt_ids": (_uuid(9), _uuid(8))},
            id="source-order",
        ),
        pytest.param(
            "source-id",
            {"source_receipt_ids": (_uuid(8), _uuid(108))},
            id="source-id",
        ),
        pytest.param(
            "expiry",
            {"expires_at": NOW + timedelta(minutes=16)},
            id="expiry",
        ),
    ],
)
def test_commitment_binds_each_mutable_draft_field(
    case: str,
    changes: Mapping[str, Any],
) -> None:
    del case
    draft = _draft()
    context = _context()
    authority = _authority()
    signed = _authenticated(draft, context, authority)
    changed = _updated(draft, changes)

    with pytest.raises(PermissionError, match="^child memory proposal authority invalid$"):
        MemoryChildAuthorityCommitments(_private_commitments()).require_proposal(
            changed,
            context,
            signed,
        )


@pytest.mark.parametrize(
    ("case", "changes"),
    [
        pytest.param("household", {"household_id": _uuid(201)}, id="household"),
        pytest.param("subject", {"subject_id": _uuid(202)}, id="subject"),
        pytest.param("session", {"session_id": _uuid(203)}, id="session"),
        pytest.param("turn", {"turn_id": _uuid(204)}, id="turn"),
        pytest.param("actor", {"actor_subject_id": _uuid(205)}, id="actor"),
    ],
)
def test_commitment_binds_each_context_field(
    case: str,
    changes: Mapping[str, Any],
) -> None:
    del case
    draft = _draft()
    context = _context()
    authority = _authority()
    signed = _authenticated(draft, context, authority)
    changed = _updated(context, changes)

    with pytest.raises(PermissionError, match="^child memory proposal authority invalid$"):
        MemoryChildAuthorityCommitments(_private_commitments()).require_proposal(
            draft,
            changed,
            signed,
        )


@pytest.mark.parametrize(
    ("case", "changes"),
    [
        pytest.param("proposal-id", {"proposal_id": _uuid(301)}, id="proposal-id"),
        pytest.param("proposal-version", {"proposal_version": 3}, id="proposal-version"),
        pytest.param("household", {"household_id": _uuid(302)}, id="household"),
        pytest.param("subject", {"subject_id": _uuid(303)}, id="subject"),
        pytest.param("child-class", {"child_profile_class": "n1"}, id="child-class"),
        pytest.param(
            "subject-generation",
            {"subject_authority_generation": 7},
            id="subject-generation",
        ),
        pytest.param("guardian", {"guardian_id": _uuid(304)}, id="guardian"),
        pytest.param(
            "guardian-generation",
            {"guardian_generation": 8},
            id="guardian-generation",
        ),
        pytest.param(
            "consent-receipt",
            {"child_consent_receipt_id": _uuid(305)},
            id="consent-receipt",
        ),
        pytest.param("operation", {"operation": "create"}, id="operation"),
        pytest.param("audience", {"audience": "household_all"}, id="audience"),
        pytest.param("target", {"target_memory_id": _uuid(306)}, id="target"),
        pytest.param("target-version", {"target_memory_version": 9}, id="target-version"),
        pytest.param(
            "capture-time",
            {"captured_at": NOW + timedelta(microseconds=1)},
            id="capture-time",
        ),
    ],
)
def test_commitment_binds_each_authority_snapshot_field(
    case: str,
    changes: Mapping[str, Any],
) -> None:
    del case
    draft = _draft()
    context = _context()
    authority = _authority()
    signed = _authenticated(draft, context, authority)
    changed = _updated(authority, changes)
    changed_envelope = AuthenticatedChildMemoryProposalAuthority(
        **changed.model_dump(mode="python"),
        commitment=signed.commitment,
    )

    with pytest.raises(PermissionError, match="^child memory proposal authority invalid$"):
        MemoryChildAuthorityCommitments(_private_commitments()).require_proposal(
            draft,
            context,
            changed_envelope,
        )


def test_commitment_from_wrong_root_key_is_rejected_even_with_expected_key_id() -> None:
    draft = _draft()
    context = _context()
    authority = _authority()
    wrong_private = _private_commitments(root=OTHER_ROOT)
    wrong = wrong_private.commit_private(PURPOSE, _canonical_payload(draft, context, authority))
    signed = _authenticated(draft, context, authority, commitment=wrong)

    with pytest.raises(PermissionError, match="^child memory proposal authority invalid$"):
        MemoryChildAuthorityCommitments(_private_commitments()).require_proposal(
            draft,
            context,
            signed,
        )


def test_commitment_from_wrong_purpose_is_rejected() -> None:
    draft = _draft()
    context = _context()
    authority = _authority()
    wrong = _private_commitments().commit_private(
        "memory.child.proposal.authority.v2",
        _canonical_payload(draft, context, authority),
    )
    signed = _authenticated(draft, context, authority, commitment=wrong)

    with pytest.raises(PermissionError, match="^child memory proposal authority invalid$"):
        MemoryChildAuthorityCommitments(_private_commitments()).require_proposal(
            draft,
            context,
            signed,
        )


def test_hmac_value_tamper_is_rejected() -> None:
    draft = _draft()
    context = _context()
    authority = _authority()
    signed = _authenticated(draft, context, authority)
    original = signed.commitment.value_b64
    tampered = Commitment(
        algorithm="HMAC-SHA-256",
        key_id=signed.commitment.key_id,
        value_b64=("A" if original[0] != "A" else "B") + original[1:],
    )
    tampered_envelope = AuthenticatedChildMemoryProposalAuthority(
        **authority.model_dump(mode="python"),
        commitment=tampered,
    )

    with pytest.raises(PermissionError, match="^child memory proposal authority invalid$"):
        MemoryChildAuthorityCommitments(_private_commitments()).require_proposal(
            draft,
            context,
            tampered_envelope,
        )
