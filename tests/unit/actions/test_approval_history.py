"""Authored semantic boundary tests; execution requires root source release."""

from dataclasses import replace
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.actions import IdentityActionDraft, ValidatedActionProposal
from tuntun_contracts.policy import AssuranceLevel, AuthContext
from tuntun_core.services.actions.approval_history import AcceptedActionApprovalHistory
from tuntun_core.services.actions.proposals import StagedActionProposal

from tests.unit.actions import test_approval_evidence as evidence_support

ERRORS = (TypeError, ValueError, PermissionError)


def _proposal():
    request = evidence_support.request()
    return StagedActionProposal(
        validated=evidence_support.validated(),
        origin=request.origin,
        provenance_receipt_id=uuid4(),
        subject_authority_generation=request.actor_authority_generation,
        status="pending",
        execution_receipt_id=None,
        created_at=request.created_at,
        expires_at=request.expires_at,
    )


def _auth(proposal):
    return AuthContext(
        grant_id=uuid4(),
        subject_id=proposal.validated.binding.subject_id,
        binding=proposal.validated.binding,
        assurance=AssuranceLevel.CONFIRMED,
        assurance_source="explicit_confirmation",
        consumed_at=proposal.created_at + timedelta(seconds=1),
    )


class _Storage:
    """Scripted storage port, never a replacement authentication service."""

    def __init__(self, uow, request, *, original=None, error=None):
        self.uow = uow
        self.request = request
        self.original = original
        self.error = error
        self.calls = []
        self.writes = []

    def _read(self, operation, uow, key, household_id):
        assert uow is self.uow
        assert key == evidence_support.request().key
        assert household_id == evidence_support.request().household_id
        self.calls.append(operation)
        if self.error is not None:
            raise self.error

    async def require_initial_request_in_uow(self, uow, *, key, household_id):
        self._read("initial", uow, key, household_id)
        return self.request

    async def require_existing_decision_in_uow(self, uow, *, key, household_id):
        self._read("pair", uow, key, household_id)
        return None if self.request is None else (self.request, self.original)

    async def put_decision_in_uow(self, uow, value):
        assert uow is self.uow
        assert self.calls == ["initial"]
        value.__post_init__()
        self.writes.append(value)

    def __getattr__(self, name):
        raise AssertionError(f"unexpected storage operation: {name}")


def _service(*, request=None, legacy=False, original=None, error=None):
    uow = object()  # Any transaction operation is an error; caller owns it.
    request = None if legacy else request or evidence_support.request()
    storage = _Storage(uow, request, original=original, error=error)
    service = AcceptedActionApprovalHistory(evidence=storage, commitments=evidence_support.signer())
    return service, storage, uow


@pytest.mark.asyncio
async def test_request_preflight_requires_no_decision_and_never_writes():
    service, storage, uow = _service()
    assert await service.require_action_request_in_uow(uow, proposal=_proposal()) is None
    assert storage.calls == ["initial"]
    assert storage.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize("external", [False, True])
async def test_records_exact_original_consumed_auth_and_fixed_semantics(external):
    service, storage, uow = _service()
    proposal = _proposal()
    auth = _auth(proposal)
    claim, receipt = (uuid4(), None) if external else (None, uuid4())
    await service.record_accepted_action_in_uow(
        uow,
        proposal=proposal,
        auth=auth,
        claim_id=claim,
        receipt_id=receipt,
        enrollment_id=None,
    )
    assert len(storage.writes) == 1
    actual = storage.writes[0]
    assert actual.key == storage.request.key
    assert actual.household_id == storage.request.household_id
    assert (
        actual.request_commitment
        == evidence_support.signer().seal_request(storage.request).commitment
    )
    assert (actual.decision, actual.cause, actual.decision_action_id) == (
        "approved",
        "accepted_action",
        proposal.proposal_id,
    )
    assert actual.actor_subject_id == auth.subject_id
    assert actual.grant_id == auth.grant_id
    assert actual.reviewed_at == actual.grant_consumed_at == auth.consumed_at
    assert (actual.claim_id, actual.receipt_id, actual.enrollment_id) == (claim, receipt, None)


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ["preflight", "record", "replay"])
async def test_only_storage_canonical_legacy_none_skips_without_write(operation):
    service, storage, uow = _service(legacy=True)
    proposal = _proposal()
    if operation == "preflight":
        await service.require_action_request_in_uow(uow, proposal=proposal)
    elif operation == "record":
        await service.record_accepted_action_in_uow(
            uow,
            proposal=proposal,
            auth=_auth(proposal),
            claim_id=None,
            receipt_id=uuid4(),
            enrollment_id=None,
        )
    else:
        original_grant_id = await service.require_accepted_action_in_uow(
            uow,
            proposal=proposal,
            claim_id=None,
            receipt_id=uuid4(),
            grant_id=uuid4(),
        )
        assert original_grant_id is None
    assert storage.calls == ["pair" if operation == "replay" else "initial"]
    assert storage.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ["preflight", "record", "replay"])
async def test_storage_authentication_failure_is_not_legacy(operation):
    error = PermissionError("signed request unavailable")
    service, storage, uow = _service(error=error)
    proposal = _proposal()
    with pytest.raises(PermissionError) as caught:
        if operation == "preflight":
            await service.require_action_request_in_uow(uow, proposal=proposal)
        elif operation == "record":
            await service.record_accepted_action_in_uow(
                uow,
                proposal=proposal,
                auth=_auth(proposal),
                claim_id=None,
                receipt_id=uuid4(),
                enrollment_id=None,
            )
        else:
            await service.require_accepted_action_in_uow(
                uow, proposal=proposal, claim_id=None, receipt_id=uuid4()
            )
    assert caught.value is error
    assert storage.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field,value",
    [
        ("actor_subject_id", UUID(int=99)),
        ("actor_authority_generation", 2),
        ("required_assurance", AssuranceLevel.PASSKEY_VERIFIED),
        ("household_id", UUID(int=99)),
        ("action", "timer.cancel"),
        ("resource_type", "other"),
        ("parameter_commitment", replace(evidence_support.commitment(), key_id="other-key")),
        ("session_id", UUID(int=99)),
        ("turn_id", UUID(int=99)),
        ("idempotency_key", UUID(int=99)),
        ("resource_id", UUID(int=99)),
        ("resource_scope", "timer:other"),
        ("policy_version", "other"),
        ("origin", "local"),
        ("created_at", evidence_support.NOW - timedelta(seconds=1)),
        ("expires_at", evidence_support.NOW + timedelta(minutes=6)),
    ],
)
@pytest.mark.parametrize("operation", ["preflight", "record", "replay"])
async def test_signed_request_must_match_every_staged_binding(field, value, operation):
    request = replace(evidence_support.request(), **{field: value})
    original = replace(
        evidence_support.decision(),
        request_commitment=evidence_support.signer().seal_request(request).commitment,
    )
    service, storage, uow = _service(request=request, original=original)
    proposal = _proposal()
    with pytest.raises(ERRORS):
        if operation == "preflight":
            await service.require_action_request_in_uow(uow, proposal=proposal)
        elif operation == "record":
            await service.record_accepted_action_in_uow(
                uow,
                proposal=proposal,
                auth=_auth(proposal),
                claim_id=None,
                receipt_id=original.receipt_id,
                enrollment_id=None,
            )
        else:
            await service.require_accepted_action_in_uow(
                uow, proposal=proposal, claim_id=None, receipt_id=original.receipt_id
            )
    assert storage.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "claim,receipt,enrollment",
    [
        (None, None, None),
        (UUID(int=30), UUID(int=31), None),
        (UUID(int=30), None, UUID(int=32)),
        (None, UUID(int=31), UUID(int=32)),
    ],
)
async def test_workflow_shape_is_not_caller_selectable(claim, receipt, enrollment):
    service, storage, uow = _service()
    proposal = _proposal()
    with pytest.raises(ERRORS):
        await service.record_accepted_action_in_uow(
            uow,
            proposal=proposal,
            auth=_auth(proposal),
            claim_id=claim,
            receipt_id=receipt,
            enrollment_id=enrollment,
        )
    assert storage.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize("external", [False, True])
async def test_replay_preserves_original_grant_and_time_without_retry_auth_api(external):
    original = replace(
        evidence_support.decision(),
        request_commitment=evidence_support.signer()
        .seal_request(evidence_support.request())
        .commitment,
        claim_id=uuid4() if external else None,
        receipt_id=None if external else uuid4(),
    )
    service, storage, uow = _service(original=original)
    original_grant_id = await service.require_accepted_action_in_uow(
        uow,
        proposal=_proposal(),
        claim_id=original.claim_id,
        receipt_id=original.receipt_id,
        grant_id=original.grant_id,
    )
    assert type(original_grant_id) is UUID
    assert original_grant_id == original.grant_id
    assert storage.calls == ["pair"]
    assert storage.original is original
    assert storage.writes == []
    with pytest.raises(PermissionError, match="approval_original_decision_mismatch"):
        await service.require_accepted_action_in_uow(
            uow,
            proposal=_proposal(),
            claim_id=original.claim_id,
            receipt_id=original.receipt_id,
            grant_id=uuid4(),
        )
    with pytest.raises(TypeError):
        await service.require_accepted_action_in_uow(
            uow,
            proposal=_proposal(),
            claim_id=original.claim_id,
            receipt_id=original.receipt_id,
            auth=_auth(_proposal()),
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("field", ["grant_id", "subject_id", "binding"])
async def test_forged_auth_model_copy_is_revalidated(field):
    service, storage, uow = _service()
    proposal = _proposal()
    auth = _auth(proposal)
    bad = None if field != "binding" else auth.binding.model_copy(update={"turn_id": uuid4()})
    with pytest.raises(ERRORS):
        await service.record_accepted_action_in_uow(
            uow,
            proposal=proposal,
            auth=auth.model_copy(update={field: bad}),
            claim_id=None,
            receipt_id=uuid4(),
            enrollment_id=None,
        )
    assert storage.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field,value",
    [
        ("household_id", UUID(int=90)),
        ("proposal_id", UUID(int=90)),
        ("turn_id", UUID(int=90)),
        ("idempotency_key", UUID(int=90)),
        ("action_name", "timer.cancel"),
        ("resource_type", "other"),
        ("resource_id", UUID(int=90)),
        ("policy_version", "other"),
        ("session_id", UUID(int=90)),
        ("subject_id", UUID(int=90)),
    ],
)
async def test_record_rejects_valid_auth_with_different_exact_binding(field, value):
    service, storage, uow = _service()
    proposal = _proposal()
    auth = _auth(proposal)
    data = auth.model_dump(mode="python")
    data["binding"][field] = value
    if field == "subject_id":
        data["subject_id"] = value
    changed = AuthContext.model_validate(data)
    with pytest.raises(ERRORS):
        await service.record_accepted_action_in_uow(
            uow,
            proposal=proposal,
            auth=changed,
            claim_id=None,
            receipt_id=uuid4(),
            enrollment_id=None,
        )
    assert storage.writes == []


@pytest.mark.asyncio
async def test_record_checks_parameter_commitment_not_only_ordinary_binding_fields():
    service, storage, uow = _service()
    proposal = _proposal()
    auth = _auth(proposal)
    data = auth.model_dump(mode="python")
    data["binding"]["parameter_commitment"]["key_id"] = "another-key"
    changed = AuthContext.model_validate(data)
    with pytest.raises(ERRORS):
        await service.record_accepted_action_in_uow(
            uow,
            proposal=proposal,
            auth=changed,
            claim_id=None,
            receipt_id=uuid4(),
            enrollment_id=None,
        )
    assert storage.writes == []


def _enrollment():
    base = _proposal()
    request = replace(
        evidence_support.request(),
        action="identity.enroll",
        kind="identity_enrollment",
        resource_type="identity",
        resource_id=UUID(int=3),
        target_subject_id=UUID(int=3),
        resource_scope="identity:00000000-0000-0000-0000-000000000003",
    )
    draft = IdentityActionDraft(
        proposal_id=request.key.request_id,
        schema_version="1.0",
        action_name=request.action,
        resource_type=request.resource_type,
        resource_id=request.resource_id,
        parameters_commitment=base.validated.draft.parameters_commitment,
        uncertainty_micros=0,
        expires_at=request.expires_at,
        idempotency_key=request.idempotency_key,
        subject_id=request.target_subject_id,
        modality="face",
        expected_profile_version=1,
        expected_consent_receipt_id=uuid4(),
        reenrollment_days=30,
    )
    binding = base.validated.binding.model_copy(
        update={
            "action_name": request.action,
            "resource_type": request.resource_type,
            "resource_id": request.resource_id,
        }
    )
    validated = ValidatedActionProposal(
        draft=draft,
        binding=binding,
        resource_scope=request.resource_scope,
        required_assurance="confirmed",
    )
    return request, replace(base, validated=validated)


@pytest.mark.asyncio
@pytest.mark.parametrize("missing", [False, True])
async def test_identity_local_requires_and_preserves_exact_enrollment_id(missing):
    request, proposal = _enrollment()
    service, storage, uow = _service(request=request)
    enrollment = None if missing else uuid4()
    arguments = dict(
        proposal=proposal,
        auth=_auth(proposal),
        claim_id=None,
        receipt_id=uuid4(),
        enrollment_id=enrollment,
    )
    if missing:
        with pytest.raises(ERRORS):
            await service.record_accepted_action_in_uow(uow, **arguments)
        assert storage.writes == []
    else:
        await service.record_accepted_action_in_uow(uow, **arguments)
        assert storage.writes[0].enrollment_id == enrollment
        storage.original = storage.writes.pop()
        storage.calls.clear()
        await service.require_accepted_action_in_uow(
            uow, proposal=proposal, claim_id=None, receipt_id=arguments["receipt_id"]
        )
        assert storage.calls == ["pair"]
        assert storage.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize("damage", ["actor", "workflow", "enrollment", "cause"])
async def test_replay_rejects_wrong_original_semantics(damage):
    original = replace(
        evidence_support.decision(),
        request_commitment=evidence_support.signer()
        .seal_request(evidence_support.request())
        .commitment,
    )
    receipt = original.receipt_id
    if damage == "actor":
        original = replace(original, actor_subject_id=uuid4())
    elif damage == "workflow":
        receipt = uuid4()
    elif damage == "enrollment":
        original = replace(original, enrollment_id=uuid4())
    else:
        # Deliberate frozen-dataclass bypass exercises exact revalidation.
        object.__setattr__(original, "cause", "memory_decision")
    service, storage, uow = _service(original=original)
    with pytest.raises(ERRORS):
        await service.require_accepted_action_in_uow(
            uow, proposal=_proposal(), claim_id=None, receipt_id=receipt
        )
    assert storage.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ["preflight", "record", "replay"])
@pytest.mark.parametrize("damage", ["outer_type", "generation_bool", "draft_binding", "draft_type"])
async def test_all_semantic_methods_revalidate_staged_and_nested_models(operation, damage):
    original = replace(
        evidence_support.decision(),
        request_commitment=evidence_support.signer()
        .seal_request(evidence_support.request())
        .commitment,
    )
    service, storage, uow = _service(original=original)
    proposal = _proposal()
    auth = _auth(proposal)
    if damage == "outer_type":
        proposal = object()
    elif damage == "generation_bool":
        proposal = replace(proposal, subject_authority_generation=True)
    else:
        updates = (
            {"resource_id": uuid4()} if damage == "draft_binding" else {"duration_seconds": True}
        )
        draft = proposal.validated.draft.model_copy(update=updates)
        proposal = replace(
            proposal,
            validated=proposal.validated.model_copy(update={"draft": draft}),
        )
    with pytest.raises(ERRORS):
        if operation == "preflight":
            await service.require_action_request_in_uow(uow, proposal=proposal)
        elif operation == "record":
            await service.record_accepted_action_in_uow(
                uow,
                proposal=proposal,
                auth=auth,
                claim_id=None,
                receipt_id=original.receipt_id,
                enrollment_id=None,
            )
        else:
            await service.require_accepted_action_in_uow(
                uow, proposal=proposal, claim_id=None, receipt_id=original.receipt_id
            )
    assert storage.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize("offset", [timedelta(microseconds=-1), timedelta(minutes=5)])
async def test_record_requires_original_consumption_within_signed_request_interval(offset):
    service, storage, uow = _service()
    proposal = _proposal()
    auth = _auth(proposal).model_copy(update={"consumed_at": proposal.created_at + offset})
    with pytest.raises(ERRORS):
        await service.record_accepted_action_in_uow(
            uow,
            proposal=proposal,
            auth=auth,
            claim_id=None,
            receipt_id=uuid4(),
            enrollment_id=None,
        )
    assert storage.writes == []


@pytest.mark.asyncio
async def test_record_accepts_consumption_at_exact_request_creation():
    service, storage, uow = _service()
    proposal = _proposal()
    auth = _auth(proposal).model_copy(update={"consumed_at": proposal.created_at})
    await service.record_accepted_action_in_uow(
        uow,
        proposal=proposal,
        auth=auth,
        claim_id=None,
        receipt_id=uuid4(),
        enrollment_id=None,
    )
    assert storage.writes[0].reviewed_at == proposal.created_at


@pytest.mark.asyncio
async def test_replay_rejects_format1_pair_without_decision():
    service, storage, uow = _service(original=None)
    with pytest.raises(ERRORS):
        await service.require_accepted_action_in_uow(
            uow, proposal=_proposal(), claim_id=None, receipt_id=uuid4()
        )
    assert storage.calls == ["pair"]
    assert storage.writes == []


@pytest.mark.asyncio
async def test_replay_rejects_other_original_request_commitment():
    original = evidence_support.decision()
    service, storage, uow = _service(original=original)
    with pytest.raises(ERRORS):
        await service.require_accepted_action_in_uow(
            uow, proposal=_proposal(), claim_id=None, receipt_id=original.receipt_id
        )
    assert storage.writes == []


@pytest.mark.asyncio
async def test_preflight_does_not_narrow_existing_large_actor_generation():
    generation = 2**63
    request = replace(evidence_support.request(), actor_authority_generation=generation)
    service, storage, uow = _service(request=request)
    await service.require_action_request_in_uow(
        uow, proposal=replace(_proposal(), subject_authority_generation=generation)
    )
    assert storage.calls == ["initial"]
    assert storage.writes == []


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ["record", "replay"])
async def test_identity_enrollment_rejects_external_claim_without_enrollment(operation):
    request, proposal = _enrollment()
    claim = uuid4()
    original = replace(
        evidence_support.decision(),
        request_commitment=evidence_support.signer().seal_request(request).commitment,
        claim_id=claim,
        receipt_id=None,
        enrollment_id=None,
    )
    service, storage, uow = _service(request=request, original=original)
    with pytest.raises(ERRORS):
        if operation == "record":
            await service.record_accepted_action_in_uow(
                uow,
                proposal=proposal,
                auth=_auth(proposal),
                claim_id=claim,
                receipt_id=None,
                enrollment_id=None,
            )
        else:
            await service.require_accepted_action_in_uow(
                uow,
                proposal=proposal,
                claim_id=claim,
                receipt_id=None,
            )
    assert storage.writes == []
