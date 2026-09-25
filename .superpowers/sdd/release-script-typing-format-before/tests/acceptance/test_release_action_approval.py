from __future__ import annotations

import asyncio
import base64
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
import rfc8785
from sqlalchemy.engine import Engine
from tuntun_contracts.actions import (
    ActionReceipt,
    FamilyStageReviewActionDraft,
    ReleaseP1R0ActionDraft,
)
from tuntun_contracts.base import Commitment
from tuntun_contracts.commitments import commit_private
from tuntun_contracts.memory import ProposalContext
from tuntun_contracts.policy import (
    AssuranceLevel,
    AuthContext,
    AuthenticationRequest,
    AuthenticationResponse,
)
from tuntun_core.services.actions.parameter_binding import ActionParameterBindingVerifier
from tuntun_core.services.actions.providers.external import external_service_action_parameters
from tuntun_core.services.actions.receipts import ActionReceiptValidator
from tuntun_core.services.auth.local import LocalCredentialBootstrapService
from tuntun_core.services.policy.action_registry import ActionRegistry

from scripts.approve_family_review import (
    FamilyReviewApprovalRequest,
    PersistedFamilyReviewApprovalService,
)
from scripts.approve_p1r0 import P1R0ApprovalRequest, PersistedP1R0ApprovalService
from scripts.record_family_stage import family_stage_resource_id
from scripts.release_action_approval import (
    PersistedReleaseActionReceiptVerifier,
    ReleaseActionExecution,
)
from tests.integration.actions.test_external_execution import (
    _NOW as ACTION_NOW,
)
from tests.integration.actions.test_external_execution import (
    _OWNER_PASSKEY_SECRET,
    _build_environment,
    _seed_owner_authority,
)

VERSION = "0.1.0-beta.1"
COMMIT = "a" * 40
REVIEWED_STAGE_SHA256 = "b" * 64
PARAMETER_ROOT = bytes(range(32))
PARAMETER_KEY_ID = "action-parameters-root-test-v1"
APPROVED_AT = ACTION_NOW
EXPIRES_AT = ACTION_NOW + timedelta(minutes=5)


@pytest.mark.parametrize(
    ("dependency", "required_method"),
    (
        ("action_flow", "execute_family_review"),
        ("receipt_verifier", "commitment"),
        ("receipt_verifier", "verify_owner"),
    ),
)
@pytest.mark.parametrize("fault", ("missing", "noncallable"))
def test_family_review_approval_service_rejects_malformed_dependency_roles(
    dependency: str,
    required_method: str,
    fault: str,
) -> None:
    action_flow = SimpleNamespace(execute_family_review=lambda *_args: None)
    receipt_verifier = SimpleNamespace(
        commitment=lambda *_args: None,
        verify_owner=lambda *_args: None,
    )
    target = action_flow if dependency == "action_flow" else receipt_verifier
    if fault == "missing":
        delattr(target, required_method)
    else:
        setattr(target, required_method, object())

    with pytest.raises(
        TypeError,
        match="^production family review approval dependencies required$",
    ):
        PersistedFamilyReviewApprovalService(action_flow, receipt_verifier)


@pytest.mark.parametrize(
    ("dependency", "required_method"),
    (
        ("action_flow", "execute_p1r0"),
        ("receipt_verifier", "commitment"),
        ("receipt_verifier", "verify"),
    ),
)
@pytest.mark.parametrize("fault", ("missing", "noncallable"))
def test_p1r0_approval_service_rejects_malformed_dependency_roles(
    dependency: str,
    required_method: str,
    fault: str,
) -> None:
    action_flow = SimpleNamespace(execute_p1r0=lambda *_args: None)
    receipt_verifier = SimpleNamespace(
        commitment=lambda *_args: None,
        verify=lambda *_args: None,
    )
    target = action_flow if dependency == "action_flow" else receipt_verifier
    if fault == "missing":
        delattr(target, required_method)
    else:
        setattr(target, required_method, object())

    with pytest.raises(
        TypeError,
        match="^production P1R0 approval dependencies required$",
    ):
        PersistedP1R0ApprovalService(action_flow, receipt_verifier)


def test_family_review_verifier_reopens_persisted_owner_passkey_receipt(
    migrated_sqlcipher_engine: Any,
) -> None:
    draft = _family_review_draft()
    state = asyncio.run(_executed_release_authority(migrated_sqlcipher_engine.engine, draft))
    try:
        assert (
            state.verifier.commitment(
                "release.family_stage.review",
                dict(external_service_action_parameters(draft)),
            )
            == draft.parameters_commitment
        )

        auth = state.verifier.verify_owner(
            state.receipt.receipt_id,
            state.proposal.validated.binding,
            APPROVED_AT,
        )

        assert auth.subject_id == state.proposal.validated.binding.subject_id
        assert auth.binding == state.proposal.validated.binding
        assert auth.assurance is AssuranceLevel.PASSKEY_VERIFIED
        assert auth.assurance_source == "passkey"
        assert auth.consumed_at == APPROVED_AT
    finally:
        state.verifier.close()


def test_family_review_verifier_fails_closed_on_substituted_state(
    migrated_sqlcipher_engine: Any,
) -> None:
    draft = _family_review_draft()
    state = asyncio.run(_executed_release_authority(migrated_sqlcipher_engine.engine, draft))
    wrong_binding = state.proposal.validated.binding.model_copy(update={"idempotency_key": uuid4()})
    try:
        with pytest.raises(PermissionError, match="release action receipt"):
            state.verifier.verify_owner(state.receipt.receipt_id, wrong_binding, APPROVED_AT)

        with pytest.raises(PermissionError, match="release action receipt"):
            state.verifier.verify_owner(uuid4(), state.proposal.validated.binding, APPROVED_AT)

        with pytest.raises(PermissionError, match="release action receipt"):
            state.verifier.commitment(
                "release.p1r0",
                dict(external_service_action_parameters(draft)),
            )
    finally:
        state.verifier.close()


def test_family_review_verifier_requires_current_candidate_and_owner_chain(
    migrated_sqlcipher_engine: Any,
) -> None:
    draft = _family_review_draft()
    wrong_candidate_state = asyncio.run(
        _executed_release_authority(
            migrated_sqlcipher_engine.engine,
            draft,
            current_candidate=("0.1.0-other", COMMIT),
        )
    )
    try:
        with pytest.raises(PermissionError, match="release action receipt"):
            wrong_candidate_state.verifier.verify_owner(
                wrong_candidate_state.receipt.receipt_id,
                wrong_candidate_state.proposal.validated.binding,
                APPROVED_AT,
            )
    finally:
        wrong_candidate_state.verifier.close()

    current_owner_state = asyncio.run(
        _executed_release_authority(
            migrated_sqlcipher_engine.engine,
            _family_review_draft(reviewed_stage_sha256="c" * 64),
            seed_owner=False,
        )
    )
    try:
        with migrated_sqlcipher_engine.engine.begin() as connection:
            connection.exec_driver_sql("DELETE FROM current_owner_authority")
        with pytest.raises(PermissionError, match="release action receipt"):
            current_owner_state.verifier.verify_owner(
                current_owner_state.receipt.receipt_id,
                current_owner_state.proposal.validated.binding,
                APPROVED_AT,
            )
    finally:
        current_owner_state.verifier.close()


@pytest.mark.parametrize("draft", ("family", "p1r0"))
@pytest.mark.parametrize("fault", ("provider", "reason"))
def test_verifier_requires_exact_execution_provider_and_action_reason(
    migrated_sqlcipher_engine: Any,
    draft: str,
    fault: str,
) -> None:
    release_draft = _family_review_draft() if draft == "family" else _p1r0_draft()
    wrong_reason = (
        "release.p1r0.executed"
        if release_draft.action_name == "release.family_stage.review"
        else "release.family_stage.review.executed"
    )
    state = asyncio.run(
        _executed_release_authority(
            migrated_sqlcipher_engine.engine,
            release_draft,
            provider_name=(
                "other_external_services"
                if fault == "provider"
                else "phase1_external_services"
            ),
            reason_code=wrong_reason if fault == "reason" else None,
        )
    )
    try:
        with pytest.raises(PermissionError, match="release action receipt"):
            state.verifier.verify_owner(
                state.receipt.receipt_id,
                state.proposal.validated.binding,
                APPROVED_AT,
            )
    finally:
        state.verifier.close()


def test_family_review_verifier_close_is_idempotent_and_fail_closed_after_close(
    migrated_sqlcipher_engine: Any,
) -> None:
    state = asyncio.run(
        _executed_release_authority(migrated_sqlcipher_engine.engine, _family_review_draft())
    )

    state.verifier.close()
    state.verifier.close()

    with pytest.raises(PermissionError, match="release action receipt"):
        state.verifier.verify_owner(
            state.receipt.receipt_id,
            state.proposal.validated.binding,
            APPROVED_AT,
        )


def test_family_review_approval_service_uses_execution_consumed_at_not_wall_clock(
    migrated_sqlcipher_engine: Any,
) -> None:
    draft = _family_review_draft()
    state = asyncio.run(_executed_release_authority(migrated_sqlcipher_engine.engine, draft))
    service = PersistedFamilyReviewApprovalService(
        _FamilyReviewActionFlow(
            ReleaseActionExecution(
                receipt_id=state.receipt.receipt_id,
                consumed_at=APPROVED_AT,
            )
        ),
        state.verifier,
    )
    try:
        approval = service.approve(
            _family_review_request(),
            state.proposal.validated.binding,
        )
    finally:
        state.verifier.close()

    assert approval.receipt_id == state.receipt.receipt_id
    assert approval.auth.consumed_at == APPROVED_AT


def test_p1r0_verifier_reopens_persisted_owner_passkey_receipt_async(
    migrated_sqlcipher_engine: Any,
) -> None:
    draft = _p1r0_draft()
    state = asyncio.run(_executed_release_authority(migrated_sqlcipher_engine.engine, draft))
    auth = asyncio.run(_verify_p1r0_and_close(state))

    assert auth.subject_id == state.proposal.validated.binding.subject_id
    assert auth.binding == state.proposal.validated.binding
    assert auth.consumed_at == APPROVED_AT


def test_p1r0_approval_service_uses_execution_consumed_at_not_wall_clock(
    migrated_sqlcipher_engine: Any,
) -> None:
    draft = _p1r0_draft()
    state = asyncio.run(_executed_release_authority(migrated_sqlcipher_engine.engine, draft))
    service = PersistedP1R0ApprovalService(
        _P1R0ActionFlow(
            ReleaseActionExecution(
                receipt_id=state.receipt.receipt_id,
                consumed_at=APPROVED_AT,
            )
        ),
        state.verifier,
    )
    try:
        approval = asyncio.run(_approve_p1r0_and_close(service, state))
    except BaseException:
        asyncio.run(state.verifier.aclose())
        raise

    assert approval.receipt_id == state.receipt.receipt_id
    assert approval.auth.consumed_at == APPROVED_AT


def test_verifier_aclose_after_sync_verify_does_not_reenter_runner(
    migrated_sqlcipher_engine: Any,
) -> None:
    draft = _family_review_draft()
    state = asyncio.run(_executed_release_authority(migrated_sqlcipher_engine.engine, draft))

    state.verifier.verify_owner(
        state.receipt.receipt_id,
        state.proposal.validated.binding,
        APPROVED_AT,
    )

    asyncio.run(state.verifier.aclose())

    with pytest.raises(PermissionError, match="release action receipt"):
        state.verifier.verify_owner(
            state.receipt.receipt_id,
            state.proposal.validated.binding,
            APPROVED_AT,
        )


async def _verify_p1r0_and_close(state: SimpleNamespace) -> AuthContext:
    try:
        return await state.verifier.verify(
            state.receipt.receipt_id,
            state.proposal.validated.binding,
            APPROVED_AT,
        )
    finally:
        await state.verifier.aclose()


async def _approve_p1r0_and_close(
    service: PersistedP1R0ApprovalService,
    state: SimpleNamespace,
) -> Any:
    try:
        return await service.approve(
            _p1r0_request(),
            state.proposal.validated.binding,
        )
    finally:
        await state.verifier.aclose()


async def _executed_release_authority(
    engine: Engine,
    draft: FamilyStageReviewActionDraft | ReleaseP1R0ActionDraft,
    *,
    current_candidate: tuple[str, str] = (VERSION, COMMIT),
    provider_name: str = "phase1_external_services",
    reason_code: str | None = None,
    seed_owner: bool = True,
) -> SimpleNamespace:
    if seed_owner:
        household_id, subject_id, session_id = _seed_owner_authority(engine)
    else:
        household_id, subject_id, session_id = _current_owner(engine)
    environment = _build_environment(engine, action_authorities_installed=True)
    try:
        await LocalCredentialBootstrapService(environment.authentication).provision_credential(
            household_id=household_id,
            subject_id=subject_id,
            factor="passkey",
            capability="owner_admin",
            secret=_OWNER_PASSKEY_SECRET,
        )
        context = ProposalContext(
            household_id=household_id,
            subject_id=subject_id,
            actor_subject_id=subject_id,
            session_id=session_id,
            turn_id=uuid4(),
        )
        async with environment.factory() as uow:
            source_receipt_id = await environment.source_receipts.issue_in_uow(
                uow,
                context,
                origin="local",
            )
            await uow.commit()
        environment.provenance.attach_local(
            draft,
            context,
            source_receipt_id=source_receipt_id,
            origin="local",
        )
        proposal = await environment.proposals.stage(draft, context)
        challenge = await environment.authentication.start(
            AuthenticationRequest(
                subject_id=subject_id,
                binding=proposal.validated.binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
        grant = await environment.authentication.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response=_OWNER_PASSKEY_SECRET,
                occurred_at=APPROVED_AT,
            )
        )
        receipt = ActionReceipt(
            receipt_id=uuid4(),
            proposal_id=proposal.proposal_id,
            household_id=household_id,
            action_name=proposal.validated.binding.action_name,
            resource_scope=proposal.validated.resource_scope,
            resource_id=proposal.validated.binding.resource_id,
            idempotency_key=proposal.validated.binding.idempotency_key,
            outcome="executed",
            reason_code=reason_code or f"{proposal.validated.binding.action_name}.executed",
            occurred_at=APPROVED_AT + timedelta(seconds=2),
        )
        async with environment.factory() as uow:
            auth = await environment.authentication.consume_in_uow(
                uow,
                grant.grant_id,
                proposal.validated.binding,
            )
            assert auth.consumed_at == APPROVED_AT
            claim, created = await uow.action_execution_claims.claim(
                proposal_id=proposal.proposal_id,
                grant_id=grant.grant_id,
                provider_name=provider_name,
                now=APPROVED_AT,
            )
            assert created is True
            claim = await uow.action_execution_claims.mark_sent(
                claim.claim_id,
                APPROVED_AT + timedelta(seconds=1),
            )
            stored_receipt, inserted = await uow.action_receipts.add_or_get_exact(receipt)
            assert inserted is True
            await uow.action_execution_claims.mark_succeeded(
                claim.claim_id,
                stored_receipt.receipt_id,
                APPROVED_AT + timedelta(seconds=3),
            )
            await uow.action_proposals.mark_executed(
                proposal.proposal_id,
                stored_receipt.receipt_id,
            )
            await uow.commit()
        await environment.factory.aclose()

        verifier_environment = _build_environment(engine, action_authorities_installed=True)
        verifier = PersistedReleaseActionReceiptVerifier(
            uow_factory=verifier_environment.factory,
            proposals=verifier_environment.proposals,
            authentication=verifier_environment.authentication,
            parameter_verifier=ActionParameterBindingVerifier(
                PARAMETER_ROOT,
                key_id=PARAMETER_KEY_ID,
            ),
            receipt_validator=ActionReceiptValidator(),
            parameter_commitment_root=PARAMETER_ROOT,
            parameter_commitment_key_id=PARAMETER_KEY_ID,
            action_policy_version=ActionRegistry.default().version,
            commitment_purposes=frozenset({draft.action_name}),
            action_name=draft.action_name,
            draft_type=type(draft),
            current_candidate=current_candidate,
        )
        return SimpleNamespace(
            environment=verifier_environment,
            proposal=proposal,
            receipt=receipt,
            verifier=verifier,
        )
    except Exception:
        await environment.factory.aclose()
        raise


class _FamilyReviewActionFlow:
    def __init__(self, execution: ReleaseActionExecution) -> None:
        self.execution = execution

    def execute_family_review(
        self,
        request: FamilyReviewApprovalRequest,
        expected_binding: object,
    ) -> ReleaseActionExecution:
        del request, expected_binding
        return self.execution


class _P1R0ActionFlow:
    def __init__(self, execution: ReleaseActionExecution) -> None:
        self.execution = execution

    async def execute_p1r0(
        self,
        request: P1R0ApprovalRequest,
        expected_binding: object,
    ) -> ReleaseActionExecution:
        del request, expected_binding
        return self.execution


def _family_review_draft(
    *,
    reviewed_stage_sha256: str = REVIEWED_STAGE_SHA256,
) -> FamilyStageReviewActionDraft:
    parameters = {
        "candidate_commit": COMMIT,
        "candidate_version": VERSION,
        "decision": "proceed",
        "expires_at": _utc_z(EXPIRES_AT),
        "reviewed_stage_sha256": reviewed_stage_sha256,
    }
    return FamilyStageReviewActionDraft(
        proposal_id=uuid4(),
        schema_version="1.0",
        action_name="release.family_stage.review",
        resource_type="family_stage",
        resource_id=family_stage_resource_id(reviewed_stage_sha256),
        parameters_commitment=_commit(parameters),
        uncertainty_micros=0,
        expires_at=EXPIRES_AT,
        idempotency_key=uuid4(),
        candidate_version=VERSION,
        candidate_commit=COMMIT,
        reviewed_stage_sha256=reviewed_stage_sha256,
        decision="proceed",
    )


def _family_review_request() -> FamilyReviewApprovalRequest:
    return FamilyReviewApprovalRequest(
        candidate_version=VERSION,
        candidate_commit=COMMIT,
        reviewed_stage_sha256=REVIEWED_STAGE_SHA256,
        decision="proceed",
        expires_at=EXPIRES_AT,
    )


def _p1r0_draft() -> ReleaseP1R0ActionDraft:
    evidence_commitment = Commitment(
        algorithm="HMAC-SHA-256",
        key_id="release-evidence-test-v1",
        value_b64=base64.b64encode(b"e" * 32).decode("ascii"),
    )
    parameters = {
        "candidate_commit": COMMIT,
        "candidate_version": VERSION,
        "evidence_commitment": evidence_commitment.model_dump(mode="json"),
        "expires_at": _utc_z(EXPIRES_AT),
    }
    return ReleaseP1R0ActionDraft(
        proposal_id=uuid4(),
        schema_version="1.0",
        action_name="release.p1r0",
        resource_type="release_candidate",
        resource_id=uuid4(),
        parameters_commitment=_commit(parameters),
        uncertainty_micros=0,
        expires_at=EXPIRES_AT,
        idempotency_key=uuid4(),
        candidate_version=VERSION,
        candidate_commit=COMMIT,
        evidence_commitment=evidence_commitment,
    )


def _p1r0_request() -> P1R0ApprovalRequest:
    return P1R0ApprovalRequest(
        candidate_version=VERSION,
        candidate_commit=COMMIT,
        evidence_hashes={
            "acceptance_report_sha256": "1" * 64,
            "security_evidence_sha256": "2" * 64,
            "soak_evidence_sha256": "3" * 64,
            "family_trial_sha256": "4" * 64,
        },
        expires_at=EXPIRES_AT,
    )


def _current_owner(engine: Engine) -> tuple[UUID, UUID, UUID]:
    with engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT s.household_id, s.id AS subject_id, sess.id AS session_id "
            "FROM subjects AS s "
            "JOIN current_owner_authority AS owner "
            "ON owner.household_id=s.household_id AND owner.subject_id=s.id "
            "JOIN sessions AS sess ON sess.household_id=s.household_id "
            "WHERE s.profile_class='owner' AND s.active=1 "
            "ORDER BY sess.opened_at DESC LIMIT 1"
        ).fetchone()
    mapping = getattr(row, "_mapping", None)
    if mapping is None:
        raise AssertionError("expected seeded owner")
    return (
        UUID(str(mapping["household_id"])),
        UUID(str(mapping["subject_id"])),
        UUID(str(mapping["session_id"])),
    )


def _commit(parameters: dict[str, Any]) -> Commitment:
    return commit_private(
        PARAMETER_ROOT,
        PARAMETER_KEY_ID,
        "action.parameters",
        rfc8785.dumps(parameters),
    )


def _utc_z(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
