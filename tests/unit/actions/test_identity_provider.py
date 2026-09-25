"""Pure mapping/result checks, not enrollment authority or generated-ID proof."""

from base64 import b64encode
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.actions import (
    ActionBinding,
    ActionReceipt,
    IdentityActionDraft,
    ValidatedActionProposal,
)
from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.domain.profile import (
    CancelEnrollment,
    EnrollmentSession,
    Modality,
    RequestEnrollment,
)
from tuntun_core.services.actions.local_execution import LocalActionExecution
from tuntun_core.services.actions.providers.identity import IdentityLocalActionProvider

NOW = datetime(2026, 9, 22, tzinfo=UTC)
ERRORS = (PermissionError, ValueError, TypeError)


def _proposal(*, cancel=False, modality="face"):
    target, enrollment = UUID(int=3), UUID(int=4)
    draft = IdentityActionDraft(
        proposal_id=UUID(int=1),
        schema_version="1.0",
        action_name="identity.enrollment.cancel" if cancel else "identity.enroll",
        resource_type="identity",
        resource_id=enrollment if cancel else target,
        parameters_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="synthetic-v1",
            value_b64=b64encode(bytes(range(32))).decode("ascii"),
        ),
        uncertainty_micros=0,
        expires_at=NOW + timedelta(minutes=5),
        idempotency_key=UUID(int=5),
        subject_id=target,
        modality=None if cancel else modality,
        enrollment_id=enrollment if cancel else None,
        expected_profile_version=None if cancel else 7,
        expected_consent_receipt_id=None if cancel else UUID(int=6),
        reenrollment_days=None if cancel else 90,
    )
    binding = ActionBinding(
        household_id=UUID(int=7),
        proposal_id=draft.proposal_id,
        turn_id=UUID(int=8),
        idempotency_key=draft.idempotency_key,
        action_name=draft.action_name,
        resource_type=draft.resource_type,
        resource_id=draft.resource_id,
        parameter_commitment=draft.parameters_commitment,
        policy_version="phase1-v1",
        session_id=UUID(int=9),
        subject_id=UUID(int=10),
    )
    return ValidatedActionProposal(
        draft=draft,
        binding=binding,
        resource_scope=f"identity:{draft.resource_id}",
        required_assurance="passkey_verified",
    )


def _auth(proposal):
    return AuthContext(
        grant_id=UUID(int=11),
        subject_id=proposal.binding.subject_id,
        binding=proposal.binding,
        assurance=AssuranceLevel.PASSKEY_VERIFIED,
        assurance_source="passkey",
        consumed_at=NOW,
    )


def _session(proposal, *, modality=Modality.FACE):
    draft = proposal.draft
    cancel = draft.action_name == "identity.enrollment.cancel"
    return EnrollmentSession(
        id=draft.enrollment_id if cancel else UUID(int=12),
        household_id=proposal.binding.household_id,
        subject_id=draft.subject_id,
        modality=modality,
        state="cancelled" if cancel else "requested",
        consent_receipt_id=UUID(int=6),
        reenrollment_days=90,
        created_at=NOW,
        expires_at=NOW + timedelta(minutes=30),
        closed_at=NOW if cancel else None,
    )


def _receipt(proposal):
    return ActionReceipt(
        receipt_id=UUID(int=13),
        proposal_id=proposal.binding.proposal_id,
        household_id=proposal.binding.household_id,
        action_name=proposal.binding.action_name,
        resource_scope=proposal.resource_scope,
        resource_id=proposal.binding.resource_id,
        idempotency_key=proposal.binding.idempotency_key,
        outcome="executed",
        reason_code="identity.executed",
        occurred_at=NOW,
    )


class _Enrollment:
    def __init__(self, result, *, error=None):
        self.result, self.error = result, error
        self.calls = []

    async def request_in_uow(self, uow, command, auth):
        assert type(command) is RequestEnrollment
        self.calls.append(("request", uow, command, auth))
        if self.error is not None:
            raise self.error
        return self.result

    async def cancel_in_uow(self, uow, command, auth):
        assert type(command) is CancelEnrollment
        self.calls.append(("cancel", uow, command, auth))
        if self.error is not None:
            raise self.error
        return self.result

    def __getattr__(self, name):
        raise AssertionError(f"unexpected enrollment API: {name}")


class _Receipts:
    def __init__(self, result, *, error=None):
        self.result, self.error = result, error
        self.calls = []

    def executed(self, proposal, *, provider_name):
        self.calls.append((proposal, provider_name))
        if self.error is not None:
            raise self.error
        return self.result


@pytest.mark.asyncio
@pytest.mark.parametrize("cancel", [False, True])
@pytest.mark.parametrize("modality", [Modality.FACE, Modality.VOICE])
async def test_exact_command_result_and_original_context_mapping(cancel, modality):
    proposal = _proposal(cancel=cancel, modality=modality.value)
    auth, uow = _auth(proposal), object()
    session = _session(proposal, modality=modality)
    enrollments, receipts = _Enrollment(session), _Receipts(_receipt(proposal))
    provider = IdentityLocalActionProvider(enrollments, receipts)
    result = await provider.execute_in_uow(uow, proposal, auth)
    assert type(result) is LocalActionExecution
    assert result.receipt == receipts.result
    assert result.enrollment_id == (None if cancel else session.id)
    assert provider.action_names == frozenset({"identity.enroll", "identity.enrollment.cancel"})
    assert len(enrollments.calls) == 1
    operation, supplied_uow, command, supplied_auth = enrollments.calls[0]
    assert operation == ("cancel" if cancel else "request")
    assert supplied_uow is uow and supplied_auth is auth
    assert command.subject_id == proposal.draft.subject_id != auth.subject_id
    assert command.action_binding == proposal.binding
    if cancel:
        assert command.enrollment_id == proposal.draft.enrollment_id
    else:
        assert command.modality is modality
        assert command.expected_profile_version == 7
        assert command.expected_consent_receipt_id == proposal.draft.expected_consent_receipt_id
        assert command.reenrollment_days == 90
    assert receipts.calls == [(proposal, "identity")]


@pytest.mark.asyncio
@pytest.mark.parametrize("cancel", [False, True])
@pytest.mark.parametrize(
    "field,value",
    [
        ("id", "not-a-uuid"),
        ("household_id", UUID(int=90)),
        ("subject_id", UUID(int=90)),
        ("state", "capturing"),
        ("modality", "face"),
        ("reenrollment_days", True),
        ("subject_is_child", 1),
        ("created_at", NOW.replace(tzinfo=None)),
        ("synthetic_template_id", "not-a-uuid"),
    ],
)
async def test_rejects_malformed_or_mismatched_session_before_receipt(cancel, field, value):
    proposal = _proposal(cancel=cancel)
    session = _session(proposal).model_copy(update={field: value})
    enrollments, receipts = _Enrollment(session), _Receipts(_receipt(proposal))
    with pytest.raises(ERRORS):
        await IdentityLocalActionProvider(enrollments, receipts).execute_in_uow(
            object(), proposal, _auth(proposal)
        )
    assert len(enrollments.calls) == 1
    assert receipts.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field,value",
    [
        ("modality", Modality.VOICE),
        ("consent_receipt_id", UUID(int=90)),
        ("consent_receipt_id", None),
        ("reenrollment_days", 180),
    ],
)
async def test_create_result_must_match_consent_modality_and_reenrollment(field, value):
    proposal = _proposal()
    session = _session(proposal).model_copy(update={field: value})
    enrollments, receipts = _Enrollment(session), _Receipts(_receipt(proposal))
    with pytest.raises(ERRORS):
        await IdentityLocalActionProvider(enrollments, receipts).execute_in_uow(
            object(), proposal, _auth(proposal)
        )
    assert receipts.calls == []


@pytest.mark.asyncio
async def test_cancel_result_must_be_exact_requested_enrollment():
    proposal = _proposal(cancel=True)
    enrollments = _Enrollment(_session(proposal).model_copy(update={"id": uuid4()}))
    receipts = _Receipts(_receipt(proposal))
    with pytest.raises(ERRORS):
        await IdentityLocalActionProvider(enrollments, receipts).execute_in_uow(
            object(), proposal, _auth(proposal)
        )
    assert receipts.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize("result", [None, {}, object()])
async def test_non_session_result_rejected(result):
    proposal = _proposal()
    enrollments, receipts = _Enrollment(result), _Receipts(_receipt(proposal))
    with pytest.raises(ERRORS):
        await IdentityLocalActionProvider(enrollments, receipts).execute_in_uow(
            object(), proposal, _auth(proposal)
        )
    assert receipts.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "damage",
    [
        "proposal_type",
        "draft_type",
        "auth_type",
        "scope",
        "draft_shape",
        "binding",
        "auth_shape",
        "auth_binding",
        "auth_parameter",
        "nested_binding_type",
    ],
)
async def test_input_rejection_precedes_service_and_receipt(damage):
    proposal = _proposal()
    auth = _auth(proposal)
    enrollments, receipts = _Enrollment(_session(proposal)), _Receipts(_receipt(proposal))
    if damage == "proposal_type":
        proposal = proposal.model_dump(mode="python")
    elif damage == "draft_type":
        proposal = proposal.model_copy(update={"draft": proposal.draft.model_dump(mode="python")})
    elif damage == "auth_type":
        auth = auth.model_dump(mode="python")
    elif damage == "scope":
        proposal = proposal.model_copy(update={"resource_scope": "identity:singleton"})
    elif damage == "draft_shape":
        proposal = proposal.model_copy(
            update={"draft": proposal.draft.model_copy(update={"expected_profile_version": 0})}
        )
    elif damage == "binding":
        proposal = proposal.model_copy(
            update={"binding": proposal.binding.model_copy(update={"resource_id": uuid4()})}
        )
    elif damage == "auth_shape":
        auth = auth.model_copy(update={"grant_id": None})
    elif damage == "auth_binding":
        auth = auth.model_copy(
            update={"binding": auth.binding.model_copy(update={"turn_id": uuid4()})}
        )
    elif damage == "auth_parameter":
        auth = auth.model_copy(
            update={
                "binding": auth.binding.model_copy(
                    update={
                        "parameter_commitment": auth.binding.parameter_commitment.model_copy(
                            update={"key_id": "another-key"}
                        )
                    }
                )
            }
        )
    else:
        proposal = proposal.model_copy(
            update={"binding": proposal.binding.model_dump(mode="python")}
        )
    with pytest.raises(ERRORS):
        await IdentityLocalActionProvider(enrollments, receipts).execute_in_uow(
            object(), proposal, auth
        )
    assert enrollments.calls == receipts.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize("cancel", [False, True])
async def test_enrollment_failure_propagates_without_receipt_or_committing_api(cancel):
    proposal = _proposal(cancel=cancel)
    error = RuntimeError("synthetic enrollment failure")
    enrollments = _Enrollment(_session(proposal), error=error)
    receipts = _Receipts(_receipt(proposal))
    with pytest.raises(RuntimeError) as caught:
        await IdentityLocalActionProvider(enrollments, receipts).execute_in_uow(
            object(), proposal, _auth(proposal)
        )
    assert caught.value is error
    assert len(enrollments.calls) == 1
    assert receipts.calls == []


@pytest.mark.asyncio
async def test_receipt_failure_propagates_after_valid_service_result():
    proposal = _proposal()
    error = RuntimeError("synthetic receipt failure")
    enrollments = _Enrollment(_session(proposal))
    receipts = _Receipts(_receipt(proposal), error=error)
    with pytest.raises(RuntimeError) as caught:
        await IdentityLocalActionProvider(enrollments, receipts).execute_in_uow(
            object(), proposal, _auth(proposal)
        )
    assert caught.value is error
    assert len(enrollments.calls) == len(receipts.calls) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field,value",
    [
        ("proposal_id", UUID(int=90)),
        ("household_id", UUID(int=90)),
        ("action_name", "timer.create"),
        ("resource_scope", "identity:other"),
        ("resource_id", UUID(int=90)),
        ("idempotency_key", UUID(int=90)),
        ("outcome", "denied"),
        ("occurred_at", NOW.replace(tzinfo=None)),
    ],
)
async def test_receipt_factory_result_is_revalidated(field, value):
    proposal = _proposal()
    enrollments = _Enrollment(_session(proposal))
    receipts = _Receipts(_receipt(proposal).model_copy(update={field: value}))
    with pytest.raises(ERRORS):
        await IdentityLocalActionProvider(enrollments, receipts).execute_in_uow(
            object(), proposal, _auth(proposal)
        )
    assert len(enrollments.calls) == len(receipts.calls) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field,value",
    [
        ("household_id", UUID(int=90)),
        ("proposal_id", UUID(int=90)),
        ("turn_id", UUID(int=90)),
        ("idempotency_key", UUID(int=90)),
        ("action_name", "identity.enrollment.cancel"),
        ("resource_type", "timer"),
        ("resource_id", UUID(int=90)),
        ("policy_version", "different-policy"),
        ("session_id", UUID(int=90)),
        ("subject_id", UUID(int=90)),
    ],
)
async def test_all_auth_binding_fields_checked_before_enrollment(field, value):
    proposal = _proposal()
    data = _auth(proposal).model_dump(mode="python")
    data["binding"][field] = value
    if field == "subject_id":
        data["subject_id"] = value
    auth = AuthContext.model_validate(data, strict=True)
    enrollments, receipts = _Enrollment(_session(proposal)), _Receipts(_receipt(proposal))
    with pytest.raises(ERRORS):
        await IdentityLocalActionProvider(enrollments, receipts).execute_in_uow(
            object(), proposal, auth
        )
    assert enrollments.calls == receipts.calls == []


@pytest.mark.asyncio
async def test_session_subclass_is_not_exact_result():
    class DerivedSession(EnrollmentSession):
        pass

    proposal = _proposal()
    session = DerivedSession.model_validate(_session(proposal).model_dump(mode="python"))
    enrollments, receipts = _Enrollment(session), _Receipts(_receipt(proposal))
    with pytest.raises(ERRORS):
        await IdentityLocalActionProvider(enrollments, receipts).execute_in_uow(
            object(), proposal, _auth(proposal)
        )
    assert receipts.calls == []


@pytest.mark.asyncio
async def test_unrelated_action_is_rejected_before_enrollment():
    proposal = _proposal()
    auth = _auth(proposal)
    altered = proposal.model_copy(
        update={"draft": proposal.draft.model_copy(update={"action_name": "timer.create"})}
    )
    enrollments, receipts = _Enrollment(_session(proposal)), _Receipts(_receipt(proposal))
    with pytest.raises(ERRORS):
        await IdentityLocalActionProvider(enrollments, receipts).execute_in_uow(
            object(), altered, auth
        )
    assert enrollments.calls == receipts.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize("receipt", [None, {}, object()])
async def test_nonreceipt_factory_result_is_rejected(receipt):
    proposal = _proposal()
    enrollments, receipts = _Enrollment(_session(proposal)), _Receipts(receipt)
    with pytest.raises(ERRORS):
        await IdentityLocalActionProvider(enrollments, receipts).execute_in_uow(
            object(), proposal, _auth(proposal)
        )
    assert len(enrollments.calls) == len(receipts.calls) == 1
