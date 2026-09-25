from __future__ import annotations

import base64
import hashlib
import json
from dataclasses import FrozenInstanceError, fields, replace
from datetime import UTC, datetime, timedelta, timezone
from uuid import UUID

import pytest
from tuntun_contracts.actions import (
    ActionBinding,
    ChildMemoryDecisionEvidence,
    MemoryActionDraft,
    TimerCreateActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import Commitment, Sensitivity, canonical_mapping_bytes
from tuntun_contracts.memory import MemoryAudience, MemoryProposalDraft, PreferenceContent
from tuntun_contracts.policy import AssuranceLevel, RiskTier
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.actions.approval_evidence import (
    ApprovalClosureEvidence,
    ApprovalDecisionEvidence,
    ApprovalEvidenceCommitments,
    ApprovalRequestEvidence,
    ApprovalRequestKey,
    CommitmentValue,
    SealedApprovalEvidence,
    ValidatedApprovalFacts,
    approval_rule_digest,
)
from tuntun_core.services.identity.runtime import PrivateCommitmentService, Task1IdentityKeyMaterial
from tuntun_core.services.policy.action_registry import ActionRule

NOW = datetime(2026, 9, 21, 1, 2, 3, 456789, tzinfo=UTC)
ERRORS = (ValueError, TypeError, PermissionError)


def primitive(key="approval-test-v1", root=bytes(range(32))):
    return PrivateCommitmentService(Task1IdentityKeyMaterial(root, key))


def signer():
    return ApprovalEvidenceCommitments(primitive())


def commitment():
    return CommitmentValue(
        "HMAC-SHA-256", "parameters-test-v1", base64.b64encode(b"a" * 32).decode()
    )


def rule():
    return ActionRule(
        "timer.create",
        RiskTier.LOW,
        AssuranceLevel.CONFIRMED,
        "phase1-v1",
        frozenset({ProfileClass.OWNER, ProfileClass.ADULT}),
    )


def request():
    return ApprovalRequestEvidence(
        key=ApprovalRequestKey("action", UUID(int=0), 1),
        household_id=UUID(int=2),
        actor_subject_id=UUID(int=3),
        actor_authority_generation=1,
        target_subject_id=None,
        resource_type="timer",
        resource_id=UUID(int=4),
        resource_scope="timer:00000000-0000-0000-0000-000000000004",
        session_id=UUID(int=5),
        turn_id=UUID(int=6),
        idempotency_key=UUID(int=7),
        origin="admin",
        created_at=NOW,
        expires_at=NOW + timedelta(minutes=5),
        action="timer.create",
        kind="sensitive_change",
        required_assurance=AssuranceLevel.CONFIRMED,
        parameter_commitment=commitment(),
        policy_version="phase1-v1",
        policy_digest=approval_rule_digest(rule()),
        risk="low",
        sensitivity="unavailable",
        storage_impact="unavailable",
        direct_target_count=None,
        memory_request=None,
        memory_link_kind=None,
        memory_draft_commitment=None,
        memory_target_version=None,
        memory_source_sensitivity=None,
    )


def decision():
    return ApprovalDecisionEvidence(
        request().key,
        UUID(int=2),
        commitment(),
        "approved",
        "accepted_action",
        UUID(int=3),
        NOW,
        NOW,
        UUID(int=8),
        UUID(int=0),
        None,
        UUID(int=9),
        None,
    )


def closure():
    return ApprovalClosureEvidence(
        request().key, UUID(int=2), commitment(), "subject_revoked", None, NOW
    )


def draft():
    return MemoryProposalDraft(
        proposal_id=UUID(int=20),
        schema_version="1.0",
        operation="create",
        household_id=UUID(int=2),
        subject_id=UUID(int=3),
        session_id=UUID(int=5),
        turn_id=UUID(int=6),
        idempotency_key=UUID(int=7),
        content=PreferenceContent(
            category="food", key="fruit", value="PRIVATE-MANGO", strength_micros=1
        ),
        audience=MemoryAudience.SUBJECT_PRIVATE,
        target_memory_id=None,
        expected_version=None,
        sensitivity=Sensitivity.PERSONAL,
        confidence_micros=1,
        reason="PRIVATE-REASON",
        claim_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="parameters-test-v1",
            value_b64=base64.b64encode(b"a" * 32).decode(),
        ),
        source_receipt_ids=(UUID(int=30),),
        expires_at=NOW + timedelta(minutes=5),
    )


def memory():
    return replace(
        request(),
        key=ApprovalRequestKey("memory", UUID(int=20), 1),
        actor_authority_generation=None,
        target_subject_id=UUID(int=3),
        resource_type="memory",
        resource_id=None,
        resource_scope=None,
        origin=None,
        action="memory.create",
        kind="memory",
        required_assurance=None,
        parameter_commitment=None,
        policy_version=None,
        policy_digest=None,
        risk="unavailable",
        sensitivity="moderate",
        direct_target_count=1,
        memory_draft_commitment=signer().commit_memory_draft(draft()),
        memory_source_sensitivity="personal",
    )


@pytest.mark.parametrize(
    "kind,factory", [("request", request), ("decision", decision), ("closure", closure)]
)
def test_real_roundtrip_canonical_and_frozen(kind, factory):
    value, crypto = factory(), signer()
    sealed = getattr(crypto, f"seal_{kind}")(value)
    assert getattr(crypto, f"open_{kind}")(sealed) == value
    assert getattr(crypto, f"seal_{kind}")(value) == sealed
    document = json.loads(sealed.payload)
    assert sealed.payload == canonical_mapping_bytes(document)
    assert set(document) == {"format", "key_id", "record_kind", "payload"}
    assert set(document["payload"]) == {f.name for f in fields(value)}
    assert document["record_kind"] == kind and document["format"] == 1
    assert not hasattr(value, "__dict__")
    with pytest.raises(FrozenInstanceError):
        value.key = None


@pytest.mark.parametrize(
    "field,value",
    [
        ("actor_authority_generation", True),
        ("actor_authority_generation", 0),
        ("actor_authority_generation", None),
        ("actor_subject_id", None),
        ("household_id", "secret-household"),
        ("created_at", NOW.replace(tzinfo=None)),
        ("created_at", NOW.astimezone(timezone(timedelta(hours=1)))),
        ("expires_at", NOW),
        ("expires_at", NOW - timedelta(seconds=1)),
        ("direct_target_count", True),
        ("direct_target_count", -1),
        ("direct_target_count", 2**53),
        ("risk", "tiny"),
        ("sensitivity", "secret-sensitivity"),
        ("storage_impact", "unknown"),
        ("kind", "unknown"),
        ("origin", "unknown"),
        ("required_assurance", "confirmed"),
        ("policy_digest", "A" * 64),
        ("policy_digest", None),
        ("policy_version", None),
        ("risk", "unavailable"),
        ("resource_scope", "x" * 257),
        ("action", "x" * 129),
        ("resource_type", ""),
        ("resource_type", "timer\n"),
        ("parameter_commitment", None),
        ("memory_link_kind", "reference"),
        ("memory_draft_commitment", "secret"),
    ],
)
def test_request_rejects_invalid_scalars_and_absences(field, value):
    with pytest.raises(ERRORS) as caught:
        replace(request(), **{field: value})
    assert "secret" not in str(caught.value)


def test_zero_and_maximum_exact_scalars():
    assert request().key.request_id.int == 0
    for count in (0, 1, 2**53 - 1):
        assert replace(request(), direct_target_count=count).direct_target_count == count
    assert (
        replace(request(), actor_subject_id=None, actor_authority_generation=None).actor_subject_id
        is None
    )
    assert replace(request(), actor_authority_generation=2**53 - 1)


@pytest.mark.parametrize(
    "namespace,id_value,version",
    [
        ("other", UUID(int=0), 1),
        ("action", "x", 1),
        ("action", UUID(int=0), True),
        ("memory", UUID(int=0), 0),
        ("action", UUID(int=0), 2),
        ("memory", UUID(int=0), 2**53),
    ],
)
def test_exact_key(namespace, id_value, version):
    with pytest.raises(ERRORS):
        ApprovalRequestKey(namespace, id_value, version)


@pytest.mark.parametrize(
    "changes",
    [
        dict(algorithm="sha256"),
        dict(key_id="short"),
        dict(key_id="bad secret key"),
        dict(value_b64="A" * 43 + "="),
        dict(value_b64=base64.b64encode(b"a" * 31).decode()),
        dict(value_b64="!" * 44),
    ],
)
def test_commitment_validation(changes):
    # All-zero MAC is valid canonical data; the noncanonical final sextet is not.
    if changes == {"value_b64": "A" * 43 + "="}:
        changes = {"value_b64": "A" * 42 + "B="}
    with pytest.raises(ERRORS):
        replace(commitment(), **changes)


@pytest.mark.parametrize(
    "action", ["memory.approve", "memory.edit_approve", "memory.reject", "memory.expire"]
)
def test_exact_memory_reference_includes_expire(action):
    value = replace(
        request(),
        action=action,
        kind="memory",
        resource_type="memory",
        resource_id=UUID(int=20),
        target_subject_id=UUID(int=3),
        memory_request=ApprovalRequestKey("memory", UUID(int=20), 1),
        memory_link_kind="reference",
    )
    assert signer().open_request(signer().seal_request(value)) == value
    for changes in (
        dict(resource_id=UUID(int=21)),
        dict(memory_link_kind=None),
        dict(target_subject_id=None),
        dict(memory_draft_commitment=commitment()),
        dict(memory_request=ApprovalRequestKey("action", UUID(int=20), 1)),
    ):
        with pytest.raises(ERRORS):
            replace(value, **changes)


def test_memory_intention_and_underlying_and_independent_actions():
    value = replace(
        request(),
        action="memory.propose",
        kind="memory",
        resource_type="memory",
        resource_id=UUID(int=20),
        target_subject_id=UUID(int=3),
        memory_request=ApprovalRequestKey("memory", UUID(int=20), 1),
        memory_link_kind="intended_stage",
        memory_draft_commitment=signer().commit_memory_draft(draft()),
    )
    assert signer().open_request(signer().seal_request(value)) == value
    assert signer().open_request(signer().seal_request(memory())) == memory()
    for action in ("memory.delete", "memory.export"):
        with pytest.raises(ERRORS):
            replace(value, action=action)
        assert replace(request(), action=action, kind="memory", resource_type="memory")
    for changes in (
        dict(actor_authority_generation=1),
        dict(actor_subject_id=None),
        dict(target_subject_id=UUID(int=9)),
        dict(required_assurance=AssuranceLevel.IDENTIFIED),
        dict(memory_draft_commitment=None),
        dict(direct_target_count=0),
        dict(resource_scope="memory:secret"),
        dict(origin="local"),
        dict(risk="low"),
    ):
        with pytest.raises(ERRORS):
            replace(memory(), **changes)


@pytest.mark.parametrize("field", ["content", "reason", "expires_at", "session_id", "subject_id"])
def test_full_memory_draft_hmac_covers_private_immutable_fields(field):
    original = draft()
    update = {
        "content": original.content.model_copy(update={"value": "other"}),
        "reason": "other",
        "expires_at": original.expires_at + timedelta(seconds=1),
        "session_id": UUID(int=91),
        "subject_id": UUID(int=92),
    }[field]
    changed = MemoryProposalDraft.model_validate(
        original.model_copy(update={field: update}).model_dump(mode="python")
    )
    crypto = signer()
    assert crypto.commit_memory_draft(original) != crypto.commit_memory_draft(changed)
    assert b"PRIVATE" not in crypto.seal_request(memory()).payload
    expected = primitive().commit_private(
        "owner.approval.memory-draft.identity.v1",
        canonical_mapping_bytes(
            {"format": 1, "proposal_version": 1, "draft": original.model_dump(mode="json")}
        ),
    )
    assert crypto.commit_memory_draft(original).value_b64 == expected.value_b64


def reseal(payload, kind="request"):
    mac = primitive().commit_private(f"owner.approval.{kind}.evidence.v1", payload)
    return SealedApprovalEvidence(
        payload, CommitmentValue(mac.algorithm, mac.key_id, mac.value_b64)
    )


@pytest.mark.parametrize(
    "mutation",
    [
        "extra",
        "missing",
        "duplicate",
        "space",
        "format_bool",
        "kind",
        "uuid",
        "time",
        "enum",
        "null",
        "float",
        "key",
    ],
)
def test_open_rejects_authenticated_noncanonical_or_malformed_payload(mutation):
    good = signer().seal_request(request()).payload
    doc = json.loads(good)
    if mutation == "extra":
        doc["payload"]["secret"] = "private"
    elif mutation == "missing":
        del doc["payload"]["target_subject_id"]
    elif mutation == "format_bool":
        doc["format"] = True
    elif mutation == "kind":
        doc["record_kind"] = "decision"
    elif mutation == "uuid":
        doc["payload"]["household_id"] = "00000000000000000000000000000002"
    elif mutation == "time":
        doc["payload"]["created_at"] = "2026-09-21T01:02:03.456789+00:00"
    elif mutation == "enum":
        doc["payload"]["required_assurance"] = "unknown"
    elif mutation == "null":
        doc["payload"]["key"] = None
    elif mutation == "float":
        doc["payload"]["actor_authority_generation"] = 1.0
    elif mutation == "key":
        doc["key_id"] = "another-key-v1"
    raw = json.dumps(doc, separators=(",", ":"), sort_keys=True).encode()
    if mutation == "space":
        raw = good + b" "
    if mutation == "duplicate":
        raw = good.replace(b'"format":1', b'"format":1,"format":1', 1)
    with pytest.raises(ERRORS) as caught:
        signer().open_request(reseal(raw))
    assert "private" not in str(caught.value)


def test_crypto_rejects_wrong_key_purpose_payload_and_type():
    crypto, sealed = signer(), signer().seal_request(request())
    for other in (primitive("different-key-v1"), primitive(root=bytes(reversed(range(32))))):
        with pytest.raises(ERRORS):
            ApprovalEvidenceCommitments(other).open_request(sealed)
    for candidate in (
        replace(sealed, payload=sealed.payload.replace(b'"low"', b'"high"')),
        replace(sealed, commitment=commitment()),
        reseal(sealed.payload, "closure"),
    ):
        with pytest.raises(ERRORS):
            crypto.open_request(candidate)
    with pytest.raises(ERRORS):
        crypto.open_decision(sealed)
    with pytest.raises(ERRORS):
        crypto.open_closure(sealed)
    with pytest.raises(ERRORS):
        crypto.seal_request(decision())
    with pytest.raises(ERRORS):
        ApprovalEvidenceCommitments(object())
    with pytest.raises(ERRORS):
        SealedApprovalEvidence(b"x" * 8193, commitment())
    with pytest.raises(ERRORS):
        SealedApprovalEvidence(bytearray(b"x"), commitment())


@pytest.mark.parametrize(
    "factory,changes",
    [
        (decision, dict(decision="closed")),
        (decision, dict(cause="invalidated")),
        (decision, dict(grant_id=None)),
        (decision, dict(reviewed_at=NOW.replace(tzinfo=None))),
        (closure, dict(cause="rejected")),
        (closure, dict(closed_at=NOW.astimezone(timezone(timedelta(hours=1))))),
    ],
)
def test_event_exact_shapes(factory, changes):
    with pytest.raises(ERRORS):
        replace(factory(), **changes)


def validated():
    req = request()
    c = Commitment(
        algorithm="HMAC-SHA-256", key_id=commitment().key_id, value_b64=commitment().value_b64
    )
    action = TimerCreateActionDraft(
        proposal_id=req.key.request_id,
        schema_version="1.0",
        action_name="timer.create",
        resource_type="timer",
        resource_id=req.resource_id,
        parameters_commitment=c,
        uncertainty_micros=0,
        expires_at=req.expires_at,
        idempotency_key=req.idempotency_key,
        duration_seconds=60,
        label="private label",
    )
    binding = ActionBinding(
        household_id=req.household_id,
        proposal_id=req.key.request_id,
        turn_id=req.turn_id,
        idempotency_key=req.idempotency_key,
        action_name=req.action,
        resource_type=req.resource_type,
        resource_id=req.resource_id,
        parameter_commitment=c,
        policy_version="phase1-v1",
        session_id=req.session_id,
        subject_id=req.actor_subject_id,
    )
    return ValidatedActionProposal(
        draft=action,
        binding=binding,
        resource_scope=req.resource_scope,
        required_assurance="confirmed",
    )


def test_rule_digest_and_actual_facts_match_configured_assurance():
    original = rule()
    data = dict(
        action_name=original.action_name,
        risk="low",
        assurance="confirmed",
        version="phase1-v1",
        allowed_profile_classes=["adult", "owner"],
        mode="mutation",
        schema_version="1.0",
        maximum_uncertainty_micros=200000,
    )
    expected = hashlib.sha256(canonical_mapping_bytes(data)).hexdigest()
    assert approval_rule_digest(original) == expected
    assert (
        approval_rule_digest(
            replace(
                original,
                allowed_profile_classes=frozenset(
                    reversed(tuple(original.allowed_profile_classes))
                ),
            )
        )
        == expected
    )
    assert ValidatedApprovalFacts(validated(), original, expected).policy_digest == expected
    with pytest.raises(ERRORS):
        ValidatedApprovalFacts(validated(), original, "0" * 64)
    with pytest.raises(ERRORS):
        ValidatedApprovalFacts(
            validated(),
            replace(original, version="other"),
            approval_rule_digest(replace(original, version="other")),
        )


@pytest.mark.parametrize(
    "field,value",
    [
        ("action_name", "timer.cancel"),
        ("risk", RiskTier.HIGH),
        ("assurance", AssuranceLevel.PASSKEY_VERIFIED),
        ("version", "other-v1"),
        ("allowed_profile_classes", frozenset({ProfileClass.OWNER})),
        ("mode", "read_only"),
        ("maximum_uncertainty_micros", 0),
    ],
)
def test_rule_digest_changes_with_each_variable_field(field, value):
    assert approval_rule_digest(replace(rule(), **{field: value})) != approval_rule_digest(rule())


@pytest.mark.parametrize(
    "changes",
    [
        dict(maximum_uncertainty_micros=True),
        dict(risk="low"),
        dict(allowed_profile_classes={ProfileClass.OWNER}),
        dict(allowed_profile_classes=frozenset({"owner"})),
        dict(schema_version="2.0"),
        dict(mode="unknown"),
        dict(version=""),
        dict(action_name="bad\n"),
    ],
)
def test_rule_rejects_invalid_exact_fields(changes):
    with pytest.raises(ERRORS):
        approval_rule_digest(replace(rule(), **changes))


@pytest.mark.parametrize("factory", [request, decision, closure])
def test_every_kind_is_bound_to_its_own_purpose(factory):
    value = factory()
    kind = {
        ApprovalRequestEvidence: "request",
        ApprovalDecisionEvidence: "decision",
        ApprovalClosureEvidence: "closure",
    }[type(value)]
    sealed = getattr(signer(), f"seal_{kind}")(value)
    for other in {"request", "decision", "closure"} - {kind}:
        with pytest.raises(ERRORS):
            getattr(signer(), f"open_{other}")(sealed)
        with pytest.raises(ERRORS):
            getattr(signer(), f"open_{kind}")(reseal(sealed.payload, other))


def test_exact_models_and_revalidation_not_frozen_object_trust():
    class DerivedKey(ApprovalRequestKey):
        pass

    with pytest.raises(ERRORS):
        replace(request(), key=DerivedKey("action", UUID(int=1), 1))
    mutated = request()
    object.__setattr__(mutated.key, "version", True)
    with pytest.raises(ERRORS):
        signer().seal_request(mutated)
    bad_draft = draft().model_copy(update={"reason": "PRIVATE" * 10000})
    with pytest.raises(ERRORS) as caught:
        signer().commit_memory_draft(bad_draft)
    assert "PRIVATE" not in str(caught.value)
    with pytest.raises(ERRORS):
        ValidatedApprovalFacts(
            validated().model_copy(update={"required_assurance": "invalid"}),
            rule(),
            approval_rule_digest(rule()),
        )


def test_nested_model_scalar_subclasses_are_not_exact_validated_facts():
    class Text(str):
        pass

    nested = draft().model_copy(update={"reason": Text("PRIVATE-REASON")})
    with pytest.raises(ERRORS):
        signer().commit_memory_draft(nested)


@pytest.mark.parametrize("assurance", ["guest", "passkey_verified", "recovery_verified"])
def test_facts_reject_assurance_not_produced_by_actual_rule(assurance):
    value = validated().model_copy(update={"required_assurance": assurance})
    with pytest.raises(ERRORS):
        ValidatedApprovalFacts(value, rule(), approval_rule_digest(rule()))


@pytest.mark.parametrize(
    "namespace,cause", [("action", "memory_decision"), ("memory", "accepted_action")]
)
def test_decision_namespace_cause_constructor_and_authenticated_open(namespace, cause):
    with pytest.raises(ERRORS):
        replace(decision(), key=ApprovalRequestKey(namespace, UUID(int=20), 1), cause=cause)
    document = json.loads(signer().seal_decision(decision()).payload)
    document["payload"]["key"]["namespace"] = namespace
    document["payload"]["cause"] = cause
    with pytest.raises(ERRORS):
        signer().open_decision(reseal(canonical_mapping_bytes(document), "decision"))


@pytest.mark.parametrize(
    "action,target",
    [("memory.create", UUID(int=90)), ("memory.replace", None), ("memory.delete", None)],
)
def test_underlying_memory_operation_target_contradictions(action, target):
    with pytest.raises(ERRORS):
        replace(memory(), action=action, resource_id=target)


@pytest.mark.parametrize("prefix", [".", "_", ":", "-"])
def test_commitment_key_material_requires_alphanumeric_prefix(prefix):
    with pytest.raises(ERRORS):
        replace(commitment(), key_id=prefix + "bad-key")


@pytest.mark.parametrize(
    "action,target",
    [("memory.create", None), ("memory.replace", UUID(int=90)), ("memory.delete", UUID(int=90))],
)
def test_underlying_memory_exact_operation_target_positive(action, target):
    value = replace(
        memory(),
        action=action,
        resource_id=target,
        memory_target_version=None if action == "memory.create" else 1,
    )
    assert signer().open_request(signer().seal_request(value)) == value


def test_memory_decision_namespace_positive():
    value = replace(
        decision(),
        key=ApprovalRequestKey("memory", UUID(int=20), 1),
        cause="memory_decision",
        decision_action_id=UUID(int=21),
        receipt_id=None,
    )
    assert signer().open_decision(signer().seal_decision(value)) == value


def test_direct_memory_decision_has_no_fabricated_action_or_execution_result():
    value = replace(
        decision(),
        key=ApprovalRequestKey("memory", UUID(int=20), 1),
        cause="direct_memory_decision",
        decision_action_id=None,
        receipt_id=None,
    )
    assert signer().open_decision(signer().seal_decision(value)) == value
    for changes in (
        {"decision_action_id": UUID(int=21)},
        {"claim_id": UUID(int=22)},
        {"receipt_id": UUID(int=23)},
        {"enrollment_id": UUID(int=24)},
        {"actor_subject_id": None},
    ):
        with pytest.raises(ERRORS):
            replace(value, **changes)


def test_accepted_action_requires_approved_exact_action_and_one_execution_reference():
    value = decision()
    for changes in (
        {"decision": "rejected"},
        {"decision_action_id": UUID(int=99)},
        {"decision_action_id": None},
        {"receipt_id": None},
        {"claim_id": UUID(int=22)},
    ):
        with pytest.raises(ERRORS):
            replace(value, **changes)


def test_enrollment_result_id_has_one_canonical_signed_wire_member():
    value = replace(decision(), enrollment_id=UUID(int=24))
    sealed = signer().seal_decision(value)
    assert signer().open_decision(sealed) == value
    document = json.loads(sealed.payload)
    assert document["payload"]["enrollment_id"] == str(UUID(int=24))
    del document["payload"]["enrollment_id"]
    with pytest.raises(ERRORS):
        signer().open_decision(reseal(canonical_mapping_bytes(document), "decision"))


@pytest.mark.parametrize(
    "assurance,accepted",
    [("passkey_verified", True), ("confirmed", False), ("recovery_verified", False)],
)
def test_actual_closed_child_memory_assurance_floor(assurance, accepted):
    base = validated()
    action = MemoryActionDraft(
        proposal_id=base.draft.proposal_id,
        schema_version="1.0",
        action_name="memory.reject",
        resource_type="memory",
        resource_id=UUID(int=20),
        parameters_commitment=base.binding.parameter_commitment,
        uncertainty_micros=0,
        expires_at=base.draft.expires_at,
        idempotency_key=base.draft.idempotency_key,
        subject_id=UUID(int=21),
        proposal_id_ref=UUID(int=20),
        expected_version=1,
        decision="reject",
        child_decision_evidence=ChildMemoryDecisionEvidence(
            original_kind="preference",
            subject_authority_generation=1,
            guardian_id=UUID(int=3),
            guardian_generation=1,
            child_consent_receipt_id=UUID(int=22),
            proposal_authority_commitment=base.binding.parameter_commitment,
            result_memory_id=None,
            target_valid_until=None,
        ),
    )
    binding = ActionBinding.model_validate(
        base.binding.model_copy(
            update={
                "action_name": "memory.reject",
                "resource_type": "memory",
                "resource_id": UUID(int=20),
            }
        ).model_dump(mode="python")
    )
    value = ValidatedActionProposal(
        draft=action,
        binding=binding,
        resource_scope="memory:00000000-0000-0000-0000-000000000014",
        required_assurance=assurance,
    )
    configured = replace(rule(), action_name="memory.reject")
    if accepted:
        assert ValidatedApprovalFacts(value, configured, approval_rule_digest(configured))
    else:
        with pytest.raises(ERRORS):
            ValidatedApprovalFacts(value, configured, approval_rule_digest(configured))


@pytest.mark.parametrize("generation", [2**53 - 1, 2**53, 2**63 - 1])
def test_source_generation_domain_roundtrip_and_canonical_wire(generation):
    value = replace(request(), actor_authority_generation=generation)
    sealed = signer().seal_request(value)
    assert signer().open_request(sealed) == value
    parsed = json.loads(sealed.payload)
    expected = generation if generation < 2**53 else str(generation)
    assert parsed["payload"]["actor_authority_generation"] == expected
    assert type(signer().open_request(sealed).actor_authority_generation) is int
    # The safe boundary retains precisely the pre-extension numeric bytes.
    if generation < 2**53:
        parsed["payload"]["actor_authority_generation"] = generation
        assert sealed.payload == canonical_mapping_bytes(parsed)


@pytest.mark.parametrize(
    "wire",
    [
        "1",
        str(2**53 - 1),
        "09007199254740992",
        "+9007199254740992",
        " 9007199254740992",
        "9007199254740992 ",
        "9.007199254740992e15",
        "9007199254740992.0",
        "９００７１９９２５４７４０９９２",
        "-9007199254740992",
        "",
        2**53,
    ],
)
def test_authenticated_noncanonical_generation_rejected(wire):
    doc = json.loads(signer().seal_request(request()).payload)
    doc["payload"]["actor_authority_generation"] = wire
    # json.dumps deliberately emits the forbidden unsafe JSON number too.
    payload = json.dumps(doc, separators=(",", ":"), sort_keys=True).encode()
    with pytest.raises(ERRORS):
        signer().open_request(reseal(payload))


def test_generation_nonexact_and_frozen_bypass_revalidated():
    class Number(int):
        pass

    class Text(str):
        pass

    for invalid in (True, 0, -1, 1.0, Number(2**53), Text(str(2**53))):
        with pytest.raises(ERRORS):
            replace(request(), actor_authority_generation=invalid)
        value = request()
        object.__setattr__(value, "actor_authority_generation", invalid)
        with pytest.raises(ERRORS):
            signer().seal_request(value)
    value = request()
    object.__setattr__(value, "actor_authority_generation", 2**63 - 1)
    assert signer().open_request(signer().seal_request(value)) == value


@pytest.mark.parametrize(
    "raw,band",
    [
        ("public", "low"),
        ("household", "moderate"),
        ("personal", "moderate"),
        ("sensitive", "high"),
        ("restricted", "restricted"),
    ],
)
def test_raw_memory_sensitivity_is_mandatory_and_matches_band(raw, band):
    value = replace(memory(), memory_source_sensitivity=raw, sensitivity=band)
    assert signer().open_request(signer().seal_request(value)) == value
    with pytest.raises(ERRORS):
        replace(value, sensitivity="unavailable")
    with pytest.raises(ERRORS):
        replace(value, memory_source_sensitivity=None)


@pytest.mark.parametrize(
    "changes",
    [
        {"memory_target_version": 1},
        {"memory_source_sensitivity": "personal"},
    ],
)
def test_actions_cannot_acquire_underlying_memory_metadata(changes):
    with pytest.raises(ERRORS):
        replace(request(), **changes)


@pytest.mark.parametrize(
    "changes",
    [
        {"memory_target_version": 1},
        {"memory_source_sensitivity": "unknown"},
        {"memory_source_sensitivity": b"personal"},
        {"memory_source_sensitivity": "public"},
    ],
)
def test_memory_metadata_constructor_and_authenticated_shape_reject_mismatch(changes):
    with pytest.raises(ERRORS):
        replace(memory(), **changes)
    if all(type(value) is not bytes for value in changes.values()):
        doc = json.loads(signer().seal_request(memory()).payload)
        doc["payload"].update(changes)
        with pytest.raises(ERRORS):
            signer().open_request(reseal(canonical_mapping_bytes(doc)))


@pytest.mark.parametrize("version", [1, 2**53 - 1])
@pytest.mark.parametrize("operation", ["replace", "delete"])
def test_memory_target_version_roundtrip_and_full_draft_identity(version, operation):
    data = draft().model_dump(mode="python") | {
        "operation": operation,
        "target_memory_id": UUID(int=90),
        "expected_version": version,
    }
    if operation == "delete":
        data.update(content=None, audience=None)
    original = MemoryProposalDraft.model_validate(data)
    before = original.model_dump(mode="python")
    identity = signer().commit_memory_draft(original)
    dumped = original.model_dump(mode="json")
    expected = primitive().commit_private(
        "owner.approval.memory-draft.identity.v1",
        canonical_mapping_bytes(dict(format=1, proposal_version=1, draft=dumped)),
    )
    assert identity == CommitmentValue(expected.algorithm, expected.key_id, expected.value_b64)
    assert original.model_dump(mode="python") == before
    value = replace(
        memory(),
        action=f"memory.{operation}",
        resource_id=UUID(int=90),
        memory_target_version=version,
        memory_draft_commitment=identity,
    )
    sealed = signer().seal_request(value)
    assert signer().open_request(sealed) == value
    assert json.loads(sealed.payload)["payload"]["memory_target_version"] == version


@pytest.mark.parametrize("version", [2**53, 2**63 - 1])
def test_unsafe_target_version_is_rejected_by_evidence_contract_and_draft_revalidation(version):
    data = draft().model_dump(mode="python") | {
        "operation": "replace",
        "target_memory_id": UUID(int=90),
        "expected_version": version,
    }
    with pytest.raises(ValueError):
        MemoryProposalDraft.model_validate(data)
    valid = MemoryProposalDraft.model_validate(data | {"expected_version": 1})
    forged = valid.model_copy(update={"expected_version": version})
    with pytest.raises(ERRORS):
        signer().commit_memory_draft(forged)
    with pytest.raises(ERRORS):
        replace(
            memory(),
            action="memory.replace",
            resource_id=UUID(int=90),
            memory_target_version=version,
        )


@pytest.mark.parametrize(
    "wire",
    [
        "1",
        str(2**53 - 1),
        "09007199254740992",
        "+9007199254740992",
        " 9007199254740992",
        "9007199254740992 ",
        "9.007199254740992e15",
        "９００７１９９２５４７４０９９２",
        "-9007199254740992",
        "",
        2**53,
        True,
        1.0,
    ],
)
def test_authenticated_target_version_noncanonical_wire_rejected(wire):
    value = replace(
        memory(), action="memory.replace", resource_id=UUID(int=90), memory_target_version=1
    )
    doc = json.loads(signer().seal_request(value).payload)
    doc["payload"]["memory_target_version"] = wire
    with pytest.raises(ERRORS):
        signer().open_request(
            reseal(json.dumps(doc, sort_keys=True, separators=(",", ":")).encode())
        )


@pytest.mark.parametrize("version", [None, True, 0, -1, 1.0, "1"])
def test_target_version_domain_is_exact_positive_for_replace_delete(version):
    for operation in ("replace", "delete"):
        with pytest.raises(ERRORS):
            replace(
                memory(),
                action=f"memory.{operation}",
                resource_id=UUID(int=90),
                memory_target_version=version,
            )


@pytest.mark.parametrize(
    "kind,field",
    [
        ("request", "memory_target_version"),
        ("request", "memory_source_sensitivity"),
        ("decision", "grant_consumed_at"),
    ],
)
def test_new_signed_members_have_no_legacy_default(kind, field):
    value = request() if kind == "request" else decision()
    sealed = getattr(signer(), f"seal_{kind}")(value)
    doc = json.loads(sealed.payload)
    del doc["payload"][field]
    with pytest.raises(ERRORS):
        getattr(signer(), f"open_{kind}")(reseal(canonical_mapping_bytes(doc), kind))


def test_memory_transition_time_is_distinct_from_original_consumed_grant_time():
    value = replace(
        decision(),
        key=memory().key,
        cause="memory_decision",
        decision_action_id=UUID(int=21),
        receipt_id=None,
        reviewed_at=NOW + timedelta(seconds=1),
        grant_consumed_at=NOW,
    )
    assert signer().open_decision(signer().seal_decision(value)) == value
    with pytest.raises(ERRORS):
        replace(value, grant_consumed_at=value.reviewed_at + timedelta(microseconds=1))
    with pytest.raises(ERRORS):
        replace(decision(), grant_consumed_at=NOW - timedelta(microseconds=1))


@pytest.mark.parametrize(
    "stamp",
    [NOW.replace(tzinfo=None), NOW.isoformat(), NOW.astimezone(timezone(timedelta(hours=1)))],
)
def test_original_grant_time_is_exact_utc(stamp):
    with pytest.raises(ERRORS):
        replace(decision(), grant_consumed_at=stamp)
